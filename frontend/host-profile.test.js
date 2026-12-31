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
require("./host-profile.js");
const data = window.AII_HOST_DATA;
const { renderProfile } = window.AII_HOST_PROFILE;

const PROFILE = {
  id: "a", application_status: "approved", full_name: "משפחת לוי", phone: "0501234567", city: "אילת", neighborhood: null,
  address: "רחוב הדוגמה 9", capacity: 7, allowed_meals: ["seuda_shlishit"], kashrut_level: "any", sleeping: false, about_family: null
};

// Answers every request with the given reply and records what was sent.
function mockServer(t, reply) {
  const calls = [];
  const original = global.fetch;
  t.after(() => { global.fetch = original; delete window.AII_AUTH; });
  window.AII_AUTH = { headers: { "X-Dev-Role": "host", "X-Dev-User-Id": "dev_host" } };
  global.fetch = async (url, options) => {
    calls.push([options.method, url, options.headers["X-Dev-User-Id"], options.body && JSON.parse(options.body)]);
    return { ok: reply.status < 300, status: reply.status, json: async () => reply.body };
  };
  return calls;
}

test("the profile of the signed-in host is read from the server", async (t) => {
  const calls = mockServer(t, { status: 200, body: PROFILE });
  assert.deepEqual(await data.getMyProfile(), PROFILE);
  assert.deepEqual(calls, [["GET", "http://localhost:8000/host-profile", "dev_host", undefined]]);
});

test("a user without an approved profile gets none, and other failures are errors", async (t) => {
  mockServer(t, { status: 404, body: {} });
  assert.equal(await data.getMyProfile(), null);
  mockServer(t, { status: 503, body: {} });
  await assert.rejects(() => data.getMyProfile());
});

test("only the form fields are sent when the profile is saved", async (t) => {
  const calls = mockServer(t, { status: 200, body: PROFILE });
  const { id, application_status, ...details } = PROFILE;
  await data.saveMyProfile(PROFILE);
  assert.deepEqual(calls, [["PUT", "http://localhost:8000/host-profile", "dev_host", details]]);
});

test("a refused save is an error with the messages of the fields", async (t) => {
  mockServer(t, { status: 422, body: { errors: { city: "יש לבחור עיר או יישוב מהרשימה" } } });
  await assert.rejects(() => data.saveMyProfile(PROFILE), (error) => {
    assert.deepEqual(error.fieldErrors, { city: "יש לבחור עיר או יישוב מהרשימה" });
    assert.equal(error.userMessage, "יש לתקן את השדות המסומנים.");
    return true;
  });
});

test("the form opens with the saved details", async () => {
  const html = renderProfile(PROFILE);
  assert.match(html, /<form/);
  assert.match(html, /name="city"[^>]*value="אילת"/);
  assert.match(html, /name="address"[^>]*value="רחוב הדוגמה 9"/);
  assert.match(html, /name="capacity"[^>]*value="7"/);
  assert.match(html, /<option value="any" selected>/);
  assert.match(html, /name="sleeping" value="no" checked/);
});

test("without an approved profile there is an explanation and no form", async () => {
  for (const value of [null, { ...PROFILE, application_status: "pending" }, { ...PROFILE, application_status: "rejected" }]) {
    const html = renderProfile(value);
    assert.match(html, /אחרי אישור הבקשה/);
    assert.doesNotMatch(html, /<form/);
  }
});

test("the profile screen is connected to its route, loaded by the page and is no longer a demo", () => {
  assert.doesNotMatch(fs.readFileSync(path.join(__dirname, "host-profile.js"), "utf8"), /DEMO_NOTICE/);
  assert.equal(typeof (window.AII_SCREENS || {})["host-profile"], "function");
  assert.match(fs.readFileSync(path.join(__dirname, "index.html"), "utf8"), /src="\.\/host-profile\.js"/);
});
