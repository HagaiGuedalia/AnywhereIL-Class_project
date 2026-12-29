"use strict";
// Run: docker run --rm -v ./frontend:/app -w /app node:24-alpine node --test

const { test } = require("node:test");
const assert = require("node:assert/strict");

global.window = {};
require("./localities.js");
require("./locality-picker.js");
require("./hosting-request.js");
const picker = window.AII_LOCALITIES;
const request = window.AII_HOSTING_REQUEST;

test("a search finds localities without exact spaces, hyphens or quotes", () => {
  for (const typed of ["תל אביב", "תל-אביב יפו", "תל אביב־יפו", " תלאביב "]) {
    assert.equal(picker.search(typed)[0], "תל אביב - יפו", typed);
  }
  assert.ok(picker.search("כפר חבד").includes('כפר חב"ד'));
  assert.ok(picker.search("שמש").includes("בית שמש"));
  assert.deepEqual(picker.search("אין מקום כזה"), []);
});

test("one or two letters of a double vav or yod do not matter", () => {
  assert.equal(picker.search("פתח תקוה")[0], "פתח תקווה");
  assert.ok(picker.search("קריית שמונה").includes("קרית שמונה"));
});

test("names that start with the typed text come first, and an empty search shows the whole list", () => {
  const found = picker.search("אילת");
  assert.equal(found[0], "אילת");
  assert.deepEqual(picker.search(""), window.AII_LOCALITY_NAMES);
});

test("only a full name counts as a choice", () => {
  assert.equal(picker.find("תל אביב-יפו"), "תל אביב - יפו");
  assert.equal(picker.find("בית שמש"), "בית שמש");
  for (const typed of ["תל אביב", "עיר שלא קיימת", "", null, undefined]) assert.equal(picker.find(typed), "", String(typed));
});

test("every official name is found as itself", () => {
  for (const name of window.AII_LOCALITY_NAMES) assert.equal(picker.find(name), name);
});

test("the field is an accessible search box and escapes its value", () => {
  const html = picker.renderField({ id: "req-city", name: "city", value: '"><img src=x>' });
  for (const part of ['id="req-city"', 'name="city"', 'role="combobox"', 'aria-autocomplete="list"', 'role="listbox"', 'aria-controls="req-city-list"']) {
    assert.ok(html.includes(part), part);
  }
  assert.doesNotMatch(html, /<img/);
});

test("the hosting request form uses the search field and refuses other text", () => {
  assert.match(request.renderHostingRequestPage(), /id="req-city"[^>]*role="combobox"/);
  const payload = { hosting_date: "2999-01-01", cities: ["בית שמש"], meals: ["friday_dinner"], sleeping: false };
  assert.equal(request.validateClientPayload(payload), "");
  assert.equal(request.validateClientPayload({ ...payload, cities: ["עיר שלא קיימת"] }), "יש לבחור עיר או יישוב מהרשימה.");
  assert.equal(request.validateClientPayload({ ...payload, cities: [] }), "יש לבחור עיר לאירוח.");
});
