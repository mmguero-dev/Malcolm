import { Page, expect } from '@playwright/test'

// Selectors are sourced from .env so a single edit applies to every spec.
// Each constant takes the .env value when set, else falls back to a chain
// of common candidates (`A, B, C` in Playwright is a CSS comma selector).
const sel = (k: string, fallback: string) => process.env[k] ?? fallback

// Defaults match the real Malcolm widget DOM (maw- class prefix, no
// Shadow DOM, no data-testid layer). Override via .env if the widget
// surface ever drifts.
export const WIDGET_BUTTON = sel('WIDGET_FAB_SELECTOR', '.maw-btn')
// .maw-panel exists from page-load with `display: none`; the widget JS
// adds `.open` to flip it to `display: flex`. Match `.maw-panel.open` so
// `toBeVisible()` waits for the click handler to run.
export const WIDGET_PANEL = sel('WIDGET_PANEL_SELECTOR', '.maw-panel.open')
export const WIDGET_INPUT = sel('WIDGET_INPUT_SELECTOR', '.maw-input')
export const WIDGET_SEND = sel('WIDGET_SEND_SELECTOR', '.maw-submit')
export const WIDGET_RESPONSE = sel('WIDGET_RESPONSE_SELECTOR', '.maw-msg-bot')
export const WIDGET_RESIZE_HANDLE = sel('WIDGET_RESIZE_HANDLE_SELECTOR', '.maw-resize')
export const WIDGET_COLLAPSE = sel('WIDGET_COLLAPSE_SELECTOR', '.maw-collapse')
export const WIDGET_CMD_POPUP = sel('WIDGET_CMD_POPUP_SELECTOR', '.maw-cmd-popup')
export const WIDGET_THINKING = sel('WIDGET_THINKING_SELECTOR', '.maw-msg-thinking')

/**
 * Click the FAB. The widget binds `mousedown` on the button and `mouseup`
 * on the document with drag-detection in between; Playwright's `.click()`
 * doesn't reliably trigger the document-level handler, so we drive the
 * mouse explicitly with separate down/up at the button's center.
 */
export async function clickFab(page: Page) {
  const fab = page.locator(WIDGET_BUTTON).first()
  await expect(fab).toBeVisible({ timeout: 10_000 })
  const box = await fab.boundingBox()
  if (!box) throw new Error('FAB has no bounding box — not rendered?')
  const cx = box.x + box.width / 2
  const cy = box.y + box.height / 2
  await page.mouse.move(cx, cy)
  await page.mouse.down()
  await page.mouse.up()
}

/**
 * Open the widget, idempotently. The widget restores `panel.open` from
 * localStorage during boot — if state says it was open last time, the
 * panel will already be visible after page load, and clicking the FAB
 * would close it. So we open only when the panel is not already visible.
 */
export async function ensureWidgetOpen(page: Page) {
  // Widget mounts only after /mapi/ai/v1/status returns {enabled:true},
  // which is a same-origin fetch after page load — wait for the FAB to
  // appear in DOM as the signal that boot() has completed.
  await page.locator(WIDGET_BUTTON).first().waitFor({ state: 'visible', timeout: 15_000 })
  const panel = page.locator(WIDGET_PANEL).first()
  if (!(await panel.isVisible())) {
    await clickFab(page)
  }
  await expect(panel).toBeVisible()
}

export async function openWidget(page: Page) {
  await page.goto('/')
  await page.waitForLoadState('networkidle')
  await ensureWidgetOpen(page)
}

export async function ask(page: Page, query: string) {
  await page.locator(WIDGET_INPUT).first().fill(query)
  await page.locator(WIDGET_SEND).first().click()
  await page.waitForResponse(
    (r) => r.url().includes('/mapi/ai/v1/ask') && r.status() === 200,
    { timeout: 60_000 },
  )
}

export async function pause(page: Page, ms: number) {
  await page.waitForTimeout(ms)
}

export async function highlight(page: Page, selector: string) {
  await page.locator(selector).first().evaluate((el: HTMLElement) => {
    el.style.outline = '3px solid #ff6b00'
    el.style.transition = 'outline 200ms ease-in'
  })
}

export async function clearHighlight(page: Page, selector: string) {
  await page.locator(selector).first().evaluate((el: HTMLElement) => {
    el.style.outline = ''
  })
}
