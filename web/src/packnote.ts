/** Where the app says what its sync found (app.ts). The Settings tab's foot always has the line. Over the page there is a
 *  note only for what asks something of the reader (store.ts `syncAsks`), with a ✕ that puts it away until the next
 *  launch: "up to date" at every launch, over the text each time the bars came up, was in the way. */
import { said } from "./i18n.ts";

export interface PackNoteBoxes {
  /** The line in the Settings tab. */
  line: { textContent: string | null };
  /** The note over the page, and its words. */
  note: { hidden: boolean };
  words: { textContent: string | null };
}

export function packNote({ line, note, words }: PackNoteBoxes) {
  return {
    // (the sync's own lines are store.ts's English: said in the interface's language)
    say(text: string, asks: boolean) {
      const shown = said(text);
      line.textContent = shown;
      words.textContent = asks ? shown : "";
      note.hidden = !asks;
    },
    dismiss() { note.hidden = true; },
  };
}
