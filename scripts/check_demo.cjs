const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE_PATH});
  try {
    for(const lang of ['da','en','fi','sv','no','de']){
      const page = await browser.newPage({viewport:{width:lang==='en'?1280:375,height:870}});
      const calls=[];
      page.setDefaultTimeout(4500);
      await page.route('**/*',route=>{
        const url=new URL(route.request().url());
        if(url.pathname==='/rest/v1/rpc/request_demo'){
          calls.push(route.request().postDataJSON());
          return route.fulfill({status:calls.length===1?429:200,json:true});
        }
        if(url.hostname!=='camp-planner.online') return route.abort();
        return route.fulfill({path:path.join(root,url.pathname.endsWith('/')?url.pathname+'index.html':url.pathname)});
      });
      await page.goto('https://camp-planner.online/'+(lang==='en'?'':lang+'/'));
      await page.click('[data-consent="declined"]');
      await page.locator('.hero-ctas a[href$="#request-demo"]').first().click();
      const form=page.locator('.demo-request');
      assert.equal(await form.evaluate(f=>f.scrollWidth<=f.clientWidth),true);
      await form.locator('[name=full_name]').fill('Test Person');
      await form.locator('[name=email]').fill('test@example.invalid');
      await form.locator('[name=phone]').fill('no');
      await form.locator('button').click();
      assert.equal(calls.length,0);
      await form.locator('[name=phone]').fill('+45 12345678');
      await form.locator('button').click();
      assert.equal(calls.length,0);
      await form.locator('[name=contact_confirmed]').check();
      await form.locator('button').click();
      await form.locator('[role=status]').waitFor();
      assert.equal(await form.locator('[role=status]').textContent(),await form.locator('.failure').textContent());
      await form.locator('button').click();
      await form.locator('button').waitFor({state:'hidden'});
      assert.equal(await form.locator('[role=status]').textContent(),await form.locator('.success').textContent());
      assert.deepEqual(calls[1],{p_name:'Test Person',p_email:'test@example.invalid',p_phone:'+45 12345678',p_contact_confirmed:true});
      await page.close();
      console.log(lang,'passed');
    }
  } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
