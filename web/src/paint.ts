/**
 * Layer 3: painting. Draw list → SVG string, or draw list → a Canvas 2D context. The only layer that knows a drawing
 * surface; it gets glyph outlines from a `GlyphSource` (the shaper), by glyph id.
 */
import type { DrawList } from "./layout.ts";
import type { GlyphSource } from "./shape.ts";

const n = (v: number) => +v.toFixed(2);
const k = (v: number) => +v.toPrecision(6);
/** Half the height and the width of the clip box of a glyph's join (`DrawGlyph.join`), px: larger than any glyph. */
const JOIN_CLIP = 1000;
/** The join's half overlaps the glyph's own half by this much, px. */
const JOIN_OVERLAP = 0.4;
const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export interface SvgOptions {
  /** Outlines once in <defs> and <use> per glyph (default), or a full <path> per glyph. */
  defs?: boolean;
  background?: string | null;
  /** Extra SVG inserted before the glyphs (a title, say). */
  extra?: string;
}

export function toSVG(dl: DrawList, src: GlyphSource, opt: SvgOptions = {}): string {
  const useDefs = opt.defs ?? true;
  const out: string[] = [];
  const defs = new Map<number, string>();
  let clips = 0;
  const X0 = dl.x0 ?? 0;
  if (opt.background !== null) out.push(`<rect x="${n(X0)}" width="100%" height="100%" fill="${opt.background ?? "#ffffff"}"/>`);
  if (opt.extra) out.push(opt.extra);
  for (const d of dl.decorations) {
    if (d.kind === "rect" && d.under) out.push(`<rect x="${n(d.x)}" y="${n(d.y)}" width="${n(d.w)}" height="${n(d.h)}" fill="${d.colour}"/>`);
  }
  for (const g of dl.glyphs) {
    const d = src.glyphPath(g.g);
    if (!d) continue;
    const tf = `matrix(${k(g.scale * (g.sx ?? 1))} 0 0 ${k(-g.scale)} ${n(g.x)} ${n(g.y)})`;
    const one = (fill: string) => g.path ? `<path transform="${tf}" fill="${fill}" d="${g.path}"/>`
      : useDefs ? `<use xlink:href="#g${g.g}" transform="${tf}" fill="${fill}"/>` : `<path transform="${tf}" fill="${fill}" d="${d}"/>`;
    if (useDefs && !defs.has(g.g)) defs.set(g.g, `<path id="g${g.g}" d="${d}"/>`);
    if (!g.join) out.push(one(g.colour));
    else {
      // two halves: right of join.x in the glyph's colour, left of it (the connector into the next letter) in that
      // letter's (overlapping by JOIN_OVERLAP, so no hairline of the ground shows between them)
      const a = `j${clips++}`, b = `j${clips++}`, x = g.join.x;
      out.push(`<clipPath id="${a}"><rect x="${n(x)}" y="${n(g.y - JOIN_CLIP)}" width="${JOIN_CLIP}" height="${2 * JOIN_CLIP}"/></clipPath>` +
        `<clipPath id="${b}"><rect x="${n(x - JOIN_CLIP)}" y="${n(g.y - JOIN_CLIP)}" width="${n(JOIN_CLIP + JOIN_OVERLAP)}" height="${2 * JOIN_CLIP}"/></clipPath>` +
        `<g clip-path="url(#${a})">${one(g.colour)}</g><g clip-path="url(#${b})">${one(g.join.colour)}</g>`);
    }
  }
  for (const d of dl.decorations) {
    if (d.kind === "rect" && d.under) continue;
    if (d.kind === "bar") {
      // the bar's name as a tooltip (no text is painted under a word)
      out.push(`<line x1="${n(d.x1)}" x2="${n(d.x2)}" y1="${n(d.y)}" y2="${n(d.y)}" stroke="${d.colour}" stroke-width="${d.width}"` +
        (d.dash ? ` stroke-dasharray="${d.dash.join(",")}"` : "") + (d.name ? `><title>${esc(d.name)}</title></line>` : "/>"));
    } else if (d.kind === "label") {
      out.push(`<text x="${n(d.x)}" y="${n(d.y)}" font-family="${d.font}" font-size="${d.size}" fill="${d.colour}"` +
        (d.anchor !== "start" ? ` text-anchor="${d.anchor}"` : "") + `>${esc(d.text)}</text>`);
    } else if (d.kind === "poly") {
      out.push(`<polygon points="${d.points.map(([x, y]) => `${n(x)},${n(y)}`).join(" ")}" fill="${d.fill ?? "none"}"` +
        (d.stroke ? ` stroke="${d.stroke}" stroke-width="${d.width}"` : "") + "/>");
    } else if (d.kind === "rule") {
      out.push(`<line x1="${n(d.x1)}" x2="${n(d.x2)}" y1="${n(d.y)}" y2="${n(d.y)}" stroke="${d.colour}" stroke-width="${n(d.width)}"/>`);
    } else if (d.kind === "frame") {
      out.push(`<rect x="${n(d.x)}" y="${n(d.y)}" width="${n(d.w)}" height="${n(d.h)}" fill="none" stroke="${d.colour}" stroke-width="${d.width}"/>`);
    } else {
      out.push(`<rect x="${n(d.x)}" y="${n(d.y)}" width="${n(d.w)}" height="${n(d.h)}" fill="${d.colour}"/>`);
    }
  }
  const W = Math.ceil(dl.width), H = Math.ceil(dl.height);
  return `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${W}" height="${H}" viewBox="${n(X0)} 0 ${W} ${H}">` +
    (defs.size ? `<defs>${[...defs.values()].join("")}</defs>` : "") + out.join("") + "</svg>";
}

/** The subset of CanvasRenderingContext2D the painter uses. */
type Ctx = Pick<CanvasRenderingContext2D,
  "save" | "restore" | "setTransform" | "transform" | "fill" | "fillStyle" | "fillRect" | "fillText" | "font" | "textAlign" |
  "beginPath" | "moveTo" | "lineTo" | "closePath" | "stroke" | "strokeStyle" | "lineWidth" | "setLineDash" | "strokeRect" | "rect" | "clip">;

const path2d = new WeakMap<GlyphSource, Map<number, Path2D>>();

function glyphPath2D(src: GlyphSource, g: number): Path2D | null {
  let m = path2d.get(src);
  if (!m) path2d.set(src, (m = new Map()));
  let p = m.get(g);
  if (!p) {
    const d = src.glyphPath(g);
    if (!d) return null;
    p = new Path2D(d);
    m.set(g, p);
  }
  return p;
}

/** Paint onto a canvas context whose current transform maps page px to the canvas (multiply by devicePixelRatio
 *  before calling for a sharp page; a page with an outer margin on the left starts at `dl.x0` < 0: translate by
 *  -x0 too). */
export function toCanvas(ctx: Ctx, dl: DrawList, src: GlyphSource, background: string | null = "#ffffff"): void {
  if (background) {
    ctx.fillStyle = background;
    ctx.fillRect(dl.x0 ?? 0, 0, dl.width, dl.height);
  }
  for (const d of dl.decorations) {
    if (d.kind === "rect" && d.under) { ctx.fillStyle = d.colour; ctx.fillRect(d.x, d.y, d.w, d.h); }
  }
  for (const g of dl.glyphs) {
    const p = g.path ? new Path2D(g.path) : glyphPath2D(src, g.g);
    if (!p) continue;
    const halves: [string, number, number][] = g.join
      ? [[g.colour, g.join.x, JOIN_CLIP], [g.join.colour, g.join.x - JOIN_CLIP, JOIN_CLIP + JOIN_OVERLAP]]
      : [[g.colour, NaN, 0]];
    for (const [colour, x, w] of halves) {
      ctx.save();
      if (w) { ctx.beginPath(); ctx.rect(x, g.y - JOIN_CLIP, w, 2 * JOIN_CLIP); ctx.clip(); }
      ctx.transform(g.scale * (g.sx ?? 1), 0, 0, -g.scale, g.x, g.y);
      ctx.fillStyle = colour;
      ctx.fill(p);
      ctx.restore();
    }
  }
  for (const d of dl.decorations) {
    if (d.kind === "rect" && d.under) continue;
    if (d.kind === "bar") {
      ctx.beginPath();
      ctx.strokeStyle = d.colour;
      ctx.lineWidth = d.width;
      ctx.setLineDash(d.dash ? [...d.dash] : []);
      ctx.moveTo(d.x1, d.y);
      ctx.lineTo(d.x2, d.y);
      ctx.stroke();
    } else if (d.kind === "label") {
      ctx.fillStyle = d.colour;
      ctx.font = `${d.size}px ${d.font}`;
      ctx.textAlign = d.anchor === "middle" ? "center" : d.anchor === "end" ? "right" : "left";
      ctx.fillText(d.text, d.x, d.y);
    } else if (d.kind === "poly") {
      ctx.beginPath();
      d.points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
      ctx.closePath();
      if (d.fill) { ctx.fillStyle = d.fill; ctx.fill(); }
      if (d.stroke) { ctx.strokeStyle = d.stroke; ctx.lineWidth = d.width; ctx.setLineDash([]); ctx.stroke(); }
    } else if (d.kind === "rule") {
      ctx.beginPath();
      ctx.strokeStyle = d.colour;
      ctx.lineWidth = d.width;
      ctx.setLineDash([]);
      ctx.moveTo(d.x1, d.y);
      ctx.lineTo(d.x2, d.y);
      ctx.stroke();
    } else if (d.kind === "frame") {
      ctx.strokeStyle = d.colour;
      ctx.lineWidth = d.width;
      ctx.setLineDash([]);
      ctx.strokeRect(d.x, d.y, d.w, d.h);
    } else {
      ctx.fillStyle = d.colour;
      ctx.fillRect(d.x, d.y, d.w, d.h);
    }
  }
  ctx.setLineDash([]);
}
