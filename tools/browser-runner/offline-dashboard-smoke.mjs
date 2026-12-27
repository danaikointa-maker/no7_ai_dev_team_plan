import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { chromium } from 'playwright'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const dist = path.join(root, 'apps/dashboard/dist')
const origin = 'http://no7-offline.invalid'

const html = await fs.readFile(path.join(dist, 'index.html'), 'utf8')
const assets = new Map()
for (const [, asset] of html.matchAll(/(?:src|href)="(\/assets\/[\w.-]+\.(?:js|css))"/g)) {
  assets.set(asset, await fs.readFile(path.join(dist, asset.slice(1))))
}
assert(assets.size > 0, 'dashboard build must contain local JS/CSS assets')

const browser = await chromium.launch()
try {
  const context = await browser.newContext({ serviceWorkers: 'block' })
  const blocked = []
  await context.route('**/*', async (route) => {
    const url = new URL(route.request().url())
    if (url.origin === origin && url.pathname === '/') {
      await route.fulfill({ body: html, contentType: 'text/html; charset=utf-8' })
      return
    }
    if (url.origin === origin && assets.has(url.pathname)) {
      const contentType = url.pathname.endsWith('.css') ? 'text/css' : 'text/javascript'
      await route.fulfill({ body: assets.get(url.pathname), contentType })
      return
    }
    blocked.push(`${url.origin}${url.pathname}`)
    await route.abort()
  })

  const page = await context.newPage()
  const pageErrors = []
  const consoleErrors = []
  page.on('pageerror', (error) => pageErrors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text())
  })
  await page.goto(`${origin}/`, { waitUntil: 'networkidle' })
  await page.getByRole('status').getByText('ยังเชื่อมต่อ API ไม่ได้').waitFor()
  const beforeRefresh = blocked.length
  await page.getByRole('button', { name: 'Refresh status' }).click()
  await page.waitForLoadState('networkidle')
  await page.getByRole('status').getByText('ยังเชื่อมต่อ API ไม่ได้').waitFor()

  for (const path of ['/api/v1/status', '/health/live', '/health/ready', '/metrics']) {
    assert(blocked.slice(0, beforeRefresh).includes(`${origin}${path}`), `expected initial blocked request ${path}`)
    assert(blocked.slice(beforeRefresh).includes(`${origin}${path}`), `expected refresh blocked request ${path}`)
  }
  const beforeRetry = blocked.length
  await page.getByRole('button', { name: 'ลองอีกครั้ง' }).click()
  await page.waitForLoadState('networkidle')
  await page.getByRole('status').getByText('ยังเชื่อมต่อ API ไม่ได้').waitFor()
  for (const path of ['/api/v1/status', '/health/live', '/health/ready', '/metrics']) {
    assert(blocked.slice(beforeRetry).includes(`${origin}${path}`), `expected retry blocked request ${path}`)
  }
  assert.deepEqual(pageErrors, [], 'offline dashboard must not throw page errors')
  const expectedNetworkErrors = consoleErrors.filter((message) => message === 'Failed to load resource: net::ERR_FAILED').length
  assert.equal(expectedNetworkErrors, blocked.length, 'aborted requests should account for network console errors')
  assert.equal(consoleErrors.length, expectedNetworkErrors, 'unexpected console errors were observed')
  const screenshot = process.env.DASHBOARD_OFFLINE_SCREENSHOT ?? '/tmp/no7-offline-dashboard-smoke.png'
  await page.screenshot({ path: screenshot, fullPage: true })
  console.log(JSON.stringify({ result: 'offline-smoke-pass', pageErrors: pageErrors.length, expectedNetworkErrors, blockedRequests: blocked }))
  await context.close()
} finally {
  await browser.close()
}