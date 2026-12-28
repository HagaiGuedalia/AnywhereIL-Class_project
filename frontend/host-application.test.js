"use strict";
// Run: docker run --rm -v ./frontend:/app -w /app node:24-alpine node --test

const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

global.window = {};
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
  children_count: 4,
  english_level: "fluent",
  capacity: 3,
  allowed_meals: ["friday_dinner", "saturday_lunch"],
  kashrut_level: "kosher",
  sleeping: true,
  about: "אוהבים לארח."
};
const errorsFor = (changes) => form.validate({ ...VALID, ...changes });

test("typed form entries become the values the API expects", () => {
  const entries = [
    ["full_name", "  משפחת לוי "], ["phone", "050-123 4567"], ["city", "בית שמש"], ["neighborhood", "שיינפלד"],
    ["children_count", "4"], ["english_level", "fluent"], ["capacity", "3"], ["allowed_meals", "friday_dinner"],
    ["allowed_meals", "saturday_lunch"], ["kashrut_level", "kosher"], ["sleeping", "yes"], ["about", "אוהבים לארח."]
  ];
  assert.deepEqual(form.parseEntries(entries), VALID);
  assert.equal(form.parseEntries([["sleeping", "no"]]).sleeping, false);
});

test("an untouched form reports every required field and only them", () => {
  assert.deepEqual(form.validate(form.parseEntries([])), {
    full_name: "שדה חובה", phone: "שדה חובה", city: "שדה חובה", children_count: "שדה חובה",
    english_level: "שדה חובה", capacity: "שדה חובה", allowed_meals: "יש לבחור לפחות סעודה אחת",
    kashrut_level: "שדה חובה", sleeping: "שדה חובה"
  });
});

test("a valid application has no errors, also with zero children and no sleeping place", () => {
  assert.deepEqual(errorsFor({}), {});
  assert.deepEqual(errorsFor({ children_count: 0, sleeping: false, neighborhood: "", about: "" }), {});
});

test("limits and messages match the backend", () => {
  for (const [field, low, high] of [["children_count", 0, 20], ["capacity", 1, 20]]) {
    const message = `יש להזין מספר שלם בין ${low} ל-${high}`;
    for (const value of [low, high]) assert.deepEqual(errorsFor({ [field]: value }), {});
    for (const value of [low - 1, high + 1, 2.5, NaN]) assert.deepEqual(errorsFor({ [field]: value }), { [field]: message });
  }
  for (const [field, limit] of [["full_name", 120], ["city", 100], ["neighborhood", 100], ["about", 1000]]) {
    assert.deepEqual(errorsFor({ [field]: "א".repeat(limit) }), {});
    assert.deepEqual(errorsFor({ [field]: "א".repeat(limit + 1) }), { [field]: `אפשר להזין עד ${limit} תווים` });
  }
  for (const phone of ["123456", "1".repeat(16), "050abc4567"]) {
    assert.deepEqual(errorsFor({ phone }), { phone: "יש להזין מספר טלפון תקין" });
  }
  assert.deepEqual(errorsFor({ kashrut_level: "vegan" }), { kashrut_level: "יש לבחור ערך מהרשימה" });
  assert.deepEqual(errorsFor({ allowed_meals: ["breakfast"] }), { allowed_meals: "יש לבחור ערך מהרשימה" });
});

test("every field has a label, an error place and its current value", () => {
  const html = form.renderFields(VALID);
  for (const name of Object.keys(VALID)) {
    assert.match(html, new RegExp(`name="${name}"`), name);
    assert.match(html, new RegExp(`id="host-${name}-error"`), name);
  }
  for (const name of ["full_name", "phone", "city", "neighborhood", "children_count", "english_level", "capacity", "kashrut_level", "about"]) {
    assert.match(html, new RegExp(`<label for="host-${name}"`), name);
  }
  assert.match(html, /value="משפחת לוי"/);
  assert.match(html, /<option value="fluent" selected>/);
  assert.match(html, /value="saturday_lunch" checked/);
  assert.doesNotMatch(html, /value="seuda_shlishit" checked/);
  assert.match(html, /name="sleeping" value="yes" checked/);
});

test("values are escaped before they are shown", () => {
  const html = form.renderFields({ ...VALID, full_name: '"><img src=x>', about: "</textarea><script>" });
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

test("every script on the page is served by the container and by docker compose", () => {
  const scripts = [...read("index.html").matchAll(/<script src="\.\/([^"]+)"/g)].map((match) => match[1]);
  for (const name of ["host-form.js", "host-data.js", "host-apply.js"]) assert.ok(scripts.includes(name), name);
  assert.equal(scripts.at(-1), "layout.js");
  for (const name of scripts) {
    assert.ok(read("Dockerfile").includes(`COPY ${name} /usr/share/nginx/html/${name}`), name);
  }
  const compose = path.join(__dirname, "..", "docker-compose.yml");
  if (fs.existsSync(compose)) {
    for (const name of scripts) assert.ok(fs.readFileSync(compose, "utf8").includes(`./frontend/${name}:`), name);
  }
});
