// Travellers page: create, list, edit and delete travellers.
// POST /api/travellers/, GET /api/travellers/, PUT /api/travellers/{id}, DELETE /api/travellers/{id}.
// Owner: Jorge Plaza.

const form = document.getElementById("traveller-form");
const tripSelect = document.getElementById("trip-select");
const formTitle = document.getElementById("form-title");
const submitButton = document.getElementById("submit-button");
const cancelButton = document.getElementById("cancel-button");
const message = document.getElementById("form-message");
const table = document.getElementById("travellers-table");
const empty = document.getElementById("travellers-empty");
const costsSection = document.getElementById("costs-section");
const costsValue = document.getElementById("costs-value");

// The id of the traveller being edited, or null when the form creates a new traveller.
let editingId = null;
// Trip id -> name, filled by loadTrips, so the table can show the trip's name.
let tripNames = new Map();

function tripName(tripId) {
  return tripNames.get(Number(tripId)) || `Trip ${tripId}`;
}

function showMessage(text, kind) {
  message.textContent = text;
  message.className = `message ${kind}`;
}

function startEditing(traveller) {
  editingId = traveller.id;
  form.trip_id.value = traveller.trip_id;
  form.name.value = traveller.name;
  formTitle.textContent = `Edit "${traveller.name}"`;
  submitButton.textContent = "Save changes";
  cancelButton.hidden = false;
  showMessage("", "");
  highlightEditingRow();
  form.scrollIntoView({ behavior: "smooth", block: "start" });
  form.name.focus();
}

function stopEditing() {
  editingId = null;
  // Keep the chosen trip: form.reset() would jump back to the first one, and the
  // next item would be added to the wrong trip.
  const tripId = tripSelect.value;
  form.reset();
  tripSelect.value = tripId;
  formTitle.textContent = "New traveller";
  submitButton.textContent = "Add traveller";
  cancelButton.hidden = true;
  highlightEditingRow();
}

function highlightEditingRow() {
  table.querySelectorAll("tbody tr").forEach((row) => {
    row.classList.toggle("editing", Number(row.dataset.id) === editingId);
  });
}

async function removeTraveller(traveller) {
  if (!window.confirm(`Delete "${traveller.name}"? This can't be undone.`)) return;
  try {
    await api(`/api/travellers/${traveller.id}`, { method: "DELETE" });
    if (editingId === traveller.id) stopEditing();
    showMessage(`Deleted "${traveller.name}".`, "ok");
    await loadTravellers();
  } catch (error) {
    showMessage(error.message, "error");
  }
}

function travellerRow(traveller) {
  const row = tableRow([tripName(traveller.trip_id), traveller.name]);
  row.dataset.id = String(traveller.id);

  const actions = document.createElement("td");
  actions.className = "actions";

  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "secondary";
  edit.textContent = "Edit";
  edit.addEventListener("click", () => startEditing(traveller));

  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "danger";
  remove.textContent = "Delete";
  remove.addEventListener("click", () => removeTraveller(traveller));

  actions.append(edit, remove);
  row.appendChild(actions);
  return row;
}

async function loadTravellers() {
  try {
    const travellers = await api("/api/travellers/");
    if (travellers.length === 0) {
      table.hidden = true;
      empty.hidden = false;
      costsSection.hidden = true;
      empty.textContent = "No travellers yet. Add the first one above.";
      return;
    }
    table.querySelector("tbody").replaceChildren(...travellers.map(travellerRow));
    highlightEditingRow();
    table.hidden = false;
    empty.hidden = true;
    await loadCosts();
  } catch (error) {
    table.hidden = true;
    empty.hidden = false;
    costsSection.hidden = true;
    empty.textContent = `Could not load travellers: ${error.message}`;
  }
}

async function loadCosts() {
  try {
    const costs = await api("/api/travellers/cost-per-person");
    if (costs.length === 0) {
      costsSection.hidden = true;
      return;
    }
    // Group by trip_id and show the cost per person, per currency.
    const byTrip = {};
    for (const cost of costs) {
      if (!byTrip[cost.trip_id]) {
        byTrip[cost.trip_id] = [];
      }
      byTrip[cost.trip_id].push(`${cost.cost_per_person} ${cost.currency}`);
    }
    const lines = Object.entries(byTrip).map(
      ([tripId, amounts]) => `${tripName(tripId)}: ${amounts.join(" + ")}`,
    );
    costsValue.textContent = lines.join(" · ");
    costsSection.hidden = false;
  } catch (error) {
    costsSection.hidden = true;
  }
}

cancelButton.addEventListener("click", () => {
  stopEditing();
  showMessage("", "");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(form);
  const data = {
    trip_id: Number(formData.get("trip_id")),
    name: formData.get("name"),
  };

  submitButton.disabled = true;
  try {
    const body = JSON.stringify(data);
    if (editingId === null) {
      const traveller = await api("/api/travellers/", { method: "POST", body });
      showMessage(`Added "${traveller.name}".`, "ok");
    } else {
      const traveller = await api(`/api/travellers/${editingId}`, { method: "PUT", body });
      showMessage(`Saved "${traveller.name}".`, "ok");
    }
    stopEditing();
    await loadTravellers();
  } catch (error) {
    showMessage(error.message, "error");
  } finally {
    submitButton.disabled = false;
  }
});

async function loadTrips() {
  try {
    const trips = await api("/api/trips/");
    tripNames = new Map(trips.map((trip) => [trip.id, trip.name]));
    if (trips.length === 0) {
      tripSelect.replaceChildren(new Option("No trips yet", ""));
      showMessage("Add a trip on the Trips page first.", "error");
      submitButton.disabled = true;
      return;
    }
    const options = trips.map(
      (trip) => new Option(`${trip.name} (${trip.destination})`, String(trip.id)),
    );
    options[0].defaultSelected = true;
    tripSelect.replaceChildren(...options);
    tripSelect.disabled = false;
    submitButton.disabled = false;
  } catch (error) {
    tripSelect.replaceChildren(new Option("Trips not available", ""));
    showMessage(`Could not load the trips: ${error.message}`, "error");
  }
}

renderHeader("travellers");
loadTrips().then(() => loadTravellers());
