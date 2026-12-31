/** The distance between outlines (src/outline.ts) passes over segments that cannot count: what it answers is what measuring
 *  every one of them answers (to a billionth: pieces and points are left out by their boxes too, which rounding may make to tell). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { clearOf, outlineDist, type Pt } from "../src/outline.ts";

function segDist(p: Pt, a: Pt, b: Pt): number {
  const dx = b[0] - a[0], dy = b[1] - a[1], l = dx * dx + dy * dy;
  const t = l ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l)) : 0;
  return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
}
const inside = (p: Pt, q: readonly Pt[]) => q.reduce((c, [xi, yi], i) => {
  const [xj, yj] = q[(i + q.length - 1) % q.length];
  return (yi > p[1]) !== (yj > p[1]) && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi ? !c : c;
}, false);
/** Every point of each against every segment of the other; `edges`: how many of a polygon's segments are measured. */
function every(A: Pt[][], B: Pt[][], edges = (q: Pt[]) => q.length): number {
  let best = Infinity;
  for (const a of A) for (const b of B) {
    if (a.some((p) => inside(p, b)) || b.some((p) => inside(p, a))) return 0;
    for (const [ps, q] of [[a, b], [b, a]]) for (const p of ps) for (let i = 0; i < edges(q); i++) best = Math.min(best, segDist(p, q[i], q[(i + 1) % q.length]));
  }
  return best;
}

/** Outlines of a few polygons each, long edges among short ones, near and far (the same every run). */
function cases(n: number): [Pt[][], Pt[][]][] {
  let seed = 7;
  const next = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  const outline = (cx: number, cy: number): Pt[][] => Array.from({ length: 1 + Math.floor(3 * next()) }, () => {
    const x = cx + 60 * next(), y = cy + 60 * next(), r = 2 + 40 * next();
    const length = 3 + Math.floor(9 * next());
    return Array.from({ length }, (_, i): Pt => {
      const at = (2 * Math.PI * i) / length, d = r * (0.3 + next());
      return [x + d * Math.cos(at), y + d * Math.sin(at)];
    });
  });
  return Array.from({ length: n }, () => [outline(0, 0), outline(400 * next() - 200, 400 * next() - 200)]);
}

test("the distance between two outlines, and whether points stand clear of others, are those of measuring every segment", () => {
  let apart = 0, short = 0, moved = 0;
  for (const [A, B] of cases(600)) {
    const want = every(A, B);
    const got = outlineDist(A, B), same = (x: number) => Math.abs(x - want) < 1e-9;
    assert.ok(same(got), `${got} is not ${want}`);
    if (want > 0) apart++;
    // (a bound that nothing is under changes nothing that is under it)
    assert.ok(same(outlineDist(A, B, want + 1)));
    // broken input: each polygon's last segment left unmeasured
    if (!same(every(A, B, (q) => q.length - 1))) short++;
    const points = A.flat(), min = 25;
    const clear = ([x, y]: Pt) => !points.some(([px, py]) => B.some((q) => inside([px + x, py + y], q) || q.some((v, i) => segDist([px + x, py + y], v, q[(i + 1) % q.length]) < min)));
    const moves: Pt[] = [[0, 0], [30, 0], [0, -45], [-80, 20], [150, 150]], free = moves.find(clear) ?? null;
    assert.deepEqual(clearOf(points, B, min, moves), free);
    if (free !== moves[0]) moved++;
  }
  assert.ok(apart > 400 && short > 20 && moved > 20, `${apart} apart, ${short} told short, ${moved} moved`);
});
