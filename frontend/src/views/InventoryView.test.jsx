import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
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
    fetchSupplies.mockResolvedValue([{ id: 'prod-1', name: 'N95 Respirators', category: 'PPE' }])

    render(<InventoryView />)

    const table = await screen.findByRole('table')
    expect(within(table).getByText('Iqaluit General Hospital')).toBeInTheDocument()
    expect(within(table).getByText('N95 Respirators')).toBeInTheDocument()
    expect(within(table).getByText('42')).toBeInTheDocument()
    expect(within(table).getByText('10')).toBeInTheDocument()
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

    const table = await screen.findByRole('table')
    expect(within(table).getByText('Unknown facility')).toBeInTheDocument()
    expect(within(table).getByText('Unknown product')).toBeInTheDocument()
  })

  it('can show only lines at or below their reorder point', async () => {
    const user = userEvent.setup()
    fetchInventory.mockResolvedValue([
      { id: 'inv-1', facility_id: 'f', product_id: 'low', quantity_on_hand: 3, reorder_point: 10 },
      { id: 'inv-2', facility_id: 'f', product_id: 'ok', quantity_on_hand: 50, reorder_point: 10 },
    ])
    fetchCommunities.mockResolvedValue([{ id: 'f', name: 'Churchill Health Centre' }])
    fetchSupplies.mockResolvedValue([
      { id: 'low', name: 'Syringes' },
      { id: 'ok', name: 'Medical Tape' },
    ])

    render(<InventoryView />)

    await user.click(await screen.findByRole('checkbox', { name: /At or below reorder point/ }))

    const table = screen.getByRole('table')
    expect(within(table).getByText('Syringes')).toBeInTheDocument()
    expect(within(table).queryByText('Medical Tape')).not.toBeInTheDocument()
  })

  it('paginates inventory 50 rows at a time, like Gmail pages mail', async () => {
    const user = userEvent.setup()
    fetchInventory.mockResolvedValue(
      Array.from({ length: 75 }, (_, i) => ({
        id: `inv-${i + 1}`,
        facility_id: 'f',
        product_id: `p-${i + 1}`,
        quantity_on_hand: 10,
        reorder_point: 5,
      })),
    )
    fetchCommunities.mockResolvedValue([{ id: 'f', name: 'Churchill Health Centre' }])
    fetchSupplies.mockResolvedValue(
      Array.from({ length: 75 }, (_, i) => ({ id: `p-${i + 1}`, name: `Item ${i + 1}` })),
    )

    render(<InventoryView />)

    const table = await screen.findByRole('table')
    expect(within(table).getByText('Item 1')).toBeInTheDocument()
    expect(within(table).queryByText('Item 51')).not.toBeInTheDocument()
    expect(screen.getByText(/Showing 1-50 of 75 inventory records/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Next' }))

    expect(within(table).getByText('Item 51')).toBeInTheDocument()
    expect(within(table).queryByText('Item 1')).not.toBeInTheDocument()
    expect(screen.getByText(/Showing 51-75 of 75 inventory records/)).toBeInTheDocument()
  })

  it('shows an error message when any request fails', async () => {
    fetchInventory.mockRejectedValue(new Error('network down'))
    fetchCommunities.mockResolvedValue([])
    fetchSupplies.mockResolvedValue([])

    render(<InventoryView />)

    expect(await screen.findByText(/failed to load inventory/i)).toBeInTheDocument()
  })
})
