import { render, screen, within } from '@testing-library/react'
import { vi } from 'vitest'
import { fetchCommunities, fetchPriorities } from '../api/client'
import CommunityView from './CommunityView'

vi.mock('../api/client')

describe('CommunityView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchPriorities.mockResolvedValue([])
  })

  it('renders a row per community once loaded', async () => {
    fetchCommunities.mockResolvedValue([
      {
        id: '1',
        name: 'Iqaluit General Hospital',
        community: 'Iqaluit',
        province_territory: 'Nunavut',
        latitude: 63.75,
        longitude: -68.52,
      },
    ])

    render(<CommunityView />)

    const table = await screen.findByRole('table')
    expect(within(table).getByText('Iqaluit General Hospital')).toBeInTheDocument()
    expect(within(table).getByText('Iqaluit')).toBeInTheDocument()
    expect(within(table).getByText('Nunavut')).toBeInTheDocument()
    expect(within(table).getByText('63.75°N, 68.52°W')).toBeInTheDocument()
  })

  it('shows supply status when priorities are available', async () => {
    fetchCommunities.mockResolvedValue([
      { id: '1', name: 'Churchill Health Centre', community: 'Churchill', province_territory: 'Manitoba' },
    ])
    fetchPriorities.mockResolvedValue([
      { facility_id: '1', community: 'Churchill', buffer_days: -2, priority_score: 30 },
    ])

    render(<CommunityView />)

    const table = await screen.findByRole('table')
    expect(within(table).getByText('Critical')).toBeInTheDocument()
  })

  it('still lists communities if priorities fail to load', async () => {
    fetchCommunities.mockResolvedValue([
      { id: '1', name: 'Inuvik Health Centre', community: 'Inuvik', province_territory: 'Northwest Territories' },
    ])
    fetchPriorities.mockRejectedValue(new Error('priorities down'))

    render(<CommunityView />)

    expect(await screen.findByText('Inuvik Health Centre')).toBeInTheDocument()
  })

  it('shows an error message when the request fails', async () => {
    fetchCommunities.mockRejectedValue(new Error('network down'))

    render(<CommunityView />)

    expect(await screen.findByText(/failed to load communities/i)).toBeInTheDocument()
  })
})
