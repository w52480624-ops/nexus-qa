import { useEffect, useState } from 'react'
import { App, Button, Form, Input, Modal, Space, Table, Tag } from 'antd'
import { EditOutlined, PlusOutlined } from '@ant-design/icons'
import { api } from '../api'
import type { SimulatedUser } from '../types'

export default function SimulatedUsersPage() {
  const { message } = App.useApp()
  const [rows, setRows] = useState<SimulatedUser[]>([])
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<SimulatedUser | null>(null)
  const [saving, setSaving] = useState(false)
  const [form] = Form.useForm()
  const load = () => api<SimulatedUser[]>('/simulated-users').then(setRows).catch((e) => message.error(e.message))
  useEffect(() => { load() }, [])

  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    form.setFieldsValue({ user_type: 'normal', role: '普通用户', permissions: '{}', behavior_policy: '{"mode":"scripted","max_turns":4}' })
    setOpen(true)
  }
  const openEdit = (row: SimulatedUser) => {
    setEditing(row)
    form.setFieldsValue({
      ...row,
      nexus_password: '',
      permissions: JSON.stringify(row.permissions || {}, null, 2),
      behavior_policy: JSON.stringify(row.behavior_policy || {}, null, 2),
    })
    setOpen(true)
  }
  const submit = async () => {
    const values = await form.validateFields()
    let permissions: any
    let behavior_policy: any
    try {
      permissions = JSON.parse(values.permissions || '{}')
      behavior_policy = JSON.parse(values.behavior_policy || '{}')
    } catch (err: any) {
      message.error(`JSON 格式错误：${err.message}`)
      return
    }
    const payload: Record<string, any> = {
      name: values.name,
      user_type: values.user_type,
      role: values.role,
      description: values.description,
      nexus_email: values.nexus_email,
      permissions,
      behavior_policy,
    }
    if (values.nexus_password) payload.nexus_password = values.nexus_password
    setSaving(true)
    try {
      if (editing) await api(`/simulated-users/${editing.id}`, { method: 'PATCH', json: payload })
      else await api('/simulated-users', { method: 'POST', json: payload })
      message.success('保存成功')
      setOpen(false)
      load()
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setSaving(false)
    }
  }
  return (
    <div>
      <div className="qa-page-head">
        <div>
          <h1 className="qa-page-title">模拟用户管理</h1>
          <div className="qa-page-sub">模拟普通、连续对话、业务、受限、异常与管理测试用户；凭据加密保存，不返回明文</div>
        </div>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建模拟用户</Button>
      </div>
      <div className="qa-card">
        <Table
          rowKey="id"
          size="small"
          dataSource={rows}
          pagination={false}
          columns={[
            { title: '名称', dataIndex: 'name', width: 150 },
            { title: '类型', dataIndex: 'user_type', width: 110, render: (v: string) => <Tag color="blue">{v}</Tag> },
            { title: '角色', dataIndex: 'role', width: 140 },
            { title: '说明', dataIndex: 'description', ellipsis: true },
            { title: 'NEXUS 测试账号', dataIndex: 'nexus_email', width: 220, render: (v: string, r) => v ? <span>{v} {r.has_nexus_password && <Tag color="green">有密码</Tag>}</span> : <span style={{ color: '#9ca3af' }}>使用环境账号</span> },
            { title: '内置', dataIndex: 'is_builtin', width: 70, render: (v: boolean) => (v ? <Tag>内置</Tag> : '—') },
            { title: '操作', width: 90, render: (_: any, r) => <Button size="small" type="link" icon={<EditOutlined />} onClick={() => openEdit(r)}>编辑</Button> },
          ]}
        />
      </div>
      <Modal title={editing ? '编辑模拟用户' : '新建模拟用户'} open={open} onCancel={() => setOpen(false)} onOk={submit} confirmLoading={saving} width={720} okText="保存">
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <Form.Item label="名称" name="name" rules={[{ required: true, message: '请输入名称' }]}><Input /></Form.Item>
            <Form.Item label="类型" name="user_type" rules={[{ required: true }]}>
              <Input placeholder="normal / continuous / business / restricted / abnormal / admin" />
            </Form.Item>
            <Form.Item label="角色" name="role"><Input /></Form.Item>
            <Form.Item label="NEXUS 测试账号邮箱" name="nexus_email"><Input placeholder="留空则使用环境登录账号" /></Form.Item>
            <Form.Item label="NEXUS 测试账号密码" name="nexus_password"><Input.Password placeholder={editing?.has_nexus_password ? '已配置，留空不修改' : '加密保存'} /></Form.Item>
          </div>
          <Form.Item label="说明" name="description"><Input.TextArea rows={2} /></Form.Item>
          <Form.Item label="权限配置 JSON" name="permissions"><Input.TextArea rows={3} className="qa-mono" /></Form.Item>
          <Form.Item label="行为策略 JSON" name="behavior_policy"><Input.TextArea rows={3} className="qa-mono" /></Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
