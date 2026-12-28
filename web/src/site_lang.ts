/** The site's own two pages, the front page and the page about it, in either language: the other language's name leads to the same
 *  page in it and is kept, so the muṣḥaf opens in it too; and whoever goes on to read from the Arabic page, having chosen nothing,
 *  reads in Arabic. */
import { LANG_STORE } from "./lang.ts";

/** What a press on `link` keeps; null: nothing. */
export const kept = (link: { lang?: string; to: string }, page: string, before: string | null): string | null =>
  link.lang ?? (page === "ar" && before === null && link.to.startsWith("/read/") ? "ar" : null);

if (typeof document !== "undefined") document.addEventListener("click", (e) => {
  const a = (e.target as Element).closest<HTMLAnchorElement>("a[href]");
  if (!a) return;
  try {
    const lang = kept({ lang: a.dataset.lang, to: a.getAttribute("href")! }, document.documentElement.lang, localStorage.getItem(LANG_STORE));
    if (lang) localStorage.setItem(LANG_STORE, lang);
  } catch { /* private mode: the link still leads there */ }
});
