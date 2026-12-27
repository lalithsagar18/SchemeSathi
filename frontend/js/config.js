/* Settings for this copy of the site. Nothing here is secret. */
(function () {
  'use strict';
  const SS = (window.SS = window.SS || {});

  // The Google OAuth client ID behind "Continue with Google". Make it in the Google Cloud
  // console: Google Auth Platform > Clients > Create client > Web application, and add this
  // site's address, with the slash at the end, under "Authorized redirect URIs". The ID is
  // public; the client secret is not needed and must not be put here. While this is empty,
  // only the name and PIN sign-in shows.
  SS.GOOGLE_CLIENT_ID = '932414171186-7q51nkfldirhl94geog19p59u18qhapq.apps.googleusercontent.com';
})();
