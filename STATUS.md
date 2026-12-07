# STATUS

The handoff for the next session: where things are, what is open, what comes next. Kept short on purpose; replace
lines, don't append. Overview: [README.md](README.md). Rules: [docs/decisions.md](docs/decisions.md). The log:
[docs/history-2026-12.md](docs/history-2026-12.md) (older: [docs/history.md](docs/history.md)). Batch procedure:
[docs/extraction.md](docs/extraction.md). Rendering: [docs/render.md](docs/render.md).

## State

Numbers are as recorded in the log; none was re-run for this file.

**Lower half (data + engine)**

| What | State | As recorded on | Command |
|---|---|---|---|
| Farsh built | all 114 sūrahs (`data/farsh_books`, `data/farsh_text`): 1-17 as of batch 5 (414c561), 18-114 in one batch: 1,378 places, 2,448 written cases, validator 0 problems; al-Budūr read as third reading (388 verdicts) | 2026-12-07 | `python3 -m pipeline.farsh_books stale` |
| Uṣūl | frozen for all 114 sūrahs; uṣūl debt closed; thaw of 2026-12-04 (sakt on the openings, Yaʿqūb's hāʾ, yāʾ of tanbīh) committed ab4aae2; second thaw of 2026-12-04 (imālah before a sākin, imālah verbs under a ṣilah) committed 9944965; thaw of 2026-12-05 (Eisa's rulings: لعلي, Khallād's stop, 41:50, 4:34, the rasm's open slots) committed 53107d1 (9:19 on the rasm 4014d21); third thaw of 2026-12-05 (the five usul_problems; `build/thaw_1205c/diff.md`, other 0) committed edc288b; **the uṣūl pass, thaw of 2026-12-07** (the 22 entries of the farsh of 18-114 and ردا; `build/thaw_1207/diff.md`: 753 pairs at 63 slots, other 0), not committed | 2026-12-07 | `python3 -m pipeline.usul_freeze` |
| KFGQPC, 1-17 | 300,064 / 300,340 words agree, explained 276, open 0; unchanged by the uṣūl pass | 2026-12-07 (after the uṣūl pass) | `python3 -m checks.api --surah $(seq 1 17)` |
| KFGQPC, all 114 | 618,664 / 619,390 words agree; of the 726 that differ all 726 explained (`data/kfgqpc_explained.yaml`), open 0; 28 unaligned; guard 4: 2 words | 2026-12-07 (after the uṣūl pass) | `python3 -m checks.api` |
| Uṣūl debt | all 114: differ 726, all explained; uṣūl-only open 0, unread 0, a letter differs with no farsh place 0 | 2026-12-07 (after the uṣūl pass) | `python3 -m checks.usul_debt` |
| Listed entries | 322 open pairs in 32 entries (325 in 34 on 419c3f0), all documented in `usul_listed_open_after_thaw` | 2026-12-07 (the uṣūl pass) | `python3 -m checks.usul_listed` |
| Verse counts | 0 problems | 2026-12-07 | `python3 -m checks.counts` |
| Tests | 628 OK (61 modules; about 3½ min); web `npm test` 111 (none skipped; about 6 min over 8,412 views; 110 run in full 2026-12-07, the 111th with `store.test.ts` alone), typecheck clean; mark overlaps 0, pause collisions 0 (packs 1-604); `render.pack prove` over pages 1-604: 35,079 cases, 2,703 refused, 0 failures, constraints 0 mismatches (packs 1-604, 2026-12-07, not deployed) | 2026-12-07 (the uṣūl pass; prove: packs 1-604) | `python3 tools/test.py` |
| Uṣūl problems | 1 open in `data/usul_problems.yaml` (`usul_listed_open_after_thaw`, the standing list); 53 fixed, the uṣūl pass's 22 committed e5894ba (audited) | 2026-12-07 | `python3 -m pipeline.usul_problems` |

**Upper half (render + web)**

- Line breaks for all 604 Madinah pages (`data/layout/madinah15.json`). Page view schema 5 (pause signs, ḥizb /
  sajdah signs per rāwī, āyah ends and numbers per rāwī's count, rukūʿ marks; a farsh word marked only where its
  reading differs from Ḥafṣ's, its differing letters in `diff`); 8,412 views exported (Ḥafṣ, Warsh, al-Sūsī pages
  1-604; all twenty pages 1-49 and 268-604), 2026-12-07, for the tests and corpus checks only (none published).
- Colouring: a coloured letter's entry stroke (the previous glyph's connector) takes its colour (`layout.ts exitEnd`,
  `DrawGlyph.join`); farsh letters coloured, no bar where a letter differs. Committed 5672006.
- **Pause signs in the gap** (Eisa, 2026-12-04): drawn between the words at the alif's height, the gap given a floor
  the fit keeps; at a line's end over the word's end; DigitalKhatt's fit keeps them in the word. Signs within 40
  units of another glyph, all exported views: 3,335 → 0 (`node web/scripts/pause_collisions.ts`); sheets
  `build/print_sheets/pause/`. View unchanged (schema 5). Committed 5fba9de. [docs/render.md §3](docs/render.md).
- **Bars and key** (Eisa, 2026-12-04, "the underlines and keys overlap horribly"): no text under a word (colour only;
  names in the legend, word card, tooltip), bars inset so neighbours stand apart, the legend measured and wrapped
  (HTML under the page in the demo). Overlaps over all packs, twenty ruwāt, default / worst-case choice: 3,384 / 5,290
  → 0 / 0 (`node web/scripts/mark_overlaps.ts`); sheets `build/print_sheets/bars/`. Committed (948c203) and deployed 2026-12-04.
- **Print sheets** (`tools/print_sheet.py`, `tools/print_books.json`): Eisa's twelve printed muṣḥafs (`books/*-ED-6.pdf`)
  beside the render; muṣḥaf page n is PDF page n + 4 in all twelve (checked at 1, 302, 604). [docs/checks.md §6](docs/checks.md).
- **Reading packs for all twenty ruwāt over pages 1-604** (2026-12-07, audited, deployed): 1,520 bundles,
  0 errors, 12 min with `--jobs 8`; `render.pack prove` (now sampling the built pages): 35,079 random choices equal
  the engine, 2,703 refused (Warsh's), 0 failures; constraint proof 0 mismatches for every rāwī; mark overlaps 0 / 0
  (12,080 pages, default and worst case), pause collisions 0 (53,808 signs). al-Sūsī p355 (an off-page rule of
  24:36:14) packed by a pack-form extension; bundles byte-stable across rebuilds (`as_base` was in hash-seed order).
  Sheets 294-604 beside the prints: `build/mobile_packs/sheets/`. Log: "Packs for the whole muṣḥaf and the pack contract".
- **The pack contract** ([docs/packs.md](docs/packs.md), for Yusuf and Android): `pack/v5/index.json` (per bundle
  file, pages, sha256, bytes; per rāwī the catalogue), files named by their content's sha256, cached for good; the web
  app reads the same index. 1,541 files, 197.7 MB raw, 22.6 MB gzip (one rāwī about 1.1 MB gzip).
- `web/`: options panel per rāwī and page, whole-muṣḥaf choice checked against all constraints, refusals with fix
  buttons, mobile bottom sheet, word card, rukūʿ toggle, justification with the 16,500-unit text block. Layers 4
  and 5, the rukūʿ marks and the justification changes and everything committed up to 5fba9de were **deployed 2026-12-04** (al-mushaf.pages.dev,
  `npm run deploy`).

## In flight / open

- **Farsh of sūrahs 18-114 in one batch** (Eisa, 2026-12-06: all the farsh at once, the uṣūl table sorted in one go
  afterwards; audited 2026-12-07): al-Wāfī pp. 310-383 and al-Īḍāḥ pp. 299-395 extracted, combined, written (2,448
  cases) and read against al-Budūr and KFGQPC; the freeze passed with no frozen file touched and 1-17 byte-identical.
  What the uṣūl tables got wrong at these sūrahs was listed (21 entries in `data/usul_problems.yaml`) and fixed in
  the uṣūl pass (thaw of 2026-12-07; log "The uṣūl pass"); guard 3's farsh-against-uṣūl places are in `data/farsh_usul_explained.yaml`. New in
  the pipeline: `farsh_books.mark_base` (Ḥafṣ's khulf: only his first wajh is base), `farsh_text.sakin_after`,
  merged tanwīn read by `farsh_marks`, `tools/check.py` accepts a sūrah with no farsh. Packs and views past 293:
  done 2026-12-07 (upper half, above). Log: "Farsh of sūrahs 18-114".

Committed 5672006 (2026-12-04, audited): the print sheets tool, page view and pack schema 5 (farsh marks), letter joins; the farsh written text: Abū Jaʿfar's عشر 9:36:7, 12:4:9 (sukūn on the ʿayn) and اثنا 9:36:6 (idah 270), the rasm kept (Eisa's ruling) at 34 slots (class b), `checks.farsh_written` (named letter, rasm); sheet `build/farsh_written/print_vs_text.png`. Open problems known and documented, not yet fixed:

- **Thaw of 2026-12-04** (Eisa's approval), committed ab4aae2, audited: Abū Jaʿfar's sakt on all thirty openings, every letter
  (idah 188), and the sīn drawn over its own letter with clear air, joins lengthened rather than signs stacked (`web/src/layout.ts` `SAKT`; Eisa's "too cluttered"; `build/print_sheets/sakt_openings.png`); Yaʿqūb's hāʾ (idah 54-60: bare mīm, the dual
  before a waṣl, Ruways' fifteen dropped-yāʾ places), the same bare-mīm cause fixed for Ḥamzah's three words (wafi 51; its own entry and `build/thaw_1204/hamzah.md`), and his dual عليهما back to kasr (`ha_jam_hamzah_dual`, fixed); the
  yāʾ / hāʾ of tanbīh munfaṣil only. Before / after of every rāwī over 114 sūrahs: `build/thaw_1204/diff.md` (other 0).
  Log: "Thaw of 2026-12-04".
- **Third thaw of 2026-12-05** (Eisa's «fix all»; committed edc288b, audited): the five open usul_problems
  fixed: imālah listed entries read for any rāwī they tilt (six anchor pins; Ibn Dhakwān's المحراب، عمران، الإكرام, al-Dūrī's
  أنصاري، الجوار, تترا), `naql_listed` (ملء 3:91, ردءا 28:34), no munfaṣil on an opened yāʾ al-iḍāfah (998 pairs), جاء آل's badal
  only on the tas-hīl (wafi 94), آلآن's lām its own key with budur 147's combinations, the mutaqārib label. `build/thaw_1205c/diff.md`
  (other 0); log: "Third thaw of 2026-12-05". Left: Abū Jaʿfar's ردا in waṣl (idah 119), the unplaced آذانهم، آذاننا، البارى، مشكاة، هداى.
- **Thaw of 2026-12-05** (Eisa's approval and rulings; committed 53107d1, audited): لعلي's 21 wrong places,
  Khallād's stop (no sakt and no stop form: naql by itself; explicit taḥqīq refused; engine, packs and web), al-Sūsī
  41:50:6-7 and `checks.mudgham`'s `no_pair`, the profile cites, the guard's file name, 41:50:19, 4:34:21 rafʿ for
  Yaʿqūb's and Khalaf's ruwāt, the rasm's open slots (سراط, 5:89, 10:16, 8:42), and Ibn Wardān's 9:19 on the rasm with the round zero (the
  rasm's marks; `build/thaw_1205b/diff.md`: 2 slots, other 0). `build/thaw_1205/diff.md`: every changed
  slot of 114 sūrahs × 20 under its item, other 0. Log: "Thaw of 2026-12-05".
- **Second thaw of 2026-12-04** (9944965, audited): no imālah / taqlīl on an alif before a sākin in waṣl, listed words
  too (wafi 155-156; 169 slots); وزاده 2:247 and جاءه ×6 found under the ṣilah (wafi 150-151). `build/thaw_1204b/diff.md` (other 0).
- **The repo for a human engineer** (Eisa's «do all 7», 2026-12-05; not committed): `pyproject.toml` and the repo's
  own `.venv`; CI (`.github/workflows/ci.yml`); short commit subjects (CLAUDE.md); `data/usul` edited directly (unify
  scripts, drafts and prompt retired; `python3 -m pipeline.anchor --write`); the farsh hand fixes in
  `pipeline/farsh_fixes.py` (sūrahs 1-17 rebuild identically); dead code deleted (`render/slice.py`, the old sheets,
  the crosscheck) and the old renderer's reference outputs in `tests/fixtures/old_renderer/`; `usul.py`'s `_detect` /
  `_step` split into one function per category; the thaw tests named by behaviour (`tests/test_imala.py`, …);
  `tools/thaw_diff.py` generic (`--tables`, `--slots`); `render/` on the public `Mushaf.prepare`, `farsh_texts`,
  `stop_word`. Proof: `tools/golden.py` identical over 114 sūrahs × 20 and every check (guard 1 differs only in
  naming the farsh drift below as its cause); packs identical but for their input hash. Log: "The repo for a human engineer".
- **`tools/check.py`** (Eisa, 2026-12-06; committed): one command after any edit to the farsh or the uṣūl, by hand or
  by an agent: the changed files checked (problems the base did not have), every rāwī's reading at the base and now
  with KFGQPC's and al-Futūḥ's verdicts, guard 3, farsh_written, stale; exit 1 on a problem. Tried on a wrong farsh edit
  (Warsh moved to Ḥafṣ's group at 2:10:12: caught by the file check, KFGQPC and al-Futūḥ; about 1 min) and a misspelt
  uṣūl wajh (Qālūn's munfaṣil: caught; 3,218 words counted; about 5½ min). `tests/test_check.py`; docs/checks.md §4.
- **Hand corrections to the farsh: `data/farsh_edits/SSS.yaml`** (Eisa, 2026-12-06; a6bb036): by Eisa or an
  agent, applied last by `combine` and the text build, so they survive any rebuild; three kinds (a group's text, a
  place's statements, no place). `python3 -m pipeline.farsh_edits show SLOT | apply N | check`; `tools/check.py`
  reports a built file that is not what its rebuild makes (a hand edit, or edits not applied) as a problem. First file:
  009.yaml, the two 9:19 corrections of 4014d21, which a text rebuild had silently dropped (their written texts fail
  the rasm check); now status `edited`. `tests/test_farsh_edits.py`; docs/data.md, extraction.md §2.
- **The farsh editor: `.venv/bin/python tools/editor.py`** (Eisa, 2026-12-06): a local page (127.0.0.1:8765) with each
  place beside its book page and KFGQPC's word; forms for the three kinds, checked as typed (the file's rules and the
  writers' checks, through `farsh_text.case_at`/`case_groups`); Save, Apply, Check in the page. Tried in the browser:
  save → Apply → remove → Apply at 9:36:7 left `data/` byte-identical. Found on the way: a text with its marks
  stripped passes the writers' check (a bare letter reads as sākin), so the editor warns at two bare letters (no
  written text does); a rāwī with khulf in one option only is now refused (the books never have it, 0 of 186).
  `tests/test_editor.py`. Next: use it for the review of sūrahs 18 on ("models draft, Eisa reviews", decisions.md),
  then a qāriʾ shorthand in the rows if wanted.
- **Farsh drift fixed (2026-12-05):** a rebuild of sūrah 5 gave wafi 224's الأكل row the verb أَكَلَ 5:3:17; the row
  now takes the noun only, as idah 209's (`farsh_fixes.UKUL`). 004's hand comment at 4:34:21 is `farsh_fixes.NOTES`.
  `python3 -m pipeline.farsh_books stale` (and a batch's first half) lists built sūrahs whose file combine no longer
  makes: 1-17 none. The built farsh files are never edited by hand (`data/farsh_edits` instead).
- **Book quotes:** `farsh_fixes.py` has none (2026-12-05: `EXTRA`'s rows in `pipeline/out/farsh/extra.yaml`, comments
  paraphrased with cites). About 577 quoted Arabic phrases of 3+ words remain elsewhere in the repo (open; some frozen).
- Rendering loose ends closed 2026-12-05 (audited, not deployed): the stale `mark_on_waqf_form` note removed; a rāwī's
  verse that runs over the page is read in waṣl (`render/page.py page_span`; 26 crossing pages, 2 word texts change,
  al-Sūsī 24:36:14 / 24:37:1, as his print's p355 opens); place keys show the rāwī's verse with Ḥafṣ's beside it;
  `farsh_feature` labelled in `web/src/labels.ts`; the font's OFL 1.1 notice published beside it
  (`hb-madina.otf.LICENSE.txt`).
- **Prepared for Eisa 2026-12-05:** `build/eisa_questions/questions.md` (27 of the reading items settled from the
  pages and prints, 7 questions left, `settled.md` lists the data changes implied); his rulings of that day are in
  `docs/decisions.md`; `build/thaw_1205/proposal.md` applied in the thaw above.

## Waits on Eisa

Readings (details and pages in the log entry named):

1. **Warsh's آلآن** 10:51, 10:91: [qaṣr, tawassuṭ, ṭūl] with qaṣr first (as now), or qaṣr only (the «بعض» view);
   wafi 76-77. Log: "The documented uṣūl problems fixed (2026-12-02)". The lām is now its own key (budur 147's combinations);
   whether the badal's taḥrīr with the ʿāriḍ (budur 21-22) and the līn (dabba 201-202) binds it, as before, is not on budur 146-147.
2. (Settled 2026-12-05: جاء آل's ishbāʿ keeps the maddah, as both prints write it.)
3. **Farsh where al-Futūḥ and the books differ** (data follows the books): 7:169 تعقلون Yaʿqūb (idah 245 vs v2 p285
   fn 1); 5:69 الصابئون (wafi 204, budur 95 vs v2 p20 fn 1); 6:161 قيما Yaʿqūb (v2 p171); 3:37:13 زكرياء Yaʿqūb
   (v1 p298 fn 2). Log: "Waits on Eisa".
4. **Judgement calls to look at:** 7:49 لا خوف Yaʿqūb (idah 194); 8:9 مردفين Qunbul (wafi 278); 9:117 العسرة Abū
   Jaʿfar (idah 46); idah 266 fn 3 (يحسبن 8:59, not extracted); 7:142 وواعدنا (box v2 pp261-262). Log: "Waits on Eisa".
5. **Older items from 1-6** (docs/history.md, 2026-11-28 entries): يطهرن 2:222, ترجع 2:210, خطوات 2:208, 3:195
   قاتلوا / قتلوا, نغفر 2:58; ٱطۡمَأۡنَنتُمۡ 4:103; Yaʿqūb at 2:48 يقبل; the spelling of Nāfiʿ's hamz where the book says
   only "بالهمز"; Yaʿqūb's حصرةً 4:90; the flagged listed entries (`python3 -m pipeline.anchor
   --flags`).

Counts and numbering:

6. **The twelve ruwāt KFGQPC does not print:** their numbering (now `kufi`) and their ḥizb / sajdah places (now
   Ḥafṣ's, `own: false`). Log: "Upper half", āyah ends and Layer 4.
7. **`data/counts.yaml`'s khulf defaults** (3:92, 3:97, 37:167, 67:9, 80:24, 81:26, faraid 33 fn 1; 22:78, 73:15,
   78:40, 91:14; 38:84): the table takes al-Bayān's total's side; the page numbering already follows the print.
   Log: "Waits on Eisa", verse counts.

Rendering (by eye; sheets in `build/`):

8. **78 pages** where DigitalKhatt's lines differ from KFGQPC's: DigitalKhatt kept for now; which the app follows.
9. **Justification:** the space floor; the `skipOverflow` sheets (`build/justify_skip/`); whether to try
   DigitalKhatt's own HarfBuzz build (the font's shrink features); fetching the print's page images to measure.
10. **Sūrah header** design (`build/layer4/`) and the **rukūʿ margin** placement and sizes (`build/ruku_draw/sheet/`).
11. (Ruled 2026-12-05: no basmalah wujūh for now; each sūrah as begun on its own.)
12. Unclear rulings listed at the end of [docs/decisions.md](docs/decisions.md).
13. The rasm: `OPEN` holds 19:19:6 (item 14); 9:19 settled, and the round zero is drawn (U+0652 → U+06DF in both
   font maps, 2026-12-05; sheets `build/print_sheets/round_zero/`; `web/test/round_zero.test.ts`).
14. **Farsh of 18-114, what the pages do not settle** (data as noted; pages and details in the log, "Farsh of
   sūrahs 18-114", questions): 19:19:6 لأهب's yāʾ on the rasm; 33:4:12 اللائي's tas-hīl spelling; 55:56 / 55:74
   al-Kisāʾī's three ways; 19:41 / 19:51 نبيا for Abū Jaʿfar; 43:85:13 (budur 291 against idah 359); 69:42's dhāl;
   81:24:5 بظنين's encoding; 57:24:10 the dropped هو; 80:25 Ruways' start; waqf-only forms; Shuʿbah's ishmām at
   18:2, 18:76; 46:17 Hishām; 29:32:10; 47:7; 46:12 al-Bazzī, 45:6 Ruways (41:44's idkhāl settled by budur 284 in the
   uṣūl pass). Rulings made on the
   precedents, for Eisa to overrule: decisions.md, Reading rulings, 2026-12-07.
15. (Ruled 2026-12-07: an old pack schema stays published, frozen. Left for the first bump: the home of the last
   v5 build, since `build/` is not kept and a deploy publishes only `web/public/`; docs/packs.md, decisions.md.)

## Next steps

1. Eisa's review of 18-114 in `tools/editor.py` (packs and views for 294-604 built 2026-12-07; commit and deploy
   them). Still listed by the batch: combine's 20 lines, 22 places only al-Futūḥ states
   (`build/batch_18-114.md`). Left by the uṣūl pass (log, "The uṣūl pass"): Abū Jaʿfar's wujūh in عادا الأولى 53:50
   (idah 117 does not name them); the madd before a merged tāʾ; 6:80 هدان (wafi 145, al-Kisāʾī alone) not checked for the same placement fault.
2. **Engine gaps** the uṣūl tables have no detector for (idghām ṣaghīr across words, tarqīq, taghlīẓ, hāʾ al-taʾnīth,
   waqf on the rasm, nūn sākinah, hāʾ al-sakt); `build/engine_gaps.md`. Each needs a thaw.
3. **Leftovers from 1-6:** the two `wanted` groups (4:81:7; 5:32:2, whose nūn the engine now reads, 5:32:1 مِنِ); KFGQPC's ikhtilās marks read as the feature;
   النبيء at six places of 1-6 and the maddah in the writers' النبيء texts; `combine`'s `unplaced_*` lines for 1-6. Log: "Next steps, in order", items 0-1.
4. **Rendering:** go through the render against the printed muṣḥafs with `tools/print_sheet.py` (one sheet a page);
   the disagreements found on the first four sheets are in the log (2026-12-04, print sheets): margin notes, waqf
   signs, the hāʾ al-sakt at a stop, the prints' Kūfī numbering; deploy and collect feedback; packs for each new batch
   of sūrahs; the lower-half fixes above (with a thaw); marks design (docs/04 §2). [docs/render.md](docs/render.md).
5. **Mobile** (decisions.md, Rendering: a Capacitor shell that bundles the web build and the packs of all twenty
   ruwāt, and syncs changed packs from the site). Done 2026-12-07: the app entry (`web/src/app.ts`, `store.ts`;
   `npm run build:app`, docs/render.md "The app entry") and the Android shell (`mobile/`, `node scripts/android.mjs`):
   built and run unattended in the emulator here, all checks pass (offline start on the bundled packs, pages of six
   ruwāt, sync of changed files into device storage and reading them back, a wrong file refused); debug APK 38.4 MB
   (`mobile/README.md`, `mobile/report/android/result.json`; emulator only). The iOS spike passed on the simulator
   (branch `mobile-spike`, not merged). Next: the iOS shell built and run on a GitHub Mac runner (Eisa's choice): written on
   branch `ios-shell` (6e096be: `.github/workflows/ios.yml`, `mobile/scripts/ios.mjs`, a test-only probe,
   `web/scripts/assets_from_site.mjs`), tested on Linux only; **nothing has run on a Mac**: run 47899600743 sat
   queued during a GitHub Actions incident (2026-12-07). When Actions works: read that run, fix what the first Mac
   run turns up, look at the screenshots, add the iOS section to `mobile/README.md`, merge;
   the real app id (now the placeholder `dev.almushaf.app`); a release build and signing; a real device. No visual
   design yet (the app's interface follows the web app's).
6. `../mushaf`: footnotes emitted as text records; 63 footnote references unmatched.

## How to update this file

- Replace lines; don't append. Keep it under ~120 lines.
- A finished milestone: append a dated entry to the current month's history file (`docs/history-2026-12.md` this
  month) and change its line here.
- A decision goes to [docs/decisions.md](docs/decisions.md); an open question here, under Waits on Eisa.
