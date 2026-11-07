import { useEffect, useMemo, useState } from 'react'
import { fetchCommunities, fetchPriorities } from '../api/client'
import CanadaMap from '../components/map/CanadaMap'
import PageHeader from '../components/PageHeader'
import { StatusBar, StatusPill } from '../components/StatusBadge'
import { buildCommunitySummaries } from '../lib/supplyStatus'

function formatCoordinate(latitude, longitude) {
  if (latitude == null || longitude == null) return 'Not set'
  const lat = `${Math.abs(latitude).toFixed(2)}°${latitude >= 0 ? 'N' : 'S'}`
  const lon = `${Math.abs(longitude).toFixed(2)}°${longitude >= 0 ? 'E' : 'W'}`
  return `${lat}, ${lon}`
}

function CommunityView() {
  const [communities, setCommunities] = useState([])
  const [priorities, setPriorities] = useState([])
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [selectedId, setSelectedId] = useState(null)

  useEffect(() => {
    // Status is a bonus here: if /priorities/ fails the list still shows.
    Promise.allSettled([fetchCommunities(), fetchPriorities()])
      .then(([communityResult, priorityResult]) => {
        if (communityResult.status === 'rejected') {
          setError(communityResult.reason?.message ?? 'Unknown error')
          return
        }
        setCommunities(communityResult.value ?? [])
        if (priorityResult.status === 'fulfilled') {
          setPriorities(priorityResult.value ?? [])
        }
      })
      .finally(() => setLoading(false))
  }, [])

  const summaries = useMemo(() => {
    // Only facilities that exist in /communities/ belong on this page.
    const known = new Set(communities.map((c) => String(c.id)))
    return buildCommunitySummaries(communities, priorities).filter((s) => known.has(s.id))
  }, [communities, priorities])

  const header = (
    <PageHeader
      title="Communities"
      description="The health centres we supply, where they are, and how their stock is holding up."
    />
  )

  if (loading) {
    return (
      <div className="space-y-6">
        {header}
        <p className="text-ink-soft">Loading communities...</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="space-y-6">
        {header}
        <p className="rounded-lg border-l-4 border-critical bg-critical-tint p-4 font-medium text-critical">
          Failed to load communities: {error}
        </p>
      </div>
    )
  }

  if (summaries.length === 0) {
    return (
      <div className="space-y-6">
        {header}
        <p className="rounded-lg border border-line bg-panel p-5 text-ink-soft">
          No communities have been added yet. Add a facility through the API and it will appear here.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {header}

      <div className="grid gap-4 lg:grid-cols-12">
        <section
          aria-label="Community locations"
          className="self-start overflow-hidden rounded-lg border border-line bg-panel lg:col-span-5"
        >
          <CanadaMap
            compact
            communities={summaries}
            selectedId={selectedId}
            onSelect={setSelectedId}
          />
        </section>

        <section className="overflow-x-auto rounded-lg border border-line bg-panel lg:col-span-7">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line text-xs text-ink-soft">
              <tr>
                <th className="px-4 py-2.5 font-medium">Name</th>
                <th className="px-4 py-2.5 font-medium">Community</th>
                <th className="px-4 py-2.5 font-medium">Province / Territory</th>
                <th className="px-4 py-2.5 font-medium">Location</th>
                <th className="px-4 py-2.5 font-medium">Supplies</th>
              </tr>
            </thead>
            <tbody>
              {summaries.map((c) => {
                const isSelected = c.id === selectedId
                return (
                  <tr
                    key={c.id}
                    onClick={() => setSelectedId(isSelected ? null : c.id)}
                    className={`cursor-pointer border-t border-line/70 ${
                      isSelected ? 'bg-paper' : 'hover:bg-paper/60'
                    }`}
                  >
                    <td className="px-4 py-3 font-medium">{c.facilityName}</td>
                    <td className="px-4 py-3">{c.name}</td>
                    <td className="px-4 py-3">{c.province}</td>
                    <td className="figures px-4 py-3 whitespace-nowrap text-ink-soft">
                      {formatCoordinate(c.latitude, c.longitude)}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex min-w-36 items-center gap-2">
                        <StatusPill status={c.status} />
                        {c.items.length > 0 && (
                          <StatusBar counts={c.counts} height={6} className="flex-1" />
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  )
}

export default CommunityView
