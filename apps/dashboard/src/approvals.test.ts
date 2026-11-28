import assert from 'node:assert/strict'
import test from 'node:test'
import { submitApprovalDecision } from './approvals.ts'

const project = '00000000-0000-0000-0000-000000000001'
const request = '00000000-0000-0000-0000-000000000002'

test('decision sends only fingerprint and decision to the scoped approval endpoint', async () => {
  let calls = 0
  const transport = (async (path, options) => {
    calls += 1
    assert.equal(path, `/api/v1/projects/${project}/approvals/${request}/decision`)
    assert.equal(options?.method, 'POST')
    assert.equal((options?.headers as Record<string, string>).Authorization, 'Bearer test-only')
    assert.deepEqual(JSON.parse(options?.body as string), {fingerprint:'a'.repeat(64), decision:'approve'})
    return new Response('{}')
  }) as typeof fetch
  await submitApprovalDecision(project, request, 'a'.repeat(64), 'approve', 'test-only', transport)
  assert.equal(calls, 1)
})

test('expiry and ambiguous failure are surfaced and never retried', async () => {
  let calls = 0
  const transport = (async () => { calls += 1; return new Response(
    JSON.stringify({ detail: 'approval_expired' }), { status: 410 }) }) as typeof fetch
  await assert.rejects(submitApprovalDecision(project, request, 'a'.repeat(64), 'approve',
    'test-only', transport), /approval_expired/)
  assert.equal(calls, 1)
})

test('invalid scope or blank token never reaches transport', async () => {
  const transport = (async () => { assert.fail('must not send') }) as typeof fetch
  await assert.rejects(submitApprovalDecision('../escape', request, 'a'.repeat(64), 'approve',
    'test-only', transport), /invalid_approval_decision/)
  await assert.rejects(submitApprovalDecision(project, request, 'a'.repeat(64), 'approve',
    '', transport), /token_required/)
})
