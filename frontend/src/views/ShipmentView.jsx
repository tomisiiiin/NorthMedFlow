import { useCallback, useEffect, useState } from 'react'
import { fetchShipmentPlan } from '../api/client'
import AnimatedNumber from '../components/AnimatedNumber'
import PageHeader from '../components/PageHeader'
import ShipmentReport from '../components/ShipmentReport'
import { ACTIONABLE_STATUSES, factorLabel, shipmentStatusMeta } from '../lib/shipmentStatus'
import { usePrinting } from '../lib/usePrinting'

function ShipmentStatusPill({ status }) {
  const meta = shipmentStatusMeta(status)
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-semibold whitespace-nowrap"
      style={{ background: meta.tint, color: meta.color }}
    >
      <span
        aria-hidden="true"
        className="inline-block h-1.5 w-1.5 rounded-full"
        style={{ background: meta.color }}
      />
      {meta.label}
    </span>
  )
}

function Stat({ label, value, accent }) {
  return (
    <div>
      <p className="text-xs text-ink-soft">{label}</p>
      <p className="figures text-2xl font-semibold leading-tight" style={accent ? { color: accent } : undefined}>
        <AnimatedNumber value={value} />
      </p>
    </div>
  )
}

function FilterToggle({ active, onClick, children }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm transition-all duration-150 active:scale-95 ${
        active
          ? 'border-ink bg-ink text-paper'
          : 'border-line bg-panel text-ink-soft hover:-translate-y-px hover:border-ink-faint hover:text-ink'
      }`}
    >
      {children}
    </button>
  )
}

function CapacityBar({ usedKg, capacityKg }) {
  if (usedKg == null || capacityKg == null || capacityKg <= 0) return null
  const pct = Math.min(100, (usedKg / capacityKg) * 100)
  return (
    <div className="mt-3">
      <div className="h-2 w-full overflow-hidden rounded-full bg-paper">
        <div className="grow-in h-full rounded-full bg-ink" style={{ width: `${pct}%` }} />
      </div>
      <p className="figures mt-1 text-xs text-ink-soft">
        {usedKg.toFixed(1)} of {capacityKg.toFixed(0)} kg used ({pct.toFixed(0)}%)
      </p>
    </div>
  )
}

// Ranks are global, but this page groups cards by facility, so a facility's
// own cards can jump (e.g. #22 to #27) when other facilities hold the ranks
// in between. Rather than let that look like a gap in the data, name what's
// actually sitting there.
function describeSkippedRanks(prevRank, nextRank, rankIndex) {
  const groups = []
  for (let rank = prevRank + 1; rank < nextRank; rank++) {
    const item = rankIndex.get(rank)
    if (!item) continue
    const last = groups[groups.length - 1]
    if (last && last.facility_name === item.facility_name && last.to === rank - 1) {
      last.to = rank
    } else {
      groups.push({ facility_name: item.facility_name, from: rank, to: rank })
    }
  }
  if (groups.length === 0) return null
  return groups
    .map((g) => (g.from === g.to ? `#${g.from} at ${g.facility_name}` : `#${g.from}-${g.to} at ${g.facility_name}`))
    .join(', ')
}

function RankGapDivider({ text }) {
  return (
    <div className="flex items-center gap-2.5 py-0.5 text-xs text-ink-faint" aria-hidden="true">
      <span className="h-px flex-1 bg-line" />
      <span>higher priority: {text}</span>
      <span className="h-px flex-1 bg-line" />
    </div>
  )
}

function ExplanationCard({ explanation }) {
  const meta = shipmentStatusMeta(explanation.status)
  return (
    <details
      className="group rounded-lg border border-line bg-panel transition-shadow duration-150 hover:shadow-sm"
      style={{ borderLeftColor: meta.color, borderLeftWidth: 4 }}
    >
      <summary className="flex cursor-pointer list-none items-start justify-between gap-3 px-4 py-3 marker:content-none [&::-webkit-details-marker]:hidden">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            {explanation.rank != null && (
              <span
                className="figures text-xs text-ink-soft"
                title="Priority across the whole plan, not just this facility. Another facility may hold the numbers in between."
              >
                Priority {explanation.rank}
              </span>
            )}
            <ShipmentStatusPill status={explanation.status} />
          </div>
          <p className="mt-1.5 text-sm font-medium leading-snug text-ink">{explanation.recommendation}</p>
        </div>
        <svg
          viewBox="0 0 16 16"
          className="mt-1 h-4 w-4 shrink-0 text-ink-faint transition-transform duration-200 group-open:rotate-180"
          aria-hidden="true"
        >
          <path
            d="M4 6l4 4 4-4"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </summary>
      <div className="border-t border-line px-4 py-3 text-sm text-ink-soft">
        <ul className="space-y-2">
          {explanation.reasons.map((reason, i) => (
            <li key={i}>
              <span className="font-medium text-ink">{factorLabel(reason.factor)}: </span>
              {reason.text}
            </li>
          ))}
        </ul>
        {explanation.caveats.length > 0 && (
          <ul className="mt-3 space-y-1 border-t border-line pt-3">
            {explanation.caveats.map((caveat, i) => (
              <li key={i} className="flex gap-1.5 text-xs" style={{ color: 'var(--color-warning)' }}>
                <span aria-hidden="true">!</span>
                {caveat}
              </li>
            ))}
          </ul>
        )}
      </div>
    </details>
  )
}

function FacilitySection({ summary, explanations, delay, rankIndex }) {
  const facts = summary.facts || {}
  let previousRank = null
  return (
    <section
      aria-label={summary.facility_name}
      className="rise-in rounded-lg border border-line bg-panel"
      style={{ animationDelay: `${delay}ms` }}
    >
      <div className="border-b border-line p-4 sm:p-5">
        <h2 className="text-lg font-semibold">{summary.facility_name}</h2>
        {summary.text && <p className="mt-1 text-sm text-ink-soft">{summary.text}</p>}
        <CapacityBar usedKg={facts.capacity_used_kg} capacityKg={facts.capacity_kg} />
      </div>
      <div className="space-y-2 p-4 sm:p-5">
        {explanations.length === 0 ? (
          <p className="text-sm text-ink-soft">Nothing here needs action right now.</p>
        ) : (
          explanations.map((e) => {
            const gapText =
              e.rank != null && previousRank != null
                ? describeSkippedRanks(previousRank, e.rank, rankIndex)
                : null
            if (e.rank != null) previousRank = e.rank
            return (
              <div key={`${e.facility_id}-${e.product_id ?? 'facility'}`}>
                {gapText && <RankGapDivider text={gapText} />}
                <ExplanationCard explanation={e} />
              </div>
            )
          })
        )}
      </div>
    </section>
  )
}

function ShipmentSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true">
      <span role="status" className="sr-only">
        Loading shipment plan...
      </span>
      <div className="space-y-2">
        <div className="skeleton h-8 w-48" />
        <div className="skeleton h-4 w-96 max-w-full" />
      </div>
      <div className="skeleton h-24" />
      <div className="space-y-4">
        <div className="skeleton h-40" />
        <div className="skeleton h-40" />
      </div>
    </div>
  )
}

function ShipmentView() {
  const [plan, setPlan] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState(null)
  const [generatedAt, setGeneratedAt] = useState(null)
  const [filter, setFilter] = useState('action')
  const printing = usePrinting()

  const load = useCallback(() => {
    return fetchShipmentPlan()
      .then((data) => {
        setPlan(data)
        setGeneratedAt(new Date())
        setError(null)
      })
      .catch((err) => setError(err.message))
  }, [])

  useEffect(() => {
    load().finally(() => setLoading(false))
  }, [load])

  const refresh = () => {
    setRefreshing(true)
    load().finally(() => setRefreshing(false))
  }

  if (loading) {
    return <ShipmentSkeleton />
  }

  // Full-page error only when there is no plan to show at all. If a Recalculate fails, the
  // plan already on screen stays and a banner explains the failure (defect D7 - before, a
  // failed refresh replaced the whole page and the coordinator lost the plan they were reading).
  if (error && !plan) {
    return (
      <div className="rounded-lg border-l-4 border-critical bg-critical-tint p-4">
        <p className="font-medium text-critical">Failed to generate the shipment plan: {error}</p>
        <p className="mt-1 text-sm text-ink-soft">
          Check that the backend is running on port 8000, then try again.
        </p>
        <button
          type="button"
          onClick={() => {
            setLoading(true)
            load().finally(() => setLoading(false))
          }}
          className="mt-3 rounded-md bg-ink px-3 py-1.5 text-sm font-medium text-paper"
        >
          Try again
        </button>
      </div>
    )
  }

  const explanations = plan?.explanations ?? []
  const facilitySummaries = plan?.facility_summaries ?? []

  const counts = explanations.reduce((acc, e) => {
    acc[e.status] = (acc[e.status] ?? 0) + 1
    return acc
  }, {})
  const shippingCount = (counts.urgent ?? 0) + (counts.partial ?? 0) + (counts.top_up ?? 0)
  const attentionCount = (counts.urgent ?? 0) + (counts.no_space ?? 0) + (counts.partial ?? 0)
  const actionableCount = attentionCount + (counts.top_up ?? 0)

  const byFacility = new Map()
  for (const summary of facilitySummaries) {
    byFacility.set(summary.facility_id, { summary, items: [] })
  }
  const excludedItems = []
  for (const e of explanations) {
    if (e.status === 'excluded') {
      excludedItems.push(e)
      continue
    }
    if (!byFacility.has(e.facility_id)) {
      byFacility.set(e.facility_id, {
        summary: { facility_id: e.facility_id, facility_name: e.facility_name, text: '', facts: {} },
        items: [],
      })
    }
    byFacility.get(e.facility_id).items.push(e)
  }

  const rankIndex = new Map(explanations.filter((e) => e.rank != null).map((e) => [e.rank, e]))

  const visible = (item) => filter === 'all' || ACTIONABLE_STATUSES.includes(item.status)
  const bestRank = (items) => items.reduce((min, i) => (i.rank != null ? Math.min(min, i.rank) : min), Infinity)
  const facilityGroups = [...byFacility.values()]
    .map((group) => ({ ...group, items: group.items.filter(visible) }))
    .filter((group) => filter === 'all' || group.items.length > 0)
    // Facilities are shown in the same most-urgent-first order as the priority
    // numbers inside them, not whatever order the backend happened to list
    // them in - otherwise a facility full of low priority (e.g. #23) can sit
    // above one holding the single most urgent item in the plan (e.g. #7).
    .sort((a, b) => bestRank(a.items) - bestRank(b.items))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Shipment Plan"
        description="What should ship this week and why, built from live forecasts, stock, the risk model and weather."
      >
        {generatedAt && (
          <span className="text-sm text-ink-soft">
            Generated {generatedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </span>
        )}
        {!printing && (
          <>
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-2 rounded-md border border-line bg-panel px-3 py-1.5 text-sm font-medium transition-colors hover:border-ink-faint"
            >
              Print report
            </button>
            <button
              type="button"
              onClick={refresh}
              disabled={refreshing}
              className="inline-flex items-center gap-2 rounded-md border border-line bg-panel px-3 py-1.5 text-sm font-medium transition-colors hover:border-ink-faint disabled:opacity-60"
            >
              <svg
                viewBox="0 0 16 16"
                className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`}
                aria-hidden="true"
              >
                <path
                  d="M13.5 8a5.5 5.5 0 1 1-1.6-3.87M13.5 2.5v3.2h-3.2"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              {refreshing ? 'Recalculating…' : 'Recalculate'}
            </button>
          </>
        )}
      </PageHeader>

      {error && plan && !printing && (
        <div role="alert" className="mb-4 rounded-lg border-l-4 border-critical bg-critical-tint p-4">
          <p className="font-medium text-critical">Couldn&apos;t recalculate the plan: {error}</p>
          <p className="mt-1 text-sm text-ink-soft">
            Still showing the plan from{' '}
            {generatedAt
              ? generatedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
              : 'earlier'}
            . Check that the backend is running, then press Recalculate again.
          </p>
        </div>
      )}

      {printing && (
        <ShipmentReport
          title="Shipment Plan"
          subtitle="What should ship this week and why, built from live forecasts, stock, the risk model and weather."
          explanations={explanations}
          facilitySummaries={facilitySummaries}
        />
      )}

      {!printing && (
        <>
          {explanations.length === 0 ? (
            <p className="rounded-lg border border-line bg-panel p-5 text-ink-soft">
              No inventory records are available yet, so there is nothing to plan.
            </p>
          ) : (
            <>
              <section
                aria-label="Plan overview"
                className="rise-in rounded-lg border border-line bg-panel p-5 sm:p-6"
              >
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                  <Stat label="Facilities" value={facilitySummaries.length} />
                  <Stat label="Items shipping" value={shippingCount} />
                  <Stat label="Need attention" value={attentionCount} accent="var(--color-critical)" />
                  <Stat label="Safety-stock top-ups" value={counts.top_up ?? 0} />
                </div>
              </section>

              <div className="rise-in space-y-1.5" style={{ animationDelay: '100ms' }}>
                <div className="flex flex-wrap items-center gap-2">
                  <FilterToggle active={filter === 'action'} onClick={() => setFilter('action')}>
                    Needs action <span className="figures opacity-70">{actionableCount}</span>
                  </FilterToggle>
                  <FilterToggle active={filter === 'all'} onClick={() => setFilter('all')}>
                    Show all <span className="figures opacity-70">{explanations.length}</span>
                  </FilterToggle>
                </div>
                <p className="text-xs text-ink-soft">
                  Priority numbers rank the whole plan together, most urgent first. Two items at the same
                  facility can be far apart in number if other facilities have more urgent needs in between.
                </p>
              </div>

              {filter === 'action' && actionableCount === 0 ? (
                <p className="rounded-lg border border-line bg-panel p-5 text-ink-soft">
                  Nothing needs action this cycle. Stock already covers every facility until the next delivery.
                </p>
              ) : (
                <div className="space-y-4">
                  {facilityGroups.map((group, index) => (
                    <FacilitySection
                      key={group.summary.facility_id}
                      summary={group.summary}
                      explanations={group.items}
                      delay={160 + index * 60}
                      rankIndex={rankIndex}
                    />
                  ))}
                </div>
              )}

              {excludedItems.length > 0 && (
                <section
                  aria-label="Excluded from the plan"
                  className="rise-in rounded-lg border border-line bg-panel p-5 sm:p-6"
                >
                  <h2 className="text-lg font-semibold">Left out of this plan</h2>
                  <p className="mt-1 text-sm text-ink-soft">These need data before they can be planned.</p>
                  <ul className="mt-3 space-y-2">
                    {excludedItems.map((e) => (
                      <li
                        key={`${e.facility_id}-${e.product_id ?? 'facility'}`}
                        className="flex flex-wrap items-center gap-2 rounded-md bg-paper px-3 py-2 text-sm"
                      >
                        <ShipmentStatusPill status="excluded" />
                        <span>{e.recommendation}</span>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </>
          )}
        </>
      )}
    </div>
  )
}

export default ShipmentView
