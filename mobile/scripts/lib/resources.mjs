// The launcher icon, the splash and the bar colours, put into the generated native project (android/ and ios/ are not
// committed). The files are tracked in mobile/resources/ (the PNGs are drawn by web/scripts/icons.ts). android.mjs and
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
}

/** The launch screen's ground, in the storyboard's own notation (#F7F1E1). */
const IOS_GROUND = '<color key="backgroundColor" red="0.96862745" green="0.94509804" blue="0.88235294" alpha="1" colorSpace="custom" customColorSpace="sRGB"/>';

export function applyIos(iosDir) {
  const app = join(iosDir, "App", "App");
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
