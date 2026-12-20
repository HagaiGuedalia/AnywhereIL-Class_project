const { test, expect } = require('@playwright/test');
const { PASSWORD, uid, checked, account, adminContext, approvedHost, friday, createRequest, attachAccount } = require('./helpers.cjs');
const form = (page, name) => page.locator(`form[data-form="${name}"]`);
async function go(page, route) { await page.goto('/#'+route); await expect(page.locator('#main')).toBeVisible(); }
async function submit(node) { await node.locator('button').last().click(); }

// All workflows use Chromium, the actual nginx proxy/API and persistent SQLite.
test('06 public page is Hebrew RTL, usable on a narrow mobile viewport and navigable', async ({page}) => {
  await page.setViewportSize({width:360,height:844});
  await go(page,'home');
  await expect(page.locator('html')).toHaveAttribute('lang','he');
  await expect(page.locator('html')).toHaveAttribute('dir','rtl');
  await expect(page.locator('#main h1')).toContainText('מקום');
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBeTruthy();
  await page.locator('a[href="#register/guest"]').first().click();
  await expect(form(page,'register')).toBeVisible();
});

test('07 real login rejects incorrect password, creates HttpOnly session and revokes logout', async ({page}) => {
  const guest=await account();
  try {
    await go(page,'login'); const login=form(page,'login');
    await login.locator('[name=email]').fill(guest.email);
    await login.locator('[name=password]').fill('IncorrectPassword-2026!'); await submit(login);
    await expect(login.locator('[role=alert]')).toBeVisible();
    await login.locator('[name=password]').fill(guest.password); await submit(login);
    await expect(page.locator('[data-action=logout]')).toBeVisible();
    const cookie=(await page.context().cookies()).find(c=>c.name==='anywhereil_dev_session');
    expect(cookie.httpOnly).toBeTruthy(); expect(cookie.sameSite).toBe('Lax');
    expect(await page.evaluate(()=>document.cookie.includes('anywhereil_dev_session'))).toBeFalsy();
    expect(await page.evaluate(()=>Object.keys(localStorage).some(k=>/token|session/i.test(k)))).toBeFalsy();
    await page.locator('[data-action=logout]').click();
    await expect(page.locator('a[href="#login"]').first()).toBeVisible();
    expect((await page.request.get('/api/auth/me')).status()).toBe(401);
  } finally {await guest.api.dispose();}
});

test('08 guest self-registration persists institution and cannot choose admin', async ({page}) => {
  const email=`ui-${uid()}@example.test`;
  await go(page,'register/guest'); const register=form(page,'register');
  await register.locator('[name=full_name]').fill('אורח בדיקת הרשמה');
  await register.locator('[name=phone]').fill('0500000000');
  await register.locator('[name=institution_id]').selectOption('1');
  await register.locator('[name=email]').fill(email);
  await register.locator('[name=password]').fill(PASSWORD);await register.locator('[name=privacy_consent]').check();
  await expect(register.locator('[name=role]')).toHaveValue('guest');
  await submit(register); await expect(page.locator('[data-action=logout]')).toBeVisible();
  const {user}=await checked(await page.request.get('/api/auth/me'));
  expect(user.email).toBe(email);expect(user.institution_id).toBe(1);expect(user.role).toBe('guest');
  await page.reload();await expect(page.locator('[data-action=logout]')).toBeVisible();
});

test('09 host registration waits for real administrator approval through the UI', async ({page}) => {
  const email=`ui-host-${uid()}@example.test`;
  await go(page,'register/host'); const register=form(page,'register');
  await register.locator('[name=full_name]').fill('משפחת בדיקת אישור');
  await register.locator('[name=phone]').fill('0500000000');
  await register.locator('[name=city]').selectOption('ירושלים');
  await register.locator('[name=email]').fill(email);await register.locator('[name=password]').fill(PASSWORD);await register.locator('[name=privacy_consent]').check();
  await submit(register); await expect(page.locator('[data-action=logout]')).toBeVisible();
  const {user}=await checked(await page.request.get('/api/auth/me'));expect(user.status).toBe('pending');
  const hostState=await page.context().storageState();
  const admin=await adminContext();
  try {
    await attachAccount(page,{api:admin});await go(page,'admin/users');
    await page.locator('#adminSearch').fill(email);
    await submit(form(page,'admin-filter'));
    await expect(page.locator('#adminUsers tr')).toHaveCount(1);
    const row=page.locator('#adminUsers tr').filter({hasText:email});
    await row.locator('[data-action=approve-host]').click();
    await expect(row.locator('.badge.approved')).toBeVisible();
    await page.context().clearCookies();await page.context().addCookies(hostState.cookies);
    await page.reload();
    await expect(page.locator('[data-action=logout]')).toBeVisible();
    await go(page,'matches');await expect(page.locator('#main h1')).toContainText('נפגשים');
    expect((await page.request.get('/api/matches')).status()).toBe(200);
  } finally {await admin.dispose();}
});

test('10 profile changes persist across reload and display text safely', async ({page}) => {
  const guest=await account();
  const safeName='<img src=x onerror=alert(1)>';
  let dialogs=0;page.on('dialog',async dialog=>{dialogs++;await dialog.dismiss();});
  try {
    await attachAccount(page,guest);await go(page,'profile');const profile=form(page,'profile');
    await profile.locator('[name=full_name]').fill(safeName);
    await profile.locator('[name=city]').selectOption('ירושלים');
    await profile.locator('[name=about_me]').fill('פרופיל סינתטי שנשמר במסד');
    await submit(profile);await expect(page.locator('#toast')).toContainText('נשמרו');
    await page.reload();await expect(form(page,'profile').locator('[name=full_name]')).toHaveValue(safeName);
    await expect(form(page,'profile').locator('[name=about_me]')).toHaveValue('פרופיל סינתטי שנשמר במסד');
    expect(await page.locator('img[src=x]').count()).toBe(0);expect(dialogs).toBe(0);
    const {profile:saved}=await checked(await guest.api.get('/api/profile'));expect(saved.full_name).toBe(safeName);
  } finally {await guest.api.dispose();}
});

test('11 guest creates a real request and cancellation persists after reload', async ({page}) => {
  const guest=await account();const notes=`בקשה מהדפדפן ${uid()}`;
  try {
    await attachAccount(page,guest);await go(page,'new-request');const request=form(page,'request');
    await request.locator('[name=date]').fill(friday());
    await request.locator('[name=cities]').selectOption(['ירושלים','חיפה']);
    await request.locator('[name=guests_count]').fill('2');
    await request.locator('[name=meals][value=friday_dinner]').check();
    await request.locator('[name=sleeping]').check();await request.locator('[name=notes]').fill(notes);await submit(request);
    const card=page.locator('article.card').filter({hasText:notes});await expect(card).toBeVisible();
    const {items}=await checked(await guest.api.get('/api/requests'));expect(items[0].cities).toEqual(['ירושלים','חיפה']);expect(items[0].sleeping).toBeTruthy();
    page.once('dialog',dialog=>dialog.accept());await card.locator('[data-action=cancel-request]').click();
    await expect(card.locator('.badge.cancelled')).toBeVisible();await page.reload();
    await expect(page.locator('article.card').filter({hasText:notes}).locator('.badge.cancelled')).toBeVisible();
  } finally {await guest.api.dispose();}
});

test('12 invalid request is explained without creating a partial record', async ({page}) => {
  const guest=await account();
  try {
    await attachAccount(page,guest);await go(page,'new-request');const request=form(page,'request');
    await request.locator('[name=date]').fill(friday());await request.locator('[name=cities]').selectOption('ירושלים');await submit(request);
    await expect(request.locator('[role=alert]')).toContainText('סעודה');
    expect((await checked(await guest.api.get('/api/requests'))).items).toHaveLength(0);
  } finally {await guest.api.dispose();}
});

test('13 approved host accepts a match and both real accounts see the scheduled booking', async ({page}) => {
  const guest=await account(),host=await approvedHost();
  try {
    const req=await createRequest(guest,{date:friday(6)});
    await attachAccount(page,host);await go(page,'matches');
    const accept=page.locator(`[data-action=accept][data-id="${req.id}"]`);await expect(accept).toBeVisible();await accept.click();
    await expect(accept).toHaveCount(0);await go(page,'schedule');
    await expect(page.locator('article.card').filter({hasText:`בקשה #${req.id}`})).toContainText(guest.name);
    await page.reload();await expect(page.locator('article.card').filter({hasText:`בקשה #${req.id}`})).toBeVisible();
    await attachAccount(page,guest);await go(page,'requests');
    await expect(page.locator('article.card').filter({hasText:`בקשה #${req.id}`})).toContainText('האירוח אושר');
  } finally {await guest.api.dispose();await host.api.dispose();}
});

test('14 host hides a match only for that host and hiding survives reload', async ({page}) => {
  const guest=await account(),host=await approvedHost(),other=await approvedHost();
  try {
    const req=await createRequest(guest,{date:friday(7)});await attachAccount(page,host);await go(page,'matches');
    const hide=page.locator(`[data-action=hide][data-id="${req.id}"]`);await hide.click();await expect(hide).toHaveCount(0);
    await page.reload();await expect(hide).toHaveCount(0);
    const {items}=await checked(await other.api.get('/api/matches'));expect(items.some(r=>r.id===req.id)).toBeTruthy();
  } finally {await guest.api.dispose();await host.api.dispose();await other.api.dispose();}
});

test('15 notification read state and channel preferences persist without external delivery', async ({page}) => {
  const guest=await account();
  try {
    await createRequest(guest,{date:friday(8)});await attachAccount(page,guest);await go(page,'notifications');
    await page.locator('[data-action=read-notification]').first().click();
    const preferences=form(page,'preferences');await preferences.locator('[name=email]').uncheck();await preferences.locator('[name=whatsapp]').check();await submit(preferences);
    await expect(page.locator('#toast')).toContainText('נשמרו');await page.reload();
    await expect(form(page,'preferences').locator('[name=email]')).not.toBeChecked();await expect(form(page,'preferences').locator('[name=whatsapp]')).toBeChecked();
    expect((await checked(await guest.api.get('/api/notifications'))).items.every(n=>n.read)).toBeTruthy();
    await expect(page.locator('#main')).toContainText('אינן נשלחות');
  } finally {await guest.api.dispose();}
});

test('16 support ticket travels from guest to administrator reply and back', async ({page}) => {
  const guest=await account(),admin=await adminContext();const subject=`פניית בדיקה ${uid()}`;
  try {
    await attachAccount(page,guest);await go(page,'support');const support=form(page,'support');
    await support.locator('[name=subject]').fill(subject);await support.locator('[name=message]').fill('מבקש עזרה בתהליך האירוח בסביבת בדיקה');await submit(support);
    await expect(page.locator('.noticeitem').filter({hasText:subject})).toBeVisible();
    await attachAccount(page,{api:admin});await go(page,'admin/support');
    const ticket=page.locator('article.card').filter({hasText:subject});await ticket.locator('[name=reply]').fill('בדקנו ועזרנו — תשובה סינתטית');await ticket.locator('[name=status]').selectOption('resolved');await submit(ticket.locator('form'));
    await expect(page.locator('article.card').filter({hasText:subject}).locator('.badge.resolved')).toBeVisible();
    await attachAccount(page,guest);await go(page,'support');await expect(page.locator('.noticeitem').filter({hasText:subject})).toContainText('תשובה סינתטית');
  } finally {await guest.api.dispose();await admin.dispose();}
});

test('17 map shows approved city-level hosts and no private contact fields', async ({page}) => {
  const guest=await account(),host=await approvedHost();
  try {
    await attachAccount(page,guest);await go(page,'hosts');
    const card=page.locator('article.card').filter({hasText:host.name});await expect(card).toBeVisible();await expect(card).toContainText('ירושלים');
    await expect(card).not.toContainText(host.email);await expect(card).not.toContainText('0500000000');
    await expect(page.locator('.mapnote')).toContainText('קואורדינטות עירוניות כלליות');
  } finally {await guest.api.dispose();await host.api.dispose();}
});

test('18 assistant runs the configured local provider truthfully through actual authenticated API', async ({page}) => {
  const guest=await account();
  try {
    await attachAccount(page,guest);await go(page,'assistant');const assistant=form(page,'assistant');
    await assistant.locator('[name=message]').fill('איך יוצרים בקשת אירוח לשבת?');await submit(assistant);
    await expect(page.locator('#aiAnswer .aianswer')).toContainText('בקשה');
    await expect(page.locator('#aiAnswer .aianswer')).toContainText('תאריך');
    const {ai_provider}=await checked(await guest.api.get('/api/config'));
    if(ai_provider==='local_model') await expect(page.locator('#aiAnswer .aiprovider')).toContainText('אינו מודל שפה גדול');
    else {expect(ai_provider).toBe('local_rules');await expect(page.locator('#aiAnswer .aiprovider')).toContainText('לא הופעל מודל AI');}
  } finally {await guest.api.dispose();}
});

test('19 administrator manages institutions and obtains a scoped CSV report', async ({page}) => {
  const admin=await adminContext();const name=`מוסד בדיקה ${uid()}`;
  try {
    await attachAccount(page,{api:admin});await go(page,'admin/institutions');const institution=form(page,'institution');
    await institution.locator('[name=name]').fill(name);await submit(institution);await expect(page.locator('.noticeitem').filter({hasText:name})).toBeVisible();
    await page.reload();await expect(page.locator('.noticeitem').filter({hasText:name})).toBeVisible();
    await go(page,'admin/requests');await expect(page.locator('a[href="/api/admin/export"]')).toBeVisible();
    const csv=await admin.get('/api/admin/export');expect(csv.status()).toBe(200);expect(csv.headers()['content-type']).toContain('text/csv');
    const text=await csv.text();expect(text).not.toContain('password');expect(text).not.toContain('@example.test');expect(text).not.toContain('0500000000');
    await go(page,'admin/audit');await expect(page.locator('tbody')).toContainText('institution.created');
  } finally {await admin.dispose();}
});

test('20 account deletion requires password and revokes the browser session', async ({page}) => {
  const guest=await account();
  try {
    await attachAccount(page,guest);await go(page,'profile');const deletion=form(page,'delete-account');
    await deletion.locator('[name=password]').fill('IncorrectPassword-2026!');page.once('dialog',dialog=>dialog.accept());await submit(deletion);
    await expect(deletion.locator('[role=alert]')).toBeVisible();expect((await guest.api.get('/api/auth/me')).status()).toBe(200);
    await deletion.locator('[name=password]').fill(guest.password);page.once('dialog',dialog=>dialog.accept());await submit(deletion);
    await expect(page.locator('a[href="#login"]').first()).toBeVisible();expect((await page.request.get('/api/auth/me')).status()).toBe(401);
    expect((await guest.api.post('/api/auth/login',{data:{email:guest.email,password:guest.password}})).status()).toBe(401);
  } finally {await guest.api.dispose();}
});
