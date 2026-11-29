// Dashboard: combines what every module's API returns.
// Owner: Carlos Parra (Frontend shell and dashboard).
//
// Each tile calls GET /api/<module>/. A module that is not ready yet shows
// "Not ready yet" instead of breaking the page.

const TILE_TEXT = {
  trips: { label: "Trips", unit: "trips planned" },
  travellers: { label: "Travellers", unit: "travellers" },
  bookings: { label: "Bookings", unit: "bookings" },
  shared_costs: { label: "Shared costs", unit: "expenses" },
  budget: { label: "Budget", unit: "budget lines" },
  settle_up: { label: "Settle-up", unit: "settlements" },
};

function makeTile(key) {
  const tile = document.createElement("div");
  tile.className = "tile";
  tile.innerHTML = '<div class="label"></div><div class="value">…</div><div class="note"></div>';
  tile.querySelector(".label").textContent = TILE_TEXT[key].label;
  return tile;
}

function setTile(tile, value, note) {
  tile.querySelector(".value").textContent = value;
  tile.querySelector(".note").textContent = note;
}

function setTilePending(tile) {
  tile.classList.add("pending");
  setTile(tile, "Not ready yet", "");
}

async function loadModule(key) {
  try {
    const items = await api(`/api/${key}/`);
    return Array.isArray(items) ? items : null;
  } catch {
    return null;
  }
}

function showUpcomingTrips(trips) {
  const table = document.getElementById("upcoming-table");
  const empty = document.getElementById("upcoming-empty");
  const today = todayIso();
  // ISO dates sort correctly as text.
  const upcoming = trips.filter((trip) => trip.end_date >= today).slice(0, 5);

  if (upcoming.length === 0) {
    table.hidden = true;
    empty.hidden = false;
    empty.textContent = "No upcoming trips yet. Add one on the Trips page.";
    return;
  }

  const body = table.querySelector("tbody");
  body.replaceChildren(
    ...upcoming.map((trip) =>
      tableRow(
        [
          trip.name,
          trip.destination,
          `${formatDate(trip.start_date)} – ${formatDate(trip.end_date)}`,
          String(trip.length_days),
        ],
        [3],
      ),
    ),
  );
  table.hidden = false;
  empty.hidden = true;
}

async function loadDashboard() {
  renderHeader("dashboard");

  const container = document.getElementById("tiles");
  const keys = Object.keys(TILE_TEXT);
  const tiles = Object.fromEntries(keys.map((key) => [key, makeTile(key)]));
  container.replaceChildren(...keys.map((key) => tiles[key]));

  const results = await Promise.all(keys.map(loadModule));

  keys.forEach((key, index) => {
    const items = results[index];
    if (items === null) {
      setTilePending(tiles[key]);
      return;
    }
    if (key === "trips") {
      const totalDays = items.reduce((sum, trip) => sum + trip.length_days, 0);
      setTile(tiles[key], String(items.length), `${totalDays} days of travel in total`);
    } else {
      setTile(tiles[key], String(items.length), TILE_TEXT[key].unit);
    }
  });

  const trips = results[keys.indexOf("trips")];
  if (trips === null) {
    document.getElementById("upcoming-empty").textContent =
      "The Trips API is not available right now.";
  } else {
    showUpcomingTrips(trips);
  }
}

loadDashboard();
