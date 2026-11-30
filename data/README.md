# Data

Sample data to fill the database for demos and testing. Owner: Matt Lassiouve (shared job: Database).
The local SQLite database file (`*.db`) is ignored by Git and is never committed.

## Sample settlements

`sample_settlements.csv` has a few rows of who paid whom (mostly EUR).

From the project root:

```bash
uv run python -m scripts.load_sample_settlements
```

That creates the tables if needed and inserts the rows into the local database.
Running it again inserts the same rows a second time.
