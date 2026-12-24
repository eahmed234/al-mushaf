/**
 * A published font's licence, from the font itself: `scripts/assets.mjs` writes `{font}.LICENSE.txt` beside each font in
 * web/public/ (the SIL Open Font License asks that the copyright notice and the licence go with every copy of the font).
 *
 * What establishes it (nothing here is assumed): the font's own `name` table (OpenType name IDs 0 copyright, 13
 * licence description, 14 licence URL), which for hb-madina.otf (digitalkhatt-js 78372d7) names the SIL Open Font
 * License 1.1; and the licence text the font project ships (sources/digitalkhatt/digitalkhatt-js-be4e771/fonts-madina/
 * LICENSE, sha256-checked by tools/fetch_sources.py), the OFL 1.1 in full. indopak.otf (digitalkhatt-js d562f16) holds
 * the whole OFL 1.1 in its name ID 13, so its own text is the one published. `fontLicence` refuses a font whose name
 * table does not name the OFL 1.1, or a font with neither its own licence text nor one that is the OFL 1.1, so the publish
 * fails rather than ship a font under a notice it does not carry.
 */

/** Name ID → string, from an OpenType font's `name` table (Windows Unicode English records, else Unicode-platform ones). */
export function fontNames(bytes: Uint8Array): Map<number, string> {
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const numTables = dv.getUint16(4);
  let off = -1;
  for (let i = 0; i < numTables; i++) {
    const r = 12 + 16 * i;
    if (String.fromCharCode(bytes[r], bytes[r + 1], bytes[r + 2], bytes[r + 3]) === "name") { off = dv.getUint32(r + 8); break; }
  }
  if (off < 0) throw new Error("the font has no name table");
  const count = dv.getUint16(off + 2), strings = off + dv.getUint16(off + 4);
  const out = new Map<number, string>(), fromWindows = new Set<number>();
  for (let i = 0; i < count; i++) {
    const r = off + 6 + 12 * i;
    const platform = dv.getUint16(r), encoding = dv.getUint16(r + 2), lang = dv.getUint16(r + 4), id = dv.getUint16(r + 6);
    const len = dv.getUint16(r + 8), at = strings + dv.getUint16(r + 10);
    const windows = platform === 3 && (encoding === 1 || encoding === 10) && lang === 0x409;
    if (!windows && !(platform === 0)) continue;
    if (fromWindows.has(id)) continue;
    let s = "";
    for (let k = 0; k + 1 < len; k += 2) s += String.fromCharCode(dv.getUint16(at + k));
    out.set(id, s);
    if (windows) fromWindows.add(id);
  }
  return out;
}

const OFL_NAME = /SIL Open Font License, Version 1\.1/;
const OFL_TEXT = "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007";
const OFL_END = "OTHER DEALINGS IN THE FONT SOFTWARE";

/** The licence file to publish beside the font `file`: the font's own notice (name IDs 4, 5, 0, 13, 14), then the licence
 *  text, unless the notice is the whole licence (then `licenceText` may be null). Throws if the name table does not name
 *  the OFL 1.1 or has no copyright, or neither the notice nor the text is the OFL 1.1. */
export function fontLicence(names: Map<number, string>, licenceText: string | null, source: string, file = "hb-madina.otf"): string {
  const notice = names.get(13) ?? "";
  if (!OFL_NAME.test(notice)) throw new Error(`the font's name table (ID 13) does not name the SIL Open Font License 1.1: ${JSON.stringify(notice)}`);
  if (!names.get(0)) throw new Error("the font's name table has no copyright notice (ID 0)");
  const whole = notice.includes(OFL_TEXT) && notice.includes(OFL_END);
  if (!whole && !licenceText?.includes(OFL_TEXT)) throw new Error(`the licence text is not the SIL Open Font License 1.1 (no "${OFL_TEXT}")`);
  return [
    `${names.get(4) ?? names.get(1) ?? "the font"} (${names.get(5) ?? "no version"}), published here as ${file}`,
    `Source: ${source}`,
    "",
    "The font's own notice (its OpenType name table):",
    `  ${names.get(0)}`,
    `  ${notice}`,
    ...(names.get(14) ? [`  ${names.get(14)}`] : []),
    ...(whole ? [] : ["", "The licence text, as the font project ships it:", "", licenceText!.trimEnd()]),
    "",
  ].join("\n");
}
