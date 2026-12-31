// Host application screen (AB#270), saved through the API (AB#271).
(function () {
  "use strict";

  const form = window.AII_HOST_FORM;
  const REFUSALS = {
    401: "כדי להגיש בקשה לארח צריך להתחבר.",
    403: "רק מי שעדיין אין לו תפקיד באתר יכול להגיש בקשה לארח.",
    409: "כבר הגשתם בקשה לארח.",
    422: "יש לתקן את השדות המסומנים.",
    503: "השמירה לא זמינה כרגע. הפרטים נשארו בטופס, אפשר לנסות שוב מאוחר יותר."
  };

  async function submitApplication(values) {
    try {
      await window.AII_HOST_DATA.submitApplication(values);
    } catch (error) {
      error.userMessage = REFUSALS[error.status];
      throw error;
    }
  }

  function mountHostApply(root) {
    root.innerHTML =
      '<article class="card"><h1>הצטרפות כמשפחה מארחת</h1>' +
      "<p>ספרו לנו על המשפחה ועל האירוח. הצוות יבדוק את הבקשה לפני שתוכלו לארח.</p>" +
      '<form id="host-apply-form" novalidate>' +
      form.renderFields() +
      '<div class="cta-row"><button type="submit" class="btn btn-primary">שליחת הבקשה</button></div>' +
      '<p role="status" class="form-status"></p></form></article>';

    form.bindForm(root.querySelector("form"), async function (values) {
      await submitApplication(values);
      root.innerHTML =
        '<article class="card"><h1 tabindex="-1">הבקשה התקבלה</h1>' +
        "<p>תודה! הצוות יבדוק את הבקשה. עד לאישור אי אפשר לארח.</p>" +
        '<a class="btn btn-secondary" href="#home">חזרה לדף הבית</a></article>';
      root.querySelector("h1").focus();
    });
  }

  window.AII_SCREENS = window.AII_SCREENS || {};
  window.AII_SCREENS["host-apply"] = mountHostApply;
})();
