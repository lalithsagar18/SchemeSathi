/* Talks to the backend (backend/web.py):

     catalog()                                 -> fills SS.schemes, SS.states, SS.documents, SS.places,
                                                  SS.getting, SS.conditions, SS.CHECKED_ON
     ask({ text, profile, pending, skipped })  -> { profile, results, question }
     match({ profile, skipped })               -> { profile, results, question } */
(function () {
  'use strict';
  const SS = (window.SS = window.SS || {});

  async function request(path, body) {
    let response;
    try {
      response = await fetch(path, {
        method: body ? 'POST' : 'GET',
        headers: body ? { 'Content-Type': 'application/json' } : undefined,
        body: body ? JSON.stringify(body) : undefined,
        signal: AbortSignal.timeout(20000)
      });
    } catch (error) {
      // A TypeError from fetch means the network or the server could not be reached.
      if (error.name === 'TypeError') {
        error.unreachable = true;
        SS.api.heard(false);
      }
      throw error;
    }
    // sw.js marks an answer it took from the kept copy because the network failed.
    SS.api.heard(!response.headers.has('X-Offline'));
    if (!response.ok) {
      const error = new Error(`${path} answered ${response.status}`);
      error.tooMany = response.status === 429;
      throw error;
    }
    return response.json();
  }

  let catalog = null;

  SS.api = {
    // app.js replaces this to hear whether each request reached the server.
    heard() {},
    // Loaded once, and tried again after a failure.
    catalog() {
      catalog ??= request('/api/schemes').then(
        data => {
          Object.assign(SS, {
            schemes: data.schemes,
            states: data.states,
            documents: data.documents,
            places: data.places,
            getting: data.getting,
            conditions: data.conditions,
            CHECKED_ON: data.checked_on
          });
        },
        error => {
          catalog = null;
          throw error;
        }
      );
      return catalog;
    },
    ask: body => request('/api/ask', body),
    match: body => request('/api/match', body)
  };
})();
