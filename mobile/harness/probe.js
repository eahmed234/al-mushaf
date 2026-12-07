// Spike probe: the mirror step adds this to the mirrored index.html, before the demo's module script. It changes
// nothing the demo does. It records what the spike harness reads:
//   window.__spike.log        errors, unhandled rejections, console.error / console.warn, the demo's #error text
//   window.__spike.draws      one entry per page the demo draws (the demo sets window.__last after each draw)
//   window.__spike.firstDrawAt  ms from this document's start to the first page drawn
// and fires "spike:drawn" / "spike:error" events on window.
(function () {
  "use strict";
  var spike = { log: [], draws: [], firstDrawAt: null };
  window.__spike = spike;
  function push(kind, msg) {
    spike.log.push({ t: Math.round(performance.now()), kind: kind, msg: String(msg).slice(0, 4000) });
  }
  addEventListener("error", function (e) {
    var t = e.target;
    if (t && t !== window && (t.src || t.href)) push("resource error", (t.tagName || "") + " " + (t.src || t.href));
    else push("error", (e.message || "") + (e.filename ? " @ " + e.filename + ":" + e.lineno + ":" + e.colno : "") +
      (e.error && e.error.stack ? "\n" + e.error.stack : ""));
  }, true);
  addEventListener("unhandledrejection", function (e) {
    var r = e.reason;
    push("unhandledrejection", r && (r.stack || r.message) || r);
  });
  ["error", "warn"].forEach(function (k) {
    var orig = console[k];
    console[k] = function () {
      push("console." + k, Array.prototype.map.call(arguments, String).join(" "));
      return orig.apply(console, arguments);
    };
  });
  // the demo ends every successful draw with `window.__last = {layout, paint, coldStart, toggle, changed, refusal, warnings}`
  var last;
  Object.defineProperty(window, "__last", {
    configurable: true,
    get: function () { return last; },
    set: function (v) {
      last = v;
      var t = performance.now();
      if (spike.firstDrawAt === null) spike.firstDrawAt = t;
      spike.draws.push({ t: t, layout: v && v.layout, paint: v && v.paint, warnings: v && v.warnings ? v.warnings.length : 0 });
      dispatchEvent(new CustomEvent("spike:drawn", { detail: { t: t } }));
    },
  });
  // the demo catches a failed draw and writes it into #error
  document.addEventListener("DOMContentLoaded", function () {
    var el = document.getElementById("error");
    if (!el) return;
    new MutationObserver(function () {
      if (el.textContent) {
        push("demo #error", el.textContent);
        dispatchEvent(new CustomEvent("spike:error", { detail: el.textContent }));
      }
    }).observe(el, { childList: true, characterData: true, subtree: true });
  });
})();
