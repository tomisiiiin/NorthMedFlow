# Shipment Optimization Formulation (SCRUM-45)

**Status:** draft for team review · **Ticket:** SCRUM-45 · **Implements in:** SCRUM-46 (first solver), SCRUM-48 (full engine)

The optimizer decides **how many units of each product to put on each facility's next weekly shipment** when cargo
capacity is limited. It follows a *predict-then-optimize* design: the demand forecast, the XGBoost stockout-risk
classifier and the transportation-risk model produce the inputs, and the optimizer turns them into a shipment plan.

Its priorities, in strict order:

1. Prevent real stockouts of **vital** supplies, protecting the highest-risk items most.
2. Then prevent real stockouts of **essential** supplies, then **non-essential** ones.
3. Use any capacity left to rebuild safety stock.

---

## 1. Pipeline

```mermaid
flowchart LR
    DB[(Database<br/>inventory, usage,<br/>shipments, weights,<br/>capacities)] --> F[Demand forecast<br/>7-day moving average]
    DB --> C[Stockout-risk classifier<br/>XGBoost]
    W[(Real ECCC<br/>weather)] --> T[Transport-risk model<br/>rule-based]
    F -->|d, SS| O[Optimizer<br/>staged MILP, PuLP + CBC]
    C -->|π| O
    T -->|delay buffer B| O
    DB -->|I, L, u, C, criticality| O
    O --> R[Shipment plan<br/>x per facility and product]
    R --> E[Explanation generator<br/>SCRUM-49]
```

The V1 rule-based priority score is **not** an input. It is the comparison baseline in the evaluation (SCRUM-53).

---

## 2. Sets and indices

| Symbol | Meaning |
|---|---|
| f ∈ F | Facilities (5 communities) |
| p ∈ P | Medical products (20) |
| k ∈ {vital, essential, non_essential} | Criticality tier; P_k = products in tier k |

Only pairs with positive forecast demand (d > 0) enter the model; a product nobody uses needs no shipment.

---

## 3. Inputs

| Symbol | Meaning | Unit | Produced by | Fallback if missing |
|---|---|---|---|---|
| d(f,p) | Forecast daily demand | units/day | `predict_demand` (7-day moving average) | All-time average daily usage (as V1 uses); no usage at all → pair excluded |
| σ(f,p) | Demand uncertainty | units/day | Std. dev. of one-step-ahead moving-average forecast errors, last 28 days | Std. dev. of daily usage, last 28 days; < 14 days of history → σ = 0, flagged |
| I(f,p) | Stock on hand | units | `inventory.quantity_on_hand` | Pair excluded and reported: cannot plan without a stock count |
| π(f,p) | Stockout probability | 0–1 | `predict_stockout_risk` (XGBoost) | π = 0 (neutral weight), flagged in the output |
| L(f) | Normal transit time | days | Mean of `actual_arrival − planned_departure` over delivered shipments to f | Mean over all facilities |
| B(f) | Weather delay buffer | days | Transport-risk level: low 0, moderate 2, high 5, unknown 2 | Treated as unknown (2 days) |
| R | Review period (time to the next shipment) | days | Constant: 7 (weekly shipments) | — |
| criticality(p) | VEN class | — | `medical_products.criticality` | Column is NOT NULL (default essential) |
| u(p) | Unit shipping weight | kg/unit | `medical_products.unit_weight_kg` (synthetic) | Column is NOT NULL |
| C(f) | Weekly cargo capacity | kg | `facilities.weekly_shipment_capacity_kg` (synthetic) | Facility skipped and reported |
| C_total | Shared fleet capacity (optional) | kg | Scenario parameter | Constraint omitted |
| α | Weight on ML risk | — | Constant: 1 (0 for the ablation in SCRUM-53) | — |

The B(f) values are provisional heuristics, consistent with the transport-risk model's documented status.

---

## 4. Derived quantities

**Coverage period.** A shipment sent now must last until the *following* shipment arrives, which is one review period
plus transit plus any weather delay:

$$H_f = R + L_f + B_f$$

**Protection target** (stock needed to avoid running out before the next resupply):

$$D_{f,p} = d_{f,p} \, H_f$$

**Safety stock**, with the service level set by criticality:

$$SS_{f,p} = z_{k(p)} \, \sigma_{f,p} \sqrt{H_f}, \qquad z_{\text{vital}} = 1.65,\; z_{\text{essential}} = 1.28,\; z_{\text{non\_essential}} = 0.84$$

These z values correspond to roughly 95%, 90% and 80% cycle service levels.

**Update (after the SCRUM-53 evaluation): learned safety stock.** On held-out data the formula above delivered far
less than its nominal service level (about 75-78% coverage for vital items against 95%), because demand is not normal
and stationary. Safety stock is now learned directly when an item has at least 28 days of history:

$$SS_{f,p} = \max\left(0,\; Q_{q_{k(p)}}\!\left(\textstyle\sum_{\text{next } H_f \text{ days}} \text{demand}\right) - d_{f,p} H_f\right), \qquad q_{\text{vital}} = 0.95,\; q_{\text{essential}} = 0.90,\; q_{\text{non\_essential}} = 0.80$$

where Q is a conformally calibrated XGBoost quantile model (`forecasting/quantile.py`). The service levels are the same
ones the z values stood for; the model just meets them. Items with less history keep the z formula above.

**Full target** (protection plus safety stock):

$$T_{f,p} = D_{f,p} + SS_{f,p}$$

---

## 5. Decision and auxiliary variables

| Variable | Domain | Meaning |
|---|---|---|
| x(f,p) | integer, 0 ≤ x ≤ max(0, ⌈T − I⌉) | Units shipped. The upper bound stops shipping beyond the target |
| o(f,p) | ≥ 0 | Stockout shortfall in units: demand during H that stock will not cover |
| t(f,p) | ≥ 0 | Total shortfall below the full target T, in units |
| M_k | ≥ 0 | Worst risk-weighted stockout-days within tier k |

Shortfalls are converted to **days** by dividing by d, so items with different units (a box of gloves, a bag of IV
fluid) are compared on the same scale: days without stock.

---

## 6. Constraints

$$o_{f,p} \ge D_{f,p} - I_{f,p} - x_{f,p} \qquad \forall f,p$$

$$t_{f,p} \ge T_{f,p} - I_{f,p} - x_{f,p} \qquad \forall f,p$$

$$\sum_{p} u_p \, x_{f,p} \le C_f \qquad \forall f$$

$$\sum_{f,p} u_p \, x_{f,p} \le C_{\text{total}} \qquad \text{(optional, shared fleet scenario)}$$

$$M_k \ge (1 + \alpha \, \pi_{f,p}) \, \frac{o_{f,p}}{d_{f,p}} \qquad \forall f, \; p \in P_k$$

---

## 7. Objective: five stages, solved in order

Each stage is solved, its optimal value is locked as a constraint (objective ≤ optimum + 10⁻⁶), and the next stage
is solved on top of it. This is lexicographic (preemptive) optimization: a later stage can never undo an earlier one.

**Stages 1–3, one per tier (vital, then essential, then non-essential):**

$$\min \; M_k + \varepsilon \sum_{f} \sum_{p \in P_k} (1 + \alpha \, \pi_{f,p}) \, \frac{o_{f,p}}{d_{f,p}}, \qquad \varepsilon = 10^{-3}$$

The first term minimizes the **worst** risk-weighted stockout within the tier, so capacity is spread rather than
leaving one vital item badly short. The small second term then uses any remaining slack to reduce total stockout-days.

**Stage 1b, vital safety stock (added after the SCRUM-53 evaluation), solved between the vital and essential stages:**

$$\min \; M^{SS}_{vital} + \varepsilon \sum_{f} \sum_{p \in P_{vital}} (1 + \alpha \, \pi_{f,p}) \, \frac{t_{f,p}}{d_{f,p}}$$

Same min-max form as stage 1, but on t (shortfall below the full target, including safety stock) instead of o. So the
order is: vital expected demand, then vital safety stock, then essential and non-essential expected demand, then
everyone else's safety stock. `SolverSettings(protect_vital_safety_stock=False)` restores the original four-stage
order.

Why it was added: the policy evaluation (`docs/policy-evaluation.md`) found that with the original order, vital safety
stock only came in stage 4, after the lower tiers' expected demand. Under tight capacity it was the first thing given
up, so vital items ran out whenever demand came in above the forecast, and a classical base-stock policy (which
fills vital safety stock first) had fewer vital stockout-days than the optimizer in every tight-capacity setting.

**Stage 4, safety stock with leftover capacity:**

$$\min \; \sum_{f,p} c_{k(p)} \, (1 + \alpha \, \pi_{f,p}) \, \frac{t_{f,p}}{d_{f,p}}, \qquad c = 3, 2, 1 \text{ for vital, essential, non-essential}$$

**Where the ML enters:** d (forecast) sets every target; π (XGBoost) decides which items in a tier are protected most
when capacity is short; B (transport risk) lengthens the coverage period for communities facing bad weather.

---

## 8. Why this design (decisions taken during formulation)

The first draft used a single weighted sum, min Σ c (1 + π) s. A scratch solve on a four-product example exposed two
problems, and the design above fixes both.

| Problem found | Evidence (scratch solve) | Fix |
|---|---|---|
| A light, slow-moving non-essential item beat a vital one. A weighted sum rewards shortage-days removed *per kilogram*, which can outweigh the criticality weight | At 60 kg capacity, bandages (non-essential, 0.2 kg) were fully stocked while IV fluid bags (vital) stayed 7.1 days below target | Strict tiers via staged optimization (Section 7) |
| The ML risk weight changed no decision. Within a tier the per-kilogram effect dominated the 1–2× range of (1 + π) | Same allocation with α = 1 and α = 0 | Minimize the worst risk-weighted stockout per tier, so π decides who is protected most |
| Shortfall in units mixed incomparable products | One unit of gloves weighted the same as one IV bag | Shortfall measured in days of demand (divide by d) |
| Coverage ignored the wait for the next shipment | V1 uses transit time only | H = R + L + B |
| Nothing stopped over-shipping once targets were met | Unbounded x | Upper bound x ≤ ⌈T − I⌉ |
| (Found in the SCRUM-53 evaluation) Vital safety stock came after lower tiers' expected demand, so tight capacity squeezed it out first | A classical base-stock policy had fewer vital stockout-days in all 6 tight-capacity settings (e.g. 127 vs 264) | Stage 1b: vital safety stock before the essential tier |

---

## 9. Worked example (expected results for the SCRUM-46 solver tests)

One facility, H = 15 days (R = 7, L = 6, B = 2), α = 1:

| Product | Tier | d | I | σ | π | u (kg) |
|---|---|---|---|---|---|---|
| IV Fluid Bags | vital | 8 | 40 | 2.5 | 0.85 | 1.1 |
| N95 Respirators | vital | 5 | 30 | 1.5 | 0.20 | 0.4 |
| Gloves | essential | 20 | 60 | 5.0 | 0.40 | 0.6 |
| Bandages | non-essential | 6 | 10 | 1.5 | 0.10 | 0.2 |

Stockout-days after the solve:

| Capacity | IV Fluid Bags | N95 | Gloves | Bandages |
|---|---|---|---|---|
| 1000 kg | 0.0 | 0.0 | 0.0 | 0.0 |
| 120 kg | 0.0 | 0.0 | 10.8 | 13.2 |
| 60 kg, α = 1 | 3.9 | 6.0 | 12.0 | 13.3 |
| 60 kg, α = 0 (ablation) | 4.4 | 3.8 | 12.0 | 13.3 |

What the tests should assert: at ample capacity every target is met; when capacity is tight, vital stockout-days are
reduced before any essential or non-essential capacity is used; with α = 1 the higher-risk IV bags end with fewer
stockout-days than with α = 0; total shipped weight never exceeds capacity.

---

## 10. Properties

- **Always feasible for valid inputs.** x = 0 satisfies every constraint (shortfall variables absorb the gap), so
  "infeasible" can only mean invalid input: negative capacity, negative stock, or d ≤ 0 inside the model. The solver
  rejects these with a clear error before solving.
- **Small.** About 100 integer variables and four solves; CBC solves each in well under a second. Without C_total the
  problem separates by facility and can be solved per facility.
- **Reproducible.** Same inputs give the same plan (CBC is deterministic for a fixed problem).
- **Explainable.** Every number the explanation generator needs (d, H, B, π, o, t) is an input or a variable value.

---

## 11. Synthetic data added for this ticket

Migration `supabase/migrations/20261112190000_add_optimization_inputs.sql` adds:

- `medical_products.unit_weight_kg` + `unit_weight_is_synthetic` (default true), with an estimated weight per stocked
  unit (for example, 0.6 kg per box of 100 gloves, 1.1 kg per 1 L IV bag).
- `facilities.weekly_shipment_capacity_kg` + `capacity_is_synthetic` (default true).

**Capacity sizing.** Expected daily demand weight = Σ baseline usage × unit weight × facility multiplier × 1.065
(the average of the generator's seasonal, weekday and event factors). Capacity = 1.10 × expected weekly demand weight,
rounded to 25 kg: Iqaluit 950, Yellowknife 1050, Whitehorse 1100, Inuvik 725, Churchill 775 kg. That covers average
demand but not a backlog or a spike, so capacity binds exactly when prioritization matters. Evaluation scenarios
scale it (for example 80% and 60%).

The ORM models in `backend/app/models/__init__.py` include the new columns with defaults, so existing tests and
seeding code need no changes.

---

## 12. Assumptions and limitations

- One decision cycle at a time (the next weekly shipment); multi-week planning is out of scope.
- Weights and capacities are synthetic; real carrier allocations would replace them without code changes.
- B(f) values and z values are provisional and should be included in a sensitivity analysis.
- π comes from a classifier trained on a label derived from the same buffer rule (see Progress Report 2, Section 2.2);
  its benefit inside the optimizer is an empirical question for the SCRUM-53 ablation (α = 1 vs α = 0), not assumed.
- Within a tier, the worst-case objective favours equal protection; a facility-level fairness rule is not modelled
  because capacity is per facility.

---

## 13. Implementation (SCRUM-46)

- Solver: `backend/optimization/solver.py`, function `optimize_shipments(facilities, supplies, settings)`. It takes
  plain dataclass inputs, so it can be tested without a database.
- PuLP is pinned to **2.9.0** in `requirements.txt`. PuLP 4.x changed its variable API
  (`LpVariable(..., cat=...)` no longer works).
- Each stage is solved with CBC (`gapRel=0`, so integer solutions are proven optimal), then locked with
  objective ≤ optimum + 10⁻⁶ × max(1, |optimum|) before the next stage.
- Reported shortfalls are recomputed from the rounded integer quantities, so they always match what ships.
- Invalid inputs raise `OptimizationInputError` with a message naming the facility, product and field. Missing
  values follow the fallbacks in section 3 and are listed in the result's `excluded` and `notes`.
- Sample scenario: `backend/optimization/sample_data.py` (expected answer worked out by hand in its docstring);
  run it with `python -m scripts.run_sample_optimization`. Tests: `backend/app/tests/test_optimization.py`.

---

## 14. Team review

- [ ] R = 7 days (weekly shipment) agreed
- [ ] Delay buffers (0 / 2 / 5 / 2 days) agreed
- [ ] Service-level z values (1.65 / 1.28 / 0.84) agreed
- [ ] Staged objective (tiers, worst case, then safety stock) agreed
- [ ] Synthetic weights and capacities reviewed
- [ ] Reviewed by Aditi Sharma
- [ ] Reviewed by Olaiya Oluwatomisin
