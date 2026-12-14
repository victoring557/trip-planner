// Dashboard: combines every module for one trip.
// Owner: Carlos Parra (Frontend shell and dashboard).
//
// Each tile reads GET /api/<module>/ and keeps the rows whose trip_id is the
// selected trip. A module whose API isn't available shows "Not available".
// Money is added up exactly (in cents, per currency), never as floating point.

const TILES = [
  {
    key: "travellers",
    label: "Travellers",
    summary: (rows) => ({ value: String(rows.length), note: names(rows) }),
  },
  {
    key: "bookings",
    label: "Booked",
    summary: (rows) => ({
      value: moneyTotals(rows, "price"),
      note: plural(rows.length, "booking", "bookings"),
    }),
  },
  {
    key: "shared_costs",
    label: "Paid by travellers",
    summary: (rows) => ({
      value: moneyTotals(rows, "amount"),
      note: plural(rows.length, "expense", "expenses"),
    }),
  },
  {
    key: "budget",
    label: "Budget",
    summary: (rows) => ({
      value: moneyTotals(rows, "amount"),
      note: plural(rows.length, "category", "categories"),
    }),
  },
  {
    key: "settle_up",
    label: "Settlements",
    summary: (rows) => ({
      value: String(rows.length),
      note: rows.length ? `${moneyTotals(rows, "amount")} settled` : "nothing settled yet",
    }),
  },
];

// "Ana, Carlos, Diana and 2 more"
function names(rows) {
  if (rows.length === 0) return "nobody added yet";
  const shown = rows.slice(0, 3).map((row) => row.name);
  const more = rows.length - shown.length;
  return more > 0 ? `${shown.join(", ")} and ${more} more` : shown.join(", ");
}

function plural(count, one, many) {
  return `${count} ${count === 1 ? one : many}`;
}

// "12.30" -> 1230n. Amounts come from the API as decimal strings.
function toCents(value) {
  const [whole, fraction = ""] = String(value).trim().split(".");
  const negative = whole.startsWith("-");
  const cents = BigInt(whole.replace("-", "") || "0") * 100n + BigInt((fraction + "00").slice(0, 2));
  return negative ? -cents : cents;
}

function formatCents(cents, currency) {
  const negative = cents < 0n;
  const abs = negative ? -cents : cents;
  const whole = (abs / 100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const fraction = (abs % 100n).toString().padStart(2, "0");
  return `${negative ? "-" : ""}${whole}.${fraction} ${currency}`;
}

// Adds up a money field per currency, e.g. "1,250.00 EUR + 80.00 USD".
function moneyTotals(rows, field) {
  if (rows.length === 0) return "0.00";
  const totals = new Map();
  for (const row of rows) {
    const currency = row.currency || "EUR";
    totals.set(currency, (totals.get(currency) || 0n) + toCents(row[field]));
  }
  return [...totals.entries()].map(([currency, cents]) => formatCents(cents, currency)).join(" + ");
}

function makeTile(label) {
  const tile = document.createElement("div");
  tile.className = "tile";
  tile.innerHTML = '<div class="label"></div><div class="value"></div><div class="note"></div>';
  tile.querySelector(".label").textContent = label;
  return tile;
}

function setTile(tile, value, note) {
  tile.classList.toggle("pending", value === null);
  tile.querySelector(".value").textContent = value === null ? "Not available" : value;
  tile.querySelector(".note").textContent = note || "";
  // Money totals ("1,250.00 EUR + 80.00 USD") get a smaller font.
  tile.classList.toggle("long", value !== null && value.length > 7);
}

async function loadList(key) {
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

  table.querySelector("tbody").replaceChildren(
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

// The trip to show first: the next one that hasn't ended, otherwise the last one.
function defaultTrip(trips) {
  const today = todayIso();
  return trips.find((trip) => trip.end_date >= today) || trips[trips.length - 1];
}

// The boarding pass and the suitcase's tip, for one trip (or none yet).
function setText(id, text) {
  document.getElementById(id).textContent = text;
}

function showPass(trip, counts) {
  if (!trip) {
    setText("pass-name", "Your trip");
    setText("pass-code", "???");
    setText("pass-destination", "Destination");
    setText("pass-days", "—");
    setText("pass-people", "—");
    setText("pass-settled", "—");
    return;
  }
  const letters = trip.destination.replace(/[^\p{L}]/gu, "");
  setText("pass-name", trip.name);
  setText("pass-code", (letters.slice(0, 3) || "???").toUpperCase());
  setText("pass-destination", trip.destination);
  setText("pass-days", plural(trip.length_days, "day", "days"));
  setText("pass-people", counts.travellers === null ? "—" : String(counts.travellers));
  setText("pass-settled", counts.settle_up ? plural(counts.settle_up, "payment", "payments") : "Not yet");
}

// The next thing to do, in the order of the journey. A part whose API is
// not available (null) is skipped.
function showTip(counts) {
  const steps = [
    ["trips", "Hi! Let's get your first trip off the ground.", "Create a trip"],
    ["travellers", "Who's coming along? Add the travellers.", "Add travellers"],
    ["bookings", "Time to book: add the flights and the hotel.", "Add bookings"],
    ["shared_costs", "Paid for something together? Log it and I'll split it.", "Add an expense"],
    ["budget", "Set a budget, so we know how much is left.", "Set a budget"],
  ];
  const next = steps.find(([key]) => counts[key] === 0);
  const [key, text, label] = next || ["settle_up", "All packed! See who owes whom and settle up.", "Settle up"];
  setText("tip-text", text);
  const link = document.getElementById("tip-link");
  link.textContent = label;
  link.href = `/app/pages/${key}/`;
}

async function loadDashboard() {
  renderHeader("dashboard");

  const select = document.getElementById("trip-select");
  const subtitle = document.getElementById("dashboard-subtitle");
  const container = document.getElementById("tiles");

  const tripTile = makeTile("Trip length");
  const tiles = TILES.map((tile) => makeTile(tile.label));
  container.replaceChildren(tripTile, ...tiles);

  const [trips, ...lists] = await Promise.all([
    loadList("trips"),
    ...TILES.map((tile) => loadList(tile.key)),
  ]);

  if (trips === null) {
    select.replaceChildren(new Option("Trips API not available"));
    setTile(tripTile, null);
    tiles.forEach((tile) => setTile(tile, null));
    document.getElementById("upcoming-empty").textContent =
      "The Trips API is not available right now.";
    return;
  }

  showUpcomingTrips(trips);

  if (trips.length === 0) {
    select.replaceChildren(new Option("No trips yet"));
    subtitle.textContent = "Not set yet";
    showPass(null);
    showTip({ trips: 0 });
    setTile(tripTile, "—", "no trips yet");
    tiles.forEach((tile) => setTile(tile, "—", ""));
    return;
  }

  select.replaceChildren(
    ...trips.map((trip) => new Option(`${trip.name} · ${trip.destination}`, String(trip.id))),
  );
  select.disabled = false;

  function showTrip(tripId) {
    const trip = trips.find((item) => item.id === tripId);
    subtitle.textContent = `${formatDate(trip.start_date)} – ${formatDate(trip.end_date)}`;
    setTile(tripTile, plural(trip.length_days, "day", "days"), trip.name);
    const counts = { trips: 1 };
    TILES.forEach((config, index) => {
      const rows = lists[index];
      counts[config.key] = rows === null ? null : rows.filter((row) => row.trip_id === tripId).length;
    });
    showPass(trip, counts);
    showTip(counts);

    TILES.forEach((config, index) => {
      const rows = lists[index];
      if (rows === null) {
        setTile(tiles[index], null);
        return;
      }
      const { value, note } = config.summary(rows.filter((row) => row.trip_id === tripId));
      setTile(tiles[index], value, note);
    });
  }

  select.addEventListener("change", () => showTrip(Number(select.value)));
  const first = defaultTrip(trips);
  select.value = String(first.id);
  showTrip(first.id);
}

loadDashboard();
