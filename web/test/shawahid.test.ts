/** The verse of a ruling (src/shawahid.ts): whose it is, what the label says, and what the published file may hold. The cases are shared
 *  with the Python side (tests/fixtures/shawahid_cases.json); that every rule on every word has its verse is `render.shawahid_data check`. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { baytsOf, farshShahid, formRules, runs, shahidLine, shahidOf, shawahidProblems, THREE, together, type Shawahid } from "../src/shawahid.ts";
import { parseRuwatPy } from "../src/ruwat.ts";
import { REPO } from "../scripts/node.ts";

const C = JSON.parse(readFileSync(join(REPO, "tests/fixtures/shawahid_cases.json"), "utf8"));
const poem = (n: number) => Array.from({ length: n }, (_, i) => [`a${i + 1}`, `b${i + 1}`] as [string, string]);
const made = (): Shawahid => ({
  schema: 1, poems: { shatibiyyah: poem(1173), durrah: poem(241) },
  farsh: { "2:1:1": [[445, 446], { abu_jafar: [62] }], "2:1:2": [[], { yaqub: [63] }] }, usul: structuredClone(C.usul),
});

test("the verse of a rule: the cases the Python side is held to", () => {
  const d = made();
  for (const c of C.cases) {
    const s = shahidOf(d, c.rule, c.rawi, c.wajh, c.slot);
    assert.deepEqual(s && [s.poem, s.verses, s.agrees !== null], c.want, `${c.rule} ${c.rawi} ${c.wajh ?? ""} ${c.slot ?? ""}: ${c.why}`);
  }
  assert.equal(shahidOf(d, "toString", "hafs"), null, "a name every object has is no rule");
});

test("the rules behind a stop's forms", () => {
  for (const f of C.forms) assert.deepEqual(formRules(f.labels), f.want, String(f.labels));
});

test("the verse of a farsh word: the Durrah's where it speaks of the imām, else his aṣl's, and said to be", () => {
  const d = made();
  assert.deepEqual(farshShahid(d, "2:1:1", "hafs"), { poem: "shatibiyyah", verses: [445, 446], agrees: null });
  assert.deepEqual(farshShahid(d, "2:1:1", "ibn_jammaz"), { poem: "durrah", verses: [62], agrees: null });
  assert.equal(shahidLine(farshShahid(d, "2:1:1", "rawh")!), "Agrees with Abū ʿAmr: al-Shāṭibiyyah 445–446");
  assert.equal(shahidLine(farshShahid(d, "2:1:1", "idris")!), "Agrees with his narration from Ḥamzah: al-Shāṭibiyyah 445–446");
  assert.equal(farshShahid(d, "2:1:2", "hafs"), null, "a word the seven read alike has no verse of al-Shāṭibiyyah");
  assert.equal(farshShahid(d, "2:1:2", "ishaq"), null);
  assert.equal(farshShahid(d, "9:9:9", "hafs"), null);
});

test("the line, the text, and two rules in one form", () => {
  const s = (verses: number[], poem: "shatibiyyah" | "durrah" = "shatibiyyah", agrees: string | null = null) => ({ poem, verses, agrees });
  assert.equal(runs([111, 112, 183]), "111–112, 183");
  assert.equal(shahidLine(s([29], "durrah")), "al-Durrah 29");
  assert.deepEqual(baytsOf(made(), s([2, 4])), [{ n: 2, a: "a2", b: "b2" }, { n: 4, a: "a4", b: "b4" }]);
  assert.deepEqual(together([s([5]), s([3, 5])]), s([3, 5]));
  assert.equal(together([s([5]), null]), null, "half a form's rules is not its verse");
  assert.equal(together([s([5]), s([5], "durrah")]), null, "two poems are not one line");
  assert.equal(together([]), null);
});

test("the three imāms' ruwāt are those of the app", () => {
  const { ruwat, qari } = parseRuwatPy(readFileSync(join(REPO, "mushaf_core/ruwat.py"), "utf8"));
  assert.deepEqual(Object.keys(THREE), ruwat.slice(14));
  for (const [r, t] of Object.entries(THREE)) assert.ok(qari.find(([q]) => q === t.imam)?.[1].includes(r), `${r} is of ${t.imam}`);
  for (const t of Object.values(THREE)) for (const r of t.held) assert.ok(ruwat.slice(0, 14).includes(r), r);
});

test("a broken file is not published", () => {
  assert.deepEqual(shawahidProblems(made()), []);
  const broken = (f: (d: Shawahid) => void) => { const d = made(); f(d); return shawahidProblems(d).length; };
  assert.ok(broken((d) => { d.schema = 2; }));
  assert.ok(broken((d) => { d.poems.durrah.pop(); }), "a verse short");
  assert.ok(broken((d) => { d.farsh["2:1:1"][0] = [1174]; }), "a farsh verse past the end");
  assert.ok(broken((d) => { d.farsh["2:1:1"][1].abu_jafar = [242]; }));
  assert.ok(broken((d) => { d.usul.plain.shatibiyyah![0].verses = [0]; }));
  assert.ok(broken((d) => { d.usul.plain.shatibiyyah![0].verses = []; }), "an entry with no verse");
  assert.ok(broken((d) => { d.farsh = {}; }));
});

const PUB = join(REPO, "web/public");
test("the published file is the one site.json names, by its content", { skip: existsSync(join(PUB, "shawahid")) ? false : "web/public/ not built: npm run assets" }, () => {
  const file: string = JSON.parse(readFileSync(join(PUB, "site.json"), "utf8")).shawahid;
  const text = readFileSync(join(PUB, file), "utf8");
  assert.equal(/\.([0-9a-f]{16})\.json$/.exec(file)![1], createHash("sha256").update(text).digest("hex").slice(0, 16));
  assert.deepEqual(readdirSync(join(PUB, "shawahid/v1")).map((f) => `shawahid/v1/${f}`), [file], "no old file beside it");
  assert.deepEqual(shawahidProblems(JSON.parse(text)), []);
});
