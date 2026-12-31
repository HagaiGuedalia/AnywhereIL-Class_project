"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const authScript = fs.readFileSync(path.join(__dirname, "auth.js"), "utf8");
const layoutScript = fs.readFileSync(path.join(__dirname, "layout.js"), "utf8");
const hostDataScript = fs.readFileSync(path.join(__dirname, "host-data.js"), "utf8");
const hostingRequestScript = fs.readFileSync(path.join(__dirname, "hosting-request.js"), "utf8");
const apiScript = fs.readFileSync(path.join(__dirname, "api.js"), "utf8");
const homeScript = fs.readFileSync(path.join(__dirname, "home.js"), "utf8");
const navigation = JSON.parse(fs.readFileSync(path.join(__dirname, "navigation.json"), "utf8"));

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
    addEventListener() {},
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
    querySelectorAll() { return []; },
    querySelector() { return null; },
    addEventListener(name, callback) {
      documentListeners[name] = callback;
    },
    dispatchEvent(event) {
      events.push(event);
      if (documentListeners[event.type]) documentListeners[event.type](event);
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
  vm.runInNewContext(apiScript, context);
  window.AII_AUTH_UI.initialize();

  return {
    button: elements["auth-action"],
    userLabel: elements["auth-user"],
    status: elements["auth-status"],
    events,
    window,
    document,
    elements,
    storage,
    authStateListener,
    runScript(script) { vm.runInNewContext(script, context); },
    initLayout() { return documentListeners.DOMContentLoaded(); },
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

test("verified session reaches host API without exposing the token in auth events", async () => {
  const calls = [];
  const page = createAuthPage({ url: "url", anonKey: "key" }, {}, {
    fetch: async (url, options) => {
      calls.push({ url, options });
      if (url === "/auth/me") return { ok: true, json: async () => ({ id: "user-1", role: "host" }) };
      return { ok: true, json: async () => ({ name: "profile" }) };
    }
  });
  page.runScript(hostDataScript);
  page.authStateListener("SIGNED_IN", { access_token: "first-token", user: { id: "user-1" } });
  await page.runTimers();
  await page.window.AII_HOST_DATA.getMyProfile();
  assert.equal(calls.at(-1).url, "/api/host-profile");
  assert.equal(calls.at(-1).options.headers.Authorization, "Bearer first-token");
  assert.equal(calls.at(-1).options.redirect, "error");
  assert.throws(() => page.window.AII_API.request("//evil.example/"), /Invalid API path/);
  assert.throws(() => page.window.AII_API.request("/\\evil.example/"), /Invalid API path/);
  assert.equal(JSON.stringify(page.events).includes("first-token"), false);

  page.authStateListener("TOKEN_REFRESHED", { access_token: "new-token", user: { id: "user-1" } });
  await page.window.AII_HOST_DATA.getMyProfile();
  assert.equal(calls.at(-1).options.headers.Authorization, "Bearer new-token");
  page.authStateListener("SIGNED_OUT", null);
  await page.window.AII_HOST_DATA.getMyProfile();
  assert.equal(calls.at(-1).url, "/api/host-profile");
  assert.equal(calls.at(-1).options.headers.Authorization, undefined);
  assert.equal(Object.keys(page.window.AII_AUTH_UI.getApiHeaders()).length, 0);
  page.window.AII_AUTH = { source: "dev-switcher", headers: { "X-Dev-Role": "host", "X-Dev-User-Id": "dev_host" } };
  await page.window.AII_HOST_DATA.getMyProfile();
  assert.equal(calls.at(-1).url, "http://localhost:8000/host-profile");
  assert.equal(calls.at(-1).options.headers["X-Dev-User-Id"], "dev_host");
  assert.equal(calls.at(-1).options.headers.Authorization, undefined);
  page.window.AII_AUTH.headers.Authorization = "Bearer must-not-leak";
  await page.window.AII_API.request("/host-profile", { headers: { Authorization: "Bearer must-not-leak" } });
  assert.equal(calls.at(-1).options.headers.Authorization, undefined);
});

test("infrastructure controls and protected requests are restricted to the active admin", async () => {
  const calls = [];
  let release;
  const page = createAuthPage({ url: "url", anonKey: "key" }, {}, {
    fetch: async (url, options) => {
      calls.push({ url, options });
      if (url === "./navigation.json") return { ok: true, json: async () => navigation };
      if (url === "/auth/me") return { ok: true, json: async () => ({ id: "admin-id", role: "admin" }) };
      if (url.endsWith("/health")) return { ok: true, json: async () => ({ status: "ok" }) };
      if (url === "/api/checks/count") return { ok: true, json: async () => ({ count: 7 }) };
      if (url === "/api/checks" && options.method === "POST") return { ok: false, status: 403, json: async () => ({ secret: "denied-details" }) };
      if (url === "/api/checks") return new Promise((resolve) => { release = resolve; });
      throw new Error("Unexpected request");
    }
  });
  const buttons = {};
  for (const id of ["btn-send-check", "btn-load-checks", "countButton"]) {
    buttons[id] = { addEventListener(_name, callback) { this.click = callback; } };
  }
  Object.assign(page.elements, buttons, {
    "main-content": { innerHTML: "" }, "infra-output": { textContent: "" },
    countResult: { textContent: "" }, "infra-name": { value: "test" }, "infra-note": { value: "test" }
  });
  page.runScript(homeScript);
  page.runScript(layoutScript);
  await page.initLayout();
  assert.doesNotMatch(page.elements["main-content"].innerHTML, /id="countButton"/);
  assert.equal(calls.some((call) => call.url.includes("/checks")), false);

  page.authStateListener("SIGNED_IN", { access_token: "admin-token", user: { id: "admin-id" } });
  await page.runTimers();
  assert.match(page.elements["main-content"].innerHTML, /id="countButton"/);
  await buttons.countButton.click();
  assert.equal(calls.at(-1).url, "/api/checks/count");
  assert.equal(calls.at(-1).options.headers.Authorization, "Bearer admin-token");
  assert.equal(calls.at(-1).options.redirect, "error");
  assert.match(page.elements.countResult.textContent, /7/);
  page.authStateListener("TOKEN_REFRESHED", { access_token: "new-admin-token", user: { id: "admin-id" } });
  await page.runTimers();
  await buttons.countButton.click();
  assert.equal(calls.at(-1).options.headers.Authorization, "Bearer new-admin-token");
  await buttons["btn-send-check"].click();
  assert.equal(calls.at(-1).options.method, "POST");
  assert.equal(calls.at(-1).options.headers.Authorization, "Bearer new-admin-token");
  assert.doesNotMatch(page.elements["infra-output"].textContent, /denied-details/);
  assert.match(page.elements["infra-output"].textContent, /הרשאות/);

  const pending = buttons["btn-load-checks"].click();
  assert.equal(calls.at(-1).url, "/api/checks");
  assert.equal(calls.at(-1).options.headers.Authorization, "Bearer new-admin-token");
  page.authStateListener("SIGNED_OUT", null);
  assert.doesNotMatch(page.elements["main-content"].innerHTML, /id="countButton"/);
  release({ ok: true, json: async () => ({ rows: ["private-record"] }) });
  await pending;
  assert.doesNotMatch(page.elements["infra-output"].textContent, /private-record/);
  const count = calls.length;
  await buttons.countButton.click();
  assert.equal(calls.length, count);
});

test("preview admin diagnostics send preview headers and report server refusal", async () => {
  const calls = [];
  const page = createAuthPage({ url: "", anonKey: "" }, {}, {
    fetch: async (url, options) => {
      calls.push({ url, options });
      if (url === "./navigation.json") return { ok: true, json: async () => navigation };
      if (url.endsWith("/health")) return { ok: true, json: async () => ({ status: "ok" }) };
      return { ok: false, status: 403 };
    }
  });
  const buttons = {};
  for (const id of ["btn-send-check", "btn-load-checks", "countButton"]) {
    buttons[id] = { addEventListener(_name, callback) { this.click = callback; } };
  }
  Object.assign(page.elements, buttons, {
    "main-content": { innerHTML: "" }, "infra-output": { textContent: "" }, countResult: { textContent: "" }
  });
  page.window.AII_AUTH = { role: "admin", source: "dev-switcher" };
  page.runScript(homeScript);
  page.runScript(layoutScript);
  await page.initLayout();
  await buttons.countButton.click();
  assert.equal(calls.at(-1).url, "http://localhost:8000/checks/count");
  assert.equal(calls.at(-1).options.headers["X-Dev-Role"], "admin");
  assert.equal(calls.at(-1).options.headers.Authorization, undefined);
  assert.match(page.elements.countResult.textContent, /הרשאות/);
});

test("missing token does not use preview headers for a Supabase session", async () => {
  let call;
  const page = createAuthPage({ url: "url", anonKey: "key" }, {}, {
    fetch: async (url, options) => { call = { url, options }; return { ok: false, status: 401 }; }
  });
  page.runScript(hostDataScript);
  page.authStateListener("SIGNED_IN", { user: { id: "user-1" } });
  page.window.AII_AUTH.headers = { "X-Dev-Role": "admin", "X-Dev-User-Id": "dev_admin" };
  await assert.rejects(page.window.AII_HOST_DATA.getMyProfile(), { status: 401 });
  assert.equal(call.url, "/api/host-profile");
  assert.deepEqual(Object.keys(call.options.headers), []);
  await page.runTimers();
  assert.match(page.status.textContent, /לא ניתן לטעון את התפקיד/);
});

test("hosting form sends the session token only to the same-origin protected endpoint", async () => {
  const calls = [];
  const page = createAuthPage({ url: "url", anonKey: "key" }, {}, {
    fetch: async (url, options) => {
      calls.push({ url, options });
      if (url === "/auth/me") return { ok: true, json: async () => ({ id: "user-1", role: "guest" }) };
      return { ok: false, status: 401, json: async () => ({}) };
    }
  });
  const handlers = {};
  Object.assign(page.elements, {
    "hosting-request-form": { addEventListener(name, callback) { handlers[name] = callback; } },
    "request-form-error": { textContent: "", hidden: true },
    "selected-hosting-date": { value: "2027-01-02" },
    "req-city": { value: "Jerusalem" },
    "req-sleeping": { checked: true },
    "btn-submit-request": { disabled: false },
    "btn-ai-draft-bio": { addEventListener(name, callback) { handlers.ai = callback; } }
  });
  page.window.AII_LOCALITIES = { find: (city) => city, mount() {} };
  page.runScript(hostingRequestScript);
  page.window.AII_HOSTING_REQUEST.mountHostingRequestPage();
  page.authStateListener("SIGNED_IN", { access_token: "guest-token", user: { id: "user-1" } });
  await page.runTimers();
  await handlers.submit({ preventDefault() {} });
  assert.equal(calls.at(-1).url, "/api/requests");
  assert.equal(calls.at(-1).options.headers.Authorization, "Bearer guest-token");
  assert.equal(calls.at(-1).options.redirect, "error");
  await handlers.ai();
  assert.equal(calls.at(-1).url, "/api/ai/draft-bio");
  assert.equal(calls.at(-1).options.headers.Authorization, "Bearer guest-token");
  assert.equal(calls.at(-1).options.redirect, "error");
  page.authStateListener("SIGNED_OUT", null);
  const count = calls.length;
  await handlers.ai();
  assert.equal(calls.length, count);
  page.window.AII_AUTH = { source: "dev-switcher", isAuthenticated: true, role: "host", headers: { "X-Dev-Role": "host", "X-Dev-User-Id": "dev_host" } };
  await handlers.ai();
  assert.equal(calls.length, count);
  page.window.AII_AUTH_UI.updateAuthState({ user: { id: "user-1" } }, "guest");
  await handlers.ai();
  assert.equal(calls.at(-1).url, "/api/ai/draft-bio");
  assert.equal(calls.at(-1).options.headers.Authorization, undefined);
  await handlers.submit({ preventDefault() {} });
  assert.equal(calls.at(-1).url, "/api/requests");
  assert.equal(calls.at(-1).options.headers.Authorization, undefined);
  page.window.AII_AUTH = { source: "dev-switcher", isAuthenticated: true, role: "guest", headers: { "X-Dev-Role": "guest", "X-Dev-User-Id": "dev_guest" } };
  await handlers.ai();
  assert.equal(calls.at(-1).url, "http://localhost:8000/ai/draft-bio");
  assert.equal(calls.at(-1).options.headers["X-Dev-User-Id"], "dev_guest");
  assert.equal(calls.at(-1).options.headers.Authorization, undefined);
  await handlers.submit({ preventDefault() {} });
  assert.equal(calls.at(-1).url, "http://localhost:8000/requests");
  assert.equal(calls.at(-1).options.headers["X-Dev-User-Id"], "dev_guest");
  assert.equal(calls.at(-1).options.headers.Authorization, undefined);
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
