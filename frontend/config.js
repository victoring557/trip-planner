// Where the pages find the API. Owner: Carlos Parra (Frontend shell and dashboard).
//
// Empty means "the same address as the pages": FastAPI at /app/ (uv run uvicorn)
// and nginx in Docker Compose both pass /api/ through, so nothing to set locally.
//
// On Azure the web container rewrites this file when it starts, with the API's
// public address taken from its API_BASE environment variable, for example:
//   window.API_BASE = "https://trip-planner-api.<region>.azurecontainerapps.io";
// No trailing slash needed (one is removed if present).
window.API_BASE = "";
