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
const { renderApplications } = window.AII_ADMIN_HOSTS;

const APPLICATION = {
  full_name: "משפחת לוי", phone: "0501234567", city: "חיפה", neighborhood: "כרמל", address: "רחוב הדוגמה 5",
  capacity: 3, allowed_meals: ["friday_dinner", "seuda_shlishit"],
  kashrut_level: "mehadrin", sleeping: false, about_family: "שמחים לארח"
};

// Answers every request with the given reply and records what was sent.
function mockServer(t, reply) {
  const calls = [];
  const original = global.fetch;
  t.after(() => { global.fetch = original; delete window.AII_AUTH; });
  window.AII_AUTH = { headers: { "X-Dev-Role": "admin", "X-Dev-User-Id": "dev_admin" } };
  global.fetch = async (url, options) => {
    calls.push([options.method, url, options.headers["X-Dev-User-Id"]]);
    return { ok: reply.status < 300, status: reply.status, json: async () => reply.body };
  };
  return calls;
}

test("the waiting applications are read from the server", async (t) => {
  const applications = [{ ...APPLICATION, id: "a", application_status: "pending" }];
  const calls = mockServer(t, { status: 200, body: { applications } });
  assert.deepEqual(await data.listApplications(), applications);
  assert.deepEqual(calls, [["GET", "http://localhost:8000/host-applications", "dev_admin"]]);
});

for (const [decision, action] of [["approved", "approve"], ["rejected", "reject"]]) {
  test(`${decision} is sent for the chosen application`, async (t) => {
    const calls = mockServer(t, { status: 200, body: { id: "a", application_status: decision } });
    await data.decideApplication("a", decision);
    assert.deepEqual(calls, [["POST", `http://localhost:8000/host-applications/a/${action}`, "dev_admin"]]);
  });
}

test("an unknown decision is not sent", async (t) => {
  const calls = mockServer(t, { status: 200, body: {} });
  await assert.rejects(() => data.decideApplication("a", "suspended"));
  assert.deepEqual(calls, []);
});

test("a refused read or decision is an error", async (t) => {
  mockServer(t, { status: 409, body: { detail: "Host transition rejected" } });
  await assert.rejects(() => data.listApplications());
  await assert.rejects(() => data.decideApplication("a", "approved"));
});

test("the admin sees all the family details in Hebrew and both actions", () => {
  const html = renderApplications([{ ...APPLICATION, id: "demo-9", application_status: "pending" }]);
  for (const text of ["משפחת לוי", "0501234567", "חיפה", "כרמל", "רחוב הדוגמה 5", "עד 3", "מהדרין", "ליל שבת, סעודה שלישית", "אין", "שמחים לארח"]) {
    assert.ok(html.includes(text), text);
  }
  assert.doesNotMatch(html, /ילדים|אנגלית|undefined|null/);
  assert.match(html, /data-id="demo-9"/);
  assert.match(html, /data-decision="approved"/);
  assert.match(html, /data-decision="rejected"/);
});

test("details that were left empty are not shown, and a stay without meals says so", () => {
  const empty = { neighborhood: null, address: null, about_family: null, allowed_meals: [], sleeping: true };
  const html = renderApplications([{ ...APPLICATION, ...empty, id: "demo-9" }]);
  assert.doesNotMatch(html, /כתובת|עלינו|undefined|null/);
  assert.match(html, /<dt>סעודות<\/dt><dd>ללא סעודות<\/dd>/);
});

test("an empty list says so", () => {
  assert.match(renderApplications([]), /אין בקשות שמחכות לבדיקה/);
});

test("family details are escaped", () => {
  const html = renderApplications([{ ...APPLICATION, id: "x", full_name: "<img src=x>", address: "<img src=y>", about_family: "<script>" }]);
  assert.doesNotMatch(html, /<img|<script>/);
});

test("the review screen is connected to its route and loaded by the page", () => {
  assert.equal(typeof (window.AII_SCREENS || {})["admin-hosts"], "function");
  assert.match(fs.readFileSync(path.join(__dirname, "index.html"), "utf8"), /src="\.\/admin-hosts\.js"/);
});
