// Pure parsing/query/presentation helpers for the P5.1 persisted local-control board. The API returns
// a bounded index of P4.1 checkpoint rows; it does not expose a worker/task runtime, a live activity
// feed, or a WebSocket. P5.2 may page or locally filter only those already-safe rows. Keeping that
// distinction in one place stops a malformed proxy response becoming a convincing-looking execution board.

export const LOCAL_CONTROL_BOARD_PAGE_SIZE = 25

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const RUNTIME_TASK_PATTERN = /^urt_[a-z0-9][a-z0-9_-]{2,61}$/
const RUN_PATTERN = /^ucr_[a-z0-9][a-z0-9_-]{2,61}$/
const EVENT_TYPES = [
  'control.run.opened',
  'control.review.recorded',
  'control.approval.requested',
  'control.approval.resolved',
  'control.run.closed',
] as const

export type LocalControlBoardStreamState = 'open' | 'closed'
type EventType = (typeof EVENT_TYPES)[number]

export type LocalControlBoardSnapshot = {
  runId: string
  runtimeTaskId: string
  snapshotSequence: number
  eventCount: number
  streamState: LocalControlBoardStreamState
  lastEventType: EventType
  lastOccurredAt: string
  updatedAt: string
}

export type LocalControlProjectBoard = {
  boardState: 'persisted_local_control_metadata_only'
  sourceState: 'local_control_run_snapshots'
  transportState: 'http_read_only'
  websocketState: 'not_available'
  liveProgressState: 'not_available'
  totalPersistedSnapshots: number
  limit: number
  offset: number
  snapshots: LocalControlBoardSnapshot[]
}

// The P5.2 filter deliberately stays in the browser and operates on one page that has already passed
// the strict parser. It never broadens the API query, fetches extra pages, or creates a task/lifecycle
// category from a stored `open` / `closed` marker.
export const LOCAL_CONTROL_BOARD_MAX_FILTER_QUERY_LENGTH = 80
export type LocalControlBoardStoredMarker = 'all' | LocalControlBoardStreamState
export type LocalControlBoardFilter = {
  query: string
  storedMarker: LocalControlBoardStoredMarker
}

export const LOCAL_CONTROL_BOARD_LANGUAGES = ['th', 'en'] as const
export type LocalControlBoardLanguage = (typeof LOCAL_CONTROL_BOARD_LANGUAGES)[number]

export type LocalControlBoardCopy = {
  heading: string
  readOnly: string
  selectProjectTitle: string
  selectProjectHelp: string
  loading: string
  readFailed: string
  projectNotVisible: string
  tokenRequired: string
  invalidResponse: string
  persistedSnapshots: string
  httpReadOnly: string
  liveProgressNotAvailable: string
  emptyFirstPage: string
  emptyFirstPageHelp: string
  emptyLaterPage: string
  emptyLaterPageHelp: string
  ofPersisted: string
  perPage: string
  noReturnedRows: string
  languageLabel: string
  languageThai: string
  languageEnglish: string
  filterLegend: string
  filterHelp: string
  queryLabel: string
  queryPlaceholder: string
  storedMarkerLabel: string
  allStoredMarkers: string
  openStoredMarker: string
  closedStoredMarker: string
  clearFilter: string
  noMatches: string
  showingPage: string
  previousPage: string
  nextPage: string
  pageBoundary: string
  tableRegion: string
  tableCaption: string
  run: string
  task: string
  storedMarker: string
  latestPersistedMetadata: string
  sequenceCount: string
  checkpointUtc: string
}

const LOCAL_CONTROL_BOARD_COPY: Record<LocalControlBoardLanguage, LocalControlBoardCopy> = {
  th: {
    heading: 'บอร์ด checkpoint ที่ persist แล้ว',
    readOnly: 'P5.2 · อ่านอย่างเดียว',
    selectProjectTitle: 'ยังไม่ได้เลือกโปรเจกต์',
    selectProjectHelp: 'กด Checkpoints ในแผง Projects เพื่ออ่าน checkpoint P4.1 ที่ persist แล้วเท่านั้น',
    loading: 'กำลังอ่าน persisted checkpoint page…',
    readFailed: 'อ่าน persisted control board ไม่ได้:',
    projectNotVisible: 'token นี้ไม่เห็นโปรเจกต์นี้',
    tokenRequired: 'ต้องใส่ token ก่อน',
    invalidResponse: 'response ไม่ตรง safe persisted-only contract',
    persistedSnapshots: 'PERSISTED SNAPSHOTS',
    httpReadOnly: 'HTTP READ ONLY',
    liveProgressNotAvailable: 'LIVE PROGRESS · NOT AVAILABLE',
    emptyFirstPage: 'ยังไม่มี persisted checkpoint',
    emptyFirstPageHelp: 'API ตอบว่าไม่มี P4.1 snapshot ใน project นี้; ไม่ได้หมายความว่า worker idle หรือไม่มีงาน',
    emptyLaterPage: 'ไม่มี checkpoint ในหน้านี้',
    emptyLaterPageHelp: 'หน้านี้เป็นผลการอ่านแบบ bounded; ไม่ได้บอกสถานะ worker, task หรือ live activity',
    ofPersisted: 'จากรายการที่ persist แล้ว',
    perPage: 'รายการต่อหน้า',
    noReturnedRows: 'ไม่มีแถวที่ API คืนมาในหน้านี้',
    languageLabel: 'ภาษาแผงนี้',
    languageThai: 'ไทย',
    languageEnglish: 'English',
    filterLegend: 'กรองเฉพาะหน้าที่ดาวน์โหลดแล้ว',
    filterHelp: 'ค้นหาและ marker นี้ทำงานกับ checkpoint ในหน้าปัจจุบันเท่านั้น ไม่ส่งตัวกรองไปยัง API',
    queryLabel: 'ค้นหาในหน้านี้',
    queryPlaceholder: 'run, task, event หรือ stored marker',
    storedMarkerLabel: 'Stored marker',
    allStoredMarkers: 'ทุก stored marker',
    openStoredMarker: 'OPEN marker เท่านั้น',
    closedStoredMarker: 'CLOSED marker เท่านั้น',
    clearFilter: 'ล้างตัวกรอง',
    noMatches: 'ไม่มี checkpoint ในหน้าที่ดาวน์โหลดแล้วตรงกับตัวกรองนี้',
    showingPage: 'แสดงหน้า checkpoint ที่ persist แล้ว',
    previousPage: '25 ก่อนหน้า',
    nextPage: '25 ถัดไป',
    pageBoundary: 'เปลี่ยนหน้าด้วยการกดปุ่มเท่านั้น: แต่ละครั้งเป็น HTTP read แบบ bounded ใหม่ ไม่ใช่ polling, stream หรือสถานะงานสด',
    tableRegion: 'ตาราง checkpoint ที่ persist แล้ว',
    tableCaption: 'ข้อมูลในตารางเป็น metadata ที่ persist แล้ว ไม่ใช่สถานะ runtime',
    run: 'Run',
    task: 'Task',
    storedMarker: 'Stored marker',
    latestPersistedMetadata: 'Latest persisted metadata',
    sequenceCount: 'Seq / count',
    checkpointUtc: 'Checkpoint UTC',
  },
  en: {
    heading: 'Persisted control board',
    readOnly: 'P5.2 · READ ONLY',
    selectProjectTitle: 'No project selected',
    selectProjectHelp: 'Select Checkpoints in the Projects panel to read persisted P4.1 checkpoints only.',
    loading: 'Reading persisted checkpoint page…',
    readFailed: 'Could not read persisted control board:',
    projectNotVisible: 'this token cannot see this project',
    tokenRequired: 'a token is required first',
    invalidResponse: 'response does not match the safe persisted-only contract',
    persistedSnapshots: 'PERSISTED SNAPSHOTS',
    httpReadOnly: 'HTTP READ ONLY',
    liveProgressNotAvailable: 'LIVE PROGRESS · NOT AVAILABLE',
    emptyFirstPage: 'No persisted checkpoint',
    emptyFirstPageHelp: 'The API reports no P4.1 snapshot in this project; it does not mean a worker is idle or there is no work.',
    emptyLaterPage: 'No checkpoint in this page',
    emptyLaterPageHelp: 'This is a bounded read result; it does not report worker, task, or live activity state.',
    ofPersisted: 'of persisted entries',
    perPage: 'per page',
    noReturnedRows: 'the API returned no rows in this page',
    languageLabel: 'Panel language',
    languageThai: 'Thai',
    languageEnglish: 'English',
    filterLegend: 'Filter this downloaded page only',
    filterHelp: 'Search and marker filters apply only to checkpoints already in this page; they are not sent to the API.',
    queryLabel: 'Search this page',
    queryPlaceholder: 'run, task, event, or stored marker',
    storedMarkerLabel: 'Stored marker',
    allStoredMarkers: 'All stored markers',
    openStoredMarker: 'OPEN marker only',
    closedStoredMarker: 'CLOSED marker only',
    clearFilter: 'Clear filters',
    noMatches: 'No checkpoint in the downloaded page matches these filters.',
    showingPage: 'Showing persisted checkpoint page',
    previousPage: 'Previous 25',
    nextPage: 'Next 25',
    pageBoundary: 'Pages change only when selected: every click is a new bounded HTTP read, not polling, a stream, or live task state.',
    tableRegion: 'Persisted checkpoint table',
    tableCaption: 'Table values are persisted metadata, not runtime state.',
    run: 'Run',
    task: 'Task',
    storedMarker: 'Stored marker',
    latestPersistedMetadata: 'Latest persisted metadata',
    sequenceCount: 'Seq / count',
    checkpointUtc: 'Checkpoint UTC',
  },
}

export function localControlBoardLanguage(value: string): LocalControlBoardLanguage {
  return value === 'en' ? 'en' : 'th'
}

export function localControlBoardCopy(language: LocalControlBoardLanguage): LocalControlBoardCopy {
  return LOCAL_CONTROL_BOARD_COPY[language]
}

export function localControlBoardFilter(input: Partial<LocalControlBoardFilter> = {}): LocalControlBoardFilter {
  const query = typeof input.query === 'string'
    ? input.query.trim().slice(0, LOCAL_CONTROL_BOARD_MAX_FILTER_QUERY_LENGTH).toLowerCase()
    : ''
  const storedMarker = input.storedMarker
  return {
    query,
    storedMarker: storedMarker === 'open' || storedMarker === 'closed' ? storedMarker : 'all',
  }
}

export function localControlBoardVisibleSnapshots(
  snapshots: readonly LocalControlBoardSnapshot[],
  input: Partial<LocalControlBoardFilter> = {},
): LocalControlBoardSnapshot[] {
  const filter = localControlBoardFilter(input)
  return snapshots.filter((snapshot) => {
    if (filter.storedMarker !== 'all' && snapshot.streamState !== filter.storedMarker) return false
    if (!filter.query) return true
    // These are all safe parsed display fields. In particular, do not add raw event payload, actor,
    // opaque task document, approval decision, worker data, or a hidden API field to this local search.
    return [snapshot.runId, snapshot.runtimeTaskId, snapshot.streamState, snapshot.lastEventType]
      .some((value) => value.toLowerCase().includes(filter.query))
  })
}

function text(value: unknown): string | null {
  return typeof value === 'string' && value.length > 0 ? value : null
}

function nonNegativeInteger(value: unknown): number | null {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0 ? value : null
}

function timeText(value: unknown): string | null {
  const candidate = text(value)
  return candidate !== null && !Number.isNaN(Date.parse(candidate)) ? candidate : null
}

function snapshotFrom(value: unknown): LocalControlBoardSnapshot | null {
  if (!value || typeof value !== 'object') return null
  const candidate = value as Record<string, unknown>
  const runId = text(candidate.run_id)
  const runtimeTaskId = text(candidate.runtime_task_id)
  const snapshotSequence = nonNegativeInteger(candidate.snapshot_sequence)
  const eventCount = nonNegativeInteger(candidate.event_count)
  const lastOccurredAt = timeText(candidate.last_occurred_at)
  const updatedAt = timeText(candidate.updated_at)
  const streamState = candidate.stream_state
  const lastEventType = candidate.last_event_type

  // The server-generated checkpoint has contiguous count and sequence. Its explicit fixed runtime
  // states are a safety assertion, not an execution status inferred by this page.
  if (
    runId === null ||
    !RUN_PATTERN.test(runId) ||
    runtimeTaskId === null ||
    !RUNTIME_TASK_PATTERN.test(runtimeTaskId) ||
    snapshotSequence === null ||
    eventCount === null ||
    eventCount !== snapshotSequence + 1 ||
    candidate.snapshot_version !== 1 ||
    candidate.snapshot_state !== 'metadata_only_non_authoritative' ||
    lastOccurredAt === null ||
    updatedAt === null ||
    (streamState !== 'open' && streamState !== 'closed') ||
    typeof lastEventType !== 'string' ||
    !(EVENT_TYPES as readonly string[]).includes(lastEventType) ||
    candidate.runtime_authorization_state !== 'not_authorized' ||
    candidate.runtime_task_persistence_state !== 'unchanged' ||
    candidate.persisted_runtime_task_state !== 'registered_not_enqueued' ||
    candidate.queue_admission_state !== 'not_admitted' ||
    candidate.queue_state !== 'not_created' ||
    candidate.worker_assignment_state !== 'not_created' ||
    candidate.worker_runtime_state !== 'disabled' ||
    candidate.execution_state !== 'disabled' ||
    candidate.source_access_state !== 'not_granted' ||
    candidate.quota_reservation_state !== 'not_reserved' ||
    candidate.budget_allocation_state !== 'not_allocated' ||
    candidate.external_dispatch_state !== 'disabled'
  ) {
    return null
  }

  return {
    runId,
    runtimeTaskId,
    snapshotSequence,
    eventCount,
    streamState,
    lastEventType: lastEventType as EventType,
    lastOccurredAt,
    updatedAt,
  }
}

// A malformed response is `null`, deliberately different from a valid board that contains no persisted
// checkpoint rows. All retained values have been checked above; no unmodelled server field reaches JSX.
export function localControlProjectBoardFrom(body: unknown): LocalControlProjectBoard | null {
  if (!body || typeof body !== 'object') return null
  const candidate = body as Record<string, unknown>
  const totalPersistedSnapshots = nonNegativeInteger(candidate.total_persisted_snapshots)
  const limit = nonNegativeInteger(candidate.limit)
  const offset = nonNegativeInteger(candidate.offset)
  if (
    candidate.board_state !== 'persisted_local_control_metadata_only' ||
    candidate.source_state !== 'local_control_run_snapshots' ||
    candidate.transport_state !== 'http_read_only' ||
    candidate.websocket_state !== 'not_available' ||
    candidate.live_progress_state !== 'not_available' ||
    totalPersistedSnapshots === null ||
    limit === null ||
    limit < 1 ||
    limit > 200 ||
    offset === null ||
    !Array.isArray(candidate.snapshots) ||
    candidate.snapshots.length > limit
  ) {
    return null
  }

  const snapshots: LocalControlBoardSnapshot[] = []
  for (const rawSnapshot of candidate.snapshots) {
    const snapshot = snapshotFrom(rawSnapshot)
    if (snapshot === null) return null
    snapshots.push(snapshot)
  }
  return {
    boardState: 'persisted_local_control_metadata_only',
    sourceState: 'local_control_run_snapshots',
    transportState: 'http_read_only',
    websocketState: 'not_available',
    liveProgressState: 'not_available',
    totalPersistedSnapshots,
    limit,
    offset,
    snapshots,
  }
}

// An offset only comes from the current parsed page or a direct project selection, but it is normalised
// again at the browser boundary. A negative, fractional or non-finite caller mistake can therefore never
// become a query the API has to reject.
export function localControlBoardOffset(value: number = 0): number {
  if (!Number.isFinite(value)) return 0
  const offset = Math.trunc(value)
  return Number.isSafeInteger(offset) ? Math.max(0, offset) : 0
}

export type LocalControlBoardPageDirection = 'next' | 'prev'

// The API returns an authoritative scoped total with each bounded page, so the UI can disable "next"
// precisely rather than probing an empty page. Each click remains a new HTTP observation: a concurrent
// append can legitimately alter a later page, and no cursor/live-consistency promise is fabricated.
export function localControlBoardPageStep(
  board: Pick<LocalControlProjectBoard, 'offset' | 'limit' | 'snapshots' | 'totalPersistedSnapshots'>,
  direction: LocalControlBoardPageDirection,
): number | null {
  const offset = localControlBoardOffset(board.offset)
  const limit = Number.isFinite(board.limit) ? Math.min(200, Math.max(1, Math.trunc(board.limit))) : 1
  const total = nonNegativeInteger(board.totalPersistedSnapshots) ?? 0
  if (direction === 'prev') return offset === 0 ? null : Math.max(0, offset - limit)
  if (board.snapshots.length === 0 || offset + board.snapshots.length >= total) return null
  return offset + limit
}

// Project IDs come from the scoped Projects API but are checked again before becoming a browser path.
// P5.2 keeps the P5.1 server page size fixed and varies only a bounded offset; the user never supplies
// a raw URL, a task/run id, a lifecycle filter, or an unbounded size.
export function localControlProjectBoardPath(projectId: string, requestedOffset: number = 0): string | null {
  if (!UUID_PATTERN.test(projectId)) return null
  const offset = localControlBoardOffset(requestedOffset)
  const params = new URLSearchParams({ limit: String(LOCAL_CONTROL_BOARD_PAGE_SIZE) })
  if (offset > 0) params.set('offset', String(offset))
  return `/api/v1/projects/${projectId}/control-events/board?${params.toString()}`
}

// A timestamp is an observed checkpoint/event time, never a live clock. Invalid input becomes a dash so
// a malformed response cannot unmount the read-only panel.
export function localControlBoardTime(value: string): string {
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return '—'
  const iso = parsed.toISOString()
  return `${iso.slice(0, 10)} ${iso.slice(11, 16)}`
}
