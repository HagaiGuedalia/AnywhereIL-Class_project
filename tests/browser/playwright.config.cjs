module.exports = {
  testDir: '.', testMatch: '*.spec.cjs', workers: 1, retries: 0,
  reporter: 'list', use: { baseURL: 'http://127.0.0.1:3100', headless: true, channel: process.env.PLAYWRIGHT_CHANNEL || undefined },
  webServer: { command: 'node server.cjs', url: 'http://127.0.0.1:3100', reuseExistingServer: false }
};
