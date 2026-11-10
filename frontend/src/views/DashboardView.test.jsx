import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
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

// react-globe.gl needs real WebGL, which jsdom can't provide - see
// src/components/map/GlobeMapModal.test.jsx for its own dedicated tests.
// Here we only need to confirm the Dashboard's button actually opens it.
vi.mock('react-globe.gl', () => ({
  default: () => <div data-testid="mock-globe" />,
}))

function priority(overrides) {
  return {
    facility_id: 1,
    product_id: 1,
    priority_rank: 1,
    community: 'Iqaluit',
    product_name: 'Medical Gloves',
    category: 'PPE',
    criticality: 'vital',
    quantity_on_hand: 100,
    days_remaining: 5,
    delivery_time_days: 3,
    buffer_days: 2,
    priority_score: 25,
    ...overrides,
  }
}

function mockApi({ communities = [], supplies = [], inventory = [], priorities = [] }) {
  fetchCommunities.mockResolvedValue(communities)
  fetchSupplies.mockResolvedValue(supplies)
  fetchInventory.mockResolvedValue(inventory)
  fetchPriorities.mockResolvedValue(priorities)
}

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

  it('displays summary totals and prioritized supplies', async () => {
    mockApi({
      communities: [{ id: 1 }, { id: 2 }],
      supplies: [{ id: 1 }, { id: 2 }, { id: 3 }],
      inventory: [{ id: 1 }],
      priorities: [priority()],
    })

    render(<DashboardView />)

    expect(await screen.findByText('Prioritized Supplies')).toBeInTheDocument()

    const overview = screen.getByRole('region', { name: 'Status overview' })
    expect(within(overview).getByText('Communities').nextSibling).toHaveTextContent('2')
    expect(within(overview).getByText('Medical supplies').nextSibling).toHaveTextContent('3')
    expect(within(overview).getByText('Inventory records').nextSibling).toHaveTextContent('1')

    const table = screen.getByRole('table')
    expect(within(table).getByText('Iqaluit')).toBeInTheDocument()
    expect(within(table).getByText('Medical Gloves')).toBeInTheDocument()
    expect(within(table).getByText('At risk')).toBeInTheDocument()
  })

  it('shows a "ship first" callout naming the rank-1 item', async () => {
    mockApi({
      communities: [{ id: 1 }],
      priorities: [
        priority({
          community: 'Churchill',
          product_name: 'N95 Respirators',
          quantity_on_hand: 10,
          days_remaining: 2,
          delivery_time_days: 7,
          buffer_days: -5,
          priority_score: 40,
        }),
      ],
    })

    render(<DashboardView />)

    const callout = await screen.findByRole('region', { name: 'Ship first' })
    expect(within(callout).getByText('N95 Respirators to Churchill')).toBeInTheDocument()
    expect(within(callout).getByText('5.0 days short')).toBeInTheDocument()
  })

  it('does not show the "ship first" callout when nothing has rank 1', async () => {
    mockApi({
      communities: [{ id: 1 }],
      priorities: [priority({ priority_rank: null })],
    })

    render(<DashboardView />)

    expect(await screen.findByText('Prioritized Supplies')).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Ship first' })).not.toBeInTheDocument()
  })

  it('puts communities with coordinates on the map, coloured by status', async () => {
    mockApi({
      communities: [
        { id: 'a', name: 'Iqaluit Health Centre', community: 'Iqaluit', province_territory: 'Nunavut', latitude: 63.7, longitude: -68.5 },
        { id: 'b', name: 'Inuvik Health Centre', community: 'Inuvik', province_territory: 'Northwest Territories', latitude: 68.4, longitude: -133.7 },
      ],
      priorities: [
        priority({ facility_id: 'a', community: 'Iqaluit', buffer_days: -3 }),
        priority({ facility_id: 'b', community: 'Inuvik', buffer_days: 20, priority_rank: 2, priority_score: 10 }),
      ],
    })

    render(<DashboardView />)

    expect(await screen.findByRole('button', { name: 'Iqaluit: Critical' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Inuvik: Stable' })).toBeInTheDocument()
    expect(
      screen.getByText('1 of 2 communities have supplies that run out before the next delivery.'),
    ).toBeInTheDocument()
  })

  it('filters the table to one community when it is selected', async () => {
    const user = userEvent.setup()
    mockApi({
      communities: [
        { id: 'a', community: 'Iqaluit', province_territory: 'Nunavut' },
        { id: 'b', community: 'Inuvik', province_territory: 'Northwest Territories' },
      ],
      priorities: [
        priority({ facility_id: 'a', community: 'Iqaluit', product_name: 'Syringes' }),
        priority({ facility_id: 'b', community: 'Inuvik', product_name: 'Gauze', priority_rank: 2, priority_score: 10 }),
      ],
    })

    render(<DashboardView />)

    const roster = await screen.findByRole('region', { name: 'Communities' })
    await user.click(within(roster).getByRole('button', { name: /Inuvik/ }))

    const table = screen.getByRole('table')
    expect(within(table).getByText('Gauze')).toBeInTheDocument()
    expect(within(table).queryByText('Syringes')).not.toBeInTheDocument()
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

    const callout = await screen.findByRole('region', { name: 'Ship first' })
    expect(within(callout).getByText('N95 Respirators to Churchill')).toBeInTheDocument()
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
    expect(screen.queryByRole('region', { name: 'Ship first' })).not.toBeInTheDocument()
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
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
  })

  it('shows a message when no priority data is available', async () => {
    mockApi({})

    render(<DashboardView />)

    expect(
      await screen.findByText('No inventory records are available yet.'),
    ).toBeInTheDocument()
  })

  it('opens the interactive globe when "Expand to interactive globe" is clicked', async () => {
    mockApi({})
    const user = userEvent.setup()

    render(<DashboardView />)

    await screen.findByText('No inventory records are available yet.')
    await user.click(screen.getByRole('button', { name: 'Expand to interactive globe' }))

    expect(await screen.findByRole('dialog')).toBeInTheDocument()
    expect(screen.getByTestId('mock-globe')).toBeInTheDocument()
  })
})
