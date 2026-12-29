// The signed release build, an APK and an AAB: web build, cap add/sync, assembleRelease and bundleRelease, then
// apksigner and jarsigner with the key of the four WUJUH_ variables (lib/signing.mjs). No emulator and no checks on one.
//   node scripts/release.mjs [--force]        → build/release/wujuh-<version>.apk and .aab
// Refused (lib/gates.mjs): a tree that is not clean and pushed, a local address in the app, readings that are not the live
// site's. `--force` builds all the same and says what it let through.
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync } from "node:fs";
import { delimiter, join } from "node:path";
import { fileURLToPath } from "node:url";
import { run } from "./lib/adb.mjs";
import { androidDir, appId, checkReleaseConfig, gradle, prepareAndroid, toolDefaults, version } from "./lib/project.mjs";
import { gate, gitProblems, gitState, liveProblems, localProblems } from "./lib/gates.mjs";
import { KEY_VARIABLES, aabSignArgs, apkSignArgs, keyFromEnv, redact } from "./lib/signing.mjs";

const out = fileURLToPath(new URL("../build/release/", import.meta.url));
const say = (s) => console.log(`release: ${s}`);

async function main() {
  const args = process.argv.slice(2), force = args.includes("--force");
  if (args.some((a) => a !== "--force")) throw new Error(`release: no such option: ${args.filter((a) => a !== "--force").join(" ")}`);
  const key = keyFromEnv(process.env);   // before anything is built
  // npm, cap and Gradle do not need them, so they never see them
  for (const k of KEY_VARIABLES) delete process.env[k];
  toolDefaults();
  const tools = join(process.env.ANDROID_HOME, "build-tools");
  const newest = existsSync(tools) ? readdirSync(tools).sort((a, b) => a.localeCompare(b, "en", { numeric: true })).at(-1) : undefined;
  const apksigner = join(tools, newest ?? "", "apksigner"), jarsigner = join(process.env.JAVA_HOME, "bin", "jarsigner");
  for (const t of [apksigner, jarsigner]) if (!existsSync(t)) throw new Error(`release: there is no ${t} (ANDROID_HOME, JAVA_HOME)`);

  const apk = join(out, `wujuh-${version()}.apk`), aab = join(out, `wujuh-${version()}.aab`);
  mkdirSync(out, { recursive: true });
  for (const f of [apk, aab]) rmSync(f, { force: true });   // a failed run leaves no earlier build to be taken for its own

  const skipped = gate(gitProblems(gitState(fileURLToPath(new URL("../../", import.meta.url)))), force, say);
  delete process.env.VITE_SITE_ORIGIN;   // the app is built for the live site, whatever a test left set
  await prepareAndroid({ say });
  const assets = join(androidDir, "app", "src", "main", "assets");
  checkReleaseConfig(JSON.parse(readFileSync(join(assets, "capacitor.config.json"), "utf8")), appId());
  skipped.push(...gate([...localProblems(assets), ...await liveProblems(join(assets, "public"))], force, say));
  // (clean: built over an older tree the APK keeps the room of files taken out, mobile/README.md)
  const g = await gradle(["clean", "assembleRelease", "bundleRelease"], { say });
  await run("./gradlew", ["--stop"], { cwd: androidDir });
  if (g.code !== 0) throw new Error(`release: gradle failed: ${g.line}\n${g.tail.split("\n").slice(-40).join("\n")}`);

  const built = join(androidDir, "app", "build", "outputs");
  const signing = { WUJUH_KEYSTORE_PASSWORD: key.WUJUH_KEYSTORE_PASSWORD, WUJUH_KEY_PASSWORD: key.WUJUH_KEY_PASSWORD,
    PATH: join(process.env.JAVA_HOME, "bin") + delimiter + process.env.PATH };   // (apksigner runs `java`)
  const sign = async (tool, args) => {
    const r = await run(tool, args, { env: signing });
    if (r.code !== 0) throw new Error(`release: signing failed:\n${redact(r.tail, key)}`);
  };
  await sign(apksigner, apkSignArgs(key, join(built, "apk", "release", "app-release-unsigned.apk"), apk));
  await sign(jarsigner, aabSignArgs(key, join(built, "bundle", "release", "app-release.aab"), aab));
  say(`${appId()} ${version()}, signed:\n  ${apk}\n  ${aab}`);
  if (skipped.length) say(`built with --force, though:\n  ${skipped.join("\n  ")}`);
}

main().catch((e) => { console.error(e.message); process.exit(1); });
