// Host details form, shared by the application, host profile and admin screens.
// Field names, limits and messages match backend/host_applications.py.
(function () {
  "use strict";

  const REQUIRED = "שדה חובה";
  const FIELDS = [
    { name: "full_name", label: "שם המשפחה", type: "text", required: true, max: 120, autocomplete: "name" },
    { name: "phone", label: "טלפון", type: "tel", required: true, autocomplete: "tel" },
    { name: "city", label: "עיר", type: "locality", required: true },
    { name: "neighborhood", label: "שכונה", type: "text", max: 120 },
    { name: "address", label: "כתובת", type: "text", max: 300, autocomplete: "street-address" },
    { name: "capacity", label: "כמה אורחים אפשר לארח", type: "number", required: true, min: 1, max: 20 },
    {
      name: "kashrut_level", label: "כשרות", type: "select", required: true,
      options: [["any", "ללא הקפדה על כשרות"], ["kosher", "כשר"], ["mehadrin", "מהדרין"]]
    },
    {
      name: "allowed_meals", label: "סעודות", type: "checkboxes", required: true,
      options: [["friday_dinner", "ליל שבת"], ["saturday_lunch", "סעודת שבת בצהריים"], ["seuda_shlishit", "סעודה שלישית"]]
    },
    { name: "sleeping", label: "יש מקום לינה?", type: "boolean", required: true, options: [["yes", "כן"], ["no", "לא"]] },
    { name: "about_family", label: "עלינו", type: "textarea", max: 2000 }
  ];

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // Turn FormData entries into the typed values the API expects.
  function parseEntries(entries) {
    const all = Array.from(entries);
    const values = {};
    FIELDS.forEach(function (field) {
      const typed = all.filter((entry) => entry[0] === field.name).map((entry) => String(entry[1]).trim());
      const first = typed[0] || "";
      if (field.type === "checkboxes") values[field.name] = typed;
      else if (field.type === "number") values[field.name] = first === "" ? null : Number(first);
      else if (field.type === "boolean") values[field.name] = first === "" ? null : first === "yes";
      else if (field.type === "tel") values[field.name] = first.replace(/[\s()-]/g, "");
      else if (field.type === "locality") values[field.name] = window.AII_LOCALITIES.find(first) || first;
      // The table refuses empty text, so an optional field that was left empty is null.
      else values[field.name] = first === "" && !field.required ? null : first;
    });
    return values;
  }

  function fieldError(field, value, values) {
    if (field.type === "checkboxes") {
      if (!value || !value.length) return values.sleeping === true ? "" : "יש לבחור לפחות סעודה אחת, אלא אם יש מקום לינה";
    } else if (value === "" || value === null || value === undefined) {
      return field.required ? REQUIRED : "";
    }
    if (field.type === "number") {
      const valid = Number.isInteger(value) && value >= field.min && value <= field.max;
      return valid ? "" : "יש להזין מספר שלם בין " + field.min + " ל-" + field.max;
    }
    if (field.type === "tel") return /^\+?[0-9]{7,15}$/.test(value) ? "" : "יש להזין מספר טלפון תקין";
    if (field.type === "locality") return window.AII_LOCALITIES.find(value) === value ? "" : "יש לבחור עיר או יישוב מהרשימה";
    if (field.type === "select" || field.type === "checkboxes") {
      const allowed = field.options.map((option) => option[0]);
      return [].concat(value).every((item) => allowed.includes(item)) ? "" : "יש לבחור ערך מהרשימה";
    }
    // Count characters like Python does, so an emoji is one character.
    if (field.max && Array.from(String(value)).length > field.max) return "אפשר להזין עד " + field.max + " תווים";
    return "";
  }

  function validate(values) {
    const errors = {};
    FIELDS.forEach(function (field) {
      const message = fieldError(field, values[field.name], values);
      if (message) errors[field.name] = message;
    });
    return errors;
  }

  function optionLabel(fieldName, value) {
    const field = FIELDS.find((item) => item.name === fieldName);
    const option = field.options.find((item) => item[0] === value);
    return option ? option[1] : "";
  }

  function renderField(field, value) {
    const id = "host-" + field.name;
    const describe = ' aria-describedby="' + id + '-error"';
    const hint = field.required ? "" : ' <span class="field-optional">(לא חובה)</span>';
    const error = '<p class="host-field-error" id="' + id + '-error" hidden></p>';

    if (field.type === "checkboxes" || field.type === "boolean") {
      const inputType = field.type === "boolean" ? "radio" : "checkbox";
      const chosen = field.type === "boolean" ? [value === true ? "yes" : value === false ? "no" : ""] : value || [];
      const choices = field.options.map(function (option) {
        return (
          '<label class="choice"><input type="' + inputType + '" name="' + field.name + '" value="' + option[0] + '"' +
          (chosen.includes(option[0]) ? " checked" : "") + describe + " /> " + escapeHtml(option[1]) + "</label>"
        );
      });
      return (
        '<fieldset class="host-field"><legend>' + escapeHtml(field.label) + hint + "</legend>" +
        '<div class="choices">' + choices.join("") + "</div>" + error + "</fieldset>"
      );
    }

    const current = value === null || value === undefined ? "" : value;
    const attributes = (field.required ? ' aria-required="true"' : "") + describe;
    const common = ' id="' + id + '" name="' + field.name + '"' + attributes;
    let control;
    if (field.type === "select") {
      const options = field.options.map(function (option) {
        return '<option value="' + option[0] + '"' + (option[0] === current ? " selected" : "") + ">" + escapeHtml(option[1]) + "</option>";
      });
      control = "<select" + common + '><option value="">בחירה</option>' + options.join("") + "</select>";
    } else if (field.type === "locality") {
      control = window.AII_LOCALITIES.renderField({ id: id, name: field.name, value: current, attributes: attributes });
    } else if (field.type === "textarea") {
      control = "<textarea" + common + ' rows="4">' + escapeHtml(current) + "</textarea>";
    } else {
      const limits = field.type === "number" ? ' min="' + field.min + '" max="' + field.max + '" step="1"' : "";
      const direction = field.type === "tel" ? ' dir="ltr"' : "";
      const complete = field.autocomplete ? ' autocomplete="' + field.autocomplete + '"' : "";
      control = '<input type="' + field.type + '"' + common + limits + direction + complete + ' value="' + escapeHtml(current) + '" />';
    }
    return (
      '<div class="host-field' + (field.type === "textarea" ? " host-field-wide" : "") + '"><label for="' + id + '">' +
      escapeHtml(field.label) + hint + "</label>" + control + error + "</div>"
    );
  }

  function renderFields(values) {
    return '<div class="host-form-grid">' + FIELDS.map((field) => renderField(field, (values || {})[field.name])).join("") + "</div>";
  }

  function showErrors(formElement, errors) {
    FIELDS.forEach(function (field) {
      const message = errors[field.name] || "";
      const place = formElement.querySelector("#host-" + field.name + "-error");
      place.textContent = message;
      place.hidden = !message;
      formElement.querySelectorAll('[name="' + field.name + '"]').forEach(function (input) {
        if (message) input.setAttribute("aria-invalid", "true");
        else input.removeAttribute("aria-invalid");
      });
    });
    const firstInvalid = formElement.querySelector('[aria-invalid="true"]');
    if (firstInvalid) firstInvalid.focus();
  }

  // Validate on submit, block double submits and keep what was typed if saving fails.
  function bindForm(formElement, save) {
    const status = formElement.querySelector('[role="status"]');
    const button = formElement.querySelector('[type="submit"]');
    formElement.querySelectorAll('[role="combobox"]').forEach((input) => window.AII_LOCALITIES.mount(input));
    formElement.addEventListener("submit", async function (event) {
      event.preventDefault();
      if (button.disabled) return;
      const values = parseEntries(new FormData(formElement));
      const errors = validate(values);
      showErrors(formElement, errors);
      if (Object.keys(errors).length) {
        status.textContent = "יש לתקן את השדות המסומנים.";
        return;
      }
      button.disabled = true;
      status.textContent = "שומר…";
      try {
        await save(values, status);
      } catch (error) {
        // A save function can explain a refusal and mark fields the server rejected.
        if (error.fieldErrors) showErrors(formElement, error.fieldErrors);
        status.textContent = error.userMessage || "השמירה נכשלה. הפרטים נשארו בטופס, אפשר לנסות שוב.";
      } finally {
        button.disabled = false;
      }
    });
  }

  window.AII_HOST_FORM = {
    DEMO_NOTICE: '<p class="demo-notice">מצב הדגמה: הנתונים נשמרים רק עד רענון הדף.</p>',
    fieldNames: FIELDS.map((field) => field.name),
    escapeHtml: escapeHtml,
    parseEntries: parseEntries,
    validate: validate,
    optionLabel: optionLabel,
    renderFields: renderFields,
    bindForm: bindForm
  };
})();
