import { STATUS_META } from '../lib/supplyStatus'

/**
 * Days of stock left (bar) against delivery time (tick). If the bar stops
 * short of the tick, the shelf is empty before the shipment lands.
 */
function CoverageGauge({ daysRemaining, deliveryDays, status, scaleMax }) {
  if (daysRemaining == null || deliveryDays == null) {
    return <span className="text-xs text-ink-faint">—</span>
  }
  const max = scaleMax ?? Math.max(daysRemaining, deliveryDays) * 1.15
  const pct = (value) => `${Math.min(100, (value / max) * 100)}%`

  return (
    <div
      className="relative h-3 w-28 rounded-sm bg-paper"
      title={`${daysRemaining.toFixed(1)} days of stock, ${deliveryDays.toFixed(1)}-day delivery`}
    >
      <div
        className="absolute inset-y-0.5 left-0 rounded-sm"
        style={{ width: pct(daysRemaining), background: STATUS_META[status].color }}
      />
      <div
        className="absolute -inset-y-0.5 w-0.5 rounded bg-ink"
        style={{ left: pct(deliveryDays) }}
      />
      {daysRemaining > max && (
        <span className="absolute -right-3 top-1/2 -translate-y-1/2 text-[10px] text-ink-faint">
          +
        </span>
      )}
    </div>
  )
}

export default CoverageGauge
