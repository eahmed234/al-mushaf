/**
 * Writes src/margin_words.ts: the outlines of the quarters' words of the margin (src/juzquarters.ts) in Amiri Bold, the bold
 * of the plain naskh of the sūrah names (tokens.css `--poem`). The page is drawn from outlines, so it needs no second font.
 *
 * The font is read from Amiri-Bold.ttf of the Amiri 1.002 release (SIL Open Font License 1.1), which is not in this
 * repository (src/fonts/amiri.woff2 is the regular alone): give its path, or have it where a user's fonts are. Another file
 * is refused by its sha256. test/juzquarters.test.ts holds the outlines to it where it is there.
 *
 *   node scripts/margin_words.ts [path/to/Amiri-Bold.ttf]
 */
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { PARTS } from "../src/juzquarters.ts";
import { Shaper } from "../src/shape.ts";
import { REPO } from "./node.ts";

export const AMIRI_BOLD = {
  path: join(homedir(), ".local/share/fonts/arabic-ofl/amiri/Amiri-Bold.ttf"),
  sha256: "cfccb794268e7d573d857e6d6a67f89cf8a053e8ffd85dfa0c8ec1bb36fc4827",
};

/** The words the margin writes (a juzʾ's own is not written there), as the data has them, each with its outline in the font
 *  at `path` (path data, font units): shaped with no letter drawn out, and الثلٰثة without its dagger alif, which Amiri sets
 *  high over the lām (the word itself, and the running head, keep it). */
export async function marginOutlines(path: string): Promise<Record<string, string>> {
  const bytes = readFileSync(path), sha = createHash("sha256").update(bytes).digest("hex");
  if (sha !== AMIRI_BOLD.sha256) throw new Error(`${path} is not Amiri Bold 1.002 (sha256 ${sha})`);
  const font = await Shaper.load(bytes, { file: "Amiri-Bold.ttf", map: {} });
  if (font.upem !== 1000) throw new Error(`Amiri has ${font.upem} units to the em, not 1000`);
  const { words } = JSON.parse(readFileSync(join(REPO, "data/layout/juz_quarters_indopak13.json"), "utf8")) as { words: Record<string, string> };
  return Object.fromEntries(PARTS.slice(1).map((part) => {
    let x = 0, d = "";
    for (const g of font.shapeWord(words[part].replace("\u0670", "")).glyphs) {
      for (const c of font.glyphCommands(g.g)) d += c.type + c.values.map((v, i) => Math.round(v + (i % 2 ? g.dy : x + g.dx))).join(" ");
      x += g.ax;
    }
    return [words[part], d];
  }));
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const path = process.argv[2] ?? AMIRI_BOLD.path;
  if (!existsSync(path)) throw new Error(`no ${path}: Amiri-Bold.ttf of the Amiri 1.002 release`);
  const shapes = Object.entries(await marginOutlines(path)).map(([word, d]) => `  ${JSON.stringify(word)}: ${JSON.stringify(d)},`);
  const text = `/**
 * The quarters' words of the margin (src/juzquarters.ts) in Amiri Bold, a plain naskh: their outlines (font units, 1000 to
 * the em, y up). A part of the font under its own licence, the SIL Open Font License 1.1 (amiri.woff2.LICENSE.txt on the
 * site: the family's). Written by scripts/margin_words.ts from Amiri-Bold.ttf of Amiri 1.002, sha256
 * ${AMIRI_BOLD.sha256}, not by hand.
 */
export const MARGIN_WORDS: Readonly<Record<string, string>> = {
${shapes.join("\n")}
};
`;
  writeFileSync(join(REPO, "web/src/margin_words.ts"), text);
  console.log(`web/src/margin_words.ts: ${text.length} bytes`);
}
