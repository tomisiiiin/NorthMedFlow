
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { clearToken } from '../api/client'

const linkClasses = ({ isActive }) =>
  `px-3 py-2 rounded-md text-sm font-medium ${
    isActive
      ? 'bg-slate-800 text-white'
      : 'text-slate-600 hover:bg-slate-100'
  }`

function Layout() {
  const navigate = useNavigate()

  function handleLogout() {
    clearToken()
    navigate('/login', { replace: true })
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800">
      <header className="border-b border-slate-200 bg-white">
        <nav className="max-w-5xl mx-auto px-4 py-3 flex items-center gap-4">
          <span className="text-lg font-semibold">NorthMedFlow</span>

          <NavLink to="/dashboard" className={linkClasses}>
            Dashboard
          </NavLink>

          <NavLink to="/communities" className={linkClasses}>
            Communities
          </NavLink>

          <NavLink to="/inventory" className={linkClasses}>
            Inventory
          </NavLink>

          <NavLink to="/risk" className={linkClasses}>
            Risk View
          </NavLink>

          <button
            type="button"
            onClick={handleLogout}
            className="ml-auto px-3 py-2 rounded-md text-sm font-medium text-slate-600 hover:bg-slate-100"
          >
            Log out
          </button>
        </nav>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-6">
        <Outlet />
      </main>
    </div>
  )
}

export default Layout
