// A minimal Chrome DevTools Protocol client over the global WebSocket (no dependencies). The endpoint is an Android web
// view's devtools socket forwarded by adb.
export const sleep = (t) => new Promise((r) => setTimeout(r, t));

export async function connect(httpBase) {
  let target;
  for (let i = 0; i < 100 && !target; i++) {
    try { target = (await (await fetch(`${httpBase}/json`)).json()).find((t) => t.type === "page"); } catch { /* not up yet */ }
    if (!target) await sleep(300);
  }
  if (!target) throw new Error(`no devtools page at ${httpBase}`);
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error("devtools websocket failed")); });
  let id = 0;
  const pending = new Map();
  const events = [];
  ws.onmessage = (m) => {
    const x = JSON.parse(m.data);
    if (x.id && pending.has(x.id)) { pending.get(x.id).ok(x); pending.delete(x.id); }
    else if (x.method) events.push(x);
  };
  // the page gone with its app: what waits for an answer fails (left waiting, node ended with no result and no reason)
  let gone = false;
  const lost = () => new Error("the page closed its devtools connection (the app was left, or its page crashed)");
  ws.onclose = () => { gone = true; for (const p of pending.values()) p.no(lost()); pending.clear(); };
  const send = (method, params = {}) => new Promise((ok, no) => {
    if (gone) { no(lost()); return; }
    pending.set(++id, { ok, no });
    ws.send(JSON.stringify({ id, method, params }));
  });
  const cdp = {
    url: target.url, events, send,
    /** Evaluate in the page; awaits promises; throws the page's exception text. */
    async ev(expression) {
      const r = (await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result;
      if (r?.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? JSON.stringify(r.exceptionDetails));
      return r?.result?.value;
    },
    /** Poll an expression until truthy (a page that is reloading counts as not yet). */
    async waitFor(expression, what, ms = 60_000) {
      const t0 = Date.now();
      for (;;) {
        try { const v = await cdp.ev(expression); if (v) return v; } catch { /* reloading */ }
        if (Date.now() - t0 > ms) throw new Error(`timed out (${ms} ms) waiting for ${what}`);
        await sleep(250);
      }
    },
    async screenshot() { return Buffer.from((await send("Page.captureScreenshot", { format: "png" })).result.data, "base64"); },
    close() { try { ws.close(); } catch { /* closed */ } },
  };
  await send("Runtime.enable");
  await send("Page.enable");
  return cdp;
}
