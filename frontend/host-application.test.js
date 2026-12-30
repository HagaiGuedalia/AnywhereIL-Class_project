"use strict";
// Run: docker run --rm -v ./frontend:/app -w /app node:24-alpine node --test

const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

global.window = {};
require("./localities.js");
require("./locality-picker.js");
require("./host-form.js");
require("./host-data.js");
require("./host-apply.js");
const form = window.AII_HOST_FORM;
const read = (name) => fs.readFileSync(path.join(__dirname, name), "utf8");

const VALID = {
  full_name: "משפחת לוי",
  phone: "0501234567",
  city: "בית שמש",
  neighborhood: "שיינפלד",
  address: "רחוב הדוגמה 5",
  capacity: 3,
  allowed_meals: ["friday_dinner", "saturday_lunch"],
  kashrut_level: "kosher",
  sleeping: true,
  about_family: "אוהבים לארח."
};
const errorsFor = (changes) => form.validate({ ...VALID, ...changes });

test("typed form entries become the values the API expects", () => {
  const entries = [
    ["full_name", "  משפחת לוי "], ["phone", "050-123 4567"], ["city", "בית שמש"], ["neighborhood", "שיינפלד"],
    ["address", " רחוב הדוגמה 5 "], ["capacity", "3"], ["allowed_meals", "friday_dinner"],
    ["allowed_meals", "saturday_lunch"], ["kashrut_level", "kosher"], ["sleeping", "yes"], ["about_family", "אוהבים לארח."]
  ];
  assert.deepEqual(form.parseEntries(entries), VALID);
  assert.equal(form.parseEntries([["sleeping", "no"]]).sleeping, false);
});

test("optional fields left empty are saved as null, because the table refuses empty text", () => {
  for (const typed of [[], [["neighborhood", ""], ["address", "  "], ["about_family", ""]]]) {
    const values = form.parseEntries(typed);
    assert.deepEqual([values.neighborhood, values.address, values.about_family], [null, null, null]);
  }
});

test("the form has only the fields of the host table", () => {
  assert.deepEqual(Object.keys(form.parseEntries([])).sort(), Object.keys(VALID).sort());
});

test("an untouched form reports every required field and only them", () => {
  assert.deepEqual(form.validate(form.parseEntries([])), {
    full_name: "שדה חובה", phone: "שדה חובה", city: "שדה חובה",
    capacity: "שדה חובה", allowed_meals: "יש לבחור לפחות סעודה אחת, אלא אם יש מקום לינה",
    kashrut_level: "שדה חובה", sleeping: "שדה חובה"
  });
});

test("a valid application has no errors, also without a sleeping place and optional details", () => {
  assert.deepEqual(errorsFor({}), {});
  assert.deepEqual(errorsFor({ sleeping: false, neighborhood: null, address: null, about_family: null }), {});
});

test("meals can be empty only with a sleeping place", () => {
  const error = { allowed_meals: "יש לבחור לפחות סעודה אחת, אלא אם יש מקום לינה" };
  assert.deepEqual(errorsFor({ allowed_meals: [], sleeping: true }), {});
  assert.deepEqual(errorsFor({ allowed_meals: [], sleeping: false }), error);
  assert.deepEqual(errorsFor({ allowed_meals: [], sleeping: null }), { ...error, sleeping: "שדה חובה" });
});

test("limits and messages match the backend", () => {
  for (const capacity of [1, 20]) assert.deepEqual(errorsFor({ capacity }), {});
  for (const capacity of [0, 21, 2.5, NaN]) {
    assert.deepEqual(errorsFor({ capacity }), { capacity: "יש להזין מספר שלם בין 1 ל-20" });
  }
  for (const [field, limit] of [["full_name", 120], ["neighborhood", 120], ["address", 300], ["about_family", 2000]]) {
    assert.deepEqual(errorsFor({ [field]: "א".repeat(limit) }), {});
    assert.deepEqual(errorsFor({ [field]: "א".repeat(limit + 1) }), { [field]: `אפשר להזין עד ${limit} תווים` });
  }
  for (const phone of ["123456", "1".repeat(16), "050abc4567"]) {
    assert.deepEqual(errorsFor({ phone }), { phone: "יש להזין מספר טלפון תקין" });
  }
  assert.deepEqual(errorsFor({ kashrut_level: "vegan" }), { kashrut_level: "יש לבחור ערך מהרשימה" });
  assert.deepEqual(errorsFor({ allowed_meals: ["breakfast"] }), { allowed_meals: "יש לבחור ערך מהרשימה" });
});

test("the city must be an official locality and is saved with its official name", () => {
  const error = { city: "יש לבחור עיר או יישוב מהרשימה" };
  for (const city of ["עיר שלא קיימת", "תל אביב", "א".repeat(101)]) assert.deepEqual(errorsFor({ city }), error);
  assert.deepEqual(errorsFor({ city: "תל אביב - יפו" }), {});
  assert.equal(form.parseEntries([["city", " תל אביב-יפו "]]).city, "תל אביב - יפו");
  assert.equal(form.parseEntries([["city", "עיר שלא קיימת"]]).city, "עיר שלא קיימת");
});

test("the city is the shared search field and keeps its label, error place and value", () => {
  const input = form.renderFields(VALID).match(/<input[^>]*name="city"[^>]*>/)[0];
  for (const part of ['id="host-city"', 'role="combobox"', 'aria-required="true"', 'aria-describedby="host-city-error"', 'value="בית שמש"']) {
    assert.ok(input.includes(part), part);
  }
});

test("binding the form turns on the city search", (t) => {
  const input = {};
  const mounted = [];
  t.mock.method(window.AII_LOCALITIES, "mount", (element) => mounted.push(element));
  form.bindForm({
    querySelector: () => ({}),
    querySelectorAll: (selector) => (selector === '[role="combobox"]' ? [input] : []),
    addEventListener() {}
  });
  assert.deepEqual(mounted, [input]);
});

test("every field has a label, an error place and its current value", () => {
  const html = form.renderFields(VALID);
  for (const name of Object.keys(VALID)) {
    assert.match(html, new RegExp(`name="${name}"`), name);
    assert.match(html, new RegExp(`id="host-${name}-error"`), name);
  }
  for (const name of ["full_name", "phone", "city", "neighborhood", "address", "capacity", "kashrut_level", "about_family"]) {
    assert.match(html, new RegExp(`<label for="host-${name}"`), name);
  }
  assert.match(html, /value="משפחת לוי"/);
  assert.match(html, /<option value="kosher" selected>/);
  assert.match(html, /value="saturday_lunch" checked/);
  assert.doesNotMatch(html, /value="seuda_shlishit" checked/);
  assert.match(html, /name="sleeping" value="yes" checked/);
});

test("the form has its own style names, so it cannot change the request form", () => {
  const html = form.renderFields(VALID);
  assert.doesNotMatch(html, /class="(form-grid|form-field|field-error)[ "]/);
  const styles = read("styles.css");
  for (const name of ["host-form-grid", "host-field", "host-field-error"]) {
    assert.match(html, new RegExp(`class="${name}[ "]`), name);
    assert.ok(styles.includes(`.${name} {`), name);
  }
});

test("values are escaped before they are shown", () => {
  const html = form.renderFields({ ...VALID, full_name: '"><img src=x>', about_family: "</textarea><script>" });
  assert.doesNotMatch(html, /<img|<script>/);
});

test("a submitted application waits for approval and keeps no link to the form", async () => {
  const typed = { ...VALID };
  const saved = await window.AII_HOST_DATA.submitApplication(typed);
  assert.equal(saved.application_status, "pending");
  assert.equal(saved.full_name, VALID.full_name);
  typed.full_name = "אחר";
  assert.equal(saved.full_name, VALID.full_name);
});

test("the application screen is connected to its route and says it is a demo", () => {
  const screen = window.AII_SCREENS["host-apply"];
  assert.equal(typeof screen, "function");
  assert.match(read("host-apply.js"), /DEMO_NOTICE/);
  assert.match(read("layout.js"), /AII_SCREENS\[currentRoute\]/);
});

test("every script on the page is copied into the container image", () => {
  const scripts = [...read("index.html").matchAll(/<script src="\.\/([^"]+)"/g)].map((match) => match[1]);
  for (const name of ["host-form.js", "host-data.js", "host-apply.js"]) assert.ok(scripts.includes(name), name);
  assert.equal(scripts.at(-1), "layout.js");
  for (const name of scripts) {
    assert.ok(read("Dockerfile").includes(`COPY ${name} /usr/share/nginx/html/${name}`), name);
  }
});
