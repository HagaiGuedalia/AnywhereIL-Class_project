(function () {
  "use strict";

  // Verified major Jewish holidays in Israel (2026-2028) where hosting begins on the eve date.
  const ISRAEL_HOLIDAYS = [
    { date: "2027-03-22", name: "פורים (ערב פורים ויום פורים)", hebrewLabel: "י\"ד באדר ב' תשפ\"ז", kind: "holiday" },
    { date: "2027-04-21", name: "פסח – ליל הסדר וחג ראשון", hebrewLabel: "ט\"ו בניסן תשפ\"ז", kind: "holiday" },
    { date: "2027-04-27", name: "שביעי של פסח", hebrewLabel: "כ\"א בניסן תשפ\"ז", kind: "holiday" },
    { date: "2027-06-10", name: "שבועות (חג ושבת)", hebrewLabel: "ו' בסיוון תשפ\"ז", kind: "holiday" },
    { date: "2027-10-01", name: "ראש השנה תשפ\"ח", hebrewLabel: "א'–ב' בתשרי תשפ\"ח", kind: "holiday" },
    { date: "2027-10-10", name: "יום כיפור", hebrewLabel: "י' בתשרי תשפ\"ח", kind: "holiday" },
    { date: "2027-10-15", name: "סוכות – חג ראשון", hebrewLabel: "ט\"ו בתשרי תשפ\"ח", kind: "holiday" },
    { date: "2027-10-22", name: "שמיני עצרת ושמחת תורה", hebrewLabel: "כ\"ב בתשרי תשפ\"ח", kind: "holiday" },
    { date: "2028-04-10", name: "פסח – ליל הסדר וחג ראשון", hebrewLabel: "ט\"ו בניסן תשפ\"ח", kind: "holiday" },
    { date: "2028-05-30", name: "שבועות", hebrewLabel: "ו' בסיוון תשפ\"ח", kind: "holiday" }
  ];

  function pad2(n) {
    return n < 10 ? "0" + n : String(n);
  }

  function toIsoDate(dateObj) {
    return (
      dateObj.getFullYear() +
      "-" +
      pad2(dateObj.getMonth() + 1) +
      "-" +
      pad2(dateObj.getDate())
    );
  }

  function parseIsoDate(isoStr) {
    if (typeof isoStr !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(isoStr)) {
      return null;
    }
    const parts = isoStr.split("-").map(Number);
    const d = new Date(parts[0], parts[1] - 1, parts[2]);
    if (
      d.getFullYear() !== parts[0] ||
      d.getMonth() !== parts[1] - 1 ||
      d.getDate() !== parts[2]
    ) {
      return null;
    }
    return d;
  }

  function getTodayIso(referenceDate) {
    const ref = referenceDate instanceof Date ? referenceDate : new Date();
    return toIsoDate(ref);
  }

  function isPastDate(isoStr, referenceDate) {
    const parsed = parseIsoDate(isoStr);
    if (!parsed) return true;
    return isoStr < getTodayIso(referenceDate);
  }

  function formatHebrewDate(dateObj) {
    try {
      return new Intl.DateTimeFormat("he-IL-u-ca-hebrew", {
        day: "numeric",
        month: "long",
        year: "numeric"
      }).format(dateObj);
    } catch (_) {
      return "";
    }
  }

  function formatGregorianDate(dateObj) {
    return (
      pad2(dateObj.getDate()) +
      "." +
      pad2(dateObj.getMonth() + 1) +
      "." +
      dateObj.getFullYear()
    );
  }

  function formatWeekdayHe(dateObj) {
    const days = ["יום ראשון", "יום שני", "יום שלישי", "יום רביעי", "יום חמישי", "יום שישי", "שבת"];
    return days[dateObj.getDay()] || "";
  }

  function getUpcomingShabbatot(referenceDate, count) {
    const limit = typeof count === "number" && count > 0 ? count : 8;
    const ref = referenceDate instanceof Date ? new Date(referenceDate.getTime()) : new Date();
    const start = new Date(ref.getFullYear(), ref.getMonth(), ref.getDate());
    // Find next Friday (day 5); if today is Friday, include today.
    const dayOfWeek = start.getDay();
    const daysUntilFriday = (5 - dayOfWeek + 7) % 7;
    const firstFriday = new Date(start.getFullYear(), start.getMonth(), start.getDate() + daysUntilFriday);

    const results = [];
    for (let i = 0; i < limit; i++) {
      const fri = new Date(firstFriday.getFullYear(), firstFriday.getMonth(), firstFriday.getDate() + i * 7);
      const sat = new Date(fri.getFullYear(), fri.getMonth(), fri.getDate() + 1);
      const iso = toIsoDate(fri);
      results.push({
        date: iso,
        shabbatDate: toIsoDate(sat),
        kind: "shabbat",
        name: "שבת (" + formatGregorianDate(fri) + "–" + formatGregorianDate(sat) + ")",
        hebrewLabel: formatHebrewDate(sat),
        gregorianLabel: formatGregorianDate(fri) + " (ערב שבת)",
        weekdayLabel: "שישי–שבת"
      });
    }
    return results;
  }

  function getUpcomingHolidays(referenceDate) {
    const todayIso = getTodayIso(referenceDate);
    return ISRAEL_HOLIDAYS.filter(function (h) {
      return h.date >= todayIso;
    }).map(function (h) {
      const d = parseIsoDate(h.date);
      return {
        date: h.date,
        kind: "holiday",
        name: h.name,
        hebrewLabel: h.hebrewLabel || (d ? formatHebrewDate(d) : ""),
        gregorianLabel: d ? formatGregorianDate(d) : h.date,
        weekdayLabel: d ? formatWeekdayHe(d) : ""
      };
    });
  }

  function getUpcomingHostingDates(referenceDate, shabbatCount) {
    const shabbatot = getUpcomingShabbatot(referenceDate, shabbatCount || 8);
    const holidays = getUpcomingHolidays(referenceDate);
    const byDate = {};

    shabbatot.forEach(function (item) {
      byDate[item.date] = item;
    });
    // Holidays take priority if a holiday eve falls on Friday (e.g. Rosh Hashanah / Sukkot)
    holidays.forEach(function (item) {
      if (byDate[item.date]) {
        byDate[item.date] = Object.assign({}, item, {
          name: item.name + " (וחל בשבת)",
          kind: "holiday"
        });
      } else {
        byDate[item.date] = item;
      }
    });

    return Object.keys(byDate)
      .sort()
      .map(function (k) {
        return byDate[k];
      });
  }

  function validateHostingDate(isoStr, referenceDate) {
    if (!isoStr || typeof isoStr !== "string") {
      return { valid: false, error: "יש לבחור תאריך שבת או חג." };
    }
    const parsed = parseIsoDate(isoStr);
    if (!parsed) {
      return { valid: false, error: "פורמט תאריך לא תקין." };
    }
    if (isPastDate(isoStr, referenceDate)) {
      return {
        valid: false,
        error: "לא ניתן לבחור תאריך שכבר עבר. אנא בחר/י שבת או חג קרוב."
      };
    }
    return {
      valid: true,
      date: isoStr,
      hebrewLabel: formatHebrewDate(parsed),
      gregorianLabel: formatGregorianDate(parsed),
      weekdayLabel: formatWeekdayHe(parsed)
    };
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderRequestDateSection() {
    const todayIso = getTodayIso();
    return (
      '<nav class="breadcrumb" aria-label="פירורי לחם">' +
      '<a href="#home">דף הבית</a>' +
      '<span aria-hidden="true">/</span>' +
      "<span>הגשת בקשת אירוח</span>" +
      "</nav>" +
      '<article class="card" aria-labelledby="request-page-title">' +
      '<span class="story-pill">#196 בוחר שבתות וחגים · מוכן לשילוב עם #194</span>' +
      '<h1 id="request-page-title">בחירת תאריך שבת או חג לאירוח</h1>' +
      "<p>בחר/י שבת או חג קרוב מהרשימה (בתאריך עברי ולועזי), או סמן/י תאריך עתידי אחר. תאריכי עבר חסומים לבחירה אוטומטית.</p>" +
      '<div class="picker-filters" role="group" aria-label="סינון סוג תאריך">' +
      '<button type="button" class="filter-pill is-active" data-filter="all" aria-pressed="true">הכול (שבתות וחגים)</button>' +
      '<button type="button" class="filter-pill" data-filter="shabbat" aria-pressed="false">שבתות בלבד</button>' +
      '<button type="button" class="filter-pill" data-filter="holiday" aria-pressed="false">חגים בלבד</button>' +
      "</div>" +
      '<div id="shabbat-date-grid" class="date-grid" role="group" aria-label="תאריכי שבת וחגים קרובים"></div>' +
      '<div class="custom-date-box">' +
      '<label for="custom-hosting-date"><strong>או בחירת תאריך עתידי ידנית:</strong></label>' +
      '<div class="form-row">' +
      '<input type="date" id="custom-hosting-date" min="' +
      escapeHtml(todayIso) +
      '" aria-describedby="date-picker-error" />' +
      "</div>" +
      '<p id="date-picker-error" class="field-error" role="alert" hidden></p>' +
      "</div>" +
      '<input type="hidden" id="selected-hosting-date" name="hosting_date" value="" />' +
      '<div id="selected-date-summary" class="selected-date-summary" aria-live="polite">' +
      "טרם נבחר תאריך אירוח." +
      "</div>" +
      "</article>"
    );
  }

  function mountDatePicker(referenceDate) {
    const grid = document.getElementById("shabbat-date-grid");
    const customInput = document.getElementById("custom-hosting-date");
    const errorEl = document.getElementById("date-picker-error");
    const hiddenInput = document.getElementById("selected-hosting-date");
    const summaryEl = document.getElementById("selected-date-summary");
    if (!grid) return;

    const allDates = getUpcomingHostingDates(referenceDate, 8);
    let activeFilter = "all";
    let selectedIso = "";

    function showError(msg) {
      if (!errorEl) return;
      if (msg) {
        errorEl.textContent = msg;
        errorEl.hidden = false;
        if (customInput) customInput.setAttribute("aria-invalid", "true");
      } else {
        errorEl.textContent = "";
        errorEl.hidden = true;
        if (customInput) customInput.setAttribute("aria-invalid", "false");
      }
    }

    function selectDate(iso, labelOverride) {
      const check = validateHostingDate(iso, referenceDate);
      if (!check.valid) {
        selectedIso = "";
        if (hiddenInput) hiddenInput.value = "";
        showError(check.error);
        if (summaryEl) summaryEl.textContent = "לא נבחר תאריך תקין.";
        renderGrid();
        return;
      }

      showError("");
      selectedIso = check.date;
      if (hiddenInput) hiddenInput.value = selectedIso;
      if (customInput && customInput.value !== selectedIso) {
        customInput.value = selectedIso;
      }
      const matched = allDates.find(function (d) {
        return d.date === selectedIso;
      });
      const title = labelOverride || (matched ? matched.name : check.weekdayLabel);
      const heb = (matched && matched.hebrewLabel) || check.hebrewLabel;
      if (summaryEl) {
        summaryEl.innerHTML =
          "<strong>תאריך נבחר:</strong> " +
          escapeHtml(title) +
          " · " +
          escapeHtml(heb) +
          " (" +
          escapeHtml(check.gregorianLabel) +
          ")";
      }
      renderGrid();
      document.dispatchEvent(
        new CustomEvent("aii:date-selected", {
          detail: { date: selectedIso, title: title, hebrewLabel: heb }
        })
      );
    }

    function renderGrid() {
      const filtered = allDates.filter(function (item) {
        return activeFilter === "all" || item.kind === activeFilter;
      });

      grid.innerHTML = filtered
        .map(function (item) {
          const isSelected = item.date === selectedIso;
          const badgeClass = item.kind === "holiday" ? "date-badge is-holiday" : "date-badge";
          const badgeText = item.kind === "holiday" ? "חג" : "שבת";
          return (
            '<button type="button" class="date-card' +
            (isSelected ? " is-selected" : "") +
            '" data-date="' +
            escapeHtml(item.date) +
            '" aria-pressed="' +
            (isSelected ? "true" : "false") +
            '">' +
            '<span class="' +
            badgeClass +
            '">' +
            badgeText +
            "</span>" +
            '<strong class="date-card-title">' +
            escapeHtml(item.name) +
            "</strong>" +
            '<span class="date-card-hebrew">' +
            escapeHtml(item.hebrewLabel) +
            "</span>" +
            '<span class="date-card-greg">' +
            escapeHtml(item.gregorianLabel) +
            "</span>" +
            "</button>"
          );
        })
        .join("");

      grid.querySelectorAll(".date-card").forEach(function (btn) {
        btn.addEventListener("click", function () {
          selectDate(btn.getAttribute("data-date"));
        });
      });
    }

    document.querySelectorAll(".filter-pill").forEach(function (pill) {
      pill.addEventListener("click", function () {
        activeFilter = pill.getAttribute("data-filter") || "all";
        document.querySelectorAll(".filter-pill").forEach(function (p) {
          const active = p === pill;
          p.classList.toggle("is-active", active);
          p.setAttribute("aria-pressed", active ? "true" : "false");
        });
        renderGrid();
      });
    });

    if (customInput) {
      customInput.addEventListener("change", function () {
        selectDate(customInput.value);
      });
    }

    renderGrid();
  }

  window.AII_DATE_PICKER = {
    ISRAEL_HOLIDAYS: ISRAEL_HOLIDAYS,
    getTodayIso: getTodayIso,
    isPastDate: isPastDate,
    validateHostingDate: validateHostingDate,
    getUpcomingShabbatot: getUpcomingShabbatot,
    getUpcomingHolidays: getUpcomingHolidays,
    getUpcomingHostingDates: getUpcomingHostingDates,
    renderRequestDateSection: renderRequestDateSection,
    mountDatePicker: mountDatePicker
  };
})();
