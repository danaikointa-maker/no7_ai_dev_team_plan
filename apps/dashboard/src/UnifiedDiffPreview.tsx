import { classifyUnifiedDiffLine } from './unifiedDiff.ts'

export default function UnifiedDiffPreview({ text }: { text: string }) {
  const lines = text.split('\n')
  if (lines.at(-1) === '') lines.pop()
  return <pre className="unified-diff" aria-label="Patch unified diff"><code>
    {lines.map((line, index) => <span key={index} className={`diff-line diff-${classifyUnifiedDiffLine(line)}`}>
      <span className="diff-number" aria-hidden="true">{index + 1}</span>{line || ' '}
    </span>)}
  </code></pre>
}
