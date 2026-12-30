/* Sign-in that keeps a person's answers on their own phone or browser.

   Nothing here is sent to SchemeSathi's server. What is saved is the answers (work, age,
   state and the like), never the words a person typed or said. It is encrypted with a key
   made from their PIN or, for a Google sign-in, from their Google account's id, which is
   not stored. A PIN of 4 to 8 digits keeps others from opening the details in the app,
   but a short one would not stop someone who takes the phone and knows computers, so
   nothing secret belongs here. */
(function () {
  'use strict';
  const SS = (window.SS = window.SS || {});
  const STORE = 'schemesathi-accounts';
  const GOOGLE_PAGE = 'https://accounts.google.com/o/oauth2/v2/auth';
  const ASKED = 'schemesathi-google'; // in this tab only, while the person is on Google's page
  const subtle = window.crypto?.subtle;
  const encoder = new TextEncoder();

  const toBase64 = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes)));
  const fromBase64 = text => Uint8Array.from(atob(text), c => c.charCodeAt(0));
  const toHex = bytes => Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, '0')).join('');

  let session = null; // { id, name, kind, key } of whoever is signed in: gone when the page closes
  let writing = Promise.resolve();

  function read() {
    try { return JSON.parse(localStorage.getItem(STORE)) || {}; } catch { return {}; }
  }

  const write = accounts => localStorage.setItem(STORE, JSON.stringify(accounts));

  function storageWorks() {
    try { localStorage.getItem(STORE); return true; } catch { return false; }
  }

  async function keyFrom(secret, salt) {
    const base = await subtle.importKey('raw', encoder.encode(secret), 'PBKDF2', false, ['deriveKey']);
    return subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations: 310000 }, base,
      { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
  }

  async function seal(key, details) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const data = await subtle.encrypt({ name: 'AES-GCM', iv }, key, encoder.encode(JSON.stringify(details)));
    return { iv: toBase64(iv), data: toBase64(data) };
  }

  async function unseal(key, { iv, data }) {
    const bytes = await subtle.decrypt({ name: 'AES-GCM', iv: fromBase64(iv) }, key, fromBase64(data));
    return JSON.parse(new TextDecoder().decode(bytes));
  }

  // Makes a new saved record and signs in to it.
  async function begin(id, name, kind, secret, details) {
    const salt = crypto.getRandomValues(new Uint8Array(16));
    const key = await keyFrom(secret, salt);
    const sealed = await seal(key, details);
    write({ ...read(), [id]: { kind, name, salt: toBase64(salt), ...sealed } });
    session = { id, name, kind, key };
  }

  // Signs in to a saved record and returns the details in it.
  async function signIn(id, secret) {
    const account = read()[id];
    if (!account) throw new Error('no_name');
    const key = await keyFrom(secret, fromBase64(account.salt));
    let details;
    try {
      details = await unseal(key, account);
    } catch {
      throw new Error('wrong_pin');
    }
    session = { id, name: account.name, kind: account.kind, key };
    return details;
  }

  // The people who saved with a PIN on this device.
  const list = () => Object.entries(read())
    .filter(([, account]) => account.kind === 'pin')
    .map(([id, { name }]) => ({ id, name }));

  async function create(name, pin, details) {
    if (list().some(a => a.name.toLowerCase() === name.toLowerCase())) throw new Error('name_taken');
    await begin('p-' + toHex(crypto.getRandomValues(new Uint8Array(8))), name, 'pin', pin, details);
  }

  const random = () => toHex(crypto.getRandomValues(new Uint8Array(16)));

  // Goes to Google's own sign-in page. No script from Google runs on this site. The answers
  // on the screen wait in this tab until the person is back; Google is not sent them.
  // from says what asked for the sign-in ('mic' or 'ask'), never what was said or typed.
  function goToGoogle(lang, answers, from) {
    const asked = { state: random(), nonce: random(), answers, from };
    sessionStorage.setItem(ASKED, JSON.stringify(asked));
    const url = new URL(GOOGLE_PAGE);
    url.search = new URLSearchParams({
      client_id: SS.GOOGLE_CLIENT_ID,
      // This site's own address, which must be listed exactly for the client ID.
      redirect_uri: new URL('./', location.href).href,
      response_type: 'id_token',
      scope: 'openid profile', // a name, not the email address
      state: asked.state,
      nonce: asked.nonce,
      prompt: 'select_account', // a phone may be shared: always ask which account
      hl: lang
    });
    location.assign(url.href);
  }

  // Google answers after the "#" in our own address. Read that once and take it out of the
  // address bar. Null unless it answers something this tab asked.
  function googleReturn() {
    const reply = new URLSearchParams(location.hash.slice(1));
    if (!reply.has('id_token') && !reply.has('error')) return null;
    history.replaceState(null, '', location.pathname + location.search);
    let asked = null;
    try {
      asked = JSON.parse(sessionStorage.getItem(ASKED));
      sessionStorage.removeItem(ASKED);
    } catch { /* storage may be blocked */ }
    if (!asked || reply.get('state') !== asked.state) return null;
    // No token means they turned back on Google's page.
    return { answers: asked.answers, from: asked.from, nonce: asked.nonce, credential: reply.get('id_token') };
  }

  // What Google says about the person. The signature is not checked: the token only chooses
  // which record on this device to open, and it is never sent anywhere.
  function claims(credential, nonce) {
    const part = String(credential).split('.')[1] || '';
    const text = atob(part.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(part.length / 4) * 4, '='));
    const found = JSON.parse(new TextDecoder().decode(Uint8Array.from(text, c => c.charCodeAt(0))));
    const ours = found.aud === SS.GOOGLE_CLIENT_ID && /^(https:\/\/)?accounts\.google\.com$/.test(found.iss);
    if (!ours || found.nonce !== nonce || !found.sub || !(found.exp * 1000 > Date.now())) throw new Error('google');
    return found;
  }

  // Signs in with Google. Returns the first name, and what was saved before (null the first time).
  async function signInWithGoogle(credential, nonce, details) {
    const person = claims(credential, nonce);
    const hash = await subtle.digest('SHA-256', encoder.encode('schemesathi:' + person.sub));
    const id = 'g-' + toHex(hash).slice(0, 32);
    if (read()[id]) {
      const saved = await signIn(id, person.sub);
      return { name: session.name, saved };
    }
    const name = String(person.given_name || person.name || 'Google').slice(0, 30);
    await begin(id, name, 'google', person.sub, details);
    return { name, saved: null };
  }

  // Saves for whoever is signed in. Writes happen one at a time, so the newest one wins.
  function save(details) {
    const who = session;
    if (!who) return Promise.resolve();
    writing = writing.catch(() => {}).then(async () => {
      const sealed = await seal(who.key, details);
      const accounts = read();
      if (!accounts[who.id]) return; // deleted meanwhile: do not bring it back
      write({ ...accounts, [who.id]: { ...accounts[who.id], ...sealed } });
    });
    return writing;
  }

  function remove(id) {
    const accounts = read();
    delete accounts[id];
    write(accounts);
    if (session?.id === id) session = null;
  }

  function signOut() {
    session = null;
  }

  SS.account = {
    available: Boolean(subtle) && storageWorks(),
    current: () => session && { id: session.id, name: session.name, kind: session.kind },
    list,
    create,
    signIn,
    goToGoogle,
    googleReturn,
    signInWithGoogle,
    save,
    signOut,
    remove
  };
})();
