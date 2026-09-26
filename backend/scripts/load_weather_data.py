import csv
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client


BASE_DIR = Path(__file__).resolve().parents[2]

CSV_FILE = BASE_DIR / "data" / "synthetic_weather_observations.csv"
ENV_FILE = BASE_DIR / ".env"


def load_environment():
    """Load Supabase credentials from .env."""
    load_dotenv(ENV_FILE)

    import os

    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_KEY")

    if not supabase_url or not supabase_key:
        raise ValueError(
            "SUPABASE_URL or SUPABASE_KEY is missing from .env"
        )

    return supabase_url, supabase_key


def load_weather_csv():
    """Load synthetic weather records from CSV."""
    with open(
        CSV_FILE,
        "r",
        newline="",
        encoding="utf-8",
    ) as file:
        return list(csv.DictReader(file))


def convert_record(row):
    """Convert a CSV row into a database record."""

    return {
        "location": row["location"],
        "observed_at": row["observed_at"],
        "temperature_c": float(row["temperature_c"]),
        "precipitation_mm": float(row["precipitation_mm"]),
        "snowfall_cm": float(row["snowfall_cm"]),
        "wind_speed_kmh": float(row["wind_speed_kmh"]),
        "visibility_km": float(row["visibility_km"]),
        "weather_warning": (
            row["weather_warning"]
            if row["weather_warning"]
            else None
        ),
        "source": row["source"],
    }


def insert_records(supabase, records):
    """Insert weather records in batches."""

    batch_size = 500

    for start in range(0, len(records), batch_size):
        batch = records[start:start + batch_size]

        supabase.table(
            "weather_observations"
        ).insert(batch).execute()

        print(
            f"Inserted {min(start + batch_size, len(records))}"
            f"/{len(records)} weather records"
        )


def main():
    supabase_url, supabase_key = load_environment()

    supabase = create_client(
        supabase_url,
        supabase_key,
    )

    rows = load_weather_csv()

    records = [
        convert_record(row)
        for row in rows
    ]

    print(f"Weather records loaded from CSV: {len(records)}")

    insert_records(
        supabase,
        records,
    )

    result = (
        supabase
        .table("weather_observations")
        .select("id", count="exact")
        .execute()
    )

    print(
        "Weather records currently in database:",
        result.count,
    )


if __name__ == "__main__":
    main()