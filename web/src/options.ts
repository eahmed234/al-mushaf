/**
 * The options UI's pure parts: the published catalogue's types, the state in the URL hash, which keys a page offers,
 * and the one-click fixes a refused choice implies. Knows no qirāʾāt rule: every key, wajh, label and constraint is
 * the catalogue's or the pack's.
 */
import { pageChoice, resolve, Refused, type Choice, type Constraint, type Pack } from "./pack.ts";
import type { SlimCatalogue, SlimKey } from "./publish.ts";

export type { SlimCatalogue as Catalogue, SlimKey as CatKey } from "./publish.ts";

// --- state in the URL hash -------------------------------------------------------------------------

export interface UrlState {
  rawi?: string;
  page?: number;
  /** The rāwī's choice: key → wajh. */
  choice: Record<string, string>;
  highlight?: boolean;
  marks?: boolean;
  fit?: "justified" | "natural";
  side?: boolean;
}

/**
 * `#r=warsh&p=19&c=badal.tul,madd_arid.ishba,farsh:10:50:2.1&hl=1`: a choice entry is `key.wajh` (split at the
 * last dot); a farsh wajh, a word text, is written as its index in the key's wujūh (`wujuhOf`) to keep links short
 * and plain. Defaults are left out (marks on, justified, no highlight, not beside Ḥafṣ).
 */
export function encodeHash(s: UrlState, wujuhOf: (key: string) => readonly string[] | undefined): string {
  const parts: string[] = [];
  if (s.rawi) parts.push(`r=${s.rawi}`);
  if (s.page) parts.push(`p=${s.page}`);
  const c = Object.keys(s.choice).sort().map((k) => {
    const w = s.choice[k];
    const i = wujuhOf(k)?.indexOf(w) ?? -1;
    return `${k}.${k.startsWith("farsh:") && i >= 0 ? i : encodeURIComponent(w)}`;
  });
  if (c.length) parts.push(`c=${c.join(",")}`);
  if (s.highlight) parts.push("hl=1");
  if (s.marks === false) parts.push("m=0");
  if (s.fit === "natural") parts.push("fit=natural");
  if (s.side) parts.push("side=1");
  return "#" + parts.join("&");
}

export function decodeHash(hash: string, wujuhOf: (key: string) => readonly string[] | undefined): UrlState {
  const out: UrlState = { choice: {} };
  for (const part of hash.replace(/^#/u, "").split("&")) {
    const eq = part.indexOf("=");
    if (eq < 0) continue;
    const k = part.slice(0, eq), v = part.slice(eq + 1);
    if (k === "r") out.rawi = v;
    else if (k === "p" && /^\d+$/u.test(v)) out.page = +v;
    else if (k === "hl") out.highlight = v === "1";
    else if (k === "m") out.marks = v !== "0";
    else if (k === "fit") out.fit = v === "natural" ? "natural" : "justified";
    else if (k === "side") out.side = v === "1";
    else if (k === "c") {
      for (const e of v.split(",")) {
        const dot = e.lastIndexOf(".");
        if (dot <= 0 || dot === e.length - 1) continue;
        let raw: string;
        try { raw = decodeURIComponent(e.slice(dot + 1)); } catch { continue; }
        const key = e.slice(0, dot);
        const ws = wujuhOf(key);
        out.choice[key] = key.startsWith("farsh:") && /^\d+$/u.test(raw) && ws && +raw < ws.length ? ws[+raw] : raw;
      }
    }
  }
  return out;
}

// --- a page's keys ---------------------------------------------------------------------------------

export interface PageKey {
  cat: SlimKey;
  /** The key's index in the pack's `keys`, and its wujūh on this page. */
  index: number;
  here: string[];
  /** Slots of this page's words that the key can change (the pack's variant tables). */
  slots: string[];
  /** Every such slot is the page's last word (the page is read with a stop there). */
  stopOnly: boolean;
}

/** The page's last word (where the page is read with a stop). */
export function lastWord(pack: Pack): string | null {
  let last: string | null = null;
  for (const ln of pack.view.lines) for (const it of ln.items ?? []) if (it.t === "word") last = it.slot!;
  return last;
}

/** The switchable catalogue keys the page has: rāwī-wide ones first (catalogue order), then the places in reading
 *  order. Tied keys are left out (they follow their parent). */
export function pageKeys(pack: Pack, cat: SlimCatalogue): PageKey[] {
  const byKey = new Map(cat.keys.map((k) => [k.key, k]));
  const order = new Map<string, number>();
  let n = 0;
  for (const ln of pack.view.lines) for (const it of ln.items ?? []) if (it.slot) order.set(it.slot, n++);
  const last = lastWord(pack);
  const out: PageKey[] = [];
  pack.keys.forEach(([name, here], index) => {
    const c = byKey.get(name);
    // offered here: the catalogue's switchable keys, and any key this page gives more than one wajh (a key whose
    // wujūh vary by page can be single-wajh on most pages, hence not `switchable` in the catalogue)
    if (!c || Object.hasOwn(pack.tied, name) || !(c.switchable || here.length > 1)) return;
    const slots = Object.entries(pack.var).filter(([, [deps]]) => deps.includes(index)).map(([s]) => s);
    out.push({ cat: c, index, here, slots, stopOnly: slots.length > 0 && slots.every((s) => s === last) });
  });
  const rank = (k: PageKey) => (k.cat.scope === "place" ? 1 : 0);
  const pos = (k: PageKey) => order.get(k.cat.slot ?? "") ?? 1e9;
  const catPos = new Map(cat.keys.map((k, i) => [k.key, i]));
  return out.sort((a, b) => rank(a) - rank(b) || (rank(a) ? pos(a) - pos(b) : catPos.get(a.cat.key)! - catPos.get(b.cat.key)!));
}

// --- refusals and their fixes ----------------------------------------------------------------------

export interface Conflict {
  constraint: Constraint;
  /** Per category of the constraint: the page's key that supplies it and the wajh it has under the choice. */
  parts: { cat: string; key: string; wajh: string }[];
}
export interface Fix {
  /** The keys to set (key → wajh). */
  set: Record<string, string>;
  /** It changes the key the user just switched. */
  touchesLast: boolean;
}

/** The page key that supplies a constraint's category: the category's own key, else the first uṣūl key whose
 *  as_base is the category (pack.py `violated`). */
function supplier(pack: Pack, cat: string): number {
  const own = pack.keys.findIndex(([k, , kind]) => kind === "u" && k === cat);
  if (own >= 0) return own;
  return pack.keys.findIndex(([k, , kind]) => kind === "u" && pack.as_base[k] === cat);
}

function wujuhUnder(pack: Pack, choice: Choice): Map<string, string> {
  const ch = new Map<string, string>();
  pack.keys.forEach(([name, wujuh, kind]) => {
    if (kind !== "u") return;
    let i = 0;
    if (Object.hasOwn(choice, name) && wujuh.includes(choice[name])) i = wujuh.indexOf(choice[name]);
    const tiedTo = pack.tied[name];
    if (tiedTo) {
      const pw = pack.keys.find((k) => k[0] === tiedTo)!;
      const pi = Object.hasOwn(choice, tiedTo) ? pw[1].indexOf(choice[tiedTo]) : 0;
      i = Math.max(0, pi);
    }
    ch.set(name, wujuh[i]);
  });
  return ch;
}

/** The violated constraints of a page-restricted choice, each with the keys and wujūh that meet in it. */
export function conflicts(pack: Pack, choice: Choice, ids: readonly string[]): Conflict[] {
  const ch = wujuhUnder(pack, choice);
  return pack.constraints.filter((c) => ids.includes(c.id)).map((c) => ({
    constraint: c,
    parts: c.cats.map((cat) => {
      const i = supplier(pack, cat);
      const key = i >= 0 ? pack.keys[i][0] : cat;
      return { cat, key, wajh: ch.get(key) ?? "?" };
    }),
  }));
}

/**
 * The smallest changes that make the page take the choice: every combination of one `allowed` row per violated
 * constraint, applied to the keys that supply its categories, kept when the page then resolves. Fixes that keep the
 * key the user just switched come first, then the fewest changes. At most `max`.
 */
export function fixes(pack: Pack, choice: Choice, ids: readonly string[], lastKey: string | null, max = 4): Fix[] {
  const cs = conflicts(pack, choice, ids);
  let combos: Record<string, string>[] = [{}];
  for (const c of cs) {
    const next: Record<string, string>[] = [];
    for (const row of c.constraint.allowed) {
      const set: Record<string, string> = {};
      let ok = true;
      c.parts.forEach((p, j) => {
        if (p.wajh === row[j]) return;
        const i = pack.keys.findIndex((k) => k[0] === p.key);
        if (i < 0 || !pack.keys[i][1].includes(row[j]) || Object.hasOwn(pack.tied, p.key)) ok = false;
        else set[p.key] = row[j];
      });
      if (!ok) continue;
      for (const base of combos) {
        if (Object.entries(set).some(([k, w]) => Object.hasOwn(base, k) && base[k] !== w)) continue;
        next.push({ ...base, ...set });
      }
    }
    combos = next.slice(0, 512);
  }
  const out: Fix[] = [], seen = new Set<string>();
  for (const set of combos) {
    if (!Object.keys(set).length) continue;
    const sig = JSON.stringify(Object.entries(set).sort());
    if (seen.has(sig)) continue;
    seen.add(sig);
    try {
      resolve(pack, pageChoice(pack, { ...choice, ...set }).choice);
    } catch (e) {
      if (e instanceof Refused) continue;
      throw e;
    }
    out.push({ set, touchesLast: lastKey !== null && Object.hasOwn(set, lastKey) });
  }
  // keep what the user set: their last switch above all, then any key they set themselves
  const own = (f: Fix) => Object.keys(f.set).filter((k) => Object.hasOwn(choice, k)).length;
  out.sort((a, b) => Number(a.touchesLast) - Number(b.touchesLast) || own(a) - own(b) || Object.keys(a.set).length - Object.keys(b.set).length);
  // fixes that undo the user's own switch only when nothing else works (the UI offers "undo" anyway)
  const keep = out.some((f) => !f.touchesLast) ? out.filter((f) => !f.touchesLast) : out;
  return keep.slice(0, max);
}

/** A key some page offers a choice for: switchable, or with more than one wajh on some pages. */
export const offered = (k: SlimKey) => !k.tied_to && (k.switchable || (k.wujuh_vary?.some((v) => v.wujuh.length > 1) ?? false));

/** The wujūh a row shows: on a page, the page's own first (its default first), then the catalogue's that the page
 *  lacks (shown, not offered); off the page, the catalogue's. */
export function rowWujuh(k: SlimKey, here: readonly string[] | null): string[] {
  if (!here) return k.wujuh.map((w) => w.wajh);
  if (k.kind === "waqf") return [...here];
  return [...here, ...k.wujuh.map((w) => w.wajh).filter((w) => !here.includes(w))];
}

/** "2:255:3" → "2:255". */
export const ayahOf = (slot: string) => slot.split(":").slice(0, 2).join(":");
