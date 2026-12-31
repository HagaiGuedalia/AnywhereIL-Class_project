(function () {
  "use strict";

  let client = null;
  let authRevision = 0;
  let accessToken = null;
  const IDENTITY_URL = "/auth/me";
  const RETURN_ROUTE_KEY = "aii_auth_return_route";
  const CALLBACK_PARAM = "aii_auth_callback";

  function safeRoute(route) {
    return typeof route === "string" && /^#\/?[a-z0-9-]+(?:\?[^#\x00-\x1f\x7f]*)?$/i.test(route)
      ? route
      : "#home";
  }

  function finishCallback(event, session) {
    const url = new URL(window.location.href);
    if (url.searchParams.get(CALLBACK_PARAM) !== "1") return;
    if (event !== "SIGNED_IN" && event !== "INITIAL_SESSION") return;

    let route = "#home";
    try {
      route = safeRoute(window.sessionStorage.getItem(RETURN_ROUTE_KEY));
      window.sessionStorage.removeItem(RETURN_ROUTE_KEY);
    } catch (_) {
      setStatus("לא ניתן לשחזר את הדף הקודם. בדקו את הגדרות האחסון בדפדפן.");
    }

    url.searchParams.delete(CALLBACK_PARAM);
    window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    window.location.hash = session && session.user ? route : "#home";
    if (!session || !session.user) {
      setStatus("ההתחברות לא הושלמה. נסו שוב.");
    }
  }

  function setStatus(message) {
    const status = document.getElementById("auth-status");
    if (status) status.textContent = message;
  }

  function updateAuthState(session, role, roleStatus) {
    const user = session && session.user;
    const isAuthenticated = Boolean(user && user.id);
    const userLabel = document.getElementById("auth-user");
    const button = document.getElementById("auth-action");

    window.AII_AUTH = {
      role: isAuthenticated ? (role || "visitor") : "visitor",
      userId: isAuthenticated ? user.id : null,
      email: isAuthenticated ? user.email || "" : "",
      isAuthenticated: isAuthenticated,
      roleStatus: roleStatus || "ready",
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
      button.disabled = roleStatus === "pending";
    }
    setStatus("");
    document.dispatchEvent(
      new CustomEvent("aii:auth-changed", { detail: window.AII_AUTH })
    );
  }

  async function loadRole(session, revision) {
    if (revision !== authRevision) return;
    try {
      if (!session.access_token) throw new Error("Missing access token");
      const response = await fetch(IDENTITY_URL, {
        headers: { Authorization: "Bearer " + session.access_token },
        cache: "no-store",
        redirect: "error"
      });
      if (!response.ok) throw new Error("Identity unavailable");
      const identity = await response.json();
      if (!identity || identity.id !== session.user.id ||
          ![null, "guest", "host", "admin"].includes(identity.role)) {
        throw new Error("Invalid identity");
      }
      if (revision !== authRevision) return;
      updateAuthState(session, identity.role === null ? "applicant" : identity.role);
    } catch (_) {
      if (revision !== authRevision) return;
      updateAuthState(session, null, "unavailable");
      setStatus("לא ניתן לטעון את התפקיד. נסו לרענן את הדף.");
    }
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
      updateAuthState(null, null, "unavailable");
      button.disabled = true;
      setStatus("ספריית ההתחברות לא נטענה. בדקו את החיבור לרשת ונסו לרענן.");
      return;
    }

    updateAuthState(null, null, "pending");
    try {
      client = window.supabase.createClient(config.url, config.anonKey);
      client.auth.onAuthStateChange(function (event, session) {
        const revision = ++authRevision;
        accessToken = session && session.user && session.user.id &&
          typeof session.access_token === "string" && session.access_token
          ? session.access_token : null;
        updateAuthState(session, null, session && session.user && session.user.id ? "pending" : "ready");
        finishCallback(event, session);
        if (session && session.user && session.user.id) {
          // Defer network work until the Supabase auth callback releases its lock.
          setTimeout(function () { loadRole(session, revision); }, 0);
        }
      });
    } catch (_) {
      updateAuthState(null, null, "unavailable");
      button.disabled = true;
      setStatus("לא ניתן לאתחל התחברות כרגע. נסו לרענן את הדף.");
      return;
    }

    button.addEventListener("click", async function () {
      button.disabled = true;
      setStatus("");
      try {
        if (window.AII_AUTH && window.AII_AUTH.isAuthenticated) {
          const result = await client.auth.signOut({ scope: "local" });
          if (result.error) throw result.error;
          setStatus("יצאת מהחשבון.");
        } else {
          const callback = new URL(window.location.href);
          callback.hash = "";
          callback.searchParams.set(CALLBACK_PARAM, "1");
          window.sessionStorage.setItem(RETURN_ROUTE_KEY, safeRoute(window.location.hash || "#home"));
          try {
            const result = await client.auth.signInWithOAuth({
              provider: "google",
              options: { redirectTo: callback.href }
            });
            if (result.error) throw result.error;
          } catch (error) {
            window.sessionStorage.removeItem(RETURN_ROUTE_KEY);
            throw error;
          }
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
    updateAuthState: updateAuthState,
    getApiHeaders: function () {
      return window.AII_AUTH && window.AII_AUTH.source === "supabase" &&
        window.AII_AUTH.isAuthenticated && accessToken
        ? { Authorization: "Bearer " + accessToken } : {};
    }
  };

  document.addEventListener("DOMContentLoaded", initialize);
})();
