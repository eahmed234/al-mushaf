/** What is said over the page of the choices shown: those that moved with another, and those left out. */
import { farshKeySaid, farshSaid } from "../labels_said.ts";
import { t, term, said, isArabic } from "../i18n.ts";
import { esc } from "../a11y.ts";
import { placeOf, type CatKey } from "../options.ts";
import { CLOSE_ICON, notices, main } from "./dom.ts";
import type { Reading } from "./types.ts";
import { settings } from "./book.ts";
import { keyText, wajhText } from "./words.ts";
import { keyOf } from "./shawahid.ts";
import { fitMargin } from "./sheet.ts";

/** What this asks of the rest of the reader. */
export interface NotesDeps {
  changing: (r: Reading, keys: readonly string[]) => string[];
  leftOut: Map<string, [key: string, wajh: string][]>;
  partsOf: (r: Reading) => Reading[];
  wordStops: () => HTMLElement | null;
}
let changing: NotesDeps["changing"];
let leftOut: NotesDeps["leftOut"];
let partsOf: NotesDeps["partsOf"];
let wordStops: NotesDeps["wordStops"];

// --- notices ----------------------------------------------------------------------------------------------

/** An option in a sentence: its label, and a place key's āyah. */
export function keyName(k: CatKey | undefined, report = false): string {
  // (the report's words are English, as the project reads it)
  const some = report ? "an option" : t("an option");
  if (!k) return some;
  if (k.kind === "farsh" && k.slot) return farshKeySaid(k, report);
  const name = k.label ? (report ? k.label : term(k.label)) : some;
  if (k.scope !== "place" || !k.slot) return name;
  return report ? `${name} at ${placeOf(k)}` : t("{0} at {1}", name, said(placeOf(k)));
}
/** A wajh in a sentence, its length or gloss left off: "tawassuṭ, 2 alifs (4 ḥarakāt)" → "tawassuṭ". */
export function wajhName(k: CatKey | undefined, w: string, report = false): string {
  if (k?.kind === "farsh") return farshSaid(w, report);
  const l = k?.labels?.[w];
  return (!report && isArabic() ? l?.ar : "") || l?.en?.split(/,| \(/u)[0] || l?.ar || w;
}
/** Names in a sentence, one after another; `joined`: each by "and". */
export const inList = (xs: readonly string[]) => xs.join(t(", "));
export const joined = (xs: readonly string[]) => xs.reduce((a, b) => t("{0} and {1}", a, b));
export const setName = (rawi: string, key: string, wajh: string) => `${wajhName(keyOf(rawi, key), wajh)} (${keyName(keyOf(rawi, key))})`;

/** The reader has put away the note that a page is shown joined: not said again until a page has its stops. */
let joinedKnown = false;
export function renderNotices(r: Reading, all: Reading[] = [r]) {
  const out: string[] = [], rs = all.flatMap(partsOf);
  if (r.showing === "default") {
    out.push(`<div class="notice info">${t("This page could not take your choices, so it is shown in the default reading.")}</div>`);
  } else {
    for (const d of r.dropped) {
      const k = keyOf(r.rawi, d.key);
      out.push(`<div class="notice info">${t("{0}: this page has only {1}, not your {2}; it is read at the page’s default here.", keyText(k), inList(d.has.map((w) => wajhText(k, w))), wajhText(k, d.wajh))}</div>`);
    }
  }
  for (const x of rs) {
    const left = leftOut.get(x.rawi);
    if (!left?.length) continue;
    out.push(`<div class="notice info leftout always"><span>${t("Left out, as it is not read with your other choices: {0}.", esc(inList(left.map(([k, w]) => setName(x.rawi, k, w)))))}</span>` +
      `<button class="x" data-leftout-x aria-label="${t("Dismiss this note")}">${CLOSE_ICON}</button></div>`);
  }
  // the setting's stops that could not be had, or that an option of the reader's changes
  for (const x of rs) {
    // (shown without the bars too: the page has not what the reader asked of it, and nothing on it says so)
    if (x.stops?.none && settings.stops !== "joined" && !joinedKnown) {
      out.push(`<div class="notice info always"><span>${t("The stops could not be loaded, so the page is shown joined. If you are offline, reconnect and turn to it again.")}</span>` +
        `<button class="x" data-joined-x aria-label="${t("Dismiss this note")}">${CLOSE_ICON}</button></div>`);
      break;
    }
    const left = [...x.stops?.left.values() ?? []].filter((k) => k.length);
    if (left.length) {
      const by = inList(changing(x, left.flat()));
      out.push(`<div class="notice info">${left.length === 1 ? t("One stop is left joined on this page: stops are drawn for the default options only, and you changed {0}.", by) : t("{0} stops are left joined on this page: stops are drawn for the default options only, and you changed {1}.", left.length, by)}</div>`);
    }
  }
  // (the area is a live one: what stands there already is not written again, to be said again)
  const html = [...new Set(out)].join("");
  if (html !== noticesShown) notices.innerHTML = noticesShown = html;
  noticesOf = [r, all];
  if (rs.every((x) => x.stops && !x.stops.none)) joinedKnown = false;
}
let noticesShown = "", noticesOf: [Reading, Reading[]] | null = null;

/** Takes what the section asks for. */
export function initNotes(deps: NotesDeps) {
  ({ changing, leftOut, partsOf, wordStops } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountNotes() {
  notices.addEventListener("click", (e) => {
    const b = (e.target as Element).closest<HTMLElement>("[data-joined-x], [data-leftout-x]");
    if (!b || !noticesOf) return;
    if (b.dataset.joinedX !== undefined) joinedKnown = true; else leftOut.clear();
    const had = b === document.activeElement;
    renderNotices(...noticesOf);
    fitMargin();
    if (had) (notices.querySelector<HTMLElement>("button") ?? wordStops() ?? main).focus({ preventScroll: true });
  });
}
