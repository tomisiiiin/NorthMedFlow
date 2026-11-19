// Maps the explanation generator's per-line status (backend/optimization/
// explanations.py) to the same traffic-light colours the rest of the app
// already uses (lib/supplyStatus.js) - so "red" means the same thing on
// every page, even though this status is about a shipment decision, not a
// stock level.

export const SHIPMENT_STATUS_META = {
  urgent: {
    label: 'Urgent',
    color: 'var(--color-critical)',
    tint: 'var(--color-critical-tint)',
  },
  no_space: {
    label: 'No space found',
    color: 'var(--color-critical)',
    tint: 'var(--color-critical-tint)',
  },
  partial: {
    label: 'Partially covered',
    color: 'var(--color-warning)',
    tint: 'var(--color-warning-tint)',
  },
  top_up: {
    label: 'Safety-stock top-up',
    color: 'var(--color-stable)',
    tint: 'var(--color-stable-tint)',
  },
  not_needed: {
    label: 'Not needed',
    color: 'var(--color-ink-faint)',
    tint: 'var(--color-unknown-tint)',
  },
  excluded: {
    label: 'Excluded',
    color: 'var(--color-unknown)',
    tint: 'var(--color-unknown-tint)',
  },
}

export function shipmentStatusMeta(status) {
  return SHIPMENT_STATUS_META[status] ?? SHIPMENT_STATUS_META.excluded
}

// Explanations the plan actually wants attention on, in the order they
// deserve it. "not_needed" is real information but not an action item.
export const ACTIONABLE_STATUSES = ['urgent', 'no_space', 'partial', 'top_up']

const FACTOR_LABELS = {
  criticality: 'Priority',
  inventory: 'Stock',
  demand: 'Demand',
  stockout_risk: 'Risk model',
  transport: 'Delivery & weather',
  outcome: 'Outcome',
}

export function factorLabel(factor) {
  return FACTOR_LABELS[factor] ?? factor
}
