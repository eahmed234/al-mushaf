/**
 * What the assets script publishes from build/pack/ (render/pack.py): the options catalogues reduced to what the
 * site uses, and every cite reduced to book and page. Book text is never published: a catalogue cite such as
 * "010#26 wafi 257: <a quotation>" becomes "wafi 257", and `assertNoBookText` fails if any Arabic letter is left in a
 * cite. Farsh wujūh and place words are Qurʾānic word texts and stay.
 */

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

/** The catalogue as the site gets it (types: src/options.ts `Catalogue`). */
export interface SlimKey {
  key: string;
  kind: "usul" | "farsh" | "waqf";
  scope: "rawi" | "place" | "stop";
  category?: string;
  table?: string | null;
  what?: string | null;
  labels?: Record<string, { ar?: string; en?: string }>;
  slot?: string;
  word?: string | null;
  wujuh: { wajh: string; cites: string[] }[];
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
  constraints: { rule: string; whole?: string; enforced: SlimConstraint[] };
}
/** Where a constraint binds on the built pages: the page keys that supply its categories, as a small page pack
 *  (render/pack.py `bindings`). */
export interface Binding {
  keys: [name: string, wujuh: string[]][];
  tied: Record<string, string>;
  as_base: Record<string, string>;
  pages: number[];
}
export interface SlimConstraint { id: string; cats: string[]; allowed: string[][]; cite: string[]; cond?: string; binds: Binding[] }

export function slimCatalogue(c: any): SlimCatalogue {
  const keys: SlimKey[] = c.keys.map((k: any) => {
    const o: SlimKey = {
      key: k.key, kind: k.kind, scope: k.scope, wujuh: k.wujuh.map((w: any) => ({ wajh: w.wajh, cites: reduceCites(w.cites) })),
      switchable: k.switchable, pages: k.pages.length, visible_on: k.visible_on,
    };
    for (const f of ["category", "table", "what", "slot", "word", "tied_to", "as_base", "wujuh_vary"] as const) {
      if (k[f] !== undefined) (o as any)[f] = k[f];
    }
    if (k.labels && Object.keys(k.labels).length) o.labels = k.labels;
    if (k.stops) o.stops = k.stops.map((s: any) => ({ page: s.page, slot: s.slot, text: s.text, labels: s.labels }));
    if (k.place_fixed) o.place_fixed = k.place_fixed.map((p: any) => ({ slot: p.slot, wujuh: p.wujuh, cite: reduceCites(p.cite ? String(p.cite).split(/;\s*/u) : []) }));
    return o;
  });
  return {
    schema: c.schema, rawi: c.rawi, pages: c.pages, keys, tied: c.tied,
    constraints: {
      rule: c.constraints.rule,
      ...(c.constraints.whole ? { whole: c.constraints.whole } : {}),
      enforced: c.constraints.enforced.map((x: any) => ({
        id: x.id, cats: x.cats, allowed: x.allowed, cite: reduceCites(x.cite ? String(x.cite).split(/;\s*/u) : []),
        ...(x.cond ? { cond: x.cond } : {}), binds: x.binds ?? [],
      })),
    },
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
