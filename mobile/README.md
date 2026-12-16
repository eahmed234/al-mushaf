# al-Mushaf mobile shell (Capacitor)

The iOS and Android apps are a [Capacitor](https://capacitorjs.com) shell around the web build `web/dist-app/`
(`npm run build:app` in `web/`: the renderer plus `pack/v5/` of all twenty ruwāt as the seed) that syncs changed pack
files from the site into device storage ([docs/render.md](../docs/render.md#the-app-entry), [docs/packs.md](../docs/packs.md)).
No design, no Ionic. `appId` `dev.almushaf.app` is a placeholder: the real id is the owner's to choose (and changes
the data folder and the installed app's identity).

## Prerequisites

Node 24+, JDK 21 (`JAVA_HOME`), Android SDK (`ANDROID_HOME`, default `~/Android/Sdk`: platform 37, build-tools 37,
platform-tools, emulator, an AVD named `almushaf`), `web/node_modules` and `web/public` (`npm run assets`).
Capacitor 9.1.0, `@capacitor/filesystem` 9.0.0 (pinned; compileSdk 37, AGP 9.4.1, minSdk 26).

## Commands

```
cd mobile && npm ci
node scripts/android.mjs        # build web, cap add/sync android, assembleDebug, boot emulator if none, install, run checks
```
Flags: `--no-web`, `--no-gradle`, `--only a,b,c,d,e`, `--keep-emulator`, `--port`. `PACKHOST_DIR` (default in the OS temp
folder, outside the repo) is where check d's pack host is built. Exit code 0 only if every check passed. Evidence goes to
`report/android/`: `result.json`, screenshots, `e_plugin_probe.json`, `app-logcat.txt` (warnings/errors and lifecycle only),
`gradle-tail.txt`. PNGs are gitignored. `android/` and `ios/` are generated and not committed.

State is read from the web view over its devtools socket (debug build; `adb forward` to
`webview_devtools_remote_<pid>`, Chrome DevTools protocol, `scripts/lib/cdp.mjs`). Screenshots are the web view's
(`Page.captureScreenshot`).

## What has been run (Android emulator only, 2026-12-07)

Emulator: AVD `almushaf`, Android 17 (API 37) google_apis x86_64, WebView 145. Not run: a real Android device, a
release build, signing, Play packaging. All numbers are emulator numbers.

Checks a (offline start on the seed), b (pages and timings), c (online, "Readings are up to date."), d1-d5
(`CapacitorStorage` through the Filesystem plugin: sync of one changed bundle and catalogue into storage, reopen offline
reading it back, reopen online = current, second update then cleanup of the old files, bad bytes = "Update failed", nothing
stored for the bad file, no `state.json`), e (plugin call shapes and error texts) all passed.

Findings:
- `CapacitorStorage` works on Android unchanged. `LIBRARY_NO_CLOUD` is accepted (maps to the app's `files/`, same as
  `LIBRARY` and `DATA`); `readdir` returns `{name,type,size,mtime,ctime,uri}` with `type` `directory` or `file`;
  base64 without `encoding` round-trips 190,000 bytes; `recursive: true` makes parents. Missing file/dir errors:
  `OS-PLUG-FILE-0008` ("'readFile' failed because file at '...' does not exist."); `OS-PLUG-FILE-0011` without
  `recursive` ("Missing parent directory ..."). Capacitor also logs each such rejection as a console error, so a normal
  first launch shows a `state.json ... does not exist` error line.
- `http://localhost:PORT` (via `adb reverse`) is reachable from the `https://localhost` page with the stock manifest: no
  cleartext or mixed-content block, so no test-only variant was needed.
- Emulator quirk: with the default GPU flags surfaceflinger aborts (`!hasReadColorBufferDma`) and restarts the framework
  every ~25 s, and `adb screencap` aborts it even then. The script boots with `-feature -GLDirectMem`, and uses devtools
  screenshots.
- Gradle needed `JAVA_TOOL_OPTIONS=-Djava.net.preferIPv6Addresses=true` on this machine (IPv4 answers 404 for Google's Maven);
  the script retries with it automatically.
- Sizes: debug APK 38,395,700 bytes (the same archive unpacked: 212,166,835; web build 201,006,573); installed package
  folder 38.4 MB; app data after the runs about 1.2 MB.
- Timings: time to first page from process start about 5.5 s (upper bound; first paint about 2.1 s, `am start` 1.7 s);
  page turn median 196 ms (48-241 ms).
- A retry in `store.ts` was answered from the web view's HTTP cache (pack files are served immutable), so a wrong
  download was retried with the same bytes; fixed the same day (a retry now fetches with `cache: "reload"`;
  `web/test/store.test.ts`).

## iOS: what has been run (simulator only, 2026-12-16)

`.github/workflows/ios.yml` builds the app on a GitHub Mac and runs `node scripts/ios.mjs` at each push to `main` that
touches `mobile/` or `web/`, or by hand (`gh workflow run ios.yml`); about 12 minutes. The web build's inputs come from
the deployed site (`npm run build:app:site` in `web/`), so the run needs no books or sources. The page drives itself with
`ios-test/probe.js`, which is added to the test app only. Evidence is the run's `ios-report` artifact.

Run 49930175996: iPhone 18 Pro, iOS 27.2, Xcode 27.2. Checks a to e are Android's; all passed. `a_bars_safe_area`
measures the phone's bars and the status line against the screen's safe area, and must catch the spacing taken out.
Not run: a real iPhone, a signed or release build. Simulator numbers: page turn median 186 ms; first page 12.4 s from the
launch command (the simulator's own start included), to be measured on a phone.
