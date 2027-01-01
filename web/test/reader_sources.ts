/** The reader's source, src/reader.ts and src/reader/, for the tests of what it has to do: no test can load it. */
import { readdirSync, readFileSync } from "node:fs";

const at = (f: string) => new URL(`../${f}`, import.meta.url);
export const READER_FILES: readonly string[] = ["src/reader.ts",
  ...readdirSync(at("src/reader")).filter((f) => f.endsWith(".ts")).sort().map((f) => `src/reader/${f}`)];
export const readerSource = (): string => READER_FILES.map((f) => readFileSync(at(f), "utf8")).join("");
