/** The readings' text in standard Unicode, for what leaves the app (src/share.ts). No DOM.
 *
 *  The published text is written for the page's font: it keeps the King Fahd Complex's code points, some of which are other
 *  marks in Unicode (engine/src/layout.rs `FONT_MAP`, which maps them for the font alone). Pasted elsewhere, those show as
 *  the wrong mark or none. Only what is copied or shared is mapped: the page, the packs and the search read the text as it
 *  is. The text that leaves is always the engine's, whatever script the page is drawn in (src/indopak.ts is for drawing
 *  only), so there is one table.
 *
 *  Mapped by code point, never by word, and no letter changes. */

/** A code point of the published text → what is sent for it; "": nothing. */
export const STANDARD: Readonly<Record<string, string>> = {
  "\u0652": "\u06df", // the round zero, a letter written and never read (U+0652 is Unicode's sukūn)
  "\u0656": "\u08f2", // the open kasratān (U+0656 is the subscript alef)
  "\u0657": "\u08f0", // the open fatḥatān (U+0657 is the inverted ḍammah)
  "\u065e": "\u08f1", // the open ḍammatān (U+065E is the fatḥah with two dots)
  "\u06e4": "",       // the line over the words of a sajdah: plain text has no mark for it (U+06E4 is the small high maddah)
  "\u06ea": "\u065c", // the dot under a letter read with imālah, as the page draws it (U+06EA is the empty-centre low stop)
};

/** A code point of the font map that is sent as it is, and why. None so far. */
export const LEFT_ALONE: Readonly<Record<string, string>> = {};

const PRIVATE = new RegExp(`[${Object.keys(STANDARD).join("")}]`, "gu");

export const standardText = (text: string): string => text.replace(PRIVATE, (c) => STANDARD[c]);
