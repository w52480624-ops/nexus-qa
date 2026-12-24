import { useEffect, useMemo, useState } from 'react'
import { App, Button, Descriptions, Drawer, Form, Input, InputNumber, Modal, Select, Space, Switch, Table, Tag, Alert } from 'antd'
import { PlusOutlined, ReloadOutlined, EditOutlined } from '@ant-design/icons'
import { api, formatDateTime } from '../api'
import type { Scenario } from '../types'


function pretty(value: any) {
  return JSON.stringify(value ?? {}, null, 2)
}

export default function ScenariosPage() {
  const { message } = App.useApp()
  const [rows, setRows] = useState<Scenario[]>([])
  const [categories, setCategories] = useState<string[]>([])
  const [loading, setLoading] = useState(false)
  const [category, setCategory] = useState<string | undefined>()
  const [keyword, setKeyword] = useState('')
  const [detail, setDetail] = useState<Scenario | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [editorOpen, setEditorOpen] = useState(false)
  const [editing, setEditing] = useState<Scenario | null>(null)
  const [saving, setSaving] = useState(false)
  const [form] = Form.useForm()

  const load = async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams()
      if (category) params.set('category', category)
      if (keyword.trim()) params.set('keyword', keyword.trim())
      const data = await api<Scenario[]>(`/scenarios?${params.toString()}`)
      setRows(data)
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => {
    api<string[]>('/scenarios/categories').then(setCategories).catch(() => {})
    load()
  }, [category])

  const openDetail = async (id: string) => {
    setDetailLoading(true)
    setDetailOpen(id)
    try {
      const data = await api<Scenario>(`/scenarios/${id}`)
      setDetail(data)
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setDetailLoading(false)
    }
  }
  const [detailOpen, setDetailOpen] = useState<string | null>(null)

  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    form.setFieldsValue({
      category: '普通问答',
      priority: 'P1',
      is_golden: true,
      execution_mode: 'browser',
      simulated_user_type: 'normal',
      timeout_seconds: 180,
      max_tokens: 100000,
      steps: '[\n  {"input": "你好"}\n]',
      assertions: '[\n  {"type": "no_run", "name": "不创建 Run"},\n  {"type": "status", "value": "completed", "name": "正常完成"}\n]',
    })
    setEditorOpen(true)
  }

  const openEdit = async (scenario: Scenario) => {
    try {
      const data = await api<Scenario>(`/scenarios/${scenario.id}`)
      const v: any = data.version || {}
      setEditing(data)
      form.setFieldsValue({
        scenario_code: data.scenario_code,
        category: v.category || data.category,
        title: v.title || data.title,
        description: v.description || data.description,
        priority: v.priority || data.priority,
        is_golden: data.is_golden,
        execution_mode: v.execution_mode || 'browser',
        simulated_user_type: v.simulated_user_type || 'normal',
        timeout_seconds: v.timeout_seconds || 180,
        max_tokens: v.max_tokens || 100000,
        environment_requirements: pretty(v.environment_requirements),
        steps: pretty(v.steps),
        expected_behavior: pretty(v.expected_behavior),
        forbidden_behavior: pretty(v.forbidden_behavior),
        assertions: pretty(v.assertions),
      })
      setEditorOpen(true)
    } catch (err: any) {
      message.error(err.message)
    }
  }

  const submit = async () => {
    const values = await form.validateFields()
    let steps: any
    let assertions: any
    let expected: any
    let forbidden: any
    let envReq: any
    try {
      steps = JSON.parse(values.steps || '[]')
      assertions = JSON.parse(values.assertions || '[]')
      expected = JSON.parse(values.expected_behavior || '[]')
      forbidden = JSON.parse(values.forbidden_behavior || '[]')
      envReq = JSON.parse(values.environment_requirements || '{}')
    } catch (err: any) {
      message.error(`JSON 格式错误：${err.message}`)
      return
    }
    const payload: Record<string, any> = {
      category: values.category,
      title: values.title,
      description: values.description,
      priority: values.priority,
      is_golden: values.is_golden,
      execution_mode: values.execution_mode,
      simulated_user_type: values.simulated_user_type,
      timeout_seconds: values.timeout_seconds,
      max_tokens: values.max_tokens,
      steps,
      assertions,
      expected_behavior: expected,
      forbidden_behavior: forbidden,
      environment_requirements: envReq,
    }
    if (!editing) payload.scenario_code = values.scenario_code
    setSaving(true)
    try {
      if (editing) {
        await api(`/scenarios/${editing.id}`, { method: 'PUT', json: payload })
        message.success('已保存为新版本')
      } else {
        await api('/scenarios', { method: 'POST', json: payload })
        message.success('场景已创建')
      }
      setEditorOpen(false)
      await load()
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setSaving(false)
    }
  }

  const grouped = useMemo(() => {
    return categories.map((cat) => ({ cat, count: rows.filter((r) => r.category === cat).length }))
  }, [rows, categories])

  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">测试场景库</h1>
          <div className="qa-page-sub">
            共 {rows.length} 个场景 · {grouped.map((g) => `${g.cat} ${g.count}`).join(' / ')}
          </div>
        </div>
        <Space>
          <Input.Search
            placeholder="搜索场景 ID / 名称"
            allowClear
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onSearch={load}
            style={{ width: 220 }}
          />
          <Select
            placeholder="全部分类"
            allowClear
            value={category}
            onChange={setCategory}
            style={{ width: 160 }}
            options={categories.map((c) => ({ label: c, value: c }))}
          />
          <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建场景</Button>
        </Space>
      </div>
      <div className="qa-card">
        <Table
          rowKey="id"
          size="small"
          loading={loading}
          dataSource={rows}
          pagination={{ pageSize: 20, showSizeChanger: true }}
          columns={[
            { title: '场景 ID', dataIndex: 'scenario_code', width: 165, render: (v: string) => <span className="qa-mono">{v}</span> },
            {
              title: '名称',
              dataIndex: 'title',
              render: (value: string, record) => (
                <a onClick={() => openDetail(record.id)}>{value}</a>
              ),
            },
            { title: '分类', dataIndex: 'category', width: 130, render: (v: string) => <Tag>{v}</Tag> },
            { title: '优先级', dataIndex: 'priority', width: 75 },
            { title: '版本', dataIndex: 'current_version', width: 65, render: (v: number) => `v${v}` },
            { title: '执行方式', width: 95, render: (_: any, r) => <Tag color={r.version?.execution_mode === 'browser' ? 'blue' : 'purple'}>{r.version?.execution_mode || '—'}</Tag> },
            { title: '黄金', dataIndex: 'is_golden', width: 70, render: (v: boolean) => (v ? <Tag color="gold">是</Tag> : '否') },
            { title: '更新时间', dataIndex: 'updated_at', width: 170, render: (v: string) => formatDateTime(v) },
            {
              title: '操作',
              width: 160,
              render: (_: any, record) => (
                <Space size={4}>
                  <Button size="small" type="link" onClick={() => openDetail(record.id)}>详情</Button>
                  <Button size="small" type="link" icon={<EditOutlined />} onClick={() => openEdit(record)}>新版本</Button>
                </Space>
              ),
            },
          ]}
        />
      </div>
      <Drawer
        title={detail ? `${detail.scenario_code} · ${detail.title}` : '场景详情'}
        open={Boolean(detailOpen)}
        onClose={() => { setDetailOpen(null); setDetail(null) }}
        width={780}
      >
        {detailLoading || !detail ? <div className="qa-empty">加载中…</div> : (
          <div>
            <Descriptions column={2} size="small" bordered style={{ marginBottom: 16 }}>
              <Descriptions.Item label="分类">{detail.category}</Descriptions.Item>
              <Descriptions.Item label="优先级">{detail.priority}</Descriptions.Item>
              <Descriptions.Item label="当前版本">v{detail.current_version}</Descriptions.Item>
              <Descriptions.Item label="执行方式">{detail.version?.execution_mode}</Descriptions.Item>
              <Descriptions.Item label="模拟用户">{detail.version?.simulated_user_type}</Descriptions.Item>
              <Descriptions.Item label="黄金场景">{detail.is_golden ? '是' : '否'}</Descriptions.Item>
              <Descriptions.Item label="超时 / 预算">{(detail.version?.timeout_seconds ?? 0)}s / {detail.version?.max_tokens} tokens</Descriptions.Item>
              <Descriptions.Item label="环境要求">{Object.keys(detail.version?.environment_requirements || {}).join(', ') || '无'}</Descriptions.Item>
            </Descriptions>
            <h4>场景描述</h4>
            <p style={{ color: '#4b5563' }}>{detail.description || '—'}</p>
            <h4>对话步骤</h4>
            {detail.version?.steps?.map((step, idx) => (
              <div key={idx} className="qa-card" style={{ marginBottom: 8, padding: '10px 12px' }}>
                <div style={{ fontWeight: 600, marginBottom: 4 }}>步骤 {idx + 1}</div>
                <div>{step.input || step.content || '—'}</div>
                {step.reload_after && <Tag style={{ marginTop: 6 }}>完成后刷新页面</Tag>}
                {step.cancel_after_ms && <Tag style={{ marginTop: 6 }} color="orange">{step.cancel_after_ms}ms 后取消</Tag>}
              </div>
            ))}
            <h4>预期行为</h4>
            <ul>{detail.version?.expected_behavior?.map((item, i) => <li key={i}>{item}</li>)}</ul>
            <h4>禁止行为</h4>
            <ul>{detail.version?.forbidden_behavior?.map((item, i) => <li key={i}>{item}</li>)}</ul>
            <h4>断言与评估器</h4>
            <pre className="qa-pre">{pretty(detail.version?.assertions)}</pre>
            <h4 style={{ marginTop: 16 }}>版本历史</h4>
            <Table
              rowKey="id"
              size="small"
              pagination={false}
              dataSource={detail.versions || []}
              columns={[
                { title: '版本', dataIndex: 'version', width: 65, render: (v: number) => `v${v}` },
                { title: '标题', dataIndex: 'title' },
                { title: '方式', dataIndex: 'execution_mode', width: 85 },
                { title: '创建时间', dataIndex: 'created_at', width: 170, render: (v: string) => formatDateTime(v) },
              ]}
            />
          </div>
        )}
      </Drawer>
      <Modal
        title={editing ? `编辑场景（保存为新版本）：${editing.scenario_code}` : '新建测试场景'}
        open={editorOpen}
        onCancel={() => setEditorOpen(false)}
        onOk={submit}
        confirmLoading={saving}
        width={820}
        okText="保存"
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            {!editing && (
              <Form.Item label="场景 ID" name="scenario_code" rules={[{ required: true, message: '请输入唯一场景 ID' }]}>
                <Input placeholder="QA-CUSTOM-001" />
              </Form.Item>
            )}
            <Form.Item label="场景名称" name="title" rules={[{ required: true, message: '请输入名称' }]}>
              <Input />
            </Form.Item>
            <Form.Item label="分类" name="category" rules={[{ required: true }]}>
              <Select options={categories.map((c) => ({ label: c, value: c }))} />
            </Form.Item>
            <Form.Item label="优先级" name="priority">
              <Select options={['P0', 'P1', 'P2', 'P3'].map((p) => ({ label: p, value: p }))} />
            </Form.Item>
            <Form.Item label="执行方式" name="execution_mode">
              <Select options={[{ label: 'browser（真实浏览器）', value: 'browser' }, { label: 'api（API 接口）', value: 'api' }]} />
            </Form.Item>
            <Form.Item label="模拟用户类型" name="simulated_user_type">
              <Select options={['normal', 'continuous', 'business', 'restricted', 'abnormal', 'admin'].map((p) => ({ label: p, value: p }))} />
            </Form.Item>
            <Form.Item label="超时（秒）" name="timeout_seconds">
              <InputNumber min={10} max={600} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item label="Token 预算" name="max_tokens">
              <InputNumber min={1000} step={1000} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item label="黄金场景" name="is_golden" valuePropName="checked">
              <Switch />
            </Form.Item>
          </div>
          <Form.Item label="场景描述" name="description"><Input.TextArea rows={2} /></Form.Item>
          <Form.Item label="对话步骤 JSON（每步 input，可选 reload_after / cancel_after_ms）" name="steps">
            <Input.TextArea rows={5} className="qa-mono" />
          </Form.Item>
          <Form.Item label="断言 JSON" name="assertions">
            <Input.TextArea rows={6} className="qa-mono" />
          </Form.Item>
          <Form.Item label="预期行为 JSON" name="expected_behavior">
            <Input.TextArea rows={3} className="qa-mono" />
          </Form.Item>
          <Form.Item label="禁止行为 JSON" name="forbidden_behavior">
            <Input.TextArea rows={3} className="qa-mono" />
          </Form.Item>
          <Form.Item label="环境要求 JSON" name="environment_requirements">
            <Input.TextArea rows={2} className="qa-mono" />
          </Form.Item>
          {editing && <Alert type="info" showIcon message="保存将创建新版本，历史场景版本与测试记录保持不变。" />}
        </Form>
      </Modal>
    </div>
  )
}
