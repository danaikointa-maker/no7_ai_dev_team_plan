import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  actionDomain,
  actorLabel,
  AUDIT_PAGE_SIZE,
  auditPath,
  auditQuery,
  auditRows,
  auditTime,
  requestIdFromDetails,
} from './audit.ts'

const ROW = {
  id: '4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e',
  action: 'tenant.updated',
  resource_type: 'tenant',
  resource_id: '4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e',
  actor_user_id: '9b2c3d4e-5f60-4172-8394-a5b6c7d8e9f0',
  created_at: '2026-11-12T06:35:25.123456+00:00',
  details: { changed_fields: ['name'], request_id: 'abc123def456' },
}

test('a well-formed audit row is reduced to the fields the table shows', () => {
  const [row] = auditRows([ROW])

  assert.equal(row.action, 'tenant.updated')
  assert.equal(row.resourceType, 'tenant')
  assert.equal(row.actorUserId, '9b2c3d4e-5f60-4172-8394-a5b6c7d8e9f0')
  assert.equal(row.requestId, 'abc123def456')
})

test('rows that are not usable are skipped, never half-shown', () => {
  const rows = auditRows([
    ROW,
    null,
    'not-a-row',
    { action: 'tenant.updated' },
    { ...ROW, id: '' },
    { ...ROW, created_at: 42 },
  ])

  assert.equal(rows.length, 1)
  assert.equal(rows[0].action, 'tenant.updated')
})

test('a non-array body means no rows, not invented ones', () => {
  assert.deepEqual(auditRows({ items: [ROW] }), [])
  assert.deepEqual(auditRows(null), [])
  assert.deepEqual(auditRows('<html>proxy</html>'), [])
})

test('only a well-formed request id is offered for log search', () => {
  assert.equal(requestIdFromDetails({ request_id: 'abc123def456' }), 'abc123def456')
  assert.equal(requestIdFromDetails({ request_id: 'short' }), null)
  assert.equal(requestIdFromDetails({ request_id: 'has space and symbol!' }), null)
  assert.equal(requestIdFromDetails({ request_id: 12345678 }), null)
  assert.equal(requestIdFromDetails({}), null)
  assert.equal(requestIdFromDetails(null), null)
})

test('the page size is bounded and never becomes a string the API would reject', () => {
  assert.equal(AUDIT_PAGE_SIZE, 20)
  assert.equal(auditQuery(), '?limit=20')
  assert.equal(auditQuery(500), '?limit=200')
  assert.equal(auditQuery(0), '?limit=1')
  assert.equal(auditQuery(Number.NaN), '?limit=20')
  assert.equal(auditQuery(7.9), '?limit=7')
})

test('the tenant id is validated before it can become a path', () => {
  assert.equal(
    auditPath('4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e'),
    '/api/v1/tenants/4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e/audit?limit=20',
  )
  assert.equal(auditPath('4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e', 5), '/api/v1/tenants/4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e/audit?limit=5')
  // Anything that is not a UUID (a traversal attempt, an empty id, a slug) produces no request.
  assert.equal(auditPath('../../platform/tenants'), null)
  assert.equal(auditPath(''), null)
  assert.equal(auditPath('not-a-uuid'), null)
})

test('a timestamp is shown to the minute and an unparseable one is shown as it came', () => {
  assert.equal(auditTime('2026-11-12T06:35:25.123456+00:00'), '2026-11-12 06:35')
  assert.equal(auditTime('not-a-date'), 'not-a-date')
})

test('an actor is an eight-character handle and a missing actor is the system', () => {
  assert.equal(actorLabel('9b2c3d4e-5f60-4172-8394-a5b6c7d8e9f0'), '9b2c3d4e')
  assert.equal(actorLabel(null), 'system')
})

test('the action domain is what precedes the dot', () => {
  assert.equal(actionDomain('project.status_changed'), 'project')
  assert.equal(actionDomain('account.global_role_changed'), 'account')
  assert.equal(actionDomain('plain'), 'plain')
})
