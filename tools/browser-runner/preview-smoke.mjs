import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { chromium } from 'playwright'
import { expect } from '@playwright/test'
import { previewOrigin, requireSyntheticPreview } from './preview-origin.mjs'

// Fixed loopback target only. Credentials never written to artifacts or console.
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
  const projects = await (await context.request.get(`${origin}/api/v1/projects`, { headers })).json()
  const projectResponse = await context.request.post(`${origin}/api/v1/projects`, {
    headers, data: { tenant_id: projects[0].tenant_id, name: `SYNTHETIC browser ${Date.now()}` },
  })
  assert.equal(projectResponse.status(), 201)
  const project = await projectResponse.json()
  await page.getByRole('link', { name: 'เปิด Dashboard' }).click()
  await page.waitForLoadState('networkidle')
  await page.getByLabel('Bearer token', { exact: true }).fill(token)
  await page.getByRole('button', { name: 'ใช้ token นี้', exact: true }).click()
  await page.getByLabel('Project สำหรับ Central tasks').selectOption(project.id)
  const panel = page.getByRole('article', { name: 'Central tasks' })
  await panel.getByRole('button', { name: 'โหลด task ใหม่' }).waitFor()
  await panel.getByText('กำลังโหลด task…').waitFor({ state: 'hidden' })
  const title = `Browser task ${Date.now()}`
  await panel.getByLabel(/ชื่อ task/).fill(title)
  await panel.getByRole('button', { name: 'สร้าง task', exact: true }).click()
  await panel.getByRole('button', { name: title, exact: true }).click()
  await panel.getByLabel(/ชื่อ task/).fill(`${title} updated`)
  await panel.getByRole('button', { name: 'บันทึกชื่อ task', exact: true }).click()
  await panel.getByRole('button', { name: `${title} updated`, exact: true }).click()
  const url = `${origin}/api/v1/projects/${project.id}/tasks`
  const tasks = await (await context.request.get(url, { headers })).json()
  const task = tasks.find(row => row.title === `${title} updated`)
  assert(task)
  assert.equal((await context.request.patch(`${url}/${task.id}`, {
    headers, data: { title: `${title} external`, version: task.version },
  })).status(), 200)
  await panel.getByLabel(/ชื่อ task/).fill(`${title} stale`)
  await panel.getByRole('button', { name: 'บันทึกชื่อ task', exact: true }).click()
  await panel.getByRole('alert').getByText(/ข้อมูลเปลี่ยนแล้ว/).waitFor()
  await panel.getByRole('button', { name: 'โหลด task ใหม่' }).click()
  await panel.getByRole('button', { name: `${title} external`, exact: true }).waitFor()
  await page.route('**/tasks?limit=50', route => route.fulfill({ json: { invalid: true } }))
  await panel.getByRole('button', { name: 'โหลด task ใหม่' }).click()
  await panel.getByRole('alert').getByText(/invalid_task_response/).waitFor()
  await page.unroute('**/tasks?limit=50')
  await panel.getByRole('button', { name: 'โหลด task ใหม่' }).click()
  await panel.getByRole('button', { name: `${title} external`, exact: true }).waitFor()
  await page.route(`**/tasks/${task.id}`, route => route.fulfill({ json: { invalid: true } }))
  await panel.getByRole('button', { name: `${title} external`, exact: true }).click()
  await panel.getByRole('alert').getByText(/invalid_task_response/).waitFor()
  await page.unroute(`**/tasks/${task.id}`)
  await panel.getByRole('button', { name: 'โหลด task ใหม่' }).click()
  await panel.getByRole('button', { name: `${title} external`, exact: true }).waitFor()
  await page.route('**/tasks?limit=50', route => route.abort())
  await panel.getByRole('button', { name: 'โหลด task ใหม่' }).click()
  await panel.getByRole('alert').waitFor()
  await panel.getByText('กำลังโหลด task…').waitFor({ state: 'hidden' })
  await page.unroute('**/tasks?limit=50')
  await panel.getByRole('button', { name: 'โหลด task ใหม่' }).click()
  await panel.getByRole('button', { name: `${title} external`, exact: true }).waitFor()
  assert.equal((await context.request.get(url)).status(), 401)
  assert.equal((await context.request.get(url, { headers: { Authorization: 'Bearer invalid' } })).status(), 401)
  assert.equal((await context.request.get(url.replace(project.id, '99999999-9999-4999-8999-999999999999'), { headers })).status(), 404)
  assert.equal((await context.request.get(`${origin}/preview`, { headers: { Host: 'evil.invalid' } })).status(), 403)
  const widths = []
  for (const [width, height] of [[1920,1080], [1600,900], [1366,768], [768,1024], [390,844]]) {
    await page.setViewportSize({ width, height })
    await panel.scrollIntoViewIfNeeded()
    const box = await panel.boundingBox()
    widths.push({ width, panelWidth: Math.round(box.width) })
    assert(box.width <= width, `task panel overflow at ${width}`)
    const tokenInput = await page.getByLabel('Bearer token', { exact: true }).boundingBox()
    assert(tokenInput && tokenInput.width >= 120 && tokenInput.x >= 0 && tokenInput.x + tokenInput.width <= width,
      `token input clipped at ${width}: ${JSON.stringify(tokenInput)}`)
    await page.screenshot({ path: `/tmp/no7-m0-${width}.png`, fullPage: true })
  }
  await page.reload()
  await page.waitForLoadState('networkidle')
  assert.equal(await page.getByLabel('Bearer token', { exact: true }).inputValue(), '')
  await page.getByLabel('Bearer token', { exact: true }).fill(token)
  await page.getByRole('button', { name: 'ใช้ token นี้', exact: true }).click()
  await page.getByLabel('Project สำหรับ Central tasks').selectOption(project.id)
  await page.getByRole('button', { name: `${title} external`, exact: true }).waitFor()
  // Fill a real synthetic project across the 50-row API page boundary.
  for (let index = 1; index <= 50; index++) {
    const seeded = await context.request.post(url, { headers, data: { title: `Paging ${index}` } })
    assert.equal(seeded.status(), 201)
  }
  const activePanel = page.getByRole('article', { name: 'Central tasks' })
  await activePanel.getByRole('button', { name: 'โหลด task ใหม่' }).click()
  await activePanel.getByRole('button', { name: 'task ถัดไป', exact: true }).click()
  await activePanel.getByRole('button', { name: 'Paging 50', exact: true }).waitFor()
  assert(await activePanel.getByRole('button', { name: 'task ถัดไป', exact: true }).isDisabled())
  await activePanel.getByRole('button', { name: 'Paging 50', exact: true }).click()
  await activePanel.getByLabel(/ชื่อ task/).fill('Paging 50 edited')
  await activePanel.getByRole('button', { name: 'บันทึกชื่อ task', exact: true }).click()
  await activePanel.getByRole('button', { name: 'Paging 50 edited', exact: true }).waitFor()
  await activePanel.getByRole('button', { name: 'task ก่อนหน้า', exact: true }).click()
  await activePanel.getByRole('button', { name: `${title} external`, exact: true }).waitFor()
  assert(await activePanel.getByRole('button', { name: 'task ก่อนหน้า', exact: true }).isDisabled())
  const lateTitle = `Beyond first page ${Date.now()}`
  await activePanel.getByLabel(/ชื่อ task/).fill(lateTitle)
  await activePanel.getByRole('button', { name: 'สร้าง task', exact: true }).click()
  await activePanel.getByRole('status').filter({ hasText: lateTitle }).waitFor({ timeout: 4000 })
  await activePanel.getByRole('button', { name: 'เปิด task ที่บันทึกแล้ว', exact: true }).click()
  await expect(activePanel.getByLabel(/ชื่อ task/)).toHaveValue(lateTitle)
  await activePanel.getByRole('button', { name: 'ยกเลิกการแก้ไข', exact: true }).click()
  await page.route('**/tasks?limit=50', route => route.abort())
  await activePanel.getByLabel(/ชื่อ task/).fill(`${lateTitle} reload failure`)
  await activePanel.getByRole('button', { name: 'สร้าง task', exact: true }).click()
  await activePanel.getByRole('status').filter({ hasText: `${lateTitle} reload failure` }).waitFor()
  await activePanel.getByRole('alert').waitFor()
  assert.equal(await activePanel.getByLabel(/ชื่อ task/).inputValue(), '')
  const persistedLate = await (await context.request.get(`${url}?limit=50&offset=50`, { headers })).json()
  assert.equal(persistedLate.filter(row => row.title === `${lateTitle} reload failure`).length, 1)
  await page.unroute('**/tasks?limit=50')
  await activePanel.getByRole('button', { name: 'โหลด task ใหม่' }).click()
  await activePanel.getByRole('button', { name: 'เปิด task ที่บันทึกแล้ว', exact: true }).click()
  await expect(activePanel.getByLabel(/ชื่อ task/)).toHaveValue(`${lateTitle} reload failure`)
  await activePanel.getByRole('button', { name: 'ยกเลิกการแก้ไข', exact: true }).click()
  let writes = 0
  await page.route(`**/projects/${project.id}/tasks`, async route => {
    if (route.request().method() !== 'POST') return route.continue()
    writes++
    const committed = await route.fetch()
    assert.equal(committed.status(), 201)
    await route.abort('failed') // Real server committed; browser never receives response.
  })
  const ambiguousTitle = `${lateTitle} lost response`
  await activePanel.getByLabel(/ชื่อ task/).fill(ambiguousTitle)
  await activePanel.getByRole('button', { name: 'สร้าง task', exact: true }).click()
  await activePanel.getByRole('alert').filter({ hasText: /อาจบันทึกแล้ว/ }).waitFor({ timeout: 4000 })
  assert.equal(writes, 1)
  const afterLost = await (await context.request.get(`${url}?limit=50&offset=50`, { headers })).json()
  assert.equal(afterLost.filter(row => row.title === ambiguousTitle).length, 1)
  await page.unroute(`**/projects/${project.id}/tasks`)
  await activePanel.getByRole('button', { name: 'โหลด task ใหม่' }).click()
  await activePanel.getByRole('button', { name: 'task ถัดไป', exact: true }).click()
  await activePanel.getByRole('button', { name: ambiguousTitle, exact: true }).waitFor()
  await page.getByRole('button', { name: 'ล้าง token', exact: true }).click()
  assert.equal(await page.getByRole('article', { name: 'Central tasks' }).count(), 0)
  assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length), 0)
  assert.deepEqual(errors, [])
  const result = { result: 'PASS', flow: 'create-detail-update-conflict-refresh-pagination-clear', pageErrors: errors, widths }
  await fs.writeFile('/tmp/no7-m0-browser-result.json', JSON.stringify(result, null, 2))
  console.log(JSON.stringify(result))
} finally {
  await browser.close()
}