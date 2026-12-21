import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { App, Button, Descriptions, Form, Input, Select, Space, Tag } from 'antd'
import { api, DEFECT_STATUS_COLOR, DEFECT_STATUS_LABEL, formatDateTime } from '../api'
import type { Defect } from '../types'

export default function DefectDetailPage() {
  const { message } = App.useApp()
  const { defectId } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState<any>(null)
  const [saving, setSaving] = useState(false)
  const [form] = Form.useForm()
  const load = async () => {
    if (!defectId) return
    try {
      const res = await api(`/defects/${defectId}`)
      setData(res)
      form.setFieldsValue({
        status: res.status,
        severity: res.severity,
        owner: res.owner,
        fixed_version: res.fixed_version,
        fixed_commit: res.fixed_commit,
        description: res.description,
        expected_result: res.expected_result,
        actual_result: res.actual_result,
      })
    } catch (err: any) {
      message.error(err.message)
    }
  }
  useEffect(() => { load() }, [defectId])
  const save = async () => {
    const values = await form.validateFields()
    setSaving(true)
    try {
      await api(`/defects/${defectId}`, { method: 'PATCH', json: values })
      message.success('缺陷已更新')
      load()
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setSaving(false)
    }
  }
  if (!data) return <div className="qa-empty">加载中…</div>
  const defect: Defect = data
  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">{defect.bug_code} · {defect.title}</h1>
          <div className="qa-page-sub">
            <Tag color={defect.severity === 'P0' ? 'red' : defect.severity === 'P1' ? 'orange' : 'default'}>{defect.severity}</Tag>
            <Tag color={DEFECT_STATUS_COLOR[defect.status]}>{DEFECT_STATUS_LABEL[defect.status] || defect.status}</Tag>
            <span>发现于 {formatDateTime(defect.first_seen_at)} · 最近出现 {formatDateTime(defect.last_seen_at)}</span>
          </div>
        </div>
        <Space>
          <Button onClick={load}>刷新</Button>
          <Link to="/defects"><Button>返回缺陷列表</Button></Link>
        </Space>
      </div>
      <div className="qa-grid-2">
        <div>
          <div className="qa-card" style={{ marginBottom: 16 }}>
            <h3 className="qa-section-title">缺陷信息</h3>
            <Descriptions size="small" column={2} bordered>
              <Descriptions.Item label="BUG ID"><span className="qa-mono">{defect.bug_code}</span></Descriptions.Item>
              <Descriptions.Item label="类型">{defect.defect_type || '—'}</Descriptions.Item>
              <Descriptions.Item label="发现版本">{defect.found_version || '—'}</Descriptions.Item>
              <Descriptions.Item label="影响模块">{defect.affected_module || '—'}</Descriptions.Item>
              <Descriptions.Item label="关联场景"><span className="qa-mono">{defect.scenario_code || '—'}</span></Descriptions.Item>
              <Descriptions.Item label="关联 Run">{defect.run_id ? <Link to={`/runs/${defect.run_id}`}>{defect.run_id.slice(0, 8)}…</Link> : '—'}</Descriptions.Item>
              <Descriptions.Item label="Trace ID"><span className="qa-mono">{defect.trace_id || '—'}</span></Descriptions.Item>
              <Descriptions.Item label="证据数量">{defect.evidence_refs?.length || 0}</Descriptions.Item>
            </Descriptions>
            <div style={{ marginTop: 14 }}>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>问题描述</div>
              <div style={{ whiteSpace: 'pre-wrap', color: '#374151' }}>{defect.description || '—'}</div>
            </div>
            <div style={{ marginTop: 14 }}>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>证据引用</div>
              {defect.evidence_refs && defect.evidence_refs.length > 0 ? (
                <ul style={{ margin: 0, paddingLeft: 18 }}>{defect.evidence_refs.map((ref, i) => <li key={i}><span className="qa-mono">{JSON.stringify(ref)}</span></li>)}</ul>
              ) : <span style={{ color: '#9ca3af' }}>无</span>}
            </div>
            <div style={{ marginTop: 14 }}>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>回归结果</div>
              <pre className="qa-pre">{JSON.stringify(defect.regression_result || {}, null, 2)}</pre>
            </div>
          </div>
          {data.case_run && (
            <div className="qa-card">
              <h3 className="qa-section-title">关联测试案例</h3>
              <div>场景：{data.case_run.scenario_code} · {data.case_run.scenario_title}</div>
              <div>实际状态：<Tag color={data.case_run.status === 'PASS' ? 'success' : 'error'}>{data.case_run.status}</Tag></div>
              <div style={{ marginTop: 8 }}><Link to={`/runs/${data.case_run.run_id}`}>查看该 Run 完整证据</Link></div>
            </div>
          )}
        </div>
        <div className="qa-card">
          <h3 className="qa-section-title">处理与修复</h3>
          <Form form={form} layout="vertical">
            <Form.Item label="状态" name="status">
              <Select options={Object.entries(DEFECT_STATUS_LABEL).map(([value, label]) => ({ value, label: `${label}（${value}）` }))} />
            </Form.Item>
            <Form.Item label="严重等级" name="severity">
              <Select options={['P0', 'P1', 'P2', 'P3'].map((v) => ({ value: v, label: v }))} />
            </Form.Item>
            <Form.Item label="责任人" name="owner"><Input /></Form.Item>
            <Form.Item label="修复版本" name="fixed_version"><Input placeholder="例如 v1.2.0 或 staging sha" /></Form.Item>
            <Form.Item label="修复提交" name="fixed_commit"><Input placeholder="git commit SHA" /></Form.Item>
            <Form.Item label="预期行为" name="expected_result"><Input.TextArea rows={2} /></Form.Item>
            <Form.Item label="实际行为" name="actual_result"><Input.TextArea rows={3} /></Form.Item>
            <Button type="primary" loading={saving} onClick={save}>保存缺陷</Button>
          </Form>
          <div style={{ marginTop: 16, color: '#6b7280', fontSize: 12, lineHeight: 1.8 }}>
            缺陷关闭必须通过修复后的真实回归：在执行中心 {defect.scenario_code ? `重跑场景 ${defect.scenario_code}` : '重跑失败场景'}，
            通过后回归结果会写回本缺陷并进入「待确认关闭」，人工确认后关闭。
          </div>
        </div>
      </div>
    </div>
  )
}
