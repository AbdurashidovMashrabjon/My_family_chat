import { useState, useEffect, createContext, useContext } from 'react'
import { BrowserRouter, Routes, Route, Navigate, Link, useLocation } from 'react-router-dom'
import axios from 'axios'

// ─── API ──────────────────────────────────────────────────
const API_BASE = 'https://api.yourdomain.com/api'

const api = axios.create({ baseURL: API_BASE })
api.interceptors.request.use(cfg => {
  const token = localStorage.getItem('admin_token')
  if (token) cfg.headers.Authorization = `Bearer ${token}`
  return cfg
})
api.interceptors.response.use(r => r, err => {
  if (err.response?.status === 401) {
    localStorage.removeItem('admin_token')
    window.location.href = '/login'
  }
  return Promise.reject(err)
})

// ─── Auth Context ─────────────────────────────────────────
const AuthCtx = createContext(null)
const useAuth = () => useContext(AuthCtx)

function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('admin_token')
    if (token) {
      api.get('/me').then(r => {
        if (r.data.is_staff) setUser(r.data)
        else localStorage.removeItem('admin_token')
      }).catch(() => localStorage.removeItem('admin_token'))
        .finally(() => setLoading(false))
    } else {
      setLoading(false)
    }
  }, [])

  const login = async (phone, password) => {
    // Admin uses phone+password special endpoint or Django admin JWT
    const r = await api.post('/auth/admin-login', { phone, password })
    localStorage.setItem('admin_token', r.data.access_token)
    setUser(r.data.user)
  }

  const logout = () => {
    localStorage.removeItem('admin_token')
    setUser(null)
  }

  return <AuthCtx.Provider value={{ user, loading, login, logout }}>{children}</AuthCtx.Provider>
}

// ─── Protected Route ──────────────────────────────────────
function ProtectedRoute({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="flex items-center justify-center h-screen"><div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-600"/></div>
  if (!user) return <Navigate to="/login" />
  return children
}

// ─── Login Page ───────────────────────────────────────────
function LoginPage() {
  const { login } = useAuth()
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true); setError('')
    try {
      await login(phone, password)
    } catch (err) {
      setError(err.response?.data?.error || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="bg-white p-8 rounded-xl shadow-lg w-full max-w-md">
        <h1 className="text-2xl font-bold mb-2">FamilyChat Admin</h1>
        <p className="text-gray-500 mb-6">Admin access only</p>
        {error && <div className="bg-red-50 text-red-700 p-3 rounded-lg mb-4">{error}</div>}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Phone</label>
            <input type="text" value={phone} onChange={e => setPhone(e.target.value)}
              className="w-full border rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="+1234567890" required />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Password</label>
            <input type="password" value={password} onChange={e => setPassword(e.target.value)}
              className="w-full border rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
              required />
          </div>
          <button type="submit" disabled={loading}
            className="w-full bg-blue-600 text-white py-2 rounded-lg font-medium hover:bg-blue-700 disabled:opacity-50">
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>
      </div>
    </div>
  )
}

// ─── Sidebar ──────────────────────────────────────────────
const navItems = [
  { to: '/dashboard', label: 'Dashboard', icon: '📊' },
  { to: '/users', label: 'Users', icon: '👥' },
  { to: '/chats', label: 'Chats', icon: '💬' },
  { to: '/app-versions', label: 'App Versions', icon: '📱' },
]

function Sidebar() {
  const { logout, user } = useAuth()
  const location = useLocation()
  return (
    <aside className="w-60 bg-gray-900 text-white flex flex-col min-h-screen">
      <div className="p-6 border-b border-gray-700">
        <h1 className="font-bold text-lg">FamilyChat</h1>
        <p className="text-gray-400 text-sm">Admin Panel</p>
      </div>
      <nav className="flex-1 p-4 space-y-1">
        {navItems.map(item => (
          <Link key={item.to} to={item.to}
            className={`flex items-center gap-3 px-3 py-2 rounded-lg transition-colors ${
              location.pathname.startsWith(item.to)
                ? 'bg-blue-600 text-white'
                : 'text-gray-300 hover:bg-gray-800'
            }`}>
            <span>{item.icon}</span>
            <span>{item.label}</span>
          </Link>
        ))}
      </nav>
      <div className="p-4 border-t border-gray-700">
        <p className="text-sm text-gray-400 mb-2">{user?.phone}</p>
        <button onClick={logout} className="text-sm text-red-400 hover:text-red-300">Logout</button>
      </div>
    </aside>
  )
}

function Layout({ children }) {
  return (
    <div className="flex min-h-screen bg-gray-100">
      <Sidebar />
      <main className="flex-1 p-8 overflow-auto">{children}</main>
    </div>
  )
}

// ─── Dashboard ────────────────────────────────────────────
function Dashboard() {
  const [stats, setStats] = useState(null)
  useEffect(() => { api.get('/admin/analytics').then(r => setStats(r.data)) }, [])

  if (!stats) return <div>Loading...</div>

  const cards = [
    { label: 'Total Users', value: stats.total_users, color: 'blue' },
    { label: 'Pending Approval', value: stats.pending_users, color: 'yellow' },
    { label: 'DAU', value: stats.dau, color: 'green' },
    { label: 'WAU', value: stats.wau, color: 'purple' },
    { label: 'Total Chats', value: stats.total_chats, color: 'indigo' },
    { label: 'Messages Today', value: stats.messages_today, color: 'pink' },
  ]

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Dashboard</h1>
      <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
        {cards.map(card => (
          <div key={card.label} className="bg-white rounded-xl p-6 shadow-sm">
            <p className="text-gray-500 text-sm">{card.label}</p>
            <p className="text-3xl font-bold mt-1">{card.value ?? '—'}</p>
          </div>
        ))}
      </div>
    </div>
  )
}

// ─── Users Page ───────────────────────────────────────────
function UsersPage() {
  const [users, setUsers] = useState([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(false)
  const [page, setPage] = useState(1)

  const loadUsers = async () => {
    setLoading(true)
    try {
      const r = await api.get('/admin/users', { params: { search, page } })
      setUsers(r.data.results || r.data)
    } finally { setLoading(false) }
  }

  useEffect(() => { loadUsers() }, [search, page])

  const action = async (userId, endpoint) => {
    try {
      await api.post(`/admin/users/${userId}/${endpoint}`)
      loadUsers()
    } catch (e) { alert(e.response?.data?.error || 'Error') }
  }

  const STATUS_COLORS = {
    ACTIVE: 'bg-green-100 text-green-700',
    PENDING: 'bg-yellow-100 text-yellow-700',
    BANNED: 'bg-red-100 text-red-700',
    DELETED: 'bg-gray-100 text-gray-500',
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">Users</h1>
        <input value={search} onChange={e => setSearch(e.target.value)}
          placeholder="Search phone or username..."
          className="border rounded-lg px-3 py-2 w-64 focus:outline-none focus:ring-2 focus:ring-blue-500" />
      </div>
      <div className="bg-white rounded-xl shadow-sm overflow-hidden">
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              {['Phone', 'Name', 'Status', 'Joined', 'Last Seen', 'Actions'].map(h => (
                <th key={h} className="text-left px-4 py-3 text-sm font-medium text-gray-600">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={6} className="text-center py-8 text-gray-400">Loading...</td></tr>
            ) : users.map(u => (
              <tr key={u.id} className="border-b hover:bg-gray-50">
                <td className="px-4 py-3 font-mono text-sm">{u.phone}</td>
                <td className="px-4 py-3">{u.first_name} {u.last_name}</td>
                <td className="px-4 py-3">
                  <span className={`text-xs px-2 py-1 rounded-full ${STATUS_COLORS[u.status] || ''}`}>
                    {u.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-sm text-gray-500">{u.created_at?.slice(0,10)}</td>
                <td className="px-4 py-3 text-sm text-gray-500">{u.last_seen_at?.slice(0,10) || '—'}</td>
                <td className="px-4 py-3">
                  <div className="flex gap-2">
                    {u.status === 'PENDING' && (
                      <button onClick={() => action(u.id, 'approve')}
                        className="text-xs bg-green-600 text-white px-2 py-1 rounded hover:bg-green-700">
                        Approve
                      </button>
                    )}
                    {u.status === 'ACTIVE' && (
                      <button onClick={() => action(u.id, 'ban')}
                        className="text-xs bg-red-600 text-white px-2 py-1 rounded hover:bg-red-700">
                        Ban
                      </button>
                    )}
                    {u.status === 'BANNED' && (
                      <button onClick={() => action(u.id, 'unban')}
                        className="text-xs bg-blue-600 text-white px-2 py-1 rounded hover:bg-blue-700">
                        Unban
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// ─── App Versions Page ────────────────────────────────────
function AppVersionsPage() {
  const [versions, setVersions] = useState([])
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({
    version_code: '', version_name: '', apk_url: '', sha256: '',
    changelog: '', file_size_bytes: '', is_latest: true
  })

  const load = async () => {
    const r = await api.get('/admin/app-versions')
    setVersions(r.data)
  }
  useEffect(() => { load() }, [])

  const submit = async (e) => {
    e.preventDefault()
    try {
      await api.post('/admin/app-versions', { ...form, version_code: parseInt(form.version_code) })
      setShowForm(false)
      setForm({ version_code: '', version_name: '', apk_url: '', sha256: '', changelog: '', file_size_bytes: '', is_latest: true })
      load()
    } catch (err) { alert(err.response?.data?.error || 'Error') }
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">App Versions</h1>
        <button onClick={() => setShowForm(!showForm)}
          className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700">
          + New Version
        </button>
      </div>

      {showForm && (
        <form onSubmit={submit} className="bg-white rounded-xl p-6 shadow-sm mb-6 grid grid-cols-2 gap-4">
          {[
            { key: 'version_code', label: 'Version Code (int)', placeholder: '2' },
            { key: 'version_name', label: 'Version Name', placeholder: '1.1.0' },
            { key: 'apk_url', label: 'APK URL', placeholder: 'https://yourdomain.com/app.apk' },
            { key: 'sha256', label: 'SHA-256', placeholder: 'abc123...' },
            { key: 'file_size_bytes', label: 'File Size (bytes)', placeholder: '5000000' },
          ].map(f => (
            <div key={f.key}>
              <label className="block text-sm font-medium mb-1">{f.label}</label>
              <input value={form[f.key]} onChange={e => setForm(p => ({...p, [f.key]: e.target.value}))}
                placeholder={f.placeholder}
                className="w-full border rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
          ))}
          <div className="col-span-2">
            <label className="block text-sm font-medium mb-1">Changelog</label>
            <textarea value={form.changelog} onChange={e => setForm(p => ({...p, changelog: e.target.value}))}
              rows={3} className="w-full border rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500" />
          </div>
          <div className="col-span-2 flex items-center gap-2">
            <input type="checkbox" id="is_latest" checked={form.is_latest}
              onChange={e => setForm(p => ({...p, is_latest: e.target.checked}))} />
            <label htmlFor="is_latest">Mark as latest (recommended)</label>
          </div>
          <div className="col-span-2 flex gap-2">
            <button type="submit" className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700">Save</button>
            <button type="button" onClick={() => setShowForm(false)} className="border px-4 py-2 rounded-lg hover:bg-gray-50">Cancel</button>
          </div>
        </form>
      )}

      <div className="bg-white rounded-xl shadow-sm overflow-hidden">
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              {['Version', 'Code', 'Released', 'Latest', 'APK URL'].map(h => (
                <th key={h} className="text-left px-4 py-3 text-sm font-medium text-gray-600">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {versions.map(v => (
              <tr key={v.id} className="border-b hover:bg-gray-50">
                <td className="px-4 py-3 font-semibold">{v.version_name}</td>
                <td className="px-4 py-3 text-gray-500">{v.version_code}</td>
                <td className="px-4 py-3 text-sm text-gray-500">{v.released_at?.slice(0,10)}</td>
                <td className="px-4 py-3">
                  {v.is_latest && <span className="bg-green-100 text-green-700 text-xs px-2 py-1 rounded-full">Latest</span>}
                </td>
                <td className="px-4 py-3">
                  <a href={v.apk_url} target="_blank" rel="noreferrer"
                    className="text-blue-600 text-sm hover:underline truncate block max-w-xs">
                    {v.apk_url}
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// ─── App ──────────────────────────────────────────────────
export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/*" element={
            <ProtectedRoute>
              <Layout>
                <Routes>
                  <Route path="/" element={<Navigate to="/dashboard" />} />
                  <Route path="/dashboard" element={<Dashboard />} />
                  <Route path="/users" element={<UsersPage />} />
                  <Route path="/app-versions" element={<AppVersionsPage />} />
                </Routes>
              </Layout>
            </ProtectedRoute>
          } />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
