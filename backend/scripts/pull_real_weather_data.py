"""
Pulls real historical daily weather data from Environment and Climate Change
Canada (ECCC) for the project's 5 communities, cleans it, and writes it out
matching the same schema generate_weather_data.py uses for the synthetic data
(see weather_observations table / synthetic_weather_observations.csv), so
either file can be loaded with the same kind of load script.

Source: Environment and Climate Change Canada, Historical Climate Data
(https://climate.weather.gc.ca/climate_data/daily_data_e.html), published
under the Open Government Licence - Canada.

Citation (for the report):
    Environment and Climate Change Canada. (2026). Historical Climate Data
    [Data set]. Government of Canada. Retrieved October 2026 from
    https://climate.weather.gc.ca/climate_data/daily_data_e.html

Why 3 years (2023-2025) and not just 1: a single year can't show a model
what a bad winter vs. a mild one looks like. 2026 is deliberately excluded
since it isn't a complete calendar year yet (would leave Nov/Dec missing).

Why these 5 stations: matched 1:1 against the facilities already seeded in
supabase/migrations/20260925161403_seed_base_data.sql, and cross-checked
against ECCC's own station inventory (not guessed) - see docs/build-log.md
for how each station ID was verified.

Communities, with province/territory (all 3 Northern territories are
represented, plus one non-territorial Northern community):
    Iqaluit      - Nunavut
    Yellowknife  - Northwest Territories
    Whitehorse   - Yukon
    Inuvik       - Northwest Territories
    Churchill    - Manitoba
"""

import csv
import time
import urllib.request
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "data" / "raw" / "eccc_weather"
OUTPUT_FILE = BASE_DIR / "data" / "real_weather_observations_2023_2025.csv"

YEARS = [2023, 2024, 2025]

# community name -> ECCC station ID (timeframe=2 means "daily" in their API)
#
# Note: Iqaluit, Whitehorse, and Inuvik each had an obvious first choice
# (the main airport "A" station), but those specific stations report
# precipitation as "Missing" for all 3 years - not a bug in this script,
# ECCC itself flags it 'M' (many Northern automated airport stations lack
# a working precip gauge, since gauges tend to ice over). Swapped each for
# a co-located station (same airport/town, verified against ECCC's station
# inventory by coordinates) that does report precipitation reliably.
STATIONS = {
    "Iqaluit": 42503,      # IQALUIT CLIMATE, Nunavut (IQALUIT A/52079 is missing precip)
    "Yellowknife": 51058,  # YELLOWKNIFE A, Northwest Territories
    "Whitehorse": 48168,   # WHITEHORSE AUTO, Yukon (WHITEHORSE A/50842 is missing precip)
    "Inuvik": 41883,       # INUVIK CLIMATE, Northwest Territories (INUVIK A/51477 is missing precip)
    "Churchill": 48969,    # CHURCHILL A, Manitoba
}

SOURCE_LABEL = "Environment and Climate Change Canada (ECCC) Historical Climate Data"

BULK_URL = (
    "https://climate.weather.gc.ca/climate_data/bulk_data_e.html"
    "?format=csv&stationID={station_id}&Year={year}&Month=1&Day=1"
    "&timeframe=2&submit=Download+Data"
)


def fetch_station_year(station_id: int, year: int) -> list[dict]:
    """Downloads one station-year of daily data from ECCC and returns raw CSV rows."""
    url = BULK_URL.format(station_id=station_id, year=year)

    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request) as response:
        text = response.read().decode("utf-8-sig")

    reader = csv.DictReader(text.splitlines())
    return list(reader)


def to_float_or_none(value: str):
    """ECCC leaves a cell blank for missing data - keep that as None (missing),
    never silently coerce it to 0, since 0 is a real, different value (e.g.
    0mm of precipitation is not the same claim as "we don't know")."""
    value = (value or "").strip()
    if value == "":
        return None
    return float(value)


def clean_row(raw_row: dict, community: str) -> dict:
    """Maps one raw ECCC row onto our weather_observations schema."""
    date = raw_row["Date/Time"]

    return {
        "location": community,
        "observed_at": f"{date}T00:00:00Z",
        "temperature_c": to_float_or_none(raw_row.get("Mean Temp (°C)")),
        "precipitation_mm": to_float_or_none(raw_row.get("Total Precip (mm)")),
        "snowfall_cm": to_float_or_none(raw_row.get("Total Snow (cm)")),
        # ECCC's daily file only reports max wind gust, not an average speed -
        # that's a real limitation of this dataset, not a bug in this script.
        "wind_speed_kmh": to_float_or_none(raw_row.get("Spd of Max Gust (km/h)")),
        # Visibility and weather warnings aren't part of ECCC's daily climate
        # product (only in hourly/forecast feeds) - left blank on purpose.
        "visibility_km": None,
        "weather_warning": None,
        "source": SOURCE_LABEL,
    }


def pull_and_clean() -> list[dict]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    all_rows = []
    missing_temp = 0
    missing_precip = 0

    for community, station_id in STATIONS.items():
        for year in YEARS:
            print(f"Pulling {community} ({station_id}), {year}...")
            raw_rows = fetch_station_year(station_id, year)

            # Cache the raw download for traceability - data/ is gitignored,
            # this is just so we can re-run cleaning without re-downloading.
            raw_path = RAW_DIR / f"{community.lower()}_{year}.csv"
            with open(raw_path, "w", newline="", encoding="utf-8") as raw_file:
                writer = csv.DictWriter(raw_file, fieldnames=raw_rows[0].keys())
                writer.writeheader()
                writer.writerows(raw_rows)

            for raw_row in raw_rows:
                cleaned = clean_row(raw_row, community)
                if cleaned["temperature_c"] is None:
                    missing_temp += 1
                if cleaned["precipitation_mm"] is None:
                    missing_precip += 1
                all_rows.append(cleaned)

            # Be polite to ECCC's server - small pause between requests.
            time.sleep(1)

    print()
    print(f"Total rows: {len(all_rows)}")
    print(f"Missing temperature: {missing_temp} ({missing_temp / len(all_rows):.1%})")
    print(f"Missing precipitation: {missing_precip} ({missing_precip / len(all_rows):.1%})")

    return all_rows


def save(rows: list[dict]):
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "location",
        "observed_at",
        "temperature_c",
        "precipitation_mm",
        "snowfall_cm",
        "wind_speed_kmh",
        "visibility_km",
        "weather_warning",
        "source",
    ]

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    rows = pull_and_clean()
    save(rows)
    print(f"\nSaved {len(rows)} rows to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
