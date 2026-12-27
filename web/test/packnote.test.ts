/** The app's sync line (src/packnote.ts): always in the Settings tab, over the page only where it asks something of the reader. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { packNote, type PackNoteBoxes } from "../src/packnote.ts";
import { syncAsks, syncLine, type SyncOutcome } from "../src/store.ts";

const boxes = (): PackNoteBoxes => ({ line: { textContent: "" }, note: { hidden: true }, words: { textContent: "" } });
const QUIET: SyncOutcome[] = [{ status: "current", message: "up to date" }, { status: "offline", message: "no network" }];
const ASKS: (SyncOutcome | { error: unknown })[] = [{ status: "ok", message: "updated: 2 files downloaded" }, { status: "retired", message: "" },
  { status: "failed", message: "bad bytes" }, { error: new Error("disk gone") }];

/** What is wrong with a way of deciding which outcomes are shown over the page. */
function faults(asks: (r: SyncOutcome | { error: unknown }) => boolean): string[] {
  const out: string[] = [];
  for (const [list, shown] of [[QUIET, false], [ASKS, true]] as const) for (const r of list) {
    const b = boxes(), s = packNote(b);
    s.say("Checking for updated readings…", false);
    if (!b.note.hidden) out.push("shown while checking");
    s.say(syncLine(r), asks(r));
    if (b.line.textContent !== syncLine(r)) out.push(`the Settings tab does not say: ${syncLine(r)}`);
    if (b.note.hidden === shown) out.push(`${shown ? "not shown" : "shown"} over the page: ${syncLine(r)}`);
    if (shown && b.words.textContent !== syncLine(r)) out.push(`the note does not say: ${syncLine(r)}`);
    s.dismiss();
    if (!b.note.hidden) out.push("the ✕ does not put it away");
    if (b.line.textContent !== syncLine(r)) out.push("the ✕ takes the Settings tab's line too");
  }
  return out;
}

test("only what asks something of the reader is over the page; the Settings tab has every line", () => {
  assert.deepEqual(faults(syncAsks), []);
  // broken inputs: the line as it was, shown at every launch; and one never shown
  assert.deepEqual(faults(() => true).map((f) => f.slice(0, 20)), ["shown over the page:", "shown over the page:"]);
  assert.equal(faults(() => false).filter((f) => f.startsWith("not shown")).length, ASKS.length);
});
