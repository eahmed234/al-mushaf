// The launcher icon, the splash and the bar colours, on Android the Back button and on iOS the app's languages, put into the generated native project
// (android/ and ios/ are not committed). The files are tracked in mobile/resources/ (the PNGs are drawn by web/scripts/icons.ts). android.mjs and
// ios.mjs call this after `cap add` / `cap sync`; by hand: node scripts/lib/resources.mjs android|ios
// A project that is not the shape expected (a new Capacitor template) fails here rather than keeping the default icon.
import { copyFileSync, cpSync, existsSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const mobile = fileURLToPath(new URL("../../", import.meta.url));
const resources = join(mobile, "resources");
const need = (f) => { if (!existsSync(f)) throw new Error(`resources: ${f} is missing (not the project this expects)`); return f; };

export function applyAndroid(androidDir) {
  const res = need(join(androidDir, "app", "src", "main", "res"));
  // what is replaced must be there, and the adaptive icon must still be made of these two
  need(join(res, "values", "styles.xml"));
  need(join(res, "values", "ic_launcher_background.xml"));
  const adaptive = readFileSync(need(join(res, "mipmap-anydpi-v26", "ic_launcher.xml")), "utf8");
  if (!adaptive.includes("@mipmap/ic_launcher_foreground") || !adaptive.includes("@color/ic_launcher_background"))
    throw new Error("resources: the adaptive icon is not made of ic_launcher_foreground over ic_launcher_background");
  cpSync(join(resources, "android", "res"), res, { recursive: true });
  // the template's splash pictures, in every size: drawable/splash.xml stands for them all
  for (const d of readdirSync(res).filter((d) => d.startsWith("drawable"))) rmSync(join(res, d, "splash.png"), { force: true });
  const java = need(join(androidDir, "app", "src", "main", "java"));
  const activity = readdirSync(java, { recursive: true }).find((f) => f.endsWith("MainActivity.java"));
  if (!activity) throw new Error("resources: there is no MainActivity.java");
  const src = readFileSync(join(java, activity), "utf8"), out = withBack(src);
  if (out !== src) writeFileSync(join(java, activity), out);
}

/** Back, put at the end of the activity's onCreate. Without it Android leaves the app even with a sheet open: the web view
 *  is not asked. Here it goes back through the page's own history, where an open sheet or card is an entry
 *  (web/src/backstack.ts) and so is the place before a jump; with none left the app goes to the background as it is. */
const BACK = `
        // Back (mobile/scripts/lib/resources.mjs)
        getOnBackPressedDispatcher().addCallback(this, new androidx.activity.OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                android.webkit.WebView web = getBridge() == null ? null : getBridge().getWebView();
                if (web != null && web.canGoBack()) web.goBack();
                else moveTaskToBack(true);
            }
        });
`;
export function withBack(src) {
  if (src.includes(BACK)) return src;
  const end = "        EdgeToEdge.enable(this);\n";
  if (src.split(end).length !== 2 || !src.includes("extends BridgeActivity") || src.includes("OnBackPressed"))
    throw new Error("resources: MainActivity.java is not the one expected (Back is not in)");
  return src.replace(end, () => end + BACK);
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

export function applyIos(iosDir) {
  const app = join(iosDir, "App", "App");
  const info = need(join(app, "Info.plist"));
  writeFileSync(info, withLanguages(readFileSync(info, "utf8")));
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
  console.log(`resources: ${which}: icon, splash and colours in`);
}
