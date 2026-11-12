import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  bearerHeaders,
  createdDay,
  detailFrom,
  identityFrom,
  PROJECT_STATUSES,
  projectRows,
  projectsQuery,
  registryQuery,
  registryRows,
  requestIdFrom,
} from './operator.ts'

test('detailFrom prefers the API detail code and falls back to the status', () => {
  assert.equal(detailFrom({ detail: 'super_admin_required' }, 403), 'super_admin_required')
  assert.equal(detailFrom({ detail: '' }, 403), 'http_403')
  assert.equal(detailFrom({ detail: ['nested'] }, 422), 'http_422')
  assert.equal(detailFrom('<html>proxy</html>', 200), 'http_200')
  assert.equal(detailFrom(null, 502), 'http_502')
})

test('bearerHeaders normalises the token and keeps it in one header only', () => {
  assert.deepEqual(bearerHeaders('  abc123  '), {
    Accept: 'application/json',
    Authorization: 'Bearer abc123',
  })
  assert.deepEqual(bearerHeaders('Bearer abc123'), {
    Accept: 'application/json',
    Authorization: 'Bearer abc123',
  })

  const headers = bearerHeaders('secret-token-value')
  assert.ok(headers)
  // exactly one header may carry the token, and it must not be a URL or body field
  const withToken = Object.entries(headers).filter(([, value]) => value.includes('secret-token-value'))
  assert.deepEqual(withToken.map(([name]) => name), ['Authorization'])
  assert.equal(Object.keys(headers).length, 2)
})

test('bearerHeaders refuses an empty or whitespace-only token', () => {
  assert.equal(bearerHeaders(''), null)
  assert.equal(bearerHeaders('   '), null)
  assert.equal(bearerHeaders('Bearer '), null)
})

test('registryRows only accepts a JSON array', () => {
  assert.deepEqual(registryRows([]), [])
  assert.deepEqual(registryRows(null), [])
  assert.deepEqual(registryRows({ items: [] }), [])
  assert.deepEqual(registryRows('<html>proxy</html>'), [])
  const rows = [{ id: 'a', name: 'Tenant', status: 'active', created_at: '2026-05-01T00:00:00Z', active_member_count: 1, project_count: 2 }]
  assert.equal(registryRows(rows).length, 1)
})

test('projectRows only accepts a JSON array, so a rejected call cannot look like an empty registry', () => {
  assert.deepEqual(projectRows(null), [])
  assert.deepEqual(projectRows({ detail: 'super_admin_required' }), [])
  assert.deepEqual(projectRows('<html>proxy</html>'), [])

  const rows = [
    {
      id: 'p1',
      tenant_id: 't1',
      name: 'Pilot project',
      status: 'active',
      role: 'owner',
      created_at: '2026-05-01T00:00:00Z',
    },
  ]
  assert.equal(projectRows(rows).length, 1)
})

test('requestIdFrom reads the correlation id strictly', () => {
  const headers = new Headers({ 'x-request-id': 'req-0123456789ab' })
  assert.equal(requestIdFrom(headers), 'req-0123456789ab')

  assert.equal(requestIdFrom({ 'x-request-id': 'abcdefgh' }), 'abcdefgh')
  assert.equal(requestIdFrom({ 'X-Request-ID': 'abcdefgh' }), 'abcdefgh')

  // Nothing usable: absent, empty, too short, too long, or characters we never emit.
  assert.equal(requestIdFrom(null), null)
  assert.equal(requestIdFrom(new Headers()), null)
  assert.equal(requestIdFrom({ 'x-request-id': '' }), null)
  assert.equal(requestIdFrom({ 'x-request-id': 'short' }), null)
  assert.equal(requestIdFrom({ 'x-request-id': 'a'.repeat(65) }), null)
  assert.equal(requestIdFrom({ 'x-request-id': 'req 0123456789' }), null)
  assert.equal(requestIdFrom({ 'x-request-id': '<script>x</script>' }), null)
})

test('registryQuery asks for one bounded page and only documented statuses', () => {
  assert.equal(registryQuery(null), '?limit=100')
  assert.equal(registryQuery('active'), '?limit=100&status=active')
  assert.equal(registryQuery('suspended'), '?limit=100&status=suspended')

  // Undocumented or hostile values are dropped, never forwarded to the API.
  assert.equal(registryQuery('archived'), '?limit=100')
  assert.equal(registryQuery('../etc/passwd'), '?limit=100')
  assert.equal(registryQuery('active&limit=9999'), '?limit=100')

  // The page size stays inside the API's own bounds (1..200).
  assert.equal(registryQuery(null, { limit: 0 }), '?limit=1')
  assert.equal(registryQuery(null, { limit: 5000 }), '?limit=200')
  assert.equal(registryQuery(null, { limit: 12.7 }), '?limit=12')
  assert.equal(registryQuery(null, { limit: Number.NaN }), '?limit=100')
})

test('identityFrom only reports the fields the API documents', () => {
  const me = {
    id: 'u1',
    email: 'ops@example.test',
    display_name: 'Ops',
    global_role: 'super_admin',
    is_active: true,
  }
  assert.deepEqual(identityFrom(me), {
    email: 'ops@example.test',
    role: 'super_admin',
    active: true,
  })

  // An inactive account is reported as inactive, not hidden.
  assert.equal(identityFrom({ ...me, is_active: false })?.active, false)

  // Anything that is not the documented shape yields nothing at all.
  assert.equal(identityFrom(null), null)
  assert.equal(identityFrom('<html>proxy</html>'), null)
  assert.equal(identityFrom({ global_role: 'super_admin', is_active: true }), null)
  assert.equal(identityFrom({ email: 'ops@example.test', is_active: true }), null)
  assert.equal(identityFrom({ email: 42, global_role: 'super_admin' }), null)
  assert.equal(identityFrom({ email: '', global_role: 'super_admin' }), null)
})

test('a created date is rendered from what the API sent, or as a dash', () => {
  assert.equal(createdDay('2026-11-12T06:35:25.123456+00:00'), '2026-11-12')
  // Local offsets are converted to UTC: the column is one timezone for every row.
  assert.equal(createdDay('2026-11-12T23:30:00-05:00'), '2026-11-13')
})

test('an unreadable timestamp becomes a dash instead of throwing during render', () => {
  const garbage = ['', 'not-a-date', '2026-13-45', '9999-99-99', 'null', '2026-11-12T99:99:99Z']

  for (const value of garbage) {
    // `new Date(value).toISOString()` throws here; the panel must not.
    assert.doesNotThrow(() => createdDay(value))
    assert.equal(createdDay(value), '—', value)
  }
})

test('the registry page carries an offset only when it moves, and never a broken one', () => {
  assert.equal(registryQuery(null, { offset: 0 }), '?limit=100')
  assert.equal(registryQuery(null, { offset: 100 }), '?limit=100&offset=100')
  assert.equal(registryQuery('active', { offset: 200 }), '?limit=100&status=active&offset=200')
  // Fractions are truncated; a negative or non-finite offset is a bug in the caller, not a request.
  assert.equal(registryQuery(null, { offset: 150.9 }), '?limit=100&offset=150')
  assert.equal(registryQuery(null, { offset: -100 }), '?limit=100')
  assert.equal(registryQuery(null, { offset: Number.NaN }), '?limit=100')
})

test('the projects page is bounded the same way the registry page is', () => {
  assert.equal(projectsQuery(), '?limit=50')
  assert.equal(projectsQuery({ offset: 50 }), '?limit=50&offset=50')
  assert.equal(projectsQuery({ limit: 0, offset: 0 }), '?limit=1')
  assert.equal(projectsQuery({ limit: 5000 }), '?limit=200')
  assert.equal(projectsQuery({ limit: Number.NaN, offset: 12.9 }), '?limit=50&offset=12')
  // A negative offset is a caller bug, not a request to send.
  assert.equal(projectsQuery({ offset: -50 }), '?limit=50')
  assert.equal(projectsQuery({ offset: Number.NaN }), '?limit=50')
})

test('the projects filter is one of the statuses the API declares', () => {
  assert.deepEqual([...PROJECT_STATUSES], ['registered', 'active', 'archived'])
  assert.equal(projectsQuery({ status: 'archived' }), '?limit=50&status=archived')
  assert.equal(
    projectsQuery({ status: 'active', offset: 50 }),
    '?limit=50&offset=50&status=active',
  )
  // Surrounding whitespace is tolerated (the value is trimmed); anything else is dropped instead of
  // being sent to earn a 422.
  assert.equal(projectsQuery({ status: ' archived ' }), '?limit=50&status=archived')
  for (const bad of ['ARCHIVED', 'deleted', '', '  ', 'archived&limit=999']) {
    const query = projectsQuery({ status: bad })
    assert.ok(!query.includes('status='), `${bad} -> ${query}`)
  }
})
