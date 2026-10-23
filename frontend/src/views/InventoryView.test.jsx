import { render, screen } from '@testing-library/react'
import { vi } from 'vitest'
import { fetchCommunities, fetchInventory, fetchSupplies } from '../api/client'
import InventoryView from './InventoryView'

vi.mock('../api/client')

describe('InventoryView', () => {
  it('joins facility and product names onto each inventory row', async () => {
    fetchInventory.mockResolvedValue([
      {
        id: 'inv-1',
        facility_id: 'fac-1',
        product_id: 'prod-1',
        quantity_on_hand: 42,
        reorder_point: 10,
      },
    ])
    fetchCommunities.mockResolvedValue([
      { id: 'fac-1', name: 'Iqaluit General Hospital' },
    ])
    fetchSupplies.mockResolvedValue([{ id: 'prod-1', name: 'N95 Respirators' }])

    render(<InventoryView />)

    expect(await screen.findByText('Iqaluit General Hospital')).toBeInTheDocument()
    expect(screen.getByText('N95 Respirators')).toBeInTheDocument()
    expect(screen.getByText('42')).toBeInTheDocument()
    expect(screen.getByText('10')).toBeInTheDocument()
  })

  it('falls back to a placeholder when a facility or product id has no match', async () => {
    fetchInventory.mockResolvedValue([
      {
        id: 'inv-1',
        facility_id: 'missing-facility',
        product_id: 'missing-product',
        quantity_on_hand: 5,
        reorder_point: 1,
      },
    ])
    fetchCommunities.mockResolvedValue([])
    fetchSupplies.mockResolvedValue([])

    render(<InventoryView />)

    expect(await screen.findByText('Unknown facility')).toBeInTheDocument()
    expect(screen.getByText('Unknown product')).toBeInTheDocument()
  })

  it('shows an error message when any request fails', async () => {
    fetchInventory.mockRejectedValue(new Error('network down'))
    fetchCommunities.mockResolvedValue([])
    fetchSupplies.mockResolvedValue([])

    render(<InventoryView />)

    expect(await screen.findByText(/failed to load inventory/i)).toBeInTheDocument()
  })
})
