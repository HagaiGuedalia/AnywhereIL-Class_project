// Admin screen for host applications (AB#274).
(function () {
  "use strict";

  const form = window.AII_HOST_FORM;
  const escapeHtml = form.escapeHtml;
  const DECISIONS = {
    approved: { ask: "לאשר את ", confirm: "כן, לאשר", done: " אושרה." },
    rejected: { ask: "לדחות את ", confirm: "כן, לדחות", done: " נדחתה." }
  };

  function renderDetails(host) {
    const rows = [
      ["טלפון", '<span dir="ltr">' + escapeHtml(host.phone) + "</span>"],
      ["עיר", escapeHtml(host.city + (host.neighborhood ? ", " + host.neighborhood : ""))],
      ["ילדים", escapeHtml(host.children_count)],
      ["אנגלית", escapeHtml(form.optionLabel("english_level", host.english_level))],
      ["אורחים", "עד " + escapeHtml(host.capacity)],
      ["כשרות", escapeHtml(form.optionLabel("kashrut_level", host.kashrut_level))],
      ["סעודות", escapeHtml(host.allowed_meals.map((meal) => form.optionLabel("allowed_meals", meal)).join(", "))],
      ["לינה", host.sleeping ? "יש" : "אין"]
    ];
    if (host.about) rows.push(["עלינו", escapeHtml(host.about)]);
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

  function mountApplications(section) {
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
    return load();
  }

  function mountAdminHosts(root) {
    root.innerHTML =
      "<h1>אישור וניהול מארחים</h1>" + form.DEMO_NOTICE + '<section class="card" id="host-applications"></section>';
    mountApplications(root.querySelector("#host-applications"));
  }

  window.AII_ADMIN_HOSTS = { renderApplications: renderApplications, renderHosts: function () { return ""; } };
  window.AII_SCREENS = window.AII_SCREENS || {};
  window.AII_SCREENS["admin-hosts"] = mountAdminHosts;
})();
