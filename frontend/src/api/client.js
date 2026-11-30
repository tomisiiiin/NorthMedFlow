// Falls back to localhost:8000 (the default `uvicorn app.main:app` port) for
// local dev. VITE_API_URL lets this point at a real deployed backend later
// without touching this file - set it in a .env file, Vite exposes anything
// prefixed VITE_ to the browser bundle.
const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const TOKEN_KEY = 'northmedflow_token'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token) {
  localStorage.setItem(TOKEN_KEY, token)
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY)
}

// Every real endpoint requires an admin token (backend/app/auth.py) except
// /auth/login itself - attach it automatically so the individual fetch*
// functions below don't each have to remember to.
async function getJson(path) {
  const token = getToken()

  const response = await fetch(`${API_URL}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })

  if (response.status === 401 || response.status === 403) {
    clearToken()
    // A redirect alone isn't enough here - the caller's .then/.catch would
    // still run on whatever's left of this function and could flash a raw
    // error UI for a moment before the browser navigates away. Returning a
    // promise that never resolves means nothing downstream ever runs.
    window.location.href = '/login'
    return new Promise(() => {})
  }

  if (!response.ok) {
    throw new Error(`${path} failed: ${response.status}`)
  }
  return response.json()
}

// POST helper for the /optimize and /ml/* endpoints - takes a JSON body
// and otherwise behaves exactly like getJson above (same token handling).
async function postJson(path, body) {
  const token = getToken()

  const response = await fetch(`${API_URL}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
  })

  if (response.status === 401 || response.status === 403) {
    clearToken()
    window.location.href = '/login'
    return new Promise(() => {})
  }

  if (!response.ok) {
    const detail = await response.json().catch(() => null)
    throw new Error(detail?.detail || `${path} failed: ${response.status}`)
  }
  return response.json()
}

export async function login(username, password) {
  const response = await fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })

  if (!response.ok) {
    throw new Error('Incorrect username or password.')
  }

  const { access_token } = await response.json()
  setToken(access_token)
}

export function fetchCommunities() {
  return getJson('/communities/')
}

export function fetchSupplies() {
  return getJson('/supplies/')
}

export function fetchInventory() {
  return getJson('/inventory/')
}

export function fetchPriorities() {
  return getJson('/priorities/')
}

export function fetchShipmentPlan(overrides = {}) {
  return postJson('/optimize/', overrides)
}

export function fetchForecast(facilityId, productId) {
  return postJson('/ml/forecast', { facility_id: facilityId, product_id: productId })
}

export function fetchStockoutRisk(facilityId, productId) {
  return postJson('/ml/risk', { facility_id: facilityId, product_id: productId })
}

export function fetchTransportRisk(facilityId) {
  return postJson('/ml/transport-risk', { facility_id: facilityId })
}

export function fetchWhatIf(disruptions, overrides = {}) {
  return postJson('/optimize/what-if', { disruptions, ...overrides })
}

// Dynamic daily data (backend/live_data): how current the data is, and filling in
// missing days up to today (at most 14 per request - the caller loops).
export function fetchLiveStatus() {
  return getJson('/live/status')
}

export function advanceLiveData(maxDays = 14) {
  return postJson('/live/advance', { max_days: maxDays })
}
