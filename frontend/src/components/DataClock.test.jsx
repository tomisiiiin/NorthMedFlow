import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import DataClock from './DataClock'
import { advanceLiveData, fetchLiveStatus } from '../api/client'

vi.mock('../api/client', () => ({
  fetchLiveStatus: vi.fn(),
  advanceLiveData: vi.fn(),
}))

describe('DataClock', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows how current the data is, with no button when it is up to date', async () => {
    fetchLiveStatus.mockResolvedValue({ data_as_of: '2026-11-28', today: '2026-11-28', days_behind: 0 })

    render(<DataClock reload={vi.fn()} />)

    expect(await screen.findByText(/Data as of/)).toBeInTheDocument()
    expect(screen.getByText('Nov 28, 2026')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Update' })).not.toBeInTheDocument()
  })

  it('says how many days behind it is and offers an update', async () => {
    fetchLiveStatus.mockResolvedValue({ data_as_of: '2026-11-25', today: '2026-11-28', days_behind: 3 })

    render(<DataClock reload={vi.fn()} />)

    expect(await screen.findByText(/3 days behind/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Update' })).toBeInTheDocument()
  })

  it('catches up in 14-day steps until current, then reloads the page', async () => {
    fetchLiveStatus.mockResolvedValue({ data_as_of: '2026-11-01', today: '2026-11-28', days_behind: 27 })
    advanceLiveData
      .mockResolvedValueOnce({ days_added: 14, data_as_of: '2026-11-15', days_behind: 13, days: [] })
      .mockResolvedValueOnce({ days_added: 13, data_as_of: '2026-11-28', days_behind: 0, days: [] })
    const reload = vi.fn()

    render(<DataClock reload={reload} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Update' }))

    await waitFor(() => expect(reload).toHaveBeenCalledTimes(1))
    expect(advanceLiveData).toHaveBeenCalledTimes(2)
  })

  it('shows an error and keeps the button if the update fails', async () => {
    fetchLiveStatus.mockResolvedValue({ data_as_of: '2026-11-25', today: '2026-11-28', days_behind: 3 })
    advanceLiveData.mockRejectedValue(new Error('backend down'))
    const reload = vi.fn()

    render(<DataClock reload={reload} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Update' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Update failed: backend down')
    expect(reload).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Update' })).toBeEnabled()
  })

  it('says plainly when another update is already running', async () => {
    fetchLiveStatus.mockResolvedValue({ data_as_of: '2026-11-25', today: '2026-11-28', days_behind: 3 })
    advanceLiveData.mockRejectedValue(new Error('A data update is already running elsewhere.'))

    render(<DataClock reload={vi.fn()} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Update' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('A data update is already running elsewhere.')
    expect(screen.getByRole('alert')).not.toHaveTextContent('Update failed')
  })

  it('renders nothing when there is no data yet', async () => {
    fetchLiveStatus.mockResolvedValue({ data_as_of: null, today: '2026-11-28', days_behind: null })

    const { container } = render(<DataClock reload={vi.fn()} />)

    await waitFor(() => expect(fetchLiveStatus).toHaveBeenCalled())
    expect(container).toBeEmptyDOMElement()
  })
})
