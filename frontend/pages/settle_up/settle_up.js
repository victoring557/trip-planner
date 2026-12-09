// Settle-up page: record a payment, and see who still owes whom.
// POST, GET, PUT, DELETE /api/settle_up/ and
// GET /api/settle_up/who-owes-whom?trip_id=&currency=
// Also uses GET /api/trips/ and GET /api/travellers/?trip_id=
// Owner: Matt Lassiouve.

const tripSelect = document.getElementById("trip-select");
const currencySelect = document.getElementById("currency-select");
const tripMessage = document.getElementById("trip-message");
const form = document.getElementById("settlement-form");
const formTitle = document.getElementById("form-title");
const submitButton = document.getElementById("submit-button");
const cancelButton = document.getElementById("cancel-button");
const message = document.getElementById("form-message");
const fromSelect = document.getElementById("from-select");
const toSelect = document.getElementById("to-select");
const owesTable = document.getElementById("owes-table");
const owesEmpty = document.getElementById("owes-empty");
const settlementsTable = document.getElementById("settlements-table");
const settlementsEmpty = document.getElementById("settlements-empty");

let tripId = null;
let editingId = null; // The payment being edited, or null when the form adds one.
let names = new Map();

function showMessage(element, text, kind) {
  element.textContent = text;
  element.className = `message ${kind}`;
  element.hidden = !text;
}

function nameOf(id) {
  return names.get(id) || `Traveller #${id}`;
}

// Money comes back as a decimal string such as "30.00".
function moneyText(amount, currency) {
  const text = String(amount).trim();
  const negative = text.startsWith("-");
  const [whole, fraction = ""] = text.replace("-", "").split(".");
  const cents = (fraction + "00").slice(0, 2);
  const withCommas = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${negative ? "-" : ""}${withCommas}.${cents} ${currency}`;
}

function fillTravellerSelect(select, travellers, selectedId) {
  const options = travellers.map((traveller) => new Option(traveller.name, String(traveller.id)));
  const known = travellers.some((traveller) => traveller.id === selectedId);
  if (selectedId != null && !known) {
    options.push(new Option(nameOf(selectedId), String(selectedId)));
  }
  if (options.length === 0) {
    const none = new Option("No travellers on this trip yet", "");
    none.disabled = true;
    none.selected = true;
    select.replaceChildren(none);
    return;
  }
  select.replaceChildren(...options);
  if (selectedId != null) select.value = String(selectedId);
}

async function loadTravellers() {
  let travellers = [];
  try {
    travellers = await api(`/api/travellers/?trip_id=${tripId}`);
  } catch (error) {
    showMessage(message, `Could not load the travellers: ${error.message}`, "error");
  }
  names = new Map(travellers.map((traveller) => [traveller.id, traveller.name]));
  fillTravellerSelect(fromSelect, travellers);
  fillTravellerSelect(toSelect, travellers);
  if (travellers.length > 1) toSelect.selectedIndex = 1;
}

function travellersOnTrip() {
  return [...names].map(([id, name]) => ({ id, name }));
}

function startEditing(row) {
  editingId = row.id;
  const travellers = travellersOnTrip();
  fillTravellerSelect(fromSelect, travellers, row.from_traveller_id);
  fillTravellerSelect(toSelect, travellers, row.to_traveller_id);
  fromSelect.value = String(row.from_traveller_id);
  toSelect.value = String(row.to_traveller_id);
  form.amount.value = row.amount;
  form.currency.value = row.currency;
  form.date.value = row.date;
  formTitle.textContent = "Edit this payment";
  submitButton.textContent = "Save changes";
  cancelButton.hidden = false;
  showMessage(message, "", "");
  highlightEditingRow();
  form.scrollIntoView({ behavior: "smooth", block: "start" });
}

function stopEditing() {
  editingId = null;
  const fromId = fromSelect.value;
  const toId = toSelect.value;
  form.reset();
  fromSelect.value = fromId;
  toSelect.value = toId;
  form.currency.value = "EUR";
  form.date.value = todayIso();
  formTitle.textContent = "Record a payment";
  submitButton.textContent = "Add payment";
  cancelButton.hidden = true;
  highlightEditingRow();
}

function highlightEditingRow() {
  settlementsTable.querySelectorAll("tbody tr").forEach((row) => {
    row.classList.toggle("editing", Number(row.dataset.id) === editingId);
  });
}

async function removeSettlement(row) {
  const text = `${nameOf(row.from_traveller_id)} paid ${nameOf(row.to_traveller_id)}`;
  if (!window.confirm(`Delete this payment (${text})? This can't be undone.`)) return;
  try {
    await api(`/api/settle_up/${row.id}`, { method: "DELETE" });
    if (editingId === row.id) stopEditing();
    showMessage(message, "Deleted the payment.", "ok");
    await loadSettlements();
  } catch (error) {
    showMessage(message, error.message, "error");
  }
}

function settlementRow(row) {
  const tr = tableRow(
    [
      formatDate(row.date),
      nameOf(row.from_traveller_id),
      nameOf(row.to_traveller_id),
      moneyText(row.amount, row.currency),
    ],
    [3],
  );
  tr.dataset.id = String(row.id);

  const actions = document.createElement("td");
  actions.className = "actions";

  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "secondary";
  edit.textContent = "Edit";
  edit.addEventListener("click", () => startEditing(row));

  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "danger";
  remove.textContent = "Delete";
  remove.addEventListener("click", () => removeSettlement(row));

  actions.append(edit, remove);
  tr.appendChild(actions);
  return tr;
}

function owesRow(payment) {
  const from = document.createElement("td");
  from.className = "pays";
  from.textContent = nameOf(payment.from_traveller_id);

  const to = document.createElement("td");
  to.textContent = nameOf(payment.to_traveller_id);

  const amount = document.createElement("td");
  amount.className = "num";
  amount.textContent = moneyText(payment.amount, payment.currency);

  const tr = document.createElement("tr");
  tr.append(from, to, amount);
  return tr;
}

async function loadSettlements() {
  const currency = currencySelect.value;
  let settlements = [];
  let payments = [];
  try {
    settlements = await api(`/api/settle_up/?trip_id=${tripId}`);
  } catch (error) {
    settlementsTable.hidden = true;
    settlementsEmpty.hidden = false;
    settlementsEmpty.textContent = `Could not load the payments: ${error.message}`;
    owesTable.hidden = true;
    owesEmpty.hidden = false;
    owesEmpty.textContent = error.message;
    return;
  }

  if (settlements.length === 0) {
    settlementsTable.hidden = true;
    settlementsEmpty.hidden = false;
    settlementsEmpty.textContent = "No payments recorded for this trip yet.";
  } else {
    settlementsTable.querySelector("tbody").replaceChildren(...settlements.map(settlementRow));
    highlightEditingRow();
    settlementsTable.hidden = false;
    settlementsEmpty.hidden = true;
  }

  try {
    payments = await api(
      `/api/settle_up/who-owes-whom?trip_id=${tripId}&currency=${currency}`,
    );
  } catch (error) {
    owesTable.hidden = true;
    owesEmpty.hidden = false;
    owesEmpty.textContent = error.message;
    return;
  }

  if (payments.length === 0) {
    owesTable.hidden = true;
    owesEmpty.hidden = false;
    owesEmpty.textContent = "Nobody owes anything. The balances are clear, or nothing has been spent yet.";
  } else {
    owesTable.querySelector("tbody").replaceChildren(...payments.map(owesRow));
    owesTable.hidden = false;
    owesEmpty.hidden = true;
  }
}

cancelButton.addEventListener("click", () => {
  stopEditing();
  showMessage(message, "", "");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(form));
  if (data.from_traveller_id === data.to_traveller_id) {
    showMessage(message, "Pick two different travellers.", "error");
    return;
  }
  const body = JSON.stringify({
    trip_id: tripId,
    from_traveller_id: Number(data.from_traveller_id),
    to_traveller_id: Number(data.to_traveller_id),
    amount: data.amount.trim(),
    currency: data.currency,
    date: data.date,
  });
  submitButton.disabled = true;
  try {
    if (editingId === null) {
      await api("/api/settle_up/", { method: "POST", body });
      showMessage(message, "Added the payment.", "ok");
    } else {
      await api(`/api/settle_up/${editingId}`, { method: "PUT", body });
      showMessage(message, "Saved the payment.", "ok");
    }
    stopEditing();
    await loadSettlements();
  } catch (error) {
    showMessage(message, error.message, "error");
  } finally {
    submitButton.disabled = false;
  }
});

async function selectTrip(id) {
  tripId = id;
  showMessage(message, "", "");
  await loadTravellers();
  stopEditing();
  await loadSettlements();
}

async function loadTrips() {
  try {
    const trips = await api("/api/trips/");
    if (trips.length === 0) {
      tripSelect.replaceChildren(new Option("No trips yet"));
      showMessage(tripMessage, "Add a trip on the Trips page first.", "error");
      form.querySelectorAll("input, select, button").forEach((field) => {
        field.disabled = true;
      });
      owesEmpty.textContent = "Add a trip first.";
      settlementsEmpty.textContent = "Add a trip first.";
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
currencySelect.addEventListener("change", () => {
  if (tripId !== null) loadSettlements();
});

renderHeader("settle_up");
form.date.value = todayIso();
loadTrips();
