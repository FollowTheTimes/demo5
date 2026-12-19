export type Brief = {
  city: string
  guests: number
  budget: number
  date: string
  preference: string
  hours: string
  excluded: string[]
  subject: string
}
export type Role = 'lead' | 'venue' | 'supply' | 'plan' | 'finance' | 'audit'
export type Status = 'running' | 'paused' | 'stopped' | 'failed' | 'partial' | 'complete'
export type Evt = { time: string; seq: number; role: Role; state: string; text: string }
type Room = { room: string; capacity: number | null; quote: string }
type Offer = { kind: string; unit: string; price: number; lower: boolean; quote: string }
export type Source = {
  id: string
  role: Role
  url: string
  title: string
  time: string
  shot?: string
  rooms: Room[]
  offers: Offer[]
}
export type Version = {
  revision: number
  brief: Brief
  status: Status
  tasks: Record<Role, string>
  events: Evt[]
  sources: Source[]
  venues: (Room & { hotel: string; status: string; source: string })[]
  changes: string[]
  summary: string
  issues: string[]
  schedule: string[][]
  lines: (Offer & { source: string; qty: number; subtotal: number | null })[]
  balance: null | { known: number; excess: number; missing: string[]; floor: boolean; state: string }
}
export type Run = { id: string; revision: number; status: Status; versions: Version[]; seq: number }
export const initial: Brief = {
  city: '上海',
  guests: 200,
  budget: 50000,
  date: '日期待定',
  preference: '优先江景',
  hours: '18:00–22:00',
  excluded: [],
  subject: '弦光 ONE 新品发布会',
}
export const status: Record<Status, string> = {
  running: '执行中',
  paused: '已暂停',
  stopped: '已停止',
  failed: '执行中断',
  partial: '初选完成 · 待核实',
  complete: '已完成',
}
export const money = (cents: number) =>
  '¥' + (cents / 100).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
export const progress = (v: Version) =>
  Object.values(v.tasks).filter((t) => t === 'done' || t === 'warning').length
export const defaultPrompt =
  '在上海举办弦光 ONE 新品发布会，200 人，预算 5 万元，优先江景。请调研场地和供应商，核算预算并安排流程。'
export function isNewer(old: Run | null, next: Run) {
  return !old || old.id !== next.id || old.seq <= next.seq
}
export function changes(old: Brief, next: Brief) {
  const fields: Record<keyof Brief, string> = {
    subject: '主题',
    city: '城市',
    guests: '人数',
    budget: '预算',
    date: '日期',
    hours: '时段',
    preference: '偏好',
    excluded: '排除场地',
  }
  return (Object.keys(fields) as (keyof Brief)[]).flatMap((k) =>
    String(old[k]) === String(next[k])
      ? []
      : [fields[k] + '　' + (String(old[k]) || '无') + ' → ' + (String(next[k]) || '无')],
  )
}
