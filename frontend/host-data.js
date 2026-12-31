// Reads and saves the data of the host screens through the API (AB#271, AB#273, AB#276, AB#278, AB#280).
(function () {
  "use strict";

  const API_BASE = "http://localhost:8000";
  const EMAIL_ERROR = "יש להזין כתובת אימייל תקינה";
  const ADD_REFUSALS = {
    404: "אי אפשר להוסיף מארח עדיין. ההזמנה דורשת התחברות אמיתית לאתר, שעוד לא חוברה.",
    409: "כבר יש משתמש עם האימייל הזה.",
    502: "לא ברור אם ההזמנה נשלחה. יש לבדוק לפני שמנסים שוב.",
    503: "לא ברור אם ההזמנה נשלחה. יש לבדוק לפני שמנסים שוב."
  };

  // Copy only form fields, so a form can never change the status or the owner.
  function formDetails(values) {
    return structuredClone(Object.fromEntries(window.AII_HOST_FORM.fieldNames.map((name) => [name, values[name]])));
  }

  // Errors carry the status and any field errors, so a screen can explain them.
  async function request(method, path, body) {
    const auth = window.AII_AUTH;
    const isSupabase = auth && auth.source === "supabase";
    const authHeaders = isSupabase
      ? (window.AII_AUTH_UI ? window.AII_AUTH_UI.getApiHeaders() : {})
      : (auth && auth.headers);
    const headers = Object.assign(body ? { "Content-Type": "application/json" } : {}, authHeaders);
    const response = await fetch((isSupabase ? "/api" : API_BASE) + path, {
      method: method, headers: headers, body: body && JSON.stringify(body), redirect: "error"
    });
    if (response.ok) return response.json();
    const error = new Error("Request refused");
    error.status = response.status;
    if (response.status === 422) {
      error.fieldErrors = (await response.json()).errors;
      error.userMessage = "יש לתקן את השדות המסומנים.";
    }
    throw error;
  }

  function submitApplication(values) {
    return request("POST", "/host-applications", values);
  }

  async function checkInvitation(token) {
    return (await request("POST", "/host-invitations/check", { token: token })).status;
  }

  function redeemInvitation(token, values) {
    return request("POST", "/host-invitations/redeem", { token: token, application: values });
  }

  // The answer holds the token. The server cannot show it again.
  function createInvitation() {
    return request("POST", "/host-invitations");
  }

  async function listInvitations() {
    return (await request("GET", "/host-invitations")).invitations;
  }

  async function listApplications() {
    return (await request("GET", "/host-applications")).applications;
  }

  async function getMyApplicationStatus() {
    return (await request("GET", "/host-applications/mine")).application_status;
  }

  async function countApplications() {
    return (await request("GET", "/host-applications/pending-count")).count;
  }

  async function decideApplication(id, decision) {
    const action = { approved: "approve", rejected: "reject" }[decision];
    if (!action) throw new Error("Unknown decision");
    return request("POST", "/host-applications/" + encodeURIComponent(id) + "/" + action);
  }

  // Without an approved profile there is nothing to edit yet.
  async function getMyProfile() {
    try {
      return await request("GET", "/host-profile");
    } catch (error) {
      if (error.status === 404) return null;
      throw error;
    }
  }

  function saveMyProfile(values) {
    return request("PUT", "/host-profile", formDetails(values));
  }

  async function searchHosts(query) {
    return (await request("GET", "/hosts?search=" + encodeURIComponent(query || ""))).hosts;
  }

  function saveHost(id, values) {
    return request("PUT", "/hosts/" + encodeURIComponent(id), formDetails(values));
  }

  // Creates the family's account and invites it by email. It becomes a host after approval.
  async function addHost(email, values) {
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) throw Object.assign(new Error("Invalid email"), { userMessage: EMAIL_ERROR });
    try {
      return await request("POST", "/admin/hosts", Object.assign(formDetails(values), { email: email }));
    } catch (error) {
      if (error.fieldErrors && error.fieldErrors.email) error.userMessage = error.fieldErrors.email;
      else error.userMessage = ADD_REFUSALS[error.status] || error.userMessage;
      throw error;
    }
  }

  window.AII_HOST_DATA = {
    submitApplication: submitApplication,
    checkInvitation: checkInvitation,
    redeemInvitation: redeemInvitation,
    createInvitation: createInvitation,
    listInvitations: listInvitations,
    listApplications: listApplications,
    countApplications: countApplications,
    getMyApplicationStatus: getMyApplicationStatus,
    decideApplication: decideApplication,
    getMyProfile: getMyProfile,
    saveMyProfile: saveMyProfile,
    searchHosts: searchHosts,
    saveHost: saveHost,
    addHost: addHost
  };
})();
