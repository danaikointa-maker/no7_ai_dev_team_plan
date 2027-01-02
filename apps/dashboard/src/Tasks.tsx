import { useEffect, useRef, useState } from 'react'
import { bearerHeaders } from './operator.ts'
import { taskPath, taskTitle, taskQuery, taskFrom, taskRows, taskDetailFrom, TASK_PAGE_SIZE, type Task, type TaskDetail } from './tasks.ts'
import { pageStep } from './paging.ts'

// Changing the project or applying/clearing a session unmounts this panel.
export default function Tasks({ project, token }: { project: string; token: string }) {
  const [rows, setRows] = useState<Task[]>([])
  const [selected, setSelected] = useState<Task | null>(null)
  const [title, setTitle] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [offset, setOffset] = useState(0)
  const [saved, setSaved] = useState<Task | null>(null)
  const [detail, setDetail] = useState<TaskDetail | null>(null)
  const [detailState, setDetailState] = useState<'idle' | 'loading' | 'error'>('idle')
  const [detailError, setDetailError] = useState('')
  const detailRequest = useRef(0)
  const detailTrigger = useRef<HTMLButtonElement | null>(null)
  const path = taskPath(project)

  async function request(url: string, method = 'GET', body?: object, signal?: AbortSignal) {
    let response: Response
    const uncertainWrite = () => new Error('ยืนยันผลบันทึกไม่ได้ — อาจบันทึกแล้ว กรุณาโหลดใหม่และตรวจรายการก่อนบันทึกซ้ำ')
    try { response = await fetch(url, {
      method, signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(15_000)]) : AbortSignal.timeout(15_000),
      headers: { ...bearerHeaders(token), ...(body ? { 'Content-Type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    }) } catch (e) {
      if (method !== 'GET') throw uncertainWrite()
      throw e
    }
    if (response.status >= 500 && method !== 'GET') throw uncertainWrite()
    if (!response.ok) throw new Error(response.status === 409
      ? 'ข้อมูลเปลี่ยนแล้ว — โหลดใหม่และเลือก task อีกครั้งก่อนแก้ไข'
      : `API ${response.status} — ตรวจสิทธิ์หรือ token แล้วลองใหม่`)
    try { return await response.json() }
    catch (e) {
      if (method !== 'GET') throw uncertainWrite()
      throw e
    }
  }
  async function readRows(signal?: AbortSignal, page = 0): Promise<Task[]> {
    const data = taskRows(await request(`${path}${taskQuery(page)}`, 'GET', undefined, signal), project)
    if (!data) throw new Error('invalid_task_response — โหลดใหม่หรือตรวจ API')
    return data
  }
  useEffect(() => {
    const controller = new AbortController()
    if (path) {
      setBusy(true)
      readRows(controller.signal)
        .then(data => { setRows(data); setLoaded(true) })
        .catch(() => { if (!controller.signal.aborted) setError('โหลด task ไม่ได้ — ตรวจ API และ token') })
        .finally(() => { if (!controller.signal.aborted) setBusy(false) })
    }
    return () => controller.abort()
    // Each mounted panel has an immutable project/token pair.
  }, [])

  async function refresh(page = offset) {
    if (!path) return
    detailRequest.current += 1
    setDetail(null)
    setDetailState('idle')
    setDetailError('')
    setBusy(true); setError(''); setSelected(null); setTitle(''); setRows([]); setLoaded(false)
    try { setRows(await readRows(undefined, page)); setOffset(page); setLoaded(true) }
    catch (e) { setError(e instanceof Error ? e.message : 'network_error') }
    finally { setBusy(false) }
  }
  async function save() {
    const clean = taskTitle(title)
    if (!path || !clean) return
    setBusy(true); setError(''); setSaved(null)
    try {
      const result = taskFrom(await request(selected ? `${path}/${selected.id}` : path, selected ? 'PATCH' : 'POST',
        selected ? { title: clean, version: selected.version } : { title: clean }), project)
      if (!result || (selected && result.id !== selected.id)) {
        throw new Error('ยืนยันผลบันทึกไม่ได้ — โหลดใหม่เพื่อตรวจข้อมูลก่อนลองบันทึกซ้ำ')
      }
      setSaved(result)
      await refresh(selected ? offset : 0)
    } catch (e) { setError(e instanceof Error ? e.message : 'network_error') }
    finally { setBusy(false) }
  }
  async function openDetail(taskId: string) {
    const requestId = ++detailRequest.current
    const selectedPath = taskPath(project, taskId)
    if (!selectedPath) return
    setDetail(null)
    setDetailState('loading')
    setDetailError('')
    try {
      const result = taskDetailFrom(await request(selectedPath), project, taskId)
      if (detailRequest.current !== requestId) return
      if (!result) throw new Error('invalid_task_detail_response')
      setDetail(result)
      setDetailState('idle')
    } catch (e) {
      if (detailRequest.current !== requestId) return
      setDetailState('error')
      setDetailError(e instanceof Error ? e.message : 'network_error')
    }
  }
  function closeDetail() {
    detailRequest.current += 1
    detailTrigger.current?.focus()
    setDetail(null)
    setDetailState('idle')
    setDetailError('')
  }
  return <article className="panel registry-panel" aria-label="Central tasks">
    <h3>Central tasks · No7 authority</h3>
    <p>ข้อมูลจาก API จริงของ environment นี้ · หน้าละ 50 รายการ · ไม่ใช่ worker queue</p>
    <button className="registry-button ghost" disabled={busy} onClick={() => void refresh()}>โหลด task ใหม่</button>
    {busy && <p role="status">กำลังโหลด task…</p>}
    {error && <p role="alert" className="registry-error">{error}</p>}
    {saved && <div role="status">
      <p>บันทึกแล้ว: {saved.title} · v{saved.version} · รายการอาจอยู่หน้าอื่น</p>
      <button className="registry-button ghost" disabled={busy} onClick={async () => {
        setBusy(true); setError('')
        try {
          const detail = taskFrom(await request(`${path}/${saved.id}`), project)
          if (!detail || detail.id !== saved.id) throw new Error('invalid_task_response')
          setSelected(detail); setTitle(detail.title)
        } catch (e) { setError(e instanceof Error ? e.message : 'network_error') }
        finally { setBusy(false) }
      }}>เปิด task ที่บันทึกแล้ว</button>
    </div>}
    {loaded && !rows.length && <p>ยังไม่มี task</p>}
    <div className="no7-board">{Array.from(new Set(rows.map(row => row.status))).map(status =>
      <section className="no7-lane" key={status}>
        <h4>{status} <span>{rows.filter(row => row.status === status).length}</span></h4>
        <ul>{rows.filter(row => row.status === status).map(task => <li key={task.id}>
      <button className="registry-button ghost" disabled={busy} onClick={event => { detailTrigger.current = event.currentTarget; void openDetail(task.id) }} aria-label={`รายละเอียด ${task.title}`}>รายละเอียด</button>
      <button className="registry-button ghost" disabled={busy} onClick={async () => {
        setBusy(true); setError('')
        try {
          const detail = taskFrom(await request(`${path}/${task.id}`), project)
          if (!detail || detail.id !== task.id) throw new Error('invalid_task_response — โหลดใหม่หรือตรวจ API')
          setSelected(detail); setTitle(detail.title)
        }
        catch (e) { setError(e instanceof Error ? e.message : 'network_error') }
        finally { setBusy(false) }
      }}>{task.title}</button> <small>v{task.version}</small>
    </li>)}</ul></section>)}</div>
    {detailState === 'loading' && <div className="registry-actions"><p role="status">กำลังโหลดรายละเอียด task…</p><button type="button" className="registry-button ghost" onClick={closeDetail}>ยกเลิกการโหลดรายละเอียด</button></div>}
    {detailState === 'error' && <p role="alert">โหลดรายละเอียด task ไม่ได้: {detailError}</p>}
    {detail && <section className="panel registry-panel" aria-label="รายละเอียด task" aria-live="polite">
      <div className="registry-actions"><h4>{detail.title}</h4><button type="button" className="registry-button ghost" onClick={closeDetail}>ปิดรายละเอียด</button></div>
      <dl className="registry-note">
        <dt>สถานะ</dt><dd>{detail.status}</dd>
        <dt>รุ่นข้อมูล</dt><dd>v{detail.version}</dd>
        <dt>สร้างเมื่อ</dt><dd>{new Date(detail.created_at).toLocaleString('th-TH')}</dd>
        <dt>สร้างโดย</dt><dd>{detail.created_by}</dd>
      </dl>
    </section>}
    {loaded && <div className="registry-actions">
      <span>หน้าที่ {Math.floor(offset / TASK_PAGE_SIZE) + 1} · {rows.length} รายการ</span>
      <button className="registry-button ghost" disabled={busy || pageStep(offset, rows.length, TASK_PAGE_SIZE, 'prev') === null}
        onClick={() => void refresh(Math.max(0, offset - TASK_PAGE_SIZE))}>task ก่อนหน้า</button>
      <button className="registry-button ghost" disabled={busy || pageStep(offset, rows.length, TASK_PAGE_SIZE, 'next') === null}
        onClick={() => void refresh(offset + TASK_PAGE_SIZE)}>task ถัดไป</button>
    </div>}
    <form className="registry-form" onSubmit={e => { e.preventDefault(); void save() }}>
      <label htmlFor="task-title">ชื่อ task {selected ? `(แก้ไข v${selected.version})` : '(สร้างใหม่)'}</label>
      <input id="task-title" className="registry-input" value={title} disabled={busy} onChange={e => setTitle(e.target.value)} required />
      <button className="registry-button" disabled={busy || !taskTitle(title)}>{selected ? 'บันทึกชื่อ task' : 'สร้าง task'}</button>
      {selected && <button type="button" className="registry-button ghost" disabled={busy} onClick={() => { setSelected(null); setTitle('') }}>ยกเลิกการแก้ไข</button>}
    </form>
  </article>
}