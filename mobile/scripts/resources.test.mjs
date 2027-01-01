// What the scripts put into the generated projects (lib/resources.mjs, resources/), each with an input it refuses. None of
// this builds anything. `npm test` in mobile/.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { decodePng } from "../../web/scripts/icons.ts";
import { LANG_NAMES } from "../../web/src/lang.ts";
import { sendFile } from "../../web/src/send.ts";
import { CapacitorStorage } from "../../web/src/store.ts";
import { applyAndroid, withBack, withErrorPage, withExemptEncryption, withLanguages, withLaunchGround, withManifest, withPrivacy, withoutAnyOrigin, withoutArmv7 } from "./lib/resources.mjs";
import { config } from "./lib/project.mjs";

const mine = (f) => fileURLToPath(new URL(`../resources/${f}`, import.meta.url));
const read = (f) => readFileSync(mine(f), "utf8");
const web = (f) => readFileSync(fileURLToPath(new URL(`../../web/${f}`, import.meta.url)), "utf8");

const MANIFEST = `<manifest>
    <application
        android:allowBackup="true"
        android:icon="@mipmap/ic_launcher">
        <provider><meta-data android:resource="@xml/file_paths"></meta-data></provider>
    </application>
</manifest>
`;
const ACTIVITY = `public class MainActivity extends BridgeActivity {
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
    }
}
`;

test("the manifest names the backup rules and the languages once; another shape is refused", () => {
  const out = withManifest(MANIFEST);
  for (const a of ['dataExtractionRules="@xml/data_extraction_rules"', 'fullBackupContent="@xml/backup_rules"', 'localeConfig="@xml/locales_config"'])
    assert.equal(out.split(`android:${a}`).length, 2, a);
  assert.equal(withManifest(out), out);
  for (const other of [MANIFEST.replace("<application", "<app"), MANIFEST.replace('allowBackup="true"', 'allowBackup="false"'), MANIFEST.replace("@xml/file_paths", "@xml/other"),
    MANIFEST.replace("android:icon", 'android:localeConfig="@xml/theirs" android:icon')]) assert.throws(() => withManifest(other), /not the one expected/);
});

/** Whether a file at `path` under the app's files/ is left out by a backup file's rules, in each of its sections. */
const leftOut = (xml, path) => (xml.match(/<(cloud-backup|device-transfer|full-backup-content)>[\s\S]*?<\/\1>/g) ?? [""])
  .every((section) => [...section.matchAll(/<exclude domain="file" path="([^"]+)"/g)].some((m) => path.startsWith(m[1])));

test("a backup leaves out the synced readings, where the app really puts them", async () => {
  const written = [];
  await new CapacitorStorage({ writeFile: async (o) => written.push(o) }).put("state.json", new Uint8Array(1));
  const [{ directory, path }] = written;
  assert.equal(directory, "LIBRARY_NO_CLOUD", "the app's files/ on Android, which the rules call domain \"file\"");
  for (const f of ["android/res/xml/data_extraction_rules.xml", "android/res/xml/backup_rules.xml"]) {
    assert.ok(leftOut(read(f), path), `${f} keeps ${path}`);
    assert.ok(!leftOut(read(f), "settings.json"), `${f} leaves out everything`);
    assert.ok(!leftOut(read(f).replaceAll('path="readings/"', 'path="other/"'), path));
  }
});

test("Android and iOS are told the interface's own languages", () => {
  const want = Object.keys(LANG_NAMES).sort();
  const android = (xml) => [...xml.matchAll(/<locale android:name="(\w+)"/g)].map((m) => m[1]).sort();
  assert.deepEqual(android(read("android/res/xml/locales_config.xml")), want);
  assert.deepEqual([...withLanguages("<dict>\n</dict>\n</plist>").matchAll(/<string>(\w+)<\/string>/g)].map((m) => m[1]).sort(), want);
});

test("what may be shared is the cache, which is where a shared file is written", async () => {
  const written = [];
  await sendFile("a.json", "{}", { share: { share: async () => ({}) }, files: { writeFile: async (o) => (written.push(o), { uri: "file:///a.json" }) } });
  assert.equal(written[0].directory, "CACHE");
  assert.deepEqual([...read("android/res/xml/file_paths.xml").matchAll(/<([a-z-]+-path|root-path) /g)].map((m) => m[1]), ["cache-path"]);
});

/** The first Chromium that has each of the newer things the reader may use; the floor is the newest the page does use. */
const NEEDS = [[/\d(?:d|s|l)vh\b/, 108], [/:has\(/, 105], [/\.findLast(?:Index)?\(/, 97], [/Object\.hasOwn\(/, 93]];
const floor = (sources) => Math.max(0, ...NEEDS.filter(([uses]) => uses.test(sources)).map(([, v]) => v));

test("an older web view than the reader needs is shown the error page", () => {
  const sources = [web("index.html"), web("src/tokens.css"), web("src/app.css"), ...readdirSync(fileURLToPath(new URL("../../web/src", import.meta.url)), { recursive: true }).filter((f) => f.endsWith(".ts")).map((f) => web(`src/${f}`))].join("\n");
  const min = config().android.minWebViewVersion;
  assert.equal(floor("body { height: 100dvh }"), 108);
  assert.ok(floor(sources) > 0 && min >= floor(sources), `android.minWebViewVersion is ${min} and the reader needs ${floor(sources)}`);
  const out = withErrorPage(JSON.stringify(config()));
  assert.equal(JSON.parse(out).server.errorPath, "webview.html");
  assert.equal(withErrorPage(out), out);
  assert.throws(() => withErrorPage(JSON.stringify({ appId: "a" })), /minWebViewVersion/);
  assert.throws(() => withErrorPage(JSON.stringify({ ...config(), server: { errorPath: "x.html" } })), /another server\.errorPath/);
  const page = read("android/webview.html");
  assert.ok(!/<script/i.test(page) && /lang="en"/.test(page) && /lang="ar" dir="rtl"/.test(page));
});

test("the splash has its own colours in dark mode, and the icon a layer for a themed one", () => {
  const colours = (f) => Object.fromEntries([...read(f).matchAll(/<color name="(\w+)">(#\w+)</g)].map((m) => [m[1], m[2]]));
  const day = colours("android/res/values/mushaf_colors.xml"), night = colours("android/res/values-night/mushaf_colors.xml");
  const used = [...(read("android/res/drawable/splash.xml") + read("android/res/drawable/splash_mark.xml") + read("android/res/values/styles.xml")).matchAll(/@color\/(mushaf_splash_\w+)/g)].map((m) => m[1]);
  assert.ok(used.length >= 3);
  for (const name of used) assert.ok(day[name] && night[name] && day[name] !== night[name], name);
  // (the bars' icons stay dark once the app is up, so what is behind them does not turn dark with the phone)
  assert.ok(!("mushaf_ground" in night));
  for (const f of ["ic_launcher", "ic_launcher_round"]) assert.match(read(`android/res/mipmap-anydpi-v26/${f}.xml`), /<monochrome android:drawable="@mipmap\/ic_launcher_foreground"\/>/);
});

test("the activity gets Back and the launch colour once; another shape is refused", () => {
  const out = withLaunchGround(withBack(ACTIVITY));
  assert.equal(withLaunchGround(withBack(out)), out);
  assert.equal(out.split("setBackgroundColor(getColor(R.color.mushaf_splash_ground))").length, 2);
  assert.equal(out.split("new androidx.activity.OnBackPressedCallback(").length, 2);
  for (const other of [ACTIVITY.replace("EdgeToEdge.enable(this);", ""), ACTIVITY.replace("super.onCreate", "setBackgroundColor(0); super.onCreate")])
    assert.throws(() => withLaunchGround(other), /launch colour is not in/);
});

/** Whether Back is the app's only while the page has somewhere to go back to (and before Android 12, where leaving closes it). */
const whileNeeded = (java) => /OnBackPressedCallback\(leavingIsOurs\)/.test(java) && /doUpdateVisitedHistory[\s\S]*?setEnabled\(leavingIsOurs \|\| view\.canGoBack\(\)\)/.test(java);

test("Back follows the page's history; a project made with the always-on callback is brought up to it", () => {
  const before = ACTIVITY.replace("EdgeToEdge.enable(this);\n", `EdgeToEdge.enable(this);

        // Back (mobile/scripts/lib/resources.mjs)
        getOnBackPressedDispatcher().addCallback(this, new androidx.activity.OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                moveTaskToBack(true);
            }
        });
`);
  assert.ok(!whileNeeded(before));
  assert.ok(whileNeeded(withBack(ACTIVITY)));
  const after = withBack(before);
  assert.ok(whileNeeded(after) && !after.includes("OnBackPressedCallback(true)"), after);
  assert.equal(after, withBack(ACTIVITY));
  assert.throws(() => withBack(ACTIVITY.replace("super.onCreate", "OnBackPressed(); super.onCreate")), /Back is not in/);
});

test("the listing's icon is a full opaque square of 512 with the app's mark", () => {
  const icon = decodePng(readFileSync(mine("play/icon-512.png"))), big = decodePng(readFileSync(mine("ios/AppIcon-1024.png")));
  /** How far, on average, a picture is from the 1024 px icon halved. */
  const off = (p) => {
    let sum = 0;
    for (let y = 0; y < 512; y++) for (let x = 0; x < 512; x++) for (let k = 0; k < 3; k++) {
      const at = (dx, dy) => big.data[((2 * y + dy) * 1024 + 2 * x + dx) * big.channels + k];
      sum += Math.abs(p.data[(y * 512 + x) * p.channels + k] - (at(0, 0) + at(1, 0) + at(0, 1) + at(1, 1)) / 4);
    }
    return sum / (512 * 512 * 3);
  };
  const square = (p) => p.width === 512 && p.height === 512 && p.channels === 3 && off(p) < 2;
  assert.ok(square(icon), `${icon.width}x${icon.height}, ${icon.channels} channels, ${off(icon)} off`);
  // the web's own icon has rounded, clear corners
  assert.ok(!square(decodePng(readFileSync(fileURLToPath(new URL("../../web/icons/icon-512.png", import.meta.url))))));
});

test("a generated Android project gets all of it, and again without harm", () => {
  const root = mkdtempSync(join(tmpdir(), "wujuh-android-")), main = join(root, "app", "src", "main");
  const put = (f, text = "") => { mkdirSync(join(main, f, ".."), { recursive: true }); writeFileSync(join(main, f), text); };
  const at = (f) => readFileSync(join(main, f), "utf8");
  try {
    put("AndroidManifest.xml", MANIFEST);
    put("assets/capacitor.config.json", JSON.stringify(config()));
    put("assets/public/index.html");
    put("java/a/MainActivity.java", ACTIVITY);
    put("res/values/styles.xml"); put("res/values/ic_launcher_background.xml");
    put("res/mipmap-anydpi-v26/ic_launcher.xml", "@mipmap/ic_launcher_foreground @color/ic_launcher_background");
    put("res/mipmap-anydpi-v26/ic_launcher_round.xml");
    put("res/xml/file_paths.xml", "<external-path/>");
    put("res/xml/config.xml", '<widget>\n  <access origin="*" />\n</widget>\n');
    put("res/drawable/ic_launcher_background.xml", "<vector/>"); put("res/drawable-v24/ic_launcher_foreground.xml", "<vector/>");
    put("res/drawable-port-hdpi/splash.png");
    applyAndroid(root);
    const once = [at("AndroidManifest.xml"), at("java/a/MainActivity.java"), at("assets/capacitor.config.json")];
    applyAndroid(root);
    assert.deepEqual([at("AndroidManifest.xml"), at("java/a/MainActivity.java"), at("assets/capacitor.config.json")], once);
    assert.equal(at("res/xml/config.xml"), "<widget>\n</widget>\n");
    assert.equal(at("assets/public/webview.html"), read("android/webview.html"));
    assert.match(at("res/xml/file_paths.xml"), /cache-path/);
    for (const f of ["res/drawable/ic_launcher_background.xml", "res/drawable-v24/ic_launcher_foreground.xml", "res/drawable-port-hdpi/splash.png"]) assert.ok(!existsSync(join(main, f)), f);
    // a drawable something names stays
    put("res/layout/a.xml", "@drawable/ic_launcher_background"); put("res/drawable/ic_launcher_background.xml", "<vector/>");
    applyAndroid(root);
    assert.ok(existsSync(join(main, "res/drawable/ic_launcher_background.xml")));
    rmSync(join(main, "res/xml/file_paths.xml"));
    assert.throws(() => applyAndroid(root), /file_paths\.xml is missing/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test("any origin goes from Cordova's config, and only that line", () => {
  assert.equal(withoutAnyOrigin('<widget>\n  <access origin="*" />\n  <access origin="https://a" />\n</widget>\n'), '<widget>\n  <access origin="https://a" />\n</widget>\n');
});

const PLIST = `<plist version="1.0">
<dict>
	<key>UIRequiredDeviceCapabilities</key>
	<array>
		<string>armv7</string>
	</array>
</dict>
</plist>
`;
test("Info.plist answers the encryption question and asks for no armv7", () => {
  const out = withoutArmv7(withExemptEncryption(PLIST));
  assert.match(out, /<key>ITSAppUsesNonExemptEncryption<\/key>\n\t<false\/>/);
  assert.ok(!out.includes("armv7") && !out.includes("UIRequiredDeviceCapabilities"), out);
  assert.equal(withoutArmv7(withExemptEncryption(out)), out);
  assert.match(withoutArmv7(PLIST.replace("<string>armv7</string>", "<string>armv7</string>\n\t\t<string>arm64</string>")), /<array>\n\t\t<string>arm64<\/string>\n\t<\/array>/);
  assert.throws(() => withExemptEncryption(PLIST.replace("<dict>", "<dict>\n\t<key>ITSAppUsesNonExemptEncryption</key>\n\t<true/>")), /encryption answer is not in/);
  assert.throws(() => withoutArmv7(PLIST.replaceAll("\t", "  ")), /armv7 is left in/);
});

const PBXPROJ = `/* Begin PBXBuildFile section */
/* End PBXBuildFile section */
/* Begin PBXFileReference section */
/* End PBXFileReference section */
				504EC3131FED79650016851F /* Info.plist */,
				50B271D11FEDC1A000F3C39B /* public in Resources */,
`;
test("the privacy manifest goes into the app target; another shape is refused", () => {
  const out = withPrivacy(PBXPROJ);
  assert.equal(out.split("PrivacyInfo.xcprivacy in Resources */").length, 3, "the build file and its place among the resources");
  assert.match(out, /Info\.plist \*\/,\n\t+\w{24} \/\* PrivacyInfo\.xcprivacy \*\/,/);
  assert.equal(withPrivacy(out), out);
  for (const gone of ["/* End PBXBuildFile section */", "/* End PBXFileReference section */", "/* Info.plist */,", "/* public in Resources */,"])
    assert.throws(() => withPrivacy(PBXPROJ.replace(gone, "")), /privacy manifest is not in/);
  assert.throws(() => withPrivacy("path = PrivacyInfo.xcprivacy;"), /not among the app's resources/);
  const manifest = read("ios/PrivacyInfo.xcprivacy");
  assert.ok(manifest.includes("NSPrivacyAccessedAPICategoryFileTimestamp") && manifest.includes("C617.1") && /<key>NSPrivacyTracking<\/key>\s*<false\/>/.test(manifest));
});
