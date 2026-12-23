/**
 * The app's icon and splash: the font's own āyah-end ornament (U+06DD of hb-madina.otf, SIL OFL 1.1), cream on deep
 * green, drawn by the repo's shaper. No text, no number.
 *
 *   node scripts/icons.ts [--sheet FILE.png]
 *
 * writes, all tracked in git (so no build has to make them again, and CI needs no sources/ for them):
 *   web/icons/                  icon.svg, icon-192.png, icon-512.png, icon-maskable-512.png, apple-touch-icon.png
 *                               (manifest.webmanifest beside them is written by hand; assets.mjs copies all into public/)
 *   mobile/resources/android/   res/: the launcher icons and the splash's ornament (mobile/scripts/lib/resources.mjs puts
 *                               them, and the XML tracked beside them, into the generated project)
 *   mobile/resources/ios/       AppIcon-1024.png, splash-2732.png
 * `--sheet` also writes a contact sheet (the icons at 48, 96 and 192 px, the maskable one under its circle) to look at.
 * PNGs through rsvg-convert, else pymupdf in .venv (as scripts/render.ts --png).
 */
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parseArgs } from "node:util";
import { crc32, deflateSync, inflateSync } from "node:zlib";
import { loadShaper, REPO } from "./node.ts";

export const PALETTE = { ground: "#F7F1E1", paper: "#FBF7EC", green: "#1F5B45", ink: "#2A2118", gold: "#B08D3C" } as const;
export const ORNAMENT = 0x06dd;
/** Font units added around the ornament's strokes, so that they hold at 48 px. */
const BOLD = 24;

/** The ornament's outline (font units, y up) and its box. */
export interface Ornament { d: string; box: readonly [number, number, number, number] }
export async function ornament(): Promise<Ornament> {
  const s = await loadShaper();
  const g = s.glyphOf(ORNAMENT);
  if (g === undefined) throw new Error("the font has no U+06DD");
  return { d: s.glyphPath(g), box: s.inkBounds(g) };
}

export interface Art {
  size: number;
  /** The ornament's height as a part of the canvas. */
  height: number;
  fill: string;
  /** The background colour, or null for none; `radius` rounds its corners (a part of the canvas). */
  back: string | null;
  radius?: number;
  /** Cut to a circle (Android's round legacy icon). */
  round?: boolean;
}

export function svg(o: Ornament, a: Art): string {
  const [x0, y0, x1, y1] = o.box, S = a.size;
  const k = (a.height * S) / (y1 - y0);
  const tx = S / 2 - (k * (x0 + x1)) / 2, ty = S / 2 + (k * (y0 + y1)) / 2;
  const n = (v: number) => +v.toFixed(4);
  const back = !a.back ? "" : a.round ? `<circle cx="${S / 2}" cy="${S / 2}" r="${S / 2}" fill="${a.back}"/>`
    : `<rect width="${S}" height="${S}" rx="${n(S * (a.radius ?? 0))}" fill="${a.back}"/>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${S}" height="${S}" viewBox="0 0 ${S} ${S}">${back}` +
    `<path transform="matrix(${n(k)} 0 0 ${n(-k)} ${n(tx)} ${n(ty)})" d="${o.d}" fill="${a.fill}" stroke="${a.fill}" stroke-width="${BOLD}" stroke-linejoin="round"/></svg>\n`;
}

const onGreen = { fill: PALETTE.ground, back: PALETTE.green };
/** The web icons. `opaque`: written without an alpha channel. */
export const WEB_ICONS = {
  "icon-192.png": { size: 192, height: 0.8, radius: 0.2, ...onGreen },
  "icon-512.png": { size: 512, height: 0.8, radius: 0.2, ...onGreen },
  // maskable: the platform cuts to its own shape; everything stays within a circle of 40% of the side
  "icon-maskable-512.png": { size: 512, height: 0.7, ...onGreen, opaque: true },
  "apple-touch-icon.png": { size: 180, height: 0.76, ...onGreen, opaque: true },
} satisfies Record<string, Art & { opaque?: boolean }>;
/** Android's densities: dp → px. */
export const DENSITIES = { mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 } as const;
/** The native art, by path under mobile/resources/. */
export function mobileIcons(): Record<string, Art & { opaque?: boolean }> {
  const out: Record<string, Art & { opaque?: boolean }> = {};
  for (const [d, k] of Object.entries(DENSITIES)) {
    const m = `android/res/mipmap-${d}`;
    out[`${m}/ic_launcher.png`] = { size: 48 * k, height: 0.76, radius: 0.12, ...onGreen };
    out[`${m}/ic_launcher_round.png`] = { size: 48 * k, height: 0.72, round: true, ...onGreen };
    // the adaptive icon's layer: 108 dp, of which a circle of 66 dp is safe; the colour behind it is a resource
    out[`${m}/ic_launcher_foreground.png`] = { size: 108 * k, height: 0.56, fill: PALETTE.ground, back: null };
  }
  // Android 12's splash icon: a 288 dp canvas, of which a circle of 192 dp shows; green on the splash's ground
  out["android/res/drawable-nodpi/splash_icon.png"] = { size: 960, height: 0.58, fill: PALETTE.green, back: null };
  out["ios/AppIcon-1024.png"] = { size: 1024, height: 0.76, ...onGreen, opaque: true };
  // the launch screen scales this square to fill the screen: the ornament is about 110 pt wide on a phone
  out["ios/splash-2732.png"] = { size: 2732, height: 0.18, fill: PALETTE.green, back: PALETTE.ground, opaque: true };
  return out;
}

// --- PNG -------------------------------------------------------------------------------------------------

export interface Pixels { width: number; height: number; channels: 3 | 4; data: Uint8Array }

/** An 8-bit RGB or RGBA PNG, not interlaced (what rsvg-convert, pymupdf and `encodePng` write). */
export function decodePng(bytes: Uint8Array): Pixels {
  const b = Buffer.from(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (b.length < 33 || b.readUInt32BE(0) !== 0x89504e47) throw new Error("not a PNG");
  const width = b.readUInt32BE(16), height = b.readUInt32BE(20), depth = b[24], colour = b[25], interlace = b[28];
  if (depth !== 8 || (colour !== 2 && colour !== 6) || interlace) throw new Error(`PNG depth ${depth}, colour type ${colour}, interlace ${interlace}: not read here`);
  const channels = colour === 6 ? 4 : 3;
  const idat: Buffer[] = [];
  for (let at = 8; at + 8 <= b.length; at += 12 + b.readUInt32BE(at))
    if (b.toString("latin1", at + 4, at + 8) === "IDAT") idat.push(b.subarray(at + 8, at + 8 + b.readUInt32BE(at)));
  const raw = inflateSync(Buffer.concat(idat)), line = width * channels;
  const data = new Uint8Array(line * height);
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (line + 1)], from = y * (line + 1) + 1, to = y * line;
    for (let x = 0; x < line; x++) {
      const a = x >= channels ? data[to + x - channels] : 0;
      const up = y ? data[to - line + x] : 0;
      const c = y && x >= channels ? data[to - line + x - channels] : 0;
      let p = 0;
      if (filter === 1) p = a;
      else if (filter === 2) p = up;
      else if (filter === 3) p = (a + up) >> 1;
      else if (filter === 4) {
        const q = a + up - c, pa = Math.abs(q - a), pb = Math.abs(q - up), pc = Math.abs(q - c);
        p = pa <= pb && pa <= pc ? a : pb <= pc ? up : c;
      }
      data[to + x] = (raw[from + x] + p) & 255;
    }
  }
  return { width, height, channels, data };
}

export function encodePng(p: Pixels): Buffer {
  const line = p.width * p.channels;
  const raw = Buffer.alloc((line + 1) * p.height);
  for (let y = 0; y < p.height; y++) {
    raw[y * (line + 1)] = 2;   // "up": flat colour becomes runs of zero
    for (let x = 0; x < line; x++) raw[y * (line + 1) + 1 + x] = (p.data[y * line + x] - (y ? p.data[(y - 1) * line + x] : 0)) & 255;
  }
  const chunk = (type: string, body: Buffer) => {
    const out = Buffer.alloc(12 + body.length);
    out.writeUInt32BE(body.length, 0);
    out.write(type, 4, "latin1");
    body.copy(out, 8);
    out.writeUInt32BE(crc32(out.subarray(4, 8 + body.length)), 8 + body.length);
    return out;
  };
  const head = Buffer.alloc(13);
  head.writeUInt32BE(p.width, 0);
  head.writeUInt32BE(p.height, 4);
  head[8] = 8;
  head[9] = p.channels === 4 ? 6 : 2;
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 13, 10, 26, 10]), chunk("IHDR", head), chunk("IDAT", deflateSync(raw, { level: 9 })), chunk("IEND", Buffer.alloc(0))]);
}

/** RGBA → RGB, for art with no transparent pixel (the App Store refuses an icon with an alpha channel). */
export function opaque(p: Pixels): Pixels {
  if (p.channels === 3) return p;
  const data = new Uint8Array(p.width * p.height * 3);
  for (let i = 0; i < p.width * p.height; i++) {
    if (p.data[i * 4 + 3] !== 255) throw new Error("an opaque icon has a transparent pixel");
    data.set(p.data.subarray(i * 4, i * 4 + 3), i * 3);
  }
  return { ...p, channels: 3, data };
}

/** How many pixels outside the circle of radius `r` × side (from the centre) are not the background's colour. A
 *  maskable icon must have none outside 0.4. */
export function outsideCircle(p: Pixels, r: number, back: string): number {
  const rgb = [1, 3, 5].map((i) => parseInt(back.slice(i, i + 2), 16));
  const cx = p.width / 2, cy = p.height / 2, rr = (r * p.width) ** 2;
  let n = 0;
  for (let y = 0; y < p.height; y++) for (let x = 0; x < p.width; x++) {
    if ((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= rr) continue;
    const i = (y * p.width + x) * p.channels;
    if (rgb.some((v, k) => Math.abs(p.data[i + k] - v) > 3) || (p.channels === 4 && p.data[i + 3] < 252)) n++;
  }
  return n;
}

// --- writing ----------------------------------------------------------------------------------------------

function rasterise(svgText: string, png: string): void {
  const dir = mkdtempSync(join(tmpdir(), "al-mushaf-icons-"));
  const src = join(dir, "in.svg");
  writeFileSync(src, svgText);
  try {
    let rsvg = true;
    try { execFileSync("rsvg-convert", ["--version"], { stdio: "ignore" }); } catch { rsvg = false; }
    if (rsvg) execFileSync("rsvg-convert", ["-o", png, src]);
    else {
      const py = join(REPO, ".venv/bin/python");
      if (!existsSync(py)) throw new Error(`icons need rsvg-convert, or pymupdf in ${py}`);
      execFileSync(py, ["-I", "-c", "import sys, pymupdf; pymupdf.open(sys.argv[1])[0].get_pixmap(alpha=True).save(sys.argv[2])", src, png]);
    }
  } finally { rmSync(dir, { recursive: true, force: true }); }
}

function write(o: Ornament, root: string, art: Record<string, Art & { opaque?: boolean }>): string[] {
  return Object.entries(art).map(([name, a]) => {
    const file = join(root, name);
    mkdirSync(dirname(file), { recursive: true });
    rasterise(svg(o, a), file);
    if (a.opaque) writeFileSync(file, encodePng(opaque(decodePng(readFileSync(file)))));
    return file;
  });
}

/** A sheet to judge by eye: each icon at the sizes a phone shows it, on the ground colour. */
function sheet(o: Ornament, out: string): void {
  const sizes = [48, 96, 192];
  const rows: [string, Art][] = [["any", WEB_ICONS["icon-512.png"]], ["apple", WEB_ICONS["apple-touch-icon.png"]], ["maskable", WEB_ICONS["icon-maskable-512.png"]], ["circle", { ...WEB_ICONS["icon-maskable-512.png"], round: true }]];
  const inner = (a: Art, size: number) => svg(o, { ...a, size }).replace(/^<svg [^>]*>/, "").replace(/<\/svg>\n$/, "");
  let y = 20, body = "";
  for (const [name, a] of rows) {
    let x = 20;
    for (const s of sizes) { body += `<g transform="translate(${x} ${y})">${inner(a, s)}</g>`; x += s + 24; }
    // the maskable icon's safe circle, to see that nothing crosses it
    if (name === "maskable") body += `<g transform="translate(${x} ${y})">${inner(a, 192)}<circle cx="96" cy="96" r="${0.4 * 192}" fill="none" stroke="#e00"/></g>`;
    y += 192 + 24;
  }
  rasterise(`<svg xmlns="http://www.w3.org/2000/svg" width="660" height="${y}" viewBox="0 0 660 ${y}"><rect width="660" height="${y}" fill="${PALETTE.ground}"/>${body}</svg>`, out);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const { values } = parseArgs({ options: { sheet: { type: "string" } } });
  const web = fileURLToPath(new URL("../icons/", import.meta.url));
  const mobile = fileURLToPath(new URL("../../mobile/resources/", import.meta.url));
  const o = await ornament();
  mkdirSync(web, { recursive: true });
  writeFileSync(join(web, "icon.svg"), svg(o, WEB_ICONS["icon-512.png"]));
  const made = [...write(o, web, WEB_ICONS), ...write(o, mobile, mobileIcons())];
  if (values.sheet) sheet(o, values.sheet);
  console.log(`icons: icon.svg + ${made.length} PNGs → web/icons/, mobile/resources/${values.sheet ? `; sheet ${values.sheet}` : ""}`);
}
