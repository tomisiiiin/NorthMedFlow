import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  fetchCommunities,
  fetchSupplies,
  fetchInventory,
  fetchPriorities,
  fetchShipmentPlan,
} from '../api/client'
import CanadaMap from '../components/map/CanadaMap'
import GlobeMapModal from '../components/map/GlobeMapModal'
import AnimatedNumber from '../components/AnimatedNumber'
import CoverageGauge from '../components/CoverageGauge'
import { MlPredictionPanel, TransportRiskBadge } from '../components/MlPredictions'
import PageHeader from '../components/PageHeader'
import { StatusBar, StatusDot, StatusPill } from '../components/StatusBadge'
import {
  CRITICALITY_LABELS,
  STATUS_META,
  STATUS_ORDER,
  buildCommunitySummaries,
  countStatuses,
  describeBuffer,
  formatDays,
  getBufferDays,
  getItemStatus,
} from '../lib/supplyStatus'

const PAGE_SIZE = 50

function DashboardSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true">
      <span role="status" className="sr-only">
        Loading dashboard...
      </span>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-2">
          <div className="skeleton h-8 w-40" />
          <div className="skeleton h-4 w-80" />
        </div>
      </div>
      <div className="rounded-lg border border-line bg-panel p-5 sm:p-6">
        <div className="skeleton h-6 w-96 max-w-full" />
        <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
          <div className="grid grid-cols-4 gap-2">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="skeleton h-14" />
            ))}
          </div>
          <div className="skeleton h-14" />
        </div>
      </div>
      <div className="skeleton h-20" />
      <div className="grid gap-4 lg:grid-cols-12">
        <div className="skeleton h-96 lg:col-span-8" />
        <div className="skeleton h-96 lg:col-span-4" />
      </div>
      <div className="skeleton h-64" />
    </div>
  )
}

function headline(summaries) {
  const total = summaries.length
  const critical = summaries.filter((c) => c.status === 'critical').length
  const warning = summaries.filter((c) => c.status === 'warning').length
  if (total === 0) return 'No communities are set up yet.'
  if (critical > 0) {
    return `${critical} of ${total} ${total === 1 ? 'community has' : 'communities have'} supplies that run out before the next delivery.`
  }
  if (warning > 0) {
    return `No stockouts expected, but ${warning} ${warning === 1 ? 'community is' : 'communities are'} under a week of margin.`
  }
  return `All ${total} communities are covered until their next delivery.`
}

/** SCRUM-63: a tile comparing shipment coverage for high-transport-risk facilities against
 * low-risk ones, so under-coverage of remote/high-risk communities shows up on the
 * dashboard instead of only being visible item-by-item in the shipment plan. */
function EquityCoverageTile({ equity }) {
  if (!equity) return null

  if (equity.gap_percentage_points === null) {
    return (
      <section
        aria-label="Equity coverage"
        className="rise-in rounded-lg border border-line bg-panel p-5 text-sm text-ink-soft"
      >
        Equity coverage: {equity.note}
      </section>
    )
  }

  const gap = equity.gap_percentage_points
  const worseOff = gap > 0.5
  const betterOff = gap < -0.5

  return (
    <section aria-label="Equity coverage" className="rise-in rounded-lg border border-line bg-panel p-5">
      <p className="text-sm text-ink-soft">High-risk vs low-risk facility coverage</p>
      <div className="mt-2 flex items-baseline gap-3">
        <span className={`figures text-2xl font-semibold ${worseOff ? 'text-critical' : 'text-ink'}`}>
          {Math.abs(gap).toFixed(0)} pts
        </span>
        <span className="text-sm text-ink-soft">
          {worseOff && 'high-risk facilities are less fully covered'}
          {betterOff && 'high-risk facilities are covered as well or better'}
          {!worseOff && !betterOff && 'no meaningful coverage gap'}
        </span>
      </div>
      <p className="mt-2 text-xs text-ink-soft">
        High-risk facilities: {equity.high_risk_coverage_pct.toFixed(0)}% fully covered ({equity.high_risk_facility_count}).{' '}
        Low-risk facilities: {equity.low_risk_coverage_pct.toFixed(0)}% fully covered ({equity.low_risk_facility_count}).
      </p>
    </section>
  )
}

function StatusOverview({ summaries, itemCounts, totals }) {
  const communityCounts = { critical: 0, warning: 0, stable: 0, unknown: 0 }
  for (const c of summaries) communityCounts[c.status] += 1
  const totalItems = STATUS_ORDER.reduce((sum, s) => sum + itemCounts[s], 0)

  return (
    <section
      aria-label="Status overview"
      className="rise-in rounded-lg border border-line bg-panel p-5 sm:p-6"
    >
      <p className="max-w-3xl text-xl font-medium leading-snug text-ink">
        {headline(summaries)}
      </p>

      <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <div>
          <p className="text-sm text-ink-soft">Communities by worst supply status</p>
          <dl className="mt-2 grid grid-cols-4 gap-2">
            {STATUS_ORDER.map((s) => (
              <div
                key={s}
                className="border-l-4 pl-3"
                style={{ borderColor: STATUS_META[s].color }}
              >
                <dt className="text-xs text-ink-soft">{STATUS_META[s].label}</dt>
                <dd className="figures text-3xl font-semibold leading-tight">
                  <AnimatedNumber value={communityCounts[s]} />
                </dd>
              </div>
            ))}
          </dl>
        </div>

        <div>
          <p className="text-sm text-ink-soft">
            Every supply line tracked ({totalItems} across {summaries.length}{' '}
            {summaries.length === 1 ? 'community' : 'communities'})
          </p>
          <StatusBar counts={itemCounts} height={14} className="mt-3" />
          <ul className="figures mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
            {STATUS_ORDER.map((s) => (
              <li key={s} className="flex items-center gap-1.5">
                <StatusDot status={s} size={8} />
                <span className="font-semibold">
                  <AnimatedNumber value={itemCounts[s]} />
                </span>
                <span className="text-ink-soft">{STATUS_META[s].label.toLowerCase()}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <dl className="mt-5 flex flex-wrap gap-x-8 gap-y-2 border-t border-line pt-4 text-sm">
        {totals.map(({ label, value }) => (
          <div key={label} className="flex items-baseline gap-2">
            <dt className="text-ink-soft">{label}</dt>
            <dd className="figures text-lg font-semibold">
              <AnimatedNumber value={value} />
            </dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function ShipFirstCallout({ item }) {
  const buffer = getBufferDays(item)
  const status = getItemStatus(item)
  return (
    <section
      aria-label="Ship first"
      className={`rise-in rounded-lg border-l-4 bg-panel shadow-sm ${
        status === 'critical' ? 'breathe' : ''
      }`}
      style={{
        borderColor: STATUS_META[status].color,
        animationDelay: '80ms',
        '--glow-color': STATUS_META[status].color,
      }}
    >
      <div className="flex flex-wrap items-center gap-x-10 gap-y-3 px-5 py-4">
        <div className="min-w-0">
          <p className="text-sm font-medium" style={{ color: STATUS_META[status].color }}>
            Ship first
          </p>
          <p className="text-xl font-semibold leading-tight">
            {item.product_name} to {item.community}
          </p>
        </div>
        <dl className="figures flex flex-wrap gap-x-8 gap-y-2 text-sm">
          <div>
            <dt className="font-sans text-ink-soft">Stock left</dt>
            <dd className="text-lg font-semibold">{formatDays(item.days_remaining)} days</dd>
          </div>
          <div>
            <dt className="font-sans text-ink-soft">Delivery takes</dt>
            <dd className="text-lg font-semibold">{formatDays(item.delivery_time_days)} days</dd>
          </div>
          {buffer != null && (
            <div>
              <dt className="font-sans text-ink-soft">Margin</dt>
              <dd className="text-lg font-semibold" style={{ color: STATUS_META[status].color }}>
                {describeBuffer(buffer)}
              </dd>
            </div>
          )}
        </dl>
      </div>
      {/* Live model predictions for this one item - cheap (2 calls) since
          there's only ever one "ship first" item, unlike the full table. */}
      <MlPredictionPanel facilityId={item.facility_id} productId={item.product_id} />
    </section>
  )
}

function CommunityRoster({ summaries, selectedId, onSelect }) {
  return (
    <section
      aria-label="Communities"
      className="flex h-full flex-col overflow-hidden rounded-lg border border-line bg-panel"
    >
      <div className="border-b border-line px-4 py-3">
        <h2 className="font-semibold">Communities</h2>
        <p className="text-xs text-ink-soft">Most urgent first. Select one to filter the table.</p>
      </div>
      <ul className="flex-1 divide-y divide-line overflow-y-auto">
        {summaries.map((c) => {
          const isSelected = c.id === selectedId
          const buffer = c.mostUrgent ? getBufferDays(c.mostUrgent) : null
          return (
            <li key={c.id}>
              <button
                type="button"
                aria-pressed={isSelected}
                onClick={() => onSelect(isSelected ? null : c.id)}
                className={`w-full border-l-4 px-4 py-3 text-left transition-all duration-150 ${
                  isSelected ? 'bg-paper' : 'hover:-translate-y-px hover:bg-paper/60 hover:shadow-sm'
                }`}
                style={{
                  borderColor: isSelected ? 'var(--color-ink)' : STATUS_META[c.status].color,
                }}
              >
                <span className="flex items-start justify-between gap-2">
                  <span className="min-w-0">
                    <span className="block font-semibold leading-tight">{c.name}</span>
                    <span className="block truncate text-xs text-ink-soft">
                      {c.province ?? c.facilityName ?? 'Location not set'}
                    </span>
                  </span>
                  <StatusPill status={c.status} />
                </span>
                <StatusBar counts={c.counts} height={6} className="mt-2.5" />
                {c.mostUrgent ? (
                  <span className="mt-1.5 block text-xs text-ink-soft">
                    Most urgent:{' '}
                    <span className="font-medium text-ink">{c.mostUrgent.product_name}</span>
                    {buffer != null && `, ${describeBuffer(buffer)}`}
                  </span>
                ) : (
                  <span className="mt-1.5 block text-xs text-ink-soft">No scored supplies yet</span>
                )}
                <span className="mt-1 block">
                  <TransportRiskBadge facilityId={c.id} />
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

function FilterChip({ active, onClick, children }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm transition-all duration-150 active:scale-95 ${
        active
          ? 'border-ink bg-ink text-paper'
          : 'border-line bg-panel text-ink-soft hover:border-ink-faint hover:text-ink hover:-translate-y-px'
      }`}
    >
      {children}
    </button>
  )
}

function PriorityTable({ rows, scaleMax }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-panel">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line text-xs text-ink-soft">
          <tr>
            <th className="px-3 py-2.5 font-medium">Rank</th>
            <th className="px-3 py-2.5 font-medium">Status</th>
            <th className="px-3 py-2.5 font-medium">Community</th>
            <th className="px-3 py-2.5 font-medium">Product</th>
            <th className="px-3 py-2.5 text-right font-medium">Stock</th>
            <th className="px-3 py-2.5 text-right font-medium">Days remaining</th>
            <th className="px-3 py-2.5 text-right font-medium">Delivery days</th>
            <th className="px-3 py-2.5 font-medium">Stock vs delivery</th>
            <th className="px-3 py-2.5 text-right font-medium">Priority score</th>
          </tr>
        </thead>
        <tbody className="figures">
          {rows.map((item) => {
            const status = getItemStatus(item)
            return (
              <tr
                key={`${item.facility_id}-${item.product_id}`}
                className="border-t border-line/70 transition-colors duration-150 hover:bg-paper/60"
              >
                <td className="px-3 py-2.5 text-ink-soft">{item.priority_rank ?? '—'}</td>
                <td className="px-3 py-2.5 font-sans">
                  <StatusPill status={status} />
                </td>
                <td className="px-3 py-2.5 font-sans">{item.community}</td>
                <td className="px-3 py-2.5 font-sans">
                  <div className="font-medium">{item.product_name}</div>
                  <div className="text-xs text-ink-soft">
                    {CRITICALITY_LABELS[item.criticality] ?? item.criticality}
                  </div>
                </td>
                <td className="px-3 py-2.5 text-right">{item.quantity_on_hand}</td>
                <td className="px-3 py-2.5 text-right">{formatDays(item.days_remaining)}</td>
                <td className="px-3 py-2.5 text-right">{formatDays(item.delivery_time_days)}</td>
                <td className="px-3 py-2.5">
                  <CoverageGauge
                    daysRemaining={item.days_remaining}
                    deliveryDays={item.delivery_time_days}
                    status={status}
                    scaleMax={scaleMax}
                  />
                </td>
                <td className="px-3 py-2.5 text-right font-semibold">
                  {formatDays(item.priority_score)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function DashboardView() {
  const [data, setData] = useState({
    communities: [],
    supplies: [],
    inventory: [],
    priorities: [],
    equityCoverage: null,
  })
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState(null)
  const [updatedAt, setUpdatedAt] = useState(null)

  const [selectedId, setSelectedId] = useState(null)
  const [statusFilter, setStatusFilter] = useState('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [page, setPage] = useState(0)
  const [isGlobeOpen, setIsGlobeOpen] = useState(false)

  // Any change to what's being filtered/searched can shrink the result set
  // out from under the current page, so always land back on page 1 rather
  // than risk showing an empty page that still has matches on an earlier one.
  const goToFirstPage = () => setPage(0)

  const load = useCallback(() => {
    return Promise.all([
      fetchCommunities(),
      fetchSupplies(),
      fetchInventory(),
      fetchPriorities(),
      // The equity tile is a nice-to-have on top of the core dashboard data, so a slow or
      // failed shipment-plan solve degrades to "tile not shown" rather than the whole page.
      fetchShipmentPlan().then((plan) => plan.equity_coverage).catch(() => null),
    ])
      .then(([communities, supplies, inventory, priorities, equityCoverage]) => {
        setData({ communities, supplies, inventory, priorities, equityCoverage })
        setUpdatedAt(new Date())
        setError(null)
      })
      .catch((err) => setError(err.message))
  }, [])

  useEffect(() => {
    load().finally(() => setLoading(false))
  }, [load])

  const refresh = () => {
    setRefreshing(true)
    load().finally(() => setRefreshing(false))
  }

  const summaries = useMemo(
    () => buildCommunitySummaries(data.communities, data.priorities),
    [data.communities, data.priorities],
  )

  if (loading) {
    return <DashboardSkeleton />
  }

  if (error) {
    return (
      <div className="rounded-lg border-l-4 border-critical bg-critical-tint p-4">
        <p className="font-medium text-critical">Failed to load dashboard: {error}</p>
        <p className="mt-1 text-sm text-ink-soft">
          Check that the backend is running on port 8000, then try again.
        </p>
        <button
          type="button"
          onClick={() => {
            setLoading(true)
            load().finally(() => setLoading(false))
          }}
          className="mt-3 rounded-md bg-ink px-3 py-1.5 text-sm font-medium text-paper"
        >
          Try again
        </button>
      </div>
    )
  }

  const rankedSupplies = data.priorities.filter(
    (item) => item.priority_score !== null && item.priority_score !== undefined,
  )
  const unrankedCount = data.priorities.length - rankedSupplies.length
  const topPriority = rankedSupplies.find((item) => item.priority_rank === 1)

  const selected = summaries.find((c) => c.id === selectedId) ?? null
  const scopedSupplies = selected
    ? rankedSupplies.filter((item) => String(item.facility_id) === selected.id)
    : rankedSupplies
  const scopedCounts = countStatuses(scopedSupplies)
  const filteredSupplies =
    statusFilter === 'all'
      ? scopedSupplies
      : scopedSupplies.filter((item) => getItemStatus(item) === statusFilter)
  const query = searchQuery.trim().toLowerCase()
  const searchedSupplies = query
    ? filteredSupplies.filter(
        (item) =>
          item.product_name?.toLowerCase().includes(query) ||
          item.community?.toLowerCase().includes(query),
      )
    : filteredSupplies
  const pageCount = Math.max(1, Math.ceil(searchedSupplies.length / PAGE_SIZE))
  const currentPage = Math.min(page, pageCount - 1)
  const pageStart = currentPage * PAGE_SIZE
  const visibleSupplies = searchedSupplies.slice(pageStart, pageStart + PAGE_SIZE)

  // One shared scale so the gauges compare down the table. Capped so one
  // well-stocked line doesn't squash every other bar to a sliver.
  const longestDelivery = Math.max(
    0,
    ...rankedSupplies.map((i) => i.delivery_time_days ?? 0),
  )
  const gaugeMax = Math.min(60, Math.max(14, longestDelivery * 2))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description="Supply status across the northern communities we serve, ranked by what needs to ship first."
      >
        {updatedAt && (
          <span className="text-sm text-ink-soft">
            Updated {updatedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </span>
        )}
        <button
          type="button"
          onClick={refresh}
          disabled={refreshing}
          className="inline-flex items-center gap-2 rounded-md border border-line bg-panel px-3 py-1.5 text-sm font-medium transition-colors hover:border-ink-faint disabled:opacity-60"
        >
          <svg
            viewBox="0 0 16 16"
            className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`}
            aria-hidden="true"
          >
            <path
              d="M13.5 8a5.5 5.5 0 1 1-1.6-3.87M13.5 2.5v3.2h-3.2"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.4"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          {refreshing ? 'Refreshing…' : 'Refresh'}
        </button>
      </PageHeader>

      <StatusOverview
        summaries={summaries}
        itemCounts={countStatuses(data.priorities)}
        totals={[
          { label: 'Communities', value: data.communities.length },
          { label: 'Medical supplies', value: data.supplies.length },
          { label: 'Inventory records', value: data.inventory.length },
        ]}
      />

      <EquityCoverageTile equity={data.equityCoverage} />

      {topPriority && <ShipFirstCallout item={topPriority} />}

      <div className="rise-in grid gap-4 lg:grid-cols-12" style={{ animationDelay: '140ms' }}>
        <section
          aria-label="Community map"
          className="relative overflow-hidden rounded-lg border border-line bg-panel lg:col-span-8"
        >
          <button
            type="button"
            onClick={() => setIsGlobeOpen(true)}
            className="absolute right-3 top-3 z-10 rounded-full bg-panel/90 px-3 py-1.5 text-xs font-semibold text-ink shadow-md hover:bg-panel"
          >
            Expand to interactive globe
          </button>
          <CanadaMap
            communities={summaries}
            selectedId={selectedId}
            onSelect={(id) => {
              setSelectedId(id)
              goToFirstPage()
            }}
          />
        </section>
        <div className="lg:relative lg:col-span-4">
          <div className="lg:absolute lg:inset-0">
            <CommunityRoster
              summaries={summaries}
              selectedId={selectedId}
              onSelect={(id) => {
                setSelectedId(id)
                goToFirstPage()
              }}
            />
          </div>
        </div>
      </div>

      <section className="rise-in" style={{ animationDelay: '200ms' }}>
        <div className="mb-3">
          <h2 className="text-xl font-semibold">Prioritized Supplies</h2>
          <p className="text-sm text-ink-soft">
            A higher score means it should ship sooner. The bar shows days of stock left; the dark
            tick shows how long delivery takes.
          </p>
        </div>

        {data.priorities.length === 0 ? (
          <p className="rounded-lg border border-line bg-panel p-5 text-ink-soft">
            No inventory records are available yet.
          </p>
        ) : rankedSupplies.length === 0 ? (
          <p className="rounded-lg border border-line bg-panel p-5 text-ink-soft">
            Priority rankings are not available yet. More usage and delivery history is needed.
          </p>
        ) : (
          <>
            <div className="mb-3 flex flex-wrap items-center gap-2">
              {selected && (
                <FilterChip
                  active
                  onClick={() => {
                    setSelectedId(null)
                    goToFirstPage()
                  }}
                >
                  {selected.name}
                  <span aria-hidden="true">✕</span>
                  <span className="sr-only">Clear community filter</span>
                </FilterChip>
              )}
              <FilterChip
                active={statusFilter === 'all'}
                onClick={() => {
                  setStatusFilter('all')
                  goToFirstPage()
                }}
              >
                All <span className="figures opacity-70">{scopedSupplies.length}</span>
              </FilterChip>
              {['critical', 'warning', 'stable'].map((s) => (
                <FilterChip
                  key={s}
                  active={statusFilter === s}
                  onClick={() => {
                    setStatusFilter(statusFilter === s ? 'all' : s)
                    goToFirstPage()
                  }}
                >
                  <StatusDot status={s} size={8} />
                  {STATUS_META[s].label}
                  <span className="figures opacity-70">{scopedCounts[s]}</span>
                </FilterChip>
              ))}

              <label className="ml-auto flex items-center gap-1.5 rounded-full border border-line bg-panel px-3 py-1 text-sm text-ink-soft focus-within:border-ink-faint">
                <svg viewBox="0 0 16 16" className="h-3.5 w-3.5 shrink-0" fill="none" aria-hidden="true">
                  <circle cx="7" cy="7" r="5" stroke="currentColor" strokeWidth="1.4" />
                  <path d="M11 11L14.5 14.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
                </svg>
                <span className="sr-only">Search by product or community</span>
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => {
                    setSearchQuery(e.target.value)
                    goToFirstPage()
                  }}
                  placeholder="Search product or community"
                  className="w-48 bg-transparent text-ink placeholder:text-ink-faint focus:outline-none"
                />
              </label>
            </div>

            {searchedSupplies.length === 0 ? (
              <p className="rounded-lg border border-line bg-panel p-5 text-ink-soft">
                Nothing matches these filters.{' '}
                <button
                  type="button"
                  className="font-medium text-ink underline"
                  onClick={() => {
                    setStatusFilter('all')
                    setSelectedId(null)
                    setSearchQuery('')
                    goToFirstPage()
                  }}
                >
                  Clear filters
                </button>
              </p>
            ) : (
              <PriorityTable rows={visibleSupplies} scaleMax={gaugeMax} />
            )}

            <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-sm text-ink-soft">
              <span>
                Showing {searchedSupplies.length === 0 ? 0 : pageStart + 1}-
                {Math.min(pageStart + PAGE_SIZE, searchedSupplies.length)} of {searchedSupplies.length}.
                {unrankedCount > 0 &&
                  ` ${unrankedCount} records could not be ranked because usage or delivery history is missing.`}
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
          </>
        )}
      </section>

      {isGlobeOpen && (
        <GlobeMapModal summaries={summaries} onClose={() => setIsGlobeOpen(false)} />
      )}
    </div>
  )
}

export default DashboardView
