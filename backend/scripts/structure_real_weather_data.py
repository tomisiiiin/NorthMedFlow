"""
Finalizes the real ECCC weather data (pulled by pull_real_weather_data.py,
already basically clean - see docs/build-log.md's 2026-10-09/10-10 entry)
into a version structured for Week 8's transport-disruption-risk feature
engineering to actually consume, rather than the raw pulled form.

What this adds, beyond what pull_real_weather_data.py already produces:
- A plain `date` column (date only, no time/timezone) - the source data is
  already one row per day, so observed_at's time-of-day component is
  always midnight and just adds noise when joining against shipment dates.
- has_wind_data / has_snowfall_data boolean flags - wind_speed_kmh and
  snowfall_cm have large, structural (not random) gaps (see
  app/validation/weather.py's FIELDS_WITH_KNOWN_GAPS and the build log for
  why), so a model built on this data needs an explicit way to know
  "this field is unreliable for this row" rather than silently treating a
  missing value as zero or imputing it as if it were normal sensor noise.

Run from the backend/ folder (venv activated):
    python -m scripts.structure_real_weather_data
Writes data/real_weather_observations_structured.csv.

Deliberately does NOT load this into the live weather_observations table -
the database currently only has synthetic weather data (confirmed while
building this: 43,800 rows, all source="Synthetic weather data"). Whether
to replace or supplement that with the real data is a decision Aditi
(database owner) should be in on, not something to do unilaterally here -
flagged in docs/build-log.md instead.
"""

from pathlib import Path

import pandas as pd

from app.validation.weather import validate_weather_rows

INPUT_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "real_weather_observations_2023_2025.csv"
)
OUTPUT_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "real_weather_observations_structured.csv"
)


def structure_real_weather_data():
    df = pd.read_csv(INPUT_PATH)

    problems = validate_weather_rows(df.to_dict("records"))
    if problems:
        raise ValueError(
            "Input data failed validation - fix the source data before "
            "structuring it:\n" + "\n".join(problems)
        )

    df["date"] = pd.to_datetime(df["observed_at"]).dt.date
    df["has_wind_data"] = df["wind_speed_kmh"].notna()
    df["has_snowfall_data"] = df["snowfall_cm"].notna()

    column_order = [
        "location",
        "date",
        "observed_at",
        "temperature_c",
        "precipitation_mm",
        "snowfall_cm",
        "has_snowfall_data",
        "wind_speed_kmh",
        "has_wind_data",
        "visibility_km",
        "weather_warning",
        "source",
    ]
    df = df[column_order]

    df.to_csv(OUTPUT_PATH, index=False)

    print(f"Structured {len(df)} rows across {df['location'].nunique()} locations.")
    print(f"  Date range: {df['date'].min()} to {df['date'].max()}")
    print(f"  Rows with usable wind data: {df['has_wind_data'].sum()} ({df['has_wind_data'].mean():.0%})")
    print(f"  Rows with usable snowfall data: {df['has_snowfall_data'].sum()} ({df['has_snowfall_data'].mean():.0%})")
    print(f"Saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    structure_real_weather_data()
