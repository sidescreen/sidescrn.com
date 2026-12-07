// npm install --no-save --package-lock=false playwright-core
// npx playwright-core install chromium
// node --test .github/tests/downloads.cjs
const assert = require('node:assert/strict');
const {test} = require('node:test');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

const origin = 'https://download.sidescrn.com';
const files = {windows: 'SideScreen-Windows-x86_64.exe', linux: 'SideScreen-Linux-x86_64.tar.gz'};
const release = {version: 'v1.2.3', windows: 'releases/v1.2.3/' + files.windows, linux: 'releases/v1.2.3/' + files.linux};

for (const language of ['en', 'zh']) {
  test(language + ' homepage downloads', async t => {
    const browser = await chromium.launch();
    t.after(() => browser.close());
    const page = await browser.newPage();
    const manifest = origin + '/latest.json';
    const home = pathToFileURL(path.join(__dirname, '../..', language === 'en' ? 'en' : '', 'index.html')).href;
    const requests = [];
    page.on('request', request => {
      if (request.url().startsWith('https:')) requests.push(request.url());
    });
    await page.route('https://**', route => route.abort());
    await page.route(origin + '/releases/**', route => route.fulfill({
      headers: {'Content-Disposition': 'attachment; filename="' + route.request().url().split('/').pop() + '"'},
      contentType: 'application/octet-stream', body: 'sample',
    }));

    let reply = route => route.fulfill({status: 404, headers: {'Access-Control-Allow-Origin': '*'}});
    await page.route(manifest, route => reply(route));
    await page.goto(home);
    const windows = page.locator('[data-download="windows"]');
    const status = page.getByRole('status');
    for (const width of [320, 390, 768, 1024, 1440]) {
      await page.setViewportSize({width, height: 800});
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      assert.ok((await windows.boundingBox()).height >= 44);
    }
    assert.deepEqual(requests, []);

    await windows.focus();
    await page.keyboard.press('Enter');
    await status.getByText(language === 'en' ? /first release/ : /尚未发布/).waitFor();

    reply = route => route.abort();
    await windows.click();
    const error = status.getByText(language === 'en' ? /try again/ : /稍后重试/);
    await error.waitFor();

    const json = data => route => route.fulfill({json: data, headers: {'Access-Control-Allow-Origin': '*'}});
    for (const invalid of [{...release, windows: 'https://example.invalid/file'}, {...release, version: 'v01.2.3'}]) {
      reply = json(invalid);
      await Promise.all([page.waitForResponse(manifest), windows.click()]);
      await error.waitFor();
    }

    reply = json(release);
    for (const platform of ['windows', 'linux']) {
      const [download] = await Promise.all([page.waitForEvent('download'), page.locator('[data-download="' + platform + '"]').click()]);
      assert.equal(download.url(), origin + '/' + release[platform]);
      assert.equal(download.suggestedFilename(), files[platform]);
      assert.equal(page.url(), home);
    }
    assert.equal(requests.filter(url => url === manifest).length, 6);
    assert.deepEqual(requests.filter(url => url !== manifest), [origin + '/' + release.windows, origin + '/' + release.linux]);
  });
}
