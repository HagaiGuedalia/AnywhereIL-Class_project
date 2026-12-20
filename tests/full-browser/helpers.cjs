const { expect, request } = require('@playwright/test');
const BASE = process.env.BASE_URL || 'http://127.0.0.1:3001';
const target = new URL(BASE);
if (target.protocol !== 'http:' || !['127.0.0.1','localhost','fullfrontend'].includes(target.hostname)) {
  throw new Error('Full-system synthetic browser checks permit local development hosts only');
}
const PASSWORD = 'SyntheticOnly-2026!';
let serial = 0;
const uid = () => `${Date.now()}-${process.pid}-${++serial}`;
async function apiContext() {
  const api = await request.newContext({baseURL: BASE, extraHTTPHeaders: {'X-Requested-With': 'AnywhereIL'}});
  const response = await api.get('/api/config');
  const config = await response.json();
  if(!response.ok() || config.development!==true || config.demo!==true || !['local_rules','local_model'].includes(config.ai_provider)) {
    await api.dispose();
    throw new Error('Explicit local development/demo environment with local AI provider required');
  }
  return api;
}
async function checked(response, status = 200) {
  expect(response.status(), await response.text()).toBe(status);
  return response.json();
}
async function account(role = 'guest') {
  const api = await apiContext();
  const name = `בדיקת ${role} ${uid()}`;
  const email = `${role}-${uid()}@example.test`;
  const {user} = await checked(await api.post('/api/auth/register', {data: {
    email, password: PASSWORD, role, full_name: name, phone: '0500000000', city: 'ירושלים', institution_id: 1, privacy_consent: true
  }}), 201);
  return {api, user, email, password: PASSWORD, name};
}
async function adminContext() {
  const api = await apiContext();
  await checked(await api.post('/api/auth/login', {data: {email:'admin@example.test', password:'DemoOnly-2026!'}}));
  return api;
}
async function approvedHost() {
  const host = await account('host');
  const admin = await adminContext();
  await checked(await admin.patch(`/api/admin/users/${host.user.id}`, {data: {status:'approved'}}));
  await admin.dispose();
  return host;
}
function friday(offsetWeeks = 0) {
  const d = new Date(); d.setDate(d.getDate() + 1);
  while (d.getDay() !== 5) d.setDate(d.getDate()+1);
  d.setDate(d.getDate() + 7*offsetWeeks);
  return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
}
async function createRequest(guest, patch = {}) {
  return (await checked(await guest.api.post('/api/requests', {data:{date:friday(), cities:['ירושלים'], guests_count:1, meals:['friday_dinner'], sleeping:false, notes:`בקשת בדיקה ${uid()}`, ...patch}}), 201)).request;
}
async function attachAccount(page, account) {
  await page.context().clearCookies();
  await page.context().addCookies((await account.api.storageState()).cookies);
  await page.goto('/#home');
  // Hash navigation does not reload application state after a cookie/user switch.
  await page.reload();
  await expect(page.locator('[data-action=logout]')).toBeVisible();
}
module.exports = {BASE, PASSWORD, uid, apiContext, checked, account, adminContext, approvedHost, friday, createRequest, attachAccount};
