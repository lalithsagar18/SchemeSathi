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

  // Where "Report wrong information" goes. Set it to a link that needs no account, writing
  // {scheme} where the scheme's name should be filled in:
  //   Google Form  https://docs.google.com/forms/d/e/FORM_ID/viewform?usp=pp_url&entry.NUMBER={scheme}
  //   Email        mailto:NAME@example.com?subject=Wrong%20information%3A%20{scheme}
  //   WhatsApp     https://wa.me/NUMBER_WITH_COUNTRY_CODE?text=Wrong%20information%3A%20{scheme}
  // An address or number written here is public. While this is empty the link opens a GitHub
  // issue, which needs a GitHub account. Change privacy.html and the README along with it.
  SS.REPORT_LINK = 'https://docs.google.com/forms/d/e/1FAIpQLScSpnhZgSYeJJljYZ8Ea0pK8HrYp1gvIdwk3ivho2-1Thko7Q/viewform?usp=pp_url&entry.2008133638={scheme}';
})();
