"""
Moves NorthMedFlow's data forward to today (dynamic data - see live_data/daily.py).

Fills in every day missing since the latest usage date: real weather, synthetic usage,
stock changes, shipment arrivals, and the weekly shipment the optimizer plans. Safe to
run any number of times - it only adds days that are missing.

Run from the backend/ folder (venv activated), against the database in .env:
    python -m scripts.advance_days                  # catch up to today
    python -m scripts.advance_days --until 2026-06-30
    python -m scripts.advance_days --dry-run        # show what would happen, change nothing
    python -m scripts.advance_days --no-weather     # skip the ECCC download (offline)

The first run after the original 2025 data also cancels shipments still marked
planned / in transit from 2025 (see close_stale_shipments).
"""

import argparse
import time
from datetime import date, timedelta

from app.database import SessionLocal
from live_data.daily import UpdateInProgress, advance_until, latest_usage_date
from live_data.weather import fetch_real_weather


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--until", type=date.fromisoformat, default=date.today(),
                        help="last day to simulate (default: today)")
    parser.add_argument("--dry-run", action="store_true", help="report the days that would be added, change nothing")
    parser.add_argument("--no-weather", action="store_true", help="don't download real weather")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        latest = latest_usage_date(db)
        start = latest + timedelta(days=1)
        if start > args.until:
            print(f"Already up to date: data covers up to {latest}.")
            return
        days = (args.until - start).days + 1
        print(f"Data covers up to {latest}; adding {days} day(s): {start} to {args.until}.")
        if args.dry_run:
            print("Dry run - nothing changed.")
            return

        weather = [] if args.no_weather else fetch_real_weather(start, args.until)
        print(f"Fetched {len(weather)} real weather observations from Environment Canada.")

        started = time.time()

        def report(summary):
            line = (f"  {summary.day}: {summary.usage_rows} usage rows, {summary.stockouts} stockouts, "
                    f"{summary.shipments_arrived} shipments arrived, weather {summary.weather_rows}")
            if summary.shipments_planned:
                line += f", planned {summary.shipments_planned} shipments ({summary.units_planned} units)"
            print(line + f"  [{time.time() - started:.0f}s]")

        try:
            summaries = advance_until(db, args.until, weather, on_day=report)
        except UpdateInProgress as error:
            # Not a failure: another run is already bringing the data up to date.
            print(f"Skipped: {error}")
            return
        print(f"Done: {len(summaries)} day(s) added; data now covers up to {latest_usage_date(db)}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
