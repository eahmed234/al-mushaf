// The app's id and version, the release key's handling and what a release is refused for (lib/project.mjs, lib/signing.mjs,
// lib/gates.mjs), each with an input it refuses. `npm test` in mobile/.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { gate, gitProblems, gitState, liveProblems, localProblems, readingsProblems } from "./lib/gates.mjs";
import { appId, appProblems, buildNumber, checkAppId, checkReleaseConfig, config, missingPackages, version, versionCode, withIosVersion, withVersion } from "./lib/project.mjs";
import { KEY_VARIABLES, aabSignArgs, apkSignArgs, keyFromEnv, redact } from "./lib/signing.mjs";

const ID = "app.wujuh";
// app/build.gradle as `cap add android` makes it (Capacitor 9.1.0), the lines that matter
const GRADLE = (id) => `android {
    namespace = "${id}"
    defaultConfig {
        applicationId "${id}"
        versionCode 1
        versionName "1.0"
    }
}
`;

test("the version code grows with the version, and a version that would break that is refused", () => {
  assert.equal(versionCode("1.0.0"), 10000);
  const rising = ["0.0.1", "0.99.99", "1.0.0", "1.0.1", "1.0.99", "1.1.0", "1.99.99", "2.0.0"].map(versionCode);
  assert.deepEqual(rising, [...new Set(rising)].sort((a, b) => a - b));
  assert.ok(versionCode(version()) > 0, "mobile/package.json's own");
  for (const bad of [undefined, "1.0", "1.0.100", "1.100.0", "0.0.0", "1.0.0-beta", "01.0.0", "210001.0.0"])
    assert.throws(() => versionCode(bad), /is not X\.Y\.Z/, String(bad));
});

test("the version goes into build.gradle once however often; another shape is refused", () => {
  const out = withVersion(GRADLE(ID), "1.2.3");
  assert.equal(out, GRADLE(ID).replace("versionCode 1", "versionCode 10203").replace('versionName "1.0"', 'versionName "1.2.3"'));
  assert.equal(withVersion(out, "1.2.3"), out);
  for (const other of [GRADLE(ID).replace("versionCode 1", "versionCode computed()"), GRADLE(ID).replace('versionName "1.0"', ""), GRADLE(ID) + "versionCode 2\n"])
    assert.throws(() => withVersion(other, "1.2.3"), /not the one expected/);
});

test("the version goes into the Xcode project's two configurations; another shape is refused", () => {
  const one = "CURRENT_PROJECT_VERSION = 1;\n\t\t\t\tMARKETING_VERSION = 1.0;\n", n = "202612282031", out = withIosVersion(one + one, "1.2.3", n);
  assert.equal(out, (one + one).replaceAll("VERSION = 1;", `VERSION = ${n};`).replaceAll("VERSION = 1.0;", "VERSION = 1.2.3;"));
  assert.equal(withIosVersion(out, "1.2.3", n), out);
  for (const other of [one, one + one + one, (one + one).replace("MARKETING_VERSION", "OTHER")]) assert.throws(() => withIosVersion(other, "1.2.3", n), /not the one expected/);
  for (const bad of [undefined, "10203", "1.2.3"]) assert.throws(() => withIosVersion(one + one, "1.2.3", bad), /not YYYYMMDDHHMM/);
});

test("an iPhone build's number is its UTC time, so a later build of one version has a higher one", () => {
  assert.equal(buildNumber(new Date("2026-12-28T20:31:59.999Z")), "202612282031");
  const rising = ["2026-12-28T20:31:00Z", "2026-12-28T20:32:00Z", "2027-01-01T00:00:00Z"].map((t) => +buildNumber(new Date(t)));
  assert.deepEqual(rising, [...new Set(rising)].sort((a, b) => a - b));
});

test("a project generated for another id is refused, with what to do", () => {
  assert.equal(appId(), ID);
  checkAppId("android", GRADLE(ID), ID);
  checkAppId("ios", `PRODUCT_BUNDLE_IDENTIFIER = ${ID};\nPRODUCT_BUNDLE_IDENTIFIER = "${ID}";`, ID);
  assert.throws(() => checkAppId("android", GRADLE("dev.almushaf.app"), ID), /generated for the app id dev\.almushaf\.app.*mv mobile\/android /s);
  assert.throws(() => checkAppId("android", GRADLE(ID).replace(`applicationId "${ID}"`, 'applicationId "a.b"'), ID), /app id a\.b/);
  assert.throws(() => checkAppId("ios", `PRODUCT_BUNDLE_IDENTIFIER = ${ID};\nPRODUCT_BUNDLE_IDENTIFIER = a.b;`, ID), /app id a\.b.*mv mobile\/ios /s);
  assert.throws(() => checkAppId("android", "", ID), /names no app id/);
});

test("a release's config does not force the web view's debugging on", () => {
  checkReleaseConfig(config(), ID);
  assert.throws(() => checkReleaseConfig({ ...config(), android: { webContentsDebuggingEnabled: true } }, ID), /webContentsDebuggingEnabled is on/);
  assert.throws(() => checkReleaseConfig({ ...config(), ios: { webContentsDebuggingEnabled: true } }, ID), /ios\.webContentsDebuggingEnabled is on/);
  assert.throws(() => checkReleaseConfig({ appId: "dev.almushaf.app" }, ID), /is of dev\.almushaf\.app/);
});

test("an iPhone app that is not one to give out is refused, and why is said", () => {
  const want = { id: ID, version: "1.2.3", build: "202612282031", name: "Wujūh" };
  const good = { info: { CFBundleIdentifier: ID, CFBundleDisplayName: "Wujūh", CFBundleShortVersionString: "1.2.3", CFBundleVersion: "202612282031", ITSAppUsesNonExemptEncryption: false }, archs: "arm64", config: { appId: ID },
    files: ["index.html", "assets/app.js", "data/v6/index.json"], text: '<script src="/assets/app.js"></script> "https://al-mushaf.pages.dev"', privacy: true };
  assert.deepEqual(appProblems(good, want), []);
  const said = (change) => appProblems({ ...good, ...change }, want).join("; ");
  assert.match(said({ info: { ...good.info, CFBundleIdentifier: "a.b" } }), /^the id is a\.b/);
  assert.match(said({ info: { ...good.info, CFBundleShortVersionString: "1.0", CFBundleVersion: "1" } }), /the version is 1\.0.*the build number is 1,/);
  assert.match(said({ archs: "x86_64 arm64" }), /the processor/);
  assert.match(said({ config: { appId: ID, ios: { webContentsDebuggingEnabled: true } } }), /ios\.webContentsDebuggingEnabled is on/);
  assert.match(said({ files: [...good.files, "ios-probe.js"] }), /probe is in it/);
  assert.match(said({ text: '<script src="/ios-probe.js"></script>' }), /probe is in it/);
  assert.match(said({ text: '"http://localhost:8802"' }), /its site is a local one/);
  assert.match(said({ files: ["index.html"] }), /readings are not in it/);
  assert.match(said({ privacy: false }), /privacy manifest is not in it/);
  assert.match(said({ info: { ...good.info, ITSAppUsesNonExemptEncryption: undefined } }), /encryption is exempt/);
});

test("a plugin that is not installed, or at another version, is found", () => {
  const pkg = { dependencies: { a: "1.0.0", b: "2.0.0" }, devDependencies: { c: "3.0.0" } };
  assert.deepEqual(missingPackages(pkg, (n) => ({ a: "1.0.0", b: "2.0.0", c: "3.0.0" })[n]), []);
  assert.deepEqual(missingPackages(pkg, (n) => ({ a: "1.0.0", b: "1.9.0" })[n] ?? null), ["b", "c"]);
});

const ENV = { WUJUH_KEYSTORE: "/k/release.jks", WUJUH_KEYSTORE_PASSWORD: "store-secret", WUJUH_KEY_ALIAS: "the-alias", WUJUH_KEY_PASSWORD: "key-secret" };
const thrown = (f) => { try { f(); } catch (e) { return e.message; } assert.fail("nothing was thrown"); };

test("a missing variable is named, and no value is said", () => {
  assert.deepEqual(keyFromEnv({ ...ENV, HOME: "/h" }, () => true), ENV);
  for (const name of KEY_VARIABLES) for (const env of [{ ...ENV, [name]: "" }, { ...ENV, [name]: undefined }]) {
    const said = thrown(() => keyFromEnv(env, () => true));
    assert.ok(said.includes(name) && KEY_VARIABLES.every((n) => n === name || !new RegExp(`${n}\\b`).test(said)), said);
    for (const value of Object.values(ENV)) assert.ok(!said.includes(value), said);
  }
  assert.match(thrown(() => keyFromEnv({}, () => true)), new RegExp(KEY_VARIABLES.join(", ")));
  const said = thrown(() => keyFromEnv(ENV, () => false));
  assert.ok(/WUJUH_KEYSTORE names no file/.test(said) && !said.includes(ENV.WUJUH_KEYSTORE), said);
});

test("the passwords are on no command line, and a tool's output is shown without the four values", () => {
  for (const args of [apkSignArgs(ENV, "in.apk", "out.apk"), aabSignArgs(ENV, "in.aab", "out.aab")]) {
    const line = args.join(" ");
    assert.ok(!line.includes("store-secret") && !line.includes("key-secret"), line);
    assert.ok(line.includes("WUJUH_KEYSTORE_PASSWORD") && line.includes("WUJUH_KEY_PASSWORD") && line.includes(ENV.WUJUH_KEYSTORE), line);
  }
  const said = redact(Object.values(ENV).join(" | ") + " | store-secret", ENV);
  assert.equal(said, [...KEY_VARIABLES, "WUJUH_KEYSTORE_PASSWORD"].map((n) => `<${n}>`).join(" | "));
  // one value inside another is not left half shown
  assert.equal(redact("abc abcdef", { A: "abc", B: "abcdef" }), "<A> <B>");
});

test("a release is refused for a tree that is not clean or not pushed", () => {
  assert.deepEqual(gitProblems({ status: "", branches: "  origin/main\n" }), []);
  assert.match(gitProblems({ status: " M web/src/app.ts\n?? a\n?? b\n?? c\n", branches: "  origin/main\n" }).join(), /not clean \(4: web\/src\/app\.ts, a, b, …\)$/);
  assert.match(gitProblems({ status: "", branches: "" }).join(), /no branch of the remote/);
  // and git itself is asked those two things
  const dir = mkdtempSync(join(tmpdir(), "wujuh-git-")), git = (...a) => execFileSync("git", ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", ...a], { cwd: dir, stdio: "pipe" });
  try {
    git("init", "-q"); git("commit", "-q", "--allow-empty", "-m", "one");
    assert.equal(gitProblems(gitState(dir)).length, 1, "committed and not pushed");
    git("update-ref", "refs/remotes/origin/main", "HEAD");
    assert.deepEqual(gitProblems(gitState(dir)), []);
    writeFileSync(join(dir, "new"), "x");
    assert.match(gitProblems(gitState(dir)).join(), /not clean \(1: new\)/);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

test("a release is refused for an address of the build machine in the app", () => {
  const dir = mkdtempSync(join(tmpdir(), "wujuh-app-"));
  const put = (f, text) => writeFileSync(join(dir, f), text);
  try {
    mkdirSync(join(dir, "public"));
    assert.match(localProblems(dir).join(), /nothing was looked at/);
    // (web/src/app.ts's own pattern for a test host is in every build, and is no address)
    put("public/app.js", 'const a="https://al-mushaf.pages.dev",b=/^http:\\/\\/(localhost|127\\.0\\.0\\.1)(:\\d+)?$/,c="https://localhost.example.org"');
    put("capacitor.config.json", JSON.stringify(config()));
    assert.deepEqual(localProblems(dir), []);
    for (const address of ["http://localhost:8802", "http://127.0.0.1", "https://[::1]:5173"]) {
      put("public/test.js", `const site="${address}"`);
      assert.deepEqual(localProblems(dir), [`public/test.js holds the local address ${address}`]);
    }
    put("public/test.js", "");
    put("capacitor.config.json", JSON.stringify({ ...config(), server: { url: "http://localhost:5173" } }));
    assert.match(localProblems(dir).join(), /^capacitor\.config\.json holds the local address/);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

const INDEX = (change = {}) => ({ schema: 6, build: { commit: "a" }, font: 1, parts: [{ text: { file: "text/a" }, stop: { file: "stop/a" } }],
  layouts: { l: { pages: [{ file: "l/p" }], options: {} } }, more: { shawahid: { file: "more/s" } }, ...change });

test("a release is refused where the app's readings are not the live site's", async () => {
  assert.deepEqual(readingsProblems(INDEX(), INDEX({ build: { commit: "b", version: "6.1.0" } })), []);
  const other = INDEX({ parts: [{ text: { file: "text/b" }, stop: { file: "stop/a" } }] });
  assert.match(readingsProblems(INDEX(), other).join(), /1 of its 4 files are not in the app/);
  assert.match(readingsProblems(INDEX(), INDEX({ font: 2 })).join(), /the index is not/);
  assert.match(readingsProblems(INDEX(), INDEX({ schema: 7 })).join(), /schema 6 and the live site's of 7/);
  const dir = mkdtempSync(join(tmpdir(), "wujuh-data-"));
  try {
    mkdirSync(join(dir, "data/v6"), { recursive: true });
    writeFileSync(join(dir, "data/v6/index.json"), JSON.stringify(INDEX()));
    const site = (answer) => liveProblems(dir, { origin: "https://site.example", get: async (url) => { assert.equal(url, "https://site.example/data/v6/index.json"); return answer(); } });
    assert.deepEqual(await site(() => new Response(JSON.stringify(INDEX()))), []);
    assert.match((await site(() => new Response(JSON.stringify(other)))).join(), /not the live site's/);
    assert.match((await site(() => new Response("", { status: 404 }))).join(), /could not be compared: .* answers 404/);
    assert.match((await site(() => { throw new Error("offline"); })).join(), /could not be compared: offline/);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

test("a reason refuses the build unless it is forced, and then it is said", () => {
  const said = [], say = (s) => said.push(s);
  assert.deepEqual(gate([], false, say), []);
  assert.throws(() => gate(["one", "two"], false, say), /refused:\n  one\n  two\n.*--force/);
  assert.deepEqual(said, []);
  assert.deepEqual(gate(["one", "two"], true, say), ["one", "two"]);
  assert.deepEqual(said, ["--force: not refused, though one", "--force: not refused, though two"]);
});
