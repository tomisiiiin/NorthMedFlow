"""
Real daily weather for the dynamic data, from Environment and Climate Change Canada.

Reuses the station list, download and cleaning code of scripts/pull_real_weather_data.py,
which loaded the 2023-2025 history, so new rows look exactly like the existing ones.
ECCC publishes each day's observation a day or so later; a day it hasn't published yet
simply has no row, and the system treats that community's transport risk as unknown,
exactly as it already does for missing weather.
"""

from datetime import date

from scripts.pull_real_weather_data import STATIONS, clean_row, fetch_station_year


def fetch_real_weather(start: date, end: date, fetch=fetch_station_year) -> list[dict]:
    """
    Cleaned weather_observations rows for every community from start to end (inclusive).
    Days without a temperature reading are skipped (ECCC lists future/unpublished days
    with empty values). A station that can't be reached is skipped, not fatal.
    """
    rows = []
    for community, station_id in STATIONS.items():
        for year in range(start.year, end.year + 1):
            try:
                raw_rows = fetch(station_id, year)
            except Exception:  # network or ECCC outage: that community just has no new weather
                continue
            for raw in raw_rows:
                day = date.fromisoformat(raw["Date/Time"])
                if not start <= day <= end:
                    continue
                cleaned = clean_row(raw, community)
                if cleaned["temperature_c"] is None and cleaned["precipitation_mm"] is None:
                    continue
                rows.append(cleaned)
    return rows
