// Notice at the top of the site about host applications (AB#272).
(function () {
  "use strict";

  const TO_ADMIN = ' <a href="#admin-hosts">לבדיקת הבקשות</a>';
  let latest = 0;
  let shownTo = null;

  async function adminNotice() {
    const count = await window.AII_HOST_DATA.countApplications();
    if (!count) return "";
    return (count === 1 ? "בקשה אחת לארח מחכה לבדיקה." : Number(count) + " בקשות לארח מחכות לבדיקה.") + TO_ADMIN;
  }

  const NOTICES = { admin: adminNotice };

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
  window.addEventListener("hashchange", refresh);
})();
