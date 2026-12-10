# STATUS

The handoff: where things are, what is open, what comes next. Overview [README.md](README.md); log
[docs/history-2026-12.md](docs/history-2026-12.md); batches [docs/extraction.md](docs/extraction.md); render
[docs/render.md](docs/render.md); apps [mobile/README.md](mobile/README.md); [docs/decisions.md](docs/decisions.md).

## State

Numbers are as recorded in the log; none was re-run for this file.

**Lower half (data + engine)**

| What | State | As recorded on | Command |
|---|---|---|---|
| Farsh built | all 114 sūrahs (`data/farsh_books`, `data/farsh_text`): 1-17 by batch 5 (414c561), 18-114 in one batch (8bac513): 1,378 places, 2,448 written cases, validator 0 problems; al-Budūr read as third reading (388 verdicts) | 2026-12-07 | `python3 -m pipeline.farsh_books stale` |
| Uṣūl | frozen for all 114 sūrahs; thaws, each with its log entry and `build/thaw_*/diff.md` (other 0): 2026-12-04 ab4aae2 and 9944965; 2026-12-05 53107d1, 4014d21, edc288b; **the uṣūl pass, 2026-12-07, e5894ba** (753 pairs at 63 slots) | 2026-12-07 | `python3 -m pipeline.usul_freeze` |
| KFGQPC, 1-17 | 300,064 / 300,340 words agree, explained 276, open 0 | 2026-12-07 (after the uṣūl pass) | `python3 -m checks.api --surah $(seq 1 17)` |
| KFGQPC, all 114 | 618,664 / 619,390 words agree; of the 726 that differ all 726 explained (`data/kfgqpc_explained.yaml`), open 0; 28 unaligned; guard 4: 2 words | 2026-12-07 (after the uṣūl pass) | `python3 -m checks.api` |
| Uṣūl debt | all 114: differ 726, all explained; uṣūl-only open 0, unread 0, a letter differs with no farsh place 0 | 2026-12-07 (after the uṣūl pass) | `python3 -m checks.usul_debt` |
| Listed entries | 322 open pairs in 32 entries (325 in 34 on 419c3f0), all documented in `usul_listed_open_after_thaw` | 2026-12-07 (the uṣūl pass) | `python3 -m checks.usul_listed` |
| Uṣūl problems | 1 open in `data/usul_problems.yaml` (`usul_listed_open_after_thaw`, the standing list); 53 fixed | 2026-12-07 | `python3 -m pipeline.usul_problems` |
| Verse counts | 0 problems | 2026-12-07 | `python3 -m checks.counts` |
| Tests | 1,065 OK (78 modules; about 3½ min, slow modules split by test); web `npm test` and typecheck as run 2026-12-10 (docs/usul-model.md "Stage 3"; `seat.test.ts` added with the small alif and tas-hīl dot fix) | 2026-12-10 | `python3 tools/test.py` |

**Upper half (render + web + apps)**

| What | State | As recorded on |
|---|---|---|
| Layout and views | line breaks for all 604 Madinah pages (`data/layout/madinah15.json`); page view schema 5; 8,412 views exported (Ḥafṣ, Warsh, al-Sūsī 1-604; all twenty 1-49 and 268-604), for tests and corpus checks only | 2026-12-07 |
| Reading packs | all twenty ruwāt, pages 1-604 (2200d78): 1,520 bundles, 0 errors; `render.pack prove` 35,079 cases, 2,703 refused (Warsh's), 0 failures; constraints 0 mismatches; mark overlaps 0 / 0 over 12,080 pages; pause collisions 0 of 53,808 | 2026-12-07 |
| Pack contract | [docs/packs.md](docs/packs.md): `pack/v5/index.json`, files named by sha256, cached for good; 1,541 files, 197.7 MB raw, 22.6 MB gzip | 2026-12-07 |
| Site | al-mushaf.pages.dev (`npm run deploy` in `web/`): deployed 2026-12-07 from 4aed20f (the reader's shell with its page size control, packs 1-604, `ayat/` indexes) | 2026-12-07 |
| Web app | the reader's shell ([docs/render.md](docs/render.md) "The reader's shell"; "Madinah print" look): the page alone on a phone with bars on a tap, whole-page fit, swipe and edge taps, resume; rāwī picker by qāriʾ, Go to (sūrah and āyah in the rāwī's count, juzʾ, page), Compare with any rāwī; options panel with refusals and fix buttons, word card, key. Gestures tried with synthetic events only; no phone, emulator or screen reader yet | 2026-12-07 |
| App entry | `web/src/app.ts`, `store.ts`, `npm run build:app` (docs/render.md "The app entry"): the reader on bundled packs, synced from the site | 2026-12-07 |
| Android | Capacitor shell (`mobile/`, `node mobile/scripts/android.mjs`), run in the emulator only: all checks pass; debug APK 38.4 MB | 2026-12-07 |
| iOS | shell written on branch `ios-shell` (6e096be), tested on Linux only; nothing has run on a Mac (run 47899600743 sat queued during a GitHub Actions incident). Spike on branch `mobile-spike` passed on the simulator, not merged | 2026-12-07 |

**Tools:** `.venv/bin/python tools/editor.py` (farsh editor, 127.0.0.1:8765) writes `data/farsh_edits/SSS.yaml`
([docs/data.md](docs/data.md#farsh_editssssyaml)) as an agent does, beside agents' fixes, not instead of them.
`python3 tools/check.py` after any farsh or uṣūl edit ([docs/checks.md §4](docs/checks.md)); `tools/print_sheet.py`.

## Open

- **Book quotes:** about 577 quoted Arabic phrases of 3+ words remain in the public repo (prompts, `pipeline/anchor.py`,
  `data/usul`, the history files, …; some frozen); everything already pushed stays in git history.
- **Uṣūl not read** (third thaw of 2026-12-05; `usul_problems.yaml`): the unplaced آذانهم، آذاننا، البارى، مشكاة، هداى.
- **Left by the uṣūl pass** (log, "The uṣūl pass"): Abū Jaʿfar's wujūh in عادا الأولى 53:50 (idah 117 does not name
  them); the madd before a merged tāʾ; Shuʿbah's sākin yāʾ at a stop at 43:68:1 not under test; 6:80 هدان (wafi 145,
  al-Kisāʾī alone) not checked for the same placement fault.
- **Left by the batch of 18-114** (`build/batch_18-114.md`): combine's 20 lines; 22 places only al-Futūḥ states.
  **In flight:** the iOS shell's first Mac run (Next steps 5).

## Waits on Eisa

Readings (details and pages in the log entry named):

1. **Warsh's آلآن** 10:51, 10:91: [qaṣr, tawassuṭ, ṭūl], qaṣr first (now), or qaṣr only (the «بعض» view; wafi 76-77;
   log "The documented uṣūl problems fixed (2026-12-02)"). The lām is its own key (budur 147); whether the badal's
   taḥrīr with the ʿāriḍ (budur 21-22) and the līn (dabba 201-202) binds it is not on budur 146-147.
2. **Farsh where al-Futūḥ and the books differ** (data follows the books): 7:169 تعقلون Yaʿqūb (idah 245 vs v2 p285 fn
   1); 5:69 الصابئون (wafi 204, budur 95 vs v2 p20 fn 1); 6:161 قيما Yaʿqūb (v2 p171); 3:37:13 زكرياء Yaʿqūb (v1 p298
   fn 2). Log: "Waits on Eisa".
3. **Judgement calls:** 7:49 لا خوف Yaʿqūb (idah 194); 8:9 مردفين Qunbul (wafi 278); 9:117 العسرة Abū Jaʿfar (idah 46);
   idah 266 fn 3 (يحسبن 8:59, not extracted); 7:142 وواعدنا (box v2 pp261-262). Log: "Waits on Eisa".
4. **Older items from 1-6** (docs/history.md, 2026-11-28 entries): يطهرن 2:222, ترجع 2:210, خطوات 2:208, 3:195 قاتلوا /
   قتلوا, نغفر 2:58; ٱطۡمَأۡنَنتُمۡ 4:103; Yaʿqūb at 2:48 يقبل; the spelling of Nāfiʿ's hamz where the book says only
   "بالهمز"; Yaʿqūb's حصرةً 4:90; the flagged listed entries (`python3 -m pipeline.anchor --flags`).
5. **Farsh of 18-114, what the pages do not settle** (data as noted; pages in the log, "Farsh of sūrahs 18-114",
   questions): 19:19:6 لأهب's yāʾ on the rasm (in `OPEN`); 33:4:12 اللائي's tas-hīl spelling; 55:56 / 55:74
   al-Kisāʾī's three ways; 19:41 / 19:51 نبيا for Abū Jaʿfar; 43:85:13 (budur 291 against idah 359); 69:42's dhāl;
   81:24:5 بظنين's encoding; 57:24:10 the dropped هو; 80:25 Ruways' start; waqf-only forms; Shuʿbah's ishmām at
   18:2, 18:76; 46:17 Hishām; 29:32:10; 47:7; 46:12 al-Bazzī, 45:6 Ruways. Precedent rulings to overrule:
   decisions.md, Reading rulings, 2026-12-07. Lower-half rewrite: waqf of Ḥamzah ("Waqf of Ḥamzah", Open): the wāw
   merged into the yāʾ (wafi 117 has it; muradi 118-119, 186 put it outside the qaṣīd; 7 words); the rasm wāw of
   5:18:5, 40:47:6 (not on wafi 119-120's list); the counting (§10.4); budur 65. Typing of two farsh texts the new
   decoder cannot read (13 words skipped; usul-model.md "Stage 0, part 1"): 39:56:4's small yāʾ with a vowel (idah
   353; U+06E6 as the spine's 27:36:8, a visible change on page 464); 43:58:2's mark order (wafi 358; as KFGQPC's).

Counts and numbering:

6. **The twelve ruwāt KFGQPC does not print:** numbering (now `kufi`), ḥizb / sajdah places (now Ḥafṣ's,
   `own: false`). Log: "Upper half", āyah ends and Layer 4.
7. **`data/counts.yaml`'s khulf defaults** (3:92, 3:97, 37:167, 67:9, 80:24, 81:26, faraid 33 fn 1; 22:78, 73:15,
   78:40, 91:14; 38:84): al-Bayān's total's side; page numbers follow the print. Log: "Waits on Eisa", verse counts.

Rendering (by eye; sheets in `build/`):

8. **78 pages** where DigitalKhatt's lines differ from KFGQPC's: DigitalKhatt kept for now; which the app follows.
9. **Justification:** the space floor; the `skipOverflow` sheets (`build/justify_skip/`); the print's page images.
10. **Sūrah header** design (`build/layer4/`) and the **rukūʿ margin** placement and sizes (`build/ruku_draw/sheet/`).
11. Unclear rulings listed at the end of [docs/decisions.md](docs/decisions.md).
12. Decided 2026-12-10: published packs are versioned by git tags (decisions.md, Rendering); to set up at the switch.
    Open from 2026-12-10: 43:58:2's typing (it draws right in either mark order since the fix of 2026-12-10,
    docs/render.md §8; the new decoder loads it only in KFGQPC's order); Warsh's آلآن and the līn (dabba 177-183,
    201-202; decisions.md, Reading rulings).

## Next steps

1. Eisa's review of 18-114 in `tools/editor.py`; then the open items above from the batch and the uṣūl pass.
2. **Lower-half rewrite** ([docs/usul-model.md](docs/usul-model.md) §8), `mushaf_model/`, done: spikes A-C, the strata,
   step 3 (`data/statements/`: 587 statements, equal to the adapter at 2,005,054 sites), step 4 (`data/relations/`: 18
   implications, 46 equalities; old verdicts at 60,349 + 35,079 cases, 0 differ); the swap's part 1, 2026-12-08: 40
   differences are old faults (`fault:farsh_madd` 36, `farsh_silah` 4), Khalaf's `waqf_initial`, the adapter's
   constants in `statements_build.py`; part 2: the run-time model imports no `mushaf_data` (`text.py`, `sources.py`,
   `patterns.py`, `data/statements/lexicon.yaml`; tags of 77,430 words + 5,702 farsh texts equal the old code's).
   Parity 0 differ (default 1,548,573, 13 skipped; all parts). Eisa, 2026-12-07: finish, move the engine over, push.
   Step 6 goes in stages 0-5 (§8's table); **the switch itself (stage 4) waits for Eisa** (2026-12-09). **Stage 0
   done 2026-12-09** (usul-model.md "Stage 0, part 1" to "part 3c"): the model's own sites of the three madd keys,
   passage (`span.py`), choices (`choices.py`) and per-word rule records (`records.py`); no join over a sūrah's end
   (`rules.Ctx.sura_end`). `tools/model_parity.py --engine model` runs with no old-engine input, the old engine only
   as what is compared: every part 0 differ; records 164,281 and choices 77,918 differences each under a reason
   with its condition at the word. **Stage 1 done 2026-12-09**: the facade `mushaf_model/api.py` (the old call
   signature over the model; nothing calls it yet), `tools/facade_parity.py`: every page and sūrah of every rāwī
   and the choices sample, call by call, 0 unexplained, 364,691 under a reason (usul-model.md "Stage 1": what each
   changes in a pack; with the farsh kind added in stage 2, 368,807). **Stage 2 done 2026-12-10**: the pack build
   reads either engine (`render/engine.py`, `--engine model --out DIR`; the default build is unchanged),
   `tools/pack_diff.py` compares the two builds page by page: all 20 ruwāt, pages 1-604, 112,854 differences, each
   under one of stage 1's reasons, 0 unnamed (usul-model.md "Stage 2": the table says what a reader sees for each).
   Four model faults it found are fixed (the writer on 39:56:4, the idkhāl alif of a farsh text at 43:19:8, the
   facade's munfaṣil hide, and `records.run_records` memoised: the model build is about 36 min against 11).
   **Stage 3 done 2026-12-10**: the model build takes its validity rows from `data/relations`
   (`render/validity.py`), its catalogue carries the whole reading's rows (`relations`, pack schema still 5, page
   packs byte-identical), and the web judges the whole choice by them when the field is there (`readingConflicts`;
   catalogues without it, the live site's, go the old way). Proved on every selection: Warsh 93,312 (91,627
   refused), Khallād 24; `binds` alone differs on 12, all `warsh_alan_lin_10_91_1` (Waits on Eisa 12).
   **Next: stage 4, the switch, with Eisa.** Right after it (Eisa, decisions.md): the badal detector, then
   39:56:4 retyped with the yāʾ on the rasm (`data/farsh_edits/039.yaml`; approved 2026-12-10).
   Found, not fixed (output would change): `madd_lazim_haraka` offered at 29:1:1 to
   readers without naql (wafi 80-81, 104); 39:56:4 and 43:58:2 (Waits on Eisa 5); Qālūn's `silah_mim` and
   `silah_mim_hamza` can be chosen apart in both engines (no tie; wafi 51 gives him one choice before any
   mutaḥarrik, hamzah or not; Eisa 2026-12-09: both or neither, fix with the switch; decisions.md); `sakt_mafsul`
   kept by the old engine over a sūrah's end at 93:11:4 (page 596), not by the model. Eisa 2026-12-09: the way
   between two sūrahs becomes an option (no connection, or waṣl; wafi 45-47), after the swap; decisions.md.
   **Badal after a hamzah is found only where the madd is an alif** (Eisa on the site, 2026-12-09, Warsh 20:48:3):
   both engines' detectors miss the wāw and the yāʾ (wafi 76 names both, after a naql too); about 280 words by a
   rough count, no text change (the word card's row and the badal option on those words). Eisa: the first fix
   after the switch, as its own change (decisions.md).
3. **Leftovers from 1-6:** the two `wanted` groups (4:81:7; 5:32:2, whose nūn the engine now reads, 5:32:1 مِنِ);
   KFGQPC's ikhtilās marks read as the feature; النبيء at six places of 1-6 and the maddah in the writers' النبيء
   texts; `combine`'s `unplaced_*` lines for 1-6. Log: "Next steps, in order", items 0-1.
4. **Rendering:** the render against the printed muṣḥafs, one `tools/print_sheet.py` sheet a page; the first four
   sheets' disagreements (log, 2026-12-04, print sheets): margin notes, waqf signs, the hāʾ al-sakt at a stop, the
   prints' Kūfī numbering; deploy, collect feedback; marks design (docs/04 §2). [docs/render.md](docs/render.md).
   **Imālah that holds only at a stop is not shown** (Eisa on the site, 2026-12-09, Khalaf ʿan Ḥamzah page 312):
   the page is read in waṣl, where the alif drops before a sākin or a tanwīn (20:4:6, 20:7:7, 20:10:18; wafi
   156); read stopped, the engine gives the imālah at all three. The Ḥamzah print marks such words with their own
   colour and a small circle. Eisa: on the word card (what the word becomes at a stop), a waqf toggle later;
   after the switch (decisions.md, Rendering).
5. **iOS:** when GitHub Actions works, read run 47899600743, fix what the first Mac run finds, look at the screenshots,
   add iOS to `mobile/README.md`, merge `ios-shell`. Both apps: the real app id (not `dev.almushaf.app`), release
   build and signing, a real device.
6. **The app's visual design** ("Madinah print": cream, deep green, dark ink, gold hairlines; mock-ups a Claude design
   canvas, not in the repo): F1-F6, F26 of the log's "The reader's critique of 2026-12-07" in ce72a3b and the next
   commit. Left: 22 findings (dark / sepia theme, screen-reader text layer, first-run rāwī choice; contrast, labels
   mostly done), sūrah header, rukūʿ margin (Waits on Eisa 10), options sheet and word card (restyled only), a real
   phone and the emulator, notch insets.
7. `../mushaf`: footnotes emitted as text records; 63 footnote references unmatched.

## How to update this file

- Replace lines; don't append. Keep it under ~120 lines and 120 characters a line.
- A finished milestone: a dated entry in the month's history file (`docs/history-2026-12.md`); here a State row
  changes or it goes. A decision goes to [docs/decisions.md](docs/decisions.md); an open question under Waits on
  Eisa, with its pages and log entry. A settled question is deleted here, not struck through.
