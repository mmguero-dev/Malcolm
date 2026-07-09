import { test, expect } from '@playwright/test'
import {
  WIDGET_BUTTON,
  WIDGET_PANEL,
  WIDGET_INPUT,
  WIDGET_RESIZE_HANDLE,
  WIDGET_COLLAPSE,
  clickFab,
  ensureWidgetOpen,
  pause,
} from './helpers'

// Demo-script.md Act 2.1 — widget tour.
// Beats: page-load → FAB visible → expand → resize → collapse → re-expand →
// localStorage persistence (reload → history survives) → context scraping.

test('act 2.1 — widget tour', async ({ page, context }) => {
  await page.goto('/')
  await page.waitForLoadState('networkidle')
  await pause(page, 800)

  // FAB pulsing in the corner before any interaction
  const fab = page.locator(WIDGET_BUTTON).first()
  await expect(fab).toBeVisible({ timeout: 10_000 })
  await fab.hover()
  await pause(page, 600)

  // Open — idempotent (skips clicking if localStorage restored open=true).
  await ensureWidgetOpen(page)
  const panel = page.locator(WIDGET_PANEL).first()
  await pause(page, 800)

  // Drag-resize demo — grab the SE resize handle and pull
  const handle = page.locator(WIDGET_RESIZE_HANDLE).first()
  if (await handle.count()) {
    const box = await handle.boundingBox()
    if (box) {
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
      await page.mouse.down()
      await page.mouse.move(box.x - 200, box.y - 150, { steps: 20 })
      await page.mouse.up()
      await pause(page, 500)
    }
  }

  // Collapse → expand — this is a real <button>, normal click is fine.
  const collapseBtn = page.locator(WIDGET_COLLAPSE).first()
  if (await collapseBtn.count()) {
    await collapseBtn.click()
    await pause(page, 600)
    await collapseBtn.click()
    await pause(page, 400)
  }

  // Demonstrate localStorage persistence without firing /ask — the LLM
  // is non-deterministic and could classify any seed message as a routing
  // intent, triggering auto-nav and breaking the reload-then-reopen path.
  // Seed history directly so the demo is deterministic.
  const SEED_HISTORY = [
    { type: 'user', text: 'hello malcolm' },
    {
      type: 'bot',
      tool: 'opensearch_dashboards:open',
      message: 'Dashboard: Overview',
      actions: [{ url: '/dashboards', label: 'Overview' }],
    },
  ]
  await page.evaluate(
    (hist) => localStorage.setItem('maw-chat-history', JSON.stringify(hist)),
    SEED_HISTORY,
  )
  await pause(page, 600)

  // Reload — show that history survives the page lifecycle.
  await page.reload()
  await page.waitForLoadState('networkidle')
  await ensureWidgetOpen(page)
  await expect(page.locator('text=/hello malcolm/').first()).toBeVisible({ timeout: 5_000 })
  await pause(page, 2500)
})
