import assert from 'node:assert/strict'
import test from 'node:test'
import { effectiveMotionMode, motionDuration, motionStatus, readMotionMode } from './motion.ts'

test('motion preference accepts only the four supported modes', () => {
  for (const mode of ['full', 'balanced', 'reduced', 'off']) {
    assert.equal(readMotionMode(mode), mode)
  }
  for (const value of [null, '', 'fast', {}, 1]) {
    assert.equal(readMotionMode(value), 'balanced')
  }
})

test('system reduced-motion preference caps full and balanced modes', () => {
  assert.equal(effectiveMotionMode('full', true), 'reduced')
  assert.equal(effectiveMotionMode('balanced', true), 'reduced')
  assert.equal(effectiveMotionMode('reduced', false), 'reduced')
  assert.equal(effectiveMotionMode('off', false), 'off')
  assert.equal(effectiveMotionMode('full', false), 'full')
})

test('system motion status distinguishes the default from an explicit Off preference', () => {
  assert.equal(motionStatus('balanced', true), 'system-reduced')
  assert.equal(motionStatus('off', true), 'saved-off')
  assert.equal(motionStatus('balanced', false), null)
})

test('motion duration never enables animation when disabled or system-reduced', () => {
  assert.equal(motionDuration('full', false), 220)
  assert.equal(motionDuration('balanced', false), 140)
  assert.equal(motionDuration('reduced', false), 60)
  assert.equal(motionDuration('off', false), 0)
  assert.equal(motionDuration('full', true), 0)
})