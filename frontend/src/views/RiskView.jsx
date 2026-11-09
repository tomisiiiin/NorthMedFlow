import { useEffect, useMemo, useState } from 'react'
import { fetchCommunities, fetchForecast, fetchPriorities, fetchStockoutRisk } from '../api/client'
import PageHeader from '../components/PageHeader'
import { StatusDot, StatusPill } from '../components/StatusBadge'
import {
  CRITICALITY_LABELS,
  STATUS_META,
  STATUS_ORDER,
  WARNING_BUFFER_DAYS,
  buildCommunitySummaries,
  formatDays,
  formatSignedDays,
  getBufferDays,
  getItemStatus,
  worseStatus,
} from '../lib/supplyStatus'

const CELL_CLASSES = {
  critical: 'bg-critical text-white',
  warning: 'bg-warning text-white',
  stable: 'bg-stable-tint text-stable',
  unknown: 'bg-unknown-tint text-ink-soft',
}

function niceTicks(max, count = 5) {
  const raw = max / count
  const magnitude = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 5, 10].map((m) => m * magnitude).find((s) => s >= raw) ?? raw
  const ticks = []
  for (let v = 0; v <= max + 1e-9; v += step) ticks.push(Math.round(v * 100) / 100)
  return ticks
}

/** Communities down the side, supply categories across the top. */
function RiskHeatGrid({ summaries, categories }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-separate border-spacing-1 text-sm">
        <thead>
          <tr>
            <th className="w-36 text-left text-xs font-medium text-ink-soft">
              <span className="sr-only">Community</span>
            </th>
            {categories.map((category) => (
              <th
                key={category}
                scope="col"
                className="min-w-24 px-1 pb-1 text-left align-bottom text-xs font-medium text-ink-soft"
              >
                {category}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {summaries.map((community) => (
            <tr key={community.id}>
              <th scope="row" className="pr-2 text-left font-semibold whitespace-nowrap">
                <span className="flex items-center gap-2">
                  <StatusDot status={community.status} />
                  {community.name}
                </span>
              </th>
              {categories.map((category) => {
                const items = community.items.filter((i) => i.category === category)
                if (items.length === 0) {
                  return (
                    <td key={category} className="rounded bg-paper px-2 py-2 text-center text-ink-faint">
                      —
                    </td>
                  )
                }
                const status = items.map(getItemStatus).reduce(worseStatus)
                const atRisk = items.filter((i) =>
                  ['critical', 'warning'].includes(getItemStatus(i)),
                ).length
                const detail = items
                  .map((i) => `${i.product_name}: ${STATUS_META[getItemStatus(i)].label.toLowerCase()}`)
                  .join('\n')
                return (
                  <td
                    key={category}
                    title={`${community.name}, ${category}\n${detail}`}
                    className={`figures rounded px-2 py-2 text-center font-semibold ${CELL_CLASSES[status]}`}
                  >
                    {atRisk > 0 ? `${atRisk} of ${items.length}` : `${items.length} ok`}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/**
 * Days of stock left against delivery time. Anything under the diagonal
 * runs out before the shipment lands.
 */
function RiskScatter({ items }) {
  const [hovered, setHovered] = useState(null)
  const width = 760
  const height = 440
  const margin = { top: 16, right: 20, bottom: 48, left: 56 }
  const innerW = width - margin.left - margin.right
  const innerH = height - margin.top - margin.bottom

  const xMax = Math.max(5, ...items.map((i) => i.delivery_time_days)) * 1.1
  const dataYMax = Math.max(5, ...items.map((i) => i.days_remaining))
  const yMax = Math.min(dataYMax * 1.05, Math.max(xMax * 3, 30))
  const x = (v) => margin.left + (v / xMax) * innerW
  const y = (v) => margin.top + innerH - (Math.min(v, yMax) / yMax) * innerH
  const above = items.filter((i) => i.days_remaining > yMax).length

  // Shaded zones, clipped to the plot.
  const criticalZone = `M${x(0)},${y(0)} L${x(xMax)},${y(xMax)} L${x(xMax)},${y(0)} Z`
  const warningZone = `M${x(0)},${y(0)} L${x(0)},${y(WARNING_BUFFER_DAYS)} L${x(xMax)},${y(
    xMax + WARNING_BUFFER_DAYS,
  )} L${x(xMax)},${y(xMax)} Z`

  const radius = { vital: 7, essential: 5.5, non_essential: 4.5 }

  return (
    <div className="relative">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="block h-auto w-full"
        role="img"
        aria-label="Scatter chart of days of stock remaining against delivery time for every supply"
      >
        <defs>
          <clipPath id="risk-plot">
            <rect x={margin.left} y={margin.top} width={innerW} height={innerH} />
          </clipPath>
        </defs>
        <rect x={margin.left} y={margin.top} width={innerW} height={innerH} fill="var(--color-paper)" />
        <g clipPath="url(#risk-plot)">
          <path d={warningZone} fill="var(--color-warning-tint)" />
          <path d={criticalZone} fill="var(--color-critical-tint)" />
          <line
            x1={x(0)}
            y1={y(0)}
            x2={x(xMax)}
            y2={y(xMax)}
            stroke="var(--color-critical)"
            strokeWidth="1.5"
            strokeDasharray="6 4"
          />
        </g>

        <g fontSize="12" fill="var(--color-ink-soft)">
          {niceTicks(xMax).map((t) => (
            <g key={`x${t}`}>
              <line x1={x(t)} x2={x(t)} y1={margin.top + innerH} y2={margin.top + innerH + 5} stroke="#b4c2ca" />
              <text x={x(t)} y={margin.top + innerH + 19} textAnchor="middle">
                {t}
              </text>
            </g>
          ))}
          {niceTicks(yMax).map((t) => (
            <g key={`y${t}`}>
              <line x1={margin.left} x2={margin.left + innerW} y1={y(t)} y2={y(t)} stroke="#ffffff" strokeWidth="1" opacity="0.7" />
              <text x={margin.left - 8} y={y(t) + 4} textAnchor="end">
                {t}
              </text>
            </g>
          ))}
          <text x={margin.left + innerW / 2} y={height - 8} textAnchor="middle" fill="var(--color-ink)" fontSize="13">
            Delivery time (days)
          </text>
          <text
            transform={`translate(16 ${margin.top + innerH / 2}) rotate(-90)`}
            textAnchor="middle"
            fill="var(--color-ink)"
            fontSize="13"
          >
            Stock left (days)
          </text>
          <text x={x(xMax) - 8} y={y(0) - 10} textAnchor="end" fill="var(--color-critical)" fontWeight="600">
            Runs out before delivery
          </text>
        </g>

        <g>
          {items.map((item) => {
            const status = getItemStatus(item)
            const key = `${item.facility_id}-${item.product_id}`
            const clipped = item.days_remaining > yMax
            return (
              <circle
                key={key}
                cx={x(item.delivery_time_days)}
                cy={clipped ? margin.top + 4 : y(item.days_remaining)}
                r={radius[item.criticality] ?? 5}
                fill={STATUS_META[status].color}
                fillOpacity={hovered && hovered !== key ? 0.35 : 0.9}
                stroke="#fff"
                strokeWidth="1.5"
                onMouseEnter={() => setHovered(key)}
                onMouseLeave={() => setHovered(null)}
              >
                <title>
                  {`${item.product_name}, ${item.community}\n${formatDays(item.days_remaining)} days of stock, ${formatDays(item.delivery_time_days)}-day delivery`}
                </title>
              </circle>
            )
          })}
        </g>
      </svg>
      <div className="mt-2 flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-ink-soft">
        <span>Larger dots are vital supplies.</span>
        {above > 0 && (
          <span>
            {above} well-stocked {above === 1 ? 'supply sits' : 'supplies sit'} above the top of the chart.
          </span>
        )}
      </div>
    </div>
  )
}

/**
 * Live ML predictions for one facility/product pair - fetched on demand
 * when a row is expanded, not for all items up front (99 pairs x 2 calls
 * each would be wasteful for something most of the list is never opened).
 */
function MlPredictionPanel({ facilityId, productId }) {
  const [state, setState] = useState({ status: 'loading', forecast: null, risk: null, error: null })

  useEffect(() => {
    let cancelled = false
    setState({ status: 'loading', forecast: null, risk: null, error: null })

    Promise.all([fetchForecast(facilityId, productId), fetchStockoutRisk(facilityId, productId)])
      .then(([forecast, risk]) => {
        if (!cancelled) setState({ status: 'ready', forecast, risk, error: null })
      })
      .catch((err) => {
        if (!cancelled) setState({ status: 'error', forecast: null, risk: null, error: err.message })
      })

    return () => {
      cancelled = true
    }
  }, [facilityId, productId])

  if (state.status === 'loading') {
    return <p className="px-5 py-3 text-xs text-ink-soft">Loading ML predictions...</p>
  }

  if (state.status === 'error') {
    return (
      <p className="px-5 py-3 text-xs text-critical">
        Could not load ML predictions: {state.error}
      </p>
    )
  }

  return (
    <dl className="grid grid-cols-2 gap-3 border-t border-line bg-paper px-5 py-3 text-xs">
      <div>
        <dt className="font-sans text-ink-soft">Forecast ({state.forecast.model})</dt>
        <dd className="figures mt-0.5 text-sm font-semibold">
          {state.forecast.predicted_daily_usage.toFixed(1)} units/day
        </dd>
      </div>
      <div>
        <dt className="font-sans text-ink-soft">Stockout risk ({state.risk.model})</dt>
        <dd className="mt-0.5 text-sm font-semibold">
          {state.risk.at_risk ? 'At risk' : 'Not at risk'}{' '}
          <span className="figures text-ink-soft">
            ({(state.risk.probability * 100).toFixed(0)}%)
          </span>
        </dd>
      </div>
    </dl>
  )
}

function RiskView() {
  const [communities, setCommunities] = useState([])
  const [priorities, setPriorities] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [expandedKey, setExpandedKey] = useState(null)

  useEffect(() => {
    Promise.all([fetchCommunities(), fetchPriorities()])
      .then(([communityRows, priorityRows]) => {
        setCommunities(communityRows)
        setPriorities(priorityRows)
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  const summaries = useMemo(
    () => buildCommunitySummaries(communities, priorities),
    [communities, priorities],
  )
  const categories = useMemo(
    () => [...new Set(priorities.map((p) => p.category).filter(Boolean))].sort(),
    [priorities],
  )

  const header = (
    <PageHeader
      title="Risk View"
      description="Where stock runs out before the next shipment can land, broken down by community and supply type."
    />
  )

  if (loading) {
    return (
      <div className="space-y-6">
        {header}
        <p className="text-ink-soft">Loading risk data...</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="space-y-6">
        {header}
        <p className="rounded-lg border-l-4 border-critical bg-critical-tint p-4 font-medium text-critical">
          Failed to load risk data: {error}
        </p>
      </div>
    )
  }

  const scored = priorities.filter(
    (p) => p.days_remaining != null && p.delivery_time_days != null,
  )

  if (scored.length === 0) {
    return (
      <div className="space-y-6">
        {header}
        <p className="rounded-lg border border-line bg-panel p-5 text-ink-soft">
          No supplies can be scored yet. Risk appears here once usage and delivery history is loaded.
        </p>
      </div>
    )
  }

  const vitalAtRisk = scored
    .filter((p) => p.criticality === 'vital' && getItemStatus(p) !== 'stable')
    .sort((a, b) => getBufferDays(a) - getBufferDays(b))

  return (
    <div className="space-y-6">
      {header}

      <section className="rounded-lg border border-line bg-panel p-5">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">Risk by community and supply type</h2>
            <p className="text-sm text-ink-soft">
              Each cell takes the colour of its worst supply and counts how many are at risk.
            </p>
          </div>
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
            {STATUS_ORDER.map((s) => (
              <li key={s} className="flex items-center gap-1.5">
                <StatusDot status={s} size={9} />
                {STATUS_META[s].label}
              </li>
            ))}
          </ul>
        </div>
        <RiskHeatGrid summaries={summaries} categories={categories} />
      </section>

      <div className="grid gap-4 xl:grid-cols-12">
        <section className="rounded-lg border border-line bg-panel p-5 xl:col-span-8">
          <h2 className="text-lg font-semibold">Stock left against delivery time</h2>
          <p className="mb-3 text-sm text-ink-soft">
            Every supply at every community. Below the dashed line, the shelf is empty before the
            shipment arrives; the amber band is under {WARNING_BUFFER_DAYS} days of margin.
          </p>
          <RiskScatter items={scored} />
        </section>

        <section className="rounded-lg border border-line bg-panel xl:col-span-4">
          <div className="border-b border-line px-5 py-4">
            <h2 className="text-lg font-semibold">Vital supplies at risk</h2>
            <p className="text-sm text-ink-soft">Critical-care items with little or no margin.</p>
          </div>
          {vitalAtRisk.length === 0 ? (
            <p className="px-5 py-4 text-sm text-ink-soft">
              Every vital supply is covered until its next delivery.
            </p>
          ) : (
            <ul className="divide-y divide-line">
              {vitalAtRisk.map((item) => {
                const key = `${item.facility_id}-${item.product_id}`
                const isExpanded = expandedKey === key
                return (
                  <li key={key}>
                    <button
                      type="button"
                      onClick={() => setExpandedKey(isExpanded ? null : key)}
                      aria-expanded={isExpanded}
                      className="flex w-full items-center justify-between gap-3 px-5 py-3 text-left hover:bg-paper"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-medium">{item.product_name}</p>
                        <p className="text-xs text-ink-soft">
                          {item.community}, {CRITICALITY_LABELS[item.criticality].toLowerCase()}
                        </p>
                      </div>
                      <div className="text-right">
                        <StatusPill status={getItemStatus(item)} />
                        <p className="figures mt-1 text-xs text-ink-soft">
                          {formatSignedDays(getBufferDays(item))} days margin
                        </p>
                      </div>
                    </button>
                    {isExpanded && (
                      <MlPredictionPanel facilityId={item.facility_id} productId={item.product_id} />
                    )}
                  </li>
                )
              })}
            </ul>
          )}
        </section>
      </div>
    </div>
  )
}

export default RiskView
