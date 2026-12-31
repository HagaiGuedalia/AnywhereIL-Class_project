(function () {
  "use strict";

  const API_BASE = "http://localhost:8000";

  // Aligned with public.meal ENUM in database/002_hosts.sql (AB#179)
  const MEAL_OPTIONS = [
    { code: "friday_dinner", label: "סעודת ליל שבת (שישי בערב)" },
    { code: "saturday_lunch", label: "סעודת שבת בצהריים" },
    { code: "seuda_shlishit", label: "סעודה שלישית" }
  ];

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getAuthHeaders() {
    const base = { "Content-Type": "application/json" };
    if (window.AII_AUTH && window.AII_AUTH.source === "supabase") {
      return Object.assign(base, window.AII_AUTH_UI ? window.AII_AUTH_UI.getApiHeaders() : {});
    }
    if (window.AII_AUTH && window.AII_AUTH.headers) {
      return Object.assign(base, window.AII_AUTH.headers);
    }
    return base;
  }

  function renderHostingRequestPage() {
    const pickerHtml =
      window.AII_DATE_PICKER && window.AII_DATE_PICKER.renderRequestDateSection
        ? window.AII_DATE_PICKER.renderRequestDateSection()
        : "";

    const mealCheckboxes = MEAL_OPTIONS.map(function (m) {
      return (
        '<label class="choice-chip">' +
        '<input type="checkbox" name="meals" value="' +
        escapeHtml(m.code) +
        '" />' +
        "<span>" +
        escapeHtml(m.label) +
        "</span>" +
        "</label>"
      );
    }).join("");

    return (
      pickerHtml +
      '<article class="card" id="hosting-request-card" aria-labelledby="request-form-title">' +
      '<span class="story-pill">#194 הגשת בקשת אירוח · #195 ארוחות ולינה · עוזר כתיבה AI</span>' +
      '<h2 id="request-form-title">פרטי בקשת האירוח</h2>' +
      '<form id="hosting-request-form" novalidate>' +
      '<div class="form-grid">' +
      '<div class="form-field">' +
      '<label for="req-guest-name">שם מלא (לעזרת ניסוח)</label>' +
      '<input id="req-guest-name" name="guest_name" type="text" maxlength="120" placeholder="לדוגמה: נועה כהן" />' +
      "</div>" +
      '<div class="form-field">' +
      '<label for="req-guest-type">אני...</label>' +
      '<select id="req-guest-type" name="guest_type">' +
      '<option value="student">סטודנט/ית</option>' +
      '<option value="oleh">עולה חדש/ה</option>' +
      '<option value="lone_soldier">חייל/ת בודד/ה</option>' +
      '<option value="visitor">מבקר/ת</option>' +
      "</select>" +
      "</div>" +
      '<div class="form-field">' +
      '<label for="req-city">עיר מבוקשת *</label>' +
      window.AII_LOCALITIES.renderField({ id: "req-city", name: "city", attributes: ' aria-required="true"' }) +
      "</div>" +
      '<div class="form-field">' +
      '<label for="req-guests-count">מספר אורחים</label>' +
      '<input id="req-guests-count" name="guests_count" type="number" min="1" max="10" value="1" />' +
      "</div>" +
      '<div class="form-field">' +
      '<label for="req-kashrut">רמת כשרות מועדפת</label>' +
      '<select id="req-kashrut" name="kashrut_level">' +
      '<option value="any">ללא העדפה / גמיש</option>' +
      '<option value="kosher">כשרות רגילה</option>' +
      '<option value="mehadrin">מהדרין</option>' +
      "</select>" +
      "</div>" +
      "</div>" +
      '<fieldset class="needs-fieldset" aria-describedby="meals-help">' +
      "<legend>ארוחות נדרשות וצורך בלינה (#195) *</legend>" +
      '<p id="meals-help" class="field-hint">בחר/י אילו ארוחות נדרשות והאם נדרש מקום לינה (ניתן גם לינה בלבד). הפרטים יישמרו ב-requests ויוצגו למשפחה המארחת.</p>' +
      '<div class="choice-group" id="meals-checkbox-group">' +
      mealCheckboxes +
      "</div>" +
      '<label class="sleep-toggle">' +
      '<input type="checkbox" id="req-sleeping" name="sleeping" />' +
      "<span><strong>נדרש מקום לינה</strong> לשבת / לחג</span>" +
      "</label>" +
      "</fieldset>" +
      '<div class="form-field">' +
      '<label for="req-allergies">אלרגיות או העדפות תזונה (אופציונלי)</label>' +
      '<input id="req-allergies" name="allergies_notes" type="text" maxlength="300" placeholder="לדוגמה: צמחוני, רגישות לגלוטן או לאגוזים" />' +
      "</div>" +
      '<div class="form-field">' +
      '<div class="bio-header">' +
      '<label for="req-notes">הערות והיכרות קצרה למשפחה המארחת</label>' +
      '<button type="button" class="btn btn-secondary btn-sm" id="btn-ai-draft-bio">✨ עזור לי לנסח ב-AI</button>' +
      "</div>" +
      '<textarea id="req-notes" name="notes" rows="4" maxlength="2000" placeholder="ספר/י בקצרה מאיפה את/ה, מה את/ה לומד/ת או עושה, ומה חשוב למארחים לדעת..."></textarea>' +
      '<p id="ai-draft-status" class="field-hint" aria-live="polite"></p>' +
      "</div>" +
      '<p id="request-form-error" class="field-error" role="alert" hidden></p>' +
      '<div class="cta-row">' +
      '<button type="submit" class="btn btn-primary" id="btn-submit-request">שליחת בקשת אירוח</button>' +
      "</div>" +
      "</form>" +
      '<div id="request-confirmation" class="confirmation-box" hidden aria-live="polite"></div>' +
      "</article>"
    );
  }

  function renderHostPreviewCard(hostCard, confirmationCode) {
    const mealsBadges = (hostCard.meals_labels || [])
      .map(function (lbl) {
        return '<span class="host-tag">' + escapeHtml(lbl) + "</span>";
      })
      .join("");

    return (
      '<div class="confirm-banner">' +
      "<h3>בקשת האירוח נשמרה ואושרה!</h3>" +
      "<p>קוד אישור: <strong>" +
      escapeHtml(confirmationCode) +
      "</strong> · עיר: <strong>" +
      escapeHtml(hostCard.cities_label) +
      "</strong> · תאריך: <strong>" +
      escapeHtml(hostCard.hosting_date) +
      "</strong></p>" +
      "</div>" +
      '<section class="host-preview-card" aria-label="תצוגת כרטיס הבקשה למארח">' +
      '<span class="story-pill">כך הבקשה תיראה למשפחה המארחת (#195)</span>' +
      "<h4>בקשת אירוח ב" +
      escapeHtml(hostCard.cities_label) +
      " · " +
      escapeHtml(hostCard.guests_count) +
      " אורח/ים</h4>" +
      '<div class="host-tags">' +
      mealsBadges +
      '<span class="host-tag is-sleep">' +
      escapeHtml(hostCard.sleeping_label) +
      "</span>" +
      '<span class="host-tag">' +
      escapeHtml(hostCard.kashrut_label) +
      "</span>" +
      "</div>" +
      (hostCard.notes
        ? "<p><strong>הערות והיכרות:</strong> " + escapeHtml(hostCard.notes) + "</p>"
        : "") +
      "</section>"
    );
  }

  function collectFormState() {
    const meals = [];
    document.querySelectorAll('#meals-checkbox-group input[name="meals"]:checked').forEach(function (el) {
      meals.push(el.value);
    });
    const dateInput = document.getElementById("selected-hosting-date");
    const nameInput = document.getElementById("req-guest-name");
    const typeInput = document.getElementById("req-guest-type");
    const cityInput = document.getElementById("req-city");
    const countInput = document.getElementById("req-guests-count");
    const sleepInput = document.getElementById("req-sleeping");
    const kashrutInput = document.getElementById("req-kashrut");
    const allergiesInput = document.getElementById("req-allergies");
    const notesInput = document.getElementById("req-notes");

    const typedCity = cityInput ? cityInput.value.trim() : "";
    const city = window.AII_LOCALITIES.find(typedCity) || typedCity;
    const allergies = allergiesInput ? allergiesInput.value.trim() : "";
    const rawNotes = notesInput ? notesInput.value.trim() : "";
    const combinedNotes = allergies && rawNotes.indexOf(allergies) === -1
      ? (rawNotes ? rawNotes + " | תזונה/אלרגיות: " + allergies : "תזונה/אלרגיות: " + allergies)
      : rawNotes;

    return {
      guest_name: nameInput ? nameInput.value.trim() : "",
      guest_type: typeInput ? typeInput.value : "student",
      allergies_notes: allergies,
      rough_notes: rawNotes,
      apiPayload: {
        cities: city ? [city] : [],
        hosting_date: dateInput ? dateInput.value.trim() : "",
        guests_count: countInput ? Number(countInput.value) || 1 : 1,
        meals: meals,
        sleeping: Boolean(sleepInput && sleepInput.checked),
        kashrut_level: kashrutInput ? kashrutInput.value : "any",
        notes: combinedNotes
      }
    };
  }

  function validateClientPayload(payload) {
    if (!payload.hosting_date) {
      return "יש לבחור תאריך שבת או חג מהלוח למעלה.";
    }
    if (
      window.AII_DATE_PICKER &&
      window.AII_DATE_PICKER.isPastDate &&
      window.AII_DATE_PICKER.isPastDate(payload.hosting_date)
    ) {
      return "לא ניתן להגיש בקשה לתאריך שכבר עבר.";
    }
    if (!payload.cities || payload.cities.length === 0) {
      return "יש לבחור עיר לאירוח.";
    }
    if (!payload.cities.every(function (city) { return window.AII_LOCALITIES.find(city) === city; })) {
      return "יש לבחור עיר או יישוב מהרשימה.";
    }
    if ((!payload.meals || payload.meals.length === 0) && !payload.sleeping) {
      return "יש לבחור לפחות ארוחה אחת או לסמן צורך בלינה.";
    }
    return "";
  }

  function mountHostingRequestPage() {
    if (window.AII_DATE_PICKER && window.AII_DATE_PICKER.mountDatePicker) {
      window.AII_DATE_PICKER.mountDatePicker();
    }

    const cityInput = document.getElementById("req-city");
    if (cityInput) window.AII_LOCALITIES.mount(cityInput);

    const form = document.getElementById("hosting-request-form");
    const errEl = document.getElementById("request-form-error");
    const confirmEl = document.getElementById("request-confirmation");
    const aiBtn = document.getElementById("btn-ai-draft-bio");
    const aiStatus = document.getElementById("ai-draft-status");
    const notesInput = document.getElementById("req-notes");

    function setError(msg) {
      if (!errEl) return;
      errEl.textContent = msg;
      errEl.hidden = !msg;
    }

    if (aiBtn) {
      aiBtn.addEventListener("click", async function () {
        const state = collectFormState();
        aiBtn.disabled = true;
        if (aiStatus) aiStatus.textContent = "מנסח הצעה בעזרת AI...";
        try {
          const res = await fetch(API_BASE + "/ai/draft-bio", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              guest_name: state.guest_name,
              guest_type: state.guest_type,
              cities: state.apiPayload.cities,
              hosting_date: state.apiPayload.hosting_date || null,
              meals: state.apiPayload.meals,
              sleeping: state.apiPayload.sleeping,
              allergies_notes: state.allergies_notes,
              rough_notes: state.rough_notes
            })
          });
          if (!res.ok) throw new Error("AI draft failed");
          const data = await res.json();
          if (notesInput && data.draft) {
            notesInput.value = data.draft;
          }
          if (aiStatus) {
            aiStatus.textContent =
              data.source === "gemini"
                ? "הוצע ניסוח ע\"י AI — ניתן לערוך בחופשיות לפני שליחה."
                : "הוצע ניסוח חכם (מצב fallback) — ניתן לערוך בחופשיות לפני שליחה.";
          }
        } catch (_) {
          if (aiStatus) {
            aiStatus.textContent = "שירות הניסוח אינו זמין כרגע — ניתן למלא ידנית.";
          }
        } finally {
          aiBtn.disabled = false;
        }
      });
    }

    if (form) {
      form.addEventListener("submit", async function (e) {
        e.preventDefault();
        setError("");
        if (confirmEl) confirmEl.hidden = true;

        const state = collectFormState();
        const clientErr = validateClientPayload(state.apiPayload);
        if (clientErr) {
          setError(clientErr);
          return;
        }

        const submitBtn = document.getElementById("btn-submit-request");
        if (submitBtn) submitBtn.disabled = true;

        try {
          const isSupabase = window.AII_AUTH && window.AII_AUTH.source === "supabase";
          const res = await fetch((isSupabase ? "/api" : API_BASE) + "/requests", {
            method: "POST",
            headers: getAuthHeaders(),
            redirect: "error",
            body: JSON.stringify(state.apiPayload)
          });
          const data = await res.json();
          if (!res.ok) {
            if (res.status === 401) {
              setError("להגשת בקשת אירוח יש להתחבר כאורח/ת (או לבחור תפקיד אורח/ת בסרגל הפיתוח).");
            } else if (res.status === 403) {
              setError("רק משתמש בתפקיד אורח/ת יכול להגיש בקשת אירוח.");
            } else if (res.status === 503) {
              setError("בסיס הנתונים אינו מחובר כרגע (מצב תצוגת פיתוח מבודד או חסרים פרטי Supabase).");
            } else {
              setError(
                typeof data.detail === "string"
                  ? data.detail
                  : "שמירת הבקשה נכשלה — בדוק/י את השדות ואת חיבור השרת."
              );
            }
            return;
          }

          if (confirmEl) {
            confirmEl.innerHTML = renderHostPreviewCard(
              data.host_card,
              data.confirmation_code
            );
            confirmEl.hidden = false;
          }
        } catch (_) {
          setError("לא ניתן להתחבר לשרת (http://localhost:8000). ודא ש-Docker פועל.");
        } finally {
          if (submitBtn) submitBtn.disabled = false;
        }
      });
    }
  }

  window.AII_HOSTING_REQUEST = {
    MEAL_OPTIONS: MEAL_OPTIONS,
    renderHostingRequestPage: renderHostingRequestPage,
    mountHostingRequestPage: mountHostingRequestPage,
    validateClientPayload: validateClientPayload
  };
})();
