const { chromium } = require('/home/ls/.npm-global/lib/node_modules/playwright');

const BASE = 'http://127.0.0.1:8899';
const OUT = __dirname + '/shots';

const PAGES = [
  ['a-dashboard.html', 'a-dashboard'],
  ['a-orders.html', 'a-orders'],
  ['a-product.html', 'a-product'],
  ['b-dashboard.html', 'b-dashboard'],
  ['b-orders.html', 'b-orders'],
  ['b-product.html', 'b-product'],
  ['c-dashboard.html', 'c-dashboard'],
  ['c-orders.html', 'c-orders'],
  ['c-product.html', 'c-product'],
];

(async () => {
  const browser = await chromium.launch({
    executablePath: '/home/ls/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome',
    args: ['--no-sandbox', '--font-render-hinting=none'],
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
  for (const [file, name] of PAGES) {
    await page.goto(`${BASE}/${file}`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(300);
    await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: true });
    console.log('saved', name);
  }
  await browser.close();
})();
