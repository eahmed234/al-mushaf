// The app for a real iPhone, unsigned: the web build as it ships, cap add/sync, the version, a Release build for the device,
// and the .app packed as an .ipa. On a Mac with Xcode (.github/workflows/ios.yml runs it after the simulator's checks).
//   node scripts/ipa.mjs [--no-web]        → build/release/wujuh-<version>-unsigned.ipa
// An iPhone opens only what an Apple account has signed: this file is signed by whoever installs it (mobile/README.md, "On an
// iPhone"). No secret is used here. Needs web/public/ and mobile/node_modules, as scripts/ios.mjs.
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { appId, appProblems, buildNumber, checkGenerated, config, version, withIosVersion } from "./lib/project.mjs";
import { applyIos } from "./lib/resources.mjs";
import { run, san } from "./lib/simctl.mjs";

const mobile = join(dirname(fileURLToPath(import.meta.url)), "..");
const web = join(mobile, "..", "web"), iosDir = join(mobile, "ios"), build = join(mobile, "build", "ios-release"), out = join(mobile, "build", "release");
const say = (s) => console.log(`ipa: ${s}`);
async function must(what, cmd, args, opts) {
  say(what);
  const r = await run(cmd, args, opts);
  if (r.code !== 0) throw new Error(`ipa: ${what} failed (${r.code}):\n${r.tail.split("\n").slice(-60).join("\n")}`);
  return r.tail;
}

async function main() {
  const ipa = join(out, `wujuh-${version()}-unsigned.ipa`), number = buildNumber(new Date());
  mkdirSync(out, { recursive: true });
  rmSync(ipa, { force: true });   // a failed run leaves no earlier build to be taken for its own
  rmSync(build, { recursive: true, force: true });
  // (scripts/ios.mjs leaves a web build whose site is the Mac itself: this one is built again, for the live site)
  if (!process.argv.includes("--no-web")) await must("vite build --mode app", "npx", ["vite", "build", "--mode", "app"], { cwd: web, env: { VITE_SITE_ORIGIN: "" } });
  checkGenerated("ios");
  if (!existsSync(iosDir)) await must("npx cap add ios", "npx", ["cap", "add", "ios"], { cwd: mobile });
  await must("npx cap sync ios", "npx", ["cap", "sync", "ios"], { cwd: mobile });   // (it empties public/ first: the test's probe goes)
  applyIos(iosDir);
  const project = join(iosDir, "App", "App.xcodeproj", "project.pbxproj");
  writeFileSync(project, withIosVersion(readFileSync(project, "utf8"), version(), number));

  await must("xcodebuild (iPhone, Release, unsigned)", "xcodebuild", ["-project", join(iosDir, "App", "App.xcodeproj"), "-scheme", "App", "-configuration", "Release",
    "-destination", "generic/platform=iOS", "-derivedDataPath", join(build, "dd"), "CODE_SIGNING_ALLOWED=NO", "CODE_SIGNING_REQUIRED=NO", "CODE_SIGN_IDENTITY=", "build"]);
  const app = join(build, "dd", "Build", "Products", "Release-iphoneos", "App.app");
  const info = JSON.parse(await must("reading the app's Info.plist", "plutil", ["-convert", "json", "-o", "-", join(app, "Info.plist")]));
  const archs = (await must("reading what the program runs on", "lipo", ["-archs", join(app, info.CFBundleExecutable)])).trim();
  const pub = join(app, "public"), files = readdirSync(pub, { recursive: true, withFileTypes: true }).filter((e) => e.isFile()).map((e) => relative(pub, join(e.parentPath, e.name)));
  const problems = appProblems({ info, archs, config: JSON.parse(readFileSync(join(app, "capacitor.config.json"), "utf8")), files, privacy: existsSync(join(app, "PrivacyInfo.xcprivacy")),
    text: files.filter((f) => /\.(html|js)$/.test(f)).map((f) => readFileSync(join(pub, f), "utf8")).join("\n") }, { id: appId(), version: version(), build: number, name: config().appName });
  if (problems.length) throw new Error(`ipa: the app is not one to give out:\n  ${problems.join("\n  ")}`);

  cpSync(app, join(build, "Payload", "App.app"), { recursive: true, verbatimSymlinks: true });
  await must("packing", "zip", ["-qry", ipa, "Payload"], { cwd: build });
  say(`${appId()} ${version()} (build ${number}), unsigned, ${archs}, ${(statSync(ipa).size / 1e6).toFixed(1)} MB:\n  ${san(ipa)}`);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) main().catch((e) => { console.error(san(e.message)); process.exit(1); });
