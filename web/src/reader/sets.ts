/** Saved sets of choices: named, kept, chosen again (src/sets.ts). */
import type { SlimKey } from "../publish.ts";
import { SET_STORE, sameChosen, NAME_MAX, suggestedName, withSet, readSets, type Chosen } from "../sets.ts";
import { t } from "../i18n.ts";
import { esc } from "../a11y.ts";
import { CLOSE_ICON, live } from "./dom.ts";
import type { Reading } from "./types.ts";
import { state } from "./state.ts";
import { kept } from "./book.ts";
import { keyOf } from "./shawahid.ts";

/** What this asks of the rest of the reader. */
export interface SetsDeps {
  atStop: Record<string, Readonly<Record<string, string>>>;
  choices: Record<string, Record<string, string>>;
  renderPanel: (r: Reading) => void;
  wajhName: (k: SlimKey | undefined, w: string, report?: boolean) => string;
}
let atStop: SetsDeps["atStop"];
let choices: SetsDeps["choices"];
let renderPanel: SetsDeps["renderPanel"];
let wajhName: SetsDeps["wajhName"];
export const keepSets = (to: typeof state.sets) => { state.sets = to; try { localStorage.setItem(SET_STORE, JSON.stringify(state.sets)); } catch { /* private mode: for this visit */ } };
export const chosenNow = (rawi: string): Chosen => ({ choices: choices[rawi] ?? {}, atStop: atStop[rawi] ?? {} });
const isDefault = (c: Chosen) => sameChosen(c, { choices: {}, atStop: {} });

export function setsHtml(rawi: string): string {
  const mine = state.sets[rawi] ?? [], now = chosenNow(rawi), none = isDefault(now);
  const used = mine.find((s) => sameChosen(s, now));
  if (!mine.length && none) return "";
  const rows = mine.map((s, i) => `<li><button class="set" data-set="${i}" aria-pressed="${s === used}"><span class="nm">${esc(s.name)}</span>` +
    `<small>${t("Options set: {0}", Object.keys(s.choices).length + Object.keys(s.atStop).length)}${s === used ? ` · ${t("in use")}` : ""}</small></button>` +
    `<button class="x" data-set-x="${i}" aria-label="${esc(t("Remove the set {0}", s.name))}">${CLOSE_ICON}</button></li>`).join("");
  const keep = none || used ? "" : state.naming === null ? `<button class="keepset" data-set-new>${t("Save these choices as a set")}</button>`
    : `<div class="nameset"><label>${t("Name of the set")}<input id="set-name" maxlength="${NAME_MAX}" autocomplete="off" value="${esc(state.naming)}"></label>` +
      `<button class="primary" data-set-save>${t("Save")}</button><button data-set-cancel>${t("Cancel")}</button></div>`;
  return `<div class="psec sets"><h3>${t("Saved sets")}</h3>${rows ? `<ul>${rows}</ul>` : ""}${keep}</div>`;
}
export function nameSet(rawi: string) {
  const own = Object.entries(choices[rawi] ?? {}).map(([k, w]) => ({ k: keyOf(rawi, k), w })).sort((a, b) => +(a.k?.scope === "place") - +(b.k?.scope === "place"));
  state.naming = suggestedName(own.map(({ k, w }) => wajhName(k, w))) || t("At the stops");
  renderPanel(state.current[0]);
  const f = document.getElementById("set-name") as HTMLInputElement;
  f.focus();
  f.select();
}
export function saveSet(rawi: string) {
  const name = state.naming?.trim();
  if (!name) { document.getElementById("set-name")?.focus(); return; }
  const set = { name, choices: { ...choices[rawi] }, atStop: { ...atStop[rawi] } }, old = state.sets[rawi]?.find((x) => x.name === name);
  keepSets(withSet(state.sets, rawi, set));
  // one of that name is replaced: with the way back
  if (old && !sameChosen(old, set)) state.undo = { rawi, said: t("Replaced the set {0}.", name), back: () => { keepSets(withSet(state.sets, rawi, old)); renderPanel(state.current[0]); } };
  state.naming = null;
  live.textContent = t("Saved: {0}", name);
  renderPanel(state.current[0]);
}

/** Takes what the section asks for. */
export function initSets(deps: SetsDeps) {
  ({ atStop, choices, renderPanel, wajhName } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountSets() {

  // --- the saved sets of choices (src/sets.ts) ------------------------------------------------------------------------

  state.sets = readSets(kept(SET_STORE));
}
