// Shared costs page: who paid for what on a trip, who it was split between, and
// each person's balance.
// This module's API: POST, GET, PUT, DELETE /api/shared_costs/ and
// GET /api/shared_costs/balances?trip_id= (the calculated result).
// It also uses other modules' APIs: GET /api/trips/ to pick the trip, and
// GET /api/travellers/?trip_id= to show the people on it.
// Owner: Diana Rubaga.

const tripSelect = document.getElementById("trip-select");
const tripMessage = document.getElementById("trip-message");
const form = document.getElementById("expense-form");
const formTitle = document.getElementById("form-title");
const submitButton = document.getElementById("submit-button");
const cancelButton = document.getElementById("cancel-button");
const message = document.getElementById("form-message");
const paidBySelect = document.getElementById("paid-by-select");
const splitPeople = document.getElementById("split-people");
const people = document.getElementById("people");
const peopleHint = document.getElementById("people-hint");
const manageTravellers = document.getElementById("manage-travellers");
const balancesTable = document.getElementById("balances-table");
const balancesEmpty = document.getElementById("balances-empty");
const expensesTable = document.getElementById("expenses-table");
const expensesEmpty = document.getElementById("expenses-empty");

let tripId = null; // The trip shown on the page.
let editingId = null; // The expense being edited, or null when the form adds a new one.
let names = new Map(); // Traveller id -> name, for the trip shown.
let trips = []; // All trips, from the Trips module.

// Messages and small helpers --------------------------------------------------

function showMessage(element, text, kind) {
  element.textContent = text;
  element.className = `message ${kind}`;
  element.hidden = !text;
}

function nameOf(id) {
  return names.get(id) || `Traveller #${id}`;
}

function initials(name) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join("");
}

function avatar(name) {
  const circle = document.createElement("span");
  circle.className = "avatar";
  circle.textContent = initials(name);
  circle.setAttribute("aria-hidden", "true");
  return circle;
}

// Money comes from the API as decimal strings ("84.50", "-15.00"). It is added up
// in whole cents, never as floating point, so the totals are exact.
function toCents(value) {
  const text = String(value).trim();
  const negative = text.startsWith("-");
  const [whole, fraction = ""] = text.replace("-", "").split(".");
  const cents = BigInt(whole || "0") * 100n + BigInt((fraction + "00").slice(0, 2));
  return negative ? -cents : cents;
}

function formatCents(cents, currency) {
  const negative = cents < 0n;
  const abs = negative ? -cents : cents;
  const whole = (abs / 100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const fraction = (abs % 100n).toString().padStart(2, "0");
  return `${negative ? "-" : ""}${whole}.${fraction} ${currency}`;
}

// The total of every expense, per currency: "120.00 EUR + 30.00 USD".
function sumsText(expenses) {
  const sums = new Map();
  for (const expense of expenses) {
    sums.set(expense.currency, (sums.get(expense.currency) || 0n) + toCents(expense.amount));
  }
  if (sums.size === 0) return "0.00";
  return [...sums].map(([currency, cents]) => formatCents(cents, currency)).join(" + ");
}

// "Split between": everyone on the trip, or only the people ticked ------------

function splitMode() {
  return form.querySelector('input[name="split_mode"]:checked').value;
}

function setSplitMode(mode) {
  form.querySelector(`input[name="split_mode"][value="${mode}"]`).checked = true;
  splitPeople.hidden = mode !== "some";
}

function renderSplitPeople(travellers) {
  splitPeople.replaceChildren(
    ...travellers.map((traveller) => {
      const label = document.createElement("label");
      label.className = "choice";
      const box = document.createElement("input");
      box.type = "checkbox";
      box.value = String(traveller.id);
      box.checked = true;
      label.append(box, traveller.name);
      return label;
    }),
  );
}

// The ids to send as split_with, or null if "only some people" has nobody ticked.
function splitWith() {
  if (splitMode() === "everyone") return [...names.keys()];
  const ticked = [...splitPeople.querySelectorAll("input:checked")].map((box) => Number(box.value));
  return ticked.length > 0 ? ticked : null;
}

function isEveryone(ids) {
  const everyone = [...names.keys()];
  return everyone.length > 0 && ids.length === everyone.length && everyone.every((id) => ids.includes(id));
}

function splitText(ids) {
  if (isEveryone(ids)) return "Everyone";
  return ids.map(nameOf).join(", ");
}

form.querySelectorAll('input[name="split_mode"]').forEach((radio) => {
  radio.addEventListener("change", () => setSplitMode(splitMode()));
});

// Travellers (from the Travellers module) -------------------------------------

async function loadTravellers() {
  let travellers = [];
  try {
    travellers = await api(`/api/travellers/?trip_id=${tripId}`);
  } catch (error) {
    showMessage(message, `Could not load the travellers: ${error.message}`, "error");
  }
  names = new Map(travellers.map((traveller) => [traveller.id, traveller.name]));
  document.getElementById("tile-people").textContent = String(travellers.length);
  renderSplitPeople(travellers);

  if (travellers.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "No travellers on this trip yet. Add them on the Travellers page.";
    people.replaceChildren(empty);
    const none = new Option("No travellers on this trip yet", "");
    none.disabled = true;
    none.selected = true;
    paidBySelect.replaceChildren(none);
    return;
  }

  people.replaceChildren(
    ...travellers.map((traveller) => {
      const chip = document.createElement("span");
      chip.className = "person";
      chip.append(avatar(traveller.name), traveller.name);
      return chip;
    }),
  );
  paidBySelect.replaceChildren(
    ...travellers.map((traveller) => new Option(traveller.name, String(traveller.id))),
  );
}

// Travellers are added and changed on the Travellers page (the Travellers module).
// Once that page exists, show a link to it. (pageExists comes from app.js.)
async function showTravellersLink() {
  manageTravellers.hidden = !(await pageExists("/app/pages/travellers/index.html"));
}

// Expenses (this module) -------------------------------------------------------

function startEditing(expense) {
  editingId = expense.id;
  const id = String(expense.paid_by_traveller_id);
  if (![...paidBySelect.options].some((option) => option.value === id)) {
    paidBySelect.appendChild(new Option(nameOf(expense.paid_by_traveller_id), id));
  }
  paidBySelect.value = id;
  form.description.value = expense.description;
  form.amount.value = expense.amount;
  form.currency.value = expense.currency;
  form.spent_on.value = expense.spent_on;
  if (isEveryone(expense.split_with)) {
    setSplitMode("everyone");
  } else {
    setSplitMode("some");
    splitPeople.querySelectorAll("input").forEach((box) => {
      box.checked = expense.split_with.includes(Number(box.value));
    });
  }
  formTitle.textContent = `Edit "${expense.description}"`;
  submitButton.textContent = "Save changes";
  cancelButton.hidden = false;
  showMessage(message, "", "");
  highlightEditingRow();
  form.scrollIntoView({ behavior: "smooth", block: "start" });
  form.description.focus();
}

function stopEditing() {
  editingId = null;
  const paidBy = paidBySelect.value;
  form.reset();
  paidBySelect.value = paidBy;
  form.currency.value = "EUR";
  form.spent_on.value = todayIso();
  setSplitMode("everyone");
  splitPeople.querySelectorAll("input").forEach((box) => {
    box.checked = true;
  });
  formTitle.textContent = "Add an expense";
  submitButton.textContent = "Add expense";
  cancelButton.hidden = true;
  highlightEditingRow();
}

function highlightEditingRow() {
  expensesTable.querySelectorAll("tbody tr").forEach((row) => {
    row.classList.toggle("editing", Number(row.dataset.id) === editingId);
  });
}

async function removeExpense(expense) {
  if (!window.confirm(`Delete "${expense.description}"? This can't be undone.`)) return;
  try {
    await api(`/api/shared_costs/${expense.id}`, { method: "DELETE" });
    if (editingId === expense.id) stopEditing();
    showMessage(message, `Deleted "${expense.description}".`, "ok");
    await loadExpenses();
  } catch (error) {
    showMessage(message, error.message, "error");
  }
}

function expenseRow(expense) {
  const row = tableRow(
    [
      formatDate(expense.spent_on),
      expense.description,
      nameOf(expense.paid_by_traveller_id),
      splitText(expense.split_with),
      formatCents(toCents(expense.amount), expense.currency),
    ],
    [4],
  );
  row.dataset.id = String(expense.id);

  const actions = document.createElement("td");
  actions.className = "actions";
  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "secondary";
  edit.textContent = "Edit";
  edit.addEventListener("click", () => startEditing(expense));
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "danger";
  remove.textContent = "Delete";
  remove.addEventListener("click", () => removeExpense(expense));
  actions.append(edit, remove);
  row.appendChild(actions);
  return row;
}

// One row per person and currency: paid, share, and a coloured balance.
function balanceRow(balance, most) {
  const row = document.createElement("tr");

  const who = document.createElement("td");
  const name = document.createElement("div");
  name.className = "who";
  name.append(avatar(nameOf(balance.traveller_id)), nameOf(balance.traveller_id));
  who.appendChild(name);

  const paid = document.createElement("td");
  paid.className = "num";
  paid.textContent = formatCents(toCents(balance.paid), balance.currency);

  const share = document.createElement("td");
  share.className = "num muted";
  share.textContent = formatCents(toCents(balance.share), balance.currency);

  const result = document.createElement("td");
  result.className = "num";
  const pill = document.createElement("span");
  const cents = toCents(balance.balance);
  const abs = formatCents(cents < 0n ? -cents : cents, balance.currency);
  if (cents > 0n) {
    pill.className = "pill gets";
    pill.textContent = `gets back ${abs}`;
  } else if (cents < 0n) {
    pill.className = "pill owes";
    pill.textContent = `owes ${abs}`;
  } else {
    pill.className = "pill even";
    pill.textContent = "all square";
  }
  // A bar that grows left (owes) or right (gets back), scaled to the largest balance.
  const flow = document.createElement("span");
  flow.className = `flow ${cents < 0n ? "owes" : "gets"}`;
  flow.setAttribute("aria-hidden", "true");
  const size = most > 0n ? Number(cents < 0n ? -cents : cents) / Number(most) : 0;
  flow.style.setProperty("--size", size.toFixed(3));
  flow.appendChild(document.createElement("span"));
  result.append(flow, pill);

  row.append(who, paid, share, result);
  return row;
}

async function loadExpenses() {
  try {
    const [expenses, balances] = await Promise.all([
      api(`/api/shared_costs/?trip_id=${tripId}`),
      api(`/api/shared_costs/balances?trip_id=${tripId}`),
    ]);
    document.getElementById("tile-total").textContent = sumsText(expenses);
    document.getElementById("tile-count").textContent = String(expenses.length);

    if (expenses.length === 0) {
      expensesTable.hidden = true;
      expensesEmpty.hidden = false;
      expensesEmpty.textContent = "No expenses yet. Add the first one above.";
    } else {
      expensesTable.querySelector("tbody").replaceChildren(...expenses.map(expenseRow));
      expensesTable.hidden = false;
      expensesEmpty.hidden = true;
      highlightEditingRow();
    }

    if (balances.length === 0) {
      balancesTable.hidden = true;
      balancesEmpty.hidden = false;
      balancesEmpty.textContent = "Nobody has paid anything yet.";
    } else {
      const most = balances.reduce((max, row) => {
        const cents = toCents(row.balance);
        const abs = cents < 0n ? -cents : cents;
        return abs > max ? abs : max;
      }, 0n);
      balancesTable.querySelector("tbody").replaceChildren(...balances.map((row) => balanceRow(row, most)));
      balancesTable.hidden = false;
      balancesEmpty.hidden = true;
    }
  } catch (error) {
    expensesTable.hidden = true;
    expensesEmpty.hidden = false;
    expensesEmpty.textContent = `Could not load the expenses: ${error.message}`;
    balancesTable.hidden = true;
    balancesEmpty.hidden = true;
  }
}

form.currency.addEventListener("input", () => {
  form.currency.value = form.currency.value.toUpperCase();
});

cancelButton.addEventListener("click", () => {
  stopEditing();
  showMessage(message, "", "");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const split = splitWith();
  if (split === null) {
    showMessage(message, "Tick at least one person to split the expense with.", "error");
    return;
  }
  const data = Object.fromEntries(new FormData(form));
  const body = JSON.stringify({
    trip_id: tripId,
    paid_by_traveller_id: Number(data.paid_by_traveller_id),
    description: data.description,
    amount: data.amount,
    currency: data.currency.toUpperCase(),
    spent_on: data.spent_on,
    split_with: split,
  });
  submitButton.disabled = true;
  try {
    if (editingId === null) {
      const expense = await api("/api/shared_costs/", { method: "POST", body });
      showMessage(message, `Added "${expense.description}".`, "ok");
    } else {
      const expense = await api(`/api/shared_costs/${editingId}`, { method: "PUT", body });
      showMessage(message, `Saved "${expense.description}".`, "ok");
    }
    stopEditing();
    await loadExpenses();
  } catch (error) {
    showMessage(message, error.message, "error");
  } finally {
    submitButton.disabled = false;
  }
});

// Trips (from the Trips module) ----------------------------------------------

// "Jul 1, 2026 – Jul 5, 2026 · 5 days" under the trip picker.
function showTripDates() {
  const trip = trips.find((item) => item.id === tripId);
  const dates = document.getElementById("trip-dates");
  if (!trip) {
    dates.textContent = "";
    return;
  }
  const days = trip.length_days === 1 ? "1 day" : `${trip.length_days} days`;
  dates.textContent = `${formatDate(trip.start_date)} – ${formatDate(trip.end_date)} · ${days}`;
}

async function selectTrip(id) {
  tripId = id;
  showTripDates();
  showMessage(message, "", "");
  await loadTravellers();
  stopEditing();
  await loadExpenses();
}

async function loadTrips() {
  try {
    trips = await api("/api/trips/");
    if (trips.length === 0) {
      tripSelect.replaceChildren(new Option("No trips yet"));
      showMessage(tripMessage, "Add a trip on the Trips page first.", "error");
      document.querySelectorAll("form input, form select, form button").forEach((field) => {
        field.disabled = true;
      });
      return;
    }
    tripSelect.replaceChildren(
      ...trips.map((trip) => new Option(`${trip.name} (${trip.destination})`, String(trip.id))),
    );
    tripSelect.disabled = false;
    await selectTrip(trips[0].id);
  } catch (error) {
    tripSelect.replaceChildren(new Option("Trips not available"));
    showMessage(tripMessage, `Could not load the trips: ${error.message}`, "error");
  }
}

tripSelect.addEventListener("change", () => selectTrip(Number(tripSelect.value)));

renderHeader("shared_costs");
showTravellersLink();
form.spent_on.value = todayIso();
loadTrips();
