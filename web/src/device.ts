/** The Settings tab's "On this device" (index.html #device): everything kept for reading offline (src/offline.ts, the site alone), and the
 *  reader's bookmarks and saved sets as a file to save and to bring in (src/backup.ts). */
import { copyName, copyOf, countOf, readCopy, withCopy, type Kept } from "./backup.ts";
import { keepAll, workerKeeper, type Keeper } from "./offline.ts";
import { sendFile } from "./send.ts";
import { t } from "./i18n.ts";

export interface Device {
  ruwat: readonly string[];
  now: () => Kept;
  put: (k: Kept) => void;
  /** Every file to keep, or an error where the lists of them do not load. */
  files: () => Promise<string[]>;
}
const el = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
/** A copy larger than this is not one of ours. */
const COPY_MAX = 4_000_000;

export function makeDevice(d: Device): { opened: () => void } {
  const row = el("offline-row"), go = el<HTMLButtonElement>("offline-go"), bar = el<HTMLProgressElement>("offline-bar"), said = el("offline-said");
  let keeper: Keeper | null = null, running = false, stopped = false;
  const inside = "Capacitor" in globalThis;   // (the app has every reading inside)

  /** What is kept as the pane comes up: the button, or that all of it is here. */
  async function opened() {
    if (running || inside) return;
    keeper ??= await workerKeeper();
    row.hidden = !keeper;
    if (!keeper) return;
    try {
      const files = await d.files(), held = await keeper.held(files);
      if (!running) done(files.every((f) => held.has(f)));
    } catch (e) { console.error(e); }   // offline: the button stays, and says so when it is pressed
  }
  function done(all: boolean) {
    go.hidden = all;
    if (all) said.textContent = t("Everything is on this device: every reader, in every page layout.");
  }
  async function run() {
    if (running) { stopped = true; return; }
    running = true;
    stopped = false;
    go.textContent = t("Stop");
    said.textContent = "";
    // (asked of the browser at the reader's own press: it may otherwise clear what a site keeps when the device is full)
    void navigator.storage?.persist?.().catch(() => false);
    let at = { done: 0, total: 0 }, all = false;
    try {
      all = await keepAll(await d.files(), keeper!, (s) => {
        at = s;
        bar.hidden = false;
        bar.max = s.total;
        bar.value = s.done;
        said.textContent = t("Files kept: {0} of {1}", s.done, s.total);
      }, () => stopped);
    } catch (e) { console.error(e); }
    running = false;
    bar.hidden = true;
    go.textContent = t("Keep everything offline");
    if (!all) said.textContent = stopped ? t("Stopped. Files kept: {0} of {1}. Press again to go on.", at.done, at.total)
      : t("Not everything could be fetched. Check the connection, and that the device has room, then press again: it goes on where it was.");
    done(all);
  }
  go.addEventListener("click", () => void run());

  const msg = el("copy-said"), file = el<HTMLInputElement>("copy-file");
  el("copy-save").addEventListener("click", async () => {
    const own = d.now(), n = countOf(own), name = copyName(new Date()), text = copyOf(own);
    if (!n.bookmarks && !n.sets) { msg.textContent = t("There is nothing to save yet: no bookmark and no saved set."); return; }
    // the share sheet where files are kept by it, a phone; a computer downloads the file
    const how = inside || matchMedia("(pointer: coarse)").matches ? await sendFile(name, text) : "none";
    if (how === "closed") { msg.textContent = ""; return; }
    if (how === "none") {
      if (inside) { msg.textContent = t("The copy could not be saved."); return; }
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([text], { type: "application/json" }));
      a.download = name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 60_000);
    }
    msg.textContent = t("In the copy: bookmarks {0}, saved sets {1}. Bring it in on another device, or keep it.", n.bookmarks, n.sets);
  });
  el("copy-open").addEventListener("click", () => file.click());
  file.addEventListener("change", async () => {
    const f = file.files?.[0];
    file.value = "";   // (the same file can be chosen again)
    if (!f) return;
    const copy = f.size > COPY_MAX ? null : readCopy(await f.text().catch(() => ""), d.ruwat);
    if (!copy) { msg.textContent = t("That file is not a copy saved here. Its name begins with “wujuh-”."); return; }
    const was = countOf(d.now());
    d.put(withCopy(d.now(), copy));
    const is = countOf(d.now());
    msg.textContent = t("Brought in. New bookmarks: {0}. New saved sets: {1}.", is.bookmarks - was.bookmarks, is.sets - was.sets);
  });
  return { opened: () => void opened() };
}
