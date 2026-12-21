import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { App, Alert, Button, Descriptions, Drawer, Space, Table, Tag, Tabs } from 'antd'
import { ReloadOutlined, RedoOutlined, StopOutlined } from '@ant-design/icons'
import { api, CASE_STATUS_COLOR, DEFECT_STATUS_COLOR, DEFECT_STATUS_LABEL, formatBytes, formatDateTime, formatMs, RUN_STATUS_COLOR } from '../api'
import type { Defect, TestCaseRun, TestRun } from '../types'

function CaseDrawer({ caseId, onClose }: { caseId: string | null; onClose: () => void }) {
  const { message } = App.useApp()
  const [data, setData] = useState<any>(null)
  const [obs, setObs] = useState<any>(null)
  useEffect(() => {
    if (!caseId) return
    setData(null)
    setObs(null)
    api(`/case-runs/${caseId}`).then(setData).catch((e) => message.error(e.message))
  }, [caseId])
  const openJson = async (artifact: any) => {
    try {
      const res = await fetch(artifact.url, { credentials: 'include' })
      const json = await res.json()
      setObs({ name: artifact.name, json })
    } catch (err: any) {
      message.error('无法读取 JSON 证据')
    }
  }
  return (
    <Drawer
      title={data ? `${data.scenario_code} · ${data.scenario_title}` : '测试案例详情'}
      open={Boolean(caseId)}
      onClose={onClose}
      width={900}
    >
      {!data ? <div className="qa-empty">加载中…</div> : (
        <Tabs
          items={[
            {
              key: 'result',
              label: '判定结果',
              children: (
                <div>
                  <Descriptions size="small" column={2} bordered style={{ marginBottom: 14 }}>
                    <Descriptions.Item label="状态"><Tag color={CASE_STATUS_COLOR[data.status]}>{data.status}</Tag></Descriptions.Item>
                    <Descriptions.Item label="执行方式">{data.execution_mode}</Descriptions.Item>
                    <Descriptions.Item label="失败分类">{data.failure_category || '—'}</Descriptions.Item>
                    <Descriptions.Item label="失败信息">{data.failure_message || '—'}</Descriptions.Item>
                    <Descriptions.Item label="Trace ID"><span className="qa-mono">{data.trace_id || '—'}</span></Descriptions.Item>
                    <Descriptions.Item label="Request ID"><span className="qa-mono">{data.request_id || '—'}</span></Descriptions.Item>
                    <Descriptions.Item label="Conversation ID"><span className="qa-mono">{data.conversation_id || '—'}</span></Descriptions.Item>
                    <Descriptions.Item label="Turn ID"><span className="qa-mono">{data.turn_id || '—'}</span></Descriptions.Item>
                    <Descriptions.Item label="Task IDs">{data.task_ids?.join(', ') || '无'}</Descriptions.Item>
                    <Descriptions.Item label="Execution IDs">{data.execution_ids?.join(', ') || '无'}</Descriptions.Item>
                  </Descriptions>
                  {data.defect && (
                    <Alert
                      style={{ marginBottom: 14 }}
                      type="warning"
                      showIcon
                      message={<span>关联缺陷：<Link to={`/defects/${data.defect.id}`}>{data.defect.bug_code} {data.defect.title}</Link> <Tag color={DEFECT_STATUS_COLOR[data.defect.status]}>{DEFECT_STATUS_LABEL[data.defect.status] || data.defect.status}</Tag></span>}
                    />
                  )}
                  <Table
                    rowKey="id"
                    size="small"
                    pagination={false}
                    dataSource={data.evaluations || []}
                    columns={[
                      { title: '检查项', dataIndex: 'name', width: 180 },
                      { title: '类型', dataIndex: 'check_type', width: 110 },
                      { title: '结果', dataIndex: 'status', width: 95, render: (v: string) => <Tag color={CASE_STATUS_COLOR[v]}>{v}</Tag> },
                      { title: '证据', dataIndex: 'evidence_status', width: 90 },
                      { title: '预期', dataIndex: 'expected', ellipsis: true, render: (v: any) => typeof v === 'string' ? v : JSON.stringify(v) },
                      { title: '实际', dataIndex: 'actual', ellipsis: true, render: (v: any) => typeof v === 'string' ? v : JSON.stringify(v) },
                      { title: '说明', dataIndex: 'message', ellipsis: true },
                    ]}
                  />
                </div>
              ),
            },
            {
              key: 'steps',
              label: `对话与步骤 (${(data.step_results || []).length})`,
              children: (data.step_results || []).length === 0 ? <div className="qa-empty">暂无步骤记录</div> : (
                (data.step_results || []).map((step: any, idx: number) => {
                  const chain = step.chain || {}
                  const lastText = step.browser?.last_assistant_text || (chain.final_response || {}).content_preview || ''
                  return (
                    <div className="qa-card" key={idx} style={{ marginBottom: 12 }}>
                      <div style={{ fontWeight: 600, marginBottom: 6 }}>步骤 {idx + 1} · {step.execution_mode} · {formatMs(step.duration_ms)}</div>
                      <div style={{ marginBottom: 8 }}><b>用户输入：</b>{step.input}</div>
                      <div style={{ marginBottom: 8, whiteSpace: 'pre-wrap' }}><b>最终答复：</b>{lastText || '—'}</div>
                      {step.repeat_same_request && (
                        <div style={{ marginBottom: 8 }}><b>同键重试：</b><pre className="qa-pre">{JSON.stringify(step.repeat_same_request, null, 2)}</pre></div>
                      )}
                      <div style={{ color: '#6b7280', fontSize: 12 }}>
                        路由: {(chain.routing || {}).route || '—'} · 终态: {(chain.terminal || {}).state || step.done?.state || '—'} · 观测: {step.observation_status || (chain && chain.identity ? 'observed' : 'missing')}
                      </div>
                    </div>
                  )
                })
              ),
            },
            {
              key: 'evidence',
              label: `证据文件 (${(data.artifacts || []).length})`,
              children: (
                <div>
                  <Table
                    rowKey="id"
                    size="small"
                    pagination={false}
                    dataSource={data.artifacts || []}
                    columns={[
                      { title: '类型', dataIndex: 'kind', width: 130 },
                      { title: '文件名', dataIndex: 'name' },
                      { title: '大小', dataIndex: 'size_bytes', width: 90, render: (v: number) => formatBytes(v) },
                      { title: 'SHA256', dataIndex: 'sha256', width: 130, render: (v: string) => v ? <span className="qa-mono">{v.slice(0, 12)}…</span> : '—' },
                      {
                        title: '操作',
                        width: 160,
                        render: (_: any, r: any) => (
                          <Space size={4}>
                            <a href={r.url} target="_blank" rel="noreferrer">打开</a>
                            {r.content_type === 'application/json' && <Button size="small" type="link" onClick={() => openJson(r)}>预览</Button>}
                          </Space>
                        ),
                      },
                    ]}
                  />
                  {(data.artifacts || []).filter((a: any) => a.kind === 'screenshot').map((a: any) => (
                    <div key={a.id} style={{ marginTop: 14 }}>
                      <div style={{ fontWeight: 600, marginBottom: 6 }}>{a.name}</div>
                      <img className="qa-artifact-img" src={a.url} alt={a.name} />
                    </div>
                  ))}
                  {obs && (
                    <div style={{ marginTop: 14 }}>
                      <div style={{ fontWeight: 600, marginBottom: 6 }}>{obs.name}</div>
                      <pre className="qa-pre">{JSON.stringify(obs.json, null, 2)}</pre>
                    </div>
                  )}
                </div>
              ),
            },
            {
              key: 'observability',
              label: `NEXUS 观测链路 (${(data.observability || []).length})`,
              children: (data.observability || []).length === 0 ? <div className="qa-empty">暂无观测链路</div> : (
                data.observability.map((item: any) => (
                  <div key={item.artifact} style={{ marginBottom: 16 }}>
                    <h4>{item.artifact}</h4>
                    <pre className="qa-pre">{JSON.stringify(item.chain, null, 2)}</pre>
                  </div>
                ))
              ),
            },
          ]}
        />
      )}
    </Drawer>
  )
}

export default function RunDetailPage() {
  const { message } = App.useApp()
  const { runId } = useParams()
  const navigate = useNavigate()
  const [run, setRun] = useState<TestRun | null>(null)
  const [caseId, setCaseId] = useState<string | null>(null)
  const load = async () => {
    if (!runId) return
    try {
      setRun(await api<TestRun>(`/runs/${runId}`))
    } catch (err: any) {
      message.error(err.message)
    }
  }
  useEffect(() => {
    load()
    const timer = setInterval(() => {
      if (runId) api<TestRun>(`/runs/${runId}`).then(setRun).catch(() => {})
    }, 3000)
    return () => clearInterval(timer)
  }, [runId])
  if (!run) return <div className="qa-empty">加载中…</div>
  const running = ['pending', 'running'].includes(run.status)
  const rerunFailed = async () => {
    try {
      const created = await api<TestRun>(`/runs/${run.id}/rerun`, { method: 'POST', json: {} })
      message.success('已创建失败场景回归批次')
      navigate(`/runs/${created.id}`)
    } catch (err: any) {
      message.error(err.message)
    }
  }
  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">{run.name}</h1>
          <div className="qa-page-sub">
            Run ID <span className="qa-mono">{run.id}</span> · 目标 {run.target_base_url || '—'} · commit {run.target_sha || '—'}
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
          {running && <Button danger icon={<StopOutlined />} onClick={async () => { await api(`/runs/${run.id}/cancel`, { method: 'POST' }); message.success('已请求终止'); load() }}>终止</Button>}
          {!running && (run.failed_cases + run.blocked_cases + run.error_cases) > 0 && (
            <Button icon={<RedoOutlined />} onClick={rerunFailed}>重跑失败场景</Button>
          )}
          <Link to="/execution"><Button type="primary">返回执行中心</Button></Link>
        </Space>
      </div>
      <div className="qa-card" style={{ marginBottom: 16 }}>
        <Descriptions size="small" column={4}>
          <Descriptions.Item label="状态"><Tag color={RUN_STATUS_COLOR[run.status]}>{run.status}</Tag></Descriptions.Item>
          <Descriptions.Item label="总数 / 通过 / 失败 / 阻塞 / 错误">{run.total_cases} / {run.passed_cases} / {run.failed_cases} / {run.blocked_cases} / {run.error_cases}</Descriptions.Item>
          <Descriptions.Item label="耗时">{formatMs(run.total_duration_ms)}</Descriptions.Item>
          <Descriptions.Item label="Token">{run.total_tokens}</Descriptions.Item>
          <Descriptions.Item label="开始时间">{formatDateTime(run.started_at)}</Descriptions.Item>
          <Descriptions.Item label="结束时间">{formatDateTime(run.finished_at)}</Descriptions.Item>
          <Descriptions.Item label="模式">{run.mode} / {run.execution_mode}</Descriptions.Item>
          <Descriptions.Item label="取消请求">{run.cancel_requested ? '是' : '否'}</Descriptions.Item>
        </Descriptions>
      </div>
      {run.defects && run.defects.length > 0 && (
        <div className="qa-card" style={{ marginBottom: 16 }}>
          <h3 className="qa-section-title">本批次自动创建/关联的缺陷</h3>
          {run.defects.map((d: Defect) => (
            <div key={d.id} style={{ padding: '8px 0', borderBottom: '1px solid #f1f5f9' }}>
              <Link to={`/defects/${d.id}`}><b>{d.bug_code}</b> · {d.title}</Link>{' '}
              <Tag color={d.severity === 'P0' ? 'red' : d.severity === 'P1' ? 'orange' : 'default'}>{d.severity}</Tag>
              <Tag color={DEFECT_STATUS_COLOR[d.status]}>{DEFECT_STATUS_LABEL[d.status] || d.status}</Tag>
            </div>
          ))}
        </div>
      )}
      <div className="qa-card">
        <h3 className="qa-section-title">场景结果</h3>
        <Table
          rowKey="id"
          size="small"
          dataSource={run.cases || []}
          pagination={{ pageSize: 20 }}
          columns={[
            { title: '场景 ID', dataIndex: 'scenario_code', width: 160, render: (v: string) => <span className="qa-mono">{v}</span> },
            { title: '名称', dataIndex: 'scenario_title' },
            { title: '分类', dataIndex: 'category', width: 130 },
            { title: '方式', dataIndex: 'execution_mode', width: 80 },
            { title: '状态', dataIndex: 'status', width: 100, render: (v: string, r: TestCaseRun) => <Tag color={CASE_STATUS_COLOR[v]}>{v}</Tag> },
            { title: '失败分类', dataIndex: 'failure_category', width: 150 },
            { title: '失败原因', dataIndex: 'failure_message', ellipsis: true },
            { title: '耗时', dataIndex: 'duration_ms', width: 85, render: (v: number) => formatMs(v) },
            {
              title: '操作',
              width: 90,
              render: (_: any, r: TestCaseRun) => <Button size="small" type="link" onClick={() => setCaseId(r.id)}>查看证据</Button>,
            },
          ]}
        />
      </div>
      <CaseDrawer caseId={caseId} onClose={() => setCaseId(null)} />
    </div>
  )
}
