import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

from sqlalchemy import text

from app.database import engine
from app.validation.weather import validate_weather_rows


BASE_DIR = Path(__file__).resolve().parents[2]
CSV_FILE = BASE_DIR / "data" / "real_weather_observations_structured.csv"

BACKUP_TABLE = "public.weather_observations_backup_20261112"
EXPECTED_BACKUP_RECORDS = 43800
EXPECTED_SYNTHETIC_RECORDS = 43800
EXPECTED_REAL_RECORDS = 5480
EXPECTED_RECORDS_PER_LOCATION = {
    "Iqaluit": 1096,
    "Yellowknife": 1096,
    "Whitehorse": 1096,
    "Inuvik": 1096,
    "Churchill": 1096,
}
BATCH_SIZE = 500


def load_weather_csv():
    with open(CSV_FILE, "r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def optional_float(value):
    if value is None or not value.strip():
        return None
    return float(value)


def convert_record(row):
    return {
        "location": row["location"],
        "observed_at": datetime.fromisoformat(
            row["observed_at"].replace("Z", "+00:00")
        ),
        "temperature_c": optional_float(row["temperature_c"]),
        "precipitation_mm": optional_float(row["precipitation_mm"]),
        "snowfall_cm": optional_float(row["snowfall_cm"]),
        "wind_speed_kmh": optional_float(row["wind_speed_kmh"]),
        "visibility_km": optional_float(row["visibility_km"]),
        "weather_warning": row["weather_warning"].strip() or None,
        "source": row["source"],
    }


def prepare_records(rows):
    if len(rows) != EXPECTED_REAL_RECORDS:
        raise ValueError(
            f"Expected {EXPECTED_REAL_RECORDS} records, found {len(rows)}."
        )

    problems = validate_weather_rows(rows)
    if problems:
        raise ValueError(
            f"Weather validation failed: {len(problems)} problems. "
            f"First problem: {problems[0]}"
        )

    keys = [(row["location"], row["observed_at"]) for row in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate location/timestamp records found.")

    counts = Counter(row["location"] for row in rows)

    if dict(counts) != EXPECTED_RECORDS_PER_LOCATION:
     raise ValueError(
        f"Unexpected record counts by location: {dict(counts)}"
    )

    print("Records by location:", dict(counts))

    return [convert_record(row) for row in rows]


def replace_weather_data(records):
    if engine is None:
        raise RuntimeError("DATABASE_URL is missing.")

    confirmation = input(
        "This will replace synthetic weather data. "
        "Type REPLACE to continue: "
    )

    if confirmation != "REPLACE":
        print("Cancelled. No database records were changed.")
        return

    with engine.begin() as connection:
        backup_count = connection.execute(
            text(f"SELECT COUNT(*) FROM {BACKUP_TABLE}")
        ).scalar_one()

        if backup_count != EXPECTED_BACKUP_RECORDS:
            raise ValueError(
                f"Backup check failed: found {backup_count} records."
            )

        synthetic_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM public.weather_observations
                WHERE source = 'Synthetic weather data'
            """)
        ).scalar_one()

        if synthetic_count != EXPECTED_SYNTHETIC_RECORDS:
            raise ValueError(
                f"Synthetic data check failed: found {synthetic_count}."
            )

        print("Backup and synthetic record counts verified.")

        connection.execute(
            text("""
                DELETE FROM public.weather_observations
                WHERE source = 'Synthetic weather data'
            """)
        )

        insert_statement = text("""
            INSERT INTO public.weather_observations (
                location,
                observed_at,
                temperature_c,
                precipitation_mm,
                snowfall_cm,
                wind_speed_kmh,
                visibility_km,
                weather_warning,
                source
            )
            VALUES (
                :location,
                :observed_at,
                :temperature_c,
                :precipitation_mm,
                :snowfall_cm,
                :wind_speed_kmh,
                :visibility_km,
                :weather_warning,
                :source
            )
        """)

        for start in range(0, len(records), BATCH_SIZE):
            batch = records[start:start + BATCH_SIZE]
            connection.execute(insert_statement, batch)
            print(
                f"Inserted {min(start + BATCH_SIZE, len(records))}"
                f"/{len(records)} real records"
            )

        final_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM public.weather_observations
                WHERE source =
                'Environment and Climate Change Canada (ECCC) Historical Climate Data'
            """)
        ).scalar_one()

        remaining_synthetic = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM public.weather_observations
                WHERE source = 'Synthetic weather data'
            """)
        ).scalar_one()

        if final_count != EXPECTED_REAL_RECORDS:
            raise ValueError(
                f"Final real record count incorrect: {final_count}."
            )

        if remaining_synthetic != 0:
            raise ValueError(
                f"Synthetic records remain: {remaining_synthetic}."
            )

        print("Final verification passed.")
        print("Real weather records:", final_count)
        print("Remaining synthetic records:", remaining_synthetic)

    print("Database transaction committed successfully.")


def main():
    rows = load_weather_csv()
    print("CSV records loaded:", len(rows))

    records = prepare_records(rows)
    print("All real weather records passed validation.")

    replace_weather_data(records)


if __name__ == "__main__":
    main()