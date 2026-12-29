/** The interface's two languages and which one a visitor gets: of the app (src/i18n.ts) and of the site's front page and the page
 *  about it, which take no more than this (src/site_lang.ts). */
export type Lang = "en" | "ar";
/** The localStorage key "al-mushaf:lang:v1": the language chosen, "en" or "ar". */
export const LANG_STORE = "al-mushaf:lang:v1";
/** The language kept, else the first of the device's, in its order, that is one of the two; else English. The front page's first
 *  script (web/landing.html) says the same again, since it runs before any file is read: test/routes.test.ts holds the two together. */
export const readLang = (kept: unknown, device: readonly string[]): Lang =>
  (kept === "en" || kept === "ar" ? kept : device.map((l) => /^(en|ar)\b/i.exec(l)?.[1].toLowerCase()).find(Boolean) as Lang | undefined ?? "en");
/** Each language's own name for itself. */
export const LANG_NAMES: Readonly<Record<Lang, string>> = { en: "English", ar: "العربية" };
/** The addresses of the front page, of the page about the muṣḥaf and of the privacy page in each. (/?home: / sends a reader with a
 *  stored place on.) */
export const SITE_PAGES: Readonly<Record<Lang, { home: string; about: string; privacy: string }>> = { en: { home: "/?home", about: "/about/", privacy: "/privacy/" }, ar: { home: "/ar/", about: "/ar/about/", privacy: "/ar/privacy/" } };
