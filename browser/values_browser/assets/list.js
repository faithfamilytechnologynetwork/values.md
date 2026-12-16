// The list page's search and filters.
//
// Every key compared here was made when the site was built and written into the page: each
// list item's search text, tradition, languages and kind of claim, and each filter's choices.
// This script only compares them, and hides or shows each item. It folds what a visitor types
// as the build folded the search text: the letters A to Z to lower case, nothing else.
//
// The controls are delivered hidden, and this script shows them, so a visitor without
// scripts sees the whole list and no control that does nothing.

"use strict";

(function () {
  const controls = document.getElementById("filters");
  const search = document.getElementById("search");
  const tradition = document.getElementById("filter-tradition");
  const language = document.getElementById("filter-language");
  const claim = document.getElementById("filter-claim");
  const noMatch = document.getElementById("no-match");
  const items = Array.from(document.querySelectorAll("#packages > li"));

  function fold(text) {
    return text.replace(/[A-Z]/g, (letter) => letter.toLowerCase());
  }

  function update() {
    const query = fold(search.value.trim());
    let shown = 0;
    for (const item of items) {
      const keep =
        item.dataset.search.includes(query) &&
        (tradition.value === "" || item.dataset.tradition === tradition.value) &&
        (language.value === "" || item.dataset.languages.split(" ").includes(language.value)) &&
        (claim.value === "" || item.dataset.claim === claim.value);
      item.hidden = !keep;
      if (keep) {
        shown += 1;
      }
    }
    noMatch.hidden = shown !== 0;
  }

  for (const control of [search, tradition, language, claim]) {
    control.addEventListener("input", update);
  }
  controls.hidden = false;
  update();
})();
