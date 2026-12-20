const { test, expect } = require('@playwright/test');
const { apiContext, checked, account, adminContext, approvedHost, createRequest, attachAccount, friday, uid } = require('./helpers.cjs');

// Actual browser requests reach the persistent API. No route.fulfill or network mocking.
test('01 unauthenticated boundary and cross-origin changes are rejected', async ({page}) => {
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('dir','rtl');
  const anonymous = await apiContext();
  expect((await anonymous.get('/api/profile')).status()).toBe(401);
  expect((await anonymous.get('/api/admin/stats')).status()).toBe(401);
  expect((await anonymous.post('/api/auth/login', {headers:{Origin:'https://untrusted.example.test'},data:{email:'admin@example.test',password:'DemoOnly-2026!'}})).status()).toBe(403);
  await anonymous.dispose();
});

test('02 guest cannot escalate role, read another request or call admin', async ({page}) => {
  const owner = await account(); const outsider = await account();
  try {
    const req = await createRequest(owner);
    await attachAccount(page, outsider);
    expect((await page.request.get(`/api/requests/${req.id}`)).status()).toBe(404);
    expect((await page.request.get('/api/admin/users')).status()).toBe(403);
    expect((await outsider.api.patch('/api/profile',{data:{role:'admin'}})).status()).toBe(422);
    expect((await outsider.api.post(`/api/requests/${req.id}/cancel`)).status()).toBe(404);
    expect((await outsider.api.get('/api/matches')).status()).toBe(403);
    const {user} = await checked(await outsider.api.get('/api/auth/me'));
    expect(user.role).toBe('guest');
  } finally { await owner.api.dispose(); await outsider.api.dispose(); }
});

test('03 pending host cannot accept or obtain private matches', async ({page}) => {
  const guest = await account(); const host = await account('host');
  try {
    const req = await createRequest(guest);
    await attachAccount(page, host);
    expect((await page.request.get('/api/matches')).status()).toBe(403);
    expect((await host.api.post(`/api/matches/${req.id}/accept`)).status()).toBe(403);
    const {request: unchanged} = await checked(await guest.api.get(`/api/requests/${req.id}`));
    expect(unchanged.status).toBe('open');
  } finally { await guest.api.dispose(); await host.api.dispose(); }
});

test('04 accepted booking capacity and ownership survive independent sessions', async ({page}) => {
  const guest = await account(); const secondGuest = await account(); const host = await approvedHost(); const other = await approvedHost();
  try {
    await checked(await host.api.patch('/api/profile',{data:{capacity:1}}));
    const req = await createRequest(guest,{date:friday(3)});
    await checked(await host.api.post(`/api/matches/${req.id}/accept`));
    await attachAccount(page, other);
    expect((await other.api.post(`/api/matches/${req.id}/accept`)).status()).toBe(409);
    const {request: reserved} = await checked(await guest.api.get(`/api/requests/${req.id}`));
    expect(reserved.host_id).toBe(host.user.id);
    expect(reserved.status).toBe('accepted');
    const second = await createRequest(secondGuest,{date:friday(3)});
    expect((await host.api.post(`/api/matches/${second.id}/accept`)).status()).toBe(409);
    await checked(await guest.api.post(`/api/requests/${req.id}/cancel`));
    await checked(await host.api.post(`/api/matches/${second.id}/accept`));
  } finally { await guest.api.dispose(); await secondGuest.api.dispose(); await host.api.dispose(); await other.api.dispose(); }
});

test('05 private map fields and feedback eligibility remain protected', async ({page}) => {
  const guest = await account(); const host = await approvedHost();
  try {
    const req = await createRequest(guest,{date:friday(4)});
    await checked(await host.api.post(`/api/matches/${req.id}/accept`));
    await attachAccount(page, guest);
    const data = await checked(await page.request.get('/api/hosts/map'));
    const publicHost = data.items.find(item=>item.id===host.user.id);
    expect(publicHost).toBeTruthy();
    for (const key of ['email','phone','address','allergies','religious_observance']) expect(publicHost).not.toHaveProperty(key);
    expect((await guest.api.post('/api/feedback',{data:{request_id:req.id,rating:5,comment:'Too early'}})).status()).toBe(403);
  } finally { await guest.api.dispose(); await host.api.dispose(); }
});
