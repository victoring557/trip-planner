// Trips page: create a trip (POST /api/trips/) and list them (GET /api/trips/).
// Owner: Carlos Parra.

const form = document.getElementById("trip-form");
const message = document.getElementById("form-message");
const table = document.getElementById("trips-table");
const empty = document.getElementById("trips-empty");

function showMessage(text, kind) {
  message.textContent = text;
  message.className = `message ${kind}`;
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
    table.querySelector("tbody").replaceChildren(
      ...trips.map((trip) =>
        tableRow(
          [
            trip.name,
            trip.destination,
            formatDate(trip.start_date),
            formatDate(trip.end_date),
            String(trip.length_days),
          ],
          [4],
        ),
      ),
    );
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

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = form.querySelector("button");
  const data = Object.fromEntries(new FormData(form));

  if (data.end_date < data.start_date) {
    showMessage("The end date must be on or after the start date.", "error");
    return;
  }

  button.disabled = true;
  try {
    const trip = await api("/api/trips/", { method: "POST", body: JSON.stringify(data) });
    const days = trip.length_days === 1 ? "1 day" : `${trip.length_days} days`;
    showMessage(`Added "${trip.name}" (${days}).`, "ok");
    form.reset();
    form.end_date.min = "";
    await loadTrips();
  } catch (error) {
    showMessage(error.message, "error");
  } finally {
    button.disabled = false;
  }
});

renderHeader("trips");
loadTrips();
