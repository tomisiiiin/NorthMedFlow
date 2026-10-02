import { render, screen } from '@testing-library/react'
import App from './App'

// First frontend test - deliberately simple, same role as backend's test_health.py:
// prove the test setup itself works before testing anything that matters.
describe('App', () => {
  it('renders the NorthMedFlow heading', () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: 'NorthMedFlow' })).toBeInTheDocument()
  })
})
