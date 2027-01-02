/** Go to: a sūrah and an āyah, words in Arabic, a juzʾ, a page, and the bookmarks. */
import { stepTo } from "../roving.ts";
import type { PageView } from "../layout.ts";
import { ayahPage, pageAsked, ownOf, splitQuery, matchSurahs, noSuchAyah, hafsOf, type HafsAyat, type AyahIndex } from "../nav.ts";
import { ayatOf, wordsOfAyah } from "../ayat.ts";
import { BOOKMARK_STORE, sameMark, listed, readBookmarks, toggled, type Bookmark } from "../bookmarks.ts";
import { quarterOn, quarter } from "../hizb.ts";
import { juzStartPages, partList, partOn, type JuzQuarters } from "../juzquarters.ts";
import { searchable, search, snippet, type SearchText } from "../search.ts";
import { t, term, num, isArabic } from "../i18n.ts";
import { esc } from "../a11y.ts";
import { rawiOf } from "../ruwat.ts";
import type { Recent } from "../prepared.ts";
import * as mg from "../margin.ts";
import { $, rawiSel, pageIn, CLOSE_ICON, gotoEl, main, across, gotoBtn, live } from "./dom.ts";
import type { Section, Spread, Site } from "./types.ts";
import { state } from "./state.ts";
import { numberingOf, NAMES, site, ayahIndexOf, hafsNow, here, index, json, allPages, layout, kept } from "./book.ts";
import { inMargin, shut, column, openFrom } from "./sheet.ts";
import { ayahNow } from "./card.ts";

/** What this asks of the rest of the reader. */
export interface GotoDeps {
  jump: (page: number, seek?: { page: number; words: (v: PageView) => string[]; } | null, slot?: string | undefined, frame?: boolean) => void;
  juzOf: (page: number) => number | null;
  openPlace: (rawi: string, slot: string, mark: boolean) => Promise<void>;
  paint: (turning?: boolean, come?: string, ahead?: Section[] | undefined) => void;
  quartersShown: () => JuzQuarters | null;
  spreads: Recent<Spread>;
  surahAt: (page: number) => number;
  surahName: (n: number) => { n: number; name: string | null; en?: string | null | undefined; page: number; } | undefined;
  surahSaid: (s: { n: number; name: string | null; en?: string | null | undefined; page: number; }) => string;
}
let jump: GotoDeps["jump"];
let juzOf: GotoDeps["juzOf"];
let openPlace: GotoDeps["openPlace"];
let paint: GotoDeps["paint"];
let quartersShown: GotoDeps["quartersShown"];
let spreads: GotoDeps["spreads"];
let surahAt: GotoDeps["surahAt"];
let surahName: GotoDeps["surahName"];
let surahSaid: GotoDeps["surahSaid"];

// --- Go to (F6, F7): a sūrah (and an āyah in the rāwī's own numbering), a juzʾ, a page --------------------------

const gq = $<HTMLInputElement>("goto-q"), gAyah = $<HTMLInputElement>("goto-ayah"), gMsg = $("goto-msg"), gList = $("goto-list");
export const gPage = $<HTMLInputElement>("goto-page"), gRange = $<HTMLInputElement>("goto-range");
const tabs = ["surah", "juz", "page", "marks"] as const;
type Tab = (typeof tabs)[number];
let gotoTab: Tab = "surah";
function setTab(tab: Tab, focus = false) {
  gotoTab = tab;
  for (const x of tabs) {
    const b = $(`tab-${x}`);
    b.setAttribute("aria-selected", String(x === tab));
    b.tabIndex = x === tab ? 0 : -1;
    $(`gp-${x}`).hidden = x !== tab;
  }
  if (focus) $(`tab-${tab}`).focus();
}

function countNote(rawi: string) {
  const a = numberingOf(rawi), name = NAMES[rawi] ?? rawi;
  $("goto-count").textContent = !a ? "" : a.ruling === false
    ? t("Āyah numbers follow {0}, Ḥafṣ’s count: {1}’s own count has no ruling yet.", term(a.name), name)
    : t("Āyah numbers follow {0}’s count, {1}.", name, term(a.name));
}
/** The page an āyah starts on in the rāwī's own numbering, once his index is in. */
const pageOfAyah = (n: number, a: number): number | null => {
  const ix = ayahNow.get(numberingOf(rawiSel.value)?.file ?? "");
  return ix ? ayahPage(ix, n, a) : null;
};
/** The page a word is on, near enough for a list: its āyah's, by Ḥafṣ's index (a slot is numbered as he counts). */
const pageNear = (slot: string): number | null => {
  const ix = ayahNow.get(site.ayat?.hafs?.file ?? ""), [s, a] = slot.split(":").map(Number);
  return ix ? ayahPage(ix, s, a) : null;
};
/** The indexes the lists take their pages from. */
async function needIndexes() {
  for (const rawi of new Set([rawiSel.value, "hafs"])) {
    const file = numberingOf(rawi)?.file;
    if (file && !ayahNow.has(file)) await ayahIndexOf(rawi)?.then((got) => ayahNow.set(file, got), () => {});
  }
}
/** Ḥafṣ's numbers beside the rāwī's own, once his index is in; empty where he counts as Ḥafṣ does. */
const hafsHere = (): HafsAyat => hafsNow.get(numberingOf(rawiSel.value)?.file ?? "") ?? {};
/** "Ḥafṣ 255", or "Ḥafṣ 1–2" for an āyah that is more than one of his. */
const hafsSaid = ([a, b]: readonly [number, number]) => t("Ḥafṣ {0}", a === b ? num(a) : `${num(a)}–${num(b)}`);
/** An āyah found by Ḥafṣ's number, in a list: its number in the rāwī's own count, and Ḥafṣ's beside it where that is another. */
function ayahSaid(surah: number, hafs: number): string {
  if (numberingOf(rawiSel.value)?.count === site.ayat?.hafs?.count) return num(hafs);
  const own = hafsNow.has(numberingOf(rawiSel.value)?.file ?? "") ? ownOf(hafsHere(), surah, hafs) : null;
  return own === null ? hafsSaid([hafs, hafs]) : own === hafs ? num(hafs) : `${num(own)} · ${hafsSaid([hafs, hafs])}`;
}
/** A number asked for that Ḥafṣ gives to another āyah than the rāwī does: his is offered under the rāwī's own. */
const HAFS_ROWS = 3;
function hafsRow(s: Site["surahs"][number], ayah: number): string {
  const own = ownOf(hafsHere(), s.n, ayah), slot = `${s.n}:${ayah}:1`, page = pageNear(slot);
  if (own === null || own === ayah || page === null) return "";
  const name = isArabic() ? s.name ?? "" : s.en ?? "", said = `${num(own)} · ${hafsSaid([ayah, ayah])}`;
  return `<li><button data-hit="${slot}"><span class="no"></span><span class="sa" lang="ar" dir="rtl">${esc(s.name ?? "")}</span>` +
    `<span class="se">${esc(isArabic() ? said : `${name} ${said}`)}</span><span class="sp">${t("p. {0}", page)}</span></button></li>`;
}
/** What is said of an āyah the rāwī's count does not have. */
const countSaid = (s: Site["surahs"][number], total: number) => {
  const who = NAMES[rawiSel.value] ?? rawiSel.value;
  return t("{0} has {1} āyāt in {2}’s count: choose 1 to {3}.", surahSaid(s), total, who, total);
};
/** The words for a page that may stand before a number in the search, in either language of the interface. */
const PAGE_WORDS = ["page", "p.", "صفحة", "الصفحة"];
/** What a row of the list is of: its sūrah, the word found, or the page asked for. */
const rowOf = (b: HTMLElement | null): string => (b ? b.dataset.surah ?? b.dataset.hit ?? (b.dataset.page ? `p${b.dataset.page}` : "") : "");
const listRows = () => [...gList.querySelectorAll<HTMLButtonElement>("button")];
/** The list of sūrahs and what is found is one Tab stop: on `keep`, else where the page is, else the first. */
function restList(keep: string) {
  const rows = listRows(), at = rows.find((b) => keep && rowOf(b) === keep) ?? rows.find((b) => b.hasAttribute("aria-current")) ?? rows[0];
  for (const b of rows) b.tabIndex = b === at ? 0 : -1;
}
function renderSurahList() {
  const kept = rowOf(listRows().find((b) => b.tabIndex === 0 && b === document.activeElement) ?? null);
  const here = surahAt(+pageIn.value), { ayah } = splitQuery(gq.value);
  const ss = matchSurahs(site.surahs, gq.value), hits = hitsHtml(gq.value);
  const asked = pageAsked(gq.value, PAGE_WORDS), last = +gPage.max;
  const toPage = asked && asked.page >= layout.first && asked.page <= last
    ? `<li><button data-page="${asked.page}"><span class="no"></span><span class="se">${t("page {0}", asked.page)}</span></button></li>` : "";
  const nothing = asked ? t("There is no page {0}: choose {1} to {2}.", asked.page, layout.first, last) : t("No sūrah matches “{0}”.", esc(gq.value.trim()));
  const near = (s: Site["surahs"][number]) => (ayah !== null && ss.length <= HAFS_ROWS ? hafsRow(s, ayah) : ""), ix = ayahNow.get(numberingOf(rawiSel.value)?.file ?? "");
  // (a page asked for by name stands first, for Enter; a number alone lists its sūrahs first)
  gList.innerHTML = (asked?.named ? toPage : "") + ss.map((s) => {
    // his count has no āyah of that number: where Ḥafṣ's has, his is offered alone; else the sūrah's count is said
    const other = near(s), total = ayah !== null ? noSuchAyah(ix, s.n, ayah) : null;
    if (total !== null) return other || `<li class="empty" data-none="${s.n}">${esc(countSaid(s, total))}</li>`;
    const page = (ayah !== null && pageOfAyah(s.n, ayah)) || s.page, his = ayah !== null ? hafsOf(hafsHere(), s.n, ayah) : null;
    const asked = ayah !== null ? `${num(ayah)}${his ? ` · ${hafsSaid(his)}` : ""}` : "", name = `${(isArabic() ? s.name : s.en) ?? ""}${asked && ` ${asked}`}`;
    // (in Arabic the name is already there: beside it only the āyah asked for)
    const beside = isArabic() ? asked : name;
    return `<li><button data-surah="${s.n}"${s.n === here ? ` aria-current="true"` : ""}>` +
      `<span class="no">${num(s.n)}</span><span class="sa" lang="ar" dir="rtl">${esc(s.name ?? "")}</span>` +
      `<span class="se">${esc(beside)}${s.n === here && ayah === null ? ` <span class="here">${t("you are here")}</span>` : ""}</span><span class="sp">${t("p. {0}", page)}</span></button></li>${other}`;
  }).join("") + hits + (asked?.named ? "" : toPage) || `<li class="empty">${nothing}</li>`;
  restList(kept);
  if (kept) listRows().find((b) => b.tabIndex === 0)?.focus({ preventScroll: true });
}

/** What a search found, said as it is typed (the list itself is not announced): how many rows, else its one line. */
function saySearch() {
  const n = listRows().length;
  live.textContent = !gq.value.trim() ? "" : n === 1 ? t("1 result") : n ? t("{0} results", num(n)) : gList.textContent!.trim();
}
/** The slider says its value as a page (a screen reader else reads a bare number). */
const sayRange = () => gRange.setAttribute("aria-valuetext", t("page {0}", num(gRange.value)));

/** The text to search (src/search.ts), fetched when words are first typed. */
let searchIn: SearchText | null = null, searchLoad: Promise<void> | null = null, searchFailed = false;
/** The āyāt that hold what is typed in Arabic, under the sūrahs of that name. */
function hitsHtml(q: string): string {
  const file = index.more.search?.file;
  if (!file || !searchable(q)) return "";
  const head = (s: string) => `<li class="lh">${s}</li>`;
  if (!searchIn) {
    if (searchFailed) { searchFailed = false; return head(t("The text to search could not be loaded. Check the connection and type again.")); }
    searchLoad ??= json<SearchText>(file).then((x) => { searchIn = x; }, () => { searchFailed = true; })
      .then(() => { searchLoad = null; renderSurahList(); saySearch(); });
    return head(t("Looking in the text…"));
  }
  const { hits, total, near } = search(searchIn, q);
  if (!total) return head(t("No āyah has these words."));
  return head(`${near ? t("Āyāt with words near these: {0}", total) : t("Āyāt with these words: {0}", total)}${total > hits.length ? ` · ${t("the first {0} are listed", hits.length)}` : ""}`) +
    hits.map((h) => {
      const [a, b, c] = snippet(h), s = surahName(h.surah), slot = `${h.surah}:${h.ayah}:1`, page = pageNear(slot);
      return `<li><button class="hit" data-hit="${slot}"><span class="ht" lang="ar" dir="rtl">${esc(a)}<b>${esc(b)}</b>${esc(c)}</span>` +
        `<span class="hr"><span>${esc(isArabic() ? s?.name ?? "" : s?.en ?? "")} ${ayahSaid(h.surah, h.ayah)}</span>${page ? `<span class="sp">${t("p. {0}", page)}</span>` : ""}</span></button></li>`;
    }).join("");
}

/** The juzʾ whose quarters are listed under the thirty. */
let quartersOf = 1;
function renderJuz() {
  const here = juzOf(+pageIn.value), shownQuarters = quartersShown();
  const starts = shownQuarters ? juzStartPages(shownQuarters) : site.juzStart ?? Array.from({ length: 30 }, (_, i) => (site.juz?.indexOf(i + 1) ?? -1) + 1);
  $("goto-juz").innerHTML = starts.map((p, i) =>
    `<button data-page="${p}"${i + 1 === here ? ` aria-current="true"` : ""} aria-label="${t("Juzʾ {0}, page {1}", i + 1, p)}${i + 1 === here ? `, ${t("you are here")}` : ""}">${num(i + 1)}</button>`).join("");
  // under them: the Indo-Pak divisions' four parts of one juzʾ, for every rāwī; else the quarters of its two aḥzāb, for a rāwī
  // whose print divides them so
  const box = $("goto-hizb"), q = !shownQuarters && site.hizb?.ruwat.includes(rawiOf(rawiSel.value)) ? site.hizb : null, at = quarterOn(site.hizb, rawiSel.value, +pageIn.value);
  box.hidden = !q && !shownQuarters;
  const head = () => `<div class="qh"><button data-qj="-1" aria-label="${t("The juzʾ before")}"${quartersOf === 1 ? " disabled" : ""}>‹</button><b>${t("Quarters of juzʾ {0}", quartersOf)}</b>` +
    `<button data-qj="1" aria-label="${t("The juzʾ after")}"${quartersOf === 30 ? " disabled" : ""}>›</button></div><div class="quarters">`;
  if (shownQuarters) {
    box.innerHTML = head() + partList(shownQuarters, quartersOf, +pageIn.value).map((x) =>
      `<button data-slot="${x.slot}"${x.current ? ` aria-current="true"` : ""} aria-label="${esc(`${x.word}, ${t("Juzʾ {0}, page {1}", quartersOf, x.page)}`)}">` +
        `<span class="ar" lang="ar" dir="rtl">${esc(x.word)}</span><small>${t("p. {0}", x.page)}</small></button>`).join("") + `</div>`;
    return;
  }
  if (!q) return;
  const names = ["", t("quarter"), t("half"), t("three quarters")];
  box.innerHTML = head() +
    Array.from({ length: 8 }, (_, k) => {
      const x = quarter((quartersOf - 1) * 8 + k);
      return `<button data-slot="${q.slots[x.i]}"${at?.i === x.i ? ` aria-current="true"` : ""} aria-label="${esc(`${t("Ḥizb {0}", x.hizb)}${x.part ? `, ${names[x.part]}` : ""}, ${t("page {0}", q.pages[x.i])}`)}">` +
        `<span>${x.part ? names[x.part] : t("Ḥizb {0}", x.hizb)}</span><small>${t("p. {0}", q.pages[x.i])}</small></button>`;
    }).join("") + `</div>`;
}
let marksOf: "all" | "one" = "all";
let marksUndo: Bookmark[] | null = null;
/** The bookmarks changed: kept, and the pages (their heads have the ribbon) and the list drawn again. */
export function setBookmarks(to: Bookmark[]) {
  state.bookmarks = to;
  try { localStorage.setItem(BOOKMARK_STORE, JSON.stringify(state.bookmarks)); } catch { /* private mode: for this visit */ }
  for (const k of spreads.keys()) spreads.get(k)!.secs = null;
  paint();
  renderMarks();
}
/** The bookmark of the page read: by its first word. */
function pageMark(): Bookmark | null {
  const own = state.current[0], first = own && ayatOf(own.view)[0];
  return first?.slots.length ? { rawi: own.rawi, slot: first.slots[0], of: "page", surah: first.surah, ayah: first.ayah, at: Date.now() } : null;
}
const markPlace = (b: Bookmark) => {
  const s = surahName(b.surah), name = `${(isArabic() ? s?.name : s?.en) ?? ""}${b.ayah !== null ? ` ${num(b.ayah)}` : ""}`;
  return b.of === "page" ? t("Page from {0}", name) : name;
};
let marksShown: Bookmark[] = [];
function renderMarks() {
  const own = rawiSel.value, p = pageMark(), on = !!p && state.bookmarks.some((b) => sameMark(b, p));
  const button = $<HTMLButtonElement>("mark-page");
  button.disabled = !p;
  // (its name says which way it is: a pressed state beside it would say it twice)
  button.toggleAttribute("data-on", on);
  button.textContent = on ? t("Page {0} is bookmarked: remove", +pageIn.value) : t("Bookmark page {0}", +pageIn.value);
  const many = new Set(state.bookmarks.map((b) => b.rawi)).size > 1 || state.bookmarks.some((b) => b.rawi !== own);
  $("marks-whose").hidden = !many;
  if (!many) marksOf = "all";
  $("marks-one").textContent = NAMES[own] ?? own;
  for (const b of document.querySelectorAll<HTMLElement>("[data-whose]")) b.setAttribute("aria-checked", String(b.dataset.whose === marksOf));
  $("marks-msg").innerHTML = marksUndo ? `${t("Bookmark removed.")} <button class="link" data-marks-undo>${t("Undo")}</button>` : "";
  marksShown = listed(state.bookmarks, "newest", marksOf === "one" ? own : null);
  $("marks-list").innerHTML = marksShown.map((b, i) => {
    const page = pageNear(b.slot);
    return `<li class="bm"><button data-bm="${i}"><span class="sa" lang="ar" dir="rtl">${esc(surahName(b.surah)?.name ?? "")}</span>` +
      `<span class="se"><b>${esc(markPlace(b))}</b><small>${esc(NAMES[here(b.rawi) ?? b.rawi] ?? b.rawi)}</small></span>${page ? `<span class="sp">${t("p. {0}", page)}</span>` : ""}</button>` +
      `<button class="x" data-bm-x="${i}" aria-label="${esc(t("Remove the bookmark {0}", markPlace(b)))}">${CLOSE_ICON}</button></li>`;
  }).join("") || `<li class="empty">${t("No bookmarks yet. Bookmark a page here, or an āyah from the card of any of its words (tap a word).")}</li>`;
}
/** A list's `i`th control after one was taken from it or put back: that one, else the last, else `other`. */
export function focusAt(box: HTMLElement, selector: string, i: number, other: string) {
  const all = box.querySelectorAll<HTMLElement>(selector);
  (all[i] ?? all[all.length - 1] ?? box.querySelector<HTMLElement>(other))?.focus({ preventScroll: true });
}
/** Where in the list the bookmark last removed stood. */
let removedAt = 0;

/** What of the Go to pane follows the page read and the rāwī, as it comes up and as they change under it (`turned`: the
 *  page or the rāwī did). A field in hand, a search and what it found, and where a list is scrolled to stay as they are. */
export function followGoto(turned: boolean) {
  const scrolled = [gotoEl, ...gotoEl.querySelectorAll<HTMLElement>("*")].filter((e) => e.scrollTop).map((e) => [e, e.scrollTop] as const);
  const last = allPages[allPages.length - 1];
  countNote(rawiSel.value);
  if (!gq.value) renderSurahList();
  const parts = quartersShown();
  if (turned) quartersOf = (parts ? partOn(parts, +pageIn.value)?.juz : quarterOn(site.hizb, rawiSel.value, +pageIn.value)?.juz) ?? juzOf(+pageIn.value) ?? 1;
  renderJuz();
  renderMarks();
  mg.followFields([gPage, gRange], document.activeElement, pageIn.value, last);
  sayRange();
  $("goto-range-max").textContent = num(last);
  $("goto-page-label").textContent = t("Page, {0} to {1}", layout.first, last);
  for (const [e, y] of scrolled) e.scrollTop = y;
}
/** The Go to pane as it comes up: the lists for the rāwī and the page read. */
export function fillGoto() {
  gMsg.textContent = $("goto-page-msg").textContent = "";
  gAyah.removeAttribute("aria-invalid");
  gPage.removeAttribute("aria-invalid");
  marksUndo = null;
  followGoto(true);
  void needIndexes().then(() => { if (inMargin() === "goto") { renderSurahList(); renderMarks(); } });   // fetched now, used if an āyah is given
  if (gotoTab === "surah" && !gq.value) gList.querySelector<HTMLElement>("[aria-current=true]")?.scrollIntoView({ block: "nearest" });
}

/** "/" from the page or the margin: Go to's list of sūrahs, the cursor in its search. */
export function openSearch() {
  setTab("surah");
  openFrom(document.activeElement instanceof HTMLElement ? document.activeElement : gotoBtn, "goto");
  gq.focus({ preventScroll: true });
  gq.select();
}

/** Go to is done with: the margin shut; in a column, which stays, the focus back to the page, for its keys. */
function leaveGoto() {
  shut();
  if (column()) main.focus({ preventScroll: true });
}

/** A sūrah chosen: its first page, or with an āyah the page that āyah starts on in the rāwī's own numbering. */
async function gotoSurah(n: number) {
  const s = site.surahs.find((x) => x.n === n);
  if (!s) return;
  const raw = gAyah.value.trim() || String(splitQuery(gq.value).ayah ?? "");
  if (!raw) { leaveGoto(); jump(s.page, null, `${n}:1:1`, true); return; }
  const a = Number(raw);
  let ix: AyahIndex | null = null;
  try { ix = await ayahIndexOf(rawiSel.value); } catch { /* below */ }
  if (!ix) { gMsg.textContent = t("The āyah numbers could not be loaded. Check the connection and try again."); return; }
  const total = ix[n - 1]?.length ?? 0;
  const page = Number.isInteger(a) ? ayahPage(ix, n, a) : null;
  if (page === null) {
    // never a silent jump: say what the range is
    gAyah.setAttribute("aria-invalid", "true");
    gMsg.textContent = countSaid(s, total);
    gAyah.focus();
    return;
  }
  leaveGoto();
  jump(page, { page, words: (v) => wordsOfAyah(v, n, a) });
}
function gotoPage() {
  const p = Number(gPage.value), last = +gPage.max;
  if (!Number.isInteger(p) || p < layout.first || p > last) {
    gPage.setAttribute("aria-invalid", "true");
    $("goto-page-msg").textContent = gPage.value.trim() ? t("There is no page {0}: choose {1} to {2}.", num(gPage.value.trim()), layout.first, last) : t("There is no page there: choose {0} to {1}.", layout.first, last);
    gPage.focus();
    return;
  }
  leaveGoto();
  jump(p);
}

/** Takes what the section asks for. */
export function initGoto(deps: GotoDeps) {
  ({ jump, juzOf, openPlace, paint, quartersShown, spreads, surahAt, surahName, surahSaid } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountGoto() {
  for (const x of tabs) $(`tab-${x}`).addEventListener("click", () => setTab(x));
  // the tabs: ← → move between them (and never turn the page)
  $("goto").querySelector(".tabs")!.addEventListener("keydown", (e) => {
    const k = across((e as KeyboardEvent).key), i = tabs.indexOf(gotoTab);
    const n = tabs.length, j = k === "ArrowRight" ? (i + 1) % n : k === "ArrowLeft" ? (i + n - 1) % n : k === "Home" ? 0 : k === "End" ? n - 1 : -1;
    if (j < 0) return;
    e.preventDefault();
    setTab(tabs[j], true);
  });

  // --- the bookmarks (src/bookmarks.ts): the page's own, an āyah's from its word card, and their list in Go to --------------

  state.bookmarks = readBookmarks(kept(BOOKMARK_STORE));
  $("mark-page").addEventListener("click", () => { const p = pageMark(); marksUndo = null; if (p) setBookmarks(toggled(state.bookmarks, p)); });
  $("marks-whose").addEventListener("click", (e) => { const b = (e.target as Element).closest<HTMLElement>("[data-whose]"); if (b) { marksOf = b.dataset.whose as typeof marksOf; renderMarks(); } });
  $("marks-msg").addEventListener("click", (e) => {
    if (!(e.target as Element).closest("[data-marks-undo]") || !marksUndo) return;
    const was = marksUndo;
    marksUndo = null;
    setBookmarks(was);
    focusAt($("gp-marks"), "#marks-list [data-bm]", removedAt, "#mark-page");
  });
  $("marks-list").addEventListener("click", (e) => {
    const b = (e.target as Element).closest<HTMLButtonElement>("button"), i = +(b?.dataset.bm ?? b?.dataset.bmX ?? -1), m = marksShown[i];
    if (!b || !m) return;
    if (b.dataset.bmX !== undefined) {
      marksUndo = state.bookmarks;
      setBookmarks(state.bookmarks.filter((x) => !sameMark(x, m)));
      removedAt = i;
      focusAt($("gp-marks"), "#marks-list [data-bm-x]", i, "#mark-page");
      return;
    }
    leaveGoto();
    const of = here(m.rawi);
    if (of) void openPlace(of, m.slot, m.of === "ayah");
  });
  for (const b of [gotoBtn, $("cmp-menu")]) b.addEventListener("click", () => { openFrom(b, "goto"); $(`tab-${gotoTab}`).focus({ preventScroll: true }); });
  gq.addEventListener("input", () => { gMsg.textContent = ""; renderSurahList(); gList.scrollTop = 0; saySearch(); });
  gList.addEventListener("keydown", (e) => {
    const rows = listRows(), i = rows.indexOf(e.target as HTMLButtonElement);
    const j = i < 0 ? null : stepTo(rows, i, e.key, document.documentElement.dir === "rtl");
    if (j === null) return;
    e.preventDefault();
    e.stopPropagation();   // (never a turn of the page)
    rows[i].tabIndex = -1;
    rows[j].tabIndex = 0;
    rows[j].focus();
  });
  gAyah.addEventListener("input", () => { gMsg.textContent = ""; gAyah.removeAttribute("aria-invalid"); });
  // Enter in either field: the first sūrah listed
  for (const el of [gq, gAyah]) el.addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const first = gList.querySelector<HTMLButtonElement>("button");
    const none = gList.querySelector<HTMLElement>("[data-none]");
    if (first) first.click();
    else if (none) void gotoSurah(+none.dataset.none!);
    else gMsg.textContent = gq.value.trim() ? t("No sūrah matches: try its number or another spelling.") : t("Type a sūrah’s name or number.");
  });
  gList.addEventListener("click", (e) => {
    const b = (e.target as Element).closest<HTMLButtonElement>("button");
    if (b?.dataset.surah) void gotoSurah(+b.dataset.surah);
    else if (b?.dataset.hit) { leaveGoto(); void openPlace(rawiSel.value, b.dataset.hit, true); }
    else if (b?.dataset.page) { leaveGoto(); jump(+b.dataset.page); }
  });
  $("goto-juz").addEventListener("click", (e) => {
    const b = (e.target as Element).closest<HTMLButtonElement>("button[data-page]");
    if (!b) return;
    leaveGoto();
    // (the juzʾ's first word, where it is known: it can begin some way down the page)
    const parts = quartersShown(), q = parts ?? site.hizb;
    const page = +b.dataset.page!, i = [...$("goto-juz").children].indexOf(b) * (parts ? 4 : 8);
    jump(page, null, q?.pages[i] === page ? q.slots[i] : undefined);
  });
  $("goto-hizb").addEventListener("click", (e) => {
    const b = (e.target as Element).closest<HTMLButtonElement>("button");
    if (b?.dataset.qj) {
      quartersOf += +b.dataset.qj;
      renderJuz();
      ($("goto-hizb").querySelector<HTMLButtonElement>(`[data-qj="${b.dataset.qj}"]:not(:disabled)`) ?? $("goto-hizb").querySelector<HTMLButtonElement>("[data-qj]:not(:disabled)"))?.focus();
    } else if (b?.dataset.slot) { leaveGoto(); void openPlace(rawiSel.value, b.dataset.slot, true); }
  });
  // the juzʾ grid: arrows move among the thirty (five a row)
  $("goto-juz").addEventListener("keydown", (e) => {
    const all = [...$("goto-juz").querySelectorAll<HTMLButtonElement>("button")];
    const i = all.indexOf(document.activeElement as HTMLButtonElement);
    const d = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -5, ArrowDown: 5 }[across(e.key)];
    if (i < 0 || d === undefined) return;
    e.preventDefault();
    all[Math.min(all.length - 1, Math.max(0, i + d))].focus();
  });
  gRange.addEventListener("input", () => { gPage.value = gRange.value; sayRange(); gPage.removeAttribute("aria-invalid"); $("goto-page-msg").textContent = ""; });
  gPage.addEventListener("input", () => { if (+gPage.value >= layout.first && +gPage.value <= +gRange.max) { gRange.value = gPage.value; sayRange(); } gPage.removeAttribute("aria-invalid"); $("goto-page-msg").textContent = ""; });
  $("goto-go").addEventListener("click", gotoPage);
  gPage.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); gotoPage(); } });
}
