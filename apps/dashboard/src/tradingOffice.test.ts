import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  GOLD_AGENTS, SYNTHETIC_OBSERVED_AT, SYNTHETIC_OFFICE_EVENTS,
  SYNTHETIC_SCOPE, projectOffice,
} from './tradingOffice.ts'

const base = SYNTHETIC_OFFICE_EVENTS[0]

test('no event means all agents offline; no execution claim', () => {
  const cards = projectOffice([], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT)
  assert.equal(cards.length, GOLD_AGENTS.length)
  assert.ok(cards.every((item) => item.status === 'offline' && item.freshness === 'no_events'))
  assert.ok(cards.every((item) => item.event === null))
})

test('synthetic event replay produces exactly the explicit fixture states', () => {
  const cards = projectOffice(SYNTHETIC_OFFICE_EVENTS, SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT)
  assert.equal(cards[0].status, 'completed')
  assert.equal(cards[1].status, 'analyzing')
  assert.equal(cards[3].status, 'review_required')
  assert.equal(cards[2].status, 'offline')
  assert.equal(cards[1].event?.source_snapshot_id, 'synthetic-snapshot-002')
})

test('cross-tenant payload cannot appear in another workspace', () => {
  assert.throws(
    () => projectOffice([{ ...base, tenant_id: 'other' }], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT),
    /office_scope_mismatch/,
  )
})

test('missing workspace identity refuses projection', () => {
  assert.throws(
    () => projectOffice([], { ...SYNTHETIC_SCOPE, project_id: '' }, SYNTHETIC_OBSERVED_AT),
    /office_scope_missing/,
  )
})

test('untrusted order payload or fake agent cannot become visual evidence', () => {
  assert.throws(
    () => projectOffice([{ ...base, order: { side: 'BUY' } }], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT),
    /office_event_invalid/,
  )
  assert.throws(
    () => projectOffice([{ ...base, agent_id: 'broker_executor' }], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT),
    /office_event_invalid/,
  )
})

test('tampered event type and schema version fail closed', () => {
  assert.throws(
    () => projectOffice([{ ...base, event_type: 'trading.order.execute' }], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT),
    /office_event_invalid/,
  )
  assert.throws(
    () => projectOffice([{ ...base, schema_version: 2 }], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT),
    /office_event_invalid/,
  )
})

test('future events, missing timezone, and invalid date are rejected', () => {
  for (const occurred_at of ['2026-11-17T08:30:01Z', '2026-11-17T08:27:00', 'invalid']) {
    assert.throws(
      () => projectOffice([{ ...base, occurred_at }], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT),
      /office_event_(from_future|invalid)/,
    )
  }
})

test('exact duplicate is idempotent but conflicts are rejected', () => {
  assert.equal(
    projectOffice([base, { ...base }], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT)[0].status,
    'completed',
  )
  assert.throws(
    () => projectOffice([base, { ...base, status: 'failed' }], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT),
    /office_event_conflict/,
  )
})

test('agent run progress must use strictly increasing sequence and time', () => {
  const duplicated = { ...base, event_id: '73d84d71-3e85-45cd-83b5-28b18b8d6e58' }
  assert.throws(
    () => projectOffice([base, duplicated], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT),
    /office_event_sequence_invalid/,
  )
  const backdated = {
    ...duplicated, seq: 1, occurred_at: '2026-11-17T08:24:00Z',
  }
  assert.throws(
    () => projectOffice([base, backdated], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT),
    /office_event_sequence_invalid/,
  )
})

test('old event remains visible and marked stale', () => {
  const cards = projectOffice(
    [base], SYNTHETIC_SCOPE, '2026-11-17T10:00:00Z', 900,
  )
  assert.equal(cards[0].status, 'completed')
  assert.equal(cards[0].freshness, 'stale')
})

test('reject invalid observation settings and oversized event batches', () => {
  assert.throws(() => projectOffice([], SYNTHETIC_SCOPE, 'invalid'), /office_projection_invalid/)
  assert.throws(() => projectOffice([], SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT, 0), /office_projection_invalid/)
  assert.throws(
    () => projectOffice(Array(10001).fill(base), SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT),
    /office_projection_invalid/,
  )
})
