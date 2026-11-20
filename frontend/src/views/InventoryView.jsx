import { useEffect, useMemo, useState } from 'react'
import { fetchCommunities, fetchInventory, fetchSupplies } from '../api/client'
import PageHeader from '../components/PageHeader'

const PAGE_SIZE = 50

/** Stock as a bar, with the reorder point marked. */
function StockLevel({ quantity, reorderPoint }) {
  const max = Math.max(quantity, reorderPoint * 2, 1)
  const low = quantity <= reorderPoint
  return (
    <div className="flex items-center gap-2">
      <div
        className="relative h-2.5 w-28 rounded-sm bg-paper"
        title={`${quantity} on hand, reorder at ${reorderPoint}`}
      >
        <div
          className="absolute inset-y-0 left-0 rounded-sm"
          style={{
            width: `${(quantity / max) * 100}%`,
            background: low ? 'var(--color-critical)' : 'var(--color-stable)',
          }}
        />
        <div
          className="absolute -inset-y-0.5 w-0.5 rounded bg-ink"
          style={{ left: `${(reorderPoint / max) * 100}%` }}
        />
      </div>
      {low && <span className="text-xs font-semibold text-critical">Reorder</span>}
    </div>
  )
}

function InventoryView() {
  const [rows, setRows] = useState([])
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [query, setQuery] = useState('')
  const [facility, setFacility] = useState('all')
  const [lowOnly, setLowOnly] = useState(false)
  const [page, setPage] = useState(0)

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
            category: supplyById.get(item.product_id)?.category ?? null,
            quantityOnHand: item.quantity_on_hand,
            reorderPoint: item.reorder_point,
          })),
        )
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  // Any change to what's being searched/filtered can shrink the result set
  // out from under the current page, so land back on page 1 rather than
  // risk showing an empty page that still has matches on an earlier one.
  useEffect(() => {
    setPage(0)
  }, [query, facility, lowOnly])

  const facilities = useMemo(
    () => [...new Set(rows.map((r) => r.facilityName))].sort(),
    [rows],
  )

  const header = (
    <PageHeader
      title="Inventory"
      description="Stock on hand at each facility, measured against its reorder point."
    />
  )

  if (loading) {
    return (
      <div className="space-y-6">
        {header}
        <p className="text-ink-soft">Loading inventory...</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="space-y-6">
        {header}
        <p className="rounded-lg border-l-4 border-critical bg-critical-tint p-4 font-medium text-critical">
          Failed to load inventory: {error}
        </p>
      </div>
    )
  }

  const lowCount = rows.filter((r) => r.quantityOnHand <= r.reorderPoint).length
  const needle = query.trim().toLowerCase()
  const visible = rows
    .filter((r) => facility === 'all' || r.facilityName === facility)
    .filter((r) => !lowOnly || r.quantityOnHand <= r.reorderPoint)
    .filter(
      (r) =>
        !needle ||
        r.productName.toLowerCase().includes(needle) ||
        r.facilityName.toLowerCase().includes(needle) ||
        (r.category ?? '').toLowerCase().includes(needle),
    )
  const pageCount = Math.max(1, Math.ceil(visible.length / PAGE_SIZE))
  const currentPage = Math.min(page, pageCount - 1)
  const pageStart = currentPage * PAGE_SIZE
  const visiblePage = visible.slice(pageStart, pageStart + PAGE_SIZE)

  return (
    <div className="space-y-6">
      {header}

      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-line bg-panel p-3">
        <label className="flex min-w-56 flex-1 items-center gap-2 text-sm">
          <span className="sr-only">Search inventory</span>
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search products, facilities or categories"
            className="w-full rounded-md border border-line bg-paper px-3 py-1.5 placeholder:text-ink-faint"
          />
        </label>
        <label className="flex items-center gap-2 text-sm text-ink-soft">
          Facility
          <select
            value={facility}
            onChange={(e) => setFacility(e.target.value)}
            className="rounded-md border border-line bg-paper px-2 py-1.5 text-ink"
          >
            <option value="all">All facilities</option>
            {facilities.map((f) => (
              <option key={f} value={f}>
                {f}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={lowOnly}
            onChange={(e) => setLowOnly(e.target.checked)}
            className="h-4 w-4 accent-[var(--color-ink)]"
          />
          At or below reorder point
          <span className="figures rounded-full bg-critical-tint px-2 text-xs font-semibold text-critical">
            {lowCount}
          </span>
        </label>
      </div>

      <div className="overflow-x-auto rounded-lg border border-line bg-panel">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-line text-xs text-ink-soft">
            <tr>
              <th className="px-4 py-2.5 font-medium">Facility</th>
              <th className="px-4 py-2.5 font-medium">Product</th>
              <th className="px-4 py-2.5 text-right font-medium">Quantity on hand</th>
              <th className="px-4 py-2.5 text-right font-medium">Reorder point</th>
              <th className="px-4 py-2.5 font-medium">Stock level</th>
            </tr>
          </thead>
          <tbody>
            {visiblePage.map((row) => (
              <tr key={row.id} className="border-t border-line/70 hover:bg-paper/60">
                <td className="px-4 py-2.5">{row.facilityName}</td>
                <td className="px-4 py-2.5">
                  <div className="font-medium">{row.productName}</div>
                  {row.category && <div className="text-xs text-ink-soft">{row.category}</div>}
                </td>
                <td className="figures px-4 py-2.5 text-right">{row.quantityOnHand}</td>
                <td className="figures px-4 py-2.5 text-right text-ink-soft">{row.reorderPoint}</td>
                <td className="px-4 py-2.5">
                  <StockLevel quantity={row.quantityOnHand} reorderPoint={row.reorderPoint} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {visible.length === 0 && (
          <p className="border-t border-line p-5 text-sm text-ink-soft">
            {rows.length === 0
              ? 'No inventory records yet.'
              : 'No inventory matches these filters.'}
          </p>
        )}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-ink-soft">
        <span>
          Showing {visible.length === 0 ? 0 : pageStart + 1}-
          {Math.min(pageStart + PAGE_SIZE, visible.length)} of {visible.length} inventory records
          {rows.length !== visible.length && ` (${rows.length} total)`}.
        </span>
        {pageCount > 1 && (
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setPage((p) => Math.max(0, p - 1))}
              disabled={currentPage === 0}
              className="font-medium text-ink underline disabled:text-ink-faint disabled:no-underline"
            >
              Previous
            </button>
            <span className="figures">
              Page {currentPage + 1} of {pageCount}
            </span>
            <button
              type="button"
              onClick={() => setPage((p) => Math.min(pageCount - 1, p + 1))}
              disabled={currentPage >= pageCount - 1}
              className="font-medium text-ink underline disabled:text-ink-faint disabled:no-underline"
            >
              Next
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

export default InventoryView
