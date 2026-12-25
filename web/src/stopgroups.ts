/** The ways to stop on a word as the card lists them: a line for each ruling, with its lengths and endings (madd, qaṣr, sukūn, ishmām,
 *  rawm) as buttons beside each other. Ḥamzah has up to eighteen ways on a word, of two to six rulings.
 *
 *  A form's label is the rules behind it, joined by "+", one for each hamzah it changes (engine/src/labels.rs), and its names are
 *  theirs, joined by " + ". Two forms are of one ruling where their rules differ in length or ending alone (`RULE`).
 *
 *  Pure, no DOM, and no ruling of its own: every form given is in one group, once. Tested by test/stopgroups.test.ts, on every
 *  stop of the build. */
import type { StopForm } from "./stops.ts";
import { t } from "./i18n.ts";

export interface Name { ar: string; en: string }
/** A form as a button of its group: `how`, the length or ending that tells it from the others there ("" where it is alone). */
export interface GroupWay { form: StopForm; how: string }
export interface StopGroup { name: Name; ways: GroupWay[] }
/** Groups that share the rules before their last: those are said once, over them (`head`; null: nothing to share). */
export interface StopSection { head: Name | null; groups: StopGroup[] }

/** What a ruling is called without its length and ending: the start of its rules' names in data/labels.yaml. */
export const RULING: Readonly<Record<string, Name>> = {
  ibdal_alif: { ar: "إبدال ألفا", en: "ibdāl into a madd letter" },
  tashil_rawm: { ar: "تسهيل بالروم", en: "tashīl with rawm" },
  tashil: { ar: "تسهيل الهمزة", en: "the hamzah eased" },
  rasm: { ar: "الإبدال على الرسم", en: "the hamzah read as the letter it is written on" },
  naql: { ar: "النقل", en: "naql of the hamzah's vowel to the sākin before it, the hamzah dropped" },
  idgham: { ar: "إبدال الهمزة مع الإدغام", en: "the hamzah turned into a letter and merged with the wāw or yāʾ beside it" },
};
/** The rules that differ in length or ending alone: the ruling, and what tells them apart. Any other rule is a ruling by itself.
 *  (Naql and idghām of a last hamzah end in a sukūn, but for the way with rawm: wafi 113, 125.) */
export const RULE: Readonly<Record<string, readonly [ruling: string, how: string]>> = {
  ibdal_madd: ["ibdal_alif", "madd"], ibdal_tawassut: ["ibdal_alif", "tawassuṭ"], ibdal_qasr: ["ibdal_alif", "qaṣr"],
  tashil_rawm_madd: ["tashil_rawm", "madd"], tashil_rawm_tawassut: ["tashil_rawm", "tawassuṭ"], tashil_rawm_qasr: ["tashil_rawm", "qaṣr"],
  tashil_madd: ["tashil", "madd"], tashil_qasr: ["tashil", "qaṣr"],
  rasm: ["rasm", "sukūn"], rasm_madd: ["rasm", "madd"], rasm_tawassut: ["rasm", "tawassuṭ"], rasm_qasr: ["rasm", "qaṣr"], rasm_rawm: ["rasm", "rawm"], rasm_ishmam: ["rasm", "ishmām"],
  rasm_rawm_qasr: ["rasm", "rawm with qaṣr"], rasm_ishmam_madd: ["rasm", "ishmām with madd"],
  rasm_ishmam_tawassut: ["rasm", "ishmām with tawassuṭ"], rasm_ishmam_qasr: ["rasm", "ishmām with qaṣr"],
  naql: ["naql", "sukūn"], naql_rawm: ["naql", "rawm"], naql_ishmam: ["naql", "ishmām"],
  idgham: ["idgham", "sukūn"], idgham_rawm: ["idgham", "rawm"], idgham_ishmam: ["idgham", "ishmām"],
};

/** The lengths and endings of `RULE`, in the interface's language. */
const HOW: Readonly<Record<string, () => string>> = {
  madd: () => t("madd"), tawassuṭ: () => t("tawassuṭ"), qaṣr: () => t("qaṣr"), sukūn: () => t("sukūn"), rawm: () => t("rawm"), ishmām: () => t("ishmām"),
  "rawm with qaṣr": () => t("rawm with qaṣr"), "ishmām with madd": () => t("ishmām with madd"),
  "ishmām with tawassuṭ": () => t("ishmām with tawassuṭ"), "ishmām with qaṣr": () => t("ishmām with qaṣr"),
};

interface Parts { form: StopForm; rules: string[]; names: Name[]; rulings: string[] }
const join = (ns: Name[]): Name => ({ ar: ns.map((n) => n.ar).filter(Boolean).join(" + "), en: ns.map((n) => n.en).join(" + ") });
// ("=" keeps a rule that is no part of a ruling from one named alike: `tashil`, eased with no length to it)
const rulingOf = (rule: string) => (Object.hasOwn(RULE, rule) ? RULE[rule][0] : `=${rule}`);

function partsOf(form: StopForm): Parts {
  const rules = (form.label ?? "").split("+"), ar = form.labels?.ar?.split(" + ") ?? [], en = form.labels?.en?.split(" + ") ?? [];
  // names that do not go with the rules one by one: the form stands alone, under its whole name
  if (en.length !== rules.length || (ar.length > 0 && ar.length !== rules.length))
    return { form, rules: [form.label ?? ""], names: [{ ar: form.labels?.ar ?? "", en: form.labels?.en ?? form.label ?? "" }], rulings: [`=${form.label}`] };
  return { form, rules, names: rules.map((_, k) => ({ ar: ar[k] ?? "", en: en[k] })), rulings: rules.map(rulingOf) };
}

/** Lists in the order their keys are first met. */
function by<T>(xs: readonly T[], key: (x: T) => string): T[][] {
  const out = new Map<string, T[]>();
  for (const x of xs) { const k = key(x); if (out.has(k)) out.get(k)!.push(x); else out.set(k, [x]); }
  return [...out.values()];
}
/** Does the rule at place `k` differ among these forms? */
const varies = (ps: readonly Parts[], k: number) => ps.some((p) => p.rules[k] !== ps[0].rules[k]);
/** The rule at place `k` as these forms share it: its own name, or the ruling's where they differ in length or ending. */
const nameAt = (ps: readonly Parts[], k: number): Name => (varies(ps, k) ? RULING[ps[0].rulings[k]] : ps[0].names[k]);

/** The forms in their groups, each group where its first form stands. */
export function stopGroups(forms: readonly StopForm[]): StopSection[] {
  const headOf = (p: Parts) => JSON.stringify(p.rulings.slice(0, -1));
  const group = (ps: Parts[], from: number, head: readonly Parts[]): StopGroup => {
    const n = ps[0].rules.length, at = Array.from({ length: n }, (_, k) => k);
    const told = at.filter((k) => varies(ps, k) || (k < from && varies(head, k)));   // the places the buttons speak of
    return {
      name: join(at.slice(from).map((k) => nameAt(ps, k))),
      ways: ps.map((p) => ({ form: p.form, how: told.map((k) => HOW[RULE[p.rules[k]][1]]()).join(t(" then ")) })),
    };
  };
  return by(forms.map(partsOf), headOf).flatMap((sec): StopSection[] => {
    const groups = by(sec, (p) => JSON.stringify(p.rulings)), last = sec[0].rules.length - 1;
    if (last > 0 && groups.length > 1) return [{ head: join(sec[0].rules.slice(0, last).map((_, k) => nameAt(sec, k))), groups: groups.map((g) => group(g, last, sec)) }];
    return [{ head: null, groups: groups.map((g) => group(g, 0, g)) }];
  });
}

/** Ways that are not of the hamzah (a value of the word's own option, a way to start): each by itself. */
export const eachAlone = (forms: readonly StopForm[]): StopSection[] =>
  [{ head: null, groups: forms.map((f) => ({ name: { ar: f.labels?.ar ?? "", en: f.labels?.en ?? f.label ?? "" }, ways: [{ form: f, how: "" }] })) }];
