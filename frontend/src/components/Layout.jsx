
import { useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { clearToken } from '../api/client'
import DataClock from './DataClock'

const THEME_KEY = 'northmedflow_theme'

function getInitialTheme() {
  try {
    return localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

function ThemeToggle() {
  const [theme, setTheme] = useState(getInitialTheme)

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try {
      localStorage.setItem(THEME_KEY, theme)
    } catch {
      // Private window or blocked storage - the toggle still works for this
      // visit, it just won't be remembered next time.
    }
  }, [theme])

  return (
    <button
      type="button"
      onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
      aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to eye protection mode'}
      title={theme === 'dark' ? 'Switch to light mode' : 'Eye protection mode'}
      className="inline-flex h-7 w-7 items-center justify-center rounded-full border border-white/20 text-[#a9bccb] hover:text-white"
    >
      {theme === 'dark' ? (
        <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="currentColor" aria-hidden="true">
          <path d="M8 1.5a.75.75 0 0 1 .75.75v1a.75.75 0 0 1-1.5 0v-1A.75.75 0 0 1 8 1.5Zm0 11a.75.75 0 0 1 .75.75v1a.75.75 0 0 1-1.5 0v-1A.75.75 0 0 1 8 12.5Zm6.5-4.5a.75.75 0 0 1-.75.75h-1a.75.75 0 0 1 0-1.5h1a.75.75 0 0 1 .75.75Zm-11 0a.75.75 0 0 1-.75.75h-1a.75.75 0 0 1 0-1.5h1A.75.75 0 0 1 3.5 8Zm9.46-4.96a.75.75 0 0 1 0 1.06l-.71.71a.75.75 0 1 1-1.06-1.06l.71-.71a.75.75 0 0 1 1.06 0Zm-8.4 8.4a.75.75 0 0 1 0 1.06l-.71.71a.75.75 0 0 1-1.06-1.06l.71-.71a.75.75 0 0 1 1.06 0Zm8.4 1.77-.71-.71a.75.75 0 1 1 1.06-1.06l.71.71a.75.75 0 1 1-1.06 1.06ZM4.27 4.27l-.71-.71a.75.75 0 0 1 1.06-1.06l.71.71a.75.75 0 1 1-1.06 1.06ZM8 4.5A3.5 3.5 0 1 1 4.5 8 3.5 3.5 0 0 1 8 4.5Z" />
        </svg>
      ) : (
        <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="currentColor" aria-hidden="true">
          <path d="M6.1 1.5a6.5 6.5 0 1 0 8.4 8.4A6.5 6.5 0 0 1 6.1 1.5Z" />
        </svg>
      )}
    </button>
  )
}

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/communities', label: 'Communities' },
  { to: '/inventory', label: 'Inventory' },
  { to: '/risk', label: 'Risk View' },
  { to: '/shipments', label: 'Shipment Plan' },
  { to: '/what-if', label: 'What-If' },
]

const linkClasses = ({ isActive }) =>
  `relative px-3 py-4 text-sm font-medium transition-colors ${
    isActive
      ? 'text-white after:absolute after:inset-x-3 after:bottom-0 after:h-0.5 after:bg-white'
      : 'text-[#a9bccb] hover:text-white'
  }`

function BrandMark() {
  return (
    <svg viewBox="0 0 28 28" className="h-7 w-7" aria-hidden="true">
      <path d="M14 2 L20 20 L14 16 L8 20 Z" fill="#ffffff" />
      <path d="M14 2 L14 16 L8 20 Z" fill="#a9bccb" />
      <path
        d="M3 25 Q14 21 25 25"
        fill="none"
        stroke="#6fa8c7"
        strokeWidth="2"
        strokeLinecap="round"
      />
    </svg>
  )
}

function Layout() {
  const navigate = useNavigate()

  function handleLogout() {
    clearToken()
    navigate('/login', { replace: true })
  }

  return (
    <div className="min-h-screen bg-paper text-ink">
      <header className="bg-header print:hidden">
        <nav className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 px-4 sm:px-6">
          <span className="flex items-center gap-2.5 py-3 pr-4">
            <BrandMark />
            <span className="text-lg font-semibold tracking-tight text-white">
              NorthMedFlow
            </span>
          </span>

          <div className="-mb-px flex flex-wrap items-center">
            {NAV_ITEMS.map((item) => (
              <NavLink key={item.to} to={item.to} className={linkClasses}>
                {item.label}
              </NavLink>
            ))}
          </div>

          <div className="ml-auto flex items-center gap-2">
            <DataClock />

            <span
              className="hidden items-center gap-1.5 rounded-full border border-white/20 px-2.5 py-1 text-xs font-medium text-[#a9bccb] sm:inline-flex"
              title="This demo runs on synthetic facility names, capacities and product weights, not real operational data. See each record's *_is_synthetic flag for which values those are."
            >
              Demo data
            </span>

            <ThemeToggle />

            <button
              type="button"
              onClick={handleLogout}
              className="px-3 py-2 rounded-md text-sm font-medium text-[#a9bccb] hover:bg-white/10 hover:text-white"
            >
              Log out
            </button>
          </div>
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <Outlet />
      </main>
    </div>
  )
}

export default Layout
