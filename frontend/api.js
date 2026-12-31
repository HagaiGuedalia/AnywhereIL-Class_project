(function () {
  "use strict";

  function request(path, options) {
    if (typeof path !== "string" || !path.startsWith("/") || path.startsWith("//") || path.includes("\\")) {
      throw new Error("Invalid API path");
    }
    const auth = window.AII_AUTH;
    const isSupabase = auth && auth.source === "supabase";
    const requestOptions = Object.assign({}, options);
    const headers = {};
    if (requestOptions.headers && requestOptions.headers["Content-Type"]) {
      headers["Content-Type"] = requestOptions.headers["Content-Type"];
    }
    if (isSupabase) {
      Object.assign(headers, window.AII_AUTH_UI ? window.AII_AUTH_UI.getApiHeaders() : {});
    } else if (auth && auth.headers) {
      for (const name of ["X-Dev-Role", "X-Dev-User-Id"]) {
        if (auth.headers[name]) headers[name] = auth.headers[name];
      }
    }
    requestOptions.headers = headers;
    requestOptions.redirect = "error";
    return fetch((isSupabase ? "/api" : "http://localhost:8000") + path, requestOptions);
  }

  window.AII_API = { request: request };
})();
