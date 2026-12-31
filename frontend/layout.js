(function () {
  "use strict";

  const API_BASE = "http://localhost:8000";
  const ROLE_STORAGE_KEY = "aii_preview_role";
  const DEV_USER_IDS = {
    visitor: null,
    applicant: "dev_applicant",
    guest: "dev_guest",
    host: "dev_host",
    admin: "dev_admin"
  };

  let navConfig = null;
  let currentRole = "visitor";
  let currentRoute = "home";

  function getRoute(route) {
    return Object.prototype.hasOwnProperty.call(navConfig.routes, route)
      ? navConfig.routes[route]
      : null;
  }

  function allowsRole(route, role) {
    const definition = getRoute(route);
    return Boolean(definition && Array.isArray(definition.roles) && definition.roles.includes(role));
  }

  function hasRole(role) {
    return Object.prototype.hasOwnProperty.call(navConfig.roles, role);
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function buildAuthState(role) {
    const userId = DEV_USER_IDS[role] || null;
    const isAuthenticated = role !== "visitor";
    return {
      role: role,
      userId: userId,
      isAuthenticated: isAuthenticated,
      source: "dev-switcher",
      headers: isAuthenticated
        ? { "X-Dev-Role": role, "X-Dev-User-Id": userId }
        : {}
    };
  }

  function getStoredRole() {
    if (window.AII_AUTH && window.AII_AUTH.role && hasRole(window.AII_AUTH.role)) {
      return window.AII_AUTH.role;
    }
    try {
      const saved = sessionStorage.getItem(ROLE_STORAGE_KEY);
      if (saved && hasRole(saved)) return saved;
    } catch (_) {
      // Ignore storage restrictions
    }
    return "visitor";
  }

  function setRole(role) {
    if (!navConfig || !hasRole(role)) return;
    if (
      window.AII_AUTH &&
      window.AII_AUTH.source === "supabase"
    ) {
      return;
    }
    currentRole = role;
    window.AII_AUTH = buildAuthState(role);
    try {
      sessionStorage.setItem(ROLE_STORAGE_KEY, role);
    } catch (_) {
      // Ignore storage restrictions
    }
    document.dispatchEvent(
      new CustomEvent("aii:auth-changed", { detail: window.AII_AUTH })
    );

    const roleSelect = document.getElementById("role-switcher");
    if (roleSelect && roleSelect.value !== role) {
      roleSelect.value = role;
    }
    const roleBadge = document.getElementById("active-role-badge");
    if (roleBadge) {
      roleBadge.textContent = navConfig.roles[role].label;
    }
    renderNavMenus();

    renderCurrentView(false);
  }

  function handleAuthChanged(event) {
    const auth = event.detail || {};
    if (auth.source !== "supabase" || !navConfig) return;

    const roleBar = document.querySelector(".role-bar");
    if (roleBar) roleBar.hidden = true;

    currentRole = auth.isAuthenticated && hasRole(auth.role) ? auth.role : "visitor";
    const roleSelect = document.getElementById("role-switcher");
    if (roleSelect) roleSelect.value = currentRole;
    const roleBadge = document.getElementById("active-role-badge");
    if (roleBadge) roleBadge.textContent = navConfig.roles[currentRole].label;
    renderNavMenus();
    renderCurrentView(false);
  }

  function getRouteFromHash() {
    // Anything after "?" belongs to the screen, such as an invitation token.
    const raw = (window.location.hash || "#home").replace(/^#\/?/, "").split("?")[0].trim();
    return raw || "home";
  }

  function focusMainContent() {
    const main = document.getElementById("main-content");
    if (main) {
      main.focus();
      if (typeof main.scrollIntoView === "function") {
        main.scrollIntoView({ behavior: "auto", block: "start" });
      }
    }
  }

  function closeMobileMenu() {
    const mobileNav = document.getElementById("mobile-nav");
    const toggle = document.getElementById("mobile-menu-toggle");
    if (mobileNav) mobileNav.classList.remove("is-open");
    if (toggle) toggle.setAttribute("aria-expanded", "false");
  }

  function toggleMobileMenu() {
    const mobileNav = document.getElementById("mobile-nav");
    const toggle = document.getElementById("mobile-menu-toggle");
    if (!mobileNav || !toggle) return;
    const isOpen = mobileNav.classList.toggle("is-open");
    toggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
  }

  function buildNavLinksHtml(items) {
    return items
      .map(function (item) {
        const isCurrent = item.route === currentRoute;
        const currentAttr = isCurrent ? ' aria-current="page"' : "";
        return (
          '<a class="nav-link" href="#' +
          escapeHtml(item.route) +
          '" data-route="' +
          escapeHtml(item.route) +
          '"' +
          currentAttr +
          ">" +
          escapeHtml(item.label) +
          "</a>"
        );
      })
      .join("");
  }

  function renderNavMenus() {
    const roleDef = navConfig.roles[currentRole];
    if (!roleDef) return;
    const html = buildNavLinksHtml(roleDef.nav);
    const desktopNav = document.getElementById("desktop-nav");
    const mobileNav = document.getElementById("mobile-nav");
    if (desktopNav) desktopNav.innerHTML = html;
    if (mobileNav) mobileNav.innerHTML = html;
  }

  function getRoleCtas(role) {
    const map = {
      visitor: [
        { route: "request", label: "אני מחפש/ת אירוח", cls: "btn btn-primary" },
        { route: "host-apply", label: "אנחנו רוצים לארח", cls: "btn btn-secondary" }
      ],
      guest: [
        { route: "request", label: "הגשת בקשת אירוח", cls: "btn btn-primary" },
        { route: "my-requests", label: "הבקשות שלי", cls: "btn btn-secondary" }
      ],
      host: [
        { route: "host-matches", label: "בקשות מתאימות לאירוח", cls: "btn btn-primary" },
        { route: "host-schedule", label: "לוח אירוחים", cls: "btn btn-secondary" }
      ],
      admin: [
        { route: "admin-requests", label: "דשבורד בקשות", cls: "btn btn-primary" },
        { route: "admin-hosts", label: "אישור וניהול מארחים", cls: "btn btn-secondary" }
      ]
    };
    return map[role] || map.visitor;
  }

  function renderHomeView() {
    const roleDef = navConfig.roles[currentRole];
    const ctaHtml = getRoleCtas(currentRole)
      .map(function (cta) {
        return (
          '<a class="' +
          escapeHtml(cta.cls) +
          '" href="#' +
          escapeHtml(cta.route) +
          '">' +
          escapeHtml(cta.label) +
          "</a>"
        );
      })
      .join("");

    const quickCards = roleDef.nav
      .filter(function (item) {
        return item.route !== "home";
      })
      .map(function (item) {
        const info = navConfig.routes[item.route] || {};
        return (
          '<article class="card">' +
          '<span class="story-pill">' +
          escapeHtml(info.story || "Sprint") +
          "</span>" +
          "<h3>" +
          escapeHtml(item.label) +
          "</h3>" +
          "<p>" +
          escapeHtml(info.summary || "") +
          "</p>" +
          '<a class="btn btn-secondary" href="#' +
          escapeHtml(item.route) +
          '">מעבר למסך</a>' +
          "</article>"
        );
      })
      .join("");

    return (
      '<section class="hero">' +
      "<h1>בכל מקום בישראל · Anywhere in Israel</h1>" +
      "<p>פלטפורמה קהילתית ללא מטרות רווח המחברת בין אורחים (סטודנטים, עולים חדשים וחיילים בודדים) למשפחות מארחות לשבתות וחגים ברחבי הארץ.</p>" +
      '<div class="cta-row">' +
      ctaHtml +
      "</div>" +
      "</section>" +
      '<section aria-label="גישה מהירה לפי תפקיד">' +
      "<h2>המסכים הזמינים עבור: " +
      escapeHtml(roleDef.label) +
      "</h2>" +
      '<div class="grid-cards">' +
      quickCards +
      "</div>" +
      "</section>" +
      (currentRole === "admin" ? '<section class="card" aria-label="בדיקת תשתית">' +
      "<h3>בדיקת חיבור Backend + Supabase (שלב ג1)</h3>" +
      '<div class="form-row">' +
      '<input id="infra-name" placeholder="השם שלך" aria-label="השם שלך" />' +
      '<input id="infra-note" placeholder="הערה קצרה" value="בדיקת תשתית" aria-label="הערה קצרה" />' +
      '<button type="button" class="btn btn-navy" id="btn-send-check">שלח ל-DB</button>' +
      '<button type="button" class="btn btn-secondary" id="btn-load-checks">רענן רשומות</button>' +
      '<button type="button" class="btn btn-secondary" id="countButton">ספור רשומות</button>' +
      "</div>" +
      '<div role="status" id="countResult" class="field-hint"></div>' +
      '<pre class="status-output" id="infra-output">בודק חיבור ל-Backend...</pre>' +
      "</section>" : "")
    );
  }

  function renderBreadcrumb(routeDef) {
    return (
      '<nav class="breadcrumb" aria-label="פירורי לחם">' +
      '<a href="#home">דף הבית</a>' +
      '<span aria-hidden="true">/</span>' +
      "<span>" +
      escapeHtml(routeDef.title) +
      "</span>" +
      "</nav>"
    );
  }

  function renderPageShell(routeKey, routeDef) {
    return (
      renderBreadcrumb(routeDef) +
      '<article class="card">' +
      '<span class="story-pill">' +
      escapeHtml(routeDef.story) +
      "</span>" +
      "<h1>" +
      escapeHtml(routeDef.title) +
      "</h1>" +
      "<p>" +
      escapeHtml(routeDef.summary) +
      "</p>" +
      '<p>המסך נגיש ישירות מהתפריט הראשי (קליק אחד בדסקטופ, 2 קליקים במובייל) כחלק משלד הניווט של <strong>#174</strong>.</p>' +
      '<div class="cta-row">' +
      '<a class="btn btn-secondary" href="#home">חזרה לדף הבית</a>' +
      "</div>" +
      "</article>"
    );
  }

  function wireInfraChecks() {
    if (currentRole !== "admin" || !window.AII_AUTH || !window.AII_AUTH.isAuthenticated) return;
    const identity = window.AII_AUTH;
    function stillAuthorized() {
      return currentRole === "admin" && window.AII_AUTH === identity;
    }
    const out = document.getElementById("infra-output");
    const btnSend = document.getElementById("btn-send-check");
    const btnLoad = document.getElementById("btn-load-checks");
    const btnCount = document.getElementById("countButton");
    const countResult = document.getElementById("countResult");
    if (!out) return;

    if (btnCount && countResult) {
      btnCount.addEventListener("click", async function () {
        if (!stillAuthorized()) return;
        btnCount.disabled = true;
        countResult.textContent = "סופר רשומות…";
        try {
          const res = await window.AII_API.request("/checks/count", { cache: "no-store" });
          if (!res.ok) throw new Error("Count failed");
          const data = await res.json();
          if (!Number.isSafeInteger(data.count) || data.count < 0) {
            throw new Error("Invalid count");
          }
          if (stillAuthorized()) countResult.textContent = "מספר הרשומות הכולל: " + data.count;
        } catch (_) {
          if (stillAuthorized()) countResult.textContent = "לא ניתן לספור רשומות כרגע. בדקו הרשאות ונסו שוב.";
        } finally {
          btnCount.disabled = false;
        }
      });
    }

    if (btnLoad) {
      btnLoad.addEventListener("click", async function () {
        if (!stillAuthorized()) return;
        try {
          const res = await window.AII_API.request("/checks");
          if (!res.ok) throw new Error("Read failed");
          const data = await res.json();
          if (stillAuthorized()) out.textContent = JSON.stringify(data, null, 2);
        } catch (_) {
          if (stillAuthorized()) out.textContent = "לא ניתן לקרוא רשומות. בדקו הרשאות וחיבור לשרת.";
        }
      });
    }

    if (btnSend) {
      btnSend.addEventListener("click", async function () {
        if (!stillAuthorized()) return;
        const nameEl = document.getElementById("infra-name");
        const noteEl = document.getElementById("infra-note");
        const member_name = (nameEl && nameEl.value.trim()) || "Guest";
        const note = (noteEl && noteEl.value.trim()) || "Stage C1 check";
        try {
          const res = await window.AII_API.request("/checks", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ member_name: member_name, note: note })
          });
          if (!res.ok) throw new Error("Write failed");
          const data = await res.json();
          if (stillAuthorized()) out.textContent = JSON.stringify(data, null, 2);
        } catch (_) {
          if (stillAuthorized()) out.textContent = "לא ניתן לשמור רשומה. בדקו הרשאות וחיבור לשרת.";
        }
      });
    }

    fetch(API_BASE + "/health")
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (stillAuthorized()) out.textContent = "Backend מחובר:\n" + JSON.stringify(data, null, 2);
      })
      .catch(function () {
        if (stillAuthorized()) out.textContent = "לא מצליח להתחבר ל-Backend בפורט 8000";
      });
  }

  function renderCurrentView(shouldScrollTop) {
    const main = document.getElementById("main-content");
    if (!main || !navConfig) return;

    if (window.AII_AUTH && window.AII_AUTH.source === "supabase" &&
        window.AII_AUTH.roleStatus === "pending") {
      main.innerHTML = '<article class="card" role="status">בודק הרשאות…</article>';
      return;
    }

    if (!allowsRole(currentRoute, currentRole)) {
      const preferred = navConfig.roles[currentRole].defaultRoute;
      currentRoute = allowsRole(preferred, currentRole) ? preferred : "home";
      const isAuthCallback = new URL(window.location.href).searchParams.get("aii_auth_callback") === "1";
      if (!isAuthCallback && window.location.hash !== "#" + currentRoute) {
        window.history.replaceState(null, "", "#" + currentRoute);
      }
    }

    const activeDef = navConfig.routes[currentRoute];
    document.title = activeDef.title + " | Anywhere in Israel";

    if (currentRoute === "home") {
      main.innerHTML =
        window.AII_HOME && window.AII_HOME.renderHomePage
          ? window.AII_HOME.renderHomePage(navConfig, currentRole)
          : renderHomeView();
      wireInfraChecks();
    } else if (currentRoute === "terms" && window.AII_HOME && window.AII_HOME.renderTermsPage) {
      main.innerHTML = window.AII_HOME.renderTermsPage(currentRole);
    } else if (
      currentRoute === "request" &&
      activeDef.roles.includes(currentRole) &&
      window.AII_HOSTING_REQUEST &&
      window.AII_HOSTING_REQUEST.renderHostingRequestPage
    ) {
      main.innerHTML = window.AII_HOSTING_REQUEST.renderHostingRequestPage();
      window.AII_HOSTING_REQUEST.mountHostingRequestPage();
    } else if (
      currentRoute === "request" &&
      activeDef.roles.includes(currentRole) &&
      window.AII_HOSTING_REQUEST &&
      window.AII_HOSTING_REQUEST.renderHostingRequestPage
    ) {
      main.innerHTML = window.AII_HOSTING_REQUEST.renderHostingRequestPage();
      window.AII_HOSTING_REQUEST.mountHostingRequestPage();
    } else if (
      currentRoute === "request" &&
      activeDef.roles.includes(currentRole) &&
      window.AII_DATE_PICKER &&
      window.AII_DATE_PICKER.renderRequestDateSection
    ) {
      main.innerHTML = window.AII_DATE_PICKER.renderRequestDateSection();
      window.AII_DATE_PICKER.mountDatePicker();
    } else if (window.AII_SCREENS && window.AII_SCREENS[currentRoute]) {
      main.innerHTML = renderBreadcrumb(activeDef) + '<div id="screen-root"></div>';
      window.AII_SCREENS[currentRoute](document.getElementById("screen-root"));
    } else {
      main.innerHTML = renderPageShell(currentRoute, activeDef);
    }

    renderNavMenus();
    closeMobileMenu();

    if (shouldScrollTop !== false && typeof window.scrollTo === "function") {
      window.scrollTo({ top: 0, behavior: "auto" });
    }
  }

  function navigateTo(route, replaceHash) {
    currentRoute = navConfig && getRoute(route) ? route : "home";
    const targetHash = "#" + currentRoute;
    if (window.location.hash !== targetHash) {
      if (replaceHash && window.history && window.history.replaceState) {
        window.history.replaceState(null, "", targetHash);
      } else {
        window.location.hash = targetHash;
        return;
      }
    }
    renderCurrentView(true);
  }

  function bindGlobalEvents() {
    document.addEventListener("aii:auth-changed", handleAuthChanged);

    const toggle = document.getElementById("mobile-menu-toggle");
    if (toggle) {
      toggle.addEventListener("click", toggleMobileMenu);
    }

    const skipLink = document.querySelector(".skip-link");
    if (skipLink) {
      skipLink.addEventListener("click", function (e) {
        e.preventDefault();
        focusMainContent();
      });
    }

    const roleSelect = document.getElementById("role-switcher");
    if (roleSelect) {
      roleSelect.addEventListener("change", function (e) {
        setRole(e.target.value);
      });
    }

    window.addEventListener("hashchange", function () {
      const next = getRouteFromHash();
      if (next === "main-content") {
        focusMainContent();
        return;
      }
      currentRoute = next;
      renderCurrentView(true);
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        closeMobileMenu();
      }
    });

    window.addEventListener("resize", function () {
      if (window.innerWidth > 860) {
        closeMobileMenu();
      }
    });
  }

  async function initLayout() {
    try {
      const res = await fetch("./navigation.json");
      if (!res.ok) throw new Error("Failed to load navigation config");
      navConfig = await res.json();
    } catch (_) {
      navConfig = {
        roles: {
          visitor: {
            label: "מבקר/ת",
            defaultRoute: "home",
            nav: [{ route: "home", label: "דף הבית", clicksDesktop: 1, clicksMobile: 2 }]
          }
        },
        routes: {
          home: {
            title: "דף הבית",
            story: "#175",
            roles: ["visitor"],
            summary: "Anywhere in Israel"
          }
        }
      };
    }

    // Supabase must consume the OAuth fragment before the router changes it.
    const isAuthCallback = new URL(window.location.href).searchParams.get("aii_auth_callback") === "1";
    const initialHash = isAuthCallback ? "home" : getRouteFromHash();
    currentRoute = initialHash === "main-content" ? "home" : initialHash;
    bindGlobalEvents();
    if (window.AII_AUTH && window.AII_AUTH.source === "supabase") {
      handleAuthChanged({ detail: window.AII_AUTH });
    } else {
      setRole(getStoredRole());
    }

    window.AII_LAYOUT = {
      setRole: setRole,
      navigateTo: navigateTo,
      getConfig: function () {
        return navConfig;
      }
    };
  }

  document.addEventListener("DOMContentLoaded", initLayout);
})();
