/**
 * Reading packs (engine/src/pack.rs writes them; docs/packs.md has the format): a page pack + a choice → the page view
 * (schema 5), by lookup and substitution alone. The steps are those of the engine's own resolver (pack.rs
 * `Pack::resolve`): `indices`, `violated`, `resolve`, and `canonical` / `digest` for comparing with the build's test
 * vectors. Knows no qirāʾāt rule: keys, wujūh and constraints come from the pack.
 */
import type { Item, PageView, ViewLine } from "./layout.ts";

export type KeyKind = "u" | "f" | "w";
export type Choice = Readonly<Record<string, string>>;

export interface Constraint {
  id: string;
  cats: string[];
  allowed: string[][];
  cite?: string | null;
}
/** A word item in pack form: rule references are "{slot}#{k}" strings, and it carries its own rules and notes. */
export type PackItem = Record<string, unknown> & { t: string; slot?: string };
export interface PackLine {
  n: number;
  type: string;
  items?: PackItem[];
  [k: string]: unknown;
}
export interface Pack {
  page: number;
  rawi: string;
  keys: [name: string, wujuh: string[], kind: KeyKind][];
  tied: Record<string, string>;
  as_base: Record<string, string>;
  constraints: Constraint[];
  view: Record<string, unknown> & { lines: PackLine[] };
  var: Record<string, [deps: number[], table: Record<string, PackItem>]>;
}
export interface Bundle {
  schema: number;
  rawi: string;
  bundle: string;
  pages: Record<string, Pack>;
}

/** The pack schema this resolver reads (engine/src/pack.rs `SCHEMA`). The site publishes each schema under its own
 *  path, `pack/v{schema}/`, so a client built for one schema keeps reading that path (docs/packs.md). */
export const PACK_SCHEMA = 5;
/** Where the index of a schema's packs is published, relative to the site's root. */
export const packIndexPath = (schema: number = PACK_SCHEMA) => `pack/v${schema}/index.json`;

/** A published file: its path relative to the index's folder (its name carries the first 16 hex digits of its
 *  sha256, so a changed file has a new URL), the sha256 of its bytes and their count. */
export interface IndexFile { file: string; sha256: string; bytes: number }
/** The commit the published data was built from (`dirty`: the inputs had uncommitted edits) and the day (UTC). */
export interface BuildStamp { commit: string; date: string; dirty?: true }
/** `pack/v{schema}/index.json`: every bundle (`"{rawi}/pAAA-BBB"`, its first and last page) and catalogue (per
 *  rāwī). A file's sha256 changes only when its published bytes do. */
export interface PackIndex {
  schema: number;
  layout: string;
  /** Which build published this index (scripts/site_files.ts `buildStamp`); absent in an index from before 2026-12-17. */
  build?: BuildStamp;
  bundles: Record<string, IndexFile & { pages: [first: number, last: number] }>;
  options: Record<string, IndexFile>;
}

/** A choice the page refuses. `disallowed`: taḥrīr constraints (pack.rs `Refused::Disallowed`); `no_wajh`: a key of the page
 *  given a wajh the page's key doesn't have (`Refused::NoWajh`). */
export type Refusal =
  | { kind: "disallowed"; ids: string[]; constraints: Constraint[] }
  | { kind: "no_wajh"; key: string; wajh: string; has: string[] };

export class Refused extends Error {
  readonly refusal: Refusal;
  constructor(refusal: Refusal) {
    super(refusal.kind === "disallowed" ? `taḥrīr: not allowed by ${refusal.ids.join(", ")}`
      : `no ${refusal.key}=${refusal.wajh} on the page; has ${JSON.stringify(refusal.has)}`);
    this.refusal = refusal;
  }
}

/** The index of `wajh` among a key's `wujuh`, -1 if it has none. A farsh key's wajh is its group's key, the text with its
 *  feature where it has one ("text +taqlil@3", mushaf_core/farsh_features.py); a bare text saved before two groups of
 *  the same letters were told apart (12:19:8's imālah and taqlīl, 2026-12-17) names the first with that text, as the
 *  engine reads it (engine/src/span.rs `pick`). */
export function wajhIndex(wujuh: readonly string[], kind: KeyKind, wajh: string): number {
  const i = wujuh.indexOf(wajh);
  return i >= 0 || kind !== "f" ? i : wujuh.findIndex((w) => farshText(w) === wajh);
}
/** A farsh wajh's text: the group key without its feature. */
export const farshText = (wajh: string): string => { const k = wajh.indexOf(" +"); return k < 0 ? wajh : wajh.slice(0, k); };
/** A farsh wajh's feature name ("taqlil" of "text +taqlil@3"), or undefined. */
export const farshFeature = (wajh: string): string | undefined => /^.* \+([a-z_]+)@\d+$/su.exec(wajh)?.[1];

/** The wajh index of every key of the page under `choice` (throws Refused no_wajh for a wajh the page's key lacks). The
 *  stop's form, where the choice names none the page has, is the first the page's constraints allow (`stopForm`). */
export function indices(pack: Pack, choice: Choice): number[] {
  const out: number[] = [];
  for (const [name, wujuh, kind] of pack.keys) {
    if (kind === "w") {
      const v = choice.waqf;
      out.push(v !== undefined && wujuh.includes(v) ? wujuh.indexOf(v) : 0);
    } else if (Object.hasOwn(choice, name)) {
      const i = wajhIndex(wujuh, kind, choice[name]);
      if (i < 0) throw new Refused({ kind: "no_wajh", key: name, wajh: choice[name], has: wujuh });
      out.push(i);
    } else {
      out.push(0);
    }
  }
  const pos = new Map(pack.keys.map((k, i) => [k[0], i]));
  for (const [k, p] of Object.entries(pack.tied)) out[pos.get(k)!] = out[pos.get(p)!];
  stopForm(pack, out, choice);
  return out;
}

/** With no `waqf` label in the choice, or one the page's stop lacks, the stop takes its first form the page's
 *  constraints allow with the other keys, else its first (pack.rs `Pack::indices`; as the engine reads it: Khallād with no sakt on al-
 *  stops on an al- word with naql by itself, ruled 2026-12-05). Sets the waqf key's index in `ix`. */
export function stopForm(pack: Pack, ix: number[], choice: Choice): void {
  const w = pack.keys.findIndex(([, , kind]) => kind === "w");
  if (w < 0) return;
  const v = choice.waqf;
  if (v !== undefined && pack.keys[w][1].includes(v)) return;
  ix[w] = 0;
  if (!violated(pack, ix).length) return;
  for (let j = 1; j < pack.keys[w][1].length; j++) {
    ix[w] = j;
    if (!violated(pack, ix).length) return;
  }
  ix[w] = 0;
}

/** The constraints the resolved wujūh break (their ids, in the pack's order). The uṣūl keys and the stop's `waqf` key
 *  (a constraint the stop adds a key to is written on `waqf`: engine/src/catalogue.rs `at_stop`). */
export function violated(pack: Pack, ix: readonly number[]): string[] {
  const ch = new Map<string, string>();
  pack.keys.forEach(([name, wujuh, kind], i) => { if (kind !== "f") ch.set(name, wujuh[ix[i]]); });
  for (const [k, v] of [...ch]) {
    const to = pack.as_base[k];
    if (to && !ch.has(to)) ch.set(to, v);
  }
  return pack.constraints
    .filter((c) => c.cats.every((k) => ch.has(k)) && !c.allowed.some((a) => a.length === c.cats.length && a.every((w, j) => w === ch.get(c.cats[j]))))
    .map((c) => c.id);
}

/** The page view (schema 5) of `choice` on the pack's page; throws Refused. */
export function resolve(pack: Pack, choice: Choice = {}): PageView {
  const ix = indices(pack, choice);
  const bad = violated(pack, ix);
  if (bad.length) throw new Refused({ kind: "disallowed", ids: bad, constraints: pack.constraints.filter((c) => bad.includes(c.id)) });
  const v = pack.view;
  const outLines: PackLine[] = [], words: PackItem[] = [];
  for (const ln of v.lines) {
    if (!ln.items) { outLines.push(ln); continue; }
    const items: PackItem[] = [];
    for (let it of ln.items) {
      if (it.t === "word" && Object.hasOwn(pack.var, it.slot!)) {
        const [deps, table] = pack.var[it.slot!];
        const k = deps.map((d) => ix[d]).join(".");
        if (Object.hasOwn(table, k)) it = table[k];
      }
      items.push(it);
      if (it.t === "word") words.push(it);
    }
    outLines.push({ ...ln, items });
  }
  const ids = new Map<string, number>();
  const rules: Record<string, unknown>[] = [], notes: Record<string, unknown>[] = [];
  for (const w of words) {
    ((w.rules as Record<string, unknown>[] | undefined) ?? []).forEach((r, k) => {
      ids.set(`${w.slot}#${k}`, rules.length + 1);
      rules.push({ id: rules.length + 1, slot: w.slot, ...r });   // an off-page rule keeps its own slot (pack.rs `packed`)
    });
  }
  for (const w of words) {
    for (const n of (w.notes as Record<string, unknown>[] | undefined) ?? []) notes.push({ ...n, rule: ids.get(n.rule as string) });
  }
  for (const ln of outLines) if (ln.items) ln.items = ln.items.map((it) => numbered(it, ids));
  const { lines: _l, ...view } = v;
  const sortedChoice: Record<string, string> = {};
  for (const k of Object.keys(choice).sort(cmp)) sortedChoice[k] = choice[k];
  return { ...view, choice: sortedChoice, lines: outLines as unknown as ViewLine[], rules, notes } as unknown as PageView;
}

function numbered(it: PackItem, ids: Map<string, number>): PackItem {
  if (it.t !== "word") return it;
  const { rules: _r, notes: _n, ...rest } = it;
  const out: PackItem = rest as PackItem;
  if (out.marks) out.marks = (out.marks as { rule: string }[]).map((m) => ({ ...m, rule: ids.get(m.rule) }));
  if (out.bars) out.bars = (out.bars as string[]).map((b) => ids.get(b));
  return out;
}

/** The pack's default view (no choice): the base for "what my choices changed". */
export const defaultView = (pack: Pack): PageView => resolve(pack, {});

// --- what a UI needs around resolve ---------------------------------------------------------------

/**
 * The choice as this page can take it: a key of the page given a wajh it doesn't have there (a `wujuh_vary` key,
 * the engine's known behaviour) is read at the page's default instead and reported in `dropped`. Constraints are not
 * checked here.
 */
export function pageChoice(pack: Pack, choice: Choice): { choice: Record<string, string>; dropped: { key: string; wajh: string; has: string[] }[] } {
  const out: Record<string, string> = { ...choice };
  const dropped: { key: string; wajh: string; has: string[] }[] = [];
  for (const [name, wujuh, kind] of pack.keys) {
    if (kind === "w" || !Object.hasOwn(out, name)) continue;
    const i = wajhIndex(wujuh, kind, out[name]);
    if (i < 0) { dropped.push({ key: name, wajh: out[name], has: wujuh }); delete out[name]; } else out[name] = wujuh[i];
  }
  return { choice: out, dropped };
}

/** The slots whose word item differs between two views of the same page (compared as canonical JSON, rule numbers
 *  replaced by the rules they name, so a renumbering elsewhere on the page is not a change). */
export function changedSlots(a: PageView, b: PageView): Set<string> {
  const ka = wordKeys(a), kb = wordKeys(b), out = new Set<string>();
  for (const [slot, s] of kb) if (ka.get(slot) !== s) out.add(slot);
  for (const slot of ka.keys()) if (!kb.has(slot)) out.add(slot);
  return out;
}

function wordKeys(v: PageView): Map<string, string> {
  const rules = new Map(v.rules.map((r) => [r.id, r]));
  const strip = (id: number) => { const { id: _i, ...r } = rules.get(id) ?? ({ id } as never); return r; };
  const out = new Map<string, string>();
  for (const ln of v.lines) {
    if (ln.type !== "text") continue;
    for (const it of ln.items as Item[]) {
      if (it.t !== "word" && it.t !== "empty") continue;
      const x: Record<string, unknown> = { ...it };
      if (it.t === "word") {
        // where a sajdah is marked is the muṣḥaf's or the reader's choice (src/sajdahs.ts), not the reading
        delete x.sajdah;
        delete x.thanks;
        delete x.overline;
        if (it.marks) x.marks = it.marks.map((m) => ({ ...m, rule: strip(m.rule) }));
        if (it.bars) x.bars = it.bars.map(strip);
        x.rules = v.rules.filter((r) => r.slot === it.slot).map((r) => strip(r.id));
      }
      out.set(it.slot, canonicalJSON(x));
    }
  }
  return out;
}

// --- canonical JSON (engine/src/prove.rs `canonical`) ----------------------------------------------------

/** Python's sort order for str keys: by code point. */
function cmp(a: string, b: string): number {
  const x = Array.from(a), y = Array.from(b);
  for (let i = 0; i < Math.min(x.length, y.length); i++) {
    const d = x[i].codePointAt(0)! - y[i].codePointAt(0)!;
    if (d) return d;
  }
  return x.length - y.length;
}

/** json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")). Written by hand: a JS object puts
 *  integer-like keys first whatever their insertion order. */
export function canonicalJSON(x: unknown): string {
  if (x === null || typeof x !== "object") return JSON.stringify(x);
  if (Array.isArray(x)) return `[${x.map(canonicalJSON).join(",")}]`;
  const o = x as Record<string, unknown>;
  return `{${Object.keys(o).filter((k) => o[k] !== undefined).sort(cmp).map((k) => `${JSON.stringify(k)}:${canonicalJSON(o[k])}`).join(",")}}`;
}

/** The view without its `choice`, canonical, as UTF-8. */
export function canonical(v: PageView | Record<string, unknown>): Uint8Array {
  const { choice: _c, ...rest } = v as Record<string, unknown>;
  return new TextEncoder().encode(canonicalJSON(rest));
}

export async function digest(v: PageView | Record<string, unknown>): Promise<string> {
  const h = await crypto.subtle.digest("SHA-256", canonical(v) as BufferSource);
  return Array.from(new Uint8Array(h), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** The bundle file of a page (pack.rs `bundle`: 8 pages a file). */
export function bundleOf(page: number, size = 8): string {
  const a = Math.floor((page - 1) / size) * size + 1;
  return `p${String(a).padStart(3, "0")}-${String(a + size - 1).padStart(3, "0")}`;
}
