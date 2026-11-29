# Status and next steps

Last updated 2026-11-29 (review: sūrahs 7-114 switch to al-Futūḥ first, its label rulings in Decisions; next: fill the labels by the engine, below). Read this first in a new session (the overview for newcomers is `README.md`), then
`docs/02-spike-reading-model.md` (the spike plan with day-by-day results) and
`docs/03-usul-sources.md` (uṣūl books).

## Where things are

Three git repos on GitHub (eahmed234): `al-mushaf` (**public**: never commit book text), `mushaf` (private), and `al-mushaf-extractions` (private: `pipeline/out/` is its own repo, because the model outputs quote the books; commit and push there after each extraction run):

- **`~/Projects/al-mushaf`** (this repo). Docs; the engine in `mushaf_data/`, checks in `checks/`,
  facts in `data/`, tests in `tests/` (Python 3.12 + PyYAML; commands in the README). The spike's
  code as reported is tagged `spike-end` (`spike/REPORT.md`).
- **`~/Projects/mushaf`**: the al-Futūḥ al-Bāhira extractor (uv). `./rebuild.sh` rebuilds all six
  volumes in about 2.5 min; outputs go to `out/vol{1..6}.jsonl` (not tracked). `docs/known-gaps.md`
  logs every fix and open gap.
- **`books/`** (gitignored): the uṣūl books as TXT + PDF, fetched by `tools/fetch_books.py` from
  `tools/books.tsv`; `books/MANIFEST.json` has URL, size, sha256. `python3 tools/book.py SLUG PAGE`
  prints a page, `-s REGEX` searches (diacritics folded), `--pdf PAGE OUT.png` renders one. TXT
  page n = PDF page n = Aljam3 page n = printed page (al-Wāfī, al-Īḍāḥ).
- **`sources/`** (gitignored): KFGQPC texts and fonts and DigitalKhatt, fetched by
  `tools/fetch_sources.py` from `tools/sources.tsv` (URL, sha256, licence); the Ḥafṣ spine is
  built from KFGQPC's official text by `tools/build_spine.py` (identical, word for word, to the
  one the spike was built on). Nothing comes from the archived `~/Projects/mushaflab`.

### The spike (passage: al-Fātiḥah + al-Baqarah 1–20)

| Module | Does |
| --- | --- |
| `rows.py` | loads al-Futūḥ rows; rebuilds "…" rows; one encoding (`text.py`); alternatives `A * B`; junction basmalah `B:2:n`; imālah dot from the green colour |
| `diff.py` | classifies a word's difference from Ḥafṣ: madd, ṣilah, imālah, idghām, hamz, sakt, final_vowel; the rest is farsh |
| `farsh.py` | 11 farsh places, 22 variants, all 220 rāwī/place pairs settled |
| `usul.py` | detectors and transforms per uṣūl category (incl. waqf categories) |
| `profile.py` | learns text wujūh per rāwī from rows; contexts (stop at ayah end, optional at pause signs); reviewed places; claims by colour; the khulf convention |
| `readings.py` | full profiles (rows + book madd tables + label features), generation, comparison, held-out test |
| `review.py`, `review_sheet.py` | extra readings and misses, as a list and as box-by-box pictures |
| `occurrences.py` | al-Budūr's per-rubʿ "الممال" lists tied to the spine; the imālah gate (al-Wāfī pp. 142–143) |
| `waqf.py`, `waqf_check.py` | Ḥamzah's and Hishām's waqf on hamz, by rule (al-Wāfī pp. 105–127); checked against al-Futūḥ vols 1–6 (93% of 871 rows) |
| `render.py`, `dot_sheet.py` | preview renderer (HarfBuzz + DigitalKhatt) with the standalone tas-hīl dot |
| `data/place_wujuh.yaml` | wujūh tied to a place, with sources (Ruways at 2:20; Ibn Dhakwān's زَادَ at 2:10) |
| `data/constraints.yaml` | taḥrīr as allowed tuples, from the books (Warsh: badal × līn, badal × dhawāt al-yāʾ); `readings` filters combinations by it |
| `data/profiles.yaml`, `book_profiles.py` | **uṣūl profiles from al-Wāfī and al-Īḍāḥ** (checked against al-Budūr, Ghayth al-Nafʿ, nQuran where they disagreed): 33 categories × 20 ruwāt, each row with page; `readings --book` uses them |

Book profiles (2026-11-24), `data/profiles.yaml`, 34 categories × 20 ruwāt (reviewed by Eisa):

| Test | rows-learned | book table |
| --- | --- | --- |
| learn 2:1–5, predict 2:6–20 | 429 / 518 (83%) | **513 / 518 (99%)** |
| learn 2:1–12, predict 2:13–20 | 255 / 287 (89%) | **285 / 287 (99%)** |
| no training, 2:1–20 | 442 / 666 (Ḥafṣ default) | **661 / 666 (99%)** |

(An earlier version of these numbers was wrong: a local variable in `full_profiles` shadowed the
`book` flag, so every run used the book table. Fixed; the table above is after the fix.)
`python3 -m checks.futuh.readings --vs-rows` now shows one disagreement with the rows: Ruways's
idghām at 2:20 (a place entry covers it). The remaining misses are 2:11 لَّهُمۡ (Hishām, al-Kisāʾī,
Ruways), 2:13 قِيلَ (farsh), and Ḥamzah's ruwāt and Idrīs at 2:8 ٱلۡأَخِرِ (naql in waqf, not
modelled). Extra readings now count a row's alternatives ("A * B * C"); what's left of them is mostly
Qālūn's ṣilah/munfaṣil combinations (constraints) and one waqf form each for Ḥamzah and Hishām at
2:13 ٱلسُّفَهَآءُۗ.

Earlier numbers: **655 / 676** row/rāwī pairs of 2:1–20 reproduced; held-out **83%** (learn 2:1–5,
predict 2:6–20) and **89%** (learn 2:1–12, predict 2:13–20); 0 conflicts with the book's madd
tables; review list empty.

### Decisions (Eisa; Eisa and Yusuf decide jointly)

- The book's standalone tas-hīl dot is stored as tatweel + U+06EC. The preview draws it centred
  between its neighbours' ink, 80 font units each side, dot at 85%, and the hamza's vowel above it.
- A bare "خلف" in al-Futūḥ is Khalaf ʿan Ḥamzah.
- 2:8:11 بِمُؤۡمِنِين has no final fatḥah in the print (it is a pausal form where the quote stops).
- "الجميع عدا من سيأتي" and "الجميع عدا أصحاب X" still cover a rāwī whom another row names for
  one wajh, for his other wajh (Qālūn's iskān at 2:3, 2:18). Applied only with khulf evidence.
- Ruways: no idghām kabīr, except a khulf at the places al-Īḍāḥ lists (2:20 here).
- Where ṭuruq or commentators differ (ikhtilāf), the wajh is an app option with the book's
  preferred reading as default (first case: Idrīs's sakt). A kubrā version comes later.
- al-Futūḥ prints the sakt form of ٱلۡأٓخِرِ as ٱلۡأَخِرِ (a print convention); row 10 at 2:11 has a
  print error (a carried-over shadda), corrected in `data/corrections/futuh_print_errors.yaml`.
- Data layer (docs/05): subagents on the plan for now (no API billing); pilot bar 98%; farsh from
  al-Budūr first, al-Wāfī / al-Īḍāḥ second; this repo stands alone (no mushaflab dependency).
- Glyph 135 is the tas-hīl dot; glyph 383 is lām-alif with maddah; #76923c is the imālah green.
- Madd lengths are three: qaṣr 1, tawassuṭ 2, ṭūl 3 alifs (al-Shāṭibī's way, al-Budūr p. 18); the
  four-degree way and its fractions wait for the kubrā version (2026-11-25).
- The Shāṭibiyyah's and the Durrah's uṣūl are one set of rules (2026-11-26): `data/categories.yaml`
  (36 categories), `data/usul/` one table per category for all twenty in one vocabulary. Unstated
  reads as Ḥafṣ (a Durrah rāwī: as his aṣl). Where a fresh reading disagreed with the reviewed
  profile, the reviewed wujūh stand (al-Futūḥ and al-Budūr sided with them each time), recorded
  under `disagreements`. Idghām ṣaghīr and the yāʾāt are per word; مالك / الصراط are farsh.
- Extraction conventions from the pilot review (2026-11-25, `pipeline/PILOT.md`): general rules
  and words elsewhere are rows; references and "leaving a rule" take the rule's category (mafṣūl
  khāṣ = sakt_al, mafṣūl ʿām = sakt_mafsul); at a stop on fatḥ tanwīn the stop is on the alif.
- **al-Futūḥ first for sūrahs 7-114 (Eisa, 2026-11-28).** The three-book batches cost too much
  (~2.4M Sonnet tokens for 4-6; ~15M at that rate for the rest). al-Futūḥ is a jamʿ cheatsheet: its
  unnamed readers follow from the uṣūl. So farsh for 7-114 comes from al-Futūḥ's rows and footnotes
  (already extracted, no model tokens), labels are filled by the engine's uṣūl, farsh text is what
  al-Futūḥ prints, and the books are searched only where it disagrees. **Where al-Futūḥ and al-Wāfī
  disagree, al-Wāfī wins** (e.g. 6:33 يحزن).
- **al-Futūḥ's labels (Eisa, 2026-11-29**; examples with crops: build/futuh_examples/index.html, rebuilt
  from the crops' ids in that file if build/ is cleared):
  1. "X واندرج من اندرج: …" = X and every rāwī whose own wujūh (uṣūl + farsh) give the row's text and
     its stated features. A rāwī with several wujūh is in every row one of them matches: at 2:29
     (v1 pp68-69) al-Dūrī ʿan Abī ʿAmr is in row 1 (البصريان, qaṣr) and row 2 (tawassuṭ), with Hishām,
     Ibn Dhakwān, Shuʿbah, Ḥafṣ.
  2. A rāwī the box doesn't list goes into the row his uṣūl + farsh reproduce (5:5 وَهُوَ, v1 p540:
     Ibn ʿĀmir, ʿĀṣim, Yaʿqūb, Isḥāq → Ibn Kathīr's row). No row matches → his reading from his uṣūl, "no row".
  3. "الجميع عدا من سيأتي" (row 1 of its piece in 3,921 / 3,945; the rest are numbering slips) leaves
     out the later rows' readers only for the wajh those rows give: at 37:157 (v5 p120) Qālūn's iskān
     wajh is in row 1, his ṣilah in rows 2-3.
  4. صحاب / صحبة: the 37:155 footnote (v5 p120) glosses صحاب as "حفص والأصحاب" (al-ʿĀshir included),
     against the symbols table (v1 p42: حمزة والكسائي وحفص). Eisa: decide **per word from the
     footnote** (44 rows); where no footnote names who, the Durrah three stay possible (reported, not guessed).

### What the spike has shown so far (Q1–Q5)

- Q1/Q2: farsh plus rule-based uṣūl express nearly every row; the rules compose (ṣilah + munfaṣil,
  naql + badal, ṣilah undoing idghām into mīm).
- Q3: constraints are simple allowed tuples, but al-Futūḥ's boxes aren't exhaustive, so the tuples
  must come from a taḥrīr source (al-Budūr states them in prose).
- Q4: waqf is an input (stop at ayah end; optional at pause signs); waqf has its own hamz categories.
- Q5: a reading is text plus features (madd lengths, sakt, imālah against taqlīl, ishmām of the
  ṣād…), because the text can't show them.
- Profiles learned from rows don't generalise to unseen categories; profiles read from the books'
  uṣūl chapters do (98% of 2:1–20 with no training rows), and agree with every row-learned
  profile in the passage except Idrīs's sakt.

## Where we are (2026-11-27, to resume)

- **Spike** closed (`spike/REPORT.md`, tag `spike-end`). **Milestone 0** (package, tests) and
  **milestone 1** (extraction pipeline, model pilot: Sonnet 5.5 subagents, `pipeline/PILOT.md`) done.
- **Milestone 2, farsh of al-Baqarah** (in progress): al-Budūr pp. 16-58 extracted; `data/farsh/002.yaml`
  has 147 places (3 flagged). Checked against KFGQPC (`python3 -m checks.farsh --report`): 304 pairs
  agree, 72 words disagree (mostly farsh al-Budūr states once and doesn't repeat, and hamz farsh the
  differ calls uṣūl). The al-Futūḥ farsh check is too noisy until it compares full engine readings.
- **Uṣūl** (Eisa: al-Budūr is "one and done", so aṣl vs farsh comes from al-Wāfī / al-Īḍāḥ): both
  uṣūl sections read (1,187 rules), unified into **`data/usul/`**: 36 categories (`data/categories.yaml`),
  one table each for all twenty ruwāt in one vocabulary; unstated = as Ḥafṣ (Durrah: as its aṣl);
  reviewed profile wujūh kept where a fresh reading disagreed (recorded under `disagreements`).
  Through the engine: al-Futūḥ 674/676 in the kubrā edition, 666 in the sughrā (Idrīs's sakt), KFGQPC 2,047/2,056 (tests). al-Budūr's statements in
  al-Baqarah agree on 1,216/1,356 (`python3 -m pipeline.crosscheck_budur`, build/crosscheck_budur.md).
- **Uṣūl review done (2026-11-26)**: the 200 `open` lines were mostly notes; `pipeline/open_sort.yaml`
  sorted them (3 policies, 15 questions, 34 page gaps re-read and applied by `pipeline.unify_gaps`),
  and Eisa's answers are applied by `pipeline.unify_answers` (rulings in open_sort.yaml `answers`).
  data/usul now has `notes`, `options` (ahl al-adāʾ views, off), `kubra` (other ṭuruq), and no open
  questions. Regenerate: `unify_gaps`, `unify_answers`, then `unify_merge`. Sheet:
  `PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python -m pipeline.unified_sheet` → build/unified_review.html.
  Eisa may bring a backup source for Ḥamzah's waqf. Warsh's hamzatayn keeps tashīl first
  (Eisa), against al-Wāfī's verse order (`order_exception` in hamzatayn).

- **Editions and options (2026-11-26)**: `usul_tables.profiles(edition, options)`: the sughrā (default)
  leaves out the `kubra` entries, the kubrā adds them; `options` are switched on by id
  (`usul_tables.extras()` lists them). Entries with `adds` reach the engine (Idrīs's sakt); the others
  (basmalah, badal at one word, Ḥamzah's rasm waqf, the yāʾāt, three ḥarakāt) are recorded and
  reported `modelled: False` until the engine has those categories (milestone 8).

- **Aṣl or farsh in al-Baqarah (2026-11-27)**: each of the 147 places in data/farsh/002.yaml has a
  `class` (`pipeline/farsh_class.py`, run by `pipeline.farsh`): 21 `rule` (an uṣūl table gives it:
  the hāʾ of عليهم, hāʾ al-sakt, hāʾ al-taʾnīth at a stop, the yāʾāt, لئلا; each names its table
  case) and 126 `farsh` (the farsh chapters of al-Wāfī pp. 199-231 / al-Īḍāḥ pp. 187-222, with pages;
  12 pinned by hand, the rest found next to a stated reading, so evidence to read, not proof).
  The al-Budūr crosscheck now picks the table case from the word (imālah after a rāʾ, al-Wāfī
  p. 150's faʿlā words, the alif before a sākin in waṣl; the sākin hamzah's place; the second
  hamzah's vowel) and leaves out rows that point at another word: 1,271 agree, 52 differ (was
  1,227 / 129). It found two table gaps, fixed from the page (`pipeline.unify_gaps`): Warsh's
  khulf taqlīl on the faʿlā words (wafi 150), and the alif dropped before a sākin in waṣl with
  al-Sūsī's khulf on the rāʾ (wafi 155-156), a new case pair in the imālah table.

- **al-Fātiḥah's farsh and the word chapters (2026-11-27)**: data/farsh/001.yaml has مالك and الصراط /
  صراط (al-Budūr p. 15, the rows of the instructions' worked example, validated; `extracted`, not
  yet reviewed), classed farsh with wafi 50-51 / idah 52-54; عليهم is the rule. A place whose rows
  name different words is now split per word (Khallād's ishmām is in the first الصراط only): this
  also split 2:184 (فدية طعام / مسكين, no longer flagged) and 2:197 (جدال, now flagged: al-Budūr
  leaves Ibn Kathīr, Abū ʿAmr and Yaʿqūb unstated there). Against KFGQPC the farsh agrees (its
  other differences are the basmalah's numbering); against al-Futūḥ only الصراط's ishmām and
  Ruways at 1:7:1 differ, both as al-Budūr states. The yāʾāt and idghām ṣaghīr tables' listed
  words are anchored to Ḥafṣ places (`pipeline/anchor.py`, run by unify_merge): 96 of 121 entries
  fully, the rest keep their `unanchored` forms.

- **al-Baqarah's farsh against KFGQPC, done (2026-11-27)**: 418 (word, rāwī) pairs agree (was 304),
  nothing unexplained. The disagreements were (a) farsh al-Budūr states once that the books give for
  every occurrence (وهو/فهو/وهي wafi 201, يأمركم wafi 203, خطوات wafi 213, النبيء wafi 204, صراط
  wafi 50-51): entries now carry `recurs` (forms, page) and the checker expands them; (b) أنا at 2:258
  filed as uṣūl, now farsh (wafi 222); (c) the checker dropping a farsh word's difference that looks
  like hamz or a last vowel. The 28 words left are read and explained in `checks.farsh.KNOWN`
  (uṣūl the diff doesn't know, KFGQPC conventions, stops, Qālūn's khulf, two-word places), listed
  apart in build/farsh_check_002.md. No farsh word needed a second reading. (Against al-Futūḥ the
  farsh check is still noisy: 655 agree; it needs full engine readings.)

- **al-Fātiḥah reviewed (2026-11-27)**: the p. 15 rows are gold (pipeline/gold/budur/p015.json), all
  places `checked`. Khallād at the first الصراط has both wujūh, ishmām and the pure ṣād (wafi 51 n. 1;
  dabba 162; buhur 48), with a taḥrīr against his sakt on al- (constraint khallad_sirat_sakt_al,
  candidate, not enforced: no farsh choice in the engine yet). Each place's Ḥafṣ option is marked
  `base` (Eisa: the pure ṣād is the aṣl, the other readings are the farsh).

- **Milestone 3, the spine (2026-11-27)**: `data/spine/slots.yaml` holds the whole words a qirāʾah adds
  or drops, found by aligning KFGQPC's seven other riwāyāt with the Ḥafṣ spine over the whole Qurʾān,
  readers for all twenty from the books: من added at 9:100 (Ibn Kathīr, budur 139), أو empty at
  40:26 (Nāfiʿ, Abū Jaʿfar, Abū ʿAmr, Ibn Kathīr, Ibn ʿĀmir: budur 279), هو empty at 57:24 (Nāfiʿ,
  Abū Jaʿfar, Ibn ʿĀmir: wafi 368, budur 315). `spine.slots()` / `spine.projection(rāwī)`; Ḥafṣ's
  projection is his words. `python3 -m checks.spine`: KFGQPC's eight align with their projections
  with 0 gaps; KFGQPC writing one rasm in more or fewer tokens (أَوَ لَمۡ, مَا لِے, وَأَن لَّوِ,
  أَلَّن) is not a gap; without the slot data exactly the three places come back. Al-Fātiḥah's
  basmalah missing from four files is their count (milestone 7). Ibn ʿĀmir, the Kūfīs and the
  Durrah have no KFGQPC text: their slot differences come with the farsh (milestone 4).

- **Milestone 4 started (2026-11-27): Āl ʿImrān.** al-Budūr pp. 58-75, three Sonnet readers (604
  rows, 0 rejected) → data/farsh/003.yaml, 98 places, none flagged. New in pipeline.farsh: a place
  may have more than one *aspect* (أني: the hamzah, then the yāʾ; تحسبن: tāʾ/yāʾ, then the sīn), each
  rāwī once per aspect; a later aspect restating the base for some ruwāt is `base`. Classing
  (pipeline.farsh_class) now also: anchored yāʾāt / idghām ṣaghīr words when the readings speak of
  them, hāʾ al-taʾnīth stops, earlier entries that `recurs`, and earlier farsh chapters that give
  the word "حيث وقع": 81 farsh, 8 rule, 9 unclear (تفرقوا, تمنون: al-Bazzī's tāʾāt; مؤجلا: hamz_mufrad;
  رءوف, تقاة, يحكم, تحسبوه, ينزل, نعمت: spelling or a list the search misses), for review.
  checks.farsh now runs on any sūrah (the rāwī's spine projection) and explains by pattern:
  hamzatayn, Abū ʿAmr's mīm, Warsh's naql, al-Sūsī's idghām, opening letters, a mark KFGQPC leaves
  out, stops, places of several words. Āl ʿImrān: 307 agree, 0 unexplained (al-Baqarah 418, 0).
  New recurring farsh: بيوت (wafi 218), ها أنتم (wafi 235), النبوة (wafi 204).
  Cost: ~160k tokens a reader for six pages (~27k a page).

- **Farsh from al-Wāfī / al-Īḍāḥ, pilot (2026-11-27, Eisa: shorter and more targeted)**: instructions
  `pipeline/prompt_farsh.md` (no word lists; each row names its sūrah, āyah when al-Īḍāḥ gives it,
  the `word` the reading is about and its context), `pipeline/farsh_books.py` (validate; anchor rows
  to places by the word run; combine the 14 with the Durrah 6, an unnamed Durrah rāwī as his aṣl per
  idah 226). Āl ʿImrān, al-Wāfī pp. 231-242 + al-Īḍāḥ pp. 223-230: ~215k tokens (~10-12k a page, vs
  ~27k a page and ~480k for al-Budūr). data/farsh_books/003.yaml: 67 places. Against the al-Budūr
  table 450 (place, rāwī) pairs agree; against KFGQPC 175 agree, 66 missing and none contradicted —
  the missing are mostly farsh the books give once in al-Baqarah's chapter (not extracted in the
  pilot: بيوت، هو، النبيء، صراط، يحسب، يأمركم…), the yāʾāt (uṣūl tables), and two to check (قرح 3:140:7
  for Shuʿbah, متم 3:158 for Qālūn). Open: Abū Jaʿfar at ها أنتم (Qālūn and Warsh differ).

- **Farsh from the books, switched (2026-11-27, Eisa)**: al-Fātiḥah (wafi 50-52, idah 52-55) and
  al-Baqarah (wafi 199-230, idah 187-222) extracted by four Sonnet readers (~550k tokens; 0 rows
  rejected). `pipeline.farsh_books combine N` reads every extracted page: the sūrah's own rows plus
  any chapter's "حيث وقع" rows at its words, kept to the book's own conditions (a prefix: هو after و
  ف ل, wafi 201; the next word's hamzah: أنا, wafi 222), and overridden only for the readers a
  sūrah's own rows name about the same thing. A word must match the book exactly (allowing prefixes
  and a pronoun suffix) for a row of many places; the reading's own word ranks a run before its
  neighbours. Against KFGQPC (`checks.farsh --books`): al-Fātiḥah 8/0/0; al-Baqarah 370 agree, 41
  missing, 7 contradicted; Āl ʿImrān 230 agree, 30 missing, 0 contradicted (al-Budūr tables: 418 and
  307, 0/0). Missing: mostly the yāʾāt (uṣūl tables) and a few words (يقبل، ميكائيل، البر، تقولون 2:140;
  وضعت، ويعلمه، لتحسبوه، قرح 3:140, متم 3:158 for Qālūn, تكتمونه). `compare N` sets the two tables side by side.

- **Sources used up for 1-3, and a first API (2026-11-27, docs/06)**: al-Ḍabbāʿ read (pp. 153-296,
  225 taḥrīr statements, `pipeline/tahrir.py` → data/tahrir/dabba.yaml; al-Budūr's 69 per place in
  data/tahrir/budur.yaml); the al-Budūr uṣūl crosscheck now runs through Āl ʿImrān (1,659 agree, 64
  differ) and found Hishām's maḍmūmah (wafi 90-91) and the ويولج النهار entry (wafi 152), fixed.
  `naql_word` linked to the naql table (al-Futūḥ book-only 661 → 664/666). `mushaf_data/api.py`
  (read / choices / count / who / explain): KFGQPC's eight, sūrahs 1-3, 99.1% of words, 625 farsh
  words with no text. The storage gaps it found, in docs/06: farsh options have no text; one table
  case per engine category; listed words not anchored; al-Budūr `recurs` as forms.

- **An independent check for the twelve (2026-11-27)**: `python3 -m checks.futuh.farsh_text` compares
  the written farsh text (pipeline.farsh_text, 252 words so far) with every form al-Futūḥ gives each
  rāwī there (elided rows rebuilt, uṣūl folded by mushaf_data.diff). al-Futūḥ isn't al-Qāḍī, so it
  catches what al-Budūr agreeing with al-Wāfī / al-Īḍāḥ can't. All twenty: 3,911 agree, 176 differ,
  19 extra, 898 no row (labels like "واندرج من اندرج" / "أصحاب القصر" it can't resolve). The twelve:
  2,272 / 143 / 10 / 568. What the differences are:
  - Table gap: تقولون 2:140 for Qālūn, Ibn Kathīr and Shuʿbah (al-Futūḥ and KFGQPC agree).
  - For the print: كلمات 2:37 for Ibn Kathīr (al-Futūḥ's extraction has an open fatḥatan), نغفر 2:58
    for Abū Jaʿfar and Qālūn; ها أنتم 3:66 / 3:119 (already open).
  - Noise to fold: Abū ʿAmr's kasr of the mīm, al-Sūsī's idghām, Warsh's naql, Ḥamzah's waqf,
    Yaʿqūb's hāʾ al-sakt, وَوَصَّىٰ's imālah spelling, al-Futūḥ anchoring slips (2:284:25, 3:181:16).

- **The Durrah fill fixed (2026-11-27)**: in pipeline.farsh_books an unnamed Durrah rāwī reads as his
  aṣl (idah 226), and any unnamed rāwī as Ḥafṣ, only where no entry at the slot names him about the same
  thing (a key whose slots differ is split). A Durrah rāwī whose reading a listed data/usul entry gives
  reads as Ḥafṣ there, marked `usul` (Abū Jaʿfar's النبيء family, idah 115). A row an uṣūl case cites by
  page and word takes no farsh entry (عليهم/إليهم/لديهم, wafi 51: ha_mim_jam). Anchoring: idah 191's يرجع
  reaches Ḥafṣ's passive ترجع/ترجعون (`FORMS`); idah 192's "بعد الواو والفاء واللام" is a prefix
  condition; a row of many places no longer takes a word with an alif its own word lacks (يحسب ≠
  يحاسبكم 2:284, مت ≠ مات 3:144, the sakt row ≠ الماء 2:74; wafi 204 names أنبياء). Writer rule: a word
  before ٱ is written as read in waṣl (وَلَٰكِنِ 2:102); cases split on it and validate flags a sukūn.
  88 cases written: 71 carried over unchanged, 17 re-written (Sonnet). checks.futuh.farsh_text on the shared pairs:
  26 differ → agree, 4 no_text → agree, none worse (now all twenty 2,583 agree / 44 differ / 9 extra /
  632 no row / 32 no text; the twelve 1,525 / 20 / 2 / 406 / 27; the ha_mim_jam words left the
  check). checks.farsh --books: 8, 368 (two false agreements and four masked pairs at 2:284:15 gone), 230;
  0, 7, 0 contradicted. Open for the print: Nāfiʿ's hamzah in النبيء is written two ways by the
  writers (KFGQPC's Qālūn has its own encoding), النبيين left null.

- **Farsh text for 1-3 written (2026-11-27)**: all 279 cases (four Sonnet writers for the last 191),
  validate clean, 26 groups left null (ishmām, ikhtilās, tas-hīl, hamz the book doesn't spell);
  `data/farsh_text/` built, so the API reads it. KFGQPC word check (`checks.api`): words with no text
  625 → 39; 76,207 / 76,961 agree (99.0%); of the 586 newly compared words 554 agree.
  `checks.futuh.farsh_text`, 387 words: 5,881 pairs agree, 221 differ, 1,534 no row. The real
  differences, for the next fix:
  - **Table, the Durrah ruwāt again** (al-Futūḥ disagrees, no KFGQPC to break the tie; read al-Īḍāḥ):
    يعملون k072 (Isḥāq/Idrīs against Abū Jaʿfar/Rawḥ, reversed), يخافا k119 (same pattern), يطهرن k118
    (Khalaf al-ʿĀshir), خطوات k109, ونكفر k157 (rafʿ/jazm: the second aspect not filled for those the
    first names), جزءا k148 and وكأين k238 (Abū Jaʿfar), ترجع k111.
  - **Table, recurring farsh not reaching sūrah 3**: يحسب's kasr of the sīn (k257, k273, k274), بيوت
    (k208, k245); gaps: تقولون 2:140 (k069), تكتمونه 3:187 (k272), يحسبن 3:180 for Ḥamzah (k264).
  - **Table, anchoring**: rows reach words they aren't about (كل ← الأكل, مني ← الأماني, لما ← the
    opening letters; writers put everyone in the base group, so the text is right but the entries
    are wrong); البر 2:177 (k086/k088: the two occurrences' readings swapped?); يبسط k127.
  - **Writer**: a vowel the book doesn't state was supplied (منزلين k233, ينصركم 3:160:2 k250, the
    swap قاتلوا/قتلوا k275-276, فناداه's alif k199).
  - **Not for the print after all**: كلمات 2:37 — al-Futūḥ's extraction writes the rafʿ tanwīn of
    رفث / فسوق / جدال with the same mark (U+065E), an extractor glyph mapping. نغفر 2:58 still open.
  - Noise to fold in the check: al-Sūsī's idghām, Abū ʿAmr's mīm, yāʾ al-iḍāfah, Ḥamzah's waqf,
    al-Kisāʾī's hāʾ al-taʾnīth at a stop, Yaʿqūb's hāʾ al-sakt and hāʾ of the pronoun, وصّى's alif.

- **Farsh table fixed from the al-Futūḥ check (2026-11-28)**: pipeline.farsh_books, each change read on
  the book's page. Anchoring: a "here" row may write the variant's mudāriʿ letter (`_mud`: تعملون
  2:144 idah 200-201, تخافا 2:229 idah 215, يكتمونه 3:187 wafi 241, نعلمه 3:48 idah 221); the āyah
  narrows the row's word, not its neighbours (بما يعملون قل 2:96, idah 197), and never a row "wherever
  it occurs" (خطوات 2:208, idah 210); a "many places" row whose word has a hamzah takes only words with
  one (الأكل ≠ كل, أكلها ≠ كله, الأماني ≠ مني; النبيء's wafi 204 exempt), and one with the article
  also reaches the word without it (البيوت → بيوتكم 3:49, 3:154); يحسب's kasr in every mudāriʿ form
  (`FORMS`, wafi 227-228 "كيف أتى", idah 219-220: 3:78, 3:169, 3:188 ×2); the sakt row of الم
  (idah 188) is uṣūl and left the farsh (it had reached 44 لم/لما words). `PINS`, placed from the
  quote: wafi 211 أم يقولون → 2:140 (it had taken 2:79), wafi 216 ليس البر → 2:177:2, wafi 240 ولا
  يحسبن → 3:178 and 3:180 ("فيهما"). A reading naming the next word (idah 207 "ونصب البر") or
  swapping two (wafi 242 "بتقديم قتلوا وتأخير قاتلوا") speaks of both places. `EXTRA`: Abū Jaʿfar's
  وكأين "قرأها كابن كثير" (idah 112, uṣūl chapter). Merged options keep their khulf (يبسط, wafi 220:
  Ibn Dhakwān, Khallād). The aṣl fill gives one option per thing the entries speak of (ونكفر 2:271:
  nūn and jazm; هزوا: iskān and hamz), and topics match with or without a final ة (الغيب / الغيبة).
  The table: 104 slots changed; 250 cases (the stray كل/لم/مني entries are gone), 225 carried over,
  25 re-written (three Sonnet writers), validate clean, 24 groups null. Writer fixes by hand:
  منزلين 3:124 (مُنَزَّلِينَ: the zāy keeps its fatḥah), ينصركم 3:160 (sākin after إن: all as Ḥafṣ),
  فناداه 3:39 (فَنَادَىٰهُ, the spine's spelling of نادى + pronoun, 7:22, 19:24), أمانيهم 2:111 (idah
  197: the hāʾ kasr), هزوا 2:231 (Ḥamzah hamzes in waṣl, wafi 204-205: هُزۡءٗا; the 2:67 text was
  wrong the same way), وكائن (the kāf's fatḥah). The check folds KFGQPC's ṣād with a small sīn as sīn.
  Results: `checks.futuh.farsh_text` on the 6,220 pairs both runs have: agree 4,581 → 4,675, differ
  212 → 121 (93 differ → agree, 3 no_text → agree, 2 agree → differ, below); all now 4,726 agree /
  121 differ / 1,340 no row / 78 no text of 6,280 (1,520 pairs of the stray entries left, nearly
  all agree). KFGQPC (`checks.api`): 76,226 / 76,968 agree (99.0%), unknown 39 → 32. `checks.farsh
  --books`: 8 / 382 / 257 agree (was 8 / 368 / 230), 0 table only. 92 tests pass.
  **Left, with the book's reason (for Eisa):**
  - يطهرن 2:222, Isḥāq / Idrīs: al-Īḍāḥ says nothing (p. 215 goes from 2:219 to 2:229), so Khalaf
    reads as his aṣl Ḥamzah (يطّهّرن, idah 226); al-Futūḥ prints Ḥafṣ's. A qirāʾāt question.
  - ترجع 2:210: idah 191 names this very place for Yaʿqūb (active) and wafi 219 gives Ibn ʿĀmir,
    Ḥamzah, al-Kisāʾī the same; al-Futūḥ prints the passive for al-Kisāʾī's two, Yaʿqūb's two and
    Isḥāq but not Idrīs, so its rows look split. Its footnote "من تفردات يعقوب" is about every يرجع.
  - خطوات 2:208, Khalaf ʿan Ḥamzah: wafi 213 (and the Shāṭibiyyah verse quoted at idah 210) give
    Ḥamzah the iskān; al-Futūḥ prints the ḍamm for Khalaf only.
  - جزءا 2:260 (Abū Jaʿfar's جزًّا) is uṣūl: data/usul hamz_mufrad, idah 110; the farsh text is the
    base word. وكأين's tas-hīl likewise (idah 112).
  - 3:195 وقاتلوا وقتلوا: al-Futūḥ prints Abū l-Ḥārith and Isḥāq the other way round from al-Dūrī ʿan
    al-Kisāʾī and Idrīs; wafi 242 names Ḥamzah and al-Kisāʾī together.
  - ~~Still ambiguous: يقبل منها (wafi 202), فأمتعه (wafi 211), كن فيكون (wafi 208), وضعت (wafi 232),
    أن الله يبشرك (wafi 233); asl_differs at 3:66 / 3:119 for Abū Jaʿfar.~~ Pinned 2026-11-28 (below).
- **al-Futūḥ coverage: inferred agreement (2026-11-28)**. 1,202 of the 1,340 no-row pairs were jamʿ
  labels that don't name everyone ("قالون واندرج من اندرج: بالتوسط", "أصحاب التوسط"): the extractor
  gives them who surely reads (ruwat_min) and who may (ruwat_max), and the check used only the sure.
  `checks.futuh.farsh_text` now adds `agree_inferred` / `differ_inferred`: no row surely names him,
  and every row that may name him prints / doesn't print his text. Not where a row that may hold
  anyone quotes the word (resolved to nobody, or a label head with a name the extractor couldn't
  read: 2:184 "أبو عمر" made it call the row Qālūn's alone). Weaker than agree: al-Futūḥ's boxes
  don't always list all 20 (2:117: Ibn ʿĀmir's فيكونَ isn't in that box). Now 4,726 agree / 981
  agree_inferred / 121 differ / 16 differ_inferred / 343 no row of 6,280. The 16: يتسنه 2:259 (the
  row's waqf hāʾ), وصى 2:132 and يميز 3:179 (the extraction cut the word), فيكون 2:117 and فهو 2:271
  (box membership).

- **The extractor's labels (2026-11-28, ../mushaf futuh/readers.py, readers.yaml, madd.py)**. Vol 1:
  resolved 7,780 → 7,855, partial 941 → 945, contextual 79 → 13, unresolved 23 → 10 (whole book: 89.0%
  resolved, 10.8% partial). What was done, and what the book does and doesn't say (details in
  ../mushaf docs/known-gaps.md):
  - **"X واندرج من اندرج" has no definition in the book**. It isn't in the terms table (v1 p11), the
    method pages (v1 pp12-18), the symbols table (v1 p42) or any footnote. Its usage is "X and whoever
    else reads so", not "whoever was folded in with X before". At 2:29 (v1 p68) "قالون واندرج من اندرج:
    بالتوسط" must hold Ibn ʿĀmir and ʿĀṣim, who are in no other row and were never folded in with
    Qālūn. So folds aren't tracked. Each such row's "may" set is now the readers of the madd wajh its
    description states ("بالتوسط", "بالقصر، والإسكان"), from the tables of v1 pp52-53 (433 of 614
    rows); only X is sure. They are not filled by elimination, because the book sometimes leaves a
    reader out of his row:
    - 5:5 (v1 p540): "ابن كثير: بضم هاء (وَهُوَ)" names Ibn Kathīr alone, and Ibn ʿĀmir, ʿĀṣim, Yaʿqūb
      and Isḥāq are in no row.
    - 5:29 (v1 p562): Ḥafṣ, the same way.
  - **Madd groups** (أصحاب القصر/التوسط/الإشباع) are filled by elimination only against the rows that
    quote the same words (2:5, v1 p53, was blocked by the next piece's row); such members are in
    `readers_parse.by_elimination`. madd.py fixes:
    - U+0652 is KFGQPC's silent-letter sign, not a sukūn (ءَامَنُوٓاْ أَشَدُّ is a separated madd).
    - يا / ها before a hamzah (يَٰٓأَيُّهَا، هَٰٓؤُلَآءِ) is separated. The book prints أصحاب القصر there
      (v1 pp63, 123, 155, 339, 468, 544), and a connected madd has no qaṣr (p53).
  - **A label head with an unread word is never "resolved"** (`readers_parse.unparsed`, `ruwat_max`
    widened). These were wrongly resolved before:
    - 2:184 أبو عمر.
    - "الجميع عدا ورشاً / أبا عمرو / أبو جعر / ورشاً وحمزة", read as all 20.
    - "ويعقوب وصلاً ووقفاً", which dropped Yaʿqūb.
    - "من له وجه البسملة".
  - **New in readers.yaml:** typos (أبو عمر، أبيوعمرو، حلف حمزة، قالو، حمزةواندرج، واْ، الجيمع، واندراج
    …); وصلاً; wajh qualifiers ("عدا وجهاً لورش": Warsh becomes possible, `excluded_maybe`).
  - **"صحاب" isn't a typo for أصحاب.** It is the Shāṭibiyyah symbol, defined on v1 p42 (رموز الاجتماع:
    حمزة والكسائي وحفص), as is صحبة (with Shuʿbah). They name the seven only, so the Durrah three stay
    possible.
  - **Boxes that leave readers out:** 11 in vol 1. Each one's reading is written down from the box's
    footnote in known-gaps (e.g. 3:166 v1 p382: Ibn ʿĀmir, ʿĀṣim, al-Kisāʾī and Khalaf have no row,
    and read as row 5). There is no book rule, so no code. 78 such boxes book-wide; 1,349 boxes have
    a reader that is only possibly placed.
  - **al-mushaf:** `checks.futuh.rows` keeps `readers_parse`. `farsh_text` skips the words of a row
    with unread names, and doesn't count an `excluded_maybe` reader as sure.
  - **`checks.futuh.farsh_text`**, before → after:

    | | agree | agree_inferred | differ | differ_inferred | no_row |
    | --- | --- | --- | --- | --- | --- |
    | before | 4,726 | 981 | 121 | 16 | 343 |
    | after | 4,858 | 873 | 121 | 16 | 321 |

    (6,280 pairs.) Pair by pair against the old extractor output and the old check, nothing
    moved into differ, differ_inferred or extra:
    - 114 agree_inferred → agree.
    - 16 no_row → agree, among them 2:184 فَهۡوَ for Abū ʿAmr and Abū Jaʿfar: the أبو عمر row had
      been skipped as unread.
    - 15 no_row → agree_inferred.
    - 2 extra → agree (2:149).
    - 9 agree_inferred → no_row: 3:36, 3:151. The من اندرج row there may now hold only qaṣr
      readers, and the box leaves Ḥafṣ, Shuʿbah and Khalaf al-ʿĀshir out, so the old inference had
      come from a bound of "anyone".
  - **`checks.futuh.readings` (tests.test_futuh):**
    - Every row of 1:1–2:20: 669 / 679 row/rāwī pairs (was 666 / 676).
    - From the books alone: 656 / 669 (was 653 / 666).
    - Kubrā: 677 / 679 (was 674 / 676).
    The three new sure pairs all reproduce, and `--vs-rows` is unchanged.
  - **Open:**
    - Madd-group elimination still assumes the box lists everyone who reads those words (the
      5:5 kind of omission would mislead it).
    - `farsh_text` takes `ruwat_max` of a "الجميع عدا من سيأتي" row as sure, which is the same
      assumption.
    - v1-p162 (2:165) is anchored to 3:179.

- **Per-word table cases, anchored lists, `recurs` slots, pinned rows (2026-11-28, docs/06 §3 items
  2-4).** Before → after: `checks.api` (KFGQPC) 76,226 / 76,968 → **76,251 / 76,970 (99.1%)**, unknown
  32 → 30; scored with the check's new fold for both, 76,109 → 76,251 and no word agree → differ.
  `checks.farsh --books` 8 / 382 / 257 → 8 / 386 / 258 (kfgqpc-only 28 → 24, 11 → 10).
  `pipeline.crosscheck_budur` 1,693 / 64 → 1,700 / 57. al-Futūḥ uṣūl (`checks.futuh.readings`)
  unchanged: 679 pairs, 18 not reproduced; from the books alone 656 / 669. `checks.futuh.farsh_text`
  (pairs 6,280 → 6,340): agree 4,858 → 4,888, agree_inferred 873 → 891, differ 121 → 122, no_row
  321 → 334, no_text 78 → 76. Tests: tests/test_cases.py (new) and test_farsh's Anchors / RecursSlots,
  each with a planted error; `python3 -m unittest`: 120 tests pass.
  - **The case from the word** (`mushaf_data/cases.py`, moved from the crosscheck, which imports it):
    `case_for` gives hamzatayn maftūḥah / maksūrah / maḍmūmah, the sākin hamzah as fāʾ / ʿayn / lām,
    imālah after a rāʾ, on wafi 150's faʿlā words, and before a sākin in waṣl (wafi 155-156).
    `refine` moves each detected occurrence to its case's engine category (`SUBCATS`:
    `hamzatayn_madmumah`, `ibdal_sakin_ayn`, `imala_alif_tanith`, `imala_wasl_sakin`…; `o.base` keeps
    the transform). A sub-category with the same wujūh as its category is one choice with it (as
    silah_mim with silah_mim_hamza); a constraint written for the category binds it
    (`constraints.as_base`: Warsh's badal × dhawāt al-yāʾ on the faʿlā words, as before), except the
    waṣl-before-a-sākin cases. Hishām at 3:15 أَؤُنَبِّئُكُم now reads the maḍmūmah's taḥqīq with
    idkhāl or taḥqīq (wafi 90-91); the detector didn't see a second hamzah on ؤ/ئ/ء before.
    Faults found and fixed on the way: the first hamzah taken for the sākin one (أَنۢبِئۡهُم: fāʾ),
    the bāʾ of بِئۡسَ stripped as a preposition, a hamzah on an alif dropped by the skeleton (نَشَأۡ,
    أَدۡنَىٰ taken for الدنيا), استسقى taken for سقيا, العليا matching عَلَىٰ, the faʿlā words written
    with an alif not detected (ٱلدُّنۡيَا), and the imālah exceptions (إلى، على… wafi 142-143) applied
    only inside 1:1-2:20 (`generate.book_gate` read the spike's passage). KFGQPC's al-Dūrī and
    al-Sūsī mark taqlīl with U+06ED (مُوسۭيٰ); checks.kfgqpc now folds it, which also showed the
    detector gaps above. Warsh gains the lām-case taḥqīq (شِئۡتُمۡ, جِئۡتَ: 17 words), al-Dūrī and
    al-Sūsī the faʿlā taqlīl (~60 each).
  - **Every listed entry stores its slots** (`pipeline/anchor.py`, every table, run by
    unify_merge): 396 entries, 280 fully anchored, 72 partly, 44 no Ḥafṣ match; **54 flagged**
    (no `places`, only `candidates`: nothing reads them until pinned). A phrase stores all its words
    (ويولج النهار: النهار after يولج only, never 2:164's). Narrowing from the entry: a sūrah in
    brackets, "(قبل X)", sūrahs and āyāt in the note, "the first", a count checked. Words of three
    letters or fewer also match by an alif key (آلآن had matched لن, أنت كنت, وال ولا). `PINS` from
    the page: بئس "حيث جاء وكيف أتى" with لـ and بئسما (wafi 102), الآن with and without the
    istifhām for Ibn Wardān's naql (idah 118), أحيا with wāw (wafi 144), المحراب in the jarr (wafi
    155), صلى at a verse end (wafi 172), زاد 2:10 (wafi 151). The engine reads an entry at its slots as
    that word's own choice (`usul_tables.listed_wujuh`, key `cat@slot`; mushaf_data.api only, not
    the al-Futūḥ checks' generate). The crosscheck reads the slots from data/usul (pipeline/unified's
    tables have none), farsh_books.usul_covers the slots (a flagged entry: its candidates).
  - **`recurs` stores slots**: pipeline.farsh writes `recurs.slots` (skip applied); checks.farsh,
    farsh_class.recurs_from and the API (budur source, which now reaches recurring places) read them.
  - **Rows pinned from their quotes, each read on the page** (`farsh_books.PINS`, filtered by the
    sūrah combined): يقبل منها 2:48 (wafi 202, "للاحتراز عن الثانية"), فأمتعه 2:126 (wafi 211), كن
    فيكون 2:117, 3:47 ("الكلمة الأولى"), 19:35, 40:68 (wafi 208), وضعت 3:36:11 بِمَا وَضَعَتۡ (wafi 232
    "لفظ وضعت"), أن الله يبشرك 3:39 (wafi 233 "بعد فنادته"). **3:66 / 3:119 ها أنتم**: Abū Jaʿfar
    "بالتسهيل مع إثبات الألف" (idah 113) and Yaʿqūb "بتحقيق الهمزة وإثبات الألف … ويخالف يعقوب أصله"
    (idah 114) are now rows of their own (`EXTRA`), not the split aṣl fill (Yaʿqūb had been given Abū
    ʿAmr's tas-hīl).
  - farsh_books: 2 sūrahs changed; farsh_text 253 cases, 245 carried over, 8 re-written (Sonnet),
    k188 (ها أنتم) by hand to the earlier convention (the easing is uṣūl: one text per alif); validate
    clean, 23 groups null.
  - **Waits on Eisa** (each with its page; nothing below is guessed in the data):
    - idah 115 names Abū Jaʿfar's ibdāl in "لفظ النبي، النبيون، النبيين … الأنبياء", with the
      article. Do نبي 3:146 and أنبياء 2:91 (no article) take it? Now: the aṣl fill, Nāfiʿ's hamz
      (the slots no longer reach them; the old bare-word match did). al-Futūḥ prints نَّبِيّٖ for
      him at 3:146.
    - The 54 flagged listed entries, with their cites: the side-session notes file
      anchor-flags-2026-11-28.md, or `python3 -m pipeline.anchor --flags`. With an effect on a
      reading: ونأى "Shuʿbah only in al-Isrāʾ" (wafi 147); جعل "the eight places of al-Naḥl", 9
      match (idah 63-64); هل ترى (wafi 133, idah 128); بيتي listed with "(نوح)" and bare (ya_idafa);
      the yāʾāt rows "eight places; seven extracted" and "four places; three" (wafi 186); هو, رب, ثم
      and أنت as short words (wafi 57-58, 167, idah 152, wafi 85).
    - ٱطۡمَأۡنَنتُمۡ (4:103): a hamzah of a four-letter root; the word logic calls it ʿayn.
    - Yaʿqūb at 2:48 يقبل: the aṣl fill gives Abū ʿAmr's تُقۡبَلُ (al-Īḍāḥ silent there, idah 226);
      al-Futūḥ prints يُقۡبَلُ for Ruways and Rawḥ.
    - The writer's spelling of Nāfiʿ's hamz where the quote says only "بالهمز": أَنۢبِئَآءَ 2:91,
      نَّبِيۡءٖ 3:146 (k039, k214).
  - **Engine gaps left** (not data): ها أنتم isn't detected as hamzatayn (its tas-hīl never reaches
    the text); a faʿlā word with a pronoun (إِحۡدَىٰهُمَا) isn't detected; the al-Futūḥ checks'
    `generate` doesn't read listed entries.

- **Milestone 4, sūrahs 4-6 (2026-11-28)**: al-Nisāʾ, al-Māʾidah, al-Anʿām from all three books, checked.
  - **al-Budūr pp. 76-114** (seven Sonnet readers, 0 rows rejected) → data/farsh 004-006: 60 / 55 / 96
    places, none flagged (and 007: p114's first two of al-Aʿrāf). Run as `pipeline.farsh budur 15-114`:
    the table is written whole per sūrah, so a partial range would cut 1-3 (they came out unchanged).
    Three reader slips fixed on the page (budur 90 "الأخوان" given to Ḥamzah alone; budur 78, 95 Ḥamzah's
    stop-only wajh kept him out of "والباقون"). **Pack ranges**: p86-87's HAFS WORDS stopped at 4:134
    (the quarter ties in mushaf_data.occurrences miss q38 and q41) while the pages go to 4:162; 49 rows had
    no place. Repacked by hand with 4:114-4:176 and placed by a Sonnet reader. `pipeline.farsh`'s
    "farsh rows about words outside their pages' places" count is the signal (30 → 4).
  - **al-Wāfī pp. 243-269, al-Īḍāḥ pp. 231-256** (seven readers; wafi 269 holds al-Anʿām's last farsh,
    قيما etc., then al-Aʿrāf; idah 256 is blank) → data/farsh_books 004-006: 66 / 60 / 103 places, no
    problems left. CHAPTERS: 004 wafi 243-250 / idah 231-239, 005 wafi 250-255 / idah 239-243, 006 wafi
    255-269 / idah 243-256. Fixed in pipeline.farsh_books, each read on the page:
    - FORMS: رُسُل with a pronoun (wafi 251, idah 212; idah 212 had reached أرسلناك 2:119, 2:151 and رُسُلٞ
      3:183-184 since 1-3: those four slots are now plain Ḥafṣ), the dual ٱلَّذَيۡنِ (wafi 243: had reached
      every ٱلَّذِينَ; the spine writes shaddah before fatḥah), أرأيت only with the istifhām (wafi 257:
      had reached رَأَيۡتَ 4:61), واعدنا with its alif (wafi 202: had reached وَعَدَ، وَأَعَدَّ), ٱلۡأُكُل
      (idah 209: had reached the verb أَكَلَ 5:3).
    - PINS from the quotes (variant or OCR'd words: فتثبتوا، توتيه، شنتان، الطعون; phrases met twice: ولا
      يظلمون فتيلا 4:77 not 4:49, يحشرهم 6:128 not 6:22; "المواضع الثلاثة الأخيرة" of إبراهيم in al-Nisāʾ;
      ثمره not the أثمر after it; السحت and الأذن "حيث وقع" rows quoting one place). A pin may map the
      row's own word to its slots (two rows with one quote), the row's āyah picks among pins, and a pinned
      row is never `ambiguous`.
    - رأى's imālah (wafi 259-261) is left out of the farsh: imālah, which the text doesn't write. **data/usul
      has no رأى**: a gap for the imālah table (wafi 261: "الذي عليه المحققون … أن السوسي ليس له إمالة في
      هذا القسم … وأن شعبة ليس له إمالة إلا في الراء"; the naẓm's literal khulf for them is rejected there).
    - Extraction rows fixed from the page: wafi 211 "أرنا الله جهرة" is 4:153 (was filed in al-Baqarah),
      wafi 250 "الباقون بالنون في الموضعين" is each place's rest (Ḥafṣ reads the nūn at 4:162), idah 247
      توفته āyah 61 (OCR 64), idah 252 "كلمت … في كلها" is the four listed places (not every كلمات), idah
      241 fn 3 is Abū Jaʿfar's ٱلۡأَوۡلَيَٰنِ (PDF; the OCR has الأولين).
  - **farsh_text**: 489 cases (1-3's 250 carried over by signature, 239 new by five Sonnet writers, a few by
    hand from existing texts), validate clean, 43 groups null (ishmām, ikhtilās, "بالهمز"), built for 1-6.
    Writer fixes: يُنۡزَلُ 5:101 (a kasrah supplied), تَوَفَّىٰهُ / ٱسۡتَهۡوَىٰهُ 6:61, 6:71 (the spine's ىٰهُ, as
    فَنَادَىٰهُ). No reading in 4-6 adds or drops a whole word: data/spine/slots.yaml unchanged.
  - **Checks.** `checks.farsh --books`: 162 / 125 / 333 agree, nothing contradicted (1-3 unchanged: 8 /
    386 / 258). `checks.api --surah 4 5 6`: 76,099 / 76,791 words (99.1%), 17 unknown (1-3 unchanged:
    76,251, 30 unknown). KFGQPC-only left: the yāʾāt, hamzatayn across words, Warsh's ibdāl in ءَآلذَّكَرَيۡنِ,
    a mark on a sūrah's last word, and **the first-sākin rule** (below).
  - **al-Futūḥ** (`checks.futuh.rows` now reads all six volumes; vol. 1 ends at 5:51, vol. 2 starts there;
    rows anchored outside their volume's sūrahs are dropped; tests.test_futuh.Volumes). The check's
    "الجميع عدا من سيأتي" rows now surely hold only those no other row of their box may name (an "X واندرج
    من اندرج" row may hold anyone; it had made 6:57 يقص, 4:77, 6:95 false differences): 1-3 differ 122 →
    113, agree 4,811 → 4,723 (to inferred / no row), nothing new differs. Sūrahs 4-6, 5,980 pairs: 4,082
    agree, 1,067 agree_inferred, 122 differ, 59 differ_inferred, 540 no row, 87 no text. Left, read:
    - Noise to fold: al-Sūsī's idghām (قيل، طعام، نقول، فصل…), Yaʿqūb's hāʾ al-sakt on هو and his ḍamm of
      the pronoun's hāʾ, al-Kisāʾī's hāʾ at a stop, Warsh's naql, Ḥamzah's stop row (4:1), al-Futūḥ
      printing the stop form (اقتده 6:90), words its extraction cuts or mis-glyphs (يُوصِ 4:11-12: 40 pairs;
      وَخُفۡيَة 6:63; ٱلۡمَيِتِ 6:95; وَجَٰعَلُ 6:96; زُيَّنَ، أَوۡلَٰدَهِمۡ 6:137; إِبۡرَٰهِـٰمَ 6:161), the easing
      in أرأيتكم and ها أنتم (uṣūl, engine gap).
    - al-Futūḥ's rows: 4:94:33 (its elided row quotes فتثبتوا once), وهو 5:5, 6:141 (the boxes leave
      readers out, as known-gaps' 5:5), 6:115 كلمت ("الجميع واندرج من اندرج" resolved as all twenty by the
      extractor, v2 p134: for ../mushaf), inferred ones at 4:136, 6:139, 5:63.
  - **Waits on Eisa** (sūrahs 4-6; nothing here is guessed in the data):
    - idah 232 fn 3 at 4:34 ﴿بِمَا حَفِظَ ٱللَّهُ﴾: "قراءة عشرية تفرد بها أبو جعفر، والباقيان بالنصب على
      الأصل": "alone" and "the other two with naṣb" contradict, and their aṣl readers have the rafʿ. The
      data follows the print (Yaʿqūb and Khalaf naṣb); al-Futūḥ prints the rafʿ for them. Crop:
      side-session notes idah-232-fn3.png (whole page idah-232.png).
    - wafi 240 gives "نافع" يُحۡزِن everywhere but al-Anbiyāʾ; al-Futūḥ (v2 p74, 6:33) names Qālūn alone and
      prints Warsh with the fatḥ. The data follows al-Wāfī.
    - How to write Yaʿqūb's حصرةً (4:90, idah 233 "بنصب تاء التأنيث منونة … الوقف عليها بالهاء"): the
      writer kept the rasm's tāʾ (حَصِرَتً); al-Futūḥ writes حَصِرَةٗ.
    - Abū Jaʿfar at نَبِيٍّ 6:112 (add to the idah 115 question above: the aṣl fill gives Nāfiʿ's hamz).
    - Writers' judgement calls to look at: the takhfīf texts supply the nūn's sukūn (يُنۡزِلَ: k368, k380,
      k381, k406, k422, k425, as 1-3 did); k284 قَلِيلٗا; k259/k260 يوصي / يوصى.
  - **Table gaps for the next fix**: the first-sākin rule (wafi 213-214 "وضمك أولى الساكنين لثالث يضم
    لزوما", idah 206) was never extracted (the readers took it for a general rule) and needs the next
    word: أَنِ ٱقۡتُلُوٓاْ 4:66, فَمَنِ ٱضۡطُرَّ 5:3, 6:145, وَلَقَدِ ٱسۡتُهۡزِئَ 6:10, أَنِ ٱعۡبُدُواْ 5:117, وَأَنِ ٱحۡكُم
    5:49 (and 2:173 in al-Baqarah). The imālah of رأى (above).
  - Cost and time: wall clock 16:45-23:05, with a stop at the 5-hour usage limit in between (the
    session was resumed by hand); the work itself about 3 hours. Subagents (Sonnet) ~2.4M tokens: al-Budūr
    ~1.05M (~27k a page), the books ~0.64M (~12k a page), farsh text ~0.61M (~2.5k a case). What slowed it:
    reading each anchoring fault on its page (~25 pins and forms), the p86-87 pack range, `pgrep` in a wait
    loop (again), and re-packing the text after each table fix (carry over by signature, see below).

Next, in order:
1. **Next session: fill al-Futūḥ's labels by the engine** (the al-Futūḥ-first decision and label
   rulings 1-3 in Decisions above). In order:
   - **Footnote farsh first.** For sūrahs with no farsh data the engine reads Ḥafṣ's farsh, so a farsh
     row can't be matched yet. Parse the footnotes ("تفصيل المقطع: (W) قرأها X …، والباقون …", already
     extracted as `footnote` records; names with ../mushaf futuh/readers.yaml) into per-place entries
     like data/farsh_books, plus the rows that state farsh ("صحاب: بقراءة (…)"). Footnotes cite the
     Shāṭibiyyah/Durrah verses (ش: / د:), useful to pin who.
   - **The filler** (new module beside checks/futuh/rows.py, which already rebuilds elided rows and
     anchors them to slots): for each piece and rāwī, the engine's text over the row's slots for each
     combination of his wujūh there (only the categories the span touches), folded as
     checks.futuh.farsh_text folds; he is in a row when some combination equals its printed text and
     carries its stated features (madd degree from the label). Bounds: ruwat_min ⊆ row ⊆ ruwat_max,
     widened by ruling 2 (unlisted readers) and ruling 3 (later-named readers' other wujūh). Report
     rows nobody fills and rāwīs who fit no row; don't guess them.
   - **Validate on 1-6** where data/farsh_books has the farsh: the filled membership against the books'
     table, and checks.futuh.farsh_text's agree_inferred should become agree with no new differ.
   - **Then sūrahs 7-9 from al-Futūḥ alone**; the books only by `tools/book.py -s` on what differs
     (al-Wāfī wins). No Sonnet readers or writers.
   - Also: cut STATUS.md to a short handoff (it is ~62KB, ~20k tokens per session start); move the
     dated logs to docs/history.md.
2. **The old three-book plan (superseded for 7-114, kept for reference):**
   docs/05 milestone 4, continued from the books, in batches; new slots go to data/spine/slots.yaml as
   they turn up. **Next batch: sūrahs 7-9** (al-Aʿrāf, al-Anfāl, al-Tawbah): al-Budūr pp. 114-142
   (al-Aʿrāf begins on p114, line 15, already extracted with al-Anʿām; Yūnus begins p142), al-Wāfī pp.
   269-284 (p269 already extracted, both sūrahs; Yūnus begins p284), al-Īḍāḥ pp. 257-274 (Yūnus begins
   p274). Packs: `python3 -m pipeline.pack budur 115-142` (al-Budūr only), and **check each pack's
   Ḥafṣ word range covers its page** (p86-87 didn't); wafi 270-284 and idah 257-274 aren't packed yet:
   write pipeline/work/SLUG/pNNN.txt as wafi p269 was (`# SLUG page N`, `## PAGE` = tools.book.pages(SLUG)[N],
   `## NEXT PAGE BEGINS (context only)` = the next page's first 600 characters). Add 007-009 to farsh_class.CHAPTERS. Sizing from 4-6: 39 al-Budūr pages in
   seven readers of 5-6 pages, the books in three readers each of 8-9 pages, ~45 writer cases a writer.
   Per batch, as for 1-6:
   - al-Budūr pages → `python3 -m pipeline.farsh budur PAGES` (stores `recurs.slots` itself);
   - al-Wāfī / al-Īḍāḥ farsh pages (`pipeline/prompt_farsh.md`, Sonnet) → `pipeline.farsh_books validate`,
     then `combine N` per sūrah (run sūrahs in parallel: sūrah 2 takes ~5 min). Read its `ambiguous`
     problems on the page and pin them in `farsh_books.PINS` (a pin may list places in several sūrahs:
     wafi 208's كن فيكون already holds 19:35 and 40:68), and its `asl_differs` (a Durrah rāwī whose aṣl
     is split: look for his own statement in al-Īḍāḥ's uṣūl chapter, as idah 113-114 for ها أنتم);
   - `pipeline.farsh_text pack 1 2 … N` (all sūrahs: keys are numbered over all of them), carry the
     unchanged cases over: copy keys.json and the kNNN.json first, match old to new by (Ḥafṣ word,
     before_sakin, options' entry file, reading, readers, khulf), write each match under its new key; Sonnet
     writers for the rest (`pipeline/prompt_farsh_text.md`), `validate`, `build`. Redo this after every
     table change (the writers find table errors: read their reports);
   - wait on background jobs by their output files, never `pgrep -f` in a loop;
   - the checks: `checks.api --surah N`, `checks.farsh --books --surah N`, `checks.futuh.farsh_text`.
   The listed words of data/usul already hold their slots for the whole Qurʾān; a flagged entry
   met in the batch's sūrahs is a question for Eisa (list below), not something to guess.
3. Then milestones 5- (occurrences, constraints, marks and counts, the engine's API).

Working notes: subagents get their own scratch folders; reviewed data stands until Eisa rules;
book text is never committed here (pipeline/out and pipeline/work are gitignored; pipeline/out is backed up to the private al-mushaf-extractions repo, pipeline/work is rebuilt by `pack`).

## Next steps, in order (older list)

1. ~~Pull the books~~, ~~build the profile table~~, ~~read the remaining bābs~~, ~~Eisa's review~~
   (all 160 rows right, 2026-11-24; notes applied: Warsh's tarbīʿ and badal × dhawāt al-yāʾ in
   `data/constraints.yaml`, dhawāt al-rāʾ split out as `imala_ya_ra`, Ibn Dhakwān's زَادَ as
   uṣūl with khulf (Eisa corrected an earlier "farsh"), imālah only at 2:10). New rows since the review (`imala_ya_ra`) are candidates.
   - Idrīs's sakt is an option (ikhtilāf; default none). A kubrā version comes later.
   - **Waqf of Ḥamzah and Hishām: its own chapter, `mushaf_data/waqf.py`** (2026-11-24). Every form a
     stop allows, by the hamzah's position and seat, each rule citing al-Wāfī pp. 105–127 (and
     al-Budūr p. 34 for خَٰسِـِٔينَ): ibdāl, naql, idghām after wāw/yāʾ, tas-hīl after an alif with
     madd/qaṣr, the five qiyās forms after an alif at the end, rawm, the nine mutaḥarrik cases with
     al-Akhfash and rasm ḥadhf, hamzah made mid by a prefix or lām al-taʿrīf (taḥqīq or takhfīf),
     يَوۡمَئِذٖ, fatḥ tanwīn, Hishām's final hamzah only, naql from the next word.
     Also the rasm forms where the rasm seats the final hamzah on a wāw or yāʾ (al-Wāfī
     pp. 119–120; al-Budūr pp. 91–92 "سبعة الرسم", p. 209 "أربعة الرسم", pp. 142, 171, 218 for
     يَبۡدَؤُاْ / ٱلۡمَلَؤُاْ), hāʾ al-tanbīh as a prefix, and the 13 wujūh of هَٰٓؤُلَآءِ (al-Budūr p. 65:
     the two tas-hīls take one length). `python3 -m spike.waqf_check` tests it against every waqf
     form al-Futūḥ prints for them in all six volumes: **806 of 871 rows (93%)** have every printed
     form generated (all 12 of شُرَكَٰٓؤُاْ's "خمسة القياس وسبعة الرسمي" included); the rest are print
     quirks (split, dotless or vowel-less forms), Ḥamzah's farsh in the same word (يُؤَدِّهِۦ), and
     rows the extraction tags with the wrong ayah. Sakt-with-waqf constraints (al-Wāfī p. 106,
     al-Budūr p. 41) are recorded in `data/constraints.yaml` but not enforced: sakt is a label
     feature, not a text choice, in the spike.
   - Still not in the table (`not_read_yet`): Ḥamzah's naql and sakt in waqf, the rest of the
     rāʾāt and lāmāt exceptions.
2. **Occurrence tables** (started 2026-11-24, imālah done). `mushaf_data/occurrences.py` reads al-Budūr's
   end-of-rubʿ "الممال" lists (complete for the ten; Ghayth al-Nafʿ's lists leave out word-list
   imālah like فَزَادَهُمُ, شَآءَ, ءَاذَانِهِمۡ), ties them to quarters of the Ḥafṣ spine (۞ items) by a
   monotonic alignment on their words and the commentary before them: **171 of 175 lists tied**,
   a list covering back to its rubʿ's ۞ (juzʾ ʿAmma rubʿs span surahs), "رءوس الآي" as a class.
   Checked against the detectors over the whole Qurʾān: 1,468 detector hits on listed words; the
   ~1,000 unlisted are ~800 عَلَى / إِلَىٰ / حَتَّىٰ / لَدَى, which al-Wāfī pp. 142–143 excepts by name
   (with مَا زَكَىٰ, al-Nūr 21), and the rest list or alignment misses. So the **imālah gate is now
   the book's rule**: every detected place except those five words (`occurrences.imala_excluded`),
   replacing "some al-Futūḥ row shows it"; passage results unchanged. The lists also exposed
   detector gaps, now fixed: alif maqṣūrah without a dagger alif (عِيسَى, تُبۡلَى), tanwīn before it
   at a stop (مُّسَمّٗى), kasr tanwīn on the rāʾ (قَرَارٖ). Still to do: al-Kisāʾī's hāʾ al-taʾnīth at
   a stop (not a spike category yet; most of the listed-but-undetected words), word-specific
   imālah outside the passage (عِمۡرَٰنَ…), and the same for idghām (al-Budūr's "المدغم" lists), naql
   and the hamz categories, which still use the row gate.
3. **Read al-Futūḥ's footnotes ("تفاصيل المقطع")**: per-word statements with matn verses. They're
   already extracted as `footnote` / `text` records. Parse them into place entries like
   `data/place_wujuh.yaml`.
4. **Constraints from al-Budūr** (2026-11-24, for 1:1–2:20). al-Budūr pp. 15–26 state taḥrīr only
   for features the spike doesn't model as text: madd degrees (pp. 18–19), badal against madd
   ʿāriḍ at a stop (pp. 21–22), sakt against waqf (pp. 21, 25), and badal equality (p. 20, which
   one choice per span already gives). All are in `data/constraints.yaml`, not enforced. The
   "extra readings" the spike counted were mostly the comparison, not missing taḥrīr: a box
   reads a span one way (stop at a final pause sign or go on), and spreads one rāwī's wujūh over
   rows of different lengths. Counting per reading way and per box: **22 → 3** extras on the full
   passage (al-Dūrī at 2:19–20, Qālūn at 2:20). Book-only runs show more (Qālūn's iskān) because
   the "الجميع عدا من سيأتي" convention is computed from the rows.
   **Features as choices** (2026-11-24): sakt on al- and shayʾ, sakt on the mafṣūl, muttaṣil, līn
   before hamz, and madd ʿāriḍ at a stop (al-Budūr p. 15: three wujūh for all) are detected and
   generated as choices with the text categories. Each row's label features must now hold on a
   reading whose text is the row's (a bare "السكت" means the sakt places in the row); before, they
   only had to be in the profile. Checked: 94 madd/badal and 19 sakt label statements in 2:1–20, no
   new misses, and a corrupted label is caught. Enforced: Warsh badal × madd ʿāriḍ (exactly al-Budūr's
   six wujūh at 2:8), Warsh badal × līn, badal × dhawāt al-yāʾ, Khallād's sakt on al- × his stop
   (naql only without sakt). Not yet: Khalaf's mafṣūl sakt × a stop on a word starting with a
   hamzah (the spike doesn't stop on those with naql yet), madd degrees (wujūh are not degrees).
   Next for taḥrīr: read al-Budūr's and al-Ḍabbāʿ's taḥrīr beyond this passage as the occurrence
   work reaches further.
5. ~~**Spike Day 5**~~ (done 2026-11-24): `checks/kfgqpc.py` (eight riwāyāt, 2,047 / 2,056
   words agree) and **`spike/REPORT.md`**, answering Q1–Q5 with the numbers, what didn't work,
   the format as it ended up, and what to change before building for real. The spike is closed;
   next is the data layer as its own thing (REPORT.md, "Before building for real").
6. **Data layer** (docs/05). ~~Milestone 0~~ (done 2026-11-24): the spike split into
   `mushaf_data/` (engine: generation takes farsh and the occurrence gate as inputs, so al-Futūḥ
   is only a check), `checks/`, `data/`, and 25 `unittest` tests with the spike's numbers, each
   with a planted error. The planted errors found: a profile row without a cite crashed the
   loader instead of being reported (fixed); **shuffled imālah lists still tie 131 of 175
   quarters**, so the tie count is weak evidence that a list sits on its own rubʿ (to tighten
   in milestone 5). The KFGQPC check still takes its profiles from the al-Futūḥ merge.
   Milestone 1 (2026-11-25): `pipeline/` built and piloted on al-Budūr pp. 16–25
   (`pipeline/PILOT.md`). Sonnet 5.5 subagents: 96.9% recall / 95.8% precision per rāwī against
   Claude's gold set (99% on who reads what); Haiku 5.5 out (87% / 80%, more tokens). ~13k tokens
   a page. Eisa reviewed the 59 rows (2026-11-25): gold set and instructions v3
   (`pipeline/PILOT.md`, "Eisa's review"); Sonnet v2 against it: 96.3% / 95.6%. Sonnet on the
   v3 instructions: 95.4% / 96.7% overall, **farsh 100% in every run**, uṣūl ~93% (variance);
   one instruction defect it found itself (bare "خلف" in a statement about Ḥamzah is Khalaf ʿan
   Ḥamzah) fixed. Decision: Sonnet for milestone 2 (farsh, al-Baqarah); uṣūl rows only check the
   reviewed profile table.
   Milestone 2 started (2026-11-25): al-Budūr pp. 26–58 extracted by three Sonnet subagents
   (1,072 rows, 0 rejected, ~630k tokens); with the reviewed gold for pp. 16–25,
   `data/farsh/002.yaml` has **147 farsh places** for al-Baqarah, 3 flagged for coverage
   (two points in one statement). Checked against KFGQPC's seven other riwāyāt
   (`checks/farsh.py`, spelling conventions folded): 304 (word, rāwī) pairs agree; 39 words where
   KFGQPC differs and the table doesn't say so (mostly a farsh the book states once and doesn't
   restate: وهو/فهو, خطوات, يأمركم; and uṣūl the differ can't fold), 33 the other way (mostly
   hamz farsh the differ calls uṣūl: هزوا، النبيين، الصابئين). Report: `python3 -m checks.farsh
   --report` → build/farsh_check_002.md. The al-Futūḥ check is too noisy over the whole surah
   until it compares with the engine's full readings (needs occurrence tables, milestone 5).

Also open, lower priority: 208 numbering irregularities in the extraction (`mushaf/docs/known-gaps.md`),
the unreproduced pairs listed above, and the alkiraat.com contact message (typed in the form,
not sent).

## Working with Eisa

- For anything judged by eye, send the PDF crop beside the output (side-by-side sheets).
- Before calling something taḥrīr, an omission, or a khulf, check the data first (dropped rows,
  colour-only marks, labels against text, footnotes). Ask only what the data can't answer.
- Never write Qurʾānic text or qirāʾāt facts from memory; every fact cites a page.
