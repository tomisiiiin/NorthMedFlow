import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import { fetchCommunities, fetchPriorities } from '../api/client'
import RiskView from './RiskView'

vi.mock('../api/client', () => ({
  fetchCommunities: vi.fn(),
  fetchPriorities: vi.fn(),
}))

const communities = [
  { id: 'a', name: 'Churchill Health Centre', community: 'Churchill', province_territory: 'Manitoba' },
]

const priorities = [
  {
    facility_id: 'a',
    product_id: 'p1',
    community: 'Churchill',
    product_name: 'IV Fluid Bags',
    category: 'IV Supplies',
    criticality: 'vital',
    days_remaining: 3,
    delivery_time_days: 8,
    buffer_days: -5,
    priority_score: 35,
  },
  {
    facility_id: 'a',
    product_id: 'p2',
    community: 'Churchill',
    product_name: 'Medical Tape',
    category: 'Wound Care',
    criticality: 'non_essential',
    days_remaining: 40,
    delivery_time_days: 8,
    buffer_days: 32,
    priority_score: -22,
  },
]

describe('RiskView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('displays the Risk View heading', async () => {
    fetchCommunities.mockResolvedValue(communities)
    fetchPriorities.mockResolvedValue(priorities)

    render(<RiskView />)

    expect(screen.getByRole('heading', { name: 'Risk View' })).toBeInTheDocument()
    expect(await screen.findByText('Risk by community and supply type')).toBeInTheDocument()
  })

  it('colours the heat grid by the worst supply in each cell', async () => {
    fetchCommunities.mockResolvedValue(communities)
    fetchPriorities.mockResolvedValue(priorities)

    render(<RiskView />)

    const grid = (await screen.findAllByRole('table'))[0]
    const row = within(grid).getByRole('row', { name: /Churchill/ })
    expect(within(row).getByText('1 of 1')).toHaveClass('bg-critical')
    expect(within(row).getByText('1 ok')).toHaveClass('bg-stable-tint')
  })

  it('lists vital supplies that are at risk', async () => {
    fetchCommunities.mockResolvedValue(communities)
    fetchPriorities.mockResolvedValue(priorities)

    render(<RiskView />)

    const list = (await screen.findByText('Vital supplies at risk')).closest('section')
    expect(within(list).getByText('IV Fluid Bags')).toBeInTheDocument()
    expect(within(list).queryByText('Medical Tape')).not.toBeInTheDocument()
  })

  it('explains when nothing can be scored yet', async () => {
    fetchCommunities.mockResolvedValue(communities)
    fetchPriorities.mockResolvedValue([])

    render(<RiskView />)

    expect(await screen.findByText(/No supplies can be scored yet/)).toBeInTheDocument()
  })

  it('shows an error message when the request fails', async () => {
    fetchCommunities.mockRejectedValue(new Error('network down'))
    fetchPriorities.mockResolvedValue([])

    render(<RiskView />)

    expect(await screen.findByText(/Failed to load risk data/)).toBeInTheDocument()
  })
})
