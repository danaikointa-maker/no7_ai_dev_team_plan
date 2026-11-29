import { bearerHeaders, detailFrom } from './operator.ts'

const UUID = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i

// Only these three narrowly scoped approval/review endpoints may be written here.
// No retries: after an ambiguous response the operator reloads authoritative state.
export async function submitApprovalDecision(
  projectId: string, approvalId: string, fingerprint: string,
  decision: 'approve' | 'reject', token: string,
  transport: typeof fetch = fetch,
): Promise<void> {
  if (!UUID.test(projectId) || !UUID.test(approvalId) || !/^[a-f0-9]{64}$/.test(fingerprint)
      || !['approve', 'reject'].includes(decision)) throw new Error('invalid_approval_decision')
  const headers = bearerHeaders(token)
  if (!headers) throw new Error('token_required')
  const response = await transport(`/api/v1/projects/${projectId}/approvals/${approvalId}/decision`, {
    method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' },
    body: JSON.stringify({ fingerprint, decision }),
  })
  const body: unknown = await response.json()
  if (!response.ok) throw new Error(detailFrom(body, response.status))
}

export type ManifestReviewReport = {
  kind: 'manifest_consistency_only'
  paths_checked: number
  paths_total: number
  artifact_content_verified: false
  execution_enabled: false
  complete: true
}

export async function submitApprovalReviewDecision(
  projectId: string, approvalId: string, fingerprint: string,
  decision: 'accepted' | 'changes_requested', inspectedArtifacts: boolean, token: string,
  transport: typeof fetch = fetch,
): Promise<void> {
  if (!UUID.test(projectId) || !UUID.test(approvalId) || !/^[a-f0-9]{64}$/.test(fingerprint)
      || !['accepted', 'changes_requested'].includes(decision) || inspectedArtifacts !== true)
    throw new Error('invalid_approval_review_decision')
  const headers = bearerHeaders(token)
  if (!headers) throw new Error('token_required')
  const response = await transport(
    `/api/v1/projects/${projectId}/approvals/${approvalId}/review-decision`, {
      method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({ fingerprint, decision, inspected_artifacts: inspectedArtifacts }),
    },
  )
  const body: unknown = await response.json()
  if (!response.ok) throw new Error(detailFrom(body, response.status))
}

export async function readApprovalArtifact(
  projectId: string, approvalId: string, kind: 'patch' | 'evidence' | 'rollback',
  expectedSha256: string, token: string, transport: typeof fetch = fetch,
): Promise<string> {
  if (!UUID.test(projectId) || !UUID.test(approvalId) || !/^[a-f0-9]{64}$/.test(expectedSha256)
      || !['patch', 'evidence', 'rollback'].includes(kind))
    throw new Error('invalid_approval_artifact')
  const headers = bearerHeaders(token)
  if (!headers) throw new Error('token_required')
  const response = await transport(
    `/api/v1/projects/${projectId}/approvals/${approvalId}/artifacts/${kind}`, { headers },
  )
  if (!response.ok) throw new Error(detailFrom(await response.json(), response.status))
  if (response.headers.get('content-type')?.split(';', 1)[0].trim().toLowerCase() !== 'text/plain'
      || response.headers.get('x-artifact-sha256') !== expectedSha256)
    throw new Error('invalid_approval_artifact_response')
  const content = await response.text()
  if (!content.length || content.length > 64 * 1024 || content.includes('\0'))
    throw new Error('invalid_approval_artifact_response')
  return content
}

export async function reviewApprovalManifest(
  projectId: string, approvalId: string, fingerprint: string, token: string,
  transport: typeof fetch = fetch,
): Promise<ManifestReviewReport> {
  if (!UUID.test(projectId) || !UUID.test(approvalId) || !/^[a-f0-9]{64}$/.test(fingerprint))
    throw new Error('invalid_approval_review')
  const headers = bearerHeaders(token)
  if (!headers) throw new Error('token_required')
  const response = await transport(`/api/v1/projects/${projectId}/approvals/${approvalId}/review`, {
    method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' },
    body: JSON.stringify({ fingerprint }),
  })
  const body: unknown = await response.json()
  if (!response.ok) throw new Error(detailFrom(body, response.status))
  if (!body || typeof body !== 'object') throw new Error('invalid_approval_review_response')
  const report = body as Partial<ManifestReviewReport>
  if (report.kind !== 'manifest_consistency_only' || report.artifact_content_verified !== false
      || report.execution_enabled !== false || report.complete !== true
      || !Number.isInteger(report.paths_checked) || !Number.isInteger(report.paths_total)
      || (report.paths_checked ?? -1) < 1 || report.paths_checked !== report.paths_total)
    throw new Error('invalid_approval_review_response')
  return report as ManifestReviewReport
}
