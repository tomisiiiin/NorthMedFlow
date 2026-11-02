import { Navigate, Outlet } from 'react-router-dom'
import { getToken } from '../api/client'

// Wraps the real app routes - no token means the backend will reject every
// request anyway (app/auth.py), so redirect to /login before even trying.
function ProtectedRoute() {
  if (!getToken()) {
    return <Navigate to="/login" replace />
  }

  return <Outlet />
}

export default ProtectedRoute
