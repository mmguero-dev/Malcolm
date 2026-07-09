import { test, expect, BrowserContext } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { openWidget, ask, pause } from './helpers'

// Demo Act 6.1 — fire a fresh /ask, then open Langfuse in a separate
// browser context loaded with the saved SSO session, click the topmost
// trace row, and hold for the viewer to read the span tree.

const LANGFUSE_URL = process.env.LANGFUSE_URL ?? 'https://langfuse.dev.asgard.lan'
const LANGFUSE_PROJECT_PATH =
  process.env.LANGFUSE_PROJECT_PATH ?? '/project/cmq8hnwyc00138507putktfrh/traces'
const STORAGE_PATH = path.resolve(__dirname, '..', 'auth', 'langfuse.json')

test('act 6.1 — langfuse trace surface', async ({ page, browser }) => {
  test.skip(
    !fs.existsSync(STORAGE_PATH),
    `No saved Langfuse session at ${STORAGE_PATH} — run \`just auth-langfuse\` once.`,
  )

  // 1) Fire a fresh query through the Malcolm widget so a new trace lands.
  //    Use a query that triggers auto-navigation so the viewer sees the
  //    routed surface, not just the response card with an "Apply filter"
  //    button. (Filter-style routes require a manual click.)
  await openWidget(page)
  await ask(page, 'show me the SSH dashboard')
  // Wait for the auto-nav (or just pause if no nav happens).
  await page.waitForURL(/dashboards/, { timeout: 20_000 }).catch(() => {})
  await pause(page, 4000) // let the trace propagate to Langfuse

  // 2) Open Langfuse in a dedicated context with the saved SSO session.
  //    A separate context — not just a new tab — is required because the
  //    httpCredentials inherited from playwright.config.ts target Malcolm,
  //    not Langfuse, and storageState must replace (not append) the auth.
  const lfContext: BrowserContext = await browser.newContext({
    storageState: STORAGE_PATH,
    ignoreHTTPSErrors: true,
    viewport: page.viewportSize() ?? { width: 1920, height: 1080 },
    httpCredentials: undefined,
  })
  const lf = await lfContext.newPage()

  await lf.goto(`${LANGFUSE_URL}${LANGFUSE_PROJECT_PATH}`, { waitUntil: 'networkidle' })
  await pause(lf, 2000)

  // 3) Click the topmost trace row, hold on the span tree.
  const firstTrace = lf.locator('table tbody tr').first()
  await expect(firstTrace).toBeVisible({ timeout: 15_000 })
  await firstTrace.click()
  await pause(lf, 4000)

  await lfContext.close()
})
