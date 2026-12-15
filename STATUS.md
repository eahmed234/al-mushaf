# STATUS

The handoff: where things are, what is open, what comes next. Overview [README.md](README.md); log
[docs/history-2026-12.md](docs/history-2026-12.md); engine [docs/usul-model.md](docs/usul-model.md); extraction
[docs/extraction.md](docs/extraction.md); render [docs/render.md](docs/render.md); apps
[mobile/README.md](mobile/README.md); [docs/decisions.md](docs/decisions.md).

## State

Numbers as recorded in the log or [docs/history-usul-model.md](docs/history-usul-model.md) "Stage 4" (the engine has
been the uṣūl model since 2026-12-10; the old engine was deleted on 2026-12-11, tag `old-engine-final`).

**Lower half (data + engine)**

| What | State | As recorded on | Command |
|---|---|---|---|
| Farsh built | all 114 sūrahs (`data/farsh_books`, `data/farsh_text`): 1-17 in five imports (414c561), 18-114 in one (8bac513): 1,378 places, 2,448 written cases, validator 0 problems; al-Budūr read as third reading (388 verdicts); 57 hand edits in `data/farsh_edits` | 2026-12-13 | `python3 -m pipeline.farsh_books stale` |
| Uṣūl | `data/statements` and `data/relations` are the authored record, edited by hand and checked by `python3 -m mushaf_model.validate`; a change is shown by `tools/recorded.py` (2,280 rows, about 8 min on 7 cores; 24 in `--quick`) | 2026-12-11 | `python3 tools/recorded.py check --quick` |
| KFGQPC, 1-17 | model: 300,064 / 300,340 words agree, explained 276, open 0 | 2026-12-10 (stage 4) | `python3 -m checks.api --surah $(seq 1 17)` |
| KFGQPC, all 114 | model: 618,663 / 619,390 agree; of the 727 that differ all explained (`data/kfgqpc_explained.yaml`), open 0; 28 unaligned; guard 4: 2 words | 2026-12-10 (stage 4) | `python3 -m checks.api --surah $(seq 1 114)` |
| Uṣūl debt | model, all 114: differ 727, all explained; uṣūl-only open 0, unread 0, a letter differs with no farsh place 0 | 2026-12-10 (stage 4) | `python3 -m checks.usul_debt` |
| Uṣūl problems | 54 entries in `data/usul_problems.yaml`, 53 fixed; the one open (`usul_listed_open_after_thaw`) names a check that is gone | 2026-12-07 | `python3 -m pipeline.usul_problems` |
| Verse counts | 0 problems | 2026-12-10 | `python3 -m checks.counts` |
| Tests | 953 ran, 6 expected failures (81 modules; 80-90 s on 7 cores, 485 CPU s; before the speed work of 2026-12-14: 192 s, 1,222 CPU s); 2 skip here (render extras under the system python); 36 files frozen ([docs/checks.md §7](docs/checks.md)); web `npm test` 134 pass (as of 2026-12-12, not run by CI) | 2026-12-14 | `python3 tools/test.py` |

**Upper half (render + web + apps)**

| What | State | As recorded on |
|---|---|---|
| Layout and views | line breaks for all 604 Madinah pages (`data/layout/madinah15.json`); page view schema 5; 8,412 views exported from the model (Ḥafṣ, Warsh, al-Sūsī 1-604; all twenty 1-49 and 268-604; 38 more), for tests and corpus checks only | 2026-12-10 (stage 4) |
| Reading packs | build/pack is the model's with the farsh corrections of 2026-12-13 (deployed that day): all twenty ruwāt, pages 1-604, 1,520 bundles, 0 errors; `prove` 34,816 cases, 0 failures; stop forms on the 50 sūrah-end pages only | 2026-12-13 |
| Pack contract | [docs/packs.md](docs/packs.md): `pack/v5/index.json`, files named by sha256, cached for good; 1,541 files, 197.7 MB raw, 22.6 MB gzip | 2026-12-07 |
| Site | al-mushaf.pages.dev (`npm run deploy` in `web/`): deployed 2026-12-13 from 7089e8b, the farsh corrections of 18-114 and the joined hamz of نبيء (tag `pack-v5-2026-12-13`; before it `pack-v5-2026-12-12` idghām ṣaghīr across words and the joined page end, `pack-v5-2026-12-11` the badal's wāw and yāʾ, `pack-v5-2026-12-10.2` Qālūn's tie, `pack-v5-2026-12-10` the switch, `pack-v5-2026-12-07` the old engine's last); live index checked against the build | 2026-12-13 |
| Web app | the reader's shell ([docs/render.md](docs/render.md) "The reader's shell"; "Madinah print" look): the page alone on a phone with bars on a tap, whole-page fit, swipe and edge taps, resume; rāwī picker by qāriʾ, Go to (sūrah and āyah in the rāwī's count, juzʾ, page), Compare with any rāwī; options panel with refusals and fix buttons, word card, key. Gestures tried with synthetic events only; no phone, emulator or screen reader yet | 2026-12-07 |
| App entry | `web/src/app.ts`, `store.ts`, `npm run build:app` (docs/render.md "The app entry"): the reader on bundled packs, synced from the site | 2026-12-07 |
| Android | Capacitor shell (`mobile/`, `node mobile/scripts/android.mjs`), run in the emulator only: all checks pass; debug APK 38.4 MB | 2026-12-07 |
| iOS | shell written on branch `ios-shell` (6e096be), tested on Linux only; nothing has run on a Mac (run 47899600743 sat queued during a GitHub Actions incident). Spike on branch `mobile-spike` passed on the simulator, not merged | 2026-12-07 |

**Tools:** `.venv/bin/python tools/editor.py` (farsh editor, 127.0.0.1:8765) writes `data/farsh_edits/SSS.yaml`
([docs/data.md](docs/data.md#farsh_editssssyaml)) beside the fixes in `pipeline/farsh_fixes.py`, not instead of them.
`python3 tools/check.py` after any farsh or uṣūl edit ([docs/checks.md §4](docs/checks.md)); `tools/print_sheet.py`;
`tools/print_audit.py` (the engine's page and stop forms beside the print, [§6](docs/checks.md)).

## Open

- **Book quotes:** about 577 quoted Arabic phrases of 3+ words remain in the public repo (prompts,
  `data/statements/cases.yaml` (case names with bracketed examples), the history files, …); everything already pushed stays in git history.
- **Uṣūl not read** (2026-12-05; `usul_problems.yaml`): the unplaced آذانهم، آذاننا، البارى، مشكاة، هداى.
- **Left by the uṣūl pass** (log, "The uṣūl pass"): Abū Jaʿfar's wujūh in عادا الأولى 53:50 (idah 117 does not name
  them); the madd before a merged tāʾ; Shuʿbah's sākin yāʾ at a stop at 43:68:1 not under test; 6:80 هدان (wafi 145,
  al-Kisāʾī alone) not checked for the same placement fault.
- **Found in the rewrite, not fixed:** `madd_lazim_haraka` offered at 29:1:1 to readers without naql (wafi 80-81,
  104); the way between two sūrahs as an option (no connection, or waṣl; wafi 45-47; decisions.md, 2026-12-09).
- **Khalaf against the print (2026-12-12; log entry of that name), left:** no imālah on جاء (22) or الربوا (7); no
  sakt on شيء with a prefix (~8); stop-on-hamzah faults (~88, ~50 words, 9 places) and ~1,400 stop forms with no
  label. Done that day: idghām ṣaghīr across words (all ruwāt), the page end read joined.
- **Left by the idghām ṣaghīr rule:** Warsh's wujūh at 69:28 tied to his naql at 69:19-20 (budur 327); 4:81 and the
  37:2, 51:1, 100:3 entries; the merges inside the opening letters.
- **Found by the test audit (2026-12-14; the first is an expected failure, named on every test run):** nine case
  statements leave a rāwī to `default:` or to a row with no cite (`tests/test_data.py`, 21 problems); the al-Futūḥ row
  test (`checks.futuh.readings`, decisions.md "al-Futūḥ al-Bāhira is a test") and al-Sūsī's idghām kabīr against
  al-Budūr's lists (`checks.mudgham`) were deleted with the old engine and not ported; 45 `tied:` rows of
  `data/relations/equalities.yaml` have no cite; the record (`tools/recorded.py`) is the only net under most uṣūl of
  the twelve ruwāt KFGQPC does not print, and only its 22 quick rows run in the suite; CI cannot run the web tests.
- **Left by the farsh of 18-114:** `combine`'s 20 lines; 22 places only al-Futūḥ states.
  Ruways' start at 80:25 (idah 287) has no start condition.
  **In flight:** the iOS shell's first Mac run (Next steps 5).

## Needs a ruling

Readings (details and pages in the log entry named):
1. **Warsh's آلآن** 10:51, 10:91: [qaṣr, tawassuṭ, ṭūl], qaṣr first (now), or qaṣr only (the «بعض» view; wafi 76-77;
   log "The documented uṣūl problems fixed (2026-12-02)"). The lām is its own key (budur 147); whether the badal's
   taḥrīr with the ʿāriḍ (budur 21-22) and the līn (dabba 201-202) binds it is not on budur 146-147.
2. **Farsh where al-Futūḥ and the books differ** (data follows the books): 7:169 تعقلون Yaʿqūb (idah 245 vs v2 p285 fn
   1); 5:69 الصابئون (wafi 204, budur 95 vs v2 p20 fn 1); 6:161 قيما Yaʿqūb (v2 p171); 3:37:13 زكرياء Yaʿqūb (v1 p298
   fn 2). Log: its open-questions section.
3. **Judgement calls:** 7:49 لا خوف Yaʿqūb (idah 194); 8:9 مردفين Qunbul (wafi 278); 9:117 العسرة Abū Jaʿfar (idah 46);
   idah 266 fn 3 (يحسبن 8:59, not extracted); 7:142 وواعدنا (box v2 pp261-262). Log: its open-questions section.
4. **Older items from 1-6** (docs/history.md, 2026-11-28 entries): يطهرن 2:222, ترجع 2:210, خطوات 2:208, 3:195 قاتلوا /
   قتلوا, نغفر 2:58; ٱطۡمَأۡنَنتُمۡ 4:103; Yaʿqūb at 2:48 يقبل; the spelling of Nāfiʿ's hamz where the book says only
   "بالهمز"; Yaʿqūb's حصرةً 4:90; the flagged listed statements.
0. **From the test audit (2026-12-14):** Warsh at 2:31:12 and 24:33:32: two wujūh offered (`place_wujuh.yaml`, wafi
   93-94); a listed statement gives a third, `ibdal_thaniya_ya` (wafi 94), never offered
   (`tests/test_api_choices.py`). al-Dūrī at 2:128:10: decisions.md (2026-12-01) says iskān first; the data gives him
   ikhtilās alone and wafi 202-203 do not name the word (`tests/test_open_findings.py`).
5. **Farsh of 18-114, what the prints do not settle** (the rest was settled on 2026-12-12: decisions.md, Reading
   rulings, "Five places of 18-114 against the prints"; sheets `build/farsh_questions/`): 55:56 / 55:74 al-Kisāʾī
   (his print: both ruwāt two wujūh, tied; the data one each; wafi 365-366); Shuʿbah's ishmām at 18:2, 18:76 (the
   print: a mark on the dāl, and ikhtilās as a second wajh, which wafi 311 does not state); 57:24:10 the dropped هو
   (the print leaves it out); 46:17 Hishām (the print: shaddah on the nūn, a madd on the alif); waqf-only forms.

Counts and numbering:
6. **The twelve ruwāt KFGQPC does not print:** numbering (now `kufi`), ḥizb / sajdah places (now Ḥafṣ's,
   `own: false`). Log: "Upper half", āyah ends and Layer 4.
7. **`data/counts.yaml`'s khulf defaults** (3:92, 3:97, 37:167, 67:9, 80:24, 81:26, faraid 33 fn 1; 22:78, 73:15,
   78:40, 91:14; 38:84): al-Bayān's total's side; page numbers follow the print. Log: open questions, verse counts.

Rendering (by eye; sheets in `build/`):
8. **78 pages** where DigitalKhatt's lines differ from KFGQPC's: DigitalKhatt kept for now; which the app follows.
9. **Justification:** the space floor; the `skipOverflow` sheets (`build/justify_skip/`); the print's page images.
10. **Sūrah header** design (`build/layer4/`) and the **rukūʿ margin** placement and sizes (`build/ruku_draw/sheet/`).
11. Unclear rulings listed at the end of [docs/decisions.md](docs/decisions.md).
12. Open from 2026-12-10: 43:58:2's typing (wafi 358; draws right in either mark order, docs/render.md §8; the new
    decoder loads it only in KFGQPC's order); Warsh's آلآن and the līn (dabba 177-183, 201-202; decisions.md).
    Provisional, to be reviewed (stage 4; decisions.md, Reading rulings): a sūrah's last word read on into the next is
    read unjoined (20:135:11, 47:38:29; wafi 46-47, 52, 155). Pack tags (`pack-v5-DATE`) are set; where the built
    files are kept is open.
    Two differing rules on one letter show one colour (10 words since stage 4; docs/render.md §8): how to show both.

## Next steps

1. The open items above. 18-114 is not reviewed by hand (2026-12-12): its checks are to be automated; the farsh
   editor (`tools/editor.py`, a place at `#S:A:W`) stays for looking at a place.
2. **Lower half, left from the rewrite** ([docs/usul-model.md](docs/usul-model.md) §8-9, `mushaf_model/`), in the order
   they are worth doing:
   - The eight stop rulings of 2026-12-12 (decisions.md, Reading rulings, with their pages): not built yet.
   - The stop reading of any word the reader taps (decisions.md, Rendering, 2026-12-12): since the page end is
     joined, the packs carry stop forms on the 50 sūrah-end pages only.
   - Two design decisions of 2026-12-12 (decisions.md, Data model), not built: stop forms named from their parts;
     the zāʾid letters from a table, the corpus morphology a local cross-check.
   - The causes of the print audit, in the order: the table of zāʾid and root letters, the way between
     two sūrahs as a choice, the stop-form faults and rulings, the composed names, the small waṣl patterns.
   - 39:56:4 retyped with the yāʾ on the rasm (approved 2026-12-10); 43:58:2's typing (Needs a ruling 12).
   - Statement fields that mirror the old listing order and `cites`: `order`, `order_at`, `record` in `keys.yaml` and
     the per-value `cites` of statements; each leaves once nothing reads it.
   - `who` and `explain` on the model (the old engine had them).
   - The per-rāwī export.
   - The farsh file merge (`farsh_books` and `farsh_text`).
   - The pack rebuild hash: the packs' input hash covers every `mushaf_model/*.py`, so any engine edit rebuilds all.
   - The three expected-failure tests left by the engine switch (`tests/test_api.py`, `test_engine_gaps.py`,
     `test_page.py`): each passed on the old engine; a ruling or a fix per test.
   - The 20 statements with `unread` values (what their tables stated that no key takes: `docs/data.md`), each read on
     its page: a new rule family, a key, or dropped.
   - The shared base `mushaf_core/` to its own package.
3. **Leftovers from 1-6:** the two `wanted` groups (4:81:7; 5:32:2, whose nūn the engine now reads, 5:32:1 مِنِ);
   KFGQPC's ikhtilās marks read as the feature; النبيء at six places of 1-6 and the maddah in the writers' النبيء
   texts; `combine`'s `unplaced_*` lines for 1-6. Log: "Next steps, in order", items 0-1.
4. **Rendering:** the render against the printed muṣḥafs, one `tools/print_sheet.py` sheet a page; the first four
   sheets' disagreements (log, 2026-12-04, print sheets): margin notes, waqf signs, the hāʾ al-sakt at a stop, the
   prints' Kūfī numbering; deploy, collect feedback; marks design (docs/04 §2). [docs/render.md](docs/render.md).
   **Imālah that holds only at a stop is not shown** (ruled 2026-12-09, Khalaf p312: 20:4:6, 20:7:7, 20:10:18; wafi
   156): on the word card (the word at a stop), a waqf toggle later (decisions.md, Rendering).
5. **iOS:** when GitHub Actions works, read run 47899600743, fix what the first Mac run finds, look at the screenshots,
   add iOS to `mobile/README.md`, merge `ios-shell`. Both apps: the real app id (not `dev.almushaf.app`), release
   build and signing, a real device.
6. **The app's visual design** ("Madinah print"; mock-ups from a design canvas): left of the log's "The reader's
   critique of 2026-12-07", 22 findings (dark / sepia theme, screen-reader text layer, first-run rāwī choice), sūrah
   header, rukūʿ margin (Needs a ruling 10), options sheet and word card, a real phone, notch insets.
7. `../mushaf`: footnotes emitted as text records; 63 footnote references unmatched.

## How to update this file

- Replace lines; don't append. Keep it under ~120 lines and 120 characters a line (table rows excepted).
- A finished milestone: a dated entry in the month's history file (`docs/history-2026-12.md`); here a State row
  changes or it goes. A decision goes to [docs/decisions.md](docs/decisions.md); an open question under Needs a
  ruling, with its pages and log entry. A settled question is deleted here, not struck through.
