// The "page not found" screen, in the visitor's language.
(function () {
  'use strict';
  const SS = window.SS;
  const lang = SS.firstLanguage();
  document.documentElement.lang = SS.LANGS[lang].html;
  document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = SS.t(lang, el.dataset.i18n); });
})();
