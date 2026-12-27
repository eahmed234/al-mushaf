# Wujūh mobile shell (Capacitor)

The iOS and Android apps are a [Capacitor](https://capacitorjs.com) shell around the web build `web/dist-app/`
(`npm run build:app` in `web/`: the renderer plus `pack/v5/` of all twenty ruwāt in every page layout as the seed, the madd signs' and the stops' data and the text to search) that takes corrected
readings, stops, signs and verses from the site into device storage ([docs/render.md](../docs/render.md#the-app-entry),
[docs/packs.md](../docs/packs.md)). The app has no design of its own and does not use Ionic. `appId`
`dev.almushaf.app` (in `capacitor.config.json`) is a placeholder: the real id is the maintainer's to choose, and it
changes the data folder and the installed app's identity.

## Android

Needs Node 24+, JDK 21 (`JAVA_HOME`), the Android SDK (`ANDROID_HOME`, default `~/Android/Sdk`: platform 37,
build-tools 37, platform-tools, emulator, an AVD named `almushaf`), and `web/node_modules` and `web/public`
(`npm run assets` in `web/`). Versions: Capacitor 9.1.0, `@capacitor/filesystem` 9.0.0 (pinned; compileSdk 37,
AGP 9.4.1, minSdk 26).

```
cd mobile && npm ci
node scripts/android.mjs        # build web, cap add/sync android, assembleDebug, boot an emulator if none, install, check
```

Flags: `--no-web`, `--no-gradle`, `--only a,b,c,d,e,f`, `--keep-emulator`, `--port`. The exit code is 0 only if every check
passed. It runs on an emulator only: with a phone connected too, every command goes to the emulator (`onlyEmulator`).
`PACKHOST_DIR` (default in the OS temp folder, outside the repo) is where check d's pack host is built.

Evidence goes to `report/android/`: `result.json`, screenshots, `e_plugin_probe.json`, `app-logcat.txt` (warnings,
errors and lifecycle only), `gradle-tail.txt`. PNGs and logs are gitignored. `android/` and `ios/` are generated and not
committed.

State is read from the web view over its devtools socket (debug build; `adb forward` to
`webview_devtools_remote_<pid>`, Chrome DevTools protocol, `scripts/lib/cdp.mjs`). Screenshots are the web view's own
(`Page.captureScreenshot`).

## iOS

`.github/workflows/ios.yml` builds the app on a GitHub Mac and runs `node scripts/ios.mjs`, after CI has passed on `main`
and only if `mobile/` or `web/` changed since the last run that passed, or by hand (`gh workflow run ios.yml`). The app is
made of the site that CI run built (its artifact `site`, `web/scripts/assets_from_site.mjs --dir`), so the run needs no
books or sources, and neither the live site nor a deploy changes a result. CI and the deploy do not wait for it. When
GitHub has no Mac free the job ends after 15 minutes with no step run; `ios-retry.yml` starts it again, five attempts at
most. That is not a failure of the app; a check that failed is not run again. The page drives itself with
`ios-test/probe.js`, which is added to the test app only. Evidence is the run's `ios-report` artifact
(`report/ios/`).

`scripts/ios.mjs` needs a Mac with Xcode. Flags: `--no-web`, `--no-build`, `--only ab,c,d,e`, `--port`, `--keep-sim`.

## The checks

The first five on both:

- a: offline start on the seed (on iOS, `a_bars_safe_area` also measures the phone's bars and the app's note, put up for
  it, against the safe area, must catch the spacing taken out, and fails if an offline start shows the note by itself);
- b: pages and their timings (on Android then `a13_lines_offline`: a 13-line page with its signs, still offline);
- c: online, "Readings are up to date." (on iOS the site is a local host with the packs the app was built with, and
  `c_live_site_answers` asks the live site for its index only; on Android it is the live site, so the app must be built
  with the packs that are deployed);
- d1-d5: `CapacitorStorage` through the Filesystem plugin: sync of one changed bundle and catalogue into storage, reopen
  offline reading it back, reopen online is current, a second update then cleanup of the old files, bad bytes give
  "Update failed" with nothing stored for the bad file and no `state.json`;
- e: the plugin's call shapes and error texts.
- f1-f3, on Android only: corrected stops and signs (`web/src/side_store.ts`). One stop bundle changed and no pack: that file
  alone is fetched, and after reopening offline the stop is the site's; a page changed with its stops and signs is whole offline.

The Back button has its own, for a phone: `node scripts/back.mjs`. Back closes the open margin and the app stays, undoes a
jump, and at last leaves the app in the background. It catches a build without `withBack`; it clears nothing and puts the
reader's place back. The emulator cannot run it: there any app that goes to the background, Android's own Settings too,
brings the whole system down (`TaskSnapshotPersister`, the `hasReadColorBufferDma` assertion below).

## Icon, splash, bar colours and Back

The app's mark, the wāw, white on madder ([docs/design.md](../docs/design.md)); the splash is the mark on the ground colour.
`web/scripts/icons.ts` draws the PNGs into `resources/` (tracked, so no build needs the font for them), and
`scripts/lib/resources.mjs` puts them, with the XML beside them, into the generated `android/` or `ios/`. `android.mjs`
and `ios.mjs` call it; after a `cap add` by hand, run `node scripts/lib/resources.mjs android|ios`. On Android it also
puts the Back button's lines into `MainActivity.java` (`withBack`): Capacitor's own shell leaves the app at the first
press. Status and navigation
bars are the ground colour with dark icons (`styles.xml` on Android; `SystemBars.style` in `capacitor.config.json`, part
of Capacitor's core, on both), and `backgroundColor` colours the web view. How the icon, splash and bars look on a phone,
emulator or simulator has not been checked by eye.

## What has been run, and what has not

Run: the Android emulator (AVD `almushaf`, Android 17, API 37, google_apis x86_64) and the iOS simulator (on GitHub's
Mac). All checks passed there. On one Android phone (Android 14, arm64, a small black-and-white screen; over Wi-Fi, `adb
pair`) the debug build of 2026-12-24 was installed by hand, opened and read, every sheet looked at (upright; on its side
the page and its bars only), and the Back check run (it clears nothing). An update over it (`adb install -r`, same day)
kept the reader's place and settings, and All stops drew and left out its stops there. The 13-line pages were opened
there too, in both scripts, with the stops, the rukūʿ marks, Compare, the word card and the black-and-white page. The build of
2026-12-25 went over it the same way: the stop signs, Go to with its search, Compare, large text, the options and the
Arabic interface were opened there, and the stops' data came from the app itself. That of
2026-12-26 too: free text (pinch, long scroll, by pages) and the three layouts scrolled, with touches sent through devtools. a to f
were not run on it: they turn airplane mode on, uninstall the app and clear its data, which is why `android.mjs` takes
an emulator only. Not run: an iOS device, a release build, signing, store packaging.

Rough Android emulator numbers: debug APK 186 MB (2026-12-26; web build about 1,020 MB unpacked, about a third of it for each page
layout, and a third of the whole the stops),
first page about 5 s from process start; a jump to another rāwī's page, its file read from the app, 0.2 to 0.8 s
(2026-12-24, median 0.6 s). A page turn in the iOS simulator took about 0.2 s when it was last measured.

Findings to keep in mind:

- `CapacitorStorage` works on Android unchanged. `LIBRARY_NO_CLOUD` is accepted (it maps to the app's `files/`, the same
  as `LIBRARY` and `DATA`); `readdir` returns `{name,type,size,mtime,ctime,uri}` with `type` `directory` or `file`;
  base64 without `encoding` round-trips; `recursive: true` makes parents. A missing file is `OS-PLUG-FILE-0008`, a missing
  parent without `recursive` is `OS-PLUG-FILE-0011`. Capacitor also logs each such rejection as a console error, so a
  normal first launch shows a `state.json ... does not exist` error line.
- `http://localhost:PORT` (via `adb reverse`) is reachable from the `https://localhost` page with the stock manifest: no
  cleartext or mixed-content block, so no test-only variant is needed.
- Emulator quirk: with the default GPU flags surfaceflinger aborts (`!hasReadColorBufferDma`) and restarts the framework
  every 25 s or so, and `adb screencap` aborts it even then. The script boots with `-feature -GLDirectMem` and takes
  devtools screenshots.
- Where Google's Maven answers 404 over IPv4, Gradle needs `JAVA_TOOL_OPTIONS=-Djava.net.preferIPv6Addresses=true`; the
  script retries with it.
- Pack files are served immutable, so a plain retry is answered from the web view's HTTP cache with the same bytes.
  `store.ts` retries with `cache: "reload"` (`web/test/store.test.ts`).

## Not built

No dependency has been added for these:

- status bar control from the page: Capacitor's core `SystemBars` can already show, hide and set the icons' style (not
  wired); anything more needs the `@capacitor/status-bar` plugin;
- haptics on a page turn or a stop: the `@capacitor/haptics` plugin;
- keeping the screen awake beyond the reader's `navigator.wakeLock`: a keep-awake plugin.
