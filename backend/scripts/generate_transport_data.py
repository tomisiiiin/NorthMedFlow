import csv
import random
from datetime import datetime, timedelta
from pathlib import Path


RANDOM_SEED = 42
random.seed(RANDOM_SEED)

BASE_DIR = Path(__file__).resolve().parents[2]
SHIPMENT_FILE = BASE_DIR / "data" / "synthetic_shipments.csv"
OUTPUT_FILE = BASE_DIR / "data" / "synthetic_transport_conditions.csv"


# Synthetic transportation patterns.
# These are modelling assumptions, not claims about actual routes.
FACILITY_TRANSPORT_MODES = {
    "Iqaluit": ["air"],
    "Yellowknife": ["air", "road"],
    "Whitehorse": ["air", "road"],
    "Inuvik": ["air", "road"],
    "Churchill": ["air", "road", "other"],
}


DISRUPTION_REASONS = [
    "Weather-related delay",
    "Limited transportation capacity",
    "Operational delay",
    "Schedule change",
    "No disruption",
]


def load_shipments():
    """Load the synthetic shipment CSV."""
    with open(
        SHIPMENT_FILE,
        "r",
        newline="",
        encoding="utf-8"
    ) as file:
        return list(csv.DictReader(file))


def generate_transport_conditions(shipment_rows):
    """
    Generate one synthetic transport condition record
    for each unique shipment.
    """

    unique_shipments = {}

    for row in shipment_rows:
        shipment_id = row["shipment_id"]

        if shipment_id not in unique_shipments:
            unique_shipments[shipment_id] = {
                "shipment_id": shipment_id,
                "facility_name": row["facility_name"],
                "planned_departure": row["planned_departure"],
                "expected_arrival": row["expected_arrival"],
                "status": row["status"],
            }

    transport_rows = []

    for shipment in unique_shipments.values():
        facility = shipment["facility_name"]

        transport_mode = random.choice(
            FACILITY_TRANSPORT_MODES[facility]
        )

        planned_departure = datetime.fromisoformat(
            shipment["planned_departure"]
        )

        expected_arrival = datetime.fromisoformat(
            shipment["expected_arrival"]
        )

        route = (
            f"Regional Supply Hub -> {facility}"
        )

        # Make disruption probability depend on season.
        month = planned_departure.month

        if month in [12, 1, 2, 3]:
            disruption_probability = 0.40
        elif month in [4, 5, 10, 11]:
            disruption_probability = 0.30
        else:
            disruption_probability = 0.20

        # Adjust disruption probability by transport mode.
        if transport_mode == "road":
            disruption_probability += 0.05
        elif transport_mode == "other":
            disruption_probability += 0.10

        # Decide whether this shipment experiences a disruption.
        if random.random() >= disruption_probability:
            delay_hours = 0
            disruption_reason = "No disruption"
            available = True

        else:
            # Choose a disruption type.
            disruption_reason = random.choice(
                DISRUPTION_REASONS[:-1]
            )

            # Generate delay based on disruption type.
            if disruption_reason == "Weather-related delay":
                delay_hours = round(random.uniform(8, 72), 1)

            elif disruption_reason == "Limited transportation capacity":
                delay_hours = round(random.uniform(6, 48), 1)

            elif disruption_reason == "Operational delay":
                delay_hours = round(random.uniform(4, 24), 1)

            else:  # Schedule change
                delay_hours = round(random.uniform(4, 36), 1)

            # Some disruptions make transportation temporarily unavailable.
            available = random.random() >= 0.15

        scheduled_departure = planned_departure
        scheduled_arrival = expected_arrival

        observed_at = scheduled_departure - timedelta(
            hours=random.randint(1, 24)
        )

        transport_rows.append(
            {
                "shipment_id": shipment["shipment_id"],
                "shipment_status": shipment["status"],
                "transport_mode": transport_mode,
                "route": route,
                "scheduled_departure": (
                    scheduled_departure.isoformat()
                ),
                "scheduled_arrival": (
                    scheduled_arrival.isoformat()
                ),
                "available": str(available).lower(),
                "delay_hours": delay_hours,
                "disruption_reason": disruption_reason,
                "observed_at": observed_at.isoformat(),
            }
        )

    return transport_rows


def save_transport_data(rows):
    """Save generated transport conditions to CSV."""

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = [
        "shipment_id",
        "shipment_status",
        "transport_mode",
        "route",
        "scheduled_departure",
        "scheduled_arrival",
        "available",
        "delay_hours",
        "disruption_reason",
        "observed_at",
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
        writer.writerows(rows)


def main():
    shipment_rows = load_shipments()

    transport_rows = generate_transport_conditions(
        shipment_rows
    )

    save_transport_data(transport_rows)

    print("Transport data generated successfully.")
    print(
        f"Transport records: {len(transport_rows)}"
    )
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()