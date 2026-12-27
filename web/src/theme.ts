/** The page colour: paper (the key kept for what is now a white page), night, black and white ("mono"), or as the device says (paper or night). Kept per device with the reader's place, never in the link.
 *  index.html's first script says the same before the first paint (test/theme.test.ts holds the two together); the
 *  screen's colours are tokens.css's variables, the page's are night.ts's. */

export type PageColour = "paper" | "night" | "mono" | "auto";
export type Theme = "day" | "night" | "mono";

export const readColour = (v: unknown): PageColour => (v === "night" || v === "mono" || v === "auto" ? v : "paper");
export const themeOf = (colour: PageColour, deviceDark: boolean): Theme =>
  (colour === "mono" ? "mono" : colour === "night" || (colour === "auto" && deviceDark) ? "night" : "day");

/** The browser's own bars (`meta theme-color`): the page's colour (tokens.css `--page`). */
export const THEME_COLOR: Record<Theme, string> = { day: "#FFFFFF", night: "#171614", mono: "#FFFFFF" };

/** Drawn on the page: the box behind a word the reader's choices change (or that two readings read differently) and behind
 *  the word in hand, both tokens.css `--blush`; the frame of the word in hand (`--madder`); the sign under the words a stop
 *  changes, a sign of the page, in its ink. */
export const PAGE_MARKS: Record<Theme, { changed: string; chosen: string; line: string; sign: string }> = {
  day: { changed: "#f4e6e8", chosen: "#f4e6e8", line: "#7d1128", sign: "#141211" },
  night: { changed: "#3a1a22", chosen: "#3a1a22", line: "#a82e47", sign: "#e9e6df" },
  mono: { changed: "#e2e2e2", chosen: "#e2e2e2", line: "#000000", sign: "#000000" },
};
