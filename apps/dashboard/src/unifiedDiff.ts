export type DiffLineKind = 'file' | 'hunk' | 'added' | 'removed' | 'context'

/** Classify unified-diff syntax for safe, readable rendering without interpreting HTML. */
export function classifyUnifiedDiffLine(line: string): DiffLineKind {
  if (line.startsWith('diff --git ') || line.startsWith('index ')
    || line.startsWith('--- ') || line.startsWith('+++ ')) return 'file'
  if (line.startsWith('@@')) return 'hunk'
  if (line.startsWith('+')) return 'added'
  if (line.startsWith('-')) return 'removed'
  return 'context'
}
