// Data for the host screens. Applications use the API (AB#271, AB#273).
// Hosts and profiles are demo data in memory, until AB#276 and AB#278 replace them.
(function () {
  "use strict";

  const API_BASE = "http://localhost:8000";
  const hosts = [
    {
      id: "demo-3", user_id: "dev_host", application_status: "approved", full_name: "משפחת הדגמה ג", phone: "0500000003",
      city: "ירושלים", neighborhood: "קטמון", address: "רחוב הדוגמה 3", capacity: 4,
      allowed_meals: ["friday_dinner", "saturday_lunch", "seuda_shlishit"], kashrut_level: "kosher", sleeping: true,
      about_family: "אוהבים שולחן שבת מלא באורחים."
    },
    {
      id: "demo-4", application_status: "suspended", full_name: "משפחת הדגמה ד", phone: "0500000004", city: "חיפה",
      neighborhood: null, address: null, capacity: 2,
      allowed_meals: ["saturday_lunch"], kashrut_level: "any", sleeping: false, about_family: null
    }
  ];
  let nextId = 5;

  // Copy only form fields, so a form can never change the status or the owner.
  function formDetails(values) {
    return structuredClone(Object.fromEntries(window.AII_HOST_FORM.fieldNames.map((name) => [name, values[name]])));
  }

  // Errors carry the status and any field errors, so a screen can explain them.
  async function request(method, path, body) {
    const headers = Object.assign(body ? { "Content-Type": "application/json" } : {}, window.AII_AUTH && window.AII_AUTH.headers);
    const response = await fetch(API_BASE + path, { method: method, headers: headers, body: body && JSON.stringify(body) });
    if (response.ok) return response.json();
    const error = new Error("Request refused");
    error.status = response.status;
    if (response.status === 422) error.fieldErrors = (await response.json()).errors;
    throw error;
  }

  function submitApplication(values) {
    return request("POST", "/host-applications", values);
  }

  async function listApplications() {
    return (await request("GET", "/host-applications")).applications;
  }

  async function decideApplication(id, decision) {
    const action = { approved: "approve", rejected: "reject" }[decision];
    if (!action) throw new Error("Unknown decision");
    return request("POST", "/host-applications/" + encodeURIComponent(id) + "/" + action);
  }

  function findByUser(userId) {
    return (userId && hosts.find((host) => host.user_id === userId)) || null;
  }

  async function getMyProfile(userId) {
    return structuredClone(findByUser(userId));
  }

  async function saveMyProfile(userId, values) {
    const host = findByUser(userId);
    if (!host) throw new Error("No host profile");
    Object.assign(host, formDetails(values));
    return structuredClone(host);
  }

  function isHost(host) {
    return host.application_status === "approved" || host.application_status === "suspended";
  }

  async function searchHosts(query) {
    const text = String(query || "").trim().toLowerCase();
    const phone = text.replace(/[\s()-]/g, "");
    return structuredClone(
      hosts.filter(function (host) {
        const matches =
          host.full_name.toLowerCase().includes(text) ||
          host.city.toLowerCase().includes(text) ||
          (phone !== "" && host.phone.includes(phone));
        return isHost(host) && matches;
      })
    );
  }

  // Without an id a new active host is added. Editing never changes the status.
  async function saveHost(id, values) {
    let host = hosts.find((item) => item.id === id);
    if (id === null) {
      host = { id: "demo-" + nextId++, application_status: "approved" };
      hosts.push(host);
    }
    if (!host || !isHost(host)) throw new Error("Host not found");
    Object.assign(host, formDetails(values));
    return structuredClone(host);
  }

  window.AII_HOST_DATA = {
    submitApplication: submitApplication,
    listApplications: listApplications,
    decideApplication: decideApplication,
    getMyProfile: getMyProfile,
    saveMyProfile: saveMyProfile,
    searchHosts: searchHosts,
    saveHost: saveHost
  };
})();
