import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import CommunityView from './views/CommunityView'
import InventoryView from './views/InventoryView'

function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        {/* No dedicated home page yet - land on Communities until the
            Week 5 dashboard exists. */}
        <Route index element={<Navigate to="/communities" replace />} />
        <Route path="communities" element={<CommunityView />} />
        <Route path="inventory" element={<InventoryView />} />
      </Route>
    </Routes>
  )
}

export default App
