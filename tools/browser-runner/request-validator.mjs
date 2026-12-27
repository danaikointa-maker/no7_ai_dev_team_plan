// Offline syntax validation only: does not authenticate, deduplicate or run suites.
// The deliberately narrow wire format disallows JSON escapes and duplicate keys.
const REQUEST = /^[ \t\r\n]*\{[ \t\r\n]*"request_id"[ \t\r\n]*:[ \t\r\n]*"([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})"[ \t\r\n]*,[ \t\r\n]*"suite"[ \t\r\n]*:[ \t\r\n]*"(dashboard-smoke)"[ \t\r\n]*\}[ \t\r\n]*$/

export function validate(input) {
  if (typeof input !== 'string' || Buffer.byteLength(input, 'utf8') > 1024) {
    throw new Error('invalid_request')
  }
  const match = REQUEST.exec(input)
  if (!match) throw new Error('invalid_request')
  return { request_id: match[1], suite: match[2] }
}