const path = require('path');
const { chromium } = require('../../strategic-research-os-demo/node_modules/playwright-core');

const BASE_URL = process.argv[2] || 'http://127.0.0.1:8803/';
const PASSCODE = process.argv[3] || 'palm2026';

(async () => {
  const browser = await chromium.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true,
    args: ['--no-proxy-server', '--disable-gpu'],
  });
  try {
    const page = await (await browser.newContext({ viewport: { width: 1440, height: 920 } })).newPage();
    const errs = [];
    page.on('pageerror', (e) => errs.push(e.message));
    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await page.waitForSelector('[data-submit-unlock]', { timeout: 6000 });
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(__dirname, 'audit_v4', '15_v42_cloud_passcode_gate.png') });

    // Test wrong code error message
    await page.fill('[data-submit-unlock] input[name="code"]', 'wrong-pass');
    await page.click('[data-submit-unlock] button[type="submit"]');
    await page.waitForFunction(() => (document.querySelector('[data-unlock-error]')?.textContent || '').includes('不正确'), { timeout: 4000 });

    // Unlock with valid passcode
    await page.fill('[data-submit-unlock] input[name="code"]', PASSCODE);
    await page.click('[data-submit-unlock] button[type="submit"]');
    await page.waitForSelector('.overview-page .track-card', { timeout: 8000 });

    // Open Agent Config drawer and verify Cloud Readonly Security Banner + Logout button
    await page.locator('.topbar [data-open-agent-config]').click();
    await page.waitForSelector('[data-auth-logout]', { timeout: 5000 });
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(__dirname, 'audit_v4', '16_v42_cloud_readonly_config.png') });

    // Test logout re-locks screen immediately
    await page.locator('[data-auth-logout]').click();
    await page.waitForSelector('[data-submit-unlock]', { timeout: 5000 });

    if (errs.length) throw new Error(errs.join('; '));
    console.log('CLOUD_GATE_PLAYWRIGHT_PASS');
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error('FAIL:', e.message);
  process.exit(1);
});
