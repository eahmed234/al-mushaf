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
| Farsh built | all 114 sūrahs (`data/farsh_books`, `data/farsh_text`): 1-17 in five imports (414c561), 18-114 in one (8bac513): 1,378 places, 2,448 written cases, validator 0 problems; al-Budūr read as third reading (388 verdicts); 58 hand edits in `data/farsh_edits` | 2026-12-13 | `python3 -m pipeline.farsh_books stale` |
| Uṣūl | `data/statements` and `data/relations` are the authored record, edited by hand and checked by `python3 -m mushaf_model.validate`; a change is shown by `tools/recorded.py` (2,280 rows; `check` reads those the edit reaches, 6 s for a farsh place; all: about 8 min here, and on GitHub at every push) | 2026-12-11 | `python3 tools/recorded.py check --quick` |
| KFGQPC, 1-17 | model: 300,064 / 300,340 words agree, explained 276, open 0 | 2026-12-10 (stage 4) | `python3 -m checks.api --surah $(seq 1 17)` |
| KFGQPC, all 114 | model: 618,740 / 619,390 agree; of the 650 that differ all explained (`data/kfgqpc_explained.yaml`), open 0; 28 unaligned; guard 4: 2 words | 2026-12-17 (the kept rasm letter in waṣl) | `python3 -m checks.api --surah $(seq 1 114)` |
| Uṣūl debt | model, all 114: differ 650, all explained; uṣūl-only open 0, unread 0, a letter differs with no farsh place 0 | 2026-12-17 | `python3 -m checks.usul_debt` |
| Uṣūl problems | 54 entries in `data/usul_problems.yaml`, 53 fixed; the one open (`usul_listed_open_after_thaw`) names a check that is gone | 2026-12-07 | `python3 -m pipeline.usul_problems` |
| Verse counts | 0 problems | 2026-12-10 | `python3 -m checks.counts` |
| Tests | 1,119 ran, 4 expected failures (94 modules; 80-110 s on 7 cores); 2 skip here (render extras under the system python); 38 files frozen ([docs/checks.md §7](docs/checks.md)); web `npm test` 235 pass (2026-12-17; 4 min from nothing on a quiet machine, 16 s when little changed; CI runs it in its `site` job) | 2026-12-17 | `python3 tools/test.py` |

**Upper half (render + web + apps)**

| What | State | As recorded on |
|---|---|---|
| Layout and views | line breaks for all 604 Madinah pages (`data/layout/madinah15.json`); page view schema 5; 8,412 views exported from the model (Ḥafṣ, Warsh, al-Sūsī 1-604; all twenty 1-49 and 268-604; 38 more), for tests and corpus checks only | 2026-12-10 (stage 4) |
| Reading packs | the packs CI built from 01e15d4 are live (2026-12-18, tag `pack-v5-2026-12-18`): all twenty ruwāt, pages 1-604, 1,520 bundles, 0 errors; `prove` 34,818 cases, 0 failures; stop forms on the 50 sūrah-end pages only | 2026-12-17 |
| Pack contract | [docs/packs.md](docs/packs.md): `pack/v5/index.json`, files named by sha256, cached for good; 1,541 files, 197.7 MB raw, 22.6 MB gzip | 2026-12-07 |
| Site | al-mushaf.pages.dev, published by CI from `main` once its jobs pass (`.github/workflows/ci.yml`; [docs/deploy.md](docs/deploy.md); `npm run deploy` is retired; the secrets were set 2026-12-18); first deployed by CI 2026-12-18 from 01e15d4 (run 50235745436: 17:93 qāla with the alif for four ruwāt, the tatweel under a dagger alif drawn stretched; tag `pack-v5-2026-12-18`; `build.json` on the site names the commit); last deployed by hand 2026-12-17 from 8bca821 (the web reader's 404 page, limits on a stalled download, start-up error box, build id; no pack changed); before it 59dbf8d (Hishām's Ibrāhīm spelled as his print at 18 places; tag `pack-v5-2026-12-17.6`); before it 7711fb7 (Hishām's Ibrāhīm with the alif at five places of 18-114; tag `pack-v5-2026-12-17.5`); before it 84688ce (Yaʿqūb against the print: أهله's ṣilah for the three, Ruways's idghām, Yaʿqūb's yāʾs; tag `pack-v5-2026-12-17.4`); before it 3b9d29f (Abū Jaʿfar's رؤيا merged; coloured joins as the prints draw them; tag `pack-v5-2026-12-17.3`); before it 392d8ea (Stop here on the word card, `stop/v1` for three ruwāt; packs unchanged, so no new tag); before it e0e0af6 (the kept rasm letter in waṣl, 26:61, stops on a sākin hamzah; tag `pack-v5-2026-12-17.2`); before it the stop forms that keep the rasm and the three signs (60c59d0, tag `pack-v5-2026-12-17`); before it the text layer and the notices (ea40b3a; packs 50780cf, the alif between two hamzahs at 43:19, 46:20, 68:14, tag `pack-v5-2026-12-16.2`); before it the eased hamzah without an added letter at 32 places, and drawn as KFGQPC draws it (tag `pack-v5-2026-12-16`); before it the missing imālah and sakt and Warsh's wujūh of two hamzahs (tag `pack-v5-2026-12-15`; before it `pack-v5-2026-12-13` the farsh corrections of 18-114, `pack-v5-2026-12-12` idghām ṣaghīr across words and the joined page end, `pack-v5-2026-12-11` the badal's wāw and yāʾ, `pack-v5-2026-12-10.2` Qālūn's tie, `pack-v5-2026-12-10` the switch, `pack-v5-2026-12-07` the old engine's last); live index checked against the build | 2026-12-17 |
| Web app | the reader's shell ([docs/render.md](docs/render.md) "The reader's shell"; "Madinah print" look): the page alone on a phone with bars on a tap, whole-page fit, swipe and edge taps, resume; rāwī picker by qāriʾ, Go to (sūrah and āyah in the rāwī's count, juzʾ, page), Compare with any rāwī; options panel with refusals and fix buttons, word card, key. Gestures tried with synthetic events only; no phone, emulator or screen reader yet. Reader-facing failures of the audit of 2026-12-17 §2 (live since 2026-12-18): a missing file answers 404 (`404.html`, generated by `npm run assets`) and the loader tells it from a web page and a bad file; every download has a time limit, a retry and a message; a start-up failure (font, `site.json`, index, blocked storage) shows a box with the cause and Retry, and there is a `<noscript>` line; the pack index carries `build` (commit, day) and the View sheet shows it; `/assets/*` and the font are immutable. The notice wording and the report-a-mistake channel are the maintainer's, not started | 2026-12-17 |
| Madd signs | the madd length shown by the maddah (decisions.md, "Marks, not bars"): live in the reader for Warsh, on by default, a View setting turns them off; the ṭūl sign is `boat`. Placement data `madd/v1/` beside the packs (`render/madd_data.py`, [docs/packs.md](docs/packs.md) "Madd data"; 76 bundles, 0.94 MB): Warsh's 604 default pages, 0 signs touching other ink, closest 22 units (`web/test/madd_collisions.test.ts`); the badal's letter held to the engine's sites for all twenty. Not done: the other nineteen ruwāt (each needs its count); stop forms have no placement (Warsh has no stop data yet; 1,278 of his words would be left as written); compare mode and the native apps not tried | 2026-12-19 | `python3 -m render.madd_data check --sample 0` |
| App entry | `web/src/app.ts`, `store.ts`, `npm run build:app` (docs/render.md "The app entry"): the reader on bundled packs, synced from the site | 2026-12-07 |
| Android | Capacitor shell (`mobile/`, `node mobile/scripts/android.mjs`), run in the emulator only: all checks pass; debug APK 38.4 MB | 2026-12-07 |
| iOS | Capacitor shell, run in the simulator only, on a GitHub Mac at each push to `main` that touches `mobile/` or `web/`: all checks passed (run 49930175996), the bars clear of the notch; red from 81ea351 to 01e15d4 on two checks that compared the reworded offline status line whole (the scripts now match its opening; the reader was right); spike branch `mobile-spike` not merged | 2026-12-16 |

**Tools:** `python3 tools/ship.py` runs everything between an edit and a push, a minute or two for most fixes; CI deploys `main` when GitHub passes ([docs/deploy.md](docs/deploy.md), [docs/checks.md §4](docs/checks.md)). `.venv/bin/python tools/editor.py` (farsh editor, 127.0.0.1:8765) writes `data/farsh_edits/SSS.yaml`
([docs/data.md](docs/data.md#farsh_editssssyaml)) beside the fixes in `pipeline/farsh_fixes.py`, not instead of them.
`python3 tools/check.py` after any farsh or uṣūl edit ([docs/checks.md §4](docs/checks.md)); `tools/print_sheet.py`;
`tools/print_audit.py` (the engine's page and stop forms beside the print, [§6](docs/checks.md)). `tools/print_colour.py` (the print's red and blue words against the engine's marked words, for the ruwāt KFGQPC does not print; calibrated on five: raw precision 0.195-0.966 on clean pages; with the named causes left out 0.969-0.996, which shows the causes are named, not that the engine agrees. Since 2026-12-18 a vowel-only difference, an āyah's last word with no stop reason, a word not placed and the mismatches of misaligned pages stay in the findings, and `hidden.tsv` lists what each label leaves out; the print's ringed stop signs are told by their shape (`ring_sign`) and colour that is a neighbour's by where it lies (`stray_colour`); a small mark with neither stays a finding; `small_blue` (one small blue sign, no rule differs) can still hide a one-sign difference; by eye on 2026-12-18, of the 39 findings on the five's clean pages 21 are the tool's own and 18 are places where print and engine differ; read against the books, 16 of the 18 are the same reading coloured elsewhere and 2 were an engine fault (25:10:16, fixed; `build/print_colour/findings_by_eye/read_against_books.md`); [§6](docs/checks.md)).

## Open

- **Deploy by CI, left** (2026-12-18; [docs/deploy.md](docs/deploy.md)): the rule on `main` that requires the checks is
  not set (the maintainer's; the deploy job waits for the checks without it). A docs-only push rebuilds and republishes the same site (27 min).
- **Book quotes:** about 577 quoted Arabic phrases of 3+ words remain in the public repo (prompts,
  `data/statements/cases.yaml` (case names with bracketed examples), the history files, …); everything already pushed stays in git history.
- **Uṣūl not read** (2026-12-05; `usul_problems.yaml`): the unplaced آذانهم، آذاننا، البارى، مشكاة، هداى.
- **Left by the uṣūl pass** (log, "The uṣūl pass"): Abū Jaʿfar's wujūh in عادا الأولى 53:50 (idah 117 does not name
  them); the madd before a merged tāʾ; Shuʿbah's sākin yāʾ at a stop at 43:68:1 not under test; 6:80 هدان (wafi 145,
  al-Kisāʾī alone) not checked for the same placement fault.
- **Found in the rewrite, not fixed:** `madd_lazim_haraka` offered at 29:1:1 to readers without naql (wafi 80-81,
  104); the way between two sūrahs as an option (no connection, or waṣl; wafi 45-47; decisions.md, 2026-12-09).
- **Khalaf against the print (2026-12-12; log entry of that name), left:** stop-on-hamzah faults (~88, ~50 words, 9
  places) and ~1,400 stop forms with no label. The imālah and sakt were fixed on 2026-12-15 (log, "Imālah and sakt
  missing"); seen then, not fixed: 30:39:4's imālah at a stop, a dead Warsh statement (wafi 148), 23:44 for Abū ʿAmr.
- **Tatweel under a dagger alif (2026-12-17):** the reader's renderer draws it as a stretched joint ([docs/render.md](docs/render.md) §8, "Tatweel under a dagger alif"); 27 words of 16 ruwāt change, each beside its print where one colours it inline (all stretch the joint); the packs are unchanged, but the shape dump (`build/page/shape`) must be rebuilt (`render.page --shape-dump`) before `npm test`'s parity check.
- **Yaʿqūb against the print (2026-12-17; log entry of that name), left:** the order of Ruways's two wujūh at the
  ḍammah-then-kasrah pair of hamzahs (2:213 kind; idah 98, wafi 96-97, budur 41) and at his khulf places of
  idghām; by eye, not yet beside our render: the ishmām dot on قيل, the second hamzah's yāʾ at 7:28, 67:16-17,
  72:20's alif; seen, not touched: al-Bazzī and Qunbul at 22:54:16 (wafi 301), Ibn Kathīr's khulf at 50:41:3.
- **Two hamzahs with kasrah across words, as drawn** (2026-12-15; crops `build/khalaf_fix/7_*.png`): the ibdāl is a
  bare alif where Warsh's print adds a small yāʾ; at 2:31 it also lacks the maddah of its ishbāʿ (wafi 94).
- **Left by the idghām ṣaghīr rule:** Warsh's wujūh at 69:28 tied to his naql at 69:19-20 (budur 327); 4:81 and the
  37:2, 51:1, 100:3 entries; the merges inside the opening letters.
- **Found by the audit of 2026-12-17** ([docs/audit-2026-12-17.md](docs/audit-2026-12-17.md); what to do is its "Order
  of work"): the default page agrees with KFGQPC on 99.19% of words, against 99.90% with the wujūh (3,201 of the gap are
  al-Dūrī's munfaṣil).
- **Found by the test audit (2026-12-14; the first is an expected failure, named on every test run):** nine case
  statements leave a rāwī to `default:` or to a row with no cite (`tests/test_data.py`, 21 problems); the al-Futūḥ row
  test (`checks.futuh.readings`, decisions.md "al-Futūḥ al-Bāhira is a test") and al-Sūsī's idghām kabīr against
  al-Budūr's lists (`checks.mudgham`) were deleted with the old engine and not ported; 45 `tied:` rows of
  `data/relations/equalities.yaml` have no cite; the record (`tools/recorded.py`) is the only net under most uṣūl of
  the twelve ruwāt KFGQPC does not print, and only its 22 quick rows run in the suite.
- **Rasm branches of رأى and نأى not built** (2026-12-16): al-Murādī's readings of these words by their rasm at a stop
  (muradi 109, 213-220) are not taken; the stop eases the hamzah after the read alif and keeps its imālah (budur 107,
  188-189, 232).
- **تراءا 26:61:2, Warsh and al-Kisāʾī** (approved 2026-12-17, decisions.md): built 2026-12-17, the hamzah's stop key
  `imala_listed_stop`; accepted. A stop inside an āyah is not in the record or the packs: `tests/test_taraa_stop.py` holds it.
- **Left by the farsh of 18-114:** `combine`'s 20 lines; 22 places only al-Futūḥ states.
  Ruways' start at 80:25 (idah 287) has no start condition.

- **43 of the 62 `RASM` slots cite only a print** (`pipeline/farsh_rasm.py`): the Uthmani rasm decides the letters
  (decisions.md, 2026-12-17), so each is to be checked against al-Muqniʿ or Mukhtaṣar al-Tabyīn and its cite added;
  a print that departs from them is set aside.
- **`tools/ship.py` does not rebuild the shape dump for a shaping change:** it writes again only the views (and
  `build/page/shape`) of pages whose packs changed, so a change to `render/page.py`'s shaping or the font leaves
  `npm test`'s parity check on the old dump. Until it does: `render.page --pages A-B --all --shape-dump` over all
  pages (seven ranges in parallel, a few minutes). CI builds every view from scratch.

## Needs a ruling

Readings (details and pages in the log entry named):
1. **Warsh's آلآن** 10:51, 10:91: the three lengths on the lām stand (budur 146-147); whether the badal's taḥrīr with
   the ʿāriḍ (budur 21-22) and the līn (dabba 201-202) binds the lām is not on those pages.
2. **The flagged listed statements** of 1-6: the tool that listed them is gone; not a print matter. The other questions
   of 1-17 were settled on 2026-12-15 (log, "The older ruling questions against the prints").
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
13. **Warsh's 7:98:1** (found 2026-12-19): the model gives the word his naql and the līn's madd before a hamzah
    (tawassuṭ, ṭūl) together, the only such word. Both books write it as two words and give him the naql (wafi 273,
    budur 120); wafi 82 limits the līn's madd to one word and names only naql for a līn letter before a hamzah in
    the next. Neither applies that to this place. The farsh text keeps it one token (`data/farsh_text/007.yaml`).
    The page draws no madd sign there; the word card still lists the rule.

## Next steps

1. The open items above. 18-114 is not reviewed by hand (2026-12-12): its checks are to be automated; the farsh
   editor (`tools/editor.py`, a place at `#S:A:W`) stays for looking at a place.
2. **Lower half, left from the rewrite** ([docs/usul-model.md](docs/usul-model.md) §8-9, `mushaf_model/`), in the order
   they are worth doing:
   - The stop rulings of 2026-12-12 but the eighth, the stop forms that keep the rasm and the three signs are built and
     accepted (decisions.md, 2026-12-16 and 2026-12-17). Open with them: taḥqīq or takhfīf first after the article and
     after istifhām (wafi 123; muradi 156); whether كأين has a zāʾid kāf (no page found); Warsh's 11:41:6 (taqlīl, Ḥafṣ
     has imālah) has its empty dot but no difference mark, the letters being the same.
   - The same rule in waṣl (decisions.md, 2026-12-16): built and accepted 2026-12-17 (`hamz._as_letter`).
   - A stop on a sākin hamzah inside the word is read as in waṣl (2026-12-17, wafi 99-101, idah 102-103, budur 17; the
     flat `ibdal_sakin_waqf` removed), accepted. Not settled by a page: Warsh's and
     al-Sūsī's stop on a hamzah vowelled in waṣl (unchanged, kept); Abū Jaʿfar's يشإ الله at a stop (ibdāl, idah 103; no
     āyah ends there, the engine keeps it).
   - A stop inside a passage reads no next word (2026-12-17: the ghunnah's idghām, the plural hāʾ and mīm, the yāʾ
     al-iḍāfah's case). Written as in waṣl at any stop, not only an āyah's end (no page for a stop inside one): the ḍabṭ,
     the munfaṣil's sign, the ṣilah of a hāʾ; and Ḥamzah's default stop form on جزاء 5:38, 9:82, 9:95, ماء 23:18 and
     their kind follows the ḍabṭ the next word gives.
   - The eighth ruling (two sūrahs joined, as a choice).
   - The stop on any word the reader taps (decisions.md, Rendering, 2026-12-12): built in `render/stops.py` and the
     word card's "Stop here" (docs/packs.md, "Stop data"), for Khalaf ʿan Ḥamzah, Khallād and Hishām, pages 1-604
     (2.5 MB gzip; a ship run that reaches the engine about 5.5 min more on 7 cores); the card says how a word's end is read (wafi 173-177, muradi 42-43) and lists
     no munfaṣil or ṣilah of a hāʾ on the stopped word (written, not read: 2026-12-17), nor any rule of a hamzah the
     stop form changes (its waṣl ibdāl or taḥqīq, the muttaṣil before it: wafi 114). Open: the madd al-badal after an
     eased or changed hamzah is left off the card, no page read says what it is there; no control for the other
     seventeen (`--ruwat all`: about 30 min on 7 cores, not built). The engine gives no stop form for the circled signs,
     the hāʾ al-sakt, مال, أيا ما, ويكأن and كأين. The `idgham` stop label serves two merges (wafi 115, 125: the letter
     before into the hamzah's; wafi 117: الرؤيا's wāw turned yāʾ into the yāʾ after): one wording for both until the
     engine names the second `qalb_waw_idgham`.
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
   - Edits that still reach everything (`mushaf_core/reach.py`: `lexicon.yaml`, `data/relations`, `base.py`, `statements.py`).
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
5. **Both apps:** a real device (on iOS measure the time to the first page: 12 s in the simulator), the real app id (not
   `dev.almushaf.app`), release build and signing.
6. **The app's visual design** ("Madinah print"; mock-ups from a design canvas): left of the log's "The reader's
   critique of 2026-12-07", 22 findings (dark / sepia theme; the text layer and live region of 2026-12-16 not heard with a real screen reader), sūrah
   header, rukūʿ margin (Needs a ruling 10), options sheet and word card, a real phone, notch insets.
7. `../mushaf`: footnotes emitted as text records; 63 footnote references unmatched.

## How to update this file

- Replace lines; don't append. Keep it under ~120 lines and 120 characters a line (table rows excepted).
- A finished milestone: a dated entry in the month's history file (`docs/history-2026-12.md`); here a State row
  changes or it goes. A decision goes to [docs/decisions.md](docs/decisions.md); an open question under Needs a
  ruling, with its pages and log entry. A settled question is deleted here, not struck through.
