// What is ours in the generated native projects (android/ and ios/ are not committed). On Android: the launcher icon, the splash
// and the bar colours, what a backup leaves out, the app's languages, what may be shared, the page an old web view is shown, and
// the Back button. On iOS: the icon, the launch screen, the languages, the privacy manifest and what Info.plist says to the store.
// The files are tracked in mobile/resources/ (the PNGs are drawn by web/scripts/icons.ts). android.mjs, release.mjs, ios.mjs and
// ipa.mjs call this after `cap add` / `cap sync`; by hand: node scripts/lib/resources.mjs android|ios
// A project that is not the shape expected (a new Capacitor template) fails here rather than keeping the default icon.
import { copyFileSync, cpSync, existsSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const mobile = fileURLToPath(new URL("../../", import.meta.url));
const resources = join(mobile, "resources");
const need = (f) => { if (!existsSync(f)) throw new Error(`resources: ${f} is missing (not the project this expects)`); return f; };

/** What the application element says besides the template's: what a backup leaves out (both forms) and the languages a
 *  reader may give this app alone. */
const APPLICATION = { "android:dataExtractionRules": "@xml/data_extraction_rules", "android:fullBackupContent": "@xml/backup_rules", "android:localeConfig": "@xml/locales_config" };
export function withManifest(xml) {
  const missing = Object.entries(APPLICATION).filter(([k, v]) => !xml.includes(`${k}="${v}"`));
  if (!missing.length) return xml;
  const open = /<application(?=\s)/g;
  if (xml.match(open)?.length !== 1 || !xml.includes('android:allowBackup="true"') || !xml.includes('android:resource="@xml/file_paths"') || missing.some(([k]) => xml.includes(`${k}=`)))
    throw new Error("resources: AndroidManifest.xml is not the one expected (backup and languages are not in)");
  return xml.replace(open, () => "<application" + missing.map(([k, v]) => `\n        ${k}="${v}"`).join(""));
}

/** The page shown where the web view is older than `android.minWebViewVersion` (capacitor.config.json), and on a page that
 *  fails to load. Named in the Android project's copy of the config alone: its words are Android's. */
export const ERROR_PAGE = "webview.html";
export function withErrorPage(json) {
  const config = JSON.parse(json);
  if (!config.android?.minWebViewVersion) throw new Error("resources: the config names no android.minWebViewVersion");
  if (config.server?.errorPath === ERROR_PAGE) return json;
  if (config.server?.errorPath) throw new Error(`resources: the config has another server.errorPath, ${config.server.errorPath}`);
  return JSON.stringify({ ...config, server: { ...config.server, errorPath: ERROR_PAGE } }, null, "\t") + "\n";
}

/** Cordova's "any origin" line, which `cap sync` writes into res/xml/config.xml. No Cordova plugin is in the app. */
export const withoutAnyOrigin = (xml) => xml.replace(/^[ \t]*<access origin="\*"\s*\/>[ \t]*\r?\n/gm, "");

/** The template's vector launcher art, which the icon here does not use: removed where no resource names it. */
const TEMPLATE_DRAWABLES = { ic_launcher_background: "drawable/ic_launcher_background.xml", ic_launcher_foreground: "drawable-v24/ic_launcher_foreground.xml" };
function dropTemplateDrawables(main) {
  const xml = readdirSync(main, { recursive: true }).filter((f) => f.endsWith(".xml") && !f.startsWith("assets"))
    .map((f) => readFileSync(join(main, f), "utf8")).join("\n");
  for (const [name, file] of Object.entries(TEMPLATE_DRAWABLES))
    if (!new RegExp(`@drawable/${name}\\b`).test(xml)) rmSync(join(main, "res", file), { force: true });
}

export function applyAndroid(androidDir) {
  const main = join(androidDir, "app", "src", "main"), res = need(join(main, "res"));
  // what is replaced must be there, and the adaptive icon must still be made of these two
  need(join(res, "values", "styles.xml"));
  need(join(res, "values", "ic_launcher_background.xml"));
  need(join(res, "xml", "file_paths.xml"));
  need(join(res, "mipmap-anydpi-v26", "ic_launcher_round.xml"));
  const manifest = need(join(main, "AndroidManifest.xml"));
  writeFileSync(manifest, withManifest(readFileSync(manifest, "utf8")));
  // (`cap sync` empties assets/ and writes it again, so these follow every sync)
  const assets = need(join(main, "assets"));
  const configFile = need(join(assets, "capacitor.config.json"));
  writeFileSync(configFile, withErrorPage(readFileSync(configFile, "utf8")));
  copyFileSync(join(resources, "android", ERROR_PAGE), join(need(join(assets, "public")), ERROR_PAGE));
  const cordova = join(res, "xml", "config.xml");
  if (existsSync(cordova)) writeFileSync(cordova, withoutAnyOrigin(readFileSync(cordova, "utf8")));
  const adaptive = readFileSync(need(join(res, "mipmap-anydpi-v26", "ic_launcher.xml")), "utf8");
  if (!adaptive.includes("@mipmap/ic_launcher_foreground") || !adaptive.includes("@color/ic_launcher_background"))
    throw new Error("resources: the adaptive icon is not made of ic_launcher_foreground over ic_launcher_background");
  cpSync(join(resources, "android", "res"), res, { recursive: true });
  // the template's splash pictures, in every size: drawable/splash.xml stands for them all
  for (const d of readdirSync(res).filter((d) => d.startsWith("drawable"))) rmSync(join(res, d, "splash.png"), { force: true });
  dropTemplateDrawables(main);
  const java = need(join(androidDir, "app", "src", "main", "java"));
  const activity = readdirSync(java, { recursive: true }).find((f) => f.endsWith("MainActivity.java"));
  if (!activity) throw new Error("resources: there is no MainActivity.java");
  const src = readFileSync(join(java, activity), "utf8"), out = withLaunchGround(withBack(src));
  if (out !== src) writeFileSync(join(java, activity), out);
}

/** Back, put at the end of the activity's onCreate. Without it Android leaves the app even with a sheet open: the web view
 *  is not asked. Here it goes back through the page's own history, where an open sheet or card is an entry
 *  (web/src/backstack.ts) and so is the place before a jump. The callback is on only while there is such an entry, which the
 *  web view tells its client of at each change of the history; with none, Android (12 and later) puts the app in the
 *  background itself and can show that it will. Before 12 it would close the activity, so there the callback stays on. */
const BACK_MARK = "        // Back (mobile/scripts/lib/resources.mjs)\n";
const BACK = `
${BACK_MARK}        final boolean leavingIsOurs = android.os.Build.VERSION.SDK_INT < android.os.Build.VERSION_CODES.S;
        final androidx.activity.OnBackPressedCallback back = new androidx.activity.OnBackPressedCallback(leavingIsOurs) {
            @Override
            public void handleOnBackPressed() {
                android.webkit.WebView web = getBridge() == null ? null : getBridge().getWebView();
                if (web != null && web.canGoBack()) web.goBack();
                else moveTaskToBack(true);
            }
        };
        getOnBackPressedDispatcher().addCallback(this, back);
        if (getBridge() != null) getBridge().setWebViewClient(new com.getcapacitor.BridgeWebViewClient(getBridge()) {
            @Override
            public void doUpdateVisitedHistory(android.webkit.WebView view, String url, boolean isReload) {
                super.doUpdateVisitedHistory(view, url, isReload);
                back.setEnabled(leavingIsOurs || view.canGoBack());
            }
        });
`;
/** The block of an android/ made before, whose callback was always on: taken out, for the one above. */
const BACK_ALWAYS_ON = /\n        \/\/ Back \(mobile\/scripts\/lib\/resources\.mjs\)\n        getOnBackPressedDispatcher\(\)\.addCallback\(this, new [\s\S]*?\n        \}\);\n/;
export function withBack(src) {
  if (src.includes(BACK)) return src;
  const bare = src.replace(BACK_ALWAYS_ON, "");
  const end = "        EdgeToEdge.enable(this);\n";
  if (bare.split(end).length !== 2 || !bare.includes("extends BridgeActivity") || bare.includes("OnBackPressed"))
    throw new Error("resources: MainActivity.java is not the one expected (Back is not in)");
  return bare.replace(end, () => end + BACK);
}

/** The web view's colour until the page is drawn: the splash's ground, so that the splash of a phone in dark mode is not
 *  followed by a white screen (capacitor.config.json's backgroundColor knows one colour). */
const GROUND = `
        // until the page is drawn, the splash's ground (mobile/scripts/lib/resources.mjs)
        if (getBridge() != null) getBridge().getWebView().setBackgroundColor(getColor(R.color.mushaf_splash_ground));
`;
export function withLaunchGround(src) {
  if (src.includes(GROUND)) return src;
  const end = "        EdgeToEdge.enable(this);\n";
  if (src.split(end).length !== 2 || src.includes("setBackgroundColor")) throw new Error("resources: MainActivity.java is not the one expected (the launch colour is not in)");
  return src.replace(end, () => end + GROUND);
}

/** The launch screen's ground, in the storyboard's own notation (#FFFFFF). */
const IOS_GROUND = '<color key="backgroundColor" red="1" green="1" blue="1" alpha="1" colorSpace="custom" customColorSpace="sRGB"/>';

/** The languages of the interface (web/src/i18n.ts), said in Info.plist: a web view tells the page the phone's language only
 *  where the app says it has it. */
const LANGUAGES = `	<key>CFBundleLocalizations</key>
	<array>
		<string>en</string>
		<string>ar</string>
	</array>
`;
export function withLanguages(plist) {
  if (plist.includes(LANGUAGES)) return plist;
  const end = "</dict>\n</plist>";
  if (plist.split(end).length !== 2 || plist.includes("CFBundleLocalizations")) throw new Error("resources: Info.plist is not the one expected (the languages are not in)");
  return plist.replace(end, () => LANGUAGES + end);
}

/** Info.plist says the app's only encryption is the system's own (https), so that App Store Connect does not ask at each
 *  upload. */
const EXEMPT = `	<key>ITSAppUsesNonExemptEncryption</key>
	<false/>
`;
export function withExemptEncryption(plist) {
  if (plist.includes(EXEMPT)) return plist;
  const end = "</dict>\n</plist>";
  if (plist.split(end).length !== 2 || plist.includes("ITSAppUsesNonExemptEncryption")) throw new Error("resources: Info.plist is not the one expected (the encryption answer is not in)");
  return plist.replace(end, () => EXEMPT + end);
}

/** Without the template's `armv7` among the capabilities a device must have: the app is built for arm64 alone. */
export function withoutArmv7(plist) {
  const block = /\t<key>UIRequiredDeviceCapabilities<\/key>\n\t<array>\n([\s\S]*?)\t<\/array>\n/;
  const found = plist.match(block);
  if (!found) {
    if (plist.includes("armv7")) throw new Error("resources: Info.plist is not the one expected (armv7 is left in)");
    return plist;
  }
  const rest = found[1].replace(/^\t*<string>armv7<\/string>\n/m, "");
  return plist.replace(block, () => (rest.trim() ? found[0].replace(found[1], () => rest) : ""));
}

/** ios/App/App.xcodeproj/project.pbxproj with the privacy manifest in the app target: the file, its place in the App group,
 *  and among the resources copied into the app. The two ids are ours (24 hexadecimal digits, as Xcode's are). */
const PRIVACY = "PrivacyInfo.xcprivacy", PRIVACY_REF = "5755A0000000000000000001", PRIVACY_BUILD = "5755A0000000000000000002";
export function withPrivacy(pbxproj) {
  if (pbxproj.includes(PRIVACY)) {
    if (!pbxproj.includes(`${PRIVACY_BUILD} /* ${PRIVACY} in Resources */,`)) throw new Error(`resources: ${PRIVACY} is in the Xcode project and not among the app's resources`);
    return pbxproj;
  }
  const after = (src, anchor, line) => {
    if (src.split(anchor).length !== 2) throw new Error("resources: ios/App/App.xcodeproj is not the one expected (the privacy manifest is not in)");
    return src.replace(anchor, () => anchor + line);
  };
  const before = (src, anchor, line) => after(src, anchor, "").replace(anchor, () => line + anchor);
  let out = before(pbxproj, "/* End PBXBuildFile section */",
    `\t\t${PRIVACY_BUILD} /* ${PRIVACY} in Resources */ = {isa = PBXBuildFile; fileRef = ${PRIVACY_REF} /* ${PRIVACY} */; };\n`);
  out = before(out, "/* End PBXFileReference section */",
    `\t\t${PRIVACY_REF} /* ${PRIVACY} */ = {isa = PBXFileReference; lastKnownFileType = text.xml; path = ${PRIVACY}; sourceTree = "<group>"; };\n`);
  out = after(out, "/* Info.plist */,\n", `\t\t\t\t${PRIVACY_REF} /* ${PRIVACY} */,\n`);
  return after(out, "/* public in Resources */,\n", `\t\t\t\t${PRIVACY_BUILD} /* ${PRIVACY} in Resources */,\n`);
}

export function applyIos(iosDir) {
  const app = join(iosDir, "App", "App");
  const info = need(join(app, "Info.plist"));
  writeFileSync(info, withoutArmv7(withExemptEncryption(withLanguages(readFileSync(info, "utf8")))));
  const project = need(join(iosDir, "App", "App.xcodeproj", "project.pbxproj"));
  writeFileSync(project, withPrivacy(readFileSync(project, "utf8")));
  copyFileSync(join(resources, "ios", PRIVACY), join(app, PRIVACY));
  const into = (set, from) => {
    const dir = join(app, "Assets.xcassets", set);
    const names = JSON.parse(readFileSync(need(join(dir, "Contents.json")), "utf8")).images.map((i) => i.filename).filter(Boolean);
    if (!names.length) throw new Error(`resources: ${set} lists no picture`);
    for (const n of names) copyFileSync(join(resources, "ios", from), need(join(dir, n)));
  };
  into("AppIcon.appiconset", "AppIcon-1024.png");
  into("Splash.imageset", "splash-2732.png");
  const board = need(join(app, "Base.lproj", "LaunchScreen.storyboard"));
  const xml = readFileSync(board, "utf8");
  if (xml.includes(IOS_GROUND)) return;
  const out = xml.replace(/<color key="backgroundColor" systemColor="systemBackgroundColor"\/>/, IOS_GROUND);
  if (out === xml) throw new Error("resources: the launch screen's background colour was not found");
  writeFileSync(board, out);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const which = process.argv[2];
  if (which === "android") applyAndroid(join(mobile, "android"));
  else if (which === "ios") applyIos(join(mobile, "ios"));
  else { console.error("usage: node scripts/lib/resources.mjs android|ios"); process.exit(2); }
  console.log(`resources: ${which}: in`);
}
