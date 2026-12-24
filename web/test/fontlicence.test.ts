/** The published fonts' licence files (src/fontlicence.ts, written by scripts/assets.mjs beside each font). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fontLicence, fontNames } from "../src/fontlicence.ts";
import { FONT, FONT_INDOPAK, REPO } from "../scripts/node.ts";

const LICENCE = join(REPO, "sources/digitalkhatt/digitalkhatt-js-be4e771/fonts-madina/LICENSE");
const skip = !(existsSync(FONT) && existsSync(LICENCE)) && "needs sources/ (python3 tools/fetch_sources.py)";

test("the font's name table names the OFL 1.1, and the licence file carries its notice and the OFL text", { skip }, () => {
  const bytes = readFileSync(FONT);
  const names = fontNames(bytes);
  assert.equal(names.get(1), "DigitalKhatt New Madina");
  assert.match(names.get(13)!, /SIL Open Font License, Version 1\.1/);
  const text = readFileSync(LICENCE, "utf8");
  const out = fontLicence(names, text, "test");
  assert.ok(out.includes(names.get(0)!), "the font's copyright line");
  assert.ok(out.includes("SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007"));
  // what assets.mjs published, where it has run
  const pub = join(REPO, "web/public/hb-madina.otf.LICENSE.txt");
  if (existsSync(pub)) assert.ok(readFileSync(pub, "utf8").includes(names.get(0)!), pub);

  // broken inputs: a font that names another licence, or none; a licence text that is not the OFL; no name table
  assert.throws(() => fontLicence(new Map([...names, [13, "All rights reserved."]]), text, "test"), /does not name/);
  const no13 = new Map(names);
  no13.delete(13);
  assert.throws(() => fontLicence(no13, text, "test"), /does not name/);
  const no0 = new Map(names);
  no0.delete(0);
  assert.throws(() => fontLicence(no0, text, "test"), /no copyright/);
  assert.throws(() => fontLicence(names, "MIT License\n\nPermission is hereby granted", "test"), /not the SIL Open Font License/);
  const renamed = new Uint8Array(bytes);
  for (let i = 0; i < new DataView(renamed.buffer).getUint16(4); i++) {
    const r = 12 + 16 * i;
    if (String.fromCharCode(...renamed.slice(r, r + 4)) === "name") renamed.set([0x6e, 0x61, 0x6d, 0x58], r); // "namX"
  }
  assert.throws(() => fontNames(renamed), /no name table/);
});

test("indopak.otf holds the whole OFL 1.1 in its own name table: that is the text published, once", { skip: !existsSync(FONT_INDOPAK) && "needs sources/ (python3 tools/fetch_sources.py)" }, () => {
  const names = fontNames(readFileSync(FONT_INDOPAK));
  const out = fontLicence(names, null, "test", "indopak.otf");
  assert.match(out, /published here as indopak\.otf\n/);
  assert.ok(out.includes(names.get(0)!), "the font's copyright line");
  assert.equal(out.split("SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007").length, 2, "the licence once");
  assert.match(out, /OTHER DEALINGS IN THE FONT SOFTWARE/);
  const pub = join(REPO, "web/public/indopak.otf.LICENSE.txt");
  if (existsSync(pub)) assert.equal(readFileSync(pub, "utf8").split("\n").slice(3).join("\n"), out.split("\n").slice(3).join("\n"), pub);

  // broken inputs: a notice that only names the licence, or cuts it short, and no text beside it
  const named = new Map([...names, [13, "This Font Software is licensed under the SIL Open Font License, Version 1.1."]]);
  assert.throws(() => fontLicence(named, null, "test"), /not the SIL Open Font License/);
  const cut = new Map([...names, [13, names.get(13)!.slice(0, 2000)]]);
  assert.throws(() => fontLicence(cut, null, "test"), /not the SIL Open Font License/);
});
