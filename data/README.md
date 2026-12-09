# Data

Sample data to fill the database for demos and testing. Owner: Matt Lassiouve (shared job: Database).
The local SQLite database file (`*.db`) is ignored by Git and is never committed.

## Sample settlements

`sample_settlements.csv` has a few payments already made (who paid whom, and how much).

Amounts are decimal text such as `42.50`, never a float. Currency has to be one of the fixed rates in the settle-up module: EUR, USD, GBP, CHF or JPY. These rows are not shared-cost expenses. Who owes whom starts from the shared cost balances and then subtracts these payments.

From the project root:

```bash
uv run python -m scripts.load_sample_settlements
```

That creates the tables if needed and inserts the rows into the local database.
Running it again inserts the same rows a second time.
