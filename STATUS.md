# Status and next steps

Last updated 2026-12-01 (the ṣilah before an idghām, wafi 63's places, the tanwīn's vowel as a checked feature, al-Sūsī against al-Budūr's "المدغم" lists; KFGQPC 99.06% vowel-aware). Read this
first in a new session; the overview for newcomers is `README.md`. The dated logs up to 2026-11-28 (the
spike, milestones 0-4, sūrahs 1-6, every number on the way) are in `docs/history.md`; read the entry
there when a decision below needs its reasons.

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
  (37 categories), `data/usul/` one table per category for all twenty in one vocabulary. Unstated
  reads as Ḥafṣ (a Durrah rāwī: as his aṣl). Where a fresh reading disagreed with the reviewed
  profile, the reviewed wujūh stand (al-Futūḥ and al-Budūr sided with them each time), recorded
  under `disagreements`. Idghām ṣaghīr and the yāʾāt are per word; مالك / الصراط are farsh.
- Extraction conventions from the pilot review (2026-11-25, `pipeline/PILOT.md`): general rules
  and words elsewhere are rows; references and "leaving a rule" take the rule's category (mafṣūl
  khāṣ = sakt_al, mafṣūl ʿām = sakt_mafsul); at a stop on fatḥ tanwīn the stop is on the alif.
- **Rulings of 2026-12-01 (Eisa), from the auditor's check of the engine gaps against the pages:**
  1. `data/usul/ya_idafa.yaml`'s rows are read from the page (wafi 185-192, idah 161-169), and **`as_hafs` is not a
     wajh**: no row says "as Ḥafṣ" for a case the page states. Before hamzat al-qaṭʿ maftūḥah the fatḥ is ahl samā's
     (Nāfiʿ, Ibn Kathīr, Abū ʿAmr; wafi 185); before maksūrah Nāfiʿ and Abū ʿAmr open (wafi 188); the others of the
     seven are sākin there, and Ḥafṣ's own openings come from the listed entries. The engine reads the table's wajh
     (the `spine` wajh is gone).
  2. `ha_mim_jam`'s case 0 is two cases: Ḥamzah's ḍamm in عليهم إليهم لديهم (wafi 51), and Yaʿqūb's ḍamm of the hāʾ
     of every plural, feminine-plural or dual pronoun after a sākin yāʾ (idah 54-55; not the singular, not after a
     moving yāʾ or a letter other than yāʾ).
  3. al-Futūḥ's print of a naql's first word across words (خَلَوۡاْ for خَلَوِاْ) is its own convention, like ٱلۡأَخِرِ;
     the tolerance `naql_print` in `checks/futuh/readings.py` stays.
  4. **Iltiqāʾ al-sākinayn is a category of its own** (`data/usul/iltiqa_sakinayn.yaml`, wafi 213-216 and idah 206):
     the first sākin (a letter, or a tanwīn) before a hamzat waṣl that opens with ḍamm, the third letter's ḍamm being
     lāzim. Ḍamm: Nāfiʿ, Ibn Kathīr, Ibn ʿĀmir, al-Kisāʾī, Khalaf al-ʿĀshir, Abū Jaʿfar; kasr: Ḥamzah, ʿĀṣim, Abū ʿAmr,
     Yaʿqūb. Abū ʿAmr ḍamm in أو and قل; Yaʿqūb ḍamm in أو, kasr in قل; Ibn Dhakwān kasr in a tanwīn, with a khulf at
     al-Aʿrāf 49 and Ibrāhīm 26 (listed entries). The article's hamzah (fatḥ) and an ʿāriḍ ḍamm give kasr to all. The
     engine finds the places from Ḥafṣ's text; the tanwīn case leaves the text unchanged (no written ḍamm of a tanwīn).
  5. **al-Sūsī's mutaqāribayn across two words** (`data/usul/idgham_kabir.yaml` key `mutaqaribayn`, wafi 59-65): the
     sixteen letters, what each merges into, the four stops (tanwīn, tāʾ al-mukhāṭab, jazm, shaddah), the conditions
     (not after a sākin: ق ك ن م; no fatḥ after a sākin: د ر ل, with the exceptions into tāʾ, قال, نحن) and the
     letters confined to named places (ح ج ش ض س ذ ب). The engine reads them from the table; also inside a word (مناسككم,
     the qāf into the kāf before a mīm al-jamʿ) and a vowelled wāw / yāʾ of two like letters (هُوَ وَ, wafi 57-58).
     Report: `build/iltiqa_mutaqarib.md` (pages, rows, every place the two detectors fire in 1-6, questions).
  6. **The tanwīn's vowel before a hamzat waṣl that opens with ḍamm** (فَتِيلًا ٱنظُرۡ 4:49:14) is stored as a feature of the reading
     (`iltiqa_sakinayn_tanwin` in `usul.FEATURE_ONLY`: kasr / ḍamm), the text unchanged; the KFGQPC check reads it from the vowel
     KFGQPC prints on the next word's alif (اُ۟نظُرۡ), and keeps ignoring vowels on an alif elsewhere (`checks/kfgqpc.py: wasl_vowel`,
     `checks/api.py`). Warsh, Qālūn, al-Dūrī and al-Sūsī print it; Ḥafṣ, Shuʿbah, al-Bazzī and Qunbul print none and are not compared.
     Follow-ups of the same day (report `build/mudgham_check.md`): the ṣilah of a mudgham hāʾ is dropped and the idghām stands
     (`idgham_kabir.yaml` `silah`: wafi 53, 68, ghayth-1 40, budur 53); wafi 63's places anchored (iẓhār at al-Kahf's جئتَ 18:71, 18:74;
     khulf at Maryam's جئتِ 19:27 with the tāʾ's other khulf places).
  7. **al-Sūsī's idghām kabīr, three rulings** (Eisa, 2026-12-01; `idgham_kabir.yaml` `mithlayn` and the khulf group, written by
     `pipeline/unify_gaps.py: idgham_kabir_rulings`): (a) at 19:27 جئتِ شيئا **idghām first**, iẓhār the other wajh (budur 200);
     (b) **a tāʾ marbūṭah before a tāʾ is two like letters** (ٱلنَّخۡلَةِ تُسَٰقِطۡ), citing al-Budūr's lists of the ten places (budur
     130, 169, 200, 228, 237, 246, 259, 278, 309, 337); the like letters' stops still apply (a tanwīn); (c) **the hamzah is never in
     the idghām kabīr**: two hamzahs across words (15:61, 54:41, 21:99, 26:4, 12:43) follow the two-hamzahs tables only (no page
     states it). The tāʾ after a sākin yāʾ read as the addressee's (أُوتِيتَ سُؤۡلَكَ, رَأَيۡتَ ثَمَّ) stays the engine's heuristic,
     which the lists agree with (wafi 63, budur 335).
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

## Where we are (2026-11-29)

- **Done:** the spike (`spike/REPORT.md`, tag `spike-end`), milestones 0-3 (package, extraction pipeline,
  the spine), and the farsh of **sūrahs 1-6 from the three books** (al-Budūr; al-Wāfī / al-Īḍāḥ;
  data/farsh, data/farsh_books, data/farsh_text). Uṣūl: data/usul (37 categories, all twenty). KFGQPC
  word check for 1-6 (`checks.api`): since e156e25 the key sees ḥarakāt (`checks/kfgqpc.py` `key()` / `vowels()`:
  98.6% = 151,666 / 153,761, where the letter-only key said 99.1%); the engine's uṣūl gaps closed on top of that
  (naql across words with the first word's vowel, ṣilah only on a plural pronoun, al-Sūsī's idghām not on tanwīn /
  shadda, `ha_mim_jam`, the yāʾāt al-iḍāfah at the table's listed places): **152,133 / 153,761 = 98.94%**
  (Warsh 758 → 438 differences, al-Sūsī 471 → 371, Qālūn 265 → 260, Bazzī 232 → 223, Qunbul 229 → 220,
  al-Dūrī 113 → 92, Shuʿbah 26 → 23, Ḥafṣ 1); then the yāʾāt al-iḍāfah rows read from the page (2026-12-01):
  **152,144 = 98.95%** (Warsh 437, al-Sūsī 369, Qālūn 259, Bazzī 221, Qunbul 218, al-Dūrī 90, Shuʿbah 22, Ḥafṣ 1;
  Ḥafṣ's 19,227 words still agree); then iltiqāʾ al-sākinayn and al-Sūsī's mutaqāribayn (2026-12-01): **152,297 = 99.05%**
  (Warsh 429, al-Sūsī 249, Qālūn 251, Bazzī 213, Qunbul 210, al-Dūrī 89, Shuʿbah 22, Ḥafṣ 1; +34 from the first, +119
  from the second, no rāwī worse). Then (2026-12-01, `build/mudgham_check.md`): the ṣilah before an idghām (+4), and from al-Sūsī's check
  against al-Budūr's lists the like letters' four stops (wafi 54-55), the plural's tāʾ after a dagger alif and the listed khulf
  places (wafi 63) (+7): **152,308 = 99.06%** (al-Sūsī 238 differences; the others unchanged, no slot worse). The tanwīn's vowel is
  now checked: 21 places in 1-6, 84 comparisons (Warsh, Qālūn, al-Dūrī, al-Sūsī), all agree. **al-Sūsī against al-Budūr's
  "المدغم" lists, the whole Qurʾān** (`python3 -m checks.mudgham`): 227 lists tied; after Eisa's three rulings below, of the engine's 1,320
  merged places 1,115 are in a list, 135 in a listed rubʿ but not its list (mostly the lists' OCR), 70 in 15 spans whose list was not
  found; 12 listed places the engine misses (all the lists' OCR); 0 places the book says are not merged (was 84 misses, 4
  contradictions). `pipeline/anchor.py` now matches a hamzah on a tatweel (شَيۡـًٔا = شيئا): 312 listed places gained in 12
  tables, none lost. `build/yaat_fixes.md` has the rows changed and the yāʾ differences that remain. Report: `build/engine_gaps.md` (what each step read, the
  differences that remain by class, the table gaps). al-Futūḥ's farsh of 7-9 is also checked against KFGQPC
  (`checks.futuh.farsh_kfgqpc`). The fill counts (1-6): engine-gap words 9,006 → 8,432 → 8,368 (Ruways 367 → 334, Rawḥ 342 → 309
  after Yaʿqūb's hāʾ), agree 10,154 → 10,158, no_row 726 → 721, nothing worse.
- **Sūrahs 7-114 from al-Futūḥ (Decisions):**
  - `checks.futuh.footnotes`: footnote farsh per place ("(W) قرأها X …، والباقون …"; names by
    ../mushaf readers.yaml; verses cut off and cited as ش / د; "والباقون وهم …" checked against the
    complement; صحاب / صحبة leave the Durrah three `maybe`), plus the row labels that state a reading
    ("بقراءة (…)"). The extractor emits about a third of the footnotes as `text` records after the
    table; those are read too (references found: 2,796 of 2,859). Unread items are reported
    (sūrahs 7-9: 34 problems: conditional statements, a head word not found, a list that disagrees).
  - `checks.futuh.fill`: each row filled with every rāwī whose wujūh print it (rulings 1-3; tests on
    Eisa's own examples: 2:29, 5:5, 37:157, 1:7). Engine readings over the row's words, kubrā edition,
    label features. Where the engine can't make a form the rows surely print for a rāwī (no
    `ha_mim_jam`: عَلَيۡهُمۡ), those forms stand in at that word (`engine gap`, counted). Farsh comes
    from al-Futūḥ only: the footnote group's bracketed word or Ḥafṣ's word through his uṣūl, else the
    print of the group member closest to Ḥafṣ; a farsh it doesn't state for him makes him `maybe`. A
    footnote's farsh at one place is carried, as `maybe`, to later places of the same word (وهو).
  - **Validated on 1-6** (`checks.futuh.fill_check`, build/fill_check_1-2-3-4-5-6.json), `checks.futuh.farsh_text`
    pair by pair, labels' own readers → filled: agree 8,803 → **10,154**, agree_inferred 2,008 → 844
    (985 became agree), no_row 900 → 726, extra 36 → 36, differ_inferred 93 → 31, differ 237 → 284
    (45 of them differ_inferred → differ: the same pairs, now surely placed). **8 pairs newly differ**,
    at 4 places: 6:161 قيما for Yaʿqūb (al-Futūḥ's footnote puts him in "والباقون" with قِيَمًا; the
    books' table has قَيِّمًا; al-Wāfī p. 269 names only the seven: for Eisa), and three `maybe`
    placements of Durrah readers (3:115 ×2 Isḥāq/Idrīs, 6:16 Abū Jaʿfar). al-Futūḥ's own farsh against
    the books' text, per (place, rāwī): 7,324 agree, 950 agree (maybe), 494 partial, 115 differ, 418
    unknown (the differences: the known questions below, ها أنتم's uṣūl, النبي for Abū Jaʿfar).
  - **Sūrahs 7-9 from al-Futūḥ alone** (`checks.futuh.farsh_futuh --surah 7 8 9 --write`,
    report build/farsh_futuh_7-8-9.json): data/farsh_futuh/007-009.yaml, 204 / 81 / 127 places (stated by
    a footnote or a label) with the twenty grouped by the word the filled rows print; 117 / 39 / 65 of
    them with more than one reading. Sure pairs 3,537 / 1,325 / 2,094, maybe 389 / 230 / 359; a rāwī in
    no row at a place: 261 / 113 / 138 (al-Futūḥ's boxes leave readers out, ruling 2's "no row").
    Rows' farsh differences no footnote or label states, not written: 86 / 18 / 51 (in the report).
    What al-Futūḥ says two ways (`split`, `footnote_differs`), read: 7:84 عليهم (the engine gap),
    7:123 ءامنتم (a conditional footnote, unread), 7:142 وواعدنا (a later sub-piece's "الجميع عدا من
    سيأتي" row surely names Ibn ʿĀmir and ʿĀṣim with وعدنا, against their own rows and the footnote,
    which give وعدنا to Abū ʿAmr, Abū Jaʿfar and Yaʿqūb only), 7:188 أنا (Qālūn's khulf), 8:42 حيّ (Warsh),
    9:39 a waqf form. None is a disagreement between al-Futūḥ's footnote and its rows that needs a book;
    the one book search made was wafi p. 269 for 6:161 (above).
  - Filler counts, 1-6 / 7-9: named readers who don't fit their row 767 / 411 (mostly the label
    parse's features: "بإشباع المتصل" kinds; and the engine's gaps), rows nobody fills 6 / 12, engine-gap
    words 9,006 / 3,235.
  - No Sonnet readers or writers; cost: this session's own tokens only.

## Waits on Eisa

Nothing below is guessed in the data; each item's page and reasons are in docs/history.md (2026-11-28
entries) unless given here.
- **6:161 قيما, Yaʿqūb** (new): al-Futūḥ's footnote (v2 p171) gives "والباقون" قِيَمًا, which takes in
  Yaʿqūb; the books' table gives him قَيِّمًا. The data follows the books.
- **7:142 وواعدنا** (new): al-Futūḥ's box v2 pp261-262 has a second "الجميع عدا من سيأتي" row whose
  rebuilt text gives وعدنا to Ibn ʿĀmir and ʿĀṣim; read as a structure of the box, not a reading.
- From 1-3: يطهرن 2:222 (Isḥāq / Idrīs), ترجع 2:210, خطوات 2:208 (Khalaf ʿan Ḥamzah), 3:195 قاتلوا /
  قتلوا, نغفر 2:58.
- From 1-6: idah 115 النبي without the article (نبي 3:146, أنبياء 2:91, نبي 6:112 for Abū Jaʿfar); the 54
  flagged listed entries (`python3 -m pipeline.anchor --flags`); ٱطۡمَأۡنَنتُمۡ 4:103; Yaʿqūb at 2:48
  يقبل; the spelling of Nāfiʿ's hamz where the book says only "بالهمز"; idah 232 fn 3 (4:34 حفظ الله);
  wafi 240 يحزن (6:33; al-Futūḥ's 5:41 footnote prints Nāfiʿ's word for "والباقون" too, a slip its
  own words and rows contradict); Yaʿqūb's حصرةً 4:90; the writers' judgement calls (k368…).

- **al-Sūsī's idghām kabīr**: the questions of 2026-12-01 are answered (Decisions 7). Still flagged in the table: هو (wafi 57),
  applied by the detector; the 12 listed places the engine misses are the lists' OCR (`build/mudgham_check.md`).
- **Engine gaps** (2026-12-01; the questions of 2026-11-30 are answered above): what remains is a list of the words that are not mīm al-jamʿ (يَحۡكُم, 5:42-49); Ruways's ḍamm of the hāʾ where the yāʾ was dropped (idah 56: 15 words, listed entries, not detected); the sākin yāʾ's madd mark before a hamzat qaṭʿ where Shuʿbah is sākin (يَدِيٓ 5:28:9, KFGQPC has it, the transform leaves it); page questions in `build/yaat_fixes.md`.

## Next steps, in order

1. **Sūrahs 10-114 from al-Futūḥ** in batches (`python3 -m checks.futuh.farsh_futuh --surah N … --write`;
   sūrahs 7-9 take ~4 min): read each batch's `split` / `footnote_differs` places and the footnote
   problems; the books only by `tools/book.py -s` on what differs (al-Wāfī wins). Then the farsh text
   for the engine: data/farsh_futuh's groups are al-Futūḥ's printed words (with uṣūl); the API reads
   data/farsh_text, so a builder from farsh_futuh to farsh_text (uṣūl taken off) is the next piece.
2. **Make the filler surer** (each one moves `maybe` and "no row" to sure; measure with fill_check on
   1-6): the engine's gaps that remain (8,432 gap words in 1-6; `build/engine_gaps.md` lists what closed and
   what is left): not yet in the engine are hāʾ al-sakt, al-Kisāʾī's hāʾ al-taʾnīth at a stop (`imala_ha_tanith`),
   `idgham_saghir`, the yāʾāt al-zawāʾid, the general (unlisted) yāʾāt al-iḍāfah, and the print conventions of al-Futūḥ the gap words mostly are (يَٰٓأَيُّهَا, بِـَٔايَٰتِ, وَكَفَىٰ…); the label phrases the feature parse misses (666 named-unfit pairs on features in 1-6);
   the footnote items with conditions ("في الموضعين", "ووافقه في الكلمة الأولى"); `farsh_text.same`
   folds any shadda as idghām (تُفۡتَحُ / تُفَتَّحُ are "the same"; farsh_futuh uses `strict_same`).
3. ../mushaf (its own repo): footnotes emitted as text records; 63 footnote references still unmatched.
4. The old three-book plan for 7-114 is superseded (docs/history.md, "The plan as it stood on
   2026-11-28", for its procedure). Then milestones 5- (occurrences, constraints, marks and counts,
   the engine's API).

Working notes: subagents get their own scratch folders; reviewed data stands until Eisa rules;
book text is never committed here (pipeline/out and pipeline/work are gitignored; pipeline/out is backed up to the private al-mushaf-extractions repo, pipeline/work is rebuilt by `pack`).

## Working with Eisa

- For anything judged by eye, send the PDF crop beside the output (side-by-side sheets).
- Before calling something taḥrīr, an omission, or a khulf, check the data first (dropped rows,
  colour-only marks, labels against text, footnotes). Ask only what the data can't answer.
- Never write Qurʾānic text or qirāʾāt facts from memory; every fact cites a page.
