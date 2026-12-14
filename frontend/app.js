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

async function renderHeader(activeKey) {
  const header = document.getElementById("site-header");
  if (!header) return;
  header.className = "site-header";
  renderPager(activeKey);

  const inner = document.createElement("div");
  inner.className = "inner";

  const brand = document.createElement("a");
  brand.className = "brand";
  brand.href = APP_ROOT;
  brand.textContent = "Trip planner";
  inner.appendChild(brand);

  const nav = document.createElement("nav");
  nav.className = "site-nav";

  const dashboard = document.createElement("a");
  dashboard.href = APP_ROOT;
  dashboard.textContent = "Dashboard";
  if (activeKey === "dashboard") dashboard.classList.add("active");
  nav.appendChild(dashboard);

  const checks = MODULES.map((module) =>
    pageExists(`${APP_ROOT}pages/${module.key}/index.html`),
  );
  const exists = await Promise.all(checks);

  MODULES.forEach((module, index) => {
    let item;
    if (exists[index]) {
      item = document.createElement("a");
      item.href = `${APP_ROOT}pages/${module.key}/`;
      if (activeKey === module.key) item.classList.add("active");
    } else {
      item = document.createElement("span");
      item.className = "soon";
      item.title = "This page is not ready yet";
    }
    item.textContent = module.label;
    nav.appendChild(item);
  });

  inner.appendChild(nav);
  header.replaceChildren(inner);
}

function pageUrl(key) {
  return key === "dashboard" ? APP_ROOT : `${APP_ROOT}pages/${key}/`;
}

// Previous and next step at the bottom of each part's page.
function renderPager(activeKey) {
  const index = MODULES.findIndex((module) => module.key === activeKey);
  const main = document.querySelector("main");
  if (index < 0 || !main) return;
  const home = { key: "dashboard", label: "Dashboard" };
  const prev = MODULES[index - 1] || home;
  const next = MODULES[index + 1] || home;

  const link = (module, className, small, arrowed) => {
    const a = document.createElement("a");
    a.className = className;
    a.href = pageUrl(module.key);
    const label = document.createElement("small");
    label.textContent = small;
    a.append(label, arrowed(module.label));
    return a;
  };

  const pager = document.createElement("nav");
  pager.className = "pager";
  pager.setAttribute("aria-label", "Steps");
  pager.append(
    link(prev, "prev", "Previous", (label) => `← ${label}`),
    link(next, "next", next === home ? "Done" : `Next: step ${index + 2}`, (label) => `${label} →`),
  );
  main.appendChild(pager);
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
