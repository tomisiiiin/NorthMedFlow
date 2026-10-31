// Falls back to localhost:8000 (the default `uvicorn app.main:app` port) for
// local dev. VITE_API_URL lets this point at a real deployed backend later
// without touching this file - set it in a .env file, Vite exposes anything
// prefixed VITE_ to the browser bundle.
const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function getJson(path) {
  const response = await fetch(`${API_URL}${path}`)
  if (!response.ok) {
    throw new Error(`${path} failed: ${response.status}`)
  }
  return response.json()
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