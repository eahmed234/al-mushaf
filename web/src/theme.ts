/** The page colour: paper (the key kept for what is now a white page), night, black and white ("mono"), or as the device says (black and white on a screen with no colour, else paper or night), which is a new reader's. Kept per device with the reader's place, never in the link.
 *  index.html's first script says the same before the first paint (test/theme.test.ts holds the two together); the
 *  screen's colours are tokens.css's variables, the page's are night.ts's. */

export type PageColour = "paper" | "night" | "mono" | "auto";
export type Theme = "day" | "night" | "mono";

/** Of the stored reader state (reader.ts `resumed`, parsed): none is a new reader, as the device; a state with no colour is
 *  from before the colour was always written, when Paper was left out, and keeps the white page. */
export const readColour = (state: unknown): PageColour => {
  if (typeof state !== "object" || !state || Array.isArray(state)) return "auto";
  const c = (state as { colour?: unknown }).colour;
  return c === "night" || c === "mono" || c === "auto" ? c : "paper";
};
/** `monochrome`: the device says its screen has no colour, by which "as the device" is black and white; a colour the
 *  reader chose himself stands whatever the screen. */
export const themeOf = (colour: PageColour, deviceDark: boolean, monochrome = false): Theme =>
  (colour === "mono" || (colour === "auto" && monochrome) ? "mono" : colour === "night" || (colour === "auto" && deviceDark) ? "night" : "day");

/** Whether nothing is to move: the device asks for less motion, or the page is black and white, which is for screens without
 *  colour. Those redraw slowly, and one need not say so: the phone it was made for reports neither less motion nor a lack of
 *  colour. The one place the reader's script asks; app.css says it again for its own animations (test/theme.test.ts holds
 *  the two together). */
export const still = (lessMotion: boolean = matchMedia("(prefers-reduced-motion: reduce)").matches,
  theme: string | undefined = globalThis.document?.documentElement.dataset.theme): boolean => lessMotion || theme === "mono";

/** The browser's own bars (`meta theme-color`): the page's colour (tokens.css `--page`). */
export const THEME_COLOR: Record<Theme, string> = { day: "#FFFFFF", night: "#171614", mono: "#FFFFFF" };

/** The icons of a phone's status and navigation bars, in the app (the shell's own `SystemBars`; "DARK": light icons, for a dark
 *  ground). Light ones only where the page is drawn behind the bars: always on an iPhone, on Android from web view 140 on. An
 *  older one leaves a white strip there (SystemBars.java `shouldPassthroughInsets`), and the icons stay dark. */
export type Bars = "LIGHT" | "DARK";
export const barsFor = (theme: Theme, userAgent: string): Bars => {
  const chrome = /\bChrome\/(\d+)/.exec(userAgent);
  return theme === "night" && (!chrome || Number(chrome[1]) >= 140) ? "DARK" : "LIGHT";
};
interface CapBars { setStyle(o: { style: Bars }): Promise<void> }
/** Nothing in a browser, which has `meta theme-color`. */
export function dressBars(theme: Theme, shell = (globalThis as { Capacitor?: { Plugins?: { SystemBars?: CapBars } } }).Capacitor, userAgent = globalThis.navigator?.userAgent ?? ""): void {
  shell?.Plugins?.SystemBars?.setStyle({ style: barsFor(theme, userAgent) }).catch(() => {});
}

/** Drawn on the page: the box behind a word the reader's choices change (or that two readings read differently) and behind
 *  the word in hand, both tokens.css `--blush`; the frame of the word in hand (`--madder`); the sign under the words a stop
 *  changes, a sign of the page, in its ink. */
export const PAGE_MARKS: Record<Theme, { changed: string; chosen: string; line: string; sign: string }> = {
  day: { changed: "#f4e6e8", chosen: "#f4e6e8", line: "#7d1128", sign: "#141211" },
  night: { changed: "#3a1a22", chosen: "#3a1a22", line: "#a82e47", sign: "#e9e6df" },
  mono: { changed: "#e2e2e2", chosen: "#e2e2e2", line: "#000000", sign: "#000000" },
};
