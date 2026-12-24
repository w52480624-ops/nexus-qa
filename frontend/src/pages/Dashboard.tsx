import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Alert, Button, Space, Table, Tag } from 'antd'
import { PlusOutlined, PlayCircleOutlined } from '@ant-design/icons'
import { api, DEFECT_STATUS_COLOR, DEFECT_STATUS_LABEL, formatDateTime, formatMs, RUN_STATUS_COLOR } from '../api'
import type { Defect, TestRun } from '../types'

interface DashboardData {
  latest_run: TestRun | null
  latest_metrics: any
  scenario_count: number
  golden_count: number
  category_count?: number
  defect_count: number
  open_defect_count: number
  p0_open: number
  p1_open: number
  recent_defects: Defect[]
  recent_runs: TestRun[]
  trends: Array<{ run_id: string; date: string; passed: number; failed: number; blocked: number; error: number; pass_rate: number; tokens: number }>
  environments: Array<{ id: string; name: string; base_url: string; target_nexus_sha?: string }>
}

export default function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const navigate = useNavigate()
  const load = () => {
    api<DashboardData>('/dashboard')
      .then((res) => {
        setData(res)
        setError(null)
      })
      .catch((err) => setError(err.message))
  }
  useEffect(() => {
    load()
    const timer = setInterval(load, 10000)
    return () => clearInterval(timer)
  }, [])
  if (error) return <Alert type="error" message={error} showIcon />
  if (!data) return <div className="qa-empty">加载中…</div>
  const metrics = data.latest_metrics
  const env = data.environments?.[0]
  const maxRate = 100
  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">质量总览</h1>
          <div className="qa-page-sub">
            当前被测版本：{env?.name || '未配置环境'} · {env?.base_url || '—'}
            {env?.target_nexus_sha ? ` · commit ${env.target_nexus_sha.slice(0, 12)}` : ''}
          </div>
        </div>
        <Space>
          <Button icon={<PlusOutlined />} onClick={() => navigate('/scenarios')}>新建场景</Button>
          <Button type="primary" icon={<PlayCircleOutlined />} onClick={() => navigate('/execution')}>
            执行测试
          </Button>
        </Space>
      </div>
      <div className="qa-metric-grid" style={{ marginBottom: 16 }}>
        <div className="qa-card">
          <div className="qa-metric-label">最近一次测试通过率</div>
          <div className="qa-metric-value">{metrics ? `${metrics.pass_rate}%` : '—'}</div>
          <div className="qa-metric-sub">
            {metrics ? `${metrics.passed_cases}/${metrics.total_cases} 通过` : '尚未执行测试'}
          </div>
        </div>
        <div className="qa-card">
          <div className="qa-metric-label">最近测试状态</div>
          <div className="qa-metric-value" style={{ fontSize: 20, paddingTop: 5 }}>
            {metrics ? <Tag color={RUN_STATUS_COLOR[metrics.status]}>{metrics.status}</Tag> : '—'}
          </div>
          <div className="qa-metric-sub">{metrics ? formatDateTime(metrics.finished_at) : '暂无记录'}</div>
        </div>
        <div className="qa-card">
          <div className="qa-metric-label">测试场景 / 黄金场景</div>
          <div className="qa-metric-value">{data.scenario_count} <span style={{ fontSize: 14, color: '#6b7280', fontWeight: 400 }}>/ {data.golden_count}</span></div>
          <div className="qa-metric-sub">{data.category_count ?? 8} 个分类 · 当前 {data.golden_count} 个黄金场景</div>
        </div>
        <div className="qa-card">
          <div className="qa-metric-label">未关闭缺陷</div>
          <div className="qa-metric-value" style={{ color: data.open_defect_count ? '#dc2626' : '#16a34a' }}>
            {data.open_defect_count}
          </div>
          <div className="qa-metric-sub">P0 {data.p0_open} · P1 {data.p1_open} · 累计 {data.defect_count}</div>
        </div>
        <div className="qa-card">
          <div className="qa-metric-label">最近测试耗时 / 预算</div>
          <div className="qa-metric-value" style={{ fontSize: 20, paddingTop: 5 }}>
            {metrics ? formatMs(metrics.duration_ms) : '—'}
          </div>
          <div className="qa-metric-sub">{metrics ? `${metrics.total_tokens} tokens` : '—'}</div>
        </div>
      </div>
      <div className="qa-grid-2" style={{ marginBottom: 16 }}>
        <div className="qa-card">
          <h3 className="qa-section-title">最近 30 天通过率趋势</h3>
          {data.trends.length === 0 ? (
            <div className="qa-empty">暂无历史运行数据</div>
          ) : (
            <div className="qa-trend">
              {data.trends.slice(-18).map((item) => (
                <div className="qa-trend-bar-wrap" key={item.run_id} title={`通过率 ${item.pass_rate}%`}>
                  <div
                    className="qa-trend-bar"
                    style={{
                      height: `${Math.max(2, (item.pass_rate / maxRate) * 118)}px`,
                      background: item.pass_rate === 100 ? '#16a34a' : item.failed > 0 ? '#dc2626' : '#2563eb',
                    }}
                  />
                  <div className="qa-trend-label">{new Date(item.date).toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' })}</div>
                </div>
              ))}
            </div>
          )}
        </div>
        <div className="qa-card">
          <h3 className="qa-section-title">重点问题</h3>
          {data.recent_defects.length === 0 ? (
            <div className="qa-empty">当前没有未关闭缺陷</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {data.recent_defects.map((defect) => (
                <Link key={defect.id} to={`/defects/${defect.id}`} style={{ textDecoration: 'none' }}>
                  <div style={{ display: 'flex', gap: 8, alignItems: 'center', justifyContent: 'space-between' }}>
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontWeight: 600, fontSize: 13, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        {defect.title}
                      </div>
                      <div style={{ color: '#6b7280', fontSize: 12, marginTop: 2 }}>
                        {defect.bug_code} · {defect.scenario_code}
                      </div>
                    </div>
                    <Space size={4} style={{ flexShrink: 0 }}>
                      <Tag color={defect.severity === 'P0' ? 'red' : defect.severity === 'P1' ? 'orange' : 'default'}>
                        {defect.severity}
                      </Tag>
                      <Tag color={DEFECT_STATUS_COLOR[defect.status]}>{DEFECT_STATUS_LABEL[defect.status] || defect.status}</Tag>
                    </Space>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
      <div className="qa-card">
        <h3 className="qa-section-title">最近测试运行</h3>
        <Table
          rowKey="id"
          size="small"
          pagination={false}
          dataSource={data.recent_runs}
          onRow={(record) => ({ onClick: () => navigate(`/runs/${record.id}`), className: 'qa-clickable' })}
          columns={[
            { title: '批次', dataIndex: 'name', ellipsis: true },
            {
              title: '状态',
              dataIndex: 'status',
              width: 100,
              render: (value: string) => <Tag color={RUN_STATUS_COLOR[value]}>{value}</Tag>,
            },
            { title: '通过', dataIndex: 'passed_cases', width: 60 },
            { title: '失败', dataIndex: 'failed_cases', width: 60 },
            { title: '阻塞', dataIndex: 'blocked_cases', width: 60 },
            { title: '错误', dataIndex: 'error_cases', width: 60 },
            { title: '创建时间', dataIndex: 'created_at', width: 170, render: (v: string) => formatDateTime(v) },
          ]}
        />
      </div>
    </div>
  )
}
