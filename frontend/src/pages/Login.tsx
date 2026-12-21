import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Alert, Button, Form, Input } from 'antd'
import { api } from '../api'
import type { QaUser } from '../types'
import { useAuth } from '../App'

export default function LoginPage() {
  const { user, setUser } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  if (user) return <Navigate to="/" replace />
  const submit = async (values: { email: string; password: string }) => {
    setLoading(true)
    setError(null)
    try {
      const data = await api<{ user: QaUser }>('/auth/login', { method: 'POST', json: values })
      setUser(data.user)
      const from = (location.state as { from?: string } | null)?.from || '/'
      navigate(from, { replace: true })
    } catch (err: any) {
      setError(err?.message || '登录失败')
    } finally {
      setLoading(false)
    }
  }
  return (
    <div className="qa-login-wrap">
      <div className="qa-login-card">
        <h1 className="qa-login-title">NEXUS QA</h1>
        <p className="qa-login-sub">独立 Agent 自动化测试与质量管理平台 · V1.0</p>
        {error && <Alert type="error" message={error} showIcon style={{ marginBottom: 16 }} />}
        <Form layout="vertical" onFinish={submit} requiredMark={false}>
          <Form.Item
            label="邮箱"
            name="email"
            rules={[{ required: true, message: '请输入邮箱' }]}
            initialValue="qa-admin@nexus.local"
          >
            <Input size="large" placeholder="qa-admin@nexus.local" autoComplete="username" />
          </Form.Item>
          <Form.Item
            label="密码"
            name="password"
            rules={[{ required: true, message: '请输入密码' }]}
          >
            <Input.Password size="large" placeholder="请输入密码" autoComplete="current-password" />
          </Form.Item>
          <Button type="primary" htmlType="submit" size="large" block loading={loading}>
            登录
          </Button>
        </Form>
      </div>
    </div>
  )
}
