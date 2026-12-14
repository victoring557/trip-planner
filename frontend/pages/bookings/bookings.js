// Bookings page: create, list, edit and delete bookings.
// POST /api/bookings/, GET /api/bookings/, PUT /api/bookings/{id}, DELETE /api/bookings/{id}.
// Owner: Victor Boros.

const form = document.getElementById("booking-form");
const tripSelect = document.getElementById("trip-select");
const formTitle = document.getElementById("form-title");
const submitButton = document.getElementById("submit-button");
const cancelButton = document.getElementById("cancel-button");
const message = document.getElementById("form-message");
const table = document.getElementById("bookings-table");
const empty = document.getElementById("bookings-empty");
const totalsSection = document.getElementById("totals-section");
const totalsValue = document.getElementById("totals-value");

// The id of the booking being edited, or null when the form creates a new booking.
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

function startEditing(booking) {
  editingId = booking.id;
  form.trip_id.value = booking.trip_id;
  form.kind.value = booking.kind;
  form.name.value = booking.name;
  form.price.value = booking.price;
  form.currency.value = booking.currency;
  form.date.value = booking.date;
  formTitle.textContent = `Edit "${booking.name}"`;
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
  formTitle.textContent = "New booking";
  submitButton.textContent = "Add booking";
  cancelButton.hidden = true;
  highlightEditingRow();
}

function highlightEditingRow() {
  table.querySelectorAll("tbody tr").forEach((row) => {
    row.classList.toggle("editing", Number(row.dataset.id) === editingId);
  });
}

async function removeBooking(booking) {
  if (!window.confirm(`Delete "${booking.name}"? This can't be undone.`)) return;
  try {
    await api(`/api/bookings/${booking.id}`, { method: "DELETE" });
    if (editingId === booking.id) stopEditing();
    showMessage(`Deleted "${booking.name}".`, "ok");
    await loadBookings();
  } catch (error) {
    showMessage(error.message, "error");
  }
}

function bookingRow(booking) {
  const row = tableRow(
    [
      tripName(booking.trip_id),
      formatDate(booking.date),
      booking.kind,
      booking.name,
      `${booking.price} ${booking.currency}`,
    ],
    [4],
  );
  row.dataset.id = String(booking.id);

  const actions = document.createElement("td");
  actions.className = "actions";

  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "secondary";
  edit.textContent = "Edit";
  edit.addEventListener("click", () => startEditing(booking));

  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "danger";
  remove.textContent = "Delete";
  remove.addEventListener("click", () => removeBooking(booking));

  actions.append(edit, remove);
  row.appendChild(actions);
  return row;
}

async function loadBookings() {
  try {
    const bookings = await api("/api/bookings/");
    if (bookings.length === 0) {
      table.hidden = true;
      empty.hidden = false;
      totalsSection.hidden = true;
      empty.textContent = "No bookings yet. Add the first one above.";
      return;
    }
    table.querySelector("tbody").replaceChildren(...bookings.map(bookingRow));
    highlightEditingRow();
    table.hidden = false;
    empty.hidden = true;
    await loadTotals();
  } catch (error) {
    table.hidden = true;
    empty.hidden = false;
    totalsSection.hidden = true;
    empty.textContent = `Could not load bookings: ${error.message}`;
  }
}

async function loadTotals() {
  try {
    const totals = await api("/api/bookings/totals");
    if (totals.length === 0) {
      totalsSection.hidden = true;
      return;
    }
    // Group by trip_id and show total per trip and currency
    const byTrip = {};
    for (const total of totals) {
      if (!byTrip[total.trip_id]) {
        byTrip[total.trip_id] = [];
      }
      byTrip[total.trip_id].push(`${total.total} ${total.currency}`);
    }
    const lines = Object.entries(byTrip).map(
      ([tripId, amounts]) => `${tripName(tripId)}: ${amounts.join(" + ")}`,
    );
    totalsValue.textContent = lines.join(" · ");
    totalsSection.hidden = false;
  } catch (error) {
    totalsSection.hidden = true;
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
    kind: formData.get("kind"),
    name: formData.get("name"),
    price: formData.get("price"),
    currency: formData.get("currency").toUpperCase(),
    date: formData.get("date"),
  };

  submitButton.disabled = true;
  try {
    const body = JSON.stringify(data);
    if (editingId === null) {
      const booking = await api("/api/bookings/", { method: "POST", body });
      showMessage(`Added "${booking.name}" (${booking.price} ${booking.currency}).`, "ok");
    } else {
      const booking = await api(`/api/bookings/${editingId}`, { method: "PUT", body });
      showMessage(`Saved "${booking.name}" (${booking.price} ${booking.currency}).`, "ok");
    }
    stopEditing();
    await loadBookings();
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

renderHeader("bookings");
loadTrips().then(() => loadBookings());
