/** The options preview: pick a rāwī and a page (or a sūrah), see it drawn, and switch every option the uṣūl or the
 *  farsh offer for that rāwī. Pages 1-267 come from the reading packs (src/pack.ts resolves any choice by lookup);
 *  later pages, for the ruwāt that have them, are default views only. State lives in the URL hash. The page knows no
 *  qirāʾāt rule: keys, wujūh, labels, cites and constraints are the published catalogue's and the packs'. */
import { MADINA, Shaper } from "./shape.ts";
import { drawnText, verseOf, fitNatural, hitTest, layoutPage, pieces, sliceGeometry, widestLine, type DrawList, type Item, type PageView } from "./layout.ts";
import { fitDigitalKhatt, fitMadina, madinaGeometry } from "./justify.ts";
import { toCanvas, toSVG } from "./paint.ts";
import { SLICE_STYLE } from "./style.ts";
import { bundleOf, changedSlots, defaultView, pageChoice, resolve, Refused, type Bundle, type Choice, type Pack, type Refusal } from "./pack.ts";
import { ayahOf, conflicts, decodeHash, encodeHash, fixes, globalConflicts, globalFixes, offered, pageKeys, rowWujuh, wholeChoice, type Catalogue, type CatKey, type Conflict, type GlobalConflict, type PageKey } from "./options.ts";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const rawiSel = $<HTMLSelectElement>("rawi"), pageIn = $<HTMLInputElement>("page"), surahSel = $<HTMLSelectElement>("surah");
const prev = $<HTMLButtonElement>("prev"), next = $<HTMLButtonElement>("next"), pageInfo = $("pageinfo");
const marks = $<HTMLInputElement>("marks"), side = $<HTMLInputElement>("side"), painter = $<HTMLSelectElement>("painter");
const fitSel = $<HTMLSelectElement>("fit"), hlBox = $<HTMLInputElement>("highlight"), copyBtn = $<HTMLButtonElement>("copy");
const stats = $("stats"), main = $("pages"), notices = $("notices"), panel = $("panel"), panelBody = $("panel-body");
const handle = $<HTMLButtonElement>("sheet-handle"), card = $("card");

const NAMES: Record<string, string> = {
  hafs: "Ḥafṣ", warsh: "Warsh", qalun: "Qālūn", susi: "al-Sūsī", duri_abuamr: "al-Dūrī ʿan Abī ʿAmr", bazzi: "al-Bazzī",
  qunbul: "Qunbul", hisham: "Hishām", ibn_dhakwan: "Ibn Dhakwān", shuba: "Shuʿbah", khalaf_an_hamzah: "Khalaf ʿan Ḥamzah",
  khallad: "Khallād", abul_harith: "Abū al-Ḥārith", duri_kisai: "al-Dūrī ʿan al-Kisāʾī", ibn_wardan: "Ibn Wardān",
  ibn_jammaz: "Ibn Jammāz", ruways: "Ruways", rawh: "Rawḥ", ishaq: "Isḥāq", idris: "Idrīs",
};
const esc = (s: unknown) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

interface Site {
  packs: { file: string; bundles: Record<string, [bundle: string, first: number, last: number][]> };
  options: string;
  views: { file: string; ruwat: Record<string, number[]> };
  surahs: { n: number; name: string | null; page: number }[];
}

const t0 = performance.now();
const [shaper, site] = await Promise.all([
  fetch(`/${MADINA.file}`).then((r) => r.arrayBuffer()).then((b) => Shaper.load(b, MADINA)),
  fetch("/site.json").then((r) => r.json() as Promise<Site>),
]);
const coldStart = performance.now() - t0;

// --- data, loaded lazily and cached -------------------------------------------------------------------

const ruwat = Object.keys(site.packs.bundles).sort((a, b) => (a === "hafs" ? -1 : b === "hafs" ? 1 : a.localeCompare(b)));
for (const r of ruwat) rawiSel.add(new Option(NAMES[r] ?? r, r));
const pagesOf = new Map<string, number[]>();
for (const r of ruwat) {
  const ps = new Set<number>();
  for (const [, a, b] of site.packs.bundles[r]) for (let p = a; p <= b; p++) ps.add(p);
  for (const p of site.views.ruwat[r] ?? []) ps.add(p);
  pagesOf.set(r, [...ps].sort((a, b) => a - b));
}
const hasPack = (rawi: string, page: number) => site.packs.bundles[rawi]?.some(([, a, b]) => page >= a && page <= b) ?? false;
const lastPackPage = (rawi: string) => Math.max(...site.packs.bundles[rawi].map((b) => b[2]));

const cache = new Map<string, Promise<unknown>>();
function get<T>(file: string): Promise<T> {
  if (!cache.has(file)) {
    const p = fetch("/" + file).then((r) => { if (!r.ok) throw new Error(`${file}: HTTP ${r.status}`); return r.json(); });
    p.catch(() => cache.delete(file));
    cache.set(file, p);
  }
  return cache.get(file) as Promise<T>;
}
async function loadPack(rawi: string, page: number): Promise<Pack | null> {
  if (!hasPack(rawi, page)) return null;
  const b = await get<Bundle>(site.packs.file.replace("{rawi}", rawi).replace("{bundle}", bundleOf(page)));
  return b.pages[String(page)] ?? null;
}
const loadView = (rawi: string, page: number) =>
  get<PageView>(site.views.file.replace("{rawi}", rawi).replace("{page3}", String(page).padStart(3, "0")));
const catalogues = new Map<string, Catalogue>();
async function loadCat(rawi: string): Promise<Catalogue> {
  const c = await get<Catalogue>(site.options.replace("{rawi}", rawi));
  catalogues.set(rawi, c);
  return c;
}
const defaults = new WeakMap<Pack, PageView>();
const defaultOf = (p: Pack) => { if (!defaults.has(p)) defaults.set(p, defaultView(p)); return defaults.get(p)!; };

// --- state -------------------------------------------------------------------------------------------

const STORE = "al-mushaf:options:v1";
interface Stored { choices: Record<string, Record<string, string>> }
let stored: Stored = { choices: {} };
try { stored = { choices: {}, ...JSON.parse(localStorage.getItem(STORE) ?? "{}") }; } catch { /* storage off or bad: start empty */ }
const choices = stored.choices;
/** Per rāwī: the last choice that a page took (the fallback while a choice is refused). */
const lastGood: Record<string, Record<string, string>> = {};
let lastKey: string | null = null;
let selected: string | null = null;
let toggleAt: number | null = null;
let lastToggleMs: number | null = null;

const wujuhOf = (rawi: string) => (key: string) => catalogues.get(rawi)?.keys.find((k) => k.key === key)?.wujuh.map((w) => w.wajh);

async function applyHash(hash: string) {
  const q = new URLSearchParams(location.search);   // the earlier ?rawi=&page= links
  const r0 = /(?:^#|&)r=([^&]+)/.exec(hash)?.[1] ?? q.get("rawi") ?? "warsh";
  const rawi = pagesOf.has(r0) ? r0 : "warsh";
  await loadCat(rawi);
  const s = decodeHash(hash, wujuhOf(rawi));
  rawiSel.value = rawi;
  pageIn.value = String(s.page ?? q.get("page") ?? pagesOf.get(rawi)![0]);
  if (/(?:^#|&)c=/.test(hash)) choices[rawi] = s.choice;
  hlBox.checked = s.highlight ?? false;
  marks.checked = s.marks ?? true;
  fitSel.value = s.fit ?? "justified";
  side.checked = s.side ?? false;
}
await applyHash(location.hash);

function saveState(page: number) {
  const rawi = rawiSel.value;
  const h = encodeHash({ rawi, page, choice: choices[rawi] ?? {}, highlight: hlBox.checked, marks: marks.checked, fit: fitSel.value as "justified" | "digitalkhatt" | "natural", side: side.checked }, wujuhOf(rawi));
  if (h !== location.hash) history.replaceState(null, "", location.pathname + h);
  try { localStorage.setItem(STORE, JSON.stringify({ choices })); } catch { /* private mode: the URL still holds it */ }
}

// --- pages and sūrahs -----------------------------------------------------------------------------------

function pages(): number[] {
  const own = pagesOf.get(rawiSel.value) ?? [];
  return side.checked && rawiSel.value !== "hafs" ? own.filter((p) => pagesOf.get("hafs")!.includes(p)) : own;
}
function nearest(p: number): number {
  const ps = pages();
  return ps.reduce((a, b) => (Math.abs(b - p) < Math.abs(a - p) ? b : a), ps[0]);
}
function fillSurahs() {
  const ps = new Set(pagesOf.get(rawiSel.value));
  surahSel.replaceChildren(...site.surahs.map((s) => {
    const o = new Option(`${s.n} ${s.name ?? ""}`, String(s.n));
    o.disabled = !ps.has(s.page);
    return o;
  }));
}
const surahAt = (page: number) => [...site.surahs].reverse().find((s) => s.page <= page)?.n ?? 1;
function go(page: number) { pageIn.value = String(page); selected = null; draw(); }
function step(d: number) {
  const ps = pages(), k = ps.indexOf(+pageIn.value);
  go(ps[Math.min(ps.length - 1, Math.max(0, (k < 0 ? ps.indexOf(nearest(+pageIn.value)) : k) + d))]);
}
prev.addEventListener("click", () => step(-1));
next.addEventListener("click", () => step(1));
addEventListener("keydown", (e) => {
  if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
  if (e.key === "Escape") { closeCard(); return; }
  // a muṣḥaf turns right to left: ← is the next page
  if (e.key === "ArrowLeft") step(1);
  if (e.key === "ArrowRight") step(-1);
});
surahSel.addEventListener("change", () => {
  const s = site.surahs.find((x) => x.n === +surahSel.value);
  if (s) go(s.page);
});
rawiSel.addEventListener("change", async () => { await loadCat(rawiSel.value); fillSurahs(); lastKey = null; selected = null; draw(); });
for (const el of [pageIn, marks, side, painter, fitSel, hlBox]) el.addEventListener("change", () => draw());
addEventListener("hashchange", async () => { await applyHash(location.hash); fillSurahs(); draw(); });
copyBtn.addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(location.href); copyBtn.textContent = "Copied"; }
  catch { prompt("Copy this link:", location.href); }
  setTimeout(() => (copyBtn.textContent = "Copy link"), 1500);
});
handle.addEventListener("click", () => setSheet(!panel.classList.contains("open")));
function setSheet(open: boolean) { panel.classList.toggle("open", open); handle.setAttribute("aria-expanded", String(open)); }
const fitHeader = () => document.documentElement.style.setProperty("--hh", `${document.querySelector("header")!.offsetHeight}px`);
addEventListener("resize", fitHeader);
fitHeader();
fillSurahs();

// --- Qurʾān words drawn by the page's shaper (the panel, the card) -------------------------------------

const wordSvgCache = new Map<string, string>();
/** A word as a small inline SVG, shaped like the page (font map, dot letters as words carry them). */
function wordSVG(text: string | null | undefined, cls = "qw"): string {
  if (!text) return "";
  const key = `${cls}\u0000${text}`;
  if (wordSvgCache.has(key)) return wordSvgCache.get(key)!;
  const { pieces: ps, advance } = pieces(shaper, text);
  let x0 = 0, x1 = advance, y0 = -200, y1 = 900;
  const out: string[] = [];
  for (const p of ps) {
    const d = shaper.glyphPath(p.g);
    if (!d) continue;
    const [bx0, by0, bx1, by1] = shaper.inkBounds(p.g);
    x0 = Math.min(x0, p.x + bx0 * p.scale); x1 = Math.max(x1, p.x + bx1 * p.scale);
    y0 = Math.min(y0, p.y + by0 * p.scale); y1 = Math.max(y1, p.y + by1 * p.scale);
    out.push(`<path transform="matrix(${p.scale} 0 0 ${-p.scale} ${p.x.toFixed(1)} ${(-p.y).toFixed(1)})" d="${d}"/>`);
  }
  const pad = 40, w = x1 - x0 + 2 * pad, h = y1 - y0 + 2 * pad;
  const svg = `<svg class="${cls}" viewBox="${(x0 - pad).toFixed(0)} ${(-y1 - pad).toFixed(0)} ${w.toFixed(0)} ${h.toFixed(0)}" ` +
    `style="aspect-ratio:${(w / h).toFixed(3)}" role="img" aria-label="${esc(text)}" fill="currentColor">${out.join("")}</svg>`;
  wordSvgCache.set(key, svg);
  return svg;
}

// --- labels, straight from the catalogue -------------------------------------------------------------

function wajhLabel(k: CatKey | undefined, w: string): string {
  if (k?.kind === "farsh") return wordSVG(w);
  const l = k?.labels?.[w];
  if (!l) return `<span class="en"><code>${esc(w)}</code></span>`;
  return (l.ar ? `<span class="ar" dir="rtl" lang="ar">${esc(l.ar)}</span>` : "") + (l.en ? `<span class="en">${esc(l.en)}</span>` : "");
}
function wajhText(k: CatKey | undefined, w: string): string {
  if (k?.kind === "farsh") return wordSVG(w);
  const l = k?.labels?.[w];
  return l ? `${l.ar ? `<span dir="rtl" lang="ar">${esc(l.ar)}</span> ` : ""}${esc(l.en ?? "")} <code>${esc(w)}</code>` : `<code>${esc(w)}</code>`;
}
function citesOf(k: CatKey, w?: string): string {
  const per = k.wujuh.map((x) => [x.wajh, x.cites.join(", ")] as const);
  if (w !== undefined) return per.find((x) => x[0] === w)?.[1] ?? "";
  if (per.every((x) => x[1] === per[0][1])) return per[0][1];
  return per.filter((x) => x[1]).map(([wj, c]) => `${k.kind === "farsh" ? `${k.wujuh.findIndex((x) => x.wajh === wj) + 1}` : wj}: ${c}`).join(" · ");
}
const keyOf = (rawi: string, key: string) => catalogues.get(rawi)?.keys.find((k) => k.key === key);

// --- the reading of the open page ----------------------------------------------------------------------

interface Reading {
  rawi: string;
  page: number;
  pack: Pack | null;
  view: PageView;
  /** The page's default view (pack pages only). */
  base: PageView | null;
  /** A page refusal, or `global`: the whole choice breaks a constraint on some page (shown on every page). */
  refusal: Refusal | { kind: "global"; conflicts: GlobalConflict[] } | null;
  /** What is shown while a choice is refused. */
  showing: "choice" | "last valid" | "default";
  dropped: { key: string; wajh: string; has: string[] }[];
  pageChoice: Record<string, string>;
  keys: PageKey[];
  dl?: DrawList;
}
let current: Reading[] = [];

async function read(rawi: string, page: number): Promise<Reading> {
  const pack = await loadPack(rawi, page);
  if (!pack) return { rawi, page, pack: null, view: await loadView(rawi, page), base: null, refusal: null, showing: "default", dropped: [], pageChoice: {}, keys: [] };
  const cat = catalogues.get(rawi) ?? await loadCat(rawi);
  const want = choices[rawi] ?? {};
  // the whole choice (tied keys follow their parent) is what every page reads; `dropped` speaks of the user's keys
  const pc = pageChoice(pack, wholeChoice(cat, want));
  const r: Reading = { rawi, page, pack, view: null as never, base: defaultOf(pack), refusal: null, showing: "choice", dropped: pageChoice(pack, want).dropped, pageChoice: pc.choice, keys: pageKeys(pack, cat) };
  try {
    const gc = globalConflicts(cat, want);
    if (gc.length) throw new GlobalRefusal(gc);
    r.view = resolve(pack, pc.choice);
    lastGood[rawi] = { ...want };
  } catch (e) {
    if (e instanceof GlobalRefusal) r.refusal = { kind: "global", conflicts: e.conflicts };
    else if (e instanceof Refused) r.refusal = e.refusal;
    else throw e;
    try {
      r.view = resolve(pack, pageChoice(pack, wholeChoice(cat, lastGood[rawi] ?? {})).choice);
      r.showing = "last valid";
    } catch {
      r.view = r.base!;
      r.showing = "default";
    }
  }
  return r;
}

class GlobalRefusal extends Error {
  readonly conflicts: GlobalConflict[];
  constructor(conflicts: GlobalConflict[]) { super("taḥrīr: refused for the whole muṣḥaf"); this.conflicts = conflicts; }
}

// --- drawing ----------------------------------------------------------------------------------------------

let drawSeq = 0;
async function draw() {
  const seq = ++drawSeq;
  const rawi = rawiSel.value;
  const page = nearest(+pageIn.value || 1);
  pageIn.value = String(page);
  const ps = pages();
  pageIn.max = String(ps[ps.length - 1]);
  prev.disabled = page === ps[0];
  next.disabled = page === ps[ps.length - 1];
  pageInfo.textContent = `of ${ps[ps.length - 1]}`;
  surahSel.value = String(surahAt(page));
  saveState(page);
  try {
    const ruw = side.checked && rawi !== "hafs" ? ["hafs", rawi] : [rawi];
    const rs = await Promise.all(ruw.map((r) => read(r, page)));
    if (seq !== drawSeq) return;
    const tl = performance.now();
    const natural = fitSel.value === "natural";
    const geometry = natural ? sliceGeometry(1000 / widestLine(shaper, rs.map((r) => r.view)), shaper.upem) : madinaGeometry(1040, shaper.upem);
    for (const r of rs) r.dl = layoutPage(shaper, r.view, { style: SLICE_STYLE, geometry, marks: marks.checked, fitLine: natural ? fitNatural : fitSel.value === "digitalkhatt" ? fitDigitalKhatt : fitMadina });
    const tp = performance.now();
    current = rs;
    paint();
    const own = rs[rs.length - 1];
    renderNotices(own);
    renderPanel(own);
    if (selected) openCard(selected); else closeCard();
    const te = performance.now();
    if (toggleAt !== null) { lastToggleMs = te - toggleAt; toggleAt = null; }
    stats.textContent = `cold start ${coldStart.toFixed(0)} ms · layout ${(tp - tl).toFixed(1)} ms · paint ${(te - tp).toFixed(1)} ms` +
      (lastToggleMs !== null ? ` · last switch → page ${lastToggleMs.toFixed(0)} ms` : "");
    (window as any).__last = { layout: tp - tl, paint: te - tp, coldStart, toggle: lastToggleMs, changed: [...changed(own)], refusal: own.refusal, warnings: rs.flatMap((r) => r.dl!.warnings) };
    $("error").textContent = "";
  } catch (e) {
    $("error").textContent = String(e instanceof Error ? e.stack ?? e.message : e);
  }
}

function changed(r: Reading): Set<string> {
  return r.base && r.showing === "choice" ? changedSlots(r.base, r.view) : new Set();
}

function paint() {
  main.replaceChildren();
  main.classList.toggle("two", current.length > 1);
  for (const r of current) {
    const dl = r.dl!;
    const box = document.createElement("section");
    box.className = "page";
    box.innerHTML = `<h2>${esc(NAMES[r.rawi] ?? r.rawi)}<span class="ref">page ${r.page} · ${esc(r.view.ref.replace("-", "–"))}</span></h2>`;
    // highlight (changed words) and the selected word: rectangles behind the glyphs, from the word boxes
    const hl = hlBox.checked ? changed(r) : new Set<string>();
    const rects = dl.words.filter((w) => hl.has(w.slot) || w.slot === selected).map((w) => {
      const sel = w.slot === selected;
      return { x: w.x0 - 3, y: w.y0 + 4, w: w.x1 - w.x0 + 6, h: w.y1 - w.y0 - 8, fill: hl.has(w.slot) ? "#fbe7a1" : "none", stroke: sel ? "#0b6e4f" : "none" };
    });
    const surface = document.createElement("div");
    surface.className = "surface";
    if (painter.value === "svg") {
      const extra = rects.map((q) => `<rect x="${q.x.toFixed(1)}" y="${q.y.toFixed(1)}" width="${q.w.toFixed(1)}" height="${q.h.toFixed(1)}" rx="6" fill="${q.fill}" stroke="${q.stroke}" stroke-width="2"/>`).join("");
      surface.innerHTML = toSVG(dl, shaper, { extra });
    } else {
      const c = document.createElement("canvas");
      const dpr = devicePixelRatio || 1;
      c.width = Math.ceil(dl.width * dpr);
      c.height = Math.ceil(dl.height * dpr);
      const ctx = c.getContext("2d")!;
      ctx.scale(dpr, dpr);
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, dl.width, dl.height);
      for (const q of rects) {
        ctx.beginPath(); ctx.roundRect(q.x, q.y, q.w, q.h, 6);
        if (q.fill !== "none") { ctx.fillStyle = q.fill; ctx.fill(); }
        if (q.stroke !== "none") { ctx.strokeStyle = q.stroke; ctx.lineWidth = 2; ctx.stroke(); }
      }
      toCanvas(ctx, dl, shaper, null);
      surface.append(c);
    }
    surface.addEventListener("click", (e) => {
      const el = surface.firstElementChild as HTMLElement, b = el.getBoundingClientRect();
      const x = (e.clientX - b.left) * dl.width / b.width, y = (e.clientY - b.top) * dl.height / b.height;
      const slot = hitTest(dl, x, y);
      selected = slot;
      cardAt = { x: e.clientX, y: e.clientY, rawi: r.rawi };
      paint();
      if (slot) openCard(slot); else closeCard();
    });
    box.append(surface);
    main.append(box);
  }
}

// --- notices ----------------------------------------------------------------------------------------------

function renderNotices(r: Reading) {
  const out: string[] = [];
  const cat = catalogues.get(r.rawi);
  if (!r.pack) {
    out.push(`<div class="notice info">Page ${r.page}: only the default reading of ${esc(NAMES[r.rawi])} is shown here. Farsh is not built ` +
      `past page ${lastPackPage(r.rawi)} (sūrahs 1–15), so the options are unavailable on this page.</div>`);
  }
  if (r.refusal?.kind === "disallowed" || r.refusal?.kind === "global") {
    const global = r.refusal.kind === "global";
    const cs: (Conflict & { pages?: number[] })[] = r.refusal.kind === "global" ? r.refusal.conflicts : conflicts(r.pack!, r.pageChoice, r.refusal.ids);
    const fx = r.refusal.kind === "global" ? globalFixes(cat!, choices[r.rawi] ?? {}, lastKey) : fixes(r.pack!, r.pageChoice, r.refusal.ids, lastKey);
    const parts = cs.map((c) => {
      const what = c.parts.map((p) => `<code>${esc(p.key)}</code> = ${wajhText(keyOf(r.rawi, p.key) ?? keyOf(r.rawi, p.cat), p.wajh)}`).join(" with ");
      const pc = cat?.constraints.enforced.find((x) => x.id === c.constraint.id);
      const allowed = c.constraint.allowed.map((row) => row.join(" + ")).join("; ");
      const where = c.pages ? ` They meet on ${c.pages.length} page${c.pages.length > 1 ? "s" : ""}` +
        (c.pages.includes(r.page) ? `, this one among them.` : `, for example <button class="ex" data-go="${c.pages[0]}">page ${c.pages[0]}</button>.`) : "";
      return `<div>${what} is not allowed together (taḥrīr <code>${esc(c.constraint.id)}</code>` +
        `${pc?.cite.length ? `, ${esc(pc.cite.join("; "))}` : c.constraint.cite ? `, ${esc(c.constraint.cite)}` : ""}).${where}` +
        `<div class="small">Allowed for ${c.parts.map((p) => `<code>${esc(p.cat)}</code>`).join(" + ")}: ${esc(allowed)}` +
        `${pc?.cond ? `<br>The data notes an exception this preview does not evaluate: ${esc(pc.cond)}` : ""}</div></div>`;
    }).join("");
    const btns = fx.map((f, i) => `<button data-fix="${i}">Set ${Object.entries(f.set).map(([k, w]) => `<code>${esc(k)}</code> → ${wajhText(keyOf(r.rawi, k), w)}`).join(", ")}</button>`).join("");
    out.push(`<div class="notice refused"><b>${global ? "Your choice is refused for the whole muṣḥaf." : "This page refuses your choice."}</b> ${parts}` +
      `<div class="small">The page shows ${r.showing === "last valid" ? "your last choice that the pages took" : "the default reading"} meanwhile. ` +
      (global ? `Your options hold for every page, so a taḥrīr constraint is checked wherever its options meet, not only on the page shown.`
        : `A taḥrīr constraint binds only on pages that have all of its options, so the same choice can be taken on another page.`) + `</div>` +
      `<div class="fixes">${btns}<button data-undo>Undo my last change</button></div></div>`);
    notices.innerHTML = out.join("");
    notices.querySelectorAll<HTMLButtonElement>("[data-go]").forEach((b) => b.addEventListener("click", () => go(+b.dataset.go!)));
    notices.querySelectorAll<HTMLButtonElement>("[data-fix]").forEach((b) => b.addEventListener("click", () => {
      const f = fx[+b.dataset.fix!];
      setChoice(r.rawi, f.set);
    }));
    notices.querySelector<HTMLButtonElement>("[data-undo]")!.addEventListener("click", () => {
      toggleAt = performance.now();
      choices[r.rawi] = { ...(lastGood[r.rawi] ?? {}) };
      draw();
    });
    return;
  }
  for (const d of r.dropped) {
    const k = keyOf(r.rawi, d.key);
    out.push(`<div class="notice info">On this page <code>${esc(d.key)}</code> has only ${d.has.map((w) => wajhText(k, w)).join(", ")}, not your ` +
      `${wajhText(k, d.wajh)}: it is read at the page's default here.</div>`);
  }
  notices.innerHTML = out.join("");
}

// --- the options panel ----------------------------------------------------------------------------------------

function setChoice(rawi: string, set: Record<string, string | null>) {
  toggleAt = performance.now();
  const c = { ...(choices[rawi] ?? {}) };
  for (const [k, w] of Object.entries(set)) { if (w === null) delete c[k]; else c[k] = w; }
  choices[rawi] = c;
  draw();
}

function optRow(rawi: string, k: CatKey, pk: PageKey | null, r: Reading): string {
  const chosen = choices[rawi]?.[k.key];
  const here = pk?.here ?? null;
  const sel = chosen !== undefined && (!here || here.includes(chosen)) ? chosen : (here?.[0] ?? k.wujuh[0].wajh);
  const head = [`<code>${esc(k.key)}</code>`];
  if (k.scope === "place" && k.slot) head.push(`${wordSVG(k.word)}<span class="where">${esc(ayahOf(k.slot))}</span>`);
  if (chosen !== undefined) head.push(`<button class="reset" data-reset="${esc(k.key)}">Reset this option</button>`);
  const wuj = rowWujuh(k, here);
  const segs = wuj.map((w, i) => {
    const absent = here !== null && !here.includes(w);
    const isDef = here ? w === here[0] : i === 0;
    return `<button role="radio" aria-checked="${w === sel}" data-key="${esc(k.key)}" data-w="${i}"${absent ? ` class="absent" disabled title="Not offered on this page"` : ""}>` +
      `${wajhLabel(k, w)}${isDef ? `<span class="def">default${here && here[0] !== k.wujuh[0].wajh ? " on this page" : ""}</span>` : ""}</button>`;
  }).join("");
  const notes: string[] = [];
  if (k.kind === "waqf" || pk?.stopOnly) notes.push(`Acts on the page's last word only: each page is read with a stop there.`);
  if (pk && pk.slots.length === 0) notes.push(`No word on this page changes with it alone (it may matter for a constraint, or with another option).`);
  if (!k.switchable) notes.push(`<span class="warn">Offered on ${k.wujuh_vary?.filter((v) => v.wujuh.length > 1).reduce((a, v) => a + v.pages.length, 0) ?? 0} page(s) only; elsewhere it has one wajh.</span>`);
  if (k.wujuh_vary) notes.push(`<span class="warn">Its wujūh differ by page: ${k.wujuh_vary.map((v) => `${v.wujuh.map((w) => `<code>${esc(w)}</code>`).join(" / ")} on ${v.pages.length} page${v.pages.length > 1 ? "s" : ""}`).join("; ")}.</span>`);
  if (here && chosen !== undefined && !here.includes(chosen)) notes.push(`<span class="warn">Your choice <code>${esc(chosen)}</code> is not offered on this page: read at the default here.</span>`);
  if (k.kind === "usul" && !k.what) notes.push(`<span class="warn">The data gives no description for this key.</span>`);
  const cites = citesOf(k);
  const ex = !pk ? (k.visible_on.length ? `<button class="ex" data-go="${k.visible_on[0]}">Show an example (page ${k.visible_on[0]})</button>`
    : `<div class="note">No built page shows it visibly (${k.pages} page${k.pages === 1 ? "" : "s"} have it).</div>`) : "";
  void r;
  return `<div class="opt" id="opt-${esc(k.key)}"><div class="opt-h">${head.join("")}</div>` +
    (k.what ? `<div class="what">${esc(k.what)}</div>` : "") +
    `<div class="seg" role="radiogroup" aria-label="${esc(k.key)}">${segs}</div>` +
    (cites ? `<div class="cites">${esc(cites)}</div>` : "") +
    notes.map((n) => `<div class="note">${n}</div>`).join("") + ex + `</div>`;
}

function renderPanel(r: Reading) {
  const rawi = r.rawi, cat = catalogues.get(rawi)!;
  const nSet = Object.keys(choices[rawi] ?? {}).length;
  const head = `<div class="ph"><b>${esc(NAMES[rawi] ?? rawi)}</b><span class="count">${nSet ? `${nSet} option${nSet > 1 ? "s" : ""} set` : "default reading"}</span>` +
    `<button data-reset-all ${nSet ? "" : "disabled"}>Reset all</button></div>`;
  let body: string;
  const onPage = new Set(r.keys.map((k) => k.cat.key));
  const rest = cat.keys.filter((k) => offered(k) && !onPage.has(k.key));
  const group = (title: string, ks: CatKey[]) => ks.length ? `<div class="sub">${title} (${ks.length})</div>` + ks.map((k) => optRow(rawi, k, null, r)).join("") : "";
  const all = `<details class="all"${r.pack ? "" : " open"}><summary>All options (${rest.length} more)</summary>` +
    group("Rāwī-wide", rest.filter((k) => k.scope !== "place")) +
    group("Places (uṣūl)", rest.filter((k) => k.scope === "place" && k.kind === "usul")) +
    group("Farsh", rest.filter((k) => k.kind === "farsh")) + `</details>`;
  if (!r.pack) {
    body = `<div class="psec"><h3>On this page</h3><div class="empty">Options are unavailable here: farsh is not built past page ${lastPackPage(rawi)}.</div></div>`;
  } else {
    const rk = r.keys.filter((k) => k.cat.scope !== "place"), pl = r.keys.filter((k) => k.cat.scope === "place");
    body = `<div class="psec"><h3>On this page (${r.keys.length})</h3>` +
      (r.keys.length ? "" : `<div class="empty">No option of ${esc(NAMES[rawi])} on this page.</div>`) +
      (rk.length && pl.length ? `<div class="sub">Rāwī-wide</div>` : "") + rk.map((k) => optRow(rawi, k.cat, k, r)).join("") +
      (pl.length ? `<div class="sub">This page's places</div>` : "") + pl.map((k) => optRow(rawi, k.cat, k, r)).join("") + `</div>`;
  }
  const open = panelBody.querySelector("details.all")?.hasAttribute("open");
  const scroll = panel.scrollTop;
  panelBody.innerHTML = head + body + (rest.length ? all : "");
  if (open !== undefined) panelBody.querySelector("details.all")?.toggleAttribute("open", open || !r.pack);
  panel.scrollTop = scroll;
  handle.textContent = r.pack ? `Options · ${r.keys.length} on this page${nSet ? ` · ${nSet} set` : ""}` : "Options · none on this page";
  panelBody.querySelector<HTMLButtonElement>("[data-reset-all]")?.addEventListener("click", () => { lastKey = null; choices[rawi] = {}; toggleAt = performance.now(); draw(); });
}
panelBody.addEventListener("click", (e) => {
  const b = (e.target as HTMLElement).closest("button");
  if (!b) return;
  const rawi = rawiSel.value;
  if (b.dataset.key !== undefined) {
    const k = keyOf(rawi, b.dataset.key)!;
    const pk = current[current.length - 1]?.keys.find((x) => x.cat.key === k.key);
    const list = rowWujuh(k, pk?.here ?? null);
    const w = list[+b.dataset.w!];
    lastKey = k.key;
    // the page's (or, off the page, the catalogue's) default: no entry in the choice
    const def = pk ? pk.here[0] : k.wujuh[0].wajh;
    setChoice(rawi, { [k.key]: w === def ? null : w });
  } else if (b.dataset.reset !== undefined) {
    setChoice(rawi, { [b.dataset.reset]: null });
  } else if (b.dataset.go !== undefined) {
    const key = b.closest(".opt")!.id.slice(4);
    go(+b.dataset.go);
    setTimeout(() => flash(key), 50);
  }
});

function flash(key: string) {
  const el = document.getElementById(`opt-${key}`);
  if (!el) return;
  setSheet(true);
  if (matchMedia("(max-width: 960px)").matches) card.hidden = true;   // the sheet and the card share the screen
  // scroll the panel only (scrollIntoView would move the page too)
  panel.scrollTo({ top: el.offsetTop - panel.clientHeight / 3, behavior: "smooth" });
  el.classList.add("flash");
  setTimeout(() => el.classList.remove("flash"), 1600);
}

// --- the word card ----------------------------------------------------------------------------------------------

/** The word's verse in the rāwī's own numbering, where it is not the slot's (Ḥafṣ's) verse. */
function verseNote(v: PageView, slot: string): string {
  const [s, a] = slot.split(":");
  const n = verseOf(v, slot);
  if (n == null || String(n) === a.replace(/[a-h]$/, "")) return "";
  return `<div class="note">Āyah ${s}:${n} in ${esc(NAMES[v.rawi] ?? v.rawi)}'s numbering (${esc(v.ayah_count)}); Ḥafṣ ${s}:${esc(a)}</div>`;
}

let cardAt: { x: number; y: number; rawi: string } | null = null;
function closeCard() { card.hidden = true; if (selected) { selected = null; paint(); } }
function openCard(slot: string) {
  const r = current.find((x) => x.rawi === (cardAt?.rawi ?? rawiSel.value)) ?? current[current.length - 1];
  const it = r.view.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((x): x is Extract<Item, { t: "word" }> => x.t === "word" && x.slot === slot);
  if (!it) { card.hidden = true; return; }
  const rules = r.view.rules.filter((x) => x.slot === slot);
  const ch = r.base && changedSlots(r.base, r.view).has(slot) && r.showing === "choice";
  const onPage = new Set(r.keys.map((k) => k.cat.key));
  const items = rules.map((x) => {
    const k = keyOf(r.rawi, `${x.cat}@${slot}`) ?? keyOf(r.rawi, x.cat);
    const link = k && onPage.has(k.key) ? ` <a data-opt="${esc(k.key)}">option</a>` : "";
    const cites = k ? citesOf(k, x.wajh) : "";
    return `<li><code>${esc(x.cat)}</code>${k && k.key !== x.cat ? ` (<code>${esc(k.key)}</code>)` : ""}: ${wajhText(k, x.wajh)}` +
      `${x.differs ? `<span class="tag">differs from Ḥafṣ</span>` : ""}${cites ? `<div class="cites">${esc(cites)}</div>` : ""}${link}</li>`;
  });
  const fk = keyOf(r.rawi, `farsh:${slot}`);
  if (fk) {
    items.push(`<li><code>${esc(fk.key)}</code>: farsh khulf, ${fk.wujuh.length} wujūh${fk.wujuh.map((w) => ` ${wordSVG(w.wajh)}`).join("")}` +
      `<div class="cites">${esc(citesOf(fk))}</div>${onPage.has(fk.key) ? ` <a data-opt="${esc(fk.key)}">option</a>` : ""}</li>`);
  } else if (it.farsh) {
    items.push(`<li>A farsh word of ${esc(NAMES[r.rawi])} here (no choice).</li>`);
  }
  card.innerHTML = `<div class="ch">${wordSVG(drawnText(it))}<span class="slot">${esc(slot)}</span><button aria-label="Close">✕</button></div>` +
    verseNote(r.view, slot) +
    (it.hafs && it.hafs !== it.text ? `<div class="hafs">Ḥafṣ ${wordSVG(it.hafs)}</div>` : "") +
    (it.text == null ? `<div class="note">No written text for this rāwī here; Ḥafṣ's is drawn in grey.</div>` : "") +
    (ch ? `<div class="note"><span class="tag">changed by your choices</span></div>` : "") +
    (items.length ? `<ul>${items.join("")}</ul>` : `<div class="note">No rule on this word.</div>`);
  card.hidden = false;
  if (cardAt && matchMedia("(min-width: 961px)").matches) {
    const w = card.offsetWidth, h = card.offsetHeight;
    card.style.left = `${Math.min(innerWidth - w - 12, Math.max(12, cardAt.x + 12))}px`;
    // below the word, or above it when there is no room below
    const below = cardAt.y + 24, above = cardAt.y - 40 - h;
    card.style.top = `${below + h + 12 <= innerHeight ? below : Math.max(12, above)}px`;
  }
  card.querySelector("button")!.addEventListener("click", closeCard);
  card.querySelectorAll<HTMLElement>("[data-opt]").forEach((a) => a.addEventListener("click", () => flash(a.dataset.opt!)));
}

await draw();
