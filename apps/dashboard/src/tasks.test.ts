import assert from 'node:assert/strict'
import test from 'node:test'
import { taskPath, taskTitle, taskQuery, taskFrom, taskRows, taskDetailFrom } from './tasks.ts'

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

test('task response validation rejects malformed success instead of empty success', () => {
  const task = { id: '11111111-1111-4111-8111-111111111111', title: 'Task', version: 1, status: 'backlog' }
  const raw = { ...task, project_id: task.id }
  assert.deepEqual(taskFrom(raw, task.id), task)
  assert.deepEqual(taskRows([raw], task.id), [task])
  assert.deepEqual(taskRows([], task.id), [])
  for (const body of [null, '<html>', {}, [{ ...raw, version: 0 }], [{ ...raw, id: '../x' }]]) {
    assert.equal(taskRows(body, task.id), null)
  }
  assert.equal(taskFrom({ ...raw, version: 1.5 }, task.id), null)
  assert.equal(taskFrom({ ...raw, title: 3 }, task.id), null)
})

test('rejects task data for a different or missing project before displaying it', () => {
  const project = '22222222-2222-4222-8222-222222222222'
  const task = { id: '11111111-1111-4111-8111-111111111111', title: 'Task', version: 1, status: 'backlog' }
  const valid = { ...task, project_id: project }
  assert.deepEqual(taskFrom(valid, project), task)
  assert.equal(taskFrom(task, project), null)
  assert.equal(taskFrom({ ...valid, project_id: task.id }, project), null)
  assert.equal(taskRows([valid, { ...valid, project_id: task.id }], project), null)
  assert.deepEqual(taskRows([valid], project), [task])
})

test('task detail validates both selected task and project before presenting detail', () => {
  const project = '22222222-2222-4222-8222-222222222222'
  const taskId = '11111111-1111-4111-8111-111111111111'
  const otherTaskId = '33333333-3333-4333-8333-333333333333'
  const body = {
    id: taskId, project_id: project, title: 'Task', status: 'backlog', version: 2,
    created_at: '2027-01-01T12:00:00Z', created_by: '44444444-4444-4444-8444-444444444444',
  }
  assert.deepEqual(taskDetailFrom(body, project, taskId), {
    ...taskFrom(body, project), created_at: body.created_at, created_by: body.created_by,
  })
  assert.equal(taskDetailFrom({ ...body, id: otherTaskId }, project, taskId), null)
  assert.equal(taskDetailFrom({ ...body, project_id: otherTaskId }, project, taskId), null)
  assert.equal(taskDetailFrom({ ...body, created_at: 'not-a-date' }, project, taskId), null)
})