import { describe, it, expect } from 'vitest'
import {
  buildCommunitySummaries,
  getBufferDays,
  getItemStatus,
  worseStatus,
} from './supplyStatus'

describe('getItemStatus', () => {
  it('is critical when stock runs out at or before resupply', () => {
    expect(getItemStatus({ buffer_days: -3 })).toBe('critical')
    expect(getItemStatus({ buffer_days: 0 })).toBe('critical')
  })

  it('is at risk with a week or less of margin', () => {
    expect(getItemStatus({ buffer_days: 0.5 })).toBe('warning')
    expect(getItemStatus({ buffer_days: 7 })).toBe('warning')
  })

  it('is stable with more than a week of margin', () => {
    expect(getItemStatus({ buffer_days: 7.1 })).toBe('stable')
  })

  it('is unknown when the supply could not be scored', () => {
    expect(getItemStatus({ buffer_days: null, days_remaining: null })).toBe('unknown')
  })

  it('treats a vital or essential stockout as critical', () => {
    expect(getItemStatus({ buffer_days: 0, criticality: 'vital' })).toBe('critical')
    expect(getItemStatus({ buffer_days: -1, criticality: 'essential' })).toBe('critical')
  })

  it('only treats a non-essential stockout as a warning, not critical', () => {
    expect(getItemStatus({ buffer_days: 0, criticality: 'non_essential' })).toBe('warning')
    expect(getItemStatus({ buffer_days: -5, criticality: 'non_essential' })).toBe('warning')
  })

  it('treats a non-essential supply with any positive buffer as stable, regardless of margin size', () => {
    expect(getItemStatus({ buffer_days: 0.1, criticality: 'non_essential' })).toBe('stable')
  })

  it('treats unspecified criticality the same as vital/essential (fail safe)', () => {
    expect(getItemStatus({ buffer_days: 0 })).toBe('critical')
    expect(getItemStatus({ buffer_days: 3 })).toBe('warning')
  })
})

describe('getBufferDays', () => {
  it('derives the buffer when the API did not send one', () => {
    expect(getBufferDays({ days_remaining: 10, delivery_time_days: 4 })).toBe(6)
  })
})

describe('worseStatus', () => {
  it('prefers the more severe status, and real data over no data', () => {
    expect(worseStatus('stable', 'critical')).toBe('critical')
    expect(worseStatus('warning', 'stable')).toBe('warning')
    expect(worseStatus('unknown', 'stable')).toBe('stable')
  })
})

describe('buildCommunitySummaries', () => {
  const communities = [
    { id: 'a', community: 'Inuvik', province_territory: 'Northwest Territories', latitude: 68.4, longitude: -133.7 },
    { id: 'b', community: 'Churchill', province_territory: 'Manitoba', latitude: 58.8, longitude: -94.2 },
    { id: 'c', community: 'Whitehorse', province_territory: 'Yukon' },
  ]
  const priorities = [
    { facility_id: 'a', product_name: 'Gauze', buffer_days: 20, priority_score: 0 },
    { facility_id: 'b', product_name: 'Syringes', buffer_days: -4, priority_score: 34 },
    { facility_id: 'b', product_name: 'Masks', buffer_days: 3, priority_score: 17 },
  ]

  it('rolls each community up to its worst supply, most urgent first', () => {
    const summaries = buildCommunitySummaries(communities, priorities)

    expect(summaries.map((s) => [s.name, s.status])).toEqual([
      ['Churchill', 'critical'],
      ['Inuvik', 'stable'],
      ['Whitehorse', 'unknown'],
    ])
    expect(summaries[0].counts).toEqual({ critical: 1, warning: 1, stable: 0, unknown: 0 })
    expect(summaries[0].mostUrgent.product_name).toBe('Syringes')
  })

  it('keeps facilities that only appear in priorities', () => {
    const summaries = buildCommunitySummaries([], [
      { facility_id: 'z', community: 'Rankin Inlet', buffer_days: 1, priority_score: 20 },
    ])
    expect(summaries[0].name).toBe('Rankin Inlet')
    expect(summaries[0].latitude).toBeNull()
  })
})
