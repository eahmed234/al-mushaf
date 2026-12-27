/** The landing page (web/landing.html, scripts/landing.ts, scripts/landing_html.ts): what it says of the pictures and of
 *  the data is what they are, its figures are STATUS.md's, and the one book text on it is a verse of data/matn/. The
 *  pictures are drawn here from the published readings (web/public/, `npm run assets`); none need be on disk. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { decodePng, encodePng } from "../scripts/icons.ts";
import { keysOf, OG_SIZE, ogPixels, polygons } from "../scripts/og.ts";
import { CUT_FOR } from "../scripts/og_name.ts";
import { DEFAULT_ORIGIN } from "../src/store.ts";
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

function fileFaults(m: Manifest, have: ReadonlyMap<string, string | Buffer>): string[] {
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

test("the two pairs the page calls not read are refused by the data, and the four it shows are taken", async () => {
  const cat = await catalogueOf("warsh");
  assert.deepEqual(pairsOf(cat).refused.sort(), NOT_READ.map(pairId).sort());
  assert.deepEqual(pairFaults(cat), []);
  assert.deepEqual(gridFaults(html, pairsOf(cat).refused), []);
  // the page's own pack says the same
  const pack = await packOf("warsh", 3);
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
  for (const f of ["landing.html", "src/landing.ts", "src/landing.css", "scripts/landing.ts", "scripts/landing_html.ts", "scripts/og.ts", "scripts/og_name.ts"]) {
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

/** What is wrong with the picture a link is shown with: its size, and a colour that is not the red, the white or an edge
 *  between the two. */
function pictureFaults(png: Uint8Array): string[] {
  const p = decodePng(png), red = [0x7d, 0x11, 0x28];
  if (p.width !== OG_SIZE.w || p.height !== OG_SIZE.h) return [`${p.width}x${p.height}`];
  let white = 0, other = 0;
  for (let i = 0; i < p.data.length; i += p.channels) {
    const part = (p.data[i] - red[0]) / (255 - red[0]);
    if (red.some((v, c) => Math.abs(p.data[i + c] - (v + (255 - v) * part)) > 2)) other++;
    else if (part > 0.99) white++;
  }
  const share = white / (p.width * p.height);
  return [...(other ? [`${other} pixels of another colour`] : []), ...(share > 0.05 && share < 0.3 ? [] : [`${Math.round(share * 100)}% white`])];
}

test("a link to the site is shown with the name and the twenty letters, 1200 x 630", () => {
  const png = files.get(manifest.og.src.slice("/landing/".length)) as Buffer;
  assert.deepEqual([manifest.og.w, manifest.og.h], [1200, 630]);
  assert.deepEqual(pictureFaults(png), []);
  const blank = (w: number, h: number, c: number[]) => encodePng({ width: w, height: h, channels: 3, data: Uint8Array.from({ length: w * h * 3 }, (_, i) => c[i % 3]) });
  assert.deepEqual(pictureFaults(blank(1200, 600, [0x7d, 0x11, 0x28])), ["1200x600"]);
  assert.deepEqual(pictureFaults(blank(1200, 630, [0x7d, 0x11, 0x28])), ["0% white"]);
  assert.equal(pictureFaults(blank(1200, 630, [0, 128, 0])).length, 2);
  // every reader's letter is the page's own, and each is painted
  const keys = keysOf(template);
  assert.deepEqual(keys.map((k) => k.rawi).sort(), ruwat.map((r) => r.id).sort());
  assert.deepEqual([keys.filter((k) => !k.round).length, keys.filter((k) => k.round).length], [14, 6]);
  assert.throws(() => keysOf(broken('data-rawi="susi"', 'data-rawy="susi"', template)), /19 readers/);
  assert.throws(() => keysOf(broken('<symbol id="l-ta" ', '<symbol id="l-none" ', template)), /#l-ta is not a symbol/);
  const changed = broken(/(<symbol id="l-ta" [^>]*><path fill="currentColor" d=")[^"]*"/, '$1M0 0H1V1Z"', template);
  assert.ok(Buffer.compare(ogPixels(template).data, ogPixels(changed).data) !== 0, "a letter's outline is in the picture");
  assert.throws(() => polygons("M0 0S1 1 2 2"), /not painted here/);
  assert.equal(CUT_FOR, NAME, "the name's outlines are of the name (scripts/og_name.ts)");
});

/** What is wrong with the tags a link's preview is made from. */
function previewFaults(page: string): string[] {
  const tag = (name: string) => page.match(new RegExp(`<meta (?:property|name)="${name}" content="([^"]*)"`))?.[1];
  const image = tag("og:image") ?? "";
  return [
    ...(image === `${DEFAULT_ORIGIN}${manifest.og.src}` && files.has(manifest.og.src.slice("/landing/".length)) ? [] : [`og:image is ${image}`]),
    ...(tag("og:image:width") === "1200" && tag("og:image:height") === "630" ? [] : ["the picture's size is not said"]),
    ...(tag("og:url") === `${DEFAULT_ORIGIN}/` && page.includes(`<link rel="canonical" href="${DEFAULT_ORIGIN}/">`) ? [] : ["the address is not said"]),
    ...["og:title", "og:description", "twitter:card"].filter((n) => !tag(n)).map((n) => `no ${n}`),
    ...(/<title>[^<]+<\/title>/.test(page) && tag("description") ? [] : ["no title or description"]),
  ];
}

test("the page has a title, a description, its address and the picture for a link's preview", () => {
  assert.deepEqual(previewFaults(html), []);
  assert.equal(previewFaults(broken(/(property="og:image" content="[^"]*)\.png/, "$1.svg")).length, 1);
  assert.deepEqual(previewFaults(broken('property="og:title"', 'property="title"')), ["no og:title"]);
  assert.deepEqual(previewFaults(broken('<link rel="canonical"', '<link rel="alternate"')), ["the address is not said"]);
});

test("the arrow keys move the choice, the other way round in a row that runs right to left", () => {
  assert.deepEqual(["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp", "Home", "End"].map((k) => step(k, 0, 4)), [1, 3, 1, 3, 0, 3]);
  assert.deepEqual(["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp"].map((k) => step(k, 0, 20, true)), [19, 1, 1, 19]);
  assert.equal(step("a", 0, 4), null);
});
