
import { useEffect, useState } from 'react'
import {
  fetchCommunities,
  fetchSupplies,
  fetchInventory,
  fetchPriorities,
} from '../api/client'

function SummaryCard({ title, value }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-5">
      <p className="text-sm text-slate-500">{title}</p>
      <p className="mt-2 text-2xl font-semibold">{value}</p>
    </div>
  )
}

function DashboardView() {
  const [data, setData] = useState({
    communities: [],
    supplies: [],
    inventory: [],
    priorities: [],
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    Promise.all([
      fetchCommunities(),
      fetchSupplies(),
      fetchInventory(),
      fetchPriorities(),
    ])
      .then(([communities, supplies, inventory, priorities]) => {
        setData({ communities, supplies, inventory, priorities })
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return <p className="text-slate-500">Loading dashboard...</p>
  }

  if (error) {
    return (
      <p className="text-red-600">
        Failed to load dashboard: {error}
      </p>
    )
  }

  const rankedSupplies = data.priorities.filter(
    (item) => item.priority_score !== null,
  )

  const topPriority = rankedSupplies.find(
    (item) => item.priority_rank === 1,
  )

  const formatNumber = (value) =>
    value == null ? '—' : Number(value).toFixed(1)

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold text-slate-800">
          Dashboard
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Overview of medical supplies across northern communities.
        </p>
      </div>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <SummaryCard
          title="Communities"
          value={data.communities.length}
        />
        <SummaryCard
          title="Medical Supplies"
          value={data.supplies.length}
        />
        <SummaryCard
          title="Inventory Records"
          value={data.inventory.length}
        />
      </section>

      <section>
        <h2 className="mb-4 text-xl font-semibold">
          Prioritized Supplies
        </h2>

        {data.priorities.length === 0 ? (
          <p className="rounded-lg border border-slate-200 bg-white p-5 text-slate-500">
            No inventory records are available yet.
          </p>
        ) : rankedSupplies.length === 0 ? (
          <p className="rounded-lg border border-slate-200 bg-white p-5 text-slate-500">
            Priority rankings are not available yet. More usage and
            delivery history is needed.
          </p>
        ) : (
          <>
            {topPriority && (
              <div className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-4">
                <p className="text-sm font-medium text-amber-900">
                  Ship first: {topPriority.product_name} to{' '}
                  {topPriority.community}
                </p>
                <p className="mt-1 text-xs text-amber-700">
                  {formatNumber(topPriority.days_remaining)} days of stock
                  remaining, {formatNumber(topPriority.delivery_time_days)}-day
                  delivery time.
                </p>
              </div>
            )}

            <p className="mb-3 text-sm text-slate-500">
              Supplies are ranked by urgency. A higher priority score
              indicates greater urgency.
            </p>

            <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="p-3">Rank</th>
                    <th className="p-3">Community</th>
                    <th className="p-3">Product</th>
                    <th className="p-3">Stock</th>
                    <th className="p-3">Days Remaining</th>
                    <th className="p-3">Delivery Days</th>
                    <th className="p-3">Priority Score</th>
                  </tr>
                </thead>
                <tbody>
                  {rankedSupplies.map((item) => (
                    <tr
                      key={`${item.facility_id}-${item.product_id}`}
                      className="border-t border-slate-100"
                    >
                      <td className="p-3">{item.priority_rank}</td>
                      <td className="p-3">{item.community}</td>
                      <td className="p-3">
                        <div className="font-medium">{item.product_name}</div>
                        <div className="text-xs text-slate-500">
                          {item.criticality}
                        </div>
                      </td>
                      <td className="p-3">{item.quantity_on_hand}</td>
                      <td className="p-3">
                        {formatNumber(item.days_remaining)}
                      </td>
                      <td className="p-3">
                        {formatNumber(item.delivery_time_days)}
                      </td>
                      <td className="p-3 font-semibold">
                        {formatNumber(item.priority_score)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {rankedSupplies.length < data.priorities.length && (
              <p className="mt-3 text-sm text-slate-500">
                {data.priorities.length - rankedSupplies.length} records
                could not be ranked because usage or delivery history
                is missing.
              </p>
            )}
          </>
        )}
      </section>
    </div>
  )
}

export default DashboardView
