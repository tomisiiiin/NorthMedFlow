import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {
  fetchCommunities,
  fetchForecast,
  fetchPriorities,
  fetchStockoutRisk,
} from '../api/client'
import RiskView from './RiskView'

vi.mock('../api/client', () => ({
  fetchCommunities: vi.fn(),
  fetchPriorities: vi.fn(),
  fetchForecast: vi.fn(),
  fetchStockoutRisk: vi.fn(),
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

  describe('ML predictions on a vital-at-risk row', () => {
    const user = userEvent.setup()

    it('fetches and shows the forecast and risk prediction when a row is clicked', async () => {
      fetchCommunities.mockResolvedValue(communities)
      fetchPriorities.mockResolvedValue(priorities)
      fetchForecast.mockResolvedValue({
        facility_id: 'a',
        product_id: 'p1',
        predicted_daily_usage: 12.345,
        model: 'Moving Average (7-day)',
      })
      fetchStockoutRisk.mockResolvedValue({
        facility_id: 'a',
        product_id: 'p1',
        at_risk: true,
        probability: 0.874,
        model: 'XGBoost',
      })

      render(<RiskView />)

      const row = await screen.findByRole('button', { name: /IV Fluid Bags/ })
      await user.click(row)

      expect(fetchForecast).toHaveBeenCalledWith('a', 'p1')
      expect(fetchStockoutRisk).toHaveBeenCalledWith('a', 'p1')
      expect(await screen.findByText('12.3 units/day')).toBeInTheDocument()

      const panel = screen.getByText(/Stockout risk/).closest('dl')
      expect(within(panel).getByText(/At risk/)).toBeInTheDocument()
      expect(within(panel).getByText('(87%)')).toBeInTheDocument()
    })

    it('collapses the panel when the same row is clicked again', async () => {
      fetchCommunities.mockResolvedValue(communities)
      fetchPriorities.mockResolvedValue(priorities)
      fetchForecast.mockResolvedValue({
        facility_id: 'a',
        product_id: 'p1',
        predicted_daily_usage: 5,
        model: 'Moving Average (7-day)',
      })
      fetchStockoutRisk.mockResolvedValue({
        facility_id: 'a',
        product_id: 'p1',
        at_risk: false,
        probability: 0.1,
        model: 'XGBoost',
      })

      render(<RiskView />)

      const row = await screen.findByRole('button', { name: /IV Fluid Bags/ })
      await user.click(row)
      expect(await screen.findByText('5.0 units/day')).toBeInTheDocument()

      await user.click(row)
      expect(screen.queryByText('5.0 units/day')).not.toBeInTheDocument()
    })

    it('shows an error if the ML prediction request fails', async () => {
      fetchCommunities.mockResolvedValue(communities)
      fetchPriorities.mockResolvedValue(priorities)
      fetchForecast.mockRejectedValue(new Error('/ml/forecast failed: 404'))
      fetchStockoutRisk.mockResolvedValue({
        facility_id: 'a',
        product_id: 'p1',
        at_risk: false,
        probability: 0.1,
        model: 'XGBoost',
      })

      render(<RiskView />)

      const row = await screen.findByRole('button', { name: /IV Fluid Bags/ })
      await user.click(row)

      expect(
        await screen.findByText(/Could not load ML predictions/),
      ).toBeInTheDocument()
    })
  })
})
