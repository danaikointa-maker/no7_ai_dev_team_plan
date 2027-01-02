import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'
import { chromium } from 'playwright'

const dist = process.env.NO7_DASHBOARD_DIST
if (!dist) {
  throw new Error('NO7_DASHBOARD_DIST must point to the exact Dashboard build under test')
}
const htmlPath = path.join(dist, 'index.html')
let html
try {
  html = await fs.readFile(htmlPath, 'utf8')
} catch (error) {
  throw new Error(`Dashboard build is unavailable at ${htmlPath}; build it first and set NO7_DASHBOARD_DIST`, { cause: error })
}
const assets = new Map()
const assetPaths = [...html.matchAll(/(?:src|href)="(\/assets\/[\w.-]+\.(?:js|css))"/g)].map(([, asset]) => asset)
if (!assetPaths.some(asset => asset.endsWith('.js')) || !assetPaths.some(asset => asset.endsWith('.css'))) {
  throw new Error(`Dashboard build at ${htmlPath} does not reference both JavaScript and CSS assets`)
}
for (const asset of assetPaths) {
  const assetPath = path.join(dist, asset.slice(1))
  try {
    assets.set(asset, await fs.readFile(assetPath))
  } catch (error) {
    throw new Error(`Dashboard asset is unavailable: ${assetPath}`, { cause: error })
  }
}
const project = '11111111-1111-4111-8111-111111111111'
const task = '22222222-2222-4222-8222-222222222222'
const secondTask = '55555555-5555-4555-8555-555555555555'
const base = { id: task, project_id: project, title: 'Synthetic read-only detail', status: 'backlog', version: 2,
  created_at: '2027-01-01T12:00:00Z', created_by: '33333333-3333-4333-8333-333333333333' }
const second = { ...base, id: secondTask, title: 'Second synthetic detail' }
const browser = await chromium.launch()
try {
  for (const [width, height] of [[1920, 1080], [1600, 900], [1366, 768], [768, 1024], [390, 844]]) {
    const context = await browser.newContext({ viewport: { width, height }, serviceWorkers: 'block' })
    try {
      const page = await context.newPage()
      const pageErrors = []
      page.on('pageerror', error => pageErrors.push(error.message))
      await context.route('**/*', async route => {
        const url = new URL(route.request().url())
        if (url.origin !== 'http://no7-batch081.invalid') return route.abort()
        if (url.pathname === '/') return route.fulfill({ body: html, contentType: 'text/html' })
        if (assets.has(url.pathname)) return route.fulfill({ body: assets.get(url.pathname), contentType: url.pathname.endsWith('.css') ? 'text/css' : 'text/javascript' })
        if (url.pathname === '/api/v1/me') return route.fulfill({ json: { id: '33333333-3333-4333-8333-333333333333', email: 'preview@example.invalid', global_role: 'user', is_active: true } })
        if (url.pathname === '/api/v1/projects') return route.fulfill({ json: [
          { id: project, name: 'Synthetic Project', status: 'active', role: 'owner' },
          { id: '66666666-6666-4666-8666-666666666666', name: 'Second Synthetic Project', status: 'active', role: 'owner' },
        ] })
        if (url.pathname === '/api/v1/platform/tenants') return route.fulfill({ json: [] })
        if (url.pathname === `/api/v1/projects/${project}/tasks`) {
          if (route.request().method() !== 'GET') throw new Error('unexpected task collection write')
          return route.fulfill({ json: [base, second] })
        }
        if (url.pathname === `/api/v1/projects/${project}/tasks/${task}` || url.pathname === `/api/v1/projects/${project}/tasks/${secondTask}`) {
          assert.equal(route.request().method(), 'GET')
          assert.equal(route.request().headers()['content-type'], undefined)
          const detail = url.pathname.endsWith(secondTask) ? second : base
          return route.fulfill({ json: route.request().headers()['x-wrong-project'] ? { ...detail, project_id: '44444444-4444-4444-8444-444444444444' } : detail })
        }
        return route.abort()
      })
      await page.goto('http://no7-batch081.invalid/#tasks', { waitUntil: 'networkidle' })
      await page.getByLabel('Bearer token').fill('synthetic-token')
      await page.getByRole('button', { name: 'ใช้ token นี้' }).click()
      await page.getByRole('combobox', { name: 'Project สำหรับ Central tasks' }).selectOption(project)
      const detailButton = page.getByRole('button', { name: 'รายละเอียด Synthetic read-only detail' })
      await detailButton.waitFor()
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `horizontal overflow at ${width}x${height}`)
      await detailButton.focus()
      await detailButton.press('Enter')
      await page.getByRole('region', { name: 'รายละเอียด task' }).getByText('สร้างเมื่อ').waitFor()
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).getByText('Synthetic read-only detail').count(), 1)
      await page.getByRole('button', { name: 'ปิดรายละเอียด' }).focus()
      await page.getByRole('button', { name: 'ปิดรายละเอียด' }).press('Enter')
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0)
      assert.equal(await detailButton.evaluate(element => element === document.activeElement), true, `focus not restored at ${width}x${height}`)
      await context.route('**/api/v1/projects/*/tasks/*', async route => {
        assert.equal(route.request().method(), 'GET')
        return route.fulfill({ json: { ...base, project_id: '44444444-4444-4444-8444-444444444444' } })
      })
      await detailButton.click()
      await page.getByRole('alert').getByText('invalid_task_detail_response').waitFor()
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0)
      await context.unroute('**/api/v1/projects/*/tasks/*')
      let releaseSlow
      await context.route(`**/api/v1/projects/${project}/tasks/${task}`, async route => {
        await new Promise(resolve => { releaseSlow = resolve })
        await route.fulfill({ json: base })
      })
      await detailButton.click()
      await page.getByRole('status').getByText('กำลังโหลดรายละเอียด task').waitFor()
      await page.getByRole('button', { name: 'ยกเลิกการโหลดรายละเอียด' }).click()
      assert.equal(await detailButton.evaluate(element => element === document.activeElement), true, `cancel did not restore focus at ${width}x${height}`)
      const lateResponse = page.waitForResponse(response => response.url().endsWith(`/api/v1/projects/${project}/tasks/${task}`), { timeout: 5_000 })
      releaseSlow?.()
      await lateResponse
      await detailButton.waitFor()
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0, `cancelled detail reopened after late response at ${width}x${height}`)
      await context.unroute(`**/api/v1/projects/${project}/tasks/${task}`)
      let releaseProjectSwitch
      await context.route(`**/api/v1/projects/${project}/tasks/${task}`, async route => {
        await new Promise(resolve => { releaseProjectSwitch = resolve })
        await route.fulfill({ json: base })
      })
      await detailButton.click()
      await page.getByRole('status').getByText('กำลังโหลดรายละเอียด task').waitFor()
      await page.getByRole('combobox', { name: 'Project สำหรับ Central tasks' }).selectOption('66666666-6666-4666-8666-666666666666')
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0)
      const switchedProjectResponse = page.waitForResponse(response => response.url().endsWith(`/api/v1/projects/${project}/tasks/${task}`), { timeout: 5_000 })
      releaseProjectSwitch?.()
      await switchedProjectResponse
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0, `old project detail surfaced after switching at ${width}x${height}`)
      await context.unroute(`**/api/v1/projects/${project}/tasks/${task}`)
      await page.getByRole('combobox', { name: 'Project สำหรับ Central tasks' }).selectOption(project)
      await page.getByRole('button', { name: 'รายละเอียด Synthetic read-only detail' }).waitFor()
      let releaseTokenClear
      await context.route(`**/api/v1/projects/${project}/tasks/${task}`, async route => {
        await new Promise(resolve => { releaseTokenClear = resolve })
        await route.fulfill({ json: base })
      })
      await page.getByRole('button', { name: 'รายละเอียด Synthetic read-only detail' }).click()
      await page.getByRole('status').getByText('กำลังโหลดรายละเอียด task').waitFor()
      await page.getByRole('button', { name: 'ล้าง token' }).click()
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0)
      const clearedTokenResponse = page.waitForResponse(response => response.url().endsWith(`/api/v1/projects/${project}/tasks/${task}`), { timeout: 5_000 })
      releaseTokenClear?.()
      await clearedTokenResponse
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0, `old token detail surfaced after clearing token at ${width}x${height}`)
      await context.unroute(`**/api/v1/projects/${project}/tasks/${task}`)
      await page.getByRole('button', { name: 'ใช้ token นี้' }).waitFor()
      await page.getByLabel('Bearer token').fill('synthetic-token')
      await page.getByRole('button', { name: 'ใช้ token นี้' }).click()
      await page.getByRole('combobox', { name: 'Project สำหรับ Central tasks' }).selectOption(project)
      await page.getByRole('button', { name: 'รายละเอียด Synthetic read-only detail' }).waitFor()
      await page.getByRole('button', { name: 'โหลด task ใหม่' }).click()
      await page.getByRole('button', { name: 'รายละเอียด Synthetic read-only detail' }).waitFor()
      await context.unroute(`**/api/v1/projects/${project}/tasks/${task}`)
      let releaseOlderDetail
      await context.route(`**/api/v1/projects/${project}/tasks/${task}`, async route => {
        await new Promise(resolve => { releaseOlderDetail = resolve })
        await route.fulfill({ json: base })
      })
      await detailButton.click()
      await page.getByRole('status').getByText('กำลังโหลดรายละเอียด task').waitFor()
      await page.getByRole('button', { name: 'รายละเอียด Second synthetic detail' }).click()
      await page.getByRole('region', { name: 'รายละเอียด task' }).getByText('Second synthetic detail').waitFor()
      const olderResponse = page.waitForResponse(response => response.url().endsWith(`/api/v1/projects/${project}/tasks/${task}`), { timeout: 5_000 })
      releaseOlderDetail?.()
      await olderResponse
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).getByText('Second synthetic detail').count(), 1)
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).getByText('Synthetic read-only detail').count(), 0)
      await context.unroute(`**/api/v1/projects/${project}/tasks/${task}`)
      await context.route(`**/api/v1/projects/${project}/tasks/${secondTask}`, route => route.fulfill({ status: 503, json: { detail: 'synthetic unavailable' } }))
      await page.getByRole('button', { name: 'ปิดรายละเอียด' }).click()
      await page.getByRole('button', { name: 'รายละเอียด Second synthetic detail' }).click()
      await page.getByRole('alert').getByText('API 503').waitFor()
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0)
      await context.unroute(`**/api/v1/projects/${project}/tasks/${secondTask}`)
      await page.getByRole('button', { name: 'รายละเอียด Second synthetic detail' }).click()
      await page.getByRole('region', { name: 'รายละเอียด task' }).getByText('Second synthetic detail').waitFor()
      await page.getByRole('button', { name: 'ปิดรายละเอียด' }).click()
      let releaseStaleSuccess
      await context.route(`**/api/v1/projects/${project}/tasks/${task}`, async route => {
        await new Promise(resolve => { releaseStaleSuccess = resolve })
        await route.fulfill({ json: base })
      })
      await detailButton.click()
      await page.getByRole('status').getByText('กำลังโหลดรายละเอียด task').waitFor()
      await context.route(`**/api/v1/projects/${project}/tasks/${secondTask}`, route => route.fulfill({ status: 503, json: { detail: 'newer synthetic failure' } }))
      await page.getByRole('button', { name: 'รายละเอียด Second synthetic detail' }).click()
      await page.getByRole('alert').getByText('API 503').waitFor()
      const staleSuccessResponse = page.waitForResponse(response => response.url().endsWith(`/api/v1/projects/${project}/tasks/${task}`), { timeout: 5_000 })
      releaseStaleSuccess?.()
      await staleSuccessResponse
      await page.getByRole('alert').getByText('API 503').waitFor()
      assert.equal(await page.getByRole('region', { name: 'รายละเอียด task' }).count(), 0)
      assert.deepEqual(pageErrors, [])
      console.log(`${width}x${height}: PASS; GET-only; wrong project rejected; stale response ignored; keyboard OK`)
    } finally {
      await context.close()
    }
  }
} finally { await browser.close() }