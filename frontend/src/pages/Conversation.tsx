import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Alert, Progress, Select, Space, Table, Tag } from 'antd'
import { api, CASE_STATUS_COLOR, formatDateTime, formatMs } from '../api'

interface ConversationMetric {
  key: string
  name: string
  direction: string
  rule: string
  evidence_source: string
  numerator: number
  denominator: number
  rate: number | null
  status_counts: Record<string, number>
  excluded_status_counts?: Record<string, number>
  scope_total: number
  evaluated_total: number
  not_evaluated_total: number
  detail?: string
}

interface ConversationReport {
  suite: {
    name: string
    description: string
    scenario_count: number
    expected_count: number
    category_counts: Record<string, number>
    expected_category_counts: Record<string, number>
    evidence_requirements: Record<string, any>
  }
  report: {
    generated_at: string
    evaluator_version: string
    run: any
    coverage: {
      conversation_cases: number
      status_counts: Record<string, number>
      pass_rate: number | null
      policy: string
    }
    metrics: ConversationMetric[]
    recovery?: {
      policy: string
      metrics: ConversationMetric[]
    }
    cases?: Array<any>
  }
  recent_runs: Array<any>
  open_defects: Array<any>
}

export default function ConversationPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [data, setData] = useState<ConversationReport | null>(null)
  const [error, setError] = useState<string | null>(null)
  const runId = searchParams.get('run') || ''

  const load = () => {
    const qs = runId ? `?run_id=${encodeURIComponent(runId)}` : ''
    api<ConversationReport>(`/conversation/metrics${qs}`)
      .then((res) => {
        setData(res)
        setError(null)
      })
      .catch((err) => setError(err.message))
  }
  useEffect(() => {
    load()
  }, [runId])

  if (error) return <Alert type="error" message={error} showIcon />
  if (!data) return <div className="qa-empty">加载中…</div>
  const report = data.report
  const run = report.run
  const coverage = report.coverage
  const categoryEntries = Object.entries(data.suite.category_counts || {})

  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">Conversation 专项指标</h1>
          <div className="qa-page-sub">
            {data.suite.name} · 场景 {data.suite.scenario_count}/{data.suite.expected_count} · 评估器 {report.evaluator_version}
          </div>
        </div>
        <Space>
          <Select
            allowClear
            placeholder="选择专项运行批次"
            style={{ width: 340 }}
            value={run?.id || undefined}
            onChange={(value) => {
              if (value) setSearchParams({ run: value })
              else setSearchParams({})
            }}
            options={data.recent_runs.map((item) => ({
              label: `${item.name} · ${item.status} · ${formatDateTime(item.created_at)}`,
              value: item.id,
            }))}
          />
        </Space>
      </div>

      <Alert
        style={{ marginBottom: 16 }}
        type="info"
        showIcon
        message="指标口径：BLOCKED / ERROR / SKIPPED 永不计入通过；每个指标均声明分母、计算规则与证据来源，原始证据与评估器版本可追溯并支持离线重算。"
      />

      <div className="qa-metric-grid" style={{ marginBottom: 16 }}>
        <div className="qa-card">
          <div className="qa-metric-label">专项用例数</div>
          <div className="qa-metric-value">{coverage.conversation_cases}</div>
          <div className="qa-metric-sub">黄金场景库共 {data.suite.scenario_count} 项 · 8 个分类</div>
        </div>
        <div className="qa-card">
          <div className="qa-metric-label">本轮通过率</div>
          <div className="qa-metric-value">{coverage.pass_rate === null ? '—' : `${coverage.pass_rate}%`}</div>
          <div className="qa-metric-sub">
            PASS {coverage.status_counts.PASS || 0} / FAIL {coverage.status_counts.FAIL || 0} / BLOCKED {coverage.status_counts.BLOCKED || 0} / ERROR {coverage.status_counts.ERROR || 0} / SKIPPED {coverage.status_counts.SKIPPED || 0}
          </div>
        </div>
        <div className="qa-card">
          <div className="qa-metric-label">当前运行批次</div>
          <div className="qa-metric-value" style={{ fontSize: 16, paddingTop: 6 }}>
            {run ? <Link to={`/runs/${run.id}`}>{run.name}</Link> : '尚未执行专项'}
          </div>
          <div className="qa-metric-sub">
            {run ? `${run.status} · ${run.target_base_url || '—'} · ${run.target_sha ? run.target_sha.slice(0, 12) : 'SHA 未记录'}` : '等待创建 Conversation 专项运行'}
          </div>
        </div>
        <div className="qa-card">
          <div className="qa-metric-label">本轮耗时 / Token</div>
          <div className="qa-metric-value" style={{ fontSize: 20, paddingTop: 5 }}>
            {run ? formatMs(run.total_duration_ms) : '—'}
          </div>
          <div className="qa-metric-sub">{run ? `${run.total_tokens || 0} tokens` : '—'}</div>
        </div>
        <div className="qa-card">
          <div className="qa-metric-label">未关闭缺陷</div>
          <div className="qa-metric-value" style={{ color: data.open_defects.length ? '#dc2626' : '#16a34a' }}>
            {data.open_defects.length}
          </div>
          <div className="qa-metric-sub">当前专项运行关联缺陷</div>
        </div>
      </div>

      <div className="qa-grid-2" style={{ marginBottom: 16 }}>
        <div className="qa-card">
          <h3 className="qa-section-title">专项场景分布</h3>
          <Table
            rowKey="category"
            size="small"
            pagination={false}
            dataSource={categoryEntries.map(([category, count]) => ({ category, count }))}
            columns={[
              { title: '分类', dataIndex: 'category' },
              { title: '场景数', dataIndex: 'count', width: 90 },
              {
                title: '目标', dataIndex: 'category', width: 90,
                render: (value: string) => data.suite.expected_category_counts[value] ?? '—',
              },
            ]}
          />
        </div>
        <div className="qa-card">
          <h3 className="qa-section-title">证据与覆盖规则</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 13 }}>
            <div><b>执行方式：</b>{data.suite.evidence_requirements.execution}</div>
            <div><b>观测链路：</b>{data.suite.evidence_requirements.observability}</div>
            <div><b>证据保留：</b>{data.suite.evidence_requirements.retention}</div>
            <div><b>覆盖说明：</b>{coverage.policy}</div>
            <div>
              <b>本轮覆盖：</b>可判定 {run ? (coverage.status_counts.PASS || 0) + (coverage.status_counts.FAIL || 0) : 0} · 未判定 {(coverage.status_counts.BLOCKED || 0) + (coverage.status_counts.ERROR || 0) + (coverage.status_counts.SKIPPED || 0)}
              {run && <Progress style={{ marginTop: 8 }} percent={coverage.pass_rate || 0} status={coverage.pass_rate === 100 ? 'success' : 'normal'} />}
            </div>
          </div>
        </div>
      </div>

      {report.recovery && (
        <>
          <Alert
            style={{ marginBottom: 16 }}
            type="warning"
            showIcon
            message="重点指标：Conversation 恢复成功率（页面刷新恢复与 SSE 断线游标续接分别计算，互不替代；BLOCKED / ERROR / SKIPPED 排除出分母并单独列出）"
            description={report.recovery.policy}
          />
          <div className="qa-card" style={{ marginBottom: 16 }}>
            <h3 className="qa-section-title">恢复成功率分项与统一口径</h3>
            <Table
              rowKey="key"
              size="small"
              pagination={false}
              dataSource={report.recovery.metrics}
              expandable={{
                expandedRowRender: (record) => (
                  <div style={{ fontSize: 12, lineHeight: 1.8 }}>
                    <div><b>计算规则：</b>{record.rule}</div>
                    <div><b>证据来源：</b>{record.evidence_source}</div>
                    {record.excluded_status_counts && (
                      <div><b>排除状态：</b>{Object.entries(record.excluded_status_counts).map(([k, v]) => `${k} ${v}`).join(' · ')}</div>
                    )}
                    {record.detail && <div><b>说明：</b>{record.detail}</div>}
                  </div>
                ),
              }}
              columns={[
                { title: '恢复指标', dataIndex: 'name', width: 260 },
                {
                  title: '当前值', dataIndex: 'rate', width: 110,
                  render: (value: number | null) => (
                    <span style={{ fontWeight: 700, color: value === null ? '#9ca3af' : value >= 90 ? '#16a34a' : value >= 60 ? '#d97706' : '#dc2626' }}>
                      {value === null ? 'N/A' : `${value}%`}
                    </span>
                  ),
                },
                { title: '分子 / 分母', width: 120, render: (_: any, record: ConversationMetric) => `${record.numerator} / ${record.denominator}` },
                {
                  title: '排除状态', width: 220,
                  render: (_: any, record: ConversationMetric) => (
                    record.excluded_status_counts ? (
                      <Space size={4} wrap>
                        {Object.entries(record.excluded_status_counts).filter(([, count]) => count > 0).map(([status, count]) => (
                          <Tag key={status} color={CASE_STATUS_COLOR[status] || 'default'}>{status} {count}</Tag>
                        ))}
                      </Space>
                    ) : '—'
                  ),
                },
                {
                  title: '状态分布',
                  render: (_: any, record: ConversationMetric) => (
                    <Space size={4} wrap>
                      {Object.entries(record.status_counts).filter(([, count]) => count > 0).map(([status, count]) => (
                        <Tag key={status} color={CASE_STATUS_COLOR[status] || 'default'}>{status} {count}</Tag>
                      ))}
                    </Space>
                  ),
                },
              ]}
            />
          </div>
        </>
      )}

      <div className="qa-card" style={{ marginBottom: 16 }}>
        <h3 className="qa-section-title">Conversation 专项 12 项质量指标</h3>
        <Table
          rowKey="key"
          size="small"
          pagination={false}
          dataSource={report.metrics}
          expandable={{
            expandedRowRender: (record) => (
              <div style={{ fontSize: 12, lineHeight: 1.8 }}>
                <div><b>计算规则：</b>{record.rule}</div>
                <div><b>证据来源：</b>{record.evidence_source}</div>
                {record.detail && <div><b>说明：</b>{record.detail}</div>}
              </div>
            ),
          }}
          columns={[
            {
              title: '指标',
              dataIndex: 'name',
              width: 210,
              render: (value: string, record: ConversationMetric) => (
                <div>
                  <div style={{ fontWeight: 600 }}>{value}</div>
                  <div style={{ color: '#6b7280', fontSize: 12 }}>
                    {record.direction === 'lower' ? '越低越好' : '越高越好'}
                  </div>
                </div>
              ),
            },
            {
              title: '当前值',
              dataIndex: 'rate',
              width: 100,
              render: (value: number | null, record: ConversationMetric) => (
                <span style={{ fontWeight: 700, color: value === null ? '#9ca3af' : record.direction === 'lower' ? (value > 0 ? '#dc2626' : '#16a34a') : value >= 90 ? '#16a34a' : value >= 60 ? '#d97706' : '#dc2626' }}>
                  {value === null ? 'N/A' : `${value}%`}
                </span>
              ),
            },
            {
              title: '分子 / 分母',
              width: 110,
              render: (_: any, record: ConversationMetric) => `${record.numerator} / ${record.denominator}`,
            },
            {
              title: '范围',
              width: 130,
              render: (_: any, record: ConversationMetric) => (
                <span style={{ fontSize: 12 }}>
                  共 {record.scope_total} 例 · 可判定 {record.evaluated_total}
                </span>
              ),
            },
            {
              title: '状态分布',
              render: (_: any, record: ConversationMetric) => (
                <Space size={4} wrap>
                  {Object.entries(record.status_counts)
                    .filter(([, count]) => count > 0)
                    .map(([status, count]) => (
                      <Tag key={status} color={CASE_STATUS_COLOR[status] || 'default'}>
                        {status} {count}
                      </Tag>
                    ))}
                </Space>
              ),
            },
          ]}
        />
      </div>

      {run && (report.cases || []).length > 0 && (
        <div className="qa-card">
          <h3 className="qa-section-title">本轮 Conversation 用例结果</h3>
          <Table
            rowKey="id"
            size="small"
            dataSource={report.cases}
            pagination={{ pageSize: 20 }}
            columns={[
              { title: '场景 ID', dataIndex: 'scenario_code', width: 170 },
              { title: '名称', dataIndex: 'scenario_title' },
              { title: '分类', dataIndex: 'category', width: 130 },
              { title: '结果', dataIndex: 'status', width: 90, render: (v: string) => <Tag color={CASE_STATUS_COLOR[v]}>{v}</Tag> },
              { title: '失败信息', dataIndex: 'failure_message', ellipsis: true },
              { title: '耗时', dataIndex: 'duration_ms', width: 90, render: (v: number) => formatMs(v) },
            ]}
          />
        </div>
      )}
    </div>
  )
}
