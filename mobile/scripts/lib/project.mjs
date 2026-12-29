// The generated native project: its app id, its version and how it is built. android.mjs (the debug build and its checks)
// and release.mjs (the signed build) build the Android project the same way, from here; ios.mjs asks for the id's check.
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { run } from "./adb.mjs";
import { applyAndroid } from "./resources.mjs";

const mobile = fileURLToPath(new URL("../../", import.meta.url));
const web = join(mobile, "..", "web");
export const androidDir = join(mobile, "android");
const json = (f) => JSON.parse(readFileSync(join(mobile, f), "utf8"));
export const config = () => json("capacitor.config.json");
export const appId = () => config().appId;
export const version = () => json("package.json").version;

/** The version is `version` in mobile/package.json, X.Y.Z, written nowhere else. Android compares builds by a whole number,
 *  versionCode = X * 10000 + Y * 100 + Z (1.0.0 is 10000), so a higher version always has a higher code while Y and Z stay
 *  below 100. Raise the version for every build given to anyone: a store refuses a code it has had. */
export function versionCode(v) {
  const m = /^(0|[1-9]\d*)\.(0|[1-9]\d?)\.(0|[1-9]\d?)$/.exec(v);
  const code = m ? m[1] * 10000 + m[2] * 100 + +m[3] : 0;
  if (!code || code > 2_100_000_000) throw new Error(`version "${v}" (mobile/package.json) is not X.Y.Z with Y and Z below 100`);
  return code;
}

/** android/app/build.gradle with that version in it (`cap add` writes 1 and "1.0"). */
export function withVersion(gradle, v) {
  const set = (src, line, value) => {
    if (src.match(line)?.length !== 1) throw new Error("android/app/build.gradle is not the one expected (the version is not in)");
    return src.replace(line, () => value);
  };
  return set(set(gradle, /\bversionCode \d+/g, `versionCode ${versionCode(v)}`), /\bversionName "[^"]*"/g, `versionName "${v}"`);
}

/** An iPhone build's number (CFBundleVersion), apart from the version: the UTC time it was made, YYYYMMDDHHMM. App Store
 *  Connect takes a number once, so a build it turns down is uploaded again, at the same version, as a later one. */
export const buildNumber = (at) => at.toISOString().replace(/\D/g, "").slice(0, 12);

/** ios/App/App.xcodeproj/project.pbxproj with that version and build number in it, in both its configurations (`cap add`
 *  writes 1.0 and 1). */
export function withIosVersion(pbxproj, v, build) {
  versionCode(v);   // refuses another shape of version
  if (!/^\d{12}$/.test(build)) throw new Error(`the build number "${build}" is not YYYYMMDDHHMM`);
  const set = (src, line, value) => {
    if (src.match(line)?.length !== 2) throw new Error("ios/App/App.xcodeproj is not the one expected (the version is not in)");
    return src.replace(line, () => value);
  };
  return set(set(pbxproj, /\bMARKETING_VERSION = [^;]*;/g, `MARKETING_VERSION = ${v};`), /\bCURRENT_PROJECT_VERSION = [^;]*;/g, `CURRENT_PROJECT_VERSION = ${build};`);
}

// where a generated project names its id
const NAMES = {
  android: { file: "app/build.gradle", lines: [/\bapplicationId\s*=?\s*"([^"]+)"/g, /\bnamespace\s*=?\s*"([^"]+)"/g] },
  ios: { file: "App/App.xcodeproj/project.pbxproj", lines: [/\bPRODUCT_BUNDLE_IDENTIFIER = "?([^";]+)"?;/g] },
};

/** `cap sync` leaves a project's id as `cap add` made it, so one generated for another id would build another app. */
export function checkAppId(platform, text, id) {
  const found = NAMES[platform].lines.map((line) => [...text.matchAll(line)].map((m) => m[1]));
  if (found.some((f) => !f.length)) throw new Error(`mobile/${platform} is not the project this expects: ${NAMES[platform].file} names no app id`);
  const other = found.flat().find((x) => x !== id);
  if (other) throw new Error(`mobile/${platform} was generated for the app id ${other}, and the app is ${id}. Move the folder out of the way (from the repo: mkdir -p mobile/build && mv mobile/${platform} mobile/build/${platform}-old) and run this again: \`cap add\` then makes a new one.`);
}

/** The check above on the project on disk, if there is one. */
export function checkGenerated(platform) {
  const dir = join(mobile, platform);
  if (!existsSync(dir)) return;
  const file = join(dir, NAMES[platform].file);
  checkAppId(platform, existsSync(file) ? readFileSync(file, "utf8") : "", appId());
}

/** The config inside a build that is given out: the right id, and the web view's devtools socket not forced on. Left
 *  unset, Capacitor turns it on in debuggable builds only (CapConfig.java, CAPInstanceDescriptor.swift), which is what the
 *  emulator checks read. */
export function checkReleaseConfig(config, id) {
  if (config.appId !== id) throw new Error(`release: the generated config is of ${config.appId}, not ${id}`);
  for (const p of ["android", "ios"])
    if (config[p]?.webContentsDebuggingEnabled === true) throw new Error(`release: ${p}.webContentsDebuggingEnabled is on; leave it unset in capacitor.config.json`);
}

/** The first address of the machine itself in a text, if there is one: what a build made for a test fetches from. */
export const localAddress = (text) => /\bhttps?:\/\/(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?(?![\w.-])/.exec(text)?.[0];

/** What is wrong with a built iPhone app that is to be given out, read off the .app itself: another id, name or version, not for the
 *  phone's processor, no privacy manifest or no answer on encryption, the test's probe or the test's site in it, or no
 *  readings. `privacy`: whether PrivacyInfo.xcprivacy is at the .app's root. */
export function appProblems({ info, archs, config, files, text, privacy }, { id, version, build, name }) {
  const out = [];
  const same = (what, is, want) => { if (is !== want) out.push(`${what} is ${is}, not ${want}`); };
  same("the id", info.CFBundleIdentifier, id);
  same("the name", info.CFBundleDisplayName, name);
  same("the version", info.CFBundleShortVersionString, version);
  same("the build number", info.CFBundleVersion, build);
  same("the processor", archs, "arm64");
  try { checkReleaseConfig(config, id); } catch (e) { out.push(e.message); }
  if (files.some((f) => /^ios-(probe\.js|test\.json)$/.test(f)) || text.includes("ios-probe.js")) out.push("the simulator test's probe is in it");
  if (!privacy) out.push("the privacy manifest is not in it");
  if (info.ITSAppUsesNonExemptEncryption !== false) out.push("Info.plist does not say that its encryption is exempt");
  if (localAddress(text)) out.push("its site is a local one: a web build of the simulator test");
  if (!files.includes("index.html") || !files.some((f) => /^data\/v\d+\/index\.json$/.test(f))) out.push("the page or its readings are not in it");
  return out;
}

/** The packages of package.json that are not installed at its version: a plugin added since the last `npm ci` would be left out
 *  of the app, and nothing would say so. */
export const missingPackages = (pkg, at) => Object.entries({ ...pkg.dependencies, ...pkg.devDependencies }).filter(([name, v]) => at(name) !== v).map(([name]) => name);
const installed = (name) => { const f = join(mobile, "node_modules", name, "package.json"); return existsSync(f) ? JSON.parse(readFileSync(f, "utf8")).version : null; };

export function toolDefaults() {
  process.env.JAVA_HOME ??= "/usr/lib/jvm/java-21-openjdk";
  process.env.ANDROID_HOME ??= join(homedir(), "Android", "Sdk");
}

/** The web build, `cap add` if there is no project, `cap sync`, and what is ours put into the generated files. */
export async function prepareAndroid({ say, buildWeb = true }) {
  checkGenerated("android");   // before the slow web build
  const step = async (name, cmd, args, cwd) => {
    say(name);
    const r = await run(cmd, args, { cwd });
    if (r.code !== 0) throw new Error(`${name} failed:\n${r.tail}`);
  };
  if (buildWeb) await step("npm run build:app", "npm", ["run", "build:app"], web);
  if (missingPackages(json("package.json"), installed).length) await step("npm ci", "npm", ["ci"], mobile);
  if (!existsSync(androidDir)) await step("npx cap add android", "npx", ["cap", "add", "android"], mobile);
  await step("npx cap sync android", "npx", ["cap", "sync", "android"], mobile);
  applyAndroid(androidDir);   // what is ours (mobile/resources/, lib/resources.mjs)
  const file = join(androidDir, "app", "build.gradle");
  writeFileSync(file, withVersion(readFileSync(file, "utf8"), version()));
}

export async function gradle(tasks, { say }) {
  say(`gradlew ${tasks.join(" ")}`);
  let g = await run("./gradlew", tasks, { cwd: androidDir }), ipv6Retry = false;
  if (g.code !== 0 && /Could not (find|resolve|GET)|404/.test(g.tail)) {
    // this machine: Google's Maven answers 404 over IPv4 and 200 over IPv6
    say("gradle could not fetch a dependency; retrying with -Djava.net.preferIPv6Addresses=true");
    ipv6Retry = true;
    g = await run("./gradlew", tasks, { cwd: androidDir, env: { JAVA_TOOL_OPTIONS: "-Djava.net.preferIPv6Addresses=true" } });
  }
  const line = (g.tail.split("\n").find((l) => /BUILD (SUCCESSFUL|FAILED)/.test(l)) ?? "no BUILD line").trim();
  return { ...g, line, ipv6Retry };
}
