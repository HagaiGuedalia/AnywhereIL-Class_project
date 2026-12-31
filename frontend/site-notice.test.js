"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

// A minimal page: the notice place and the events the layout sends.
const place = { innerHTML: "", hidden: true };
const listeners = {};
global.window = { addEventListener: (name, handler) => { listeners[name] = handler; } };
global.document = {
  getElementById: (id) => (id === "site-notice" ? place : null),
  addEventListener: (name, handler) => { listeners[name] = handler; }
};
require("./localities.js");
require("./locality-picker.js");
require("./host-form.js");
require("./api.js");
require("./host-data.js");
require("./site-notice.js");
const { refresh } = window.AII_NOTICE;
const stored = {};
global.localStorage = { getItem: (key) => stored[key] ?? null, setItem: (key, value) => { stored[key] = String(value); } };
const dismiss = () => listeners.click({ target: { closest: (selector) => (selector === "[data-dismiss]" ? {} : null) } });

// Signs in with a role and answers every request with the given reply.
function signIn(t, role, reply) {
  const calls = [];
  const original = global.fetch;
  t.after(() => { global.fetch = original; delete window.AII_AUTH; });
  window.AII_AUTH = { role, userId: "dev_" + role, headers: {} };
  global.fetch = async (url, options) => {
    calls.push([options.method, url.replace("http://localhost:8000", "")]);
    const answer = await reply;
    if (answer instanceof Error) throw answer;
    return { ok: answer.status < 300, status: answer.status, json: async () => answer.body };
  };
  return calls;
}

test("the admin is told about waiting applications, with a link to them", async (t) => {
  const calls = signIn(t, "admin", { status: 200, body: { count: 3 } });
  await refresh();
  assert.deepEqual(calls, [["GET", "/host-applications/pending-count"]]);
  assert.equal(place.hidden, false);
  assert.match(place.innerHTML, /3 בקשות לארח מחכות לבדיקה/);
  assert.match(place.innerHTML, /href="#admin-hosts"/);
});

test("one waiting application is described in the singular", async (t) => {
  signIn(t, "admin", { status: 200, body: { count: 1 } });
  await refresh();
  assert.match(place.innerHTML, /בקשה אחת לארח מחכה לבדיקה/);
});

test("without waiting applications there is no notice", async (t) => {
  signIn(t, "admin", { status: 200, body: { count: 0 } });
  await refresh();
  assert.equal(place.hidden, true);
  assert.equal(place.innerHTML, "");
});

test("a failed check hides the notice and does not break the page", async (t) => {
  for (const reply of [{ status: 503, body: {} }, new TypeError("Failed to fetch")]) {
    signIn(t, "admin", { status: 200, body: { count: 2 } });
    await refresh();
    signIn(t, "admin", reply);
    await refresh();
    assert.equal(place.hidden, true);
  }
});

test("other visitors do not ask about applications", async (t) => {
  for (const role of ["visitor", "guest"]) {
    const calls = signIn(t, role, { status: 200, body: { count: 3 } });
    await refresh();
    assert.deepEqual(calls, []);
    assert.equal(place.hidden, true);
  }
});

test("a late answer for the admin is not shown after switching to another user", async (t) => {
  let answer;
  signIn(t, "admin", new Promise((resolve) => { answer = resolve; }));
  const first = refresh();
  signIn(t, "guest", { status: 200, body: {} });
  await refresh();
  answer({ status: 200, body: { count: 3 } });
  await first;
  assert.equal(place.hidden, true);
});

for (const role of ["applicant", "host"]) {
  test(`an approved family is told, with a link to its profile: ${role}`, async (t) => {
    const calls = signIn(t, role, { status: 200, body: { application_status: "approved" } });
    await refresh();
    assert.deepEqual(calls, [["GET", "/host-applications/mine"]]);
    assert.equal(place.hidden, false);
    assert.match(place.innerHTML, /הבקשה שלכם לארח אושרה/);
    assert.match(place.innerHTML, /href="#host-profile"/);
  });
}

test("a rejected family is told, with a way to contact the team", async (t) => {
  signIn(t, "applicant", { status: 200, body: { application_status: "rejected" } });
  await refresh();
  assert.match(place.innerHTML, /הבקשה שלכם לארח לא אושרה/);
  assert.match(place.innerHTML, /href="#support"/);
});

test("without a decision there is no notice", async (t) => {
  for (const application_status of ["pending", "suspended", null]) {
    signIn(t, "applicant", { status: 200, body: { application_status } });
    await refresh();
    assert.equal(place.hidden, true, String(application_status));
  }
});

test("a decision that was read is not shown again, but another user still sees theirs", async (t) => {
  const approved = { status: 200, body: { application_status: "approved" } };
  signIn(t, "host", approved);
  await refresh();
  assert.match(place.innerHTML, /<button type="button"[^>]*data-dismiss/);
  dismiss();
  assert.equal(place.hidden, true);
  await refresh();
  assert.equal(place.hidden, true);
  signIn(t, "applicant", approved);
  await refresh();
  assert.equal(place.hidden, false);
});

test("a browser that blocks storage still shows and closes the decision", async (t) => {
  const original = global.localStorage;
  t.after(() => { global.localStorage = original; });
  const blocked = () => { throw new Error("blocked"); };
  global.localStorage = { getItem: blocked, setItem: blocked };
  signIn(t, "applicant", { status: 200, body: { application_status: "rejected" } });
  await refresh();
  assert.equal(place.hidden, false);
  dismiss();
  assert.equal(place.hidden, true);
});

test("the notice is updated after sign-in, on every screen and after a decision", () => {
  assert.equal(listeners["aii:auth-changed"], refresh);
  assert.equal(listeners.hashchange, refresh);
  assert.match(fs.readFileSync(path.join(__dirname, "admin-hosts.js"), "utf8"), /AII_NOTICE\.refresh\(\)/);
});

test("the page has a place for the notice that is read aloud, and loads the script", () => {
  const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
  assert.match(html, /<div id="site-notice" class="site-notice" role="status" hidden><\/div>/);
  assert.match(html, /src="\.\/site-notice\.js"/);
  assert.match(fs.readFileSync(path.join(__dirname, "styles.css"), "utf8"), /\.site-notice\[hidden\]/);
});
