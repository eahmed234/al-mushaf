# Mobile spike report (iOS)

Filled in by the person who ran the spike (`mobile/README.md`). Every number comes from the harness's JSON, Xcode
or Instruments. A check not run says "not run" and why. Evidence files are under `mobile/report/`.

## Environment

| | |
| --- | --- |
| Date(s) | 2026-12-07 (simulator only, run by Claude Code on Yusuf's Mac) |
| Mac model, chip | Mac14,10 (MacBook Pro), Apple M2 Pro |
| macOS (`sw_vers`) | 27.2.1 (26B131) |
| Xcode (`xcodebuild -version`) | Xcode 27.2, build 27B52 (iOS simulator runtime 27.2, 24B8117, installed by Yusuf) |
| Node, npm (`node -v`, `npm -v`) | v26.13.1, 11.20.0 |
| Commit of `mobile-spike` used (`git rev-parse --short HEAD`) | 6d2f225 |
| Mirror: date, ruwāt, files, MB (last line of `npm run mirror`, and any WARNING lines) | 2026-12-07 17:00 UTC; `mirror: 170 files, 23.9 MB, ruwāt hafs, warsh of 20, from https://al-mushaf.pages.dev in 3.7 s`; wasm `/assets/harfbuzz-CODTKW78.wasm`, font sha256 c99d91d61a17… matches the JS; no WARNING lines |
| Simulator (device type, iOS version) | iPhone 18 Pro, iOS 27.2 (402x874 @3x). The web view's user agent says `iPhone OS 18_7` (as recorded in the JSON) |
| Device (model, iOS version) | not run: no phone connected yet |
| Build configuration (Debug / Release) | Debug, built with the README's `xcodebuild … CODE_SIGNING_ALLOWED=NO` line (not from the Xcode GUI) |
| Bundle identifier used, signing team type (personal / paid) | `dev.almushaf.spike`; unsigned (simulator, ad-hoc linker signature); no team |
| Changes made in `mobile/` to make it build or run (with the diff or a description) | `scripts/simulator.sh`: the output folder is made absolute (see Steps); `.gitignore`: `report/*/device.log` (the simulator's system log, 4-8 MB of OS lines with local paths) |

## Steps 1-10

For each step that did not go as the README says: the step, the exact output or error, what you did.

- Steps 2-6 went as the README says: `npm ci` (added 101 packages, the one `tar` advisory), `npm test` (`ℹ pass 24`,
  `ℹ fail 0`), `npm run mirror` (above), `npx cap add ios` (`[success] ios platform added!`, filesystem 9.0.0 found),
  `npx cap sync ios` (`Sync finished`). The simulator build: `** BUILD SUCCEEDED **`, with the line
  `IDERunDestination: Supported platforms for the buildables in the current scheme is empty.` (harmless here).
- Before Xcode was set up: `xcode-select -p` pointed at `/Library/Developer/CommandLineTools`, so `xcodebuild` said
  `tool 'xcodebuild' requires Xcode, but active developer directory '/Library/Developer/CommandLineTools' is a command
  line tools instance`. Worked around with `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer`; Yusuf then ran
  `sudo xcode-select -s /Applications/Xcode.app/Contents/Developer`. Xcode 27.2 came with no iOS simulator runtime
  (`xcrun simctl list runtimes` empty); Yusuf installed iOS 27.2.
- Steps 7-10 (Xcode GUI, device, Web Inspector): not run; the unattended route was used instead.
- **`scripts/simulator.sh` (unattended run), first time on a Mac:** install worked, launch failed:
  `An error was encountered processing the command (domain=FBSOpenApplicationServiceErrorDomain, code=3): Simulator
  device failed to launch dev.almushaf.spike. Underlying error (domain=FBSOpenApplicationServiceErrorDomain, code=3):
  Process failed to launch.` (a later attempt: `domain=NSPOSIXErrorDomain, code=3 … No such process`). Cause, tried
  each way: `simctl launch --stdout=report/…` with a **relative** path fails every time; the same with an absolute
  path, or with no `--stdout`, launches. Fix: the script makes its output folder absolute. Run 1 below is the app
  launched by hand (`xcrun simctl launch`) after the script's failure; run 2 is the fixed script from a fresh install,
  start to finish (`a: PASS`, `b: PASS`, `c: PASS`, `d: PASS`). Afterwards `npm run mirror` and `npx cap sync ios`
  put the app back on its buttons.

## a. Engine

| | Simulator | Device |
| --- | --- | --- |
| Result (PASS / FAIL / not run) | PASS (runs 1 and 2) | not run (no device yet) |
| WASM content type, compile ms, compileStreaming | `application/wasm`, 444,394 bytes, sha256 matches; compile 8 / 2 ms (run 1 / 2), fetch 168 / 33 ms; `compileStreaming` works | |
| Font sha256 matches | yes (`font/otf`, 2,396,336 bytes, hashed by `crypto.subtle`) | |
| Demo drew Ḥafṣ p3: ms from frame start, glyph paths | 1,640 / 594 ms; 152 paths (header `Ḥafṣ page 3 · 2:6:1–2:16:11`) | |
| Errors / warnings logged (full text below) | none (`errors: []`, `warnings: []`) | |
| Evidence | `report/simulator/spike-result.json`, `report/simulator/final.png` (run 1); `report/simulator-2/…` (run 2, with `app-stdout.log`, `app-stderr.log`) | `report/a-device.json`, `report/a-device.png` |

Run 1 was the first launch on a freshly booted simulator (harness start 1,620 ms); run 2 a second launch (180 ms).

## b. Page turns (device)

| Run | Rāwī | First page ms | Turn median ms | p90 ms | max ms | Layout median | Paint median | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Ḥafṣ | not run (device) | | | | | | |
| 1 | Warsh | | | | | | | |
| 2 | Ḥafṣ | | | | | | | |
| 2 | Warsh | | | | | | | |
| 3 | Ḥafṣ | | | | | | | |
| 3 | Warsh | | | | | | | |

On the **simulator** (Mac CPU, not a phone's; for comparison only), 20 turns each, pages 3-23, no failed turn:

| Run | Rāwī | First page ms | Turn median ms | p90 ms | max ms | Layout median | Paint median | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sim 1 | Ḥafṣ | 129 | 105 | 147 | 221 | 10 | 21 | 0 |
| sim 1 | Warsh | 195 | 102 | 981 | 2,339 | 11 | 46 | 0 |
| sim 2 | Ḥafṣ | 99 | 56 | 68 | 69 | 9 | 19 | 0 |
| sim 2 | Warsh | 117 | 80 | 97 | 100 | 10 | 38 | 0 |

Sim run 1's Warsh turns to pages 17 (2,339 ms; layout 10, paint 44) and 18 (981 ms; paint 325) are the outliers; the
time is outside the demo's layout and paint. Not repeated in run 2. Not explained.

App icon tap to harness visible (approx.): not run (device)

Evidence: `report/b-device-1.json`, `-2.json`, `-3.json`

## c. Long run (device)

| Run | Result | Seconds | Turn median ms (first ten / last ten) | DOM nodes start → end | WebContent memory start → end | App memory start → end |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | not run (device) | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |

On the **simulator**, the autorun's shorter run (40 turns, Ḥafṣ p250-290, not 100), no Instruments:

| Run | Result | Seconds | Turn median ms (first ten / last ten) | DOM nodes start → end | WebContent memory | App memory |
| --- | --- | --- | --- | --- | --- | --- |
| sim 1 | PASS, 0 failed | 2.8 | 68 (76 / 70) | 1,890 → 1,914 | not measured | not measured |
| sim 2 | PASS, 0 failed | 2.2 | 54 (57 / 50) | 1,890 → 1,914 | not measured | not measured |

JS heap: `not available in this web view`. No crash or reload.

Crash or reload during a run (the harness's "previous long run did not finish" line, console, crash log):

Evidence: `report/c-device.json`, `report/c-instruments.png`

## d. Download and storage (device)

Device: not run (no device yet). Values below are the **simulator** (the Mac's network and disk), run 1 / run 2:

| | |
| --- | --- |
| Result (PASS / FAIL / not run) | PASS / PASS |
| Live index by plain `fetch` from `capacitor://localhost`: works / blocked (error text); ETag visible? | works (200, 289,145 bytes, 676 / 325 ms); ETag not visible (`etagVisible: null`) |
| Live index by `CapacitorHttp`: works / fails (error text); ETag visible? | works (200, 537 / 213 ms, parsed by the plugin); ETag visible: `W/"442a85008e3dddbdd4d6e8e34a3539de"` |
| `If-None-Match`: fetch answer / error; native answer (304 expected) | fetch: `TypeError: Load failed` (the CORS preflight, as the README expected); native: 304 |
| Changed since the mirror (changed, new, gone) | 0, 0, 0 |
| Rāwī downloaded; way; files; MB; seconds; wrong or missing; attempts | Qālūn; plain `fetch`; 77 files; 12.41 MB; 2.3 / 1.1 s; 0; 1 attempt |
| Storage: directory, files, write s, read s, read-back mismatches | `LIBRARY_NO_CLOUD`; 77; 0.23 / 0.14; 0.37 / 0.27; 0 |
| File URI on the phone | simulator: `…/data/Containers/Data/Application/<id>/Library/NoCloud/packs/v5/options/qalun.c26ee25d0fd3b86d.json` |
| Live site same deploy as the mirror | yes |
| Airplane mode: error text (optional) | not run |

Evidence: `report/d-device.json`

## e. By eye (device)

| Page | Same in app and Safari? | Differences | Screenshots |
| --- | --- | --- | --- |
| Ḥafṣ p3 | not run (device) | | `report/e-hafs-p3-app.png`, `report/e-hafs-p3-safari.png` |
| Warsh p3 | not run | | |
| Ḥafṣ p300 | not run | | |
| Warsh p50 | not run | | |
| Warsh p600 | not run | | |

The demo's header under the status bar / notch in the app: not run (device). On the simulator the harness page starts
below the status bar (`report/simulator/final.png`).

## Failures

For each: where (step or check), the exact error text in full, where it came from (Xcode build log, Web Inspector
console, Xcode console, device log), what you tried, the outcome.

- `scripts/simulator.sh`: the launch failure with a relative output folder (Steps, above). Fixed in the script.
- No failure in the app or the renderer on the simulator.

## Open questions

- Sim run 1's two slow Warsh turns (2.3 s and 1.0 s at pages 17-18) on a freshly booted simulator: watch for the same
  on the device.
- The web view reports `iPhone OS 18_7` on an iOS 27.2 simulator (its user agent, as recorded); the app should not
  read the OS version from the user agent.

## Time spent

| Part | Hours |
| --- | --- |
| Setup (steps 1-10) | about 0.5 (simulator only; mostly the runtime download) |
| Checks a-e | a-d on the simulator: minutes (unattended); device: not run |
| Report | |
