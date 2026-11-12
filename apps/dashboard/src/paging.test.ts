import assert from 'node:assert/strict'
import { test } from 'node:test'

import { pageStep } from './paging.ts'

test('a short page is the last page', () => {
  assert.equal(pageStep(0, 20, 20, 'next'), 20)
  assert.equal(pageStep(0, 19, 20, 'next'), null)
  assert.equal(pageStep(0, 0, 20, 'next'), null)
})

test('a full page may have a successor', () => {
  assert.equal(pageStep(20, 20, 20, 'next'), 40)
  assert.equal(pageStep(100, 100, 100, 'next'), 200)
})

test('going back stops at the first page instead of going negative', () => {
  assert.equal(pageStep(0, 20, 20, 'prev'), null)
  assert.equal(pageStep(20, 20, 20, 'prev'), 0)
  assert.equal(pageStep(40, 7, 20, 'prev'), 20)
  // An offset that was never a whole step still returns to the start.
  assert.equal(pageStep(5, 20, 20, 'prev'), 0)
})

test('a caller that passes nonsense cannot produce a negative offset', () => {
  assert.equal(pageStep(-20, 20, 20, 'next'), 20)
  assert.equal(pageStep(Number.NaN, 20, 20, 'next'), 20)
  assert.equal(pageStep(20, Number.NaN, 20, 'next'), null)
  // A size of zero or NaN is floored to one, so the step still moves forward by exactly one row.
  assert.equal(pageStep(0, 20, 0, 'next'), 1)
  assert.equal(pageStep(20, 20, Number.NaN, 'prev'), 19)
})

test('the size is floored at one so a step always moves', () => {
  assert.equal(pageStep(0, 1, 1, 'next'), 1)
  assert.equal(pageStep(3, 1, 1, 'prev'), 2)
  assert.equal(pageStep(0, 0, 1, 'next'), null)
})
