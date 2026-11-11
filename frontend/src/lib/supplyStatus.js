// Turns /priorities/ rows into a traffic-light status, per supply and per
// community. Every page uses these helpers so the colours on the map, the
// tables and the Risk View always mean the same thing.
//
// The signal is buffer_days from backend/app/scoring.py: how many days of
// stock are left once the next delivery arrives. Criticality (VEN) changes
// how severe a given buffer is treated - a vital product running out is a
// different emergency than a non-essential one, so the same buffer_days
// maps to a different status depending on what's actually low:
//   vital/essential (or unspecified - fail safe):
//     buffer <= 0           -> stock runs out before resupply lands  (critical)
//     0 < buffer <= 7       -> less than a week of margin             (warning)
//     buffer > 7            -> covered until resupply                 (stable)
//   non_essential:
//     buffer <= 0           -> out, but not an emergency              (warning)
//     buffer > 0            -> fine regardless of margin size         (stable)
//   no usage/delivery data -> can't be scored yet                     (unknown)

export const WARNING_BUFFER_DAYS = 7

export const STATUS_ORDER = ['critical', 'warning', 'stable', 'unknown']

export const STATUS_META = {
  critical: {
    label: 'Critical',
    description: 'Runs out before resupply',
    color: 'var(--color-critical)',
  },
  warning: {
    label: 'At risk',
    description: `Under ${WARNING_BUFFER_DAYS} days of margin`,
    color: 'var(--color-warning)',
  },
  stable: {
    label: 'Stable',
    description: 'Covered until resupply',
    color: 'var(--color-stable)',
  },
  unknown: {
    label: 'No data',
    description: 'Not enough history to score',
    color: 'var(--color-unknown)',
  },
}

export const CRITICALITY_LABELS = {
  vital: 'Vital',
  essential: 'Essential',
  non_essential: 'Non-essential',
}

const isNumber = (value) => typeof value === 'number' && Number.isFinite(value)

/** Buffer days for a priority row, derived if the API didn't send it. */
export function getBufferDays(item) {
  if (isNumber(item.buffer_days)) return item.buffer_days
  if (isNumber(item.days_remaining) && isNumber(item.delivery_time_days)) {
    return item.days_remaining - item.delivery_time_days
  }
  return null
}

export function getItemStatus(item) {
  const buffer = getBufferDays(item)
  if (buffer == null) return 'unknown'

  // Unspecified criticality is treated the same as vital/essential (fail
  // safe) - only an explicit 'non_essential' relaxes the rule below.
  if (item.criticality === 'non_essential') {
    return buffer <= 0 ? 'warning' : 'stable'
  }

  if (buffer <= 0) return 'critical'
  if (buffer <= WARNING_BUFFER_DAYS) return 'warning'
  return 'stable'
}

/** The more severe of two statuses ('unknown' only wins over nothing). */
export function worseStatus(a, b) {
  if (!a) return b
  if (!b) return a
  const rank = (s) => (s === 'unknown' ? 3 : STATUS_ORDER.indexOf(s))
  return rank(a) <= rank(b) ? a : b
}

export function emptyCounts() {
  return { critical: 0, warning: 0, stable: 0, unknown: 0 }
}

export function countStatuses(items) {
  const counts = emptyCounts()
  for (const item of items) counts[getItemStatus(item)] += 1
  return counts
}

/**
 * One summary per facility: its location, how many supplies sit in each
 * status, its worst status, and the single most urgent supply.
 * Facilities that appear only in /priorities/ (not in /communities/) are
 * still included so nothing silently disappears from the dashboard.
 */
export function buildCommunitySummaries(communities, priorities) {
  const byFacility = new Map()

  for (const community of communities) {
    byFacility.set(String(community.id), {
      id: String(community.id),
      name: community.community ?? community.name ?? 'Unnamed community',
      facilityName: community.name ?? null,
      province: community.province_territory ?? null,
      latitude: isNumber(community.latitude) ? community.latitude : null,
      longitude: isNumber(community.longitude) ? community.longitude : null,
      items: [],
    })
  }

  for (const item of priorities) {
    const key = String(item.facility_id)
    if (!byFacility.has(key)) {
      byFacility.set(key, {
        id: key,
        name: item.community ?? 'Unknown community',
        facilityName: item.facility_name ?? null,
        province: null,
        latitude: null,
        longitude: null,
        items: [],
      })
    }
    const summary = byFacility.get(key)
    if (summary.name === 'Unnamed community' && item.community) {
      summary.name = item.community
    }
    summary.items.push(item)
  }

  const summaries = [...byFacility.values()].map((summary) => {
    const counts = countStatuses(summary.items)
    const status = summary.items.length
      ? summary.items.map(getItemStatus).reduce(worseStatus)
      : 'unknown'
    const scored = summary.items.filter((i) => isNumber(i.priority_score))
    const mostUrgent = scored.length
      ? scored.reduce((a, b) => (b.priority_score > a.priority_score ? b : a))
      : null
    const buffers = summary.items.map(getBufferDays).filter(isNumber)
    return {
      ...summary,
      counts,
      status,
      mostUrgent,
      lowestBuffer: buffers.length ? Math.min(...buffers) : null,
    }
  })

  return sortBySeverity(summaries)
}

/** Worst status first, then the most negative buffer, then name. */
export function sortBySeverity(summaries) {
  const statusRank = (s) => STATUS_ORDER.indexOf(s)
  return [...summaries].sort((a, b) => {
    const byStatus = statusRank(a.status) - statusRank(b.status)
    if (byStatus !== 0) return byStatus
    const aBuffer = a.lowestBuffer ?? Infinity
    const bBuffer = b.lowestBuffer ?? Infinity
    if (aBuffer !== bBuffer) return aBuffer - bBuffer
    return a.name.localeCompare(b.name)
  })
}

export function formatDays(value) {
  if (value == null || !Number.isFinite(Number(value))) return '—'
  return Number(value).toFixed(1)
}

export function formatSignedDays(value) {
  if (value == null || !Number.isFinite(Number(value))) return '—'
  const rounded = Number(value).toFixed(1)
  return Number(value) > 0 ? `+${rounded}` : rounded
}

/**
 * Human-readable margin, e.g. "5.0 days short" or "2.0 days to spare".
 * Shares the buffer <= 0 reading with getItemStatus so every page describes
 * the same number the same way instead of each view re-deriving it.
 */
export function describeBuffer(buffer) {
  if (buffer == null) return null
  if (buffer <= 0) return `${Math.abs(buffer).toFixed(1)} days short`
  return `${buffer.toFixed(1)} days to spare`
}
