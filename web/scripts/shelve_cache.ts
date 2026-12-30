/**
 * The publish's pass cache (scripts/shelve_all.ts): a job of scripts/shelve.ts (a part of the muṣḥaf, or a file of a layout's
 * pages) whose code and inputs are, byte for byte, those of a run in which it passed is not run again: what it wrote and what
 * it answered are taken from build/cache/web/assets/.
 *
 * A job's key is the sha256 of: node's version; every module its worker runs (`codeFiles`); the job itself, but for the
 * folders it is given; and every file of the build it reads (`inputs`: shelve.ts `inputsOf`, which its `built` reads through,
 * so it can read no other). The part files a pages job reads are named in its index by their sha256.
 * An entry is the answer and, by content, the files it wrote: each is held to its sha256 as it is taken, and one that is not
 * its bytes is a miss. A publish that went through drops the entries it did not ask for. WEB_NO_CACHE=1, or CI: no cache.
 */
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, relative } from "node:path";
import type { IndexFile } from "../src/pack.ts";
import { sha256 } from "./data_tree.ts";

/** The modules `entries` run: what they import by a relative path, and what that imports, the entries with them. What is
 *  imported as a type alone is not run and is not followed (the types are taken out first, as node takes them out). Throws at
 *  a package, whose files the key would not have. */
export function codeFiles(entries: readonly string[]): string[] {
  const ts = createRequire(import.meta.url)("typescript") as typeof import("typescript");   // (slow to load: only where a key is made)
  const compilerOptions = { target: ts.ScriptTarget.ESNext, module: ts.ModuleKind.ESNext, verbatimModuleSyntax: true };
  const seen = new Set<string>(), todo = [...entries];
  for (let f = todo.pop(); f !== undefined; f = todo.pop()) {
    if (seen.has(f)) continue;
    seen.add(f);
    const run = ts.transpileModule(readFileSync(f, "utf8"), { compilerOptions }).outputText;
    for (const { fileName } of ts.preProcessFile(run, true, true).importedFiles) {
      if (fileName.startsWith(".")) todo.push(join(dirname(f), fileName));
      else if (!fileName.startsWith("node:")) throw new Error(`${f} imports ${fileName}: the publish's cache has no key for a package`);
    }
  }
  return [...seen].sort();
}

/** A job: the folder it writes into, and whatever else says what it does. */
export interface CachedJob { out: string; dirs?: unknown }
/** A job's answer names the files it wrote. */
const written = (answer: any): IndexFile[] => (answer.text ? [answer.text, answer.stop] : [answer]);

export interface JobCache<J extends CachedJob = CachedJob> {
  /** The answer of the run of this job that passed, its files written again; undefined: run it. */
  take<A>(job: J): A | undefined;
  /** A job that has just passed. */
  put(job: J, answer: unknown): void;
  /** Drop what was neither taken nor put. */
  prune(): void;
  /** How many jobs were taken, and how many put. */
  readonly tally: { taken: number; put: number };
}

/** `dir`: where the entries are; `code`: the files whose bytes are the code; `inputs`: the files a job reads, each by a name
 *  that says what it is (and not where the repo is). */
export function jobCache<J extends CachedJob>(dir: string, code: readonly string[], inputs: (job: J) => ReadonlyMap<string, string>): JobCache<J> {
  const hashes = new Map<string, string | null>();   // (the build does not change while it is published)
  const hashFile = (f: string): string | null => {
    let h = hashes.get(f);
    if (h === undefined) hashes.set(f, (h = existsSync(f) ? sha256(readFileSync(f)) : null));
    return h;
  };
  const codeKey = createHash("sha256").update(`node\0${process.version}\0`);
  for (const f of code) codeKey.update(`${relative(join(import.meta.dirname, ".."), f)}\0${hashFile(f)}\0`);
  const base = codeKey.digest("hex");
  const keys = new WeakMap<J, string | null>();
  /** null: an input is not there, so the job runs, and says which. */
  const keyOf = (job: J): string | null => {
    let k = keys.get(job);
    if (k !== undefined) return k;
    const h = createHash("sha256").update(`${base}\0${JSON.stringify({ ...job, out: undefined, dirs: undefined })}\0`);
    k = null;
    let whole = true;
    for (const [name, f] of inputs(job)) {
      const x = hashFile(f);
      if (x === null) { whole = false; break; }
      h.update(`${name}\0${x}\0`);
    }
    if (whole) k = h.digest("hex");
    keys.set(job, k);
    return k;
  };
  const used = new Set<string>(), tally = { taken: 0, put: 0 };
  const read = (name: string): Buffer | null => { const f = join(dir, name); return existsSync(f) ? readFileSync(f) : null; };
  const write = (name: string, x: string | Buffer) => {
    mkdirSync(dir, { recursive: true });
    const tmp = join(dir, `${name}.${process.pid}.tmp`);
    writeFileSync(tmp, x);
    renameSync(tmp, join(dir, name));
  };
  return {
    tally,
    take<A>(job: J): A | undefined {
      const key = keyOf(job), entry = key === null ? null : read(`${key}.job`)?.toString("utf8");
      if (!entry) return undefined;
      const cut = entry.indexOf("\n"), body = entry.slice(cut + 1);
      if (sha256(body) !== entry.slice(0, cut)) return undefined;
      const answer = JSON.parse(body) as A, files: [IndexFile, Buffer][] = [];
      for (const f of written(answer)) {
        const bytes = read(f.sha256);
        if (!bytes || sha256(bytes) !== f.sha256) return undefined;
        files.push([f, bytes]);
      }
      for (const [f, bytes] of files) {
        mkdirSync(dirname(join(job.out, f.file)), { recursive: true });
        writeFileSync(join(job.out, f.file), bytes);
        used.add(f.sha256);
      }
      used.add(`${key}.job`);
      tally.taken++;
      return answer;
    },
    put(job: J, answer: unknown): void {
      const key = keyOf(job);
      if (key === null) return;
      for (const f of written(answer)) {
        write(f.sha256, readFileSync(join(job.out, f.file)));
        used.add(f.sha256);
      }
      const body = JSON.stringify(answer);
      write(`${key}.job`, `${sha256(body)}\n${body}`);
      used.add(`${key}.job`);
      tally.put++;
    },
    prune(): void {
      if (!existsSync(dir)) return;
      for (const name of readdirSync(dir)) if (!used.has(name)) rmSync(join(dir, name), { force: true });
    },
  };
}
