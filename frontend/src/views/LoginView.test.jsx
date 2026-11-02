import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { vi } from 'vitest'
import LoginView from './LoginView'
import { login } from '../api/client'

vi.mock('../api/client', () => ({
  login: vi.fn(),
}))

function renderLoginView() {
  render(
    <MemoryRouter initialEntries={['/login']}>
      <Routes>
        <Route path="/login" element={<LoginView />} />
        <Route path="/dashboard" element={<p>Dashboard page</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('LoginView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('navigates to the dashboard after a successful login', async () => {
    login.mockResolvedValue(undefined)
    const user = userEvent.setup()

    renderLoginView()

    await user.type(screen.getByLabelText('Username'), 'admin')
    await user.type(screen.getByLabelText('Password'), 'correct-password')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(login).toHaveBeenCalledWith('admin', 'correct-password')
    expect(await screen.findByText('Dashboard page')).toBeInTheDocument()
  })

  it('shows an error message and stays on the login page when login fails', async () => {
    login.mockRejectedValue(new Error('Incorrect username or password.'))
    const user = userEvent.setup()

    renderLoginView()

    await user.type(screen.getByLabelText('Username'), 'admin')
    await user.type(screen.getByLabelText('Password'), 'wrong-password')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(
      await screen.findByText('Incorrect username or password.'),
    ).toBeInTheDocument()
    expect(screen.queryByText('Dashboard page')).not.toBeInTheDocument()
  })
})
