// Explicit user-guide capture of public/synthetic data only; never a login form.
const { chromium }=require('@playwright/test');
const {BASE,account,createRequest,attachAccount,checked}=require('./helpers.cjs');
(async()=>{
 const browser=await chromium.launch({headless:true});
 const context=await browser.newContext({baseURL:BASE,viewport:{width:1440,height:1000}});
 const page=await context.newPage();
 const out=process.env.CAPTURE_DIR||'/captures';
 const guest=await account();
 try{
  await page.goto(BASE+'/#home');await page.locator('#main h1').waitFor();
  await page.screenshot({path:out+'/full-home.png',fullPage:true});
  await checked(await guest.api.patch('/api/profile',{data:{full_name:'אורח הדגמה למדריך'}}));
  await createRequest(guest,{notes:'בקשת אירוח לדוגמה — נתונים סינתטיים בלבד'});
  await attachAccount(page,guest);
  await page.goto(BASE+'/#dashboard');await page.locator('.welcome').waitFor();
  await page.screenshot({path:out+'/full-dashboard.png',fullPage:true});
  console.log('Captured public home and synthetic guest dashboard.');
 }finally{await guest.api.dispose();await browser.close();}
})().catch(()=>{console.error('Synthetic screenshots could not be completed');process.exit(1);});
