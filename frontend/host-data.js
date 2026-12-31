// Demo data for the host screens. Kept in memory only, until the API (AB#273, AB#276, AB#278) replaces it.
(function () {
  "use strict";

  const hosts = [
    {
      id: "demo-1", application_status: "pending", full_name: "משפחת הדגמה א", phone: "0500000001", city: "בית שמש",
      neighborhood: "שיינפלד", address: "רחוב הדוגמה 1", capacity: 3,
      allowed_meals: ["friday_dinner", "saturday_lunch"], kashrut_level: "mehadrin", sleeping: true,
      about_family: "נשמח לארח סטודנטים ועולים חדשים."
    },
    {
      id: "demo-2", application_status: "pending", full_name: "משפחת הדגמה ב", phone: "0500000002", city: "חיפה",
      neighborhood: null, address: null, capacity: 1,
      allowed_meals: ["friday_dinner"], kashrut_level: "kosher", sleeping: false, about_family: null
    },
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
  let nextId = hosts.length + 1;

  // Copy only form fields, so a form can never change the status or the owner.
  function formDetails(values) {
    return structuredClone(Object.fromEntries(window.AII_HOST_FORM.fieldNames.map((name) => [name, values[name]])));
  }

  // Demo applications for the admin screen. The real form is saved by host-apply.js (AB#271).
  async function submitApplication(values) {
    const host = Object.assign(formDetails(values), {
      id: "demo-" + nextId++,
      application_status: "pending"
    });
    hosts.push(host);
    return structuredClone(host);
  }

  async function listApplications() {
    return structuredClone(hosts.filter((host) => host.application_status === "pending"));
  }

  async function decideApplication(id, decision) {
    if (decision !== "approved" && decision !== "rejected") throw new Error("Unknown decision");
    const host = hosts.find((item) => item.id === id);
    if (!host || host.application_status !== "pending") throw new Error("Application is not pending");
    host.application_status = decision;
    return structuredClone(host);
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
