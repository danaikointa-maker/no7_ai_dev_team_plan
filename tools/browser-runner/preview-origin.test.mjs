import assert from 'node:assert/strict'
import { test } from 'node:test'
import { previewOrigin } from './preview-origin.mjs'

test('targets a single explicit loopback gateway port', () => {
  assert.equal(previewOrigin(), 'http://127.0.0.1:8082')
  assert.equal(previewOrigin('18082'), 'http://127.0.0.1:18082')
  for (const value of ['0', '65536', '8082/path', '8e3', 'https://example.com']) {
    assert.throws(() => previewOrigin(value), /NO7_PREVIEW_PORT/)
  }
})