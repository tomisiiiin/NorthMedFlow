import { describe, it, expect, vi, beforeEach } from 'vitest'
import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import ShipmentView from './ShipmentView'
import { fetchShipmentPlan } from '../api/client'

vi.mock('../api/client', () => ({
  fetchShipmentPlan: vi.fn(),
}))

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
      { factor: 'criticality', text: 'N95 Respirators is classed as vital.', facts: { criticality: 'vital' } },
      { factor: 'inventory', text: 'Only 6 boxes are on hand.', facts: { stock_on_hand: 6 } },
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
    facts: { capacity_used_kg: 18.8, capacity_kg: 950 },
    ...overrides,
  }
}

function mockPlan(overrides) {
  return {
    status: 'Optimal',
    allocations: [],
    capacity_used_kg: {},
    excluded: [],
    notes: [],
    explanations: [explanation()],
    facility_summaries: [facilitySummary()],
    ...overrides,
  }
}

describe('ShipmentView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows a loading state initially', () => {
    fetchShipmentPlan.mockReturnValue(new Promise(() => {}))

    render(<ShipmentView />)

    expect(screen.getByText('Loading shipment plan...')).toBeInTheDocument()
  })

  it('shows the plan overview and a facility section with a recommendation', async () => {
    fetchShipmentPlan.mockResolvedValue(mockPlan())

    render(<ShipmentView />)

    expect(await screen.findByText('Iqaluit Health Centre')).toBeInTheDocument()
    expect(
      screen.getByText('Ship 47 boxes of N95 Respirators to Iqaluit Health Centre (18.8 kg).'),
    ).toBeInTheDocument()

    const overview = screen.getByRole('region', { name: 'Plan overview' })
    expect(within(overview).getByText('Facilities').nextSibling).toHaveTextContent('1')
    expect(within(overview).getByText('Items shipping').nextSibling).toHaveTextContent('1')
  })

  it('expands a recommendation to show its reasoning on click', async () => {
    const user = userEvent.setup()
    fetchShipmentPlan.mockResolvedValue(mockPlan())

    render(<ShipmentView />)

    const summaryText = await screen.findByText(
      'Ship 47 boxes of N95 Respirators to Iqaluit Health Centre (18.8 kg).',
    )
    const details = summaryText.closest('details')
    expect(details).not.toHaveAttribute('open')

    await user.click(summaryText)

    expect(details).toHaveAttribute('open')
    expect(screen.getByText('N95 Respirators is classed as vital.')).toBeInTheDocument()
    expect(screen.getByText('Only 6 boxes are on hand.')).toBeInTheDocument()
  })

  it('shows caveats when the plan had to fall back on missing data', async () => {
    const user = userEvent.setup()
    fetchShipmentPlan.mockResolvedValue(
      mockPlan({
        explanations: [
          explanation({
            caveats: ['No stockout-risk prediction was available for this item, so the plan assumed no extra risk.'],
          }),
        ],
      }),
    )

    render(<ShipmentView />)

    const summaryText = await screen.findByText(
      'Ship 47 boxes of N95 Respirators to Iqaluit Health Centre (18.8 kg).',
    )
    await user.click(summaryText)

    expect(
      screen.getByText(/No stockout-risk prediction was available for this item/),
    ).toBeInTheDocument()
  })

  it('defaults to "Needs action" and hides items that need nothing', async () => {
    fetchShipmentPlan.mockResolvedValue(
      mockPlan({
        explanations: [
          explanation(),
          explanation({
            product_id: 'product-2',
            product_name: 'Adhesive Bandages',
            status: 'not_needed',
            rank: null,
            recommendation: 'No shipment of Adhesive Bandages to Iqaluit Health Centre is needed this cycle.',
          }),
        ],
      }),
    )

    render(<ShipmentView />)

    await screen.findByText('Ship 47 boxes of N95 Respirators to Iqaluit Health Centre (18.8 kg).')
    expect(
      screen.queryByText('No shipment of Adhesive Bandages to Iqaluit Health Centre is needed this cycle.'),
    ).not.toBeInTheDocument()

    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /Show all/ }))

    expect(
      screen.getByText('No shipment of Adhesive Bandages to Iqaluit Health Centre is needed this cycle.'),
    ).toBeInTheDocument()
  })

  it('orders facility sections by their most urgent item, not listing order', async () => {
    // Inuvik only holds low-priority items (#23-26); Churchill holds the
    // single most urgent item in the whole plan (#7). Churchill must render
    // first even though the backend lists facility_summaries Inuvik-first.
    fetchShipmentPlan.mockResolvedValue(
      mockPlan({
        explanations: [
          explanation({
            facility_id: 'facility-inuvik',
            facility_name: 'Inuvik Community Health Centre',
            rank: 23,
            recommendation: 'Ship 93 pack of Disposable Underpads to Inuvik Community Health Centre.',
          }),
          explanation({
            facility_id: 'facility-churchill',
            facility_name: 'Churchill Community Health Centre',
            rank: 7,
            recommendation: 'Ship 57 bag of IV Fluid Bags to Churchill Community Health Centre.',
          }),
        ],
        facility_summaries: [
          facilitySummary({ facility_id: 'facility-inuvik', facility_name: 'Inuvik Community Health Centre' }),
          facilitySummary({ facility_id: 'facility-churchill', facility_name: 'Churchill Community Health Centre' }),
        ],
      }),
    )

    render(<ShipmentView />)

    await screen.findByText('Churchill Community Health Centre')
    const headings = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)
    expect(headings).toEqual(['Churchill Community Health Centre', 'Inuvik Community Health Centre'])
  })

  it('flags a rank gap inside a facility with what fills it elsewhere', async () => {
    // Churchill holds #7 and #27; Inuvik holds #23-26 in between. Since cards
    // are grouped by facility, Churchill's list jumps straight from 7 to 27 -
    // that gap must say what's actually sitting at #23-26 instead of looking
    // like missing data.
    fetchShipmentPlan.mockResolvedValue(
      mockPlan({
        explanations: [
          explanation({
            facility_id: 'facility-churchill',
            facility_name: 'Churchill Community Health Centre',
            product_id: 'product-a',
            rank: 7,
            recommendation: 'Ship 57 bag of IV Fluid Bags to Churchill Community Health Centre.',
          }),
          explanation({
            facility_id: 'facility-inuvik',
            facility_name: 'Inuvik Community Health Centre',
            product_id: 'product-b',
            rank: 23,
            recommendation: 'Ship 93 pack of Disposable Underpads to Inuvik Community Health Centre.',
          }),
          explanation({
            facility_id: 'facility-inuvik',
            facility_name: 'Inuvik Community Health Centre',
            product_id: 'product-e',
            rank: 24,
            recommendation: 'Ship 66 box of Adhesive Bandages to Inuvik Community Health Centre.',
          }),
          explanation({
            facility_id: 'facility-inuvik',
            facility_name: 'Inuvik Community Health Centre',
            product_id: 'product-f',
            rank: 25,
            recommendation: 'Ship 46 roll of Medical Tape to Inuvik Community Health Centre.',
          }),
          explanation({
            facility_id: 'facility-inuvik',
            facility_name: 'Inuvik Community Health Centre',
            product_id: 'product-c',
            rank: 26,
            recommendation: 'Ship 43 box of Thermometer Covers to Inuvik Community Health Centre.',
          }),
          explanation({
            facility_id: 'facility-churchill',
            facility_name: 'Churchill Community Health Centre',
            product_id: 'product-d',
            rank: 27,
            recommendation: 'Ship 53 box of Adhesive Bandages to Churchill Community Health Centre.',
          }),
        ],
        facility_summaries: [
          facilitySummary({ facility_id: 'facility-churchill', facility_name: 'Churchill Community Health Centre' }),
          facilitySummary({ facility_id: 'facility-inuvik', facility_name: 'Inuvik Community Health Centre' }),
        ],
      }),
    )

    render(<ShipmentView />)

    await screen.findByText('Ship 53 box of Adhesive Bandages to Churchill Community Health Centre.')
    expect(screen.getByText(/#23-26 at Inuvik Community Health Centre/)).toBeInTheDocument()
  })

  it('lists items excluded from the plan separately, with why', async () => {
    fetchShipmentPlan.mockResolvedValue(
      mockPlan({
        explanations: [
          explanation({
            status: 'excluded',
            product_id: null,
            rank: null,
            recommendation:
              'No shipment can be planned for Churchill Health Centre: no weekly shipment capacity is recorded.',
          }),
        ],
        facility_summaries: [],
      }),
    )

    render(<ShipmentView />)

    expect(await screen.findByText('Left out of this plan')).toBeInTheDocument()
    expect(
      screen.getByText(
        'No shipment can be planned for Churchill Health Centre: no weekly shipment capacity is recorded.',
      ),
    ).toBeInTheDocument()
  })

  it('shows a message when there is nothing to plan', async () => {
    fetchShipmentPlan.mockResolvedValue(mockPlan({ explanations: [], facility_summaries: [] }))

    render(<ShipmentView />)

    expect(
      await screen.findByText('No inventory records are available yet, so there is nothing to plan.'),
    ).toBeInTheDocument()
  })

  it('shows an error message with a retry button when the request fails', async () => {
    fetchShipmentPlan.mockRejectedValue(new Error('Network error'))

    render(<ShipmentView />)

    expect(
      await screen.findByText(/Failed to generate the shipment plan: Network error/),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
  })

  it('recalculates the plan when "Recalculate" is clicked', async () => {
    const user = userEvent.setup()
    fetchShipmentPlan.mockResolvedValue(mockPlan())

    render(<ShipmentView />)

    await screen.findByText('Iqaluit Health Centre')
    expect(fetchShipmentPlan).toHaveBeenCalledTimes(1)

    await user.click(screen.getByRole('button', { name: /Recalculate/ }))

    expect(fetchShipmentPlan).toHaveBeenCalledTimes(2)
  })

  it('keeps the current plan on screen when a Recalculate fails (D7)', async () => {
    const user = userEvent.setup()
    fetchShipmentPlan.mockResolvedValueOnce(mockPlan()).mockRejectedValueOnce(new Error('Network error'))

    render(<ShipmentView />)
    await screen.findByText('Iqaluit Health Centre')
    await user.click(screen.getByRole('button', { name: /Recalculate/ }))

    expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't recalculate the plan: Network error")
    expect(screen.getByRole('alert')).toHaveTextContent('Still showing the plan from')
    expect(screen.getByText(/Ship 47 boxes of N95 Respirators/)).toBeInTheDocument()
    expect(screen.queryByText(/Failed to generate the shipment plan/)).not.toBeInTheDocument()
  })

  it('clears the warning once a later Recalculate succeeds', async () => {
    const user = userEvent.setup()
    fetchShipmentPlan
      .mockResolvedValueOnce(mockPlan())
      .mockRejectedValueOnce(new Error('Network error'))
      .mockResolvedValueOnce(mockPlan())

    render(<ShipmentView />)
    await screen.findByText('Iqaluit Health Centre')
    await user.click(screen.getByRole('button', { name: /Recalculate/ }))
    await screen.findByRole('alert')
    await user.click(screen.getByRole('button', { name: /Recalculate/ }))

    await vi.waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
    expect(screen.getByText(/Ship 47 boxes of N95 Respirators/)).toBeInTheDocument()
  })

  describe('printable report', () => {
    it('swaps the interactive view for the report while printing, and back after', async () => {
      fetchShipmentPlan.mockResolvedValue(mockPlan())

      render(<ShipmentView />)
      await screen.findByText('Iqaluit Health Centre')
      expect(screen.getByRole('button', { name: 'Recalculate' })).toBeInTheDocument()

      act(() => {
        window.dispatchEvent(new Event('beforeprint'))
      })

      expect(screen.queryByRole('button', { name: 'Recalculate' })).not.toBeInTheDocument()
      expect(screen.getByText('Iqaluit Health Centre')).toBeInTheDocument()
      expect(screen.getByText(/Ship 47 boxes of N95 Respirators/)).toBeInTheDocument()

      act(() => {
        window.dispatchEvent(new Event('afterprint'))
      })

      expect(await screen.findByRole('button', { name: 'Recalculate' })).toBeInTheDocument()
    })

    it('calls window.print when "Print report" is clicked', async () => {
      const user = userEvent.setup()
      const printSpy = vi.spyOn(window, 'print').mockImplementation(() => {})
      fetchShipmentPlan.mockResolvedValue(mockPlan())

      render(<ShipmentView />)
      await screen.findByText('Iqaluit Health Centre')

      await user.click(screen.getByRole('button', { name: 'Print report' }))

      expect(printSpy).toHaveBeenCalledTimes(1)
      printSpy.mockRestore()
    })
  })
})
