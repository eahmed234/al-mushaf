/** Where the app says what its sync found (app.ts). The View sheet's foot always has the line. Over the page there is a
 *  note only for what asks something of the reader (store.ts `syncAsks`), with a ✕ that puts it away until the next
 *  launch: "up to date" at every launch, over the text each time the bars came up, was in the way. */
export interface PackNoteBoxes {
  /** The line in the View sheet. */
  line: { textContent: string | null };
  /** The note over the page, and its words. */
  note: { hidden: boolean };
  words: { textContent: string | null };
}

export function packNote({ line, note, words }: PackNoteBoxes) {
  return {
    say(text: string, asks: boolean) {
      line.textContent = text;
      words.textContent = asks ? text : "";
      note.hidden = !asks;
    },
    dismiss() { note.hidden = true; },
  };
}
