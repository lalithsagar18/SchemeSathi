/* Talks to the backend (backend/web.py):

     catalog()                                 -> fills SS.schemes, SS.states, SS.documents, SS.CHECKED_ON
     ask({ text, profile, pending, skipped })  -> { profile, results, question }
     match({ profile, skipped })               -> { profile, results, question } */
(function () {
  'use strict';
  const SS = (window.SS = window.SS || {});

  async function request(path, body) {
    const response = await fetch(path, {
      method: body ? 'POST' : 'GET',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(20000)
    });
    if (!response.ok) {
      const error = new Error(`${path} answered ${response.status}`);
      error.tooMany = response.status === 429;
      throw error;
    }
    return response.json();
  }

  let catalog = null;

  SS.api = {
    // Loaded once, and tried again after a failure.
    catalog() {
      catalog ??= request('api/schemes').then(
        data => {
          Object.assign(SS, {
            schemes: data.schemes,
            states: data.states,
            documents: data.documents,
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
    ask: body => request('api/ask', body),
    match: body => request('api/match', body)
  };
})();
