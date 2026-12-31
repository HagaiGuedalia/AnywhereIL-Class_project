"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");

global.window = {};
require("./localities.js");
require("./locality-picker.js");
require("./host-form.js");
require("./api.js");
require("./host-data.js");
require("./admin-hosts.js");
const data = window.AII_HOST_DATA;
const { renderInvitations, invitationLink } = window.AII_ADMIN_HOSTS;

const INVITATION = {
  id: "a", status: "valid", created_at: "2026-12-31T10:00:00+00:00", expires_at: "2027-01-14T10:00:00+00:00", used_at: null, used_by: null
};

test("invitations are created and listed through the server", async (t) => {
  const calls = [];
  const original = global.fetch;
  t.after(() => { global.fetch = original; });
  global.fetch = async (url, options) => {
    calls.push([options.method, url]);
    return { ok: true, status: 200, json: async () => ({ token: "abc", invitations: [INVITATION] }) };
  };
  assert.equal((await data.createInvitation()).token, "abc");
  assert.deepEqual(await data.listInvitations(), [INVITATION]);
  const url = "http://localhost:8000/host-invitations";
  assert.deepEqual(calls, [["POST", url], ["GET", url]]);
});

test("the link opens the application form with the token", () => {
  const location = { origin: "https://example.invalid", pathname: "/app/" };
  assert.equal(invitationLink("a-_1", location), "https://example.invalid/app/#host-apply?invite=a-_1");
});

test("the admin sees which invitations were used and by whom", () => {
  const html = renderInvitations([
    INVITATION,
    { ...INVITATION, id: "b", status: "used", used_at: "2027-01-02T10:00:00+00:00", used_by: "משפחת <b>כהן</b>" },
    { ...INVITATION, id: "c", status: "expired" }
  ]);
  for (const text of ["ממתינה לשימוש", "נוצלה", "פג תוקף", "משפחת &lt;b&gt;כהן", "31.12.2026", "14.1.2027", "2.1.2027"]) {
    assert.ok(html.includes(text), text);
  }
  assert.doesNotMatch(html, /undefined|null|<b>/);
});

test("without invitations the list says so", () => {
  assert.match(renderInvitations([]), /עוד לא נוצרו הזמנות/);
});
