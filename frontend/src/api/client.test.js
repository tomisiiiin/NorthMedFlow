import { describe, it, expect, vi, beforeEach } from 'vitest'
import {
  fetchCommunities,
  login,
  getToken,
  setToken,
  clearToken,
} from './client'

function mockFetchOnce(status, body = {}) {
  global.fetch = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  })
}

describe('client auth handling', () => {
  beforeEach(() => {
    clearToken()
    vi.restoreAllMocks()
    delete window.location
    window.location = { href: '' }
  })

  it('attaches the stored token as a Bearer header on every request', async () => {
    setToken('abc123')
    mockFetchOnce(200, [])

    await fetchCommunities()

    const [, options] = global.fetch.mock.calls[0]
    expect(options.headers.Authorization).toBe('Bearer abc123')
  })

  it('sends no Authorization header when there is no stored token', async () => {
    mockFetchOnce(200, [])

    await fetchCommunities()

    const [, options] = global.fetch.mock.calls[0]
    expect(options.headers.Authorization).toBeUndefined()
  })

  it('clears the token and redirects to /login on a 401, without resolving', async () => {
    setToken('stale-token')
    mockFetchOnce(401)

    const promise = fetchCommunities()
    // Give the redirect microtask a tick, then confirm the promise never
    // settles - this is what stops a raw error UI flashing before the
    // browser navigates away.
    let settled = false
    promise.then(() => (settled = true), () => (settled = true))
    await new Promise((resolve) => setTimeout(resolve, 10))

    expect(getToken()).toBeNull()
    expect(window.location.href).toBe('/login')
    expect(settled).toBe(false)
  })

  it('clears the token and redirects to /login on a 403 too', async () => {
    setToken('stale-token')
    mockFetchOnce(403)

    fetchCommunities()
    await new Promise((resolve) => setTimeout(resolve, 10))

    expect(getToken()).toBeNull()
    expect(window.location.href).toBe('/login')
  })

  it('throws a normal error (no redirect, token kept) for a non-auth failure', async () => {
    setToken('a-valid-token')
    mockFetchOnce(500)

    await expect(fetchCommunities()).rejects.toThrow('/communities/ failed: 500')
    expect(getToken()).toBe('a-valid-token')
    expect(window.location.href).toBe('')
  })
})

describe('login', () => {
  beforeEach(() => {
    clearToken()
    vi.restoreAllMocks()
  })

  it('stores the returned token on success', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ access_token: 'new-token', token_type: 'bearer' }),
    })

    await login('admin', 'correct-password')

    expect(getToken()).toBe('new-token')
  })

  it('throws without storing anything on failure', async () => {
    global.fetch = vi.fn().mockResolvedValue({ ok: false, status: 401 })

    await expect(login('admin', 'wrong-password')).rejects.toThrow(
      'Incorrect username or password.',
    )
    expect(getToken()).toBeNull()
  })
})
