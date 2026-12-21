export class ApiError extends Error {
  status: number
  detail: string
  constructor(status: number, detail: string) {
    super(detail)
    this.status = status
    this.detail = detail
  }
}

export async function api<T = any>(
  path: string,
  options: RequestInit & { json?: any } = {},
): Promise<T> {
  const { json, ...rest } = options
  const init: RequestInit = {
    credentials: 'include',
    ...rest,
    headers: {
      ...(rest.headers ?? {}),
      ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}),
    },
  }
  if (json !== undefined) init.body = JSON.stringify(json)
  const response = await fetch(`/api/v1${path}`, init)
  if (response.status === 204) return undefined as T
  const text = await response.text()
  let data: any = null
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = text
    }
  }
  if (!response.ok) {
    let detail = typeof data === 'string' ? data : data?.detail || response.statusText
    if (Array.isArray(detail)) detail = detail.map((x: any) => x.msg ?? JSON.stringify(x)).join('; ')
    throw new ApiError(response.status, String(detail))
  }
  return data as T
}

export function formatDateTime(value?: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

export function formatMs(value?: number | null): string {
  if (value === null || value === undefined) return '—'
  if (value < 1000) return `${value} ms`
  return `${(value / 1000).toFixed(1)} s`
}

export function formatBytes(value?: number | null): string {
  if (!value) return '0 B'
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / 1024 / 1024).toFixed(2)} MB`
}

export const CASE_STATUS_COLOR: Record<string, string> = {
  PASS: 'success',
  FAIL: 'error',
  BLOCKED: 'warning',
  SKIPPED: 'default',
  ERROR: 'magenta',
  pending: 'default',
  running: 'processing',
}

export const RUN_STATUS_COLOR: Record<string, string> = {
  pending: 'default',
  running: 'processing',
  completed: 'success',
  cancelled: 'warning',
  failed: 'error',
  blocked: 'warning',
}

export const DEFECT_STATUS_LABEL: Record<string, string> = {
  new: '新发现',
  analyzing: '待分析',
  needs_fix: '待修复',
  fixing: '修复中',
  needs_regression: '待回归',
  regression_failed: '回归失败',
  needs_close: '待确认关闭',
  closed: '已关闭',
  fixing_in_progress: '修复中',
}

export const DEFECT_STATUS_COLOR: Record<string, string> = {
  new: 'red',
  analyzing: 'orange',
  needs_fix: 'gold',
  fixing: 'gold',
  fixing_in_progress: 'gold',
  needs_regression: 'blue',
  regression_failed: 'volcano',
  needs_close: 'cyan',
  closed: 'green',
}
