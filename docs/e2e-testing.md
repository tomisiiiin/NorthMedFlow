# End-to-End Manual Testing (V1)

Manual verification that the full V1 flow - synthetic data → `/priorities/` → Dashboard - actually
computes and displays what the formula in `scoring.py` says it should, not just that each piece
works in isolation. The automated suites (`testing.md`) already prove each layer individually
(the formula is unit-tested, the endpoint is tested with a `TestClient`, the Dashboard is
component-tested against mocked data); what they can't catch is a mismatch *between* layers - e.g.
the API returning the right numbers but the component rendering the wrong field, or a join bug
that only shows up against real seeded data. This is a manual, scripted check specifically for
that gap.

## Procedure

1. **Pull the live API response directly** - `GET /priorities/` (either in the browser, or via
   `/docs`'s "Try it out", or `curl`). This is the same endpoint `frontend/src/api/client.js`
   calls, so it's the ground truth the Dashboard is supposed to render unmodified.
2. **Pick a few rows across all three criticality tiers** (vital / essential / non_essential) -
   checking only one tier can hide a bug that only affects how `criticality` feeds into the
   formula (e.g. a bad fallback for an unrecognized value).
3. **Recompute the formula by hand** for each picked row, using `scoring.py`'s actual logic:
   - `days_remaining = quantity_on_hand / average_daily_usage`
   - `buffer_days = days_remaining - delivery_time_days`
   - `priority_score = (CRITICALITY_WEIGHTS[criticality] * 10) - buffer_days`
     (weights: vital = 3, essential = 2, non_essential = 1)
   Compare against the `days_remaining` / `buffer_days` / `priority_score` the API returned.
4. **Confirm the Dashboard renders the same values** - either visually in the browser, or (when a
   browser isn't available for the run) by reading `DashboardView.jsx` to confirm it renders
   `item.community` / `item.product_name` / `item.quantity_on_hand` / `item.days_remaining` /
   `item.delivery_time_days` / `item.priority_score` / `item.priority_rank` directly from the API
   response with no transformation beyond `.toFixed(1)` formatting - i.e. there is no code path
   between step 1's data and the screen that could silently diverge from it.

## Test log

| Date | Run by | What was checked | Result |
|---|---|---|---|
| 2026-11-01 | Tomisin (in-browser) | One dashboard row (Iqaluit / N95 Respirators, vital) cross-checked against `/priorities/` JSON for the same row, then the formula recomputed by hand. | Pass - dashboard, API, and hand-calculated values all matched. |
| 2026-11-02 | Tomisin (API + code review, no browser available this run) | Confirmed `DashboardView.jsx` renders `community` / `product_name` / `quantity_on_hand` / `days_remaining` / `delivery_time_days` / `priority_score` / `priority_rank` straight from the API response with no transformation beyond `.toFixed(1)` - so checking the API output below against the formula stands in for a visual browser check. Pulled the full live `/priorities/` response: 99 rows, all scored, no unscored records at the time of this run. | Pass - confirmed no divergence point exists between API and Dashboard render. |
| 2026-11-02 | Tomisin | **vital** - Iqaluit Community Health Centre (Synthetic) / N95 Respirators (PPE). API: qty_on_hand=212, reorder_point=53, average_daily_usage=5.298630136986302, delivery_time_days=10.75, rank=1.<br>Hand-calc: `days_remaining = 212 / 5.298630136986302 = 40.01034126163392`<br>`buffer_days = 40.01034126163392 - 10.75 = 29.26034126163392`<br>`priority_score = (3 * 10) - 29.26034126163392 = 0.7396587383660815` | Pass - every intermediate value (`days_remaining`, `buffer_days`, `priority_score`) matched the API response to full floating-point precision, not just rounded. |
| 2026-11-02 | Tomisin | **vital** - Churchill Community Health Centre (Synthetic) / IV Fluid Bags (IV Supplies). API: qty_on_hand=275, reorder_point=69, average_daily_usage=6.873972602739726, delivery_time_days=9.652777777777779, rank=2.<br>Hand-calc: `days_remaining = 275 / 6.873972602739726 = 40.00597847748107`<br>`buffer_days = 40.00597847748107 - 9.652777777777779 = 30.353200699703294`<br>`priority_score = (3 * 10) - 30.353200699703294 = -0.3532006997032937` | Pass - every intermediate value matched the API response to full precision. Also confirms a negative score (buffer exceeds the criticality weight) still ranks correctly - rank 2, just behind the Iqaluit row above. |
| 2026-11-02 | Tomisin | **essential** - Whitehorse Community Health Centre (Synthetic) / Specimen Collection Tubes (Laboratory Supplies). API: qty_on_hand=245, reorder_point=62, average_daily_usage=6.123287671232877, delivery_time_days=9.104166666666666, rank=31.<br>Hand-calc: `days_remaining = 245 / 6.123287671232877 = 40.01118568232662`<br>`buffer_days = 40.01118568232662 - 9.104166666666666 = 30.907019015659955`<br>`priority_score = (2 * 10) - 30.907019015659955 = -10.907019015659955` | Pass - every intermediate value matched the API response to full precision. |
| 2026-11-02 | Tomisin | **essential** - Yellowknife Community Health Centre (Synthetic) / Surgical Masks (PPE). API: qty_on_hand=703, reorder_point=176, average_daily_usage=17.556164383561644, delivery_time_days=9.033333333333335, rank=32.<br>Hand-calc: `days_remaining = 703 / 17.556164383561644 = 40.042915106117356`<br>`buffer_days = 40.042915106117356 - 9.033333333333335 = 31.00958177278402`<br>`priority_score = (2 * 10) - 31.00958177278402 = -11.00958177278402` | Pass - every intermediate value matched the API response to full precision. Highest `average_daily_usage` of any row sampled in this run (17.56/day) - confirms the formula handles a high-volume product the same way as a low-volume one. |
| 2026-11-02 | Tomisin | **non_essential** - Yellowknife Community Health Centre (Synthetic) / Medical Tape (Wound Care). API: qty_on_hand=184, reorder_point=46, average_daily_usage=4.580821917808219, delivery_time_days=8.579166666666666, rank=81.<br>Hand-calc: `days_remaining = 184 / 4.580821917808219 = 40.16746411483254`<br>`buffer_days = 40.16746411483254 - 8.579166666666666 = 31.588297448165875`<br>`priority_score = (1 * 10) - 31.588297448165875 = -21.588297448165875` | Pass - every intermediate value matched the API response to full precision. |
| 2026-11-02 | Tomisin | **non_essential** - Inuvik Community Health Centre (Synthetic) / Adhesive Bandages (Wound Care). API: qty_on_hand=196, reorder_point=49, average_daily_usage=4.876712328767123, delivery_time_days=8.241666666666665, rank=83.<br>Hand-calc: `days_remaining = 196 / 4.876712328767123 = 40.19101123595506`<br>`buffer_days = 40.19101123595506 - 8.241666666666665 = 31.949344569288392`<br>`priority_score = (1 * 10) - 31.949344569288392 = -21.949344569288392` | Pass - every intermediate value matched the API response to full precision. |
| 2026-11-02 | Tomisin | Ranking order sanity check across all 7 rows above, spanning 5 different communities (Iqaluit, Churchill, Whitehorse, Yellowknife, Inuvik). | Pass - vital rows ranked 1-2, essential rows ranked 31-32, non_essential rows ranked 81 and 83, consistent with criticality weighting (vital > essential > non_essential) at similar buffer_days. |

<!-- Add a row per manual E2E run. Note the date, who ran it, which rows/scenarios were checked,
and whether it passed - that's what makes this evidence instead of just "we tried it once". -->
