/** The size of the pages shown, and the ?dev canvas painter. */
import type { Shaper } from "../shape.ts";
import type { DrawList } from "../layout.ts";
import { defaultWidth } from "../screen.ts";
import { toCanvas } from "../paint.ts";
import { pageEm, SIZE, clampSize, type FreeText } from "../free.ts";
import { t } from "../i18n.ts";
import type { makeTurner } from "../turner.ts";
import { main, phone, $, pageIn } from "./dom.ts";
import type { Section, Reading, Zoom } from "./types.ts";
import { state } from "./state.ts";
import { settings, layout } from "./book.ts";
import { column, fitMargin } from "./sheet.ts";
import { frameNow, followArea } from "./freetext.ts";

/** What this asks of the rest of the reader. */
export interface ZoomDeps {
  changeLayout: (id: string) => Promise<void>;
  draw: () => Promise<void>;
  noteDrawn: () => void;
  paint: (turning?: boolean, come?: string, ahead?: Section[] | undefined) => void;
  prepareAround: () => void;
  saveState: (page: number) => void;
  scrolling: () => boolean;
  setText: (to: Partial<FreeText>) => void;
  shown: () => Reading[];
  syncBack: () => void;
  turner: ReturnType<typeof makeTurner>;
}
let changeLayout: ZoomDeps["changeLayout"];
let draw: ZoomDeps["draw"];
let noteDrawn: ZoomDeps["noteDrawn"];
let paint: ZoomDeps["paint"];
let prepareAround: ZoomDeps["prepareAround"];
let saveState: ZoomDeps["saveState"];
let scrolling: ZoomDeps["scrolling"];
let setText: ZoomDeps["setText"];
let shown: ZoomDeps["shown"];
let syncBack: ZoomDeps["syncBack"];
let turner: ZoomDeps["turner"];

/** A canvas page (the ?dev Painter): its draw list and highlight boxes, and the CSS width it was last drawn for. */
type Rect = { x: number; y: number; w: number; h: number; fill: string; stroke: string; dash?: boolean };
export const canvasJobs = new WeakMap<HTMLElement, { dl: DrawList; shaper: Shaper; rects: Rect[]; w: number }>();
export function paintCanvas(surface: HTMLElement, cssW: number) {
  const job = canvasJobs.get(surface), c = surface.querySelector("canvas");
  if (!job || !c || job.w === cssW) return;
  job.w = cssW;
  const { dl, rects } = job;
  const k = (cssW * (devicePixelRatio || 1)) / dl.width;
  c.width = Math.ceil(dl.width * k);
  c.height = Math.ceil(dl.height * k);
  const ctx = c.getContext("2d")!;
  ctx.scale(k, k);
  ctx.translate(-dl.x0, 0);
  for (const q of rects) {
    ctx.beginPath(); ctx.roundRect(q.x, q.y, q.w, q.h, 6);
    if (q.fill !== "none") { ctx.fillStyle = q.fill; ctx.fill(); }
    if (q.stroke !== "none") { ctx.strokeStyle = q.stroke; ctx.lineWidth = 2; ctx.setLineDash(q.dash ? [8, 6] : []); ctx.stroke(); ctx.setLineDash([]); }
  }
  toCanvas(ctx, dl, job.shaper, null);
}

/** The page sizes, CSS px of a page's width: Fit width stops at FIT_WIDTH_MAX (a longer line is hard to follow), the
 *  steps at ZOOM_MAX; the width a page opens at is src/screen.ts `defaultWidth`. */
const FIT_WIDTH_MAX = 900, ZOOM_MAX = 1400;
/** The steps of − and +, as times the fitted page's width: about 12% apart, rounded to 5%. */
const ZOOM_STEPS = Array.from({ length: 24 }, (_, k) => Math.round(1.12 ** k * 20) / 20);

/** What one of `n` pages side by side can take of the reading area, CSS px. */
export function area(n: number): { W: number; H: number } {
  const cs = getComputedStyle(main);
  return {
    W: (main.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - (parseFloat(cs.columnGap) || 0) * (n - 1)) / n,
    H: main.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom),
  };
}

/** F2, and the page size: each page is first fitted whole into the reading area (two pages share its width; the
 *  running head, the folio and a caption are taken from the height first), then sized by the zoom: the fitted size,
 *  Fit width, a step, or the screen's default. A page larger than the area scrolls inside it. Free text is as it was laid out. */
export function sizePages(secs: HTMLElement[]) {
  if (settings.free) {
    const { column: w, high, rows: n } = frameNow();
    for (const sec of secs) {
      const sf = sec.querySelector<HTMLElement>(".surface")!, frame = sf.offsetWidth - sf.clientWidth;
      sec.style.setProperty("--pw", `${w}px`);
      sf.style.width = `${w}px`;
      if (n) sf.style.height = `${high + frame}px`;   // (the last screen may have fewer lines)
      paintCanvas(sf, w - frame);
    }
    if (n) state.lastBox = { w, h: high };
    return { w0: w, w, max: w, def: w };
  }
  const { W, H } = area(secs.length);
  let got = state.sizes;
  for (const sec of secs) {
    const sf = sec.querySelector<HTMLElement>(".surface")!;
    const pw = +sec.dataset.w!, ph = +sec.dataset.h!;
    const frame = sf.offsetWidth - sf.clientWidth;   // the surface's border
    // the running head and folio scale with the page: measured at the fitted size (two passes; the second settles it)
    let w0 = 0;
    for (let i = 0; i < 2; i++) {
      const extra = sec.offsetHeight - sf.offsetHeight + frame;
      w0 = Math.max(120, Math.floor(pw * Math.min((W - frame) / pw, (H - extra) / ph) + frame));
      sec.style.setProperty("--pw", `${w0}px`);
    }
    const def = defaultWidth(w0, W, H, { scrolls: scrolling(), column: column(), phone: phone() });
    const max = Math.max(w0, ZOOM_MAX);
    const w = !state.zoom ? def : state.zoom.mode === "page" ? w0 : state.zoom.mode === "width" ? Math.max(w0, Math.floor(Math.min(W, FIT_WIDTH_MAX)))
      : Math.min(max, Math.max(w0, Math.round(w0 * state.zoom.f)));
    sec.style.setProperty("--pw", `${w}px`);
    sf.style.width = `${w}px`;
    paintCanvas(sf, w - frame);
    state.lastBox = { w, h: Math.floor((w - frame) * ph / pw + frame) };
    got = { w0, w, max, def };
  }
  return got;
}
/** The pages on screen at their size. `keep`: the point of the page at the centre of the view, kept there. */
export function fitPages(keep: { x: number | null; y: number | null } | null = null) {
  if (scrolling()) return;
  const secs = [...main.querySelectorAll<HTMLElement>(".page:not(.placeholder)")];
  if (!secs.length) return;
  state.sizes = sizePages(secs);
  // the browser pans a page larger than the area; a sideways swipe turns the page only while nothing scrolls sideways
  main.dataset.over = main.scrollWidth > main.clientWidth + 1 ? "x" : main.scrollHeight > main.clientHeight + 1 ? "y" : "";
  if (keep) {
    main.scrollLeft = keep.x !== null ? keep.x * main.scrollWidth - main.clientWidth / 2 : secs.length === 1 ? main.scrollWidth : 0;
    main.scrollTop = keep.y !== null ? keep.y * main.scrollHeight - main.clientHeight / 2 : 0;
  }
  showZoom();
}
/** The point of the pages at the centre of the reading area, as fractions of the scrolled size; per axis, null where
 *  nothing scrolled that way (the whole page was in view: a larger page then starts at its top and right edge). */
export const viewCentre = () => ({
  x: main.scrollWidth > main.clientWidth + 1 ? (main.scrollLeft + main.clientWidth / 2) / main.scrollWidth : null,
  y: main.scrollHeight > main.clientHeight + 1 ? (main.scrollTop + main.clientHeight / 2) / main.scrollHeight : null,
});

/** The size as the controls say it: Fit page, Fit width, or a percentage of the fitted page. */
function zoomLabel(): string {
  const { w0, w } = state.sizes;
  if (settings.free) { const { column, size } = frameNow(); return t("Text {0}%", Math.round(size / pageEm(column) * 100)); }
  if (state.zoom?.mode === "width") return t("Fit width");
  if (!w0 || w <= w0) return t("Fit page");
  return t("{0}%", Math.round((w / w0) * 100));
}
export function showZoom() {
  const { w0, w, max, def } = state.sizes;
  const label = zoomLabel();
  for (const el of document.querySelectorAll(".zl")) el.textContent = label;
  const size = settings.free ? frameNow().size : 0;
  for (const b of document.querySelectorAll<HTMLButtonElement>(".zstep")) b.disabled = size ? size === (+b.dataset.step! < 0 ? SIZE.min : SIZE.max) : +b.dataset.step! < 0 ? w <= w0 : w >= max;
  const mode = state.zoom ? (state.zoom.mode === "scale" ? "" : state.zoom.mode) : def > w0 ? "default" : "page";
  for (const b of document.querySelectorAll<HTMLElement>(".zfit [data-zoom]")) b.setAttribute("aria-pressed", String(b.dataset.zoom === mode));
  // (where the default is the whole page, Fit page says it)
  document.querySelector<HTMLElement>(".zfit [data-zoom=default]")!.hidden = def <= w0;
  $("zoom-default-sub").textContent = def > w0 ? t("{0}%", Math.round((def / w0) * 100)) : "";
  $("zoom-sub").textContent = scrolling() && state.zoom?.mode !== "width" ? t("The width of the pages") : state.zoom?.mode === "width" ? t("As wide as the screen allows") : w > w0 ? t("Larger than the screen: scroll to read") : t("The whole page in view");
}
/** A new page size: the point at the centre of the view stays there; kept on this device (not in the link). In free text a page's size
 *  means the page itself again. */
export function setZoom(z: Zoom | null) {
  turner.cancel();
  state.zoom = z;
  if (settings.free) { void changeLayout(layout.id); return; }
  if (scrolling()) { void draw(); return; }
  fitPages(viewCentre());
  saveState(+pageIn.value);
  noteDrawn();
  prepareAround();
}
/** − and +: the next step down or up from the size shown; down to the fitted page, up to ZOOM_MAX. */
export function zoomStep(d: 1 | -1) {
  if (settings.free) { const { size } = frameNow(); setText({ size: clampSize(d > 0 ? size * SIZE.step : size / SIZE.step) }); return; }
  const { w0, w, max } = state.sizes;
  if (!w0) return;
  const f = w / w0;
  if (d > 0) {
    if (w >= max) return;
    const n = ZOOM_STEPS.find((x) => x > f * 1.02) ?? max / w0;
    setZoom({ mode: "scale", f: Math.min(n, max / w0) });
  } else {
    const n = [...ZOOM_STEPS].reverse().find((x) => x < f / 1.02) ?? 1;
    setZoom(n <= 1 ? { mode: "page" } : { mode: "scale", f: n });
  }
}

/** Takes what the section asks for. */
export function initZoom(deps: ZoomDeps) {
  ({ changeLayout, draw, noteDrawn, paint, prepareAround, saveState, scrolling, setText, shown, syncBack, turner } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountZoom() {
  state.sizes = { w0: 0, w: 0, max: 0, def: 0 };
  for (const b of document.querySelectorAll<HTMLButtonElement>(".zstep")) b.addEventListener("click", () => zoomStep(+b.dataset.step! as 1 | -1));
  for (const b of document.querySelectorAll<HTMLButtonElement>("[data-zoom]")) b.addEventListener("click", () => {
    const z = b.dataset.zoom;
    setZoom(z === "page" ? { mode: "page" } : z === "width" ? { mode: "width" } : null);
  });
  // crossing the phone's width while comparing changes how many pages are shown
  new ResizeObserver(() => { turner.finish(); turner.cancel(); if (scrolling() || settings.free) { /* followArea */ } else if (state.current.length > 1 && state.shownTwo !== (shown().length > 1)) paint(); else fitPages(viewCentre()); followArea(); syncBack(); fitMargin(); }).observe(main);
}
