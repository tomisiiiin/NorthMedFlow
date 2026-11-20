import { useState } from 'react'
import { PROVINCES } from './canadaShapes'
import { MAP_HEIGHT, MAP_WIDTH, projectLonLat } from './projection'
import { STATUS_META, STATUS_ORDER } from '../../lib/supplyStatus'
import { StatusDot, StatusPill } from '../StatusBadge'

// Where to write each focus region's name (longitude, latitude).
const REGION_LABELS = {
  Yukon: [-136.2, 64.6],
  'Northwest Territories': [-121.5, 66.4],
  Nunavut: [-97, 66.2],
  Manitoba: [-98.2, 53.6],
}

function linePath(points) {
  return points
    .map(([lon, lat], i) => {
      const [x, y] = projectLonLat(lon, lat)
      return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join('')
}

function range(start, end, step) {
  const out = []
  for (let v = start; v <= end; v += step) out.push(v)
  return out
}

// Parallels and meridians, drawn once. The 60th parallel gets its own
// emphasis: it's the provinces/territories boundary this project is about.
const PARALLELS = [50, 60, 70, 80].map((lat) => ({
  lat,
  d: linePath(range(-145, -50, 1).map((lon) => [lon, lat])),
}))
const MERIDIANS = range(-140, -60, 20).map((lon) => ({
  lon,
  d: linePath(range(40, 84, 1).map((lat) => [lon, lat])),
}))
const SIXTY_LABEL = projectLonLat(-143.5, 60)

function CanadaMap({
  communities,
  selectedId = null,
  onSelect = () => {},
  compact = false,
}) {
  const [hoveredId, setHoveredId] = useState(null)

  const focusProvinces = new Set(
    communities.map((c) => c.province).filter(Boolean),
  )
  const placed = communities
    .filter((c) => c.latitude != null && c.longitude != null)
    .map((c) => {
      const [x, y] = projectLonLat(c.longitude, c.latitude)
      return { ...c, x, y }
    })
    // Draw the worst statuses last so they sit on top.
    .sort(
      (a, b) =>
        STATUS_ORDER.indexOf(b.status) - STATUS_ORDER.indexOf(a.status),
    )
  const unplaced = communities.filter(
    (c) => c.latitude == null || c.longitude == null,
  )

  const hovered = placed.find((c) => c.id === hoveredId)
  const labelSize = compact ? 22 : 17

  return (
    <div className="relative">
      <svg
        viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`}
        className="block h-auto w-full"
        role="group"
        aria-label="Map of Canada showing supply status for each community"
      >
        <rect
          width={MAP_WIDTH}
          height={MAP_HEIGHT}
          fill="var(--color-water)"
          onClick={() => onSelect(null)}
        />

        <g fill="none" stroke="#bccfd9" strokeWidth="0.8" pointerEvents="none">
          {MERIDIANS.map((m) => (
            <path key={m.lon} d={m.d} />
          ))}
          {PARALLELS.map((p) => (
            <path
              key={p.lat}
              d={p.d}
              strokeDasharray={p.lat === 60 ? '5 4' : undefined}
              stroke={p.lat === 60 ? '#7b95a3' : undefined}
              strokeWidth={p.lat === 60 ? 1.2 : undefined}
            />
          ))}
        </g>

        <g strokeLinejoin="round">
          {PROVINCES.map((province) => {
            const isFocus = focusProvinces.has(province.name)
            return (
              <path
                key={province.name}
                d={province.d}
                fill={isFocus ? 'var(--color-land-focus)' : 'var(--color-land)'}
                stroke={isFocus ? '#6f8794' : '#ffffff'}
                strokeWidth={isFocus ? 1.1 : 1.4}
                onClick={() => onSelect(null)}
              >
                <title>{province.name}</title>
              </path>
            )
          })}
        </g>

        <g
          pointerEvents="none"
          fill="var(--color-ink-soft)"
          fontSize={compact ? 22 : 18}
          fontWeight="500"
          fontStyle="italic"
          textAnchor="middle"
        >
          {Object.entries(REGION_LABELS)
            .filter(([name]) => focusProvinces.has(name))
            .map(([name, [lon, lat]]) => {
              const [x, y] = projectLonLat(lon, lat)
              return (
                <text key={name} x={x} y={y} opacity="0.85">
                  {name}
                </text>
              )
            })}
          <text
            x={SIXTY_LABEL[0]}
            y={SIXTY_LABEL[1] - 6}
            fontSize={compact ? 18 : 14}
            fontStyle="normal"
            textAnchor="start"
          >
            60°N
          </text>
        </g>

        {placed.map((c) => {
          const isSelected = c.id === selectedId
          const color = STATUS_META[c.status].color
          const atRisk = c.counts.critical + c.counts.warning
          return (
            <g
              key={c.id}
              role="button"
              tabIndex={0}
              aria-pressed={isSelected}
              aria-label={`${c.name}: ${STATUS_META[c.status].label}`}
              className="cursor-pointer outline-none"
              onClick={() => onSelect(isSelected ? null : c.id)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  onSelect(isSelected ? null : c.id)
                }
              }}
              onMouseEnter={() => setHoveredId(c.id)}
              onMouseLeave={() => setHoveredId(null)}
              onFocus={() => setHoveredId(c.id)}
              onBlur={() => setHoveredId(null)}
            >
              {c.status === 'critical' && (
                <circle className="map-pulse" cx={c.x} cy={c.y} r="10" fill={color} />
              )}
              {isSelected && (
                <circle
                  cx={c.x}
                  cy={c.y}
                  r="19"
                  fill="none"
                  stroke="var(--color-ink)"
                  strokeWidth="2.5"
                />
              )}
              <circle
                cx={c.x}
                cy={c.y}
                r={compact ? 13 : 11}
                fill={color}
                stroke="#fff"
                strokeWidth="3"
              />
              <text
                x={c.x + 18}
                y={c.y - 2}
                fontSize={labelSize}
                fontWeight="700"
                fill="var(--color-ink)"
                stroke="var(--color-land-focus)"
                strokeWidth="4"
                paintOrder="stroke"
                strokeLinejoin="round"
              >
                {c.name}
              </text>
              {!compact && (
                <text
                  x={c.x + 18}
                  y={c.y + 15}
                  fontSize="13.5"
                  fontWeight="600"
                  fill={c.status === 'unknown' ? 'var(--color-ink-soft)' : color}
                  stroke="var(--color-land-focus)"
                  strokeWidth="4"
                  paintOrder="stroke"
                  strokeLinejoin="round"
                >
                  {c.items.length === 0
                    ? 'No supply data'
                    : atRisk === 0
                      ? 'All supplies covered'
                      : `${atRisk} of ${c.items.length} supplies at risk`}
                </text>
              )}
            </g>
          )
        })}
      </svg>

      {hovered && !compact && (
        <div
          className="pointer-events-none absolute z-10 w-60 rounded-md border border-line bg-panel p-3 text-sm shadow-lg"
          style={{
            left: `${(hovered.x / MAP_WIDTH) * 100}%`,
            top: `calc(${(hovered.y / MAP_HEIGHT) * 100}% + 22px)`,
            // Centering the tooltip on the pin (translateX(-50%)) pushes it
            // half its own width past the map's edge for a pin near either
            // side (Whitehorse, the westernmost community, does this) -
            // the parent has overflow-hidden, so that half gets clipped
            // instead of just overflowing visibly. Anchor to whichever side
            // has room once a pin gets close enough to an edge.
            transform:
              hovered.x / MAP_WIDTH < 0.12
                ? 'translateX(0%)'
                : hovered.x / MAP_WIDTH > 0.88
                  ? 'translateX(-100%)'
                  : 'translateX(-50%)',
          }}
        >
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="font-semibold leading-tight">{hovered.name}</p>
              {hovered.province && (
                <p className="text-xs text-ink-soft">{hovered.province}</p>
              )}
            </div>
            <StatusPill status={hovered.status} />
          </div>
          <ul className="figures mt-2 grid grid-cols-2 gap-x-3 gap-y-0.5 text-xs">
            {STATUS_ORDER.map((s) => (
              <li key={s} className="flex items-center gap-1.5">
                <StatusDot status={s} size={7} />
                <span className="text-ink-soft">{STATUS_META[s].label}</span>
                <span className="ml-auto font-semibold">{hovered.counts[s]}</span>
              </li>
            ))}
          </ul>
          {hovered.mostUrgent && (
            <p className="mt-2 border-t border-line pt-2 text-xs text-ink-soft">
              Most urgent:{' '}
              <span className="font-semibold text-ink">
                {hovered.mostUrgent.product_name}
              </span>
            </p>
          )}
        </div>
      )}

      {!compact && (
        <div className="absolute bottom-3 left-3 rounded-md bg-panel/90 px-3 py-2 text-xs shadow-sm backdrop-blur-sm">
          <ul className="space-y-1">
            {STATUS_ORDER.map((s) => (
              <li key={s} className="flex items-center gap-2">
                <StatusDot status={s} size={9} />
                <span>
                  <span className="font-semibold">{STATUS_META[s].label}</span>
                  <span className="text-ink-soft"> {STATUS_META[s].description.toLowerCase()}</span>
                </span>
              </li>
            ))}
            <li className="flex items-center gap-2 pt-1">
              <span
                aria-hidden="true"
                className="inline-block h-2.5 w-3.5 rounded-sm border border-[#6f8794] bg-land-focus"
              />
              <span className="text-ink-soft">Territory or province we serve</span>
            </li>
          </ul>
        </div>
      )}

      {unplaced.length > 0 && !compact && (
        <p className="absolute right-3 bottom-3 max-w-56 rounded-md bg-panel/90 px-3 py-2 text-xs text-ink-soft shadow-sm">
          {unplaced.length === 1 ? '1 community has' : `${unplaced.length} communities have`}{' '}
          no coordinates yet and {unplaced.length === 1 ? 'is' : 'are'} only shown in the list.
        </p>
      )}
    </div>
  )
}

export default CanadaMap
