import { render, screen } from '@testing-library/react'
import { vi } from 'vitest'
import { fetchCommunities } from '../api/client'
import CommunityView from './CommunityView'

vi.mock('../api/client')

describe('CommunityView', () => {
  it('renders a row per community once loaded', async () => {
    fetchCommunities.mockResolvedValue([
      {
        id: '1',
        name: 'Iqaluit General Hospital',
        community: 'Iqaluit',
        province_territory: 'Nunavut',
      },
    ])

    render(<CommunityView />)

    expect(await screen.findByText('Iqaluit General Hospital')).toBeInTheDocument()
    expect(screen.getByText('Iqaluit')).toBeInTheDocument()
    expect(screen.getByText('Nunavut')).toBeInTheDocument()
  })

  it('shows an error message when the request fails', async () => {
    fetchCommunities.mockRejectedValue(new Error('network down'))

    render(<CommunityView />)

    expect(await screen.findByText(/failed to load communities/i)).toBeInTheDocument()
  })
})
