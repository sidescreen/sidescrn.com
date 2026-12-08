// npm install --no-save --package-lock=false playwright-core
// npx playwright-core install chromium
// node --test .github/tests/downloads.cjs
const assert = require('node:assert/strict');
const {test} = require('node:test');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

const latest = 'https://github.com/sidescreen/sidescrn.com/releases/latest/download/';
const files = ['SideScreen-Windows-x86_64.exe', 'SideScreen-Linux-x86_64.tar.gz'];

for (const language of ['en', 'zh']) {
  test(language + ' homepage layout and downloads', async t => {
    const browser = await chromium.launch();
    t.after(() => browser.close());
    const page = await browser.newPage({javaScriptEnabled: false});
    const home = pathToFileURL(path.join(__dirname, '../..', language === 'en' ? 'en' : '', 'index.html')).href;
    await page.route('https://**', route => route.abort());
    await page.route(latest + '*', route => route.fulfill({
      headers: {'Content-Disposition': 'attachment; filename="' + route.request().url().split('/').pop() + '"'},
      contentType: 'application/octet-stream', body: 'sample',
    }));
    await page.goto(home);
    for (const width of [320, 390, 768, 1024, 1440]) {
      await page.setViewportSize({width, height: 800});
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      const photo = await page.locator('.cover-photo img').boundingBox();
      assert.ok(photo.x >= 16 && width - photo.x - photo.width >= 16,
        'the product photo has a visible margin on both sides at ' + width + 'px');
      for (const filename of files) {
        assert.ok((await page.locator('a[href="' + latest + filename + '"]').boundingBox()).height >= 44);
      }
    }
    for (const filename of files) {
      const link = page.locator('a[href="' + latest + filename + '"]');
      const [download] = await Promise.all([page.waitForEvent('download'), link.press('Enter')]);
      assert.equal(download.url(), latest + filename);
      assert.equal(download.suggestedFilename(), filename);
      assert.equal(page.url(), home);
    }
  });
}
