"""
Hand-checkable sample scenario for the first solver (SCRUM-46).

All values are SYNTHETIC and chosen so the answer can be worked out by hand.
Demand uncertainty is zero, so full target = protection target = demand x H.

Facility A - tight capacity (30 kg), H = 7 + 3 + 0 = 10 days
    IV Fluid Bags (vital):        target 4 x 10 = 40, stock 10 -> needs 30 units = 33.0 kg
    Gloves (essential):           target 5 x 10 = 50, stock 20 -> needs 30 units = 18.0 kg
    Bandages (non-essential):     target 3 x 10 = 30, stock 10 -> needs 20 units =  4.0 kg
    Needs 55 kg but only 30 kg fits. Vital goes first: floor(30 / 1.1) = 27 IV bags
    (29.7 kg). The 0.3 kg left can't fit a box of gloves (0.6 kg) but fits one
    pack of bandages (0.2 kg). Expected: IV 27, gloves 0, bandages 1.

Facility B - ample capacity (100 kg), H = 7 + 3 + 2 = 12 days (moderate weather risk)
    IV Fluid Bags:                target 2 x 12 = 24, stock 30 -> needs nothing
    Gloves:                       target 10 x 12 = 120, stock 50 -> needs 70 units = 42.0 kg
    Bandages:                     target 5 x 12 = 60, stock 20 -> needs 40 units =  8.0 kg
    Needs 50 kg, fits in 100 kg. Expected: IV 0, gloves 70, bandages 40.
"""

from optimization.solver import FacilityInput, SupplyInput

SAMPLE_FACILITIES = [
    FacilityInput(facility="Facility A", capacity_kg=30.0, lead_time_days=3, delay_buffer_days=0),
    FacilityInput(facility="Facility B", capacity_kg=100.0, lead_time_days=3, delay_buffer_days=2),
]

SAMPLE_SUPPLIES = [
    SupplyInput("Facility A", "IV Fluid Bags", "vital", daily_demand=4, stock_on_hand=10,
                unit_weight_kg=1.1, stockout_probability=0.9),
    SupplyInput("Facility A", "Gloves", "essential", daily_demand=5, stock_on_hand=20,
                unit_weight_kg=0.6, stockout_probability=0.5),
    SupplyInput("Facility A", "Bandages", "non_essential", daily_demand=3, stock_on_hand=10,
                unit_weight_kg=0.2, stockout_probability=0.1),
    SupplyInput("Facility B", "IV Fluid Bags", "vital", daily_demand=2, stock_on_hand=30,
                unit_weight_kg=1.1, stockout_probability=0.05),
    SupplyInput("Facility B", "Gloves", "essential", daily_demand=10, stock_on_hand=50,
                unit_weight_kg=0.6, stockout_probability=0.6),
    SupplyInput("Facility B", "Bandages", "non_essential", daily_demand=5, stock_on_hand=20,
                unit_weight_kg=0.2, stockout_probability=0.3),
]

# Expected units, worked out by hand in the docstring above.
EXPECTED_QUANTITIES = {
    ("Facility A", "IV Fluid Bags"): 27,
    ("Facility A", "Gloves"): 0,
    ("Facility A", "Bandages"): 1,
    ("Facility B", "IV Fluid Bags"): 0,
    ("Facility B", "Gloves"): 70,
    ("Facility B", "Bandages"): 40,
}
