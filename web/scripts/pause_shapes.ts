/**
 * Writes src/pause_shapes.ts: the outlines of the Indo-Pak muṣḥafs' pause signs, taken from the IndoPak script's font, so that
 * they are drawn beside either script without that font (2.6 MB). test/pause_signs.test.ts holds the file to the font.
 *
 *   node scripts/pause_shapes.ts
 */
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { PAUSE_SIGN_NAMES } from "../src/pause_shapes.ts";
import type { Shaper } from "../src/shape.ts";
import { loadIndopak, REPO } from "./node.ts";

/** Each sign's outline in the font, to a whole unit. */
export function shapesOf(font: Shaper): Record<string, string> {
  return Object.fromEntries(Object.entries(PAUSE_SIGN_NAMES).map(([name, cp]) => {
    const g = font.glyphOf(cp);
    if (g === undefined) throw new Error(`the font has no ${name}`);
    return [name, font.glyphCommands(g).map((c) => c.type + c.values.map((v) => Math.round(v)).join(" ")).join("")];
  }));
}

export function fileText(shapes: Record<string, string>): string {
  const signs = Object.entries(PAUSE_SIGN_NAMES).map(([n, cp]) => `  ${n}: 0x${cp.toString(16).padStart(4, "0")},`).join("\n");
  return `/**
 * The pause signs of the Indo-Pak muṣḥafs: their code points by the names data/layout/pause_indopak13.json gives them, and their
 * outlines (font units, y up). The outlines are those of DigitalKhatt's IndoPak font (indopak.otf, tools/sources.tsv), a part
 * of it under its own licence, the SIL Open Font License 1.1 (indopak.otf.LICENSE.txt beside the font on the site).
 * Written by scripts/pause_shapes.ts, not by hand.
 */
export const PAUSE_SIGN_NAMES = {
${signs}
} as const;
export type PauseSignName = keyof typeof PAUSE_SIGN_NAMES;

export const PAUSE_SHAPES: Readonly<Record<PauseSignName, string>> = {
${Object.entries(shapes).map(([n, d]) => `  ${n}: ${JSON.stringify(d)},`).join("\n")}
};
`;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const file = join(REPO, "web/src/pause_shapes.ts"), text = fileText(shapesOf(await loadIndopak()));
  writeFileSync(file, text);
  console.log(`${file}: ${text.length} bytes`);
}
