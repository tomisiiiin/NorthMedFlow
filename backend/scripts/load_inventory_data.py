import csv
import os
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client


# =========================================================
# CONFIGURATION
# =========================================================

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError(
        "SUPABASE_URL and SUPABASE_KEY must be set in the .env file."
    )

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

CSV_FILE = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "synthetic_inventory_records.csv"
)


# =========================================================
# LOAD FACILITY AND PRODUCT IDs
# =========================================================

def load_id_mappings():
    print("Loading facility IDs...")

    facilities_response = (
        supabase
        .table("facilities")
        .select("id, community")
        .execute()
    )

    facility_map = {
        row["community"]: row["id"]
        for row in facilities_response.data
    }

    print(f"Found {len(facility_map)} facilities.")

    print("Loading product IDs...")

    products_response = (
        supabase
        .table("medical_products")
        .select("id, name")
        .execute()
    )

    product_map = {
        row["name"]: row["id"]
        for row in products_response.data
    }

    print(f"Found {len(product_map)} products.")

    return facility_map, product_map


# =========================================================
# LOAD INVENTORY CSV
# =========================================================

def load_inventory_records(facility_map, product_map):
    if not CSV_FILE.exists():
        raise FileNotFoundError(
            f"Inventory file not found: {CSV_FILE}"
        )

    records = []

    with CSV_FILE.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            facility_name = row["facility_name"]
            product_name = row["product_name"]

            if facility_name not in facility_map:
                raise ValueError(
                    f"Unknown facility: {facility_name}"
                )

            if product_name not in product_map:
                raise ValueError(
                    f"Unknown product: {product_name}"
                )

            records.append(
                {
                    "facility_id": facility_map[facility_name],
                    "product_id": product_map[product_name],
                    "quantity_on_hand": int(
                        row["quantity_on_hand"]
                    ),
                    "reorder_point": int(
                        row["reorder_point"]
                    ),
                }
            )

    if len(records) != 100:
        raise ValueError(
            f"Expected 100 inventory records, "
            f"but found {len(records)}."
        )

    print(f"Prepared {len(records)} inventory records.")

    return records


# =========================================================
# INSERT INTO SUPABASE
# =========================================================

def insert_inventory(records):
    print("Inserting inventory records...")

    supabase.table("inventory").insert(records).execute()

    print(
        f"Successfully inserted {len(records)} inventory records."
    )


# =========================================================
# MAIN
# =========================================================

def main():
    print("Starting NorthMedFlow inventory loading...")

    facility_map, product_map = load_id_mappings()

    records = load_inventory_records(
        facility_map,
        product_map,
    )

    insert_inventory(records)

    print()
    print("Inventory loading completed successfully.")


if __name__ == "__main__":
    main()