import csv
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client


BASE_DIR = Path(__file__).resolve().parents[2]
CSV_FILE = BASE_DIR / "data" / "synthetic_shipments.csv"

load_dotenv(BASE_DIR / ".env")

SUPABASE_URL = __import__("os").environ["SUPABASE_URL"]
SUPABASE_KEY = __import__("os").environ["SUPABASE_KEY"]

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_KEY,
)


def load_csv():
    with open(CSV_FILE, "r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def get_facilities():
    response = (
        supabase
        .table("facilities")
        .select("id, community")
        .execute()
    )

    return {
        row["community"]: row["id"]
        for row in response.data
    }


def get_products():
    response = (
        supabase
        .table("medical_products")
        .select("id, name")
        .execute()
    )

    return {
        row["name"]: row["id"]
        for row in response.data
    }


def main():
    rows = load_csv()

    facilities = get_facilities()
    products = get_products()

    print(f"Facilities found: {len(facilities)}")
    print(f"Products found: {len(products)}")

    missing_facilities = sorted(
        {
            row["facility_name"]
            for row in rows
            if row["facility_name"] not in facilities
        }
    )

    missing_products = sorted(
        {
            row["product_name"]
            for row in rows
            if row["product_name"] not in products
        }
    )

    if missing_facilities:
        raise ValueError(
            f"Missing facilities: {missing_facilities}"
        )

    if missing_products:
        raise ValueError(
            f"Missing products: {missing_products}"
        )

    # Create one shipment record per unique shipment.
    shipment_rows = {}

    for row in rows:
        shipment_id = row["shipment_id"]

        if shipment_id not in shipment_rows:
            shipment_rows[shipment_id] = {
                "facility_id": facilities[row["facility_name"]],
                "status": row["status"],
                "planned_departure": row["planned_departure"],
                "expected_arrival": row["expected_arrival"],
                "actual_arrival": (
                    row["actual_arrival"]
                    if row["actual_arrival"]
                    else None
                ),
            }

    shipment_records = list(shipment_rows.values())

    print(f"Shipments to insert: {len(shipment_records)}")

    # Insert shipments in batches.
    batch_size = 100

    inserted_shipments = []

    for start in range(
        0,
        len(shipment_records),
        batch_size
    ):
        batch = shipment_records[
            start:start + batch_size
        ]

        response = (
            supabase
            .table("shipments")
            .insert(batch)
            .execute()
        )

        inserted_shipments.extend(response.data)

    print(
        f"Inserted shipments: {len(inserted_shipments)}"
    )

    # Map shipment number from the CSV to the UUID
    # created by Supabase.
    shipment_id_map = {}

    for csv_id, inserted_record in zip(
        shipment_rows.keys(),
        inserted_shipments
    ):
        shipment_id_map[csv_id] = inserted_record["id"]

    # Create shipment item records.
    shipment_item_records = []

    for row in rows:
        shipment_item_records.append(
            {
                "shipment_id": shipment_id_map[
                    row["shipment_id"]
                ],
                "product_id": products[
                    row["product_name"]
                ],
                "quantity": int(row["quantity"]),
            }
        )

    print(
        f"Shipment items to insert: "
        f"{len(shipment_item_records)}"
    )

    inserted_items = 0

    for start in range(
        0,
        len(shipment_item_records),
        batch_size
    ):
        batch = shipment_item_records[
            start:start + batch_size
        ]

        response = (
            supabase
            .table("shipment_items")
            .insert(batch)
            .execute()
        )

        inserted_items += len(response.data)

    print(
        f"Inserted shipment items: "
        f"{inserted_items}"
    )

    print("Shipment loading completed successfully.")


if __name__ == "__main__":
    main()