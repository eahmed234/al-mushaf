/** The shawāhid: the verse of the Shāṭibiyyah or the Durrah behind a ruling, shown under it. */
import { saidCites, arDigits, said } from "../i18n.ts";
import { esc } from "../a11y.ts";
import { verseReader } from "../beside.ts";
import { SHAWAHID_SCHEMA, baytsOf, shahidLine, shahidOf, farshShahid, type Shawahid, type Shahid } from "../shawahid.ts";
import type { CatKey } from "../options.ts";
import { card } from "./dom.ts";
import type { Reading } from "./types.ts";
import { state } from "./state.ts";
import { json, index, catalogues } from "./book.ts";
import { citesOf } from "./words.ts";

/** What this asks of the rest of the reader. */
export interface ShawahidDeps {
  openCard: (slot: string) => void;
  renderPanel: (r: Reading) => void;
  renderTour: () => void;
}
let openCard: ShawahidDeps["openCard"];
let renderPanel: ShawahidDeps["renderPanel"];
let renderTour: ShawahidDeps["renderTour"];

// --- the shawāhid (src/shawahid.ts): the verse of a ruling, where the poems give one; else its pages ---------------------

/** The verses, fetched once the first page is up, or when a card first wants them; null where they could not be had (the pages
 *  stand in, and the next card or page asks again). */
let shawahid: Shawahid | null = null;
let shawahidLoad: Promise<void> | null = null, shawahidFailed = false;
export function needShawahid() {
  if (shawahid || shawahidLoad) return;
  shawahidLoad = json<Shawahid>(index.more.shawahid.file).then((d) => {
    if (d.schema !== SHAWAHID_SCHEMA) throw new Error(`schema ${d.schema}`);
    shawahid = d;
  }).catch(() => { shawahidFailed = true; }).then(() => {
    if (state.selected && !card.hidden) openCard(state.selected);
    if (state.current[0]) renderPanel(state.current[0]);
    renderTour();
    shawahidLoad = null;   // (last: the card drawn above must not ask again at once)
  });
}
/** A ruling's pages, where they stand in for its verse: not while the verses are on their way. */
const inPlace = (cites: string) => (shawahid || shawahidFailed ? cites : "");
const citesHtml = (cites: string) => (inPlace(cites) ? `<div class="cites">${esc(saidCites(cites))}</div>` : "");
/** The verses as the poem is written, two halves each, right to left; numbered where there are several. `shown`: those the card has
 *  already, left out. */
function baytsHtml(s: Shahid, shown?: Set<string>): string {
  const all = baytsOf(shawahid!, s), vs = all.filter((v) => !shown?.has(`${s.poem} ${v.n}`));
  vs.forEach((v) => shown?.add(`${s.poem} ${v.n}`));
  return vs.length ? `<div class="bayts" dir="rtl" lang="ar">${vs.map((v) => `<p>${all.length > 1 ? `<span class="n">${arDigits(v.n)}</span>` : ""}<span>${esc(v.a)}</span> <span>${esc(v.b)}</span></p>`).join("")}</div>` : "";
}
export const shahidHtml = (s: Shahid | null, cites: string, shown?: Set<string>, after = "") => {
  const line = s ? `<div class="cites">${esc(said(shahidLine(s)))}</div>` : citesHtml(cites);
  // (`after`: a button that stands on the cite's own line)
  const row = after ? `<div class="citerow">${line || "<span></span>"}${after}</div>` : line;
  return s ? `<div class="shahid">${baytsHtml(s, shown)}${row}</div>` : row;
};
/** The verse of an option, all its ways together. */
export const keyShahid = (k: CatKey, rawi: string): Shahid | null => {
  if (k.kind === "farsh") return k.slot ? farshVerse(k.slot, rawi) : null;
  const [rule, slot] = k.key.split("@");
  return ruleVerse(rule, rawi, undefined, slot);
};
/** The verse of a ruling, and of a farsh word, for the reading shown: none where it is one of the options of its ways
 *  (src/beside.ts `verseReader`). */
export const ruleVerse = (rule: string, rawi: string, wajh?: string, slot?: string | null): Shahid | null => {
  const of = verseReader(rawi, catalogues.get(rawi)?.relations?.ways, rule, slot);
  return shawahid && of ? shahidOf(shawahid, rule, of, wajh, slot) : null;
};
export const farshVerse = (slot: string, rawi: string): Shahid | null => {
  const of = verseReader(rawi, catalogues.get(rawi)?.relations?.ways, "farsh", slot);
  return shawahid && of ? farshShahid(shawahid, slot, of) : null;
};
/** The options whose verses are unfolded, kept across redraws. */
export const openVerses = new Set<string>();
/** An option's row names its verse; the verse itself unfolds. */
export function rowShahid(k: CatKey, rawi: string): string {
  const s = keyShahid(k, rawi);
  if (!s) return citesHtml(citesOf(k));
  return `<details class="shahid" data-v="${esc(k.key)}"${openVerses.has(k.key) ? " open" : ""}><summary class="cites">${esc(said(shahidLine(s)))}</summary>${baytsHtml(s)}</details>`;
}
export const keyOf = (rawi: string, key: string) => catalogues.get(rawi)?.keys.find((k) => k.key === key);

/** Takes what the section asks for. */
export function initShawahid(deps: ShawahidDeps) {
  ({ openCard, renderPanel, renderTour } = deps);
}
