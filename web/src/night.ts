/**
 * The page at night: the same page in light ink on a dark ground. Every colour of the style is turned over by its
 * lightness, its hue kept (OKLCH), so a rule keeps its colour's name (a green stays green) and a colour added to
 * SLICE_STYLE has its night form at once. test/night.test.ts holds each to a readable contrast on its ground.
 */
import type { Style } from "./style.ts";

/** The ground of the page by day and by night (tokens.css `--page`). */
export const PAPER = { day: "#ffffff", night: "#171614" } as const;

type V3 = [number, number, number];
const lin = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const gam = (c: number) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);
const rgb = (hex: string): V3 => [1, 3, 5].map((i) => lin(parseInt(hex.slice(i, i + 2), 16) / 255)) as V3;

/** Relative luminance contrast of two colours (WCAG 2). */
export function contrast(a: string, b: string): number {
  const lum = (h: string) => { const [r, g, bl] = rgb(h); return 0.2126 * r + 0.7152 * g + 0.0722 * bl; };
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
}

/** sRGB → OKLCH (Björn Ottosson's OKLab), [lightness 0-1, chroma, hue in radians]. */
export function oklch(hex: string): V3 {
  const [r, g, b] = rgb(hex);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const A = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, B = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, Math.hypot(A, B), Math.atan2(B, A)];
}
/** OKLCH → sRGB hex; a colour the screen has not is made paler until it has it. */
export function hexOf([L, C0, h]: V3): string {
  for (let C = C0; ; C -= 0.004) {
    const a = Math.max(0, C) * Math.cos(h), b = Math.max(0, C) * Math.sin(h);
    const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3, m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3, s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
    const out = [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
    if (C > 0 && out.some((x) => x < -1e-4 || x > 1.0001)) continue;
    return "#" + out.map((x) => Math.round(255 * gam(Math.min(1, Math.max(0, x)))).toString(16).padStart(2, "0")).join("");
  }
}

/** A mark's colour at night: its hue, light enough for the dark ground (the lighter of two stays the lighter), and a little
 *  paler, as a full colour glows on black. */
export function nightMark(hex: string): string {
  const [L, C, h] = oklch(hex);
  return hexOf([0.7 + 0.14 * Math.min(1, Math.max(0, (L - 0.35) / 0.45)), C * 0.85, h]);
}

/** The night form of a style: ink and rules light on the night's ground, the header's lines in the ink. */
export function nightStyle(day: Style): Style {
  const all = (c: string | Readonly<Record<string, string>>) =>
    (typeof c === "string" ? nightMark(c) : Object.fromEntries(Object.entries(c).map(([k, v]) => [k, nightMark(v)])));
  return {
    ...day,
    ink: "#e9e6df", missing: "#857f78",
    farsh: nightMark(day.farsh), fallback: nightMark(day.fallback), wajhFallback: nightMark(day.wajhFallback),
    colours: day.colours.map(([p, c]) => [p, all(c)] as const),
    lineNumbers: day.lineNumbers && { ...day.lineNumbers, colour: "#857f78" },
    header: { ...day.header, rule: "#e9e6df", ground: PAPER.night, panel: PAPER.night },
    ruku: { ...day.ruku, colour: "#e9e6df" },
  };
}
