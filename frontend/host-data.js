// Demo data for the host screens. Kept in memory only, until the API (AB#271, AB#273) replaces it.
(function () {
  "use strict";

  const hosts = [
    {
      id: "demo-1", application_status: "pending", full_name: "משפחת הדגמה א", phone: "0500000001", city: "בית שמש",
      neighborhood: "שיינפלד", children_count: 4, english_level: "fluent", capacity: 3,
      allowed_meals: ["friday_dinner", "saturday_lunch"], kashrut_level: "mehadrin", sleeping: true,
      about: "נשמח לארח סטודנטים ועולים חדשים."
    },
    {
      id: "demo-2", application_status: "pending", full_name: "משפחת הדגמה ב", phone: "0500000002", city: "חיפה",
      neighborhood: "", children_count: 0, english_level: "basic", capacity: 1,
      allowed_meals: ["friday_dinner"], kashrut_level: "kosher", sleeping: false, about: ""
    }
  ];
  let nextId = hosts.length + 1;

  async function submitApplication(values) {
    const host = Object.assign({}, structuredClone(values), {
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

  window.AII_HOST_DATA = {
    submitApplication: submitApplication,
    listApplications: listApplications,
    decideApplication: decideApplication,
    getMyProfile: async function () { return null; },
    saveMyProfile: async function () { return {}; }
  };
})();
