import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  testMatch: /.*\.spec\.ts/,
  timeout: 155000,
  workers: 1,
  expect: { timeout: 25000 },
  use: {
    baseURL: process.env.APP_URL || 'http://127.0.0.1:8765',
    viewport: { width: 1440, height: 900 },
    channel: process.env.BROWSER_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined),
    actionTimeout: 15000,
    navigationTimeout: 20000,
    screenshot: 'only-on-failure',
  },
})
