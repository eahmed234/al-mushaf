# Mobile spike report (iOS)

Filled in by the person who ran the spike (`mobile/README.md`). Every number comes from the harness's JSON, Xcode
or Instruments. A check not run says "not run" and why. Evidence files are under `mobile/report/`.

## Environment

| | |
| --- | --- |
| Date(s) | |
| Mac model, chip | |
| macOS (`sw_vers`) | |
| Xcode (`xcodebuild -version`) | |
| Node, npm (`node -v`, `npm -v`) | |
| Commit of `mobile-spike` used (`git rev-parse --short HEAD`) | |
| Mirror: date, ruwāt, files, MB (last line of `npm run mirror`, and any WARNING lines) | |
| Simulator (device type, iOS version) | |
| Device (model, iOS version) | |
| Build configuration (Debug / Release) | |
| Bundle identifier used, signing team type (personal / paid) | |
| Changes made in `mobile/` to make it build or run (with the diff or a description) | none |

## Steps 1-10

For each step that did not go as the README says: the step, the exact output or error, what you did.

-

## a. Engine

| | Simulator | Device |
| --- | --- | --- |
| Result (PASS / FAIL / not run) | | |
| WASM content type, compile ms, compileStreaming | | |
| Font sha256 matches | | |
| Demo drew Ḥafṣ p3: ms from frame start, glyph paths | | |
| Errors / warnings logged (full text below) | | |
| Evidence | `report/a-sim.json`, `report/a-sim.png` | `report/a-device.json`, `report/a-device.png` |

## b. Page turns (device)

| Run | Rāwī | First page ms | Turn median ms | p90 ms | max ms | Layout median | Paint median | Failed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Ḥafṣ | | | | | | | |
| 1 | Warsh | | | | | | | |
| 2 | Ḥafṣ | | | | | | | |
| 2 | Warsh | | | | | | | |
| 3 | Ḥafṣ | | | | | | | |
| 3 | Warsh | | | | | | | |

App icon tap to harness visible (approx.):

Evidence: `report/b-device-1.json`, `-2.json`, `-3.json`

## c. Long run (device)

| Run | Result | Seconds | Turn median ms (first ten / last ten) | DOM nodes start → end | WebContent memory start → end | App memory start → end |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |

Crash or reload during a run (the harness's "previous long run did not finish" line, console, crash log):

Evidence: `report/c-device.json`, `report/c-instruments.png`

## d. Download and storage (device)

| | |
| --- | --- |
| Result (PASS / FAIL / not run) | |
| Live index by plain `fetch` from `capacitor://localhost`: works / blocked (error text); ETag visible? | |
| Live index by `CapacitorHttp`: works / fails (error text); ETag visible? | |
| `If-None-Match`: fetch answer / error; native answer (304 expected) | |
| Changed since the mirror (changed, new, gone) | |
| Rāwī downloaded; way; files; MB; seconds; wrong or missing; attempts | |
| Storage: directory, files, write s, read s, read-back mismatches | |
| File URI on the phone | |
| Live site same deploy as the mirror | |
| Airplane mode: error text (optional) | |

Evidence: `report/d-device.json`

## e. By eye (device)

| Page | Same in app and Safari? | Differences | Screenshots |
| --- | --- | --- | --- |
| Ḥafṣ p3 | | | `report/e-hafs-p3-app.png`, `report/e-hafs-p3-safari.png` |
| Warsh p3 | | | |
| Ḥafṣ p300 | | | |
| Warsh p50 | | | |
| Warsh p600 | | | |

The demo's header under the status bar / notch in the app:

## Failures

For each: where (step or check), the exact error text in full, where it came from (Xcode build log, Web Inspector
console, Xcode console, device log), what you tried, the outcome.

-

## Open questions

-

## Time spent

| Part | Hours |
| --- | --- |
| Setup (steps 1-10) | |
| Checks a-e | |
| Report | |
