import assert from 'node:assert/strict'
import { mkdtemp } from 'node:fs/promises'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { chromium } from 'playwright'
import { expect } from '@playwright/test'
import { previewOrigin } from './preview-origin.mjs'

const origin = previewOrigin()
const baseline = process.argv.includes('--baseline')
const artifacts = await mkdtemp(join(tmpdir(), 'no7-dashboard-shell-'))
const browser = await chromium.launch()
try {
  for (const [width, height] of [[1920,1080], [1600,900], [1366,768], [768,1024], [390,844]]) {
    const context = await browser.newContext({ viewport: { width, height }, serviceWorkers: 'block' })
    const page = await context.newPage()
    const errors = []
    await context.route('**/*', route => {
      const request = route.request()
      return new URL(request.url()).origin === origin && request.method() === 'GET'
        ? route.continue() : route.abort()
    })
    page.on('pageerror', error => errors.push(error.message))
    page.on('response', response => {
      if (!response.ok() && !(new URL(response.url()).pathname === '/metrics' && response.status() === 404)) {
        errors.push(`${new URL(response.url()).pathname}: ${response.status()}`)
      }
    })
    await page.goto(`${origin}/dashboard`, { waitUntil: 'networkidle' })
    await page.getByText('API connected', { exact: true }).waitFor()
    await page.screenshot({ path: join(artifacts, `${width}x${height}.png`), animations: 'disabled' })
    if (!baseline) {
      const nav = page.getByRole('navigation', { name: 'Main navigation' })
      for (const [name, target] of [['โปรเจกต์', 'projects'], ['กระดานงาน', 'tasks'], ['สถานะบริการ', 'services'], ['การเชื่อมต่อ', 'access'], ['ภาพรวม', 'overview']]) {
        const link = nav.getByRole('link', { name, exact: true })
        await link.focus()
        await link.press('Enter')
        await page.waitForURL(`**/dashboard#${target}`)
        await expect(link).toHaveAttribute('aria-current', 'location')
        assert.equal(await page.locator(`#${target}`).count(), 1)
      }
      await page.goBack()
      await page.waitForURL('**/dashboard#access')
      await expect(nav.getByRole('link', { name: 'การเชื่อมต่อ' })).toHaveAttribute('aria-current', 'location')
      assert(await nav.getByRole('button', { name: /สำนักงาน 3D/ }).isDisabled())
      const motion = page.getByRole('combobox', { name: 'Motion preference' })
      await motion.selectOption('balanced')
      await expect(page.locator('html')).toHaveAttribute('data-n7-motion', 'balanced')
      for (const [mode, duration] of [['full', '220ms'], ['balanced', '140ms'], ['reduced', '60ms'], ['off', '0ms']]) {
        await motion.selectOption(mode)
        await expect(page.locator('html')).toHaveAttribute('data-n7-motion', mode)
        await expect.poll(() => page.locator('html').evaluate(root => getComputedStyle(root).getPropertyValue('--n7-motion-duration').trim()))
          .toBe(duration)
      }
      await page.reload({ waitUntil: 'networkidle' })
      await expect(page.getByRole('combobox', { name: 'Motion preference' })).toHaveValue('off')
      assert.deepEqual(errors, [], 'motion preference must not throw during reload')
      await page.goto(`${origin}/dashboard#tasks`, { waitUntil: 'networkidle' })
      await page.getByRole('link', { name: 'ไปที่การเชื่อมต่อ' }).waitFor()
      assert.equal(await nav.getByRole('link', { name: 'กระดานงาน' }).getAttribute('aria-current'), 'location')
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `page overflow at ${width}`)
    }
    assert.deepEqual(errors, [])
    await context.close()
  }
  if (!baseline) {
    const reducedContext = await browser.newContext({ viewport: { width: 1366, height: 768 }, reducedMotion: 'reduce' })
    try {
      const page = await reducedContext.newPage()
      await page.route('**/*', route => {
        const url = new URL(route.request().url())
        return url.origin === origin && route.request().method() === 'GET' ? route.continue() : route.abort()
      })
      await page.goto(`${origin}/dashboard`, { waitUntil: 'networkidle' })
      await expect(page.getByRole('status').getByText('Reduced motion from system accessibility settings is active.')).toBeVisible()
      const motion = page.getByRole('combobox', { name: 'Motion preference' })
      await expect(motion).toHaveValue('balanced')
      await expect(page.locator('html')).toHaveAttribute('data-n7-motion', 'reduced')
      await expect.poll(() => page.locator('html').evaluate(root => getComputedStyle(root).getPropertyValue('--n7-motion-duration').trim())).toBe('0ms')
      await expect.poll(() => motion.evaluate(element => getComputedStyle(element).transitionDuration)).toBe('1e-05s')
      await motion.selectOption('off')
      await expect(page.getByRole('status').getByText('Motion is off; system reduced-motion is active.')).toBeVisible()
      await expect(page.locator('html')).toHaveAttribute('data-n7-motion', 'off')
      await expect.poll(() => page.locator('html').evaluate(root => getComputedStyle(root).getPropertyValue('--n7-motion-duration').trim())).toBe('0ms')
    } finally { await reducedContext.close() }
  }
  console.log(`${baseline ? 'Baseline captured' : 'Shell smoke passed'}: ${artifacts}`)
} finally {
  await browser.close()
}