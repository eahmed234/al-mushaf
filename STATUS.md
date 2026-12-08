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
| Tests | 857 OK (68 modules; about 3 min, slow modules split by test); web `npm test` 118 as run 2026-12-08, typecheck clean as recorded 2026-12-07 | 2026-12-08 | `python3 tools/test.py` |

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
([docs/data.md](docs/data.md#farsh_editssssyaml)), as an agent does: the editor complements agents' fixes, it does not replace them. `python3 tools/check.py`
after any farsh or uṣūl edit ([docs/checks.md §4](docs/checks.md)). `tools/print_sheet.py`: prints beside the render.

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

1. **Warsh's آلآن** 10:51, 10:91: [qaṣr, tawassuṭ, ṭūl] with qaṣr first (as now), or qaṣr only (the «بعض» view);
   wafi 76-77. Log: "The documented uṣūl problems fixed (2026-12-02)". The lām is now its own key (budur 147's
   combinations); whether the badal's taḥrīr with the ʿāriḍ (budur 21-22) and the līn (dabba 201-202) binds it, as
   before, is not on budur 146-147.
2. **Farsh where al-Futūḥ and the books differ** (data follows the books): 7:169 تعقلون Yaʿqūb (idah 245 vs v2 p285
   fn 1); 5:69 الصابئون (wafi 204, budur 95 vs v2 p20 fn 1); 6:161 قيما Yaʿqūb (v2 p171); 3:37:13 زكرياء Yaʿqūb
   (v1 p298 fn 2). Log: "Waits on Eisa".
3. **Judgement calls to look at:** 7:49 لا خوف Yaʿqūb (idah 194); 8:9 مردفين Qunbul (wafi 278); 9:117 العسرة Abū
   Jaʿfar (idah 46); idah 266 fn 3 (يحسبن 8:59, not extracted); 7:142 وواعدنا (box v2 pp261-262). Log: "Waits on Eisa".
4. **Older items from 1-6** (docs/history.md, 2026-11-28 entries): يطهرن 2:222, ترجع 2:210, خطوات 2:208, 3:195
   قاتلوا / قتلوا, نغفر 2:58; ٱطۡمَأۡنَنتُمۡ 4:103; Yaʿqūb at 2:48 يقبل; the spelling of Nāfiʿ's hamz where the book
   says only "بالهمز"; Yaʿqūb's حصرةً 4:90; the flagged listed entries (`python3 -m pipeline.anchor --flags`).
5. **Farsh of 18-114, what the pages do not settle** (data as noted; pages in the log, "Farsh of sūrahs 18-114",
   questions): 19:19:6 لأهب's yāʾ on the rasm (in `OPEN`); 33:4:12 اللائي's tas-hīl spelling; 55:56 / 55:74
   al-Kisāʾī's three ways; 19:41 / 19:51 نبيا for Abū Jaʿfar; 43:85:13 (budur 291 against idah 359); 69:42's dhāl;
   81:24:5 بظنين's encoding; 57:24:10 the dropped هو; 80:25 Ruways' start; waqf-only forms; Shuʿbah's ishmām at
   18:2, 18:76; 46:17 Hishām; 29:32:10; 47:7; 46:12 al-Bazzī, 45:6 Ruways. Rulings made on the precedents, for Eisa
   to overrule: decisions.md, Reading rulings, 2026-12-07.
   Lower-half rewrite: whether a taḥrīr binds per span or per whole reading (docs/usul-model.md §10.1).
   Waqf of Ḥamzah (usul-model.md, "Waqf of Ḥamzah", Open): the rasm letter after an alif as a default form (muradi
   206, 208, 225 give it; wafi 119 refuses it for the words it names; 608 words); the wāw merged into the yāʾ
   (wafi 117 has it; muradi 118-119, 186 put it outside the qaṣīd; 7 words); the counting (§10.4); budur 65.

Counts and numbering:

6. **The twelve ruwāt KFGQPC does not print:** their numbering (now `kufi`) and their ḥizb / sajdah places (now
   Ḥafṣ's, `own: false`). Log: "Upper half", āyah ends and Layer 4.
7. **`data/counts.yaml`'s khulf defaults** (3:92, 3:97, 37:167, 67:9, 80:24, 81:26, faraid 33 fn 1; 22:78, 73:15,
   78:40, 91:14; 38:84): the table takes al-Bayān's total's side; the page numbering already follows the print.
   Log: "Waits on Eisa", verse counts.

Rendering (by eye; sheets in `build/`):

8. **78 pages** where DigitalKhatt's lines differ from KFGQPC's: DigitalKhatt kept for now; which the app follows.
9. **Justification:** the space floor; the `skipOverflow` sheets (`build/justify_skip/`); fetching the print's page
   images to measure.
10. **Sūrah header** design (`build/layer4/`) and the **rukūʿ margin** placement and sizes (`build/ruku_draw/sheet/`).
11. Unclear rulings listed at the end of [docs/decisions.md](docs/decisions.md).
12. For the first pack schema bump: where the last v5 build is kept, since `build/` is not kept and a deploy publishes
    only `web/public/` (docs/packs.md, decisions.md).

## Next steps

1. Eisa's review of 18-114 in `tools/editor.py`; then the open items above from the batch and the uṣūl pass.
2. **Lower-half rewrite** ([docs/usul-model.md](docs/usul-model.md) §8): spikes A-C, hamz, idghām (with the ḍabṭ
   of the nūn sākinah), ha_mim_jam, ya_zaida, imālah and the waqf of Ḥamzah and Hishām (§6, 2026-12-08: classes,
   derivations, merging, product within one madhhab; the masāʾil's derivations, 7 options off; the rāwī's farsh word;
   30 of 33 masāʾil reach the book, open items in its report "Waqf of Ḥamzah"; step 5 waits for relations) done in
   `mushaf_model/`; nothing to port for the rāʾ and lām. `tools/model_parity.py`: 1,548,573 compared,
   13 skipped (variant_data), 40 differ (farsh-madd); sample 71,587, 0 differ; waqf 730, 0; oracle 0 `differ`.
   Eisa, 2026-12-07: finish the rewrite and move the engine over (no thaw for the old engine's faults); push when
   that is done. Next: §8 step 3, tags and statements generated from today's tables.
   The engine gaps (`build/engine_gaps.md`: idghām ṣaghīr across words, tarqīq, taghlīẓ, …) need a thaw each
   today, or wait for the rewrite.
3. **Leftovers from 1-6:** the two `wanted` groups (4:81:7; 5:32:2, whose nūn the engine now reads, 5:32:1 مِنِ);
   KFGQPC's ikhtilās marks read as the feature; النبيء at six places of 1-6 and the maddah in the writers' النبيء
   texts; `combine`'s `unplaced_*` lines for 1-6. Log: "Next steps, in order", items 0-1.
4. **Rendering:** go through the render against the printed muṣḥafs with `tools/print_sheet.py` (one sheet a page);
   the disagreements on the first four sheets are in the log (2026-12-04, print sheets): margin notes, waqf signs,
   the hāʾ al-sakt at a stop, the prints' Kūfī numbering; deploy and collect feedback; the lower-half fixes above
   (with a thaw); marks design (docs/04 §2). [docs/render.md](docs/render.md).
5. **iOS:** when GitHub Actions works, read run 47899600743, fix what the first Mac run finds, look at the screenshots,
   add iOS to `mobile/README.md`, merge `ios-shell`. Both apps: the real app id (not `dev.almushaf.app`), release
   build and signing, a real device.
6. **The app's visual design** (Eisa's "Madinah print": cream, deep green, dark ink, gold hairlines). Built
   2026-12-07 from the critique in the log ("The reader's critique of 2026-12-07"; F1-F6, F26): ce72a3b and the commit after it. Left: the
   other 22 findings (contrast and labels mostly done; dark / sepia theme, screen-reader text layer, first-run
   choice of rāwī), the sūrah header and rukūʿ margin (Waits on Eisa 10), the options sheet and word card restyled
   only, a real phone and the emulator, notch insets. The mock-ups are a Claude design canvas, not in the repo.
7. `../mushaf`: footnotes emitted as text records; 63 footnote references unmatched.

## How to update this file

- Replace lines; don't append. Keep it under ~120 lines and 120 characters a line.
- A finished milestone: a dated entry in the current month's history file (`docs/history-2026-12.md` this month);
  here it changes a State row, or disappears.
- A decision goes to [docs/decisions.md](docs/decisions.md); an open question here, under Waits on Eisa, with its
  pages and its log entry. A settled question is deleted here, not struck through.
