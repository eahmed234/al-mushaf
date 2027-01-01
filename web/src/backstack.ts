/** Back closes an open sheet or card on a phone instead of leaving the page. One history entry is pushed over the reading
 *  when one opens; closed any other way, it is popped, so that Back never needs two presses. The reading's own entries
 *  (reader.ts `saveState`) go through `write`, so that a change made while a sheet is open neither is lost to Back nor
 *  leaves an entry that does nothing. */

export interface HistoryLike {
  readonly state: unknown;
  pushState(state: unknown, unused: string, url: string): void;
  replaceState(state: unknown, unused: string, url: string): void;
  back(): void;
}

/** The marks on the two entries: the sheet's, and the reading's under it. */
const SHEET = "sheet", UNDER = "under";
const mark = (s: unknown) => (s as { al?: string } | null)?.al;

export interface BackEnv {
  history: HistoryLike;
  /** The reading's URL as it is now. */
  url(): string;
  /** Close what is open (Back was pressed). */
  close(): void;
}

export function backStack({ history, url, close }: BackEnv) {
  /** A sheet or card is showing; its entry is on top; our own `back()` is on its way; a push waits for it. */
  let open = false, pushed = false, popping = false, owed = false;
  const enter = () => {
    history.replaceState({ al: UNDER }, "", url());
    history.pushState({ al: SHEET }, "", url());
    pushed = true;
  };
  const leave = () => { pushed = false; popping = true; history.back(); };
  return {
    /** A page loaded on a sheet's entry (a reload with a sheet open): leave it. */
    start() { if (mark(history.state) === SHEET) leave(); },
    /** Whether a sheet or card is showing now. */
    set(now: boolean) {
      open = now;
      if (popping) return;   // settled when the pop arrives
      if (open && !pushed) enter();
      else if (!open && pushed) leave();
    },
    /** The reading changed: `push` a new entry (a jump, another rāwī), else rewrite the one on top. */
    write(push: boolean) {
      if (popping) { owed ||= push; return; }
      if (!push) { history.replaceState(history.state, "", url()); return; }
      if (!pushed) { history.pushState(null, "", url()); return; }
      // the change takes the sheet's entry; a sheet still open gets a new one over it
      history.replaceState(null, "", url());
      pushed = false;
      if (open) enter();
    },
    /** A popstate with that entry's state. "navigate": the reader applies the URL; "handled": it was ours. */
    pop(state: unknown): "navigate" | "handled" {
      if (popping) {
        popping = false;
        if (owed) history.pushState(null, "", url()); else history.replaceState(null, "", url());
        owed = false;
        if (open) enter();
        return "handled";
      }
      if (pushed) {
        pushed = open = false;
        close();
        if (mark(state) !== UNDER) return "navigate";   // another URL came over the sheet
        // Back: the entry under may hold the reading of before the sheet's own changes
        history.replaceState(null, "", url());
        return "handled";
      }
      // Forward onto the entry of a sheet already closed: straight back
      if (mark(state) === SHEET) {
        history.replaceState(state, "", url());
        popping = true;
        history.back();
        return "handled";
      }
      return "navigate";
    },
  };
}
