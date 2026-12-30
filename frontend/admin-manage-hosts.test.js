"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");

global.window = {};
require("./localities.js");
require("./locality-picker.js");
require("./host-form.js");
require("./host-data.js");
require("./admin-hosts.js");
const data = window.AII_HOST_DATA;
const { renderHosts } = window.AII_ADMIN_HOSTS;

const DETAILS = {
  full_name: "משפחת בדיקה", phone: "0521112233", city: "אשדוד", neighborhood: null, address: "רחוב הדוגמה 7",
  capacity: 2, allowed_meals: ["friday_dinner"], kashrut_level: "kosher", sleeping: true, about_family: null
};
const ids = async (query) => (await data.searchHosts(query)).map((host) => host.id);

test("the host list has active and suspended hosts, without undecided or rejected families", async () => {
  const pending = await data.submitApplication(DETAILS);
  const rejected = await data.submitApplication(DETAILS);
  await data.decideApplication(rejected.id, "rejected");
  const statuses = new Set((await data.searchHosts("")).map((host) => host.application_status));
  assert.deepEqual([...statuses].sort(), ["approved", "suspended"]);
  const listed = await ids("");
  assert.ok(!listed.includes(pending.id) && !listed.includes(rejected.id));
});

test("the demo hosts have exactly the fields of the form and pass its validation", async () => {
  for (const { id, user_id, application_status, ...details } of await data.searchHosts("הדגמה")) {
    assert.deepEqual(Object.keys(details).sort(), Object.keys(DETAILS).sort(), id);
    assert.deepEqual(window.AII_HOST_FORM.validate(details), {}, id);
  }
});

test("an approved family appears in the host list", async () => {
  const { id } = await data.submitApplication(DETAILS);
  await data.decideApplication(id, "approved");
  assert.ok((await ids("")).includes(id));
});

test("hosts are found by part of the name, city or phone", async () => {
  const { id } = await data.saveHost(null, { ...DETAILS, full_name: "Cohen כהן-מור", phone: "0539998877", city: "קריית שמונה" });
  for (const query of ["כהן-מור", "cohen", "  שמונה ", "053-999 88"]) assert.deepEqual(await ids(query), [id], query);
  assert.deepEqual(await ids("אין כזה מארח"), []);
});

test("a host added by the admin is active", async () => {
  const added = await data.saveHost(null, DETAILS);
  assert.equal(added.application_status, "approved");
  assert.ok((await ids("")).includes(added.id));
});

test("editing changes the details and keeps the status", async () => {
  const suspended = (await data.searchHosts("")).find((host) => host.application_status === "suspended");
  const saved = await data.saveHost(suspended.id, { ...suspended, capacity: 9, application_status: "approved" });
  assert.equal(saved.capacity, 9);
  assert.equal(saved.application_status, "suspended");
  assert.equal((await data.searchHosts("")).find((host) => host.id === suspended.id).capacity, 9);
});

test("a family that is not a host cannot be edited here", async () => {
  const { id } = await data.submitApplication(DETAILS);
  await assert.rejects(() => data.saveHost(id, DETAILS));
  await assert.rejects(() => data.saveHost("missing", DETAILS));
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
