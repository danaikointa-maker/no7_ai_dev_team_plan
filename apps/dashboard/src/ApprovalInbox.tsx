import { useEffect, useRef, useState } from 'react'
import { bearerHeaders, detailFrom } from './operator.ts'
import UnifiedDiffPreview from './UnifiedDiffPreview.tsx'
import {
  readApprovalArtifact, reviewApprovalManifest, submitApprovalDecision,
  submitApprovalReviewDecision, type ManifestReviewReport,
} from './approvals.ts'

type Approval = {
  id: string; project_id: string; requested_by: string; state: string
  fingerprint: string; expires_at: string
  review_state: string; review_report: ManifestReviewReport | null
  review_decision: string | null; review_decided_by: string | null
  manifest: { repository_url: string; manifest: {
    action: string; task_ref: string; environment: string; host_ref: string
    base_sha: string; patch_sha256: string; evidence_sha256: string
    rollback_sha256: string; paths: string[]
  } }
}

export default function ApprovalInbox({ projectId, token }: { projectId: string; token: string }) {
  const [rows, setRows] = useState<Approval[] | null>(null)
  const [selected, setSelected] = useState<Approval | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirmed, setConfirmed] = useState(false)
  const [artifactPreview, setArtifactPreview] = useState<{ kind: string; text: string } | null>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  const generation = useRef(0)
  useEffect(() => {
    generation.current += 1
    setRows(null); setSelected(null); setError(''); setBusy(false); setArtifactPreview(null)
    dialog.current?.close()
    return () => { generation.current += 1 }
  }, [token, projectId])
  async function load() {
    const current = generation.current
    const headers = bearerHeaders(token)
    if (!headers) return
    setBusy(true); setError(''); setRows(null)
    try {
      const response = await fetch(`/api/v1/projects/${projectId}/approvals`, { headers })
      const body: unknown = await response.json()
      if (current !== generation.current) return
      if (!response.ok) throw new Error(detailFrom(body, response.status))
      if (!Array.isArray(body)) throw new Error('invalid_approval_response')
      setRows(body.filter((r): r is Approval => r?.project_id === projectId &&
        typeof r?.fingerprint === 'string' && r?.manifest?.manifest))
    } catch (err) {
      if (current === generation.current) setError(err instanceof Error ? err.message : 'request_failed')
    } finally { if (current === generation.current) setBusy(false) }
  }
  function open(row: Approval) {
    setSelected(row); setConfirmed(false); setError(''); setArtifactPreview(null); dialog.current?.showModal()
  }
  async function decide(decision: 'approve' | 'reject') {
    if (!selected || busy || (decision === 'approve' && !confirmed)) return
    const current = generation.current
    const headers = bearerHeaders(token)
    if (!headers) return
    setBusy(true); setError('')
    try {
      await submitApprovalDecision(projectId, selected.id, selected.fingerprint, decision, token)
      if (current !== generation.current) return
      dialog.current?.close(); setSelected(null)
      await load()
    } catch (err) {
      if (current === generation.current) setError(err instanceof Error ? err.message : 'decision_failed')
    } finally { if (current === generation.current) setBusy(false) }
  }
  async function reviewManifest() {
    if (!selected || busy || selected.state !== 'queued' || selected.review_state === 'completed') return
    const current = generation.current
    setBusy(true); setError('')
    try {
      const report = await reviewApprovalManifest(
        projectId, selected.id, selected.fingerprint, token,
      )
      if (current !== generation.current) return
      setSelected({ ...selected, review_state: 'completed', review_report: report })
      await load()
    } catch (err) {
      if (current === generation.current) setError(err instanceof Error ? err.message : 'review_failed')
    } finally { if (current === generation.current) setBusy(false) }
  }
  async function decideReview(decision: 'accepted' | 'changes_requested') {
    if (!selected || busy || selected.state !== 'queued' || selected.review_state !== 'completed'
        || selected.review_decision || !confirmed) return
    const current = generation.current
    setBusy(true); setError('')
    try {
      await submitApprovalReviewDecision(
        projectId, selected.id, selected.fingerprint, decision, true, token,
      )
      if (current !== generation.current) return
      dialog.current?.close(); setSelected(null)
      await load()
    } catch (err) {
      if (current === generation.current) setError(err instanceof Error ? err.message : 'review_decision_failed')
    } finally { if (current === generation.current) setBusy(false) }
  }
  async function previewArtifact(kind: 'patch' | 'evidence' | 'rollback') {
    if (!selected || busy) return
    const digestField = `${kind}_sha256` as const
    const digest = selected.manifest.manifest[digestField]
    const current = generation.current
    setBusy(true); setError(''); setArtifactPreview(null)
    try {
      const text = await readApprovalArtifact(projectId, selected.id, kind, digest, token)
      if (current === generation.current) setArtifactPreview({ kind, text })
    } catch (err) {
      if (current === generation.current) setError(err instanceof Error ? err.message : 'artifact_read_failed')
    } finally { if (current === generation.current) setBusy(false) }
  }
  const manifest = selected?.manifest.manifest
  return <div>
    <button className="registry-button ghost" disabled={busy} onClick={() => void load()}>
      คำขออนุมัติ
    </button>
    {rows && <ul>{rows.map(row => <li key={row.id}>
      {row.manifest.manifest.task_ref} · {row.state}{' '}
      <button className="registry-button ghost" onClick={() => open(row)}>ตรวจรายละเอียด</button>
    </li>)}</ul>}
    {rows?.length === 0 && <p>ไม่มีคำขอในโครงการนี้</p>}
    {error && <p role="alert">{error}</p>}
    <dialog ref={dialog} className="approval-dialog" aria-labelledby={`approval-title-${projectId}`}
      onCancel={event => { if (busy) event.preventDefault() }}>
      <h2 id={`approval-title-${projectId}`}>อนุมัติงานเฉพาะรายการ</h2>
      <p>อนุมัติเพื่อนำเข้าคิวเท่านั้น · ยังไม่มี worker ส่งคำสั่งระบบ</p>
      {manifest && <dl>
        <dt>งาน / การกระทำ</dt><dd>{manifest.task_ref} · {manifest.action}</dd>
        <dt>สภาพแวดล้อม / เครื่อง</dt><dd>{manifest.environment} · {manifest.host_ref}</dd>
        <dt>Repository</dt><dd>{selected?.manifest.repository_url}</dd>
        <dt>Base commit</dt><dd>{manifest.base_sha}</dd>
        <dt>Patch SHA256</dt><dd>{manifest.patch_sha256}</dd>
        <dt>หลักฐานทดสอบ SHA256</dt><dd>{manifest.evidence_sha256}</dd>
        <dt>Rollback SHA256</dt><dd>{manifest.rollback_sha256}</dd>
        <dt>ไฟล์ที่ได้รับสิทธิ์</dt><dd>{manifest.paths.join(', ')}</dd>
        <dt>หมดอายุ</dt><dd>{selected?.expires_at}</dd>
      </dl>}
      {manifest && <section aria-label="ตรวจดู artifact">
        <p>ไฟล์จะแสดงเป็นข้อความเท่านั้น และ API ตรวจ SHA256 เทียบกับ manifest ก่อนส่ง</p>
        <div className="registry-actions">
          <button disabled={busy} onClick={() => void previewArtifact('patch')}>ดู patch</button>
          <button disabled={busy} onClick={() => void previewArtifact('evidence')}>ดู evidence</button>
          <button disabled={busy} onClick={() => void previewArtifact('rollback')}>ดู rollback</button>
        </div>
        {artifactPreview && <div className="artifact-preview" aria-label={`${artifactPreview.kind} preview`}>
          <strong>{artifactPreview.kind} · SHA256 ตรวจตรงกับ manifest แล้ว</strong>
          {artifactPreview.kind === 'patch'
            ? <UnifiedDiffPreview text={artifactPreview.text} />
            : <pre>{artifactPreview.text}</pre>}
        </div>}
      </section>}
      {selected?.state === 'queued' && <section aria-label="ผลตรวจ manifest">
        <p>ตรวจเฉพาะ metadata ของ manifest; ไม่ได้เปิดอ่านไฟล์ ไม่ได้ยืนยัน hash ของเนื้อหา และไม่ได้รันโค้ด</p>
        {selected.review_report && <p role="status">
          ตรวจรายการ manifest {selected.review_report.paths_checked}/{selected.review_report.paths_total} รายการแล้ว
          · เนื้อหา artifact ยังไม่ผ่านการตรวจยืนยัน
        </p>}
        <button disabled={busy || selected.review_state === 'completed'} onClick={() => void reviewManifest()}>
          {selected.review_state === 'completed' ? 'ตรวจ metadata แล้ว' : 'ตรวจ metadata manifest'}
        </button>
        {selected.review_decision && <p role="status">
          ผลตรวจโดย reviewer: {selected.review_decision} · {selected.review_decided_by}
        </p>}
        {!selected.review_decision && <div className="registry-actions">
          <button disabled={busy || selected.review_state !== 'completed' || !confirmed}
            onClick={() => void decideReview('accepted')}>รับรองผลตรวจ</button>
          <button disabled={busy || selected.review_state !== 'completed' || !confirmed}
            onClick={() => void decideReview('changes_requested')}>ขอแก้ไข</button>
        </div>}
      </section>}
      {error && <p role="alert">{error}</p>}
      <label><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />
        ตรวจ commit, patch, หลักฐาน และ rollback แล้ว</label>
      <div className="registry-actions">
        <button disabled={busy || selected?.state !== 'pending' || !confirmed}
          onClick={() => void decide('approve')}>อนุมัติครั้งเดียว</button>
        <button disabled={busy || selected?.state !== 'pending'} onClick={() => void decide('reject')}>ปฏิเสธ</button>
        <button disabled={busy} onClick={() => dialog.current?.close()}>ไว้ภายหลัง</button>
      </div>
    </dialog>
  </div>
}
