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
require("./admin-hosts.js");
const data = window.AII_HOST_DATA;
const { renderApplications } = window.AII_ADMIN_HOSTS;

const APPLICATION = {
  full_name: "משפחת לוי", phone: "0501234567", city: "חיפה", neighborhood: "כרמל", address: "רחוב הדוגמה 5",
  capacity: 3, allowed_meals: ["friday_dinner", "seuda_shlishit"],
  kashrut_level: "mehadrin", sleeping: false, about_family: "שמחים לארח"
};

test("only applications that wait for a decision are listed", async () => {
  const before = await data.listApplications();
  assert.ok(before.length > 0, "demo applications exist");
  assert.ok(before.every((item) => item.application_status === "pending"));
  const saved = await data.submitApplication(APPLICATION);
  assert.ok((await data.listApplications()).some((item) => item.id === saved.id));
});

test("changing a listed application does not change the saved one", async () => {
  const [first] = await data.listApplications();
  const name = first.full_name;
  first.full_name = "אחר";
  assert.equal((await data.listApplications())[0].full_name, name);
});

for (const decision of ["approved", "rejected"]) {
  test(`${decision} application leaves the list and cannot be decided again`, async () => {
    const { id } = await data.submitApplication(APPLICATION);
    assert.equal((await data.decideApplication(id, decision)).application_status, decision);
    assert.ok(!(await data.listApplications()).some((item) => item.id === id));
    await assert.rejects(() => data.decideApplication(id, "approved"));
  });
}

test("an unknown decision or application is refused", async () => {
  const { id } = await data.submitApplication(APPLICATION);
  await assert.rejects(() => data.decideApplication(id, "suspended"));
  await assert.rejects(() => data.decideApplication("missing", "approved"));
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

test("the demo applications pass the form validation", async () => {
  for (const { id, application_status, ...details } of await data.listApplications()) {
    assert.deepEqual(window.AII_HOST_FORM.validate(details), {}, id);
    assert.deepEqual(Object.keys(details).sort(), Object.keys(APPLICATION).sort(), id);
  }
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
