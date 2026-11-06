import { NavLink, Outlet } from 'react-router-dom'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/communities', label: 'Communities' },
  { to: '/inventory', label: 'Inventory' },
  { to: '/risk', label: 'Risk View' },
]

const linkClasses = ({ isActive }) =>
  `relative px-3 py-4 text-sm font-medium transition-colors ${
    isActive
      ? 'text-white after:absolute after:inset-x-3 after:bottom-0 after:h-0.5 after:bg-white'
      : 'text-[#a9bccb] hover:text-white'
  }`

// A north arrow over a supply route: the product in one mark.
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
  return (
    <div className="min-h-screen bg-paper text-ink">
      <header className="bg-ink">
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
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <Outlet />
      </main>
    </div>
  )
}

export default Layout
