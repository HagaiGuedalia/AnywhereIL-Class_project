// Searchable locality field, shared by the forms (AB#292). Only names from localities.js can be chosen.
(function () {
  "use strict";

  // Spaces, hyphens, quotes and brackets do not matter when comparing names.
  const letters = (text) => String(text === null || text === undefined ? "" : text).replace(/[^א-ת]/g, "");
  // For searching only: "תקוה" finds "תקווה" and "קריית" finds "קרית".
  const loose = (text) => letters(text).replace(/וו/g, "ו").replace(/יי/g, "י");

  const entries = window.AII_LOCALITY_NAMES.map((name) => ({ name: name, loose: loose(name) }));
  const byLetters = new Map(window.AII_LOCALITY_NAMES.map((name) => [letters(name), name]));

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function search(typed) {
    const text = loose(typed);
    if (!text && String(typed || "").trim()) return [];
    const starts = entries.filter((entry) => entry.loose.startsWith(text));
    const contains = entries.filter((entry) => !entry.loose.startsWith(text) && entry.loose.includes(text));
    // An exact name comes before longer names that start with it.
    starts.sort((a, b) => (b.loose === text) - (a.loose === text));
    return starts.concat(contains).map((entry) => entry.name);
  }

  // The official name, or "" when the text is not a full name from the list.
  function find(typed) {
    return byLetters.get(letters(typed)) || "";
  }

  function renderField(options) {
    const id = escapeHtml(options.id);
    return (
      '<div class="locality-picker"><input id="' + id + '" name="' + escapeHtml(options.name) + '" type="text" role="combobox"' +
      ' aria-autocomplete="list" aria-expanded="false" aria-controls="' + id + '-list" autocomplete="off"' +
      ' placeholder="הקלדה לחיפוש ובחירה מהרשימה" value="' + escapeHtml(options.value || "") + '"' + (options.attributes || "") + " />" +
      '<ul id="' + id + '-list" role="listbox" aria-label="ערים ויישובים" hidden></ul></div>'
    );
  }

  function mount(input) {
    const list = document.getElementById(input.id + "-list");
    let active = -1;

    function close() {
      list.hidden = true;
      active = -1;
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
    }

    function open() {
      const names = search(input.value);
      list.innerHTML = names.length
        ? names.map((name, i) => '<li id="' + input.id + "-option-" + i + '" role="option" aria-selected="false">' + escapeHtml(name) + "</li>").join("")
        : '<li class="locality-empty" role="option" aria-disabled="true">לא נמצא יישוב מתאים</li>';
      list.hidden = false;
      list.scrollTop = 0;
      list.scrollIntoView({ block: "nearest" });
      active = -1;
      input.setAttribute("aria-expanded", "true");
      input.removeAttribute("aria-activedescendant");
    }

    function highlight(index) {
      const options = list.querySelectorAll("li[id]");
      if (!options.length) return;
      active = (index + options.length) % options.length;
      options.forEach((option, i) => option.setAttribute("aria-selected", String(i === active)));
      options[active].scrollIntoView({ block: "nearest" });
      input.setAttribute("aria-activedescendant", options[active].id);
    }

    function choose(option) {
      input.value = option.textContent;
      close();
    }

    input.addEventListener("input", open);
    input.addEventListener("click", function () {
      if (list.hidden) open();
    });
    input.addEventListener("keydown", function (event) {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        if (list.hidden) open();
        if (event.key === "ArrowDown") highlight(active + 1);
        else highlight(active < 0 ? -1 : active - 1);
      } else if (event.key === "Enter" && active >= 0) {
        event.preventDefault();
        choose(list.querySelectorAll("li[id]")[active]);
      } else if (event.key === "Escape" && !list.hidden) {
        event.preventDefault();
        close();
      }
    });
    // Keep the focus in the field while an option is clicked.
    list.addEventListener("mousedown", (event) => event.preventDefault());
    list.addEventListener("click", function (event) {
      const option = event.target.closest("li[id]");
      if (option) choose(option);
    });
    input.addEventListener("blur", function () {
      input.value = find(input.value) || input.value;
      close();
    });
  }

  window.AII_LOCALITIES = { search: search, find: find, renderField: renderField, mount: mount };
})();
