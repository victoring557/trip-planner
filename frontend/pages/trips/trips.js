// Trips page: create, list, edit and delete trips.
// POST /api/trips/, GET /api/trips/, PUT /api/trips/{id}, DELETE /api/trips/{id}.
// Owner: Carlos Parra.

const form = document.getElementById("trip-form");
const formTitle = document.getElementById("form-title");
const submitButton = document.getElementById("submit-button");
const cancelButton = document.getElementById("cancel-button");
const message = document.getElementById("form-message");
const table = document.getElementById("trips-table");
const empty = document.getElementById("trips-empty");

// The id of the trip being edited, or null when the form creates a new trip.
let editingId = null;

function showMessage(text, kind) {
  message.textContent = text;
  message.className = `message ${kind}`;
}

function daysText(days) {
  return days === 1 ? "1 day" : `${days} days`;
}

function startEditing(trip) {
  editingId = trip.id;
  form.name.value = trip.name;
  form.destination.value = trip.destination;
  form.start_date.value = trip.start_date;
  form.end_date.value = trip.end_date;
  form.end_date.min = trip.start_date;
  formTitle.textContent = `Edit "${trip.name}"`;
  submitButton.textContent = "Save changes";
  cancelButton.hidden = false;
  showMessage("", "");
  highlightEditingRow();
  form.scrollIntoView({ behavior: "smooth", block: "start" });
  form.name.focus();
}

function stopEditing() {
  editingId = null;
  form.reset();
  form.end_date.min = "";
  formTitle.textContent = "New trip";
  submitButton.textContent = "Add trip";
  cancelButton.hidden = true;
  highlightEditingRow();
}

function highlightEditingRow() {
  table.querySelectorAll("tbody tr").forEach((row) => {
    row.classList.toggle("editing", Number(row.dataset.id) === editingId);
  });
}

async function removeTrip(trip) {
  if (!window.confirm(`Delete "${trip.name}"? This can't be undone.`)) return;
  try {
    await api(`/api/trips/${trip.id}`, { method: "DELETE" });
    if (editingId === trip.id) stopEditing();
    showMessage(`Deleted "${trip.name}".`, "ok");
    await loadTrips();
  } catch (error) {
    showMessage(error.message, "error");
  }
}

function tripRow(trip) {
  const row = tableRow(
    [
      trip.name,
      trip.destination,
      formatDate(trip.start_date),
      formatDate(trip.end_date),
      String(trip.length_days),
    ],
    [4],
  );
  row.dataset.id = String(trip.id);

  const actions = document.createElement("td");
  actions.className = "actions";

  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "secondary";
  edit.textContent = "Edit";
  edit.addEventListener("click", () => startEditing(trip));

  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "danger";
  remove.textContent = "Delete";
  remove.addEventListener("click", () => removeTrip(trip));

  actions.append(edit, remove);
  row.appendChild(actions);
  return row;
}

async function loadTrips() {
  try {
    const trips = await api("/api/trips/");
    if (trips.length === 0) {
      table.hidden = true;
      empty.hidden = false;
      empty.textContent = "No trips yet. Add the first one above.";
      return;
    }
    table.querySelector("tbody").replaceChildren(...trips.map(tripRow));
    highlightEditingRow();
    table.hidden = false;
    empty.hidden = true;
  } catch (error) {
    table.hidden = true;
    empty.hidden = false;
    empty.textContent = `Could not load trips: ${error.message}`;
  }
}

// Keep the end date from going before the start date in the date picker.
form.start_date.addEventListener("change", () => {
  form.end_date.min = form.start_date.value;
});

cancelButton.addEventListener("click", () => {
  stopEditing();
  showMessage("", "");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(form));

  if (data.end_date < data.start_date) {
    showMessage("The end date must be on or after the start date.", "error");
    return;
  }

  submitButton.disabled = true;
  try {
    const body = JSON.stringify(data);
    if (editingId === null) {
      const trip = await api("/api/trips/", { method: "POST", body });
      showMessage(`Added "${trip.name}" (${daysText(trip.length_days)}).`, "ok");
    } else {
      const trip = await api(`/api/trips/${editingId}`, { method: "PUT", body });
      showMessage(`Saved "${trip.name}" (${daysText(trip.length_days)}).`, "ok");
    }
    stopEditing();
    await loadTrips();
  } catch (error) {
    showMessage(error.message, "error");
  } finally {
    submitButton.disabled = false;
  }
});

renderHeader("trips");
loadTrips();
