/* The scheme pages: /schemes/ lists every scheme with a search box, and /schemes/<id>.html shows
   one. Both arrive as plain English HTML (tools/build_pages.py writes them), which this redraws in
   the visitor's language from the same catalog the finder uses. Nothing is asked about the
   visitor, and no sign-in is needed to read. */
(function () {
  'use strict';
  const SS = window.SS;
  const { h, show, icon, stateOf } = SS.ui;
  const $ = selector => document.querySelector(selector);
  const $$ = selector => [...document.querySelectorAll(selector)];
  const id = document.body.dataset.scheme; // set on a scheme's own page, not on the list

  let lang = SS.firstLanguage();
  const t = (key, vars) => SS.t(lang, key, vars);
  const pick = text => text[lang] || text.en;
  const query = () => (lang === 'en' ? '' : `?lang=${lang}`);
  const listLink = () => '/schemes/' + query();
  const pageLink = scheme => `/schemes/${scheme.id}.html${query()}`;
  const stateById = code => SS.states.find(s => s.id === code);
  const where = scheme => (stateOf(scheme) ? pick(stateById(stateOf(scheme))) : t('all_india'));

  /* ---------- the list ---------- */

  const KINDS = [
    ['money', s => s.cat === 'cash' || s.cat === 'income'],
    ['farm', s => s.cat === 'crop' || s.rules.includes('farmer')],
    ['loan', s => ['loan', 'vendor', 'craft'].includes(s.cat)],
    ['pension', s => s.cat === 'pension'],
    ['health', s => s.cat === 'health'],
    ['insurance', s => s.cat === 'accident'],
    ['house', s => s.cat === 'house'],
    ['study', s => s.cat === 'study'],
    ['food', s => s.cat === 'food'],
    ['gas', s => s.cat === 'gas'],
    ['bus', s => s.cat === 'bus']
  ];
  const chosen = { text: '', state: '', kind: '' };

  // Letters and digits only, so that "PM Kisan" finds PM-KISAN.
  const fold = text => text.toLocaleLowerCase().normalize('NFC').replace(/[^\p{L}\p{M}\p{N}]+/gu, '');
  function matches(scheme) {
    const state = stateOf(scheme);
    // Someone choosing a state also wants what is open all over India.
    if (chosen.state && state && state !== chosen.state) return false;
    if (chosen.kind && !KINDS.find(([kind]) => kind === chosen.kind)[1](scheme)) return false;
    const names = state ? [stateById(state).en, pick(stateById(state))] : [];
    const words = fold([scheme.id, scheme.name.en, pick(scheme.name), pick(scheme.line), ...scheme.stub.map(pick), ...names].join(' '));
    return chosen.text.split(/\s+/).map(fold).every(word => words.includes(word));
  }

  function card(scheme) {
    const [big, small] = scheme.stub.map(pick);
    return h('li', { class: `ticket-card cat-${scheme.cat}` }, h('a', { class: 'ticket', href: pageLink(scheme) },
      h('span', { class: 'stub' },
        icon(scheme.cat),
        h('strong', { class: big.startsWith('₹') ? null : 'wordy' }, big),
        h('small', {}, small)),
      h('span', { class: 'ticket-body' },
        h('span', { class: 'ticket-name' }, pick(scheme.name)),
        h('span', { class: 'ticket-line' }, pick(scheme.line)),
        h('span', { class: 'ticket-where' }, where(scheme)))));
  }

  function renderFound() {
    const found = SS.schemes.filter(matches);
    // A chosen state's own schemes come first.
    if (chosen.state) found.sort((a, b) => Boolean(stateOf(b)) - Boolean(stateOf(a)));
    $('#found').textContent = found.length ? t(found.length === 1 ? 'found_one' : 'found_n', { n: found.length }) : t('found_none');
    show($('#list'), found.map(card));
  }

  function renderList() {
    document.title = `${t('browse_title')} - SchemeSathi`;
    const states = SS.states.filter(state => SS.schemes.some(s => stateOf(s) === state.id));
    const search = h('input', {
      id: 'search', type: 'search', maxlength: 100, autocomplete: 'off', placeholder: t('search_placeholder'), value: chosen.text,
      oninput: event => { chosen.text = event.target.value; renderFound(); }
    });
    const stateSelect = h('select', {
      id: 'state-filter', value: chosen.state,
      onchange: event => { chosen.state = event.target.value; renderFound(); }
    }, h('option', { value: '' }, t('state_all')), states.map(s => h('option', { value: s.id }, pick(s))));
    const chip = (kind, label) => h('button', {
      type: 'button',
      class: 'chip',
      'data-kind': kind,
      'aria-pressed': String(chosen.kind === kind),
      onclick: () => {
        chosen.kind = kind;
        $$('[data-kind]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.kind === kind)));
        renderFound();
      }
    }, label);
    show($('main'),
      h('div', { class: 'browse-head' },
        h('h1', {}, t('browse_title')),
        h('p', {}, t('browse_intro', { n: SS.schemes.length }))),
      h('div', { class: 'browse-filters' },
        h('div', { class: 'browse-search' },
          h('label', { for: 'search', class: 'visually-hidden' }, t('search_label')), search,
          h('label', { for: 'state-filter', class: 'visually-hidden' }, t('f_state')), stateSelect),
        h('div', { class: 'chips' }, chip('', t('cat_all')), KINDS.map(([kind]) => chip(kind, t('cat_' + kind))))),
      h('p', { id: 'found', class: 'browse-found', role: 'status' }),
      h('ul', { id: 'list', class: 'tickets' }));
    renderFound();
  }

  /* ---------- one scheme ---------- */

  let reading = false;
  let noVoice = false;

  // The same lines the finder reads out, so the recordings fit.
  const spokenLines = scheme => [
    pick(scheme.name), pick(scheme.line), ...pick(scheme.benefit), pick(scheme.note),
    t('d_docs'), ...scheme.docs.map(doc => pick(SS.documents[doc])),
    t('d_steps'), ...pick(scheme.steps)
  ];

  function stopReading() {
    SS.voice.stopSpeaking();
    reading = false;
  }

  async function readAloud(scheme) {
    reading = true;
    noVoice = false;
    renderScheme();
    const finished = silent => {
      if (!reading) return;
      reading = false;
      noVoice = silent;
      renderScheme();
    };
    const started = await SS.voice.speak(spokenLines(scheme), SS.LANGS[lang].speech, () => finished(false), true, () => finished(true));
    if (!started) finished(true);
  }

  const shareLink = scheme => 'https://wa.me/?text=' + encodeURIComponent(
    [pick(scheme.name), pick(scheme.line), location.origin + pageLink(scheme)].join('\n'));

  function renderScheme() {
    const scheme = SS.schemes.find(s => s.id === id);
    if (!scheme) return; // leave the page as it came
    document.title = `${pick(scheme.name)} - SchemeSathi`;
    const checks = SS.conditions?.[id]; // who can get it, in the rules' own terms
    const focused = document.activeElement?.dataset.action;
    const [big, small] = scheme.stub.map(pick);
    const target = SS.ui.applyTarget(lang, scheme, null);
    const notIn = scheme.apply?.not_in?.map(code => pick(stateById(code))).join(', ');
    const section = (title, ...body) => h('section', {}, h('h3', {}, title), body);

    show($('main'),
      h('p', { class: 'crumb' }, h('a', { href: listLink() }, t('all_schemes'))),
      h('article', { class: 'scheme-sheet' },
        h('div', { class: 'detail-head cat-' + scheme.cat },
          icon(scheme.cat),
          h('h1', {}, pick(scheme.name)),
          h('div', { class: 'detail-amount' },
            h('p', {}, h('strong', {}, big), ' ', small),
            h('span', { class: 'where' }, where(scheme))),
          scheme.payment_note && h('p', { class: 'pay-note' }, pick(scheme.payment_note))),
        h('div', { class: 'detail-body' },
          h('div', { class: 'apply-panel' },
            target && h('a', { class: 'apply big', href: target.href, target: '_blank', rel: 'noopener noreferrer' }, target.text),
            target && h('p', {}, t(target.note)),
            target && notIn && h('p', { class: 'note' }, t('apply_not_in', { states: notIn })),
            h('div', { class: 'actions' },
              h('a', { class: 'primary', href: '/' + query() }, t('page_check')),
              h('a', { class: 'secondary', href: shareLink(scheme), target: '_blank', rel: 'noopener noreferrer' }, icon('share'), t('share_whatsapp')))),
          h('section', {},
            h('p', {}, pick(scheme.line)),
            h('button', {
              type: 'button', class: 'secondary small', 'data-action': 'listen',
              onclick: () => {
                if (reading) { stopReading(); renderScheme(); } else readAloud(scheme);
              }
            }, icon(reading ? 'stop' : 'speaker'), t(reading ? 'stop_listening_aloud' : 'listen')),
            noVoice && h('p', { class: 'voice-note' }, t('no_voice'))),
          section(t('d_benefit'),
            h('ul', {}, pick(scheme.benefit).map(item => h('li', {}, item))),
            h('p', { class: 'note' }, pick(scheme.note))),
          checks && section(t('page_who'), h('ul', {}, checks.map(check => h('li', {}, SS.ui.ruleText(lang, check))))),
          section(t('d_docs'), h('ul', {}, scheme.docs.map(doc => h('li', {}, pick(SS.documents[doc]),
            SS.ui.whereToGet(lang, doc, stateOf(scheme)))))),
          section(t('d_steps'), h('ol', { class: 'steps' }, pick(scheme.steps).map(step => h('li', {}, step)))),
          h('div', { class: 'actions' },
            scheme.url && h('a', { class: 'primary', href: scheme.url, target: '_blank', rel: 'noopener noreferrer' }, t('d_official')),
            scheme.helpline && h('a', { class: 'secondary', href: 'tel:' + scheme.helpline }, t('d_helpline', { n: scheme.helpline })),
            scheme.statusUrl && h('a', { class: 'secondary', href: scheme.statusUrl, target: '_blank', rel: 'noopener noreferrer' }, t('d_status'))),
          h('p', { class: 'checked' },
            scheme.lastChecked ? t('d_checked', { date: SS.ui.dateLabel(lang, scheme.lastChecked) }) : t('d_not_checked'), ' ',
            h('a', { class: 'source', href: scheme.sourceUrl, target: '_blank', rel: 'noopener noreferrer' }, t(scheme.official ? 'official_source' : 'd_source')),
            !scheme.official && h('strong', {}, ' ' + t('d_unofficial'))),
          scheme.certExpired && h('p', { class: 'note cert-note' }, t('cert_expired')),
          h('p', { class: 'report-line' }, h('a', {
            class: 'report', href: SS.ui.reportHref(scheme), target: SS.ui.reportTarget(), rel: 'noopener noreferrer'
          }, t('report_wrong'))))));
    if (focused) $(`[data-action="${focused}"]`)?.focus({ preventScroll: true });
  }

  /* ---------- both ---------- */

  const render = () => (id ? renderScheme() : renderList());

  // The words around the page: the top bar and the foot.
  function renderFrame() {
    document.documentElement.lang = SS.LANGS[lang].html;
    $$('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n); });
    $$('[data-home]').forEach(link => { link.href = '/' + query(); });
    $$('[data-list]').forEach(link => { link.href = listLink(); });
    $('#lang-select').value = lang;
  }

  function setLanguage(next) {
    lang = next;
    try { localStorage.setItem('schemesathi-lang', lang); } catch { /* storage may be blocked */ }
    history.replaceState(null, '', location.pathname + query());
    if (id) stopReading();
    renderFrame();
    if (SS.schemes) render();
  }

  function start() {
    $('#lang-select').replaceChildren(...Object.entries(SS.LANGS).map(([code, { name }]) => h('option', { value: code, lang: code }, name)));
    $('#lang-select').addEventListener('change', event => setLanguage(event.target.value));
    renderFrame();
    SS.api.heard = reached => { $('#offline-note').textContent = reached ? '' : t('offline'); };
    document.addEventListener('click', () => SS.voice.prime(), { capture: true });
    window.addEventListener('load', () => navigator.serviceWorker?.register('/sw.js').catch(() => {}));
    SS.api.catalog().then(render, () => {}); // without the list of schemes the page stays as it came, in English
  }

  start();
})();
