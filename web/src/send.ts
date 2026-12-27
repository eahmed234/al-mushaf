/** Something handed over by the reader: a text (an āyah, a mistake found) or a file (a copy of what he keeps). By the device's own
 *  share sheet where there is one: the browser's, or in the app the Share plugin of the shell, whose web view has no
 *  `navigator.share`. Nothing leaves the device but what the reader sends there himself. */

/** The subset of the Capacitor plugins used here (mobile/package.json). */
interface CapShare { share(o: { text?: string; files?: string[] }): Promise<unknown> }
interface CapCache { writeFile(o: { path: string; data: string; directory: string; encoding: string }): Promise<{ uri: string }> }
export interface Hands {
  share?: CapShare;
  files?: CapCache;
  nav?: { share?: (d: ShareData) => Promise<void>; canShare?: (d: ShareData) => boolean };
}
const hands = (): Hands => {
  const p = (globalThis as { Capacitor?: { Plugins?: { Share?: CapShare; Filesystem?: CapCache } } }).Capacitor?.Plugins;
  return { share: p?.Share, files: p?.Filesystem, nav: globalThis.navigator as Hands["nav"] };
};
/** `sent`: the sheet was used. `closed`: the reader closed it. `none`: there is no sheet, or it failed: the caller has another way. */
export type Sent = "sent" | "closed" | "none";
// (the browser says AbortError; the plugin "Share canceled")
const closed = (e: unknown) => (e as Error)?.name === "AbortError" || /cancell?ed/i.test(String((e as Error)?.message ?? ""));

export async function sendText(text: string, by = hands()): Promise<Sent> {
  try {
    if (by.share) { await by.share.share({ text }); return "sent"; }
    if (typeof by.nav?.share === "function") { await by.nav.share({ text }); return "sent"; }
  } catch (e) { if (closed(e)) return "closed"; }
  return "none";
}
/** A small text file. In the app it is written to the cache and the sheet offers to keep or send it; a phone's browser shares it where
 *  it can; else the caller downloads it. */
export async function sendFile(name: string, text: string, by = hands()): Promise<Sent> {
  try {
    if (by.share && by.files) {
      const { uri } = await by.files.writeFile({ path: name, data: text, directory: "CACHE", encoding: "utf8" });
      await by.share.share({ files: [uri] });
      return "sent";
    }
    const data = { files: [new File([text], name, { type: "application/json" })] };
    if (by.nav?.canShare?.(data)) { await by.nav.share!(data); return "sent"; }
  } catch (e) { if (closed(e)) return "closed"; }
  return "none";
}
