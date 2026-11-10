import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import GlobeMapModal from './GlobeMapModal'

// react-globe.gl needs real WebGL, which jsdom (our test environment) can't
// provide - it throws constructing THREE.WebGLRenderer. Stub it with a
// lightweight component that exposes onPointClick, so we can test our own
// logic (the modal shell, the detail panel, the legend) without needing a
// real globe to render.
vi.mock('react-globe.gl', () => ({
  default: ({ pointsData, onPointClick }) => (
    <div data-testid="mock-globe">
      {pointsData.map((d) => (
        <button key={d.id} type="button" onClick={() => onPointClick(d)}>
          {d.name}
        </button>
      ))}
    </div>
  ),
}))

function summary(overrides) {
  return {
    id: 'facility-1',
    name: 'Iqaluit',
    province: 'Nunavut',
    latitude: 63.75,
    longitude: -68.51,
    status: 'stable',
    counts: { critical: 0, warning: 0, stable: 1, unknown: 0 },
    items: [
      {
        product_id: 'p1',
        product_name: 'N95 Respirators',
        criticality: 'vital',
        buffer_days: 20,
      },
    ],
    ...overrides,
  }
}

describe('GlobeMapModal', () => {
  let onClose

  beforeEach(() => {
    onClose = vi.fn()
  })

  it('shows the legend and one point per plottable community', () => {
    render(<GlobeMapModal summaries={[summary()]} onClose={onClose} />)

    expect(screen.getByRole('dialog')).toBeInTheDocument()
    expect(screen.getByText('Critical')).toBeInTheDocument()
    expect(screen.getByText('At risk')).toBeInTheDocument()
    expect(screen.getByText('Stable')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Iqaluit' })).toBeInTheDocument()
  })

  it('does not plot a community with no latitude/longitude on record', () => {
    render(
      <GlobeMapModal
        summaries={[summary({ id: 'facility-2', name: 'Unmapped', latitude: null, longitude: null })]}
        onClose={onClose}
      />,
    )

    expect(screen.queryByRole('button', { name: 'Unmapped' })).not.toBeInTheDocument()
  })

  it('calls onClose when the close button is clicked', async () => {
    const user = userEvent.setup()
    render(<GlobeMapModal summaries={[summary()]} onClose={onClose} />)

    await user.click(screen.getByRole('button', { name: /Close/ }))

    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('calls onClose on Escape', async () => {
    const user = userEvent.setup()
    render(<GlobeMapModal summaries={[summary()]} onClose={onClose} />)

    await user.keyboard('{Escape}')

    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('shows the community detail panel, with its products, after clicking a point', async () => {
    const user = userEvent.setup()
    render(<GlobeMapModal summaries={[summary()]} onClose={onClose} />)

    await user.click(screen.getByRole('button', { name: 'Iqaluit' }))

    expect(screen.getByText('Nunavut')).toBeInTheDocument()
    expect(screen.getByText('N95 Respirators')).toBeInTheDocument()
  })

  it('closes the detail panel without closing the whole modal', async () => {
    const user = userEvent.setup()
    render(<GlobeMapModal summaries={[summary()]} onClose={onClose} />)

    await user.click(screen.getByRole('button', { name: 'Iqaluit' }))
    await user.click(screen.getByRole('button', { name: 'Close community details' }))

    expect(screen.queryByText('N95 Respirators')).not.toBeInTheDocument()
    expect(onClose).not.toHaveBeenCalled()
  })
})
