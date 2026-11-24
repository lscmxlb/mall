const { chromium } = require('/home/ls/.npm-global/lib/node_modules/playwright');
(async () => {
  const browser = await chromium.launch({
    executablePath: '/home/ls/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome',
    args: ['--no-sandbox'],
  });
  const page = await browser.newPage({ viewport: { width: 1800, height: 1200 }, deviceScaleFactor: 1.5 });
  await page.goto('http://127.0.0.1:8899/overview.html', { waitUntil: 'networkidle' });
  await page.waitForTimeout(500);
  await page.screenshot({ path: __dirname + '/shots/overview.png', fullPage: true });
  console.log('saved overview');
  await browser.close();
})();
