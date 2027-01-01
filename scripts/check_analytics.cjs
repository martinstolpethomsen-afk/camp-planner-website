// Run with Playwright installed or NODE_PATH pointing to its runtime directory.
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');

(async () => {
  const browser = await chromium.launch({ headless: true, channel: process.env.BROWSER_CHANNEL || 'msedge' });
  try {
    async function scenario({ saved = {}, host = 'camp-planner.online', mobile = false } = {}) {
      const context = await browser.newContext({ viewport: mobile ? { width: 390, height: 844 } : { width: 1365, height: 900 } });
      const google = [];
      await context.addInitScript((entries) => {
        if (!sessionStorage.getItem('seeded')) {
          for (const [key, value] of Object.entries(entries)) localStorage.setItem(key, value);
          sessionStorage.setItem('seeded', '1');
        }
      }, saved);
      await context.route('**/*', async route => {
        const url = new URL(route.request().url());
        if (url.hostname !== host) {
          if (url.hostname.includes('google')) google.push(url.href);
          return route.fulfill({ status: 200, contentType: 'application/javascript', body: '' });
        }
        const file = path.join(root, url.pathname === '/' ? 'index.html' : decodeURIComponent(url.pathname));
        if (!fs.existsSync(file) || !fs.statSync(file).isFile()) return route.fulfill({ status: 404, body: '' });
        const types = { '.html': 'text/html', '.js': 'application/javascript', '.css': 'text/css', '.png': 'image/png', '.svg': 'image/svg+xml' };
        return route.fulfill({ status: 200, contentType: types[path.extname(file)] || 'application/octet-stream', body: fs.readFileSync(file) });
      });
      const page = await context.newPage();
      await page.goto('https://' + host + '/?email=private@example.com');
      return { context, page, google };
    }
    const fresh = await scenario({ mobile: true });
    assert.equal(fresh.google.length, 0, 'No Google request before consent');
    assert.equal(await fresh.page.locator('[data-choice-analytics]').isChecked(), false);
    assert.equal(await fresh.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'Mobile has no horizontal overflow');
    await fresh.page.locator('[data-consent="declined"]').click();
    await fresh.page.reload();
    assert.equal(fresh.google.length, 0, 'Decline survives reload');
    await fresh.page.locator('[data-open-consent]').first().click();
    await fresh.page.locator('[data-choice-analytics]').check();
    await fresh.page.locator('[data-consent="save"]').click();
    await fresh.page.waitForFunction(() => window.dataLayer?.some(x => x[0] === 'config'));
    const config = await fresh.page.evaluate(() => Array.from(window.dataLayer.find(x => x[0] === 'config')));
    assert.equal(config[1], 'G-19CQPS2HDT');
    assert.equal(config[2].page_location, 'https://camp-planner.online/');
    assert.equal(await fresh.page.evaluate(() => localStorage.getItem('cp-external-content-consent')), 'declined');
    await fresh.context.addCookies([{ name: '_ga', value: 'test', domain: '.camp-planner.online', path: '/' }]);
    await fresh.page.locator('[data-open-consent]').first().click();
    await fresh.page.locator('[data-consent="declined"]').click();
    await fresh.page.waitForFunction(() => !window.dataLayer && localStorage.getItem('cp-analytics-consent') === 'declined');
    assert.equal((await fresh.context.cookies()).some(x => x.name === '_ga'), false, 'Withdrawal removes GA cookie');
    await fresh.context.close();

    const campaign = await scenario({mobile:true, saved:{'cp-analytics-consent':'accepted','cp-external-content-consent':'declined'}});
    for (const [file,source,id] of [['da/traeningslejr.html','facebook','01'],['da/kampsport.html','linkedin','02'],['martial-arts-events.html','linkedin','08']]) {
      const base = 'https://camp-planner.online/' + file;
      const url = base + '?utm_source=' + source + '&utm_medium=social&utm_campaign=kampsport_jan27&utm_content=' + id;
      await campaign.page.goto(url + '&email=private@example.com#private');
      const reported = () => campaign.page.evaluate(() => window.dataLayer.find(x => x[0] === 'config')[2].page_location);
      assert.equal(await reported(), url);
      assert.equal(await campaign.page.locator('h1').count(), 1);
      assert(await campaign.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), file);
      await campaign.page.goto(url + 'private');
      assert.equal(await reported(), base);
    }
    await campaign.context.close();

    const legacy = await scenario({ saved: { 'cp-external-content-consent': 'accepted' } });
    assert.equal(legacy.google.filter(x => x.includes('gtag')).length, 0, 'Legacy HubSpot consent cannot enable GA');
    assert.equal(await legacy.page.locator('[data-choice-analytics]').isChecked(), false);
    await legacy.context.close();

    const accepted = await scenario({ saved: { 'cp-external-content-consent': 'declined', 'cp-analytics-consent': 'accepted' } });
    await accepted.page.waitForFunction(() => !!window.dataLayer);
    assert.equal(await accepted.page.locator('.cp-consent').count(), 0, 'Saved choice respected');
    const other = await accepted.context.newPage();
    await other.goto('https://camp-planner.online/');
    await other.evaluate(() => localStorage.setItem('cp-analytics-consent', 'declined'));
    await accepted.page.waitForFunction(() => !window.dataLayer && window['ga-disable-G-19CQPS2HDT']);
    await accepted.context.close();

    const demo = await scenario({ saved: { 'cp-external-content-consent': 'accepted', 'cp-analytics-consent': 'accepted' } });
    const page = demo.page;
    const events = () => page.evaluate(() => window.dataLayer.filter(x => x[0] === 'event').map(x => x[1]));
    await page.evaluate(() => {
      document.addEventListener('click', e => e.preventDefault(), { once: true });
      document.querySelector('a[href*="book-demo.html"]').click();
      window.scrollTo({top: document.body.scrollHeight, behavior:'instant'});
    });
    await page.waitForFunction(() => window.dataLayer.some(x => x[1] === 'cp_scroll_90'), null, {timeout:5000});
    await page.evaluate(() => window.dispatchEvent(new Event('scroll')));
    assert.deepEqual(await events(), ['cp_demo_click','cp_scroll_25','cp_scroll_50','cp_scroll_75','cp_scroll_90']);
    await page.goto('https://camp-planner.online/book-demo.html');
    await page.route('https://meetings-eu1.hubspot.com/**', route => route.fulfill({ contentType:'text/html', body:'Calendar' }));
    await page.evaluate(() => {
      const box = document.querySelector('.meetings-iframe-container');
      const frame = document.createElement('iframe');
      frame.src = box.dataset.src;
      box.append(frame);
      frame.scrollIntoView({behavior:'instant', block:'center'});
    });
    await page.waitForFunction(() => window.dataLayer.some(x => x[1] === 'cp_calendar_view'), null, {timeout:5000});
    await page.evaluate(() => window.dispatchEvent(new MessageEvent('message', {
      origin:'https://meetings-eu1.hubspot.com', source:window, data:{meetingBookSucceeded:true}
    })));
    assert.ok(!(await events()).includes('cp_demo_booked'));
    await page.frame({url:/meetings-eu1/}).evaluate(() => {
      for (let i=0;i<2;i++) parent.postMessage({meetingBookSucceeded:true, email:'test@example.invalid'}, 'https://camp-planner.online');
    });
    await page.waitForFunction(() => window.dataLayer.some(x => x[1] === 'cp_demo_booked'), null, {timeout:5000});
    assert.deepEqual((await events()).filter(x => !x.startsWith('cp_scroll')), ['cp_calendar_view','cp_demo_booked']);
    assert.ok(!await page.evaluate(() => JSON.stringify(window.dataLayer).includes('test@example.invalid')));
    await demo.context.close();

    const preview = await scenario({ host: 'preview.vercel.app', saved: { 'cp-analytics-consent': 'accepted' } });
    assert.equal(preview.google.filter(x => x.includes('gtag')).length, 0, 'Previews do not pollute analytics');
    await preview.context.close();
    console.log('PASS: consent, persistence, migration, withdrawal, cross-tab revocation, URL sanitization, preview exclusion and mobile layout. Google requests mocked; no data sent.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
