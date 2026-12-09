// npm install --no-save --package-lock=false playwright-core
// npx playwright-core install chromium
// node --test .github/tests/downloads.cjs
const assert = require('node:assert/strict');
const {test} = require('node:test');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

const releases = 'https://github.com/sidescreen/sidescrn.com/releases/';
const downloads = [
  releases + 'latest/download/SideScreen-Windows-x86_64.exe',
  releases + 'latest/download/SideScreen-Linux-x86_64.tar.gz',
  releases + 'download/v0.1.2/SideScreen-macOS-arm64.dmg',
];

for (const language of ['en', 'zh']) {
  test(language + ' homepage layout and downloads', async t => {
    const browser = await chromium.launch();
    t.after(() => browser.close());
    const page = await browser.newPage({javaScriptEnabled: false});
    const home = pathToFileURL(path.join(__dirname, '../..', language === 'zh' ? 'zh' : '', 'index.html')).href;
    await page.route('https://**', route => route.abort());
    await page.route(releases + '**', route => route.fulfill({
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
      for (const url of downloads) {
        assert.ok((await page.locator('a[href="' + url + '"]').boundingBox()).height >= 44);
      }
    }
    for (const url of downloads) {
      const link = page.locator('a[href="' + url + '"]');
      const [download] = await Promise.all([page.waitForEvent('download'), link.press('Enter')]);
      assert.equal(download.url(), url);
      assert.equal(download.suggestedFilename(), url.split('/').pop());
      assert.equal(page.url(), home);
    }
  });
}
