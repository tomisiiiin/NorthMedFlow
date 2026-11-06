import { STATUS_META, STATUS_ORDER } from '../lib/supplyStatus'

const PILL_CLASSES = {
  critical: 'bg-critical-tint text-critical',
  warning: 'bg-warning-tint text-[#8a5800]',
  stable: 'bg-stable-tint text-stable',
  unknown: 'bg-unknown-tint text-ink-soft',
}

export function StatusDot({ status, size = 10 }) {
  return (
    <span
      aria-hidden="true"
      className="inline-block shrink-0 rounded-full"
      style={{
        width: size,
        height: size,
        background: STATUS_META[status].color,
      }}
    />
  )
}

export function StatusPill({ status }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-semibold whitespace-nowrap ${PILL_CLASSES[status]}`}
    >
      <StatusDot status={status} size={7} />
      {STATUS_META[status].label}
    </span>
  )
}

/**
 * A single proportional bar of status counts. Used as the dashboard's
 * headline summary and, small, inside each community row.
 */
export function StatusBar({ counts, height = 8, className = '' }) {
  const total = STATUS_ORDER.reduce((sum, s) => sum + counts[s], 0)
  if (total === 0) {
    return (
      <div
        className={`w-full rounded-full bg-unknown-tint ${className}`}
        style={{ height }}
      />
    )
  }
  const label = STATUS_ORDER.filter((s) => counts[s] > 0)
    .map((s) => `${counts[s]} ${STATUS_META[s].label.toLowerCase()}`)
    .join(', ')
  return (
    <div
      role="img"
      aria-label={label}
      className={`flex w-full gap-px overflow-hidden rounded-full ${className}`}
      style={{ height }}
    >
      {STATUS_ORDER.filter((s) => counts[s] > 0).map((s) => (
        <span
          key={s}
          style={{
            flexGrow: counts[s],
            flexBasis: 0,
            background: STATUS_META[s].color,
          }}
        />
      ))}
    </div>
  )
}
