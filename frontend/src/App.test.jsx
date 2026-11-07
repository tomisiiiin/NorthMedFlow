import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { vi } from 'vitest'
import App from './App'
import { setToken, clearToken } from './api/client'

// App now renders routed views that fetch on mount (CommunityView is the
// default route) - stub fetch so this stays a routing/layout test, not a
// network test. CommunityView/InventoryView get their own fetch-behavior
// tests.
beforeEach(() => {
  global.fetch = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => [],
  })
  clearToken()
})

describe('App, signed in', () => {
  beforeEach(() => {
    setToken('fake-token')
  })

  it('shows the nav with links to Communities and Inventory', () => {
    render(<App />, { wrapper: MemoryRouter })

    expect(screen.getByRole('link', { name: 'Communities' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Inventory' })).toBeInTheDocument()
  })

  it('redirects the index route to /dashboard', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>,
    )

    expect(
      await screen.findByRole('heading', { name: 'Dashboard' }),
    ).toBeInTheDocument()
  })
})

describe('App, signed out', () => {
  it('redirects a protected route to /login when there is no token', () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <App />
      </MemoryRouter>,
    )

    expect(
      screen.getByRole('heading', { name: 'NorthMedFlow' }),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Username')).toBeInTheDocument()
  })
})
