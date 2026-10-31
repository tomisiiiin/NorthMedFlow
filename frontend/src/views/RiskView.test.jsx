import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import RiskView from './RiskView'

describe('RiskView', () => {
  it('displays the Risk View heading', () => {
    render(<RiskView />)

    expect(
      screen.getByRole('heading', { name: 'Risk View' }),
    ).toBeInTheDocument()
  })

  it('displays the risk analysis placeholder', () => {
    render(<RiskView />)

    expect(screen.getByText('Risk Analysis')).toBeInTheDocument()
    expect(
      screen.getByText(/Risk analysis is currently under development/),
    ).toBeInTheDocument()
  })
})