// Small helpers around adb, Gradle and the emulator (no dependencies).
import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { homedir, userInfo } from "node:os";
import { join } from "node:path";
import { sleep } from "./cdp.mjs";

export const ANDROID_HOME = process.env.ANDROID_HOME ?? join(homedir(), "Android", "Sdk");
export const ADB = join(ANDROID_HOME, "platform-tools", "adb");
export const EMULATOR = join(ANDROID_HOME, "emulator", "emulator");

/** Evidence files never carry the user's home path. */
export const san = (s) => String(s).replaceAll(homedir(), "/home/<user>").replace(/\/home\/(?!<user>)[^/\s"]+/g, "/home/<user>").replaceAll(userInfo().username, "<user>");

/** Until Android's own system answers again after a restart, 100 s at most (`ensureEmulator` says when it restarts). */
const SYSTEM_BACK = "for i in $(seq 100); do pm path android >/dev/null 2>&1 && service check connectivity | grep -q ': found' && [ -n \"$(pidof com.android.systemui)\" ] && break; sleep 1; done; sleep 5";

export function adb(args, { binary = false, input, check = true } = {}) {
  const go = () => spawnSync(ADB, args, { input, maxBuffer: 1 << 30, encoding: binary ? "buffer" : "utf8" });
  let r = go();
  if (check && r.status !== 0 && /Can't find service|Failure calling service [\w.]+: Broken pipe/.test(String(r.stderr) + r.stdout)) { spawnSync(ADB, ["shell", SYSTEM_BACK]); r = go(); }
  if (check && r.status !== 0) throw new Error(`adb ${args.join(" ")} failed (${r.status}): ${san(r.stderr || r.stdout)}`);
  return binary ? r.stdout : (r.stdout ?? "").replace(/\r/g, "");
}
export const sh = (cmd, opts) => adb(["shell", cmd], opts).trim();
/** The emulators attached. A phone is never one of them: these checks turn airplane mode on, uninstall the app and clear its data. */
export const emulatorsIn = (list) => list.split("\n").map((l) => l.match(/^(emulator-\d+)\tdevice$/)?.[1]).filter(Boolean);
export const devices = () => emulatorsIn(adb(["devices"]));
/** Every adb call of this process goes to an emulator, the one attached or the one that will be booted (adb reads
 *  ANDROID_SERIAL), whatever phone is connected too. */
export function onlyEmulator() { process.env.ANDROID_SERIAL = devices()[0] ?? "emulator-5554"; }
export const pidOf = (pkg) => sh(`pidof ${pkg}`, { check: false }).split(/\s+/)[0] || null;

/** Run a command, stream its output to a log file path (callback), resolve with {code, tail}. */
export function run(cmd, args, { cwd, env, onLine } = {}) {
  return new Promise((ok) => {
    const p = spawn(cmd, args, { cwd, env: { ...process.env, ...env } });
    let tail = "";
    const eat = (d) => { const s = d.toString(); tail = (tail + s).slice(-20000); onLine?.(s); };
    p.stdout.on("data", eat); p.stderr.on("data", eat);
    p.on("close", (code) => ok({ code, tail }));
  });
}

/** Boot the AVD headless if no emulator is attached; wait until the system has stopped restarting. `-feature
 *  -GLDirectMem`: on this machine's emulator (37.3.10, Android 17 image) surfaceflinger aborts in RegionSampling
 *  ("!hasReadColorBufferDma") a few seconds after boot and restarts the whole framework every ~25 s, so no app can be
 *  launched; with GLDirectMem off it does not. The same abort can still come once in a while when the app is stopped
 *  and Android saves its picture for the recent apps (TaskSnapshotPersister, in the log of 2026-12-24): then "Can't
 *  find service: …" (or, where it dies under the command, "Failure calling service …: Broken pipe") is answered, and `adb` waits for the system and asks once more; a check it was in the middle of still
 *  fails. That is no fault of the app; run it again (`--only`). (adb
 *  screencap still aborts surfaceflinger: the screenshots here come from the web view through devtools instead.) */
export async function ensureEmulator(avd = "almushaf", log = console.log) {
  let started = false;
  if (!devices().length) {
    if (!existsSync(EMULATOR)) throw new Error(`no emulator at ${san(EMULATOR)}`);
    log(`booting AVD ${avd} headless…`);
    const p = spawn(EMULATOR, ["-avd", avd, "-no-window", "-no-audio", "-no-boot-anim", "-gpu", "swiftshader_indirect", "-no-snapshot", "-feature", "-GLDirectMem"], { detached: true, stdio: "ignore" });
    p.unref();
    started = true;
    for (let i = 0; i < 200 && !devices().length; i++) await sleep(1000);
  }
  onlyEmulator();
  for (let i = 0; i < 200; i++) { if (sh("getprop sys.boot_completed", { check: false }) === "1") break; await sleep(2000); }
  if (sh("getprop sys.boot_completed", { check: false }) !== "1") throw new Error("the emulator did not finish booting");
  // stable: system_server keeps one pid for 30 s and the package manager answers
  let last = "", since = Date.now();
  for (let i = 0; i < 120; i++) {
    const pid = sh("pidof system_server", { check: false });
    if (pid !== last) { last = pid; since = Date.now(); }
    if (pid && Date.now() - since > 30_000 && sh("pm path android", { check: false }).startsWith("package:")) return { started };
    await sleep(2000);
  }
  throw new Error("the emulator's system server kept restarting");
}

export function airplane(on) {
  sh(`cmd connectivity airplane-mode ${on ? "enable" : "disable"}`);
}
