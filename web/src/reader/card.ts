/** The word card: a word's reading and its rules, the āyah's actions, and stopping on it. */
import { ownHamzah } from "../indopak.ts";
import { usesPrint, type SignsShown } from "../pausesigns.ts";
import { choiceOn, stopPlaces } from "../dress.ts";
import { drawnText, type PageView, type Item, type RukuMark } from "../layout.ts";
import { FEATURE_CAT } from "../labels.ts";
import { saidLabeller } from "../labels_said.ts";
import type { SlimCatalogue } from "../publish.ts";
import { changedSlots, farshText, resolve, Refused } from "../pack.ts";
import { sendText } from "../send.ts";
import { versionLine } from "../version.ts";
import { ayahPage, type AyahIndex } from "../nav.ts";
import { ayahAt, ayatOf, type PageAyah } from "../ayat.ts";
import { toggled, type Bookmark } from "../bookmarks.ts";
import { reportUrl, reportBody, shareText, ayahLink, type Report } from "../share.ts";
import { mailUrl } from "../name.ts";
import { waysOf } from "../stopmarks.ts";
import { num, said, t, arDigits, term, saidCites, isArabic, named } from "../i18n.ts";
import { esc, SURAH_WORD } from "../a11y.ts";
import { asSpelt, lightLamAt } from "../madd.ts";
import { stopItems, stopForms, stopValues, stopStarts, stopBlockers, stopWays, waysAt, type StopRow, type StopOn, type StopBundle } from "../stops.ts";
import { stopSet } from "../stopset.ts";
import { rawiOf } from "../ruwat.ts";
import { stopGroups, eachAlone, type Name, type StopSection, type GroupWay, type StopGroup } from "../stopgroups.ts";
import { formRules, together, type Shahid } from "../shawahid.ts";
import { citeLine, type CatKey } from "../options.ts";
import type { Settled } from "../settle.ts";
import { wordPlace, placeLine, cardRules } from "../card.ts";
import * as mg from "../margin.ts";
import { card, rukuBox, main, rawiSel, DEV, CLOSE_ICON, across, MARK_ICON, SHARE_ICON, FLAG_ICON, STOP_ICON, READ_ON_ICON, live, seen } from "./dom.ts";
import type { Section, Reading, StopNote, Stop } from "./types.ts";
import { state } from "./state.ts";
import { holdFlash } from "./flash.ts";
import { numberingOf, ayahIndexOf, catalogues, beside, NAMES, loadPack, loadCat, defaultOf, allPages, site, layout, settings, readingsOf, RAWI } from "./book.ts";
import { citesOf, ruleSaid, keyText, dataName, wordSVG, itemSVG } from "./words.ts";
import { needShawahid, keyOf, farshVerse, ruleVerse, shahidHtml, keyShahid } from "./shawahid.ts";
import { setMargin, openKey, column, behindCard } from "./sheet.ts";
import { keyName, wajhName, inList } from "./notes.ts";
import { flash } from "./panel.ts";

/** What this asks of the rest of the reader. */
export interface CardDeps {
  atStop: Record<string, Readonly<Record<string, string>>>;
  choices: Record<string, Record<string, string>>;
  draw: () => Promise<void>;
  holds: (v: PageView, slot: string) => boolean;
  JUST_STOPPED: ".forms [aria-checked=true]";
  onScreen: (rawi: string, page: number) => boolean;
  pageSigns: () => SignsShown | null;
  paint: (turning?: boolean, come?: string, ahead?: Section[] | undefined) => void;
  readingOf: (r: Reading, slot: string) => Reading;
  setBookmarks: (to: Bookmark[]) => void;
  settled: (rawi: string, cat: SlimCatalogue) => Settled;
  showWord: (hit: { slot: string; r: Reading; } | null) => void;
  stopOf: (rawi: string, slot: string, row: StopRow | null) => StopOn;
  surahName: (n: number) => { n: number; name: string | null; en?: string | null | undefined; page: number; } | undefined;
  surfaces: () => { el: HTMLElement; r: Reading; }[];
  wordOf: (v: PageView, slot: string) => Extract<Item, { t: "word" }> | undefined;
  wordStops: () => HTMLElement | null;
}
let atStop: CardDeps["atStop"];
let choices: CardDeps["choices"];
let draw: CardDeps["draw"];
let holds: CardDeps["holds"];
let JUST_STOPPED: CardDeps["JUST_STOPPED"];
let onScreen: CardDeps["onScreen"];
let pageSigns: CardDeps["pageSigns"];
let paint: CardDeps["paint"];
let readingOf: CardDeps["readingOf"];
let setBookmarks: CardDeps["setBookmarks"];
let settled: CardDeps["settled"];
let showWord: CardDeps["showWord"];
let stopOf: CardDeps["stopOf"];
let surahName: CardDeps["surahName"];
let surfaces: CardDeps["surfaces"];
let wordOf: CardDeps["wordOf"];
let wordStops: CardDeps["wordStops"];

// --- the word card ----------------------------------------------------------------------------------------------

/** The āyah indexes that have arrived (Go to's own), for the card. */
export const ayahNow = new Map<string, AyahIndex>();
/** Where the word is, in the rāwī's own numbering, as one line (src/card.ts). The word's number in an āyah that no end
 *  on the page begins needs the āyah index; the card is drawn again when it comes. */
function placeNote(r: Reading, slot: string): string {
  const num = numberingOf(r.rawi);
  let p = wordPlace(r.view, slot);
  if (p.word === null && p.ayah !== null && num) {
    const ix = ayahNow.get(num.file);
    if (ix) p = wordPlace(r.view, slot, ayahPage(ix, p.surah, p.ayah) === r.page);
    else void ayahIndexOf(r.rawi)?.then((got) => { ayahNow.set(num.file, got); if (state.selected === slot && !card.hidden) openCard(slot); }, () => {});
  }
  return `<div class="where">${esc(said(placeLine(p, num?.name)))}</div>`;
}

/** The rukūʿ that ends after this word, when the rukūʿ marks are shown: the print's three numbers. */
function rukuNote(v: PageView, slot: string): string {
  const m: RukuMark | undefined = rukuBox.checked ? v.ruku?.marks[slot] : undefined;
  if (!m) return "";
  const bold = (n: number) => `<b>${num(n)}</b>`;
  return `<div class="note ruku-note">${t("Rukūʿ ends here (13-line Indo-Pak):")} ${t("{0} in the sūrah", bold(m.in_surah))} · ${t("{0} āyāt", bold(m.ayat))}` +
    ` · ${m.in_juz == null ? t("no number in the juzʾ in the print") : t("{0} in the juzʾ", bold(m.in_juz))}</div>`;
}
/** A card asked for by a control, or by a word of the text: the focus goes into it, and back when it shuts. */
export function cardFrom(back: () => HTMLElement | null, hit: { slot: string; r: Reading }) {
  const keys = !!document.activeElement && seen(document.activeElement);
  showWord(hit);
  if (!state.margin.card) return;
  state.cardBack = back;
  holdCard(keys);
}
/** The card takes the focus. Asked by the keys, whose place is seen, the card as a whole does; else the words at its head,
 *  so that a screen reader says them first and the rest in its own steps, not the whole card in one breath. Under the page
 *  it holds the screen reader too, as a dialog does. */
function holdCard(keys: boolean) {
  if (keys) { card.tabIndex = -1; card.setAttribute("aria-describedby", "card-words"); }
  else { card.removeAttribute("tabindex"); card.removeAttribute("aria-describedby"); }
  const to = cardHead();
  to.focus({ preventScroll: true });
  if (!column()) behindCard(true);
}
/** What holds the focus for the card itself (`holdCard`). */
function cardHead(): HTMLElement {
  if (card.hasAttribute("tabindex")) return card;
  const words = card.querySelector<HTMLElement>(".cw")!;
  words.tabIndex = -1;
  return words;
}
/** Whether the focus is in the card, and shows as the keys' (asked while it is there). */
export const cardHolds = () => (card.contains(document.activeElement) ? { keys: seen(document.activeElement!) } : null);
/** The card is gone and had the focus: to what asked for it, else, for the keys, to the page's words. */
export function fromCard({ keys }: { keys: boolean }) {
  const to = state.cardBack?.() ?? null, asked = state.cardBack !== null;
  state.cardBack = null;
  if (to && to.getClientRects().length && !to.closest("[inert]")) to.focus({ preventScroll: true });
  else if (asked || keys) (wordStops() ?? main).focus({ preventScroll: true });
}
/** The card's control `a` as a selector that finds it again when the card is drawn anew. */
function cardControl(a: HTMLElement): string | null {
  for (const k of ["act", "opt", "stop", "readon", "form", "start", "value"]) {
    const v = a.dataset[k];
    if (v !== undefined) return v ? `[data-${k}="${CSS.escape(v)}"]` : `[data-${k}]`;
  }
  if (a.matches(".ch .x")) return ".ch .x";
  if (a.matches(".cw")) return ".cw";
  if (a.dataset.keyLink !== undefined) return "[data-key-link]";
  const v = a.tagName === "SUMMARY" ? a.parentElement!.dataset.v : undefined;
  return v === undefined ? null : `details[data-v="${CSS.escape(v)}"] > summary`;
}
export function closeCard() {
  const had = cardHolds();
  if (state.margin.card) setMargin(mg.closeCard(state.margin));
  if (state.selected) { state.selected = null; paint(); }
  if (had) fromCard(had);
}
export function openCard(slot: string) {
  const whose = state.cardRawi ?? rawiSel.value, near = [...surfaces().map((x) => x.r), ...state.current].filter((x) => x.rawi === whose);
  const r = readingOf(near.find((x) => holds(x.view, slot)) ?? near[0] ?? state.current[0], slot);
  const it = wordOf(r.view, slot);
  if (!it) { const had = cardHolds(); if (state.margin.card) setMargin(mg.closeCard(state.margin)); if (had) fromCard(had); return; }
  needShawahid();
  const shown = new Set<string>();   // the verses this card has: one that gives two of its rulings is written once
  // (a word redrawn by the stop is not changed by a choice: the stop says so itself)
  const ch = changedSlots(r.base, r.view).has(slot) && r.showing === "choice" && !r.stops?.slots.has(slot);
  const items = cardItems(r, slot, it, shown, true);
  const was = state.cardFocus && !card.hidden && card.dataset.slot === slot ? card.querySelector(state.cardFocus)?.getBoundingClientRect().top : undefined;
  // (drawn again for the same word, its body stays where it was scrolled to)
  const scrolled = card.dataset.slot === slot && !card.hidden ? card.querySelector(".cbody")?.scrollTop ?? 0 : 0;
  // (drawn again, the focus in the card stays on its control; for another word it is the card's own)
  const had = card.contains(document.activeElement) ? (document.activeElement as HTMLElement) : null;
  const keptAt = had && had !== card && card.dataset.slot === slot ? cardControl(had) : null;
  card.dataset.slot = slot;
  const stopHead = stopControl(r, slot);
  card.innerHTML = `<div class="ch"><div class="cw" id="card-words"${card.hasAttribute("tabindex") ? "" : ' tabindex="-1"'}>${cardWords(r, slot, it)}` +
    (DEV ? `<span class="slot">${esc(slot)}</span>` : "") + `</div><button class="klink link" data-key-link>${t("Key")}</button><button class="x ib" aria-label="${t("Close the word card")}">${CLOSE_ICON}</button></div>` +
    `<div class="cbody">` + placeNote(r, slot) + stopHead.notes + rukuNote(r.view, slot) +
    (it.text == null ? `<div class="note">${t("No written text for this rāwī here; Ḥafṣ’s is drawn in grey.")}</div>` : "") +
    (ch ? `<div class="tag">${t("changed by your choices")}</div>` : "") +
    otherReading(r, slot) +
    (items.length ? `<ul>${items.join("")}</ul>` : r.stops?.on.has(slot) ? "" : `<div class="note">${r.stops?.slots.has(slot) ? t("No rule on this word.") : t("No rule on this word in the joined reading.")}</div>`) +
    stopSection(r, slot, shown) + `<div class="act-note" role="status"></div></div>` + cardFoot(stopHead.button, cardActs(r, slot));
  const body = card.querySelector<HTMLElement>(".cbody")!;
  setMargin(mg.openCard(state.margin));
  body.scrollTop = scrolled;
  card.querySelector(".ch .x")!.addEventListener("click", closeCard);
  card.querySelector("[data-key-link]")!.addEventListener("click", openKey);
  card.querySelectorAll<HTMLElement>("[data-act]").forEach((b) => b.addEventListener("click", () => void actOn(r, slot, b.dataset.act as Act)));
  card.querySelectorAll<HTMLElement>("[data-opt]").forEach((a) => a.addEventListener("click", () => flash(a.dataset.opt!)));
  card.querySelector<HTMLElement>("[data-stop]")?.addEventListener("click", () => void stopHere(r, slot));
  card.querySelector<HTMLElement>("[data-readon]")?.addEventListener("click", () => readOn(r, slot));
  for (const [kind, by] of [["form", setStopForm], ["start", setStopStart], ["value", setStopValue]] as const) {
    const set = (i: number) => { const on = askedFor(r, slot); if (on) by(on, i); };
    card.querySelectorAll<HTMLElement>(`[data-${kind}]`).forEach((b) => b.addEventListener("click", () => set(+b.dataset[kind]!)));
    const forms = [...card.querySelectorAll<HTMLElement>(`[data-${kind}]:not([disabled])`)];
    forms.forEach((b, i) => b.addEventListener("keydown", (e) => {
      // a radio group: the arrows move and choose (the card's own keys: they never turn the page)
      const key = across(e.key), d = key === "ArrowDown" || key === "ArrowRight" ? 1 : key === "ArrowUp" || key === "ArrowLeft" ? -1 : 0;
      if (!d) return;
      e.preventDefault();
      const to = forms[(i + d + forms.length) % forms.length];
      state.cardFocus = `[data-${kind}="${to.dataset[kind]}"]`;
      set(+to.dataset[kind]!);
    }));
  }
  if (state.cardFocus) {
    // (a stop just made: on the way it is drawn in, from the head of its part of the card; with no ways, on Read on)
    const opens = state.cardFocus === JUST_STOPPED, to = card.querySelector<HTMLElement>(state.cardFocus) ?? (opens ? card.querySelector<HTMLElement>("[data-readon]") : null);
    to?.focus({ preventScroll: true });
    if (opens) card.querySelector(".stoph")?.scrollIntoView({ block: "start" });
    // (Read on: the card is the word's again, from its top, where Stop here is)
    else if (state.cardFocus === "[data-stop]") body.scrollTop = 0;
    // a way just chosen stays under the finger, though the verse of the one before it has closed, and its own verse is in sight
    if (to && was !== undefined) body.scrollTop += to.getBoundingClientRect().top - was;
    (to?.closest(".way") ?? to)?.scrollIntoView({ block: "nearest" });
    state.cardFocus = null;
  }
  if (had && !card.contains(document.activeElement)) ((keptAt && card.querySelector<HTMLElement>(keptAt)) || cardHead()).focus({ preventScroll: true });
}

/** What rules a word, as the card lists it: what differs from Ḥafṣ first. The verses written are added to `shown`, so that
 *  one that gives two of the rulings is written once; `changes`: with the buttons to the choices. */
export function cardItems(r: Reading, slot: string, it: Extract<Item, { t: "word" }>, shown: Set<string>, changes: boolean, only?: string): string[] {
  const rules = cardRules(r.view, it).filter((x) => only === undefined || x.cat === only);
  const onPage = new Set(changes ? r.keys.map((k) => k.cat.key) : []);
  const labelled = saidLabeller(catalogues.get(r.rawi)!);
  const change = (k: CatKey | undefined) => {
    if (!k || !onPage.has(k.key)) return "";
    // (said with what it changes; the word seen first in the name)
    const what = k.kind === "farsh" ? k.word : k.label ? term(k.label) : "";
    return `<button class="change" data-opt="${esc(k.key)}"${what ? ` aria-label="${esc(t("Change {0}", what))}"` : ""}>${t("Change")}</button>`;
  };
  // (the word's own option at the stop: where it has a choice, the stop's part of the card names the value; where it has
  // none, the rule's line has its pages)
  const own1 = r.stops?.on.get(slot)?.row?.o;
  const ofOwn = (x: { cat: string }) => own1 !== undefined && own1[0].split("@")[0] === x.cat;
  const items = rules.filter((x) => !(ofOwn(x) && own1![1].length > 1)).map((x) => {
    const k = keyOf(r.rawi, `${x.cat}@${x.slot}`) ?? keyOf(r.rawi, x.cat);
    const cites = k ? citesOf(k, x.wajh) : ofOwn(x) ? citeLine(own1![1][0][1]) : "";
    const verse = x.cat === FEATURE_CAT ? farshVerse(x.slot, r.rawi) : ruleVerse(x.cat, r.rawi, x.wajh, x.slot);
    // a rule of a stop that he reads one way has no key: its name from the stop data (src/stops.ts `rule_names`)
    const own = !k && r.stops?.slots.has(slot) ? r.stops.bundle?.rule_names?.[x.cat]?.[x.wajh] : undefined;
    // (a place past the catalogue's own: the labels of its category; never an id)
    const said = ruleSaid(k, x, labelled, own);
    if (!said) return "";
    const { head, name } = said;
    const beside = !x.with ? "" : x.with === "next" ? t(", with the next word") : t(", with the word before");
    return `<li>${head ? `<h3>${head}</h3>` : ""}<p>${name}${beside}${x.differs ? ` <span class="from">${t("differs from Ḥafṣ")}</span>` : ""}</p>` +
      `${shahidHtml(verse, cites, shown, change(k))}</li>`;
  }).filter(Boolean);
  // al-lāt stopped on with a hāʾ: what the square under its lām says (src/madd.ts `lightLamAt`)
  if (lightLamAt(slot, it.text ?? "") !== null) items.push(`<li><b>${t("The empty square under the lām: tarqīq, a light lām")}</b></li>`);
  const fk = keyOf(r.rawi, `farsh:${slot}`);
  if (fk) {
    items.push(`<li>${t("Farsh, {0} wujūh:", fk.wujuh.length)}${fk.wujuh.map((w) => ` ${wordSVG(farshText(w.wajh))}`).join("")}` +
      `${shahidHtml(keyShahid(fk, r.rawi), citesOf(fk), shown, change(fk))}</li>`);
  } else if (it.farsh) {
    items.push(`<li>${t("A farsh word of {0} here (no choice).", esc(NAMES[r.rawi]))}${shahidHtml(farshVerse(slot, r.rawi), "", shown)}</li>`);
  } else {
    // a word the readers differ on and he reads as Ḥafṣ does: its verse, unless a rule above has given it
    const s = farshVerse(slot, r.rawi);
    if (s && !s.verses.every((n) => shown.has(`${s.poem} ${n}`))) items.push(`<li>${t("The readers differ on this word.")}${shahidHtml(s, "", shown)}</li>`);
  }
  return items;
}
/** A word at the head of its card: as this rāwī has it, and where Ḥafṣ differs, his. */
export function cardWords(r: Reading, slot: string, it: Extract<Item, { t: "word" }>): string {
  const word = (svg: string, whose: string, cls: string) => `<span class="${cls}">${svg}<small>${esc(whose)}</small></span>`;
  return word(itemSVG(it, ownHamzah(r.stops?.joined.get(slot))), NAMES[r.rawi] ?? r.rawi, "mine") +
    (it.hafs && it.hafs !== it.text ? word(wordSVG(it.hafs), t("Ḥafṣ"), "hafs") : "");
}

/** Comparing: what the other rāwī has where the two differ, over the word's rulings. */
function otherReading(r: Reading, slot: string): string {
  const other = r.differs?.has(slot) ? r.beside : undefined, it = other && wordOf(other.view, slot);
  if (!other || !it) return "";
  const mine = wordOf(r.view, slot), labelled = saidLabeller(catalogues.get(other.rawi)!);
  // his rulings on it that this one has not, by name
  const own = new Set(mine ? cardRules(r.view, mine).map((x) => `${x.cat}:${x.wajh}`) : []);
  const names = [...new Set(cardRules(other.view, it).filter((x) => !own.has(`${x.cat}:${x.wajh}`)).map((x) => labelled(x)?.legend).filter((x) => x !== undefined))];
  return `<div class="other"><span>${esc(NAMES[other.rawi] ?? other.rawi)}</span>${itemSVG(it)}` +
    `${mine && drawnText(mine) === drawnText(it) ? `<small>${t("written the same")}</small>` : ""}${names.length ? `<small>${esc(names.join(t("; ")))}</small>` : ""}</div>`;
}

// --- the āyah of the word: bookmarked, shared; a mistake reported -------------------------------------------------------

type Act = "mark" | "share" | "report" | "send" | "copy";
/** The bookmark on the āyah of a word, if there is one. */
const ayahMark = (r: Reading, a: PageAyah | null) => a && state.bookmarks.find((b) => b.of === "ayah" && b.rawi === r.rawi && b.surah === a.surah && b.ayah === a.ayah);
function cardActs(r: Reading, slot: string): string {
  const a = ayahAt(r.view, slot);
  if (!a) return "";
  const on = !!ayahMark(r, a);
  const act = (name: Act, icon: string, short: string, full: string, more = "") =>
    `<button data-act="${name}" aria-label="${esc(full)}"${more}>${icon}<span aria-hidden="true">${short}</span></button>`;
  return act("mark", MARK_ICON, on ? t("Bookmarked") : t("Bookmark"), on ? t("Āyah bookmarked") : t("Bookmark āyah"), ` aria-pressed="${on}"`) +
    act("share", SHARE_ICON, t("Share"), t("Share āyah")) + act("report", FLAG_ICON, t("Report"), t("Report a mistake"));
}
const cardFoot = (...acts: string[]) => (acts.join("") ? `<div class="cfoot">${acts.join("")}</div>` : "");
/** A rāwī's page read by the reader's options, joined. */
export async function joinedView(rawi: string, page: number): Promise<PageView> {
  const pack = await loadPack(rawi, page), cat = catalogues.get(rawi) ?? await loadCat(rawi);
  try { return resolve(pack, choiceOn(pack, cat, settled(rawi, cat).choice).choice); }
  catch (e) { if (!(e instanceof Refused)) throw e; return defaultOf(pack); }
}
/** The whole āyah of a word, with what of it is on the pages beside. */
async function wholeAyah(r: Reading, slot: string): Promise<PageAyah | null> {
  const parts = ayatOf(await joinedView(r.rawi, r.page)), i = parts.findIndex((a) => a.slots.includes(slot));
  if (i < 0) return null;
  let a = parts[i], first = r.page, last = r.page, open = i === 0 && !a.begins;
  while (open && allPages.includes(first - 1)) {
    const on = ayatOf(await joinedView(r.rawi, --first)), z = on[on.length - 1];
    if (!z || z.end !== null || z.surah !== a.surah) break;
    a = { ...a, slots: [...z.slots, ...a.slots], words: [...z.words, ...a.words] };
    open = on.length === 1 && !z.begins;
  }
  while (a.end === null && allPages.includes(last + 1)) {
    const z = ayatOf(await joinedView(r.rawi, ++last))[0];
    if (!z || z.surah !== a.surah) break;
    a = { ...a, slots: [...a.slots, ...z.slots], words: [...a.words, ...z.words], end: z.end, ayah: z.ayah };
  }
  return a;
}
export async function copyText(text: string): Promise<boolean> {
  try { await navigator.clipboard.writeText(text); return true; }
  catch {
    // (a browser that gives no clipboard to the page: the old way, by a selection)
    const f = document.createElement("textarea");
    f.value = text;
    f.className = "sr-only";
    document.body.append(f);
    f.select();
    const ok = document.execCommand("copy");
    f.remove();
    return ok;
  }
}
/** A reading's full name as a report writes it, in English. */
function inEnglish(id: string): string {
  const of = site.ruwat.find((x) => x.id === rawiOf(id))?.full ?? id, b = beside.tree?.besides.find((x) => x.id === id);
  return b ? `${of} · ${b.name.en}` : of;
}
function reportOf(r: Reading, slot: string): Report {
  const it = wordOf(r.view, slot), on = r.stops?.on.get(slot), label = on?.row?.f[on.form]?.[0];
  return {
    rawi: inEnglish(r.rawi), page: `page ${r.page}, ${layout.rows} lines${layout.id === "indopak15" ? " (Indo-Pak)" : ""}`, place: `${placeLine(wordPlace(r.view, slot), numberingOf(r.rawi)?.name)} [${slot}]`,
    word: asSpelt((it && drawnText(it)) ?? ""),
    choices: Object.entries(choices[r.rawi] ?? {}).map(([k, w]) => `${keyName(keyOf(r.rawi, k), true)}: ${wajhName(keyOf(r.rawi, k), w, true)}`),
    stop: on ? (label ? r.stops?.bundle?.labels[label]?.en ?? label : "its plain stop") : null,
    shown: `${state.script} script, ${state.pauses ? "indopak" : state.print && usesPrint(layout.id, false, settings.free) ? "madinah (16-line print’s)" : "madinah"} signs, sajdahs: ${settings.sajdahs}`, version: versionLine(readingsOf(r.rawi).index),
  };
}
async function actOn(r: Reading, slot: string, act: Act) {
  const say = (html: string) => { const n = card.querySelector(".act-note"); if (n) { n.innerHTML = html; n.scrollIntoView({ block: "nearest" }); } };
  if (act === "report") {
    const rep = reportOf(r, slot);
    say(`<p>${t("Send this word’s details to us by email, share them with someone who can pass them on, or use a form on GitHub, which is public and needs an account. Nothing is sent until you send it.")}</p>` +
      `<div class="acts"><a class="btn" href="${esc(mailUrl(rep, reportBody(rep)))}">${t("Email")}</a><button data-act="send">${t("Share the details")}</button><a class="btn" target="_blank" rel="noopener" href="${esc(reportUrl(rep))}">${t("Open the form")}</a><button data-act="copy">${t("Copy the details")}</button></div>`);
    for (const x of ["send", "copy"] as const) card.querySelector<HTMLElement>(`.act-note [data-act=${x}]`)!.addEventListener("click", () => void actOn(r, slot, x));
    return;
  }
  if (act === "send") {
    const text = reportBody(reportOf(r, slot));
    if (await sendText(text) === "none") say(await copyText(text) ? t("Copied: paste it in a message.") : t("It could not be copied."));
    return;
  }
  if (act === "copy") { say(await copyText(reportBody(reportOf(r, slot))) ? t("Copied.") : t("It could not be copied.")); return; }
  let a: PageAyah | null = null;
  try { a = await wholeAyah(r, slot); } catch (e) { console.error(e); }
  if (!a) { say(t("The whole āyah could not be loaded. Check the connection and try again.")); return; }
  if (act === "mark") {
    const was = ayahMark(r, a);
    setBookmarks(was ? state.bookmarks.filter((b) => b !== was) : toggled(state.bookmarks, { rawi: r.rawi, slot: a.slots[0], of: "ayah", surah: a.surah, ayah: a.ayah, at: Date.now() }));
    if (state.selected === slot) openCard(slot);
    say(was ? t("Bookmark removed.") : t("Bookmarked. Your bookmarks are in Go to."));
    return;
  }
  const name = surahName(a.surah)?.name;
  const text = shareText({ words: a.words, sign: a.end, place: `${SURAH_WORD} ${name ?? ""} ${a.ayah !== null ? arDigits(a.ayah) : ""}`.trim(), rawi: RAWI.get(r.rawi)?.full ?? r.rawi, link: ayahLink(location.origin, r.rawi, a.slots[0]) });
  if (await sendText(text) !== "none") return;
  say(await copyText(text) ? t("Copied, with a link to the āyah: paste it where you like.") : t("It could not be copied."));
}

// --- a stop on the word (the card's "Stop here"; src/stops.ts, engine/src/stops.rs) -------------------------------------

/** The card's foot button for a stop, in one slot: "Stop here", and once the word is stopped on "Read on" (it stands in
 *  sight whatever the length of the rulings); and what a press came to, if not a stop, said under the place line. */
function stopControl(r: Reading, slot: string): { button: string; notes: string } {
  const none = { button: "", notes: "" };
  const ways = waysOf(r.rows?.[slot]);
  if (r.stops?.on.has(slot)) {
    // (the count's line is kept, unseen, so that the row is as high as it was and no button moves)
    return { button: `<button class="stopbtn" data-readon>${READ_ON_ICON}<span>${t("Read on")}</span>${ways > 1 ? `<small aria-hidden="true">&#160;</small>` : ""}</button>`, notes: "" };
  }
  const n = state.stopNote && state.stopNote.rawi === r.rawi && state.stopNote.page === r.page && state.stopNote.slot === slot ? state.stopNote : null;
  const busy = n?.kind === "loading";
  return {
    button: `<button class="stopbtn" data-stop${busy ? " disabled aria-busy=\"true\"" : ""}>${STOP_ICON}<span>${busy ? t("Loading the stop…") : t("Stop here")}</span>` +
      `${!busy && ways > 1 ? `<small>${t("{0} ways", ways)}</small>` : ""}</button>`,
    notes: (r.stops?.asked ? `<div class="note">${t("You are stopped on another word; this moves the stop here.")}</div>` : "") +
      (n && !busy ? `<div class="note warn" role="status">${stopNoteText(n, r)}</div>${endNotDrawn(n, r)}` : ""),
  };
}

/** Of a stop an option of the reader's keeps from being drawn: how the word's end is read with it all the same, where the data has
 *  that by the option's values (the length of Warsh's badal before the last letter: engine/src/ends.rs). */
function endNotDrawn(n: StopNote, r: Reading): string {
  const { bundle, row } = n.of ?? {};
  return bundle && row?.l && n.keys?.includes(row.l[0]) ? waysSection(r, bundle, n.slot, row, row.d ?? 0, new Set()) : "";
}

/** The card's part about a stop on its word: the stop drawn, with its forms and the way back. */
function stopSection(r: Reading, slot: string, shown: Set<string>): string {
  const on = r.stops?.on.get(slot), b = r.stops?.bundle;
  if (!on || !b) return "";
  const back = `<div class="note">` +
    (settingStops(r).has(slot) ? t("Read on joins it to the next word until you turn the page. All the stops: Settings, Stops.") : t("Read on joins it to the next word.")) + `</div>`;
  const head = `<div class="stoph" role="status">${t("Stopped here")}</div>`;
  if (!on.row) return `<div class="stopbox on">${head}<div class="note">${t("Written the same at a stop, and the next word starts the same way.")}</div>${back}</div>`;
  const row = on.row;
  const its = stopItems(row, on.form, on.start, on.value) ?? {};
  const text = (s: string) => Object.hasOwn(b.items[its[s]] ?? {}, "text");
  const lines: string[] = [];
  const verse = (rule: string, wajh = "", at = slot) => ruleVerse(rule, r.rawi, wajh, at);
  // the word: its stop form where its letters change; else how its end is read (engine/src/stops.rs `End`, with pages)
  const end = row.e ? b.ends?.[row.e] : undefined;
  if (text(slot)) lines.push(t("Drawn in its stop form."));
  else if (end) lines.push(esc(term(end.en)) + shahidHtml(verse(`ends:${row.e}`), citeLine(end.cites), shown));
  else lines.push(t("Written the same at a stop."));
  if (its[slot] !== undefined && !text(slot)) {
    const own = b.items[its[slot]] as { rules?: unknown[] | null } | undefined;
    if (own && Object.hasOwn(own, "rules") && !own.rules?.length) lines.push(t("No rule is left on it at the stop."));
    else if (!((row.o?.[1].length ?? 0) > 1 && own?.rules?.length === 1)) lines.push(t("Its rules at the stop are listed above."));
  }
  const next = Object.keys(its).filter((s) => s !== slot);
  if (next.length) lines.push(next.some(text) ? t("The next word is drawn as a fresh start.") : t("The next word is read as a fresh start; its letters do not change."));
  // where the reader starts again, if not at the next word (engine/src/stops.rs, `r`)
  const again = row.r?.[on.form];
  if (again) lines.push(`${again[1] ? t("Start again from {0}, inside this word, not from the next word.", `<span class="ar" dir="rtl" lang="ar">${esc(again[1])}</span>`)
    : again[0] === slot ? t("Start again from this word, not from the next word.") : t("Start again from the word before, not from the next word.")} <span class="cites">${esc(saidCites(citeLine(again[2])))}</span>`);
  // the ways, a line for each ruling (src/stopgroups.ts); under the one chosen its verse, or its pages where no verse gives it
  type Way = ReturnType<typeof stopForms>[number] & { verse: Shahid | null };
  const rules = formRules(row.f.map(([label]) => label));
  const forms: Way[] = stopForms(b, row).map((f) => ({ ...f, verse: f.label ? together(rules[f.i].map((x) => verse(x))) : null }));
  const both = (n: Name) => (n.ar ? `<span class="ar" dir="rtl" lang="ar">${esc(n.ar)}</span>${isArabic() ? "" : " "}` : "") +
    (isArabic() && n.ar ? "" : `<span class="en">${esc(n.en)}</span>`);
  const choose = (kind: "form" | "start" | "value", label: string, ways: readonly Way[], now: number, sections: StopSection[]) => {
    const chosen = ways.find((f) => f.i === now);
    const button = ({ form: f, how }: GroupWay, text: string, alone: boolean) =>
      `<button role="radio" aria-checked="${f.i === now}" data-${kind}="${f.i}" tabindex="${f.i === now ? 0 : -1}"${f.refused ? " disabled" : ""}` +
      `${alone ? "" : ` aria-label="${esc((f.labels && named(f.labels)) || how)}${f.isDefault ? `${t(", ")}${t("default")}` : ""}"`}>${text}` +
      `${f.isDefault ? `<span class="def">${t("default")}</span>` : ""}${f.refused ? `<span class="def">${t("not with the default options")}</span>` : ""}</button>`;
    const group = (g: StopGroup) => {
      const alone = g.ways.length === 1, on = g.ways.some((w) => w.form.i === now);
      return `<div class="way${alone ? " alone" : ""}${on ? " on" : ""}">` +
        (alone ? button(g.ways[0], both(g.name) + (g.ways[0].how ? ` <span class="en">(${esc(g.ways[0].how)})</span>` : ""), true)
          : `<div class="ruling">${both(g.name)}</div><div class="hows">${g.ways.map((w) => button(w, `<span>${esc(w.how)}</span>`, false)).join("")}</div>`) +
        `${on && chosen ? shahidHtml(chosen.verse, citeLine(chosen.cites), shown) : ""}</div>`;
    };
    return `<div class="forms" role="radiogroup" aria-label="${esc(label)}">` +
      sections.map((x) => (x.head ? `<div class="with">${t("{0}, with:", both(x.head))}</div><div class="under">${x.groups.map(group).join("")}</div>` : x.groups.map(group).join(""))).join("") + `</div>`;
  };
  const one = (f: Way) => `${(isArabic() && f.labels?.ar) || f.labels?.en ? dataName(f.labels!) : esc(f.label!)}${shahidHtml(f.verse, citeLine(f.cites), shown)}`;
  let chooser = "";
  if (forms.length > 1) {
    chooser = `<div class="note">${t("{0} ways to stop on it for {1}; only the one chosen is drawn:", forms.length, esc(NAMES[r.rawi] ?? r.rawi))}</div>` +
      choose("form", t("Stop forms"), forms, on.form, stopGroups(forms));
  } else if (forms[0].label) {
    chooser = `<div class="note">${one(forms[0])}</div>`;
  }
  // the word's own option at a stop: a choice between its values, kept for his other stops where it is not of this place
  const values: Way[] = stopValues(b, row).map((v) => ({ ...v, verse: verse(`stopopt:${row.o![0].split("@")[0]}`, v.label ?? "") }));
  if (values.length > 1) {
    chooser += `<div class="note">${row.o![0].includes("@") ? t("{0} ways to read it at a stop:", values.length) : t("{0} ways to read it at a stop; your choice is kept for the other stops:", values.length)}</div>` +
      choose("value", t("Ways to read it at a stop"), values, on.value, eachAlone(values));
  }
  // the ways to start on the next word: one that an option of the reader's changes is not drawn, as the stop itself is not
  const starts: Way[] = stopStarts(b, row).map((f) => ({ ...f, verse: verse(`start:${f.label}`, "", Object.keys(row.n![f.i][2]).find((x) => x !== slot)), refused: stopBlockers(r.pack, r.pageChoice, b, row, f.i).length > 0 }));
  if (starts.length > 1) {
    chooser += `<div class="note">${t("{0} ways to start on the next word:", starts.length)}</div>` + choose("start", t("Ways to start on the next word"), starts, on.start, eachAlone(starts));
  } else if (starts.length) chooser += `<div class="note">${t("The next word starts {0}", one(starts[0]))}</div>`;
  return `<div class="stopbox on">${head}${lines.map((l) => `<div class="note">${l}</div>`).join("")}${chooser}${waysSection(r, b, slot, row, on.form, shown)}${back}</div>`;
}

/** The ways the stop's last letter is read (sukūn, ishmām, rawm, with the lengths before it): said, never drawn. */
function waysSection(r: Reading, b: StopBundle, slot: string, row: StopRow, form: number, shown: Set<string>): string {
  const choice = r.showing === "choice" ? r.pageChoice : {};
  const w = stopWays(b, row, form, choice);
  if (!w) return "";
  // (a way or a length the data does not name is left out, never shown by its id)
  const name = (l: { ar?: string; en?: string } | null) => esc((isArabic() ? named(l) : l?.en) ?? "");
  const item = (x: (typeof w.ways)[number]) => {
    const lengths = x.lengths.map((l) => name(l.labels)).filter(Boolean).join(t("; "));
    return `<li>${!isArabic() && x.labels?.ar ? `<span class="ar" dir="rtl" lang="ar">${esc(x.labels.ar)}</span> ` : ""}${name(x.labels)}` +
      `${lengths ? `: ${lengths}` : ""}${x.second ? ` ${t("(some allow it)")}` : ""}</li>`;
  };
  return `<div class="note ways">${t("How its end is read (not drawn on the page):")}<ul>${w.ways.map(item).join("")}</ul>` +
    `${w.why ? `${esc(term(w.why))} ` : ""}${shahidHtml(ruleVerse(`ways:${b.ways![waysAt(row, form, choice)!][2] ?? "plain"}`, r.rawi, "", slot), citeLine(w.cites), shown)}</div>`;
}

/** The names of the reader's options that change a stop. A key that only follows another is changed by that one. */
export function changing(r: Reading, keys: readonly string[]): string[] {
  const set = new Set(keys.flatMap((k) => (Object.hasOwn(choices[r.rawi] ?? {}, k) ? [k] : r.settled.followed[k] ?? [k])));
  return [...set].map((k) => keyText(catalogues.get(r.rawi)?.keys.find((x) => x.key === k)));
}
function stopNoteText(n: StopNote, r: Reading): string {
  switch (n.kind) {
    case "failed": return t("The stop forms could not be loaded. Check the connection and press Stop here again. The page is unchanged.");
    case "refused": return t("This page is shown in the default reading, so no stop is drawn.");
    case "blocked": {
      const names = changing(r, n.keys ?? []);
      return names.length > 1 ? t("The stop is drawn for the default options only, and these options of yours change it: {0}. Reset them to see the stop.", inList(names))
        : t("The stop is drawn for the default options only, and this option of yours changes it: {0}. Reset it to see the stop.", inList(names));
    }
    default: return "";
  }
}

/** "Stop here": the stop data of the rāwī's page fetched (once), the stop drawn; or the card says why not, the page as it was. */
async function stopHere(r: Reading, slot: string) {
  const at = { rawi: r.rawi, page: r.page, slot };
  state.stopNote = { ...at, kind: "loading" };
  state.cardFocus = "[data-stop]";
  openCard(slot);
  const still = () => state.selected === slot && onScreen(at.rawi, at.page);
  let note: StopNote | null = null;
  try {
    if (r.showing !== "choice") note = { ...at, kind: "refused" };
    else {
      const { bundle, page } = await readingsOf(r.pack.rawi).stops(r.pack), row = page.stops[slot] ?? null;
      const block = row ? stopBlockers(r.pack, r.pageChoice, bundle, row, 0, slot) : [];
      if (block.length) note = { ...at, kind: "blocked", keys: block, of: { bundle, row: row! } };
      else if (still()) {
        state.stop = { ...at, ...stopOf(r.rawi, slot, row), bundle };
        if (state.readOver) state.readOver = { ...state.readOver, slots: new Set([...state.readOver.slots].filter((s) => s !== slot)) };
        state.stopNote = null;
        state.cardFocus = JUST_STOPPED;
        sayDrawn(t("Stopped on this word. Read on returns to the joined reading."));
        return;
      }
    }
  } catch (e) {
    console.error(e);
    note = { ...at, kind: "failed" };
  }
  state.stopNote = note;
  if (still()) { state.cardFocus = "[data-stop]"; openCard(slot); }
}

/** The stop drawn on a word as one the reader asked for: a choice on the card of one of the setting's makes it his. */
function askedFor(r: Reading, slot: string): Stop | null {
  const on = r.stops?.on.get(slot), bundle = r.stops?.bundle;
  return on && bundle ? { ...on, rawi: r.rawi, page: r.page, bundle } : null;
}
function setStopForm(on: Stop, i: number) {
  if (!on.row?.f[i]?.[2]) return;
  state.stop = { ...on, form: i };
  state.cardFocus ??= `[data-form="${i}"]`;
  holdFlash();
  draw();
}

function setStopStart(on: Stop, i: number) {
  if (!on.row?.n?.[i]) return;
  state.stop = { ...on, start: i };
  state.cardFocus ??= `[data-start="${i}"]`;
  holdFlash();
  draw();
}

function setStopValue(on: Stop, i: number) {
  const o = on.row?.o, v = o?.[1][i];
  if (!o || !v) return;
  const { [o[0]]: _, ...rest } = atStop[on.rawi] ?? {};
  atStop[on.rawi] = i ? { ...rest, [o[0]]: v[0] } : rest;
  state.stop = { ...on, value: i };
  state.cardFocus ??= `[data-value="${i}"]`;
  holdFlash();
  draw();
}

/** The words of a reading the setting puts a stop on, whatever has been read over. */
const settingStops = (r: Reading): ReadonlySet<string> =>
  new Set(stopPlaces(r.view, pageSigns(), stopSet(settings)));

function readOn(r: Reading, slot: string) {
  const { rawi, page } = r;
  const over = state.readOver && state.readOver.rawi === rawi && state.readOver.page === page ? state.readOver.slots : [];
  if (state.stop?.slot === slot) state.stop = null;
  state.stopNote = null;
  if (settingStops(r).has(slot)) state.readOver = { rawi, page, slots: new Set([...over, slot]) };
  state.cardFocus = "[data-stop]";
  sayDrawn(t("Reading on."));
}
/** The page drawn again, then what happened said: said before it, the redrawn card's focus speaks over it. */
function sayDrawn(said: string) {
  live.textContent = "";
  void draw().then(() => { live.textContent = said; });
}

/** A page turn, another rāwī, an option: the stop ends (the next draw shows the page as the setting has it). */
export function endStop() {
  state.stop = null;
  state.readOver = null;
  state.stopNote = null;
}

/** Takes what the section asks for. */
export function initCard(deps: CardDeps) {
  ({ atStop, choices, draw, holds, JUST_STOPPED, onScreen, pageSigns, paint, readingOf, setBookmarks, settled, showWord, stopOf, surahName, surfaces, wordOf, wordStops } = deps);
}
