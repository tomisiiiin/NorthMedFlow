# What-If Disruption Scenarios (SCRUM-52)

**Status:** implemented · **Ticket:** SCRUM-52 · **Implements:** the four scenarios named in the Jira
description, plus a compound (two-at-once) option

The Jira ticket asks for a what-if simulator covering "representative scenarios such as severe
weather, reduced transportation capacity, delayed deliveries, or restricted routes," without
specifying exactly which ones or why. This doc is the short paper trail for how we picked the
four we built (plus one compound option), instead of inventing scenarios from scratch or trying
to cover everything a disruption could possibly mean.

## 1. What we checked before deciding

Not a literature review, just enough to ground the scope in real practice rather than guesswork:

- **General supply-chain risk taxonomies** (e.g. Singhal's classification referenced in SCOR-based
  risk-identification literature) split disruption by *cause*: natural disaster, accident,
  intentional, global crisis. Useful for confirming these are genuinely different failure
  modes, not restrictive enough on its own to pick four specific ones.
- **Northern Canada reporting on ice-road logistics** (CBC, Environmental Health News coverage of
  Manitoba/Ontario winter roads) shows these four failure modes happening independently in real
  life: a road can be passable but slower (delay), open but smaller-capacity (fewer flights or
  truck runs), or gone entirely (washout, early thaw) - and a bad winter is often the upstream
  *cause* of more than one of those at once, not identical to any single one.
- **Real scenario-planning software** (Kinaxis's "digital twin" what-if sandbox) works the same
  shape we built: perturb one input, rerun, compare before and after. Confirms this is the right
  level of complexity for a what-if tool, not a reason to build anything fancier.

## 2. The four scenarios, mapped to existing solver inputs

No new solver mechanics. Every scenario is a different value for a field `optimize_shipments`
already reads - see `optimization/whatif.py`.

| Scenario | What it changes | Why this, not something more complex |
|---|---|---|
| **Severe weather** | Forces `transport_risk_level="high"` for the facility, which sets the same 5-day delay buffer the real weather-driven path already uses | Reuses the exact mechanism `optimization/inputs.py` already has for real weather; "what if the forecast were worse" is a direct question about an input that already exists |
| **Reduced transportation capacity** | Scales `capacity_kg` down by a chosen percent (25/50/75% presets in the UI) | Matches the real seasonal sealift/ice-road capacity crunch pattern in the sources above |
| **Delayed delivery** | Adds N days to `lead_time_days`, independent of weather | Covers a carrier or mechanical delay that isn't weather-caused - a genuinely different cause from the weather scenario above, even though both end up extending how long a shipment has to last |
| **Restricted route** | Sets `capacity_kg` to `None`, the same thing the solver already treats as "no capacity recorded" | Answers the ticket's own framing directly: nothing can ship there this cycle, is the facility out of stock until the next delivery? Reuses the solver's existing exclusion path and message rather than inventing a new one |

**Compound scenario:** the API accepts up to two disruptions in one request, applied to the same
or different facilities. This matches the real pattern in the northern-logistics sources (bad
weather *and* a smaller aircraft at once) and costs nothing new to build once the four above
exist - it's just allowing the request to carry more than one perturbation.

## 3. What we found but deliberately did not build here

**Cold-chain/storage failure** (a facility's existing stock destroyed by a power or fridge
outage) and **demand surge** (a mass-casualty event spiking demand at one facility) are both
real, well-documented risks - a widely cited example is a single clinic losing roughly $1.5M in
vaccines to one broken fridge (WEF). Both would be easy to build with the same mechanism as the
four above (zero out `stock_on_hand`, inflate `daily_demand`). They are left out of this ticket
not because they're hard, but because they aren't **transportation** disruptions, which is what
SCRUM-52 specifically asks for. Including them here would be scope creep dressed up as thoroughness.
Worth their own future ticket.

## 4. Real future work, not buildable without new mechanics

Two more ideas came up that are genuinely out of reach without new backend work, not just a
config change:

- **Cascading multi-facility failure** - whether disrupting one facility's supply changes what
  other facilities need, which the solver doesn't model at all today (each facility's allocation
  is independent).
- **Probabilistic (Monte Carlo) scenario sampling** - running a disruption many times under
  randomized conditions and showing a distribution of outcomes, rather than one before/after
  comparison. Worth noting SCRUM-53's `simulation/` harness already has adjacent
  repeated-seed-evaluation infrastructure, so this would be an extension of that, not a rebuild,
  if someone picks it up later.
