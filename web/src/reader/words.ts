/** A word drawn beside the page as the mushaf writes it, and how a reading's keys and wujūh are named. */
import { unreadOwn, respellPhrase, respell } from "../indopak.ts";
import { drawnText, drawnItem, pieces, thanksSign, type Item, type ViewRule } from "../layout.ts";
import { FEATURE_CAT, FEATURE_LABELS, type RuleLabeller } from "../labels.ts";
import { featureName } from "../labels_said.ts";
import { farshFeature, farshText } from "../pack.ts";
import { isArabic, t, said, term } from "../i18n.ts";
import { esc } from "../a11y.ts";
import { asSpelt } from "../madd.ts";
import { placeOf, citeLine, type CatKey } from "../options.ts";
import { state } from "./state.ts";

/** What this asks of the rest of the reader. */
export interface WordsDeps {
  cap: (s: string) => string;
}
let cap: WordsDeps["cap"];

// --- Qurʾān words drawn by the page's shaper (the panel, the card) -------------------------------------

const wordSvgCache = new Map<string, string>();
/** A word of a page as a small inline SVG: as the page has it, with its signs. */
export const itemSVG = (it: Extract<Item, { t: "word" }>, madd = false): string => wordSVG(drawnText(it), "qw", madd, it.thanks, state.script === "indopak" ? unreadOwn(drawnItem(it)) : []);
/** A word as a small inline SVG, shaped like the page (font map, dot letters as words carry them). `madd`, `zeros`: src/indopak.ts `Around`. */
export function wordSVG(drawn: string | null | undefined, cls = "qw", madd = false, thanks = false, zeros: readonly number[] = []): string {
  if (!drawn) return "";
  const text = asSpelt(drawn);   // (what a screen reader is given)
  const key = `${state.script}\u0000${cls}\u0000${madd}\u0000${thanks}\u0000${zeros}\u0000${drawn}`;
  if (wordSvgCache.has(key)) return wordSvgCache.get(key)!;
  // drawn in the script of the page, the word standing alone; a screen reader still gets the engine's own text
  const written = state.script !== "indopak" ? drawn : text.includes(" ") ? respellPhrase(drawn) : respell(drawn, { before: null, after: null, begins: true, stops: true, madd, zeros }).text;
  const { pieces: full, advance } = pieces(state.shaper, written), ps = thanks ? thanksSign(state.shaper, full) : full;
  let x0 = 0, x1 = advance, y0 = -200, y1 = 900;
  const out: string[] = [];
  for (const p of ps) {
    const d = state.shaper.glyphPath(p.g);
    if (!d) continue;
    const [bx0, by0, bx1, by1] = state.shaper.inkBounds(p.g);
    x0 = Math.min(x0, p.x + bx0 * p.scale); x1 = Math.max(x1, p.x + bx1 * p.scale);
    y0 = Math.min(y0, p.y + by0 * p.scale); y1 = Math.max(y1, p.y + by1 * p.scale);
    out.push(`<path transform="matrix(${p.scale} 0 0 ${-p.scale} ${p.x.toFixed(1)} ${(-p.y).toFixed(1)})" d="${d}"/>`);
  }
  const pad = 40, w = x1 - x0 + 2 * pad, h = y1 - y0 + 2 * pad;
  const svg = `<svg class="${cls}" viewBox="${(x0 - pad).toFixed(0)} ${(-y1 - pad).toFixed(0)} ${w.toFixed(0)} ${h.toFixed(0)}" ` +
    `style="aspect-ratio:${(w / h).toFixed(3)}" role="img" lang="ar" aria-label="${esc(text)}" fill="currentColor">${out.join("")}</svg>`;
  wordSvgCache.set(key, svg);
  return svg;
}

// --- labels, straight from the catalogue -------------------------------------------------------------

// Only labels are shown: a key's `label` (and `sublabel`), a wajh's `labels` (ar, en), a farsh wajh's word. A key or wajh
// id is never visible text; a wajh the catalogue does not label (none today) shows its id.
/** A farsh wajh's feature named for the reader ("text +taqlil@3" → "taqlīl", labels.ts FEATURE_LABELS); "" for a bare
 *  text. Never the key itself: two wujūh with the same letters (12:19:8's imālah and taqlīl) differ by this. */
export function featureLabel(w: string, cls: string): string {
  const f = farshFeature(w);
  if (!f) return "";
  const name = featureName(f) ?? "";
  return name ? ` <span${cls ? ` class="${cls}"` : ""}>${esc(name)}</span>` : "";
}
/** A wajh in running text: its English label (else Arabic), or the farsh word (and its feature). */
export function wajhText(k: CatKey | undefined, w: string): string {
  if (k?.kind === "farsh") return wordSVG(farshText(w)) + featureLabel(w, "");
  const l = k?.labels?.[w];
  return l ? dataName(l) : esc(w);
}
/** A name the data has in both languages, as HTML: the interface's, the other where it has only one. */
export const dataName = (l: { ar?: string | null; en?: string | null }): string =>
  ((isArabic() && l.ar) || !l.en ? `<span dir="rtl" lang="ar">${esc(l.ar ?? "")}</span>` : esc(l.en));
/** A key's name in running text: its label, or for a farsh key its word. */
export function keyText(k: CatKey | undefined): string {
  if (!k) return t("An option");
  if (k.kind === "farsh") return `${wordSVG(k.word)} ${k.slot ? `<span class="where">${esc(said(placeOf(k)))}</span>` : ""}`;
  return `<span title="${esc(term(k.sublabel ?? ""))}">${k.label ? esc(cap(term(k.label))) : t("An option")}</span>`;
}
/** A rule's name and value, as its card and the differences say them (HTML): the key's, else the stop data's name (`own`),
 *  else the catalogue's own labels (`labelled`). Null: it has none, and is not said. */
export function ruleSaid(k: CatKey | undefined, x: ViewRule, labelled: RuleLabeller, own?: { ar?: string | null; en?: string | null }): { head: string; name: string } | null {
  // a farsh feature (ishmām, ikhtilās) has no catalogue key: its name from labels.ts FEATURE_LABELS
  const feat = x.cat === FEATURE_CAT && Object.hasOwn(FEATURE_LABELS, x.wajh) ? featureName(x.wajh)! : null;
  const name = feat ? esc(feat) : own ? dataName(own) : k && (k.kind === "farsh" || k.labels?.[x.wajh]) ? wajhText(k, x.wajh) : "";
  if (name) return { head: k ? keyText(k) : feat ? t("farsh") : "", name };
  const l = labelled(x);
  return l ? { head: "", name: esc(l.legend) } : null;
}
/** A key's cites (every wajh's), or one wajh's: one line, the pages of a book together. */
export const citesOf = (k: CatKey, w?: string): string => citeLine(k.wujuh.filter((x) => w === undefined || x.wajh === w).flatMap((x) => x.cites));

/** Takes what the section asks for. */
export function initWords(deps: WordsDeps) {
  ({ cap } = deps);
}
