import assert from 'node:assert/strict'
import { test } from 'node:test'

import { validate } from './request-validator.mjs'

const valid = '{"request_id":"123e4567-e89b-42d3-a456-426614174000","suite":"dashboard-smoke"}'

test('accepts a fixed suite and canonical UUID request id', () => {
  assert.equal(typeof validate, 'function', 'request validator must exist')
  assert.deepEqual(validate(valid), {
    request_id: '123e4567-e89b-42d3-a456-426614174000',
    suite: 'dashboard-smoke',
  })
})

test('rejects unknown or executable request fields', () => {
  assert.throws(() => validate('{"request_id":"123e4567-e89b-42d3-a456-426614174000","suite":"dashboard-smoke","command":"whoami"}'))
})

test('rejects unknown suite and path-like ids', () => {
  assert.throws(() => validate('{"request_id":"123e4567-e89b-42d3-a456-426614174000","suite":"../shell"}'))
  assert.throws(() => validate('{"request_id":"../output","suite":"dashboard-smoke"}'))
})

test('rejects malformed, oversized and duplicate-key inputs', () => {
  assert.throws(() => validate('{'))
  assert.throws(() => validate(' '.repeat(1025)))
  assert.throws(() => validate('{"request_id":"123e4567-e89b-42d3-a456-426614174000","suite":"dashboard-smoke","suite":"other"}'))
})

test('accepts only JSON whitespace around tokens', () => {
  assert.doesNotThrow(() => validate(` \t\r\n${valid}\n`))
  for (const whitespace of ['\u00a0', '\u000b', '\ufeff', '\u2028']) {
    assert.throws(() => validate(`${whitespace}${valid}`), /invalid_request/)
    assert.throws(() => validate(valid.replace(':', `:${whitespace}`)), /invalid_request/)
    assert.throws(() => validate(`${valid}${whitespace}`), /invalid_request/)
  }
})

test('enforces the 1024-byte limit at the boundary', () => {
  const exact = valid + ' '.repeat(1024 - Buffer.byteLength(valid))
  assert.equal(Buffer.byteLength(exact), 1024)
  assert.doesNotThrow(() => validate(exact))
  assert.throws(() => validate(`${exact} `), /invalid_request/)
})

test('rejects non-string input and JSON escapes', () => {
  for (const input of [null, undefined, 1, {}, Buffer.from(valid)]) {
    assert.throws(() => validate(input), /invalid_request/)
  }
  assert.throws(() => validate(valid.replace('dashboard-smoke', 'dashboard\\u002dsmoke')), /invalid_request/)
  assert.throws(() => validate(valid.replace('request_id', 'request\\u005fid')), /invalid_request/)
})

test('rejects invalid UUID version, variant, and uppercase characters', () => {
  for (const id of [
    '123e4567-e89b-12d3-a456-426614174000',
    '123e4567-e89b-42d3-7456-426614174000',
    '123E4567-e89b-42d3-a456-426614174000',
  ]) {
    assert.throws(() => validate(valid.replace('123e4567-e89b-42d3-a456-426614174000', id)), /invalid_request/)
  }
})

test('rejects reordered fields, trailing content and JSON-looking injected data', () => {
  for (const input of [
    '{"suite":"dashboard-smoke","request_id":"123e4567-e89b-42d3-a456-426614174000"}',
    `${valid}{}`,
    valid.replace('dashboard-smoke', 'dashboard-smoke;whoami'),
    valid.replace('dashboard-smoke', 'http://localhost/'),
  ]) {
    assert.throws(() => validate(input), /invalid_request/)
  }
})