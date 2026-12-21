import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { App, Button, Select, Space, Table, Tag } from 'antd'
import { ReloadOutlined } from '@ant-design/icons'
import { api, DEFECT_STATUS_COLOR, DEFECT_STATUS_LABEL, formatDateTime } from '../api'
import type { Defect } from '../types'

export default function DefectsPage() {
  const { message } = App.useApp()
  const [rows, setRows] = useState<Defect[]>([])
  const [status, setStatus] = useState<string | undefined>()
  const [severity, setSeverity] = useState<string | undefined>()
  const [loading, setLoading] = useState(false)
  const load = async () => {
    setLoading(true)
    try {
      const p = new URLSearchParams()
      if (status) p.set('status', status)
      if (severity) p.set('severity', severity)
      setRows(await api<Defect[]>(`/defects?${p.toString()}`))
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [status, severity])
  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">缺陷管理</h1>
          <div className="qa-page-sub">测试失败自动创建/关联缺陷，保留发现版本、Run、Trace、证据、修复版本与回归结果</div>
        </div>
        <Space>
          <Select allowClear placeholder="状态" value={status} onChange={setStatus} style={{ width: 150 }}
            options={Object.entries(DEFECT_STATUS_LABEL).map(([value, label]) => ({ value, label }))} />
          <Select allowClear placeholder="严重等级" value={severity} onChange={setSeverity} style={{ width: 120 }}
            options={['P0', 'P1', 'P2', 'P3'].map((v) => ({ value: v, label: v }))} />
          <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
        </Space>
      </div>
      <div className="qa-card">
        <Table
          rowKey="id"
          size="small"
          loading={loading}
          dataSource={rows}
          pagination={{ pageSize: 20 }}
          columns={[
            { title: 'BUG ID', dataIndex: 'bug_code', width: 175, render: (v: string, r) => <Link to={`/defects/${r.id}`} className="qa-mono">{v}</Link> },
            { title: '标题', dataIndex: 'title', render: (v: string, r) => <Link to={`/defects/${r.id}`}>{v}</Link> },
            { title: '等级', dataIndex: 'severity', width: 70, render: (v: string) => <Tag color={v === 'P0' ? 'red' : v === 'P1' ? 'orange' : 'default'}>{v}</Tag> },
            { title: '状态', dataIndex: 'status', width: 110, render: (v: string) => <Tag color={DEFECT_STATUS_COLOR[v]}>{DEFECT_STATUS_LABEL[v] || v}</Tag> },
            { title: '关联场景', dataIndex: 'scenario_code', width: 160, render: (v: string) => <span className="qa-mono">{v || '—'}</span> },
            { title: '发现版本', dataIndex: 'found_version', width: 110 },
            { title: '责任人', dataIndex: 'owner', width: 100 },
            { title: '修复版本', dataIndex: 'fixed_version', width: 100 },
            { title: '回归', width: 120, render: (_: any, r) => r.regression_result?.passed !== undefined ? <Tag color={r.regression_result.passed ? 'green' : 'red'}>{r.regression_result.passed ? '通过' : '失败'}</Tag> : '—' },
            { title: '更新时间', dataIndex: 'updated_at', width: 170, render: (v: string) => formatDateTime(v) },
          ]}
        />
      </div>
    </div>
  )
}
