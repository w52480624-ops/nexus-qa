import { createContext, useContext, useEffect, useState } from 'react'
import { Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import {
  BugOutlined,
  DashboardOutlined,
  ExperimentOutlined,
  HistoryOutlined,
  LogoutOutlined,
  MessageOutlined,
  PlayCircleOutlined,
  SettingOutlined,
  SwapOutlined,
  TeamOutlined,
} from '@ant-design/icons'
import { Button, Spin } from 'antd'
import { api, ApiError } from './api'
import type { QaUser } from './types'
import LoginPage from './pages/Login'
import DashboardPage from './pages/Dashboard'
import ScenariosPage from './pages/Scenarios'
import SimulatedUsersPage from './pages/SimulatedUsers'
import ExecutionPage from './pages/Execution'
import RunsPage from './pages/Runs'
import RunDetailPage from './pages/RunDetail'
import DefectsPage from './pages/Defects'
import ComparePage from './pages/Compare'
import EnvironmentsPage from './pages/Environments'
import DefectDetailPage from './pages/DefectDetail'
import ConversationPage from './pages/Conversation'

interface AuthState {
  user: QaUser | null
  setUser: (user: QaUser | null) => void
}

const AuthContext = createContext<AuthState>({ user: null, setUser: () => {} })
export function useAuth() {
  return useContext(AuthContext)
}

const NAV_ITEMS = [
  { to: '/', label: '质量总览', icon: <DashboardOutlined />, end: true },
  { to: '/conversation', label: 'Conversation 专项', icon: <MessageOutlined /> },
  { to: '/scenarios', label: '测试场景库', icon: <ExperimentOutlined /> },
  { to: '/users', label: '模拟用户', icon: <TeamOutlined /> },
  { to: '/execution', label: '执行中心', icon: <PlayCircleOutlined /> },
  { to: '/runs', label: '运行历史', icon: <HistoryOutlined /> },
  { to: '/defects', label: '缺陷管理', icon: <BugOutlined /> },
  { to: '/compare', label: '版本质量对比', icon: <SwapOutlined /> },
  { to: '/environments', label: '环境与设置', icon: <SettingOutlined /> },
]

function Shell() {
  const { user, setUser } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const logout = async () => {
    await api('/auth/logout', { method: 'POST' })
    setUser(null)
    navigate('/login')
  }
  return (
    <div className="qa-shell">
      <aside className="qa-sidebar">
        <div className="qa-brand">
          <div className="qa-brand-title">NEXUS QA</div>
          <div className="qa-brand-sub">Agent 自动化测试与质量管理平台</div>
        </div>
        <nav className="qa-nav">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={() => {
                const active =
                  item.to === '/'
                    ? location.pathname === '/'
                    : location.pathname === item.to ||
                      location.pathname.startsWith(`${item.to}/`)
                return `qa-nav-item${active ? ' active' : ''}`
              }}
            >
              {item.icon}
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="qa-sidebar-footer">
          <div className="qa-user-name">{user?.name || user?.email}</div>
          <div className="qa-user-role">{user?.role} · {user?.email}</div>
          <Button
            size="small"
            type="text"
            icon={<LogoutOutlined />}
            onClick={logout}
            style={{ color: '#94a3b8', paddingLeft: 0, marginTop: 8 }}
          >
            退出登录
          </Button>
        </div>
      </aside>
      <main className="qa-main">
        <Outlet />
      </main>
    </div>
  )
}

function RequireAuth() {
  const { user } = useAuth()
  const location = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <Shell />
}

export default function App() {
  const [user, setUser] = useState<QaUser | null>(null)
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    api<{ user: QaUser }>('/auth/me')
      .then((data) => setUser(data.user))
      .catch((err) => {
        if (!(err instanceof ApiError) || err.status !== 401) console.error(err)
      })
      .finally(() => setLoading(false))
  }, [])
  if (loading) {
    return (
      <div className="qa-login-wrap">
        <Spin size="large" />
      </div>
    )
  }
  return (
    <AuthContext.Provider value={{ user, setUser }}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<RequireAuth />}>
          <Route index element={<DashboardPage />} />
          <Route path="conversation" element={<ConversationPage />} />
          <Route path="scenarios" element={<ScenariosPage />} />
          <Route path="users" element={<SimulatedUsersPage />} />
          <Route path="execution" element={<ExecutionPage />} />
          <Route path="runs" element={<RunsPage />} />
          <Route path="runs/:runId" element={<RunDetailPage />} />
          <Route path="defects" element={<DefectsPage />} />
          <Route path="defects/:defectId" element={<DefectDetailPage />} />
          <Route path="compare" element={<ComparePage />} />
          <Route path="environments" element={<EnvironmentsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthContext.Provider>
  )
}
