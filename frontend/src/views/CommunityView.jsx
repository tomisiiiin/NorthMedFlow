import { useEffect, useState } from 'react'
import { fetchCommunities } from '../api/client'

function CommunityView() {
  const [communities, setCommunities] = useState([])
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchCommunities()
      .then(setCommunities)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <p>Loading communities...</p>
  if (error) return <p className="text-red-600">Failed to load communities: {error}</p>

  return (
    <table className="w-full text-left border-collapse">
      <thead>
        <tr className="border-b border-slate-300 text-sm text-slate-500">
          <th className="py-2 pr-4">Name</th>
          <th className="py-2 pr-4">Community</th>
          <th className="py-2 pr-4">Province / Territory</th>
        </tr>
      </thead>
      <tbody>
        {communities.map((c) => (
          <tr key={c.id} className="border-b border-slate-100">
            <td className="py-2 pr-4">{c.name}</td>
            <td className="py-2 pr-4">{c.community}</td>
            <td className="py-2 pr-4">{c.province_territory}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default CommunityView
