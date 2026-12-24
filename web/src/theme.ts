/** The page colour: paper, night, black and white ("mono"), or as the device says (paper or night). Kept per device with the reader's place, never in the link.
 *  index.html's first script says the same before the first paint (test/theme.test.ts holds the two together); the
 *  screen's colours are index.html's variables, the page's are night.ts's. */

export type PageColour = "paper" | "night" | "mono" | "auto";
export type Theme = "day" | "night" | "mono";

export const readColour = (v: unknown): PageColour => (v === "night" || v === "mono" || v === "auto" ? v : "paper");
export const themeOf = (colour: PageColour, deviceDark: boolean): Theme =>
  (colour === "mono" ? "mono" : colour === "night" || (colour === "auto" && deviceDark) ? "night" : "day");

/** The browser's own bars (`meta theme-color`): the ground. */
export const THEME_COLOR: Record<Theme, string> = { day: "#F7F1E1", night: "#12110D", mono: "#FFFFFF" };

/** The boxes drawn behind the page's words: a word the reader's choices change, the word chosen (and its frame). */
export const PAGE_MARKS: Record<Theme, { changed: string; chosen: string; line: string }> = {
  day: { changed: "#fbe7a1", chosen: "rgba(176,141,60,0.12)", line: "#B08D3C" },
  night: { changed: "#322a10", chosen: "rgba(217,184,102,0.16)", line: "#C4A255" },
  mono: { changed: "#dcdcdc", chosen: "rgba(0,0,0,0.08)", line: "#000000" },
};
