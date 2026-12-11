"""Load data/sample_settlements.csv into the settlements table.

Run from the project root:

    uv run python -m scripts.load_sample_settlements
"""

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

from src.database import SessionLocal, init_db
from src.settle_up.currency import normalize_currency
from src.settle_up.models import Settlement

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "sample_settlements.csv"


def load_sample_settlements(path: Path | None = None) -> int:
    init_db()
    csv_path = path or CSV_PATH
    db = SessionLocal()
    count = 0
    try:
        with csv_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                db.add(
                    Settlement(
                        trip_id=int(row["trip_id"]),
                        from_traveller_id=int(row["from_traveller_id"]),
                        to_traveller_id=int(row["to_traveller_id"]),
                        amount=Decimal(row["amount"]),
                        currency=normalize_currency(row["currency"]),
                        date=date.fromisoformat(row["date"]),
                    )
                )
                count += 1
        db.commit()
    finally:
        db.close()
    return count


if __name__ == "__main__":
    loaded = load_sample_settlements()
    print(f"loaded {loaded} settlements")
