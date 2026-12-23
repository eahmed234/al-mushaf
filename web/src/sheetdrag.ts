/** A sheet on a phone dragged away by its grabber or header: it follows the finger, and closes past a quarter of its
 *  height or on a flick (src/turn.ts `sheetCloses`), else returns. A drag inside its scrolled content scrolls, as ever. */
import { sheetCloses, speed } from "./turn.ts";

export interface SheetDrag {
  /** Is it a sheet now (not a drop-down on a wide screen)? */
  active(): boolean;
  /** Does a press here take hold of the sheet? */
  handle(e: PointerEvent): boolean;
  /** 1 for a sheet at the bottom (dragged down), -1 for one at the top. */
  dir(): 1 | -1;
  close(): void;
}

const SLOP = 6, MS = 200;
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

export function dragToClose(el: HTMLElement, o: SheetDrag): void {
  let g: { id: number; y: number; dy: number; on: boolean; dir: 1 | -1; samples: [number, number][] } | null = null;
  const clear = () => { el.style.transform = el.style.transition = ""; };
  el.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" || !o.active() || !o.handle(e)) return;
    g = { id: e.pointerId, y: e.clientY, dy: 0, on: false, dir: o.dir(), samples: [[e.timeStamp, 0]] };
  });
  el.addEventListener("pointermove", (e) => {
    if (!g || e.pointerId !== g.id) return;
    const dy = (e.clientY - g.y) * g.dir;
    if (!g.on) {
      if (dy <= SLOP) return;
      g.on = true;
      // captured only now: a capture from the start would take the header's buttons their click
      try { el.setPointerCapture(e.pointerId); } catch { /* a synthetic event */ }
    }
    g.dy = Math.max(0, dy);
    g.samples.push([e.timeStamp, dy]);
    if (still()) return;
    el.style.transition = "none";
    el.style.transform = `translateY(${g.dy * g.dir}px)`;
  });
  const end = (e: PointerEvent, cancelled: boolean) => {
    if (!g || e.pointerId !== g.id) return;
    const { on, dy, dir, samples } = g;
    g = null;
    if (!on) return;
    const shut = !cancelled && sheetCloses(dy, el.offsetHeight, speed(samples, e.timeStamp));
    if (still()) { clear(); if (shut) o.close(); return; }
    el.style.transition = `transform ${MS}ms var(--ease)`;
    el.style.transform = shut ? `translateY(${el.offsetHeight * dir}px)` : "translateY(0)";
    setTimeout(() => { if (shut) o.close(); clear(); }, MS);
  };
  el.addEventListener("pointerup", (e) => end(e, false));
  el.addEventListener("pointercancel", (e) => end(e, true));
}
