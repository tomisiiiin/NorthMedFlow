import { NavLink, Outlet } from 'react-router-dom'

// NavLink (not Link) so the active route gets a distinct style - useful
// once there are more than two pages and it's not obvious which one you're on.
const linkClasses = ({ isActive }) =>
  `px-3 py-2 rounded-md text-sm font-medium ${
    isActive ? 'bg-slate-800 text-white' : 'text-slate-600 hover:bg-slate-100'
  }`

function Layout() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-800">
      <header className="border-b border-slate-200 bg-white">
        <nav className="max-w-5xl mx-auto px-4 py-3 flex items-center gap-4">
          <span className="text-lg font-semibold">NorthMedFlow</span>
          <NavLink to="/communities" className={linkClasses}>
            Communities
          </NavLink>
          <NavLink to="/inventory" className={linkClasses}>
            Inventory
          </NavLink>
        </nav>
      </header>
      <main className="max-w-5xl mx-auto px-4 py-6">
        {/* Outlet renders whichever route matched - this is what makes
            Layout shared chrome instead of a copy-pasted header per page. */}
        <Outlet />
      </main>
    </div>
  )
}

export default Layout
