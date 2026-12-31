"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const authScript = fs.readFileSync(path.join(__dirname, "auth.js"), "utf8");
const layoutScript = fs.readFileSync(path.join(__dirname, "layout.js"), "utf8");
const navigation = JSON.parse(fs.readFileSync(path.join(__dirname, "navigation.json"), "utf8"));

async function page(hash, options = {}) {
  const listeners = {};
  const windowListeners = {};
  const timers = [];
  const storage = new Map(options.storage || []);
  const location = new URL("https://app.example/index.html" + (options.query || "") + hash);
  const elements = {
    "main-content": { innerHTML: "" },
    "auth-action": { disabled: true, setAttribute() {}, addEventListener() {} },
    "auth-status": { textContent: "" },
    "auth-user": {},
    "role-switcher": { addEventListener() {} },
    "active-role-badge": {},
    "desktop-nav": {},
    "mobile-nav": { classList: { remove() {} } }
  };
  const doc = {
    addEventListener(name, callback) { (listeners[name] ||= []).push(callback); },
    dispatchEvent(event) { for (const callback of listeners[event.type] || []) callback(event); },
    getElementById(id) { return elements[id] || null; },
    querySelector() { return null; }
  };
  let authListener;
  const sessionStorage = {
    getItem(key) { return storage.get(key) || null; },
    setItem(key, value) { storage.set(key, value); },
    removeItem(key) { storage.delete(key); }
  };
  const window = {
    location, sessionStorage,
    AII_SUPABASE_CONFIG: { url: "url", anonKey: "key" },
    supabase: { createClient() { return { auth: {
      onAuthStateChange(callback) { authListener = callback; }
    } }; } },
    history: { replaceState(_state, _title, url) { location.href = new URL(url, location.href).href; } },
    addEventListener(name, callback) { windowListeners[name] = callback; },
    scrollTo() {}
  };
  const context = {
    window, document: doc, sessionStorage, URL,
    CustomEvent: class { constructor(type, data) { this.type = type; this.detail = data.detail; } },
    setTimeout(callback) { timers.push(callback); },
    fetch: async (url) => {
      if (url === "./navigation.json") return { ok: true, json: async () => options.navigation || navigation };
      if (url === "/auth/me") return options.identity || { ok: false };
      throw new Error("Unexpected request: " + url);
    }
  };
  vm.runInNewContext(authScript, context);
  vm.runInNewContext(layoutScript, context);
  for (const callback of listeners.DOMContentLoaded) await callback();
  return {
    window, elements,
    auth(event, session) { authListener(event, session); },
    async resolveRole() {
      while (timers.length) {
        timers.shift()();
        await new Promise((resolve) => setImmediate(resolve));
      }
    },
    hashchange(hash) {
      location.hash = hash;
      windowListeners.hashchange();
    }
  };
}

const session = { access_token: "token", user: { id: "user-1" } };
const identity = (role) => ({ ok: true, json: async () => ({ id: "user-1", role }) });

test("direct links wait for the trusted role, then allow or redirect by role", async () => {
  for (const [role, route, expected] of [
    ["admin", "admin-hosts", "admin-hosts"],
    ["guest", "admin-hosts", "home"],
    ["host", "host-profile", "host-profile"],
    [null, "my-requests", "home"],
    ["guest", "host-profile", "home"]
  ]) {
    const app = await page("#" + route + "?ref=123", { identity: identity(role) });
    assert.match(app.elements["main-content"].innerHTML, /בודק הרשאות/);
    assert.equal(app.window.location.hash, "#" + route + "?ref=123");
    app.auth("INITIAL_SESSION", session);
    await app.resolveRole();
    assert.equal(app.window.location.hash, expected === route ? "#" + route + "?ref=123" : "#home");
  }
});

test("anonymous, failed identity, unknown paths and sign-out redirect without retaining protected routes", async () => {
  const anonymous = await page("#admin-hosts");
  anonymous.auth("INITIAL_SESSION", null);
  assert.equal(anonymous.window.location.hash, "#home");
  anonymous.hashchange("#not-a-page");
  assert.equal(anonymous.window.location.hash, "#home");
  anonymous.hashchange("#constructor");
  assert.equal(anonymous.window.location.hash, "#home");
  anonymous.hashchange("#terms");
  assert.equal(anonymous.window.location.hash, "#terms");

  const unavailable = await page("#admin-hosts", { identity: { ok: false } });
  unavailable.auth("INITIAL_SESSION", session);
  await unavailable.resolveRole();
  assert.equal(unavailable.window.location.hash, "#home");
  assert.match(unavailable.elements["auth-status"].textContent, /לא ניתן לטעון/);

  const signedIn = await page("#admin-hosts", { identity: identity("admin") });
  signedIn.auth("INITIAL_SESSION", session);
  await signedIn.resolveRole();
  signedIn.auth("SIGNED_OUT", null);
  assert.equal(signedIn.window.location.hash, "#home");
  signedIn.window.AII_LAYOUT.setRole("admin");
  assert.equal(signedIn.window.AII_AUTH.role, "visitor");
  signedIn.hashchange("#admin-hosts");
  assert.equal(signedIn.window.location.hash, "#home");
});

test("OAuth return is retained while role loads and is checked before rendering", async () => {
  for (const [role, expected] of [["admin", "#admin-hosts?tab=pending"], ["guest", "#home"]]) {
    const app = await page("#access_token=secret", {
      query: "?aii_auth_callback=1",
      storage: [["aii_auth_return_route", "#admin-hosts?tab=pending"]],
      identity: identity(role)
    });

    assert.equal(app.window.location.hash, "#access_token=secret");
    app.auth("SIGNED_IN", session);
    app.hashchange(app.window.location.hash);
    assert.match(app.elements["main-content"].innerHTML, /בודק הרשאות/);
    await app.resolveRole();
    assert.equal(app.window.location.hash, expected);
  }
});

test("an invalid or forbidden role default falls back to home", async () => {
  for (const fallback of ["admin-hosts", "https://evil.example/", "constructor"]) {
    const config = structuredClone(navigation);
    config.roles.guest.defaultRoute = fallback;
    const app = await page("#host-profile", { identity: identity("guest"), navigation: config });
    app.auth("INITIAL_SESSION", session);
    await app.resolveRole();
    assert.equal(app.window.location.href, "https://app.example/index.html#home");
    app.hashchange("#home");
    assert.equal(app.window.location.hash, "#home");
  }
});

test("authorized screen sees the current token after role loading and not after sign-out", async () => {
  const app = await page("#host-profile", { identity: identity("host") });
  const tokens = [];
  app.window.AII_SCREENS = {
    "host-profile"() { tokens.push(app.window.AII_AUTH_UI.getApiHeaders().Authorization); }
  };
  app.auth("INITIAL_SESSION", session);
  assert.equal(app.window.AII_AUTH.roleStatus, "pending");
  assert.deepEqual(tokens, []);
  await app.resolveRole();
  assert.equal(app.window.AII_AUTH.roleStatus, "ready");
  assert.deepEqual(tokens, ["Bearer token"]);
  app.auth("TOKEN_REFRESHED", { access_token: "refreshed", user: { id: "user-1" } });
  assert.equal(app.window.AII_AUTH.roleStatus, "pending");
  assert.equal(tokens.length, 1);
  await app.resolveRole();
  assert.equal(app.window.AII_AUTH.roleStatus, "ready");
  assert.deepEqual(tokens, ["Bearer token", "Bearer refreshed"]);
  app.auth("SIGNED_OUT", null);
  assert.equal(app.window.location.hash, "#home");
  assert.equal(app.window.AII_AUTH.roleStatus, "ready");
  assert.equal(app.window.AII_AUTH_UI.getApiHeaders().Authorization, undefined);
});
