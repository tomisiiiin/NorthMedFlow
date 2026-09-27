import pandas as pd
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

SHIPMENT_FILE = BASE_DIR / "data" / "synthetic_shipments.csv"
WEATHER_FILE = BASE_DIR / "data" / "synthetic_weather_observations.csv"
TRANSPORT_FILE = BASE_DIR / "data" / "synthetic_transport_conditions.csv"

OUTPUT_FILE = BASE_DIR / "data" / "transport_ml_dataset.csv"


def load_data():
    """Load shipment, weather, and transport data."""

    shipments = pd.read_csv(SHIPMENT_FILE)
    weather = pd.read_csv(WEATHER_FILE)
    transport = pd.read_csv(TRANSPORT_FILE)

    return shipments, weather, transport


def prepare_shipments(shipments):
    """Keep one row per unique shipment."""

    shipments = shipments.drop_duplicates(
        subset=["shipment_id"]
    ).copy()

    shipments["planned_departure"] = pd.to_datetime(
        shipments["planned_departure"]
    )

    return shipments


def prepare_weather(weather):
    """Prepare hourly weather observations."""

    weather["observed_at"] = pd.to_datetime(
        weather["observed_at"]
    )

    weather = weather.sort_values(
        ["location", "observed_at"]
    )

    return weather


def prepare_transport(transport):
    """Prepare transport conditions and create disruption target."""

    transport["scheduled_departure"] = pd.to_datetime(
        transport["scheduled_departure"]
    )

    transport["disruption_target"] = (
        transport["disruption_reason"]
        != "No disruption"
    ).astype(int)

    return transport


def create_dataset(shipments, weather, transport):
    """Match each shipment with the latest available weather."""

    dataset = shipments.merge(
        transport[
            [
                "shipment_id",
                "transport_mode",
                "disruption_target",
            ]
        ],
        on="shipment_id",
        how="inner",
    )

    dataset = dataset.rename(
        columns={
            "facility_name": "facility"
        }
    )

    weather = weather.rename(
        columns={
            "location": "facility"
        }
    )

    # Match each facility separately.
    # This avoids merge_asof sorting issues when multiple
    # facilities are present.

    matched_datasets = []

    for facility in dataset["facility"].unique():

        shipment_group = dataset[
            dataset["facility"] == facility
        ].copy()

        weather_group = weather[
            weather["facility"] == facility
        ].copy()

        shipment_group = shipment_group.sort_values(
            "planned_departure"
        )

        weather_group = weather_group.sort_values(
            "observed_at"
        )

        matched_group = pd.merge_asof(
            shipment_group,
            weather_group[
                [
                    "observed_at",
                    "temperature_c",
                    "precipitation_mm",
                    "snowfall_cm",
                    "wind_speed_kmh",
                    "visibility_km",
                    "weather_warning",
                ]
            ],
            left_on="planned_departure",
            right_on="observed_at",
            direction="backward",
        )

        matched_datasets.append(matched_group)

    dataset = pd.concat(
        matched_datasets,
        ignore_index=True,
    )

    dataset["month"] = (
        dataset["planned_departure"].dt.month
    )

    dataset = dataset[
        [
            "shipment_id",
            "facility",
            "planned_departure",
            "transport_mode",
            "month",
            "temperature_c",
            "precipitation_mm",
            "snowfall_cm",
            "wind_speed_kmh",
            "visibility_km",
            "weather_warning",
            "disruption_target",
        ]
    ]

    return dataset
    dataset = shipments.merge(
        transport[
            [
                "shipment_id",
                "transport_mode",
                "disruption_target",
            ]
        ],
        on="shipment_id",
        how="inner",
    )

    dataset = dataset.rename(
        columns={
            "facility_name": "facility"
        }
    )

    dataset = dataset.sort_values(
        ["facility", "planned_departure"]
    )

    weather = weather.rename(
        columns={
            "location": "facility"
        }
    )

    weather = weather.sort_values(
        ["facility", "observed_at"]
    )

    dataset = pd.merge_asof(
        dataset,
        weather[
            [
                "facility",
                "observed_at",
                "temperature_c",
                "precipitation_mm",
                "snowfall_cm",
                "wind_speed_kmh",
                "visibility_km",
                "weather_warning",
            ]
        ],
        left_on="planned_departure",
        right_on="observed_at",
        by="facility",
        direction="backward",
    )

    dataset["month"] = (
        dataset["planned_departure"].dt.month
    )

    dataset = dataset[
        [
            "shipment_id",
            "facility",
            "planned_departure",
            "transport_mode",
            "month",
            "temperature_c",
            "precipitation_mm",
            "snowfall_cm",
            "wind_speed_kmh",
            "visibility_km",
            "weather_warning",
            "disruption_target",
        ]
    ]

    return dataset


def save_dataset(dataset):
    """Save the final ML dataset."""

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    dataset.to_csv(
        OUTPUT_FILE,
        index=False,
    )


def main():
    shipments, weather, transport = load_data()

    shipments = prepare_shipments(shipments)
    weather = prepare_weather(weather)
    transport = prepare_transport(transport)

    dataset = create_dataset(
        shipments,
        weather,
        transport,
    )

    save_dataset(dataset)

    print("Transport ML dataset created successfully.")
    print(f"Rows: {len(dataset)}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()