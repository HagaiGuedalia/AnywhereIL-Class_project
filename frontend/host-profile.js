// Host profile screen (AB#277).
(function () {
  "use strict";

  const form = window.AII_HOST_FORM;

  function renderProfile(profile) {
    if (!profile || profile.application_status !== "approved") {
      return "<p>אפשר לערוך את הפרופיל רק אחרי אישור הבקשה לארח.</p>";
    }
    return (
      "<p>הפרטים האלה עוזרים לנו להציע לכם אורחים מתאימים.</p>" +
      '<form id="host-profile-form" novalidate>' +
      form.renderFields(profile) +
      '<div class="cta-row"><button type="submit" class="btn btn-primary">שמירת השינויים</button></div>' +
      '<p role="status" class="form-status"></p></form>'
    );
  }

  async function mountHostProfile(root) {
    root.innerHTML =
      '<article class="card"><h1>פרופיל המשפחה</h1><div id="host-profile-body"><p>טוען…</p></div></article>';
    const body = root.querySelector("#host-profile-body");
    try {
      body.innerHTML = renderProfile(await window.AII_HOST_DATA.getMyProfile());
    } catch (_) {
      body.innerHTML = '<p>לא ניתן לטעון את הפרופיל.</p><button type="button" class="btn btn-secondary">ניסיון נוסף</button>';
      body.querySelector("button").addEventListener("click", () => mountHostProfile(root));
      return;
    }
    const formElement = body.querySelector("form");
    if (!formElement) return;
    form.bindForm(formElement, async function (values, status) {
      await window.AII_HOST_DATA.saveMyProfile(values);
      status.textContent = "השינויים נשמרו.";
    });
  }

  window.AII_HOST_PROFILE = { renderProfile: renderProfile };
  window.AII_SCREENS = window.AII_SCREENS || {};
  window.AII_SCREENS["host-profile"] = mountHostProfile;
})();
