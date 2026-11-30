import { useEffect, useState } from 'react'
import { fetchCommunities, fetchWhatIf } from '../api/client'
import PageHeader from '../components/PageHeader'
import ShipmentReport from '../components/ShipmentReport'
import { shipmentStatusMeta } from '../lib/shipmentStatus'
import { usePrinting } from '../lib/usePrinting'

const SCENARIO_TYPES = [
  {
    value: 'severe_weather',
    label: 'Severe weather',
    description:
      'Forces transport risk to high for this facility, the kind of ice road failure or blocked sealift that has ' +
      'forced real emergency airlifts in Nunavut when scheduled resupply fell through.',
    needsMagnitude: false,
  },
  {
    value: 'reduced_capacity',
    label: 'Reduced transportation capacity',
    description: 'Scales this facility’s weekly shipment capacity down by a chosen percent.',
    needsMagnitude: 'percent',
  },
  {
    value: 'delayed_delivery',
    label: 'Delayed delivery',
    description: 'Adds extra days to this facility’s normal delivery time, unrelated to weather.',
    needsMagnitude: 'days',
  },
  {
    value: 'restricted_route',
    label: 'Restricted route',
    description: 'Nothing can ship to this facility this cycle at all.',
    needsMagnitude: false,
  },
]

const CAPACITY_PRESETS = [25, 50, 75]
const MAX_DISRUPTIONS = 2

function scenarioMeta(type) {
  return SCENARIO_TYPES.find((s) => s.value === type)
}

function emptyDisruption() {
  return { scenario_type: 'severe_weather', facility_id: '', magnitude: null }
}

function keyFor(item) {
  return `${item.facility_id}-${item.product_id}`
}

function describeScenario(disruptionsApplied, facilities) {
  const nameById = new Map(facilities.map((f) => [f.id, f.name]))
  return disruptionsApplied
    .map((d) => `${scenarioMeta(d.scenario_type)?.label ?? d.scenario_type} at ${nameById.get(d.facility_id) ?? 'an unknown facility'}`)
    .join(', ')
}

/** Items present in both the baseline and the simulated plan whose status or
 * rank actually changed - the whole point of a what-if is "what's different,"
 * not two full tables to compare by eye. */
function buildComparison(baseline, simulated) {
  const baselineByKey = new Map(baseline.explanations.map((e) => [keyFor(e), e]))
  const simulatedByKey = new Map(simulated.explanations.map((e) => [keyFor(e), e]))
  const keys = new Set([...baselineByKey.keys(), ...simulatedByKey.keys()])

  const changes = []
  for (const key of keys) {
    const before = baselineByKey.get(key)
    const after = simulatedByKey.get(key)
    if (!before || !after) continue
    if (before.status !== after.status || before.rank !== after.rank) {
      changes.push({
        key,
        facility_name: after.facility_name,
        product_name: after.product_name,
        statusBefore: before.status,
        statusAfter: after.status,
        rankBefore: before.rank,
        rankAfter: after.rank,
        recommendationAfter: after.recommendation,
      })
    }
  }

  return changes.sort((a, b) => (a.rankAfter ?? Infinity) - (b.rankAfter ?? Infinity))
}

function StatusPillSmall({ status }) {
  const meta = shipmentStatusMeta(status)
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-semibold whitespace-nowrap"
      style={{ background: meta.tint, color: meta.color }}
    >
      <span aria-hidden="true" className="inline-block h-1.5 w-1.5 rounded-full" style={{ background: meta.color }} />
      {meta.label}
    </span>
  )
}

function DisruptionRow({ disruption, index, facilities, onChange, onRemove, canRemove }) {
  const meta = scenarioMeta(disruption.scenario_type)

  return (
    <div className="rounded-lg border border-line bg-paper p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-medium text-ink-soft">Disruption {index + 1}</p>
        {canRemove && (
          <button
            type="button"
            onClick={onRemove}
            className="text-sm text-ink-soft underline hover:text-ink"
          >
            Remove
          </button>
        )}
      </div>

      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <label className="text-sm">
          <span className="mb-1 block text-ink-soft">Facility</span>
          <select
            value={disruption.facility_id}
            onChange={(e) => onChange({ ...disruption, facility_id: e.target.value })}
            className="w-full rounded-md border border-line bg-panel px-3 py-1.5"
          >
            <option value="">Choose a facility&hellip;</option>
            {facilities.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name}
              </option>
            ))}
          </select>
        </label>

        <label className="text-sm">
          <span className="mb-1 block text-ink-soft">Scenario</span>
          <select
            value={disruption.scenario_type}
            onChange={(e) =>
              onChange({ ...disruption, scenario_type: e.target.value, magnitude: null })
            }
            className="w-full rounded-md border border-line bg-panel px-3 py-1.5"
          >
            {SCENARIO_TYPES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <p className="mt-2 text-xs text-ink-soft">{meta.description}</p>

      {meta.needsMagnitude === 'percent' && (
        <label className="mt-3 block text-sm">
          <span className="mb-1 block text-ink-soft">How much capacity is lost</span>
          <select
            value={disruption.magnitude ?? ''}
            onChange={(e) => onChange({ ...disruption, magnitude: Number(e.target.value) })}
            className="w-full rounded-md border border-line bg-panel px-3 py-1.5 sm:w-48"
          >
            <option value="">Choose a percent&hellip;</option>
            {CAPACITY_PRESETS.map((pct) => (
              <option key={pct} value={pct}>
                {pct}% less capacity
              </option>
            ))}
          </select>
        </label>
      )}

      {meta.needsMagnitude === 'days' && (
        <label className="mt-3 block text-sm">
          <span className="mb-1 block text-ink-soft">Extra delivery days</span>
          <input
            type="number"
            min="1"
            step="1"
            value={disruption.magnitude ?? ''}
            onChange={(e) => onChange({ ...disruption, magnitude: Number(e.target.value) })}
            className="w-full rounded-md border border-line bg-panel px-3 py-1.5 sm:w-32"
          />
        </label>
      )}
    </div>
  )
}

function WhatIfView() {
  const [facilities, setFacilities] = useState([])
  const [facilitiesError, setFacilitiesError] = useState(null)

  const [disruptions, setDisruptions] = useState([emptyDisruption()])
  const [submitting, setSubmitting] = useState(false)
  const [validationError, setValidationError] = useState(null)
  const [requestError, setRequestError] = useState(null)
  const [result, setResult] = useState(null)
  const printing = usePrinting()

  useEffect(() => {
    fetchCommunities()
      .then(setFacilities)
      .catch((err) => setFacilitiesError(err.message))
  }, [])

  function updateDisruption(index, next) {
    setDisruptions((prev) => prev.map((d, i) => (i === index ? next : d)))
  }

  function addDisruption() {
    setDisruptions((prev) => [...prev, emptyDisruption()])
  }

  function removeDisruption(index) {
    setDisruptions((prev) => prev.filter((_, i) => i !== index))
  }

  function validate() {
    for (const d of disruptions) {
      if (!d.facility_id) return 'Choose a facility for every disruption.'
      const meta = scenarioMeta(d.scenario_type)
      if (meta.needsMagnitude && !d.magnitude) {
        return `${meta.label} needs a value before it can be simulated.`
      }
    }
    return null
  }

  function runSimulation() {
    const problem = validate()
    if (problem) {
      setValidationError(problem)
      setResult(null)
      return
    }
    setValidationError(null)
    setRequestError(null)
    setSubmitting(true)
    fetchWhatIf(disruptions)
      .then(setResult)
      .catch((err) => setRequestError(err.message))
      .finally(() => setSubmitting(false))
  }

  const comparison = result ? buildComparison(result.baseline, result.simulated) : []

  if (printing && result) {
    return (
      <ShipmentReport
        title="What-If Simulated Shipment Plan"
        subtitle={`Scenario: ${describeScenario(result.disruptions_applied, facilities)}`}
        explanations={result.simulated.explanations}
        facilitySummaries={result.simulated.facility_summaries}
      />
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="What-If Simulator"
        description="See how a hypothetical transportation disruption would change the shipment plan, before it happens."
      />

      {facilitiesError && (
        <p className="rounded-lg border-l-4 border-critical bg-critical-tint p-4 text-sm text-critical">
          Failed to load facilities: {facilitiesError}
        </p>
      )}

      <section aria-label="Scenario builder" className="space-y-4 rounded-lg border border-line bg-panel p-5">
        {disruptions.map((disruption, index) => (
          <DisruptionRow
            key={index}
            disruption={disruption}
            index={index}
            facilities={facilities}
            onChange={(next) => updateDisruption(index, next)}
            onRemove={() => removeDisruption(index)}
            canRemove={disruptions.length > 1}
          />
        ))}

        <div className="flex flex-wrap items-center gap-3">
          {disruptions.length < MAX_DISRUPTIONS && (
            <button
              type="button"
              onClick={addDisruption}
              className="rounded-md border border-line bg-paper px-3 py-1.5 text-sm font-medium hover:border-ink-faint"
            >
              + Add another disruption
            </button>
          )}
          <button
            type="button"
            onClick={runSimulation}
            disabled={submitting}
            className="rounded-md bg-ink px-4 py-2 text-sm font-medium text-paper disabled:opacity-60"
          >
            {submitting ? 'Simulating…' : 'Run simulation'}
          </button>
        </div>

        {disruptions.length === MAX_DISRUPTIONS && (
          <p className="text-xs text-ink-soft">
            Two at once is the most this can simulate together, enough to show something like bad weather and a smaller aircraft happening at the same time.
          </p>
        )}

        {validationError && <p className="text-sm text-critical">{validationError}</p>}
        {requestError && (
          <p className="text-sm text-critical">Failed to run the simulation: {requestError}</p>
        )}
      </section>

      {result && (
        <section aria-label="Simulation results" className="space-y-4 rounded-lg border border-line bg-panel p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold">What changed</h2>
            <button
              type="button"
              onClick={() => window.print()}
              className="rounded-md border border-line bg-paper px-3 py-1.5 text-sm font-medium hover:border-ink-faint"
            >
              Print report
            </button>
          </div>

          {comparison.length === 0 ? (
            <p className="text-sm text-ink-soft">
              This disruption didn&rsquo;t change any item&rsquo;s status or rank in the plan.
            </p>
          ) : (
            <>
              <p className="text-sm text-ink-soft">
                {comparison.length} {comparison.length === 1 ? 'item' : 'items'} changed because of this disruption.
              </p>
              <ul className="space-y-3">
                {comparison.map((item) => (
                  <li key={item.key} className="rounded-lg border border-line bg-paper p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="font-medium">
                        {item.product_name} at {item.facility_name}
                      </p>
                      <div className="figures flex items-center gap-3 text-sm">
                        {item.statusBefore !== item.statusAfter ? (
                          <div className="flex items-center gap-2">
                            <StatusPillSmall status={item.statusBefore} />
                            <span aria-hidden="true" className="text-ink-faint">
                              &rarr;
                            </span>
                            <StatusPillSmall status={item.statusAfter} />
                          </div>
                        ) : (
                          <StatusPillSmall status={item.statusAfter} />
                        )}
                        {item.rankBefore !== item.rankAfter && (
                          <span className="text-ink-soft">
                            Priority #{item.rankBefore ?? '—'} &rarr; #{item.rankAfter ?? '—'}
                          </span>
                        )}
                      </div>
                    </div>
                    <p className="mt-2 text-sm text-ink-soft">{item.recommendationAfter}</p>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}
    </div>
  )
}

export default WhatIfView
