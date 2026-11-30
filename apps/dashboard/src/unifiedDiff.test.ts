import assert from 'node:assert/strict'
import test from 'node:test'
import { classifyUnifiedDiffLine } from './unifiedDiff.ts'

test('classifies unified diff file headers before add/delete prefixes', () => {
  assert.equal(classifyUnifiedDiffLine('diff --git a/a.py b/a.py'), 'file')
  assert.equal(classifyUnifiedDiffLine('--- a/a.py'), 'file')
  assert.equal(classifyUnifiedDiffLine('+++ b/a.py'), 'file')
  assert.equal(classifyUnifiedDiffLine('index 123..456 100644'), 'file')
})

test('classifies hunks, changes and context without interpreting content', () => {
  assert.equal(classifyUnifiedDiffLine('@@ -1,2 +1,3 @@'), 'hunk')
  assert.equal(classifyUnifiedDiffLine('+<script>alert(1)</script>'), 'added')
  assert.equal(classifyUnifiedDiffLine('-old line'), 'removed')
  assert.equal(classifyUnifiedDiffLine(' unchanged'), 'context')
  assert.equal(classifyUnifiedDiffLine('\\ No newline at end of file'), 'context')
})
