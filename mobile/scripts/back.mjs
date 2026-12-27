// The Android Back button, on the phone or emulator that is connected (ANDROID_SERIAL where there are several), with real
// taps and real key presses. With a sheet open Back closes the sheet and the app stays; after a jump it goes back to the
// page before; with nothing left the app goes to the background, still running.
//   node scripts/back.mjs
// The app must be installed (a debug build) and the screen unlocked. Nothing is cleared and no setting of the phone is
// touched; the reader's place and settings are put back. Exit code 0 only if every step passed. The input it catches: a
// build without `withBack` (lib/resources.mjs), which leaves the app at the first press.
import { readFileSync } from "node:fs";
import { adb, pidOf, sh } from "./lib/adb.mjs";
import { connect, sleep } from "./lib/cdp.mjs";

const PKG = JSON.parse(readFileSync(new URL("../capacitor.config.json", import.meta.url), "utf8")).appId, PORT = 9334;

async function backCheck(cdp, pkg) {
  const inFront = () => sh("dumpsys activity activities | grep -m1 topResumedActivity=", { check: false }).includes(pkg);
  const until = async (f, ms = 6000) => { for (const t = Date.now(); Date.now() - t < ms; await sleep(100)) if (await f()) return true; return false; };
  const dpr = await cdp.ev("devicePixelRatio");
  const tap = (x, y) => sh(`input tap ${Math.round(x * dpr)} ${Math.round(y * dpr)}`);
  const middle = (id) => cdp.ev(`(() => { const r = document.getElementById('${id}').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()`);
  const back = () => sh("input keyevent 4");
  const isOpen = () => cdp.ev("document.getElementById('panel').classList.contains('open')");
  const page = () => cdp.ev("+new URLSearchParams(location.hash.slice(1)).get('p')");
  const out = { sheetOpened: false, sheetClosedByBack: false, stayedOpen: false, jumpUndone: false, toBackground: false, stillRunning: false };
  tap(...await middle("options-open"));   // (the foot line is always there)
  out.sheetOpened = await until(isOpen);
  await sleep(400);
  back();
  await sleep(700);
  out.stayedOpen = inFront();
  if (!out.stayedOpen) return { pass: false, ...out };   // the page is gone with the app: nothing more can be asked of it
  out.sheetClosedByBack = await until(async () => !(await isOpen()));
  // a jump by Go to is an entry of its own
  const was = await page(), to = was === 300 ? 301 : 300;
  for (const id of ["goto-open", "tab-page"]) { tap(...await middle(id)); await sleep(700); }
  await cdp.ev(`document.getElementById('goto-page').value = ${to}`);
  tap(...await middle("goto-go"));
  const jumped = await until(async () => (await page()) === to);
  await sleep(700);
  back();
  out.jumpUndone = jumped && await until(async () => (await page()) === was);
  // whatever was read before is behind it too: Back until the app is left, and it is left
  for (let i = 0; i < 12 && inFront(); i++) { back(); await sleep(700); }
  out.toBackground = !inFront();
  out.stillRunning = !!pidOf(pkg);
  return { pass: Object.values(out).every(Boolean), ...out };
}

async function open() {
  sh(`am force-stop ${PKG}`);
  await sleep(400);
  sh(`am start -W -n ${PKG}/.MainActivity`);
  let pid = null;
  for (let i = 0; i < 100 && !pid; i++) { pid = pidOf(PKG); if (!pid) await sleep(100); }
  if (!pid) throw new Error(`${PKG} did not start (is it installed, and the screen unlocked?)`);
  await sleep(600);
  adb(["forward", `tcp:${PORT}`, `localabstract:webview_devtools_remote_${pid}`]);
  const cdp = await connect(`http://localhost:${PORT}`);
  await cdp.waitFor("document.querySelectorAll('#pages .page svg path').length > 20", "a page drawn", 30_000);
  // (an app just installed opens on the introduction, web/src/tour.ts: skipped)
  await cdp.ev("document.querySelector('#tour [data-tour=skip]')?.click(); document.querySelector('#tour [data-tour=finish]')?.click();");
  await cdp.waitFor("!document.body.dataset.tour", "the introduction skipped", 30_000);
  return cdp;
}

let code = 1;
try {
  let cdp = await open();
  const was = await cdp.ev("({ hash: location.hash, kept: { ...localStorage } })");
  await sleep(1000);
  let r;
  try { r = await backCheck(cdp, PKG); } catch (e) { r = { pass: false, stopped: e.message }; }
  console.log(JSON.stringify(r));
  cdp.close();
  cdp = await open();
  await cdp.ev(`(() => { const was = ${JSON.stringify(was)}; localStorage.clear(); for (const k in was.kept) localStorage.setItem(k, was.kept[k]); history.replaceState(null, '', was.hash); location.reload(); })()`).catch(() => {});
  cdp.close();
  code = r.pass ? 0 : 1;
} catch (e) { console.error(e.message); } finally { adb(["forward", "--remove", `tcp:${PORT}`], { check: false }); }
process.exit(code);
