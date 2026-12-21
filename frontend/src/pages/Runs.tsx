import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { App, Button, Space, Table, Tag } from 'antd'
import { ReloadOutlined } from '@ant-design/icons'
import { api, formatDateTime, formatMs, RUN_STATUS_COLOR } from '../api'
import type { TestRun } from '../types'

export default function RunsPage() {
  const { message } = App.useApp()
  const [rows, setRows] = useState<TestRun[]>([])
  const [loading, setLoading] = useState(false)
  const load = async () => {
    setLoading(true)
    try {
      setRows(await api<TestRun[]>('/runs?limit=100'))
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])
  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">运行历史</h1>
          <div className="qa-page-sub">每一次测试执行的 Run ID、目标版本、结果汇总、耗时与 Token 消耗</div>
        </div>
        <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
      </div>
      <div className="qa-card">
        <Table
          rowKey="id"
          size="small"
          loading={loading}
          dataSource={rows}
          pagination={{ pageSize: 20 }}
          columns={[
            {
              title: '批次',
              dataIndex: 'name',
              render: (value: string, record) => <Link to={`/runs/${record.id}`}>{value}</Link>,
            },
            { title: '模式', dataIndex: 'mode', width: 95 },
            { title: '状态', dataIndex: 'status', width: 100, render: (v: string) => <Tag color={RUN_STATUS_COLOR[v]}>{v}</Tag> },
            { title: '总数', dataIndex: 'total_cases', width: 60 },
            { title: '通过', dataIndex: 'passed_cases', width: 60 },
            { title: '失败', dataIndex: 'failed_cases', width: 60, render: (v: number) => v ? <span style={{ color: '#dc2626', fontWeight: 600 }}>{v}</span> : v },
            { title: '阻塞', dataIndex: 'blocked_cases', width: 60 },
            { title: '错误', dataIndex: 'error_cases', width: 60 },
            { title: '耗时', dataIndex: 'total_duration_ms', width: 90, render: (v: number) => formatMs(v) },
            { title: 'Token', dataIndex: 'total_tokens', width: 90 },
            { title: '目标版本', dataIndex: 'target_sha', width: 110, render: (v: string) => v ? <span className="qa-mono">{v.slice(0, 10)}</span> : '—' },
            { title: '创建时间', dataIndex: 'created_at', width: 170, render: (v: string) => formatDateTime(v) },
            {
              title: '操作',
              width: 90,
              render: (_: any, r) => <Link to={`/runs/${r.id}`}><Button size="small" type="link">详情</Button></Link>,
            },
          ]}
        />
      </div>
    </div>
  )
}
