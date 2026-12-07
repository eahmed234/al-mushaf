// Redact the user-name segment of a macOS home path: /Users/<name>/... (also JSON-escaped, \/Users\/<name>\/...) becomes
// /Users/<user>/... . The harness runs every line it shows or exports through this, because the Filesystem plugin's
// file URIs on a Mac simulator hold the Mac user's name and the reports are committed to a public repo.
// A classic script (the page loads it before harness.js); test/redact.test.mjs imports it and reads globalThis.spikeRedact.
// scripts/redact.sed does the same for the files simulator.sh collects; the test checks the two agree.
(function () {
  "use strict";
  function redact(text) {
    return String(text).replace(/(\/Users\/|\\\/Users\\\/)[^\/\\"\s]+/g, "$1<user>");
  }
  globalThis.spikeRedact = redact;
})();
