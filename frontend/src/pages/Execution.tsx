import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { App, Alert, Button, Form, Input, Progress, Select, Space, Table, Tag } from 'antd'
import { PlayCircleOutlined, StopOutlined, ReloadOutlined } from '@ant-design/icons'
import { api, CASE_STATUS_COLOR, formatDateTime, RUN_STATUS_COLOR } from '../api'
import type { Environment, Scenario, TestRun } from '../types'

const EVENT_LABEL: Record<string, string> = {
  'run.started': '测试批次开始',
  'run.finished': '测试批次结束',
  'case.started': '场景开始',
  'case.finished': '场景结束',
  'case.error': '场景执行异常',
  'browser.login': '浏览器登录 NEXUS',
  'browser.action': '模拟用户发送消息',
  'browser.response': '等待最终答复/观测',
  'step.begin': '发送请求',
  'step.finished': '请求完成',
  'nexus.event': 'NEXUS 流式事件',
}

export default function ExecutionPage() {
  const { message, modal } = App.useApp()
  const [searchParams, setSearchParams] = useSearchParams()
  const [envs, setEnvs] = useState<Environment[]>([])
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [suites, setSuites] = useState<any[]>([])
  const [activeRun, setActiveRun] = useState<TestRun | null>(null)
  const [events, setEvents] = useState<any[]>([])
  const lastIdRef = useRef(0)
  const [starting, setStarting] = useState(false)
  const [form] = Form.useForm()

  useEffect(() => {
    Promise.all([
      api<Environment[]>('/environments'),
      api<Scenario[]>('/scenarios'),
      api<any[]>('/suites'),
    ]).then(([e, s, su]) => {
      setEnvs(e)
      setScenarios(s)
      setSuites(su)
      const defaultEnv = e.find((x) => x.is_default) || e[0]
      if (defaultEnv) form.setFieldsValue({ environment_id: defaultEnv.id, execution_mode: 'scenario', source: 'suite' })
    }).catch((err) => message.error(err.message))
  }, [])

  const activeId = searchParams.get('run')

  const loadRun = async (id: string) => {
    const run = await api<TestRun>(`/runs/${id}`)
    setActiveRun(run)
  }

  useEffect(() => {
    if (!activeId) return
    lastIdRef.current = 0
    setEvents([])
    loadRun(activeId).catch((e) => message.error(e.message))
    const timer = setInterval(async () => {
      try {
        const [run, ev] = await Promise.all([
          api<TestRun>(`/runs/${activeId}`),
          api<{ events: any[]; last_id: number }>(`/runs/${activeId}/events?since=${lastIdRef.current}`),
        ])
        setActiveRun(run)
        if (ev.events.length) {
          lastIdRef.current = ev.last_id
          setEvents((prev) => [...prev, ...ev.events].slice(-400))
        }
        if (['completed', 'cancelled', 'failed'].includes(run.status)) {
          clearInterval(timer)
        }
      } catch (err: any) {
        console.error(err)
      }
    }, 1200)
    return () => clearInterval(timer)
  }, [activeId])

  const start = async () => {
    const values = await form.validateFields()
    const payload: Record<string, any> = {
      name: values.name || `测试批次 ${new Date().toLocaleString('zh-CN', { hour12: false })}`,
      environment_id: values.environment_id,
      execution_mode: values.execution_mode || 'scenario',
      mode: values.source === 'suite' ? 'regression' : 'single',
    }
    if (values.source === 'suite') {
      if (values.suite_id) payload.suite_id = values.suite_id
    } else if (values.source === 'scenarios') {
      payload.scenario_codes = values.scenario_codes || []
    } else if (values.source === 'categories') {
      payload.categories = values.categories || []
    }
    if (!payload.scenario_codes && !payload.categories && !payload.suite_id) {
      // 默认黄金测试集
    }
    setStarting(true)
    try {
      const run = await api<TestRun>('/runs', { method: 'POST', json: payload })
      message.success('测试已启动')
      setSearchParams({ run: run.id })
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setStarting(false)
    }
  }

  const cancelRun = async () => {
    if (!activeRun) return
    modal.confirm({
      title: '确认终止测试批次？',
      content: '正在执行的场景会记录取消原因并停止后续场景。',
      onOk: async () => {
        await api(`/runs/${activeRun.id}/cancel`, { method: 'POST' })
        message.success('已发送终止请求')
        loadRun(activeRun.id)
      },
    })
  }

  const source = Form.useWatch('source', form)
  const categories = useMemo(() => Array.from(new Set(scenarios.map((s) => s.category))), [scenarios])
  const progress = activeRun && activeRun.total_cases > 0
    ? Math.round(((activeRun.passed_cases + activeRun.failed_cases + activeRun.blocked_cases + activeRun.skipped_cases + activeRun.error_cases) / activeRun.total_cases) * 100)
    : 0
  const running = activeRun && ['pending', 'running'].includes(activeRun.status)

  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">测试执行中心</h1>
          <div className="qa-page-sub">单场景 / 测试集 / 黄金回归 / 分类执行，实时展示测试进度、模拟用户行为与 NEXUS 执行事件</div>
        </div>
      </div>
      <div className="qa-card" style={{ marginBottom: 16 }}>
        <Form form={form} layout="vertical" initialValues={{ execution_mode: 'scenario', source: 'suite' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr 1fr 1fr', gap: 12 }}>
            <Form.Item label="被测环境" name="environment_id" rules={[{ required: true, message: '请选择环境' }]}>
              <Select options={envs.map((e) => ({ label: `${e.name} · ${e.base_url}`, value: e.id }))} />
            </Form.Item>
            <Form.Item label="测试批次名称" name="name"><Input placeholder="留空自动生成" /></Form.Item>
            <Form.Item label="执行方式" name="execution_mode">
              <Select options={[{ label: '跟随场景定义', value: 'scenario' }, { label: '全部 API', value: 'api' }, { label: '全部浏览器', value: 'browser' }]} />
            </Form.Item>
            <Form.Item label="场景来源" name="source">
              <Select options={[
                { label: '黄金测试集 / 测试集', value: 'suite' },
                { label: '指定场景', value: 'scenarios' },
                { label: '按分类', value: 'categories' },
              ]} />
            </Form.Item>
          </div>
          {source === 'suite' && (
            <Form.Item label="测试集" name="suite_id">
              <Select allowClear placeholder="默认：黄金测试集（60 项）" options={suites.map((s) => ({ label: `${s.name}（${s.scenario_codes?.length || 0} 项）`, value: s.id }))} />
            </Form.Item>
          )}
          {source === 'scenarios' && (
            <Form.Item label="选择场景" name="scenario_codes" rules={[{ required: true, message: '请选择至少一个场景' }]}>
              <Select
                mode="multiple"
                showSearch
                optionFilterProp="label"
                placeholder="搜索并选择场景"
                options={scenarios.map((s) => ({ label: `${s.scenario_code} · ${s.title}（${s.version?.execution_mode || 'browser'}）`, value: s.scenario_code }))}
              />
            </Form.Item>
          )}
          {source === 'categories' && (
            <Form.Item label="选择分类" name="categories" rules={[{ required: true, message: '请选择至少一个分类' }]}>
              <Select mode="multiple" options={categories.map((c) => ({ label: c, value: c }))} />
            </Form.Item>
          )}
          <Space>
            <Button type="primary" size="large" icon={<PlayCircleOutlined />} loading={starting} onClick={start}>
              开始执行测试
            </Button>
            <span style={{ color: '#6b7280', fontSize: 12 }}>当前并发上限由 QA 服务配置控制；真实浏览器将登录所选 NEXUS 测试环境。</span>
          </Space>
        </Form>
      </div>

      {activeRun && (
        <>
          <div className="qa-card" style={{ marginBottom: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
              <div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>
                  {activeRun.name} <Tag color={RUN_STATUS_COLOR[activeRun.status]}>{activeRun.status}</Tag>
                </div>
                <div style={{ color: '#6b7280', fontSize: 12, marginTop: 2 }}>
                  Run ID: <span className="qa-mono">{activeRun.id}</span> · 目标 {activeRun.target_base_url}
                </div>
              </div>
              <Space>
                <Button icon={<ReloadOutlined />} onClick={() => loadRun(activeRun.id)}>刷新</Button>
                {running && <Button danger icon={<StopOutlined />} onClick={cancelRun}>终止</Button>}
                <Link to={`/runs/${activeRun.id}`}><Button>查看完整报告</Button></Link>
              </Space>
            </div>
            <Progress percent={progress} status={activeRun.status === 'failed' ? 'exception' : activeRun.status === 'completed' ? 'success' : 'active'} />
            <Space size={16} style={{ marginTop: 8, fontSize: 13 }}>
              <span>总数 {activeRun.total_cases}</span>
              <span style={{ color: '#16a34a' }}>通过 {activeRun.passed_cases}</span>
              <span style={{ color: '#dc2626' }}>失败 {activeRun.failed_cases}</span>
              <span style={{ color: '#d97706' }}>阻塞 {activeRun.blocked_cases}</span>
              <span>跳过 {activeRun.skipped_cases}</span>
              <span style={{ color: '#a21caf' }}>错误 {activeRun.error_cases}</span>
            </Space>
          </div>
          <div className="qa-grid-2">
            <div className="qa-card">
              <h3 className="qa-section-title">场景执行进度</h3>
              <Table
                rowKey="id"
                size="small"
                pagination={false}
                dataSource={activeRun.cases || []}
                columns={[
                  { title: '场景', width: 160, render: (_: any, r) => <span className="qa-mono">{r.scenario_code}</span> },
                  { title: '名称', dataIndex: 'scenario_title', ellipsis: true },
                  { title: '方式', dataIndex: 'execution_mode', width: 75 },
                  { title: '状态', dataIndex: 'status', width: 100, render: (v: string) => <Tag color={CASE_STATUS_COLOR[v]}>{v}</Tag> },
                  { title: '失败原因', dataIndex: 'failure_message', ellipsis: true, render: (v: string) => v || '—' },
                ]}
              />
            </div>
            <div className="qa-card">
              <h3 className="qa-section-title">实时执行事件</h3>
              <div className="qa-timeline">
                {events.length === 0 ? <div className="qa-empty">等待执行事件…</div> : events.slice().reverse().map((ev) => (
                  <div className="qa-timeline-item" key={`${ev.id}`}>
                    <div className="qa-timeline-time">{formatDateTime(ev.created_at).split(' ')[1]}</div>
                    <div className="qa-timeline-type">{EVENT_LABEL[ev.type] || ev.type}</div>
                    <div className="qa-timeline-body">
                      {ev.payload?.scenario_code || ev.payload?.input || ev.payload?.state || JSON.stringify(ev.payload).slice(0, 160)}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
      {!activeRun && (
        <Alert type="info" showIcon message="选择一个被测环境与场景来源，点击「开始执行测试」后，此处会实时显示进度、模拟用户动作与 NEXUS 执行事件。" />
      )}
    </div>
  )
}
