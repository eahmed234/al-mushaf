/** The readings beside the twenty as the site publishes them (scripts/beside.ts): the engine's ids, a build that has them and
 *  no other, and an app build that carries none. */
import { after, test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { BESIDE, readingProblems } from "../scripts/beside.ts";
import { REPO } from "../scripts/node.ts";
import { copySeed } from "../scripts/site_files.ts";
import { dataPath, waysPath } from "../src/readings.ts";
import { parseRuwatPy, rawiOf } from "../src/ruwat.ts";

const twenty = parseRuwatPy(readFileSync(join(REPO, "mushaf_core/ruwat.py"), "utf8")).ruwat;
/** The engine's list, as `id experimental`. */
const engineBeside = (rs: string) => [...(/pub const BESIDE: &\[Beside\] = &\[(.*?)\];/s.exec(rs)?.[1] ?? "").matchAll(/id: "([^"]+)", experimental: (true|false)/g)]
  .map((m) => `${m[1]} ${m[2]}`);

test("the readings beside the twenty are the engine's, each of one of the twenty", () => {
  const rs = readFileSync(join(REPO, "engine/src/rawi.rs"), "utf8"), ours = BESIDE.map((b) => `${b.id} ${b.experimental}`);
  assert.deepEqual(engineBeside(rs), ours);
  for (const b of BESIDE) assert.deepEqual([b.of, twenty.includes(b.of)], [rawiOf(b.id), true]);
  // broken input: the engine's list with another in it
  assert.notDeepEqual(engineBeside(rs.replace("= &[Beside {", '= &[Beside { id: "warsh-x", experimental: true }, Beside {')), ours);
});

test("a build has the twenty and those beside them, and nothing else", () => {
  const built = [...twenty, ...BESIDE.map((b) => b.id)];
  assert.deepEqual(readingProblems(built, twenty), []);
  assert.deepEqual(readingProblems(twenty, twenty), ["hafs-tayyibah: the build has no packs"]);
  assert.deepEqual(readingProblems([...built, "warsh-x"], twenty), ["warsh-x: built, and no reading the site publishes"]);
  assert.match(readingProblems(built, twenty, [{ ...BESIDE[0], of: "warsh" }]).join(), /hafs-tayyibah: not a reading of one of the twenty/);
});

const root = mkdtempSync(join(tmpdir(), "seed-"));
after(() => rmSync(root, { recursive: true, force: true }));

test("an app build carries the twenty's readings and none beside them", () => {
  const pub = join(root, "public"), out = join(root, "app");
  for (const at of [dataPath(), waysPath()]) { mkdirSync(join(pub, at), { recursive: true }); writeFileSync(join(pub, at, "index.json"), "{}"); }
  copySeed(pub, out);
  assert.deepEqual([existsSync(join(out, dataPath(), "index.json")), existsSync(join(out, waysPath()))], [true, false]);
  // broken input: a public folder with no readings
  assert.throws(() => copySeed(join(root, "none"), out), /is missing/);
});
