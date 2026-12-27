// The app's id and version and the release key's handling (lib/project.mjs, lib/signing.mjs), each with an input it
// refuses. `npm test` in mobile/.
import assert from "node:assert/strict";
import test from "node:test";
import { appId, appProblems, checkAppId, checkReleaseConfig, config, missingPackages, version, versionCode, withIosVersion, withVersion } from "./lib/project.mjs";
import { KEY_VARIABLES, aabSignArgs, apkSignArgs, keyFromEnv, redact } from "./lib/signing.mjs";

const ID = "io.github.eahmed234.wujuh";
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
  const one = "CURRENT_PROJECT_VERSION = 1;\n\t\t\t\tMARKETING_VERSION = 1.0;\n", out = withIosVersion(one + one, "1.2.3");
  assert.equal(out, (one + one).replaceAll("VERSION = 1;", "VERSION = 10203;").replaceAll("VERSION = 1.0;", "VERSION = 1.2.3;"));
  assert.equal(withIosVersion(out, "1.2.3"), out);
  for (const other of [one, one + one + one, (one + one).replace("MARKETING_VERSION", "OTHER")]) assert.throws(() => withIosVersion(other, "1.2.3"), /not the one expected/);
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
  const want = { id: ID, version: "1.2.3", code: 10203, name: "Wujūh" };
  const good = { info: { CFBundleIdentifier: ID, CFBundleDisplayName: "Wujūh", CFBundleShortVersionString: "1.2.3", CFBundleVersion: "10203" }, archs: "arm64", config: { appId: ID },
    files: ["index.html", "assets/app.js", "data/v6/index.json"], text: '<script src="/assets/app.js"></script> "https://al-mushaf.pages.dev"' };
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
