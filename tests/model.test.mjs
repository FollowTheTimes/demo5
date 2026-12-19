import test from 'node:test'
import assert from 'node:assert/strict'
import { changes, initial, money, isNewer, progress } from '../src/model.ts'

test('正常 · 变更预览明确列出预算和禁用场地', () => {
  const items = changes(initial, { ...initial, budget: 30000, excluded: ['甲厅'] })
  assert.equal(items.length, 2)
  assert.ok(items[1].includes('甲厅'))
})
test('边界 · 零元与分位准确显示', () => {
  assert.equal(money(0), '¥0')
  assert.equal(money(123456), '¥1,234.56')
})
test('异常 · 旧版本推送不能覆盖新结果', () => {
  assert.equal(isNewer({ id: 'r', seq: 8 }, { id: 'r', seq: 7 }), false)
  assert.equal(isNewer(null, { id: 'new', seq: 1 }), true)
})
test('边界 · 有警告的已核任务进入完成数', () => {
  assert.equal(progress({ tasks: { lead: 'done', finance: 'warning', audit: 'waiting' } }), 2)
})
