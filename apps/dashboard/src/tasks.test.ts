import assert from 'node:assert/strict'
import test from 'node:test'
import { taskPath, taskTitle } from './tasks.ts'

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