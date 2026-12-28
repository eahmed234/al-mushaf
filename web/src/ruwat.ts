/** The twenty ruwāt as the rāwī picker shows them, built by scripts/assets.mjs into site.json from the repo's own data:
 *  the order, the pairing under each qāriʾ and the Shāṭibiyyah / Durrah split from mushaf_core/ruwat.py (`RUWAT`,
 *  `QARI`, `SEVEN`), the Arabic name from data/readers.yaml (`ruwat:`: the first name there that means that rāwī
 *  alone, so the two al-Dūrīs and Khalaf ʿan Ḥamzah get their full forms), the count names from
 *  mushaf_core/counts.py `NAMES`. Only the Latin transliterations are written here. Both files are read as text: the
 *  parse is narrow on purpose and fails loudly (`ruwatProblems`) rather than guess. */

import type { BesideReading } from "./readings.ts";

export interface RawiEntry {
  id: string;
  /** Latin name as the picker shows it beside its qāriʾ ("al-Dūrī"). */
  en: string;
  /** Arabic name, data/readers.yaml. */
  ar: string;
  /** "Warsh ʿan Nāfiʿ": the rāwī ʿan the qāriʾ (the bar, the first-visit line). */
  full: string;
  /** The name in running text and in the page's heading: `en`, or `full` where `en` alone is ambiguous (`SAY_QARI`). */
  label: string;
  qari: string;
  /** The qāriʾ's Latin name ("Abū ʿAmr"). */
  qariEn: string;
  group: "seven" | "three";
}

/** The readings beside the twenty: a rāwī's by other ways (docs/packs.md, "The readings beside the twenty"). `of`: that
 *  rāwī; `name`: the set of ways; `base`: what his own reading is by. The ids are the engine's (engine/src/rawi.rs `BESIDE`,
 *  web/test/beside.test.ts holds them equal); the site publishes them apart, with these names in their tree's index. */
export const BESIDE: readonly BesideReading[] = [
  { id: "hafs-tayyibah", of: "hafs", experimental: true, name: { en: "al-Ṭayyibah", ar: "الطيبة" }, base: { en: "al-Shāṭibiyyah", ar: "الشاطبية" } },
];

/** Whose reading an id is. An id is a rāwī's, or a rāwī's with a set of ways after a hyphen ("hafs-tayyibah": docs/packs.md, "The ids of
 *  readings"); no rāwī's own has a hyphen. So an app without those ways still knows the rāwī. */
export const rawiOf = (id: string): string => id.split("-", 1)[0];
/** The reading to open for an id: that one where it is here, else the rāwī's own; null where he is not here either. */
export const readingFor = (id: string, has: (id: string) => boolean): string | null => (has(id) ? id : has(rawiOf(id)) ? rawiOf(id) : null);

/** The qurrāʾ's names transliterated from mushaf_core/ruwat.py QARI's keys; `gen` is the form after ʿan. */
export const QARI_LATIN: Record<string, { en: string; gen: string }> = {
  nafi: { en: "Nāfiʿ", gen: "Nāfiʿ" }, ibn_kathir: { en: "Ibn Kathīr", gen: "Ibn Kathīr" },
  abu_amr: { en: "Abū ʿAmr", gen: "Abī ʿAmr" }, ibn_amir: { en: "Ibn ʿĀmir", gen: "Ibn ʿĀmir" },
  asim: { en: "ʿĀṣim", gen: "ʿĀṣim" }, hamzah: { en: "Ḥamzah", gen: "Ḥamzah" }, kisai: { en: "al-Kisāʾī", gen: "al-Kisāʾī" },
  abu_jafar: { en: "Abū Jaʿfar", gen: "Abī Jaʿfar" }, yaqub: { en: "Yaʿqūb", gen: "Yaʿqūb" },
  khalaf_ashir: { en: "Khalaf al-ʿĀshir", gen: "Khalaf al-ʿĀshir" },
};

/** The ruwāt's names transliterated (short: the qāriʾ is beside them in the picker and after ʿan in the bar). */
export const RAWI_LATIN: Record<string, string> = {
  qalun: "Qālūn", warsh: "Warsh", bazzi: "al-Bazzī", qunbul: "Qunbul", duri_abuamr: "al-Dūrī", susi: "al-Sūsī",
  hisham: "Hishām", ibn_dhakwan: "Ibn Dhakwān", shuba: "Shuʿbah", hafs: "Ḥafṣ", khalaf_an_hamzah: "Khalaf",
  khallad: "Khallād", abul_harith: "Abū al-Ḥārith", duri_kisai: "al-Dūrī", ibn_wardan: "Ibn Wardān",
  ibn_jammaz: "Ibn Jammāz", ruways: "Ruways", rawh: "Rawḥ", ishaq: "Isḥāq", idris: "Idrīs",
};

/** Ruwāt named with their qāriʾ in running text: the two al-Dūrīs share a name, and a bare Khalaf is Khalaf al-ʿĀshir
 *  in al-Budūr's usage (data/readers.yaml). */
export const SAY_QARI = new Set(["duri_abuamr", "duri_kisai", "khalaf_an_hamzah"]);

const quoted = (s: string) => [...s.matchAll(/"([^"]+)"/g)].map((m) => m[1]);

/** RUWAT, SEVEN's length and QARI from the text of mushaf_core/ruwat.py. */
export function parseRuwatPy(text: string): { ruwat: string[]; seven: number; qari: [string, string[]][] } {
  const list = /^RUWAT\s*=\s*\[([^\]]*)\]/m.exec(text);
  const seven = /^SEVEN\s*=\s*RUWAT\[:(\d+)\]/m.exec(text);
  const dict = /^QARI\s*=\s*\{([\s\S]*?)\n\}/m.exec(text);
  if (!list || !seven || !dict) throw new Error("ruwat.py: RUWAT, SEVEN = RUWAT[:n] or QARI not found");
  const qari = [...dict[1].matchAll(/"([^"]+)"\s*:\s*\[([^\]]*)\]/g)].map((m) => [m[1], quoted(m[2])] as [string, string[]]);
  return { ruwat: quoted(list[1]), seven: +seven[1], qari };
}

/** data/readers.yaml's `ruwat:` block: [name, ids] in file order. */
export function parseReadersRuwat(text: string): [string, string[]][] {
  const out: [string, string[]][] = [];
  let inside = false;
  for (const line of text.split("\n")) {
    if (/^ruwat:/.test(line)) { inside = true; continue; }
    if (!inside) continue;
    if (/^\S/.test(line)) break;
    const m = /^\s+([^:#]+?):\s*\[([^\]]*)\]/.exec(line);
    if (m) out.push([m[1].trim(), m[2].split(",").map((s) => s.trim()).filter(Boolean)]);
  }
  return out;
}

/** mushaf_core/counts.py NAMES: count id → its name ("madani2" → "al-Madanī al-akhīr"). */
export function parseCountNames(text: string): Record<string, string> {
  const dict = /^NAMES\s*=\s*\{([\s\S]*?)\}/m.exec(text);
  if (!dict) throw new Error("counts.py: NAMES not found");
  return Object.fromEntries([...dict[1].matchAll(/"([^"]+)"\s*:\s*"([^"]+)"/g)].map((m) => [m[1], m[2]]));
}

/** What is wrong with the parsed data: every rāwī once, paired under a qāriʾ in RUWAT's order, a whole number of
 *  qurrāʾ in SEVEN, an Arabic name that means that rāwī alone, a Latin name for each rāwī and qāriʾ. */
export function ruwatProblems(py: ReturnType<typeof parseRuwatPy>, readers: [string, string[]][]): string[] {
  const p: string[] = [];
  const seen = new Map<string, number>();
  for (const r of py.ruwat) seen.set(r, (seen.get(r) ?? 0) + 1);
  for (const [r, n] of seen) if (n > 1) p.push(`${r} is in RUWAT ${n} times`);
  if (py.ruwat.length !== 20 || seen.size !== 20) p.push(`RUWAT has ${py.ruwat.length} entries (${seen.size} distinct), not 20`);
  const flat = py.qari.flatMap(([, rs]) => rs);
  if (flat.join() !== py.ruwat.join()) p.push(`QARI's ruwāt (${flat.join(" ")}) are not RUWAT in order`);
  for (const [q, rs] of py.qari) {
    if (rs.length !== 2) p.push(`${q} has ${rs.length} ruwāt, not two`);
    if (!QARI_LATIN[q]) p.push(`no Latin name for the qāriʾ ${q}`);
  }
  if (py.seven % 2 || py.seven <= 0 || py.seven >= py.ruwat.length) p.push(`SEVEN = RUWAT[:${py.seven}] does not split the qurrāʾ`);
  for (const r of py.ruwat) {
    if (!RAWI_LATIN[r]) p.push(`no Latin name for ${r}`);
    if (!readers.some(([, ids]) => ids.length === 1 && ids[0] === r)) p.push(`data/readers.yaml ruwat: no name for ${r} alone`);
  }
  for (const [name, ids] of readers) for (const id of ids) if (!seen.has(id)) p.push(`data/readers.yaml ruwat: ${name} names ${id}, not in RUWAT`);
  return p;
}

/** The picker's list, canonical order; throws with every problem `ruwatProblems` finds. */
export function buildRuwat(ruwatPy: string, readersYaml: string): RawiEntry[] {
  const py = parseRuwatPy(ruwatPy), readers = parseReadersRuwat(readersYaml);
  const p = ruwatProblems(py, readers);
  if (p.length) throw new Error(`the ruwāt: ${p.join("; ")}`);
  const qariOf = new Map(py.qari.flatMap(([q, rs]) => rs.map((r) => [r, q] as const)));
  return py.ruwat.map((id, i) => {
    const q = qariOf.get(id)!;
    const ar = readers.find(([, ids]) => ids.length === 1 && ids[0] === id)![0];
    const en = RAWI_LATIN[id];
    const full = `${en} ʿan ${QARI_LATIN[q].gen}`;
    return { id, en, ar, full, label: SAY_QARI.has(id) ? full : en, qari: q, qariEn: QARI_LATIN[q].en, group: i < py.seven ? "seven" : "three" };
  });
}
