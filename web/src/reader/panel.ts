/** The Choices tab: every option the rāwī has on the page, pressed, explained and searched. */
import { compareSlots } from "../edition.ts";
import { verseOf, type PageView, type Item, type ViewRule } from "../layout.ts";
import { wordPlace, placeLine, cardRules } from "../card.ts";
import { seal } from "../letters.ts";
import { stepTo } from "../roving.ts";
import { maddLength } from "../labels.ts";
import { farshSaid, saidLabeller } from "../labels_said.ts";
import { changedSlots, indices, farshText } from "../pack.ts";
import { compareReadings } from "../compare.ts";
import { surahPlaces, placeAsked, foldArabic, foldLatin } from "../nav.ts";
import { sameChosen, withoutSet, type lentChoices, type Chosen } from "../sets.ts";
import { said, t, isArabic, term, saidCites, num, differSaid } from "../i18n.ts";
import { esc } from "../a11y.ts";
import { apartLine, readSoHtml, tariqHtml } from "../beside.ts";
import { standing } from "../ways.ts";
import { citeLine, placeOf, rowWujuh, ayahOf, offered, readingChoice, type CatKey, type PageKey } from "../options.ts";
import { offer, open, press } from "../settle.ts";
import * as mg from "../margin.ts";
import { panelBody, panel, $, optBtn, rawiSel, live, across } from "./dom.ts";
import { still } from "../theme.ts";
import type { Reading } from "./types.ts";
import { state } from "./state.ts";
import { holdFlash } from "./flash.ts";
import { catalogues, ways, site, NAMES, pairNames } from "./book.ts";
import { wordSVG, featureLabel, wajhText, itemSVG, ruleSaid } from "./words.ts";
import { keyOf, rowShahid, openVerses } from "./shawahid.ts";
import { column, inMargin, lineEnds, fitMargin, SEGMENT_CHARS, setMargin, openKey } from "./sheet.ts";
import { setsHtml, nameSet, saveSet, chosenNow, keepSets } from "./sets.ts";
import { nextDiffering } from "./legend.ts";
import { joined, setName, keyName } from "./notes.ts";

/** What this asks of the rest of the reader. */
export interface PanelDeps {
  atStop: Record<string, Readonly<Record<string, string>>>;
  cardFrom: (back: () => HTMLElement | null, hit: { slot: string; r: Reading; }) => void;
  cardHolds: () => { keys: boolean; } | null;
  choices: Record<string, Record<string, string>>;
  draw: () => Promise<void>;
  endStop: () => void;
  focusAt: (box: HTMLElement, selector: string, i: number, other: string) => void;
  jump: (page: number, seek?: { page: number; words: (v: PageView) => string[]; } | null, slot?: string | undefined) => void;
  leftOut: Map<string, [key: string, wajh: string][]>;
  lent: ReturnType<typeof lentChoices>;
  partsOf: (r: Reading) => Reading[];
  setRawi: (id: string) => Promise<void>;
  showLinkNote: (html: string | null) => void;
  wordOf: (v: PageView, slot: string) => Extract<Item, { t: "word" }> | undefined;
}
let atStop: PanelDeps["atStop"];
let cardFrom: PanelDeps["cardFrom"];
let cardHolds: PanelDeps["cardHolds"];
let choices: PanelDeps["choices"];
let draw: PanelDeps["draw"];
let endStop: PanelDeps["endStop"];
let focusAt: PanelDeps["focusAt"];
let jump: PanelDeps["jump"];
let leftOut: PanelDeps["leftOut"];
let lent: PanelDeps["lent"];
let partsOf: PanelDeps["partsOf"];
let setRawi: PanelDeps["setRawi"];
let showLinkNote: PanelDeps["showLinkNote"];
let wordOf: PanelDeps["wordOf"];

// --- the options panel ----------------------------------------------------------------------------------------

/** The reader set or cleared something: `next` is the whole explicit choice; done once the page is drawn by it. */
export function setExplicit(rawi: string, next: Record<string, string>, back: typeof state.undo = null) {
  const before = state.current[0]?.view;
  state.toggleAt = performance.now();
  state.undo = back;
  endStop();
  state.why = null;
  leftOut.delete(rawi);
  if (!state.tour && lent.keep(rawi)) showLinkNote(null);
  choices[rawi] = next;
  holdFlash();
  // (the first opening draws its step after this, and asks then)
  return draw().then(() => { if (before && !state.tour) showChanged(before); });
}
/** After a choice: where the first word it changed is not in the part of the page shown, the cut moves to it
 *  (src/margin.ts `seek`). */
export function showChanged(before: PageView) {
  const r = state.current[0];
  if (column() || !(state.tour || inMargin() === "choices") || !r) return;
  const changed = changedSlots(before, r.view), { ends, lines } = lineEnds(changed);
  const to = mg.seek(lines.map((l) => l.line), ends, state.shownPart);
  if (to === null) return;
  state.held = { page: r.page, slot: lines.find((l) => l.line === to)!.slot };
  fitMargin();
}
/** The whole choice replaced, with a way back. */
function replaceAll(rawi: string, to: Chosen, said: string) {
  const was: Chosen = { choices: choices[rawi] ?? {}, atStop: atStop[rawi] ?? {} };
  const put = (c: Chosen, back: typeof state.undo) => { atStop[rawi] = { ...c.atStop }; setExplicit(rawi, { ...c.choices }, back); };
  put(to, { rawi, said, back: () => put(was, null) });
}
const cleared = (rawi: string, keys: readonly string[]): Record<string, string> =>
  Object.fromEntries(Object.entries(choices[rawi] ?? {}).filter(([k]) => !keys.includes(k)));

/** What a row is drawn from: the page's key (if the page has it), the wajh read, and the keys it follows. */
function rowState(k: CatKey, pk: PageKey | null, r: Reading): { sel: string; follows: string[] } {
  const own = choices[r.rawi] ?? {};
  let sel = r.settled.choice[k.key] ?? k.wujuh[0].wajh;
  const on = pk ? partsOf(r).find((x) => x.keys.includes(pk)) ?? r : r;   // (of free text, the page that has the key)
  if (pk) sel = on.showing === "choice" ? pk.here[indices(on.pack, on.pageChoice)[pk.index]] ?? pk.here[0] : pk.here[0];
  if (Object.hasOwn(own, k.key)) return { sel, follows: [] };
  let follows = r.settled.followed[k.key] ?? [];
  // a stop's form that was not chosen is the one the set options allow (src/pack.ts `stopForm`)
  if (k.kind === "waqf" && pk && sel !== pk.here[0]) {
    const stops = catalogues.get(r.rawi)!.constraints.enforced.filter((c) => c.binds.some((b) => b.at_stop));
    follows = Object.keys(own).filter((e) => e !== k.key && stops.some((c) => c.cats.includes(e)));
  }
  return { sel, follows };
}

/** The line under a row for a dimmed wajh: why, its cite, and the switch that clears what is in the way. */
function whyOf(k: CatKey, pk: PageKey | null, rawi: string, w: string): { text: string; cites: string; blockers: string[] | null } | null {
  if (pk && !pk.here.includes(w)) return { text: t("Not on this page."), cites: "", blockers: null };
  const own = choices[rawi] ?? {};
  const o = offer(catalogues.get(rawi)!, own, k.key, w);
  if (o.open) return null;
  // of a reading's ways: no one way has this with what is set. The books are named, their pages are under "Read so in"
  const text = o.apart ? apartLine(joined(o.apart.with.map((e) => setName(rawi, e, own[e] ?? ""))), o.apart.ways, joined)
    : o.blockers?.length ? t("Not read with {0}.", joined(o.blockers.map((e) => setName(rawi, e, own[e])))) : t("Not read by this rāwī.");
  return { text, cites: o.apart ? "" : citeLine(o.cites), blockers: o.blockers };
}

export const cap = (s: string) => s.charAt(0).toLocaleUpperCase() + s.slice(1);

/** A way as it is shown in a choice: a madd length by its alifs and short name, any other by its label in the
 *  interface's language, a farsh way by its word; `said`, the same in words for a screen reader. */
export function wayShown(k: CatKey, w: string): { html: string; said: string; name: string; chars: number } {
  if (k.kind === "farsh") return { html: wordSVG(farshText(w)) + featureLabel(w, "en"), said: farshSaid(w), name: farshSaid(w), chars: 0 };
  const l = k.labels?.[w], en = l?.en ?? "", all = (isArabic() ? l?.ar || en : en || l?.ar) || w;
  const madd = maddLength(en);
  const text = madd ? (isArabic() ? (l?.ar || madd.name).split(/ \/| \(/)[0] : madd.name) : all;
  return { html: (madd ? alifs(madd.alifs) : "") + `<span class="t">${esc(text)}</span>`, said: all, name: madd ? text : all, chars: text.length };
}
/** A length drawn as the alifs it is counted in. */
const alifs = (n: number) => `<svg class="alifs" viewBox="0 0 ${n * 7 - 3} 16" style="width:${n * 7 - 3}px" aria-hidden="true">` +
  Array.from({ length: n }, (_, i) => `<path d="M${i * 7} 1.5L${i * 7 + 4} 0L${i * 7 + 3.4} 16H${i * 7 + 0.6}Z"/>`).join("") + `</svg>`;

export function optRow(k: CatKey, pk: PageKey | null, r: Reading): string {
  const rawi = r.rawi, cat = catalogues.get(rawi)!;
  const own = choices[rawi] ?? {};
  const chosen = own[k.key];
  const here = pk?.here ?? null;
  const { sel, follows } = rowState(k, pk, r);
  const name = k.kind === "farsh" ? "" : `<span class="kl">${esc(cap(term(k.label ?? "")))}</span>`;
  const word = k.scope === "place" && k.slot ? `<span class="word">${wordSVG(k.word)}<span class="where">${esc(said(placeOf(k)))}</span></span>` : "";
  const sub = k.sublabel ? `<span class="sublabel">${esc(term(k.sublabel))}</span>` : "";
  const head = `<div class="opt-h"><h4>${name}${word}${sub}</h4>` +
    (chosen !== undefined ? `<button class="reset" data-reset="${esc(k.key)}">${t("Reset")}</button>` : "") + `</div>`;
  const wuj = rowWujuh(k, here);
  const shown = wuj.map((w) => wayShown(k, w));
  // two or three short ways stand side by side; longer ones, or more, are rows with a dot
  const seg = wuj.length >= 2 && wuj.length <= 3 && shown.every((x) => x.chars <= SEGMENT_CHARS);
  const ways = wuj.map((w, i) => {
    const absent = here !== null && !here.includes(w);
    const off = absent || (w !== sel && !open(cat, own, k.key, w));
    const isDef = here ? w === here[0] : i === 0;
    // (said only where it is news: what is pressed is not the default, or the page's default is its own)
    const def = !isDef ? "" : here && here[0] !== k.wujuh[0].wajh ? t("default on this page") : sel !== w ? t("default") : "";
    return `<button role="radio" aria-checked="${w === sel}" data-key="${esc(k.key)}" data-w="${i}"${off ? ` aria-disabled="true"` : ""}` +
      // (the group is one Tab stop, on the way that is read)
      ` tabindex="${w === sel || (!wuj.includes(sel) && i === 0) ? 0 : -1}" aria-label="${esc(def ? `${shown[i].said}${t(", ")}${def}` : shown[i].said)}">` +
      `${seg ? "" : `<span class="dot" aria-hidden="true"></span>`}${shown[i].html}${def ? `<span class="def">${def}</span>` : ""}</button>`;
  }).join("");
  let line = "";
  if (state.why && state.why.rawi === rawi && state.why.key === k.key && state.why.w < wuj.length) {
    const y = whyOf(k, pk, rawi, wuj[state.why.w]);
    if (y) line = `<div class="why">${esc(y.text)}${y.cites ? ` <span class="cites">${esc(saidCites(y.cites))}</span>` : ""}` +
      `${y.blockers?.length ? ` <button class="link" data-switch="${esc(k.key)}" data-to="${state.why.w}">${t("Switch")}</button>` : ""}</div>`;
  }
  const notes: string[] = [];
  const at = wuj.indexOf(sel);
  if (follows.length && at >= 0) notes.push(t("{0} follows your {1}.", `<b>${esc(cap(shown[at].name))}</b>`, esc(joined(follows.map((e) => keyName(keyOf(rawi, e)))))));
  if (k.kind === "waqf" || pk?.stopOnly) notes.push(t("Applies to a sūrah’s last word, where the reading stops."));
  if (pk && pk.slots.length === 0) notes.push(t("Changes nothing on this page by itself."));
  if (!k.switchable) notes.push(t("Only some pages offer a choice here."));
  if (here && chosen !== undefined && !here.includes(chosen)) notes.push(`<span class="warn">${t("Your choice, {0}, is not on this page, so the default is read here.", wajhText(k, chosen))}</span>`);
  const ex = !pk ? (k.visible_on.length ? `<button class="ex" data-go="${k.visible_on[0]}">${t("Show an example (page {0})", k.visible_on[0])}</button>`
    : `<div class="note">${t("No page shows a visible change.")}</div>`) : "";
  return `<div class="opt" id="opt-${esc(k.key)}">${head}` +
    `<div class="${seg ? "seg" : "dots"}" role="radiogroup" aria-label="${esc(k.label ? cap(term(k.label)) : k.slot ? t("farsh {0}", said(placeOf(k))) : t("option"))}">${ways}</div>` +
    notes.map((n) => `<div class="note">${n}</div>`).join("") + line +
    rowShahid(k, rawi) + ex + `</div>`;
}

// --- the other options: three folded groups and a filter ---------------------------------------------------------

/** What the reader has open and typed, kept across redraws. */
let allOpen = false;
/** "Read so in …" opened. */
let readSoOpen = false;
const openGroups = new Set<string>();
let optFilter = "";
/** A filter with no more matches than this opens its groups by itself. */
const FILTER_OPENS = 40;

/** A sūrah, or sūrah:āyah, as typed into the filter. */
const PLACE_TYPED = /^\d+(:\d*)?$/u;
/** The sūrahs named last: every option is held to the one query. */
let namedFor: [q: string, places: string[]] = ["", []];
/** The places a filter asks for: the numbers typed, else those of the sūrahs it names. */
function placesTyped(q: string): string[] {
  if (PLACE_TYPED.test(q)) return [q];
  if (namedFor[0] !== q) namedFor = [q, surahPlaces(site.surahs, q)];
  return namedFor[1];
}
/** Does an option match the filter: a sūrah, by number or name, or sūrah:āyah (either numbering), an Arabic word (vowel
 *  marks ignored), else its name. */
function matches(k: CatKey, q: string): boolean {
  if (PLACE_TYPED.test(q)) return !!k.slot && placeAsked(q, ayahOf(k.slot), k.verse);
  if (!!k.slot && placesTyped(q).some((p) => placeAsked(p, ayahOf(k.slot!), k.verse))) return true;
  if (/[\u0600-\u06ff]/u.test(q)) {
    const words = [k.word ?? "", k.label ?? "", k.sublabel ?? "", ...(isArabic() ? [term(k.label ?? ""), term(k.sublabel ?? "")] : []), ...(k.kind === "farsh" ? k.wujuh.map((w) => farshText(w.wajh)) : [])];
    return words.some((w) => foldArabic(w).includes(foldArabic(q)));
  }
  return foldLatin(`${k.label ?? ""} ${k.sublabel ?? ""}`).includes(foldLatin(q));
}

/** The catalogue's options the page does not have. */
function others(r: Reading): CatKey[] {
  const onPage = new Set(r.keys.map((k) => k.cat.key));
  return catalogues.get(r.rawi)!.keys.filter((k) => offered(k) && !onPage.has(k.key));
}
/** What the groups under "All choices" hold: the options the page does not have, and for a place typed or named every one there,
 *  the page's own among them (one of the whole muṣḥaf is at the words of the page it can change). */
function listedKeys(r: Reading, q: string): CatKey[] {
  const places = placesTyped(q);
  if (!places.length) return others(r).filter((k) => !q || matches(k, q));
  const here = new Set(r.keys.filter((k) => k.slots.some((slot) => places.some((p) => placeAsked(p, ayahOf(slot), verseOf(r.view, slot))))).map((k) => k.cat.key));
  return catalogues.get(r.rawi)!.keys.filter((k) => offered(k) && (here.has(k.key) || matches(k, q)));
}
/** A row of those groups. One of the page's own has its row above already, which keeps the id. */
const listedRow = (r: Reading, k: CatKey): string => {
  const pk = r.keys.find((x) => x.cat.key === k.key) ?? null;
  return pk ? optRow(k, pk, r).replace(` id="opt-`, ` data-row="`) : optRow(k, null, r);
};
const GROUPS: [id: string, title: () => string, has: (k: CatKey) => boolean][] = [
  ["rawi", () => t("Through the whole muṣḥaf"), (k) => k.scope !== "place"],
  ["places", () => t("At one place only (uṣūl)"), (k) => k.scope === "place" && k.kind === "usul"],
  ["farsh", () => t("At one word only (farsh)"), (k) => k.kind === "farsh"],
];
function groupsHtml(r: Reading): string {
  const q = optFilter.trim();
  const found = listedKeys(r, q);
  if (!found.length) return `<div class="empty">${t("No option matches “{0}”.", esc(q))}</div>`;
  return GROUPS.map(([id, title, has]) => {
    const ks = found.filter(has);
    if (!ks.length) return "";
    const isOpen = openGroups.has(id) || (q !== "" && found.length <= FILTER_OPENS);
    return `<details class="grp" data-g="${id}"${isOpen ? " open" : ""}><summary>${title()} (${num(ks.length)})</summary>` +
      `<div class="rows">${isOpen ? ks.map((k) => listedRow(r, k)).join("") : ""}</div></details>`;
  }).join("");
}

/** The control of the panel that has the focus, as a selector that finds it again after a redraw. */
function panelFocus(): string | null {
  const a = document.activeElement as HTMLElement | null;
  if (!a || !panelBody.contains(a)) return null;
  if (a.id) return `#${a.id}`;
  const q = (v: string) => CSS.escape(v);
  if (a.dataset.key !== undefined) return `[data-key="${q(a.dataset.key)}"][data-w="${a.dataset.w}"]`;
  if (a.dataset.switch !== undefined) return `[data-key="${q(a.dataset.switch)}"][data-w="${a.dataset.to}"]`;
  if (a.dataset.reset !== undefined) return `[data-key="${q(a.dataset.reset)}"][aria-checked="true"]`;
  if (a.dataset.set !== undefined) return `[data-set="${a.dataset.set}"]`;
  if (a.dataset.tariq !== undefined) return `[data-tariq="${q(a.dataset.tariq)}"]`;
  if (a.dataset.undo !== undefined) return "[data-undo]";
  if (a.dataset.keyLink !== undefined) return "[data-key-link]";
  if (a.dataset.diff !== undefined) return `[data-diff="${q(a.dataset.diff)}"]`;
  if (a.tagName === "SUMMARY" && a.parentElement!.classList.contains("readso")) return "details.readso > summary";
  const g = a.closest<HTMLElement>("details.grp")?.dataset.g;
  if (a.tagName === "SUMMARY") return g ? `details[data-g="${g}"] > summary` : "details.all > summary";
  return a.dataset.resetAll !== undefined ? "[data-reset-all]" : null;
}

/** For a rāwī with other ways, at the head of the choices: the switch, and while such a reading is shown its warning and
 *  the ways that give it (src/beside.ts). */
function tariqOf(r: Reading): string {
  const tree = ways();
  if (!tree) return "";
  const cat = catalogues.get(r.rawi)!, w = cat.relations?.ways;
  let readSo = "";
  if (w && !r.refusal) {
    const whole = readingChoice(cat, r.settled.choice);
    readSo = readSoHtml(standing(w, (k) => whole[k]), w.ways.length, readSoOpen, joined);
  }
  return tariqHtml(r.rawi, tree.besides) + readSo;
}
export function renderPanel(r: Reading) {
  const rawi = r.rawi, name = NAMES[rawi] ?? rawi;
  const nSet = Object.keys(choices[rawi] ?? {}).length + Object.keys(atStop[rawi] ?? {}).length;
  const head = `<div class="ph"><span class="count">${nSet ? t("{0} changed from {1}’s default", nSet, esc(name)) : t("{0}’s default reading", esc(name))}</span>` +
    `<button data-reset-all ${nSet ? "" : "disabled"}>${t("Reset all")}</button></div>` +
    (state.undo?.rawi === rawi ? `<div class="undone" role="status"><span>${esc(state.undo.said)}</span><button data-undo>${t("Undo")}</button></div>` : "");
  const rest = others(r).length;
  const all = `<details class="all"${allOpen ? " open" : ""}><summary><span>${t("All of {0}’s choices", esc(name))}</span><span class="n">${t("{0} more", rest)}</span></summary>` +
    `<div class="filter"><input type="search" id="opt-filter" autocomplete="off" spellcheck="false" aria-label="${t("Filter the other options")}" ` +
    `placeholder="${t("Name, sūrah:āyah, or a word")}" value="${esc(optFilter)}"></div><div id="opt-groups">${rest ? groupsHtml(r) : ""}</div></details>`;
  const rk = r.keys.filter((k) => k.cat.scope !== "place"), pl = r.keys.filter((k) => k.cat.scope === "place");
  const body = `<div class="psec"><h3 class="sr-only">${t("On this page")} (${num(r.keys.length)})</h3>` +
    (r.keys.length ? "" : `<div class="empty">${t("No option of {0} on this page.", esc(name))}</div>`) +
    (rk.length ? `<div class="sub sr-only">${t("Through the whole muṣḥaf")}</div>` : "") + rk.map((k) => optRow(k.cat, k, r)).join("") +
    (pl.length ? `<div class="sub">${t("At one place only")}</div>` : "") + pl.map((k) => optRow(k.cat, k, r)).join("") + `</div>`;
  const focus = panelFocus(), had = panelBody.contains(document.activeElement) ? (document.activeElement as HTMLElement) : null;
  const setting = !!had && (had.id === "set-name" || had.dataset.setSave !== undefined || had.dataset.setCancel !== undefined);
  const field = document.activeElement, caret = field instanceof HTMLInputElement && panelBody.contains(field) ? field.selectionStart : null;
  const scroll = panel.scrollTop;
  // (what the marks on the page mean: met where they are)
  const key = `<div class="kfoot"><button type="button" class="link" data-key-link>${t("Key")}</button></div>`;
  panelBody.innerHTML = diffsHtml() + tariqOf(r) + head + body + setsHtml(rawi) + (rest ? all : "") + key;
  panel.scrollTop = scroll;
  if (focus) {
    const el = panelBody.querySelector<HTMLElement>(focus);
    el?.focus({ preventScroll: true });
    if (el instanceof HTMLInputElement && caret !== null) el.setSelectionRange(caret, caret);
  }
  // the control pressed is gone, or shut: its nearest (never the document's body)
  if (had && !panelBody.contains(document.activeElement)) {
    for (const sel of [...(setting ? ["[data-set-new]", `.set[aria-pressed="true"]`] : []), "[data-undo]", "[data-reset-all]:not([disabled])", `.opt [aria-checked="true"]`, "[data-set-new]"]) {
      const el = panelBody.querySelector<HTMLElement>(sel);
      if (el) { el.focus({ preventScroll: true }); break; }
    }
  }
  // how many choices this page has: the foot line's button and the tab; comparing, the tab is the differences'
  const n = r.keys.length, differs = state.cmpRawi ? state.current[0]?.differs?.size ?? 0 : null;
  $("mtab-label").textContent = differs === null ? t("Choices") : t("Differences");
  $("mtab-n").textContent = differs !== null ? num(differs) : n ? num(n) : "";
  optBtn.textContent = !n ? t("Choices") : n === 1 ? t("1 choice") : t("{0} choices", n);
  optBtn.setAttribute("aria-label", `${t("{0} on this page", optBtn.textContent!)}${nSet ? `${t(", ")}${t("{0} set", nSet)}` : ""}`);
  fitMargin();
}
/** The row of the differences the keys are on, or were last: the list's one Tab stop. */
let diffAt: string | null = null;
/** A word's āyah in the rāwī's numbering, as its card's place line begins. */
const ayahRef = (v: PageView, slot: string): string => {
  const p = wordPlace(v, slot);
  return said(placeLine({ ...p, word: null, hafs: p.ayah === null ? p.hafs : `${p.surah}:${p.ayah}` }, undefined));
};
/** A rule that tells two readers apart at a word, as the card names it: its name and each one's value ("—" where he has no
 *  line of it and the view does not say what he reads). */
function ruleRow(a: Reading, b: Reading, x: ViewRule | null, y: ViewRule | null): { head: string; mine: string; his: string } {
  const side = (r: Reading, o: Reading, rule: ViewRule | null) => {
    if (!rule) return null;
    // (a value read off the other's line is named by his key)
    const k = keyOf(r.rawi, `${rule.cat}@${rule.slot}`) ?? keyOf(r.rawi, rule.cat) ?? keyOf(o.rawi, `${rule.cat}@${rule.slot}`) ?? keyOf(o.rawi, rule.cat);
    const own = !k && r.stops?.slots.has(rule.slot) ? r.stops.bundle?.rule_names?.[rule.cat]?.[rule.wajh] : undefined;
    return ruleSaid(k, rule, saidLabeller(catalogues.get(r.rawi)!), own);
  };
  const m = side(a, b, x), h = side(b, a, y), head = m?.head || h?.head || "";
  // (the catalogue's "name · value" under a head that says the name already: the value alone)
  const value = (s: typeof m) => (!s ? "—" : head && !s.head ? s.name.replace(/^[^·<]* · /, "") : s.name);
  return { head, mine: value(m), his: value(h) };
}
/** Two words written differently: by name, the rules that set one of the two apart (what differs from Ḥafṣ in it and is
 *  not so in the other), each rule once. */
function apartBy(a: Reading, b: Reading, x: Extract<Item, { t: "word" }>, y: Extract<Item, { t: "word" }>): string[] {
  const side = (r: Reading, w: Extract<Item, { t: "word" }>) => cardRules(r.view, w).filter((rule) => rule.differs).map((rule) => ({ id: `${rule.cat}:${rule.wajh}`, r, rule }));
  const m = side(a, x), h = side(b, y), ids = (s: typeof m) => new Set(s.map((e) => e.id)), in1 = ids(m), in2 = ids(h);
  const names = new Map<string, string>();
  for (const { r, rule } of [...m.filter((e) => !in2.has(e.id)), ...h.filter((e) => !in1.has(e.id))]) {
    // (the rule's name alone, without the way it is read)
    const name = saidLabeller(catalogues.get(r.rawi)!)(rule)?.legend.split(" · ")[0];
    if (name && !names.has(rule.cat)) names.set(rule.cat, name);
  }
  // (a word of the farsh has no rule of the uṣūl to name)
  if (!names.size && (x.farsh || y.farsh)) return [t("farsh")];
  return [...names.values()];
}
/** Comparing: the words of this page the two read differently, under each reader's seal and name, a pair to a row with
 *  its āyah, over the choices; a press opens the word's card on both pages. */
function diffsHtml(): string {
  const r = state.current[0];
  if (!state.cmpRawi || !r?.differs || !r.beside) return "";
  const other = r.beside.view, otherRawi = r.beside.rawi;
  const unlike = compareReadings(r.view, other);
  const rows = [...r.differs].sort(compareSlots).flatMap((slot) => {
    const a = wordOf(r.view, slot), b = wordOf(other, slot);
    return a && b ? [{ slot, a, b }] : [];
  });
  const at = rows.some((x) => x.slot === diffAt) ? diffAt : rows[0]?.slot;
  const beside = r.beside, [mine, his] = pairNames(r.rawi, beside.rawi);
  const pairs = rows.map(({ slot, a, b }) => {
    const ref = ayahRef(r.view, slot);
    // two written the same: the rules that tell them apart, each reader's value under his form
    const u = unlike.get(slot), how = u && !u.written ? u.rules.map(([x, y]) => ruleRow(r, beside, x, y)) : [];
    // (said: which word is whose, and every row's rule, by name)
    const heard = u?.written ? apartBy(r, beside, a, b)
      : how.map((h) => `${h.head.replace(/<[^>]*>/g, "")}${h.head ? ": " : ""}${mine} ${h.mine}${t(", ")}${his} ${h.his}`.replace(/<[^>]*>/g, ""));
    return `<button data-diff="${esc(slot)}" tabindex="${slot === at ? 0 : -1}" aria-label="${esc([ref, `${mine}: ${a.text ?? ""}`, `${his}: ${b.text ?? ""}`, ...heard].join(t(", ")))}"><span class="ref">${esc(ref)}</span>` +
      `<span class="m">${itemSVG(a)}</span><span class="o">${itemSVG(b)}</span>` +
      how.map((h) => `${h.head ? `<b>${h.head}</b>` : ""}<span class="vm">${h.mine}</span><span class="vo">${h.his}</span>`).join("") + "</button>";
  }).join("");
  const whose = (id: string, on: boolean) => `<span>${seal(id, on)}<b>${esc(NAMES[id] ?? id)}</b></span>`;
  const n = r.differs.size;
  return `<div class="diffs"><p>${differSaid(n, `<b>${num(n)}</b>`)}</p>` +
    (pairs ? `<div class="dhead" aria-hidden="true"><span></span>${whose(r.rawi, true)}${whose(r.beside.rawi, false)}</div>` +
      `<div class="pairs">${pairs}</div><p class="note">${t("Press a word to see it on both pages with what rules it.")}</p>` : "") +
    `<div class="nextbar"><button data-next-diff><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg>${t("Next page where they differ")}</button>` +
    `<p class="note" id="diff-next-msg" role="status"></p></div></div>` +
    `<h3 class="ph-h">${t("{0}’s choices", esc(NAMES[r.rawi] ?? r.rawi))}</h3>`;
}
export function closeWhy() {
  if (!state.why) return;
  state.why = null;
  panelBody.querySelector(".why")?.remove();
}
/** The row's key, its page key and the wajh of its button `i`, for the rāwī read. */
function rowOf(key: string, i: number): { k: CatKey; pk: PageKey | null; w: string } {
  const k = keyOf(rawiSel.value, key)!;
  const pk = state.current[0]?.keys.find((x) => x.cat.key === key) ?? null;
  return { k, pk, w: rowWujuh(k, pk?.here ?? null)[i] };
}

export function flash(key: string) {
  const el = document.getElementById(`opt-${key}`);
  if (!el) return;
  const word = state.margin.card ? state.selected : null, asked = cardHolds();
  setMargin(mg.openTab(state.margin, "choices", column()));
  if (asked) { state.cardBack = null; el.querySelector<HTMLElement>(`[aria-checked="true"], button`)?.focus({ preventScroll: true }); }
  if (word) { state.held = { page: state.current[0].page, slot: word }; fitMargin(); }
  // scroll the pane only (scrollIntoView would move the page too)
  panel.scrollTo({ top: panel.scrollTop + el.getBoundingClientRect().top - panel.getBoundingClientRect().top - panel.clientHeight / 3, behavior: still() ? "auto" : "smooth" });
  el.classList.add("flash");
  setTimeout(() => el.classList.remove("flash"), 1600);
}

/** Takes what the section asks for. */
export function initPanel(deps: PanelDeps) {
  ({ atStop, cardFrom, cardHolds, choices, draw, endStop, focusAt, jump, leftOut, lent, partsOf, setRawi, showLinkNote, wordOf } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountPanel() {
  panelBody.addEventListener("click", (e) => {
    const at = e.target as HTMLElement;
    const rawi = rawiSel.value;
    const sum = at.closest("summary");
    if (sum) {   // (before the fold opens or shuts: its rows are drawn when it opens)
      closeWhy();
      const d = sum.parentElement as HTMLDetailsElement, g = d.dataset.g, v = d.dataset.v;
      if (v !== undefined) { if (d.open) openVerses.delete(v); else openVerses.add(v); return; }
      if (d.classList.contains("readso")) { readSoOpen = !d.open; return; }
      if (!g) { allOpen = !d.open; return; }
      if (d.open) { openGroups.delete(g); return; }
      openGroups.add(g);
      const rows = d.querySelector(".rows")!, r = state.current[0], q = optFilter.trim();
      const has = GROUPS.find(([id]) => id === g)![2];
      if (!rows.firstChild) rows.innerHTML = listedKeys(r, q).filter(has).map((k) => listedRow(r, k)).join("");
      return;
    }
    const b = at.closest("button");
    if (!b) { if (!at.closest(".why")) closeWhy(); return; }
    if (b.dataset.keyLink !== undefined) openKey();
    else if (b.dataset.diff !== undefined) {
      const slot = diffAt = b.dataset.diff;
      cardFrom(() => panelBody.querySelector<HTMLElement>(`[data-diff="${CSS.escape(slot)}"]`), { slot, r: state.current[0] });
    }
    else if (b.dataset.nextDiff !== undefined) void nextDiffering();
    else if (b.dataset.tariq !== undefined) void setRawi(b.dataset.tariq);   // (the page stays)
    else if (b.dataset.key !== undefined) {
      const { k, pk, w } = rowOf(b.dataset.key, +b.dataset.w!);
      if (b.getAttribute("aria-disabled") === "true") {
        // nothing on the page changes: one line under the row says why
        state.why = { rawi, key: k.key, w: +b.dataset.w! };
        renderPanel(state.current[0]);
        const line = panelBody.querySelector<HTMLElement>(".why");
        const y = whyOf(k, pk, rawi, w);
        if (y) live.textContent = y.text;
        line?.scrollIntoView({ block: "nearest" });
      } else if (b.getAttribute("aria-checked") === "true") closeWhy();
      else {
        void setExplicit(rawi, press(catalogues.get(rawi)!, choices[rawi] ?? {}, k.key, w, pk ? pk.here[0] : k.wujuh[0].wajh));
      }
    } else if (b.dataset.switch !== undefined) {
      const { k, pk, w } = rowOf(b.dataset.switch, +b.dataset.to!);
      const y = whyOf(k, pk, rawi, w);
      if (y?.blockers) setExplicit(rawi, press(catalogues.get(rawi)!, cleared(rawi, y.blockers), k.key, w, pk ? pk.here[0] : k.wujuh[0].wajh));
    } else if (b.dataset.reset !== undefined) {
      setExplicit(rawi, cleared(rawi, [b.dataset.reset]));
    } else if (b.dataset.resetAll !== undefined) {
      replaceAll(rawi, { choices: {}, atStop: {} }, t("Every option is back to its default."));
    } else if (b.dataset.undo !== undefined) {
      const back = state.undo?.back;
      state.undo = null;
      back?.();
    } else if (b.dataset.setNew !== undefined) nameSet(rawi);
    else if (b.dataset.setSave !== undefined) saveSet(rawi);
    else if (b.dataset.setCancel !== undefined) {
      state.naming = null;
      renderPanel(state.current[0]);
    } else if (b.dataset.set !== undefined) {
      const s = state.sets[rawi]?.[+b.dataset.set];
      if (s && !sameChosen(s, chosenNow(rawi))) { state.naming = null; replaceAll(rawi, s, t("Reading by the set {0}.", s.name)); }
    } else if (b.dataset.setX !== undefined) {
      const was = state.sets, s = state.sets[rawi]?.[+b.dataset.setX];
      if (!s) return;
      keepSets(withoutSet(state.sets, rawi, s.name));
      const i = +b.dataset.setX;
      state.undo = { rawi, said: t("Removed the set {0}.", s.name), back: () => { keepSets(was); renderPanel(state.current[0]); focusAt(panelBody, "[data-set]", i, "[data-set-new]"); } };
      renderPanel(state.current[0]);
      focusAt(panelBody, "[data-set-x]", i, "[data-set-new]");
    } else if (b.dataset.go !== undefined) {
      const key = b.closest(".opt")!.id.slice(4);
      jump(+b.dataset.go);
      setTimeout(() => flash(key), 50);
    }
  });
  panelBody.addEventListener("input", (e) => {
    const f = e.target as HTMLInputElement;
    if (f.id === "set-name") { state.naming = f.value; return; }
    if (f.id !== "opt-filter") return;
    optFilter = f.value;
    state.why = null;
    $("opt-groups").innerHTML = groupsHtml(state.current[0]);
  });
  panelBody.addEventListener("keydown", (e) => {
    const at = e.target as HTMLElement;
    if (e.key === "Enter" && at.id === "set-name") { e.preventDefault(); saveSet(rawiSel.value); return; }
    if (e.key === "Escape" && at.id === "set-name") {
      e.preventDefault();
      e.stopPropagation();   // (the naming is shut, not the margin)
      state.naming = null;
      renderPanel(state.current[0]);
      panelBody.querySelector<HTMLElement>("[data-set-new]")?.focus();
      return;
    }
    const list = at.closest(".pairs");
    if (list) {   // the differences: one Tab stop, the arrows, Home and End among the rows
      const rows = [...list.querySelectorAll<HTMLButtonElement>("button")], i = rows.indexOf(at as HTMLButtonElement);
      const j = stepTo(rows, i, e.key, document.documentElement.dir === "rtl");
      if (j === null) return;
      e.preventDefault();
      e.stopPropagation();   // (never a turn of the page)
      rows[i].tabIndex = -1;
      rows[j].tabIndex = 0;
      diffAt = rows[j].dataset.diff!;
      rows[j].focus();
      return;
    }
    const group = at.closest("[role=radiogroup]");
    const key = across(e.key), d = key === "ArrowDown" || key === "ArrowRight" ? 1 : key === "ArrowUp" || key === "ArrowLeft" ? -1 : 0;
    if (!group || !d) return;
    e.preventDefault();
    e.stopPropagation();   // (never a turn of the page)
    const all = [...group.querySelectorAll<HTMLButtonElement>("button")], to = all[(all.indexOf(at as HTMLButtonElement) + d + all.length) % all.length];
    to.focus();
    if (to.getAttribute("aria-disabled") !== "true") to.click();
  });
  // a press anywhere outside the panel shuts the line (the path, not the target: the panel redraws itself on a press)
  document.addEventListener("click", (e) => { if (!e.composedPath().includes(panel)) closeWhy(); });
}
