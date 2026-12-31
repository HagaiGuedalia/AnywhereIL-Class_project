"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

global.window = {};
require("./localities.js");
require("./locality-picker.js");
require("./host-form.js");
require("./api.js");
require("./host-data.js");
require("./admin-hosts.js");
const data = window.AII_HOST_DATA;
const { renderHosts } = window.AII_ADMIN_HOSTS;

const DETAILS = {
  full_name: "משפחת בדיקה", phone: "0521112233", city: "אשדוד", neighborhood: null, address: "רחוב הדוגמה 7",
  capacity: 2, allowed_meals: ["friday_dinner"], kashrut_level: "kosher", sleeping: true, about_family: null
};

// Answers every request with the given reply and records what was sent.
function mockServer(t, reply) {
  const calls = [];
  const original = global.fetch;
  t.after(() => { global.fetch = original; delete window.AII_AUTH; });
  window.AII_AUTH = { headers: { "X-Dev-Role": "admin", "X-Dev-User-Id": "dev_admin" } };
  global.fetch = async (url, options) => {
    calls.push([options.method, url.replace("http://localhost:8000", ""), options.body && JSON.parse(options.body)]);
    return { ok: reply.status < 300, status: reply.status, json: async () => reply.body };
  };
  return calls;
}

test("the search text is sent to the server as typed", async (t) => {
  const hosts = [{ ...DETAILS, id: "a", application_status: "approved" }];
  const calls = mockServer(t, { status: 200, body: { hosts } });
  assert.deepEqual(await data.searchHosts("לוי & בנו"), hosts);
  assert.deepEqual(calls, [["GET", "/hosts?search=" + encodeURIComponent("לוי & בנו"), undefined]]);
});

test("editing sends only the form fields of the chosen host", async (t) => {
  const calls = mockServer(t, { status: 200, body: {} });
  await data.saveHost("a", { ...DETAILS, id: "b", application_status: "approved" });
  assert.deepEqual(calls, [["PUT", "/hosts/a", DETAILS]]);
});

test("adding a host sends the email for the invitation", async (t) => {
  const calls = mockServer(t, { status: 201, body: {} });
  await data.addHost("family@example.invalid", DETAILS);
  assert.deepEqual(calls, [["POST", "/admin/hosts", { ...DETAILS, email: "family@example.invalid" }]]);
});

for (const [name, reply, message] of [
  ["real sign-in is not connected yet", { status: 404, body: {} }, /התחברות/],
  ["the email is taken", { status: 409, body: {} }, /כבר יש משתמש/],
  ["the outcome is uncertain", { status: 503, body: {} }, /לבדוק/],
  ["the server refuses the email", { status: 422, body: { errors: { email: "יש להזין כתובת אימייל תקינה" } } }, /אימייל תקינה/]
]) {
  test(`a host that was not added gets an explanation: ${name}`, async (t) => {
    mockServer(t, reply);
    await assert.rejects(() => data.addHost("family@example.invalid", DETAILS), (error) => message.test(error.userMessage));
  });
}

test("an email that is not valid is not sent", async (t) => {
  const calls = mockServer(t, { status: 201, body: {} });
  for (const email of ["", "family", "a@b", "a b@c.d"]) {
    await assert.rejects(() => data.addHost(email, DETAILS), (error) => /אימייל תקינה/.test(error.userMessage));
  }
  assert.deepEqual(calls, []);
});

test("no host screen shows demo data any more", () => {
  for (const name of ["admin-hosts.js", "host-data.js", "host-form.js"]) {
    assert.doesNotMatch(fs.readFileSync(path.join(__dirname, name), "utf8"), /demo/i, name);
  }
});

test("each host shows its details, status and an edit action", () => {
  const html = renderHosts([
    { ...DETAILS, id: "a", application_status: "approved" },
    { ...DETAILS, id: "b", application_status: "suspended", full_name: "<img src=x>" }
  ]);
  for (const text of ["משפחת בדיקה", "אשדוד", "רחוב הדוגמה 7", "0521112233", "פעיל", "מושעה"]) assert.ok(html.includes(text), text);
  assert.equal(html.match(/data-edit="/g).length, 2);
  assert.doesNotMatch(html, /<img|ילדים|אנגלית|undefined|null/);
});

test("a search without results says so", () => {
  assert.match(renderHosts([]), /לא נמצאו מארחים/);
});
