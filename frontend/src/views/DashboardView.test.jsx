import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import DashboardView from './DashboardView'
import {
  fetchCommunities,
  fetchSupplies,
  fetchInventory,
  fetchPriorities,
} from '../api/client'

vi.mock('../api/client', () => ({
  fetchCommunities: vi.fn(),
  fetchSupplies: vi.fn(),
  fetchInventory: vi.fn(),
  fetchPriorities: vi.fn(),
}))

describe('DashboardView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows loading state initially', () => {
    fetchCommunities.mockReturnValue(new Promise(() => {}))
    fetchSupplies.mockReturnValue(new Promise(() => {}))
    fetchInventory.mockReturnValue(new Promise(() => {}))
    fetchPriorities.mockReturnValue(new Promise(() => {}))

    render(<DashboardView />)

    expect(screen.getByText('Loading dashboard...')).toBeInTheDocument()
  })

  it('displays summary information and prioritized supplies', async () => {
    fetchCommunities.mockResolvedValue([{ id: 1 }, { id: 2 }])
    fetchSupplies.mockResolvedValue([{ id: 1 }, { id: 2 }, { id: 3 }])
    fetchInventory.mockResolvedValue([{ id: 1 }])
    fetchPriorities.mockResolvedValue([
      {
        facility_id: 1,
        product_id: 1,
        priority_rank: 1,
        community: 'Iqaluit',
        product_name: 'Medical Gloves',
        criticality: 'vital',
        quantity_on_hand: 100,
        days_remaining: 5,
        delivery_time_days: 3,
        priority_score: 25,
      },
    ])

    render(<DashboardView />)

    expect(await screen.findByText('Prioritized Supplies')).toBeInTheDocument()
    expect(screen.getByText('Iqaluit')).toBeInTheDocument()
    expect(screen.getByText('Medical Gloves')).toBeInTheDocument()
    expect(screen.getByText('2')).toBeInTheDocument()
    expect(screen.getByText('3')).toBeInTheDocument()
  })

  it('shows a "ship first" callout naming the rank-1 item', async () => {
    fetchCommunities.mockResolvedValue([{ id: 1 }])
    fetchSupplies.mockResolvedValue([{ id: 1 }])
    fetchInventory.mockResolvedValue([{ id: 1 }])
    fetchPriorities.mockResolvedValue([
      {
        facility_id: 1,
        product_id: 1,
        priority_rank: 1,
        community: 'Churchill',
        product_name: 'N95 Respirators',
        criticality: 'vital',
        quantity_on_hand: 10,
        days_remaining: 2,
        delivery_time_days: 7,
        priority_score: 40,
      },
    ])

    render(<DashboardView />)

    expect(
      await screen.findByText('Ship first: N95 Respirators to Churchill'),
    ).toBeInTheDocument()
  })

  it('does not show the "ship first" callout when nothing has rank 1', async () => {
    fetchCommunities.mockResolvedValue([{ id: 1 }])
    fetchSupplies.mockResolvedValue([{ id: 1 }])
    fetchInventory.mockResolvedValue([{ id: 1 }])
    fetchPriorities.mockResolvedValue([
      {
        facility_id: 1,
        product_id: 1,
        priority_rank: null,
        community: 'Churchill',
        product_name: 'N95 Respirators',
        criticality: 'vital',
        quantity_on_hand: 10,
        days_remaining: 2,
        delivery_time_days: 7,
        priority_score: 40,
      },
    ])

    render(<DashboardView />)

    expect(await screen.findByText('Prioritized Supplies')).toBeInTheDocument()
    expect(screen.queryByText(/Ship first:/)).not.toBeInTheDocument()
  })

  it('shows an error message when the API request fails', async () => {
    fetchCommunities.mockRejectedValue(new Error('Network error'))
    fetchSupplies.mockResolvedValue([])
    fetchInventory.mockResolvedValue([])
    fetchPriorities.mockResolvedValue([])

    render(<DashboardView />)

    expect(
      await screen.findByText(/Failed to load dashboard: Network error/),
    ).toBeInTheDocument()
  })

  it('shows a message when no priority data is available', async () => {
    fetchCommunities.mockResolvedValue([])
    fetchSupplies.mockResolvedValue([])
    fetchInventory.mockResolvedValue([])
    fetchPriorities.mockResolvedValue([])

    render(<DashboardView />)

    expect(
      await screen.findByText('No inventory records are available yet.'),
    ).toBeInTheDocument()
  })
})