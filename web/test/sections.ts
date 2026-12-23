/** Sections of a check: a failure is recorded under its tag and the other sections still run (test/corpus.ts). */

/** Thrown by a check when sections failed: `fails` are `tag: message`, tag first. */
export class SectionsFailed extends Error {
  fails: string[];
  constructor(fails: string[]) {
    super(fails.join("\n"));
    this.fails = fails;
  }
}
export const messageOf = (e: unknown): string => {
  const m = e instanceof Error ? e.message : String(e);
  return m.length > 1500 ? m.slice(0, 1500) + "…" : m;
};

/** Runs `fn` as the section `tag`: a failure is recorded under the tag, and the other sections still run. */
export function sections(): { run<T>(tag: string, fn: () => T): T | undefined; fails: string[] } {
  const fails: string[] = [];
  return {
    fails,
    run(tag, fn) {
      try {
        return fn();
      } catch (e) {
        fails.push(`${tag}: ${messageOf(e)}`);
        return undefined;
      }
    },
  };
}

