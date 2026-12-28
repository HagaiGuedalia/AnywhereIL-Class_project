// Demo data for the host screens. Kept in memory only, until the API (AB#271) replaces it.
(function () {
  "use strict";

  const hosts = [];
  let nextId = 1;

  async function submitApplication(values) {
    const host = Object.assign({}, structuredClone(values), {
      id: "demo-" + nextId++,
      application_status: "pending"
    });
    hosts.push(host);
    return structuredClone(host);
  }

  window.AII_HOST_DATA = {
    submitApplication: submitApplication,
    listApplications: async function () { return []; },
    decideApplication: async function () { return {}; }
  };
})();
