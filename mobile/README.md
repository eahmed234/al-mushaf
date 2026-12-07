# al-Mushaf mobile spike (iOS)

The al-Mushaf apps for iOS and Android will be [Capacitor](https://capacitorjs.com) shells around the web renderer in
`web/` (decided 2026-12-07, `docs/decisions.md`, Rendering). This folder is the first step: a throwaway iOS app that
wraps the renderer demo as it is deployed at <https://al-mushaf.pages.dev>, plus a small harness that measures the
things that could make that plan fail on a phone.

**What it is for.** To find the platform risks before any app screen is designed:

- a. does HarfBuzz (WebAssembly) load and shape in WKWebView, does the font load;
- b. how long the first page takes to draw, and each page turn;
- c. memory and crashes over a long run of pages;
- d. can the app download reading packs from the site at runtime, store them and read them back intact;
- e. does the text look the same as in Safari on the same device.

**What it is not.** Not the app. No screens, no navigation, no design. Do not redesign anything, do not improve the
demo, and do not change anything outside `mobile/`. If the renderer misbehaves, that is a finding: write it down;
do not fix it here.

The repo's root rules (`.claude/CLAUDE.md`: book text, frozen uṣūl files, the data pipeline) are about the data side
and do not concern this work, with one exception that does: **never commit the mirrored site** (`mobile/www/`). It
holds Qurʾān page data generated from the site; it is gitignored, keep it that way.

## How it works

A clone of this repo cannot build `web/`: its `public/` folder is generated from sources that are not in git. So the
spike takes the web app exactly as it is deployed:

| File | Does |
| --- | --- |
| `scripts/mirror.mjs` | Copies the deployed site into `www/` (the Capacitor web folder): `index.html`, every hashed JS / WASM file it reaches, the font and its licence, `site.json`, the pack index `pack/v5/index.json` ([docs/packs.md](../docs/packs.md)) and, for the chosen ruwāt (default Ḥafṣ and Warsh, about 24 MB), their catalogue and every pack bundle (pages 1-604). The schema in `pack/v5/` is read from the deployed JS, and file names come from the index. Every pack and catalogue is checked against the index's byte count and sha256; the run fails, and leaves `www/` as it was, if a file is missing, not what the index says, not valid JSON, a bundle of another rāwī or other pages, a WASM file without the WASM header, a font whose sha256 is not the one the JS expects, or if the index is missing or of another schema. It adds or changes four things, listed in `www/spike/manifest.json`: the harness (`www/spike/`), one `<script src="/spike/probe.js">` line in `index.html`, and the pack index and `site.json` cut down to the mirrored ruwāt (the demo builds its rāwī menu from the index; with the full index, picking a rāwī whose files are not there fails without a message). The deployed index and `site.json` are kept as `www/spike/pack-index.full.json` and `www/spike/site.full.json`. |
| `harness/` | The spike harness (copied to `www/spike/`). The app opens on it (`server.appStartPath` in `capacitor.config.json`). It loads the demo in a frame and drives it through the URL (`#r=hafs&p=3`), the same way a link does. `probe.js` records errors and each drawn page. `redact.js` replaces the user-name part of `/Users/<name>/` paths in everything the harness shows or exports. |
| `scripts/serve.mjs` | Serves `www/` on <http://127.0.0.1:8798> to try the harness in a desktop browser. |
| `scripts/headless.mjs` | Runs the harness in a headless desktop Chrome (used on Linux, where it passes a, b, c and the download half of d). |
| `scripts/autostart.mjs`, `scripts/simulator.sh` | Optional: run checks a-d unattended in the iOS simulator, with screenshots of check e's pages (see "Running the checks unattended"). `redact.sed` is the path redaction `simulator.sh` applies to the files it collects. |
| `test/mirror.test.mjs` | The mirror script against a fake site laid out like the real one, offline: one good case, the schema finder, and 22 broken inputs it must reject. |
| `test/redact.test.mjs` | The home-path redaction (harness helper and `redact.sed` agree): paths it must change, text it must leave alone, and the committed reports must hold no user name. |
| `capacitor.config.json` | App id `dev.almushaf.spike` (provisional, see "Signing"), name al-Mushaf, web folder `www`. |

The native project (`ios/`) is not in git. You create it in step 5 with `npx cap add ios`: it is Capacitor's
template plus the app id, made in a second. (Tried on Linux: it generates the full Swift Package Manager project with
no Mac tools; it has never been opened in Xcode.)

## Prerequisites

Versions are from the Capacitor 9 docs (<https://capacitorjs.com/docs/getting-started/environment-setup>,
<https://capacitorjs.com/docs/updating/9-0>, <https://capacitorjs.com/docs/ios>), read on 2026-12-07. The macOS and
Apple silicon rows were taken second-hand, not from Apple's own page: confirm them at
<https://developer.apple.com/support/xcode/> before updating anything.

| Need | Version | Check with |
| --- | --- | --- |
| A Mac that runs Xcode 27 | believed Apple silicon only; unconfirmed | Apple menu > About This Mac |
| macOS | whatever Xcode 27 requires (believed Tahoe 26.6 or later; unconfirmed) | `sw_vers` |
| Xcode | 27.0 or later (Capacitor 9's requirement) | `xcodebuild -version` |
| Xcode command line tools | the ones of that Xcode | `xcode-select -p` (install: `xcode-select --install`) |
| An iOS simulator runtime | iOS 16 or later (installed with Xcode, or Xcode > Settings > Components) | `xcrun simctl list runtimes` |
| Node.js | 24 or later, with npm 11 or later (Capacitor CLI 9.1.0 requires Node >= 24) | `node -v`, `npm -v` |
| git | any recent | `git --version` |
| An iPhone or iPad for checks b-e | iOS 16 or later (Capacitor 9's minimum) | Settings > General > About |
| An Apple ID signed in to Xcode | a free personal team is enough for running on your own device | Xcode > Settings > Accounts |

Not needed: CocoaPods (Capacitor 9 uses Swift Package Manager; the generated project has no Podfile), Python, the
repo's `books/`, `sources/` or `build/` folders, or anything in `web/`.

Pinned in `package.json` and `package-lock.json`: `@capacitor/core` 9.1.0, `@capacitor/cli` 9.1.0, `@capacitor/ios`
9.1.0, `@capacitor/filesystem` 9.0.0 (the current stable releases on 2026-12-07). `npm audit` reports one advisory in
`tar` 7.5.x, which only the Capacitor CLI uses on your Mac (to unpack its own templates); the fix is tar 8, outside the
CLI's range. It does not reach the app.

## Steps

Run these in order. Each step says what you should see. If a step fails, stop and go to "When something fails".

1. **Get the branch.**
   ```sh
   git clone https://github.com/eahmed234/al-mushaf.git
   cd al-mushaf
   git checkout mobile-spike
   cd mobile
   ```
   Every command below runs in `mobile/`.

2. **Install.** `npm ci`. It ends with "added N packages" (an `npm audit` notice about `tar` is expected, see above).

3. **Test the mirror script.** `npm test`. Expected: `ℹ pass 24` and `ℹ fail 0`. No network needed.

4. **Mirror the site.** `npm run mirror`. Takes a few seconds to a minute, depending on the connection. Expected last
   two lines, with other numbers and names:
   ```
   mirror: 170 files, 23.9 MB, ruwāt hafs, warsh of 20, from https://al-mushaf.pages.dev in 4.2 s → …/mobile/www
   mirror: packs /pack/v5/index.json (schema 5, from the constant ta that packIndexPath defaults to in the JS), every file's bytes and sha256 as the index says; wasm /assets/harfbuzz-CODTKW78.wasm; font sha256 c99d91d61a17… matches the JS
   ```
   Lines starting `mirror: WARNING:` are to be copied into the report. A line starting `mirror: FAILED:` is a failure.
   Options: `--ruwat hafs,qalun` (any set), `--ruwat all` (all twenty, about 200 MB).

   Optional, and quick: `npm run serve`, then open <http://127.0.0.1:8798/spike/index.html> in Safari on the Mac and
   press "a. Engine". Desktop Safari is WebKit too, so this is an early sign. Stop the server with Ctrl-C.

5. **Create the iOS project.** `npx cap add ios`. Expected, among other lines:
   ```
   ✔ Adding native Xcode project in ios
   ✔ Copying web assets from www to ios/App/App/public
   [info] Found 1 Capacitor plugin for ios:
          @capacitor/filesystem@9.0.0
   [success] ios platform added!
   ```
   If it says `[warn] sync could not run--missing www directory`, step 4 did not complete: run it, then step 6.

6. **Sync.** `npx cap sync ios`. Expected: `Copying web assets from www to ios/App/App/public` and `Sync finished`.
   Run this again after every `npm run mirror`.

7. **Open in Xcode.** `npx cap open ios` (opens `ios/App/App.xcodeproj`). The first time, Xcode resolves the Swift
   packages from `node_modules` (status bar: "Resolving packages"); wait for it to finish. Capacitor 9 builds itself
   from source, so the first build is slow.

8. **Run on the simulator.** In Xcode's toolbar pick an iPhone simulator (iOS 16 or later), press Run (⌘R). The app
   opens on the harness: a page titled "al-Mushaf mobile spike", a row of buttons, and an empty frame. If the screen
   stays white, see "When something fails".

9. **Run on a device.**
   - Connect the iPhone; on the phone, allow the Mac ("Trust"). On iOS 16 and later turn on Settings > Privacy &
     Security > Developer Mode (the phone restarts).
   - In Xcode: select the `App` target > Signing & Capabilities. Tick "Automatically manage signing", set Team to your
     own (your personal team is fine).
   - Bundle Identifier: `dev.almushaf.spike`. If Xcode says it is not available, change it **in Xcode only** to
     something unique such as `dev.almushaf.spike.yourname`, and write the one you used in the report. Do not change
     `capacitor.config.json` for this.
   - Pick the phone in the toolbar, press Run. With a personal team, the first launch is refused until you trust the
     certificate on the phone: Settings > General > VPN & Device Management > your Apple ID > Trust.
   - Ask before anything that would use a paid developer account, create certificates outside this automatic flow, or
     change settings on the Apple ID.

10. **Attach Safari's Web Inspector** (needed to read errors): on the phone, Settings > Safari > Advanced > Web
    Inspector on (on newer iOS, Safari is under Settings > Apps). On the Mac, Safari > Settings > Advanced > "Show features for web developers". Then Safari's
    Develop menu > your phone or the simulator > the page `spike/index.html`. The Console tab shows the harness's
    lines (prefixed `[spike]`) and any error. Close the inspector while timing (b, c): it slows the page.

## The checklist

Do the checks on the device; also do a on the simulator. For each run, the harness writes its results as JSON in
three places: the text box under the buttons (and the clipboard, if allowed) after "Export JSON", one console line
starting `SPIKE_RESULT ` (Xcode's console and Safari's), and a file `spike-result-<time>.json` in the app's
Documents folder (Xcode > Window > Devices and Simulators > the phone > the app > gear > Download Container). Save
each JSON you report as `mobile/report/<check>-<device>.json`.

Note the device model and iOS version (Settings > General > About), the Xcode version and the build configuration
(Debug unless you changed it) once, in the report.

1. **a. Engine.** Press "a. Engine".
   - Pass: the harness prints `a. PASS`. It means: the WASM file is served (its content type is printed), it is
     valid and compiles; the font's sha256 matches; the demo drew Ḥafṣ page 3 with more than 20 glyph paths (152 on
     desktop Chrome; a broken font gives 0, with no error from the demo); no error was logged. It also says whether `WebAssembly.compileStreaming` works (if not, the demo falls back to a
     slower path; note it, it is not a failure).
   - Evidence: the JSON (`report/a-<device>.json`), a screenshot of the harness after the run
     (`report/a-<device>.png`).
   - Do it on the simulator and on the device.

2. **b. Page turns.** Press "b. Page turns". It loads the demo fresh for Ḥafṣ, then turns 20 pages (3-23), then the
   same for Warsh.
   - Result: for each rāwī, the time to the first page drawn (from the frame's start) and the median, 90th
     percentile and largest time per turn, with the demo's own split into layout and paint.
   - Pass: no failed turn. There is no time limit to meet: the numbers are the finding. For comparison, headless
     desktop Chrome on a Linux PC gave a first page of 138-257 ms (Ḥafṣ) and a median turn of 78-134 ms (Ḥafṣ) and
     90-148 ms (Warsh) over four runs.
   - Run it three times on the device; report all three. Also note the time from tapping the app icon to the harness
     appearing (by eye or a screen recording).
   - Evidence: `report/b-<device>-1.json` … `-3.json`.

3. **c. Long run.** Before starting, open Instruments (Xcode > Open Developer Tool > Instruments), choose the
   "Activity Monitor" template, select the phone, record. Find the WebKit web content process (its name contains
   `WebContent`) and the `App` process. Then press "c. Long run": 100 page turns of Ḥafṣ, 250 to 350 (all pack
   pages, across 13 bundle files).
   - Write down the memory ("Real Mem" or "Memory") of both processes before and after the run. Xcode's own memory
     gauge (Debug navigator) shows only the `App` process, not the web content.
   - Pass: the harness prints `c. PASS`, the app does not crash, and the memory does not keep growing from run to run
     (run c three times and compare).
   - If the app crashes or reloads during the run, start the app again: the harness then prints "The previous long run
     did not finish: it stopped at …". Copy that line, the Xcode console, and the device's crash log (Xcode > Window >
     Devices and Simulators > View Device Logs) into the report.
   - Evidence: `report/c-<device>.json`, a screenshot of Instruments after the run (`report/c-instruments.png`).

4. **d. Download.** On Wi-Fi, press "d. Download". It does what [docs/packs.md](../docs/packs.md) "Syncing" says an
   app does, in small:
   - fetches the live pack index (`https://al-mushaf.pages.dev/pack/v5/index.json`) twice: with the web view's own
     `fetch`, and with Capacitor's native HTTP (`CapacitorHttp`);
   - tries a conditional request (`If-None-Match`) both ways. From the web view this needs a CORS preflight, and on
     2026-12-07 the site answered the preflight with 405 and no `Access-Control-Allow-Headers`, so it fails in
     Chrome. Natively there is no preflight, and the expected answer is 304;
   - counts what changed in the live index since the mirror, for the ruwāt in the app;
   - downloads a rāwī that is not in the app (Qālūn: its catalogue and 76 bundles, about 12 MB) the way that worked,
     and checks every file's byte count and sha256 against the live index. If any file is missing or wrong, it starts
     again from the index, at most three times;
   - writes the index and the files with the Filesystem plugin into `LIBRARY_NO_CLOUD` (the app's Library folder,
     excluded from iCloud backup), reads them back and checks them again.
   - Result: whether plain `fetch` works from the app's origin (`capacitor://localhost`) or is blocked (CORS), whether
     the ETag can be read either way, the conditional request's answers, MB and seconds, the write and read times,
     the file's URI on the phone.
   - Pass: `d. PASS`: every file is what the live index says, both as downloaded and as read back.
   - Also note: "live site is the deploy that was mirrored" or "HAS CHANGED" (if it changed, run step 4 and 6 again
     before check e).
   - Optional: turn on Airplane mode and press d again; report the error text (that is how the app will see "offline").
   - Evidence: `report/d-<device>.json`.

5. **e. By eye.** In the app, press "Demo full screen" (it opens the demo at Ḥafṣ page 3; to come back to the
   harness, close the app from the app switcher and open it again). In Safari on the same phone, open the same pages
   on the live site. Use the demo's own Rāwī and Page controls in the app.

   | Page | In Safari |
   | --- | --- |
   | Ḥafṣ page 3 | <https://al-mushaf.pages.dev/#r=hafs&p=3> |
   | Warsh page 3 | <https://al-mushaf.pages.dev/#r=warsh&p=3> |
   | Ḥafṣ page 300 | <https://al-mushaf.pages.dev/#r=hafs&p=300> |
   | Warsh page 50 | <https://al-mushaf.pages.dev/#r=warsh&p=50> |
   | Warsh page 600 | <https://al-mushaf.pages.dev/#r=warsh&p=600> |

   Take a screenshot of each in both (side button + volume up), same orientation, same zoom. Compare the line breaks,
   the letters and marks, the colours, the sūrah header, and look for missing glyphs (empty boxes) or text outside the
   page. Also note how the demo's header sits under the status bar and notch in the app (the demo was not written for
   that; a finding, not something to fix).
   - Pass: the page area looks the same in both. Any difference is listed with both screenshots.
   - Evidence: `report/e-<page>-app.png` and `report/e-<page>-safari.png` for each row.

## When something fails

1. Copy the exact error text and say where it came from:
   - the build: Xcode's Report navigator (⌘9) > the build > the red line, expanded;
   - the web page: Safari's Web Inspector console attached to the app's web view (step 10), and the harness's own
     lines (it prints every error it catches, with the stack);
   - the app or the phone: Xcode's console (bottom pane while running) and the device log (Window > Devices and
     Simulators > View Device Logs).
2. Try the likely causes for that kind of failure:

   | Symptom | Likely cause, what to try |
   | --- | --- |
   | `npm ci` refuses, "Unsupported engine" | Node older than 24: install Node 24 or later. |
   | `cap add ios` warns "missing www directory", or the app shows "Cannot read the mirror's manifest" | Step 4 not done or failed: `npm run mirror`, then `npx cap sync ios`. |
   | Xcode: "Missing package product 'Capacitor'" or package resolution errors | `npm ci` then `npx cap sync ios` again; File > Packages > Reset Package Caches. |
   | Xcode: an error about the iOS deployment target or Swift version | Xcode older than 27: check `xcodebuild -version`. |
   | Signing: "No profiles for 'dev.almushaf.spike'" / "not available" | Choose your team; change the bundle id in Xcode only (step 9). |
   | "Untrusted Developer" on launch | Trust the certificate on the phone (step 9). |
   | White screen | Web Inspector console (step 10); check `ios/App/App/public/spike/index.html` exists (`npx cap sync ios`). |
   | a: WASM or font check fails, or 0 glyph paths | Copy the harness lines and the console. With 0 glyph paths and no error, the font did not load (the demo does not report that itself). |
   | d: `fetch` fails with a CORS or "Load failed" error | Expected to be possible; it is the finding. The native way should still work; report both. |
   | d: `wrong or missing` after three attempts | Copy the line (it names the file, its bytes and sha256 and the index's). If the live site was deployed during the run, run d again. |

3. Record it in the report, with what you tried. Do not work around a failure silently, and do not edit the mirrored
   web code (`www/`) to hide it. A fix that belongs to the shell (`capacitor.config.json`, the harness, the mirror
   script, the native project's settings) may be made in `mobile/`, and is described in the report. A problem in the
   renderer itself is reported, not fixed.

## Reporting back

1. Fill in `SPIKE_REPORT.md` (in this folder) in place: every check gets a result, numbers and evidence paths. A check you did not run is written "not run", with the reason. Put screenshots and JSON files
   under `mobile/report/`.
2. Commit only `mobile/SPIKE_REPORT.md`, `mobile/report/` and any change you made in `mobile/` to make it work.
   Never `www/`, `ios/`, `node_modules/`. Check with `git status` that nothing else is staged.
3. Commit messages: a subject of at most 72 characters saying what changed ("Spike report: iPhone 15, iOS 27.1"),
   a blank line, then details in the body.
4. Push the branch: `git push origin mobile-spike` (Yusuf has push access to the repo). Push to this branch only,
   never to `main`.

## Running the checks unattended

There is no CI for this folder (a GitHub workflow was tried and dropped on 2026-12-07: its Mac jobs waited too long
in GitHub's queue). The checks are run by hand: on Linux or a Mac with `npm test` and the headless Chrome run
(`npm run serve`, then `npm run headless -- --chrome /path/to/chrome`), and on the Mac in Xcode as the steps above say.

To run checks a-d, and put check e's five pages on screen for screenshots, in the simulator without pressing buttons (useful for an assistant, or to repeat a run):

```sh
npm run mirror
node scripts/autostart.mjs          # writes www/spike/autorun.json: the harness starts by itself, 100-page long run, then check e's pages
npx cap sync ios
xcodebuild -project ios/App/App.xcodeproj -scheme App -configuration Debug \
  -destination 'generic/platform=iOS Simulator' -derivedDataPath /tmp/spike-dd CODE_SIGNING_ALLOWED=NO build
bash scripts/simulator.sh /tmp/spike-dd report/simulator
```

`simulator.sh` boots the newest iPhone simulator, installs and starts the app, waits up to 10 minutes for the
harness's result, and leaves the JSON, screenshots and the app's output in `report/simulator/`; it exits 1 if a check
failed or no result came. **These two scripts and the `xcodebuild` line were written on Linux and have never run on a
Mac**: if one fails, that is a finding about the script, not about the app; fix it in `mobile/` and say so in the
report. Run `npm run mirror` and `npx cap sync ios` again afterwards to get the app back to its buttons. The simulator
says nothing about a phone's timings or memory, about signing, or about check e.

**Check e's pages.** `autostart.mjs` also writes a `pages` list (Ḥafṣ 3, Warsh 3, Ḥafṣ 300, Warsh 50, Warsh 600: the
five of check e; the mirror holds all of them). After checks a-d and the JSON export, the harness makes the demo fill
the screen (its frame, not the "Demo full screen" button, which leaves the harness page), loads each page, and when it
is drawn writes a small marker file `spike-shot-<n>-<rawi>-p<page>.marker` into the app's Documents folder and
holds the page for 5 seconds. `simulator.sh` polls for new markers and runs `xcrun simctl io <udid> screenshot` into
`e-<rawi>-p<page>.png`, then stops at `spike-e-result.json` (copied as `e-result.json`) or after 150 seconds without a
new marker. The outcome is under its own key (`e` in `window.__spikeE` and `e-result.json`); it is not in the result
JSON, which is exported before this step, and it never changes a-d or the exit code. These screenshots show the demo
in the iOS web view, but they are not the Safari comparison: check e by eye still needs the phone and Safari. **The
screenshot step was written on Linux and has not run on a Mac**; on Linux only the harness side ran (headless Chrome
shows all five pages and has no Filesystem plugin, so no markers).

**Home paths.** The simulator's file URIs hold the Mac user's name (`/Users/<name>/Library/...`). The harness
replaces that name with `<user>` in every line it shows and in the JSON it exports and prints, and `simulator.sh`
does the same (with `scripts/redact.sed`) to `app-stdout.log`, `app-stderr.log`, `device.log` and the copied JSON,
because Capacitor prints its own lines with the URIs. **That redaction in `simulator.sh` was written on Linux and has
not run on a Mac.** Screenshots are not edited: the log text in them shows the path, so look at a screenshot before
committing it. `report/simulator/final.png` and `report/simulator-2/final.png` both show it.

## Android

Not part of this spike. The same `www/` and harness should run unchanged in an Android shell (`npm install
@capacitor/android@9.1.0`, `npx cap add android`; tried on Linux: it generates the project). What is expected to be
the same: the renderer, the mirror, the harness. What may differ: the web view is Chrome's (Android System WebView),
the origin is `https://localhost`, Capacitor 9 needs Android Studio 2026.1.4 or later and Android 8 (API 26) or
later. Android will be its own spike.

## For an AI assistant

Read this file and follow it top to bottom. Work only in `mobile/`. Run the checklist and fill in `SPIKE_REPORT.md`.
Stop and ask the person before anything that involves their Apple account, signing identities or certificates, a
paid developer programme, or installing or updating system software (Xcode, macOS, Node). Never invent a result: a
check that was not run is written "not run", and every number in the report comes from the harness's JSON, Xcode or
Instruments.

## Notes for maintainers

- The mirror reads the pack schema from the deployed JS (`packSchemaOf` in `scripts/mirror.mjs`): a literal
  `pack/vN/index.json`, or the minified `const X=5, f=(t=X)=>\`pack/v${t}/index.json\`` that `web/src/pack.ts`
  `packIndexPath` becomes. If neither is found it stops and asks for `--pack-schema N`. A new schema (`pack/v6/`)
  needs no change here, as long as the index keeps the fields of [docs/packs.md](../docs/packs.md). The mirror stops
  with a clear message if the index lacks `bundles` / `options`, an entry lacks `file` / `sha256` / `bytes` / `pages`, a
  key is not `{rawi}/pAAA-BBB`, a file is not named by its sha256, if `site.json` loses `views` / `surahs` or a view
  template gains a placeholder other than `{rawi}` and `{page3}`, or if the JS stops naming exactly one `.otf` and one
  `.wasm`. A new `site.json` schema number alone only warns.
- Check d compares against the live index's hashes, as an app would; the mirror checks against the index it fetched.
- The harness reads the demo through the URL hash and `window.__last`; if the demo stops setting `__last`, every
  check times out (60 s) with "no page drawn".
- Capacitor iOS cannot start on a path with a query (`server.appStartPath` is joined to a file path and checked for
  existence; `"/spike/index.html?auto=1"` stops the app at launch), so `scripts/autostart.mjs` passes its settings in
  `www/spike/autorun.json`.
