"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

global.window = {};
require("./localities.js");
require("./locality-picker.js");
require("./host-form.js");
require("./host-data.js");
require("./host-profile.js");
const data = window.AII_HOST_DATA;
const { renderProfile } = window.AII_HOST_PROFILE;

test("the demo host gets an approved profile, and other users get none", async () => {
  assert.equal((await data.getMyProfile("dev_host"))?.application_status, "approved");
  assert.equal(await data.getMyProfile("dev_guest"), null);
  assert.equal(await data.getMyProfile(null), null);
});

test("the demo profile has exactly the fields of the form and passes its validation", async () => {
  const { id, user_id, application_status, ...details } = await data.getMyProfile("dev_host");
  assert.deepEqual(Object.keys(details).sort(), [...window.AII_HOST_FORM.fieldNames].sort());
  assert.deepEqual(window.AII_HOST_FORM.validate(details), {});
});

test("saving updates details, capacity and preferences", async () => {
  const profile = await data.getMyProfile("dev_host");
  const changes = { ...profile, city: "אילת", address: "רחוב הדוגמה 9", about_family: null, capacity: 7, allowed_meals: ["seuda_shlishit"], kashrut_level: "any", sleeping: false };
  await data.saveMyProfile("dev_host", changes);
  assert.deepEqual(await data.getMyProfile("dev_host"), changes);
});

test("a host cannot change the approval status or the owner of the profile", async () => {
  const before = await data.getMyProfile("dev_host");
  await data.saveMyProfile("dev_host", { ...before, application_status: "suspended", id: "other", user_id: "dev_admin" });
  assert.deepEqual(await data.getMyProfile("dev_host"), before);
});

test("saving for a user without a profile is refused", async () => {
  const profile = await data.getMyProfile("dev_host");
  await assert.rejects(() => data.saveMyProfile("dev_guest", profile));
  await assert.rejects(() => data.saveMyProfile(null, profile));
});

test("the form opens with the saved details", async () => {
  const html = renderProfile(await data.getMyProfile("dev_host"));
  assert.match(html, /<form/);
  assert.match(html, /name="city"[^>]*value="אילת"/);
  assert.match(html, /name="address"[^>]*value="רחוב הדוגמה 9"/);
  assert.match(html, /name="capacity"[^>]*value="7"/);
  assert.match(html, /<option value="any" selected>/);
  assert.match(html, /name="sleeping" value="no" checked/);
});

test("without an approved profile there is an explanation and no form", async () => {
  const profile = await data.getMyProfile("dev_host");
  for (const value of [null, { ...profile, application_status: "pending" }, { ...profile, application_status: "rejected" }]) {
    const html = renderProfile(value);
    assert.match(html, /אחרי אישור הבקשה/);
    assert.doesNotMatch(html, /<form/);
  }
});

test("the profile screen is connected to its route and loaded by the page", () => {
  assert.equal(typeof (window.AII_SCREENS || {})["host-profile"], "function");
  assert.match(fs.readFileSync(path.join(__dirname, "index.html"), "utf8"), /src="\.\/host-profile\.js"/);
});
