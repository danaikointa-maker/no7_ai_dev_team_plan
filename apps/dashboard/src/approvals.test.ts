import assert from 'node:assert/strict'
import test from 'node:test'
import { readApprovalArtifact, reviewApprovalManifest, submitApprovalDecision,
  submitApprovalReviewDecision } from './approvals.ts'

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

test('manifest review posts only the approval fingerprint and accepts metadata-only reports', async () => {
  let calls = 0
  const transport = (async (path, options) => {
    calls += 1
    assert.equal(path, `/api/v1/projects/${project}/approvals/${request}/review`)
    assert.equal(options?.method, 'POST')
    assert.deepEqual(JSON.parse(options?.body as string), { fingerprint: 'b'.repeat(64) })
    return new Response(JSON.stringify({ kind: 'manifest_consistency_only', paths_checked: 2,
      paths_total: 2, artifact_content_verified: false, execution_enabled: false, complete: true }))
  }) as typeof fetch
  const report = await reviewApprovalManifest(project, request, 'b'.repeat(64), 'test-only', transport)
  assert.equal(report.kind, 'manifest_consistency_only')
  assert.equal(report.artifact_content_verified, false)
  assert.equal(report.execution_enabled, false)
  assert.equal(calls, 1)
})

test('manifest review refuses a report that claims artifact verification or execution', async () => {
  const transport = (async () => new Response(JSON.stringify({ kind: 'manifest_consistency_only',
    paths_checked: 1, paths_total: 1, artifact_content_verified: true,
    execution_enabled: false, complete: true }))) as typeof fetch
  await assert.rejects(reviewApprovalManifest(project, request, 'b'.repeat(64), 'test-only', transport),
    /invalid_approval_review_response/)
})

test('independent review decision requires explicit artifact inspection and never retries', async () => {
  let calls = 0
  const transport = (async (path, options) => {
    calls += 1
    assert.equal(path, `/api/v1/projects/${project}/approvals/${request}/review-decision`)
    assert.equal(options?.method, 'POST')
    assert.deepEqual(JSON.parse(options?.body as string), {
      fingerprint: 'e'.repeat(64), decision: 'accepted', inspected_artifacts: true,
    })
    return new Response('{}')
  }) as typeof fetch
  await submitApprovalReviewDecision(
    project, request, 'e'.repeat(64), 'accepted', true, 'test-only', transport,
  )
  assert.equal(calls, 1)
})

test('invalid or unconfirmed independent review never reaches transport', async () => {
  const transport = (async () => { assert.fail('must not send') }) as typeof fetch
  await assert.rejects(submitApprovalReviewDecision(
    project, request, 'e'.repeat(64), 'accepted', false, 'test-only', transport,
  ), /invalid_approval_review_decision/)
  await assert.rejects(submitApprovalReviewDecision(
    '../escape', request, 'e'.repeat(64), 'accepted', true, 'test-only', transport,
  ), /invalid_approval_review_decision/)
})

test('artifact preview reads plain text only and pins the manifest digest header', async () => {
  let calls = 0
  const transport = (async (path, options) => {
    calls += 1
    assert.equal(path, `/api/v1/projects/${project}/approvals/${request}/artifacts/patch`)
    assert.equal(options?.method, undefined)
    assert.equal((options?.headers as Record<string, string>).Authorization, 'Bearer test-only')
    return new Response('diff --git a/a b/a\n', { headers: {
      'Content-Type': 'text/plain; charset=utf-8', 'X-Artifact-SHA256': 'c'.repeat(64),
    } })
  }) as typeof fetch
  assert.equal(await readApprovalArtifact(project, request, 'patch', 'c'.repeat(64), 'test-only', transport),
    'diff --git a/a b/a\n')
  assert.equal(calls, 1)
})

test('artifact preview rejects wrong media type or digest and never retries', async () => {
  let calls = 0
  const transport = (async () => {
    calls += 1
    return new Response('<b>unsafe</b>', { headers: {
      'Content-Type': 'text/html', 'X-Artifact-SHA256': 'd'.repeat(64),
    } })
  }) as typeof fetch
  await assert.rejects(readApprovalArtifact(project, request, 'patch', 'c'.repeat(64), 'test-only', transport),
    /invalid_approval_artifact_response/)
  assert.equal(calls, 1)
})
