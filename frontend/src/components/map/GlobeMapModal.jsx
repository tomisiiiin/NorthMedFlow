import { useEffect, useMemo, useRef, useState } from 'react'
import Globe from 'react-globe.gl'
import * as THREE from 'three'
import { STATUS_META, STATUS_ORDER, worseStatus, getItemStatus } from '../../lib/supplyStatus'
import { StatusPill } from '../StatusBadge'
import provinceBoundaries from '../../assets/canada_provinces.json'
import worldCountries from '../../assets/world_countries.json'

const LAND_COLOR = '#e4ddc9'
const LAND_STROKE = 'rgba(100, 116, 139, 0.35)'

// A real rotatable 3D globe, not a flat projection - a flat slippy map
// (what we tried first, with Leaflet) necessarily repeats the world
// sideways once you zoom out. Deliberately NOT using a photographic earth
// texture here either, after two rounds of that looking bad: a photo
// texture has no text layer (no place names, ever) and its colors fight
// with our status colors (green land vs. green "stable" status) or are too
// dark to read against. Plain neutral globe + our own labeled, colored
// province shapes gives full control over both problems.

// Fixed hex values, deliberately not read from the page's --color-* custom
// properties: those flip between light and eye-protection mode, but this
// globe is its own self-contained canvas with its own fixed background and
// label color (set below), not a themed page element, so its colors must
// stay put regardless of which mode the rest of the site is in. Values
// match each status's light-mode definition in index.css.
const STATUS_COLOR_HEX = {
  critical: '#c2362b',
  warning: '#c98208',
  stable: '#2f7d63',
  unknown: '#8a99a3',
}

const STATUS_TINT_HEX = {
  critical: '#f8e3e0',
  warning: '#fbefd7',
  stable: '#dff0e8',
  unknown: '#e9eef0',
}

function resolveStatusColor(status) {
  return STATUS_COLOR_HEX[status] ?? STATUS_COLOR_HEX.unknown
}

function resolveStatusTint(status) {
  return STATUS_TINT_HEX[status] ?? STATUS_TINT_HEX.unknown
}

// The GeoJSON boundary file's names don't always match what's stored in
// our database (e.g. "Yukon Territory" vs. "Yukon") - normalize before
// comparing.
const PROVINCE_NAME_ALIASES = { 'yukon territory': 'yukon' }
function normalizeProvinceName(name) {
  const lower = (name ?? '').trim().toLowerCase()
  return PROVINCE_NAME_ALIASES[lower] ?? lower
}

// Rough, deliberately-on-land label positions (not polygon centroids,
// which can land in open water for a shape with many islands like
// Nunavut) for the handful of names this app actually needs to show.
const REGION_LABELS = [
  { text: 'CANADA', lat: 60, lng: -98, size: 2.2 },
  { text: 'Nunavut', lat: 66, lng: -83, size: 1.3 },
  { text: 'Northwest Territories', lat: 64.5, lng: -119, size: 1.1 },
  { text: 'Yukon', lat: 63, lng: -135, size: 1.3 },
  { text: 'Manitoba', lat: 54, lng: -97, size: 1.3 },
]

const MIN_RADIUS = 0.35
const MAX_RADIUS = 0.85

function pointRadiusFor(summary) {
  const flagged = (summary.counts?.critical ?? 0) + (summary.counts?.warning ?? 0)
  return Math.min(MIN_RADIUS + flagged * 0.08, MAX_RADIUS)
}

/** Each province/territory's worst status, from the same community
 * summaries the rest of the Dashboard already computed - two communities
 * in the same territory (Inuvik, Yellowknife - both NWT) combine into one
 * shape's status via worseStatus, not two separate claims. */
function computeProvinceStatuses(summaries) {
  const byProvince = new Map()
  for (const summary of summaries) {
    const key = normalizeProvinceName(summary.province)
    if (!key) continue
    byProvince.set(key, worseStatus(byProvince.get(key), summary.status))
  }
  return byProvince
}

// The globe's canvas backdrop (the empty space around the sphere) and the
// panel framing it are the modal "chrome," not the map itself, so unlike
// the sphere's land/status colors below (deliberately fixed), these two
// are allowed to follow eye protection mode - tracked here rather than
// passed down as a prop since the toggle lives in Layout.jsx, two
// components away, and just flips a data-theme attribute on <html>.
function useIsDarkTheme() {
  const [isDark, setIsDark] = useState(
    () => document.documentElement.dataset.theme === 'dark',
  )

  useEffect(() => {
    const observer = new MutationObserver(() => {
      setIsDark(document.documentElement.dataset.theme === 'dark')
    })
    observer.observe(document.documentElement, { attributeFilter: ['data-theme'] })
    return () => observer.disconnect()
  }, [])

  return isDark
}

function useElementSize() {
  const ref = useRef(null)
  const [size, setSize] = useState({ width: 0, height: 0 })

  useEffect(() => {
    const element = ref.current
    if (!element) return undefined

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0]
      if (!entry) return
      setSize({
        width: entry.contentRect.width,
        height: entry.contentRect.height,
      })
    })

    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  return [ref, size]
}

function GlobeDetailPanel({ summary, onClose }) {
  if (!summary) return null

  return (
    <div className="absolute bottom-4 left-4 right-4 max-h-[45%] overflow-y-auto rounded-lg border border-line bg-panel p-4 shadow-lg sm:left-4 sm:right-auto sm:w-96">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold text-ink">{summary.name}</h3>
          {summary.province && (
            <p className="text-sm text-ink-soft">{summary.province}</p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <StatusPill status={summary.status} />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close community details"
            className="rounded px-1.5 text-ink-soft hover:bg-unknown-tint"
          >
            ✕
          </button>
        </div>
      </div>

      {summary.items.length === 0 ? (
        <p className="mt-3 text-sm text-ink-soft">
          No usage/delivery history yet for this community's supplies.
        </p>
      ) : (
        <ul className="mt-3 space-y-1.5 text-sm">
          {summary.items.map((item) => (
            <li
              key={item.product_id}
              className="flex items-center justify-between gap-3 border-t border-line pt-1.5 first:border-t-0 first:pt-0"
            >
              <span className="min-w-0 truncate">{item.product_name}</span>
              <StatusPill status={getItemStatus(item)} />
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function GlobeLegend() {
  return (
    <div className="absolute left-4 top-4 flex flex-col gap-1.5 rounded-lg border border-line bg-panel/95 px-3 py-2 text-sm shadow-sm">
      {STATUS_ORDER.map((status) => (
        <span key={status} className="flex items-center gap-2">
          <span
            className="inline-block h-2.5 w-2.5 rounded-full"
            style={{ backgroundColor: resolveStatusColor(status) }}
          />
          {STATUS_META[status].label}
        </span>
      ))}
    </div>
  )
}

const GLOBE_BACKDROP = { light: '#eef2f5', dark: '#0f1a24' }

function GlobeMapModal({ summaries, onClose }) {
  const [containerRef, { width, height }] = useElementSize()
  const globeRef = useRef(null)
  const [selectedId, setSelectedId] = useState(null)
  const isDark = useIsDarkTheme()
  const backdrop = isDark ? GLOBE_BACKDROP.dark : GLOBE_BACKDROP.light

  useEffect(() => {
    function handleKeyDown(event) {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  useEffect(() => {
    const controls = globeRef.current?.controls()
    if (!controls) return
    // Slow, so it's clearly "a globe you can spin," not a distraction -
    // and it stops as soon as someone drags, same as the real Google
    // Earth behaviour this is meant to evoke.
    controls.autoRotate = true
    controls.autoRotateSpeed = 0.3
  }, [width, height])

  const plottable = useMemo(
    () => summaries.filter((s) => s.latitude != null && s.longitude != null),
    [summaries],
  )
  const provinceStatuses = useMemo(() => computeProvinceStatuses(summaries), [summaries])
  // World countries underneath, for geographic context, plus our 4
  // tracked territories on top - one combined layer, since globe.gl only
  // takes a single polygonsData prop. Each accessor below branches on
  // whether a given shape is one of ours.
  const allPolygons = useMemo(
    () => [...worldCountries.features, ...provinceBoundaries.features],
    [],
  )
  const communityLabels = useMemo(
    () =>
      plottable.map((s) => ({
        text: s.name,
        lat: s.latitude,
        lng: s.longitude,
      })),
    [plottable],
  )
  const allLabels = useMemo(
    () => [...REGION_LABELS, ...communityLabels],
    [communityLabels],
  )

  const globeMaterial = useMemo(
    () => new THREE.MeshPhongMaterial({ color: '#dce8ef' }),
    [],
  )

  const selected = plottable.find((s) => s.id === selectedId) ?? null

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Interactive community globe"
      className="fixed inset-0 z-50 bg-black/60"
    >
      <div
        className="absolute inset-4 overflow-hidden rounded-xl sm:inset-8"
        style={{ backgroundColor: backdrop }}
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute right-4 top-4 z-10 rounded-full bg-panel px-3 py-1.5 text-sm font-medium text-ink shadow-md hover:bg-unknown-tint"
        >
          Close ✕
        </button>

        <GlobeLegend />

        <div ref={containerRef} className="h-full w-full">
          {width > 0 && (
            <Globe
              ref={globeRef}
              width={width}
              height={height}
              globeImageUrl={null}
              globeMaterial={globeMaterial}
              showAtmosphere={false}
              backgroundColor={backdrop}
              polygonsData={allPolygons}
              polygonCapColor={(d) => {
                const status = provinceStatuses.get(normalizeProvinceName(d.properties.name))
                return status ? resolveStatusTint(status) : LAND_COLOR
              }}
              polygonSideColor={(d) =>
                provinceStatuses.has(normalizeProvinceName(d.properties.name))
                  ? 'rgba(100, 116, 139, 0.25)'
                  : LAND_STROKE
              }
              polygonStrokeColor={(d) =>
                provinceStatuses.has(normalizeProvinceName(d.properties.name))
                  ? '#475569'
                  : LAND_STROKE
              }
              polygonAltitude={(d) =>
                provinceStatuses.has(normalizeProvinceName(d.properties.name)) ? 0.01 : 0.004
              }
              polygonLabel={(d) => {
                const status = provinceStatuses.get(
                  normalizeProvinceName(d.properties.name),
                )
                return `<div style="font: 13px sans-serif; padding: 2px 4px;">
                  <strong>${d.properties.name}</strong>${
                    status ? `<br/>${STATUS_META[status]?.label}` : ''
                  }
                </div>`
              }}
              labelsData={allLabels}
              labelLat="lat"
              labelLng="lng"
              labelText="text"
              labelSize={(d) => d.size ?? 0.6}
              labelColor={() => '#1f2937'}
              labelDotRadius={(d) => (d.size ? 0 : 0.25)}
              labelAltitude={0.012}
              labelResolution={3}
              pointsData={plottable}
              pointLat="latitude"
              pointLng="longitude"
              pointColor={(d) => resolveStatusColor(d.status)}
              pointAltitude={0.015}
              pointRadius={pointRadiusFor}
              pointLabel={(d) =>
                `<div style="font: 13px sans-serif; padding: 2px 4px;">
                  <strong>${d.name}</strong><br/>${STATUS_META[d.status]?.label ?? 'No data'}
                </div>`
              }
              onPointClick={(d) => setSelectedId(d.id)}
            />
          )}
        </div>

        <GlobeDetailPanel summary={selected} onClose={() => setSelectedId(null)} />
      </div>
    </div>
  )
}

export default GlobeMapModal
