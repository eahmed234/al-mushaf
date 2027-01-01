/** Every imālah sign (U+065C, U+06EA) the app draws has a value the renderer can read (layout/signs.ts `signValues`): a mark
 *  of a rule whose value is an imālah's over it, so the full dot (imālah) and the empty one (taqlīl) say what the rāwī
 *  reads. Read from every pack (build/pack: the engine's words for the twenty ruwāt, each page's default reading and
 *  every option's words), none typed here. The signs whose value the data does not yet give are listed in PENDING;
 *  any other is a failure, and so is a listed one that has gained its value (take it off the list). */
import { BESIDE } from "../src/ruwat.ts";
import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { signValues, type Item } from "../src/layout.ts";
import type { Bundle, Pack, PackItem } from "../src/pack.ts";
import { need, REPO } from "../scripts/node.ts";
import { PACK_HOW, PACK_ROOT } from "./packs.ts";

/** rāwī slot → why the data gives no value there (build/waqf_rulings/tools/sign_values.py sweeps the engine). Empty since
 *  2026-12-17: Ḥafṣ's 11:41:6 has his imālah (data/statements/imala.yaml), 12:19:8 its farsh features. */
const PENDING: Record<string, string> = {};

type Word = PackItem & { text?: string; marks?: { rule: string; cp: [number, number][] }[]; rules?: { wajh: string }[] };

/** The signs of `it` with no value: its marks' rules looked up in the item that holds them (`slot#k`: this item, or
 *  the same option's word at that slot, or that slot's default word). */
function unknown(it: Word, here: (slot: string) => Word | undefined): number[] {
  const ids = new Map<number, { wajh: string }>(), marks: { rule: number; cp: [number, number][] }[] = [];
  (it.marks ?? []).forEach((m, n) => {
    const [slot, k] = m.rule.split("#");
    const r = (slot === it.slot ? it : here(slot))?.rules?.[Number(k)];
    if (r) ids.set(n, r);
    marks.push({ rule: n, cp: m.cp });
  });
  const vals = signValues({ ...it, marks } as unknown as Item, ids, it.rules ?? []);
  return [...vals].filter(([, v]) => v === undefined).map(([j]) => j);
}

/** Every sign of every pack word with no value: "rāwī slot" → the pages and options it is on. */
export function scan(packs: Iterable<Pack>): Map<string, string[]> {
  const out = new Map<string, string[]>();
  for (const p of packs) {
    const base = new Map<string, Word>();
    for (const l of p.view.lines) for (const it of (l.items ?? []) as Word[]) if (it.t === "word" && it.slot) base.set(it.slot, it);
    const where = (w: Word, how: string) => {
      if (!w.text || !/[ٜ۪]/u.test(w.text)) return;
      if (unknown(w, (s) => base.get(s)).length === 0) return;
      const k = `${p.rawi} ${w.slot}`;
      out.set(k, [...(out.get(k) ?? []), `p${p.page} ${how}`]);
    };
    for (const w of base.values()) where(w, "default");
    for (const [slot, [deps, table]] of Object.entries(p.var)) {
      for (const [combo, w] of Object.entries(table)) {
        const same = (s: string) => {
          const v = p.var[s];
          return v && v[0].join() === deps.join() && Object.hasOwn(v[1], combo) ? v[1][combo] as Word : base.get(s);
        };
        if (w.t !== "word" || !(w as Word).text || !/[ٜ۪]/u.test((w as Word).text!)) continue;
        if (unknown(w as Word, same).length === 0) continue;
        const how = deps.map((d, n) => `${p.keys[d][0]}=${p.keys[d][1][Number(combo.split(".")[n])]}`).join(", ");
        const k = `${p.rawi} ${slot}`;
        out.set(k, [...(out.get(k) ?? []), `p${p.page} ${how}`]);
      }
    }
  }
  return out;
}

function* allPacks(): Generator<Pack> {
  const root = need(PACK_DIR, PACK_HOW);
  for (const rawi of readdirSync(root, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort()) {
    for (const f of readdirSync(join(root, rawi)).filter((f) => f.endsWith(".json")).sort()) {
      const b: Bundle = JSON.parse(readFileSync(join(root, rawi, f), "utf8"));
      yield* Object.values(b.pages);
    }
  }
}

/** The packs read: build/pack's, or PACK_DIR's (a scratch build of some ruwāt: then not all twenty). */
const PACK_DIR = PACK_ROOT;
const packs = [...allPacks()];

test("every imālah sign in the packs has its value (twenty ruwāt and the readings beside them, default and options) but the listed ones", () => {
  if (!process.env.PACK_DIR) assert.equal(new Set(packs.map((p) => p.rawi)).size, 20 + BESIDE.length);   // (and those beside them)
  const got = scan(packs);
  assert.deepEqual([...got.keys()].sort(), Object.keys(PENDING).sort(), JSON.stringify(Object.fromEntries(got), null, 1));
});

test("broken input: a sign whose marking rule is removed is caught", () => {
  // Warsh's and Khalaf's رَءَا at 6:76:5 (p. 137: taqlīl, imālah of both letters), Warsh's 12:19:8 (p. 237: the farsh
  // feature taqlil) and Ḥafṣ's 11:41:6 (p. 226: his imala_ya_ra, unmarked): the mark and the rule taken off
  const at: Record<string, [number, string]> = { "warsh 6:76:5": [137, "warsh"], "khalaf_an_hamzah 6:76:5": [137, "khalaf_an_hamzah"],
    "warsh 12:19:8": [237, "warsh"], "hafs 11:41:6": [226, "hafs"] };
  const pages = Object.entries(at).map(([k, [page, rawi]]) => {
    const p = packs.find((q) => q.rawi === rawi && q.page === page);
    assert.ok(p, `${rawi} p${page}`);
    return [k.split(" ")[1], { ...p!, var: {} }] as const;
  });
  assert.equal(scan(pages.map(([, p]) => p)).size, 0);
  const cut = pages.map(([slot, p]) => ({ ...p, view: { ...p.view, lines: p.view.lines.map((l) => ({
    ...l, items: l.items?.map((it) => it.slot === slot ? { ...it, marks: [], rules: [] } : it) })) } }));
  assert.deepEqual([...scan(cut).keys()].sort(), Object.keys(at).sort());
});
