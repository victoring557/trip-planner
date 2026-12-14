// Shared frontend shell: navigation, API helper and formatting.
// Owner: Carlos Parra (Frontend shell and dashboard).
//
// Every page loads /app/config.js, then this file, and has an empty
// <header id="site-header"></header>.
// To add your module's page, create frontend/pages/<module>/index.html.
// The menu link turns on by itself once that file exists.

const MODULES = [
  { key: "trips", label: "Trips" },
  { key: "travellers", label: "Travellers" },
  { key: "bookings", label: "Bookings" },
  { key: "shared_costs", label: "Shared costs" },
  { key: "budget", label: "Budget" },
  { key: "settle_up", label: "Settle-up" },
];

const APP_ROOT = "/app/";

async function pageExists(url) {
  try {
    const response = await fetch(url, { method: "HEAD" });
    return response.ok;
  } catch {
    return false;
  }
}

// The header: the logo, then the journey bar. The dashboard and the six parts
// are stops on a dotted flight path; a plane sits at the page you are on and
// flies over from the page you came from.
async function renderHeader(activeKey) {
  const header = document.getElementById("site-header");
  if (!header) return;
  header.className = "site-header";

  const inner = document.createElement("div");
  inner.className = "inner";

  const brand = document.createElement("a");
  brand.className = "brand";
  brand.href = APP_ROOT;
  brand.textContent = "Trip planner";
  inner.appendChild(brand);

  const nav = document.createElement("nav");
  nav.className = "site-nav journey";
  nav.setAttribute("aria-label", "Trip steps");
  const track = document.createElement("div");
  track.className = "track";
  const fill = document.createElement("div");
  fill.className = "fill";
  nav.append(track, fill);

  const checks = MODULES.map((module) =>
    pageExists(`${APP_ROOT}pages/${module.key}/index.html`),
  );
  const exists = await Promise.all(checks);

  const stops = [{ key: "dashboard", label: "Dashboard" }, ...MODULES];
  const activeIndex = Math.max(0, stops.findIndex((stop) => stop.key === activeKey));
  stops.forEach((stop, index) => {
    const ready = index === 0 || exists[index - 1];
    const item = document.createElement(ready ? "a" : "span");
    if (ready) {
      item.href = index === 0 ? APP_ROOT : `${APP_ROOT}pages/${stop.key}/`;
      if (index === activeIndex) item.classList.add("active");
      if (index < activeIndex) item.classList.add("done");
    } else {
      item.className = "soon";
      item.title = "This page is not ready yet";
    }
    const dot = document.createElement("span");
    dot.className = "dot";
    item.append(dot, stop.label);
    nav.appendChild(item);
  });

  const plane = document.createElement("div");
  plane.className = "plane";
  plane.setAttribute("aria-hidden", "true");
  plane.appendChild(document.createElement("span"));
  nav.appendChild(plane);

  inner.appendChild(nav);
  header.replaceChildren(inner);
  flyPlane(nav, activeIndex);
}

// Puts the plane on the current stop. Coming from another page, it starts at
// the stop of that page and swoops over.
function flyPlane(nav, activeIndex) {
  const plane = nav.querySelector(".plane");
  const fill = nav.querySelector(".fill");
  const track = nav.querySelector(".track");
  const dots = [...nav.querySelectorAll(".dot")];

  const centre = (index) => {
    const box = dots[index].getBoundingClientRect();
    return box.left + box.width / 2 - nav.getBoundingClientRect().left;
  };
  const place = (index) => {
    plane.style.left = `${centre(index)}px`;
    fill.style.width = `${centre(index) - centre(0)}px`;
  };
  const layout = () => {
    track.style.left = fill.style.left = `${centre(0)}px`;
    track.style.width = `${centre(dots.length - 1) - centre(0)}px`;
  };

  layout();
  const from = Number(sessionStorage.getItem("trip-planner-stop"));
  sessionStorage.setItem("trip-planner-stop", String(activeIndex));
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  if (still || !Number.isInteger(from) || from === activeIndex || from >= dots.length) {
    plane.style.transition = fill.style.transition = "none";
    place(activeIndex);
  } else {
    plane.style.transition = fill.style.transition = "none";
    place(from);
    plane.getBoundingClientRect(); // apply the start position before moving
    plane.style.transition = fill.style.transition = "";
    plane.classList.toggle("back", activeIndex < from);
    plane.classList.add("flying");
    place(activeIndex);
    plane.addEventListener("animationend", () => plane.classList.remove("flying", "back"), { once: true });
  }

  window.addEventListener("resize", () => {
    plane.style.transition = fill.style.transition = "none";
    layout();
    place(activeIndex);
  });
}

// The API's address, from config.js. Empty = same address as the pages.
function apiBase() {
  return String(window.API_BASE || "").replace(/\/+$/, "");
}

// Calls the team API: api("/api/trips/") goes to API_BASE + "/api/trips/".
async function api(path, options = {}) {
  const headers = { ...options.headers };
  // Only send Content-Type with a body, so plain GETs to another address
  // don't need an extra CORS preflight request.
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(apiBase() + path, { ...options, headers });
  } catch {
    // Network error, wrong API_BASE, or the browser blocked the call (CORS).
    throw new Error(`Could not reach the API at ${apiBase() || window.location.origin}`);
  }
  const text = await response.text();
  let body = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    // Not JSON (for example an HTML error page from a proxy).
  }
  if (!response.ok) {
    throw new Error(errorMessage(body) || `Request failed (${response.status})`);
  }
  return body;
}

function errorMessage(body) {
  if (!body || !body.detail) return "";
  if (typeof body.detail === "string") return body.detail;
  // FastAPI validation errors: a list of {loc, msg}.
  return body.detail
    .map((item) => {
      const field = (item.loc || []).filter((part) => part !== "body").join(".");
      const msg = String(item.msg || "").replace(/^Value error, /, "");
      return field ? `${field}: ${msg}` : msg;
    })
    .join("; ");
}

// Dates come from the API as ISO "YYYY-MM-DD". Read them as local dates, not UTC.
function parseIsoDate(value) {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day);
}

function formatDate(value) {
  return parseIsoDate(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function todayIso() {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

// Builds a table row from a list of cell values (text only, never HTML).
function tableRow(cells, numericColumns = []) {
  const row = document.createElement("tr");
  cells.forEach((value, index) => {
    const cell = document.createElement("td");
    cell.textContent = value;
    if (numericColumns.includes(index)) cell.className = "num";
    row.appendChild(cell);
  });
  return row;
}
