
"""
Evaluates the weather-based transportation risk baseline against
synthetic shipment disruption and cancellation records.

This is descriptive exploratory evaluation only. Synthetic transport
outcomes were generated independently of actual weather observations
and must not be treated as real-world ground-truth labels.
"""

from pathlib import Path

import pandas as pd

from risk.transportation_features import (
    build_feature_row,
    assess_transportation_risk,
)

DATA_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "transport_ml_dataset.csv"
)


def evaluate_transportation_risk():
    data = pd.read_csv(DATA_PATH)

    risk_levels = []

    for _, row in data.iterrows():
        features = build_feature_row(
            {
                "location": row["facility"],
                "observed_at": row["observed_at"],
                "temperature_c": row["temperature_c"],
                "precipitation_mm": row["precipitation_mm"],
                "wind_speed_kmh": row["wind_speed_kmh"],
            }
        )

        assessment = assess_transportation_risk(features)
        risk_levels.append(assessment.risk_level)
    data["risk_level"] = risk_levels

    print(f"Total shipments evaluated: {len(data)}")

    print("\nWeather risk-level distribution:")
    print(data["risk_level"].value_counts(dropna=False).to_string())

    print("\nDisruption rates by weather risk level:")
    disruption_summary = data.groupby("risk_level").agg(
        shipments=("shipment_id", "count"),
        disruptions=("disruption_target", "sum"),
        disruption_rate=("disruption_target", "mean"),
    )
    disruption_summary["disruption_rate"] *= 100
    print(disruption_summary.to_string())

    print("\nCancellation rates by weather risk level:")
    cancellation_summary = data.groupby("risk_level").agg(
        shipments=("shipment_id", "count"),
        cancellations=("cancellation_target", "sum"),
        cancellation_rate=("cancellation_target", "mean"),
    )
    cancellation_summary["cancellation_rate"] *= 100
    print(cancellation_summary.to_string())

    print("\nIMPORTANT LIMITATION:")
    print(
        "Transport disruption and cancellation outcomes are synthetic "
        "and were generated independently of actual weather observations. "
        "These results are descriptive only and do not establish predictive "
        "accuracy or real-world weather-disruption relationships."
    )


if __name__ == "__main__":
    evaluate_transportation_risk()
