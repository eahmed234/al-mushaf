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
| Farsh built | all 114 sūrahs (`data/farsh_books`, `data/farsh_text`): 1-17 in five imports (414c561), 18-114 in one (8bac513): 1,378 places, 2,448 written cases, validator 0 problems; al-Budūr read as third reading (388 verdicts) | 2026-12-07 | `python3 -m pipeline.farsh_books stale` |
| Uṣūl | `data/statements` and `data/relations` are the authored record, edited by hand and checked by `python3 -m mushaf_model.validate`; a change is shown by `tools/recorded.py` (2,280 rows, 22 in `--quick`) | 2026-12-11 | `python3 tools/recorded.py check --quick` |
| KFGQPC, 1-17 | model: 300,064 / 300,340 words agree, explained 276, open 0 | 2026-12-10 (stage 4) | `python3 -m checks.api --surah $(seq 1 17)` |
| KFGQPC, all 114 | model: 618,663 / 619,390 agree; of the 727 that differ all explained (`data/kfgqpc_explained.yaml`), open 0; 28 unaligned; guard 4: 2 words | 2026-12-10 (stage 4) | `python3 -m checks.api --surah $(seq 1 114)` |
| Uṣūl debt | model, all 114: differ 727, all explained; uṣūl-only open 0, unread 0, a letter differs with no farsh place 0 | 2026-12-10 (stage 4) | `python3 -m checks.usul_debt` |
| Uṣūl problems | 54 entries in `data/usul_problems.yaml`, 53 fixed; the one open (`usul_listed_open_after_thaw`) names a check that is gone | 2026-12-07 | `python3 -m pipeline.usul_problems` |
| Verse counts | 0 problems | 2026-12-10 | `python3 -m checks.counts` |
| Tests | 712 OK (72 modules; 142 s on 7 cores, slow modules split by test); web `npm test` 134 pass, 0 skipped, on build/pack and the model's views (no `MODEL_PACK`), typecheck clean (as of 2026-12-11) | 2026-12-12 | `python3 tools/test.py` |

**Upper half (render + web + apps)**

| What | State | As recorded on |
|---|---|---|
| Layout and views | line breaks for all 604 Madinah pages (`data/layout/madinah15.json`); page view schema 5; 8,412 views exported from the model (Ḥafṣ, Warsh, al-Sūsī 1-604; all twenty 1-49 and 268-604; 38 more), for tests and corpus checks only | 2026-12-10 (stage 4) |
| Reading packs | build/pack is the model's with the badal's wāw and yāʾ (deployed 2026-12-11): all twenty ruwāt, pages 1-604, 1,520 bundles, 0 errors; against the build before it (the tie's) 1,496 bundles of all twenty differ, no page's default text (`build/badal/`); `render.pack prove` 35,017 cases, 2,795 refused (Warsh's), 0 failures, 0 constraint mismatches; `validity`: Warsh 93,312 selections, 91,627 refused. Mark overlaps 0 / 0 over 12,080 pages and pause collisions 0 of 53,808 as of 2026-12-07 (old build) | 2026-12-11 |
| Pack contract | [docs/packs.md](docs/packs.md): `pack/v5/index.json`, files named by sha256, cached for good; 1,541 files, 197.7 MB raw, 22.6 MB gzip | 2026-12-07 |
| Site | al-mushaf.pages.dev (`npm run deploy` in `web/`): deployed 2026-12-11 from 3481f4c, the model's packs with the badal's wāw and yāʾ (tag `pack-v5-2026-12-11`; before it `pack-v5-2026-12-10.2` Qālūn's tie, `pack-v5-2026-12-10` the switch, `pack-v5-2026-12-07` the old engine's last); live index checked against the build; rebuilt from 54fa5ac on 2026-12-12 (12 min 45 s, 0 errors): all 1,540 pack files and the site's 1,554 files identical to the live ones | 2026-12-12 |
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
- **Khalaf against the print (2026-12-12; log entry of that name):** idghām ṣaghīr across words has no rule (~163
  places); 28 of 66 listed idghām slots fire none; no imālah on جاء (22) or الربوا (7); no sakt on شيء with a
  prefix (~8); 96 pages open without the previous word's shaddah; stop-on-hamzah faults (~88, ~50 words, 9 places)
  and ~1,400 stop forms with no label.
- **Left by the farsh of 18-114:** `combine`'s 20 lines; 22 places only al-Futūḥ states.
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
5. **Farsh of 18-114, what the pages do not settle** (data as noted; pages in the log, "Farsh of sūrahs 18-114",
   questions): 19:19:6 لأهب's yāʾ on the rasm (in `OPEN`); 33:4:12 اللائي's tas-hīl spelling; 55:56 / 55:74
   al-Kisāʾī's three ways; 19:41 / 19:51 نبيا for Abū Jaʿfar; 43:85:13 (budur 291 against idah 359); 69:42's dhāl;
   81:24:5 بظنين's encoding; 57:24:10 the dropped هو; 80:25 Ruways' start; waqf-only forms; Shuʿbah's ishmām at
   18:2, 18:76; 46:17 Hishām; 29:32:10; 47:7; 46:12 al-Bazzī, 45:6 Ruways. Precedent rulings to confirm or change:
   decisions.md, Reading rulings, 2026-12-07. Waqf of Ḥamzah ([usul-model.md §6](docs/usul-model.md#6-waqf-of-ḥamzah)):
   the wāw merged into the yāʾ (wafi 117 has it; muradi 118-119, 186 put it outside the qaṣīd; 7 words); the rasm wāw
   of 5:18:5, 40:47:6 (not on wafi 119-120's list); the counting ([usul-model.md §10](docs/usul-model.md#10-decisions));
   budur 65.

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
13. **Stop on a hamzah, Khalaf and Hishām** (log, "Khalaf ʿan Ḥamzah against the print"): يومئذ / حينئذ, kept hamzah
    first now (budur 72; wafi 116, 122; muradi 145); sākin hamzah after a true zāʾid (wafi 123, muradi 155; budur 24,
    190); after hamzat al-waṣl, 18:96:16 (wafi 123, muradi 159-160; budur 57, 104, 119, 136); which book governs
    where al-Budūr gives one stop and the others two; no basmalah between two sūrahs (wafi 45-46; budur 14).

## Next steps

1. Review of 18-114 in the farsh editor (`tools/editor.py`); then the open items above.
2. **Lower half, left from the rewrite** ([docs/usul-model.md](docs/usul-model.md) §8-9, `mushaf_model/`), in the order
   they are worth doing:
   - The causes of the print audit, in the order: the stop-form faults the pages settle, the small waṣl patterns, the
     page's opening word, labels for the unlabelled stop forms, the idghām ṣaghīr rule family (log entry above).
   - 39:56:4 retyped with the yāʾ on the rasm (approved 2026-12-10); 43:58:2's typing (Needs a ruling 12).
   - Statement fields that mirror the old listing order and `cites`: `order`, `order_at`, `record` in `keys.yaml` and
     the per-value `cites` of statements; each leaves once nothing reads it.
   - `who` and `explain` on the model (the old engine had them).
   - The per-rāwī export.
   - The farsh file merge (`farsh_books` and `farsh_text`).
   - The pack rebuild hash: the packs' input hash covers every `mushaf_model/*.py`, so any engine edit rebuilds all.
   - The three expected-failure tests awaiting review (`tests/test_api.py`, `test_engine_gaps.py`, `test_page.py`).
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
