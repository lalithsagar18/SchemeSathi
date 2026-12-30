/* Screen state and rendering. The backend is reached through SS.api. */
(function () {
  'use strict';
  const SS = window.SS;
  const $ = selector => document.querySelector(selector);
  const $$ = selector => [...document.querySelectorAll(selector)];
  const narrowScreen = window.matchMedia('(max-width: 899px)');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const ISSUES = 'https://github.com/lalithsagar18/SchemeSathi/issues/new';

  const FIELDS = ['occupation', 'state', 'land_owned', 'land_acres', 'age', 'pays_tax', 'bpl', 'gender', 'marital', 'disability', 'lpg', 'pregnant', 'girl_child', 'lost_earner'];
  // Questions answered by tapping one word. The rest are yes or no.
  const CHOICES = {
    occupation: { prefix: 'occ_', values: ['farmer', 'vendor', 'artisan', 'student', 'other'] },
    gender: { prefix: 'g_', values: ['woman', 'man', 'transgender'] },
    marital: { prefix: 'm_', values: ['married', 'widowed', 'single'] }
  };
  // iPhones and iPads: voice is Safari's there, and other browsers often cannot use it.
  const IOS = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const BROWSER = IOS ? 'Safari' : 'Chrome';
  const MIC_ERRORS = {
    'no-speech': 'err_nospeech',
    network: 'err_network',
    'audio-capture': 'err_nomic'
  };
  // What to do about a voice problem. `address` also shows where to open the app.
  const VOICE_HELP = {
    voice_inapp: { help: 'help_open', address: true },
    voice_file: { help: 'help_open', address: true },
    mic_unsupported: { help: 'help_open', address: true },
    err_denied: { help: 'help_denied' },
    err_dismissed: { help: 'help_dismissed' },
    err_service: { help: IOS ? 'help_service_ios' : 'help_service' }
  };
  // Voice needs a web address, so a page opened as a file points at the local server.
  const APP_URL = location.protocol === 'file:' ? 'http://localhost:8765' : location.origin;
  const PERSONAS = [
    { say: 'ex_farmer', title: 'persona_farmer', cat: 'crop' },
    { say: 'ex_farmer_detail', title: 'persona_farmer_ts', cat: 'cash' },
    { say: 'ex_senior', title: 'persona_senior', cat: 'pension' },
    { say: 'ex_vendor', title: 'persona_vendor', cat: 'vendor' }
  ];

  // Which schemes answer each thing a person can ask for, by kind of scheme or by scheme.
  const NEED_SCHEMES = {
    pension: ['pension'], loan: ['loan', 'vendor', 'craft'], house: ['house'], study: ['study'], health: ['health'],
    maternity: ['pmmvy', 'jsy'], food: ['food'], gas: ['gas'], bus: ['bus'], insurance: ['accident'], farm: ['cash', 'crop']
  };
  // "One more check" is a long list. The first few shown are those nearest to this person's own life.
  const CHECKS_SHOWN = 3;
  // A check of one of these that is met means the scheme is about their work, studies, age or loss.
  const OWN_LIFE = ['farmer', 'vendor', 'artisan', 'business', 'student', 'widow', 'age_60', 'age_70', 'pension_ts', 'pension_ap', 'pension_tn', 'pension_kl'];
  // A card that rests on one of these, which they have not spoken of, comes last.
  const UNSPOKEN = ['pregnant', 'disability', 'girl_child', 'lost_earner', 'confirm_yuva'];
  // Yearly cash that one of these quick answers can settle.
  const QUICK_ANSWERS = ['land_owned', 'land_acres', 'pays_tax', 'bpl'];

  // Everything that "Start over" clears.
  const blank = () => ({
    profile: {},
    skipped: [],
    results: null,
    question: null,
    thread: [],          // the conversation, kept as data so it can be re-translated
    busy: false,
    spokenInput: false,  // read answers aloud only after the user has spoken
    editing: null,       // field being changed in the "About you" bar
    showNot: false,
    showCheck: false,    // every "one more check" card, not only the first few
    showWork: false,     // the cards that wait on knowing what work they do
    need: null,          // what was asked for, such as "loan"; shown first, and never saved
    showAll: false,      // the full list, asked for while nothing is known yet
    ready: new Set(),    // papers the user has ticked, shared by every scheme
    total: 0,            // yearly amount on screen, so it can count up from there
    stamped: new Set(),  // schemes whose "likely eligible" stamp has already come down
    celebrated: false    // the petals fall only once
  });

  const app = {
    lang: 'en',
    speak: true,
    openId: null,        // scheme shown in the side sheet
    request: 0,
    listening: null,
    listenToken: 0,
    reading: null,       // 'reply' or 'detail' while reading aloud
    readToken: 0,
    noVoice: null,
    unreachable: false,  // the last request could not reach the server
    ...blank()
  };

  const t = (key, vars) => SS.t(app.lang, key, vars);
  const pick = text => text[app.lang] || text.en;
  const schemeById = id => SS.schemes.find(s => s.id === id);
  const stateById = id => SS.states.find(s => s.id === id);
  const eligibleResults = () => (app.results || []).filter(r => r.status === 'eligible');
  const scrollBehavior = () => (reducedMotion.matches ? 'auto' : 'smooth');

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
    craft: '<path d="M14.700 6.300a1 1 0 0 0 0 1.400l1.600 1.600a1 1 0 0 0 1.400 0l3.800-3.800a6 6 0 0 1-7.900 7.900l-6.900 6.900a2.100 2.100 0 0 1-3-3l6.900-6.900a6 6 0 0 1 7.900-7.900z"/>'
  };
  ICONS.income = ICONS.cash;  // money for the home, not for the farm

  function icon(name) {
    const span = h('span', { class: 'icon', 'aria-hidden': 'true' });
    span.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">' + ICONS[name] + '</svg>';
    return span;
  }

  const stamp = status => h('span', { class: 'stamp stamp-' + status }, t('stamp_' + status));

  function money(amount) {
    if (amount >= 100000 && amount % 100000 === 0) return t('lakh', { n: amount / 100000 });
    return '₹' + amount.toLocaleString('en-IN');
  }

  function valueLabel(field, value) {
    if (CHOICES[field]) return t(CHOICES[field].prefix + value);
    if (field === 'state') return pick(stateById(value));
    if (field === 'age') return t('years_n', { n: value });
    if (field === 'land_acres') {
      if (value === 0) return t('no_land');
      return value === 1 ? t('acres_one') : t('acres_n', { n: value });
    }
    return value ? t('yes') : t('no');
  }

  // A bare "Yes" means nothing on its own, so those get their field name.
  const detailLabel = (field, value) =>
    typeof value === 'boolean' ? `${t('f_' + field)}: ${valueLabel(field, value)}` : valueLabel(field, value);

  /* ---------- switching between the opening screen and the results ---------- */

  function withTransition(change) {
    if (!document.startViewTransition || reducedMotion.matches || document.hidden) {
      change();
      return Promise.resolve();
    }
    return document.startViewTransition(change).updateCallbackDone;
  }

  /* ---------- the conversation ---------- */

  async function turn(said, request, retrying = false) {
    const id = ++app.request;
    const focused = document.activeElement;
    const fromBar = focused && focused.closest('#profile') ? app.editing : null;
    const fromHere = focused && focused.closest('.start, .ask-block');
    const before = { profile: app.profile, eligible: app.results && eligibleResults().map(r => r.id) };
    const pending = app.question;

    if (!retrying && said) app.thread.push(said);
    app.busy = true;
    app.editing = null;
    if (document.body.dataset.view === 'start') {
      await withTransition(() => {
        document.body.dataset.view = 'results';
        render();
      });
      window.scrollTo(0, 0);
    } else {
      renderProfile();
      renderThread();
    }

    let response;
    try {
      await SS.api.catalog(); // the screens need the schemes before they can show an answer
      response = await request();
    } catch (error) {
      if (id !== app.request) return;
      app.busy = false;
      const reason = error.tooMany ? 'err_busy' : 'err_server';
      app.thread.push({ who: 'sathi', failed: true, reason, said, request });
      render();
      $('#announcer').textContent = t(reason);
      return;
    }
    if (id !== app.request) return; // a newer message replaced this one

    Object.assign(app, {
      profile: response.profile,
      results: response.results,
      question: response.question,
      busy: false
    });
    if (response.need) app.need = response.need;
    const noted = FIELDS
      .filter(f => app.profile[f] !== undefined && app.profile[f] !== before.profile[f])
      .map(f => [f, app.profile[f]]);
    const eligible = eligibleResults().map(r => r.id);
    // The same question is still open after what they typed. Age is the one with no options to pick.
    // Asking for something is not an attempt to answer it.
    const unanswered = Boolean(said?.text) && !response.need && pending && app.question === pending;
    // Work with no option of its own, such as weaving: ask which one is closest, not "I did not catch that".
    const unlisted = !response.need && response.unlisted === 'occupation' && app.question === 'occupation' && noted.length === 0;
    const offList = unlisted || Boolean(unanswered && pending !== 'age');
    // Nothing in the sentence could be read: say so, rather than carry on as if it had been.
    const missed = Boolean(said?.text) && !offList && noted.length === 0 && (Boolean(unanswered) || response.understood === false);
    app.thread.push({
      who: 'sathi',
      noted: said?.text ? noted : [],
      need: response.need,
      offList,
      unlisted,
      missed,
      count: eligible.length,
      added: before.eligible ? eligible.filter(e => !before.eligible.includes(e)) : [],
      question: app.question
    });

    render();
    keep();
    const reply = app.thread.at(-1);
    const heard = offList ? t('pick_option') : missed ? notCaught(reply) : leadText(reply);
    $('#announcer').textContent = [heard, needText(reply), app.question ? t('q_' + app.question) : ''].join(' ');
    moveOn(fromBar, fromHere);
    if (eligible.length && !app.celebrated) {
      app.celebrated = true;
      celebrate();
    }
    if (app.spokenInput && app.speak) read('reply');
  }

  // Marigold petals fall once, the first time a scheme turns out to be likely.
  function celebrate() {
    if (reducedMotion.matches || document.hidden) return;
    const shower = h('div', { class: 'petals', 'aria-hidden': 'true' });
    const between = (low, high) => low + Math.random() * (high - low);
    for (let i = 0; i < 48; i++) {
      const petal = h('i', { class: 'petal-' + (i % 3) });
      petal.style.setProperty('--x', `${between(0, 100)}vw`);
      petal.style.setProperty('--drift', `${between(-90, 90)}px`);
      petal.style.setProperty('--spin', `${between(-540, 540)}deg`);
      petal.style.setProperty('--wait', `${between(0, 0.7)}s`);
      petal.style.setProperty('--fall', `${between(1.8, 3.2)}s`);
      shower.append(petal);
    }
    document.body.append(shower);
    setTimeout(() => shower.remove(), 4200);
  }

  function retry(failure) {
    app.thread.splice(app.thread.indexOf(failure), 1);
    turn(failure.said, failure.request, true);
  }

  // Re-rendering removed the control that was used, so put focus somewhere
  // sensible, and on a phone scroll to what changed.
  function moveOn(fromBar, fromHere) {
    if (fromBar) $(`[data-change="${fromBar}"]`)?.focus({ preventScroll: true });
    else if (fromHere) ($('#question-text') || $('#results')).focus({ preventScroll: true });
    if (!narrowScreen.matches) return;
    const target = app.question ? $('.ask-block') : $('#statement');
    target?.scrollIntoView({ behavior: scrollBehavior(), block: app.question ? 'center' : 'start' });
  }

  function submitText(text, spoken) {
    const clean = text.trim();
    if (!clean) return;
    stopReading();
    app.spokenInput = spoken;
    // After "I did not catch that" the words are a fresh try. Read as the answer to the work
    // question, anything at all would be noted as "Other work".
    const last = app.thread.findLast(m => m.who === 'sathi');
    const fresh = app.question === 'occupation' && Boolean(last?.missed || last?.unlisted);
    const pending = fresh ? null : app.question;
    turn({ who: 'you', text: clean }, () => SS.api.ask({ text: clean, profile: app.profile, pending, skipped: app.skipped }));
  }

  // The acres are of the person's own land, so the two details are kept in step.
  function withDetail(profile, field, value) {
    const next = { ...profile, [field]: value };
    if (field === 'land_acres') next.land_owned = value > 0;
    if (field === 'land_owned' && value && next.land_acres === 0) delete next.land_acres;
    return next;
  }

  function setField(field, value) {
    stopReading();
    app.skipped = app.skipped.filter(f => f !== field);
    turn({ who: 'you', field, value }, () => SS.api.match({ profile: withDetail(app.profile, field, value), skipped: app.skipped }));
  }

  function skip(field) {
    stopReading();
    app.skipped.push(field);
    turn({ who: 'you', skip: true }, () => SS.api.match({ profile: app.profile, skipped: app.skipped }));
  }

  async function reset() {
    app.request++;
    stopReading();
    cancelListening();
    forgetLast();
    Object.assign(app, blank(), { noVoice: null });
    await withTransition(() => {
      document.body.dataset.view = 'start';
      render();
    });
    window.scrollTo(0, 0);
    $('#hero-mic').focus({ preventScroll: true });
  }

  /* ---------- the listening screen ---------- */

  // Why voice cannot work in this window, or null if it is worth trying.
  async function voiceBlocker() {
    if (location.protocol === 'file:') return 'voice_file';
    if (!SS.voice.canListen) return 'mic_unsupported';
    if ((await SS.voice.permission()) !== 'denied') return null;
    return SS.voice.inApp ? 'voice_inapp' : 'err_denied';
  }

  // The browser only says "not allowed", so work out what would actually help.
  async function refusalReason(error) {
    const state = await SS.voice.permission();
    if (SS.voice.inApp) return 'voice_inapp';
    if (state === 'denied') return 'err_denied';
    // "service-not-allowed" is the device's speech service saying no (an iPhone with
    // Dictation off, say), so asking the person to choose Allow would not help.
    return state === 'prompt' && error === 'not-allowed' ? 'err_dismissed' : 'err_service';
  }

  // Said under the sun before anyone taps it, so a blocked window is no surprise.
  async function showVoiceStatus() {
    const blocked = await voiceBlocker();
    // Tapping the sun says how to fix a blocked window, but nothing fixes a browser without voice.
    $('#mic-status').textContent = t(blocked === 'mic_unsupported' ? 'mic_none' : blocked ? 'mic_off_here' : 'mic_idle');
  }

  async function openListening() {
    const dialog = $('#listen');
    stopReading();
    cancelListening();
    dialog.classList.remove('is-error', 'hearing');
    $('#listen-lang').textContent = t('listen_in');
    $('#listen-status').textContent = '';
    $('#listen-text').textContent = '';
    $('#listen-hint').textContent = '';
    $('#listen-address').hidden = true;
    $('#listen-copy').hidden = true;
    $('#listen-retry').hidden = true;
    if (!dialog.open) dialog.showModal();
    $('#listen-mic').focus();

    const token = app.listenToken;
    const blocker = await voiceBlocker();
    const allowed = !blocker && (await SS.voice.permission()) === 'granted';
    if (token !== app.listenToken) return; // closed or restarted meanwhile
    if (blocker) {
      listenError(blocker);
      return;
    }
    // Until the mic is open the browser may be showing its own permission box.
    const ready = () => {
      $('#listen-status').textContent = t('listen_now');
      $('#listen-hint').textContent = t('listen_hint', { example: t('ex_farmer_detail') });
    };
    if (allowed) ready();
    else $('#listen-status').textContent = t('listen_allow');

    let quiet;
    try {
      app.listening = SS.voice.listen({
        lang: SS.LANGS[app.lang].speech,
        onStart: () => { if (token === app.listenToken) ready(); },
        onText: text => {
          if (token !== app.listenToken) return;
          $('#listen-text').textContent = text;
          // The bars move more while words are coming in.
          dialog.classList.add('hearing');
          clearTimeout(quiet);
          quiet = setTimeout(() => dialog.classList.remove('hearing'), 700);
        },
        onEnd: async ({ error, text }) => {
          if (token !== app.listenToken) return;
          app.listening = null;
          dialog.classList.remove('hearing');
          if (text) {
            dialog.close();
            submitText(text, true);
            return;
          }
          const refused = error === 'not-allowed' || error === 'service-not-allowed';
          const reason = refused ? await refusalReason(error) : MIC_ERRORS[error] || (error ? 'err_other' : 'err_nospeech');
          if (token === app.listenToken) listenError(reason);
        }
      });
    } catch {
      listenError('err_other');
    }
  }

  function listenError(key) {
    const { help, address } = VOICE_HELP[key] || {};
    $('#listen').classList.add('is-error');
    $('#listen-status').textContent = t(key, { browser: BROWSER });
    $('#listen-hint').textContent = help ? t(help, { browser: BROWSER }) : '';
    $('#listen-address').textContent = APP_URL;
    $('#listen-address').hidden = !address;
    nameCopyButton(t('copy_link'));
    $('#listen-copy').hidden = !address;
    // Trying again cannot help where the window itself rules voice out.
    $('#listen-retry').hidden = Boolean(address);
  }

  // The words change after copying, so the button's spoken name is kept the same as what it shows.
  function nameCopyButton(words) {
    const button = $('#listen-copy');
    button.textContent = words;
    button.setAttribute('aria-label', words);
  }

  async function copyAddress() {
    try {
      await navigator.clipboard.writeText(APP_URL);
      nameCopyButton(t('copied'));
    } catch {
      getSelection().selectAllChildren($('#listen-address')); // ready for Ctrl+C
    }
  }

  function cancelListening() {
    app.listenToken++;
    app.listening?.cancel();
    app.listening = null;
  }

  /* ---------- reading aloud ---------- */

  function leadText(message) {
    if (message.count === 1) return t('reply_one');
    if (message.count > 1) return t('reply_many', { n: message.count });
    return t(message.question ? 'reply_more' : 'reply_none');
  }

  // "Tap an answer below" only while there is a question to tap an answer to.
  const notCaught = message => t(message.question ? 'not_caught' : 'not_caught_again');

  const needText = message => (message.need ? t('need_shown', { what: t('need_' + message.need) }) : '');

  // What is read out, line by line. tools/record_voice.py records these same lines.
  function replyLines() {
    const last = app.thread.findLast(m => m.who === 'sathi');
    const question = app.question ? t('q_' + app.question) : '';
    // Words that were not understood change nothing, so the schemes are not read out again.
    if (last.offList || last.missed) return [last.offList ? t('pick_option') : notCaught(last), question].filter(Boolean);
    const names = eligibleResults().map(r => pick(schemeById(r.id).name));
    return [leadText(last), needText(last), ...names, question].filter(Boolean);
  }

  // Someone farming land that is not theirs carries proof of tenancy, not a land record
  // (for the schemes that do not ask for ownership).
  function docsFor(scheme) {
    if (app.profile.land_owned !== false || !scheme.docs.includes('land') || scheme.rules.includes('owns_land')) return scheme.docs;
    const docs = scheme.docs.filter(id => id !== 'land');
    return docs.includes('tenancy') ? docs : [...docs, 'tenancy'];
  }

  // "Nothing" and "none named" tell the reader about papers, but give them nothing to carry.
  const NOT_PAPERS = ['none_listed', 'nothing'];
  const papersFor = scheme => docsFor(scheme).filter(id => !NOT_PAPERS.includes(id));

  function detailLines(scheme) {
    return [
      pick(scheme.name), pick(scheme.line), ...pick(scheme.benefit), pick(scheme.note),
      t('d_docs'), ...docsFor(scheme).map(id => pick(SS.documents[id])),
      t('d_steps'), ...pick(scheme.steps)
    ];
  }

  async function read(which) {
    const lines = which === 'reply' ? replyLines() : detailLines(schemeById(app.openId));
    const token = ++app.readToken;
    app.reading = which;
    app.noVoice = null;
    renderListenButtons();
    const finished = note => {
      if (token !== app.readToken) return;
      app.reading = null;
      app.noVoice = note || null;
      renderListenButtons();
    };
    // A scheme's details are read whole or not at all: half a list of papers would mislead.
    const started = await SS.voice.speak(lines, SS.LANGS[app.lang].speech, () => finished(),
      which === 'detail', () => finished(which));
    if (!started) finished(which);
  }

  function stopReading() {
    app.readToken++;
    SS.voice.stopSpeaking();
    if (!app.reading) return;
    app.reading = null;
    renderListenButtons();
  }

  function listenButton(which) {
    const playing = app.reading === which;
    return h('button', {
      type: 'button',
      class: 'secondary small',
      'data-listen': which,
      onclick: () => (playing ? stopReading() : read(which))
    }, icon(playing ? 'stop' : 'speaker'), t(playing ? 'stop_listening_aloud' : 'listen'));
  }

  const voiceNote = which =>
    h('p', { class: 'voice-note', 'data-voice-note': which, hidden: app.noVoice !== which }, t('no_voice'));

  function renderListenButtons() {
    $$('[data-listen]').forEach(button => {
      const focused = document.activeElement === button;
      const fresh = listenButton(button.dataset.listen);
      button.replaceWith(fresh);
      if (focused) fresh.focus();
    });
    $$('[data-voice-note]').forEach(note => {
      note.hidden = app.noVoice !== note.dataset.voiceNote;
    });
  }

  /* ---------- rendering: fixed text and the opening screen ---------- */

  function renderStatic() {
    document.documentElement.lang = SS.LANGS[app.lang].html;
    document.title = 'SchemeSathi: ' + t('doc_title');
    $$('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n); });
    $$('[data-query]').forEach(input => { input.placeholder = t('type_placeholder'); });
    $$('[data-mic]').forEach(button => button.setAttribute('aria-label', t('mic_start')));
    $('#listen-mic').setAttribute('aria-label', t('mic_stop'));
    nameCopyButton(t('copy_link'));
    const report = $('[data-report]');
    report.href = reportHref();
    if (!reportTarget()) report.removeAttribute('target');
    $('#lang-select').value = app.lang;
    $('#orbit').setAttribute('aria-label', t('language'));
    $$('#orbit button').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.lang === app.lang));
    });
    showVoiceStatus();
    renderAccountButton();

    const toggle = $('#speak-toggle');
    toggle.replaceChildren(icon(app.speak ? 'speaker' : 'muted'));
    toggle.setAttribute('aria-pressed', String(app.speak));
    toggle.setAttribute('aria-label', t('speak_toggle'));
    toggle.title = t('speak_toggle');
  }

  // Three facts under the opening screen. The count waits for the catalog.
  function renderTrust() {
    const facts = [
      SS.schemes && ['list', t('trust_schemes', { n: SS.schemes.length })],
      ['globe', t('trust_langs')],
      ['accident', t('trust_private')]
    ].filter(Boolean);
    show($('#trust'), facts.map(([name, fact]) => h('li', {}, icon(name), h('span', {}, fact))));
  }

  function renderPersonas() {
    show($('#personas'), PERSONAS.map(persona => h('li', {}, h('button', {
      type: 'button',
      class: 'persona cat-' + persona.cat,
      onclick: () => signedInFirst('ask', () => submitText(t(persona.say), false))
    },
      h('span', { class: 'badge' }, icon(persona.cat)),
      h('strong', {}, t(persona.title)),
      h('q', {}, t(persona.say))))));
  }

  /* ---------- rendering: the conversation ---------- */

  // The answer control for one detail: used by the follow-up question and by the "About you" bar.
  function fieldControl(field, onPick, prefix) {
    const chips = items => h('div', { class: 'chips' }, items.map(([label, value]) =>
      h('button', { type: 'button', class: 'chip', onclick: () => onPick(value) }, label)));
    const id = `${prefix}-${field}`;
    const form = (label, control, value, hideLabel) => h('form', {
      class: 'field-form',
      onsubmit: event => { event.preventDefault(); onPick(value()); }
    },
      h('label', { for: id, class: hideLabel ? 'visually-hidden' : null }, label),
      control,
      h('button', { type: 'submit', class: 'primary' }, t('save')));

    if (CHOICES[field]) {
      const { prefix: word, values } = CHOICES[field];
      return chips(values.map(v => [t(word + v), v]));
    }
    const yesOrNo = ['pays_tax', 'bpl', 'disability', 'lpg', 'pregnant', 'girl_child', 'lost_earner'];
    if (yesOrNo.includes(field)) return chips([[t('yes'), true], [t('no'), false]]);
    if (field === 'land_owned') return chips([[t('yes'), true], [t('land_rented'), false]]);

    if (field === 'state') {
      const locale = SS.LANGS[app.lang].html;
      const sorted = [...SS.states].sort((a, b) => pick(a).localeCompare(pick(b), locale));
      const select = h('select', { id, required: true },
        h('option', { value: '' }, t('choose_state')),
        sorted.map(s => h('option', { value: s.id }, pick(s))));
      return h('div', {},
        chips(['TS', 'AP', 'TN', 'KA', 'KL'].map(code => [pick(stateById(code)), code])),
        form(t('f_state'), select, () => select.value, true));
    }

    const isAge = field === 'age';
    const input = h('input', {
      id, type: 'number', required: true,
      inputmode: isAge ? 'numeric' : 'decimal',
      min: isAge ? 1 : 0, max: isAge ? 120 : 1000, step: isAge ? 1 : 'any'
    });
    const numberForm = form(t(isAge ? 'age_label' : 'acres_label'), input, () => Number(input.value));
    if (isAge) return numberForm;
    return h('div', {},
      chips([[t('no_land'), 0], [t('acres_one'), 1], [t('acres_n', { n: 2 }), 2], [t('acres_n', { n: 5 }), 5]]),
      numberForm);
  }

  function renderProfile() {
    const box = $('#profile');
    const told = FIELDS.filter(f => app.profile[f] !== undefined);
    const skipped = app.skipped.filter(f => app.profile[f] === undefined);
    box.hidden = told.length + skipped.length === 0;

    const tag = (field, label, extra) => h('button', {
      type: 'button',
      class: extra ? 'tag ' + extra : 'tag',
      'data-change': field,
      'aria-expanded': String(app.editing === field),
      'aria-label': `${t('change')}: ${label}`,
      onclick: () => {
        app.editing = app.editing === field ? null : field;
        renderProfile();
        $(`[data-change="${field}"]`).focus();
        // With many details the question can open out of sight on a phone.
        $('#profile .editor')?.scrollIntoView({ behavior: scrollBehavior(), block: 'nearest' });
      }
    }, label);

    const editing = app.editing;
    show(box,
      h('span', { class: 'profile-label' }, t('about_you')),
      told.map(f => tag(f, detailLabel(f, app.profile[f]))),
      skipped.map(f => tag(f, t('add_detail', { what: t('f_' + f) }), 'add')),
      editing && h('div', { class: 'editor' },
        h('p', {}, t('q_' + editing)),
        fieldControl(editing, value => setField(editing, value), 'p')));
  }

  function askBlock(field, offList) {
    return h('div', { class: 'ask-block' },
      h('h3', { id: 'question-text', tabindex: '-1' }, t('q_' + field)),
      offList && h('p', { class: 'pick-one' }, t('pick_option')),
      fieldControl(field, value => setField(field, value), 'q'),
      h('button', { type: 'button', class: 'link-button', onclick: () => skip(field) }, t('skip')),
      h('p', { class: 'hint' }, t('answer_hint')));
  }

  function yourBubble(message) {
    const text = message.text ?? (message.skip ? t('skip') : detailLabel(message.field, message.value));
    return h('div', { class: 'bubble you' }, h('p', {}, text));
  }

  function failedBubble(message, newest) {
    return h('div', { class: 'bubble sathi' },
      h('span', { class: 'avatar', 'aria-hidden': 'true' }),
      h('div', { class: 'sathi-body' },
        h('p', { class: 'lead' }, t(message.reason || 'err_server')),
        newest && h('div', { class: 'bubble-actions' },
          h('button', { type: 'button', class: 'secondary small', onclick: () => retry(message) }, t('try_again')))));
  }

  // Only the newest reply has the question controls and the buttons.
  function sathiBubble(message, newest) {
    if (message.failed) return failedBubble(message, newest);
    const noted = message.noted.map(([field, value]) => detailLabel(field, value)).join(', ');
    return h('div', { class: 'bubble sathi' },
      h('span', { class: 'avatar', 'aria-hidden': 'true' }),
      h('div', { class: 'sathi-body' },
        noted && h('p', { class: 'noted' }, t('noted', { what: noted })),
        message.missed && message.count > 0 && h('p', { class: 'noted' }, notCaught(message)),
        h('p', { class: 'lead' }, message.missed && !message.count ? notCaught(message) : leadText(message)),
        message.need && h('p', { class: 'noted' }, needText(message)),
        message.added.length > 0 && h('ul', { class: 'added' },
          message.added.map(id => h('li', {}, icon('pass'), pick(schemeById(id).name)))),
        message.question && (newest ? askBlock(message.question, message.offList) : h('p', { class: 'asked' }, t('q_' + message.question))),
        newest && h('div', { class: 'bubble-actions' },
          listenButton('reply'),
          (message.count > 0 || message.need) && h('button', {
            type: 'button',
            class: 'secondary small see-schemes',
            onclick: () => ($('.group-need') || $('#statement')).scrollIntoView({ behavior: scrollBehavior() })
          }, t('see_schemes'))),
        newest && voiceNote('reply')));
  }

  function welcomeBubble(message) {
    return h('div', { class: 'bubble sathi' },
      h('span', { class: 'avatar', 'aria-hidden': 'true' }),
      h('div', { class: 'sathi-body' }, h('p', { class: 'lead' }, t('welcome_back', { name: message.name }))));
  }

  function renderThread() {
    const thread = $('#thread');
    const lastYou = app.thread.findLastIndex(m => m.who === 'you');
    const nodes = app.thread.map((message, index) => {
      const newest = index === app.thread.length - 1 && !app.busy;
      const bubbles = { you: yourBubble, welcome: welcomeBubble };
      const node = (bubbles[message.who] || (m => sathiBubble(m, newest)))(message);
      if (index < lastYou) node.classList.add('past');
      if (!message.seen) node.classList.add('new');
      message.seen = true;
      return node;
    });
    if (app.busy) {
      nodes.push(h('div', { class: 'bubble sathi new' },
        h('span', { class: 'avatar', 'aria-hidden': 'true' }),
        h('div', { class: 'sathi-body typing' }, h('i'), h('i'), h('i'), h('span', { class: 'visually-hidden' }, t('checking')))));
    }
    show(thread, nodes);
    thread.scrollTop = thread.scrollHeight;
  }

  /* ---------- rendering: passbook, tickets and papers ---------- */

  function worth(scheme, result) {
    const terms = scheme.money;
    const amount = result.value.amount && money(result.value.amount);
    if (terms.from) return t('amt_pension_range', { from: money(terms.from), amount });
    if (terms.kind === 'once' && amount) return t('amt_once', { amount });
    const keys = { cash: 'amt_year', loan: 'amt_loan', bizloan: 'amt_bizloan', firstloan: 'amt_first_loan', pension: 'amt_pension', health: 'amt_health', accident: 'amt_accident', life: 'amt_life' };
    if (keys[terms.kind] && amount) return t(keys[terms.kind], { amount });
    return terms.kind === 'crop' ? t('amt_crop') : scheme.stub.map(pick).join(' ');
  }

  // The one big figure is cash that comes every year, and nothing else: a loan or
  // an insurance cover shown that large would read as money in hand. State pensions
  // are published by the month, and usually only one pension can be drawn.
  const isPension = result => schemeById(result.id).cat === 'pension';
  const perYear = ({ value }) => (value.amount || 0) * (value.kind === 'monthly' ? 12 : value.kind === 'cash' ? 1 : 0);
  const yearlyCash = eligible => eligible
    .filter(r => r.value.kind === 'cash' && !isPension(r))
    .reduce((sum, r) => sum + perYear(r), Math.max(0, ...eligible.filter(isPension).map(perYear)));

  // Yearly money waiting on a check that only the office can make is listed apart, so the big
  // figure does not read as all there is: a state pension is often far larger than the central
  // share already counted. A skipped question is left out, as it may well not apply.
  function waiting(eligible) {
    const counted = Math.max(0, ...eligible.filter(isPension).map(perYear));
    return (app.results || []).filter(r => r.status === 'check'
      && r.checks.every(c => c.state !== 'unknown' || !c.field)
      && perYear(r) > (isPension(r) ? counted : 0));
  }

  // Cash that a quick answer may settle, listed so that a first reply does not look empty:
  // a farmer is told of PM-KISAN before saying whose land it is.
  function onAnswer(eligible) {
    const counted = Math.max(0, ...eligible.filter(isPension).map(perYear));
    return (app.results || []).filter(r => {
      const open = r.checks.filter(c => c.state === 'unknown' && c.field);
      return r.status === 'check' && open.length > 0
        && open.every(c => QUICK_ANSWERS.includes(c.field) && !app.skipped.includes(c.field))
        && perYear(r) > (isPension(r) ? counted : 0);
    }).slice(0, CHECKS_SHOWN);
  }

  // Which part of the passbook lists a scheme. A pension paid now is apart from one
  // you pay into, and anything not named here is under "loans and cover".
  const LOANS = ['loan', 'bizloan', 'firstloan'];
  const OWN_PART = { cash: 'cash', once: 'once', study: 'study', house: 'house', pension: 'pension', goods: 'free', savings: 'savings' };
  const passbookPart = result => (isPension(result) && result.value.kind !== 'pension' ? 'monthly' : OWN_PART[result.value.kind] || 'cover');

  const ledger = results => h('dl', { class: 'ledger' }, results.map(result => {
    const scheme = schemeById(result.id);
    return h('div', {},
      h('dt', {}, pick(scheme.name)),
      h('dd', {}, worth(scheme, result),
        scheme.money.centreOnly && h('small', {}, t('centre_share')),
        !scheme.official && h('small', {}, t('to_confirm'))),
      scheme.payment_note && h('dd', { class: 'pay-note' }, pick(scheme.payment_note)));
  }));

  function countUp(el, from, to) {
    el.textContent = money(to);
    if (from === to || reducedMotion.matches || document.hidden) return;
    const start = performance.now();
    const step = now => {
      const done = Math.min(1, Math.max(0, (now - start) / 900));
      const eased = 1 - (1 - done) ** 3;
      el.textContent = money(done === 1 ? to : Math.round((from + (to - from) * eased) / 100) * 100);
      if (done < 1 && el.isConnected) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
    // Frames pause in a background tab, and the figure must never be left short.
    setTimeout(() => { el.textContent = money(to); }, 1100);
  }

  // Why PM-KISAN and the like are missing for someone who farms land that is not theirs.
  function tenantNote() {
    const { occupation, land_owned: owned, state } = app.profile;
    if (owned !== false || occupation !== 'farmer') return null;
    const key = { TS: 'tenant_note_ts', AP: 'tenant_note_ap' }[state] || 'tenant_note';
    return h('p', { class: 'note tenant-note' }, `${t(key)} ${t('tenant_can')}`);
  }

  // State schemes are listed for some states only. Someone from another state is told, or they
  // would take a short list for everything there is.
  function stateNote() {
    const { state } = app.profile;
    if (!state || SS.schemes.some(s => s.rules.includes(`state_${state.toLowerCase()}`))) return null;
    return h('p', { class: 'note tenant-note state-note' }, t('state_missing', { state: pick(stateById(state)) }));
  }

  function renderStatement() {
    const box = $('#statement');
    box.hidden = !app.results;
    if (!app.results) {
      show(box);
      return;
    }
    const eligible = eligibleResults();
    const total = yearlyCash(eligible);
    const parts = { cash: [], monthly: [], once: [], study: [], house: [], pension: [], free: [], savings: [], cover: [] };
    for (const result of eligible) parts[passbookPart(result)].push(result);
    const figure = total > 0 && h('strong', {}, money(total));
    const later = waiting(eligible);
    const soon = onAnswer(eligible);
    show(box,
      h('div', { class: 'statement-head' },
        h('h2', { id: 'statement-title' }, t('pass_title')),
        total > 0
          ? h('p', { class: 'total' }, figure, h('span', {}, t('pass_year')))
          : h('p', { class: 'sub' }, t(soon.length ? 'pass_ask' : eligible.length ? 'pass_nocash' : 'pass_none')),
        eligible.length > 0 && h('p', { class: 'timing' }, t('pass_timing'))),
      stateNote(),
      tenantNote(),
      // The cash already counted comes first: it has no heading of its own, so it must not sit under one.
      parts.cash.length > 0 && ledger(parts.cash),
      soon.length > 0 && h('div', { class: 'ledger-part waiting' },
        h('h3', {}, t('pass_answer')),
        h('p', { class: 'fine' }, t('pass_not_added')),
        ledger(soon),
        soon.some(isPension) && eligible.some(isPension) && h('p', { class: 'fine' }, t('pass_one_pension'))),
      later.length > 0 && h('div', { class: 'ledger-part waiting' },
        h('h3', {}, t('group_check')),
        h('p', { class: 'fine' }, t('pass_not_added')),
        ledger(later),
        later.some(isPension) && eligible.some(isPension) && h('p', { class: 'fine' }, t('pass_one_pension'))),
      ['monthly', 'once', 'study', 'house', 'pension', 'free', 'savings', 'cover'].map(part => parts[part].length > 0 && h('div', { class: 'ledger-part ' + part },
        h('h3', {}, t('pass_' + part)),
        ledger(parts[part]),
        part === 'monthly' && parts[part].length > 1 && h('p', { class: 'fine' }, t('pass_one_pension')))),
      eligible.some(r => LOANS.includes(r.value.kind)) && h('p', { class: 'fine' }, t('pass_loans')));

    if (total > 0) countUp(figure, app.total, total);
    app.total = total;
  }

  // A per-acre scheme shows this person's own figure once their land is known.
  function stubText(scheme, result) {
    if (result.status === 'eligible' && scheme.money.per && result.value.amount) {
      return [money(result.value.amount), t('for_your_land', { land: valueLabel('land_acres', app.profile.land_acres) })];
    }
    return scheme.stub.map(pick);
  }

  // Rythu Bharosa on land that is not in the person's name: not ruled out, the officer decides.
  const askOfficer = check => check.id === 'land_or_officer' && check.state === 'unknown' && !check.field;

  // A rule in words. The words and the numbers in them come from the rule data, so a card
  // cannot say one thing while rules.py decides another.
  const ruleText = check => (askOfficer(check) ? t('ask_officer')
    : t('rule_' + (check.words || check.id),
      { min: check.min, max: check.max, acres: check.acres, wife: check.wife, single: check.single }));
  const rulesIn = (result, state) => result.checks.filter(c => c.state === state).map(ruleText);

  // "You farm, you live in Telangana, and farm land is in your name"
  function joined(texts) {
    const rest = texts.slice(1).map(text => (/^[A-Z][a-z ]/.test(text) ? text[0].toLowerCase() + text.slice(1) : text));
    const all = [texts[0], ...rest];
    return Intl.ListFormat ? new Intl.ListFormat(SS.LANGS[app.lang].html).format(all) : all.join(', ');
  }

  // Where to apply: the government's online form, or its printable form in this
  // language (else English). Schemes applied for only in person have neither,
  // and neither does a form that is not used in this person's state.
  function applyTarget({ apply }) {
    if (!apply || apply.not_in?.includes(app.profile.state)) return null;
    if (!apply.forms) return { href: apply.url, text: t('apply_now'), note: 'apply_note' };
    const own = apply.forms[app.lang];
    return { href: own || apply.forms.en, text: t('apply_form') + (own ? '' : ' (English)'), note: 'apply_form_note' };
  }

  // Straight to the official page. Nothing about the person is added to the link.
  const applyLink = (target, scheme, extra) => h('a', {
    class: 'apply' + (extra ? ' ' + extra : ''),
    href: target.href,
    target: '_blank',
    rel: 'noopener noreferrer',
    'aria-label': `${target.text}: ${pick(scheme.name)}`
  }, target.text);

  function ticket(result) {
    const scheme = schemeById(result.id);
    const [big, small] = stubText(scheme, result);
    let why = null;
    if (result.status === 'check') {
      const unknown = result.checks.filter(c => c.state === 'unknown');
      const others = unknown.filter(c => !askOfficer(c)).map(ruleText);
      why = [unknown.some(askOfficer) && t('ask_officer'), others.length > 0 && t('still_need', { what: others.join(', ') })]
        .filter(Boolean).join(' ');
    }
    if (result.status === 'not') why = t('needs_this', { what: rulesIn(result, 'fail').join(', ') });
    const met = result.status === 'eligible' ? rulesIn(result, 'pass') : [];
    const open = result.status !== 'not';
    const target = open && applyTarget(scheme);
    const fresh = result.status === 'eligible' && !app.stamped.has(scheme.id);
    if (fresh) app.stamped.add(scheme.id);
    return h('li', { class: `ticket-card cat-${scheme.cat}${fresh ? ' fresh' : ''}` }, h('button', {
      type: 'button',
      class: 'ticket',
      'data-scheme': scheme.id,
      'aria-haspopup': 'dialog',
      onclick: () => openDetail(scheme.id)
    },
      h('span', { class: 'stub' },
        icon(scheme.cat),
        h('strong', { class: big.startsWith('₹') ? null : 'wordy' }, big),
        h('small', {}, small)),
      h('span', { class: 'ticket-body' },
        h('span', { class: 'ticket-name' }, pick(scheme.name)),
        h('span', { class: 'ticket-line' }, pick(scheme.line)),
        scheme.payment_note && open && h('span', { class: 'ticket-line pay-note' }, pick(scheme.payment_note)),
        why && h('span', { class: 'ticket-why' }, why),
        met.length > 0 && h('span', { class: 'ticket-match' }, t('why_match', { why: joined(met) })),
        h('span', { class: 'ticket-foot' },
          h('span', { class: 'ticket-meta' }, t(['meta_none', 'meta_one'][papersFor(scheme).length] || 'meta', { docs: papersFor(scheme).length, steps: pick(scheme.steps).length })),
          stamp(result.status)))),
    h('div', { class: 'ticket-actions' },
      open && (target
        ? applyLink(target, scheme)
        : h('button', {
          type: 'button',
          class: 'apply quiet',
          'aria-haspopup': 'dialog',
          'aria-label': `${t('d_steps')}: ${pick(scheme.name)}`,
          onclick: () => openDetail(scheme.id, true)
        }, t('d_steps'))),
      h('p', { class: 'ticket-trust' },
        h('span', {}, scheme.lastChecked ? t('rules_checked', { date: dateLabel(scheme.lastChecked) }) : t('not_checked')),
        sourceLink(scheme),
        reportLink(scheme, 'report_info')),
      certWarning(scheme)));
  }

  // General insurance is for nearly everyone, so it sits apart and does not crowd the
  // schemes that fit this person.
  const groupOf = result => (result.status === 'eligible' && schemeById(result.id).priority >= 900 ? 'also' : result.status);

  // 0: about this person's own life, 1: other help, 2: rests on something they have not spoken of.
  function nearness({ status, checks }) {
    if (status !== 'check') return 0;
    const widowed = app.profile.marital === 'widowed';
    // Under 50, a state pension still open means being widowed, single or disabled, none of which was said.
    const young = app.profile.age < 50;
    const unspoken = check => check.state === 'unknown'
      && (UNSPOKEN.includes(check.field) || UNSPOKEN.includes(check.id) || (young && check.id.startsWith('pension_')))
      && !(widowed && check.id === 'lost_earner');
    if (checks.some(unspoken)) return 2;
    return checks.some(c => (c.state === 'pass' && OWN_LIFE.includes(c.id)) || (widowed && c.id === 'lost_earner')) ? 0 : 1;
  }

  // Sorting keeps the order from the server among cards that are equally near.
  const nearestFirst = results => [...results].sort((a, b) => nearness(a) - nearness(b));

  const waitsOnWork = result => result.checks.some(c => c.state === 'unknown' && c.field === 'occupation');

  // The schemes for what was asked for: those still open to this person, or else all of that kind.
  function askedFor() {
    if (!app.need) return [];
    const kinds = NEED_SCHEMES[app.need] || [];
    const all = (app.results || []).filter(r => {
      const scheme = schemeById(r.id);
      return kinds.includes(scheme.cat) || kinds.includes(scheme.id);
    });
    const open = all.filter(r => r.status !== 'not');
    return open.length ? [...open.filter(r => r.status === 'eligible'), ...nearestFirst(open.filter(r => r.status === 'check'))] : all;
  }

  function renderSchemes() {
    const nodes = [];
    const section = (name, title, count, items, more) => h('section', { class: 'group group-' + name },
      h('h2', {}, title, h('span', { class: 'count' }, count)),
      h('ul', { class: 'tickets' }, items.map(ticket)),
      more);
    const asked = askedFor();
    if (asked.length) nodes.push(section('need', t('need_' + app.need), asked.length, asked));
    const listed = new Set(asked.map(r => r.id));
    // With nothing known, every scheme would be listed as "one more check": a very long
    // page that looks like an answer. It stays folded until asked for.
    const nothingKnown = Boolean(app.results) && Object.keys(app.profile).length === 0;
    if (nothingKnown) {
      nodes.push(h('button', {
        type: 'button',
        class: 'link-button show-all',
        'aria-expanded': String(app.showAll),
        onclick: () => {
          app.showAll = !app.showAll;
          renderSchemes();
          $('.show-all').focus();
        }
      }, t(app.showAll ? 'hide_all' : 'show_all', { n: app.results.length })));
    }
    for (const status of nothingKnown && !app.showAll ? [] : ['eligible', 'also', 'check', 'not']) {
      const found = (app.results || []).filter(r => groupOf(r) === status && !listed.has(r.id));
      let items = status === 'check' ? nearestFirst(found) : found;
      if (items.length === 0) continue;
      // Until they say what work they do, the cards that wait on it are kept apart: a widow of 62
      // need not read through school scholarships. Not worth it for one or two, or if all wait on it.
      let byWork = status === 'check' && !nothingKnown ? items.filter(waitsOnWork) : [];
      if (byWork.length > 2 && byWork.length < items.length) items = items.filter(r => !waitsOnWork(r));
      else byWork = [];
      if (status === 'not') {
        nodes.push(h('button', {
          type: 'button',
          class: 'link-button show-not',
          'aria-expanded': String(app.showNot),
          onclick: () => {
            app.showNot = !app.showNot;
            renderSchemes();
            $('.show-not').focus();
          }
        }, t(app.showNot ? 'hide_not' : 'show_not', { n: items.length })));
        if (!app.showNot) continue;
      }
      // A long "one more check" list is folded after the first few. Folding one or two is not worth a button.
      const folds = status === 'check' && items.length > CHECKS_SHOWN + 2;
      const shown = folds && !app.showCheck ? items.slice(0, CHECKS_SHOWN) : items;
      const more = folds && h('button', {
        type: 'button',
        class: 'secondary show-more',
        'aria-expanded': String(app.showCheck),
        onclick: () => {
          app.showCheck = !app.showCheck;
          renderSchemes();
          $('.show-more').focus({ preventScroll: true });
          if (!app.showCheck) $('.group-check').scrollIntoView({ block: 'start' });
        }
      }, app.showCheck ? t('show_fewer') : t('show_more', { n: items.length - shown.length }));
      nodes.push(section(status, t('group_' + status), items.length, shown, more));
      if (byWork.length === 0) continue;
      const workButton = h('button', {
        type: 'button',
        class: 'secondary show-more show-work',
        'aria-expanded': String(app.showWork),
        onclick: () => {
          app.showWork = !app.showWork;
          renderSchemes();
          $('.show-work').focus({ preventScroll: true });
          if (!app.showWork) $('.show-work').scrollIntoView({ block: 'nearest' });
        }
      }, app.showWork ? t('hide_work') : t('show_work', { n: byWork.length }));
      nodes.push(app.showWork ? section('check group-work', t('group_work'), byWork.length, byWork, workButton) : workButton);
    }
    show($('#schemes'), nodes);
  }

  // Every paper the likely schemes need, with the number of schemes that ask for it.
  function neededPapers() {
    const counts = new Map();
    for (const result of eligibleResults()) {
      for (const id of papersFor(schemeById(result.id))) counts.set(id, (counts.get(id) || 0) + 1);
    }
    return [...counts].sort((a, b) => b[1] - a[1]);
  }

  // Scheme names and papers only: nothing about the person is put in the link.
  function shareLink() {
    const lines = [
      t('print_title'),
      ...eligibleResults().map((result, i) => {
        const scheme = schemeById(result.id);
        const target = applyTarget(scheme);
        return `${i + 1}. ${pick(scheme.name)}${target ? '\n' + target.href : ''}`;
      }),
      `${t('papers_title')}: ${neededPapers().map(([id]) => pick(SS.documents[id])).join(', ')}`
    ];
    return 'https://wa.me/?text=' + encodeURIComponent(lines.join('\n'));
  }

  function tick(id, on) {
    if (on) app.ready.add(id);
    else app.ready.delete(id);
    renderPapers();
    keep();
  }

  function renderPapers() {
    const box = $('#papers');
    const papers = neededPapers();
    box.hidden = papers.length === 0;
    if (box.hidden) {
      show(box);
      return;
    }
    const done = papers.filter(([id]) => app.ready.has(id)).length;
    box.classList.toggle('all-ready', done === papers.length);
    const ring = h('div', { class: 'ring', 'aria-hidden': 'true' }, h('span', {}, `${done}/${papers.length}`));
    ring.style.setProperty('--p', Math.round((done / papers.length) * 100));
    show(box,
      h('div', { class: 'papers-head' },
        ring,
        h('div', {},
          h('h2', { id: 'papers-title' }, t('papers_title')),
          h('p', {}, done === papers.length ? t('papers_done') : t('papers_sub', { done, total: papers.length })))),
      h('ul', { class: 'papers-list' }, papers.map(([id, n]) => h('li', {}, h('label', { class: 'paper' },
        h('input', {
          type: 'checkbox',
          'data-paper': id,
          checked: app.ready.has(id),
          onchange: event => {
            tick(id, event.target.checked);
            $(`[data-paper="${id}"]`).focus();
          }
        }),
        h('span', {}, pick(SS.documents[id]), h('small', {}, n === 1 ? t('for_one') : t('for_n', { n }))))))),
      h('div', { class: 'actions' },
        h('button', { type: 'button', class: 'primary', onclick: () => window.print() }, icon('print'), t('print_list')),
        h('a', { class: 'secondary', href: shareLink(), target: '_blank', rel: 'noopener' }, icon('share'), t('share_whatsapp'))));
  }

  const today = date => new Intl.DateTimeFormat(SS.LANGS[app.lang].html, { day: 'numeric', month: 'long', year: 'numeric' }).format(date);

  function fillPrintSheet() {
    const sheet = $('#print-sheet');
    if (!app.results) {
      show(sheet);
      return;
    }
    show(sheet,
      h('h1', {}, t('print_title')),
      h('p', {}, `${today(new Date())}. ${t('pass_timing')} ${t('pass_loans')}`),
      eligibleResults().map(result => {
        const scheme = schemeById(result.id);
        const target = applyTarget(scheme);
        return h('section', {},
          h('h2', {}, `${pick(scheme.name)}: ${worth(scheme, result)}`),
          h('p', {}, `${t('d_docs')}: ${docsFor(scheme).map(id => pick(SS.documents[id])).join(', ')}`),
          h('ol', {}, pick(scheme.steps).map(step => h('li', {}, step))),
          target && h('p', { class: 'print-link' }, `${target.text}: ${target.href}`));
      }),
      h('h2', {}, t('papers_title')),
      h('ul', {}, neededPapers().map(([id]) => h('li', {}, `${app.ready.has(id) ? '☑' : '☐'} ${pick(SS.documents[id])}`))));
  }

  /* ---------- scheme details ---------- */

  // Where a wrong fact is reported: the link set in config.js, else a new GitHub issue. It
  // names the scheme and nothing else: nothing the person said ever goes into it.
  function reportHref(scheme) {
    const about = scheme ? `${scheme.name.en} (${scheme.id})` : '';
    if (SS.REPORT_LINK) return SS.REPORT_LINK.replaceAll('{scheme}', encodeURIComponent(about));
    return ISSUES + '?title=' + encodeURIComponent(scheme ? `Wrong information: ${about}` : 'Wrong information');
  }

  // An email link opens the mail app, so it needs no new tab.
  const reportTarget = () => (SS.REPORT_LINK.startsWith('mailto:') ? null : '_blank');

  const reportLink = (scheme, words = 'report_wrong') => h('a', {
    class: 'report',
    href: reportHref(scheme),
    target: reportTarget(),
    rel: 'noopener noreferrer',
    'aria-label': `${t(words)}: ${pick(scheme.name)}`
  }, t(words));

  // The page the rules were read from. One that is not yet confirmed is not called official.
  const certWarning = scheme => scheme.certExpired && h('p', { class: 'note cert-note' }, t('cert_expired'));

  const sourceLink = scheme => h('a', {
    class: 'source',
    href: scheme.sourceUrl,
    target: '_blank',
    rel: 'noopener noreferrer',
    'aria-label': `${t(scheme.official ? 'official_source' : 'd_source')}: ${pick(scheme.name)}`
  }, t(scheme.official ? 'official_source' : 'd_source'));

  // "2026-12-27" in the data, written the way this language writes it.
  function dateLabel(checked) {
    const [year, month, day] = checked.split('-').map(Number);
    return new Intl.DateTimeFormat(SS.LANGS[app.lang].html, { day: 'numeric', month: 'short', year: 'numeric' })
      .format(new Date(year, month - 1, day));
  }

  function renderDetail() {
    const scheme = schemeById(app.openId);
    const result = app.results.find(r => r.id === scheme.id);
    const [big, small] = stubText(scheme, result);
    const docs = docsFor(scheme);

    const progress = h('p', { class: 'docs-progress', role: 'status' });
    const showProgress = () => {
      progress.textContent = t('d_docs_progress', { done: docs.filter(id => app.ready.has(id)).length, total: docs.length });
    };
    showProgress();
    const stateWord = { pass: 'met', unknown: 'unknown', fail: 'unmet' };
    const target = result.status !== 'not' && applyTarget(scheme);

    show($('#detail'),
      h('div', { class: 'detail-head cat-' + scheme.cat },
        icon(scheme.cat),
        h('h2', { id: 'detail-title' }, pick(scheme.name)),
        h('div', { class: 'detail-amount' },
          h('p', {}, h('strong', {}, big), ' ', small),
          stamp(result.status)),
        scheme.payment_note && result.status !== 'not' && h('p', { class: 'pay-note' }, pick(scheme.payment_note))),
      h('button', { type: 'button', class: 'icon-button', 'aria-label': t('close'), onclick: () => $('#detail').close() }, icon('close')),
      h('div', { class: 'detail-body' },
        target && h('div', { class: 'apply-panel' }, applyLink(target, scheme, 'big'), h('p', {}, t(target.note))),
        h('section', {}, h('p', {}, pick(scheme.line)), listenButton('detail'), voiceNote('detail')),
        h('section', {},
          h('h3', {}, t('d_benefit')),
          h('ul', {}, pick(scheme.benefit).map(item => h('li', {}, item))),
          h('p', { class: 'note' }, pick(scheme.note))),
        h('section', {},
          h('h3', {}, t('d_why')),
          h('ul', { class: 'checks' }, result.checks.map(check =>
            h('li', { class: 'check-' + check.state },
              icon(check.state),
              h('span', {}, ruleText(check),
                h('span', { class: 'visually-hidden' }, ` (${t(stateWord[check.state])})`)))))),
        h('section', {},
          h('h3', {}, t('d_docs')),
          h('ul', { class: 'docs' }, docs.map(id => h('li', {}, h('label', {},
            h('input', {
              type: 'checkbox',
              checked: app.ready.has(id),
              onchange: event => {
                tick(id, event.target.checked);
                showProgress();
              }
            }),
            h('span', {}, pick(SS.documents[id])))))),
          progress),
        h('section', {},
          h('h3', { id: 'detail-steps', tabindex: '-1' }, t('d_steps')),
          h('ol', { class: 'steps' }, pick(scheme.steps).map(step => h('li', {}, step)))),
        h('div', { class: 'actions' },
          scheme.url && h('a', { class: 'primary', href: scheme.url, target: '_blank', rel: 'noopener' }, t('d_official')),
          scheme.helpline && h('a', { class: 'secondary', href: 'tel:' + scheme.helpline }, t('d_helpline', { n: scheme.helpline }))),
        h('p', { class: 'checked' },
          scheme.lastChecked ? t('d_checked', { date: dateLabel(scheme.lastChecked) }) : t('d_not_checked'), ' ',
          sourceLink(scheme),
          !scheme.official && h('strong', {}, ' ' + t('d_unofficial'))),
        certWarning(scheme),
        h('p', { class: 'report-line' }, reportLink(scheme))));
  }

  function openDetail(id, atSteps = false) {
    stopReading();
    app.openId = id;
    app.noVoice = null;
    renderDetail();
    $('#detail').showModal();
    $('#detail').scrollTop = 0;
    if (atSteps) $('#detail-steps').focus(); // focusing it also scrolls it into view
  }

  /* ---------- without internet ---------- */

  // The last answers and results of someone who has not signed in, so they can be shown when
  // the site is opened without internet. Never the words. "Start over" removes them.
  const LAST = 'schemesathi-last';
  const offline = () => !navigator.onLine || app.unreachable;

  function forgetLast() {
    try { localStorage.removeItem(LAST); } catch { /* storage may be blocked */ }
  }

  function readLast() {
    try {
      const last = JSON.parse(localStorage.getItem(LAST));
      return last?.profile && Array.isArray(last.results) ? last : null;
    } catch {
      return null;
    }
  }

  function renderOffline() {
    $('#offline-note').textContent = offline() ? t(app.results ? 'offline_last' : 'offline') : '';
  }

  // Opened without internet: put the last answers and results back on screen. Where a person can sign in,
  // they get theirs back that way instead, and a copy left unlocked from before is removed.
  async function showLast() {
    if (SS.account.available) {
      forgetLast();
      return;
    }
    const last = readLast();
    if (!last) return;
    try {
      await SS.api.catalog(); // from the copy the browser kept
    } catch {
      return;
    }
    if (!offline() || app.thread.length > 0) return; // there is internet, or they have already begun
    Object.assign(app, {
      profile: last.profile,
      skipped: last.skipped || [],
      ready: new Set(last.ready),
      results: last.results.filter(r => schemeById(r.id)),
      question: last.question,
      celebrated: true
    });
    app.thread.push({ who: 'sathi', noted: [], added: [], count: eligibleResults().length, question: app.question });
    document.body.dataset.view = 'results';
    render();
  }

  /* ---------- sign-in: details kept on this device ---------- */

  const ERRORS = { name_taken: 'err_name_taken', wrong_pin: 'err_pin', no_name: 'err_no_name', google: 'err_google' };
  // What the sheet shows besides its form: the name chosen, a note, an error, a delete to confirm.
  let sheet = {};

  // What is kept: the answers and the results they gave, never the words a person said.
  const snapshot = () => ({
    profile: app.profile, skipped: app.skipped, ready: [...app.ready], lang: app.lang,
    results: app.results, question: app.question
  });

  function keep() {
    // An empty screen (after "Start over") must not wipe what was saved.
    if (Object.keys(app.profile).length === 0) return;
    if (SS.account.current()) {
      forgetLast(); // a signed-in person's answers are kept only in their locked record
      SS.account.save(snapshot()).catch(() => {});
    } else if (app.results) {
      try { localStorage.setItem(LAST, JSON.stringify(snapshot())); } catch { /* storage may be blocked */ }
    }
  }

  function renderAccountButton() {
    const button = $('#account-button');
    const who = SS.account.current();
    button.hidden = !SS.account.available;
    button.classList.toggle('signed-in', Boolean(who));
    $('#account-name').textContent = who ? who.name : t('sign_in');
    button.setAttribute('aria-label', who ? t('account_title_in', { name: who.name }) : t('sign_in'));
  }

  // Puts saved answers back on screen and checks them against today's rules.
  async function restore(saved, welcome = true) {
    stopReading();
    cancelListening();
    app.request++;
    const lang = Object.hasOwn(SS.LANGS, saved.lang) ? saved.lang : app.lang;
    Object.assign(app, blank(), { noVoice: null, lang, skipped: saved.skipped || [], ready: new Set(saved.ready || []) });
    const profile = saved.profile;
    const said = welcome ? { who: 'welcome', name: SS.account.current().name } : null;
    await turn(said, () => SS.api.match({ profile, skipped: app.skipped }).catch(error => {
      // Without internet, show the results that were saved with the answers.
      if (!error.unreachable || !saved.results) throw error;
      return { profile, results: saved.results.filter(r => schemeById(r.id)), question: saved.question };
    }));
  }

  // The finder is for someone who has signed in: ask for that first, then carry on with what they
  // were doing. A browser that cannot keep an account could never sign in, so it is let through.
  let afterSignIn = null; // { from: 'mic' | 'ask', run } while the sheet is open for something

  function signedInFirst(from, run) {
    if (!SS.account.available || SS.account.current()) run();
    else openAccount({ from, run });
  }

  // Signed in: bring back what was saved, or start saving what is on the screen.
  async function signedIn(saved) {
    const next = afterSignIn;
    afterSignIn = null;
    renderAccountButton();
    if (saved && Object.keys(saved.profile || {}).length > 0) {
      $('#account').close();
      await restore(saved);
      next?.run();
      return;
    }
    if (next) {
      $('#account').close();
      keep();
      next.run();
      return;
    }
    sheet = { note: 'saved_now' };
    renderAccount();
    keep();
  }

  // Shows what went wrong under the form, with the cursor back where it is put right.
  function signInError(error, name) {
    sheet = { ...sheet, name, error };
    renderAccount();
    $(error === 'err_pin' ? '#account-pin' : '#account-person')?.focus();
  }

  let signingIn = false; // a second tap while the first is working must not save the name twice

  async function pinSignIn(name, pin, isNew) {
    if (signingIn) return;
    if (!name) {
      signInError('err_name_empty', name);
      return;
    }
    signingIn = true;
    try {
      if (isNew) {
        await SS.account.create(name, pin, snapshot());
        await signedIn(null);
        return;
      }
      const account = SS.account.list().find(a => a.name.toLowerCase() === name.toLowerCase());
      if (!account) throw new Error('no_name');
      await signedIn(await SS.account.signIn(account.id, pin));
    } catch (error) {
      signInError(ERRORS[error.message] || 'err_storage', name);
    } finally {
      signingIn = false;
    }
  }

  // Google's "G" in its own colours, as its branding rules ask of a button the site draws.
  function googleMark() {
    const span = h('span', { class: 'google-mark', 'aria-hidden': 'true' });
    span.innerHTML = '<svg viewBox="0 0 48 48">'
      + '<path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>'
      + '<path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>'
      + '<path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>'
      + '<path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/>'
      + '</svg>';
    return span;
  }

  function startGoogle() {
    try {
      SS.account.goToGoogle(app.lang, snapshot(), afterSignIn?.from);
    } catch {
      sheet = { error: 'err_storage' };
      renderAccount();
    }
  }

  // Back from Google's sign-in page (see account.js).
  async function finishGoogle(back) {
    const before = back.answers || {};
    if (Object.hasOwn(SS.LANGS, before.lang)) {
      app.lang = before.lang;
      render();
    }
    let saved = null;
    let error = null;
    if (back.credential) {
      try {
        ({ saved } = await SS.account.signInWithGoogle(back.credential, back.nonce, before));
      } catch (failure) {
        error = ERRORS[failure.message] || 'err_storage';
      }
    }
    renderAccountButton();
    if (saved && Object.keys(saved.profile || {}).length > 0) {
      await restore(saved);
      return;
    }
    // Nothing from an earlier visit: put the screen back as they left it, and say how it went.
    if (Object.keys(before.profile || {}).length > 0) await restore(before, false);
    const button = back.from === 'mic' ? '#hero-mic' : '#hero-query';
    // Asked for because they tapped the sun or typed a question: leave them there to carry on.
    // The microphone is not started for them, and what they typed was never kept.
    if (back.from && SS.account.current()) {
      $(button).focus();
      $('#announcer').textContent = t('account_title_in', { name: SS.account.current().name });
      return;
    }
    openAccount(back.from
      ? { from: back.from, run: back.from === 'mic' ? openListening : () => $(button).focus() }
      : null);
    sheet = error ? { error } : back.credential ? { note: 'saved_now' } : {};
    renderAccount();
  }

  // Signing out clears the screen too, for a phone that is shared.
  async function signOut() {
    SS.account.signOut();
    $('#account').close();
    renderAccountButton();
    await reset();
  }

  function deleteSaved(id) {
    const mine = SS.account.current()?.id === id;
    SS.account.remove(id);
    sheet = {};
    if (mine) signOut();
    else renderAccount();
  }

  const askDelete = id => {
    sheet = { ...sheet, confirm: id, error: null };
    renderAccount();
  };

  const confirmDelete = (id, name) => h('div', { class: 'note', role: 'alert' },
    h('p', {}, t('delete_ask', { name })),
    h('div', { class: 'actions' },
      h('button', { type: 'button', class: 'primary', onclick: () => deleteSaved(id) }, t('delete_yes')),
      h('button', { type: 'button', class: 'secondary', onclick: () => askDelete(null) }, t('cancel'))));

  function signInForm() {
    const saved = SS.account.list();
    const picked = saved.find(a => a.id === sheet.picked);
    const name = h('input', { id: 'account-person', type: 'text', required: true, maxlength: 30, autocomplete: 'off', value: sheet.name ?? (picked ? picked.name : '') });
    const pin = h('input', { id: 'account-pin', type: 'password', required: true, inputmode: 'numeric', pattern: '[0-9]{4,8}', minlength: 4, maxlength: 8, autocomplete: 'off', title: t('pin_label') });

    const google = SS.GOOGLE_CLIENT_ID && h('button', { type: 'button', class: 'google-button', onclick: startGoogle },
      googleMark(), h('span', {}, t('google_continue')));
    const googleFailed = sheet.error === 'err_google';

    // Someone who came by the sun hears here that this browser has no voice, before signing in.
    const noVoice = afterSignIn?.from === 'mic' && !SS.voice.canListen;

    return [
      afterSignIn && h('p', { class: 'note', role: 'status' }, t(noVoice ? 'sign_first_type' : 'sign_first')),
      h('p', {}, t('account_intro')),
      google,
      googleFailed && h('p', { class: 'error', role: 'alert' }, t(sheet.error)),
      h('section', {},
        h('h3', {}, t(google ? 'google_or' : 'pin_title')),
        // "Sign in" alone reads as if an account were needed already.
        saved.length === 0 && h('p', { class: 'hint' }, t('new_here')),
        saved.length > 0 && h('p', { class: 'hint' }, t('saved_here')),
        saved.length > 0 && h('div', { class: 'chips' }, saved.map(a => h('button', {
          type: 'button',
          class: 'chip',
          'aria-pressed': String(a.id === sheet.picked),
          onclick: () => {
            sheet = { picked: a.id };
            renderAccount();
            $('#account-pin').focus();
          }
        }, a.name))),
        h('form', {
          class: 'field-form',
          onsubmit: event => {
            event.preventDefault();
            // Older phones do not say which button was pressed, so with nothing saved any press saves as new.
            pinSignIn(name.value.trim(), pin.value, saved.length === 0 || event.submitter?.value === 'new');
          }
        },
          h('label', { for: 'account-person' }, t('name_label')),
          name,
          h('label', { for: 'account-pin' }, t('pin_label')),
          pin,
          h('p', { class: 'hint' }, t('pin_safer')),
          h('p', { class: 'hint' }, t('pin_hint')),
          sheet.error && !googleFailed && h('p', { class: 'error', role: 'alert' }, t(sheet.error)),
          // With no name saved on this device yet, there is nothing to sign in to: one button makes it.
          h('div', { class: 'actions' }, saved.length > 0
            ? [
              h('button', { type: 'submit', class: 'primary', value: 'in' }, t('sign_in')),
              h('button', { type: 'submit', class: 'secondary', value: 'new' }, t('pin_new'))
            ]
            : h('button', { type: 'submit', class: 'primary', value: 'new' }, t('sign_in')))),
        picked && (sheet.confirm
          ? confirmDelete(picked.id, picked.name)
          : h('p', { class: 'hint' }, t('forgot_pin'), ' ',
            h('button', { type: 'button', class: 'link-button', onclick: () => askDelete(picked.id) }, t('delete_saved')))))
    ];
  }

  function signedInPanel(who) {
    return [
      sheet.note && h('p', { class: 'note', role: 'status' }, t(sheet.note)),
      h('p', {}, t('signed_note')),
      sheet.confirm ? confirmDelete(who.id, who.name) : h('div', { class: 'actions' },
        h('button', { type: 'button', class: 'primary', onclick: signOut }, t('sign_out')),
        h('button', { type: 'button', class: 'secondary', onclick: () => askDelete(who.id) }, t('delete_saved')))
    ];
  }

  function renderAccount() {
    const who = SS.account.current();
    show($('#account'),
      h('div', { class: 'detail-head' },
        icon('person'),
        h('h2', { id: 'account-title' }, who ? t('account_title_in', { name: who.name }) : t('sign_in'))),
      h('button', { type: 'button', class: 'icon-button', 'aria-label': t('close'), onclick: () => $('#account').close() }, icon('close')),
      h('div', { class: 'detail-body' }, who ? signedInPanel(who) : signInForm()));
  }

  // next is what to carry on with after signing in, when something asked for it.
  function openAccount(next = null) {
    stopReading();
    afterSignIn = next;
    sheet = {};
    renderAccount();
    $('#account').showModal();
    $('#account').scrollTop = 0;
  }

  /* ---------- start ---------- */

  function render() {
    renderStatic();
    renderTrust();
    renderPersonas();
    renderProfile();
    renderThread();
    renderStatement();
    renderSchemes();
    renderPapers();
    renderOffline();
  }

  function setLanguage(lang) {
    app.lang = lang;
    try { localStorage.setItem('schemesathi-lang', lang); } catch { /* storage may be blocked */ }
    stopReading();
    cancelListening();
    app.noVoice = null;
    $('#announcer').textContent = ''; // what was announced is in the old language
    render();
    keep();
  }

  // The furrows of the two fields, all running to the point where the sun rises.
  function drawFields() {
    const furrows = (first, gap, width) => Array.from({ length: 20 }, (_, i) => {
      const x = first + i * gap;
      return `M720 248L${x} 420H${x + width}Z`;
    }).join('');
    $('#furrows-green').setAttribute('d', furrows(850, 92, 46));
    $('#furrows-gold').setAttribute('d', furrows(530, -118, 60));
  }

  function start() {
    app.lang = SS.firstLanguage();

    drawFields();
    $('#listen-mic').innerHTML = $('#hero-mic').innerHTML;

    const languages = Object.entries(SS.LANGS);
    $('#lang-select').replaceChildren(...languages.map(([code, { name }]) => h('option', { value: code, lang: code }, name)));
    $('#orbit').replaceChildren(...languages.map(([code, { name }]) =>
      h('button', { type: 'button', lang: code, 'data-lang': code, onclick: () => setLanguage(code) }, name)));
    $('#lang-select').addEventListener('change', event => setLanguage(event.target.value));

    $$('[data-mic]').forEach(button => button.addEventListener('click', () => signedInFirst('mic', openListening)));
    document.addEventListener('click', () => SS.voice.prime(), { capture: true });
    $$('form[data-ask]').forEach(form => form.addEventListener('submit', event => {
      event.preventDefault();
      const input = form.querySelector('[data-query]');
      const text = input.value;
      if (!text.trim()) {
        input.value = '';
        input.focus();
        return;
      }
      // The words stay in the box until they are sent, so closing the sign-in sheet loses nothing.
      signedInFirst('ask', () => {
        input.value = '';
        submitText(text, false);
      });
    }));
    // Ask starts switched off in the page: a tap before this script arrived would reload it and lose the words.
    $$('form[data-ask] [type="submit"]').forEach(button => { button.disabled = false; });
    $('#home').addEventListener('click', reset);
    $('#reset').addEventListener('click', reset);
    $('#speak-toggle').addEventListener('click', () => {
      app.speak = !app.speak;
      if (!app.speak) stopReading();
      renderStatic();
    });
    const listen = $('#listen');
    listen.addEventListener('close', cancelListening);
    $('#listen-mic').addEventListener('click', () => (app.listening ? app.listening.stop() : openListening()));
    $('#listen-retry').addEventListener('click', openListening);
    $('#listen-copy').addEventListener('click', copyAddress);
    $('#listen-close').addEventListener('click', () => listen.close());
    $('#listen-type').addEventListener('click', () => {
      listen.close();
      $(document.body.dataset.view === 'start' ? '#hero-query' : '#dock-query').focus();
    });

    const dialog = $('#detail');
    dialog.addEventListener('close', () => {
      app.openId = null;
      stopReading();
    });
    // A click on the dimmed area beside the sheet closes it.
    dialog.addEventListener('click', event => {
      if (event.target === dialog && event.clientX < dialog.getBoundingClientRect().left) dialog.close();
    });

    $('#account-button').addEventListener('click', () => openAccount());
    const account = $('#account');
    account.addEventListener('close', () => { afterSignIn = null; });
    account.addEventListener('click', event => {
      if (event.target === account && event.clientX < account.getBoundingClientRect().left) account.close();
    });

    window.addEventListener('beforeprint', fillPrintSheet);
    SS.api.heard = reached => {
      app.unreachable = !reached;
      renderOffline();
    };
    window.addEventListener('offline', renderOffline);
    window.addEventListener('online', () => SS.api.heard(true));
    // Keeps a copy of the site for opening without internet. A browser that cannot goes without.
    window.addEventListener('load', () => navigator.serviceWorker?.register('sw.js').catch(() => {}));
    // When the microphone is switched on in the browser's settings, say so at once.
    navigator.permissions?.query({ name: 'microphone' }).then(status => { status.onchange = showVoiceStatus; }, () => {});
    render();
    // Loaded early; the first question tries again if this failed.
    SS.api.catalog().then(renderTrust, () => {});
    // Back from Google, or a link straight to sign-in (.../#signin).
    const back = SS.account.available && SS.account.googleReturn();
    if (back) finishGoogle(back);
    else {
      if (location.hash === '#signin' && SS.account.available) openAccount();
      showLast(); // only does something without internet
    }
  }

  start();
})();
