const { test, expect } = require('@playwright/test');
const institution = { id: '10000000-0000-0000-0000-000000000001', name: 'מוסד בדיקה סינתטי' };
const cors = { 'access-control-allow-origin': '*', 'access-control-allow-headers': 'authorization,content-type', 'access-control-allow-methods': 'GET,POST,OPTIONS' };

async function fixture(page, options = {}) {
  const submissions = [];
  await page.addInitScript(settings => { window.fixtureSettings = settings; }, {
    signedOut: !!options.signedOut, callbackFailure: !!options.callbackFailure
  });
  await page.route('https://cdn.jsdelivr.net/**', route => route.fulfill({
    contentType: 'text/javascript', headers: cors,
    body: `export function createClient() { return { auth: {
      getSession: async () => ({ data: { session: window.fixtureSettings.signedOut ? null : { access_token: 'synthetic-browser-fixture' } } }),
      exchangeCodeForSession: async () => ({ error: window.fixtureSettings.callbackFailure ? new Error('private') : null }),
      signInWithOAuth: async options => { window.requestedProvider = options.provider; return { error: null }; },
      signOut: async () => { window.fixtureSettings.signedOut = true; return { error: null }; }
    } }; }`
  }));
  await page.route('http://localhost:8000/**', async route => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors });
    const url = new URL(request.url());
    const answer = (body, status = 200) => route.fulfill({ status, headers: cors, contentType: 'application/json', body: JSON.stringify(body) });
    if (url.pathname === '/auth/config') return answer(options.disabled ? { enabled: false } : { enabled: true, url: 'https://synthetic.supabase.co', publishable_key: 'sb_publishable_fixture' });
    if (url.pathname === '/institutions') return answer({ institutions: options.empty ? [] : [institution], has_more: false });
    if (url.pathname === '/guests/profile' && request.method() === 'GET') return answer({ registered: !!options.registered });
    if (url.pathname === '/guests/profile' && request.method() === 'POST') {
      submissions.push(request.postDataJSON());
      if (options.onSubmit) return options.onSubmit(route, submissions.length);
      return answer({ registered: true });
    }
    return answer({ status: 'ok' });
  });
  return submissions;
}

async function fill(page) {
  await page.getByLabel('שם מלא *').fill('אורח בדיקה');
  await page.getByLabel('טלפון *').fill('0501234567');
  await page.getByLabel('מוסד *').selectOption(institution.id);
}

test('disabled configuration keeps registration unavailable with retry', async ({ page }) => {
  await fixture(page, { disabled: true }); await page.goto('/guest.html');
  await expect(page.getByRole('status')).toContainText('אינה זמינה');
  await expect(page.locator('#profileForm')).toBeHidden();
  await expect(page.getByRole('button', { name: 'נסו שוב' })).toBeVisible();
});

test('signed-out guest can request Google sign-in', async ({ page }) => {
  await fixture(page, { signedOut: true }); await page.goto('/guest.html');
  await page.getByRole('button', { name: 'התחברות עם Google' }).click();
  await expect.poll(() => page.evaluate(() => window.requestedProvider)).toBe('google');
  await expect(page.locator('#profileForm')).toBeHidden();
});

test('valid registration submits profile fields and clears private form', async ({ page }) => {
  const submissions = await fixture(page); await page.goto('/guest.html'); await fill(page);
  await page.getByRole('button', { name: 'שמירת פרופיל' }).click();
  await expect(page.getByRole('status')).toHaveText('הפרופיל נשמר בהצלחה.');
  expect(submissions).toHaveLength(1); expect(submissions[0].institution_id).toBe(institution.id);
  expect(submissions[0].user_id).toBeUndefined();
  await expect(page.locator('#profileForm')).toBeHidden();
  expect(await page.locator('[name=full_name]').inputValue()).toBe('');
});

test('missing required fields prevent HTTP submission', async ({ page }) => {
  const submissions = await fixture(page); await page.goto('/guest.html');
  await page.getByRole('button', { name: 'שמירת פרופיל' }).click();
  expect(submissions).toHaveLength(0);
  await expect(page.locator('#profileForm')).toBeVisible();
});

test('validation error shows known field labels without private server text', async ({ page }) => {
  await fixture(page, { onSubmit: route => route.fulfill({ status: 422, headers: cors, json: { fields: ['phone'], detail: 'private database diagnostic' } }) });
  await page.goto('/guest.html'); await fill(page); await page.getByRole('button', { name: 'שמירת פרופיל' }).click();
  await expect(page.getByRole('status')).toContainText('טלפון');
  await expect(page.getByRole('status')).not.toContainText('private');
  await expect(page.getByRole('button', { name: 'שמירת פרופיל' })).toBeEnabled();
});

test('network failure preserves input and permits successful retry', async ({ page }) => {
  await fixture(page, { onSubmit: (route, count) => count === 1 ? route.abort() : route.fulfill({ headers: cors, json: { registered: true } }) });
  await page.goto('/guest.html'); await fill(page); await page.getByRole('button', { name: 'שמירת פרופיל' }).click();
  await expect(page.getByRole('status')).toContainText('נסו שוב');
  await expect(page.getByLabel('שם מלא *')).toHaveValue('אורח בדיקה');
  await page.getByRole('button', { name: 'שמירת פרופיל' }).click();
  await expect(page.getByRole('status')).toHaveText('הפרופיל נשמר בהצלחה.');
});

test('pending submission disables fields and prevents duplicate requests', async ({ page }) => {
  let finish;
  const submissions = await fixture(page, { onSubmit: route => new Promise(resolve => { finish = async () => { await route.fulfill({ headers: cors, json: { registered: true } }); resolve(); }; }) });
  await page.goto('/guest.html'); await fill(page); await page.getByRole('button', { name: 'שמירת פרופיל' }).click();
  await expect(page.getByRole('button', { name: 'שמירת פרופיל' })).toBeDisabled();
  await page.locator('#profileForm').evaluate(form => form.dispatchEvent(new Event('submit', { cancelable: true })));
  expect(submissions).toHaveLength(1); await finish();
  await expect(page.getByRole('status')).toHaveText('הפרופיל נשמר בהצלחה.');
});

test('duplicate registration reports existing profile without overwriting', async ({ page }) => {
  await fixture(page, { onSubmit: route => route.fulfill({ status: 409, headers: cors, json: {} }) });
  await page.goto('/guest.html'); await fill(page); await page.getByRole('button', { name: 'שמירת פרופיל' }).click();
  await expect(page.getByRole('status')).toContainText('כבר קיים');
  await expect(page.locator('#profileForm')).toBeHidden();
});

test('existing profile never displays another registration form', async ({ page }) => {
  await fixture(page, { registered: true }); await page.goto('/guest.html');
  await expect(page.getByRole('status')).toContainText('כבר קיים');
  await expect(page.locator('#profileForm')).toBeHidden();
});

test('empty institutions disables submit and offers retry', async ({ page }) => {
  await fixture(page, { empty: true }); await page.goto('/guest.html');
  await expect(page.getByRole('status')).toContainText('אין כרגע מוסדות');
  await expect(page.getByRole('button', { name: 'שמירת פרופיל' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'נסו שוב' })).toBeVisible();
});

test('expired session response offers sign-in and retains safe message', async ({ page }) => {
  await fixture(page, { onSubmit: route => route.fulfill({ status: 401, headers: cors, json: {} }) });
  await page.goto('/guest.html'); await fill(page); await page.getByRole('button', { name: 'שמירת פרופיל' }).click();
  await expect(page.getByRole('status')).toContainText('ההתחברות פגה');
  await expect(page.getByRole('button', { name: 'התחברות עם Google' })).toBeVisible();
});

test('failed OAuth callback strips the code and permits retry', async ({ page }) => {
  await fixture(page, { callbackFailure: true }); await page.goto('/guest.html?code=synthetic-code');
  await expect(page.getByRole('status')).toContainText('ההתחברות פגה');
  await expect(page).toHaveURL(/\/guest.html$/);
});

test('logout clears form and returns to sign-in', async ({ page }) => {
  await fixture(page); await page.goto('/guest.html'); await fill(page);
  await page.getByRole('button', { name: 'התנתקות' }).click();
  await expect(page.getByRole('button', { name: 'התחברות עם Google' })).toBeVisible();
  await expect(page.locator('#profileForm')).toBeHidden();
  expect(await page.locator('[name=full_name]').inputValue()).toBe('');
});

test('home-page guest entry opens registration', async ({ page }) => {
  await fixture(page); await page.goto('/');
  await page.getByRole('button', { name: 'אני מחפש/ת אירוח' }).click();
  await expect(page).toHaveURL(/\/guest.html$/);
  await expect(page.getByRole('heading', { name: 'הרשמת אורחים' })).toBeVisible();
});
