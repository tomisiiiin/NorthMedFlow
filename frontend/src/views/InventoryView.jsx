import { useEffect, useState } from 'react'
import { fetchCommunities, fetchInventory, fetchSupplies } from '../api/client'

function InventoryView() {
  const [rows, setRows] = useState([])
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // /inventory/ only returns facility_id/product_id UUIDs (see
    // schemas.InventoryResponse) - no joined names. Fetching all three and
    // matching by id client-side instead of changing the API response shape.
    Promise.all([fetchInventory(), fetchCommunities(), fetchSupplies()])
      .then(([inventory, communities, supplies]) => {
        const communityById = new Map(communities.map((c) => [c.id, c]))
        const supplyById = new Map(supplies.map((s) => [s.id, s]))

        setRows(
          inventory.map((item) => ({
            id: item.id,
            facilityName: communityById.get(item.facility_id)?.name ?? 'Unknown facility',
            productName: supplyById.get(item.product_id)?.name ?? 'Unknown product',
            quantityOnHand: item.quantity_on_hand,
            reorderPoint: item.reorder_point,
          })),
        )
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <p>Loading inventory...</p>
  if (error) return <p className="text-red-600">Failed to load inventory: {error}</p>

  return (
    <table className="w-full text-left border-collapse">
      <thead>
        <tr className="border-b border-slate-300 text-sm text-slate-500">
          <th className="py-2 pr-4">Facility</th>
          <th className="py-2 pr-4">Product</th>
          <th className="py-2 pr-4">Quantity on hand</th>
          <th className="py-2 pr-4">Reorder point</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.id} className="border-b border-slate-100">
            <td className="py-2 pr-4">{row.facilityName}</td>
            <td className="py-2 pr-4">{row.productName}</td>
            <td className="py-2 pr-4">{row.quantityOnHand}</td>
            <td className="py-2 pr-4">{row.reorderPoint}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default InventoryView
