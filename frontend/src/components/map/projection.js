// Lambert conformal conic projection, the one Statistics Canada uses for
// national maps. Plain math (no mapping library) so the province shapes in
// canadaShapes.js and the community markers drawn on top of them are
// projected by exactly the same function.
//
// If you ever regenerate canadaShapes.js, run it through this same
// projectLonLat() so the markers keep lining up with the land.

const toRad = (deg) => (deg * Math.PI) / 180

const STANDARD_PARALLEL_1 = toRad(49)
const STANDARD_PARALLEL_2 = toRad(77)
const ORIGIN_LATITUDE = toRad(63.390675)
const CENTRAL_MERIDIAN = toRad(-91.866667)

const n =
  Math.log(Math.cos(STANDARD_PARALLEL_1) / Math.cos(STANDARD_PARALLEL_2)) /
  Math.log(
    Math.tan(Math.PI / 4 + STANDARD_PARALLEL_2 / 2) /
      Math.tan(Math.PI / 4 + STANDARD_PARALLEL_1 / 2),
  )
const F =
  (Math.cos(STANDARD_PARALLEL_1) *
    Math.pow(Math.tan(Math.PI / 4 + STANDARD_PARALLEL_1 / 2), n)) /
  n
const rho0 = F / Math.pow(Math.tan(Math.PI / 4 + ORIGIN_LATITUDE / 2), n)

// Fitted to the province outlines: maps the projected extent of Canada onto
// a 1000-unit-wide SVG viewBox (see MAP_WIDTH / MAP_HEIGHT).
export const MAP_WIDTH = 1000
export const MAP_HEIGHT = 867
const SCALE = 1152
const OFFSET_X = 472
const OFFSET_Y = 424

/** Raw projected coordinates (unitless, y pointing up). */
export function projectRaw(longitude, latitude) {
  const phi = toRad(latitude)
  const lambda = toRad(longitude)
  const rho = F / Math.pow(Math.tan(Math.PI / 4 + phi / 2), n)
  const theta = n * (lambda - CENTRAL_MERIDIAN)
  return [rho * Math.sin(theta), rho0 - rho * Math.cos(theta)]
}

/** Longitude/latitude to SVG viewBox coordinates. */
export function projectLonLat(longitude, latitude) {
  const [x, y] = projectRaw(longitude, latitude)
  return [OFFSET_X + x * SCALE, OFFSET_Y - y * SCALE]
}
