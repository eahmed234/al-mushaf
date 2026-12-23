/** The screen kept awake (src/wake.ts), with a wake lock and a clock of the test's own. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { IDLE_MS, wakeKeeper, type WakeEnv } from "../src/wake.ts";

function rig(answer: "ok" | "no" | "none" = "ok") {
  let now = 0, visible = true, asked = 0, released = 0, due: { at: number; f: () => void } | null = null;
  const env: WakeEnv = {
    request: () => {
      if (answer === "none") return null;
      asked++;
      return answer === "no" ? Promise.reject(new Error("refused")) : Promise.resolve({ release: async () => { released++; } });
    },
    visible: () => visible,
    now: () => now,
    timer: (f, ms) => (due = { at: now + ms, f }),
    untimer: (h) => { if (due === h) due = null; },
  };
  const wake = wakeKeeper(env);
  const tick = () => new Promise((ok) => setImmediate(ok));
  return {
    wake, tick,
    async pass(ms: number) { now += ms; if (due && due.at <= now) { const f = due.f; due = null; f(); } await tick(); },
    async show(v: boolean) { visible = v; wake.visibility(); await tick(); },
    count: () => [asked, released],
  };
}

test("asked from the first touch, once; let go after ten minutes without one", async () => {
  const r = rig();
  await r.show(true);
  assert.deepEqual(r.count(), [0, 0], "not before a touch");
  r.wake.touch(); r.wake.touch(); await r.tick();
  assert.deepEqual(r.count(), [1, 0]);
  await r.pass(IDLE_MS - 1);
  assert.ok(r.wake.held());
  await r.pass(1);
  assert.ok(!r.wake.held());
  assert.deepEqual(r.count(), [1, 1]);
  r.wake.touch(); await r.tick();
  assert.deepEqual(r.count(), [2, 1]);
});

test("a touch starts the ten minutes again", async () => {
  const r = rig();
  r.wake.touch(); await r.tick();
  await r.pass(IDLE_MS - 1);
  r.wake.touch();
  await r.pass(IDLE_MS - 1);
  assert.ok(r.wake.held());
});

test("released when hidden, asked again when seen, but not after a long rest", async () => {
  const r = rig();
  r.wake.touch(); await r.tick();
  await r.show(false);
  assert.deepEqual(r.count(), [1, 1]);
  await r.show(true);
  assert.deepEqual(r.count(), [2, 1]);
  await r.show(false);
  await r.pass(IDLE_MS);
  await r.show(true);
  assert.deepEqual(r.count(), [2, 2]);
});

test("a lock that comes after the page is hidden is let go", async () => {
  const r = rig();
  r.wake.touch();
  await r.show(false);
  assert.ok(!r.wake.held());
  assert.deepEqual(r.count(), [1, 1]);
});

test("no wake lock, or a refusal, is silent", async () => {
  for (const answer of ["none", "no"] as const) {
    const r = rig(answer);
    r.wake.touch(); await r.tick();
    assert.ok(!r.wake.held());
    await r.show(false); await r.show(true);
  }
});
