import { useEffect, useState } from 'react'
import { advanceLiveData, fetchLiveStatus } from '../api/client'

// Shows how current the data is ("Data as of 28 Nov 2026") and, when it is
// behind, an Update button that fills in the missing days (real weather,
// simulated usage and stock, shipment arrivals, weekly plans - see
// backend/live_data/daily.py) and then reloads so every page shows them.
// A scheduled job normally keeps it current; the button is for demos and
// for catching up after the job hasn't run.

const MAX_REQUESTS = 30 // 30 x 14 days: enough to catch up over a year

function formatDate(isoDate) {
  const [year, month, day] = isoDate.split('-').map(Number)
  return new Date(year, month - 1, day).toLocaleDateString('en-CA', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

function DataClock({ reload = () => window.location.reload() }) {
  const [status, setStatus] = useState(null)
  const [updating, setUpdating] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    fetchLiveStatus()
      .then((data) => {
        if (!cancelled) setStatus(data)
      })
      .catch(() => {
        if (!cancelled) setError('Data date unavailable')
      })
    return () => {
      cancelled = true
    }
  }, [])

  async function update() {
    setUpdating(true)
    setError(null)
    try {
      let latest = status
      for (let i = 0; i < MAX_REQUESTS && latest.days_behind > 0; i += 1) {
        latest = await advanceLiveData()
        setStatus((previous) => ({ ...previous, ...latest }))
        if (latest.days_added === 0) break
      }
      reload()
    } catch (err) {
      const message = err.message.includes('already running')
        ? err.message
        : `Update failed: ${err.message}`
      setError(message)
      setUpdating(false)
    }
  }

  if (error && !status) {
    return <span className="text-xs text-[#a9bccb]">{error}</span>
  }
  if (!status || !status.data_as_of) {
    return null
  }

  const behind = status.days_behind > 0
  return (
    <span className="inline-flex items-center gap-2 text-xs text-[#a9bccb]" aria-label="Data freshness">
      <span>
        Data as of <span className="font-medium text-white">{formatDate(status.data_as_of)}</span>
        {behind && !updating && ` · ${status.days_behind} day${status.days_behind === 1 ? '' : 's'} behind`}
      </span>
      {behind && (
        <button
          type="button"
          onClick={update}
          disabled={updating}
          className="rounded-md border border-white/20 px-2 py-0.5 font-medium text-white hover:bg-white/10 disabled:opacity-60"
        >
          {updating ? 'Updating…' : 'Update'}
        </button>
      )}
      {error && <span role="alert">{error}</span>}
    </span>
  )
}

export default DataClock
