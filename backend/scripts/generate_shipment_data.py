import csv
import random
from datetime import datetime, timedelta
from pathlib import Path


RANDOM_SEED = 42
random.seed(RANDOM_SEED)

BASE_DIR = Path(__file__).resolve().parents[2]
USAGE_FILE = BASE_DIR / "data" / "synthetic_usage_records.csv"
OUTPUT_FILE = BASE_DIR / "data" / "synthetic_shipments.csv"

TARGET_SHIPMENTS = 400

STATUS_OPTIONS = [
    "delivered",
    "delivered",
    "delivered",
    "in_transit",
    "planned",
    "cancelled",
]

FACILITY_NAMES = [
    "Iqaluit",
    "Yellowknife",
    "Whitehorse",
    "Inuvik",
    "Churchill",
]


def load_usage_data():
    """Load synthetic usage records."""
    with open(USAGE_FILE, "r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def build_facility_product_usage(usage_rows):
    """
    Calculate total yearly usage for each facility/product pair.
    This will help us generate shipment quantities based on demand.
    """
    usage_totals = {}

    for row in usage_rows:
        facility = row["facility_name"]
        product = row["product_name"]
        quantity = int(row["quantity_used"])

        key = (facility, product)
        usage_totals[key] = usage_totals.get(key, 0) + quantity

    return usage_totals


def build_product_list(usage_rows):
    """Get unique products from the usage dataset."""
    products = sorted(
        {row["product_name"] for row in usage_rows}
    )
    return products


def generate_shipments(usage_totals, products):
    """Generate synthetic inbound shipments."""
    shipments = []

    start_date = datetime(2025, 1, 1)
    end_date = datetime(2025, 12, 15)

    for shipment_number in range(1, TARGET_SHIPMENTS + 1):
        facility = random.choice(FACILITY_NAMES)

        planned_departure = start_date + timedelta(
            days=random.randint(
                0,
                (end_date - start_date).days
            ),
            hours=random.randint(6, 18),
        )

        lead_time_days = random.randint(2, 10)

        expected_arrival = planned_departure + timedelta(
            days=lead_time_days
        )

        status = random.choice(STATUS_OPTIONS)

        actual_arrival = ""

        if status == "delivered":
            actual_arrival = expected_arrival + timedelta(
                hours=random.randint(-12, 48)
            )

        elif status == "in_transit":
            actual_arrival = ""

        elif status == "planned":
            actual_arrival = ""

        elif status == "cancelled":
            actual_arrival = ""

        shipment_id = f"SHP-{shipment_number:04d}"

        # Choose between 1 and 5 different products.
        item_count = random.randint(1, 5)
        selected_products = random.sample(
            products,
            item_count
        )

        for product in selected_products:
            yearly_usage = usage_totals.get(
                (facility, product),
                1
            )

            # Approximate shipment quantity as a fraction
            # of yearly demand.
            average_daily_usage = yearly_usage / 365

            quantity = max(
                1,
                round(
                    average_daily_usage
                    * random.uniform(7, 30)
                )
            )

            shipments.append(
                {
                    "shipment_id": shipment_id,
                    "facility_name": facility,
                    "status": status,
                    "planned_departure": planned_departure.isoformat(),
                    "expected_arrival": expected_arrival.isoformat(),
                    "actual_arrival": (
                        actual_arrival.isoformat()
                        if actual_arrival
                        else ""
                    ),
                    "product_name": product,
                    "quantity": quantity,
                }
            )

    return shipments


def save_shipments(shipments):
    """Save shipment data to CSV."""
    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = [
        "shipment_id",
        "facility_name",
        "status",
        "planned_departure",
        "expected_arrival",
        "actual_arrival",
        "product_name",
        "quantity",
    ]

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(shipments)


def main():
    usage_rows = load_usage_data()

    usage_totals = build_facility_product_usage(
        usage_rows
    )

    products = build_product_list(
        usage_rows
    )

    shipments = generate_shipments(
        usage_totals,
        products
    )

    save_shipments(shipments)

    unique_shipments = len(
        {row["shipment_id"] for row in shipments}
    )

    print("Shipment data generated successfully.")
    print(f"Shipments: {unique_shipments}")
    print(f"Shipment items: {len(shipments)}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()