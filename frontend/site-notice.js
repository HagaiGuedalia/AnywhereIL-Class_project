// Notice at the top of the site about host applications, for the admin (AB#272) and the family (AB#275).
(function () {
  "use strict";

  const TO_ADMIN = ' <a href="#admin-hosts">לבדיקת הבקשות</a>';
  const DECISIONS = {
    approved: 'הבקשה שלכם לארח אושרה! <a href="#host-profile">לפרופיל המארח</a>',
    rejected: 'הבקשה שלכם לארח לא אושרה. <a href="#support">לפנייה לצוות</a>'
  };
  const DISMISS = ' <button type="button" class="btn btn-secondary" data-dismiss>הבנתי</button>';
  let latest = 0;
  let shownTo = null;
  let shownDecision = null;

  async function adminNotice() {
    const count = await window.AII_HOST_DATA.countApplications();
    if (!count) return "";
    return (count === 1 ? "בקשה אחת לארח מחכה לבדיקה." : Number(count) + " בקשות לארח מחכות לבדיקה.") + TO_ADMIN;
  }

  function readKey() {
    return "aii-host-decision-read:" + shownTo;
  }

  function wasRead(decision) {
    try {
      return localStorage.getItem(readKey()) === decision;
    } catch (_) {
      return false;
    }
  }

  async function decisionNotice() {
    const status = await window.AII_HOST_DATA.getMyApplicationStatus();
    if (!DECISIONS[status] || wasRead(status)) return "";
    shownDecision = status;
    return DECISIONS[status] + DISMISS;
  }

  function onClick(event) {
    if (!event.target.closest("[data-dismiss]")) return;
    show("");
    try {
      localStorage.setItem(readKey(), shownDecision);
    } catch (_) {
      // Without storage the notice returns on the next page.
    }
  }

  const NOTICES = { admin: adminNotice, applicant: decisionNotice, host: decisionNotice };

  // Unchanged text is left alone, so a screen reader does not repeat it on every page.
  function show(html) {
    const place = document.getElementById("site-notice");
    if (place.innerHTML !== html) place.innerHTML = html;
    place.hidden = !html;
  }

  async function refresh() {
    const turn = ++latest;
    const auth = window.AII_AUTH || {};
    if (auth.userId !== shownTo) show("");
    shownTo = auth.userId;
    let html = "";
    try {
      if (NOTICES[auth.role]) html = await NOTICES[auth.role]();
    } catch (_) {
      // The notice is an extra. The page works without it.
    }
    // An older answer may belong to a user who is no longer signed in.
    if (turn === latest) show(html);
  }

  window.AII_NOTICE = { refresh: refresh };
  document.addEventListener("aii:auth-changed", refresh);
  document.addEventListener("click", onClick);
  window.addEventListener("hashchange", refresh);
})();
