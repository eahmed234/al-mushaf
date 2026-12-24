// Small helpers around xcrun simctl, xcodebuild and the run's output (no dependencies). Mac only, except `san`/`run`.
import { spawn, spawnSync } from "node:child_process";
import { homedir, userInfo } from "node:os";

export const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));

/** Evidence files never carry a user name or home path: /Users/<name>/ and /home/<name>/ become <user>. */
export const san = (s) => String(s)
  .replaceAll(homedir(), "/Users/<user>")
  .replace(/\/(Users|home)\/(?!<user>)[^/\s"'\\]+/g, "/$1/<user>")
  .replaceAll(userInfo().username, "<user>");

/** xcrun with arguments; stdout as text. Throws on a non-zero exit unless check is false, and when it runs over `timeout` ms. */
export function xc(args, { check = true, binary = false, timeout } = {}) {
  const r = spawnSync("xcrun", args, { encoding: binary ? "buffer" : "utf8", maxBuffer: 1 << 28, timeout, killSignal: "SIGKILL" });
  if (r.error?.code === "ETIMEDOUT") throw new Error(`xcrun ${args.slice(0, 2).join(" ")} did not answer in ${timeout / 1000} s`);
  if (check && r.status !== 0) throw new Error(`xcrun ${args.join(" ")} failed (${r.status}): ${san(r.stderr || r.stdout)}`);
  return binary ? r.stdout : (r.stdout ?? "");
}

/** The simulator's screen as a PNG. `simctl io screenshot` can stall for a minute on GitHub's Macs: a try that does
 *  is ended and made again, three in all (under the wait of ios-test/probe.js's `shot`). */
export function screenshot(udid, file, { tries = 3, timeout = 40_000 } = {}) {
  for (let i = 1; ; i++) {
    try { xc(["simctl", "io", udid, "screenshot", "--type=png", file], { timeout }); return; }
    catch (e) { if (i >= tries) throw new Error(`no screenshot of the simulator in ${tries} tries: ${e.message}`); }
  }
}

/** Run a command, resolve with {code, tail} (the last 20 kB of its output); onLine sees every chunk. */
export function run(cmd, args, { cwd, env, onLine } = {}) {
  return new Promise((ok) => {
    const p = spawn(cmd, args, { cwd, env: { ...process.env, ...env } });
    let tail = "";
    const eat = (d) => { const s = d.toString(); tail = (tail + s).slice(-20000); onLine?.(s); };
    p.stdout.on("data", eat); p.stderr.on("data", eat);
    p.on("error", (e) => { tail += String(e); ok({ code: 127, tail }); });
    p.on("close", (code) => ok({ code, tail }));
  });
}

/** The simulator to use: the newest iOS runtime's "iPhone 18 Pro" if there is one, else its first iPhone that is not
 *  a foldable ("iPhone Duo"). Creates one if the runtime has none. Returns {udid, name, runtime}. */
export function pickDevice() {
  const devices = JSON.parse(xc(["simctl", "list", "devices", "available", "-j"])).devices;
  const ver = (k) => (/iOS-(\d+)-(\d+)/.exec(k) || []).slice(1).map(Number);
  const runtimes = JSON.parse(xc(["simctl", "list", "runtimes", "-j"])).runtimes.filter((r) => r.isAvailable && /^iOS$/.test(r.platform ?? "iOS") && /SimRuntime\.iOS-/.test(r.identifier));
  runtimes.sort((a, b) => { const x = ver(a.identifier), y = ver(b.identifier); return y[0] - x[0] || y[1] - x[1]; });
  for (const rt of runtimes) {
    const list = (devices[rt.identifier] ?? []).filter((d) => /^iPhone/.test(d.name) && !/Duo/.test(d.name));
    const d = list.find((x) => x.name === "iPhone 18 Pro") ?? list[0];
    if (d) return { udid: d.udid, name: d.name, runtime: `${rt.name} (${rt.buildversion ?? rt.version})` };
  }
  if (runtimes.length) {
    const rt = runtimes[0];
    const type = JSON.parse(xc(["simctl", "list", "devicetypes", "-j"])).devicetypes.find((t) => /iPhone/.test(t.name) && !/Duo/.test(t.name));
    const udid = xc(["simctl", "create", "almushaf-test", type.identifier, rt.identifier]).trim();
    return { udid, name: type.name, runtime: `${rt.name} (${rt.buildversion ?? rt.version})`, created: true };
  }
  throw new Error(`no available iOS simulator runtime: ${san(xc(["simctl", "list", "runtimes"], { check: false }))}`);
}
