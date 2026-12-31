"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const authScript = fs.readFileSync(path.join(__dirname, "auth.js"), "utf8");

function createAuthPage(config, authMethods) {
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
  let authStateListener;
  const window = {
    AII_SUPABASE_CONFIG: config,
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
    authStateListener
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
  assert.equal(page.status.textContent, "מעבירים להתחברות של Google…");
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
