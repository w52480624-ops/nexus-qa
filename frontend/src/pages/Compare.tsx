import { useEffect, useState } from 'react'
import { App, Button, Descriptions, Select, Table, Tag } from 'antd'
import { api, formatDateTime } from '../api'
import type { TestRun } from '../types'

export default function ComparePage() {
  const { message } = App.useApp()
  const [runs, setRuns] = useState<TestRun[]>([])
  const [runA, setRunA] = useState<string | undefined>()
  const [runB, setRunB] = useState<string | undefined>()
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  useEffect(() => {
    api<TestRun[]>('/runs?limit=100').then((rows) => {
      setRuns(rows)
      if (rows.length >= 2) {
        setRunA(rows[1].id)
        setRunB(rows[0].id)
      }
    }).catch((e) => message.error(e.message))
  }, [])
  const compare = async () => {
    if (!runA || !runB) {
      message.warning('请选择两个测试运行')
      return
    }
    setLoading(true)
    try {
      setResult(await api(`/quality/compare?run_a=${runA}&run_b=${runB}`))
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setLoading(false)
    }
  }
  const options = runs.map((r) => ({ label: `${r.name} · ${formatDateTime(r.created_at)} · 通过 ${r.passed_cases}/${r.total_cases}`, value: r.id }))
  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">版本质量对比</h1>
          <div className="qa-page-sub">对比两次测试运行，识别新增失败（回归）、已修复问题与场景状态差异</div>
        </div>
      </div>
      <div className="qa-card" style={{ marginBottom: 16 }}>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
          <div>基线版本：</div>
          <Select style={{ width: 420 }} value={runA} onChange={setRunA} options={options} placeholder="选择基线 Run" />
          <div>目标版本：</div>
          <Select style={{ width: 420 }} value={runB} onChange={setRunB} options={options} placeholder="选择目标 Run" />
          <Button type="primary" loading={loading} onClick={compare}>开始对比</Button>
        </div>
      </div>
      {result && (
        <>
          <div className="qa-card" style={{ marginBottom: 16 }}>
            <Descriptions size="small" column={2}>
              <Descriptions.Item label="基线">{result.run_a.name} · 通过 {result.run_a.passed_cases}/{result.run_a.total_cases}</Descriptions.Item>
              <Descriptions.Item label="目标">{result.run_b.name} · 通过 {result.run_b.passed_cases}/{result.run_b.total_cases}</Descriptions.Item>
              <Descriptions.Item label="新增失败 / 回归">{result.regressions.length}</Descriptions.Item>
              <Descriptions.Item label="已修复">{result.fixed.length}</Descriptions.Item>
            </Descriptions>
          </div>
          {result.regressions.length > 0 && (
            <div className="qa-card" style={{ marginBottom: 16 }}>
              <h3 className="qa-section-title">新增失败（回归）</h3>
              <Table rowKey="scenario_code" size="small" pagination={false} dataSource={result.regressions}
                columns={[
                  { title: '场景 ID', dataIndex: 'scenario_code', render: (v: string) => <span className="qa-mono">{v}</span> },
                  { title: '基线结果', dataIndex: 'before', render: (v: string) => <Tag color="success">{v}</Tag> },
                  { title: '目标结果', dataIndex: 'after', render: (v: string) => <Tag color="error">{v}</Tag> },
                ]} />
            </div>
          )}
          {result.fixed.length > 0 && (
            <div className="qa-card" style={{ marginBottom: 16 }}>
              <h3 className="qa-section-title">已修复 / 改善</h3>
              <Table rowKey="scenario_code" size="small" pagination={false} dataSource={result.fixed}
                columns={[
                  { title: '场景 ID', dataIndex: 'scenario_code', render: (v: string) => <span className="qa-mono">{v}</span> },
                  { title: '基线结果', dataIndex: 'before', render: (v: string) => <Tag>{v}</Tag> },
                  { title: '目标结果', dataIndex: 'after', render: (v: string) => <Tag color="success">{v}</Tag> },
                ]} />
            </div>
          )}
          <div className="qa-card">
            <h3 className="qa-section-title">全部场景差异</h3>
            <Table rowKey="scenario_code" size="small" dataSource={result.scenario_diffs} pagination={{ pageSize: 20 }}
              columns={[
                { title: '场景 ID', dataIndex: 'scenario_code', render: (v: string) => <span className="qa-mono">{v}</span> },
                { title: '基线结果', dataIndex: 'before', render: (v: string) => v ? <Tag>{v}</Tag> : '—' },
                { title: '目标结果', dataIndex: 'after', render: (v: string) => v ? <Tag>{v}</Tag> : '—' },
                { title: '变化', render: (_: any, r: any) => r.before === r.after ? <span style={{ color: '#9ca3af' }}>无变化</span> : r.after === 'PASS' ? <Tag color="green">改善</Tag> : r.before === 'PASS' ? <Tag color="red">回归</Tag> : <Tag color="orange">变化</Tag> },
              ]} />
          </div>
        </>
      )}
    </div>
  )
}
