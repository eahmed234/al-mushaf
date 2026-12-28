/**
 * The labels of src/labels.ts in the interface's language, and what a sentence calls a farsh word and its feature.
 */
import { catalogueLabeller, FEATURE_LABELS, type RuleLabeller } from "./labels.ts";
import type { SlimCatalogue, SlimKey } from "./publish.ts";
import { isArabic, said, t, term } from "./i18n.ts";
import { placeOf } from "./options.ts";
import { farshFeature, farshText } from "./pack.ts";

const FEATURE_SAID: Readonly<Record<string, () => string>> = { ishmam: () => t("ishmām"), ikhtilas: () => t("ikhtilās"), imala: () => t("imālah"), taqlil: () => t("taqlīl") };
/** A feature's name in the interface's language; undefined for a name it has none of. */
export const featureName = (f: string): string | undefined => (Object.hasOwn(FEATURE_SAID, f) ? FEATURE_SAID[f]() : undefined);

/** A farsh wajh in a sentence: the word, and its feature's name where it has one (two wujūh of a word can differ by the
 *  feature alone). `english`: for a report. */
export function farshSaid(wajh: string, english = false): string {
  const f = farshFeature(wajh);
  const name = f === undefined ? undefined : english ? FEATURE_LABELS[f] : featureName(f);
  return name ? `${farshText(wajh)} ${name}` : farshText(wajh);
}

/** A farsh key in a sentence, by its place: it has no label. */
export const farshKeySaid = (k: Pick<SlimKey, "slot" | "verse">, english = false): string =>
  (english ? `farsh ${placeOf(k)}` : t("farsh {0}", said(placeOf(k))));

/** The labeller of a published catalogue, in the interface's language at the time it is made. */
export const saidLabeller = (cat: Pick<SlimCatalogue, "keys">): RuleLabeller =>
  catalogueLabeller(cat, { arabic: isArabic(), term, feature: featureName, farsh: (name) => t("farsh · {0}", name) });
