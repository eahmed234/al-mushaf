/** The pages drawn ahead of a turn (reader.ts): what tells one drawing from another, and a small cache of the last few. */

/** Everything that changes how a page is drawn. A field added here is in the key at once. */
export interface Drawing {
  rawi: string;
  page: number;
  /** Turned or scrolled; the free text's own settings where the lines are not the print's (src/free.ts), and the line a screen of it begins on. */
  flow: string;
  free: Readonly<object> | null;
  line: number;
  /** The rāwī beside, and whether a phone's switch shows him. */
  cmp: string | null;
  showCmp: boolean;
  /** The reader's choice, for each reading drawn. */
  choice: readonly (Readonly<Record<string, string>> | undefined)[];
  /** The stops drawn unasked, and what the reader chose for his stops, for each reading drawn. */
  stops: string;
  atStop: readonly (Readonly<Record<string, string>> | undefined)[];
  marks: boolean;
  ruku: boolean;
  /** Which divisions of the juzʾ are shown (src/edition.ts). */
  divisions: string;
  highlight: boolean;
  fit: string;
  painter: string;
  theme: string;
  pitch: number;
  /** The area's width and height, the page size chosen, a phone or not. */
  size: readonly (string | number | boolean)[];
}

export const drawingKey = (d: Drawing): string =>
  JSON.stringify(Object.keys(d).sort().map((k) => [k, d[k as keyof Drawing]]),
    // (a choice set in another order is the same choice)
    (_, v) => (v && typeof v === "object" && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => a.localeCompare(b))) : v));

/** The `size` last used entries: a get or a set makes an entry the newest. */
export class Recent<T> {
  private readonly map = new Map<string, T>();
  private readonly size: number;
  constructor(size: number) { this.size = size; }
  get(key: string): T | undefined {
    const v = this.map.get(key);
    if (v !== undefined) { this.map.delete(key); this.map.set(key, v); }
    return v;
  }
  set(key: string, v: T): void {
    this.map.delete(key);
    this.map.set(key, v);
    while (this.map.size > this.size) this.map.delete(this.map.keys().next().value!);
  }
  delete(key: string): void { this.map.delete(key); }
  keys = () => [...this.map.keys()];
}
