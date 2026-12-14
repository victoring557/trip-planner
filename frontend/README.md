# Frontend

- The common layout, navigation and the dashboard that combines the modules: Carlos Parra (shared job: Frontend shell and dashboard).
- `pages/<module>/`: each member's own page for their module.

Plain HTML, CSS and JavaScript, with no build step. FastAPI serves this folder at `/app/`,
so the pages call the API on the same address and need no extra setup.

## Opening it

Start the API as the main README says (`uv run uvicorn src.main:app --reload`), then open
http://127.0.0.1:8000/app/ (http://127.0.0.1:8000/ redirects there).

## Files

| File | What it is |
|---|---|
| `index.html`, `dashboard.js` | The dashboard: pick a trip and see every module's numbers for it (from `GET /api/<module>/`, filtered by `trip_id`), plus the upcoming trips |
| `config.js` | Where the API is: `window.API_BASE` (empty = same address as the pages) |
| `app.js` | Shared shell: the header and menu, the `api()` helper, date formatting |
| `styles.css` | Shared styles and design system "Dusk" (colours, cards, tiles, tables, forms, buttons, icons) |
| `assets/` | Hero illustration, favicon and the self-hosted font (Plus Jakarta Sans, SIL OFL) |
| `pages/trips/` | The Trips page (Carlos) |

## Where the pages find the API (`API_BASE`)

Every page loads `/app/config.js` before `/app/app.js`. `config.js` sets `window.API_BASE`, and
`api()` puts it in front of every path: `api("/api/trips/")` calls `API_BASE + "/api/trips/"`.

- **Locally and in Docker Compose** `API_BASE` is empty, so calls go to the same address as the
  pages (FastAPI serves `/app/` itself, and nginx passes `/api/` to the `api` service).
- **On Azure** the web and the API are two Container Apps with different addresses. When the web
  container starts, its `write-config.sh` replaces `config.js` with one line built from its
  `API_BASE` environment variable:
  ```js
  window.API_BASE = "https://<api app>.<environment>.<region>.azurecontainerapps.io";
  ```
  The API then has to allow the web app's address in CORS, or the browser blocks the calls.

If the API can't be reached (wrong `API_BASE`, API down, or CORS), `api()` throws
`Could not reach the API at <address>`, so the page shows where it tried.

Always call the API through `api()`, never with `fetch` directly, so `API_BASE` is applied.

## Adding your module's page

1. Create `pages/<module>/index.html`. Copy `pages/trips/index.html` as a starting point.
2. Keep `<header id="site-header"></header>`, load `/app/styles.css`, `/app/config.js` and `/app/app.js`,
   then call `renderHeader("<module>")` from your own script.
3. Call your API with the `api()` helper. It throws an `Error` with a readable message
   (including FastAPI's validation errors), so you can show `error.message` to the user:
   - list: `api("/api/<module>/")`
   - create: `api("/api/<module>/", { method: "POST", body: JSON.stringify(data) })`
   - update: ``api(`/api/<module>/${id}`, { method: "PUT", body: JSON.stringify(data) })``
   - delete: ``api(`/api/<module>/${id}`, { method: "DELETE" })`` (returns `null` for a 204)
4. For Edit and Delete buttons in a table row you can use the shared `secondary` and
   `danger` button classes. `pages/trips/` shows the whole create, edit and delete flow.

The menu link for your module turns on by itself once `pages/<module>/index.html` exists,
and your dashboard tile fills in as soon as `GET /api/<module>/` returns a list whose rows have a
`trip_id`. Money fields are added up per currency, exactly.
Dates are sent and received as ISO `YYYY-MM-DD`. Send money as a string such as `"19.95"`, never as a number.

## Design system ("Dusk")

Only `styles.css` and the `assets/` folder decide how the pages look. Nothing in the JavaScript depends on it.

- **Colours** are CSS variables at the top of `styles.css` (`--accent`, `--coral`, `--ok`, `--error`,
  their `-soft` tints, `--line`, `--muted`). Use them in a page's own `<style>`, never a hex value.
- **One colour and icon per module.** Each page's `<body data-page="<module>">` picks its colour
  (`--module`, `--module-soft`) and the icon shown next to its title. The nav icons and the
  dashboard tile icons are set at the end of `styles.css` (Lucide icons, ISC licence, inlined as SVG).
- **Dashboard hero:** `.page-head.hero` shows `assets/hero.webp` with the tiles floating over its edge.
- **Messages:** `.message.ok` and `.message.error` become a green or red banner with an icon as soon as they have text.
- Works on phones (the menu scrolls sideways) and respects "reduce motion".
