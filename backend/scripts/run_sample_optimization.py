"""
Runs the first shipment optimization solver on the hand-checkable sample
scenario (SCRUM-46) and prints the plan.

Run from the backend/ folder (venv activated):
    python -m scripts.run_sample_optimization
"""

from optimization.sample_data import SAMPLE_FACILITIES, SAMPLE_SUPPLIES
from optimization.solver import optimize_shipments


def main():
    result = optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES)
    capacities = {f.facility: f.capacity_kg for f in SAMPLE_FACILITIES}

    print(f"Status: {result.status}\n")
    for facility in capacities:
        used = result.capacity_used_kg.get(facility, 0.0)
        print(f"{facility}  (capacity used {used:.1f} / {capacities[facility]:.1f} kg)")
        print(f"  {'Product':<16}{'Tier':<15}{'Units':>6}{'kg':>7}{'Stockout days':>17}")
        for a in result.allocations:
            if a.facility != facility:
                continue
            days = f"{a.stockout_days_before:.2f} -> {a.stockout_days_after:.2f}"
            print(f"  {a.product:<16}{a.criticality:<15}{a.quantity:>6}{a.weight_kg:>7.1f}{days:>17}")
        print()

    for item in result.excluded:
        print(f"Excluded: {item}")
    for note in result.notes:
        print(f"Note: {note}")


if __name__ == "__main__":
    main()
