/** Two fingers, or a wheel with Ctrl, on the pages: the size follows them. */
import { clampSize, pageEm, type FreeText } from "../free.ts";
import { t } from "../i18n.ts";
import type { makeTurner } from "../turner.ts";
import { $, main } from "./dom.ts";
import type { Anchor, Reading, Goal } from "./types.ts";
import { state } from "./state.ts";
import { settings } from "./book.ts";
import { frameNow } from "./freetext.ts";

/** What this asks of the rest of the reader. */
export interface PinchDeps {
  dropGesture: () => void;
  lineAt: (y: number) => Anchor | null;
  scrolling: () => boolean;
  setText: (to: Partial<FreeText>) => void;
  strip: HTMLDivElement;
  turner: ReturnType<typeof makeTurner>;
  wordAt: (x: number, y: number) => { slot: string; r: Reading; } | null;
}
let dropGesture: PinchDeps["dropGesture"];
let lineAt: PinchDeps["lineAt"];
let scrolling: PinchDeps["scrolling"];
let setText: PinchDeps["setText"];
let strip: PinchDeps["strip"];
let turner: PinchDeps["turner"];
let wordAt: PinchDeps["wordAt"];

// --- the size of free text by two fingers, or the wheel with Ctrl (what a trackpad's pinch is to a page) --------------------------

/** The text as it is while its size is being chosen: scaled where it stands; its lines are broken anew once it is let go. */
let pinch: { from: number; f: number; x: number; y: number; at: Goal | null } | null = null;
const tip = $("sizetip");
export function zoomed(f: number, x = 0, y = 0) {
  const b = main.getBoundingClientRect(), box = scrolling() ? strip : main.querySelector<HTMLElement>(".page");
  tip.hidden = f === 1;
  for (const el of [strip, ...main.querySelectorAll<HTMLElement>(":scope > .page")]) el.style.transform = "";
  if (f === 1 || !box) return;
  const o = box.getBoundingClientRect();
  box.style.transformOrigin = `${x - o.left}px ${y - o.top}px`;
  box.style.transform = `scale(${f})`;
  tip.style.top = `${b.top + 12}px`;
}
function pinchFrom(x: number, y: number) {
  turner.cancel();
  dropGesture();
  // held by the word between the fingers
  let at: Goal | null = null;
  if (scrolling()) {
    const top = main.getBoundingClientRect().top, l = lineAt(y - top);
    at = l && { page: l.page, slot: wordAt(x, y)?.slot ?? l.slot, share: l.down / main.clientHeight, quiet: true };
  }
  pinch = { from: frameNow().size, f: 1, x, y, at };
}
function pinchTo(f: number) {
  if (!pinch) return;
  const size = clampSize(pinch.from * f);
  pinch.f = size / pinch.from;
  zoomed(pinch.f === 1 ? 1.0001 : pinch.f, pinch.x, pinch.y);
  tip.textContent = t("Text {0}%", Math.round(size / pageEm(frameNow().column) * 100));
}
function pinchEnd() {
  const p = pinch;
  pinch = null;
  if (!p) return;
  if (p.f === 1) { zoomed(1); return; }
  state.goTo = p.at;
  setText({ size: clampSize(p.from * p.f) });
}
const apart = (e: TouchEvent) => Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
let spread0 = 1;
const onTouch = (e: TouchEvent) => {
  if (e.touches.length === 2 && !pinch) {
    e.preventDefault();
    spread0 = apart(e) || 1;
    pinchFrom((e.touches[0].clientX + e.touches[1].clientX) / 2, (e.touches[0].clientY + e.touches[1].clientY) / 2);
  }
};
const onTouchMove = (e: TouchEvent) => { if (pinch && e.touches.length > 1) { e.preventDefault(); pinchTo(apart(e) / spread0); } };
let wheelEnd = 0, wheelBy = 1;
const onWheel = (e: WheelEvent) => {
  if (!e.ctrlKey) return;
  e.preventDefault();
  if (!pinch) { pinchFrom(e.clientX, e.clientY); wheelBy = 1; }
  wheelBy *= Math.exp(-Math.max(-14, Math.min(14, e.deltaMode ? e.deltaY * 16 : e.deltaY)) * 0.008);
  pinchTo(wheelBy);
  clearTimeout(wheelEnd);
  wheelEnd = window.setTimeout(pinchEnd, 180);
};
// (Safari's trackpad says it so; on its phones the touches have said it already)
const onGesture = (e: Event) => {
  e.preventDefault();
  if (state.fingers) return;
  const g = e as Event & { scale: number; clientX: number; clientY: number };
  if (e.type === "gesturestart") pinchFrom(g.clientX, g.clientY); else if (e.type === "gesturechange") pinchTo(g.scale); else pinchEnd();
};
/** The listeners that can hold back the browser's own scrolling and zoom: there only while free text is read. */
export function heed() {
  const on = settings.free ? "addEventListener" : "removeEventListener", hard = { passive: false } as AddEventListenerOptions;
  main[on]("touchstart", onTouch as EventListener, hard);
  main[on]("touchmove", onTouchMove as EventListener, hard);
  main[on]("wheel", onWheel as EventListener, hard);
  for (const k of ["gesturestart", "gesturechange", "gestureend"]) main[on](k, onGesture, hard);
}

/** Takes what the section asks for. */
export function initPinch(deps: PinchDeps) {
  ({ dropGesture, lineAt, scrolling, setText, strip, turner, wordAt } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountPinch() {
  for (const k of ["touchstart", "touchend", "touchcancel"] as const) addEventListener(k, (e) => {
    state.fingers = e.touches.length;
    if (k === "touchstart") state.scrolledFrom = main.scrollTop;
    else if (pinch && state.fingers < 2) pinchEnd();
  }, { passive: true, capture: true });
}
