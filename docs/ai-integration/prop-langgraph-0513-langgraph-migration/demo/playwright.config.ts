import { defineConfig, devices } from '@playwright/test'
import dotenv from 'dotenv'
import path from 'node:path'

dotenv.config({ path: path.resolve(__dirname, '.env') })

const env = (k: string, d: string) => process.env[k] ?? d
const num = (k: string, d: number) => Number(process.env[k] ?? d)

export default defineConfig({
  testDir: './scripts',
  // Playwright clears outputDir at the start of every test run. Keep this
  // completely outside ./output/ so the orchestrator's rendered mp4s and
  // _normalized/ cache survive incidental Playwright invocations
  // (e.g. `just auth-langfuse`).
  outputDir: './.pw-results',
  fullyParallel: false,
  workers: 1,
  reporter: [['list'], ['html', { outputFolder: '.pw-results/html-report', open: 'never' }]],
  timeout: 120_000,
  use: {
    baseURL: env('MALCOLM_URL', 'https://localhost'),
    ignoreHTTPSErrors: true,
    httpCredentials: (process.env.MALCOLM_USER && process.env.MALCOLM_PASSWORD)
      ? { username: process.env.MALCOLM_USER, password: process.env.MALCOLM_PASSWORD }
      : undefined,
    video: {
      mode: 'on',
      size: {
        width: num('DEMO_VIEWPORT_WIDTH', 1920),
        height: num('DEMO_VIEWPORT_HEIGHT', 1080),
      },
    },
    screenshot: 'only-on-failure',
    actionTimeout: 15_000,
    navigationTimeout: 30_000,
    viewport: {
      width: num('DEMO_VIEWPORT_WIDTH', 1920),
      height: num('DEMO_VIEWPORT_HEIGHT', 1080),
    },
    launchOptions: {
      slowMo: num('DEMO_SLOWMO', 250),
      args: ['--disable-web-security'],
    },
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
