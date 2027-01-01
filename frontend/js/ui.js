/* Small pieces the finder (app.js) and the scheme pages (pages.js) share, so the two cannot
   show a scheme in two different ways. */
(function () {
  'use strict';
  const SS = (window.SS = window.SS || {});
  const ISSUES = 'https://github.com/lalithsagar18/SchemeSathi/issues/new';

  function h(tag, attrs, ...children) {
    const el = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
      if (value === null || value === undefined || value === false || key === 'value') continue;
      if (key.startsWith('on')) el.addEventListener(key.slice(2), value);
      else if (key === 'class') el.className = value;
      else if (key === 'checked') el.checked = true;
      else el.setAttribute(key, value === true ? '' : value);
    }
    el.append(...children.flat().filter(c => c !== null && c !== undefined && c !== false && c !== ''));
    if (attrs && 'value' in attrs) el.value = attrs.value;
    return el;
  }

  const show = (box, ...nodes) => box.replaceChildren(...nodes.flat().filter(Boolean));

  const ICONS = {
    pass: '<path d="M20 6 9 17l-5-5"/>',
    unknown: '<path d="M9 9a3 3 0 1 1 4.5 2.6c-1 .6-1.5 1.2-1.5 2.4"/><path d="M12 18h.01"/>',
    fail: '<path d="M18 6 6 18M6 6l12 12"/>',
    close: '<path d="M18 6 6 18M6 6l12 12"/>',
    speaker: '<path d="M11 5 6 9H3v6h3l5 4z" fill="currentColor"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/>',
    muted: '<path d="M11 5 6 9H3v6h3l5 4z" fill="currentColor"/><path d="m16 9 5 6M21 9l-5 6"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor"/>',
    print: '<path d="M7 9V3h10v6M7 17H4V9h16v8h-3M7 14h10v7H7z"/>',
    share: '<path d="M21 3 10 14M21 3l-7 18-4-7-7-4z"/>',
    cash: '<path d="M6 4h12M6 9h12M9 4c4 0 6 2.2 6 5s-2 5-6 5H6l8 7"/>',
    crop: '<path d="M12 22V9M12 9c0-3 2-6 0-7-2 1 0 4 0 7ZM12 14c0-3 2-5 6-5 0 3-2 5-6 5Zm0 0c0-3-2-5-6-5 0 3 2 5 6 5Zm0 6c0-3 2-5 6-5 0 3-2 5-6 5Zm0 0c0-3-2-5-6-5 0 3 2 5 6 5Z"/>',
    loan: '<path d="M3 6h18v12H3zM3 10h18M7 15h4"/>',
    pension: '<circle cx="10" cy="4.5" r="2"/><path d="M10 8.5 8 15l3.5 2.5L12 22M9 15l-3 7M10.5 10l4 3M17 22V13a2 2 0 0 0-4 0"/>',
    health: '<path d="M12 21s-8.5-5.2-8.5-11.2A4.6 4.6 0 0 1 12 7a4.6 4.6 0 0 1 8.5 2.8C20.500 15.800 12 21 12 21Z"/><path d="M12 10v6M9 13h6"/>',
    accident: '<path d="M12 3l8 3v5.5c0 5-3.4 8.2-8 9.500-4.600-1.300-8-4.500-8-9.500V6z"/><path d="m8.5 12 2.5 2.5 4.500-5"/>',
    vendor: '<path d="M3 9l1.800-5h14.400L21 9M3 9h18a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0ZM5 12.500V21h14v-8.500M10 21v-5h4v5"/>',
    bus: '<path d="M5 17V6a3 3 0 0 1 3-3h8a3 3 0 0 1 3 3v11M5 11h14M5 17h14M8 17v3M16 17v3M8.500 14h.01M15.500 14h.01"/>',
    gas: '<path d="M9 6V3h6v3M7 9a3 3 0 0 1 3-3h4a3 3 0 0 1 3 3v10a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2ZM7 11h10M7 17h10"/>',
    food: '<path d="M3 11h18a9 9 0 0 1-9 9 9 9 0 0 1-9-9ZM8 7c0-2 2-2 2-4M14 7c0-2 2-2 2-4M9 20h6"/>',
    house: '<path d="m3 11 9-8 9 8M5 9.500V21h14V9.500M10 21v-6h4v6"/>',
    study: '<path d="M2 9l10-5 10 5-10 5zM6 11v5c3 2.500 9 2.500 12 0v-5M22 9v6"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.6 3.8 5.6 3.8 9S14.6 18.4 12 21c-2.6-2.6-3.8-5.6-3.8-9S9.4 5.6 12 3Z"/>',
    list: '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>',
    person: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
    phone: '<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M12 7v7M9 11.5l3 3 3-3M10.5 18.5h3"/>',
    craft: '<path d="M14.700 6.300a1 1 0 0 0 0 1.400l1.600 1.600a1 1 0 0 0 1.400 0l3.800-3.800a6 6 0 0 1-7.900 7.900l-6.900 6.900a2.100 2.100 0 0 1-3-3l6.900-6.900a6 6 0 0 1 7.900-7.900z"/>'
  };
  ICONS.income = ICONS.cash;  // money for the home, not for the farm

  function icon(name) {
    const span = h('span', { class: 'icon', 'aria-hidden': 'true' });
    span.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">' + ICONS[name] + '</svg>';
    return span;
  }

  function money(lang, amount) {
    if (amount >= 100000 && amount % 100000 === 0) return SS.t(lang, 'lakh', { n: amount / 100000 });
    return '₹' + amount.toLocaleString('en-IN');
  }

  // "2026-12-27" in the data, written the way this language writes it.
  function dateLabel(lang, checked) {
    const [year, month, day] = checked.split('-').map(Number);
    return new Intl.DateTimeFormat(SS.LANGS[lang].html, { day: 'numeric', month: 'short', year: 'numeric' })
      .format(new Date(year, month - 1, day));
  }

  // Where a wrong fact is reported: the link set in config.js, else a new GitHub issue. It
  // names the scheme and nothing else: nothing the person said ever goes into it.
  function reportHref(scheme) {
    const about = scheme ? `${scheme.name.en} (${scheme.id})` : '';
    if (SS.REPORT_LINK) return SS.REPORT_LINK.replaceAll('{scheme}', encodeURIComponent(about));
    return ISSUES + '?title=' + encodeURIComponent(scheme ? `Wrong information: ${about}` : 'Wrong information');
  }

  // An email link opens the mail app, so it needs no new tab.
  const reportTarget = () => (SS.REPORT_LINK.startsWith('mailto:') ? null : '_blank');

  // Rythu Bharosa on land that is not in the person's name: not ruled out, the officer decides.
  const askOfficer = check => check.id === 'land_or_officer' && check.state === 'unknown' && !check.field;

  // A rule in words. The words and the numbers in them come from the rule data, so a card
  // cannot say one thing while rules.py decides another.
  const ruleText = (lang, check) => (askOfficer(check) ? SS.t(lang, 'ask_officer')
    : SS.t(lang, 'rule_' + (check.words || check.id),
      { min: check.min, max: check.max, acres: check.acres, wife: check.wife, single: check.single }));

  // Where to apply: the government's online form, or its printable form in this language (else
  // English). Schemes applied for only in person have neither, and neither does a form that is
  // not used in this person's state.
  function applyTarget(lang, { apply }, state) {
    if (!apply || apply.not_in?.includes(state)) return null;
    if (!apply.forms) return { href: apply.url, text: SS.t(lang, 'apply_now'), note: 'apply_note' };
    const own = apply.forms[lang];
    return { href: own || apply.forms.en, text: SS.t(lang, 'apply_form') + (own ? '' : ' (English)'), note: 'apply_form_note' };
  }

  // Where a paper is got in this state, else the place that serves every state. Papers a person
  // already has, or that no official page says where to get, have none.
  function whereToGet(lang, doc, state) {
    const place = SS.places?.[(SS.getting?.[doc]?.[state] || SS.getting?.[doc]?.IN)?.at];
    if (!place) return null;
    const words = SS.t(lang, 'get_at', { place: place.name[lang] || place.name.en });
    return place.url
      ? h('a', { class: 'get-at', href: place.url, target: '_blank', rel: 'noopener noreferrer' }, words)
      : h('span', { class: 'get-at' }, words);
  }

  // The state a scheme belongs to, as in "TS", or null for one open all over India.
  const stateOf = scheme => scheme.rules.find(r => r.startsWith('state_'))?.slice(6).toUpperCase() ?? null;

  SS.ui = { h, show, icon, money, dateLabel, reportHref, reportTarget, askOfficer, ruleText, applyTarget, whereToGet, stateOf };
})();
