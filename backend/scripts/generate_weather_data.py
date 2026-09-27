import csv
import random
from datetime import datetime, timedelta
from pathlib import Path


RANDOM_SEED = 42
random.seed(RANDOM_SEED)

BASE_DIR = Path(__file__).resolve().parents[2]
OUTPUT_FILE = BASE_DIR / "data" / "synthetic_weather_observations.csv"


FACILITIES = {
    "Iqaluit": {
        "base_temperature": -8,
        "snow_probability": 0.65,
    },
    "Yellowknife": {
        "base_temperature": -5,
        "snow_probability": 0.55,
    },
    "Whitehorse": {
        "base_temperature": -3,
        "snow_probability": 0.50,
    },
    "Inuvik": {
        "base_temperature": -10,
        "snow_probability": 0.65,
    },
    "Churchill": {
        "base_temperature": -7,
        "snow_probability": 0.60,
    },
}


def seasonal_temperature(month):
    """Return a synthetic seasonal temperature adjustment."""

    seasonal_adjustments = {
        1: -15,
        2: -14,
        3: -8,
        4: 0,
        5: 8,
        6: 15,
        7: 18,
        8: 15,
        9: 8,
        10: 0,
        11: -8,
        12: -14,
    }

    return seasonal_adjustments[month]


def hourly_temperature_adjustment(hour):
    """Add a simple synthetic day/night temperature pattern."""

    hourly_adjustments = {
        0: -2.0,
        1: -2.2,
        2: -2.4,
        3: -2.5,
        4: -2.5,
        5: -2.3,
        6: -1.5,
        7: -0.5,
        8: 0.5,
        9: 1.5,
        10: 2.5,
        11: 3.0,
        12: 3.5,
        13: 3.5,
        14: 3.0,
        15: 2.5,
        16: 1.5,
        17: 0.5,
        18: -0.5,
        19: -1.0,
        20: -1.5,
        21: -1.8,
        22: -2.0,
        23: -2.0,
    }

    return hourly_adjustments[hour]


def generate_weather_data():
    """Generate synthetic hourly weather observations for 2025."""

    start_time = datetime(2025, 1, 1, 0, 0)
    end_time = datetime(2025, 12, 31, 23, 0)

    weather_rows = []

    current_time = start_time

    while current_time <= end_time:

        for facility, settings in FACILITIES.items():

            month = current_time.month
            hour = current_time.hour

            temperature = (
                settings["base_temperature"]
                + seasonal_temperature(month)
                + hourly_temperature_adjustment(hour)
                + random.gauss(0, 2.5)
            )

            # Snow is more likely during colder months.
            if month in [11, 12, 1, 2, 3, 4]:
                snow_probability = settings["snow_probability"]
            else:
                snow_probability = 0.05

            snowfall = 0

            if random.random() < snow_probability:
                snowfall = round(
                    random.uniform(0.1, 3.0),
                    1,
                )

            precipitation = round(
                random.uniform(0, 3)
                if random.random() < 0.20
                else 0,
                1,
            )

            wind_speed = round(
                max(0, random.gauss(20, 10)),
                1,
            )

            visibility = round(
                max(0.5, random.gauss(15, 5)),
                1,
            )

            # Poor visibility is more likely during stronger
            # precipitation or snowfall.
            if snowfall >= 2 or precipitation >= 2:
                visibility = round(
                    random.uniform(1, 8),
                    1,
                )

            weather_warning = None

            if snowfall >= 2.5:
                weather_warning = "Heavy snowfall"
            elif wind_speed >= 45:
                weather_warning = "High winds"
            elif visibility <= 2:
                weather_warning = "Low visibility"

            weather_rows.append(
                {
                    "location": facility,
                    "observed_at": current_time.isoformat(),
                    "temperature_c": round(
                        temperature,
                        1,
                    ),
                    "precipitation_mm": precipitation,
                    "snowfall_cm": snowfall,
                    "wind_speed_kmh": wind_speed,
                    "visibility_km": visibility,
                    "weather_warning": (
                        weather_warning or ""
                    ),
                    "source": "Synthetic weather data",
                }
            )

        current_time += timedelta(hours=1)

    return weather_rows


def save_weather_data(rows):
    """Save generated weather observations to CSV."""

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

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

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
        )

        writer.writeheader()
        writer.writerows(rows)


def main():
    weather_rows = generate_weather_data()

    save_weather_data(weather_rows)

    print("Hourly weather data generated successfully.")
    print(
        f"Weather records: {len(weather_rows)}"
    )
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()