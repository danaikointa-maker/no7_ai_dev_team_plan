// Pure parsing for the `/metrics` panel: no React, no DOM, so `node --test` can pin every rule.
//
// The scrape is plain Prometheus text. This module reads only the four series this build emits and
// refuses to invent a value: a malformed line is skipped, a missing series is absent (not zero), and
// a histogram with `_count 0` reports `meanMs: null` instead of `NaN`.

export const REQUESTS_METRIC = 'no7_http_requests_total'
export const AUTH_FAILURES_METRIC = 'no7_auth_failures_total'
export const LIMITER_METRIC = 'no7_auth_failure_limiter'
export const LATENCY_METRIC = 'no7_http_request_duration_seconds'

// The classes the API emits, in the order an operator reads them.
export const STATUS_CLASSES = ['1xx', '2xx', '3xx', '4xx', '5xx', 'other'] as const

export type StatusCount = { className: string; count: number }
export type RefusalCount = { code: string; count: number }
export type LatencyBucket = { le: string; count: number }
export type LatencySummary = {
  className: string
  count: number
  meanMs: number | null
  buckets: LatencyBucket[]
}
export type MetricsSnapshot = {
  requests: StatusCount[]
  refusals: RefusalCount[]
  latency: LatencySummary[]
  limiterBackend: string | null
}

type Sample = { name: string; labels: Record<string, string>; value: number }

const SAMPLE = /^([A-Za-z_:][A-Za-z0-9_:]*)(?:\{(.*)\})?\s+(\S+)$/

// Label values are quoted and may escape a quote or a comma; splitting naively would corrupt them.
function splitLabels(raw: string): Record<string, string> {
  const labels: Record<string, string> = {}
  let index = 0
  while (index < raw.length) {
    const equals = raw.indexOf('=', index)
    if (equals === -1) break
    const key = raw.slice(index, equals).trim()
    if (raw[equals + 1] !== '"') break
    let value = ''
    let cursor = equals + 2
    let closed = false
    while (cursor < raw.length) {
      const character = raw[cursor]
      if (character === '\\' && cursor + 1 < raw.length) {
        value += raw[cursor + 1]
        cursor += 2
        continue
      }
      if (character === '"') {
        closed = true
        cursor += 1
        break
      }
      value += character
      cursor += 1
    }
    if (!closed) break
    labels[key] = value
    const comma = raw.indexOf(',', cursor)
    if (comma === -1) break
    index = comma + 1
  }
  return labels
}

export function parseSamples(text: string): Sample[] {
  const samples: Sample[] = []
  for (const line of text.split('\n')) {
    const trimmed = line.trim()
    if (!trimmed || trimmed.startsWith('#')) continue
    const match = SAMPLE.exec(trimmed)
    if (!match) continue
    const value = Number(match[3])
    // A value that is not a finite number is not a measurement: drop it rather than render it.
    if (!Number.isFinite(value)) continue
    samples.push({
      name: match[1],
      labels: match[2] === undefined ? {} : splitLabels(match[2]),
      value,
    })
  }
  return samples
}

function orderOf(className: string): number {
  const index = (STATUS_CLASSES as readonly string[]).indexOf(className)
  return index === -1 ? STATUS_CLASSES.length : index
}

function bucketOrder(le: string): number {
  return le === '+Inf' ? Number.POSITIVE_INFINITY : Number(le)
}

export function parseMetrics(text: string): MetricsSnapshot {
  const samples = parseSamples(text)
  const requests = new Map<string, number>()
  const refusals = new Map<string, number>()
  const counts = new Map<string, number>()
  const sums = new Map<string, number>()
  const buckets = new Map<string, LatencyBucket[]>()
  let limiterBackend: string | null = null

  for (const sample of samples) {
    const className = sample.labels.class
    if (sample.name === REQUESTS_METRIC && className) {
      requests.set(className, (requests.get(className) ?? 0) + sample.value)
    } else if (sample.name === AUTH_FAILURES_METRIC && sample.labels.code) {
      const code = sample.labels.code
      refusals.set(code, (refusals.get(code) ?? 0) + sample.value)
    } else if (sample.name === LIMITER_METRIC && sample.labels.backend) {
      limiterBackend = sample.labels.backend
    } else if (sample.name === `${LATENCY_METRIC}_bucket` && className && sample.labels.le) {
      const list = buckets.get(className) ?? []
      list.push({ le: sample.labels.le, count: sample.value })
      buckets.set(className, list)
    } else if (sample.name === `${LATENCY_METRIC}_count` && className) {
      counts.set(className, (counts.get(className) ?? 0) + sample.value)
    } else if (sample.name === `${LATENCY_METRIC}_sum` && className) {
      sums.set(className, (sums.get(className) ?? 0) + sample.value)
    }
  }

  const latencyClasses = new Set([...counts.keys(), ...buckets.keys(), ...sums.keys()])
  const latency: LatencySummary[] = [...latencyClasses]
    .sort((left, right) => orderOf(left) - orderOf(right) || left.localeCompare(right))
    .map((className) => {
      const count = counts.get(className) ?? 0
      const sum = sums.get(className) ?? 0
      return {
        className,
        count,
        // A mean of no samples is not zero milliseconds; it is unknown.
        meanMs: count > 0 ? (sum / count) * 1000 : null,
        buckets: (buckets.get(className) ?? []).sort(
          (left, right) => bucketOrder(left.le) - bucketOrder(right.le),
        ),
      }
    })

  return {
    requests: [...requests.entries()]
      .map(([className, count]) => ({ className, count }))
      .sort((left, right) => orderOf(left.className) - orderOf(right.className) || left.className.localeCompare(right.className)),
    refusals: [...refusals.entries()]
      .map(([code, count]) => ({ code, count }))
      .sort((left, right) => left.code.localeCompare(right.code)),
    latency,
    limiterBackend,
  }
}

// One decimal place at most: an operator needs "about 12.3 ms", not a false precision.
export function formatMean(meanMs: number | null): string {
  if (meanMs === null || !Number.isFinite(meanMs)) return '—'
  if (meanMs >= 100) return `${Math.round(meanMs)} ms`
  return `${Math.round(meanMs * 10) / 10} ms`
}

// Buckets are cumulative, so every bucket at or above the observed maximum is full. The *first* bucket
// that already holds every sample is the real upper bound: "no request was slower than 5 ms". `+Inf` here
// means at least one request fell outside the whole ladder, which is worth saying out loud.
export function slowestMeasuredBucket(summary: LatencySummary): string | null {
  if (summary.count === 0) return null
  const firstFull = summary.buckets.find((bucket) => bucket.count >= summary.count)
  return firstFull ? firstFull.le : '+Inf'
}
