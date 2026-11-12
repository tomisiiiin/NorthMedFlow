import { useEffect, useState } from 'react'
import { fetchForecast, fetchStockoutRisk, fetchTransportRisk } from '../api/client'
import { StatusDot } from './StatusBadge'

/**
 * Live ML predictions (forecast + stockout risk) for one facility/product
 * pair. Shared between RiskView (fetched on row-expand) and the Dashboard's
 * "ship first" callout (fetched for that one item only) - in both places
 * it's at most a couple of calls, never one per row in a long list.
 */
export function MlPredictionPanel({ facilityId, productId }) {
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

// transport-risk's risk_level vocabulary ("low"/"moderate"/"high"/"unknown")
// isn't the same as supplyStatus's stock-status vocabulary, but the same
// four-colour severity scale applies, so this just borrows STATUS_DOT's
// colours rather than inventing a second palette.
const RISK_LEVEL_META = {
  low: { label: 'Low', statusColor: 'stable' },
  moderate: { label: 'Moderate', statusColor: 'warning' },
  high: { label: 'High', statusColor: 'critical' },
  unknown: { label: 'No data', statusColor: 'unknown' },
}

/**
 * Compact transportation-disruption-risk indicator for one community,
 * from the latest real weather observation. Fetched once per community on
 * mount - there are only 5 communities, so unlike MlPredictionPanel above
 * this doesn't need to be gated behind an expand/click.
 */
export function TransportRiskBadge({ facilityId }) {
  const [state, setState] = useState({ status: 'loading', result: null })

  useEffect(() => {
    let cancelled = false
    setState({ status: 'loading', result: null })

    fetchTransportRisk(facilityId)
      .then((result) => {
        if (!cancelled) setState({ status: 'ready', result })
      })
      .catch(() => {
        if (!cancelled) setState({ status: 'error', result: null })
      })

    return () => {
      cancelled = true
    }
  }, [facilityId])

  if (state.status !== 'ready') {
    return null
  }

  const meta = RISK_LEVEL_META[state.result.risk_level] ?? RISK_LEVEL_META.unknown

  return (
    <span
      className="inline-flex items-center gap-1.5 text-xs text-ink-soft"
      title={state.result.explanation}
    >
      <StatusDot status={meta.statusColor} size={7} />
      Transport: {meta.label}
    </span>
  )
}
