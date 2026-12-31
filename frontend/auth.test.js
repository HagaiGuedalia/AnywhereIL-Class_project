"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const authScript = fs.readFileSync(path.join(__dirname, "auth.js"), "utf8");
const layoutScript = fs.readFileSync(path.join(__dirname, "layout.js"), "utf8");

function createAuthPage(config, authMethods, options = {}) {
  const elements = {
    "auth-action": {
      disabled: true,
      textContent: "התחברות עם Google",
      attributes: {},
      listeners: {},
      addEventListener(name, callback) {
        this.listeners[name] = callback;
      },
      setAttribute(name, value) {
        this.attributes[name] = value;
      }
    },
    "auth-user": { hidden: true, textContent: "" },
    "auth-status": { textContent: "" }
  };
  const documentListeners = {};
  const events = [];
  const timers = [];
  const storage = options.storage || new Map();
  const location = new URL(options.url || "https://app.example/index.html#home");
  let authStateListener;
  const window = {
    AII_SUPABASE_CONFIG: config,
    location,
    sessionStorage: options.sessionStorage || {
      getItem(key) { return storage.has(key) ? storage.get(key) : null; },
      setItem(key, value) { storage.set(key, value); },
      removeItem(key) { storage.delete(key); }
    },
    history: {
      replaceState(_state, _title, url) {
        location.href = new URL(url, location.href).href;
      }
    },
    supabase: {
      createClient(url, anonKey) {
        assert.equal(url, config.url);
        assert.equal(anonKey, config.anonKey);
        return {
          auth: {
            onAuthStateChange(callback) {
              authStateListener = callback;
              return { data: { subscription: { unsubscribe() {} } } };
            },
            ...authMethods
          }
        };
      }
    }
  };
  const document = {
    getElementById(id) {
      return elements[id] || null;
    },
    addEventListener(name, callback) {
      documentListeners[name] = callback;
    },
    dispatchEvent(event) {
      events.push(event);
    }
  };
  const context = {
    window,
    document,
    URL,
    fetch: options.fetch || (async () => { throw new Error("offline"); }),
    setTimeout(callback) { timers.push(callback); },
    CustomEvent: class {
      constructor(type, options) {
        this.type = type;
        this.detail = options.detail;
      }
    }
  };
  vm.runInNewContext(authScript, context);
  window.AII_AUTH_UI.initialize();

  return {
    button: elements["auth-action"],
    userLabel: elements["auth-user"],
    status: elements["auth-status"],
    events,
    window,
    storage,
    authStateListener,
    async runTimers() {
      while (timers.length) {
        timers.shift()();
        await new Promise((resolve) => setImmediate(resolve));
      }
    }
  };
}

test("Google login starts Supabase OAuth", async () => {
  let options;
  const page = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" },
    {
      signInWithOAuth: async (value) => {
        options = value;
        return { error: null };
      },
      signOut: async () => ({ error: null })
    }
  );

  await page.button.listeners.click();

  assert.equal(options.provider, "google");
  assert.equal(options.options.redirectTo, "https://app.example/index.html?aii_auth_callback=1");
  assert.equal(page.status.textContent, "מעבירים להתחברות של Google…");
});

test("OAuth returns to the previous route and keeps its query and site query", async () => {
  const storage = new Map();
  let redirectTo;
  const page = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" },
    { signInWithOAuth: async (value) => { redirectTo = value.options.redirectTo; return { error: null }; } },
    { storage, url: "https://app.example/index.html?lang=he#host-apply?invite=abc%2F123" }
  );
  await page.button.listeners.click();
  assert.equal(redirectTo, "https://app.example/index.html?lang=he&aii_auth_callback=1");

  const callback = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" },
    {},
    { storage, url: redirectTo + "#access_token=secret&token_type=bearer" }
  );
  callback.authStateListener("SIGNED_IN", { user: { id: "user-1" } });
  assert.equal(callback.window.location.href, "https://app.example/index.html?lang=he#host-apply?invite=abc%2F123");
  assert.equal(storage.size, 0);
});

test("callback restores the route on INITIAL_SESSION and never navigates to stored external URLs", () => {
  for (const route of ["https://evil.example/", "//evil.example/", "#//evil.example", "#home\nbad"]) {
    const storage = new Map([["aii_auth_return_route", route]]);
    const page = createAuthPage(
      { url: "https://example.supabase.co", anonKey: "public-key" }, {},
      { storage, url: "https://app.example/index.html?aii_auth_callback=1#access_token=secret" }
    );
    page.authStateListener("INITIAL_SESSION", { user: { id: "user-1" } });
    assert.equal(page.window.location.href, "https://app.example/index.html#home");
    assert.equal(storage.size, 0);
  }
});

test("unsuccessful callback does not restore the pending route", () => {
  const storage = new Map([["aii_auth_return_route", "#request"]]);
  const page = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" }, {},
    { storage, url: "https://app.example/index.html?aii_auth_callback=1#error=access_denied" }
  );
  page.authStateListener("INITIAL_SESSION", null);
  assert.equal(page.window.location.hash, "#home");
  assert.equal(storage.size, 0);
  assert.match(page.status.textContent, /לא הושלמה/);
});

test("ordinary sign-in events do not consume pending return routes", () => {
  const storage = new Map([["aii_auth_return_route", "#request"]]);
  const page = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" }, {},
    { storage, url: "https://app.example/index.html#terms" }
  );
  page.authStateListener("SIGNED_IN", { user: { id: "user-1" } });
  assert.equal(page.window.location.hash, "#terms");
  assert.equal(storage.get("aii_auth_return_route"), "#request");
});

test("storage failure prevents sign-in and displays an error", async () => {
  let started = false;
  const page = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" },
    { signInWithOAuth: async () => { started = true; return { error: null }; } },
    { sessionStorage: { setItem() { throw new Error("storage blocked"); } } }
  );
  await page.button.listeners.click();
  assert.equal(started, false);
  assert.match(page.status.textContent, /נכשלה/);
});

test("OAuth errors discard the saved route", async () => {
  const page = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" },
    { signInWithOAuth: async () => ({ error: new Error("unavailable") }) }
  );
  await page.button.listeners.click();
  assert.equal(page.storage.size, 0);
  assert.match(page.status.textContent, /נכשלה/);
});

test("OAuth exceptions discard the saved route", async () => {
  const page = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" },
    { signInWithOAuth: async () => { throw new Error("offline"); } }
  );
  await page.button.listeners.click();
  assert.equal(page.storage.size, 0);
  assert.match(page.status.textContent, /נכשלה/);
});

test("layout leaves the OAuth fragment intact until auth processes it", async () => {
  const location = new URL("https://app.example/index.html?aii_auth_callback=1#access_token=secret");
  let init;
  const document = {
    addEventListener(name, callback) { if (name === "DOMContentLoaded") init = callback; },
    getElementById() { return null; },
    querySelector() { return null; },
    dispatchEvent() {}
  };
  const window = { location, addEventListener() {}, history: { replaceState() { throw new Error("fragment replaced"); } } };
  const nav = {
    roles: { visitor: { label: "Visitor", defaultRoute: "home", nav: [] } },
    routes: { home: { title: "Home", roles: ["visitor"] } }
  };
  vm.runInNewContext(layoutScript, {
    window, document, URL,
    sessionStorage: { getItem() { return null; }, setItem() {} },
    fetch: async () => ({ ok: true, json: async () => nav }),
    CustomEvent: class { constructor(type, options) { this.type = type; this.detail = options.detail; } }
  });
  await init();
  assert.equal(location.hash, "#access_token=secret");
});

test("the Supabase session updates the application auth state without preview headers", () => {
  const page = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" },
    { signInWithOAuth: async () => ({ error: null }), signOut: async () => ({ error: null }) }
  );

  page.authStateListener("SIGNED_IN", {
    user: { id: "supabase-user-id", email: "guest@example.com" }
  });

  assert.equal(page.window.AII_AUTH.userId, "supabase-user-id");
  assert.equal(page.window.AII_AUTH.email, "guest@example.com");
  assert.equal(page.window.AII_AUTH.isAuthenticated, true);
  assert.equal(page.window.AII_AUTH.source, "supabase");
  assert.deepEqual(Object.keys(page.window.AII_AUTH.headers), []);
  assert.equal(page.button.textContent, "יציאה");
  assert.equal(page.userLabel.textContent, "guest@example.com");
  assert.equal(page.events.at(-1).type, "aii:auth-changed");
});

test("sign out calls Supabase and reports errors without losing the session", async () => {
  const page = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" },
    {
      signInWithOAuth: async () => ({ error: null }),
      signOut: async () => ({ error: new Error("offline") })
    }
  );
  page.authStateListener("SIGNED_IN", { user: { id: "user-1", email: "user@example.com" } });

  await page.button.listeners.click();

  assert.equal(page.status.textContent, "הפעולה נכשלה. בדקו את הגדרות Supabase ונסו שוב.");
  assert.equal(page.window.AII_AUTH.isAuthenticated, true);
  assert.equal(page.button.textContent, "יציאה");
});

test("successful sign out clears the session and restores the login button", async () => {
  let signOutOptions;
  const page = createAuthPage(
    { url: "https://example.supabase.co", anonKey: "public-key" },
    {
      signInWithOAuth: async () => ({ error: null }),
      signOut: async (options) => {
        signOutOptions = options;
        page.authStateListener("SIGNED_OUT", null);
        return { error: null };
      }
    }
  );
  page.authStateListener("SIGNED_IN", { user: { id: "user-1", email: "user@example.com" } });

  await page.button.listeners.click();

  assert.equal(page.window.AII_AUTH.isAuthenticated, false);
  assert.equal(signOutOptions.scope, "local");
  assert.equal(page.userLabel.hidden, true);
  assert.equal(page.button.textContent, "התחברות עם Google");
  assert.equal(page.status.textContent, "יצאת מהחשבון.");
});

test("auth controls stay unavailable until Supabase public config is provided", () => {
  const page = createAuthPage(
    { url: "", anonKey: "" },
    { signInWithOAuth: async () => ({ error: null }), signOut: async () => ({ error: null }) }
  );

  assert.equal(page.button.disabled, true);
  assert.match(page.status.textContent, /Supabase URL ומפתח anon ציבורי/);
});

test("loads only the server-authorized role for the current identity", async () => {
  for (const [serverRole, expected] of [["guest", "guest"], ["host", "host"], ["admin", "admin"], [null, "applicant"]]) {
    let request;
    const page = createAuthPage({ url: "url", anonKey: "key" }, {}, {
      fetch: async (url, options) => {
        request = { url, options };
        return { ok: true, json: async () => ({ id: "user-1", role: serverRole }) };
      }
    });
    page.authStateListener("SIGNED_IN", {
      access_token: "token", user: { id: "user-1", user_metadata: { role: "admin" } }
    });
    assert.equal(page.window.AII_AUTH.role, "visitor");
    await page.runTimers();
    assert.equal(page.window.AII_AUTH.role, expected);
    assert.equal(request.url, "/auth/me");
    assert.equal(request.options.headers.Authorization, "Bearer token");
    assert.deepEqual(Object.keys(page.window.AII_AUTH.headers), []);
  }
});

test("unavailable, malformed, or mismatched identities remain unprivileged", async () => {
  for (const result of [
    { ok: false },
    { ok: true, json: async () => ({ id: "another-user", role: "admin" }) },
    { ok: true, json: async () => ({ id: "user-1", role: "owner" }) },
    { ok: true, json: async () => ({ id: "user-1" }) }
  ]) {
    const page = createAuthPage({ url: "url", anonKey: "key" }, {}, { fetch: async () => result });
    page.authStateListener("SIGNED_IN", { access_token: "token", user: { id: "user-1" } });
    await page.runTimers();
    assert.equal(page.window.AII_AUTH.role, "visitor");
    assert.match(page.status.textContent, /לא ניתן לטעון את התפקיד/);
  }
});

test("a stale role response cannot restore privileges after sign-out", async () => {
  let resolveResponse;
  const page = createAuthPage({ url: "url", anonKey: "key" }, {}, {
    fetch: () => new Promise((resolve) => { resolveResponse = resolve; })
  });
  page.authStateListener("SIGNED_IN", { access_token: "token", user: { id: "user-1" } });
  await page.runTimers();
  page.authStateListener("SIGNED_OUT", null);
  resolveResponse({ ok: true, json: async () => ({ id: "user-1", role: "admin" }) });
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(page.window.AII_AUTH.isAuthenticated, false);
  assert.equal(page.window.AII_AUTH.role, "visitor");
});

test("the latest session wins when responses arrive out of order", async () => {
  const pending = [];
  const page = createAuthPage({ url: "url", anonKey: "key" }, {}, {
    fetch: () => new Promise((resolve) => pending.push(resolve))
  });
  page.authStateListener("SIGNED_IN", { access_token: "first", user: { id: "first" } });
  await page.runTimers();
  page.authStateListener("SIGNED_IN", { access_token: "second", user: { id: "second" } });
  await page.runTimers();
  pending[1]({ ok: true, json: async () => ({ id: "second", role: "guest" }) });
  await new Promise((resolve) => setImmediate(resolve));
  pending[0]({ ok: true, json: async () => ({ id: "first", role: "admin" }) });
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(page.window.AII_AUTH.userId, "second");
  assert.equal(page.window.AII_AUTH.role, "guest");
});

test("layout renders role changes and preserves a session received before layout initialization", async () => {
  const listeners = {};
  const elements = {
    "desktop-nav": { innerHTML: "" }, "mobile-nav": { innerHTML: "" },
    "active-role-badge": { textContent: "" }, "role-switcher": { value: "", addEventListener() {} }
  };
  const roleBar = { hidden: false };
  const nav = {
    roles: {
      visitor: { label: "Visitor", nav: [{ route: "home", label: "Home" }] },
      admin: { label: "Admin", nav: [{ route: "admin", label: "Admin page" }] }
    },
    routes: { home: { title: "Home", roles: ["visitor", "admin"] }, admin: { title: "Admin", roles: ["admin"] } }
  };
  const document = {
    addEventListener(name, callback) { listeners[name] = callback; },
    getElementById(id) { return elements[id] || null; },
    querySelector(selector) { return selector === ".role-bar" ? roleBar : null; },
    dispatchEvent(event) { if (listeners[event.type]) listeners[event.type](event); }
  };
  const window = {
    AII_AUTH: { source: "supabase", isAuthenticated: true, role: "admin" },
    location: new URL("https://app.example/#home"), addEventListener() {}, history: {}
  };
  vm.runInNewContext(layoutScript, {
    window, document, URL,
    sessionStorage: { getItem() { return "visitor"; }, setItem() {} },
    fetch: async () => ({ ok: true, json: async () => nav }),
    CustomEvent: class { constructor(type, options) { this.type = type; this.detail = options.detail; } }
  });
  await listeners.DOMContentLoaded();
  assert.equal(window.AII_AUTH.role, "admin");
  assert.match(elements["desktop-nav"].innerHTML, /Admin page/);
  assert.match(elements["mobile-nav"].innerHTML, /Admin page/);
  assert.equal(roleBar.hidden, true);
  document.dispatchEvent({ type: "aii:auth-changed", detail: { source: "supabase", isAuthenticated: false } });
  assert.match(elements["desktop-nav"].innerHTML, /Home/);
  assert.equal(elements["active-role-badge"].textContent, "Visitor");
  assert.equal(roleBar.hidden, false);
});
