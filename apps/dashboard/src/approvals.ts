import { bearerHeaders, detailFrom } from './operator.ts'

const UUID = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i

// Only the human approval decision endpoint may be written by this adapter.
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
