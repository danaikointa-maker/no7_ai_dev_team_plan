import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  formatMean,
  parseMetrics,
  parseSamples,
  slowestMeasuredBucket,
  type LatencySummary,
} from './metrics.ts'

const SCRAPE = `# HELP no7_http_requests_total Requests handled, by response status class.
# TYPE no7_http_requests_total counter
no7_http_requests_total{class="2xx"} 12
no7_http_requests_total{class="5xx"} 1
# HELP no7_auth_failures_total Authn/authz refusals by reason code.
# TYPE no7_auth_failures_total counter
no7_auth_failures_total{code="invalid_identity_token"} 4
no7_auth_failures_total{code="bearer_token_required"} 2
# TYPE no7_auth_failure_limiter gauge
no7_auth_failure_limiter{backend="redis"} 1
# HELP no7_http_request_duration_seconds Request handling time in seconds, by status class.
# TYPE no7_http_request_duration_seconds histogram
no7_http_request_duration_seconds_bucket{class="2xx",le="+Inf"} 12
no7_http_request_duration_seconds_bucket{class="2xx",le="0.05"} 10
no7_http_request_duration_seconds_bucket{class="2xx",le="0.005"} 6
no7_http_request_duration_seconds_sum{class="2xx"} 0.12
no7_http_request_duration_seconds_count{class="2xx"} 12
`

test('the four documented series are parsed without inventing anything', () => {
  const snapshot = parseMetrics(SCRAPE)

  assert.deepEqual(snapshot.requests, [
    { className: '2xx', count: 12 },
    { className: '5xx', count: 1 },
  ])
  assert.deepEqual(snapshot.refusals, [
    { code: 'bearer_token_required', count: 2 },
    { code: 'invalid_identity_token', count: 4 },
  ])
  assert.equal(snapshot.limiterBackend, 'redis')
  assert.equal(snapshot.latency.length, 1)
})

test('the histogram is sorted by bound and keeps +Inf last', () => {
  const [summary] = parseMetrics(SCRAPE).latency

  assert.deepEqual(
    summary.buckets.map((bucket) => bucket.le),
    ['0.005', '0.05', '+Inf'],
  )
  assert.equal(summary.count, 12)
  // 0.12 s over 12 requests = 10 ms, reported in milliseconds.
  assert.equal(summary.meanMs, 10)
})

test('an empty histogram reports an unknown mean instead of zero or NaN', () => {
  const [summary] = parseMetrics(
    'no7_http_request_duration_seconds_count{class="2xx"} 0\n' +
      'no7_http_request_duration_seconds_sum{class="2xx"} 0\n',
  ).latency

  assert.equal(summary.count, 0)
  assert.equal(summary.meanMs, null)
  assert.equal(formatMean(summary.meanMs), '—')
})

test('a scrape with none of our series yields empty results, never zeros', () => {
  const snapshot = parseMetrics('# TYPE something_else counter\nsomething_else 1\n')

  assert.deepEqual(snapshot, { requests: [], refusals: [], latency: [], limiterBackend: null })
})

test('comments, blanks and non-numeric values are skipped', () => {
  const samples = parseSamples(
    '# TYPE no7_http_requests_total counter\n\n' +
      'no7_http_requests_total{class="2xx"} 3\n' +
      'no7_http_requests_total{class="2xx"} not-a-number\n' +
      'no7_http_requests_total{class="2xx"}\n' +
      'no7_http_requests_total{class="2xx"} NaN\n' +
      'no7_http_requests_total{class="2xx"} Infinity\n',
  )

  assert.equal(samples.length, 1)
  assert.equal(samples[0].value, 3)
})

test('label values may contain escaped quotes and commas', () => {
  const samples = parseSamples(
    'no7_auth_failures_total{code="odd\\"code",note="a,b"} 1\n',
  )

  assert.deepEqual(samples[0].labels, { code: 'odd"code', note: 'a,b' })
})

test('classes are ordered the way an operator reads them, extras last', () => {
  const snapshot = parseMetrics(
    'no7_http_requests_total{class="other"} 1\n' +
      'no7_http_requests_total{class="5xx"} 2\n' +
      'no7_http_requests_total{class="2xx"} 3\n' +
      'no7_http_requests_total{class="9xx"} 4\n',
  )

  assert.deepEqual(
    snapshot.requests.map((entry) => entry.className),
    ['2xx', '5xx', 'other', '9xx'],
  )
})

test('the slowest measured bucket describes what was actually seen', () => {
  const summary: LatencySummary = {
    className: '2xx',
    count: 3,
    meanMs: 12,
    // Cumulative: everything up to 0.25 s holds all three samples, so 0.25 is the upper bound.
    buckets: [
      { le: '0.005', count: 0 },
      { le: '0.025', count: 2 },
      { le: '0.25', count: 3 },
      { le: '+Inf', count: 3 },
    ],
  }

  assert.equal(slowestMeasuredBucket(summary), '0.25')
  // Fast traffic: the first bucket is already full, so the panel says 5 ms, not "+Inf".
  assert.equal(
    slowestMeasuredBucket({
      ...summary,
      buckets: [
        { le: '0.005', count: 3 },
        { le: '0.25', count: 3 },
      ],
    }),
    '0.005',
  )
  // Something fell outside the ladder: say so instead of pretending it fits the last bucket.
  assert.equal(
    slowestMeasuredBucket({
      ...summary,
      buckets: [
        { le: '0.005', count: 1 },
        { le: '+Inf', count: 3 },
      ],
    }),
    '+Inf',
  )
  assert.equal(slowestMeasuredBucket({ ...summary, count: 0 }), null)
})

test('formatMean keeps one decimal place and never renders a fake number', () => {
  assert.equal(formatMean(0.44), '0.4 ms')
  assert.equal(formatMean(12.34), '12.3 ms')
  assert.equal(formatMean(456.7), '457 ms')
  assert.equal(formatMean(null), '—')
  assert.equal(formatMean(Number.NaN), '—')
})
