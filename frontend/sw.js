/* Lets the site open without internet.

   Everything is asked from the network first, so a new version of the site is used as soon as
   there is one. What came back is kept, and is used only when the network cannot be reached.
   Only the site's own files and the scheme list are kept: questions are POSTed, so nothing a
   person types or says is stored here. */
'use strict';

// Change the number when FILES loses a name, so that old copies are thrown away.
const CACHE = 'schemesathi-v1';

// What the site needs to open. The other scripts' fonts are kept when a page first uses them.
const FILES = [
  './',
  'css/fonts.css',
  'css/styles.css',
  'js/i18n.js',
  'js/config.js',
  'js/ui.js',
  'js/account.js',
  'js/api.js',
  'js/voice.js',
  'js/app.js',
  'js/pages.js',
  'js/lost.js',
  'schemes/index.html',
  'privacy.html',
  '404.html',
  'favicon.svg',
  'manifest.webmanifest',
  'fonts/anek-latin-latin.woff2',
  'fonts/anek-latin-latin-ext.woff2',
  'api/schemes'
];
const KEPT = new Set(FILES.map(file => new URL(file, self.location).pathname));
const FONTS = new URL('fonts/', self.location).pathname;
// A scheme's own page is kept once it has been opened.
const SCHEME_PAGES = new URL('schemes/', self.location).pathname;
// The browser may keep the scheme list for a few minutes by itself. It is checked with the server
// all the same: that is how the page learns that a connection which looks alive is not.
const SCHEMES = new URL('api/schemes', self.location).pathname;

self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', event => {
  event.waitUntil(caches.keys()
    .then(names => Promise.all(names.filter(name => name !== CACHE).map(name => caches.delete(name))))
    .then(() => self.clients.claim()));
});

async function networkFirst(request, address) {
  // "/schemes/" and "/schemes/index.html" are one page.
  const path = address === SCHEME_PAGES ? SCHEME_PAGES + 'index.html' : address;
  const cache = await caches.open(CACHE);
  try {
    const response = await fetch(request, path === SCHEMES ? { cache: 'no-cache' } : undefined);
    // Kept by path alone, so that "?lang=te" opens the same page without internet.
    if (response.status === 200 && !response.redirected && (KEPT.has(path) || path.startsWith(FONTS) || path.startsWith(SCHEME_PAGES))) {
      await cache.put(path, response.clone()).catch(() => {}); // a full disk must not break the page
    }
    return response;
  } catch (error) {
    const kept = await cache.match(path, { ignoreVary: true })
      || (request.mode === 'navigate' && await cache.match('./', { ignoreVary: true }));
    if (!kept) throw error;
    // Says that this came from the copy because the network could not be reached.
    const headers = new Headers(kept.headers);
    headers.set('X-Offline', '1');
    return new Response(kept.body, { status: kept.status, statusText: kept.statusText, headers });
  }
}

self.addEventListener('fetch', event => {
  const { request } = event;
  const url = new URL(request.url);
  // Recordings are left to the browser, which asks for them in pieces and keeps them itself.
  if (request.method !== 'GET' || url.origin !== self.location.origin || url.pathname.includes('/audio/')) return;
  event.respondWith(networkFirst(request, url.pathname));
});
