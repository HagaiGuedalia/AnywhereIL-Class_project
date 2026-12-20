const { test, expect } = require('@playwright/test');
const {account,approvedHost,attachAccount}=require('./helpers.cjs');

test('22 primary screens render within 3 seconds on a defined emulated mobile 4G profile',async({page},testInfo)=>{
  test.setTimeout(60000);
  const guest=await account(),host=await approvedHost();
  const cdp=await page.context().newCDPSession(page),samples=[];
  try{
    await page.setViewportSize({width:360,height:844});
    await cdp.send('Network.enable');await cdp.send('Network.setCacheDisabled',{cacheDisabled:true});
    await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:150,downloadThroughput:1600000/8,uploadThroughput:750000/8,connectionType:'cellular4g'});
    await cdp.send('Emulation.setCPUThrottlingRate',{rate:4});
    async function measure(route,selector){
      const started=Date.now();await page.goto('/?measurement='+Date.now()+'#'+route);await expect(page.locator(selector)).toBeVisible();
      samples.push({route,ready_ms:Date.now()-started});
    }
    await measure('home','#main h1');await measure('register/guest','form[data-form=register]');
    await page.context().addCookies((await guest.api.storageState()).cookies);
    await measure('new-request','form[data-form=request]');await measure('profile','form[data-form=profile]');
    await page.context().addCookies((await host.api.storageState()).cookies);
    // A clean database legitimately renders an empty, zero-height card grid.
    // The visible filter proves the matches screen is interactive in both states.
    await measure('matches','#requestSearch');
    await testInfo.attach('mobile-4g-samples',{body:JSON.stringify({profile:'360x844;150ms RTT;1.6Mbps down;750Kbps up;4xCPU;cacheoff',samples,limitations:'Chromium emulation on local server, not physical 4G or production'},null,2),contentType:'application/json'});
    console.log('MOBILE_4G_SAMPLES='+JSON.stringify(samples));
    expect(samples.filter(s=>s.ready_ms>=3000),'All measured primary screens ready below3000ms').toEqual([]);
  }finally{await cdp.detach();await guest.api.dispose();await host.api.dispose();}
});

test('23 registration controls support keyboard-only traversal and visible focus',async({page})=>{
  await page.goto('/#register/guest');await expect(page.locator('form[data-form=register]')).toBeVisible();
  const names=new Set();let reachedSubmit=false;
  for(let i=0;i<45;i++){
    await page.keyboard.press('Tab');
    const focused=await page.evaluate(()=>{
      const el=document.activeElement,style=getComputedStyle(el);
      return {name:el.getAttribute('name'),inForm:!!el.closest('form[data-form=register]'),tag:el.tagName,type:el.type,
        visible:style.outlineStyle!=='none'&&parseFloat(style.outlineWidth)>0};
    });
    if(focused.inForm){expect(focused.visible,'Keyboard focus indicator present').toBeTruthy();if(focused.name)names.add(focused.name);if(focused.tag==='BUTTON'&&focused.type==='submit'){reachedSubmit=true;break;}}
  }
  for(const name of ['full_name','phone','institution_id','email','password','privacy_consent'])expect(names.has(name),`${name} reachable by Tab`).toBeTruthy();
  expect(reachedSubmit).toBeTruthy();
});
