import { ACTIONABLE_STATUSES, factorLabel, shipmentStatusMeta } from '../lib/shipmentStatus'

function ReportStatusTag({ status }) {
  const meta = shipmentStatusMeta(status)
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold"
      style={{ background: meta.tint, color: meta.color }}
    >
      {meta.label}
    </span>
  )
}

function ReportItem({ explanation }) {
  return (
    <div className="break-inside-avoid border-b border-line py-3 last:border-b-0">
      <div className="flex flex-wrap items-center gap-2">
        {explanation.rank != null && (
          <span className="figures text-xs text-ink-soft">Priority {explanation.rank}</span>
        )}
        <ReportStatusTag status={explanation.status} />
      </div>
      <p className="mt-1 text-sm font-medium text-ink">{explanation.recommendation}</p>
      <ul className="mt-2 space-y-1 text-xs text-ink-soft">
        {explanation.reasons.map((reason, i) => (
          <li key={i}>
            <span className="font-medium text-ink">{factorLabel(reason.factor)}: </span>
            {reason.text}
          </li>
        ))}
      </ul>
      {explanation.caveats.length > 0 && (
        <ul className="mt-1 space-y-0.5 text-xs" style={{ color: 'var(--color-warning)' }}>
          {explanation.caveats.map((caveat, i) => (
            <li key={i}>! {caveat}</li>
          ))}
        </ul>
      )}
    </div>
  )
}

function ReportFacilitySection({ summary, items }) {
  if (items.length === 0) return null
  return (
    <section className="break-inside-avoid-page mb-5">
      <h2 className="text-base font-semibold text-ink">{summary.facility_name}</h2>
      {summary.text && <p className="text-xs text-ink-soft">{summary.text}</p>}
      <div className="mt-2">
        {items.map((e) => (
          <ReportItem key={`${e.facility_id}-${e.product_id ?? 'facility'}`} explanation={e} />
        ))}
      </div>
    </section>
  )
}

/**
 * A printable version of a shipment plan - the same explanation data the Shipment Plan and
 * What-If pages already show on screen, reformatted into something that can be printed or
 * saved as a PDF and handed to someone, not just read inside the app. No new backend data:
 * this only reshapes explanations/facility_summaries the API already returns, so it's reused
 * as-is for both the regular plan and a What-If scenario's result (SCRUM-64).
 */
function ShipmentReport({ title, subtitle, explanations, facilitySummaries }) {
  const actionable = explanations.filter((e) => ACTIONABLE_STATUSES.includes(e.status))
  const excluded = explanations.filter((e) => e.status === 'excluded')

  const byFacility = new Map()
  for (const summary of facilitySummaries) {
    byFacility.set(summary.facility_id, { summary, items: [] })
  }
  for (const e of actionable) {
    if (!byFacility.has(e.facility_id)) {
      byFacility.set(e.facility_id, {
        summary: { facility_id: e.facility_id, facility_name: e.facility_name, text: '' },
        items: [],
      })
    }
    byFacility.get(e.facility_id).items.push(e)
  }

  return (
    <div className="shipment-report text-ink">
      <header className="mb-6 border-b border-line pb-4">
        <h1 className="text-xl font-semibold">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-ink-soft">{subtitle}</p>}
        <p className="mt-1 text-xs text-ink-soft">
          Generated {new Date().toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}
        </p>
      </header>

      {actionable.length === 0 ? (
        <p className="text-sm text-ink-soft">Nothing needs action this cycle.</p>
      ) : (
        [...byFacility.values()].map((group) => (
          <ReportFacilitySection key={group.summary.facility_id} summary={group.summary} items={group.items} />
        ))
      )}

      {excluded.length > 0 && (
        <section className="mt-6 border-t border-line pt-4">
          <h2 className="text-base font-semibold">Left out of this plan</h2>
          <ul className="mt-2 space-y-1 text-xs text-ink-soft">
            {excluded.map((e) => (
              <li key={`${e.facility_id}-${e.product_id ?? 'facility'}`}>{e.recommendation}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}

export default ShipmentReport
