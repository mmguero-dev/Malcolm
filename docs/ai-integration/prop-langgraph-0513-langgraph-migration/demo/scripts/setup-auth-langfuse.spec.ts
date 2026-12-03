import { test } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

// One-time interactive login to Langfuse. Launches a headed browser, lets
// you complete SSO via SMART AD, then saves the authenticated session to
// auth/langfuse.json. Future renders of act 6.1 reuse this file via
// `test.use({ storageState })` and run unattended.
//
// Run via:  just auth-langfuse
//
// Re-run when the saved session expires (Langfuse session lifetime is
// typically days/weeks).

const LANGFUSE_URL = process.env.LANGFUSE_URL ?? 'https://langfuse.dev.asgard.lan'
const AUTH_DIR = path.resolve(__dirname, '..', 'auth')
const STORAGE_PATH = path.join(AUTH_DIR, 'langfuse.json')

// The shared playwright.config.ts attaches Malcolm's HTTP Basic Auth via
// httpCredentials. Langfuse doesn't use Basic Auth, so unset it here.
test.use({ httpCredentials: undefined })

test('save langfuse SSO session', async ({ page }) => {
  // 5 minutes for the human to complete the SSO dance.
  test.setTimeout(5 * 60_000)

  fs.mkdirSync(AUTH_DIR, { recursive: true })

  console.log('\n=================================================')
  console.log('Opening Langfuse — complete SMART AD SSO sign-in.')
  console.log('Playwright auto-detects the post-login URL and')
  console.log('saves the session to:')
  console.log(`  ${STORAGE_PATH}`)
  console.log('=================================================\n')

  await page.goto(LANGFUSE_URL, { waitUntil: 'domcontentloaded' })

  // Wait until the URL is no longer the sign-in page. Langfuse uses
  // `/auth/sign-in` for the SSO flow; the SMART AD provider may bounce
  // through additional intermediate URLs before landing back at Langfuse.
  await page.waitForURL(
    (url) => {
      const u = url.toString()
      return (
        u.startsWith(LANGFUSE_URL) &&
        !u.includes('/auth/') &&
        !u.includes('/sign-in')
      )
    },
    { timeout: 5 * 60_000 },
  )

  await page.waitForLoadState('networkidle')

  await page.context().storageState({ path: STORAGE_PATH })
  console.log(`\n✓ Session saved. You can close this browser window.\n`)
})
