const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
  testDir: '.', testMatch: '*.spec.cjs', workers: 1, retries: 0,
  timeout: 30000, expect: { timeout: 7000 },
  reporter: process.env.RESULT_JSON ? [['list'],['json',{outputFile:process.env.RESULT_JSON}]] : 'list',
  use: { baseURL: process.env.BASE_URL || 'http://127.0.0.1:3001', headless: true,
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined, trace: 'off', screenshot: 'off' }
});
