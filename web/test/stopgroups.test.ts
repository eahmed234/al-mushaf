/** The ways to stop on a word in their groups (src/stopgroups.ts), on every stop of the build that has several (`./mushaf build`): each
 *  way in one group, once; the ways of a group told apart; and group and button together saying what the way's own name says. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { eachAlone, RULE, RULING, stopGroups, type StopSection } from "../src/stopgroups.ts";
import { useLang } from "../src/i18n.ts";
import { stopForms, type StopBundle, type StopForm } from "../src/stops.ts";
import { REPO } from "../scripts/node.ts";

const ROOT = join(process.env.STOP_DIR ?? join(REPO, "build/stop"), "madinah15");
const skip = !existsSync(ROOT) && "no stop data";
const form = (label: string, i: number, en = label.replaceAll("+", " + "), ar = en): StopForm => ({ i, label, labels: { ar, en }, cites: [], refused: false, isDefault: i === 0 });

/** The words of a name that say a length or an ending, however the name joins them. */
const TOLD = ["madd (long)", "tawassuṭ", "qaṣr", "sukūn", "ishmām", "rawm"], short = (w: string) => w.replace(" (long)", "");
/** What is wrong with a stop's groups, or null. */
function wrong(forms: readonly StopForm[], sections: readonly StopSection[]): string | null {
  const ways = sections.flatMap((s) => s.groups.flatMap((g) => g.ways));
  if (ways.map((w) => w.form.i).sort((a, b) => a - b).join() !== forms.map((f) => f.i).sort((a, b) => a - b).join()) return "a way left out, or twice";
  if (ways[0].form !== forms[0]) return "the default is not first";
  for (const s of sections) for (const g of s.groups) {
    if (g.ways.length > 1 && (new Set(g.ways.map((w) => w.how)).size < g.ways.length || g.ways.some((w) => !w.how))) return `two ways of ${g.name.en} alike`;
    for (const w of g.ways) {
      // each rule's own name: its ruling is said by the head or the group, its length and ending there or by the button
      const said = [s.head?.en, g.name.en].filter(Boolean).join(" + "), own = w.form.labels!.en!;
      const tell = (t: string) => TOLD.flatMap((x) => Array(t.split(short(x)).length - 1).fill(short(x))).sort().join();
      // (naql and idghām name no sukūn; the names' madd (long) is the button's ṭūl)
      if (tell(`${said} ${w.how.replaceAll("ṭūl", "madd")}`).replace(/,?sukūn/g, "") !== tell(own).replace(/,?sukūn/g, "")) return `"${said}: ${w.how}" is not "${own}"`;
      if (said.split(" + ").length !== own.split(" + ").length) return `"${said}" has other rules than "${own}"`;
    }
  }
  return null;
}

test("every stop with several ways: each way in one group, once, and named as the data names it", { skip }, () => {
  const seen = new Set<string>(), atoms = new Map<string, { ar?: string; en?: string }>();
  for (const rawi of readdirSync(ROOT, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name)) for (const f of readdirSync(join(ROOT, rawi))) {
    const b = JSON.parse(readFileSync(join(ROOT, rawi, f), "utf8")) as StopBundle;
    for (const [l, n] of Object.entries(b.labels)) if (!l.includes("+")) atoms.set(l, n);
    for (const page of Object.values(b.pages)) for (const [slot, row] of Object.entries(page.stops)) {
      const key = row.f.map((x) => x[0]).join(" | ");
      if (row.f.length < 2 || seen.has(key)) continue;
      seen.add(key);
      const forms = stopForms(b, row), sections = stopGroups(forms);
      assert.equal(wrong(forms, sections), null, `${rawi} ${slot}: ${key}`);
    }
  }
  assert.ok(seen.size > 80, `${seen.size} kinds of stop`);
  // a ruling is called by the start of its rules' own names (naql's and idghām's ways with rawm and ishmām have a shorter one)
  for (const [rule, [ruling]] of Object.entries(RULE)) {
    const n = atoms.get(rule);
    if (!n || /^(naql|idgham)_(rawm|ishmam)$/.test(rule)) continue;
    assert.ok(n.en!.startsWith(RULING[ruling].en) && n.ar!.startsWith(RULING[ruling].ar), `${rule}: ${n.en}`);
  }
});

// (the ibdāl and the rasm's letter with tawassuṭ: ruled 2026-12-25, wafi 115, budur 91-92; docs/decisions.md)
test("35:28 and 2:31 for Khalaf ʿan Ḥamzah: twelve ways of three rulings, fifteen of two under two", { skip }, () => {
  const at = (file: string, page: string, slot: string) => {
    const b = JSON.parse(readFileSync(join(ROOT, "khalaf_an_hamzah", file), "utf8")) as StopBundle;
    return stopGroups(stopForms(b, b.pages[page].stops[slot])).map((s) => [s.head?.en ?? null, ...s.groups.map((g) => g.ways.map((w) => w.how).join(", "))]);
  };
  assert.deepEqual(at("p433-440.json", "437", "35:28:13"), [[null, "ṭūl, tawassuṭ, qaṣr", "ṭūl, qaṣr", "ṭūl, tawassuṭ, qaṣr, rawm with qaṣr, ishmām with madd, ishmām with tawassuṭ, ishmām with qaṣr"]]);
  assert.deepEqual(at("p001-008.json", "6", "2:31:12"), [
    ["the hamzah pronounced as in waṣl", "ṭūl, tawassuṭ, qaṣr", "ṭūl, qaṣr"],
    ["the hamzah eased", "ṭūl then ṭūl, ṭūl then tawassuṭ, ṭūl then qaṣr, qaṣr then ṭūl, qaṣr then tawassuṭ, qaṣr then qaṣr", "ṭūl then ṭūl, qaṣr then qaṣr, ṭūl then qaṣr, qaṣr then ṭūl"]]);
});

test("a rule the groups do not know, or names that do not go with the rules, stand alone", () => {
  const two = [form("naql", 0), form("something_new", 1)];
  assert.deepEqual(stopGroups(two).flatMap((s) => s.groups.map((g) => g.ways.map((w) => w.how))), [[""], [""]]);
  const odd = [form("tahqiq+ibdal_madd", 0, "one name for both"), form("tahqiq+ibdal_qasr", 1, "another")];
  assert.deepEqual(stopGroups(odd).flatMap((s) => s.groups.map((g) => g.name.en)), ["one name for both", "another"]);
  const none: StopForm = { ...form("x", 0), labels: null };
  assert.deepEqual(eachAlone([none]).flatMap((s) => s.groups.map((g) => g.name.en)), ["x"]);
});

test("the button of the long length says ṭūl, in English and in Arabic", () => {
  const forms = [form("ibdal_madd", 0, "ibdāl into a madd letter with madd (long)"), form("ibdal_qasr", 1, "ibdāl into a madd letter with qaṣr")];
  try {
    for (const [lang, long] of [["en", "ṭūl"], ["ar", "الطول"]] as const) {
      useLang(lang);
      assert.equal(stopGroups(forms)[0].groups[0].ways[0].how, long, lang);
    }
  } finally { useLang("en"); }
});

test("broken input: a way left out, one twice, two alike, one named as another", () => {
  const forms = [form("ibdal_madd", 0, "ibdāl into a madd letter with madd (long)"), form("ibdal_qasr", 1, "ibdāl into a madd letter with qaṣr")];
  const good = stopGroups(forms);
  assert.equal(wrong(forms, good), null);
  const ways = (f: (w: StopSection["groups"][number]["ways"]) => StopSection["groups"][number]["ways"]) => good.map((s) => ({ ...s, groups: s.groups.map((g) => ({ ...g, ways: f(g.ways) })) }));
  assert.match(wrong(forms, ways((w) => w.slice(0, 1)))!, /left out/);
  assert.match(wrong(forms, ways((w) => [...w, w[0]]))!, /twice/);
  assert.match(wrong(forms, ways((w) => w.map((x) => ({ ...x, how: "madd" }))))!, /alike/);
  assert.match(wrong(forms, ways((w) => w.map((x, i) => ({ ...x, how: w[1 - i].how }))))!, /is not/);
  assert.match(wrong(forms, ways((w) => [...w].reverse()))!, /default/);
});
