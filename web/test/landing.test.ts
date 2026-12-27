/** The landing page (web/landing.html, scripts/landing.ts, scripts/landing_html.ts): what it says of the pictures and of
 *  the data is what they are, its figures are STATUS.md's, and the one book text on it is a verse of data/matn/. The
 *  pictures are drawn here from the published packs (web/public/, `npm run assets`); none need be on disk. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { catalogueOf, NOT_READ, packOf, pairFaults, pairId, pairsOf, pictures, SHOWN, site, type Manifest } from "../scripts/landing.ts";
import { fillLanding, values, verse } from "../scripts/landing_html.ts";
import { REPO } from "../scripts/node.ts";
import { pageChoice, Refused, resolve } from "../src/pack.ts";
import { step } from "../src/landing.ts";
import { NAME } from "../src/name.ts";

const template = readFileSync(join(REPO, "web/landing.html"), "utf8");
const status = readFileSync(join(REPO, "STATUS.md"), "utf8");
const { files, manifest } = await pictures();
const html = fillLanding(template, values(manifest));
const ruwat = site().ruwat;

/** `html` with `from` changed to `to`: a broken input, which must differ. */
const broken = (from: string | RegExp, to: string, of = html) => {
  const out = of.replace(from, to);
  assert.notEqual(out, of, `nothing to break at ${from}`);
  return out;
};

function fileFaults(m: Manifest, have: ReadonlyMap<string, string>): string[] {
  const out: string[] = [];
  for (const r of ruwat) {
    const p = m.fatihah[r.id];
    if (!p || !have.has(p.src.slice("/landing/".length))) out.push(`${r.id} has no file`);
  }
  for (const [name, svg] of have) if (name.split(".")[1] !== createHash("sha256").update(svg).digest("hex").slice(0, 16)) out.push(`${name} is not named by its content`);
  return out;
}

test("every rāwī has a picture, named by its content", () => {
  assert.equal(ruwat.length, 20);
  assert.deepEqual(fileFaults(manifest, files), []);
  const { warsh: _w, ...less } = manifest.fatihah;
  assert.deepEqual(fileFaults({ ...manifest, fatihah: less }, files), ["warsh has no file"]);
  const [name, svg] = [...files][0];
  assert.ok(fileFaults(manifest, new Map([...files, [name, `${svg} `]])).includes(`${name} is not named by its content`));
});

/** The different drawings of al-Fātiḥah among the twenty, counted from the drawings themselves. */
const different = () => new Set(ruwat.map((r) => files.get(manifest.fatihah[r.id].src.slice("/landing/".length)))).size;
const WORDS: Record<string, number> = { eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12 };
const said = (page: string) => WORDS[page.match(/Twenty riwāyāt, (\w+) different pages/)?.[1] ?? ""];

/** Each rāwī's button: one, with his name, and his picture and sentence as computed. */
function keyFaults(page: string): string[] {
  return ruwat.flatMap((r) => {
    const got = [...page.matchAll(new RegExp(`<button [^>]*data-rawi="${r.id}"[^>]*>`, "g"))].map((m) => m[0]);
    if (got.length !== 1) return [`${r.id}: ${got.length} buttons`];
    const attr = (a: string) => got[0].match(new RegExp(` ${a}="([^"]*)"`))?.[1];
    const same = ruwat.filter((o) => o.id !== r.id && files.get(manifest.fatihah[o.id].src.slice(9)) === files.get(manifest.fatihah[r.id].src.slice(9)));
    return [
      ...(attr("aria-label") === r.full ? [] : [`${r.id} is called ${attr("aria-label")}`]),
      ...(attr("data-src") === manifest.fatihah[r.id].src ? [] : [`${r.id} shows ${attr("data-src")}`]),
      ...(same.every((o) => attr("data-same")?.includes(o.label)) && (same.length > 0) === attr("data-same")?.startsWith("The same page for") ? [] : [`${r.id}: ${attr("data-same")}`]),
    ];
  });
}

test("the page says how many different pages there are, and who shares one, as they are drawn", () => {
  assert.equal(said(html), different());
  assert.notEqual(said(broken(/Twenty riwāyāt, \w+ different/, "Twenty riwāyāt, nine different")), different());
  assert.deepEqual(keyFaults(html), []);
  assert.deepEqual(keyFaults(broken('data-rawi="susi"', 'data-rawi="suri"')), ["susi: 0 buttons"]);
  assert.equal(keyFaults(broken(/data-same="The same page for [^"]*"/, 'data-same="No other reader has this page."')).length, 1);
});

/** The grid's cells against what the data takes. */
function gridFaults(page: string, refused: readonly string[]): string[] {
  const cells = (a: string) => [...page.matchAll(new RegExp(`data-${a}="([\\w-]+)"`, "g"))].map((m) => m[1]).sort().join(" ");
  return [
    ...(cells("refused") === [...refused].sort().join(" ") ? [] : [`not read on the page: ${cells("refused")}; by the data: ${refused.join(" ")}`]),
    ...(cells("pair") === SHOWN.map(pairId).sort().join(" ") ? [] : [`offered on the page: ${cells("pair")}`]),
  ];
}

test("the two pairs the page calls not read are refused by the data, and the four it shows are taken", () => {
  const cat = catalogueOf("warsh");
  assert.deepEqual(pairsOf(cat).refused.sort(), NOT_READ.map(pairId).sort());
  assert.deepEqual(pairFaults(cat), []);
  assert.deepEqual(gridFaults(html, pairsOf(cat).refused), []);
  // the page's own pack says the same
  const pack = packOf("warsh", 3);
  const read = ([badal, imala_ya]: readonly [string, string]) => () => resolve(pack, pageChoice(pack, { badal, imala_ya }).choice);
  for (const p of NOT_READ) assert.throws(read(p), Refused, pairId(p));
  for (const p of SHOWN) assert.doesNotThrow(read(p), pairId(p));
  // broken: a refused pair offered; data with no rule; a cell of the grid changed
  assert.deepEqual(pairFaults(cat, [...SHOWN, NOT_READ[0]], NOT_READ.slice(1)), [`the page offers ${pairId(NOT_READ[0])}, which the data refuses`]);
  const free = { ...cat, relations: { ...cat.relations!, rows: [] }, constraints: { ...cat.constraints, enforced: [] } };
  assert.equal(pairFaults(free).length, 2);
  assert.equal(gridFaults(broken(`data-refused="${pairId(NOT_READ[0])}"`, `data-pair="${pairId(NOT_READ[0])}"`), pairsOf(cat).refused).length, 2);
});

/** The page's words as read: no head, drawing or tag, and no cite of a poem (its verse numbers are not figures). */
const words = (page: string) => page.replace(/<head>[\s\S]*<\/head>|<svg[\s\S]*?<\/svg>|<!--[\s\S]*?-->/g, " ").replace(/<[^>]*>/g, " ")
  .replace(/al-Shāṭibiyyah [\d–]+(?: and \d+)?/g, " ").replace(/\s+/g, " ");

/** What the page says in figures that STATUS.md does not: each claim against its own line there, and no other figure. */
function figureFaults(page: string): string[] {
  const read = (re: RegExp) => { const m = status.match(re); assert.ok(m, `STATUS.md: ${re}`); return m.slice(1); };
  const [ledger] = read(/\(([\d,]+)\), tested against the engine/);
  const [agree, all, others] = read(/([\d,]+) of ([\d,]+) agree, the ([\d,]+) others/);
  const [p15] = read(/Madinah print's (\d+) pages/), [p13] = read(/13-line Indo-Pak print's (\d+)/), [p16] = read(/16-line one's (\d+)/);
  const text = words(page);
  const claims: [string, string][] = [
    ["rulings", `${ledger} rulings were read off`], ["agreement", `${agree} of ${all} words agree`], ["differences", `The other ${others} are explained`],
    ["15 lines", `the Madinah print, ${p15} pages`], ["13 lines", `an Indo-Pak print, ${p13} pages`], ["16 lines", `an Indo-Pak print, ${p16} pages`],
  ];
  const known = new Set([ledger, agree, all, others, p15, p13, p16]);
  return [...claims.filter(([, c]) => !text.includes(c)).map(([what, c]) => `${what}: not "${c}"`),
    ...(text.match(/\d[\d,]*\d/g) ?? []).filter((n) => Number(n.replaceAll(",", "")) >= 100 && !known.has(n)).map((n) => `${n} is no figure of STATUS.md`)];
}

test("every figure on the page is STATUS.md's", () => {
  assert.deepEqual(figureFaults(html), []);
  assert.equal(figureFaults(broken("3,320 rulings", "3,321 rulings")).length, 2);
  assert.equal(figureFaults(broken("618,810 of", "618,900 of")).length, 2);
  assert.equal(figureFaults(broken("other 590", "other 509")).length, 2);
  assert.equal(figureFaults(broken("604 pages", "640 pages")).length, 2);
});

/** The Arabic in a source of the page: there is to be none, so that no book text is kept in it. */
const arabic = (source: string) => source.match(/\p{Script=Arabic}+/gu) ?? [];

test("the one book text is al-Shāṭibiyyah 445, read from data/matn/ when the page is built", () => {
  const v = verse("shatibiyyah", 445);
  assert.ok(html.includes(v.a) && html.includes(v.b));
  for (const f of ["landing.html", "src/landing.ts", "src/landing.css", "scripts/landing.ts", "scripts/landing_html.ts"]) {
    assert.deepEqual(arabic(readFileSync(join(REPO, "web", f), "utf8")), [], f);
  }
  assert.deepEqual(arabic(broken("{{verse.a}}", "وجوه", template)), ["وجوه"]);
  assert.throws(() => verse("shatibiyyah", 99_999), /no verse/);
});

/** What leads nowhere: a link into the page with no such place, a picture or a value left unfilled. */
function deadEnds(page: string): string[] {
  const ids = new Set([...page.matchAll(/ id="([\w-]+)"/g)].map((m) => m[1]));
  return [...[...page.matchAll(/ href="#([\w-]*)"/g)].filter((m) => !ids.has(m[1])).map((m) => `#${m[1]}`),
    ...[...page.matchAll(/ (?:src|href|data-src|data-a|data-b)="(\/landing\/[^"]*)"/g)].filter((m) => !files.has(m[1].slice(9))).map((m) => m[1]),
    ...(page.match(/\{\{[^}]*\}\}/g) ?? [])];
}

test("every link and picture leads somewhere, and the name is the one of src/name.ts", () => {
  assert.deepEqual(deadEnds(html), []);
  assert.ok(html.includes('href="/read/"'));
  assert.deepEqual(deadEnds(broken('href="#sources"', 'href="#guide"')), ["#guide"]);
  assert.deepEqual(deadEnds(broken(/data-b="[^"]*"/, 'data-b="/landing/none.svg"')), ["/landing/none.svg"]);
  assert.ok(html.includes(NAME) && !template.includes(NAME));
  assert.throws(() => fillLanding("{{nothing}}", values(manifest)), /nothing for/);
});

test("the arrow keys move the choice, the other way round in a row that runs right to left", () => {
  assert.deepEqual(["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp", "Home", "End"].map((k) => step(k, 0, 4)), [1, 3, 1, 3, 0, 3]);
  assert.deepEqual(["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp"].map((k) => step(k, 0, 20, true)), [19, 1, 1, 19]);
  assert.equal(step("a", 0, 4), null);
});
