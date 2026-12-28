// The farsh editor's page (tools/editor.py serves it and its API). No build step, no dependencies.
"use strict";

const $ = (sel, el = document) => el.querySelector(sel);
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "html") el.innerHTML = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(Infinity)) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : String(kid));
  return el;
}
const api = {
  get: async (p) => { const r = await fetch(p); return r.json(); },
  post: async (p, body) => {
    const r = await fetch(p, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    return r.json();
  },
};
function toast(msg, ms = 3500) {
  const t = $("#toast");
  t.textContent = msg; t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => (t.hidden = true), ms);
}
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

// Arabic search: no marks, one alif, one yāʾ
const fold = (s) => (s || "").replace(/[ؐ-ًؚ-ٰٟۖ-ࣰۭ-ࣿـ]/g, "")
  .replace(/[ٱأإآ]/g, "ا").replace(/ى/g, "ي");

const S = { names: null, marks: [], suras: [], n: null, data: null, slot: null, row: null, ayah: null, kf: {},
            form: null, page: null, filter: "", lastInput: null };

// --- names --------------------------------------------------------------------------------------------------------
const AR = (r) => S.names.rawi_ar[r] || r;
// a statement's readers in order: the twenty, then the readings beside them, which the form shows and does not change
const inOrder = (rs) => [...S.names.ruwat.filter((x) => rs.includes(x)), ...rs.filter((x) => !S.names.ruwat.includes(x))];
function readerChips(readers, khulf = [], { max = 99 } = {}) {
  const left = new Set(readers), out = [];
  for (const [q, two] of Object.entries(S.names.qari)) {
    if (two.every((r) => left.has(r)) && !two.some((r) => khulf.includes(r))) {
      out.push(h("span", { class: "chip q", title: two.map(AR).join("، ") }, S.names.qari_ar[q]));
      two.forEach((r) => left.delete(r));
    }
  }
  for (const r of inOrder(readers)) if (left.has(r)) out.push(h("span", { class: "chip" }, AR(r), khulf.includes(r) ? h("sup", {}, "بخلف") : null));
  return h("div", { class: "chips" }, out.slice(0, max), out.length > max ? h("span", { class: "chip" }, `+${out.length - max}`) : null);
}
function parseCite(c) { const m = /(wafi|idah|budur) (\d+)/.exec(c || ""); return m ? { book: m[1], n: +m[2] } : null; }
function citeButton(c) {
  const p = parseCite(c);
  return p ? h("button", { class: "cite", onclick: () => showPage(p.book, p.n), title: "show the page" }, c) : h("span", { class: "small muted" }, c || "");
}

// --- start ----------------------------------------------------------------------------------------------------------
async function start() {
  const d = await api.get("/api/suras");
  S.names = d.names; S.marks = d.marks; S.suras = d.suras;
  renderSuras();
  const [n, slot] = parseHash();
  await loadSura(n || (S.suras[0] && S.suras[0].n), slot);
  $("#sura").addEventListener("change", (e) => loadSura(+e.target.value));
  $("#find").addEventListener("input", (e) => { S.filter = e.target.value; renderList(); });
  $("#find").addEventListener("keydown", (e) => { if (e.key === "Enter") goTo(e.target.value); });
  $("#check").addEventListener("click", () => runCheck());
  $("#drawer-close").addEventListener("click", () => ($("#drawer").hidden = true));
  document.addEventListener("keydown", keys);
  window.addEventListener("hashchange", () => { const [n2, s2] = parseHash(); if (s2 && s2 !== S.slot) goTo(s2); else if (n2 && n2 !== S.n) loadSura(n2); });
}
function parseHash() {
  const m = /^#(\d+)(?::(\d+):(\d+))?/.exec(location.hash);
  return m ? [+m[1], m[2] ? `${m[1]}:${m[2]}:${m[3]}` : null] : [null, null];
}
function keys(e) {
  if (e.target.closest("input, textarea, select")) { if (e.key === "Escape") e.target.blur(); return; }
  if (e.key === "/") { e.preventDefault(); $("#find").focus(); $("#find").select(); }
  else if (e.key === "ArrowDown" || e.key === "j") { e.preventDefault(); step(1); }
  else if (e.key === "ArrowUp" || e.key === "k") { e.preventDefault(); step(-1); }
  else if (e.key === "Escape") { if (!$("#drawer").hidden) $("#drawer").hidden = true; else if (S.form) closeForm(); }
}
function visibleRows() {
  const q = fold(S.filter.trim());
  if (!q || /^\d/.test(q)) return S.data.rows;
  return S.data.rows.filter((r) => fold(r.hafs).includes(q));
}
function step(d) {
  const rows = visibleRows(), i = rows.findIndex((r) => r.slot === S.slot);
  const next = rows[Math.max(0, Math.min(rows.length - 1, i + d))];
  if (next) select(next.slot);
}

// --- sūrahs and the list ----------------------------------------------------------------------------------------------
function renderSuras() {
  const sel = $("#sura");
  sel.replaceChildren(...S.suras.map((s) => h("option", { value: s.n },
    `${s.n}. ${s.en}${s.changed ? ` (${s.changed} changed)` : ""} · ${s.ar}`)));
  if (S.n) sel.value = S.n;
  const now = S.suras.filter((s) => s.changed);
  $("#changed").hidden = !now.length;
  $("#changed").textContent = now.length ? `${now.reduce((a, s) => a + s.changed, 0)} place(s) changed since the last commit: sūrah ${now.map((s) => s.n).join(", ")}` : "";
  const bad = S.suras.filter((s) => s.problem);
  if (bad.length) toast(bad.map((s) => `Sūrah ${s.n}: ${s.problem}`).join(" · "), 8000);
}
async function refreshSuras() { S.suras = (await api.get("/api/suras")).suras; renderSuras(); }

async function loadSura(n, slot) {
  if (!n) return;
  S.n = n; S.form = null;
  $("#sura").value = n;
  $("#list").replaceChildren(h("div", { class: "empty" }, h("span", { class: "spin" }), " loading…"));
  const d = await api.get(`/api/sura?n=${n}`);
  if (d.error) { $("#list").replaceChildren(h("div", { class: "empty" }, d.error)); return; }
  S.data = d;
  renderSuras();
  renderList();
  const first = slot && S.data.rows.some((r) => r.slot === slot) ? slot : (S.data.rows[0] || {}).slot;
  if (slot && first !== slot) await openSlot(slot); else if (first) select(first);
  else $("#place").replaceChildren(h("p", { class: "empty-state" }, "No farsh places in this sūrah."));
  loadKfgqpc(n);
}
function renderList() {
  const rows = visibleRows();
  const kf = S.kf[S.n] && S.kf[S.n].verdicts;
  $("#list").replaceChildren(...rows.map((r) => {
    const differ = kf && Object.values(kf[r.slot] || {}).some((v) => v[0] === "differ");
    const dot = r.changed ? "edited" : null;
    return h("div", { class: `row${r.slot === S.slot ? " on" : ""}`, "data-slot": r.slot, onclick: () => select(r.slot),
                      title: [r.changed && "changed since the last commit", differ && "KFGQPC differs"].filter(Boolean).join("; ") },
      h("span", { class: "slot" }, r.slot), h("span", { class: "w" }, r.hafs),
      differ ? h("span", { class: "dot kf" }) : null, dot ? h("span", { class: `dot ${dot}` }) : null);
  }));
  if (!rows.length) $("#list").append(h("div", { class: "empty" }, "Nothing matches. Enter a slot (9:19:2) to go to any word."));
  const on = $("#list .row.on");
  if (on) on.scrollIntoView({ block: "nearest" });
}
async function goTo(q) {
  q = q.trim();
  const m = /^(\d+):(\d+):(\d+)$/.exec(q);
  if (!m) { const rows = visibleRows(); if (rows[0]) select(rows[0].slot); return; }
  if (+m[1] !== S.n) {
    if (!S.suras.some((s) => s.n === +m[1])) { toast(`There is no sūrah ${m[1]}`); return; }
    await loadSura(+m[1], q);
  } else if (S.data.rows.some((r) => r.slot === q)) select(q);
  else await openSlot(q);
}
async function openSlot(s) {  // any word, farsh place or not
  const d = await api.get(`/api/slot?s=${encodeURIComponent(s)}`);
  if (d.error) { toast(d.error); return; }
  S.data.ayat[s.split(":").slice(0, 2).join(":")] = d.ayah;
  select(s, d.row);
}

// --- a place ------------------------------------------------------------------------------------------------------------
function select(slot, row) {
  S.slot = slot; S.form = null;
  S.row = row || S.data.rows.find((r) => r.slot === slot);
  history.replaceState(null, "", `#${slot}`);
  renderList();
  renderPlace();
  const c = firstCite(S.row);
  if (c) showPage(c.book, c.n); else renderPages();
}
function firstCite(row) {
  for (const e of row.entries) for (const o of e.options) { const p = parseCite(o.cite); if (p) return p; }
  return null;
}
function cites(row) {
  const out = [];
  const add = (c) => { const p = parseCite(c); if (p && !out.some((x) => x.book === p.book && x.n === p.n)) out.push(p); };
  row.entries.forEach((e) => e.options.forEach((o) => add(o.cite)));
  if (S.form && S.form.options) S.form.options.forEach((o) => add(o.cite));
  return out;
}

function renderPlace() {
  const r = S.row, el = $("#place");
  if (!r) { el.replaceChildren(); return; }
  const a = r.slot.split(":").slice(0, 2).join(":");
  const farsh = new Set(S.data.rows.map((x) => x.slot));
  const ayah = (S.data.ayat[a] || []).map(([w, t]) => h("span", {
    class: `${w === r.slot ? "here" : ""} ${farsh.has(w) && w !== r.slot ? "farsh" : ""}`, title: w,
    onclick: () => (farsh.has(w) ? select(w) : openSlot(w)) }, t, " "));
  const status = [];
  if (r.changed) status.push(h("span", { class: "badge edited" }, "changed since the last commit"));
  if (!r.entries.length) status.push(h("span", { class: "badge" }, "not a farsh place"));

  const parts = [
    h("div", { class: "head" }, h("span", { class: "slotid" }, `${r.slot} · ${S.data.ar || ""} ${S.data.en || ""}`), ...status),
    h("p", { class: "word" }, r.hafs),
    h("div", { class: "ayah" }, ayah),
  ];
  if (r.entries.length) {
    parts.push(h("h3", {}, "What the books say: the statements (data/farsh_books)"));
    for (const e of r.entries) {
      parts.push(h("div", { class: "card" }, h("table", { class: "t" }, e.options.map((o) => h("tr", {},
        h("td", { style: "width:42%" }, readerChips(o.readers, o.khulf || [])),
        h("td", { class: "ar" }, o.reading, o.base ? h("div", { class: "note" }, "Ḥafṣ's reading: the muṣḥaf's own") : null),
        h("td", { style: "width:90px;text-align:right" }, citeButton(o.cite)))))),
        e.places.length > 1 ? h("div", { class: "note" }, `${e.places.length} places have these statements: an edit here takes this one out of the entry, unless you edit them all`) : null,
        e.usul ? h("div", { class: "note" }, `As Ḥafṣ here, their uṣūl give it: ${Object.entries(e.usul).map(([k, v]) => `${AR(k)} (${v})`).join(", ")}`) : null);
    }
  }
  if (r.text) {
    parts.push(h("h3", {}, "How each reads it: the texts (data/farsh_text)"));
    const kf = S.kf[S.n] && S.kf[S.n].verdicts ? (S.kf[S.n].verdicts[r.slot] || {}) : null;
    const rows = r.text.groups.map((g) => h("tr", {},
      h("td", { class: "qtext", style: "width:35%" }, g.text,
        g.feature ? h("div", { class: "note", style: "font-family:var(--ui)" }, `+ ${g.feature.name} on letter ${g.feature.at}`) : null),
      h("td", {}, readerChips(g.readers, g.khulf || []),
        g.base ? h("div", { class: "note" }, "Ḥafṣ's word") : null,
        g.wanted ? h("div", { class: "note warn" }, `still lacks: ${g.wanted}`) : null)));
    const kfline = h("div", { class: "kf" }, h("span", { class: "muted" }, "KFGQPC:"),
      kf == null ? [h("span", { class: "spin" }), h("span", { class: "muted" }, "reading…")]
        : Object.keys(kf).length ? Object.entries(kf).map(([rw, [st, w]]) => st === "agree"
          ? h("span", { class: "y", title: w }, `${AR(rw)} ✓`) : h("span", { class: "n" }, `${AR(rw)} ✗ `, h("b", {}, w)))
          : h("span", { class: "muted" }, "nothing to compare here"));
    const stops = (r.text.stops || []).map((p) => h("tr", {}, h("td", { class: "qtext", style: "width:35%" }, p.text || "", h("div", { class: "note", style: "font-family:var(--ui)" }, `stop: ${p.form}`)),
      h("td", {}, readerChips(p.readers, p.khulf || []), h("div", { class: "note" }, p.reading)), h("td", { style: "width:90px;text-align:right" }, citeButton(p.cite))));
    parts.push(h("div", { class: "card" }, h("table", { class: "t" }, rows), kfline,
      stops.length ? h("table", { class: "t" }, stops) : null, r.text.note ? h("div", { class: "note", style: "padding:8px 14px" }, r.text.note) : null));
  }
  if (S.form) parts.push(renderForm());
  else {
    parts.push(h("div", { class: "actions" },
      r.text ? h("button", { class: "btn quiet", onclick: () => openForm("text") }, "Fix a text") : null,
      h("button", { class: "btn quiet", onclick: () => openForm("options") }, r.entries.length ? "Fix the statements" : "Add a farsh place here"),
      r.entries.length ? h("button", { class: "btn quiet", onclick: () => openForm("remove") }, "No farsh here") : null,
      r.changed ? h("button", { class: "btn danger", title: "give this place back what the last commit has", onclick: () => revertPlace(r) }, "Revert") : null,
      h("span", { class: "small muted", style: "align-self:center;margin-left:8px" }, h("kbd", {}, "↑"), " ", h("kbd", {}, "↓"), " places · ", h("kbd", {}, "/"), " find")));
  }
  el.replaceChildren(...parts.filter(Boolean));
}
async function revertPlace(r) {
  if (!confirm(`Give ${r.slot} back what the last commit has? Your changes at this place go.`)) return;
  const v = await api.post("/api/revert", { n: S.n, slot: r.slot });
  toast(v.error || "Reverted");
  await reload();
}
async function reload() {
  const slot = S.slot;
  S.data = await api.get(`/api/sura?n=${S.n}`);
  await refreshSuras();
  if (S.data.rows.some((r) => r.slot === slot)) select(slot); else await openSlot(slot);
  delete S.kf[S.n];   // the readings may have moved
  loadKfgqpc(S.n);
}

// --- the form ------------------------------------------------------------------------------------------------------------
function openForm(kind) {
  const r = S.row, f = { kind, note: (r.text && r.text.note) || "", all: false, verdict: null };
  if (kind === "text") {
    f.groups = r.text.groups.filter((g) => !g.base).map((g) => ({ readers: g.readers, khulf: g.khulf || [], was: g.text, text: g.text }));
  } else if (kind === "options") {
    const src = r.draft.length ? r.draft : [{ readers: S.names.ruwat.slice(), khulf: [], reading: "", cite: "", base: true }];
    f.options = src.map((o) => ({ ...o, readers: o.readers.slice(), khulf: (o.khulf || []).slice(), text: o.text || "" }));
  }
  S.form = f;
  renderPlace();
  validate();
}
function closeForm() { S.form = null; renderPlace(); }
function formEdit() {
  const f = S.form, r = S.row;
  const places = r.entries.length === 1 && r.entries[0].places.length > 1 ? r.entries[0].places : [r.slot];
  const at = f.all ? places : [r.slot];
  const e = f.kind === "remove" ? { at, remove: true } : { at, note: f.note };
  if (f.kind === "text") e.text = f.groups.filter((g) => g.text.trim() !== g.was).map((g) => ({ readers: g.readers, text: g.text.trim() }));
  else if (f.kind === "options") e.options = f.options;
  return e;
}
const validate = debounce(async () => {
  if (!S.form) return;
  const e = formEdit();
  const v = await api.post("/api/preview", { n: S.n, edit: e });
  if (!S.form) return;
  S.form.verdict = v.error ? { problems: [v.error] } : v;
  paintVerdict();
}, 350);
function paintVerdict() {
  const v = S.form && S.form.verdict, box = $("#verdict");
  if (!box || !v) return;
  const probs = v.problems || [], same = !probs.length && !v.diff;
  const noNote = S.form.kind !== "remove" && !S.form.note.trim();
  box.className = `verdict ${probs.length ? "bad" : "ok"}`;
  const kids = probs.length ? [h("strong", {}, "Not yet:"), h("ul", {}, probs.map((p) => h("li", {}, p)))]
    : [h("strong", {}, same ? "Nothing changed yet." : "✓ Checks pass: the shape, the rasm, the marks." + (noNote ? " Add a note: why, with the pages." : ""))];
  if ((v.warnings || []).length) kids.push(h("div", { class: "warn", style: "margin-top:6px" }, h("strong", {}, "Look again: "), v.warnings.join(" · ")));
  if ((v.others || []).length) kids.push(h("div", { class: "small" }, `Other places of this sūrah have problems: ${v.others.join(" · ")}`));
  if (v.diff) kids.push(h("details", {}, h("summary", {}, "What changes in the files"), h("pre", {}, v.diff)));
  box.replaceChildren(...kids);
  const save = $("#save");
  if (save) save.disabled = !!probs.length || same;
}
async function saveForm() {
  const v = await api.post("/api/save", { n: S.n, edit: formEdit() });
  if (!v.saved) { S.form.verdict = v.error ? { problems: [v.error] } : v; paintVerdict(); toast("Not saved: see the problems"); return; }
  toast(`Saved to data/farsh_books and data/farsh_text, sūrah ${S.n}`);
  S.form = null;
  await reload();
}

function textInput(value, oninput, { placeholder = "" } = {}) {
  const inp = h("input", { type: "text", class: "textin", value, placeholder, dir: "rtl", spellcheck: "false" });
  inp.addEventListener("input", () => oninput(inp.value));
  inp.addEventListener("focus", () => (S.lastInput = inp));
  return inp;
}
function palette() {
  return h("div", {}, h("span", { class: "lbl" }, "Marks (click to insert at the cursor of the last text you were in)"),
    h("div", { class: "palette" }, S.marks.slice(0, 28).map((m) => h("button", { type: "button", title: `${m.name} (U+${m.ch.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")})`,
      onmousedown: (ev) => ev.preventDefault(), onclick: () => insertMark(m.ch) }, "◌" + m.ch))));
}
function insertMark(ch) {
  const inp = S.lastInput;
  if (!inp || !document.body.contains(inp)) { toast("Click in a text first"); return; }
  const a = inp.selectionStart ?? inp.value.length, b = inp.selectionEnd ?? a;
  inp.value = inp.value.slice(0, a) + ch + inp.value.slice(b);
  inp.setSelectionRange(a + ch.length, a + ch.length);
  inp.dispatchEvent(new Event("input"));
  inp.focus();
}
function readerGrid(o) {
  const rows = Object.entries(S.names.qari).map(([q, two]) => h("div", { class: "qrow" },
    h("button", { type: "button", class: "qn", onclick: () => {
      const both = two.every((r) => o.readers.includes(r));
      o.readers = both ? o.readers.filter((r) => !two.includes(r)) : [...new Set([...o.readers, ...two])];
      o.khulf = o.khulf.filter((r) => o.readers.includes(r));
      rerenderForm(); } }, S.names.qari_ar[q]),
    two.map((r) => {
      const st = o.khulf.includes(r) ? "khulf" : o.readers.includes(r) ? "on" : "";
      return h("button", { type: "button", class: `pill ${st}`, title: "click: reads it → reads it with khulf → not", onclick: () => {
        if (!o.readers.includes(r)) o.readers.push(r);
        else if (!o.khulf.includes(r)) o.khulf.push(r);
        else { o.readers = o.readers.filter((x) => x !== r); o.khulf = o.khulf.filter((x) => x !== r); }
        o.readers = inOrder(o.readers);
        rerenderForm(); } }, AR(r));
    })));
  return h("div", { class: "grid" }, rows);
}
function citeInput(value, onchange) {
  const p = parseCite(value) || { book: "wafi", n: "" };
  const book = h("select", {}, Object.entries(S.names.book_ar).map(([k, v]) => h("option", { value: k, selected: k === p.book }, v)));
  const num = h("input", { type: "number", min: 1, value: p.n, placeholder: "page" });
  const fire = () => { onchange(`${book.value} ${num.value}`.trim()); if (num.value) showPage(book.value, +num.value); };
  book.addEventListener("change", fire); num.addEventListener("change", fire);
  num.addEventListener("input", () => onchange(`${book.value} ${num.value}`.trim()));
  return h("div", { class: "citein" }, book, num, h("button", { type: "button", class: "btn quiet small", onclick: () => num.value && showPage(book.value, +num.value) }, "show"));
}
function rerenderForm() { const old = $("#form"); if (old) old.replaceWith(renderForm()); validate(); }

function renderForm() {
  const f = S.form, r = S.row;
  const title = { text: "Fix a text", options: r.entries.length ? "Fix the statements" : "Add a farsh place", remove: "No farsh here" }[f.kind];
  const help = {
    text: "Correct the word as a group reads it. Keep Ḥafṣ's letters and write the reading with marks; a letter never read takes the round zero.",
    options: "Every statement the books make at this word, with who reads it. Give every text but Ḥafṣ's. A rāwī in two statements reads both: mark him بخلف in each.",
    remove: "Takes the place out of both files: every rāwī then reads Ḥafṣ's word through his uṣūl. Say why, with the page, in the commit.",
  }[f.kind];
  const body = [];
  if (f.kind === "text") {
    f.groups.forEach((g) => body.push(h("div", { class: "field" },
      h("label", {}, readerChips(g.readers, g.khulf)),
      textInput(g.text, (v) => { g.text = v; validate(); }),
      g.text.trim() !== g.was ? h("div", { class: "note" }, "was: ", h("span", { class: "qtext", style: "font-size:20px" }, g.was)) : null)));
    body.push(palette());
  } else if (f.kind === "options") {
    const named = new Set(f.options.flatMap((o) => o.readers));
    const missing = S.names.ruwat.filter((x) => !named.has(x));
    f.options.forEach((o, i) => body.push(h("div", { class: "opt" },
      h("div", { class: "opthead" }, h("span", { class: "n" }, `Statement ${i + 1}`),
        o.readers.includes("hafs") ? h("span", { class: "badge" }, "Ḥafṣ's: his word is its text") : null,
        h("div", { class: "spacer" }),
        missing.length ? h("button", { type: "button", class: "btn quiet small", onclick: () => { o.readers = inOrder([...o.readers, ...missing]); rerenderForm(); } }, `+ everyone else (${missing.length})`) : null,
        f.options.length > 1 ? h("button", { type: "button", class: "btn danger small", onclick: () => { f.options.splice(i, 1); rerenderForm(); } }, "Remove") : null),
      readerGrid(o),
      ...(o.apart || []).map((a) => ({ ...a, readers: a.readers.filter((r) => o.readers.includes(r)) })).filter((a) => a.readers.length)
        .map((a) => h("div", { class: "note" }, readerChips(a.readers), a.text ? [" written by a text of their own: ", h("span", { class: "ar" }, a.text)] : " not offered this way: the page gives it, the texts leave it out")),
      h("div", { class: "field" }, h("label", {}, "The book's words for the reading (short)"),
        (() => { const x = h("input", { type: "text", class: "readingin", value: o.reading, dir: "rtl" }); x.addEventListener("input", () => { o.reading = x.value; validate(); }); return x; })()),
      h("div", { class: "field" }, h("label", {}, "Page"), citeInput(o.cite, (v) => { o.cite = v; validate(); })),
      (o.readers.includes("hafs") || o.base) && !o.text ? null : h("div", { class: "field" }, h("label", {}, r.split || !r.text ? "The word as they read it" : "The word as they read it (leave every one empty to keep the texts above: the statements here speak of two things)"),
        textInput(o.text, (v) => { o.text = v; validate(); }, { placeholder: r.hafs })))));
    body.push(h("div", {}, h("button", { type: "button", class: "btn quiet small", onclick: () => {
      f.options.push({ readers: missing.slice(), khulf: [], reading: "", cite: (f.options[0] || {}).cite || "", text: r.hafs, feature: null }); rerenderForm(); } }, "+ a statement")));
    body.push(palette());
    if (r.entries.length === 1 && r.entries[0].places.length > 1)
      body.push(h("label", { class: "check" }, h("input", { type: "checkbox", checked: f.all, onchange: (ev) => { f.all = ev.target.checked; validate(); } }),
        `Edit all ${r.entries[0].places.length} places of this entry (${r.entries[0].places.join(", ")}), not only ${r.slot}`));
  }
  const note = h("textarea", { placeholder: "Why, with the pages (English: the repo is public)" }, f.note);
  note.addEventListener("input", () => { f.note = note.value; validate(); });
  if (f.kind !== "remove") body.push(h("div", { class: "field" }, h("label", {}, "Note"), note));
  return h("div", { class: "form", id: "form" },
    h("div", { class: "top" }, h("strong", {}, title), h("div", { class: "small muted" }, help)),
    h("div", { class: "body" }, body),
    h("div", { id: "verdict", class: "verdict" }, h("span", { class: "spin" }), " checking…"),
    h("div", { class: "foot" }, h("button", { id: "save", class: "btn", disabled: true, onclick: saveForm }, "Save"),
      h("button", { class: "btn quiet", onclick: closeForm }, "Cancel")));
}

// --- the book page ----------------------------------------------------------------------------------------------------
function showPage(book, n) { S.page = { book, n }; renderPages(); }
function renderPages() {
  const el = $("#pages"), p = S.page;
  const tabs = S.row ? cites(S.row) : [];
  const bar = h("div", { class: "pagebar" },
    tabs.map((c) => h("button", { class: `tab ${p && c.book === p.book && c.n === p.n ? "on" : ""}`, onclick: () => showPage(c.book, c.n) },
      `${S.names.book_ar[c.book]} ${c.n}`)),
    h("div", { class: "spacer" }),
    p ? [h("button", { class: "nav", title: "previous page", onclick: () => showPage(p.book, p.n - 1) }, "‹"),
         h("span", { class: "small" }, `${S.names.book_ar[p.book]} ص ${p.n}`),
         h("button", { class: "nav", title: "next page", onclick: () => showPage(p.book, p.n + 1) }, "›")] : null);
  if (!p) { el.replaceChildren(bar, h("div", { class: "nopage" }, "No page cited here.")); return; }
  const img = h("img", { class: "pageimg", alt: `${p.book} page ${p.n}`, src: `/api/page?book=${p.book}&n=${p.n}` });
  img.addEventListener("click", () => img.classList.toggle("big"));
  img.addEventListener("error", async () => {
    const d = await fetch(`/api/page?book=${p.book}&n=${p.n}`).then((r) => r.json()).catch(() => ({}));
    img.replaceWith(d.text ? h("div", { class: "pagetext" }, d.text)
      : h("div", { class: "nopage" }, "This page isn't here: the books are fetched with python3 -I tools/fetch_books.py, and the images need PyMuPDF (run the editor with .venv/bin/python)."));
  });
  el.replaceChildren(bar, img);
}

// --- KFGQPC, check -------------------------------------------------------------------------------------------------
async function loadKfgqpc(n) {
  if (S.kf[n] && S.kf[n].verdicts) return;
  S.kf[n] = { loading: true };
  for (;;) {
    const d = await api.get(`/api/kfgqpc?n=${n}`);
    if (d.ready) {
      S.kf[n] = d.error ? { error: d.error, verdicts: {} } : { verdicts: d.verdicts };
      if (S.n === n) { renderList(); if (!S.form) renderPlace(); }
      return;
    }
    await new Promise((res) => setTimeout(res, 1500));
  }
}
function drawer(title) {
  $("#drawer").hidden = false; $("#drawer-title").textContent = title;
  $("#drawer-actions").replaceChildren(); $("#drawer-time").textContent = "";
  return $("#drawer-body");
}
async function poll(name, onLine) {
  for (;;) {
    const j = await api.get(`/api/job?name=${name}`);
    $("#drawer-time").textContent = j.seconds != null ? ` ${j.seconds} s` : "";
    onLine(j);
    if (!j.running) return j;
    await new Promise((res) => setTimeout(res, 800));
  }
}
async function runCheck() {
  const body = drawer("Check: tools/check.py (your changes since the last commit)");
  const log = h("pre", { class: "log" });
  body.replaceChildren(h("p", {}, h("span", { class: "spin" }), " Reading every rāwī at HEAD and now (a minute or two for a farsh edit; longer the first time)…"), log);
  await api.post("/api/check", {});
  const j = await poll("check", (j) => (log.textContent = (j.lines || []).slice(-12).join("\n")));
  const rep = await api.get("/api/report");
  body.replaceChildren(h("p", { class: `verdict ${rep.ok ? "ok" : "bad"}` }, rep.ok ? "✓ No problems." : j.code ? "Problems: read them below." : ""),
    h("div", { class: "md", html: markdown(rep.md || "No report.") }));
}
function markdown(md) {  // just what tools/check.py writes: headings, lists, tables, **bold**, `code`
  const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const inline = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>");
  const out = []; let list = false, table = false;
  const close = () => { if (list) out.push("</ul>"); if (table) out.push("</table>"); list = table = false; };
  for (const ln of md.split("\n")) {
    if (/^\|/.test(ln)) {
      if (/^\|[-| ]+\|$/.test(ln)) continue;
      if (!table) { close(); out.push("<table>"); table = true; }
      out.push("<tr>" + ln.slice(1, -1).split("|").map((c) => `<td>${inline(c.trim())}</td>`).join("") + "</tr>");
    } else if (/^- /.test(ln)) { if (!list) { close(); out.push("<ul>"); list = true; } out.push(`<li>${inline(ln.slice(2))}</li>`); }
    else { close(); const m = /^(#{1,3}) (.*)/.exec(ln); if (m) out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`); else if (ln.trim()) out.push(`<p>${inline(ln)}</p>`); }
  }
  close();
  return out.join("");
}

start().catch((e) => { document.body.append(h("pre", { style: "color:#b42318;padding:20px" }, String(e && e.stack || e))); });
