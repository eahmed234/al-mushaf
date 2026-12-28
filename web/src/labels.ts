/**
 * The words the page draws for a rule (a bar's label under a word, a legend entry): the published catalogue's labels
 * (src/publish.ts `slimCatalogue`), never a key or wajh id. A rule's key is `cat@slot` where the catalogue has one (a
 * place-fixed choice), else `cat`, else a key of the same category that labels the wajh (a place past the built
 * catalogue's pages, 1-267: al-Sūsī's 19:1:1 `idgham_saghir_word` on page 305; its labels are its category's).
 *
 * - `bar`: the wajh's English label cut by `publicLabel` (before its first gloss, " (", ";", ":" or ","): a prefix of
 *   the catalogue's own words, nothing added ("tawassuṭ, 2 alifs (4 ḥarakāt)" → "tawassuṭ"); the Arabic label when
 *   there is no English one.
 * - `legend`: the key's label, then the same wajh label ("madd al-badal · tawassuṭ"); the way alone where it says all
 *   the name does (`legendOf`).
 *
 * A farsh feature (`farsh_feature`: ishmām, ikhtilās, imālah, taqlīl; mushaf_core/farsh_features.py) is no choice, so the catalogue
 * has no key for it and data/labels.yaml no label: its labels are this module's
 * `FEATURE_LABELS`, the feature's name transliterated, nothing more ("farsh · ishmām"). `missingFeatureLabels` lists
 * a name of the engine's closed set that has none (web/test/labels.test.ts reads the set from the Python file).
 *
 * A rule nothing labels (no key, or no label for its wajh) gets null: the page draws its bar or colour with no text.
 *
 * The language is the caller's (`LabelWords`): the reader's own is src/labels_said.ts, and this module imports no sentence of
 * the interface. The checks of every page import it, and are made again when a file they import changes (web/test/corpus.ts).
 */
import { publicLabel, type SlimCatalogue, type SlimKey } from "./publish.ts";

export interface RuleLabel {
  bar: string;
  legend: string;
}
export type RuleLabeller = (r: { cat: string; wajh: string; slot: string }) => RuleLabel | null;

/** A madd length's label, "qaṣr, 1 alif (2 ḥarakāt)": its name and the alifs it is counted in (drawn as that many
 *  strokes); null for any other label, one that says more than the length included. */
export function maddLength(en: string): { name: string; alifs: number } | null {
  const m = /^([^,+]+), ([1-3]) alifs?(?: \([^)]*\))?$/u.exec(en);
  return m ? { name: m[1].split(" / ")[0], alifs: +m[2] } : null;
}

/** The farsh features' names (mushaf_core/farsh_features.py FARSH_FEATURES): the rule's wajh is the name. */
export const FEATURE_CAT = "farsh_feature";
export const FEATURE_LABELS: Readonly<Record<string, string>> = { ishmam: "ishmām", ikhtilas: "ikhtilās", imala: "imālah", taqlil: "taqlīl" };

/** The names of `names` (the engine's FARSH_FEATURES) that FEATURE_LABELS does not label. */
export const missingFeatureLabels = (names: readonly string[]) => names.filter((n) => !Object.hasOwn(FEATURE_LABELS, n));

/** A rule's name and its way, "madd al-badal · tawassuṭ". Where the way says every word of the name ("naql of a hamzah's vowel to the sākin
 *  before it" twice), it is enough. Never the name alone: a way is which of what the name lists ("imālah and taqlīl · taqlīl"). A way that
 *  tells what the name's own thing is turned into goes on from it ("ibdāl of the sākin hamzah: turned into a madd letter…"). */
export function legendOf(name: string, way: string): string {
  const words = (s: string) => new Set(s.toLowerCase().split(/[\s:،,()]+/u).filter((w) => w && w !== "a" && w !== "the"));
  const said = words(way);
  if ([...words(name)].every((w) => said.has(w))) return way;
  const of = / of (.+)$/.exec(name)?.[1];
  return of && way.startsWith(`${of} turned into `) ? `${name}: ${way.slice(of.length + 1)}` : `${name} · ${way}`;
}

/** The words of a language that a label is made with, beside the catalogue's own. */
export interface LabelWords {
  /** the catalogue's Arabic label of a wajh, where it has one, and not its English */
  arabic: boolean;
  /** a key's label, of its English */
  term: (en: string) => string;
  /** a farsh feature's name; undefined for a name it has none of */
  feature: (f: string) => string | undefined;
  /** the legend's entry for one, of its name */
  farsh: (name: string) => string;
}
export const ENGLISH: LabelWords = {
  arabic: false, term: (en) => en, feature: (f) => (Object.hasOwn(FEATURE_LABELS, f) ? FEATURE_LABELS[f] : undefined), farsh: (name) => `farsh · ${name}`,
};

/** The labeller of a published catalogue (a rāwī's), in English unless other words are given. */
export function catalogueLabeller(cat: Pick<SlimCatalogue, "keys">, words: LabelWords = ENGLISH): RuleLabeller {
  const keys = new Map<string, SlimKey>(cat.keys.map((k) => [k.key, k]));
  const byCat = new Map<string, SlimKey[]>();
  for (const k of cat.keys) if (k.category) byCat.set(k.category, [...(byCat.get(k.category) ?? []), k]);
  return ({ cat: c, wajh, slot }) => {
    if (c === FEATURE_CAT) {
      const f = words.feature(wajh);
      return f ? { bar: f, legend: words.farsh(f) } : null;
    }
    const k = [keys.get(`${c}@${slot}`), keys.get(c), ...(byCat.get(c) ?? [])].find((x) => x?.labels?.[wajh]);
    const l = k?.labels?.[wajh];
    if (!k || !l) return null;
    const w = (words.arabic ? l.ar : undefined) || ((l.en ? publicLabel(l.en, { comma: true }) : undefined) ?? l.ar);
    if (!w) return null;
    return { bar: w, legend: k.label ? legendOf(words.term(k.label), w) : w };
  };
}
