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
| `index.html`, `dashboard.js` | The dashboard: one tile per module (from `GET /api/<module>/`) and the upcoming trips |
| `app.js` | Shared shell: the header and menu, the `api()` helper, date formatting |
| `styles.css` | Shared styles (cards, tiles, tables, forms, buttons) |
| `pages/trips/` | The Trips page (Carlos) |

## Adding your module's page

1. Create `pages/<module>/index.html`. Copy `pages/trips/index.html` as a starting point.
2. Keep `<header id="site-header"></header>`, load `/app/styles.css` and `/app/app.js`,
   then call `renderHeader("<module>")` from your own script.
3. Call your API with `api("/api/<module>/")` (GET) or
   `api("/api/<module>/", { method: "POST", body: JSON.stringify(data) })` (POST).

The menu link for your module turns on by itself once `pages/<module>/index.html` exists,
and your dashboard tile shows a count as soon as `GET /api/<module>/` returns a list.
Dates are sent and received as ISO `YYYY-MM-DD`. Send money as a string such as `"19.95"`, never as a number.
