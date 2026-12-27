import assert from 'node:assert/strict'
import test from 'node:test'
import { taskPath, taskTitle, taskQuery } from './tasks.ts'

test('task paths accept only UUID project and task identifiers', () => {
  const id = '11111111-1111-4111-8111-111111111111'
  assert.equal(taskPath(id), `/api/v1/projects/${id}/tasks`)
  assert.equal(taskPath(id, id), `/api/v1/projects/${id}/tasks/${id}`)
  assert.equal(taskPath('../secrets'), null)
  assert.equal(taskPath(id, '../x'), null)
})

test('task title uses API length and whitespace boundaries', () => {
  assert.equal(taskTitle('  Task  '), 'Task')
  assert.equal(taskTitle('  '), null)
  assert.equal(taskTitle('x'.repeat(301)), null)
})

test('task pagination uses bounded API offset without invalid numeric input', () => {
  assert.equal(taskQuery(), '?limit=50')
  assert.equal(taskQuery(50), '?limit=50&offset=50')
  for (const value of [-1, NaN, Infinity]) assert.equal(taskQuery(value), '?limit=50')
  assert.equal(taskQuery(51.8), '?limit=50&offset=51')
})