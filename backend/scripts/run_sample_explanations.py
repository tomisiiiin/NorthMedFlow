"""
Runs the shipment optimizer on the hand-checkable sample scenario (SCRUM-46)
and prints the plain-language explanations for it (SCRUM-49).

Run from the backend/ folder (venv activated):
    python -m scripts.run_sample_explanations
"""

from optimization.explanations import explain_plan
from optimization.sample_data import SAMPLE_FACILITIES, SAMPLE_SUPPLIES
from optimization.solver import SolverSettings, optimize_shipments


def main():
    settings = SolverSettings()
    result = optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES, settings)
    report = explain_plan(result, SAMPLE_FACILITIES, SAMPLE_SUPPLIES, settings)

    print("FACILITY SUMMARIES\n")
    for summary in report.facility_summaries:
        print(f"  {summary.text}\n")

    print("RECOMMENDATIONS (most urgent first)\n")
    for explanation in report.explanations:
        rank = f"#{explanation.rank}" if explanation.rank else "--"
        print(f"{rank} [{explanation.status}] {explanation.recommendation}")
        for reason in explanation.reasons:
            print(f"    - ({reason.factor}) {reason.text}")
        for caveat in explanation.caveats:
            print(f"    ! {caveat}")
        print()


if __name__ == "__main__":
    main()
