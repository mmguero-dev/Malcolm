import { test } from '@playwright/test'
import { openWidget, ensureWidgetOpen, pause, WIDGET_INPUT } from './helpers'

// Demo Act 2.3 — slash-command autocomplete + /open + /filter.
// Critical: after /open dns lands us on /dashboards, we use
// ensureWidgetOpen (NOT openWidget) so we don't goto('/') and lose context.

test('act 2.3 — slash commands', async ({ page }) => {
  await openWidget(page)
  const input = page.locator(WIDGET_INPUT).first()

  // Autocomplete dropdown
  await input.click()
  await input.type('/', { delay: 200 })
  await pause(page, 1500)

  // /open dns → navigates to a DNS dashboard
  await input.fill('')
  await input.type('/open dns', { delay: 80 })
  await pause(page, 600)
  await page.keyboard.press('Enter')
  await page.waitForResponse((r) => r.url().includes('/mapi/ai/v1/ask'), { timeout: 30_000 })
  await page.waitForURL(/dashboards/, { timeout: 20_000 })
  // Wait for the dashboard JS to settle so the viewer sees real charts
  await page.waitForLoadState('networkidle', { timeout: 30_000 }).catch(() => {})
  await pause(page, 4500)

  // /filter — widget persists across nav (injected by nginx sub_filter).
  // Use ensureWidgetOpen so we DON'T navigate back to "/".
  await ensureWidgetOpen(page)
  const input2 = page.locator(WIDGET_INPUT).first()
  await input2.click()
  await input2.fill('')
  await input2.type('/filter last 7 days', { delay: 80 })
  await pause(page, 600)
  await page.keyboard.press('Enter')
  await page.waitForResponse((r) => r.url().includes('/mapi/ai/v1/ask'), { timeout: 30_000 })
  await pause(page, 3500)
})
