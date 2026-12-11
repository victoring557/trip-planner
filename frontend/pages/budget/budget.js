// Budget page: a budget for each category of a trip, and how much is left of it.
// This module's API: POST, GET, PUT, DELETE /api/budget/ and
// GET /api/budget/left?trip_id= (the calculated result: amount left per category).
// It also uses the Trips module's API: GET /api/trips/ to pick the trip.
// The spending in each category comes from the Bookings and Shared costs modules,
// and is added up by the API.
// Owner: Paul George.

const tripSelect = document.getElementById("trip-select");
const tripMessage = document.getElementById("trip-message");
const form = document.getElementById("budget-form");
const formTitle = document.getElementById("form-title");
const submitButton = document.getElementById("submit-button");
const cancelButton = document.getElementById("cancel-button");
const message = document.getElementById("form-message");
const leftTable = document.getElementById("left-table");
const leftEmpty = document.getElementById("left-empty");
const budgetsTable = document.getElementById("budgets-table");
const budgetsEmpty = document.getElementById("budgets-empty");

let tripId = null; // The trip shown on the page.
let editingId = null; // The budget being edited, or null when the form adds a new one.
let trips = []; // All trips, from the Trips module.

// Messages and small helpers --------------------------------------------------

function showMessage(element, text, kind) {
  element.textContent = text;
  element.className = `message ${kind}`;
  element.hidden = !text;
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

// Adds up one field of the rows, per currency: "120.00 EUR + 30.00 USD".
function sumsText(rows, field) {
  const sums = new Map();
  for (const row of rows) {
    sums.set(row.currency, (sums.get(row.currency) || 0n) + toCents(row[field]));
  }
  if (sums.size === 0) return "0.00";
  return [...sums].map(([currency, cents]) => formatCents(cents, currency)).join(" + ");
}

// Amount left per category ------------------------------------------------------

// How much of the budget is used, from 0 to 100, in whole percent.
function percentUsed(row) {
  const budget = toCents(row.budget);
  const spent = toCents(row.spent);
  if (budget <= 0n) return spent > 0n ? 100 : 0;
  const percent = (spent * 100n) / budget;
  return Number(percent > 100n ? 100n : percent);
}

function leftRow(row) {
  const tr = document.createElement("tr");

  const category = document.createElement("td");
  category.className = "category";
  category.textContent = row.category;
  if (!row.has_budget) {
    const note = document.createElement("span");
    note.className = "note-small";
    note.textContent = "no budget set";
    category.appendChild(note);
  }

  const budget = document.createElement("td");
  budget.className = "num";
  budget.textContent = formatCents(toCents(row.budget), row.currency);

  const spent = document.createElement("td");
  spent.className = "num";
  spent.textContent = formatCents(toCents(row.spent), row.currency);
  const detail = document.createElement("span");
  detail.className = "note-small";
  detail.textContent =
    `bookings ${formatCents(toCents(row.spent_bookings), row.currency)} · ` +
    `shared costs ${formatCents(toCents(row.spent_shared_costs), row.currency)}`;
  spent.appendChild(detail);

  const used = document.createElement("td");
  const cents = toCents(row.left);
  const bar = document.createElement("div");
  bar.className = cents < 0n ? "bar over" : "bar";
  const fill = document.createElement("span");
  fill.style.width = `${percentUsed(row)}%`;
  bar.appendChild(fill);
  used.appendChild(bar);

  const result = document.createElement("td");
  result.className = "num";
  const pill = document.createElement("span");
  if (cents < 0n) {
    pill.className = "pill over";
    pill.textContent = `${formatCents(-cents, row.currency)} over`;
  } else if (cents === 0n) {
    pill.className = "pill even";
    pill.textContent = `0.00 ${row.currency} left`;
  } else {
    pill.className = "pill ok";
    pill.textContent = `${formatCents(cents, row.currency)} left`;
  }
  result.appendChild(pill);

  tr.append(category, budget, spent, used, result);
  return tr;
}

// Budgets: list, edit, delete ---------------------------------------------------

function highlightEditingRow() {
  budgetsTable.querySelectorAll("tbody tr").forEach((row) => {
    row.classList.toggle("editing", Number(row.dataset.id) === editingId);
  });
}

function startEditing(budget) {
  editingId = budget.id;
  form.category.value = budget.category;
  form.amount.value = budget.amount;
  form.currency.value = budget.currency;
  formTitle.textContent = "Edit the budget";
  submitButton.textContent = "Save changes";
  cancelButton.hidden = false;
  showMessage(message, "", "");
  highlightEditingRow();
  form.category.focus();
}

function stopEditing() {
  editingId = null;
  form.reset();
  form.currency.value = "EUR";
  formTitle.textContent = "Add a budget";
  submitButton.textContent = "Add budget";
  cancelButton.hidden = true;
  highlightEditingRow();
}

async function deleteBudget(budget) {
  if (!window.confirm(`Delete the ${budget.category} budget?`)) return;
  try {
    await api(`/api/budget/${budget.id}`, { method: "DELETE" });
    if (editingId === budget.id) stopEditing();
    showMessage(message, `Deleted the ${budget.category} budget.`, "ok");
    await loadBudgets();
  } catch (error) {
    showMessage(message, error.message, "error");
  }
}

function budgetRow(budget) {
  const row = tableRow(
    [budget.category, formatCents(toCents(budget.amount), budget.currency)],
    [1],
  );
  row.dataset.id = String(budget.id);

  const actions = document.createElement("td");
  actions.className = "actions";
  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "secondary";
  edit.textContent = "Edit";
  edit.addEventListener("click", () => startEditing(budget));
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "danger";
  remove.textContent = "Delete";
  remove.addEventListener("click", () => deleteBudget(budget));
  actions.append(edit, remove);
  row.appendChild(actions);
  return row;
}

async function loadBudgets() {
  try {
    const [budgets, rows] = await Promise.all([
      api(`/api/budget/?trip_id=${tripId}`),
      api(`/api/budget/left?trip_id=${tripId}`),
    ]);

    // The tiles add up the amounts of the table, so they always agree with it.
    document.getElementById("tile-budget").textContent = sumsText(rows, "budget");
    document.getElementById("tile-spent").textContent = sumsText(rows, "spent");
    document.getElementById("tile-left").textContent = sumsText(rows, "left");

    if (rows.length === 0) {
      leftTable.hidden = true;
      leftEmpty.hidden = false;
      leftEmpty.textContent = "No budgets yet. Add the first one with the form below.";
    } else {
      leftTable.querySelector("tbody").replaceChildren(...rows.map(leftRow));
      leftTable.hidden = false;
      leftEmpty.hidden = true;
    }

    if (budgets.length === 0) {
      budgetsTable.hidden = true;
      budgetsEmpty.hidden = false;
      budgetsEmpty.textContent = "No budgets yet. Add the first one with the form.";
    } else {
      budgetsTable.querySelector("tbody").replaceChildren(...budgets.map(budgetRow));
      budgetsTable.hidden = false;
      budgetsEmpty.hidden = true;
      highlightEditingRow();
    }
  } catch (error) {
    leftTable.hidden = true;
    leftEmpty.hidden = false;
    leftEmpty.textContent = `Could not load the budget: ${error.message}`;
    budgetsTable.hidden = true;
    budgetsEmpty.hidden = true;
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
  const data = Object.fromEntries(new FormData(form));
  // The amount is sent as the text typed ("250.00"), never as a number.
  const body = JSON.stringify({
    trip_id: tripId,
    category: data.category,
    amount: data.amount,
    currency: data.currency.toUpperCase(),
  });
  submitButton.disabled = true;
  try {
    if (editingId === null) {
      const budget = await api("/api/budget/", { method: "POST", body });
      showMessage(message, `Added the ${budget.category} budget.`, "ok");
    } else {
      const budget = await api(`/api/budget/${editingId}`, { method: "PUT", body });
      showMessage(message, `Saved the ${budget.category} budget.`, "ok");
    }
    stopEditing();
    await loadBudgets();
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
  stopEditing();
  await loadBudgets();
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
      leftEmpty.textContent = "";
      budgetsEmpty.textContent = "";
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

renderHeader("budget");
loadTrips();
