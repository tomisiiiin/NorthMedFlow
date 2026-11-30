import { describe, it, expect } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import ShipmentReport from './ShipmentReport'

function explanation(overrides) {
  return {
    facility_id: 'facility-1',
    product_id: 'product-1',
    facility_name: 'Iqaluit Health Centre',
    product_name: 'N95 Respirators',
    status: 'urgent',
    rank: 1,
    recommendation: 'Ship 47 boxes of N95 Respirators to Iqaluit Health Centre (18.8 kg).',
    reasons: [
      { factor: 'criticality', text: 'N95 Respirators is classed as vital.', facts: {} },
    ],
    caveats: [],
    ...overrides,
  }
}

function facilitySummary(overrides) {
  return {
    facility_id: 'facility-1',
    facility_name: 'Iqaluit Health Centre',
    text: 'Iqaluit Health Centre: 1 of 1 supplies are in this shipment, using 18.8 of 950 kg.',
    facts: {},
    ...overrides,
  }
}

describe('ShipmentReport', () => {
  it('shows the title, subtitle, and generated timestamp', () => {
    render(
      <ShipmentReport
        title="Shipment Plan"
        subtitle="What should ship this week"
        explanations={[]}
        facilitySummaries={[]}
      />,
    )

    expect(screen.getByText('Shipment Plan')).toBeInTheDocument()
    expect(screen.getByText('What should ship this week')).toBeInTheDocument()
    expect(screen.getByText(/Generated/)).toBeInTheDocument()
  })

  it('groups actionable items by facility, with reasons and caveats spelled out', () => {
    render(
      <ShipmentReport
        title="Shipment Plan"
        explanations={[explanation({ caveats: ['No stockout-risk prediction was available.'] })]}
        facilitySummaries={[facilitySummary()]}
      />,
    )

    const section = screen.getByText('Iqaluit Health Centre').closest('section')
    expect(within(section).getByText('Ship 47 boxes of N95 Respirators to Iqaluit Health Centre (18.8 kg).')).toBeInTheDocument()
    expect(within(section).getByText(/N95 Respirators is classed as vital\./)).toBeInTheDocument()
    expect(within(section).getByText(/No stockout-risk prediction was available\./)).toBeInTheDocument()
    expect(within(section).getByText('Priority 1')).toBeInTheDocument()
  })

  it('leaves out items that are not needed, since they are not action items', () => {
    render(
      <ShipmentReport
        title="Shipment Plan"
        explanations={[explanation({ status: 'not_needed', rank: null })]}
        facilitySummaries={[facilitySummary()]}
      />,
    )

    expect(screen.queryByText(/Ship 47 boxes/)).not.toBeInTheDocument()
    expect(screen.getByText('Nothing needs action this cycle.')).toBeInTheDocument()
  })

  it('lists excluded items separately', () => {
    render(
      <ShipmentReport
        title="Shipment Plan"
        explanations={[
          explanation({
            status: 'excluded',
            product_id: null,
            rank: null,
            recommendation: 'No shipment can be planned for Churchill: no weekly shipment capacity is recorded.',
          }),
        ]}
        facilitySummaries={[]}
      />,
    )

    expect(screen.getByText('Left out of this plan')).toBeInTheDocument()
    expect(
      screen.getByText('No shipment can be planned for Churchill: no weekly shipment capacity is recorded.'),
    ).toBeInTheDocument()
  })
})
