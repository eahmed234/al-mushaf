/** Two readers beside each other: the words of a page they read differently, and for those written the same, by which
 *  rules (docs/render.md "Compare"). Not `changedSlots` (src/pack.ts), which is what a choice changed in one reader's own
 *  page: there a rule's line that comes or goes is a change, while between two readers one may have a line the other has
 *  not and both read alike. */
import type { Item, PageView, ViewRule } from "./layout.ts";

type Word = Extract<Item, { t: "word" }>;

/** The rules of which a reader has a line only where he has two wujūh or his one is not Ḥafṣ's (data/statements/keys.yaml
 *  `only_where: differs`): one who has no line there reads as Ḥafṣ does. */
export const ONLY_WHERE_DIFFERS: ReadonlySet<string> = new Set(["tarqiq_ra", "taghliz_lam", "sakt_mawsul", "ghunna_lam_ra", "dabt"]);
/** The two values of a rule whose `differs` is asked of what Ḥafṣ reads (`asks_hafs`, engine/src/keys.rs): where one
 *  reader's line differs and the other has none, the other reads the value not taken. */
const OTHER: Record<string, Record<string, string>> = {
  tarqiq_ra: { tarqiq: "tafkhim", tafkhim: "tarqiq" }, taghliz_lam: { taghliz: "tarqiq", tarqiq: "taghliz" },
};
/** The values that say the rule does nothing here: a reader with no line of it does nothing either. */
export const NOTHING_DONE: ReadonlySet<string> = new Set(["none", "sukun", "tahqiq", "fath", "izhar"]);

export interface Unlike {
  /** Written differently, or read by one of the two alone. */
  written: boolean;
  /** The rules that give the two different values: the first reader's line and the second's; null where he has none and
   *  the view does not say what he reads. */
  rules: [ViewRule | null, ViewRule | null][];
}

const wordsOf = (v: PageView) => new Map<string, Word>(v.lines.flatMap((l) => (l.type === "text" ? l.items : []))
  .flatMap((it) => (it.t === "word" && it.slot ? [[it.slot, it] as const] : [])));
/** By word, then by rule: the lines the view has of it. */
function rulesOf(v: PageView): Map<string, Map<string, ViewRule[]>> {
  const out = new Map<string, Map<string, ViewRule[]>>();
  for (const r of v.rules) {
    const at = out.get(r.slot) ?? new Map<string, ViewRule[]>();
    out.set(r.slot, at.set(r.cat, [...(at.get(r.cat) ?? []), r]));
  }
  return out;
}
const values = (of: readonly ViewRule[]) => [...new Set(of.map((r) => r.wajh))].sort().join(" ");

/** The words of `a`'s and `b`'s page that the two do not read alike, each with what differs. */
export function compareReadings(a: PageView, b: PageView): Map<string, Unlike> {
  const wa = wordsOf(a), wb = wordsOf(b), ra = rulesOf(a), rb = rulesOf(b);
  const out = new Map<string, Unlike>();
  for (const slot of new Set([...wa.keys(), ...wb.keys()])) {
    const x = wa.get(slot), y = wb.get(slot);
    const written = !x || !y || x.text !== y.text || x.text === null;
    const rules: Unlike["rules"] = [];
    const ma = ra.get(slot), mb = rb.get(slot);
    for (const cat of new Set([...(ma?.keys() ?? []), ...(mb?.keys() ?? [])])) {
      const p = ma?.get(cat), q = mb?.get(cat);
      if (p && q) {
        if (values(p) !== values(q)) rules.push([p.find((r) => !q.some((s) => s.wajh === r.wajh)) ?? p[0], q.find((s) => !p.some((r) => r.wajh === s.wajh)) ?? q[0]]);
        continue;
      }
      const one = (p ?? q)!;
      if (one.every((r) => NOTHING_DONE.has(r.wajh)) || (ONLY_WHERE_DIFFERS.has(cat) && !one.some((r) => r.differs))) continue;
      const not = OTHER[cat]?.[one[0].wajh], other = not === undefined ? null : { ...one[0], wajh: not, differs: false };
      rules.push(p ? [p[0], other] : [other, q![0]]);
    }
    if (written || rules.length) out.set(slot, { written, rules });
  }
  return out;
}
