/** The shāhid of a ruling: the verse of al-Shāṭibiyyah or the Durrah that gives it to this reader. The file is built by
 *  render/shawahid_data.py from data/matn and data/shawahid and named in site.json (`shawahid`); the card and the options panel show a
 *  verse where one gives the ruling, and the page of the book where none does.
 *
 *  Whose verse: al-Shāṭibiyyah's for the seven. For Abū Jaʿfar, Yaʿqūb and Khalaf the Durrah's; it names an imām only where he leaves his
 *  aṣl (al-Īḍāḥ p. 43), so where it is silent of him the verse is al-Shāṭibiyyah's for his aṣl, and is said to be (`agrees`).
 *
 *  Pure, no DOM: tested by test/shawahid.test.ts. The Python side of `fits`, `shahidOf` and `formRules` is in render/shawahid_data.py, which
 *  holds every rule on every word of the site to them. */

export const SHAWAHID_SCHEMA = 1;
export type Poem = "shatibiyyah" | "durrah";
export const POEM: Record<Poem, string> = { shatibiyyah: "al-Shāṭibiyyah", durrah: "al-Durrah" };

/** Verses, and what narrows them to some readers, ways or words (absent: all). */
export interface ShahidEntry { verses: number[]; readers?: string[]; wujuh?: string[]; words?: string[]; but_wujuh?: string[]; but_words?: string[] }
export interface UsulShawahid { shatibiyyah?: ShahidEntry[]; durrah?: ShahidEntry[]; silent?: string[] }
export interface Shawahid {
  schema: number;
  poems: Record<Poem, [string, string][]>;
  /** By word: al-Shāṭibiyyah's verses, and the Durrah's for each imām it speaks of. */
  farsh: Record<string, [number[], Record<string, number[]>]>;
  usul: Record<string, UsulShawahid>;
}
/** The verses of one ruling; `agrees`: whom the reader agrees with, where they are his aṣl's. */
export interface Shahid { poem: Poem; verses: number[]; agrees: string | null }

/** The Durrah's readers: the imām, whose verse stands for him where it is silent, and how that is said. Khalaf is held to his own
 *  narration from Ḥamzah, not to Khallād's (al-Īḍāḥ p. 43). */
const NAFI = { held: ["qalun", "warsh"], as: "Nāfiʿ" }, ABU_AMR = { held: ["duri_abuamr", "susi"], as: "Abū ʿAmr" };
const HAMZAH = { held: ["khalaf_an_hamzah"], as: "his narration from Ḥamzah" };
export const THREE: Readonly<Record<string, { imam: string; held: string[]; as: string }>> = {
  ibn_wardan: { imam: "abu_jafar", ...NAFI }, ibn_jammaz: { imam: "abu_jafar", ...NAFI },
  ruways: { imam: "yaqub", ...ABU_AMR }, rawh: { imam: "yaqub", ...ABU_AMR },
  ishaq: { imam: "khalaf_ashir", ...HAMZAH }, idris: { imam: "khalaf_ashir", ...HAMZAH },
};

/** Does an entry speak of this reader, way and word? With no way asked for (a whole option), every way's. */
export function fits(e: ShahidEntry, rawi: string, wajh?: string, slot?: string | null): boolean {
  return (!e.readers || e.readers.includes(rawi)) && (!e.wujuh || !wajh || e.wujuh.includes(wajh)) && !(wajh && e.but_wujuh?.includes(wajh))
    && (!e.words || (slot != null && e.words.includes(slot))) && !(slot != null && e.but_words?.includes(slot));
}

/** The verse of an uṣūl rule for a reader, one of its ways (or all of them) and a word; null where no verse gives it. */
export function shahidOf(d: Shawahid, rule: string, rawi: string, wajh?: string, slot?: string | null): Shahid | null {
  const row = Object.hasOwn(d.usul, rule) ? d.usul[rule] : undefined;
  if (!row) return null;
  const of = (poem: Poem, r: string) => [...new Set((row[poem] ?? []).filter((e) => fits(e, r, wajh, slot)).flatMap((e) => e.verses))].sort((a, b) => a - b);
  const three = Object.hasOwn(THREE, rawi) ? THREE[rawi] : null;
  if (!three) return found("shatibiyyah", of("shatibiyyah", rawi), null);
  const own = found("durrah", of("durrah", rawi), null);
  if (own || !row.silent?.includes(rawi)) return own;
  for (const r of three.held) {
    const s = found("shatibiyyah", of("shatibiyyah", r), three.as);
    if (s) return s;
  }
  return null;
}
const found = (poem: Poem, verses: number[], agrees: string | null): Shahid | null => (verses.length ? { poem, verses, agrees } : null);

/** The verse of a farsh word. */
export function farshShahid(d: Shawahid, slot: string, rawi: string): Shahid | null {
  const w = Object.hasOwn(d.farsh, slot) ? d.farsh[slot] : undefined;
  if (!w) return null;
  const three = Object.hasOwn(THREE, rawi) ? THREE[rawi] : null;
  if (!three) return found("shatibiyyah", w[0], null);
  return found("durrah", w[1][three.imam] ?? [], null) ?? found("shatibiyyah", w[0], three.as);
}

/** The rules behind each form of a stop (its label is their names, joined by "+"). Naql and taḥqīq offered against each other are of the
 *  hamzah that begins a word after a sākin (al-Shāṭibiyyah 227), not of the one inside it (237): rules of their own names. */
export function formRules(labels: readonly (string | null)[]): string[][] {
  const parts = labels.map((x) => (x ? x.split("+") : []));
  const has = (p: string[], x: string) => p.includes(x);
  const joined = parts.some((p) => has(p, "tahqiq")) && parts.some((p) => has(p, "naql")) && !parts.every((p) => has(p, "naql"));
  const name = (p: string) => (joined && p === "naql" ? "naql_tahqiq" : joined && p === "tahqiq" ? "tahqiq_naql" : p);
  return parts.map((ps) => ps.map((p) => `form:${name(p)}`));
}

/** Several rulings as one (a stop's form that joins two rules): their verses together, or null unless each has one in the same poem. */
export function together(all: readonly (Shahid | null)[]): Shahid | null {
  const xs = all.filter((x): x is Shahid => x !== null);
  if (!xs.length || xs.length < all.length || xs.some((x) => x.poem !== xs[0].poem || x.agrees !== xs[0].agrees)) return null;
  return { ...xs[0], verses: [...new Set(xs.flatMap((x) => x.verses))].sort((a, b) => a - b) };
}

/** 111, 112, 183 → "111–112, 183". */
export function runs(ns: readonly number[]): string {
  const out: [number, number][] = [];
  for (const n of ns) { const last = out[out.length - 1]; if (last && n === last[1] + 1) last[1] = n; else out.push([n, n]); }
  return out.map(([a, b]) => (a === b ? `${a}` : `${a}–${b}`)).join(", ");
}

/** The line that names the verse: "al-Shāṭibiyyah 168", "Agrees with Nāfiʿ: al-Shāṭibiyyah 359". */
export const shahidLine = (s: Shahid): string => `${s.agrees ? `Agrees with ${s.agrees}: ` : ""}${POEM[s.poem]} ${runs(s.verses)}`;

/** The verses' text, each with its number. */
export const baytsOf = (d: Shawahid, s: Shahid): { n: number; a: string; b: string }[] => s.verses.flatMap((n) => {
  const v = d.poems[s.poem][n - 1];
  return v ? [{ n, a: v[0], b: v[1] }] : [];
});

/** What is wrong with the file, before it is published (scripts/assets.mjs). */
export function shawahidProblems(d: Shawahid): string[] {
  const out: string[] = [];
  if (d.schema !== SHAWAHID_SCHEMA) out.push(`schema ${d.schema}, want ${SHAWAHID_SCHEMA}`);
  for (const [p, n] of [["shatibiyyah", 1173], ["durrah", 241]] as const)
    if (d.poems?.[p]?.length !== n) out.push(`${p}: ${d.poems?.[p]?.length} verses, want ${n}`);
  const bad = (p: Poem, vs: number[]) => vs.some((v) => !d.poems?.[p]?.[v - 1]);
  for (const [slot, [s, dd]] of Object.entries(d.farsh ?? {}))
    if (bad("shatibiyyah", s) || Object.values(dd).some((vs) => bad("durrah", vs))) out.push(`farsh ${slot}: a verse that is not there`);
  for (const [rule, r] of Object.entries(d.usul ?? {}))
    for (const p of ["shatibiyyah", "durrah"] as const) if ((r[p] ?? []).some((e) => !e.verses.length || bad(p, e.verses))) out.push(`${rule}: a verse that is not there`);
  if (!Object.keys(d.farsh ?? {}).length || !Object.keys(d.usul ?? {}).length) out.push("no farsh, or no rules");
  return out;
}
