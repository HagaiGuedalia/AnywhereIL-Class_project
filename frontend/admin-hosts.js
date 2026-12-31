// Admin screen for host applications (AB#274), hosts (AB#279) and invitations (AB#281).
(function () {
  "use strict";

  const form = window.AII_HOST_FORM;
  const escapeHtml = form.escapeHtml;
  const DECISIONS = {
    approved: { ask: "לאשר את ", confirm: "כן, לאשר", done: " אושרה." },
    rejected: { ask: "לדחות את ", confirm: "כן, לדחות", done: " נדחתה." }
  };

  // Only a new host needs an address for the invitation.
  const EMAIL_FIELD =
    '<div class="host-field"><label for="host-email">אימייל לשליחת ההזמנה</label>' +
    '<input id="host-email" type="email" dir="ltr" autocomplete="off" aria-required="true" /></div>';

  function renderDetails(host) {
    const meals = host.allowed_meals.map((meal) => form.optionLabel("allowed_meals", meal)).join(", ");
    const rows = [
      ["טלפון", '<span dir="ltr">' + escapeHtml(host.phone) + "</span>"],
      ["עיר", escapeHtml(host.city + (host.neighborhood ? ", " + host.neighborhood : ""))],
      ["אורחים", "עד " + escapeHtml(host.capacity)],
      ["כשרות", escapeHtml(form.optionLabel("kashrut_level", host.kashrut_level))],
      ["סעודות", escapeHtml(meals || "ללא סעודות")],
      ["לינה", host.sleeping ? "יש" : "אין"]
    ];
    if (host.address) rows.push(["כתובת", escapeHtml(host.address)]);
    if (host.about_family) rows.push(["עלינו", escapeHtml(host.about_family)]);
    return (
      '<dl class="host-details">' +
      rows.map((row) => "<div><dt>" + row[0] + "</dt><dd>" + row[1] + "</dd></div>").join("") +
      "</dl>"
    );
  }

  function renderApplications(applications) {
    if (!applications.length) return "<p>אין בקשות שמחכות לבדיקה.</p>";
    return applications
      .map(function (host) {
        return (
          '<article class="host-item" data-id="' + escapeHtml(host.id) + '" data-name="' + escapeHtml(host.full_name) + '">' +
          "<h3>" + escapeHtml(host.full_name) + "</h3>" + renderDetails(host) +
          '<div class="cta-row">' +
          '<button type="button" class="btn btn-navy" data-decision="approved">אישור</button>' +
          '<button type="button" class="btn btn-secondary" data-decision="rejected">דחייה</button>' +
          "</div></article>"
        );
      })
      .join("");
  }

  // Returns a function that refreshes the list.
  function mountApplications(section, onDecision) {
    section.innerHTML =
      '<h2 tabindex="-1">בקשות שמחכות לבדיקה</h2><p role="status" class="form-status"></p><div class="host-list"></div>';
    const heading = section.querySelector("h2");
    const status = section.querySelector('[role="status"]');
    const list = section.querySelector(".host-list");

    async function load() {
      list.innerHTML = "<p>טוען…</p>";
      try {
        list.innerHTML = renderApplications(await window.AII_HOST_DATA.listApplications());
      } catch (_) {
        list.innerHTML = '<p>לא ניתן לטעון את הבקשות.</p><button type="button" class="btn btn-secondary" data-retry>ניסיון נוסף</button>';
      }
      window.AII_NOTICE.refresh();
    }

    // A decision is final, so ask once more before sending it.
    function askToConfirm(item, decision) {
      const actions = item.querySelector(".cta-row");
      actions.innerHTML =
        "<p>" + DECISIONS[decision].ask + escapeHtml(item.dataset.name) + "? אי אפשר לשנות את ההחלטה אחר כך.</p>" +
        '<button type="button" class="btn btn-navy" data-confirm="' + decision + '">' + DECISIONS[decision].confirm + "</button>" +
        '<button type="button" class="btn btn-secondary" data-cancel>ביטול</button>';
      actions.querySelector("[data-cancel]").focus();
    }

    async function decide(item, decision, button) {
      button.disabled = true;
      try {
        await window.AII_HOST_DATA.decideApplication(item.dataset.id, decision);
        status.textContent = "הבקשה של " + item.dataset.name + DECISIONS[decision].done;
        onDecision();
      } catch (_) {
        status.textContent = "ההחלטה לא נשמרה. הרשימה נטענה מחדש, אפשר לנסות שוב.";
      }
      await load();
      heading.focus();
    }

    list.addEventListener("click", async function (event) {
      const button = event.target.closest("button");
      if (!button) return;
      const item = button.closest(".host-item");
      if (button.dataset.decision) askToConfirm(item, button.dataset.decision);
      else if (button.dataset.confirm) await decide(item, button.dataset.confirm, button);
      else {
        await load();
        heading.focus();
      }
    });
    load();
    return load;
  }

  function renderHosts(hosts) {
    if (!hosts.length) return "<p>לא נמצאו מארחים.</p>";
    return hosts
      .map(function (host) {
        const label = host.application_status === "suspended" ? "מושעה" : "פעיל";
        return (
          '<article class="host-item"><h3>' + escapeHtml(host.full_name) +
          ' <span class="story-pill">' + label + "</span></h3>" + renderDetails(host) +
          '<button type="button" class="btn btn-secondary" data-edit="' + escapeHtml(host.id) +
          '" aria-label="עריכת ' + escapeHtml(host.full_name) + '">עריכה</button></article>'
        );
      })
      .join("");
  }

  // Returns a function that refreshes the list.
  function mountHostManager(section, onAdded) {
    section.innerHTML =
      '<h2 tabindex="-1">מארחים</h2><p role="status" class="form-status"></p><div id="host-browser">' +
      '<form role="search" class="form-row"><label for="host-search">חיפוש לפי שם, עיר או טלפון</label>' +
      '<input id="host-search" type="search" /><button type="submit" class="btn btn-navy">חיפוש</button>' +
      '<button type="button" class="btn btn-secondary" data-add>הוספת מארח</button></form>' +
      '<div class="host-list"></div></div><div id="host-editor" hidden></div>';
    const heading = section.querySelector("h2");
    const status = section.querySelector('[role="status"]');
    const browser = section.querySelector("#host-browser");
    const editor = section.querySelector("#host-editor");
    const search = section.querySelector("#host-search");
    const list = section.querySelector(".host-list");
    let shown = [];

    async function load() {
      try {
        shown = await window.AII_HOST_DATA.searchHosts(search.value);
        list.innerHTML = renderHosts(shown);
      } catch (_) {
        list.innerHTML = "<p>לא ניתן לטעון את המארחים. אפשר ללחוץ שוב על חיפוש.</p>";
      }
    }

    function closeEditor(message) {
      editor.hidden = true;
      editor.innerHTML = "";
      browser.hidden = false;
      status.textContent = message;
      heading.focus();
    }

    function openEditor(host) {
      status.textContent = "";
      browser.hidden = true;
      editor.hidden = false;
      editor.innerHTML =
        '<h3 tabindex="-1">' + (host ? "עריכת " + escapeHtml(host.full_name) : "הוספת מארח") + "</h3><form novalidate>" +
        (host ? "" : EMAIL_FIELD) + form.renderFields(host) +
        '<div class="cta-row"><button type="submit" class="btn btn-primary">שמירה</button>' +
        '<button type="button" class="btn btn-secondary" data-cancel>ביטול</button></div>' +
        '<p role="status" class="form-status"></p></form>';
      editor.querySelector("[data-cancel]").addEventListener("click", () => closeEditor(""));
      form.bindForm(editor.querySelector("form"), async function (values) {
        if (host) {
          await window.AII_HOST_DATA.saveHost(host.id, values);
          await load();
          closeEditor("הפרטים של " + values.full_name + " נשמרו.");
        } else {
          await window.AII_HOST_DATA.addHost(editor.querySelector("#host-email").value.trim(), values);
          onAdded();
          closeEditor("ההזמנה של " + values.full_name + " נשלחה. אפשר לאשר את המשפחה ברשימת הבקשות.");
        }
      });
      editor.querySelector("h3").focus();
    }

    browser.addEventListener("submit", function (event) {
      event.preventDefault();
      status.textContent = "";
      load();
    });
    browser.addEventListener("click", function (event) {
      const button = event.target.closest("button");
      if (!button) return;
      if (button.dataset.edit) openEditor(shown.find((host) => host.id === button.dataset.edit));
      else if ("add" in button.dataset) openEditor(null);
    });
    load();
    return load;
  }

  const INVITATION_LABELS = { valid: "ממתינה לשימוש", used: "נוצלה", expired: "פג תוקף" };

  function formatDate(value) {
    return new Date(value).toLocaleDateString("he-IL", { timeZone: "Asia/Jerusalem" });
  }

  function invitationLink(token, location) {
    return location.origin + location.pathname + "#host-apply?invite=" + encodeURIComponent(token);
  }

  function renderInvitations(invitations) {
    if (!invitations.length) return "<p>עוד לא נוצרו הזמנות.</p>";
    return invitations
      .map(function (item) {
        const rows = [["נוצרה", formatDate(item.created_at)], ["בתוקף עד", formatDate(item.expires_at)]];
        if (item.used_at) rows.push(["נוצלה ב", formatDate(item.used_at)]);
        if (item.used_by) rows.push(["משפחה", escapeHtml(item.used_by)]);
        return (
          '<article class="host-item"><span class="story-pill">' + INVITATION_LABELS[item.status] + '</span><dl class="host-details">' +
          rows.map((row) => "<div><dt>" + row[0] + "</dt><dd>" + row[1] + "</dd></div>").join("") + "</dl></article>"
        );
      })
      .join("");
  }

  function mountInvitations(section) {
    section.innerHTML =
      "<h2>הזמנות לארח</h2><p>כל קישור מתאים למשפחה אחת. אחרי ההרשמה הבקשה מחכה לאישור שלך.</p>" +
      '<button type="button" class="btn btn-navy" data-create>יצירת קישור הזמנה</button>' +
      '<p role="status" class="form-status"></p><div class="form-row" hidden>' +
      '<label for="invitation-link">קישור ההזמנה</label><input id="invitation-link" type="text" dir="ltr" readonly />' +
      '<button type="button" class="btn btn-secondary" data-copy>העתקה</button></div><div class="host-list"></div>';
    const status = section.querySelector('[role="status"]');
    const created = section.querySelector(".form-row");
    const link = section.querySelector("#invitation-link");
    const list = section.querySelector(".host-list");

    async function load() {
      try {
        list.innerHTML = renderInvitations(await window.AII_HOST_DATA.listInvitations());
      } catch (_) {
        list.innerHTML = "<p>לא ניתן לטעון את ההזמנות.</p>";
      }
    }

    section.querySelector("[data-create]").addEventListener("click", async function (event) {
      const button = event.target;
      button.disabled = true;
      try {
        const invitation = await window.AII_HOST_DATA.createInvitation();
        link.value = invitationLink(invitation.token, window.location);
        created.hidden = false;
        status.textContent = "הקישור מוכן ומוצג רק עכשיו. כדאי להעתיק אותו. הוא בתוקף עד " + formatDate(invitation.expires_at) + ".";
        link.select();
        await load();
      } catch (_) {
        status.textContent = "הקישור לא נוצר. אפשר לנסות שוב.";
      }
      button.disabled = false;
    });
    section.querySelector("[data-copy]").addEventListener("click", async function () {
      link.select();
      try {
        await navigator.clipboard.writeText(link.value);
        status.textContent = "הקישור הועתק.";
      } catch (_) {
        status.textContent = "ההעתקה לא הצליחה. הקישור מסומן, אפשר להעתיק אותו ידנית.";
      }
    });
    load();
  }

  function mountAdminHosts(root) {
    root.innerHTML =
      "<h1>אישור וניהול מארחים</h1>" + '<section class="card" id="host-applications"></section>' +
      '<section class="card" id="host-invitations"></section><section class="card" id="host-manager"></section>';
    mountInvitations(root.querySelector("#host-invitations"));
    const refreshHosts = mountHostManager(root.querySelector("#host-manager"), () => refreshApplications());
    const refreshApplications = mountApplications(root.querySelector("#host-applications"), refreshHosts);
  }

  window.AII_ADMIN_HOSTS = { renderApplications: renderApplications, renderHosts: renderHosts, renderInvitations: renderInvitations, invitationLink: invitationLink };
  window.AII_SCREENS = window.AII_SCREENS || {};
  window.AII_SCREENS["admin-hosts"] = mountAdminHosts;
})();
