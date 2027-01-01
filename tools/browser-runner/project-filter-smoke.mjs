import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import { expect } from '@playwright/test'
import { previewOrigin, requireSyntheticPreview } from './preview-origin.mjs'

// Isolated loopback synthetic preview only. Never log credentials or raw responses.
const origin = previewOrigin(process.env.NO7_PREVIEW_PORT)
await requireSyntheticPreview(origin)
const browser = await chromium.launch()
try {
  const context = await browser.newContext()
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto(`${origin}/preview`)
  const token = await page.getByLabel('Synthetic preview credential').inputValue()
  const headers = { Authorization: `Bearer ${token}` }
  const response = await context.request.get(`${origin}/api/v1/projects`, { headers })
  assert.equal(response.status(), 200)
  const projects = await response.json()
  const project = projects.find(row => row.status === 'registered')
  assert(project, 'synthetic registered project required')
  const registry = await context.request.get(`${origin}/api/v1/platform/tenants`, { headers })
  assert.equal(registry.status(), 403)
  assert.equal((await registry.json()).detail, 'super_admin_required')
  await page.getByRole('link', { name: 'เปิด Dashboard' }).click()
  await page.getByLabel('Bearer token', { exact: true }).fill(token)
  await page.getByRole('button', { name: 'ใช้ token นี้', exact: true }).click()
  const selector = page.getByLabel('Project สำหรับ Central tasks')
  await selector.selectOption(project.id)
  const tasks = page.getByRole('article', { name: 'Central tasks', exact: true })
  const reloadTasks = tasks.getByRole('button', { name: 'โหลด task ใหม่', exact: true })
  await expect(reloadTasks).toBeEnabled()
  const taskList = url => url.origin === origin && url.pathname === `/api/v1/projects/${project.id}/tasks`
  const fixture = 'SYNTHETIC wrong-project response'
  await page.route(taskList, route => {
    assert.equal(route.request().method(), 'GET')
    return route.fulfill({ json: [{ id: project.id, project_id: project.id.replace(/^./, project.id[0] === 'a' ? 'b' : 'a'), title: fixture, status: 'backlog', version: 1 }] })
  })
  await reloadTasks.click()
  await expect(tasks.getByRole('alert')).toContainText('invalid_task_response')
  await expect(tasks.getByText(fixture, { exact: true })).toHaveCount(0)
  await page.unroute(taskList)
  await reloadTasks.click()
  await expect(tasks.getByText(/หน้าที่ 1/)).toBeVisible()
  await expect(tasks.getByRole('alert')).toHaveCount(0)
  const filter = page.getByLabel('สถานะโปรเจกต์', { exact: true })
  for (const status of ['active', 'archived', 'registered', '']) {
    const requested = page.waitForResponse(r => {
      const url = new URL(r.url())
      return url.pathname === '/api/v1/projects'
    })
    await filter.selectOption(status)
    const result = await requested
    assert.equal(new URL(result.url()).searchParams.get('status') ?? '', status,
      'request must use the newly selected filter, not the previous state')
    assert.equal(result.status(), 200)
    const rows = await result.json()
    assert(rows.every(row => !status || row.status === status))
    await expect(selector).toHaveValue(project.id)
    await expect(selector.locator('option:checked')).toContainText(project.name)
    if (!rows.length && status) await expect(page.getByText('ไม่พบโปรเจกต์ตามตัวกรองนี้', { exact: true })).toBeVisible()
  }
  await expect(page.getByText(/ไม่มีสิทธิ์ดู tenant registry แต่ยังใช้ Projects และ Central tasks ตามสิทธิ์ได้/)).toBeVisible()
  await expect(page.locator('.registry-identity')).toContainText('preview@example.invalid')
  // Deterministic response ordering: use real synthetic API bodies, but hold delivery.
  let releaseOld
  let oldStarted
  const oldReady = new Promise(resolve => { oldStarted = resolve })
  const oldGate = new Promise(resolve => { releaseOld = resolve })
  const projectRoute = '**/api/v1/projects?*'
  await page.route(projectRoute, async route => {
    const response = await route.fetch()
    if (new URL(route.request().url()).searchParams.get('status') === 'active') {
      oldStarted()
      await oldGate
    }
    await route.fulfill({ response })
  })
  await filter.selectOption('active')
  await oldReady
  await filter.selectOption('registered')
  const table = page.locator('.project-panel .registry-table')
  await expect(table).toContainText(project.name)
  const deliveredOld = page.waitForResponse(r => new URL(r.url()).searchParams.get('status') === 'active')
  releaseOld()
  await deliveredOld
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  await expect(table).toContainText(project.name)
  await expect(filter).toHaveValue('registered')
  await page.unroute(projectRoute)

  // Clear while three independent authenticated responses are still in flight.
  const heldPaths = ['/api/v1/me', '/api/v1/platform/tenants', '/api/v1/projects']
  const pending = []
  let releasePending
  let allStarted
  const allReady = new Promise(resolve => { allStarted = resolve })
  const pendingGate = new Promise(resolve => { releasePending = resolve })
  const hold = async route => {
    const response = await route.fetch()
    pending.push(new URL(route.request().url()).pathname)
    if (heldPaths.every(path => pending.includes(path))) allStarted()
    await pendingGate
    await route.fulfill({ response })
  }
  // Hold registry separately from me: first allow identity to finish so registry can start.
  await page.route('**/api/v1/platform/tenants?*', hold)
  await page.route(projectRoute, hold)
  await page.getByRole('button', { name: 'โหลดใหม่', exact: true }).click()
  // Wait for registry and project requests, then initiate a second me request.
  await expect.poll(() => pending.length).toBe(2)
  await page.route('**/api/v1/me', hold)
  await page.getByLabel('Bearer token', { exact: true }).fill(token)
  // Loading disables submit, so clear first; the existing held responses must stay ignored.
  await page.getByRole('button', { name: 'ล้าง token', exact: true }).click()
  await page.getByLabel('Bearer token', { exact: true }).fill(token)
  await page.getByRole('button', { name: 'ใช้ token นี้', exact: true }).click()
  await allReady
  await page.getByRole('button', { name: 'ล้าง token', exact: true }).click()
  const delivered = Promise.all(heldPaths.map(path => page.waitForResponse(r => new URL(r.url()).pathname === path)))
  releasePending()
  await delivered
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  await expect(selector).toHaveCount(0)
  await expect(page.locator('.registry-identity')).toHaveCount(0)
  await expect(page.getByText('ยังไม่ได้ส่ง token — ไม่มีการแสดงข้อมูล tenant สมมุติ')).toBeVisible()
  assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length), 0)
  assert.deepEqual(errors, [])
  console.log('PASS: wrong-project task response rejected; real synthetic task list recovered')
  console.log('PASS: real API RBAC403/projects200; filter requests/selection; late responses ignored after newer filter/clear token')
} finally {
  await browser.close()
}