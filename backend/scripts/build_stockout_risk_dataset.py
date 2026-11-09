"""
Writes the stockout-risk training dataset to a CSV, for offline
evaluation (scripts/evaluate_stockout_risk.py). The live API trains on
the same rows directly from the database at startup (risk/predictor.py) -
both use risk/dataset.py's build_dataset_rows(), not two copies of this
logic.

Run from the backend/ folder (venv activated):
    python -m scripts.build_stockout_risk_dataset
Writes data/stockout_risk_dataset.csv (gitignored - regenerate locally).
"""

from pathlib import Path

import pandas as pd

from app.database import SessionLocal
from risk.dataset import build_dataset_rows

OUTPUT_PATH = Path(__file__).resolve().parents[2] / "data" / "stockout_risk_dataset.csv"


def build_dataset():
    db = SessionLocal()
    try:
        rows = build_dataset_rows(db)
    finally:
        db.close()

    df = pd.DataFrame(rows)
    df.to_csv(OUTPUT_PATH, index=False)

    print(f"Built {len(df)} training rows.")
    print(f"  Label balance: {df['at_risk'].value_counts().to_dict()}")
    print(f"Saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    build_dataset()
