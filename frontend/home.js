(function () {
  "use strict";

  const ROLE_HERO_CTAS = {
    visitor: [
      { id: "cta-find-hosting", route: "request", label: "אני מחפש/ת אירוח", cls: "btn btn-primary" },
      { id: "cta-offer-hosting", route: "host-apply", label: "אנחנו רוצים לארח", cls: "btn btn-secondary" },
      { id: "cta-terms", route: "terms", label: "תנאי שימוש ופרטיות", cls: "btn btn-ghost" }
    ],
    applicant: [
      { id: "cta-offer-hosting", route: "host-apply", label: "אנחנו רוצים לארח", cls: "btn btn-primary" },
      { id: "cta-terms", route: "terms", label: "תנאי שימוש ופרטיות", cls: "btn btn-ghost" }
    ],
    guest: [
      { id: "cta-find-hosting", route: "request", label: "הגשת בקשת אירוח", cls: "btn btn-primary" },
      { id: "cta-my-requests", route: "my-requests", label: "הבקשות שלי", cls: "btn btn-secondary" },
      { id: "cta-terms", route: "terms", label: "תנאי שימוש ופרטיות", cls: "btn btn-ghost" }
    ],
    host: [
      { id: "cta-host-matches", route: "host-matches", label: "בקשות מתאימות לאירוח", cls: "btn btn-primary" },
      { id: "cta-host-schedule", route: "host-schedule", label: "לוח אירוחים", cls: "btn btn-secondary" },
      { id: "cta-host-profile", route: "host-profile", label: "פרופיל משפחה", cls: "btn btn-ghost" }
    ],
    admin: [
      { id: "cta-admin-requests", route: "admin-requests", label: "דשבורד בקשות", cls: "btn btn-primary" },
      { id: "cta-admin-hosts", route: "admin-hosts", label: "אישור וניהול מארחים", cls: "btn btn-secondary" },
      { id: "cta-admin-support", route: "admin-support", label: "פניות תמיכה", cls: "btn btn-ghost" }
    ]
  };

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderRoleCtasHtml(currentRole) {
    const ctas = ROLE_HERO_CTAS[currentRole] || ROLE_HERO_CTAS.visitor;
    return ctas
      .map(function (cta) {
        return (
          '<a class="' +
          escapeHtml(cta.cls) +
          '" id="' +
          escapeHtml(cta.id) +
          '" href="#' +
          escapeHtml(cta.route) +
          '">' +
          escapeHtml(cta.label) +
          "</a>"
        );
      })
      .join("");
  }

  function renderHomePage(navConfig, currentRole) {
    const roleDef = navConfig.roles[currentRole];
    const quickCards = roleDef.nav
      .filter(function (item) {
        return item.route !== "home";
      })
      .map(function (item) {
        const info = navConfig.routes[item.route] || {};
        return (
          '<article class="card">' +
          '<span class="story-pill">' +
          escapeHtml(info.story || "Sprint 1") +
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
      '<section class="hero" aria-labelledby="home-hero-title">' +
      '<span class="hero-kicker">יוזמה קהילתית ללא מטרות רווח · שבתות וחגים</span>' +
      '<h1 id="home-hero-title">בכל מקום בישראל · Anywhere in Israel</h1>' +
      "<p>מחברים בין סטודנטים, עולים חדשים, חיילים בודדים ומבקרים המחפשים שולחן שבת או חג חם — לבין משפחות מארחות פתוחות לב בכל רחבי הארץ.</p>" +
      '<div class="cta-row">' +
      renderRoleCtasHtml(currentRole) +
      "</div>" +
      "</section>" +
      '<section class="home-section" aria-labelledby="how-it-works-title">' +
      '<h2 id="how-it-works-title">איך השירות עובד?</h2>' +
      '<div class="steps-grid">' +
      '<article class="card step-card">' +
      '<span class="step-number" aria-hidden="true">1</span>' +
      "<h3>מגישים בקשה או מצטרפים לאירוח</h3>" +
      "<p>אורחים בוחרים עיר, תאריך שבת או חג, ארוחות וצורך בלינה. משפחות ממלאות פרופיל אירוח ומאושרות ע\"י הצוות.</p>" +
      "</article>" +
      '<article class="card step-card">' +
      '<span class="step-number" aria-hidden="true">2</span>' +
      "<h3>התאמה חכמה ושמירה על פרטיות</h3>" +
      "<p>המערכת מתאימה בקשות לפי עיר, קיבולת וכשרות בעזרת תיאור ברור ו-AI. פרטי כתובת וטלפון נחשפים רק לאחר אישור המארח.</p>" +
      "</article>" +
      '<article class="card step-card">' +
      '<span class="step-number" aria-hidden="true">3</span>' +
      "<h3>מתארחים בשמחה ושולחים משוב</h3>" +
      "<p>מקבלים אישור ותזכורת לקראת שבת במייל או ב-WhatsApp, ולאחר השבת משתפים משוב קצר לשיפור הקהילה.</p>" +
      "</article>" +
      "</div>" +
      "</section>" +
      '<section class="home-section" aria-labelledby="who-is-it-for-title">' +
      '<h2 id="who-is-it-for-title">למי הפלטפורמה מיועדת?</h2>' +
      '<div class="grid-cards">' +
      '<article class="card">' +
      "<h3>סטודנטים ועולים חדשים</h3>" +
      "<p>מחפשים אווירה ביתית ושולחן שבת בעיר חדשה או ליד מוסד הלימודים — בלי עלות ובתיאום אישי.</p>" +
      "</article>" +
      '<article class="card">' +
      "<h3>חיילים וחיילות בודדים</h3>" +
      "<p>אפשרות לבקש אירוח בשבתות ובחגים גם במספר ערים במקביל, עם סגירה אוטומטית ברגע שנמצאה משפחה.</p>" +
      "</article>" +
      '<article class="card">' +
      "<h3>משפחות מארחות ברחבי הארץ</h3>" +
      "<p>בוחרים מתי וכיצד לארח בהתאם לקיבולת הבית, רמת הכשרות והעדפות המשפחה — בלחיצת כפתור.</p>" +
      "</article>" +
      "</div>" +
      "</section>" +
      '<section class="trust-banner" aria-label="עקרונות השירות">' +
      "<div><strong>100% ללא מטרות רווח</strong> · חיבור ישיר וחינמי בין אנשים</div>" +
      "<div><strong>פרטיות לפני הכול</strong> · פרטי קשר מלאים רק לאחר אישור אירוח</div>" +
      '<div><a href="#terms">קריאת תנאי השימוש המלאים</a> · <a href="#support">יצירת קשר עם התמיכה</a></div>' +
      "</section>" +
      '<section class="home-section" aria-label="גישה מהירה לפי תפקיד">' +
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

  function renderTermsPage(currentRole) {
    const role = currentRole || (window.AII_AUTH && window.AII_AUTH.role) || "visitor";
    const primaryCta = (ROLE_HERO_CTAS[role] || ROLE_HERO_CTAS.visitor)[0];
    return (
      '<nav class="breadcrumb" aria-label="פירורי לחם">' +
      '<a href="#home">דף הבית</a>' +
      '<span aria-hidden="true">/</span>' +
      "<span>תנאי שימוש ופרטיות</span>" +
      "</nav>" +
      '<article class="card terms-article" aria-labelledby="terms-title">' +
      '<span class="story-pill">תנאי שימוש (#175)</span>' +
      '<h1 id="terms-title">תנאי שימוש ומדיניות פרטיות – Anywhere in Israel</h1>' +
      '<p class="terms-updated">עודכן לאחרונה: דצמבר 2026</p>' +
      '<section class="terms-section">' +
      "<h2>1. מהות השירות</h2>" +
      "<p>פלטפורמת <strong>Anywhere in Israel</strong> היא מיזם קהילתי ללא מטרות רווח המחבר בין אורחים המחפשים אירוח לשבתות וחגים לבין משפחות מארחות בישראל. השימוש באתר ניתן ללא תשלום ואסור לעשות בו שימוש מסחרי.</p>" +
      "</section>" +
      '<section class="terms-section">' +
      "<h2>2. אחריות, אמינות והתנהגות מכבדת</h2>" +
      "<ul>" +
      "<li>המשתמשים מתחייבים למסור פרטים נכונים ומדויקים בעת ההרשמה ובהגשת בקשות אירוח.</li>" +
      "<li>משפחות מארחות מאושרות ע\"י צוות המנהלים לפני שהן יכולות לצפות ולאשר בקשות אירוח.</li>" +
      "<li>יש לכבד את פרטיות הצד השני, את אורח החיים ואת רמת הכשרות שסוכמו מראש.</li>" +
      "</ul>" +
      "</section>" +
      '<section class="terms-section">' +
      "<h2>3. שמירה על פרטיות ומידע אישי</h2>" +
      "<ul>" +
      "<li>כתובת מלאה ומספר טלפון של משפחה מארחת אינם מוצגים בפומבי ונחשפים לאורח רק לאחר שהמשפחה אישרה את האירוח.</li>" +
      "<li>פרטי אורחים מוצגים למארחים מורשים בלבד לצורך תיאום האירוח, ולא יועברו לגורם שלישי שאינו נדרש להפעלת השירות.</li>" +
      "<li>הודעות WhatsApp נשלחות רק למשתמשים שאימתו מספר ואישרו קבלת הודעות, וניתן לשנות העדפות או לבקש מחיקת חשבון בכל עת.</li>" +
      "</ul>" +
      "</section>" +
      '<section class="terms-section">' +
      "<h2>4. ביטולים ושינויים</h2>" +
      "<p>במקרה של שינוי בתוכניות, יש לבטל את הבקשה במערכת בהקדם האפשרי כדי שהמארח יקבל עדכון מיידי והמקום יוכל להתפנות לאורח אחר.</p>" +
      "</section>" +
      '<section class="terms-section">' +
      "<h2>5. שימוש בכלי סיוע מבוססי AI</h2>" +
      "<p>חלק מהכלים באתר (כגון עזרה בניסוח הצגה עצמית או הסבר קצר להתאמה) נעזרים במודל AI. ההצעות נועדו לסיוע בלבד, והמשתמש אחראי לבדוק ולאשר את התוכן לפני שליחה.</p>" +
      "</section>" +
      '<section class="terms-section">' +
      "<h2>6. יצירת קשר ופניות</h2>" +
      '<p>לכל שאלה, דיווח על בעיה או בקשה בנושא פרטיות ונגישות, ניתן לפנות אלינו דרך <a href="#support">טופס יצירת הקשר</a>.</p>' +
      "</section>" +
      '<div class="cta-row">' +
      '<a class="btn btn-primary" href="#' +
      escapeHtml(primaryCta.route) +
      '">' +
      escapeHtml(primaryCta.label) +
      "</a>" +
      '<a class="btn btn-secondary" href="#home">חזרה לדף הבית</a>' +
      "</div>" +
      "</article>"
    );
  }

  window.AII_HOME = {
    ROLE_HERO_CTAS: ROLE_HERO_CTAS,
    renderHomePage: renderHomePage,
    renderTermsPage: renderTermsPage
  };
})();
