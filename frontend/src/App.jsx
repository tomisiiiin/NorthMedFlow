
import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import ProtectedRoute from './components/ProtectedRoute'
import LoginView from './views/LoginView'
import CommunityView from './views/CommunityView'
import InventoryView from './views/InventoryView'
import DashboardView from './views/DashboardView'
import RiskView from './views/RiskView'
import ShipmentView from './views/ShipmentView'
import WhatIfView from './views/WhatIfView'

function App() {
  return (
    <Routes>
      <Route path="login" element={<LoginView />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardView />} />
          <Route path="communities" element={<CommunityView />} />
          <Route path="inventory" element={<InventoryView />} />
          <Route path="risk" element={<RiskView />} />
          <Route path="shipments" element={<ShipmentView />} />
          <Route path="what-if" element={<WhatIfView />} />
        </Route>
      </Route>
    </Routes>
  )
}

export default App
