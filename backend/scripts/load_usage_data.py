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
    / "synthetic_usage_records.csv"
)

BATCH_SIZE = 500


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
# LOAD CSV
# =========================================================

def load_usage_records(facility_map, product_map):
    if not CSV_FILE.exists():
        raise FileNotFoundError(
            f"CSV file not found: {CSV_FILE}"
        )

    batch = []
    total_inserted = 0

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

            batch.append(
                {
                    "facility_id": facility_map[facility_name],
                    "product_id": product_map[product_name],
                    "usage_date": row["usage_date"],
                    "quantity_used": int(row["quantity_used"]),
                }
            )

            if len(batch) >= BATCH_SIZE:
                supabase.table("usage_records").insert(batch).execute()

                total_inserted += len(batch)

                print(
                    f"Inserted {total_inserted:,} records..."
                )

                batch = []

    # Insert any remaining records.
    if batch:
        supabase.table("usage_records").insert(batch).execute()

        total_inserted += len(batch)

        print(
            f"Inserted {total_inserted:,} records..."
        )

    return total_inserted


# =========================================================
# MAIN
# =========================================================

def main():
    print("Starting NorthMedFlow usage data loading...")

    facility_map, product_map = load_id_mappings()

    total_inserted = load_usage_records(
        facility_map,
        product_map,
    )

    print()
    print(
        f"Finished successfully. "
        f"Inserted {total_inserted:,} usage records."
    )


if __name__ == "__main__":
    main()