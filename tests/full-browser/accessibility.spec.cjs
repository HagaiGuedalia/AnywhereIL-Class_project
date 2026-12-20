const { test, expect } = require('@playwright/test');
const AxeBuilder = require('@axe-core/playwright').default;
const { account, approvedHost, adminContext, attachAccount } = require('./helpers.cjs');

test('21 automated WCAG scan covers public, guest, host and administration screens', async ({page},testInfo) => {
  test.setTimeout(120000);
  const guest=await account(),host=await approvedHost(),admin=await adminContext();
  const scans=[];
  async function scan(route) {
    // A fresh query forces application bootstrap; a hash-only navigation may
    // otherwise leave the previous page rendered while its API call is pending.
    await page.goto('/?axe='+encodeURIComponent(route)+'#'+route);await expect(page.locator('#main')).toBeVisible();
    if(route==='admin/users') {
      const filters=page.locator('form[data-form=admin-filter]');
      await filters.locator('[name=search]').fill(guest.email);
      await filters.locator('button').click();
      await expect(page.locator('#adminUsers tr')).toHaveCount(1);
    }
    if(route==='admin/hosts') await page.locator('#hostEditor summary').click();
    const result=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();
    scans.push({route,violations:result.violations.map(v=>({id:v.id,impact:v.impact,count:v.nodes.length,description:v.description}))});
  }
  try {
    for(const route of ['home','login','register/guest','register/host','terms','privacy','accessibility','support','unsubscribe'])await scan(route);
    await attachAccount(page,guest);
    for(const route of ['dashboard','profile','new-request','requests','notifications','support','hosts','assistant','feedback'])await scan(route);
    await attachAccount(page,host);
    for(const route of ['matches','schedule','invitation'])await scan(route);
    await attachAccount(page,{api:admin});
    for(const route of ['admin/overview','admin/users','admin/hosts','admin/institutions','admin/support','admin/requests','admin/feedback','admin/audit','admin/invitations','admin/delivery'])await scan(route);
    await testInfo.attach('axe-summary',{body:JSON.stringify(scans,null,2),contentType:'application/json'});
    const critical=scans.flatMap(s=>s.violations.filter(v=>v.impact==='critical').map(v=>({route:s.route,...v})));
    expect(critical,'Zero critical axe violations across tested rendered screens').toEqual([]);
    const serious=scans.flatMap(s=>s.violations.filter(v=>v.impact==='serious').map(v=>({route:s.route,...v})));
    console.log('AXE_SERIOUS_FINDINGS='+JSON.stringify(serious));
    expect(serious,'No serious axe findings, including AA color contrast').toEqual([]);
  } finally {await guest.api.dispose();await host.api.dispose();await admin.dispose();}
});
