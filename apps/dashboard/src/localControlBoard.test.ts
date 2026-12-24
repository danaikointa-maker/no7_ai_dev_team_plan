import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  LOCAL_CONTROL_BOARD_MAX_FILTER_QUERY_LENGTH,
  LOCAL_CONTROL_BOARD_PAGE_SIZE,
  localControlBoardCopy,
  localControlBoardFilter,
  localControlBoardLanguage,
  localControlBoardOffset,
  localControlBoardPageStep,
  localControlBoardTime,
  localControlBoardVisibleSnapshots,
  localControlProjectBoardFrom,
  localControlProjectBoardPath,
} from './localControlBoard.ts'

const PROJECT_ID = '11111111-2222-4333-8444-555555555555'

function snapshot(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    id: 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee',
    snapshot_version: 1,
    snapshot_state: 'metadata_only_non_authoritative',
    runtime_task_id: 'urt_board-42',
    run_id: 'ucr_board-42',
    snapshot_sequence: 1,
    snapshot_event_id: 'bbbbbbbb-cccc-4ddd-8eee-ffffffffffff',
    event_count: 2,
    stream_state: 'open',
    last_event_type: 'control.review.recorded',
    last_occurred_at: '2026-12-02T00:01:00Z',
    snapshot_sha256: 'a'.repeat(64),
    runtime_authorization_state: 'not_authorized',
    runtime_task_persistence_state: 'unchanged',
    persisted_runtime_task_state: 'registered_not_enqueued',
    queue_admission_state: 'not_admitted',
    queue_state: 'not_created',
    worker_assignment_state: 'not_created',
    worker_runtime_state: 'disabled',
    execution_state: 'disabled',
    source_access_state: 'not_granted',
    quota_reservation_state: 'not_reserved',
    budget_allocation_state: 'not_allocated',
    external_dispatch_state: 'disabled',
    created_at: '2026-12-02T00:00:00Z',
    updated_at: '2026-12-02T00:01:01Z',
    ...overrides,
  }
}

function board(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    board_state: 'persisted_local_control_metadata_only',
    source_state: 'local_control_run_snapshots',
    transport_state: 'http_read_only',
    websocket_state: 'not_available',
    live_progress_state: 'not_available',
    total_persisted_snapshots: 1,
    limit: LOCAL_CONTROL_BOARD_PAGE_SIZE,
    offset: 0,
    snapshots: [snapshot()],
    ...overrides,
  }
}

test('the P5.1 parser retains only the safe persisted snapshot display fields', () => {
  const parsed = localControlProjectBoardFrom(
    board({
      snapshots: [
        snapshot({
          payload: { command: 'must never reach JSX' },
          recorded_by: 'cccccccc-dddd-4eee-8fff-000000000000',
          document: { source: 'must never reach JSX' },
        }),
      ],
    }),
  )

  assert.deepEqual(parsed, {
    boardState: 'persisted_local_control_metadata_only',
    sourceState: 'local_control_run_snapshots',
    transportState: 'http_read_only',
    websocketState: 'not_available',
    liveProgressState: 'not_available',
    totalPersistedSnapshots: 1,
    limit: LOCAL_CONTROL_BOARD_PAGE_SIZE,
    offset: 0,
    snapshots: [
      {
        runId: 'ucr_board-42',
        runtimeTaskId: 'urt_board-42',
        snapshotSequence: 1,
        eventCount: 2,
        streamState: 'open',
        lastEventType: 'control.review.recorded',
        lastOccurredAt: '2026-12-02T00:01:00Z',
        updatedAt: '2026-12-02T00:01:01Z',
      },
    ],
  })
  assert.ok(!JSON.stringify(parsed).includes('must never reach JSX'))
})

test('a valid empty persisted board is distinct from an invalid or unavailable response', () => {
  const empty = localControlProjectBoardFrom(
    board({ total_persisted_snapshots: 0, snapshots: [] }),
  )

  assert.deepEqual(empty?.snapshots, [])
  assert.equal(empty?.totalPersistedSnapshots, 0)
  assert.equal(localControlProjectBoardFrom(null), null)
  assert.equal(localControlProjectBoardFrom({ detail: 'project_not_found' }), null)
  assert.equal(localControlProjectBoardFrom(board({ snapshots: 'not an array' })), null)
})

test('the parser rejects a checkpoint that would imply an enabled or inconsistent runtime', () => {
  assert.equal(localControlProjectBoardFrom(board({ snapshots: [snapshot({ execution_state: 'running' })] })), null)
  assert.equal(localControlProjectBoardFrom(board({ snapshots: [snapshot({ event_count: 3 })] })), null)
  assert.equal(
    localControlProjectBoardFrom(board({ live_progress_state: 'available' })),
    null,
  )
})

test('the board path accepts only a project UUID and emits one fixed bounded page offset', () => {
  const base = `/api/v1/projects/${PROJECT_ID}/control-events/board?limit=${LOCAL_CONTROL_BOARD_PAGE_SIZE}`
  assert.equal(localControlProjectBoardPath(PROJECT_ID), base)
  assert.equal(localControlProjectBoardPath(PROJECT_ID, 25), `${base}&offset=25`)
  // Fractions are stable page offsets; invalid/negative values cannot reach the API as a bad query.
  assert.equal(localControlProjectBoardPath(PROJECT_ID, 25.8), `${base}&offset=25`)
  assert.equal(localControlProjectBoardPath(PROJECT_ID, -25), base)
  assert.equal(localControlProjectBoardPath(PROJECT_ID, Number.NaN), base)
  for (const unsafe of ['', 'not-a-uuid', '../other-project', `${PROJECT_ID}/../../audit`]) {
    assert.equal(localControlProjectBoardPath(unsafe), null, unsafe)
  }
})

test('board paging uses the persisted total and never probes past the last known page', () => {
  const first = localControlProjectBoardFrom(
    board({ total_persisted_snapshots: 51, snapshots: Array.from({ length: 25 }, () => snapshot()) }),
  )
  assert.ok(first)
  assert.equal(localControlBoardPageStep(first, 'prev'), null)
  assert.equal(localControlBoardPageStep(first, 'next'), 25)

  const middle = { ...first, offset: 25 }
  assert.equal(localControlBoardPageStep(middle, 'prev'), 0)
  assert.equal(localControlBoardPageStep(middle, 'next'), 50)

  const last = { ...first, offset: 50, snapshots: [first.snapshots[0]] }
  assert.equal(localControlBoardPageStep(last, 'prev'), 25)
  assert.equal(localControlBoardPageStep(last, 'next'), null)
})

test('paging and normalisation remain bounded even if a caller bypasses the parsed response', () => {
  assert.equal(localControlBoardOffset(-1), 0)
  assert.equal(localControlBoardOffset(12.9), 12)
  assert.equal(localControlBoardOffset(Number.NaN), 0)
  assert.equal(localControlBoardOffset(Number.MAX_VALUE), 0)
  assert.equal(
    localControlBoardPageStep(
      { offset: Number.NaN, limit: Number.NaN, snapshots: [], totalPersistedSnapshots: 2 },
      'next',
    ),
    null,
  )
})

test('P5.2 filters only safe snapshots that are already in the downloaded page', () => {
  const parsed = localControlProjectBoardFrom(
    board({
      total_persisted_snapshots: 2,
      snapshots: [
        snapshot({ payload: { private_note: 'must not be searchable' } }),
        snapshot({
          run_id: 'ucr_closed-42',
          runtime_task_id: 'urt_closed-42',
          stream_state: 'closed',
          last_event_type: 'control.run.closed',
        }),
      ],
    }),
  )
  assert.ok(parsed)

  assert.deepEqual(
    localControlBoardVisibleSnapshots(parsed.snapshots, { storedMarker: 'closed' }).map((item) => item.runId),
    ['ucr_closed-42'],
  )
  assert.deepEqual(
    localControlBoardVisibleSnapshots(parsed.snapshots, { query: 'CLOSED-42' }).map((item) => item.runtimeTaskId),
    ['urt_closed-42'],
  )
  assert.equal(localControlBoardVisibleSnapshots(parsed.snapshots, { query: 'must not be searchable' }).length, 0)
  assert.deepEqual(localControlBoardFilter({ query: `  ${'x'.repeat(100)}  ` }), {
    query: 'x'.repeat(LOCAL_CONTROL_BOARD_MAX_FILTER_QUERY_LENGTH),
    storedMarker: 'all',
  })
})

test('P5.2 exposes a bounded Thai and English panel-language fixture', () => {
  assert.equal(localControlBoardLanguage('en'), 'en')
  assert.equal(localControlBoardLanguage('unexpected'), 'th')
  assert.equal(localControlBoardCopy('th').nextPage, '25 ถัดไป')
  assert.equal(localControlBoardCopy('en').nextPage, 'Next 25')
  for (const language of ['th', 'en'] as const) {
    assert.ok(Object.values(localControlBoardCopy(language)).every((value) => value.length > 0), language)
  }
})

test('checkpoint timestamps are formatted safely and are never treated as a live clock', () => {
  assert.equal(localControlBoardTime('2026-12-02T23:30:00-05:00'), '2026-12-03 04:30')
  assert.equal(localControlBoardTime('not-a-time'), '—')
})
