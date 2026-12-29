# Wujūh mobile shell (Capacitor)

The iOS and Android apps are a [Capacitor](https://capacitorjs.com) shell around the web build `web/dist-app/`
(`npm run build:app` in `web/`: the renderer plus `data/v6/` as the seed, every reading of the twenty ruwāt in every page
layout with the stops, the madd signs' places, the verses of the rulings and the words to search) that takes corrected
readings, stops, signs and verses from the site into device storage ([docs/render.md](../docs/render.md#the-app-entry),
[docs/packs.md](../docs/packs.md)). The app has no design of its own and does not use Ionic. Its id is
`app.wujuh` (`appId` in `capacitor.config.json`), after the site's name; it is the installed app's identity and cannot change once a
store has it.
A generated `android/` or `ios/` keeps the id it was made with, so the scripts refuse one of another id and say how to
move it out of the way.

## Android

Needs Node 24+, JDK 21 (`JAVA_HOME`), the Android SDK (`ANDROID_HOME`, default `~/Android/Sdk`: platform 37,
build-tools 37, platform-tools, emulator, an AVD named `almushaf`), and `web/node_modules` and `web/public`
(`npm run assets` in `web/`). Versions: Capacitor 9.2.1, `@capacitor/filesystem` 9.0.0 (pinned; compileSdk 37,
AGP 9.4.1, minSdk 26).

```
cd mobile && npm ci
node scripts/android.mjs        # build web, cap add/sync android, assembleDebug, boot an emulator if none, install, check
```

Flags: `--no-web`, `--no-gradle`, `--only a,b,c,d,e,f`, `--keep-emulator`, `--port`. The exit code is 0 only if every check
passed. The version is `version` in `package.json`; the scripts write it into the Android project, with the `versionCode`
made from it (`scripts/lib/project.mjs`). The tests of the scripts' own rules are `npm test`. The checks run on an
emulator only: with a phone connected too, every command goes to the emulator (`onlyEmulator`).
`DATAHOST_DIR` (default in the OS temp folder, outside the repo) is where check d's local host is built.

Evidence goes to `report/android/`: `result.json`, screenshots, `e_plugin_probe.json`, `app-logcat.txt` (warnings,
errors and lifecycle only), `gradle-tail.txt`. PNGs and logs are gitignored. `android/` and `ios/` are generated and not
committed.

State is read from the web view over its devtools socket (debug build; `adb forward` to
`webview_devtools_remote_<pid>`, Chrome DevTools protocol, `scripts/lib/cdp.mjs`). Screenshots are the web view's own
(`Page.captureScreenshot`). `capacitor.config.json` leaves `android.webContentsDebuggingEnabled` unset, so Capacitor
opens that socket in a debug build and not in a release one.

## A release build

Once, the maintainer makes the signing key, outside the repo. `keytool` asks for a password:

```
keytool -genkeypair -v -keystore ~/wujuh-release.jks -alias wujuh -keyalg RSA -keysize 4096 -validity 10000 -dname "CN=Wujuh"
```

**Back the file and its password up in two places**, not both on this computer (the file and the password in a password
manager, say, and the file on a drive kept elsewhere). Android takes an update only from the same key, so without it nobody
who has a copy signed with it can update it.

Four variables say where the key is; nothing writes their values down. In bash (in fish, `read -s -x NAME` for the
passwords), typed so that the password stays out of the shell's history:

```
export WUJUH_KEYSTORE=$HOME/wujuh-release.jks WUJUH_KEY_ALIAS=wujuh
read -rsp 'Password: ' WUJUH_KEYSTORE_PASSWORD && export WUJUH_KEYSTORE_PASSWORD
export WUJUH_KEY_PASSWORD="$WUJUH_KEYSTORE_PASSWORD"   # keytool's one password is both
```

Then raise `version` in `package.json` if this version has been given to anyone, and:

```
cd mobile && node scripts/release.mjs
```

It builds the web app, syncs, runs `clean assembleRelease bundleRelease`, and signs with `apksigner` and `jarsigner`. It
starts no emulator and runs no checks. It refuses (`scripts/lib/gates.mjs`):

- a tree that is not clean, or a commit that is on no branch of the remote (as this clone last saw it);
- a page, script or config in the app with an address of the build machine (`localhost`, `127.0.0.1`);
- readings in the app that are not the live site's (the app's `data/v6/index.json` against that of al-mushaf.pages.dev, the
  stamp of the build left out), or a live site that cannot be asked. So a change is pushed and deployed first, and
  `npm run assets` in `web/` is run from that commit.

`node scripts/release.mjs --force` builds all the same and says, before and after, what it let through. The results are `build/release/wujuh-<version>.apk` (to install by hand) and
`wujuh-<version>.aab` (for a store). The release build is minified (Capacitor's template) and the checks above run the
debug build, so open the APK on a phone before giving it out.

### Which key signs what a phone installs

Google Play takes a new app as an `.aab` and signs what phones install itself (Play App Signing; the facts here are from
[Android's page on app signing](https://developer.android.com/studio/publish/app-signing), read 2026-12-28). **The
maintainer chooses at the first release, in the Play Console's App signing section:**

- **Google makes the app signing key** (what happens if nothing is chosen). `wujuh-release.jks` is then only the upload key,
  and a lost one can be reset in the Console. An APK signed with it and handed out (from GitHub, say) and the app from Play
  have different signatures: neither can update the other, so a reader changes from one to the other only by uninstalling
  (after "Save a copy").
- **You give Google your key** (`wujuh-release.jks`) as the app signing key. The APK and the app from Play then update each
  other. Google does not give the key back, so the file stays yours to keep; a separate upload key can be registered.

Choose before the first upload: a phone takes updates only from the key it installed the app with.

A debug build installed under the old id `dev.almushaf.app` is another app: the new one installs beside it, and its
bookmarks and saved choices do not come over: the builds released under the old id cannot save a copy. A debug build under
the new id is signed with another key than the release, so it has to be uninstalled first: keep what it holds with "Save a
copy" in Settings, and take it up again with "Bring in a copy".

## Before the first upload to Play

- [ ] The app id is the one wanted: Play never lets it change.
- [ ] The key is chosen ("Which key signs what a phone installs") and backed up.
- [ ] `version` in `package.json` has not been uploaded before (the version code is made from it).
- [ ] `node scripts/release.mjs` without `--force`, and its APK opened on a phone: in light and in dark mode, the Back
      button, sharing a word and a copy of the bookmarks.
- [ ] A privacy policy at a public address, and a contact address.
- [ ] The account's testing requirement, **to be confirmed in the Play Console**: a personal developer account made after
      13 November 2023 has to run a closed test with at least 12 testers opted in for 14 days running before it may publish to
      everyone ([Google's page](https://support.google.com/googleplay/android-developer/answer/14151465), seen through a
      search's summary only). Find the testers before the two weeks are needed.
- [ ] The listing's assets, kept in `resources/play/` ([Google's page](https://support.google.com/googleplay/android-developer/answer/9866151), not
      read; confirm each size in the Console):

| Asset | What Play asks | In the repo |
|---|---|---|
| App icon | 512×512 PNG, a full square (Play rounds it) | `resources/play/icon-512.png` (`node scripts/play_icon.mjs`, needs `rsvg-convert`). Not `web/icons/icon-512.png`: its corners are rounded and clear |
| Feature graphic | 1024×500, PNG or JPEG without transparency | none |
| Phone screenshots | at least 2 | none (the checks' pictures are not committed) |
| Tablet screenshots | for the 7 and 10 inch listings | none |
| Short and full description | at most 80 and 4,000 characters; with "Wujuh" written plainly too, so that a search finds it | none |

The Console also asks its own questions (data safety, content rating, audience), which are the maintainer's to answer.

## iOS

`.github/workflows/ios.yml` builds the app on a GitHub Mac and runs `node scripts/ios.mjs`, after CI has passed on `main`
and only if `mobile/` or `web/` changed since the last run that passed, or by hand (`gh workflow run ios.yml`). The app is
made of the site that CI run built (its artifact `site`, `web/scripts/assets_from_site.mjs --dir`), so the run needs no
books or sources, and neither the live site nor a deploy changes a result. CI and the deploy do not wait for it. When
GitHub has no Mac free the job ends after 15 minutes with no step run; `ios-retry.yml` starts it again, five attempts at
most. That is not a failure of the app; a check that failed is not run again. The page drives itself with
`ios-test/probe.js`, which is added to the test app only. Evidence is the run's `ios-report` artifact
(`report/ios/`).

`scripts/ios.mjs` needs a Mac with Xcode. Flags: `--no-web`, `--no-build`, `--only ab,c,d,e,f,g`, `--port`, `--keep-sim`.
Check g sets the simulator's language to Arabic, starts it again and sees that a fresh install opens in Arabic by itself (check a's
start, in English, is what it is held against), then puts the language back.

WebKit lists none of an app's own files under `performance`'s resources, so the probe counts what the page fetches itself; a
run in which it counts nothing fails (check b).

### On an iPhone

The same run then builds the app for a real iPhone (`node scripts/ipa.mjs`, a Release build for the live site, web debugging
off) and, where every check passed, keeps it as the artifact `wujuh-iphone-unsigned`: `wujuh-<version>-unsigned.ipa`. The
script reads the built app back and refuses one of another id, version or build number, without the privacy manifest or
the answer on encryption, with the test's probe or the test's site in it, or with no readings. The version is
`package.json`'s, as on Android. The build number (`CFBundleVersion`) is apart from it: the UTC time of the build,
`YYYYMMDDHHMM`, so a build App Store Connect turns down is made again and uploaded at the same version.

For the store the scripts set (`scripts/lib/resources.mjs`): `PrivacyInfo.xcprivacy` in the app target (no tracking, nothing
collected; the Filesystem plugin's file times, reason `C617.1`), `ITSAppUsesNonExemptEncryption` false (https alone), and no
`armv7` among the required capabilities. The app is for iPad too, so the listing needs iPad screenshots as well.

```
gh run download RUN -n wujuh-iphone-unsigned
```

An iPhone opens only what an Apple account has signed, so the file is signed by whoever installs it:

- **A free Apple account**: a tool such as Sideloadly or AltStore, on Windows or a Mac with the phone connected, signs the
  file and installs it. The phone asks to trust the account (Settings, General, VPN & Device Management) and to turn on
  Developer Mode. The signing lasts 7 days
  ([Apple's comparison](https://developer.apple.com/support/compare-memberships)), then the same is done again; for trying it only.
- **The Apple Developer Program** (paid, the maintainer's to join): TestFlight, whose builds last 90 days and reach testers
  by a link, and the App Store. The signing step for it is not written.

## The checks

Both run these:

- a: offline start on the app's own copy (on iOS, `a_bars_safe_area` also measures the phone's bars and the app's note,
  put up for it, against the safe area, must catch the spacing taken out, and fails if an offline start shows the note by
  itself);
- b: pages and their timings (on Android then `a13_lines_offline`: a 13-line page, its words and their signs read from
  the app, still offline);
- c: online, "Readings are up to date." (on iOS the site is a local host with the readings the app was built with, and
  `c_live_site_answers` asks the live site for its index only; on Android it is the live site, so the app must be built
  with the readings that are deployed);
- d: a local host (`scripts/lib/datahost.mjs`) serves the app's `data/v6/` with two files of one part changed: Warsh's
  words on page 50 lose their madd letters, and the card of a word written the same at a stop says the host's words. The
  host names the files and checks its tree with the web's own functions (`web/scripts/data_tree.ts`,
  `web/src/readings.ts`).
  - d1: a sync downloads the index and those two files and nothing else, stores the bytes the index names and says so;
    the page open keeps what it had;
  - d2: reopened with the host unreachable, page 50 has fewer ṭūl signs, read from storage (on Android the stop's card
    says the host's words too);
  - d3: reopened with the host reachable, the readings are current;
  - d5, on Android only: a second update, the replaced files deleted at the next launch;
  - d4: a file with one byte flipped gives "Update failed": it is asked again past the web view's HTTP cache, never
    stored, and no `state.json` is written;
  - d6: a host with no index (404): the app says it is too old, stores nothing and keeps reading.

  On Android all of d runs in airplane mode, so the host, over `adb reverse`, is the one site the app can reach;
- e: the Filesystem plugin's call shapes and error texts;
- f: the stores of apps built before schema 6 (`packs/`, `stop/`, `madd/`, `shawahid/` under `LIBRARY_NO_CLOUD`), put
  there before a start, are gone after it, and another folder is left.

The Back button has its own, for a phone: `node scripts/back.mjs`. Back closes the open margin and the app stays, undoes a
jump, and at last leaves the app in the background. It catches a build without `withBack`; it clears nothing and puts the
reader's place back. The emulator cannot run it: there any app that goes to the background, Android's own Settings too,
brings the whole system down (`TaskSnapshotPersister`, the `hasReadColorBufferDma` assertion below).

## Icon, splash, bar colours and Back

The app's mark, the wāw, white on madder ([docs/design.md](../docs/design.md)); the splash is the mark on the ground colour,
and on an Android phone in dark mode Night's madder on Night's page. The icon has a monochrome layer for Android's themed
icons. `web/scripts/icons.ts` draws the PNGs into `resources/` (tracked, so no build needs the font for them), and
`scripts/lib/resources.mjs` puts them, with the XML beside them, into the generated `android/` or `ios/`. `android.mjs`,
`release.mjs`, `ios.mjs` and `ipa.mjs` call it; after a `cap add` by hand, run `node scripts/lib/resources.mjs android|ios`. On iOS it also names the app's
languages in `Info.plist` (`CFBundleLocalizations`), on which the language a web view tells its page goes. On Android it also
puts the Back button's lines into `MainActivity.java` (`withBack`): Capacitor's own shell leaves the app at the first
press. Status and navigation
bars are the ground colour with dark icons (`styles.xml` on Android; `SystemBars.style` in `capacitor.config.json`, part
of Capacitor's core, on both), and `backgroundColor` colours the web view. A new reader's page colour is the
device's (`web/src/theme.ts`; one who had the app before keeps the white page), so on a phone in dark mode he goes from the dark splash to the Night page. On Night, chosen or the
device's, the page asks for light
icons (`web/src/theme.ts` `dressBars`), where it is drawn behind the bars: on an iPhone, and on Android from web view 140 on; an
older one leaves a white strip there, so its icons stay dark. The bars were looked at in the Android emulator on 2026-12-27, by
day and at night (`adb emu screenrecord screenshot FILE`; `adb screencap` brings the emulator down); the icon and the
splash, and the bars on an iPhone, have not been checked by eye.

## What else the scripts set on Android

- **Backup**: Android's backup and the copy to a new phone keep the settings and bookmarks and leave out the synced readings
  (`files/readings/`), which would pass the backup's 25 MB and are fetched again.
- **An old web view**: below `android.minWebViewVersion` (`capacitor.config.json`, 108: the page's `dvh`) the app shows
  `resources/android/webview.html`, in English and Arabic, asking for an update. The same page is shown if the app's own page
  fails to load.
- **Language**: Android 13 and later offer English or Arabic for this app alone, which the app follows unless the reader
  chose a language in its Settings.
- **Sharing**: the file provider hands out files of the app's cache alone, where a shared file is written.
- **Back**: the callback is on only while the page has a place to go back to, heard of through the web view client (which
  replaces Capacitor's with one of the same kind), so that with none Android leaves the app itself. Below Android 12 it stays
  on, or the activity would be closed. Not tried on a phone: `node scripts/back.mjs`.

## What has been run, and what has not

Run: the Android emulator (AVD `almushaf`, Android 17, API 37, google_apis x86_64), 2026-12-27: every check passed
on the build released as `app-2026-12-27.2`, over several runs (three were cut short by the crash of the emulator's system
said above); installed over the release before it, that build kept the reader's place and choices. The iOS simulator
(iPhone 18 Pro, iOS 27.2), 2026-12-27: every check passed on 3782076, and the unsigned app for an iPhone was built
after them (8.3 MB, iOS 16 or later). On one Android
phone (Android 14, arm64, a small black-and-white screen; over Wi-Fi, `adb pair`) the debug build of 2026-12-24 was installed by hand, opened and read, every sheet looked at (upright; on its side
the page and its bars only), and the Back check run (it clears nothing). An update over it (`adb install -r`, same day)
kept the reader's place and settings, and All stops drew and left out its stops there. The 13-line pages were opened
there too, in both scripts, with the stops, the rukūʿ marks, Compare, the word card and the black-and-white page. The build of
2026-12-25 went over it the same way: the stop signs, Go to with its search, Compare, large text, the options and the
Arabic interface were opened there, and the stops' data came from the app itself. That of
2026-12-26 too: free text (pinch, long scroll, by pages) and the three layouts scrolled, with touches sent through devtools. a to f
were not run on it: they turn airplane mode on, uninstall the app and clear its data, which is why `android.mjs` takes
an emulator only. Not run: an iOS device, an Android release build, signing, store packaging.

Changed on 2026-12-28 and **not run on any device, emulator or simulator**: the backup rules, the error page for an old web
view, the themed icon, the dark splash, the per-app language, the narrowed file sharing, the release script's refusals in a
real release, and on iOS the privacy manifest, the encryption answer and the build number. `npm test` covers the scripts' own
rules; the Android resources were linked with `aapt2` and `MainActivity.java` compiled against stand-ins for Capacitor's
two classes, with no Gradle build. Nor has Back since it came to follow the page's history (`MainActivity.java` compiled
against Capacitor's built classes, with no Gradle build).

Rough Android emulator numbers (2026-12-27): debug APK 15 MB (web build 54 MB unpacked), first page about 3 s from
process start; a jump to another page, its files read from the app, 0.06 to 0.2 s. A page turn in the iOS simulator took
about 0.2 s when it was last measured.

Findings to keep in mind:

- `CapacitorStorage` works on Android unchanged. `LIBRARY_NO_CLOUD` is accepted (it maps to the app's `files/`, the same
  as `LIBRARY` and `DATA`); `readdir` returns `{name,type,size,mtime,ctime,uri}` with `type` `directory` or `file`;
  base64 without `encoding` round-trips; `recursive: true` makes parents. A missing file is `OS-PLUG-FILE-0008`, a missing
  parent without `recursive` is `OS-PLUG-FILE-0011`. Capacitor also logs each such rejection as a console error, so a
  normal first launch shows a `state.json ... does not exist` error line, and each launch one `rmdir` line for every old
  store that is not there (`dropOld`).
- `http://localhost:PORT` (via `adb reverse`) is reachable from the `https://localhost` page with the stock manifest on
  the emulator's Android 17, so its runs need no test-only variant. A phone on Android 14 refuses it
  (`net::ERR_CLEARTEXT_NOT_PERMITTED`): there, answer such a request through the devtools (`Fetch.requestPaused`). The
  site itself is https and is reached on both.
- Emulator quirk: with the default GPU flags surfaceflinger aborts (`!hasReadColorBufferDma`) and restarts the framework
  every 25 s or so, and `adb screencap` aborts it even then. The script boots with `-feature -GLDirectMem` and takes
  devtools screenshots.
- Gradle's incremental packaging keeps the room of files taken out of the app: built over an older tree the debug APK
  stayed 182 MB, and 15 MB after `./gradlew clean`.
- Where Google's Maven answers 404 over IPv4, Gradle needs `JAVA_TOOL_OPTIONS=-Djava.net.preferIPv6Addresses=true`; the
  script retries with it.
- The readings' files are served immutable, so a plain retry is answered from the web view's HTTP cache with the same bytes.
  `store.ts` retries with `cache: "reload"` (`web/test/store.test.ts`).

## Not built

No dependency has been added for these:

- haptics on a page turn or a stop: the `@capacitor/haptics` plugin;
- keeping the screen awake beyond the reader's `navigator.wakeLock`: a keep-awake plugin.
