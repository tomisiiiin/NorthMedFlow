import csv
import math
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

USAGE_FILE = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "synthetic_usage_records.csv"
)

OUTPUT_FILE = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "synthetic_inventory_records.csv"
)


# =========================================================
# INVENTORY ASSUMPTIONS
# =========================================================
# These are synthetic operational assumptions.
#
# We calculate inventory using historical demand rather than
# assigning completely arbitrary quantities.


# Number of days of expected demand to keep available.
TARGET_STOCK_DAYS = 30

# Additional safety stock expressed as days of demand.
SAFETY_STOCK_DAYS = 10


# =========================================================
# LOAD USAGE DATA
# =========================================================

def load_usage_data():
    """
    Read the 36,500 usage records and calculate:
      - average daily usage
      - maximum daily usage
      - number of observations

    for every facility/product combination.
    """

    usage_totals = {}
    usage_counts = {}
    usage_max = {}

    with USAGE_FILE.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            key = (
                row["facility_name"],
                row["product_name"],
            )

            quantity = int(row["quantity_used"])

            usage_totals[key] = (
                usage_totals.get(key, 0) + quantity
            )

            usage_counts[key] = (
                usage_counts.get(key, 0) + 1
            )

            usage_max[key] = max(
                usage_max.get(key, 0),
                quantity,
            )

    return usage_totals, usage_counts, usage_max


# =========================================================
# GENERATE INVENTORY
# =========================================================

def generate_inventory(
    usage_totals,
    usage_counts,
    usage_max,
):
    """
    Generate one inventory record for every
    facility/product combination.
    """

    rows = []

    for (facility_name, product_name), total_usage in usage_totals.items():

        observation_count = usage_counts[
            (facility_name, product_name)
        ]

        maximum_daily_usage = usage_max[
            (facility_name, product_name)
        ]

        average_daily_usage = (
            total_usage / observation_count
        )

        # Synthetic reorder point:
        # approximately 10 days of average demand.
        reorder_point = max(
            1,
            math.ceil(
                average_daily_usage * SAFETY_STOCK_DAYS
            ),
        )

        # Synthetic starting inventory:
        # approximately 30 days of average demand
        # plus the safety stock.
        quantity_on_hand = max(
            reorder_point + 1,
            math.ceil(
                average_daily_usage
                * (TARGET_STOCK_DAYS + SAFETY_STOCK_DAYS)
            ),
        )

        rows.append(
            {
                "facility_name": facility_name,
                "product_name": product_name,
                "quantity_on_hand": quantity_on_hand,
                "reorder_point": reorder_point,
                "average_daily_usage": round(
                    average_daily_usage,
                    2,
                ),
                "maximum_daily_usage": maximum_daily_usage,
            }
        )

    return rows


# =========================================================
# SAVE CSV
# =========================================================

def save_inventory(rows):
    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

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
                "quantity_on_hand",
                "reorder_point",
                "average_daily_usage",
                "maximum_daily_usage",
            ],
        )

        writer.writeheader()
        writer.writerows(rows)


# =========================================================
# MAIN
# =========================================================

def main():

    if not USAGE_FILE.exists():
        raise FileNotFoundError(
            f"Usage file not found: {USAGE_FILE}"
        )

    print("Loading usage history...")

    usage_totals, usage_counts, usage_max = (
        load_usage_data()
    )

    print(
        f"Found {len(usage_totals)} "
        "facility/product combinations."
    )

    print("Generating inventory records...")

    rows = generate_inventory(
        usage_totals,
        usage_counts,
        usage_max,
    )

    save_inventory(rows)

    print(
        f"Generated {len(rows)} inventory records."
    )

    print(
        f"Saved to: {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()