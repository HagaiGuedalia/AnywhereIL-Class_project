(function () {
  "use strict";

  let client = null;

  function setStatus(message) {
    const status = document.getElementById("auth-status");
    if (status) status.textContent = message;
  }

  function updateAuthState(session) {
    const user = session && session.user;
    const isAuthenticated = Boolean(user && user.id);
    const userLabel = document.getElementById("auth-user");
    const button = document.getElementById("auth-action");

    window.AII_AUTH = {
      role: "visitor",
      userId: isAuthenticated ? user.id : null,
      email: isAuthenticated ? user.email || "" : "",
      isAuthenticated: isAuthenticated,
      source: "supabase",
      headers: {}
    };

    if (userLabel) {
      userLabel.textContent = isAuthenticated ? user.email || "מחובר/ת" : "";
      userLabel.hidden = !isAuthenticated;
    }
    if (button) {
      button.textContent = isAuthenticated ? "יציאה" : "התחברות עם Google";
      button.setAttribute(
        "aria-label",
        isAuthenticated ? "יציאה מהחשבון" : "התחברות עם Google"
      );
      button.disabled = false;
    }
    setStatus("");
    document.dispatchEvent(
      new CustomEvent("aii:auth-changed", { detail: window.AII_AUTH })
    );
  }

  function initialize() {
    const button = document.getElementById("auth-action");
    if (!button) return;

    const config = window.AII_SUPABASE_CONFIG || {};
    if (!config.url || !config.anonKey) {
      setStatus(
        "התחברות Google דורשת הגדרת Supabase URL ומפתח anon ציבורי והפעלת ספק Google."
      );
      return;
    }
    if (!window.supabase || typeof window.supabase.createClient !== "function") {
      setStatus("ספריית ההתחברות לא נטענה. בדקו את החיבור לרשת ונסו לרענן.");
      return;
    }

    try {
      client = window.supabase.createClient(config.url, config.anonKey);
      client.auth.onAuthStateChange(function (_event, session) {
        updateAuthState(session);
      });
    } catch (_) {
      setStatus("לא ניתן לאתחל התחברות כרגע. נסו לרענן את הדף.");
      return;
    }

    button.disabled = false;
    button.addEventListener("click", async function () {
      button.disabled = true;
      setStatus("");
      try {
        if (window.AII_AUTH && window.AII_AUTH.isAuthenticated) {
          const result = await client.auth.signOut({ scope: "local" });
          if (result.error) throw result.error;
          setStatus("יצאת מהחשבון.");
        } else {
          const result = await client.auth.signInWithOAuth({ provider: "google" });
          if (result.error) throw result.error;
          setStatus("מעבירים להתחברות של Google…");
        }
      } catch (_) {
        setStatus("הפעולה נכשלה. בדקו את הגדרות Supabase ונסו שוב.");
      } finally {
        button.disabled = false;
      }
    });
  }

  window.AII_AUTH_UI = {
    initialize: initialize,
    updateAuthState: updateAuthState
  };

  document.addEventListener("DOMContentLoaded", initialize);
})();
