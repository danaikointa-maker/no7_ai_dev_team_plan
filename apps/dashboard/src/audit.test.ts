import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  actionDomain,
  actorLabel,
  AUDIT_PAGE_SIZE,
  auditCsv,
  auditExportName,
  auditPage,
  auditPath,
  auditQuery,
  auditQueryFor,
  auditRows,
  auditStep,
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
  assert.equal(
    auditPath('4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e', { limit: 5 }),
    '/api/v1/tenants/4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e/audit?limit=5',
  )
  // Anything that is not a UUID (a traversal attempt, an empty id, a slug) produces no request.
  assert.equal(auditPath('../../platform/tenants'), null)
  assert.equal(auditPath(''), null)
  assert.equal(auditPath('not-a-uuid'), null)
})

test('only usable filters reach the query string, and the rest are named', () => {
  const valid = auditQueryFor({ actionPrefix: 'project.', requestId: 'abc123def456', resourceType: 'tenant' })
  assert.equal(valid.query, '?limit=20&action_prefix=project.&request_id=abc123def456&resource_type=tenant')
  assert.deepEqual(valid.rejected, [])
  assert.equal(valid.error, null)

  // A bare domain (no dot), a short request id and an unknown resource type can never be valid.
  const invalid = auditQueryFor({ actionPrefix: 'project', requestId: 'short', resourceType: 'user' })
  assert.equal(invalid.query, '?limit=20')
  assert.deepEqual(invalid.rejected, ['action_prefix', 'request_id', 'resource_type'])
})

test('a time bound without a timezone is dropped, exactly as the API would refuse it', () => {
  const naive = auditQueryFor({ since: '2026-11-12T00:00:00', until: '2026-11-12T23:00:00' })
  assert.equal(naive.query, '?limit=20')
  assert.deepEqual(naive.rejected, ['since', 'until'])

  const aware = auditQueryFor({ since: '2026-11-12T00:00:00Z' })
  assert.match(aware.query, /since=2026-11-12T00%3A00%3A00Z/)
  assert.deepEqual(aware.rejected, [])
})

test('an inverted window is refused with the API code and neither bound is sent', () => {
  const inverted = auditQueryFor({ since: '2026-11-13T00:00:00Z', until: '2026-11-12T00:00:00Z' })

  assert.equal(inverted.error, 'invalid_audit_window')
  assert.equal(inverted.query, '?limit=20')
})

test('a filtered page is bounded like an unfiltered one', () => {
  assert.equal(auditQueryFor({ limit: 500 }).query, '?limit=200')
  assert.equal(auditQueryFor({ limit: 0 }).query, '?limit=1')
  assert.equal(auditQueryFor({}).query, '?limit=20')
  assert.equal(
    auditPath('4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e', { actionPrefix: 'project.', limit: 5 }),
    '/api/v1/tenants/4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e/audit?limit=5&action_prefix=project.',
  )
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

test('an offset is sent only when it moves the page and a negative one is refused', () => {
  assert.equal(auditQueryFor({ offset: 0 }).query, '?limit=20')
  assert.equal(auditQueryFor({ offset: 20 }).query, '?limit=20&offset=20')
  assert.equal(auditQueryFor({ offset: 40.9 }).query, '?limit=20&offset=40')
  assert.equal(auditQueryFor({}).query, '?limit=20')

  const negative = auditQueryFor({ offset: -20 })
  assert.deepEqual(negative.rejected, ['offset'])
  assert.equal(negative.query, '?limit=20')
  assert.deepEqual(auditQueryFor({ offset: Number.NaN }).rejected, ['offset'])
})

test('a filtered page carries its offset in the path', () => {
  assert.equal(
    auditPath('4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e', { actionPrefix: 'project.', offset: 20 }),
    '/api/v1/tenants/4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e/audit?limit=20&offset=20&action_prefix=project.',
  )
})

test('a page reports the rows it could not read instead of quietly shrinking', () => {
  const body = [
    { id: 'a', action: 'tenant.updated', created_at: '2026-11-12T06:35:25+00:00', resource_type: 'tenant' },
    { id: 'b', action: 'tenant.updated' },
    { nope: true },
  ]

  const page = auditPage(body)

  assert.equal(page.rows.length, 1)
  assert.equal(page.skipped, 2)
  assert.equal(page.rows[0]?.id, 'a')
  assert.deepEqual(auditPage('not a list'), { rows: [], skipped: 0 })
})

test('paging never goes past the end or before the first page', () => {
  assert.equal(auditStep(0, AUDIT_PAGE_SIZE, 'prev'), null)
  assert.equal(auditStep(0, AUDIT_PAGE_SIZE, 'next'), AUDIT_PAGE_SIZE)
  assert.equal(auditStep(AUDIT_PAGE_SIZE, AUDIT_PAGE_SIZE, 'next'), AUDIT_PAGE_SIZE * 2)
  // A short page is the last page: there is nothing to ask for.
  assert.equal(auditStep(AUDIT_PAGE_SIZE, AUDIT_PAGE_SIZE - 1, 'next'), null)
  assert.equal(auditStep(AUDIT_PAGE_SIZE, 0, 'next'), null)
  assert.equal(auditStep(AUDIT_PAGE_SIZE * 2, AUDIT_PAGE_SIZE, 'prev'), AUDIT_PAGE_SIZE)
  // A page that was not a full step still returns to the start, never to a negative offset.
  assert.equal(auditStep(5, AUDIT_PAGE_SIZE, 'prev'), 0)
  assert.equal(auditStep(-5, AUDIT_PAGE_SIZE, 'next'), AUDIT_PAGE_SIZE)
})

test('an exact action, a resource id and an actor id are checked before they are sent', () => {
  const query = auditQueryFor({
    action: 'project.member_added',
    resourceId: '4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e',
    actorUserId: '9b2c3d4e-5f60-4172-8394-a5b6c7d8e9f0',
  }).query

  assert.equal(
    query,
    '?limit=20&action=project.member_added&resource_id=4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e&actor_user_id=9b2c3d4e-5f60-4172-8394-a5b6c7d8e9f0',
  )
})

test('an action without a dot and an actor that is not a UUID are named, not sent', () => {
  const refused = auditQueryFor({ action: 'ProjectAdded', actorUserId: 'not-a-uuid' })

  assert.deepEqual(refused.rejected, ['action', 'actor_user_id'])
  assert.equal(refused.query, '?limit=20')
  // The action pattern is the API's: lowercase domain, dot, lowercase event.
  assert.deepEqual(auditQueryFor({ action: 'project.' }).rejected, ['action'])
  assert.deepEqual(auditQueryFor({ action: 'project.MemberAdded' }).rejected, ['action'])
})

test('a resource id keeps the characters the API allows and drops anything else', () => {
  assert.equal(
    auditQueryFor({ resourceId: 'tenant:4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e' }).query,
    '?limit=20&resource_id=tenant%3A4f6a1c1e-0d3b-4c7a-9d1e-2b7f6a5c4d3e',
  )
  const refused = auditQueryFor({ resourceId: 'has space/../etc' })
  assert.deepEqual(refused.rejected, ['resource_id'])
  assert.equal(refused.query, '?limit=20')
})

test('a downloaded page is the page on screen, header first', () => {
  const csv = auditCsv([
    {
      id: 'i1',
      action: 'project.member_added',
      resourceType: 'project',
      resourceId: 'r1',
      actorUserId: '9b2c3d4e-5f60-4172-8394-a5b6c7d8e9f0',
      createdAt: '2026-11-12T06:35:25+00:00',
      requestId: 'abc12345',
    },
  ])

  assert.equal(
    csv,
    'created_at,action,domain,resource_type,resource_id,actor_user_id,request_id,id\n' +
      '2026-11-12T06:35:25+00:00,project.member_added,project,project,r1,' +
      '9b2c3d4e-5f60-4172-8394-a5b6c7d8e9f0,abc12345,i1\n',
  )
  // An empty page is still a valid file with the header, not an empty download.
  assert.equal(
    auditCsv([]),
    'created_at,action,domain,resource_type,resource_id,actor_user_id,request_id,id\n',
  )
})

test('a value with a comma, a quote or a newline is quoted the RFC 4180 way', () => {
  const csv = auditCsv([
    {
      id: 'i2',
      action: 'tenant.updated',
      resourceType: 'tenant',
      resourceId: 'a,"b"',
      actorUserId: null,
      createdAt: '2026-11-12T06:35:25+00:00',
      requestId: null,
    },
  ])

  assert.equal(
    csv.split('\n')[1],
    '2026-11-12T06:35:25+00:00,tenant.updated,tenant,tenant,"a,""b""",,,i2',
  )
})

test('a cell that a spreadsheet would execute is neutralised, not trusted', () => {
  // A resource id is text from the API; a spreadsheet treats a leading = + @ tab CR as a formula.
  for (const hostile of ['=cmd|calc', '+1+1', '@SUM(A1)', '\tTAB', '\rCR']) {
    const csv = auditCsv([
      {
        id: 'i4',
        action: 'tenant.updated',
        resourceType: 'tenant',
        resourceId: hostile,
        actorUserId: null,
        createdAt: '2026-11-12T06:35:25+00:00',
        requestId: null,
      },
    ])
    // The neutralising apostrophe comes before the value; quoting may wrap it for a tab or CR.
    const row = csv.split('\n').slice(1).join(' ')
    assert.ok(row.includes("'"), `${hostile} -> ${row}`)
    assert.ok(!row.includes(`,${hostile},`) && !row.includes(`,${hostile}\n`), row)
  }
})

test('the file name says which tenant, which page and when', () => {
  const now = new Date('2026-11-12T06:35:25Z')

  assert.equal(
    auditExportName('tenant A', 20, now),
    'audit-tenant-A-offset20-2026-11-12T06-35-25.csv',
  )
  // A name that would break a path is reduced, and an empty one still yields a file name.
  assert.equal(
    auditExportName('../../etc/passwd', 0, now),
    'audit-etc-passwd-offset0-2026-11-12T06-35-25.csv',
  )
  assert.equal(auditExportName('   ', -5, now), 'audit-tenant-offset0-2026-11-12T06-35-25.csv')
})
