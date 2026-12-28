/**
 * What the assets script publishes from build/pack/ (engine/src/catalogue.rs): the options catalogues reduced to what the
 * site uses, and every cite reduced to book and page. Book text is never published: a catalogue cite such as
 * "010#26 wafi 257: <a quotation>" becomes "wafi 257", and `assertNoBookText` fails if any Arabic letter is left in a
 * cite. Farsh wujūh and place words are Qurʾānic word texts and stay.
 *
 * Public text only: of the catalogue's free text the site gets the key's label and each wajh's label, nothing else.
 * A key's label is cut from data (`publicLabel`): the head of its table's `what` (data/labels.yaml) and of its
 * case (data/statements/cases.yaml), before any gloss, example list or working note; no description, note, condition or rule prose
 * is published (`assertPublic` fails the publish if one is left).
 */

import type { Ways } from "./ways.ts";

/** Arabic script letters and marks (the Arabic blocks and presentation forms). */
export const ARABIC = /[؀-ۿݐ-ݿࡰ-ࣿﭐ-﷿ﹰ-﻿]/u;

/** A cite reduced to book and page: the quotation after the colon dropped, the "NNN#NN " entry prefix dropped. */
export function reduceCite(c: string): string {
  const head = c.split(":", 1)[0].replace(/^\s*\d+#\d+\s+/u, "").trim();
  if (ARABIC.test(head)) throw new Error(`cite still holds book text after reduction: ${JSON.stringify(head)}`);
  return head;
}

export function reduceCites(cs: readonly string[] | null | undefined): string[] {
  const out: string[] = [];
  for (const c of cs ?? []) {
    const r = reduceCite(c);
    if (r && !out.includes(r)) out.push(r);
  }
  return out;
}

/**
 * A label cut from a data description: the text before its first gloss, " (", ";" or ":" (and "," when `comma`),
 * after any leading "some_id: " prefix. "madd al-badal (lengths: …; ruled 2026-11-25)" → "madd al-badal";
 * "imala_ya: the final alif from yāʾ or written with yāʾ (ذوات الياء)" → "the final alif from yāʾ or written with yāʾ".
 * Nothing is added: the label is a prefix of the data's own words.
 */
export function publicLabel(s: string | null | undefined, opts: { colon?: boolean; comma?: boolean } = {}): string | undefined {
  if (!s) return undefined;
  let t = s.replace(/^\s*[a-z]+(?:_[a-z]+)+:\s*/u, "");
  const stops = [" (", ";", ...(opts.colon === false ? [] : [":"]), ...(opts.comma ? [","] : [])];
  for (const c of stops) { const i = t.indexOf(c); if (i > 0) t = t.slice(0, i); }
  t = t.trim();
  return t || undefined;
}

/** The catalogue as the site gets it (types: src/options.ts `Catalogue`). */
export interface SlimKey {
  key: string;
  kind: "usul" | "farsh" | "waqf";
  scope: "rawi" | "place" | "stop";
  category?: string;
  /** The key's label (its table's, `publicLabel` of `what`) and, where its table has several cases, the case's. */
  label?: string;
  sublabel?: string;
  labels?: Record<string, { ar?: string; en?: string }>;
  slot?: string;
  word?: string | null;
  /** The place's verse number in the rāwī's own numbering (engine/src/layout.rs `verse`); `slot` is Ḥafṣ's. */
  verse?: number;
  wujuh: { wajh: string; cites: string[] }[];
  /** A farsh key's wujūh in the order a link counts them (engine/src/catalogue.rs): given only where it is not `wujuh`'s order. */
  link?: string[];
  switchable: boolean;
  tied_to?: string[];
  as_base?: string;
  pages: number;
  visible_on: number[];
  wujuh_vary?: { wujuh: string[]; pages: number[] }[];
  stops?: { page: number; slot: string; text: string; labels: string[] }[];
  place_fixed?: { slot: string; wujuh: unknown; cite: string[] }[];
}
export interface SlimCatalogue {
  schema: number;
  rawi: string;
  pages: [number, number];
  keys: SlimKey[];
  tied: Record<string, string[]>;
  constraints: { enforced: SlimConstraint[] };
  /** The whole reading's rows (engine/src/catalogue.rs `reading`). A catalogue without it is judged by `binds` alone. */
  relations?: SlimRelations;
}
/** A position of a row: its key, and the finer keys that stand for it (`also`). */
export interface RelationPosition { key: string; also?: string[] }
/** An implication of the relation (data/relations/implications.yaml): the tuples of its positions' wujūh it allows. */
export interface RelationRow { id: string; over: RelationPosition[]; allowed: string[][]; cite: string[] }
/** `ways`: of a reading read by more ways than its own rāwī's (src/ways.ts); the twenty have none. */
export interface SlimRelations { scope: "reading"; rows: RelationRow[]; ways?: Ways }
/** Where a constraint binds on the built pages: the page keys that supply its categories, as a small page pack
 *  (engine/src/catalogue.rs `binds`). */
export interface Binding {
  keys: [name: string, wujuh: string[]][];
  tied: Record<string, string>;
  as_base: Record<string, string>;
  pages: number[];
  /** The constraint as these pages write it on their stop's `waqf` key (catalogue.rs `at_stop`). */
  at_stop?: { cats: string[]; allowed: string[][] };
}
/** `exception`: the data states a condition this client does not evaluate (its text is not published). */
export interface SlimConstraint { id: string; cats: string[]; allowed: string[][]; cite: string[]; exception?: true; binds: Binding[] }

const slimWays = (w: any): Ways => ({
  id: w.id, over: w.over.map((o: any) => ({ key: o.key, ...(o.also ? { also: o.also } : {}) })),
  ways: w.ways.map((x: any) => ({ id: x.id, name: x.name, via: x.via, cite: reduceCites(x.cite), gives: x.gives })), silent: w.silent,
});

export function slimCatalogue(c: any): SlimCatalogue {
  const keys: SlimKey[] = c.keys.map((k: any) => {
    const o: SlimKey = {
      key: k.key, kind: k.kind, scope: k.scope, wujuh: k.wujuh.map((w: any) => ({ wajh: w.wajh, cites: reduceCites(w.cites) })),
      switchable: k.switchable, pages: k.pages.length, visible_on: k.visible_on,
    };
    for (const f of ["category", "slot", "word", "verse", "tied_to", "as_base", "wujuh_vary", "link"] as const) {
      if (k[f] !== undefined) (o as any)[f] = k[f];
    }
    if (k.kind !== "farsh") {
      const label = publicLabel(k.what, { comma: true });
      const sub = publicLabel(k.case, { colon: false });
      if (label) o.label = label;
      if (sub && sub !== label) o.sublabel = sub;
    }
    if (k.labels && Object.keys(k.labels).length) o.labels = k.labels;
    if (k.stops) o.stops = k.stops.map((s: any) => ({ page: s.page, slot: s.slot, text: s.text, labels: s.labels }));
    if (k.place_fixed) o.place_fixed = k.place_fixed.map((p: any) => ({ slot: p.slot, wujuh: p.wujuh, cite: reduceCites(p.cite ? String(p.cite).split(/;\s*/u) : []) }));
    return o;
  });
  return {
    schema: c.schema, rawi: c.rawi, pages: c.pages, keys, tied: c.tied,
    constraints: {
      enforced: c.constraints.enforced.map((x: any) => ({
        id: x.id, cats: x.cats, allowed: x.allowed, cite: reduceCites(x.cite ? String(x.cite).split(/;\s*/u) : []),
        ...(x.cond ? { exception: true as const } : {}), binds: x.binds ?? [],
      })),
    },
    ...(c.relations ? {
      relations: {
        scope: c.relations.scope,
        rows: c.relations.rows.map((r: any) => ({ id: r.id, over: r.over, allowed: r.allowed, cite: reduceCites(r.cite ?? []) })),
        ...(c.relations.ways ? { ways: slimWays(c.relations.ways) } : {}),
      },
    } : {}),
  };
}

/** Every cite in a published catalogue or pack (wherever a `cite`/`cites` field is). */
export function allCites(x: unknown, out: string[] = []): string[] {
  if (Array.isArray(x)) for (const y of x) allCites(y, out);
  else if (x && typeof x === "object") {
    for (const [k, v] of Object.entries(x)) {
      if ((k === "cite" || k === "cites") && v != null) out.push(...(Array.isArray(v) ? v.map(String) : [String(v)]));
      else allCites(v, out);
    }
  }
  return out;
}

export function assertNoBookText(x: unknown, where: string): void {
  for (const c of allCites(x)) if (ARABIC.test(c)) throw new Error(`${where}: a cite holds Arabic text: ${JSON.stringify(c)}`);
}

/** Fields that hold prose (descriptions, notes, conditions, rules, sources), never published. */
export const PROSE_FIELDS = new Set(["what", "case", "description", "desc", "note", "notes", "cond", "rule", "whole", "why",
  "sources", "questions", "gaps", "labels_from", "tables_seen", "not_evaluated", "comment"]);
/** A working note's marks: a name or a date. */
export const NOTE_MARK = /Eisa|Yusuf|20\d\d-\d\d-\d\d/u;

/** Fails if a published catalogue holds a prose field or a string with a working note's mark. */
export function assertPublic(x: unknown, where: string, path = ""): void {
  if (Array.isArray(x)) x.forEach((y, i) => assertPublic(y, where, `${path}[${i}]`));
  else if (x && typeof x === "object") {
    for (const [k, v] of Object.entries(x)) {
      if (PROSE_FIELDS.has(k)) throw new Error(`${where}: a prose field is published: ${path}.${k}`);
      assertPublic(v, where, `${path}.${k}`);
    }
  } else if (typeof x === "string" && NOTE_MARK.test(x)) throw new Error(`${where}: a working note is published at ${path}: ${JSON.stringify(x)}`);
}
