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
require("./api.js");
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

// Opens the real screen with a minimal page and submits it once.
async function submitScreen(t, reply, typed = VALID, invitation = null) {
  const element = () => ({ textContent: "", hidden: true, setAttribute() {}, removeAttribute() {}, focus() {}, addEventListener() {} });
  const errors = {};
  const status = element();
  const button = element();
  const page = { calls: [], errors, status, button };
  const formElement = {
    querySelector(selector) {
      if (selector === '[role="status"]') return status;
      if (selector === '[type="submit"]') return button;
      const place = selector.match(/^#host-(.+)-error$/);
      return place ? (errors[place[1]] ||= element()) : null;
    },
    querySelectorAll: () => [],
    addEventListener: (_, handler) => { page.submit = () => handler({ preventDefault() {} }); }
  };
  const root = { innerHTML: "", querySelector: (selector) => (selector === "form" ? formElement : element()) };
  const entries = Object.entries(typed).flatMap(([name, value]) =>
    [].concat(value ?? "").map((item) => [name, item === true ? "yes" : item === false ? "no" : String(item)]));
  const { FormData, fetch } = global;
  t.after(() => { Object.assign(global, { FormData, fetch }); delete window.AII_AUTH; delete window.location; });
  window.location = { hash: invitation ? "#host-apply?invite=" + invitation.token : "#host-apply" };
  global.FormData = function () { return entries; };
  global.fetch = async (url, options) => {
    page.calls.push({ url, options });
    if (url.endsWith("/check")) {
      if (invitation.status instanceof Error) throw invitation.status;
      return { ok: true, status: 200, json: async () => ({ status: invitation.status }) };
    }
    if (reply instanceof Error) throw reply;
    return { ok: reply.status < 300, status: reply.status, json: async () => reply.body };
  };
  window.AII_AUTH = { headers: { "X-Dev-Role": "applicant", "X-Dev-User-Id": "dev_applicant" } };
  await window.AII_SCREENS["host-apply"](root);
  page.formHtml = root.innerHTML;
  if (page.submit) await page.submit();
  page.html = root.innerHTML;
  return page;
}

test("a valid application is sent to the server and confirmed", async (t) => {
  const page = await submitScreen(t, { status: 201, body: { application_status: "pending" } });
  assert.equal(page.calls.length, 1);
  const { url, options } = page.calls[0];
  assert.equal(url, "http://localhost:8000/host-applications");
  assert.equal(options.method, "POST");
  assert.deepEqual(options.headers, {
    "Content-Type": "application/json", "X-Dev-Role": "applicant", "X-Dev-User-Id": "dev_applicant"
  });
  assert.deepEqual(JSON.parse(options.body), VALID);
  assert.match(page.html, /הבקשה התקבלה/);
});

test("an invalid application is not sent", async (t) => {
  const page = await submitScreen(t, { status: 201, body: {} }, { ...VALID, phone: "123" });
  assert.deepEqual(page.calls, []);
  assert.equal(page.errors.phone.textContent, "יש להזין מספר טלפון תקין");
});

test("errors the server finds are shown next to their fields", async (t) => {
  const page = await submitScreen(t, { status: 422, body: { errors: { city: "יש לבחור עיר או יישוב מהרשימה" } } });
  assert.equal(page.errors.city.textContent, "יש לבחור עיר או יישוב מהרשימה");
  assert.equal(page.errors.city.hidden, false);
  assert.equal(page.status.textContent, "יש לתקן את השדות המסומנים.");
});

for (const [name, reply, message] of [
  ["not signed in", { status: 401, body: {} }, /להתחבר/],
  ["already has a role", { status: 403, body: {} }, /תפקיד/],
  ["already applied", { status: 409, body: {} }, /כבר הגשתם/],
  ["database unavailable", { status: 503, body: {} }, /לא זמינה/],
  ["server error", { status: 500, body: { detail: "Database write failed" } }, /השמירה נכשלה/],
  ["no connection", new TypeError("Failed to fetch"), /השמירה נכשלה/]
]) {
  test(`a refused application explains why and keeps the form: ${name}`, async (t) => {
    const page = await submitScreen(t, reply);
    assert.match(page.status.textContent, message);
    assert.equal(page.html, page.formHtml);
    assert.equal(page.button.disabled, false);
  });
}

test("a family registers from a valid invitation link and still waits for approval", async (t) => {
  const page = await submitScreen(t, { status: 201, body: {} }, VALID, { token: "abc-_1", status: "valid" });
  assert.match(page.formHtml, /הוזמנתם/);
  assert.deepEqual(page.calls.map(({ url, options }) => [options.method, url, JSON.parse(options.body)]), [
    ["POST", "http://localhost:8000/host-invitations/check", { token: "abc-_1" }],
    ["POST", "http://localhost:8000/host-invitations/redeem", { token: "abc-_1", application: VALID }]
  ]);
  assert.match(page.html, /הבקשה התקבלה/);
  assert.match(page.html, /עד לאישור אי אפשר לארח/);
});

for (const [status, message] of [["used", /כבר השתמשו בקישור/], ["expired", /פג תוקף/], ["unknown", /הקישור לא תקין/]]) {
  test(`a link that is ${status} explains why, without a form`, async (t) => {
    const page = await submitScreen(t, { status: 201, body: {} }, VALID, { token: "abc", status });
    assert.match(page.html, message);
    assert.match(page.html, /href="#host-apply"/);
    assert.equal(page.submit, undefined);
    assert.equal(page.calls.length, 1);
  });
}

test("a link that could not be checked can be tried again", async (t) => {
  const page = await submitScreen(t, null, VALID, { token: "abc", status: new TypeError("Failed to fetch") });
  assert.match(page.html, /לא ניתן לבדוק את הקישור/);
  assert.match(page.html, /<button/);
});

for (const [name, code] of [["used meanwhile", 410], ["unknown", 404]]) {
  test(`a link refused while saving keeps the form: ${name}`, async (t) => {
    const page = await submitScreen(t, { status: code, body: {} }, VALID, { token: "abc", status: "valid" });
    assert.match(page.status.textContent, /הקישור כבר לא תקף/);
    assert.equal(page.html, page.formHtml);
  });
}

test("the page address can carry an invitation next to the route", () => {
  const source = read("layout.js").match(/function getRouteFromHash\(\) \{[\s\S]*?\n  \}/)[0];
  const routeOf = (hash) => new Function("window", source + "; return getRouteFromHash();")({ location: { hash } });
  assert.equal(routeOf("#host-apply?invite=abc"), "host-apply");
  assert.equal(routeOf("#/host-apply"), "host-apply");
  assert.equal(routeOf(""), "home");
});

test("the application screen is connected to its route and is no longer a demo", () => {
  const screen = window.AII_SCREENS["host-apply"];
  assert.equal(typeof screen, "function");
  assert.doesNotMatch(read("host-apply.js"), /DEMO_NOTICE/);
  assert.match(read("layout.js"), /AII_SCREENS\[currentRoute\]/);
});

test("every script on the page is copied into the container image", () => {
  const scripts = [...read("index.html").matchAll(/<script src="\.\/([^"]+)"/g)].map((match) => match[1]);
  for (const name of ["host-form.js", "host-data.js", "host-apply.js"]) assert.ok(scripts.includes(name), name);
  assert.equal(scripts.at(-1), "layout.js");
  for (const name of scripts) {
    if (name === "supabase-config.js") {
      assert.ok(read("Dockerfile").includes("COPY 20-supabase-config.sh /docker-entrypoint.d/"), name);
      continue;
    }
    if (name === "supabase-client.js") {
      assert.ok(read("Dockerfile").includes("dist/umd/supabase.js /usr/share/nginx/html/supabase-client.js"), name);
      continue;
    }
    assert.ok(read("Dockerfile").includes(`COPY ${name} /usr/share/nginx/html/${name}`), name);
  }
});
