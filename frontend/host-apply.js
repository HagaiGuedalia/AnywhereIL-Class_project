// Host application screen (AB#270), saved through the API (AB#271).
(function () {
  "use strict";

  const form = window.AII_HOST_FORM;
  const REFUSALS = {
    401: "כדי להגיש בקשה לארח צריך להתחבר.",
    403: "רק מי שעדיין אין לו תפקיד באתר יכול להגיש בקשה לארח.",
    409: "כבר הגשתם בקשה לארח.",
    503: "השמירה לא זמינה כרגע. הפרטים נשארו בטופס, אפשר לנסות שוב מאוחר יותר."
  };

  const LINK_GONE = "הקישור כבר לא תקף. אפשר להגיש בקשה רגילה דרך התפריט.";
  const LINK_PROBLEMS = {
    used: "כבר השתמשו בקישור הזה. כל קישור מתאים למשפחה אחת.",
    expired: "פג תוקף הקישור. אפשר לבקש מהצוות קישור חדש.",
    unknown: "הקישור לא תקין. כדאי לבדוק שהעתקתם את כולו."
  };

  async function submitApplication(values, token) {
    try {
      if (token) await window.AII_HOST_DATA.redeemInvitation(token, values);
      else await window.AII_HOST_DATA.submitApplication(values);
    } catch (error) {
      if (token && (error.status === 404 || error.status === 410)) error.userMessage = LINK_GONE;
      else error.userMessage = REFUSALS[error.status] || error.userMessage;
      throw error;
    }
  }

  function mountForm(root, token) {
    root.innerHTML =
      '<article class="card"><h1>הצטרפות כמשפחה מארחת</h1>' +
      (token ? "<p>הוזמנתם להצטרף אלינו כמשפחה מארחת!</p>" : "") +
      "<p>ספרו לנו על המשפחה ועל האירוח. הצוות יבדוק את הבקשה לפני שתוכלו לארח.</p>" +
      '<form id="host-apply-form" novalidate>' +
      form.renderFields() +
      '<div class="cta-row"><button type="submit" class="btn btn-primary">שליחת הבקשה</button></div>' +
      '<p role="status" class="form-status"></p></form></article>';

    form.bindForm(root.querySelector("form"), async function (values) {
      await submitApplication(values, token);
      root.innerHTML =
        '<article class="card"><h1 tabindex="-1">הבקשה התקבלה</h1>' +
        "<p>תודה! הצוות יבדוק את הבקשה. עד לאישור אי אפשר לארח.</p>" +
        '<a class="btn btn-secondary" href="#home">חזרה לדף הבית</a></article>';
      root.querySelector("h1").focus();
    });
  }

  function showLinkProblem(root, message, action) {
    root.innerHTML = '<article class="card"><h1>הזמנה לארח</h1><p role="status">' + message + "</p>" + action + "</article>";
  }

  // An invitation link is #host-apply?invite=<token> (AB#281).
  async function mountHostApply(root) {
    const query = window.location.hash.split("?")[1];
    const token = new URLSearchParams(query).get("invite");
    if (!token) return mountForm(root);
    showLinkProblem(root, "בודק את הקישור…", "");
    let status;
    try {
      status = await window.AII_HOST_DATA.checkInvitation(token);
    } catch (_) {
      showLinkProblem(root, "לא ניתן לבדוק את הקישור כרגע.", '<button type="button" class="btn btn-secondary">ניסיון נוסף</button>');
      root.querySelector("button").addEventListener("click", () => mountHostApply(root));
      return;
    }
    if (status === "valid") mountForm(root, token);
    else {
      showLinkProblem(root, LINK_PROBLEMS[status] || LINK_PROBLEMS.unknown,
        '<a class="btn btn-secondary" href="#host-apply">הגשת בקשה רגילה</a>');
    }
  }

  window.AII_SCREENS = window.AII_SCREENS || {};
  window.AII_SCREENS["host-apply"] = mountHostApply;
})();
