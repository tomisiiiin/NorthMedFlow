import csv
import os
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client


BASE_DIR = Path(__file__).resolve().parents[2]
CSV_FILE = BASE_DIR / "data" / "synthetic_transport_conditions.csv"

load_dotenv(BASE_DIR / ".env")

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_KEY,
)


def load_csv():
    with open(
        CSV_FILE,
        "r",
        newline="",
        encoding="utf-8"
    ) as file:
        return list(csv.DictReader(file))


def get_shipment_ids():
    response = (
        supabase
        .table("shipments")
        .select("id")
        .execute()
    )

    return [row["id"] for row in response.data]


def main():
    rows = load_csv()
    shipment_ids = get_shipment_ids()

    print(f"Shipments found: {len(shipment_ids)}")
    print(f"Transport records to insert: {len(rows)}")

    if len(shipment_ids) != 400:
        raise ValueError(
            f"Expected 400 shipments, "
            f"but found {len(shipment_ids)}."
        )

    if len(rows) != 400:
        raise ValueError(
            f"Expected 400 transport records, "
            f"but found {len(rows)}."
        )

    # The CSV contains shipment IDs such as SHP-0001,
    # while Supabase uses UUIDs.
    #
    # We retrieve shipments ordered by creation order
    # and map them to the CSV shipment sequence.
    response = (
        supabase
        .table("shipments")
        .select(
            "id, created_at"
        )
        .order(
            "created_at",
            desc=False
        )
        .execute()
    )

    shipments = response.data

    if len(shipments) != 400:
        raise ValueError(
            f"Expected 400 shipment records, "
            f"but retrieved {len(shipments)}."
        )

    shipment_map = {}

    for index, shipment in enumerate(shipments, start=1):
        csv_shipment_id = f"SHP-{index:04d}"
        shipment_map[csv_shipment_id] = shipment["id"]

    transport_records = []

    for row in rows:
        csv_shipment_id = row["shipment_id"]

        if csv_shipment_id not in shipment_map:
            raise ValueError(
                f"Shipment not found: "
                f"{csv_shipment_id}"
            )

        transport_records.append(
            {
                "shipment_id": shipment_map[
                    csv_shipment_id
                ],
                "transport_mode": row[
                    "transport_mode"
                ],
                "route": row["route"],
                "scheduled_departure": row[
                    "scheduled_departure"
                ],
                "scheduled_arrival": row[
                    "scheduled_arrival"
                ],
                "available": (
                    row["available"].lower()
                    == "true"
                ),
                "delay_hours": float(
                    row["delay_hours"]
                ),
                "disruption_reason": (
                    row["disruption_reason"]
                ),
                "observed_at": row[
                    "observed_at"
                ],
            }
        )

    batch_size = 100
    inserted_count = 0

    for start in range(
        0,
        len(transport_records),
        batch_size
    ):
        batch = transport_records[
            start:start + batch_size
        ]

        response = (
            supabase
            .table("transport_conditions")
            .insert(batch)
            .execute()
        )

        inserted_count += len(response.data)

    print(
        f"Inserted transport records: "
        f"{inserted_count}"
    )

    print(
        "Transport loading completed successfully."
    )


if __name__ == "__main__":
    main()