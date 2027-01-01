/**
 * `test`, for a test that reads the pages a corpus unit checked (corpus.ts `usable`, `signsOver`; registers.ts `inkHeld`).
 * In a cached-only run a unit may be left to CI: such a test is then skipped and says so, and asserts nothing of totals it
 * does not have. Written with `test` instead, it fails there.
 */
import { test, type TestContext, type TestOptions } from "node:test";
import { LeftToCI } from "./corpus.ts";

export const skipWhereLeft = (fn: (t: TestContext) => unknown) => async (t: TestContext): Promise<void> => {
  try {
    await fn(t);
  } catch (e) {
    if (!(e instanceof LeftToCI)) throw e;
    t.skip(e.message);
  }
};
export function pageTest(name: string, fn: (t: TestContext) => unknown): void;
export function pageTest(name: string, options: TestOptions, fn: (t: TestContext) => unknown): void;
export function pageTest(name: string, a: TestOptions | ((t: TestContext) => unknown), b?: (t: TestContext) => unknown): void {
  void (typeof a === "function" ? test(name, skipWhereLeft(a)) : test(name, a, skipWhereLeft(b!)));
}
