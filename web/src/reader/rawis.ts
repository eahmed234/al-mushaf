/** The rāwī picker: the twenty under their qāriʾ, to read one or to compare with a second. */
import { t, isArabic, named } from "../i18n.ts";
import { esc } from "../a11y.ts";
import { rawiOf, type RawiEntry } from "../ruwat.ts";
import { ownEntry } from "../beside.ts";
import type { Turn } from "../turn.ts";
import type { makeTurner } from "../turner.ts";
import * as mg from "../margin.ts";
import { seal, IMAMS, glyph } from "../letters.ts";
import { rawiSel, $, cmpA, cmpB, rawiBtn, cmpBtn, cmpDone } from "./dom.ts";
import type { Reading, Section } from "./types.ts";
import { state } from "./state.ts";
import { RAWI, beside, site, ways, ruwat, ruwatSaid } from "./book.ts";
import { openFrom, shut, inMargin, column, setMargin } from "./sheet.ts";
import { renderKey } from "./legend.ts";

/** What this asks of the rest of the reader. */
export interface RawisDeps {
  announce: (rs: Reading[]) => void;
  canRead: (rawi: string, page?: number) => Promise<boolean>;
  draw: () => Promise<void>;
  enterTour: (replay: boolean) => void;
  noteDrawn: () => void;
  paint: (turning?: boolean, come?: string, ahead?: Section[] | undefined) => void;
  prepareAround: () => void;
  scrolling: () => boolean;
  setRawi: (id: string) => Promise<void>;
  shown: () => Reading[];
  showStep: (focus: boolean) => Promise<void>;
  step: (d: Turn, fromPage?: boolean) => void;
  turner: ReturnType<typeof makeTurner>;
}
let announce: RawisDeps["announce"];
let canRead: RawisDeps["canRead"];
let draw: RawisDeps["draw"];
let enterTour: RawisDeps["enterTour"];
let noteDrawn: RawisDeps["noteDrawn"];
let paint: RawisDeps["paint"];
let prepareAround: RawisDeps["prepareAround"];
let scrolling: RawisDeps["scrolling"];
let setRawi: RawisDeps["setRawi"];
let shown: RawisDeps["shown"];
let showStep: RawisDeps["showStep"];
let step: RawisDeps["step"];
let turner: RawisDeps["turner"];

// --- the rāwī picker (F5): the twenty under their qāriʾ, two a row, the seven then the three ---------------------

/** Who is read, in the foot line, the column's head and the Reader tab; comparing, the switch between the two. */
export function showRawi() {
  const id = rawiSel.value;
  let r = RAWI.get(id), c = state.cmpRawi ? RAWI.get(state.cmpRawi) : null;
  // two readings of one rāwī side by side: his own is named by what it is read by, too, and the switch between them by
  // that alone (their seals are the rāwī's)
  const twin = r && c && rawiOf(r.id) === rawiOf(c.id) ? beside.tree?.besides.find((x) => x.id === r!.id || x.id === c!.id) : undefined;
  if (twin && r && c) { if (r.id === twin.of) r = ownEntry(r, twin); else c = ownEntry(c, twin); }
  const own = r?.label ?? id, full = r?.full ?? own;
  $("foot-seal").innerHTML = $("mtab-seal").innerHTML = seal(id, true);
  $("foot-name").textContent = own;
  $("mtab-name").textContent = RAWI.get(rawiOf(id))?.label ?? own;   // (the tabs are narrow, and the switch in the choices says the rest)
  nameRawiButton();
  $("who-seals").innerHTML = seal(id, true) + (c ? seal(c.id, false) : "");
  $("who-name").textContent = c ? t("{0} and {1}", own, c.label) : full;
  $("who-ar").textContent = r?.ar ?? "";
  $("who-ar").hidden = isArabic() || !!c;   // (the name is Arabic already)
  $("who-one").hidden = !c;
  document.body.classList.toggle("comparing", state.cmpRawi !== null);
  $("cmp-open-label").textContent = c ? t("Change the compared reader") : t("Compare with another reader");
  // the switch: the short names where they tell the two apart (the two al-Dūrīs need their qāriʾ), the full name to a
  // screen reader
  const short = !!r && !!c && r.en !== c.en;
  for (const [b, x, on] of [[cmpA, r, !state.showCmp], [cmpB, c, state.showCmp]] as const) {
    b.innerHTML = x ? `${seal(x.id, on)}<span class="nm">${esc(twin ? named(x.id === twin.of ? twin.base : twin.name) : short ? x.en : x.label)}</span>` : "";
    const seen = b.querySelector(".nm")?.textContent ?? "", full = x?.full ?? "";
    b.setAttribute("aria-label", full.includes(seen) ? full : `${seen}${t(", ")}${full}`);
    b.setAttribute("aria-checked", String(on));
  }
  const k = $("key-cmp");
  k.hidden = !c;
  if (c) k.textContent = t("Comparing {0} with {1}: the words the two read differently are shaded. The other marks show where each differs from Ḥafṣ.", r?.label ?? "", c.label);
}
/** The foot line's rāwī button is named by what it shows, then by what it does. */
export function nameRawiButton() {
  rawiBtn.setAttribute("aria-label", t("Rāwī: {0}. Change", ["foot-name", "foot-place"].map((id) => $(id).textContent).filter(Boolean).join(" ")));
}
/** The other rāwī of the same qāriʾ. */
const sibling = (id: string) => site.ruwat.find((x) => x.qari === RAWI.get(id)?.qari && x.id !== rawiOf(id))?.id ?? null;

/** The Reader pane's names, to read by one or to compare with one. */
export function fillPicker(mode: "read" | "compare") {
  state.pickMode = mode;
  $("pane-reader").dataset.mode = mode;
  cmpBtn.hidden = mode === "compare";
  $("cmp-cancel").hidden = mode !== "compare";
  const own = rawiSel.value, of = rawiOf(own);
  // compare: the current comparison, else the other rāwī of the same qāriʾ, is where the focus starts
  const mark = mode === "read" ? own : state.cmpRawi ?? sibling(own);
  $("rawi-h").textContent = mode === "read" ? t("Rāwī") : t("Compare with");
  $("rawi-sub").textContent = mode === "read" ? "" : t("A second reading of this page, beside yours");
  const hafs = RAWI.get("hafs");
  // first, as shortcuts: the rāwī's other reading where his has one, and Ḥafṣ when comparing anyone else
  const others = (ways()?.besides ?? []).filter((b) => b.of === of).map((b) => ({ id: own === of ? b.id : of, b }));
  const twins = others.map(({ id, b }) => ({ id, full: (id === of ? ownEntry(RAWI.get(of)!, b) : RAWI.get(id)!).full }));
  const first = [...twins, ...(of !== "hafs" && hafs ? [{ id: "hafs", full: hafs.full }] : [])].filter((x) => x.id !== own && x.id !== state.cmpRawi);
  const shortcut = mode === "compare"
    ? first.map((x) => `<div class="shortcut"><button data-rawi="${x.id}">${t("Compare with {0}", esc(x.full))}</button></div>`).join("") : "";
  $("rawi-body").innerHTML = shortcut + readerTable(mode, own, rawiOf(mark!));
}
/** The twenty under their qāriʾ, for the Reader tab and the first opening: `own` the one read, `mark` the one the focus
 *  starts on. */
export function readerTable(mode: "read" | "compare", own: string, mark: string): string {
  // a cell: the seal (filled where he is the one read) and the name, the seal on the right as the table runs
  const btn = (r: RawiEntry) => {
    const off = mode === "compare" && r.id === own, has = ruwat.includes(r.id);
    // (one button a rāwī: it is the pressed one for each of his readings)
    const cur = mode === "read" ? r.id === rawiOf(own) : r.id === state.cmpRawi;
    // (a name that cannot be chosen says so under it)
    const note = off || !has ? t("reading") : "";
    return `<button class="rw" data-rawi="${r.id}" tabindex="${r.id === mark ? 0 : -1}" aria-label="${esc(r.full)}${off ? t(", the reading shown") : ""}"` +
      `${cur ? ` aria-current="true"` : ""}${off || !has ? ` aria-disabled="true"` : ""}>` +
      `${seal(r.id, r.id === rawiOf(own))}<span class="nm" dir="auto">${esc(r.en)}${note ? `<small>${note}</small>` : ""}</span></button>`;
  };
  const group = (g: RawiEntry["group"], title: string, poem: string) => {
    const rs = ruwatSaid.filter((r) => r.group === g);
    const rows: string[] = [];
    for (let i = 0; i < rs.length; i += 2) {
      const imam = IMAMS.find((x) => x.qari === rs[i].qari);
      rows.push(`<div class="qrow" role="group" aria-label="${esc(rs[i].qariEn)}" dir="rtl"><span class="imam" aria-hidden="true">${imam ? glyph(imam.letter, 1200) : ""}<span dir="auto">${esc(rs[i].qariEn)}</span></span>` +
        `${btn(rs[i])}${rs[i + 1] ? btn(rs[i + 1]) : ""}</div>`);
    }
    return `<h3><span>${title}</span><span>${poem}</span></h3>` + rows.join("");
  };
  return group("seven", t("The seven"), t("al-Shāṭibiyyah")) + group("three", t("The three"), t("al-Durrah"));
}
/** The Reader pane opened on the names, the focus on the one that stands. */
function openPicker(mode: "read" | "compare", from: HTMLElement) {
  if (from !== cmpBtn) openFrom(from, "reader");
  fillPicker(mode);
  // a comparison begun: on the shortcut that stands first, so that it is not passed over on the way to the names
  const first = mode === "compare" && !state.cmpRawi ? $("rawi-body").querySelector<HTMLElement>(".shortcut button") : null;
  (first ?? $("rawi-body").querySelector<HTMLElement>(`.rw[tabindex="0"]`))?.focus();
}
/** "Compare with" put off: the Reader pane is for choosing who is read again. */
export function cancelCompare() {
  fillPicker("read");
  cmpBtn.focus();
}
/** Arrow keys move in the table of names (two a row, right to left whatever the interface); Enter or Space chooses (the
 *  button's own click). */
export function tableKeys(box: HTMLElement, e: KeyboardEvent) {
  const all = [...box.querySelectorAll<HTMLButtonElement>(".rw")];
  const i = all.indexOf(document.activeElement as HTMLButtonElement);
  if (i < 0) return;
  const key = e.key, d = { ArrowRight: -1, ArrowLeft: 1, ArrowUp: -2, ArrowDown: 2, Home: -i, End: all.length - 1 - i }[key];
  if (d === undefined) return;
  e.preventDefault();
  // left / right stay within the row's pair
  if ((key === "ArrowRight" && i % 2 === 0) || (key === "ArrowLeft" && i % 2 === 1)) return;
  const j = Math.min(all.length - 1, Math.max(0, i + d));
  all[i].tabIndex = -1;
  all[j].tabIndex = 0;
  all[j].focus();
}

/** Takes what the section asks for. */
export function initRawis(deps: RawisDeps) {
  ({ announce, canRead, draw, enterTour, noteDrawn, paint, prepareAround, scrolling, setRawi, shown, showStep, step, turner } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountRawis() {
  $("cmp-cancel").addEventListener("click", cancelCompare);
  rawiBtn.addEventListener("click", () => openPicker("read", rawiBtn));
  cmpBtn.addEventListener("click", () => openPicker("compare", cmpBtn));
  $("rawi-body").addEventListener("click", (e) => {
    const b = (e.target as Element).closest<HTMLButtonElement>("button[data-rawi]");
    if (!b || b.getAttribute("aria-disabled") === "true") return;
    const id = b.dataset.rawi!;
    if (state.pickMode === "read") { shut(); void setRawi(id === rawiOf(rawiSel.value) ? rawiSel.value : id).then(() => { if (inMargin() === "reader") fillPicker("read"); }); return; }
    shut();
    fillPicker("read");
    void canRead(id).then((ok) => {
      if (!ok) return;
      state.cmpRawi = id;
      state.showCmp = false;
      showRawi();
      draw();
      // (in the column the margin stays: on to what the two read differently)
      if (column()) { setMargin(mg.openTab(state.margin, "choices", true)); $("mtab-choices").focus(); }
    });
  });
  $("rawi-body").addEventListener("keydown", (e) => tableKeys($("rawi-body"), e));
  for (const b of [cmpDone, $("who-one")]) b.addEventListener("click", () => { state.cmpRawi = null; state.showCmp = false; showRawi(); draw(); });
  $("mclose").addEventListener("click", shut);
  $("tour-again").addEventListener("click", () => { enterTour(true); void showStep(true); });
  for (const b of document.querySelectorAll<HTMLButtonElement>("[data-turn]")) b.addEventListener("click", () => step(+b.dataset.turn! as Turn));
  for (const [b, v] of [[cmpA, false], [cmpB, true]] as const) b.addEventListener("click", () => { if (state.showCmp === v) return; turner.cancel(); state.showCmp = v; showRawi(); if (scrolling()) { void draw(); return; } paint(); noteDrawn(); renderKey(); announce(shown()); prepareAround(); });
}
