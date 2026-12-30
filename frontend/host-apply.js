// Host application screen (AB#270).
(function () {
  "use strict";

  const form = window.AII_HOST_FORM;

  function mountHostApply(root) {
    root.innerHTML =
      '<article class="card"><h1>הצטרפות כמשפחה מארחת</h1>' +
      "<p>ספרו לנו על המשפחה ועל האירוח. הצוות יבדוק את הבקשה לפני שתוכלו לארח.</p>" +
      form.DEMO_NOTICE +
      '<form id="host-apply-form" novalidate>' +
      form.renderFields() +
      '<div class="cta-row"><button type="submit" class="btn btn-primary">שליחת הבקשה</button></div>' +
      '<p role="status" class="form-status"></p></form></article>';

    form.bindForm(root.querySelector("form"), async function (values) {
      await window.AII_HOST_DATA.submitApplication(values);
      root.innerHTML =
        '<article class="card"><h1 tabindex="-1">הבקשה התקבלה</h1>' +
        "<p>תודה! הצוות יבדוק את הבקשה. עד לאישור אי אפשר לארח.</p>" +
        form.DEMO_NOTICE +
        '<a class="btn btn-secondary" href="#home">חזרה לדף הבית</a></article>';
      root.querySelector("h1").focus();
    });
  }

  window.AII_SCREENS = window.AII_SCREENS || {};
  window.AII_SCREENS["host-apply"] = mountHostApply;
})();
