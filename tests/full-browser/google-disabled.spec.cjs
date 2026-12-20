const {test,expect}=require('@playwright/test');
const {BASE}=require('./helpers.cjs');

test('24 disabled Google integration makes no external requests and safely rejects a callback',async({page})=>{
  const external=[];
  page.on('request',request=>{const url=new URL(request.url());if(['http:','https:'].includes(url.protocol)&&url.origin!==new URL(BASE).origin)external.push(url.origin);});
  await page.goto('/#login');await expect(page.locator('form[data-form=login]')).toBeVisible();
  const config=await page.request.get('/api/auth/google/config');expect(config.status()).toBe(200);expect((await config.json()).enabled).toBe(false);
  await expect(page.locator('[data-google-login]')).toHaveCount(0);
  await page.evaluate(()=>sessionStorage.setItem('aiil-google-pending','1'));
  await page.goto('/?code=synthetic-invalid-code&google_callback=1#google-callback');
  await expect(page.locator('#main')).toContainText('כניסת Google אינה פעילה');
  expect(new URL(page.url()).searchParams.has('code')).toBe(false);
  expect(await page.evaluate(()=>Object.keys(sessionStorage).some(key=>key.startsWith('aiil-google-')))).toBe(false);
  expect((await page.request.get('/api/auth/me')).status()).toBe(401);
  expect(external).toEqual([]);
});
