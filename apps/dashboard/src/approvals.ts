import { bearerHeaders, detailFrom } from './operator.ts'

const UUID = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i

// Only these two narrowly scoped approval/review endpoints may be written here.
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
