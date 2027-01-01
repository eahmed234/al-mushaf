/** The app's name as it is shown, in English and in Arabic: written here and nowhere else (storage keys, the repo
 *  and file names stay `al-mushaf`). */
export const NAME = "Wujūh";
export const NAME_AR = "وجوه";
/** The site's address as it is given to people: the links the app shares, what a page says is its own. The app does not take its
 *  readings from here (store.ts `DEFAULT_ORIGIN`). */
export const SITE = "https://wujuh.app";
/** Where to write: shown on the page about the muṣḥaf, the privacy page and in the app's credits. */
export const CONTACT = "support@wujuh.app";
/** A mail to it about a word: the subject names the reading and the place, as the report's form does, and the body is the
 *  report's own text, its lines broken as a mail link breaks them (RFC 6068). Nothing else is put in it. */
export const mailUrl = (r: { rawi: string; place: string }, body: string): string =>
  `mailto:${CONTACT}?subject=${encodeURIComponent(`${r.rawi}, ${r.place}`)}&body=${encodeURIComponent(body.replace(/\n/g, "\r\n"))}`;
