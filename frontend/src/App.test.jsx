import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { vi } from 'vitest'
import App from './App'

// App now renders routed views that fetch on mount (CommunityView is the
// default route) - stub fetch so this stays a routing/layout test, not a
// network test. CommunityView/InventoryView get their own fetch-behavior
// tests.
beforeEach(() => {
  global.fetch = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => [],
  })
})

describe('App', () => {
  it('shows the nav with links to Communities and Inventory', () => {
    render(<App />, { wrapper: MemoryRouter })

    expect(screen.getByRole('link', { name: 'Communities' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Inventory' })).toBeInTheDocument()
  })

  it('redirects the index route to /communities', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>,
    )

    expect(await screen.findByRole('columnheader', { name: 'Name' })).toBeInTheDocument()
  })
})
