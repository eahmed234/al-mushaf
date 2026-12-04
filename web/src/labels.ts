/**
 * The words the page draws for a rule (a bar's label under a word, a legend entry): the published catalogue's labels
 * (src/publish.ts `slimCatalogue`), never a key or wajh id. A rule's key is `cat@slot` where the catalogue has one (a
 * place-fixed choice), else `cat`, else a key of the same category that labels the wajh (a place past the built
 * catalogue's pages, 1-267: al-Sūsī's 19:1:1 `idgham_saghir_word` on page 305; its labels are its category's).
 *
 * - `bar`: the wajh's English label cut by `publicLabel` (before its first gloss, " (", ";", ":" or ","): a prefix of
 *   the catalogue's own words, nothing added ("tawassuṭ, 2 alifs (4 ḥarakāt)" → "tawassuṭ"); the Arabic label when
 *   there is no English one.
 * - `legend`: the key's label, then the same wajh label ("madd al-badal · tawassuṭ").
 *
 * A rule the catalogue does not label (no key, or no label for its wajh: today `farsh_feature`, ishmām and ikhtilās)
 * gets null: the page draws its bar or colour with no text.
 */
import { publicLabel, type SlimCatalogue, type SlimKey } from "./publish.ts";

export interface RuleLabel {
  bar: string;
  legend: string;
}
export type RuleLabeller = (r: { cat: string; wajh: string; slot: string }) => RuleLabel | null;

/** The labeller of a published catalogue (a rāwī's). */
export function catalogueLabeller(cat: Pick<SlimCatalogue, "keys">): RuleLabeller {
  const keys = new Map<string, SlimKey>(cat.keys.map((k) => [k.key, k]));
  const byCat = new Map<string, SlimKey[]>();
  for (const k of cat.keys) if (k.category) byCat.set(k.category, [...(byCat.get(k.category) ?? []), k]);
  return ({ cat: c, wajh, slot }) => {
    const k = [keys.get(`${c}@${slot}`), keys.get(c), ...(byCat.get(c) ?? [])].find((x) => x?.labels?.[wajh]);
    const l = k?.labels?.[wajh];
    if (!k || !l) return null;
    const w = (l.en ? publicLabel(l.en, { comma: true }) : undefined) ?? l.ar;
    if (!w) return null;
    return { bar: w, legend: k.label ? `${k.label} · ${w}` : w };
  };
}
