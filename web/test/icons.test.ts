/** The install files (web/icons/) and the native art (mobile/resources/), as committed: the manifest's icons are there at
 *  the sizes it states, what a platform cuts off holds nothing, and mobile/scripts/lib/resources.mjs puts them in. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { decodeIco, decodePng, encodeIco, encodePng, ICO_SIZES, mobileIcons, opaque, outsideCircle, PALETTE, type Pixels } from "../scripts/icons.ts";
import { MARK, MARK_BOX } from "../src/mark.ts";

const ICONS = fileURLToPath(new URL("../icons/", import.meta.url));
const MOBILE = fileURLToPath(new URL("../../mobile/", import.meta.url));
const png = (f: string) => decodePng(readFileSync(f));
const manifest = JSON.parse(readFileSync(join(ICONS, "manifest.webmanifest"), "utf8"));

/** What is wrong with a manifest's icons against the files (`src` "/icons/x" is web/icons/x). */
function iconProblems(m: typeof manifest): string[] {
  const out: string[] = [];
  for (const i of m.icons) {
    const f = join(ICONS, i.src.replace(/^\/icons\//, ""));
    if (!existsSync(f)) { out.push(`${i.src}: missing`); continue; }
    if (i.sizes === "any") continue;
    const p = png(f);
    if (`${p.width}x${p.height}` !== i.sizes) out.push(`${i.src}: ${p.width}x${p.height}, the manifest says ${i.sizes}`);
  }
  for (const [sizes, purpose] of [["192x192", "any"], ["512x512", "any"], ["512x512", "maskable"]])
    if (!m.icons.some((i: any) => i.sizes === sizes && i.purpose === purpose)) out.push(`no ${purpose} icon of ${sizes}`);
  return out;
}

/** What is wrong with where the installed app opens: the app is at /read/; `id` stays /, what an app installed before is
 *  known by, and `scope` holds both pages. */
const opensProblems = (m: typeof manifest): string[] => Object.entries({ id: "/", start_url: "/read/", scope: "/" })
  .filter(([k, v]) => m[k] !== v).map(([k, v]) => `${k} is ${m[k]}, not ${v}`);

test("the installed app opens at /read/ and is the same app as before", () => {
  assert.deepEqual(opensProblems(manifest), []);
  assert.deepEqual(opensProblems({ ...manifest, id: undefined }), ["id is undefined, not /"]);
  assert.deepEqual(opensProblems({ ...manifest, id: "/read/" }), ["id is /read/, not /"]);
  assert.deepEqual(opensProblems({ ...manifest, start_url: "/" }), ["start_url is /, not /read/"]);
  assert.deepEqual(opensProblems({ ...manifest, scope: "/read/" }), ["scope is /read/, not /"]);
});

test("the manifest opens like an app, in the reader's colours, with icons that are what it says", () => {
  assert.deepEqual([manifest.name, manifest.short_name, manifest.display, manifest.lang, manifest.dir], ["Wujūh", "Wujūh", "standalone", "en", "ltr"]);
  assert.deepEqual([manifest.background_color, manifest.theme_color], [PALETTE.ground, PALETTE.ground]);
  assert.deepEqual(iconProblems(manifest), []);
  const broken = structuredClone(manifest);
  broken.icons[0].sizes = "512x512";
  broken.icons[1].src = "/icons/none.png";
  assert.equal(iconProblems(broken).length, 3, "a wrong size, a missing file, and so no 192");
  const apple = png(join(ICONS, "apple-touch-icon.png"));
  assert.deepEqual([apple.width, apple.height, apple.channels], [180, 180, 3]);
});

/** A WebP file's width and height, from the header of its picture chunk. */
function webpSize(b: Buffer): string {
  const kind = b.toString("latin1", 8, 16);
  if (kind === "WEBPVP8 ") return `${b.readUInt16LE(26) & 0x3fff}x${b.readUInt16LE(28) & 0x3fff}`;
  if (kind === "WEBPVP8L") { const n = b.readUInt32LE(21); return `${(n & 0x3fff) + 1}x${((n >> 14) & 0x3fff) + 1}`; }
  if (kind === "WEBPVP8X") return `${b.readUIntLE(24, 3) + 1}x${b.readUIntLE(27, 3) + 1}`;
  throw new Error("not a WebP");
}

/** What is wrong with a manifest's screenshots: a browser's install sheet takes sides of 320 to 3840 px, neither over 2.3
 *  times the other, and wants them for a narrow screen and for a wide one; each file is what is said of it, and small. */
function screenshotProblems(m: typeof manifest): string[] {
  const out: string[] = [];
  for (const i of m.screenshots ?? []) {
    const f = join(ICONS, i.src.replace(/^\/icons\//, ""));
    if (!existsSync(f)) { out.push(`${i.src}: missing`); continue; }
    const b = readFileSync(f), size = webpSize(b), [w, h] = size.split("x").map(Number);
    if (i.type !== "image/webp") out.push(`${i.src}: a WebP, the manifest says ${i.type}`);
    if (size !== i.sizes) out.push(`${i.src}: ${size}, the manifest says ${i.sizes}`);
    if (Math.min(w, h) < 320 || Math.max(w, h) > 3840 || Math.max(w, h) > 2.3 * Math.min(w, h)) out.push(`${i.src}: ${size} is not shown`);
    if ((i.form_factor === "wide") !== w > h) out.push(`${i.src}: ${size} is not ${i.form_factor}`);
    if (b.length > 150 * 1024) out.push(`${i.src}: ${b.length} bytes`);
  }
  for (const form of ["narrow", "wide"]) if (!(m.screenshots ?? []).some((i: any) => i.form_factor === form)) out.push(`no ${form} screenshot`);
  return out;
}

test("the manifest has a screenshot of the reader for a narrow screen and a wide one, as it says they are", () => {
  assert.deepEqual(screenshotProblems(manifest), []);
  assert.deepEqual(screenshotProblems({ ...manifest, screenshots: undefined }), ["no narrow screenshot", "no wide screenshot"]);
  const broken = structuredClone(manifest);
  broken.screenshots[0].sizes = "390x844";
  broken.screenshots[0].type = "image/png";
  broken.screenshots[1].form_factor = "narrow";
  assert.equal(screenshotProblems(broken).length, 4, "a wrong size, a wrong type, the wrong form, and so no wide one");
});

test("maskable: nothing but the ground colour outside the safe circle (40% of the side)", () => {
  const p = png(join(ICONS, "icon-maskable-512.png"));
  assert.equal(outsideCircle(p, 0.4, PALETTE.red), 0);
  assert.ok(outsideCircle(p, 0.2, PALETTE.red) > 100, "the mark is seen where it does reach");
  const spoilt: Pixels = { ...p, data: p.data.slice() };
  spoilt.data.fill(255, (20 * p.width + 256) * p.channels, (20 * p.width + 256) * p.channels + 3);
  assert.equal(outsideCircle(spoilt, 0.4, PALETTE.red), 1, "one pixel near the edge");
});

test("PNG read and written back; an icon with a hole in it is not made opaque", () => {
  const p: Pixels = { width: 2, height: 2, channels: 4, data: new Uint8Array([1, 2, 3, 255, 4, 5, 6, 255, 7, 8, 9, 255, 10, 11, 12, 255]) };
  assert.deepEqual(decodePng(encodePng(p)), p);
  assert.deepEqual([...opaque(p).data], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
  p.data[7] = 0;
  assert.throws(() => opaque(p), /transparent/);
  assert.throws(() => decodePng(new Uint8Array(40)), /not a PNG/);
});

/** What is wrong with the tab's icon of a page, against web/icons/: the .ico, then the SVG, and both files there. */
function tabProblems(html: string): string[] {
  const links = [...html.matchAll(/<link rel="icon" href="([^"]+)"/g)].map((m) => m[1]), want = ["/favicon.ico", "/icons/tab-2.svg"];
  return [...(links.join() === want.join() ? [] : [`its icons are ${links.join(" ")}`]),
    ...links.filter((l) => !existsSync(join(ICONS, l.replace(/^\/(?:icons\/)?/, "")))).map((l) => `${l}: missing`)];
}
test("a browser's tab: every page names the .ico and the SVG, and the .ico holds the mark at each size", () => {
  for (const page of ["index", "landing", "about", "decisions"]) {
    const html = readFileSync(fileURLToPath(new URL(`../${page}.html`, import.meta.url)), "utf8");
    assert.deepEqual(tabProblems(html), [], page);
    assert.equal(tabProblems(html.replace("/icons/tab-2.svg", "/icons/old.svg")).length, 2, "another name, and no such file");
  }
  const sizes = (b: Buffer) => decodeIco(b).map((f) => decodePng(f).width), ico = readFileSync(join(ICONS, "favicon.ico"));
  assert.deepEqual(sizes(ico), [...ICO_SIZES]);
  for (const p of decodeIco(ico).map(decodePng)) {
    const at = (x: number, y: number) => [...p.data.subarray((Math.floor(y * p.height) * p.width + Math.floor(x * p.width)) * 4, (Math.floor(y * p.height) * p.width + Math.floor(x * p.width)) * 4 + 3)];
    assert.deepEqual(at(0.5, 0.05), [0x7d, 0x11, 0x28], `${p.width}: red above the mark`);
    assert.ok(p.data.some((v, i) => i % 4 === 1 && v > 230), `${p.width}: the mark is white`);
  }
  assert.notDeepEqual(sizes(encodeIco(decodeIco(ico).slice(1))), [...ICO_SIZES], "broken: one size short");
  assert.throws(() => decodeIco(readFileSync(join(ICONS, "icon-192.png"))), /not an \.ico/);
});

/** The marks written out in a page that are not the one of src/mark.ts, in its box. */
const otherMarks = (html: string) => [...html.matchAll(/<svg class="waw" viewBox="([^"]*)"[^>]*><path fill-rule="evenodd" d="([^"]*)"/g)].filter((m) => m[1] !== MARK_BOX.join(" ") || m[2] !== MARK).length;
test("the mark written out in the app's page is the one that is drawn", () => {
  const html = readFileSync(fileURLToPath(new URL("../index.html", import.meta.url)), "utf8");
  assert.equal(html.split('class="waw"').length - 1, 3);
  assert.equal(otherMarks(html), 0);
  assert.equal(otherMarks(html.replace(MARK, MARK.replace("M", "M1"))), 1, "broken: one of another shape");
});

/** Pixels that are not transparent outside the circle of radius `r` × side. */
function inkOutside(p: Pixels, r: number): number {
  let n = 0;
  for (let y = 0; y < p.height; y++) for (let x = 0; x < p.width; x++)
    if (p.data[(y * p.width + x) * 4 + 3] > 3 && (x + 0.5 - p.width / 2) ** 2 + (y + 0.5 - p.height / 2) ** 2 > (r * p.width) ** 2) n++;
  return n;
}

test("the native art is there at its sizes, inside Android's safe circles", () => {
  for (const [name, a] of Object.entries(mobileIcons())) {
    const p = png(join(MOBILE, "resources", name));
    assert.deepEqual([p.width, p.height], [a.size, a.size], name);
    if (a.opaque) assert.equal(p.channels, 3, `${name}: no alpha channel`);
    if (name.endsWith("ic_launcher_foreground.png")) assert.equal(inkOutside(p, 33 / 108), 0, name);
    if (name.endsWith("splash_icon.png")) {
      assert.equal(inkOutside(p, 1 / 3), 0, name);
      assert.ok(inkOutside(p, 0.2) > 0, "and it is seen where it does reach");
    }
  }
});

/** The parts of a generated project that resources.mjs touches, as Capacitor 9's template has them. */
function project(files: Record<string, string>): string {
  const d = mkdtempSync(join(tmpdir(), "al-mushaf-native-"));
  for (const [f, text] of Object.entries(files)) { mkdirSync(dirname(join(d, f)), { recursive: true }); writeFileSync(join(d, f), text); }
  return d;
}
const RES = "app/src/main/res";
/** The activity as `cap add android` makes it (Capacitor 9.1.0). */
const ACTIVITY = `package an.app;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
    }
}
`;
const androidFiles = {
  "app/src/main/AndroidManifest.xml": '<manifest>\n  <application\n    android:allowBackup="true">\n    <provider><meta-data android:resource="@xml/file_paths"/></provider>\n  </application>\n</manifest>\n',
  "app/src/main/assets/capacitor.config.json": JSON.stringify({ appId: "an.app", android: { minWebViewVersion: 108 } }),
  "app/src/main/assets/public/index.html": "",
  [`${RES}/xml/file_paths.xml`]: "<paths/>",
  [`${RES}/mipmap-anydpi-v26/ic_launcher_round.xml`]: "<adaptive-icon/>",
  [`${RES}/values/styles.xml`]: "<resources/>",
  [`${RES}/values/ic_launcher_background.xml`]: "#FFFFFF",
  [`${RES}/mipmap-anydpi-v26/ic_launcher.xml`]: '<background android:drawable="@color/ic_launcher_background"/><foreground android:drawable="@mipmap/ic_launcher_foreground"/>',
  [`${RES}/drawable/splash.png`]: "default",
  [`${RES}/drawable-port-hdpi/splash.png`]: "default",
  "app/src/main/java/an/app/MainActivity.java": ACTIVITY,
};
const catalog = (...n: string[]) => JSON.stringify({ images: n.map((filename) => ({ filename })) });
const iosFiles = {
  "App/App/Assets.xcassets/AppIcon.appiconset/Contents.json": catalog("AppIcon-512@2x.png"),
  "App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png": "default",
  "App/App/Assets.xcassets/Splash.imageset/Contents.json": catalog("s.png"),
  "App/App/Assets.xcassets/Splash.imageset/s.png": "default",
  "App/App/Info.plist": "<plist version=\"1.0\">\n<dict>\n\t<key>CFBundleDevelopmentRegion</key>\n\t<string>en</string>\n</dict>\n</plist>\n",
  "App/App/Base.lproj/LaunchScreen.storyboard": '<imageView><color key="backgroundColor" systemColor="systemBackgroundColor"/></imageView>',
  // (what the privacy manifest is put after: mobile/scripts/resources.test.mjs holds how)
  "App/App.xcodeproj/project.pbxproj": "/* End PBXBuildFile section */\n/* End PBXFileReference section */\n\t\t\t\t504EC3131FED79650016851F /* Info.plist */,\n\t\t\t\t50B271D11FEDC1A000F3C39B /* public in Resources */,\n",
};

test("the generated projects get the icon, the splash and the colours; one of another shape is refused", async () => {
  const { applyAndroid, applyIos } = await import(new URL("scripts/lib/resources.mjs", `file://${MOBILE}`).href);
  const made: string[] = [];
  const make = (f: Record<string, string>) => { const d = project(f); made.push(d); return d; };
  try {
    const a = make(androidFiles);
    applyAndroid(a); applyAndroid(a);
    assert.ok(!existsSync(join(a, RES, "drawable/splash.png")) && !existsSync(join(a, RES, "drawable-port-hdpi/splash.png")), "the template's splash is gone");
    assert.ok(existsSync(join(a, RES, "drawable/splash.xml")));
    assert.match(readFileSync(join(a, RES, "values/ic_launcher_background.xml"), "utf8"), new RegExp(PALETTE.red));
    assert.match(readFileSync(join(a, RES, "values/mushaf_colors.xml"), "utf8"), new RegExp(PALETTE.ground));
    assert.equal(png(join(a, RES, "mipmap-xxxhdpi/ic_launcher.png")).width, 192);
    const { [`${RES}/values/styles.xml`]: _, ...noStyles } = androidFiles;
    assert.throws(() => applyAndroid(make(noStyles)), /styles\.xml is missing/);
    assert.throws(() => applyAndroid(make({ ...androidFiles, [`${RES}/mipmap-anydpi-v26/ic_launcher.xml`]: "<vector/>" })), /adaptive icon/);
    // Back: inside onCreate, once however often it is put in, the rest of the activity as it was; another activity is refused
    const java = "app/src/main/java/an/app/MainActivity.java", main = readFileSync(join(a, java), "utf8");
    assert.equal(main.split("new androidx.activity.OnBackPressedCallback(").length, 2);
    // on only while the web view can go back, always before Android 12 (never always on: the system's own Back is then lost)
    assert.doesNotMatch(main, /OnBackPressedCallback\(true\)/);
    assert.match(main, /back\.setEnabled\(leavingIsOurs \|\| view\.canGoBack\(\)\)/);
    const [top, end] = ACTIVITY.split("EdgeToEdge.enable(this);\n");
    assert.ok(main.startsWith(`${top}EdgeToEdge.enable(this);\n`) && main.endsWith(end), main);
    const { [java]: __, ...noActivity } = androidFiles as Record<string, string>;
    assert.throws(() => applyAndroid(make(noActivity)), /main\/java is missing/);
    for (const other of [ACTIVITY.replace("        EdgeToEdge.enable(this);\n", ""), ACTIVITY.replace("extends BridgeActivity", "extends Activity"), ACTIVITY.replace("EdgeToEdge.enable(this);", "EdgeToEdge.enable(this);\n        OnBackPressed();")])
      assert.throws(() => applyAndroid(make({ ...androidFiles, [java]: other })), /MainActivity\.java is not the one expected/);

    const i = make(iosFiles);
    applyIos(i); applyIos(i);
    assert.equal(png(join(i, "App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png")).width, 1024);
    assert.equal(png(join(i, "App/App/Assets.xcassets/Splash.imageset/s.png")).width, 2732);
    assert.doesNotMatch(readFileSync(join(i, "App/App/Base.lproj/LaunchScreen.storyboard"), "utf8"), /systemBackgroundColor/);
    assert.throws(() => applyIos(make({ ...iosFiles, "App/App/Base.lproj/LaunchScreen.storyboard": "<imageView/>" })), /background colour/);
    // the languages: once however often they are put in, inside the one dictionary; another file is refused
    const plist = readFileSync(join(i, "App/App/Info.plist"), "utf8");
    assert.deepEqual(plist.match(/<key>CFBundleLocalizations<\/key>\s*<array>([\s\S]*?)<\/array>(?:(?!<\/dict>)[\s\S])*<\/dict>\n<\/plist>/)?.[1].match(/\w+(?=<\/string>)/g), ["en", "ar"]);
    assert.equal(plist.split("CFBundleLocalizations").length, 2);
    for (const other of ["<plist/>", iosFiles["App/App/Info.plist"].replace("DevelopmentRegion", "Localizations")])
      assert.throws(() => applyIos(make({ ...iosFiles, "App/App/Info.plist": other })), /Info\.plist is not the one expected/);
    assert.throws(() => applyIos(make({ ...iosFiles, "App/App/Assets.xcassets/Splash.imageset/Contents.json": catalog() })), /no picture/);
  } finally { for (const d of made) rmSync(d, { recursive: true, force: true }); }
});

test("the Android checks take an emulator, never a phone that is connected too", async () => {
  const { emulatorsIn } = await import(new URL("scripts/lib/adb.mjs", `file://${MOBILE}`).href);
  const list = "List of devices attached\nadb-X1._adb-tls-connect._tcp\tdevice\nR58N\tdevice\nemulator-5556\toffline\nemulator-5554\tdevice\n\n";
  assert.deepEqual(emulatorsIn(list), ["emulator-5554"]);
  assert.deepEqual(emulatorsIn("List of devices attached\nR58N\tdevice\n\n"), []);
});
