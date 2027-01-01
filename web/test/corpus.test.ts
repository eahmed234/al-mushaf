/**
 * The corpus runner itself (test/corpus.ts): its pass cache must not hide a page that changed, and the per-page checks
 * (test/view_checks.ts, pack_checks.ts) must each fail on the input they are there to catch. The speed-ups are proved
 * output-identical here: layouts that share a fit are the layouts a fit of their own makes.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { tmpdir } from "node:os";
import { join, relative } from "node:path";
import { catalogueLabeller, type RuleLabeller } from "../src/labels.ts";
import { DEFAULT_TEXT_WIDTH, fitMadina, LINE_PITCH } from "../src/justify.ts";
import { layoutPage, type DrawGlyph, type DrawList, type FitLine, type PageView } from "../src/layout.ts";
import { SIGN_GLYPH, type Shaper } from "../src/shape.ts";
import { layoutSpaced, lineShifts, readerGeometry } from "../src/setting.ts";
import { globalConflicts } from "../src/options.ts";
import type { Pack } from "../src/pack.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { createHash } from "node:crypto";
import { fontBytes, loadIndopak, loadShaper, loadShapes, loadView, publishedCatalogue, REPO, VIEWS } from "../scripts/node.ts";
import { cachedOnly, codeFiles, codeKey, ENTRIES, FEW, importsOf, jobsOf, LeftToCI, leftLine, runUnits, usable } from "./corpus.ts";
import { loadUnit, UNITS } from "./corpus_units.ts";
import { inIndopak, withTable } from "./dressed.ts";
import { memoFit, spacedFrom, type ViewCtx } from "./fits.ts";
import { checkPauses } from "./pause_checks.ts";
import { viewsDir } from "./units/drawing.ts";
import type { Unit } from "./units/unit.ts";
import { labelsOf } from "./units/views.ts";
import { checkDump, checkLabels, checkQuarters, checkShaped, checkView, layoutUnmarked } from "./view_checks.ts";
import { SectionsFailed } from "./sections.ts";
import { skipWhereLeft } from "./page_test.ts";
import { checkPairs, checkRandom, checkVectorsFull, checkVectorsRows, constraintPairs, cat, modelCatalogue, PACKS, randomChoices, readVectors, refusalOf, refusedOn, selection } from "./pack_checks.ts";
import { READER_FILES } from "./reader_sources.ts";

const shaper = await loadShaper();
const ctx: ViewCtx = { shaper, geom: readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH), fontSha: createHash("sha256").update(fontBytes()).digest("hex") };

/** The sections a check failed, as their tags. */
function failedTags(fn: () => unknown): string[] {
  try {
    fn();
  } catch (e) {
    if (e instanceof SectionsFailed) return [...new Set(e.fails.map((f) => f.slice(0, f.indexOf(":"))))];
    throw e;
  }
  return [];
}
const units: Record<string, Unit> = Object.fromEntries(await Promise.all(Object.keys(UNITS).map(async (id) => [id, await loadUnit(id)])));
const viewCopy = (rawi: string, page: number): PageView => structuredClone(loadView(rawi, page));

// --- the pass cache -----------------------------------------------------------------------------------------------

const ENV = ["WEB_CORPUS_VIEWS", "WEB_CACHE_DIR", "WEB_NO_CACHE"] as const;
async function inScratch<T>(fn: (dir: string, viewsDir: string) => Promise<T>): Promise<T> {
  const saved = ENV.map((k) => process.env[k]);
  const dir = mkdtempSync(join(tmpdir(), "corpus-test-"));
  const views = join(dir, "views");
  mkdirSync(views);
  for (const f of ["hafs_p001", "hafs_p002", "hafs_p019", "warsh_p019"]) copyFileSync(join(VIEWS, `${f}.json`), join(views, `${f}.json`));
  process.env.WEB_CORPUS_VIEWS = views;
  process.env.WEB_CACHE_DIR = join(dir, "cache");
  delete process.env.WEB_NO_CACHE;
  try {
    return await fn(dir, views);
  } finally {
    ENV.forEach((k, i) => (saved[i] === undefined ? delete process.env[k] : (process.env[k] = saved[i])));
    rmSync(dir, { recursive: true, force: true });
  }
}
const run = async () => (await runUnits(["views"], { jobs: 0 })).views;

test("the cache: a page that passed is not checked again, its contribution to the totals stands; a page altered after its pass is checked again and fails; a failure is never cached", async () => {
  await inScratch(async (dir, views) => {
    assert.equal(viewsDir(), views);
    const r1 = await run();
    assert.deepEqual([r1.items, r1.hits, r1.ran, r1.failures.length], [4, 0, 4, 0]);
    const words = Object.values(r1.contrib).reduce((a, c) => a + c.views.words, 0);
    assert.ok(words > 100, `${words} words`);
    // the second run checks nothing, and the totals are the same
    const r2 = await run();
    assert.deepEqual([r2.hits, r2.ran, r2.failures.length], [4, 0, 0]);
    assert.deepEqual(r2.contrib, r1.contrib);
    // a page altered after its cached pass: its key changed, so it is checked, and the check fails
    const f = join(views, "hafs_p002.json");
    const good = readFileSync(f, "utf8");
    writeFileSync(f, JSON.stringify({ ...JSON.parse(good), schema: 4 }));
    const r3 = await run();
    assert.deepEqual([r3.hits, r3.ran], [3, 0]);
    assert.equal(r3.failures.length, 1);
    assert.equal(r3.failures[0].id, "hafs_p002");
    assert.ok(r3.failures[0].fails.some((m) => m.startsWith("schema5:")), JSON.stringify(r3.failures));
    assert.ok(!("hafs_p002" in JSON.parse(readFileSync(join(dir, "cache/views.json"), "utf8")).items), "the failure is not in the cache");
    // still broken: checked again, still fails (nothing served from the cache)
    assert.equal((await run()).failures.length, 1);
    // put right: checked again and passes; the other three stay cached
    writeFileSync(f, good);
    const r5 = await run();
    assert.deepEqual([r5.hits, r5.ran, r5.failures.length], [3, 1, 0]);
  });
});

test("the cache: WEB_NO_CACHE reads and writes none; a cache made under other code is not used", async () => {
  await inScratch(async (dir) => {
    process.env.WEB_NO_CACHE = "1";
    assert.deepEqual([(await run()).ran, existsSync(join(dir, "cache"))], [4, false]);
    delete process.env.WEB_NO_CACHE;
    assert.equal((await run()).ran, 4);
    const file = join(dir, "cache/views.json");
    const made = readFileSync(file, "utf8");
    process.env.WEB_NO_CACHE = "1";
    const off = await run();
    assert.deepEqual([off.hits, off.ran], [0, 4]);
    assert.equal(readFileSync(file, "utf8"), made, "left as it was");
    delete process.env.WEB_NO_CACHE;
    writeFileSync(file, JSON.stringify({ ...JSON.parse(made), code: "some other code" }));
    const other = await run();
    assert.deepEqual([other.hits, other.ran], [0, 4]);
    assert.equal((await run()).hits, 4);
  });
});

test("the cache: no pass is kept of a unit whose code was changed while it ran", async () => {
  await inScratch(async (dir) => {
    const f = join(dir, "read.json"), { views } = units, { files, init } = views, logged: string[] = [];
    const runs = async () => (await runUnits(["views"], { jobs: 0, log: (l) => logged.push(l) })).views;
    writeFileSync(f, "a");
    try {
      views.files = [...files, f];
      views.init = async () => { await init!(); writeFileSync(f, "b"); };   // (after the key is made, before the first page is checked)
      assert.deepEqual([(await runs()).ran, existsSync(join(dir, "cache/views.json"))], [4, false]);
      assert.match(logged.join("\n"), /changed while it ran/);
      // left alone, the next run keeps its passes
      assert.deepEqual([(await runs()).ran, (await runs()).hits], [4, 4]);
    } finally {
      Object.assign(views, { files, init });
    }
  });
});

test("the code key follows each file that decides a verdict, and the unit", () => {
  const dir = mkdtempSync(join(tmpdir(), "corpus-key-"));
  try {
    // (a file's hash is kept within a process, for an edit is read by the next run: other files stand for edited ones)
    const [f, g] = ["check.ts", "other.ts"].map((n) => join(dir, n));
    writeFileSync(f, "a");
    writeFileSync(g, "b");
    const key = (...files: string[]) => codeKey({ ...units.views, files });
    assert.equal(key(f), key(f));
    assert.equal(new Set([key(), key(f), key(g), key(f, g)]).size, 4);
    assert.notEqual(codeKey(units.shapes), codeKey(units.views));
    const all = codeFiles(units.views), whole = codeKey(units.views);
    for (const x of all) assert.notEqual(codeKey(units.views, all.filter((y) => y !== x)), whole, x);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test("the checks of every page do not import the interface's sentences: a changed one makes no page be checked again", () => {
  const words = ["i18n.ts", "ar.ts", "ar_terms.ts", "books.ts", "labels_said.ts", "notices.ts"].map((f) => join(REPO, "web/src", f));
  const found = (files: string[]) => words.filter((f) => files.includes(f));
  for (const f of words) assert.ok(existsSync(f), f);
  for (const u of Object.values(units)) assert.deepEqual(found(codeFiles(u)), [], u.id);
  assert.deepEqual(found(importsOf([join(REPO, "web/src/reader.ts")])), words);   // (broken input: the reader itself, which has them all)
});

test("importsOf: each way a module is imported, through others and round in a circle; not a comment, a string, a file no one imports, or one of types alone", () => {
  const dir = mkdtempSync(join(tmpdir(), "corpus-imports-"));
  try {
    mkdirSync(join(dir, "in"));
    for (const [f, text] of Object.entries({
      "a.ts": `import { b } from "./in/b.ts";\nimport "./bare.ts";\nexport * from "./star.ts";\nimport type { T } from './type.ts';\nexport type { U } from "./type.ts";\nimport { type V } from "./both.ts";\nimport type { W } from "./both.ts";\nimport fs from "node:fs";\n// import "./comment.ts";\nconst s = 'import "./string.ts"';\nconst l = () => import("./later.ts");\n`,
      "in/b.ts": `import d from "../data.json" with { type: "json" };\nimport "../a.ts";\nimport {\n  x,\n  y,\n} from "./lines.ts";\n`,
      "data.json": "{}", "in/lines.ts": "", "bare.ts": "", "star.ts": "", "type.ts": "", "both.ts": "", "later.ts": "", "comment.ts": "", "string.ts": "", "alone.ts": `import "./a.ts";\n`,
    })) writeFileSync(join(dir, f), text);
    const of = (f: string) => importsOf([join(dir, f)]).map((x) => relative(dir, x));
    assert.deepEqual(of("a.ts"), ["a.ts", "bare.ts", "both.ts", "data.json", "in/b.ts", "in/lines.ts", "later.ts", "star.ts"]);   // (both.ts: node loads a module whose names each have a `type` of their own)
    // broken input: a module that is not there
    rmSync(join(dir, "star.ts"));
    assert.throws(() => of("a.ts"), /star\.ts/);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test("each unit's code key has every file node loads and reads to check an item of each of its kinds, but for what is built (an item's own key has that); and not what other units alone run", () => {
  const r = spawnSync(process.execPath, [join(import.meta.dirname, "loads.ts")], { encoding: "utf8", maxBuffer: 1 << 26 });
  assert.equal(r.status, 0, r.stderr);
  const used = JSON.parse(r.stdout) as Record<string, string[]>;
  const mine = (id: string) => used[id].filter((f) => !/^(build|web\/public)\//.test(f));
  const left = (files: string[], id: string) => { const has = new Set(files.map((f) => relative(REPO, f))); return mine(id).filter((f) => !has.has(f)); };
  assert.deepEqual(Object.keys(used).sort(), Object.keys(UNITS).sort());
  for (const [id, unit] of Object.entries(units)) {
    const files = codeFiles(unit);
    assert.deepEqual(left(files, id), [], id);
    // broken input: a key without any one of the files the unit uses
    assert.ok(mine(id).length > 10 && mine(id).includes(`web/test/units/${UNITS[id].module}`), id);
    for (const f of mine(id)) assert.deepEqual(left(files.filter((x) => relative(REPO, x) !== f), id), [f], `${id}: ${f}`);
    // and the key of what runs any unit, with nothing of the unit's own
    assert.ok(left(importsOf(ENTRIES), id).includes(`web/test/units/${UNITS[id].module}`), id);
    for (const f of [...READER_FILES, "src/stopgroups.ts", "test/layout.test.ts"]) { assert.ok(existsSync(join(REPO, "web", f)), f); assert.ok(!files.includes(join(REPO, "web", f)), `${id}: ${f}`); }
  }
  // broken input: a unit held to the key of one that runs other checks
  assert.deepEqual(left(codeFiles(units.views), "madd").filter((f) => f.startsWith("web/scripts/")), ["web/scripts/madd_collisions.ts", "web/scripts/page_layouts.ts"]);
  // an edit to one of these makes these units check again, and no others
  const having = (f: string) => { assert.ok(existsSync(join(REPO, "web", f)), f); return Object.keys(UNITS).filter((id) => codeFiles(units[id]).includes(join(REPO, "web", f))); };
  assert.deepEqual(having("scripts/madd_collisions.ts"), ["madd", "madd_lengths"]);
  assert.deepEqual(having("test/pack_checks.ts"), ["global", "reading"]);
  assert.deepEqual(having("test/pause_checks.ts"), ["pauses", "pauses13_indopak", "pauses16_indopak", "pauses15_indopak"]);
  assert.deepEqual(having("test/indopak_checks.ts"), ["indopak"]);
  assert.deepEqual(having("test/view_checks.ts"), Object.keys(UNITS).filter((id) => /^(views|shapes|indopak|lines|pauses)/.test(id)));
  assert.deepEqual(having("src/layout.ts"), Object.keys(UNITS).filter((id) => !/^(global|reading)$/.test(id)));
});

test("a unit's jobs have each item once, in order, and the items of one group in one job", () => {
  const items = ["a1", "a2", "b1", "b2", "b3", "c1", "d1"], group = (x: string) => x[0];
  assert.deepEqual(jobsOf({ chunk: 3 }, items), [["a1", "a2", "b1"], ["b2", "b3", "c1"], ["d1"]]);
  assert.deepEqual(jobsOf({ chunk: 3, group }, items), [["a1", "a2"], ["b1", "b2", "b3"], ["c1", "d1"]]);
  assert.deepEqual(jobsOf({ chunk: 2, group }, items), [["a1", "a2"], ["b1", "b2", "b3"], ["c1", "d1"]]);   // (a group larger than a job)
  for (const unit of [units.views, units.tanwin, units.global]) {
    const all = unit.items(), jobs = jobsOf(unit, all);
    assert.deepEqual(jobs.flat(), all);
    const groups = jobs.flatMap((j) => [...new Set(j.map(unit.group!))]);
    assert.equal(new Set(groups).size, groups.length, `${unit.id}: a group in two jobs`);   // (so its items stand together too)
  }
});

// --- a cached-only run (WEB_PAGES=cached, tools/ship.py) ----------------------------------------------------------

/** `fn` with the unit `shapes` made one of `FEW` + 1 items that draw nothing (`keys`: each item's; `drawn`: those run). */
async function withFakeUnit(fn: (run: (cached: boolean) => ReturnType<typeof runUnits>, keys: Record<string, string>, drawn: string[], dir: string) => Promise<void>): Promise<void> {
  await inScratch(async (dir) => {
    const unit = units.shapes, { items, prepare, init } = unit, drawn: string[] = [];
    const keys: Record<string, string> = Object.fromEntries(Array.from({ length: FEW + 1 }, (_, i) => [`i${i}`, "1"]));
    unit.items = () => Object.keys(keys);
    unit.init = undefined;
    unit.prepare = (id) => ({ parts: [{ name: "", key: keys[id], run: () => { drawn.push(id); if (keys[id] === "bad") throw new Error("broken item"); return { n: 1 }; } }] });
    try {
      await fn((cached) => runUnits(["shapes"], { jobs: 0, cachedOnly: cached }), keys, drawn, dir);
    } finally {
      Object.assign(unit, { items, prepare, init });
    }
  });
}

test("cached only: FEW items the cache does not answer are drawn and kept; FEW + 1 leave the unit to CI, named, nothing of it drawn or kept; without the variable all is drawn", async () => {
  assert.deepEqual([cachedOnly({ WEB_PAGES: "cached" }), cachedOnly({}), cachedOnly({ WEB_PAGES: "" })], [true, false, false]);
  await withFakeUnit(async (run, keys, drawn, dir) => {
    const file = join(dir, "cache/shapes.json"), ids = Object.keys(keys), line = (x: string) => `web pages: ${x}`;
    const drop = (gone: string[]) => { const c = JSON.parse(readFileSync(file, "utf8")); for (const id of gone) delete c.items[id]; writeFileSync(file, JSON.stringify(c)); };
    // broken input: no cache, FEW + 1 items to draw. Left, and no cache made of it
    let r = await run(true);
    assert.deepEqual([r.shapes.left, drawn, existsSync(file)], [true, [], false]);
    assert.equal(leftLine(r), line("0 units from cache, 0 with a few pages drawn here (0 items), 1 left to CI: shapes"));
    // without the variable all of it is drawn
    r = await run(cachedOnly({}));
    assert.deepEqual([r.shapes.left, r.shapes.ran, drawn.splice(0).length], [undefined, FEW + 1, FEW + 1]);
    r = await run(true);
    assert.deepEqual([r.shapes.left, r.shapes.hits, drawn], [undefined, FEW + 1, []]);
    assert.equal(leftLine(r), line("1 units from cache, 0 with a few pages drawn here (0 items), 0 left to CI"));
    // FEW not answered, some gone from the cache and some under another key: those are drawn, the totals whole, and kept
    const few = ids.slice(0, FEW);
    drop(few.slice(0, 3));
    for (const id of few.slice(3)) keys[id] = "2";
    r = await run(true);
    assert.deepEqual([r.shapes.left, r.shapes.ran, Object.keys(r.shapes.contrib).length, drawn.splice(0).sort()], [undefined, FEW, FEW + 1, [...few].sort()]);
    assert.equal(leftLine(r), line(`0 units from cache, 1 with a few pages drawn here (${FEW} items), 0 left to CI`));
    assert.deepEqual([(await run(true)).shapes.hits, drawn], [FEW + 1, []]);
    // broken inputs: FEW + 1 under another key, and FEW + 1 gone from the cache. Left, no total of it, the cache as it was
    for (const how of ["changed", "gone"]) {
      if (how === "changed") for (const id of ids) keys[id] = "3";
      else { for (const id of ids) keys[id] = "2"; keys[ids[FEW]] = "1"; drop(ids); }
      const was = readFileSync(file, "utf8");
      r = await run(true);
      assert.deepEqual([r.shapes.left, r.shapes.contrib, r.shapes.failures, drawn, readFileSync(file, "utf8") === was], [true, {}, [], [], true], how);
    }
    // an item drawn here fails as it does anywhere
    r = await run(false);
    drawn.splice(0);
    keys.i0 = "bad";
    r = await run(true);
    assert.deepEqual([r.shapes.left, r.shapes.failures.map((f) => f.id), drawn.splice(0)], [undefined, ["i0"], ["i0"]]);
    // and one that cannot be read is a failure too, where more than FEW others are cold
    const { prepare } = units.shapes;
    units.shapes.prepare = (id) => { if (id === "i1") throw new Error("no file"); return prepare(id); };
    for (const id of [...ids, "one_more"]) keys[id] = "4";
    r = await run(true);
    assert.deepEqual([r.shapes.left, r.shapes.failures.map((f) => f.id), drawn], [undefined, ["i1"], []]);
  });
});

test("cached only: a test that reads a unit left to CI is skipped and says so; any other error is its own", async () => {
  const dir = mkdtempSync(join(tmpdir(), "corpus-left-")), was = process.env.WEB_CORPUS_RESULTS, file = join(dir, "run.json"), said: string[] = [], unit = "made_up";   // (no unit of the build: parts.test.ts)
  writeFileSync(file, JSON.stringify({ [unit]: { items: 3, hits: 0, ran: 0, failures: [], contrib: {}, left: true } }));
  process.env.WEB_CORPUS_RESULTS = file;
  try {
    // broken input: a unit left to CI whose empty totals would be read as a pass
    await assert.rejects(usable(unit), LeftToCI);
    const t = { skip: (m: string) => { said.push(m); } } as never;
    await skipWhereLeft(async () => { await usable(unit); assert.fail("went on"); })(t);
    assert.deepEqual(said, [`left to CI: too much of the unit ${unit} is not in the cache`]);
    await assert.rejects(skipWhereLeft(() => { throw new Error("its own"); })(t), /its own/);
  } finally {
    if (was === undefined) delete process.env.WEB_CORPUS_RESULTS;
    else process.env.WEB_CORPUS_RESULTS = was;
    rmSync(dir, { recursive: true, force: true });
  }
});

// --- the speed-ups are output-identical ---------------------------------------------------------------------------

test("layouts that share one fit are the layouts a fit of their own makes (marks on, marks off, with labels), over the ruwāt of a page", () => {
  let n = 0, fits = 0;
  const counted: FitLine = Object.assign((...a: Parameters<FitLine>) => (fits++, fitMadina(...a)), { pause: fitMadina.pause });
  const same = (v: PageView, fitLine: FitLine, label?: RuleLabeller) => {
    for (const opt of [{}, { marks: false }, { label }]) {
      const own = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: ctx.geom, ...opt });
      const shared = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: ctx.geom, ...opt, fitLine });
      assert.deepEqual(shared, own, `${v.rawi} p${v.page} ${JSON.stringify(Object.keys(opt))}`);
      n++;
    }
  };
  for (const page of [1, 2, 6, 19, 106, 300, 604]) {
    const fitLine = memoFit(counted);
    for (const rawi of ["hafs", "shuba", "qalun", "warsh", "duri_abuamr", "susi", "khalaf_an_hamzah"]) {
      const v = viewCopy(rawi, page), cat = publishedCatalogue(rawi);
      same(v, fitLine, cat ? catalogueLabeller(cat) : undefined);
      // a line that differs in its words, or only in where a dot stands, is another line
      const word = v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((i) => i.t === "word" && i.text != null)!;
      if (word.t === "word") {
        word.dot = [[0, 1]];
        same(v, fitLine);
        word.text = word.text!.slice(0, -1);
        same(v, fitLine);
      }
    }
  }
  assert.equal(n, 7 * 7 * 9);
  assert.ok(fits < n * 15 / 4, `${fits} fits for ${n} layouts: the lines are shared`);
});

test("a page set apart from its first layout is the page the reader sets apart (`spacedFrom`, setting.ts `layoutSpaced`), and the marks-off layout two checks share is each one's own", () => {
  let moved = 0, still = 0;
  for (const rawi of ["hafs", "warsh"]) for (const marks of [true, false]) {
    const v = loadView(rawi, 5), opt = { style: SLICE_STYLE, geometry: ctx.geom, marks, fitLine: memoFit() }, even = layoutPage(shaper, v, opt), got = spacedFrom(shaper, v, opt, even);
    assert.deepEqual(got, layoutSpaced(shaper, v, opt), `${rawi}, marks ${marks}`);
    if (got === even) still++; else { moved++; assert.notDeepEqual(got, even); }
    if (marks) continue;
    // (the marks off: what two checks read, and leave as it was)
    assert.deepEqual(layoutUnmarked(ctx, v, opt.fitLine), even);
    const signed = withTable(v), shared = layoutUnmarked(ctx, signed, opt.fitLine), before = structuredClone(shared);
    assert.deepEqual(checkView(ctx, signed, opt.fitLine, () => shared), checkView(ctx, signed));
    assert.deepEqual(checkPauses(ctx, v, signed, opt.fitLine, () => shared), checkPauses(ctx, v, signed));
    assert.deepEqual(shared, before);
  }
  assert.ok(moved && still, `${moved} moved apart, ${still} not`);
  // broken input: a page whose lines need room, said to need none
  const v = loadView("hafs", 2), opt = { style: SLICE_STYLE, geometry: ctx.geom }, even = layoutPage(shaper, v, opt), needs = even.lines.slice(1).map((_, i) => (i ? 0 : 5 * LINE_PITCH / 4));
  assert.ok(lineShifts(needs, LINE_PITCH));
  assert.notDeepEqual(spacedFrom(shaper, v, opt, even, needs), spacedFrom(shaper, v, opt, even, needs.map(() => 0)));
});

/** What `Shaper.placed` keeps, frozen through: a drawing that changed a kept word would throw. */
const freeze = <T>(x: T): T => { if (x && typeof x === "object" && !Object.isFrozen(x)) { Object.freeze(x); Object.values(x).forEach(freeze); } return x; };

test("words placed once are the words placed each time (`Shaper.placed`), in both scripts, with their dots and their imālah signs", async () => {
  const drawn = (s: Shaper, v: PageView) => ["with", "without"].map((marks) => layoutPage(s, v, { style: SLICE_STYLE, geometry: ctx.geom, marks: marks === "with" }));
  let words = 0, placed = 0, dots = 0, taqlils = 0;
  for (const [load, view] of [[loadShaper, (v: PageView) => v], [loadIndopak, (v: PageView) => inIndopak(v)]] as const) {
    const each = await load(), once = await load(), kept = (once.placed = new Map());
    for (const page of [19, 382, 526]) for (const rawi of ["warsh", "duri_abuamr", "khalaf_an_hamzah"]) {   // (dots on p. 382, taqlīl on p. 526)
      const v = view(loadView(rawi, page)), own = drawn(each, v);
      for (let i = 0; i < 2; i++) { assert.deepEqual(drawn(once, v), own, `${rawi} p${page}`); kept.forEach(freeze); }
      words += v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((i) => i.t === "word").length;
    }
    placed += kept.size;
    for (const [, , dot, taqlil] of [...kept.keys()].filter((k) => k.startsWith("[")).map((k) => JSON.parse(k))) { dots += +!!dot.length; taqlils += +!!taqlil.length; }
  }
  assert.ok(placed < words && dots >= 4 && taqlils > 10, `${words} words, ${placed} placed, ${dots} with a dot, ${taqlils} with taqlīl`);
  // broken input: the same letters with a dot, given the word placed without one
  const s = await loadShaper(), v = loadView("warsh", 382), own = drawn(s, v);
  s.placed = new Map();
  drawn(s, v);
  for (const [key, w] of s.placed) if (key.startsWith("[")) s.placed.set(key, s.placed.get(JSON.parse(key)[0]) ?? { ...w, advance: w.advance + 1 });
  assert.notDeepEqual(drawn(s, v), own);
});

test("a shaper keeps so many words and no more (`Shaper.keep`), and draws the same", async () => {
  const drawn = (s: Shaper, v: PageView) => layoutPage(s, v, { style: SLICE_STYLE, geometry: ctx.geom });
  const few = await loadShaper(), all = await loadShaper(), most = { few: 0, all: 0 };
  few.placed = new Map();
  few.keep = 40;   // (less than a page asks for, so they are let go in the middle of one)
  for (const page of [19, 382, 526]) for (const rawi of ["warsh", "hafs"]) {
    const v = loadView(rawi, page);
    assert.deepEqual(drawn(few, v), drawn(all, v), `${rawi} p${page}`);
    most.few = Math.max(most.few, few.kept, few.placed.size);
    most.all = Math.max(most.all, all.kept);
  }
  assert.ok(most.few <= 40, `${most.few} kept`);
  assert.ok(most.all > 400, `${most.all} kept`);   // broken input: with no such limit they only grow
});

// --- each check fails on the input it is for -----------------------------------------------------------------------

test("checkQuarters: it passes a real page, and fails one whose word is left out, misplaced or has no margin", () => {
  const said = (JSON.parse(readFileSync(join(REPO, "data/layout/juz_quarters_indopak13.json"), "utf8")) as { words: { rub: string } }).words.rub;
  const v = loadView("warsh", 7), words = new Map([["2:46:8", said]]);   // (the word before the first juzʾ's quarter)
  assert.deepEqual(checkQuarters(ctx, v, words), { n: 1 });
  assert.deepEqual(checkQuarters(ctx, loadView("warsh", 2), words), { n: 0 });
  const over = (f: (dl: DrawList) => Partial<DrawList>): ViewCtx["layout"] => (sh, view, o) => { const dl = layoutPage(sh, view, o); return { ...dl, ...f(dl) }; };
  for (const [what, f] of [
    ["left out", (dl) => ({ quarters: [], glyphs: dl.glyphs.filter((g) => g.mark !== "quarter") })],
    ["another line", (dl) => ({ quarters: dl.quarters.map((q) => ({ ...q, line: q.line + 1 })) })],
    ["in the text", (dl) => ({ quarters: dl.quarters.map((q) => ({ ...q, box: { ...q.box, x0: q.box.x0 - 400, x1: q.box.x1 - 400 } })) })],
    ["no margin", () => ({ warnings: ["no margin"] })],
  ] as [string, (dl: DrawList) => Partial<DrawList>][]) assert.deepEqual(failedTags(() => checkQuarters({ ...ctx, layout: over(f) }, v, words)), ["quarters"], what);
});

test("checkView: it passes a real view, and fails each section on a view or a layout that breaks it", () => {
  const good = loadView("warsh", 19);
  assert.deepEqual(failedTags(() => checkView(ctx, good)), []);
  const firstWord = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((i) => i.t === "word")!;
  const firstAyah = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((i) => i.t === "ayah")!;
  const viewBreaks: [string, (v: PageView) => void][] = [
    ["schema5", (v) => { v.schema = 4; }],
    ["fontblock", (v) => { v.font.sha256 = "0".repeat(64); }],
    ["bars", (v) => { v.rules.push({ ...v.rules[0], id: 99999, differs: true, placed: false, off_page: false }); }],
    ["ayah", (v) => { const a = firstAyah(v); if (a.t === "ayah") a.text = "x"; }],
    // a ḥizb sign at a line's end, with no word after it
    ["signs", (v) => { const l = v.lines.find((x) => x.type === "text"); if (l?.type === "text") l.items.push({ t: "hizb", slot: "9:9:9" } as (typeof l.items)[number]); }],
    ["words", (v) => { v.schema = 4; }],   // the layout warns of a schema it was not made for
  ];
  for (const [tag, brk] of viewBreaks) {
    const v = viewCopy("warsh", 19);
    brk(v);
    assert.ok(failedTags(() => checkView(ctx, v)).includes(tag), `${tag}: not caught`);
  }
  // a Kūfī view's word has its slot's verse: a word whose slot names another verse is not in the verse the view numbers
  const hafs = viewCopy("hafs", 2);
  assert.deepEqual(failedTags(() => checkView(ctx, hafs)), []);
  const w = firstWord(hafs) as { slot: string };
  const [s0, a0, w0] = w.slot.split(":");
  w.slot = `${s0}:${+a0 + 3}:${w0}`;
  assert.ok(failedTags(() => checkView(ctx, hafs)).includes("verseOf"), "verseOf: not caught");
  const slot = (firstWord(good) as { slot: string }).slot;
  const layoutBreaks: [string, ViewCtx["layout"]][] = [
    ["words", (sh, v, o) => { const dl = layoutPage(sh, v, o); return { ...dl, glyphs: dl.glyphs.filter((g) => g.slot !== slot) }; }],
    ["bars_off", (sh, v, o) => {
      const dl = layoutPage(sh, v, o);
      return o.marks === false ? { ...dl, decorations: [...dl.decorations, { kind: "bar", x1: 0, x2: 1, y: 0, colour: "#000000", width: 1, dash: null, label: "x", slot }] } : dl;
    }],
    ["layout", () => { throw new Error("a layout that throws"); }],
  ];
  // the signs over letters (Khalaf's sakts, p. 3): one left out, one set on its letter, one moved off its word, the sīn given for a diamond
  const khalaf = loadView("khalaf_an_hamzah", 3);
  assert.deepEqual(failedTags(() => checkView(ctx, khalaf)), []);
  const over = (f: (g: DrawGlyph, dl: DrawList) => DrawGlyph[]): ViewCtx["layout"] => (sh, v, o) => {
    const dl = layoutPage(sh, v, o), k = dl.glyphs.findIndex((g) => g.mark === "over");
    return { ...dl, glyphs: dl.glyphs.flatMap((g, i) => (i === k ? f(g, dl) : [g])), ...(f(dl.glyphs[k], dl).length ? {} : { lines: dl.lines.map((l) => ({ ...l, glyphs: [l.glyphs[0] - (l.glyphs[0] > k ? 1 : 0), l.glyphs[1] - (l.glyphs[1] > k ? 1 : 0)] as [number, number] })) }) };
  };
  for (const [what, f] of [
    ["left out", () => []],
    ["on its letter", (g, dl) => [{ ...g, y: g.y + 250 * dl.scale }]],
    ["off its word", (g, dl) => [{ ...g, x: g.x - 6000 * dl.scale }]],
    ["another sign", (g) => [{ ...g, g: SIGN_GLYPH.diamondOpen }]],
  ] as [string, (g: DrawGlyph, dl: DrawList) => DrawGlyph[]][]) assert.ok(failedTags(() => checkView({ ...ctx, layout: over(f) }, khalaf)).includes("over"), `over, ${what}: not caught`);
  // (the small ḍammah of a tanwīn, p. 264, 15:45:5)
  const tanwin = loadView("abul_harith", 264);
  assert.deepEqual(failedTags(() => checkView(ctx, tanwin)), []);
  assert.ok(failedTags(() => checkView({ ...ctx, layout: over(() => []) }, tanwin)).includes("over"), "over, the ḍammah left out: not caught");
  for (const [tag, layout] of layoutBreaks) assert.ok(failedTags(() => checkView({ ...ctx, layout }, good)).includes(tag), `${tag}: not caught`);
});

test("checkLabels: a drawn text that is no label fails; a rule bar no label names is counted", () => {
  const v = loadView("warsh", 19);
  const c = publishedCatalogue("warsh");
  if (!c) return;   // nothing published: labels.test.ts skips too
  const ok = checkLabels(ctx, v, c);
  assert.ok(ok.bars > 0 && ok.unlabelled.length === 0, JSON.stringify(ok));
  const stray: ViewCtx["layout"] = (sh, vv, o) => {
    const dl = layoutPage(sh, vv, o);
    return { ...dl, decorations: [...dl.decorations, { kind: "label", x: 0, y: 0, text: "madd_arid:tawassut", size: 99, colour: "#000000", anchor: "start", font: "x" }] };
  };
  assert.deepEqual(failedTags(() => checkLabels({ ...ctx, layout: stray }, v, c)), ["labels"]);
  const bare = checkLabels(ctx, v, { ...c, keys: [] });
  assert.ok(bare.unlabelled.length > 0 && bare.labelled === 0, JSON.stringify(bare));
});

test("checkDump: a word that shapes differently, a font that differs, a font map that differs", () => {
  const { font, font_map, words } = loadShapes();
  const good = { font, font_map, words: words.slice(0, 50) };
  assert.deepEqual(failedTags(() => checkDump(ctx, good)), []);
  const moved = structuredClone(good);
  moved.words[0].advance += 1;
  assert.deepEqual(failedTags(() => checkDump(ctx, moved)), ["words"]);
  const glyph = structuredClone(good);
  glyph.words[0].glyphs[0].g += 1;
  assert.deepEqual(failedTags(() => checkDump(ctx, glyph)), ["words"]);
  const other = structuredClone(good);
  other.font.sha256 = "0".repeat(64);
  assert.deepEqual(failedTags(() => checkDump(ctx, other)), ["font"]);
  const map = structuredClone(good);
  map.font_map["U+0000"] = "U+0001";
  assert.deepEqual(failedTags(() => checkDump(ctx, map)), ["font_map"]);
});

test("checkShaped: a view's text HarfBuzz has not shaped fails", () => {
  const shaped = new Set(loadShapes().words.map((w) => w.text));
  const v = viewCopy("warsh", 19);
  assert.ok(checkShaped(shaped, v) > 100);
  const word = v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((i) => i.t === "word")!;
  if (word.t === "word") word.text += "\u0640";
  assert.deepEqual(failedTags(() => checkShaped(shaped, v)), ["shaped"]);
});

test("checkPairs, checkRandom: a global check that refuses where no page does fails", () => {
  const c = cat("warsh");
  const refused = constraintPairs(c).find((p) => globalConflicts(c, p).length > 0)!;
  assert.ok(refused);
  // no built page refuses anything (there are none): the global check's refusal has no page behind it
  assert.deepEqual(failedTags(() => checkPairs("warsh", [], [refused])), ["pairs"]);
  assert.deepEqual(failedTags(() => checkRandom("warsh", [], [refused])), ["random"]);
  assert.deepEqual(failedTags(() => checkPairs("warsh", [], [{}])), []);
});

test("checkVectorsFull, checkVectorsRows: a vector that disagrees with the global check fails", () => {
  const vec = readVectors();
  if (!vec || !vec.khallad) return;   // no model build with vectors: reading.test.ts skips too
  const c = modelCatalogue("khallad"), v = vec.khallad;
  assert.deepEqual(failedTags(() => checkVectorsFull("khallad", c, v, 0, 3000)), []);
  const flipped = { ...v, refused: (v.refused[0] === "1" ? "0" : "1") + v.refused.slice(1) };
  assert.deepEqual(failedTags(() => checkVectorsFull("khallad", c, flipped, 0, 3000)), ["vectors"]);
  assert.deepEqual(failedTags(() => checkVectorsRows("khallad", c, v)), []);
  const rows = { ...v, rows: { 0: ["no_such_row"] } };
  assert.deepEqual(failedTags(() => checkVectorsRows("khallad", c, rows)), ["vectors"]);
  assert.ok(Object.keys(selection(v, 0)).length > 0);
});

test("what is kept of a pack for the global check refuses what the whole pack refuses", () => {
  const rawi = "warsh";
  const c = cat(rawi);
  const dir = join(PACKS, rawi);
  const whole = readdirSync(dir).filter((f) => f.endsWith(".json")).sort().slice(0, 4)
    .flatMap((f) => Object.values(JSON.parse(readFileSync(join(dir, f), "utf8")).pages)) as Pack[];
  const choices = [...constraintPairs(c), ...randomChoices([rawi])[rawi]];
  const refuse = (ps: Pack[]) => choices.map((ch) => refusedOn(ps, c, ch));
  const want = refuse(whole);
  assert.deepEqual(refuse(whole.map(refusalOf)), want);
  assert.ok(want.some((x) => x.length) && want.some((x) => !x.length));
  // broken input: the constraints left out
  assert.notDeepEqual(refuse(whole.map((p) => ({ ...refusalOf(p), constraints: [] }))), want);
});

test("labelsOf changes when a rule's label does, and not for a place that labels as its category", () => {
  const c = publishedCatalogue("warsh");
  if (!c) return;   // nothing published: labels.test.ts skips too
  const whole = c.keys.find((k) => !k.key.includes("@") && k.category === k.key && k.labels)!;
  const wajh = Object.keys(whole.labels!)[0], slot = "999:1:1";
  const ask = { cat: whole.key, wajh, slot };
  const withKey = (k: object) => ({ ...c, keys: [...c.keys, { ...whole, key: `${whole.key}@${slot}`, ...k }] }) as typeof c;
  const before = [labelsOf(c), catalogueLabeller(c)(ask)];
  assert.deepEqual([labelsOf(withKey({})), catalogueLabeller(withKey({}))(ask)], before);
  // broken input: the place, then the category, labelled otherwise
  const place = withKey({ label: "other" });
  assert.notDeepEqual(catalogueLabeller(place)(ask), before[1]);
  assert.notEqual(labelsOf(place), before[0]);
  const other = { ...c, keys: c.keys.map((k) => (k === whole ? { ...k, label: "other" } : k)) };
  assert.notEqual(labelsOf(other), before[0]);
});
