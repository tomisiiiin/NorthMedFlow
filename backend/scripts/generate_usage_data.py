
from datetime import date, timedelta
import csv
import math
import random
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

RANDOM_SEED = 42

START_DATE = date(2025, 1, 1)
END_DATE = date(2025, 12, 31)

OUTPUT_FILE = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "synthetic_usage_records.csv"
)


# =========================================================
# SYNTHETIC FACILITIES
# =========================================================

# These are real communities, but the facility data and
# demand patterns are completely synthetic.

FACILITIES = {
    "Iqaluit": 1.00,
    "Yellowknife": 1.10,
    "Whitehorse": 1.15,
    "Inuvik": 0.75,
    "Churchill": 0.80,
}


# =========================================================
# SYNTHETIC PRODUCTS
# =========================================================

# Baseline = approximate synthetic daily usage before
# facility, seasonal, event, and random adjustments.

PRODUCTS = {
    "Disposable Surgical Gloves": 20,
    "Nitrile Examination Gloves": 25,
    "Surgical Masks": 15,
    "N95 Respirators": 5,
    "Disposable Gowns": 8,
    "Alcohol Prep Pads": 18,
    "Hand Sanitizer": 5,
    "Sterile Gauze": 10,
    "Adhesive Bandages": 6,
    "Medical Tape": 4,
    "Syringes": 15,
    "Needles": 15,
    "IV Fluid Bags": 8,
    "IV Administration Sets": 6,
    "Saline Flushes": 10,
    "Disposable Face Shields": 3,
    "Thermometer Covers": 4,
    "Disposable Underpads": 7,
    "Specimen Collection Tubes": 5,
    "Sharps Disposal Containers": 1,
}


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def date_range(start_date: date, end_date: date):
    """Generate every date between start_date and end_date."""

    current = start_date

    while current <= end_date:
        yield current
        current += timedelta(days=1)


def seasonal_factor(current_date: date) -> float:
    """
    Synthetic seasonal demand pattern.

    Winter has somewhat higher demand than summer.
    This is a modelling assumption, not real healthcare data.
    """

    day_of_year = current_date.timetuple().tm_yday

    return 1.0 + 0.15 * (
        1 + math.cos(2 * math.pi * day_of_year / 365)
    ) / 2


def weekday_factor(current_date: date) -> float:
    """
    Small synthetic weekly pattern.
    Weekends have slightly lower usage.
    """

    if current_date.weekday() >= 5:
        return 0.90

    return 1.00


def event_factor(rng: random.Random) -> float:
    """
    Occasionally create a synthetic demand spike.

    About 2% of facility/product/day combinations
    receive an elevated demand event.
    """

    probability = rng.random()

    if probability < 0.02:
        return rng.uniform(1.5, 2.5)

    return 1.0


def generate_usage(
    facility_multiplier: float,
    product_baseline: int,
    current_date: date,
    rng: random.Random,
) -> int:
    """Generate one synthetic daily usage value."""

    seasonal = seasonal_factor(current_date)
    weekday = weekday_factor(current_date)
    event = event_factor(rng)

    expected_usage = (
        product_baseline
        * facility_multiplier
        * seasonal
        * weekday
        * event
    )

    # Add approximately 10% random noise.
    noise = rng.gauss(1.0, 0.10)

    usage = expected_usage * noise

    # Usage must always be a positive integer.
    return max(1, round(usage))


# =========================================================
# GENERATE DATA
# =========================================================

def generate_records(seed: int = RANDOM_SEED):
    """
    Generate reproducible synthetic usage records.

    Using the same seed produces the same dataset.
    """

    rng = random.Random(seed)
    rows = []

    for facility_name, facility_multiplier in FACILITIES.items():

        for product_name, product_baseline in PRODUCTS.items():

            for current_date in date_range(START_DATE, END_DATE):

                quantity_used = generate_usage(
                    facility_multiplier,
                    product_baseline,
                    current_date,
                    rng,
                )

                rows.append(
                    {
                        "facility_name": facility_name,
                        "product_name": product_name,
                        "usage_date": current_date.isoformat(),
                        "quantity_used": quantity_used,
                    }
                )

    return rows


# =========================================================
# MAIN
# =========================================================

def main():
    rows = generate_records()

    # Create the output directory if it does not exist.
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Write CSV.
    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "facility_name",
                "product_name",
                "usage_date",
                "quantity_used",
            ],
        )

        writer.writeheader()
        writer.writerows(rows)

    print(f"Generated {len(rows):,} usage records.")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
