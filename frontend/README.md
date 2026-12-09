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
| `app.js` | Shared shell: the header and menu, the `api()` helper, date formatting |
| `styles.css` | Shared styles (cards, tiles, tables, forms, buttons) |
| `pages/trips/` | The Trips page (Carlos) |

## Adding your module's page

1. Create `pages/<module>/index.html`. Copy `pages/trips/index.html` as a starting point.
2. Keep `<header id="site-header"></header>`, load `/app/styles.css` and `/app/app.js`,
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
