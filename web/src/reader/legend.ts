/** The key: what the page's marks say, and the next page where two readings differ. */
import { compareReadings } from "../compare.ts";
import { SIGN_GLYPH } from "../shape.ts";
import { compareSlots } from "../edition.ts";
import { tulShape, type PageView, type Item, type DrawList } from "../layout.ts";
import { publicLabel } from "../publish.ts";
import { t, isArabic, said, num, differSaid } from "../i18n.ts";
import { esc } from "../a11y.ts";
import { LIGHT_LAM_SLOT } from "../madd.ts";
import { lengthNames, KEY_SIGNS, KEY_SQUARES } from "../madd_reader.ts";
import { monoSample } from "../mono.ts";
import { $, marks, rawiSel, pageIn, keyEl } from "./dom.ts";
import type { Reading } from "./types.ts";
import { state } from "./state.ts";
import { catalogues, allPages, pairNames } from "./book.ts";
import { itemSVG } from "./words.ts";
import { shut } from "./sheet.ts";

/** What this asks of the rest of the reader. */
export interface LegendDeps {
  cardFrom: (back: () => HTMLElement | null, hit: { slot: string; r: Reading; }) => void;
  joinedView: (rawi: string, page: number) => Promise<PageView>;
  jump: (page: number, seek?: { page: number; words: (v: PageView) => string[]; } | null, slot?: string | undefined) => void;
  shown: () => Reading[];
  signed: (r: Reading) => string[];
  wordEl: (rawi: string, slot: string) => HTMLElement | null;
  wordOf: (v: PageView, slot: string) => Extract<Item, { t: "word" }> | undefined;
}
let cardFrom: LegendDeps["cardFrom"];
let joinedView: LegendDeps["joinedView"];
let jump: LegendDeps["jump"];
let shown: LegendDeps["shown"];
let signed: LegendDeps["signed"];
let wordEl: LegendDeps["wordEl"];
let wordOf: LegendDeps["wordOf"];

// --- the key: the page's marks, wrapped by the browser (layout's own legend is off here) ------------------------------

export function renderKey() {
  const seen = new Map<string, DrawList["legend"][number]>();
  for (const r of shown()) for (const e of r.dl!.legend) seen.set(`${e.colour} ${e.label} ${e.how}`, e);
  const ul = $("legend"), empty = $("legend-empty");
  ul.innerHTML = [...seen.values()].map((e) => {
    const bar = e.how === "word bar", dash = bar && (e.label.startsWith("farsh") || e.label.startsWith(t("farsh · {0}", "")));
    const line = state.theme === "mono" ? monoSample(e) : bar ? `bar${dash ? " dash" : ""}` : "";
    // (the layout's own words; a rule's are the catalogue's, in the interface's language already: labels.ts)
    const lab = e.label === "farsh" ? t("farsh") : e.label === "farsh (word)" ? t("farsh (word)") : e.label;
    const sw = line ? `<span class="sw ${line}" style="border-color:${e.colour}"></span>` : `<span class="sw" style="background:${e.colour}"></span>`;
    return `<li><span class="sws" aria-hidden="true">${sw}</span><span class="lab">${esc(lab)}<span class="how">${bar ? t("word bar") : t("letter")}</span></span></li>`;
  }).join("");
  $("key-letter").innerHTML = state.theme === "mono" ? `<span class="sw bar letter"></span>${t("line under a letter")}` : `<span class="sw"></span>${t("coloured letter")}`;
  // a second rule on a letter, where the page has one (layout/shared.ts)
  const both = $("key-shared");
  both.hidden = !shown().some((r) => r.dl!.decorations.some((d) => d.kind === "bar" && d.second));
  both.innerHTML = state.theme === "mono" ? `<span class="sw bar two"></span>${t("two lines under a letter: two rules")}` : `<span class="sw bar letter"></span>${t("line under a coloured letter: a second rule")}`;
  // the madd signs (src/madd_reader.ts): drawn from the same outlines as the page's
  const on = shown()[0];
  const box = $("key-madd");
  box.hidden = !on;
  const list = box.querySelector("ul")!;
  list.innerHTML = "";
  if (on) {
    const keys = catalogues.get(on.rawi)?.keys ?? [], names = lengthNames(keys, on.madd.alifs);
    // (madd_reader.ts names a length by its English label: the same label's Arabic)
    if (isArabic()) for (const [n, en] of names) {
      const ar = keys.flatMap((k) => Object.values(k.labels ?? {})).find((l) => l.ar && l.en && publicLabel(l.en) === en)?.ar;
      if (ar) names.set(n, ar);
    }
    const G = state.shaper.glyphOf(0x0653)!, [bx0, by0, bx1, by1] = state.shaper.inkBounds(G);
    const tul = tulShape(state.shaper, G);
    const [sx0, sy0, sx1, sy1] = tul.box;
    const W = Math.max(bx1 - bx0, sx1 - sx0) * 1.3, H = Math.max(by1 - by0, sy1 - sy0) * 1.3;
    // y up in the font: flipped, each outline centred on its own box
    const svg = (d: string, [x0, y0, x1, y1]: readonly number[]) => `<svg class="sg madd" viewBox="${-W / 2} ${-H / 2} ${W} ${H}" aria-hidden="true">` +
      (d ? `<path transform="scale(1 -1) translate(${-(x0 + x1) / 2} ${-(y0 + y1) / 2})" d="${d}"/>` : `<path class="none" d="M${-W * 0.3} 0H${W * 0.3}"/>`) + `</svg>`;
    const sign = [svg("", [0, 0, 0, 0]), svg(state.shaper.glyphPath(G) ?? "", [bx0, by0, bx1, by1]), svg(tul.d, tul.box)];
    list.innerHTML = KEY_SIGNS.map((k, i) => `<li><span>${sign[i]}${esc([names.get(k.alifs), said(k.how)].filter(Boolean).join(": "))}</span></li>`).join("");
    // the squares, those on the page
    const squares = shown().flatMap((r) => r.dl!.glyphs.filter((g) => g.mark === "sound"));
    const drawn = new Set(squares.map((g) => g.g)), lam = squares.some((g) => g.slot === LIGHT_LAM_SLOT);
    const how = (k: (typeof KEY_SQUARES)[number]) => (lam && k.glyph === SIGN_GLYPH.square ? "empty square: tarqīq, a light rāʾ or lām" : k.how);
    list.innerHTML += KEY_SQUARES.filter((k) => drawn.has(k.glyph)).map((k) => `<li><span>${svg(state.shaper.glyphPath(k.glyph) ?? "", state.shaper.inkBounds(k.glyph))}${esc(said(how(k)))}</span></li>`).join("");
  }
  // the empty sajdah sign, where the page has it
  const thanks = SIGN_GLYPH.sajdahThanks, li = $("key-thanks");
  li.hidden = !shown().some((r) => r.dl!.glyphs.some((g) => g.g === thanks));
  if (!li.hidden) {
    const [x0, y0, x1, y1] = state.shaper.inkBounds(thanks), h = (y1 - y0) * 1.1;
    li.innerHTML = `<span><svg class="sg" viewBox="${(x0 + x1 - h) / 2} ${-(y0 + y1 + h) / 2} ${h} ${h}" aria-hidden="true"><path transform="scale(1 -1)" d="${state.shaper.glyphPath(thanks)}"/></svg>${t("empty sajdah sign: a sajdah of thanks, not of recitation")}</span>`;
  }
  // comparing: the words the two read differently, and the way to the next page that has one
  const [mine, other] = state.current, differs = mine?.differs, wordButton = (r: Reading, s: string, more = "", name = "") => { const it = wordOf(r.view, s); return it ? `<li><button data-word="${s}" data-in="${r.rawi}"${name ? ` aria-label="${esc(name)}"` : ""}>${itemSVG(it)}${more}</button></li>` : ""; };
  // (said shorter on the narrowest screens: index.html)
  const either = (long: string, short: string) => `<span class="long">${long}</span><span class="short">${short}</span>`;
  const n = `<b>${num(differs?.size ?? 0)}</b>`;
  $("cmp-count").innerHTML = !differs || !other ? "" : differs.size ? either(differSaid(differs.size, n), differSaid(differs.size, n, true)) : either(t("The two read this page the same."), t("No difference"));
  $("key-diff").hidden = !differs || !other;
  if (differs && other) {
    $("key-diff-h").textContent = differs.size ? t("Words they read differently on this page: {0}", differs.size) : t("The two read this page the same.");
    const [m, h] = pairNames(mine.rawi, other.rawi);
    // (said which word is whose: the two forms alone may sound alike)
    $("key-diff-list").innerHTML = [...differs].sort(compareSlots).map((s) => {
      const a = wordOf(mine.view, s), b = wordOf(other.view, s);
      return wordButton(mine, s, b ? `<span aria-hidden="true">/</span>${itemSVG(b)}` : "", b ? `${m}: ${a?.text ?? ""}${t(", ")}${h}: ${b.text ?? ""}` : "");
    }).join("");
  }
  // the words a stop changes
  const stops = shown().flatMap((r) => signed(r).sort(compareSlots).map((s) => ({ r, s })));
  $("key-stops").hidden = !stops.length;
  $("key-stops-h").textContent = t("Words with more than one way to stop, a form of their own there, or an imālah read only at a stop: {0}", stops.length);
  $("key-stops-list").innerHTML = stops.map(({ r, s }) => wordButton(r, s)).join("");
  empty.hidden = seen.size > 0 || stops.length > 0;
  empty.textContent = marks.checked ? t("Nothing on this page is marked.") : t("Marks are off (Settings, Marks).");
}
/** Turn to the next page the two compared read differently. */
let seeking = 0;
export async function nextDiffering() {
  const seq = ++seeking, own = rawiSel.value, other = state.cmpRawi, ps = allPages, say = (s: string) => { for (const id of ["key-next-msg", "cmp-next-msg", "diff-next-msg"]) { const el = document.getElementById(id); if (el) el.textContent = s; } };
  if (!other) return;
  say(t("Looking…"));
  try {
    for (const p of ps.slice(ps.indexOf(+pageIn.value) + 1)) {
      const [a, b] = await Promise.all([joinedView(own, p), joinedView(other, p)]);
      if (seq !== seeking || state.cmpRawi !== other || rawiSel.value !== own) return;
      const first = [...compareReadings(a, b).keys()].sort(compareSlots)[0];
      if (!first) continue;
      say("");
      shut();
      jump(p, null, first);
      return;
    }
    say(t("They read every page after this one the same."));
  } catch (e) { console.error(e); say(t("The next pages could not be loaded. Check the connection and try again.")); }
}

/** Takes what the section asks for. */
export function initLegend(deps: LegendDeps) {
  ({ cardFrom, joinedView, jump, shown, signed, wordEl, wordOf } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountLegend() {

  keyEl.addEventListener("click", (e) => {
    const b = (e.target as Element).closest<HTMLElement>("[data-word]"), r = b && state.current.find((x) => x.rawi === b.dataset.in);
    if (!b || !r) return;
    shut();
    // (the list is in the tab that was shut under the page: back to the word on the page)
    const slot = b.dataset.word!, id = r.rawi;
    cardFrom(() => (b.getClientRects().length ? b : wordEl(id, slot)), { slot, r });
  });
  for (const id of ["key-next", "cmp-next"]) $(id).addEventListener("click", () => void nextDiffering());
}
