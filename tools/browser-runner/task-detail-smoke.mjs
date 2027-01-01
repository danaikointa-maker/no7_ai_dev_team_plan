import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'
import { chromium } from 'playwright'

const dist = process.env.NO7_DASHBOARD_DIST ?? '/tmp/no7-batch081-build'
const html = await fs.readFile(path.join(dist, 'index.html'), 'utf8')
const assets = new Map()
for (const [, asset] of html.matchAll(/(?:src|href)="(\/assets\/[\w.-]+\.(?:js|css))"/g)) {
  assets.set(asset, await fs.readFile(path.join(dist, asset.slice(1))))
}
const project = '11111111-1111-4111-8111-111111111111'
const task = '22222222-2222-4222-8222-222222222222'
const base = { id: task, project_id: project, title: 'Synthetic read-only detail', status: 'backlog', version: 2,
  created_at: '2027-01-01T12:00:00Z', created_by: '33333333-3333-4333-8333-333333333333' }
const browser = await chromium.launch()
try {
  const context = await browser.newContext({ viewport: { width: 1366, height: 768 }, serviceWorkers: 'block' })
  const page = await context.newPage()
  const pageErrors = []
  page.on('pageerror', error => pageErrors.push(error.message))
  await context.route('**/*', async route => {
    const url = new URL(route.request().url())
    if (url.origin !== 'http://no7-batch081.invalid') return route.abort()
    if (url.pathname === '/') return route.fulfill({ body: html, contentType: 'text/html' })
    if (assets.has(url.pathname)) return route.fulfill({ body: assets.get(url.pathname), contentType: url.pathname.endsWith('.css') ? 'text/css' : 'text/javascript' })
    if (url.pathname === '/api/v1/me') return route.fulfill({ json: { id: '33333333-3333-4333-8333-333333333333', email: 'preview@example.invalid', global_role: 'user', is_active: true } })
    if (url.pathname === '/api/v1/projects') return route.fulfill({ json: [{ id: project, name: 'Synthetic Project', status: 'active', role: 'owner' }] })
    if (url.pathname === '/api/v1/platform/tenants') return route.fulfill({ json: [] })
    if (url.pathname === `/api/v1/projects/${project}/tasks`) {
      if (route.request().method() !== 'GET') throw new Error('unexpected task collection write')
      return route.fulfill({ json: [base] })
    }
    if (url.pathname === `/api/v1/projects/${project}/tasks/${task}`) {
      assert.equal(route.request().method(), 'GET')
      assert.equal(route.request().headers()['content-type'], undefined)
      return route.fulfill({ json: route.request().headers()['x-wrong-project'] ? { ...base, project_id: '44444444-4444-4444-8444-444444444444' } : base })
    }
    return route.abort()
  })
  await page.goto('http://no7-batch081.invalid/#tasks', { waitUntil: 'networkidle' })
  await page.getByLabel('Bearer token').fill('synthetic-token')
  await page.getByRole('button', { name: 'ใช้ token นี้' }).click()
  await page.getByRole('combobox', { name: 'Project สำหรับ Central tasks' }).selectOption(project)
  await page.getByRole('button', { name: 'รายละเอียด Synthetic read-only detail' }).waitFor()
  await page.getByRole('button', { name: 'รายละเอียด Synthetic read-only detail' }).click()
  await page.getByRole('region', { name: 'รายละเอียด task' }).getByText('สร้างเมื่อ').waitFor()
  assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).getByText('Synthetic read-only detail').count(), 1)
  await page.getByRole('button', { name: 'ปิดรายละเอียด' }).click()
  assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0)
  await context.route('**/api/v1/projects/*/tasks/*', async route => {
    assert.equal(route.request().method(), 'GET')
    return route.fulfill({ json: { ...base, project_id: '44444444-4444-4444-8444-444444444444' } })
  })
  await page.getByRole('button', { name: 'รายละเอียด Synthetic read-only detail' }).click()
  await page.getByRole('alert').getByText('invalid_task_detail_response').waitFor()
  assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0)
  await context.unroute('**/api/v1/projects/*/tasks/*')
  let releaseSlow
  await context.route(`**/api/v1/projects/${project}/tasks/${task}`, async route => {
    await new Promise(resolve => { releaseSlow = resolve })
    await route.fulfill({ json: base })
  })
  await page.getByRole('button', { name: 'รายละเอียด Synthetic read-only detail' }).click()
  await page.getByRole('status').getByText('กำลังโหลดรายละเอียด task').waitFor()
  const lateResponse = page.waitForResponse(response => response.url().endsWith(`/api/v1/projects/${project}/tasks/${task}`), { timeout: 5_000 })
  await page.getByRole('button', { name: 'โหลด task ใหม่' }).click()
  releaseSlow?.()
  await lateResponse
  await page.getByRole('button', { name: 'รายละเอียด Synthetic read-only detail' }).waitFor()
  await page.waitForFunction(() => !document.querySelector('[aria-label="รายละเอียด task"]'))
  assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0)
  assert.deepEqual(pageErrors, [])
  console.log('Batch 081 synthetic detail browser smoke PASS; read-only GET; wrong-project rejected; page errors=0')
  await context.close()
} finally { await browser.close() }