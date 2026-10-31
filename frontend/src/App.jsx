
import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import CommunityView from './views/CommunityView'
import InventoryView from './views/InventoryView'
import DashboardView from './views/DashboardView'
import RiskView from './views/RiskView'

function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<DashboardView />} />
        <Route path="communities" element={<CommunityView />} />
        <Route path="inventory" element={<InventoryView />} />
        <Route path="risk" element={<RiskView />} />
      </Route>
    </Routes>
  )
}

export default App
