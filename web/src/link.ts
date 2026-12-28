/** The rāwī a link names (F24): `#r=` or the older `?rawi=`, and the sentence shown when the app has no such rāwī and
 *  opens another reading instead. Pure, so the page and the tests share them. */
import { esc } from "./a11y.ts";
import { BESIDE, rawiOf } from "./ruwat.ts";

/** The rāwī id a link asks for: the hash's `r=` first, else the query's `rawi=`; null when it names none. */
export function requestedRawi(hash: string, search: string): string | null {
  const raw = /(?:^#|&)r=([^&]+)/.exec(hash)?.[1] ?? new URLSearchParams(search).get("rawi");
  if (!raw) return null;
  try { return decodeURIComponent(raw); } catch { return raw; }
}

/** An id as the notice shows it: cut short, so one long link cannot fill the screen. */
const SHOWN_MAX = 24;
const shortId = (id: string) => (Array.from(id).length > SHOWN_MAX ? Array.from(id).slice(0, SHOWN_MAX).join("") + "…" : id);

/** The notice's HTML (the id escaped) when the link names a reading the app does not open, else null. `shown` is the name
 *  of the reading opened instead. `ways`: why a reading beside the twenty is not open (they are off, or did not load:
 *  said of the place left at too). */
export function unknownRawiNotice(asked: string | null, has: (id: string) => boolean, shown: string, ways: "off" | "failed" | null = null): string | null {
  if (asked === null || has(asked)) return null;
  if (ways && BESIDE.some((b) => b.id === asked) && has(rawiOf(asked))) {
    return ways === "off" ? `The link is to an experimental reading, which Settings turns on. Showing ${esc(shown)} instead.`
      : `The experimental reading did not load. Check the connection. Showing ${esc(shown)} instead.`;
  }
  return `The link names “${esc(shortId(asked))}”, which is not a rāwī here. Showing ${esc(shown)} instead.`;
}
