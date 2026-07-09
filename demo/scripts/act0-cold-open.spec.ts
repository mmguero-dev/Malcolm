import { test } from '@playwright/test'
import { WIDGET_BUTTON, pause } from './helpers'

// Demo-spec act0 — cold open. Landing page, idle widget, slow camera moves.

test('act 0 — cold open', async ({ page }) => {
  await page.goto('/')
  await page.waitForLoadState('networkidle')
  await pause(page, 2500)

  // Slow scroll down + back up to telegraph "this is a real product"
  await page.evaluate(() => window.scrollTo({ top: 600, behavior: 'smooth' }))
  await pause(page, 2500)
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' }))
  await pause(page, 1500)

  // Hover the widget FAB so the wheel-spin animation plays
  const fab = page.locator(WIDGET_BUTTON).first()
  if (await fab.count()) {
    await fab.hover()
    await pause(page, 2500)
  }
})
