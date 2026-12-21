import { useEffect, useState } from 'react'
import { App, Alert, Button, Descriptions, Form, Input, InputNumber, Modal, Space, Switch, Table, Tag } from 'antd'
import { ApiOutlined, EditOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons'
import { api } from '../api'
import type { Environment } from '../types'

const CONFIG_KEYS = [
  'cross_turn_evidence',
  'repeat_same_request',
  'orchestration_enabled',
  'mcp_read_only',
  'restricted_user',
  'cancel_support',
  'fault_injection',
  'knowledge_test_kb',
  'stock_source_configured',
]

export default function EnvironmentsPage() {
  const { message } = App.useApp()
  const [rows, setRows] = useState<Environment[]>([])
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<Environment | null>(null)
  const [saving, setSaving] = useState(false)
  const [testResult, setTestResult] = useState<Record<string, any>>({})
  const [testing, setTesting] = useState<string | null>(null)
  const [form] = Form.useForm()
  const load = () => api<Environment[]>('/environments').then(setRows).catch((e) => message.error(e.message))
  useEffect(() => { load() }, [])

  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    form.setFieldsValue({
      environment_type: 'development', headless: true, timeout_seconds: 180, budget_tokens: 100000,
      config: JSON.stringify({ cross_turn_evidence: true, repeat_same_request: true, orchestration_enabled: true, restricted_user: true, cancel_support: true }, null, 2),
    })
    setOpen(true)
  }
  const openEdit = (row: Environment) => {
    setEditing(row)
    form.setFieldsValue({
      ...row,
      login_password: '',
      observer_password: '',
      config: JSON.stringify(row.config || {}, null, 2),
    })
    setOpen(true)
  }
  const submit = async () => {
    const values = await form.validateFields()
    let config: any
    try {
      config = JSON.parse(values.config || '{}')
    } catch (err: any) {
      message.error(`配置 JSON 错误：${err.message}`)
      return
    }
    const payload: Record<string, any> = {
      name: values.name,
      base_url: values.base_url,
      environment_type: values.environment_type,
      target_nexus_sha: values.target_nexus_sha,
      login_email: values.login_email,
      observer_email: values.observer_email,
      browser_executable_path: values.browser_executable_path,
      headless: values.headless,
      timeout_seconds: values.timeout_seconds,
      budget_tokens: values.budget_tokens,
      read_only_validation: values.read_only_validation,
      is_default: values.is_default,
      config,
    }
    if (values.login_password) payload.login_password = values.login_password
    if (values.observer_password) payload.observer_password = values.observer_password
    setSaving(true)
    try {
      if (editing) await api(`/environments/${editing.id}`, { method: 'PATCH', json: payload })
      else await api('/environments', { method: 'POST', json: payload })
      message.success('保存成功')
      setOpen(false)
      load()
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setSaving(false)
    }
  }
  const testEnv = async (id: string) => {
    setTesting(id)
    try {
      const res = await api(`/environments/${id}/test`, { method: 'POST' })
      setTestResult((prev) => ({ ...prev, [id]: res }))
      if (res.ok) message.success('环境连接正常')
      else message.error('环境连接失败')
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setTesting(null)
    }
  }
  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">环境与测试配置</h1>
          <div className="qa-page-sub">管理被测 NEXUS 开发/Staging 环境、测试账号、浏览器与场景能力配置；与生产环境严格区分</div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建环境</Button>
        </Space>
      </div>
      {rows.map((env) => {
        const result = testResult[env.id]
        return (
          <div className="qa-card" key={env.id} style={{ marginBottom: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16 }}>
              <div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>
                  {env.name} {env.is_default && <Tag color="blue">默认</Tag>} <Tag>{env.environment_type}</Tag>
                </div>
                <div style={{ color: '#6b7280', fontSize: 13, marginTop: 4 }}>{env.base_url}</div>
              </div>
              <Space>
                <Button icon={<ApiOutlined />} loading={testing === env.id} onClick={() => testEnv(env.id)}>测试连接</Button>
                <Button icon={<EditOutlined />} onClick={() => openEdit(env)}>编辑</Button>
              </Space>
            </div>
            <Descriptions size="small" column={3} style={{ marginTop: 14 }}>
              <Descriptions.Item label="测试账号">{env.login_email || '未配置'} {env.has_login_credentials ? <Tag color="green">有密码</Tag> : <Tag color="red">无密码</Tag>}</Descriptions.Item>
              <Descriptions.Item label="观测账号">{env.observer_email || env.login_email || '—'} {env.has_observer_credentials && <Tag color="green">有密码</Tag>}</Descriptions.Item>
              <Descriptions.Item label="目标 commit">{env.target_nexus_sha || '未记录'}</Descriptions.Item>
              <Descriptions.Item label="浏览器">{env.headless ? '无头' : '有界面'} {env.browser_executable_path || '（自动查找 Chrome）'}</Descriptions.Item>
              <Descriptions.Item label="超时 / 预算">{env.timeout_seconds}s / {env.budget_tokens} tokens</Descriptions.Item>
              <Descriptions.Item label="只读验证">{env.read_only_validation ? '是' : '否'}</Descriptions.Item>
            </Descriptions>
            <div style={{ marginTop: 10 }}>
              {Object.entries(env.config || {}).map(([k, v]) => (
                <Tag key={k} color={v ? 'green' : 'default'} style={{ marginBottom: 4 }}>{k}: {String(v)}</Tag>
              ))}
            </div>
            {result && (
              <Alert
                style={{ marginTop: 12 }}
                type={result.ok ? 'success' : 'error'}
                showIcon
                message={result.ok ? `连接正常 · observability 契约 ${result.observability_available ? `v${result.observability_contract}` : '不可用'}` : `连接失败：${result.error}`}
              />
            )}
          </div>
        )
      })}
      <div className="qa-card">
        <h3 className="qa-section-title">环境能力配置说明</h3>
        <div style={{ color: '#6b7280', fontSize: 13, lineHeight: 1.9 }}>
          <div><b>cross_turn_evidence</b>：支持多轮上下文证据采集</div>
          <div><b>repeat_same_request</b>：支持同一 client_request_id 幂等重试验证</div>
          <div><b>orchestration_enabled</b>：支持 Task / 复杂编排场景</div>
          <div><b>mcp_read_only</b>：已配置真实只读 MCP 服务与账号授权</div>
          <div><b>restricted_user</b>：已配置受限权限测试账号</div>
          <div><b>cancel_support</b>：支持流式取消与收尾验证</div>
          <div><b>fault_injection</b>：允许受控模型故障注入验证（不得指向生产）</div>
          <div><b>knowledge_test_kb</b>：已配置测试知识库与访问授权</div>
        </div>
      </div>
      <Modal title={editing ? '编辑环境' : '新建测试环境'} open={open} onCancel={() => setOpen(false)} onOk={submit} confirmLoading={saving} width={760} okText="保存">
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <Form.Item label="环境名称" name="name" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item label="NEXUS 地址" name="base_url" rules={[{ required: true }]}><Input placeholder="http://127.0.0.1:18084" /></Form.Item>
            <Form.Item label="环境类型" name="environment_type"><Input placeholder="development / staging / production-readonly" /></Form.Item>
            <Form.Item label="目标 commit SHA" name="target_nexus_sha"><Input /></Form.Item>
            <Form.Item label="登录测试账号邮箱" name="login_email"><Input /></Form.Item>
            <Form.Item label="登录测试账号密码" name="login_password"><Input.Password placeholder={editing?.has_login_credentials ? '已配置，留空不修改' : '加密保存'} /></Form.Item>
            <Form.Item label="观测账号邮箱" name="observer_email"><Input placeholder="默认同登录账号" /></Form.Item>
            <Form.Item label="观测账号密码" name="observer_password"><Input.Password placeholder={editing?.has_observer_credentials ? '已配置，留空不修改' : '加密保存'} /></Form.Item>
            <Form.Item label="Chrome 可执行路径" name="browser_executable_path"><Input placeholder="留空自动查找" /></Form.Item>
            <Form.Item label="超时（秒）" name="timeout_seconds"><InputNumber min={10} max={1800} style={{ width: '100%' }} /></Form.Item>
            <Form.Item label="Token 预算" name="budget_tokens"><InputNumber min={1000} step={1000} style={{ width: '100%' }} /></Form.Item>
            <Form.Item label="无头浏览器" name="headless" valuePropName="checked"><Switch /></Form.Item>
            <Form.Item label="只读验证" name="read_only_validation" valuePropName="checked"><Switch /></Form.Item>
            <Form.Item label="默认环境" name="is_default" valuePropName="checked"><Switch /></Form.Item>
          </div>
          <Form.Item label="场景能力配置 JSON" name="config"><Input.TextArea rows={8} className="qa-mono" /></Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
