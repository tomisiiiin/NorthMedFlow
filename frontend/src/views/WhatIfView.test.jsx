import { describe, it, expect, vi, beforeEach } from 'vitest'
import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import WhatIfView from './WhatIfView'
import { fetchCommunities, fetchWhatIf } from '../api/client'

vi.mock('../api/client', () => ({
  fetchCommunities: vi.fn(),
  fetchWhatIf: vi.fn(),
}))

function explanation(overrides) {
  return {
    facility_id: 'facility-1',
    product_id: 'product-1',
    facility_name: 'Iqaluit Health Centre',
    product_name: 'N95 Respirators',
    status: 'top_up',
    rank: 12,
    recommendation: 'Ship 20 boxes of N95 Respirators to Iqaluit Health Centre.',
    reasons: [],
    caveats: [],
    ...overrides,
  }
}

function plan(overrides) {
  return {
    status: 'Optimal',
    allocations: [],
    capacity_used_kg: {},
    excluded: [],
    notes: [],
    explanations: [explanation()],
    facility_summaries: [],
    ...overrides,
  }
}

const facilities = [
  { id: 'facility-1', name: 'Iqaluit Health Centre' },
  { id: 'facility-2', name: 'Churchill Community Health Centre' },
]

describe('WhatIfView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchCommunities.mockResolvedValue(facilities)
  })

  it('loads facilities into the scenario picker', async () => {
    render(<WhatIfView />)

    const select = await screen.findByLabelText('Facility')
    expect(within(select).getByText('Iqaluit Health Centre')).toBeInTheDocument()
    expect(within(select).getByText('Churchill Community Health Centre')).toBeInTheDocument()
  })

  it('shows a validation error instead of calling the API when no facility is chosen', async () => {
    const user = userEvent.setup()
    render(<WhatIfView />)

    await screen.findByLabelText('Facility')
    await user.click(screen.getByRole('button', { name: 'Run simulation' }))

    expect(await screen.findByText('Choose a facility for every disruption.')).toBeInTheDocument()
    expect(fetchWhatIf).not.toHaveBeenCalled()
  })

  it('shows a validation error when reduced capacity has no chosen percent', async () => {
    const user = userEvent.setup()
    render(<WhatIfView />)

    await user.selectOptions(await screen.findByLabelText('Facility'), 'facility-1')
    await user.selectOptions(screen.getByLabelText('Scenario'), 'reduced_capacity')
    await user.click(screen.getByRole('button', { name: 'Run simulation' }))

    expect(await screen.findByText(/needs a value/i)).toBeInTheDocument()
    expect(fetchWhatIf).not.toHaveBeenCalled()
  })

  it('runs the simulation and shows what changed between the baseline and simulated plans', async () => {
    const user = userEvent.setup()
    fetchWhatIf.mockResolvedValue({
      baseline: plan({ explanations: [explanation({ status: 'top_up', rank: 12 })] }),
      simulated: plan({
        explanations: [
          explanation({
            status: 'urgent',
            rank: 1,
            recommendation: 'Ship 80 boxes of N95 Respirators to Iqaluit Health Centre.',
          }),
        ],
      }),
      disruptions_applied: [{ scenario_type: 'restricted_route', facility_id: 'facility-1' }],
    })

    render(<WhatIfView />)

    await user.selectOptions(await screen.findByLabelText('Facility'), 'facility-1')
    await user.selectOptions(screen.getByLabelText('Scenario'), 'restricted_route')
    await user.click(screen.getByRole('button', { name: 'Run simulation' }))

    expect(await screen.findByText('1 item changed because of this disruption.')).toBeInTheDocument()
    expect(screen.getByText('N95 Respirators at Iqaluit Health Centre')).toBeInTheDocument()
    expect(screen.getByText('Ship 80 boxes of N95 Respirators to Iqaluit Health Centre.')).toBeInTheDocument()
    expect(fetchWhatIf).toHaveBeenCalledWith([
      { scenario_type: 'restricted_route', facility_id: 'facility-1', magnitude: null },
    ])
  })

  it('shows the priority change even when the status stayed the same', async () => {
    // A real bug found testing live: a disruption can bump an item's rank
    // without changing its status (e.g. still "urgent" but now #19 instead
    // of #23), and showing only the status pill made that look like nothing
    // changed at all.
    const user = userEvent.setup()
    fetchWhatIf.mockResolvedValue({
      baseline: plan({ explanations: [explanation({ status: 'urgent', rank: 23 })] }),
      simulated: plan({ explanations: [explanation({ status: 'urgent', rank: 19 })] }),
      disruptions_applied: [{ scenario_type: 'restricted_route', facility_id: 'facility-2' }],
    })

    render(<WhatIfView />)

    await user.selectOptions(await screen.findByLabelText('Facility'), 'facility-2')
    await user.selectOptions(screen.getByLabelText('Scenario'), 'restricted_route')
    await user.click(screen.getByRole('button', { name: 'Run simulation' }))

    expect(await screen.findByText('Priority #23 → #19')).toBeInTheDocument()
  })

  it('shows a message when nothing in the plan changed', async () => {
    const user = userEvent.setup()
    fetchWhatIf.mockResolvedValue({
      baseline: plan(),
      simulated: plan(),
      disruptions_applied: [],
    })

    render(<WhatIfView />)

    await user.selectOptions(await screen.findByLabelText('Facility'), 'facility-1')
    await user.click(screen.getByRole('button', { name: 'Run simulation' }))

    expect(
      await screen.findByText(/didn.t change any item.s status or rank/i),
    ).toBeInTheDocument()
  })

  it('shows a request error when the simulation call fails', async () => {
    const user = userEvent.setup()
    fetchWhatIf.mockRejectedValue(new Error('Network error'))

    render(<WhatIfView />)

    await user.selectOptions(await screen.findByLabelText('Facility'), 'facility-1')
    await user.click(screen.getByRole('button', { name: 'Run simulation' }))

    expect(
      await screen.findByText(/Failed to run the simulation: Network error/),
    ).toBeInTheDocument()
  })

  it('allows adding a second disruption, up to the limit of two', async () => {
    const user = userEvent.setup()
    render(<WhatIfView />)

    await screen.findByLabelText('Facility')
    await user.click(screen.getByRole('button', { name: '+ Add another disruption' }))

    expect(screen.getByText('Disruption 2')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '+ Add another disruption' })).not.toBeInTheDocument()

    await user.click(screen.getAllByRole('button', { name: 'Remove' })[0])
    expect(screen.queryByText('Disruption 2')).not.toBeInTheDocument()
  })

  describe('printable report', () => {
    async function runASimulation(user) {
      fetchWhatIf.mockResolvedValue({
        baseline: plan({ explanations: [explanation({ status: 'top_up', rank: 12 })] }),
        simulated: plan({ explanations: [explanation({ status: 'urgent', rank: 1 })] }),
        disruptions_applied: [{ scenario_type: 'restricted_route', facility_id: 'facility-1' }],
      })
      render(<WhatIfView />)
      await user.selectOptions(await screen.findByLabelText('Facility'), 'facility-1')
      await user.selectOptions(screen.getByLabelText('Scenario'), 'restricted_route')
      await user.click(screen.getByRole('button', { name: 'Run simulation' }))
      await screen.findByText('1 item changed because of this disruption.')
    }

    it('swaps the whole page for the simulated plan report while printing', async () => {
      const user = userEvent.setup()
      await runASimulation(user)

      act(() => {
        window.dispatchEvent(new Event('beforeprint'))
      })

      expect(screen.getByText('What-If Simulated Shipment Plan')).toBeInTheDocument()
      expect(screen.getByText(/Restricted route at Iqaluit Health Centre/)).toBeInTheDocument()
      expect(screen.getByText('Ship 20 boxes of N95 Respirators to Iqaluit Health Centre.')).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Run simulation' })).not.toBeInTheDocument()

      act(() => {
        window.dispatchEvent(new Event('afterprint'))
      })

      expect(await screen.findByRole('button', { name: 'Run simulation' })).toBeInTheDocument()
    })

    it('calls window.print when "Print report" is clicked', async () => {
      const user = userEvent.setup()
      const printSpy = vi.spyOn(window, 'print').mockImplementation(() => {})
      await runASimulation(user)

      await user.click(screen.getByRole('button', { name: 'Print report' }))

      expect(printSpy).toHaveBeenCalledTimes(1)
      printSpy.mockRestore()
    })
  })
})
