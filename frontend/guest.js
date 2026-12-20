"use strict";
const GUEST_API = "http://localhost:8000";
const byId = id => document.getElementById(id);
let authClient = null;
let nextInstitution = 0;
let busy = false;
const fieldLabels = {
  full_name: "שם מלא", phone: "טלפון", institution_id: "מוסד",
  gender: "מגדר", religious_observance: "אורח חיים דתי", allergies: "אלרגיות", about_me: "קצת עליי"
};

function showStatus(message) { byId("status").textContent = message; }

async function privateRequest(path, options = {}) {
  const { data, error } = await authClient.auth.getSession();
  if (error || !data.session) throw Object.assign(new Error("Session required"), { status: 401 });
  const response = await fetch(GUEST_API + path, {
    ...options, cache: "no-store",
    headers: { "Content-Type": "application/json", Authorization: "Bearer " + data.session.access_token }
  });
  let body = {};
  try { body = await response.json(); } catch { /* Use a safe generic error. */ }
  if (!response.ok) throw Object.assign(new Error("Request failed"), { status: response.status, fields: body.fields });
  return body;
}

function explainError(error) {
  if (error.status === 401) return "ההתחברות פגה. התחברו שוב כדי להמשיך.";
  if (error.status === 409) return "כבר קיים פרופיל אורח לחשבון הזה.";
  if (error.status === 422) {
    const fields = Array.isArray(error.fields) ? error.fields.map(field => fieldLabels[field]).filter(Boolean) : [];
    return "בדקו את פרטי הטופס ואת המוסד שבחרתם." + (fields.length ? "\n" + fields.join(", ") : "");
  }
  return "לא ניתן להשלים את הבקשה כרגע. נסו שוב.";
}

async function loadInstitutions() {
  byId("moreInstitutions").disabled = true;
  try {
    const data = await privateRequest("/institutions?offset=" + nextInstitution + "&limit=100");
    if (!Array.isArray(data.institutions)) throw new Error("Invalid institutions");
    for (const institution of data.institutions) {
      if (typeof institution.id !== "string" || typeof institution.name !== "string") throw new Error("Invalid institution");
      const option = document.createElement("option");
      option.value = institution.id;
      option.textContent = institution.name;
      byId("institution").append(option);
    }
    nextInstitution += data.institutions.length;
    byId("moreInstitutions").hidden = !data.has_more;
    byId("submitProfile").disabled = nextInstitution === 0;
    showStatus(nextInstitution ? "אפשר למלא את הפרטים ולבחור מוסד." : "אין כרגע מוסדות זמינים להרשמה. נסו שוב מאוחר יותר.");
  } finally { byId("moreInstitutions").disabled = false; }
}

async function initializeRegistration() {
  if (busy) return;
  busy = true;
  byId("retry").hidden = true;
  byId("profileForm").hidden = true;
  byId("login").hidden = true;
  try {
    if (!authClient) {
      const configResponse = await fetch(GUEST_API + "/auth/config", { cache: "no-store" });
      if (!configResponse.ok) throw new Error("Unavailable");
      const config = await configResponse.json();
      if (!config.enabled) {
        showStatus("ההרשמה עדיין אינה זמינה. נסו שוב מאוחר יותר.");
        byId("retry").hidden = false;
        return;
      }
      // Pinned official SDK. No server secret is available to the browser.
      const { createClient } = await import("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.1/+esm");
      authClient = createClient(config.url, config.publishable_key, {
        auth: { flowType: "pkce", detectSessionInUrl: false }
      });
      const params = new URLSearchParams(location.search);
      if (params.has("code")) {
        const { error } = await authClient.auth.exchangeCodeForSession(params.get("code"));
        history.replaceState(null, "", location.pathname);
        if (error) throw Object.assign(new Error("OAuth failed"), { status: 401 });
      } else if (params.has("error")) {
        history.replaceState(null, "", location.pathname);
        throw Object.assign(new Error("OAuth failed"), { status: 401 });
      }
    }
    const { data, error } = await authClient.auth.getSession();
    if (error) throw error;
    if (!data.session) {
      byId("login").hidden = false;
      byId("logout").hidden = true;
      showStatus("התחברו עם Google כדי להמשיך להרשמה.");
      return;
    }
    byId("logout").hidden = false;
    const profile = await privateRequest("/guests/profile");
    if (profile.registered) {
      showStatus("כבר קיים פרופיל אורח לחשבון הזה.");
      return;
    }
    byId("institution").replaceChildren(new Option("בחרו מוסד", ""));
    nextInstitution = 0;
    await loadInstitutions();
    byId("profileForm").hidden = false;
    if (!nextInstitution) byId("retry").hidden = false;
  } catch (error) {
    showStatus(explainError(error));
    byId("retry").hidden = false;
    if (authClient && error.status === 401) byId("login").hidden = false;
  } finally { busy = false; }
}

byId("login").addEventListener("click", async () => {
  byId("login").disabled = true;
  try {
    const { error } = await authClient.auth.signInWithOAuth({
      provider: "google", options: { redirectTo: location.origin + "/guest.html" }
    });
    if (error) throw error;
  } catch { showStatus("לא ניתן להתחבר כרגע. נסו שוב."); }
  finally { byId("login").disabled = false; }
});

byId("logout").addEventListener("click", async () => {
  byId("logout").disabled = true;
  try {
    const { error } = await authClient.auth.signOut({ scope: "local" });
    if (error) throw error;
    byId("profileForm").reset();
    byId("profileForm").hidden = true;
    await initializeRegistration();
  } catch { showStatus("לא ניתן להתנתק כרגע. נסו שוב."); }
  finally { byId("logout").disabled = false; }
});

byId("retry").addEventListener("click", initializeRegistration);
byId("moreInstitutions").addEventListener("click", async () => {
  try { await loadInstitutions(); } catch (error) { showStatus(explainError(error)); }
});

byId("profileForm").addEventListener("submit", async event => {
  event.preventDefault();
  if (busy || !byId("profileForm").reportValidity()) return;
  busy = true;
  const payload = Object.fromEntries(new FormData(byId("profileForm")));
  byId("profileFields").disabled = true;
  byId("logout").disabled = true;
  showStatus("שומר פרופיל…");
  try {
    await privateRequest("/guests/profile", { method: "POST", body: JSON.stringify(payload) });
    byId("profileForm").reset();
    byId("profileForm").hidden = true;
    showStatus("הפרופיל נשמר בהצלחה.");
  } catch (error) {
    showStatus(explainError(error));
    if (error.status === 409) byId("profileForm").hidden = true;
    if (error.status === 401) byId("login").hidden = false;
  } finally {
    byId("profileFields").disabled = false;
    byId("logout").disabled = false;
    busy = false;
  }
});

initializeRegistration();
