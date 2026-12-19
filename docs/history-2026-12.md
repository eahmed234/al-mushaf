# STATUS.md as it stood on 2026-12-04

The whole of STATUS.md before it was cut down to a short handoff (2026-12-04), unchanged below this line. It is a
log: entries are as written then, and later entries supersede earlier ones. Older logs are in [history.md](history.md).
For the current state read [../STATUS.md](../STATUS.md); for decisions by topic, [decisions.md](decisions.md).

---


Last updated 2026-12-03 (the API thaw for rendering: place-fixed wujūh as their own choice, `Rule.at` at a waqf form, `waqf` in `choices()`, Upper half; before that ya_idafa 15:49:3 fixed in an audited thaw, guard 1 run by the auditor: 1-13 0 words changed; before that batch 4: sūrahs 14-15 under the freeze, committed daba7b6; before that the documented uṣūl problems fixed in an audited thaw, uncommitted; before that the uṣūl freeze enforced by `pipeline.batch` and batch 3, sūrahs 12-13 under it, uncommitted; before that verse counts for the whole Qurʾān, data/counts.yaml, and the ruʾūs al-āy read from them, uncommitted; before that the uṣūl debt of 12-114 closed: `checks.usul_debt` open 0, uncommitted; before that batch 2: sūrahs 10-11 with the uṣūl guards, and its audit fix (Khalaf's وسل / فسل, idah 120-121), uncommitted: KFGQPC 10-11 29,978 / 30,000, open 0; 1-9 unchanged; before that full coverage of 1-9, part A and B, uncommitted: KFGQPC 1-6 152,367 → 153,634 / 153,808, 7-9 55,813 → 56,319 /
56,418, the rest split explained / open; before that a farsh batch made mechanical: `pipeline.batch`, the gate, the placement fixes; before that the farsh of sūrahs 7-9 from al-Wāfī and al-Īḍāḥ: 173 places, KFGQPC 7-9 55,448 → 55,813 /
56,418, the pilot's differ 38 pairs all triaged, 14 table errors fixed from the pages; before that, 2026-12-01: text plus a feature: no farsh group without letters, ishmām and ikhtilās as features on a letter,
KFGQPC 152,367 / 153,808 with nothing unknown; the rendering slice; before that the anchor's silent drop fixed and the pilot's nine table errors corrected from the pages, sūrahs
1-6 rebuilt: KFGQPC 152,317; before that the farsh plan changed: the books are the farsh of record for 7-114, al-Futūḥ's
footnotes the second reading, its rows a test only; the footnote pilot on 1-6 and the books' coverage check; the ṣilah before an
idghām, al-Sūsī against al-Budūr's "المدغم" lists; KFGQPC 99.06% vowel-aware). Read this
first in a new session; the overview for newcomers is `README.md`. The dated logs up to 2026-11-28 (the
spike, milestones 0-4, sūrahs 1-6, every number on the way) are in `docs/history.md`; read the entry
there when a decision below needs its reasons.

## Madd signs live for Warsh (2026-12-19)

The madd length is drawn by the maddah in the reader for Warsh, on by default (decisions.md, "Marks, not bars"): the
placement data is published as `madd/v1/` beside the packs (`render/madd_data.py`; built and proved by `tools/ship.py`
and CI), read with the page (`web/src/madd_data.ts`, `madd_reader.ts`), a View checkbox and `madd=0` in the link turn it
off. Found and fixed on the way: a muttaṣil whose hamzah is a mark under a yāʾ or tatweel had no letter (7 Warsh
places, 128 rows over the twenty); the badal's letter was missing where the hamzah is dropped or written as a mark and
wrong at six words (986 Warsh rows none to letter, 18 moved; 1,989 and 56 over the twenty), now held to the engine's
own sites; two rules on one letter draw the longer. Count over Warsh's 604 default pages: 0 signs touching other ink,
closest 22 units. Open: 7:98:1 (STATUS, Needs a ruling 13); the other nineteen ruwāt; stop forms.

## The iPhone shell on a Mac (2026-12-16)

The run of 2026-12-07 never left GitHub's queue and could be neither cancelled nor rerun; a new one (49926512815) ran in
12 minutes: the app built, drew and synced; check d1 failed because the test counted `state.json` twice. The branch was
then brought up to `main` (the reader's shell), and run 49930175996 passed every check. Fixed on the way: the phone's
status line and notices sat at a fixed 72 px, over the bar on a screen with a notch; `assets_from_site.mjs` did not fetch
the āyah indexes. Added: `a_bars_safe_area`. The branch is merged; the workflow now runs on pushes to `main`.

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
- **Text plus a feature (Eisa, 2026-12-01).** Every group of `data/farsh_text` has letters; a reading the letters can't
  show carries a feature on one letter: `feature: {name, at, of, into}` (`mushaf_data/farsh_features.py`), `name` from
  a closed set, `ishmam` (`of` / `into`: the ṣād with the zāy, wafi 50, 247, idah 232; the kasrah with the ḍammah, wafi 201,
  idah 189) and `ikhtilas` (the vowel of letter `at` shortened, wafi 203, 211, 227, 250), the only two the farsh of 1-6 has;
  `at` indexes `text.clusters`, as `Rule.at` does. Tas-hīl is not a feature: the letters carry it (U+06EC on the seat, as
  KFGQPC and the engine write it). Why: the rendering slice (bdcd725, `build/render_slice.md` §5) found `text: null` meant
  two things, a feature the letters can't show and a reading with letters nobody wrote; either way the API had no text, ran
  no uṣūl and could draw nothing (62 slot groups, 163 word-readings outside khulf, in 1-6). Not moved into `data/usul`:
  the ruling that مالك / الصراط are farsh stands. A group whose text is still not the whole reading says what it lacks in
  `wanted` (two in 1-6, both a change in the neighbouring word). The validator (`pipeline.farsh_text`) rejects a null text, a
  feature outside the set or on a letter the text lacks, a feature on the base, two groups with the same text and feature;
  the writer's prompt says the same.
- **The uṣūl debt's open items, ruled by Eisa (2026-12-02):**
  1. **آتيك 27:39, 27:40 and ضعافا 4:9: al-Budūr is right, al-Wāfī had been misread.** wafi 153 «ضعافا وحرفا النمل آتيك قولا بخلف
     ضممناه»; wafi 154 «ضعافا … أمال … خلاد بخلاف عنه وخلف بلا خلاف وأمال أيضاً خلاد … آتيك»: the أيضاً carries the same ruling over.
     budur 237 «آتيك معا بالإمالة … لخلف عن حمزة وفى اختياره ولخلاد بخلف عنه»; budur 76 «ضعافا بالإمالة لحمزة بخلف عن خلاد». So both
     words: Khalaf ʿan Ḥamzah imālah, Khallād fatḥ and imālah; Khalaf al-ʿĀshir imālah at آتيك (budur 237 «وفى اختياره»; idah 140-141 do not
     list it among his departures) and **fatḥ at ضعافا** (idah 140 «قرأ بفتح الألف في … ضعفا … بالنساء»; budur 76 does not name him).
     **Judgement call: Khallād's fatḥ first**: no page orders his two wujūh (wafi 154 «بخلاف عنه», budur 76 and 237 «بخلف عنه»).
  2. **Abū Jaʿfar at الٓمٓ ٱللَّهُ 3:1-2 follows al-Budūr:** budur 58 «وقرأ أبو جعفر بالسكت من غير تنفس على ألف ولام وميم. ويترتب على هذا
     السكت لزوم المد الطويل فى ميم وعدم جواز القصر فيه … كما يترتب عليه إثبات همزة الوصل حالة الوصل»: the mīm sākin with ishbāʿ only
     (madd_lazim case 3 row), and ٱللَّهُ pronounced with its hamzah in waṣl, written أَللَّهُ (a judgement call on the spelling). No other
     opening is followed by a hamzat waṣl (29:2 أحسب is a hamzat qaṭʿ; Abū Jaʿfar's row there is ishbāʿ already).
  3. **79:37 من طغى for Abū ʿAmr: taqlīl first, fatḥ second, settled from the pages**: budur 337 taqlīl only on the stronger view, fatḥ only
     on the other; faraid 70-71 only state who counts the verse, faraid 25 is general.
  4. **ءأمنتم 67:16 for Yaʿqūb: settled from the page**: idah 86-87 give Rawḥ the taḥqīq of the second hamzah in the whole chapter and
     Ruways the tas-hīl, as the data has it (budur 324's «والباقون بتحقيقهما» is loose).
  Applied (uncommitted): data/usul/imala.yaml's named-words entries are now read by the engine (`usul_tables._imala_listed_places`: they
  had been placed and never applied: ضعافا, آتيك, Hishām's مشارب 36:73, آنية 88:5, عابدون / عابد 109:3-5, Isḥāq and Idrīs's الرؤيا; التوراة
  and يس keep their own handling); the imālah dot goes on a first letter's dagger alif (عَٰبِدُونَ) and not on a fatḥ tanwīn's alif
  (ضِعَٰفًا). Guard 1 against HEAD (de644fd): **3 words change their text in 1-11**: Khalaf ʿan Ḥamzah's ضِعٰٜفًا 4:9:8 (imālah, was missing),
  Ibn Wardān's and Ibn Jammāz's أَللَّهُ 3:2:1; rules only: 4:9:8 for the other eighteen (Khallād's [fatḥ, imālah], fatḥ for the rest)
  and 3:1:1 for Abū Jaʿfar (ishbāʿ only). Checks: checks.api 1-11 open 0, checks.counts closes, checks.usul_debt open 0 (unread 112),
  tests 305 OK, guard 3 0.
- **فبشر عباد 39:17 for al-Sūsī: ḥadhf first (Eisa, 2026-12-02).** The yāʾ dropped in both states is the default, the verse's open yāʾ in
  waṣl (sākin at a stop) the option (wafi 197: «ذكر السيد هاشم أن فتح الياء للسوسى وصلا وسكونها وقفاً ليس من طريق الحرز، بل طريقه
  الحذف في الحالين»); data/usul/ya_zaida.yaml's entry reads `susi: [dropped, kept_both]`.
- **التوراة for Qālūn: fatḥ first (Eisa, 2026-12-02).** Fatḥ is the default, taqlīl the option (wafi 230's order; budur 60 has the other order). data/usul/imala.yaml's listed entry already reads `qalun: [fath, taqlil]`.
- **نعما: ikhtilās first (Eisa, 2026-12-01).** At 2:271:4 and 4:58:18 the default wajh of Qālūn, al-Dūrī, al-Sūsī and
  Shuʿbah is the ikhtilās of the ʿayn's kasrah, the iskān the other (wafi 227: the verse gives «وإخفاء كسر العين», the iskān is
  «ورد النص»). The order of a khulf's groups in data/farsh_text is the default (the API's `farsh:<slot>` takes the first).
  al-Dūrī's بارئكم / يأمركم / ينصركم / أرنا stay iskān first (wafi 202-203: the verse gives the iskān to Abū ʿAmr).
- **The books are the farsh of record; al-Futūḥ's footnotes are the second reading (Eisa, 2026-12-01).** Supersedes
  "al-Futūḥ first" (below). Measured before deciding: the row-derived farsh of sūrahs 7-9 was about ten times noisier
  against KFGQPC than the book-sourced farsh of 1-6 (13-16 sure placements wrong in about 1,536, about 10% of pairs only
  `maybe`; 1-6 from the books: a handful wrong in about 4,000); the filler is circular (the engine's uṣūl decides the
  row the farsh is then read from); and rows as the source leave the twelve riwāyāt KFGQPC doesn't publish with no
  independent check. The plan:
  1. Pilot on 1-6, no model tokens: al-Futūḥ's footnotes against the books' farsh per (place, rāwī)
     (`checks.futuh.footnote_pilot`; done 2026-12-01, below).
  2. Coverage check of the books, no model tokens: every matn verse of the farsh chapters whose commentary produced no
     row (`pipeline.coverage`; done 2026-12-01, below).
  3. The remaining farsh chapters of al-Wāfī (pp. 270-383) and al-Īḍāḥ (pp. 256-395) with the existing pipeline and
     prompts, one session per batch of sūrahs; per batch: anchor, coverage check, compare with the footnotes,
     vowel-aware KFGQPC check. al-Budūr is not extracted for 7-114, only looked up where the other two disagree.
  4. Option text from the footnote's bracketed word where footnote and books agree; a model writer only where no
     footnote gives the word.
  5. Settled without Eisa: footnote and books agree. Sent to him with both pages: they disagree, or only one states
     the place and KFGQPC can't confirm it. **al-Wāfī still wins a disagreement** unless he rules otherwise.
  6. al-Futūḥ's rows are a test only: `checks.futuh.readings` stays; **`checks/futuh/fill.py` and
     `checks/futuh/farsh_futuh.py` are frozen** (no new work; `strict_same` moved to `checks/futuh/farsh_text.py`, re-exported);
     **`data/farsh_futuh/` (sūrahs 7-9) is provisional** and is deleted when the books reach those sūrahs.
- **al-Budūr is a targeted third reading per batch, not extracted in full (Eisa, 2026-12-02).** Every batch looks it up for
  the footnote pilot's differing places and the places only the books state: `checks.budur_lookup` finds the sentences (no
  model call), a Sonnet reader (`pipeline/prompt_budur.md`, al-Budūr's terms page first) gives each a verdict in
  `pipeline/out/budur_verdicts/`, and `pipeline.batch --after` sorts them: al-Budūr with the books (settled without Eisa),
  with the footnote against the books (to Eisa, with the three pages), something else or not found (to the auditor). No
  reading changes on the strength of this stage alone.
- ~~al-Futūḥ first for sūrahs 7-114 (Eisa, 2026-11-28).~~ **Superseded 2026-12-01** (above). It said: the three-book batches
  cost too much (~2.4M Sonnet tokens for 4-6; ~15M at that rate for the rest), so farsh for 7-114 would come from al-Futūḥ's
  rows and footnotes with labels filled by the engine's uṣūl, the books searched only where it disagrees. Still true from it:
  **where al-Futūḥ and al-Wāfī disagree, al-Wāfī wins** (e.g. 6:33 يحزن). The cost is why step 3 above extracts only al-Wāfī
  and al-Īḍāḥ, not al-Budūr.
- **al-Futūḥ's labels (Eisa, 2026-11-29**; they still govern the row test (`checks.futuh.readings`, `fill_check`); examples with crops: build/futuh_examples/index.html, rebuilt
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

## Where we are (2026-12-02)

- **Thaw: `ya_idafa_hijr_anni_unplaced` fixed (2026-12-03, Eisa's approval through the orchestrator; uncommitted).** أَنِّيٓ 15:49:3
  (نَبِّئۡ عِبَادِيٓ أَنِّيٓ أَنَا) now reads with fatḥ for Qālūn, Warsh, al-Bazzī, Qunbul, al-Dūrī, al-Sūsī, Ibn Wardān, Ibn Jammāz
  (8 ruwāt, one word each); the other 12 sākin as before. The table was right: the PINS slot list of «ربي أحسن» names 15:49:3, and two
  run rules dropped it as the neighbour of عِبَادِيٓ 15:49:2: `pipeline.anchor` (`anchor()`: a pinned slot is now kept) and
  `mushaf_data.usul_tables._ya_places` (its run rule removed; anchor stores yāʾ words alone since 2026-12-02 and no other entry
  has two places side by side, checked). `unify_gaps.apply()` + `unify_merge`: data/usul/ya_idafa.yaml gains `'15:49:3'` only. Pages
  read again: wafi 185-187 (أني أنا not among the exceptions), idah 161-162, 167-168 (Abū Jaʿfar as Qālūn; Yaʿqūb sākin; Khalaf as
  Ḥamzah, sākin). The entry's `note` and `places` now agree in full. Checks: `checks.api --surah 1..15 --no-cache` 272,894 / 273,140,
  open 0 (15: 6 → 0); `checks.usul_debt` open 0, unread 0; `checks.usul_listed` ya_idafa 0 open (the 592 pairs in 44 entries of other
  tables are `usul_listed_open_after_thaw`'s); tools/test.py OK (2 min 14 s). The auditor ran `pipeline.batch --surah 14 15 --after --thaw "ya_idafa 15:49:3, Eisa 2026-12-03"` (the session's permission check had refused it): guard 1, sūrahs 1-13 against daba7b6, 0 words changed; the engine's yāʾ places, whole Qurʾān, 261 → 262 (15:49:3 added, none removed). New open problem `ya_idafa_fussilat_rabbi_on_ila`: «إلى ربي إن» is stored
  at إِلَىٰ 41:50:18, not رَبِّيٓ 41:50:19 (same run rule; sūrah 41 not built). Time: about 25 minutes, no Sonnet tokens.

- **Batch 4: sūrahs 14-15 (Ibrāhīm, al-Ḥijr) under the freeze, no `--thaw` (2026-12-03, uncommitted for the auditor; notes:
  side-session notes `batch4.md`).** By Next steps 2. Pages: wafi 301-305 (301 إبراهيم, 303 الحجر, 305 النحل); idah 287-290 (one
  chapter «ومن سورة إبراهيم إلى سورة الكهف» from 287, al-Ḥijr's sub-heading on 289, al-Naḥl's on 290); `farsh_class.CHAPTERS` 014-015.
  Three Sonnet readers (wafi 302-303, 304-305; idah 288-290), one writer (18 cases), one al-Budūr reader (22 places). data/farsh_books
  014: 20 places, 015: 22; text cases 917 in all (14-15: k873-k917, 18 written, 27 filled), 0 problems, 1 new `wanted` (k892, Hishām's
  أفئدة with the yāʾ: wafi 303 says «ياء ساكنة بعد الهمزة المكسورة», no spelling).
  - **Results:** KFGQPC 14-15 **11,846 / 11,868; of the 22 that differ 16 explained, 6 open, all 6 the documented problem
    `ya_idafa_hijr_anni_unplaced`** (أنّي 15:49:3, six ruwāt); 4 unaligned (Qālūn's and al-Sūsī's verse division in al-Ḥijr). 1-13
    unchanged: 261,042 / 261,272, open 0. Coverage of wafi 301-305 and idah 287-290 open 0 (batch 3's pages still 0). Pilot: both state 27
    places; pairs agree 210, agree_inferred 266, aspect 2, differ 20, maybe 12; only the footnotes 5, only the books 22. Guard 1 (1-13
    against HEAD): 0 words changed; guard 2: 0; guard 3 on 14-15: 0 of every kind. `checks.usul_debt` 14-15: open 0, unread 0 (was 4:
    فأسر 15:65 for Nāfiʿ's and Ibn Kathīr's ruwāt, closed as farsh by wafi 292's rows, which name al-Ḥijr), "a letter differs, no farsh
    place" 6 (the documented problem). Frozen set unchanged against adf0add (`python3 -m pipeline.usul_freeze --base adf0add`). Tests 349 OK.
    Listed rows pending for 14-15 applied by combine (wafi 234 نبشرك بغلام 15:53; idah 232 فاصدع 15:94; idah 212 سبلنا 14:12); neither
    sūrah has a repeated-istifhām pair.
  - **Farsh fixes from the page** (rows in pipeline/out with a `note`; `UNPIN` in pipeline/farsh_books.py): **ما ننزل الملائكة 15:8**: wafi
    303's prose names Ḥafṣ alone for the nūn, but its verse's codes «عن شائد» are ع Ḥafṣ and ش Ḥamzah and al-Kisāʾī (wafi 25 «وذو النقط شين
    للكسائي وحمزة») and the prose's «مع القارئين بالنون» is plural: Ḥamzah's and al-Kisāʾī's ruwāt moved to Ḥafṣ's row (Khalaf al-ʿĀshir
    follows as his aṣl); al-Budūr 175 «قرأ حفص والأخوان وخلف بنونين … ونصب الملائكة» agrees. The reader had no rows for الملائكة (15:8:3,
    rafʿ / naṣb: KFGQPC's six showed it): added from the same quotes, and wafi 304's repeat of Shuʿbah's ما تنزل became his rafʿ row.
    **بميت 14:17:12**: the «الميت» / «ميت» rows (wafi 232, idah 204, 205) reached وما هو بميت, which wafi 232 excepts by name («وما لم يمت للكل
    جاء مثقلا … نحو: وما هو بميت»): unpinned. The ليضلوا fatḥ rows moved from p302's file to p303's (their sentence is wafi 303's first
    line). Texts fixed here: k890 خلال 14:31 (Ibn Kathīr's and Abū ʿAmr's خِلَٰلَ: the writer's note said fatḥah, the text had none) and
    k909 تبشرون 15:54 (al-Bazzī's and Qunbul's تُبَشِّرُوٓنِّ with the maddah before the doubled nūn, as k273 writes وَٱلَّذَآنِّ).
  - **Explained (data/kfgqpc_explained.yaml), +7 words, all existing groups:** `kfgqpc_muqattaat` الٓر 14:1, 15:1 (Qālūn, Warsh);
    `kfgqpc_tokens` al-Sūsī's split أَوَلَمۡ 14:44, 15:70; `kfgqpc_susi_sura_end_idgham` ٱلۡأَلۡبَٰبِ 14:52 (Ibrāhīm's last word into the
    basmalah, as 13:43); `kfgqpc_missing_vowel` al-Sūsī's مِّن اَ۬لنَّاسِ 14:36 (the same print has مِّنَ اَ۬لنَّاسِ at 14:37).
    data/coverage_explained.yaml: 2 items (wafi 304's «قرأ ابن كثير بتشديد نون» restated by the next statement's summary; wafi 305's running
    head, al-Ḥijr's yāʾāt list and al-Naḥl's heading).
  - **al-Budūr:** 22 places; 19 confirm the books, 2 not found (وهو 14:4 and بيوتا 15:82: al-Budūr states them only at the word's earlier
    places, budur 40, 99, 119, as the books' «حيث وقع» rows), 1 sorted "to Eisa" that is not a disagreement: **جزء 15:44** (budur 176:
    Abū Jaʿfar «بحذف الهمزة وتشديد الزاى»). The books give it in al-Īḍāḥ's uṣūl (idah 110 «جُزْءٌ مَّقْسُومٌ في الحجر [٤٤]»), carried by
    data/usul/hamz_mufrad.yaml, and the engine reads جُزّٞ for both ruwāt; the sorter compares the farsh option only. Books, footnote,
    al-Budūr and the engine agree; nothing for Eisa. Unlike batch 3, no al-Budūr verdict found an error in the table.
  - **Uṣūl problem documented instead of fixed (1; the file has 14):** `ya_idafa_hijr_anni_unplaced`: data/usul/ya_idafa.yaml's entry «ربي
    أحسن» (yāʾ al-iḍāfah before a hamzah maftūḥah) lists 15:49:3 in its `note` but its `places` stop at 15:49:2, so أَنِّيٓ is read sākin
    for all; wafi 305 lists «نبيء عبادى أنى أنا» among al-Ḥijr's yāʾāt; KFGQPC's Qālūn, Warsh, al-Bazzī, Qunbul, al-Dūrī, al-Sūsī print
    أَنِّيَ. Found by the freeze ("a letter differs, no farsh place"). Fix (a thaw): add the place.
  - **Judgement calls:** (1) ما ننزل: the verse's codes and al-Budūr over the prose's single name (above). (2) Ruways's الله 14:2 (rafʿ
    at the start, khafḍ in waṣl, idah 287): the text is the waṣl reading, the start's rafʿ in the note (k874), as al-Budūr 171 puts it.
    (3) Hishām's أفئدة: two texts by khulf, the yāʾ form composed and marked `wanted`.
  - **Questions for Eisa:** none.
  - **Timings (wall, s):** readers 76, 71, 130 in parallel; writer 110; al-Budūr reader 167. The batch's own runs: first half 126, 81, 81
    (validate 0.1, combine 16.5, gate 5.7, text 0.7, guard 1 46.8, guard 2 3.7, freeze debt 6.8); second half 102, 94, 138 (the last:
    text check 6.4, coverage 6.5, pilot 6.6, KFGQPC batch 15.4, KFGQPC 1-13 39.6, guard 1 51.7, guard 3 2.5, freeze checks 4.4). Tests 112.
    Sonnet: readers 249,843 tokens, writer 92,085, al-Budūr 112,151: **454,079 tokens** (batch 3: 516,345). The session from 02:45 to
    03:10: **about 25 minutes** (batch 3: about 45).
- **The verification cycle made fast (2026-12-03; an engine refactor under an audited thaw, no reading changed; uncommitted for the
  auditor; notes: side-session notes `fast-verify.md`).** Eisa: a full verification after an uṣūl fix took about 20 minutes; fixed in
  the algorithm, in Python (no C++, no new dependency, no table in data/ touched, no qirāʾāt fact added or changed).
  - **What changed.** (1) **A switched choice reruns only what it reaches.** `usul.apply`'s loop body is now `usul._step` (one word:
    it reads and writes only the word, the one before and the one after, and reads the choice by `get`) and `_madd_lazim_across` is
    `_madd_pair` per pair. `mushaf_data/switches.py` records the default reading's walk once (`trace`) and, for another choice,
    reruns from each step that asked for a changed key until the texts the next step starts from are the default's again
    (`switched`). `Mushaf.switches(rawi, ref, stop)` gives each choice's texts as their difference from the default (a `farsh:` or
    `waqf` choice is still read whole); `Mushaf.read` is the same code split in two (`_prepare`, `_resolve`). `checks.api.candidates`
    uses it, so checks.api, checks.usul_debt, guard 1 and `gate._UsulOnly` do. (2) **`api._span`** scanned the rāwī's whole
    projection for every new reference (94% of checks.usul_listed, most of guard 3): now a bisect on the projection's (sūrah, āyah)
    keys, built once per rāwī (the plain scan stays for a projection out of order; none is). (3) **A result cache**
    (`mushaf_data/cache.py`, build/cache/): checks.api's (and so checks.usul_debt's) result per (rāwī, sūrah) and guard 1's snapshot
    per (rāwī, sūrah), keyed on one hash of the bytes of every file under data/, sources/, books/, mushaf_data/, checks/, pipeline/,
    tools/ and the Python version (guard 1's base tree: its own files and pipeline/usul_guard.py). Any change anywhere is a miss for
    everything, so no entry can be stale; written to a temporary file and renamed, so the process pool never reads half a file.
    `--no-cache` on checks.api, checks.usul_debt and pipeline.usul_guard (or `MUSHAF_NO_CACHE=1`); `python3 -m mushaf_data.cache
    clear`. (4) Cheap wins: checks.kfgqpc's `norm`, `key`, `skel` cached (pure functions of a word); one check reads its default
    reading once (it was read three times); checks.usul_listed keeps an āyah's reading for the next entry at the same āyah.
  - **Not done: provenance (task step 2).** Guard 1's attribution asks whether putting one file back restores a word. A record of
    which table entry gave a rule's wujūh answers another question: the engine's code, the spine, counts.yaml and categories.yaml reach
    every word through detection, which no per-rule record covers, and a change can need two files together. Its report would
    differ, so the step was dropped rather than accept a different output. checks.usul_listed did not need it either: its cost was the
    span scan.
  - **Proof.** `tools/golden.py take --label before` was taken from a copy of ab84182 before any edit; `MUSHAF_NO_CACHE=1 python3
    tools/golden.py take --label after` from the working tree. Per rāwī and sūrah, all 20 × 114: the sūrah read with marks, read to
    its end, `choices`, `candidates` per slot, and every reading `candidates` asks for, each read whole; the after run also asserts,
    for each, that `Mushaf.switches` gives the whole read's texts. Then the checks' full outputs: checks.api 1-13 and 14-114 with
    every row, checks.usul_debt (114), checks.usul_listed, checks.counts, checks.farsh --books 12 and 13, guard 1 over 1-13, guard 3
    on 12-13, gate.footnote_lists 12-13. `python3 tools/golden.py compare before after` → **IDENTICAL**; with the cache on, cold and
    warm (`cache_cold`, `cache_warm`) → IDENTICAL too. Guard 1 with an attribution (a throwaway copy with Qālūn's silah_mim order
    swapped: 2,833 words of 1-13 changed, put to data/usul/silah_mim.yaml): the report and JSON the same before and after. Tests:
    `tools/test.py` 349 OK (tests/test_switches.py new: switches against whole reads, the span against the scan, the cache against
    a changed input).
  - **Timings** (8 cores, wall seconds; before = ab84182; cold = no cache):

    | command | before | after, cold | after, cache warm |
    |---|---|---|---|
    | `tools/test.py` | 85 | 74 | — |
    | `checks.api` 1-13 | 31 | 20 | 1 |
    | `checks.api` 14-114 | 40 | 20 | 1 |
    | `checks.usul_debt` (114) | 76 | 38 | 6 |
    | `checks.usul_listed` | 229 | 38 | 38 (not cached) |
    | guard 1, 1-13, no frozen word changed | 49 | 47 | 9 |
    | guard 1, 1-13, one changed file attributed | 58 | 54 | 9 |
    | guard 3, 12-13 | 21 | 6 | 6 |
    | **cycle** (tests, api 1-13, debt, guard 1, listed) | **470** | **217** | **~130** |

    The floor is the engine's detection (`usul._detect`, about 1 s per rāwī on al-Baqarah), paid once per (rāwī, sūrah): guard 1
    reads 260 of them (20 ruwāt × 13 sūrahs) and gains almost nothing from (1); its per-file attribution re-reads, once per changed
    file, the (rāwī, sūrah) pairs whose words changed, so a thaw touching several files over every rāwī still costs one guard (about
    45 s) per file. The tests' floor is their own slowest modules (test_engine_gaps_susi, about 50 s alone). Not cut further without
    restructuring the engine (detection per word with a memo), which this task ruled out.
  - **The frozen set** gains `mushaf_data/switches.py` (a new engine file: it gives the checks their switched texts). Regenerate and
    compare the golden snapshot after any engine change meant to change no reading (tools/golden.py's docstring: `before` from a
    copy of the base, `after` with the cache off, then `compare`).
- **The documented uṣūl problems fixed (2026-12-02, after 95fbd07; the orchestrator's audited thaw, Eisa: before batch 4; uncommitted
  for the auditor).** Every `pipeline.batch` run of this work used `--thaw "orchestrator: fixing data/usul_problems.yaml, 2026-12-02"`.
  - **The freeze's blind spot closed** (`pipeline/usul_freeze.py`, `checks/usul_debt.py`, tests `tests/test_usul_freeze.py` 23): after
    the writers the batch also stops on an open `checks.api` row of its sūrahs that neither data/kfgqpc_explained.yaml nor an open or
    ruled problem covers; `checks.usul_debt` reports apart, and stops on, "a letter differs, the sūrah built, no farsh place at the word"
    (before the fixes: 11 rows at 8 words, exactly batch 3's الذيب, رؤيا, مزجاة; now 0).
  - **Per entry (data/usul_problems.yaml: 10 fixed, `commit: pending commit`, each with its `fix`; 3 open):**
    - `ibdal_sakin_dhib_warsh`: wafi 99-102 read whole; v. 9 «ووالاه في بئر وفي بئس ورشهم وفي الذئب ورش والكسائي فأبدلا»: Warsh added to
      «الذئب»; every other word of those pages was already in its entry with its ruwāt (Warsh's بئر، بئس and the إيواء words, al-Sūsī's
      five exceptions and بارئكم, Shuʿbah's لؤلؤ, يلتكم).
    - `imala_ruya_abu_amr`: wafi 149 (the feminine alif of «فعلى مثلث الفاء … يقلل للبصري»), wafi 150 (الرؤيا among the fuʿlā words),
      budur 160 «رؤياك … بالتقليل للبصري وورش بخلف عنه», 164 and 167 (رؤياي، للرؤيا the same): a new entry, al-Dūrī and al-Sūsī taqlīl at
      the seven places (12:5, 12:43 ×2, 12:100, 17:60, 37:105, 48:27). The pages agree; nothing for Eisa.
    - `imala_mizjah_warsh`: budur 167 «ومزجاة … بالإمالة للأصحاب والتقليل لورش بخلف عنه», wafi 148 (Warsh's fatḥ and taqlīl in every alif
      Ḥamzah and al-Kisāʾī tilt, not after a rāʾ): a new entry (pinned 12:88): Ḥamzah's two, al-Kisāʾī's two and Khalaf al-ʿĀshir
      imālah (idah 140-141 do not list it among his departures), Warsh [fatḥ, taqlīl] (his dhawāt al-yāʾ order).
    - `hadhf_damm_listed_not_applied` and the class: the engine now reads hadhf_damm's listed places (and at a stop: «في الحالين», idah
      108-109 notes); the hamzah on a tatweel is seen by the detector and the transform (56:72 ٱلۡمُنشِـُٔونَ had been missed by the
      general rule too); the maḍmūmah after a fatḥah keeps the fatḥah and the wāw goes sākin (idah 108 «يَطَوْنَ مثل يَرَوْنَ»).
    - `hamzatayn_single_hamza_not_applied`, `hamzatayn_repeated_istifham_entries`: the orchestrator's call, farsh: the four entries
      (أعنك لأنت يوسف; العنكبوت; النمل; الواقعة / أول الذبح) retired with a note in hamzatayn.yaml; the Durrah's readings of all eleven
      pairs from idah 94 are farsh `EXTRA` rows (Abū Jaʿfar khabar then istifhām in nine, the reverse at the first of al-Ṣāffāt and at
      al-Wāqiʿah; Yaʿqūb istifhām then khabar in nine, the reverse at al-ʿAnkabūt, both at al-Naml; Khalaf his aṣl), placed by `PINS` per
      āyah when each sūrah is built.
    - `ya_zaida_raad_maab`: not ambiguous: idah 176's fourth «وإليه متاب [٣٦]» carries مآب's verse number, idah 179 «مآبي متابي», budur 171
      «مآب أثبت الياء فى الحالين يعقوب»: a new entry for Ruways and Rawḥ (written «وإليه مـٔاب», as the matcher reads the muṣḥaf's seat).
    - `idgham_saghir_akhadhat_feminine`: the entry pinned to its 17 places of the pronoun's tāʾ after a sākin dhāl (the 14 feminine
      أَخَذَتۡ / ٱتَّخَذَتۡ dropped; a second key for the same entry in `anchor.PINS` had silently overridden the first: merged).
    - `ya_idafa_misanchored_places_stored`: `anchor.ya_idafa_places` stores only what the engine reads (a run's first word ending in a
      yāʾ): the 213 neighbours dropped, no reading changes.
    - `warsh_alan_badal_lengths`: «آلآن» (10:51, 10:91) and «الآن جئت / حصحص» (2:71, 12:51; the OCR's «جنت» had missed 2:71) placed, and
      the engine reads the badal table's entries that give more than qaṣr. **Judgement call (for Eisa):** wafi 77 «بعض أهل الأداء عن ورش
      استثنى … آلآن … فمنع التوسط والمد فيها وأوجب فيها القصر», the others the three: Warsh [qaṣr, tawassuṭ, ṭūl] at آلآن, qaṣr first,
      the one length both views allow (the table had qaṣr only, the «بعض» view, unplaced).
    - Left open: `jaa_al_ishba_spelling` (no page or print settles the ishbāʿ wajh's spelling), `idgham_kabir_list_misses` (needs al-Budūr's
      nine list pages read from the PDF images; not done), and `usul_listed_open_after_thaw` (the sweep's remainder, below).
  - **The sweep (`checks/usul_listed.py`, new; tests `tests/test_usul_problems_fixed.py` 16):** for every listed entry with places, each place and each rāwī it
    names, the word read through the API (waṣl; at a stop for the waqf tables) and sorted. **Before the thaw's fixes** (build/usul_listed_0):
    4,553 open (place, rāwī) pairs in 189 entries (most of them the check's own noise until it learnt the kinds below). **Final**
    (build/usul_listed.md, 5 min): 379 entries, 5,840 places, 22,875 pairs: applied 7,791; Ḥamzah's and Hishām's waqf forms 664; the Ḥafṣ
    text anyway 6,139; context words of a quoted phrase and misanchors the engine's own filters drop 1,630; a table with no detector
    (idghām ṣaghīr across words, tarqīq, taghlīẓ, the hāʾ al-taʾnīth, waqf on the rasm, nūn sākinah: Next steps 4) 6,200; **open 592 pairs
    in 44 entries**, none a KFGQPC difference in 1-13, documented as `usul_listed_open_after_thaw` (four kinds: anchoring noise, unbuilt
    sūrahs' words without a detector, readings the farsh carries, Khalaf ʿan Ḥamzah's waqf ḍamm in عليهم). Exit status 1 while any is open.
    Fixed from the sweep beyond the entries: **every yāʾ zāʾidah kept «في الحالين» had been dropped at a stop** (the API skipped listed
    occurrences on the stop word: Yaʿqūb's ruʾūs zawāʾid, Ibn Kathīr's ٱلۡمُتَعَالِ…; now kept, `api.BOTH_STATES`), and **Abū Jaʿfar's
    tas-hīl of the second hamzah in إسرائيل and كأين** (idah 112, 50 places, 1-13 included: the entry's wajh `tashil_thaniya` was missing from
    the engine's vocabulary, so taḥqīq was read). Not carried: idah 112's tawassuṭ and qaṣr of the madd before that eased hamzah (no
    category for a madd before an altered hamzah).
  - **Guard 1 (1-13 against 95fbd07, with attribution):** 575 words changed (text 91, other texts 1, rules only 483), each put to its file
    (12.3 min; build/thaw_guard_final.md). Text: Abū Jaʿfar's ḥadhf at every hamzah on a tatweel the detector had missed, idah 108's own
    list «أنبئوني، ليواطئوا، أن يطفئوا» among them (أَنۢبُونِي 2:31, نَبُّونِي 6:143, يُطۡفُواْ 9:32, لِّيُوَاطُواْ 9:37, أَتُنَبُّونَ 10:18,
    وَيَسۡتَنۢبُونَكَ 10:53, تُنَبُّونَهُۥ 13:33), and his listed words (يَطَوۡنَ 9:120, مُتَّكٗا 12:31, خَٰطِينَ 12:29, 12:91, 12:97); his tas-hīl in
    إسرائيل and كأين (idah 112; 48 words, both ruwāt, 1-13); Abū ʿAmr's taqlīl in رؤيا (12:5, 12:43 ×2, 12:100); مزجاة 12:88 (al-Aṣḥāb imālah, Warsh's taqlīl the
    other text); Warsh's ٱلذِّيبُ 12:13, 12:14, 12:17; Yaʿqūb's مَـَٔابِۦ 13:36. Rules only: the hadhf_damm, badal and ya_zaida labels now on
    their words for every rāwī (their case's wajh), the idghām label gone from the 14 feminine أَخَذَتۡ. Two words the guard listed are
    gone since (Yaʿqūb's وَإِلَيۡهِ 13:36:24 had taken the مآب entry's yāʾ: the entry now quotes the word alone and is pinned, checked
    directly).
  - **Checks:** `checks.api` 1-13: 261,042 / 261,272, **open 0** (12-13's 11 closed: 7 now agree, 4 al-Sūsī prints of رؤيا
    explained as `kfgqpc_susi_ibdal_small_waw`); `checks.usul_debt`: uṣūl-only open 0, "a letter differs, no farsh place" 0 (was 11);
    `checks.counts` 0 problems; `unify_gaps.apply()` + `unify_merge` stable on a second run; tests 344 OK (`tests/test_usul_freeze.py` 23,
    `tests/test_usul_problems_fixed.py` 17; `tests/test_cases.py`'s «ٱلذِّئۡبُ isn't Warsh's» corrected to wafi 102). `pipeline.batch
    --surah 12 13 --after --thaw …`: KFGQPC 12-13 open 0, guard 3 0, every uṣūl difference documented; the thaw banner names the frozen
    files and the 384 frozen words this thaw changed. Frozen set: changed on purpose (data/usul badal, hamzatayn, ibdal_sakin,
    idgham_saghir, imala, ya_idafa, ya_zaida; pipeline/unified the same five; mushaf_data api, usul, usul_tables; pipeline/anchor.py,
    unify_gaps.py).
  - **Questions for Eisa:** (1) Warsh's آلآن: [qaṣr, tawassuṭ, ṭūl] with qaṣr first (wafi 76-77), or qaṣr only, the «بعض» view the
    table had? (2) جاء آل's ishbāʿ wajh (wafi 94): spelt with a maddah until a page or print decides.
- **The uṣūl freeze made real, and batch 3: sūrahs 12-13 (Yūsuf, al-Raʿd) under it (2026-12-02, uncommitted for the auditor; notes:
  side-session notes `batch3-freeze.md`).** Eisa: every farsh batch had spent two hours and more changing uṣūl; the uṣūl are closed for
  all 114 sūrahs, so a batch must not change them, and an uṣūl problem becomes a documented problem.
  - **The freeze (`pipeline/usul_freeze.py`, `pipeline/usul_problems.py`, `data/usul_problems.yaml`, tests `tests/test_usul_freeze.py`
    20; Next steps 2.6 says how it works).** The frozen set is everything that decides an uṣūl reading: the task's list (data/usul/,
    pipeline/unified/, unify_gaps.py, unify_merge.py, anchor.py, mushaf_data/usul.py, usul_tables.py, cases.py, data/counts.yaml,
    data/constraints.yaml) and, after reading the code, what the engine also reads or runs on the way to a reading: data/categories.yaml
    and profiles.yaml (usul_tables reads them), place_wujuh.yaml and tahrir/ (the API's wujūh at a place and taḥrīr pairs), spine/ (the
    slots every rule is anchored to), open_sort.yaml and the other unify*.py builders (rerunning them rewrites data/usul), and the rest of
    the engine (generate, occurrences, waqf, constraints, profiles, counts, ruwat, spine, text, **api.py**: it applies the uṣūl to every
    text, farsh texts included, and picks the wujūh at a place; a farsh-engine change now needs a thaw). Not frozen: the farsh files and
    builders, the explained registers, the checks and the guards. `pipeline.batch` refuses to start (exit 2) on a changed frozen file and
    stops at the end of either half (exit 3) on a changed frozen word (guard 1), an undocumented open uṣūl-only row of `checks.usul_debt`
    on the batch's sūrahs, or (after the writers) an undocumented unread row or open guard-3 finding; `--thaw "reason"` passes, loudly.
    Guard 1 skips its per-file attribution when no frozen file changed: **90 s** on 1-11 (batch 2: 613 s on 1-9); the debt check 6 s.
  - **data/usul_problems.yaml seeded** (5 entries, each from a STATUS line still true of the engine on 2026-12-02): جاء آل's ishbāʿ
    spelling (wafi 94, no print), idgham_saghir's named entry on the feminine أخذت (14 slots; wafi 137, idah 131-132), Warsh's badal in
    آلآن (10:51, 10:91; wafi 77), the 12 idghām kabīr list misses (al-Budūr's OCR, build/mudgham_check.md), ya_idafa's 213 stored
    misanchors (no reading). **Left out on purpose:** the 29:2 mīm (closed in b4a9398: madd_lazim_haraka), Ruways's dropped-yāʾ hāʾ (the
    listed entry now has its 28 places), Shuʿbah's يَدِيٓ 5:28 (the engine has the maddah now), the يحكم ṣilah (the engine gives none),
    the 20:88 note (retired by the verse counts), the counts' khulf defaults (Waits on Eisa: a numbering question, no reading).
  - **Batch 3: sūrahs 12-13 (Yūsuf, al-Raʿd)**, by Next steps 2, under the freeze, **no `--thaw`** (wafi 293-301, idah 283-287; idah 286 is a
    blank page in the print; `farsh_class.CHAPTERS` 012-013; idah has one chapter «سورة يوسف والرعد»). Three Sonnet readers (wafi 294-297,
    298-301; idah 284-287), one writer (28 cases), one al-Budūr reader (32 places). data/farsh_books 012: 43 places, 013: 24; text cases
    872 in all (12-13: k804-k872), 0 problems, 4 new `wanted` (Ibn Kathīr's stop-only yāʾ in هاد، وال، واق, wafi 301).
  - **Results:** KFGQPC 12-13 **20,986 / 21,046; of the 60 that differ 49 explained, 11 open, all 11 documented uṣūl problems** (الذئب ×3,
    رؤيا ×7, مزجاة ×1; below); 2 unaligned (al-Sūsī's verse division at 13:41-43). 1-11 unchanged: 240,049 / 240,226, open 0. Coverage of
    wafi 293-301 and idah 283-287 open 0 (8 items explained; batch 2's pages still 0). Pilot: both state 51 places; pairs agree 586,
    agree_inferred 284, aspect 40, partial 7, differ 24, maybe 16; only the footnotes 20, only the books 39. Guard 1 (1-11 against HEAD):
    0 words changed; guard 2: 0 entries; guard 3 on 12-13: 0 of every kind (feature_changed 2, info). `checks.usul_debt` 12-13: open 0,
    unread 0 (was 5: 12:47 دأبا al-Sūsī, 12:90 and 13:5 the istifhām pairs, all closed as farsh), farsh-like 60. Frozen set byte for byte as
    at a9c6a3a (`python3 -m pipeline.usul_freeze --base a9c6a3a`). Tests 325 OK (tests/test_usul_freeze.py 20).
  - **Farsh fixes from the page** (rows in pipeline/out with a `note`; `PINS`, `UNPIN`, `FORMS`, `EXTRA` in pipeline/farsh_books.py):
    يا أبت (wafi 293) and يا بشرى (wafi 294-295) rows rejected by `validate` (the word not among `words`) or unplaced: written as Ḥafṣ spells
    them (يأبت، يبشرى; آيات للسائلين for Ibn Kathīr's «آية», wafi 293 «الولا» = 12:7); حاش لله «معاً … في موضعين» (wafi 295) and «في الموضعين
    [٣١، ٥١]» (idah 284) pinned to both; **مِتُّم / مِتۡنَا (wafi 239, idah 227, «حيث وقع») had reached لُمۡتُنَّنِي 12:32** (the verb of blame):
    unpinned; **الأكل 13:4 and أكلها 13:35** (wafi 223-224: Nāfiʿ and Ibn Kathīr iskān everywhere, Abū ʿAmr too where the feminine pronoun
    follows): the reader had no row for «في الأكل», and wafi 224's أكله row (Abū ʿAmr ḍamm) had reached أُكُلُهَا: a row added from wafi 224's
    own words, the أكله row unpinned there, wafi 223's and idah 210's أكلها given the feminine-pronoun form for sūrah 13 (`FORMS`); KFGQPC's
    four prints and al-Budūr 168, 171 agree. **The Durrah at 12:90 and 13:5** (al-Īḍāḥ states them in its uṣūl, its farsh is silent, and the
    aṣl fill had given Abū Jaʿfar Nāfiʿ's and Yaʿqūb Abū ʿAmr's): `EXTRA` rows from idah 90 (Abū Jaʿfar's khabar in أئنك لأنت يوسف «كابن
    كثير») and idah 94 (al-Raʿd: Abū Jaʿfar khabar then istifhām, Yaʿqūb istifhām then khabar, Khalaf his aṣl), as batch 2 did with idah
    120-121. Texts fixed here: ونخيل 13:4 (the writer had lost the khāʾ), يوحى 12:109 (ى, and the maddah before إليهم as the spine writes a
    munfaṣil), هيت for Nāfiʿ (هِيتَ), بشراي (Warsh's taqlīl group, wafi 295; the writer had left it to the uṣūl, which do not reach an alif
    with a yāʾ after it), k839 (12:90) written here.
  - **Explained (data/kfgqpc_explained.yaml), +23 words:** existing groups (the eased hamzah with no seat 12:90, 13:5 ×2; الٓر / الٓمٓر;
    the alif seat with U+06EC 12:43, 12:76; التي; فرّطتم's shaddah; al-Sūsī's split أَوَ 13:41) and three new: `kfgqpc_qunbul_waqf_ya` (KFGQPC's
    Qunbul prints Ibn Kathīr's stop-only yāʾ, wafi 301, 5 words), `kfgqpc_susi_sura_end_idgham` (al-Raʿd's last word merged into the
    basmalah, 13:43; the engine joins nothing across sūrahs, Decisions 7b), `kfgqpc_decomposed_hamzah` (al-Dūrī's تأمنا spelt alif + U+0654).
    data/coverage_explained.yaml: 7 new items (the two yāʾāt verses, «وما كرر استفهامه» whose prose is on wafi 299, Ibrāhīm's heading on
    wafi 301, the هيت summary, the qalb's word list); two stale "pending" items removed, p293 v16's reason corrected (it is Hūd's yāʾāt).
  - **al-Budūr:** 32 places, 28 confirm the books, 1 not found (12:82 وسل: budur 166 lists the word without a reading; idah 120-121, wafi
    245 «حيث وقع» stand), **3 sided with the footnote against the books (12:90, 13:4, 13:35): not for Eisa: each was the table's error and is
    fixed from the books' own pages above** (idah 90; wafi 223-224), so books, footnote, al-Budūr and KFGQPC now agree.
  - **Uṣūl problems documented instead of fixed (7 found by this batch; the file has 12):**
    `hadhf_damm_listed_not_applied` (Abū Jaʿfar's ḥadhf at 17 listed places, idah 108-109, among them متكأ 12:31, خاطئين 12:29/91/97 and
    يطئون 9:120 in a frozen sūrah), `ya_zaida_raad_maab` (Yaʿqūb's yāʾ in مآب 13:36: idah 176 prints «متاب [٣٦]», idah 179 «مآبي متابي»),
    `hamzatayn_repeated_istifham_entries` (the table's «العنكبوت» entry sits on ٱلۡعَنكَبُوتِ 29:41; the case reads nothing; wafi 298-300 vs idah
    92-94: farsh or uṣūl for the later sūrahs is the orchestrator's call), `hamzatayn_single_hamza_not_applied` (12:90's listed single_hamza
    for Abū Jaʿfar never applied; the farsh now carries it), `ibdal_sakin_dhib_warsh` (wafi 102 gives Warsh ٱلذِّيبُ; the entry omits him;
    KFGQPC agrees with the page), `imala_ruya_abu_amr` (KFGQPC's Dūrī and Sūsī print taqlīl on رؤيا; wafi 150 lists الرؤيا among the fuʿlā
    words; the engine reads fatḥ: not read further), `imala_mizjah_warsh` (budur 167 Warsh's taqlīl bi-khulf in مزجاة; no case detects it).
    **How the last three were found:** `checks.usul_debt` counts a difference that changes a letter (al-Sūsī's wāw, Warsh's yāʾ) as farsh-like,
    so the freeze's debt check could not see them; only the KFGQPC check on the batch did. A follow-up for the orchestrator: let the freeze
    also stop on the batch's open KFGQPC rows (checks.api) that no entry documents.
  - **Judgement calls:** (1) بشراي: Abū Jaʿfar and Yaʿqūb in the fatḥ group, not with Warsh's taqlīl, where the aṣl fill had put them (their
    dhawāt al-yāʾ / al-rāʾ are fatḥ, idah 143-144; no page names this word for them). (2) Abū ʿAmr's three wujūh at بشراي: fatḥ first (wafi
    295 «وهو مفضل على الوجهين»), imālah and taqlīl one text (U+06EA, as KFGQPC's Warsh prints). (3) The repeated istifhām (wafi 298-300) taken
    as farsh, its eleven places listed rows applied as each sūrah is built (al-Wāfī puts it in al-Raʿd's farsh; al-Īḍāḥ in its uṣūl). (4)
    k833 درجات 12:76: Yaʿqūb drops the tanwīn here (idah 250 «احترز بقوله هنا عن موضع يوسف»). (5) Hishām's هيت: two texts, هِئۡتَ and هِئۡتُ
    (wafi 295; no print), fatḥ of the tāʾ first.
  - **Questions for Eisa:** none new; the three uṣūl entries that need a reading decision (رؤيا for Abū ʿAmr, مزجاة for Warsh, where the
    repeated istifhām lives) wait for the orchestrator's audit first.
  - **Timings (wall, s):** the batch's own run, first half validate 0.2, combine 25.8, gate 11.6, text 2.5, **guard 1 89.8** (1-11, no
    attribution; batch 2's guard 1 on 1-9 took 613), guard 2 4.1, freeze debt 6.0; second half text check 3.9, coverage 4.3, pilot 3.2,
    al-Budūr 10.6, KFGQPC batch 7.7, KFGQPC 1-11 31.0, guard 1 50.2 (cached base), guard 2 3.9, guard 3 20.6, freeze debt 6.8; each half
    about 2 min (the final reruns: 95 s and 124 s, guard 1 47 s each). Sonnet: readers 259,915 tokens (59, 131, 160 s, in parallel), writer 134,637 (253 s), al-Budūr 121,793 (153 s): **516,345
    tokens** (batch 2: 702,098). The session, Part 1 included, from 21:32 to 22:15: about 45 minutes (batch 2: about two and a half hours).
- **Verse counts for the whole Qurʾān; the ruʾūs al-āy read from them (2026-12-02, uncommitted for the auditor; Eisa's decision of
  the same day).**
  - **Sources** (fetched into books/ by `tools/fetch_books.py`: `faraid`, `bayan`, `murshid`; terms pages read first): al-Qāḍī's
    «نفائس البيان شرح الفرائد الحسان» (**faraid**, Aljam3 3509/8429; terms faraid 25-27; the main source): all seven counts (Madanī
    awwal, Madanī akhīr, Makkī, Baṣrī, Dimashqī, **Ḥimṣī**, Kūfī), the Ḥimṣī from al-Jaʿbarī's Taḥqīq al-Bayān (faraid 23), per sūrah the
    places and how many; no per-sūrah totals. al-Dānī's «البيان في عد آي القرآن» (**bayan**, 3482/8369; second witness): the six counts
    without the Ḥimṣī in its sūrah sections (bayan 139-298: totals per count, then each place), «الشامي» = the Dimashqī (bayan 81), the
    Ḥimṣī only in its own lists (bayan 97-98), and per-count lists of singular ends (bayan 88-113). «مرشد الخلان» (**murshid**, 4752/12419):
    a sharḥ of al-Farāʾid whose per-sūrah totals (from al-Itḥāf) were used as a third check.
  - **The table: `data/counts.yaml`** (built by `python3 -m pipeline.counts build` from five Sonnet readers' files in
    `pipeline/out/counts/`, brief `pipeline/prompt_counts.md`; the readers' helper `python3 -m pipeline.counts ayah|find|check`), loader
    `mushaf_data/counts.py` (`ends(count)`, `is_end(slot, count)`, `totals`, `places`). 114 sūrahs, al-Bayān's totals per count, **276
    differing places**, each a spine slot (the word before the verse end), the counts that end a verse there, cites (faraid and bayan
    pages), `khulf` where a book reports one within a count (11 places; `khulf_default` = the side the sūrah's total counts),
    `bayan_ends` where al-Bayān differs. Per count (ends the Kūfī lacks / Kūfī ends it lacks): Madanī awwal +57/−76, Madanī akhīr
    +59/−81, Makkī +67/−84, Baṣrī +48/−80, Dimashqī +65/−75, Ḥimṣī +75/−80.
  - **Arithmetic** (`python3 -m checks.counts`, report `build/counts.md`, tests `tests/test_counts.py`): every place anchors to one spine
    slot; the Kūfī ends exactly where the spine does; every sūrah's total closes for every count al-Bayān gives (one reread: Āl ʿImrān's
    two Madanī-awwal khulf places, below). Whole Qurʾān: **Madanī awwal 6217, Madanī akhīr 6214, Baṣrī 6204, Dimashqī 6226, Kūfī 6236**,
    each as faraid 26-27 states; **Makkī 6219** as bayan 81 «في قول المكيين» (faraid 26's 6210 is Ubayy's figure, bayan 81); **Ḥimṣī 6231**
    against faraid 26's 6232 (one short; not resolved, below). Murshid's totals agree with the table for every count but the Ḥimṣī (and
    two of its own wordings: al-Mulk, al-Naba's Makkī khulf).
  - **KFGQPC's prints** (each print's own verse ends, its words aligned to the spine): **Ḥafṣ and Shuʿbah the Kūfī** (114/114 sūrahs),
    **Warsh and Qālūn the Madanī akhīr** (114/114), **al-Bazzī and Qunbul the Makkī** (6220: they take the counting side of the Makkī's
    khulf at 73:15 and 78:40, and leave 91:14 فعقروها), **al-Dūrī and al-Sūsī the Madanī awwal** (6217; at Āl ʿImrān they follow Shaybah:
    3:92 counted, 3:97 not), not the Baṣrī. Every departure is a khulf place of the table, except al-Sūsī 71:26, where KFGQPC's al-Sūsī
    file leaves out «نارا» (its al-Dūrī file has it): a print-data slip, not a count.
  - **79:37 «فأما من طغى», resolved:** faraid 71 and bayan 263 agree with budur 337 and Ghayth: the Baṣrī, Dimashqī, Ḥimṣī and Kūfī count
    it, the two Madanīs and the Makkī do not. KFGQPC's al-Dūrī ends no verse there because it numbers by the Madanī awwal (and reads fatḥ
    there, the Madanī-awwal wajh), not because the Baṣrī leaves it.
  - **Ruʾūs al-āy from the table:** `cases.ras_ay(slot, count)`, `refine(…, count)`, `usul.detect(…, count)`; `mushaf_data/api.py`
    `RAS_COUNT`: Warsh by the Madanī akhīr, al-Dūrī and al-Sūsī by the Baṣrī (budur 203 «أرجح وعليه العمل»), each with the Madanī awwal as
    a second wajh where it adds one (`Occ.alt`, `Mushaf._occ_wujuh`; the place becomes its own choice `cat@slot`); everyone else by the
    Kūfī. **The hand-placed `ras_ay_count` entries (79:37, 20:131) and the 20:88 note are retired** (`pipeline/unify_gaps.py`, then
    `unify_gaps.apply()` and `pipeline.unify_merge`: data/usul/imala.yaml loses exactly those two entries). **Readings changed against
    HEAD: none** (guard 1 on the eleven sūrahs: no text, other text or wujūh changes; four rule labels only: 20:131:12 for Warsh, al-Dūrī
    and al-Sūsī imala_alif_tanith → imala_ras_ay, 79:37:3 for Warsh imala_ras_ay → imala_ya, same wujūh): the table reproduces cc10dfa's
    reading of budur 203, 207, 337 and ghayth-1 182, 300. Ḥamzah's and al-Kisāʾī's ruwāt and Isḥāq / Idrīs: no word changes under any
    count (checked: every differing place of the eleven sūrahs, all six other counts).
  - **Book disagreements** (the table keeps al-Farāʾid; both pages in the place's cite):
    1. 56:35 «إنشاء»: faraid 64 gives it to everyone but the Baṣrī; bayan 98 lists it among the Ḥimṣī's drops.
    2. 3:97 «مقام إبراهيم» (Dimashqī, Ḥimṣī, Abū Jaʿfar): faraid 33 only; bayan 143 says seven places and lists six.
    3. Khulf only in al-Bayān: 9:3 «من المشركين» (Baṣrī, bayan 160), 98:5 «الدين القيمة» (Dimashqī, bayan 282); 38:84 «والحق أقول»: faraid 55
       al-Jaḥdarī omits / Yaʿqūb and Ayyūb count (table: not counted, al-Bayān's total 85), bayan 214 likewise.
    4. 22:78 «المسلمين»: faraid 48 a Makkī khulf, counting preferred; bayan 190 the Makkī alone counts (no khulf).
    5. **The Ḥimṣī** (no rāwī reads by it): no per-sūrah totals in faraid or bayan; the table's whole is 6231 against faraid 26's 6232;
       Murshid's per-sūrah figures (from al-Itḥāf) differ in sūrahs 11, 13, 20, 39, 42, 47, 53, 56, 65, 73 and contradict its own
       explanation (al-Shūrā: Ḥimṣī 51 though it counts حم، عسق، كالأعلام with the Kūfī, murshid 157); faraid 39 gives مختلفين / عاملون
       (11:118, 11:121) to «دمشقهم» alone. Kept as al-Farāʾid reads; to be read again only if a Ḥimṣī use appears.
    6. faraid 25 (al-Qāḍī's introduction) names the Madanī awwal and the Baṣrī for knowing Warsh's and Abū ʿAmr's taqlīl, against his own
       budur 203 (Madanī akhīr for Warsh, «أرجح وعليه العمل»). The engine follows budur 203 (below, question 1).
  - **Not in scope, now possible:** per-riwāyah verse numbering. The table gives every count's verse ends over the spine, so a rāwī's
    muṣḥaf can be numbered once the count of his muṣḥaf is chosen; the milestone still needs: that choice per rāwī (question 2), a
    numbering layer in the API (āyah ids per count over Kūfī slots; spans like `2:255` read in whose numbering), the stop at a verse end
    by the rāwī's count (the API's default stop is still the Kūfī verse end), the khulf places' sides, and the rendering's verse marks.

- **After cc10dfa: the uṣūl debt's leftovers closed (2026-12-02, uncommitted for the auditor).** Verse counts left alone (a separate
  session builds per-count verse ends and redoes `ras_ay_count` and the 20:88 note).
  - **The twelve ruwāt KFGQPC does not print** (Hishām, Ibn Dhakwān, Ḥamzah's two, al-Kisāʾī's two, the Durrah six), at every rule and
    entry of cc10dfa: two Sonnet readers, each line against its page (terms pages first: wafi 23, idah 40-43, budur 11), reports
    `build/usul_debt_twelve_imala.md` (180 lines: confirmed 161, corrected 9 = 2 findings, not stated 10) and
    `build/usul_debt_twelve_yaat.md` (444 lines: confirmed 372, corrected 29, not stated 43; of the corrected, the "md only" lines were
    the brief's display of a case row the engine does not read). Each correction applied was re-read here on its page:
    1. **تلاها، طحاها، سجى، دحاها** (91:2, 91:6, 93:2, 79:30) are al-Kisāʾī's alone (wafi 144 v. 13, wafi 145; budur 336, 344 «إلا تلاها
       وطحاها فلهما فيهما الفتح»): **Khalaf, Khallād, Isḥāq, Idrīs fatḥ** (were imālah through the ruʾūs case); al-Kisāʾī's two imālah;
       Warsh at سجى his ruʾūs taqlīl (the Kisāʾī-list entry had given him fatḥ and taqlīl there). 16 readings.
    2. **رأى with a pronoun** (رَءَاكَ، رَءَاهُ…): new case, Ibn Dhakwān **imālah of both, or fatḥ** (wafi 260 «وخلف فيهما مع مضمر»); the
       others as before a moving letter.
    3. **تراءى 26:61 in waṣl:** Ḥamzah's imālah of the rāʾ (wafi 146; Khalaf, Khallād, Isḥāq, Idrīs); al-Kisāʾī's imālah of the hamzah is the
       stop's (wafi 147; budur 232): **Abū l-Ḥārith and al-Dūrī ʿan al-Kisāʾī fatḥ in waṣl** (were imālah of the hamzah).
    4. **Yaʿqūb keeps every Ḥirz zāʾidah in both states** (idah 174 «فيعقوب من الروايتين يثبت في الحالين جميع الياءات التي أوردها الإمام
       الشاطبي في الحرز»): every wafi-cited ya_zaida entry that did not name Ruways and Rawḥ now gives them kept_both (the engine had read an
       unnamed rāwī as dropped). **This changes built sūrahs** (deliberate, from the page): Ruways and Rawḥ gain the yāʾ at 2:186:9, 2:186:11,
       2:197:27, 3:20:8, 3:175:8, 5:44:27, 6:80:8, 11:46:12, 11:105:2 (18 words), and at every such place in 12-114 (الجوار، المناد،
       يهدين … budur 194, 287, 303 agree).
    5. **اللائي** (33:4, 58:2, 65:4 ×2): Abū Jaʿfar the hamzah eased in waṣl, the yāʾ dropped (idah 107 v. 34, 111-113; budur 253); Yaʿqūb
       the hamzah kept, the yāʾ dropped (idah 114): new wujūh `tashil_hadhf_ya`, `tahqiq_hadhf_ya`. At the stop (hamz_waqf, table only:
       the engine reads the stop's table for a final hamzah only): Ḥamzah's two tas-hīl with madd or qaṣr (budur 253, wafi 114), Hishām
       the hamzah (wafi 342). madd_hamz_mughayyar: a note that its qaṣr is Abū Jaʿfar's only (budur 253, idah 114, 121).
    6. **أأعجمي 41:44:** Abū Jaʿfar tas-hīl with idkhāl (idah 88; budur 284).
    7. **أن يؤتى أحد 3:73** (found by the guard, a pre-existing error in a built sūrah): only Ibn Kathīr reads the istifhām, «وقرأ الباقون
       بهمزة واحدة على الخبر» (budur 66; wafi 86); al-Īḍāḥ is silent, so the Durrah three as their aṣl (idah 40): **Ruways, Rawḥ, Isḥāq,
       Idrīs read أَن** (the case row had given them two hamzahs).
    8. أرجئه's entry had reached أَرۡجَآئِهَآ 69:17 (Abū Jaʿfar's ibdāl there, on no page): pinned to its words' places.
    Confirmed as the data has it: all 13 yāʾāt al-iḍāfah entries for the twelve (al-Īḍāḥ has no per-sūrah iḍāfah list: the general rule,
    idah 161-169), يس والقرآن, فيه مهانا, the ruʾūs cases otherwise, the imālah bullets. "Not stated" lines (53) are Isḥāq / Idrīs following
    Ḥamzah (idah 40, 43) and the Durrah where al-Īḍāḥ is silent: the data follows the stated aṣl rule.
  - **Yāʾāt lists, page by page** (Sonnet reader, build/usul_debt_yaat/c.json): al-Wāfī's farsh ends of the 70 search-only sūrahs have no
    iḍāfah or zawāʾid line (pages listed per sūrah; p. 370 «وليس في سورة الجمعة شيء من الفرش»); al-Īḍāḥ's farsh (pp. 274-395) has no
    per-sūrah yāʾ list at all (its yāʾāt are uṣūl, pp. 159-186). No new item.
  - **الٓمٓ before a ḥarakah not its own** (wafi 80-81): new engine category `madd_lazim_haraka` (a length feature, ishbāʿ / qaṣr), on
    data/usul/madd_lazim.yaml case 3 and its listed entry: **3:1-2 الٓمٓ ٱللَّهُ: both wujūh for all twenty** («جائزان لكل القراء»; the
    table had the row, the engine applied nothing: a rules-only change at 3:1:1 for every rāwī, no text); **29:1-2 for Warsh** after his
    naql, the others ishbāʿ (wafi 80 «لجميع القراء»; idah 85 the Durrah three «كأصولهم في المد اللازم»).
  - **Checks:** checks.api 1-11 open 0; `checks.usul_debt` open 0, unread 112 (63 s); tests 295 OK; guard 1 against HEAD (cc10dfa):
    22 words change their text in 1-11, each above (Ruways and Rawḥ's 18 zawāʾid, idah 174; Ruways, Rawḥ, Isḥāq, Idrīs at 3:73, budur 66),
    and 3:1:1 gains the madd_lazim_haraka rule for all twenty (rules only); nothing else (build/usul_guard/frozen_1-11.md); guard 3 0.

- **The uṣūl debt of 12-114 closed before batch 3 (2026-12-02, uncommitted for the auditor; Eisa's decision: finish the uṣūl for all
  114 sūrahs, then batches treat them as frozen).**
  - **The standing check: `python3 -m checks.usul_debt [--surah …] [--rawi …] [--show N]`** (tests `tests/test_usul_debt.py`). Every
    (rāwī, word) that differs from KFGQPC (checks.api; data/kfgqpc_explained.yaml set aside) is split: **uṣūl-only** (KFGQPC differs from
    Ḥafṣ's word by uṣūl only: `strict_same` and not a vowel against a vowel on the same letters, `footnote_pilot.same`), **farsh-like**,
    and two farsh labels for uṣūl-looking words: reached by a books' «حيث وقع» / listed farsh row already read (`farsh_row`, with its
    page) or the word is on its sūrah's farsh pages in al-Wāfī (`farsh_page`: a search hit on the folded letters, **not read**; plus a
    short hand list `FARSH_SEEN` read on its pages: أرأيت wafi 257, وسل wafi 245, ييأس wafi 297, al-Bazzī's tāʾāt wafi 224, زكريا 233, أنسانيه
    313, ءاتوني 315, يلتكم 217, المصيطرون 379, مناة 364, اللؤلؤ 324, وطئا 374, 40:26 وأن 354, 33:50 after النبيء 204). The uṣūl-only rows are
    grouped by `classify` kinds and the letters that differ (a consonant the rule doesn't touch abstracted), largest first, with
    examples: `build/usul_debt.md` (+ `.json`). All 114 sūrahs in 91 s wall (8 processes).
  - **Counts (12-114, eight ruwāt):** the orchestrator's split 1,280 uṣūl-only at 546 words → with the vowel-aware split 1,051 → less the
    general farsh rows 793 → **open 0, unread 112** (after the audit: the search-hit label no longer counts as closed). Now: differ
    5,006 (was 5,872), explained 314 (was 177), farsh-like 4,230, farsh rows 246, read as farsh on its page 102 rows at 57 words
    (`FARSH_SEEN`, `FARSH_SEEN_SLOTS`), **unread 112 rows at 47 words** (all of them a letter change of a named farsh word: أئنا / أئذا,
    يأجوج, أسر, لأهب, لؤلؤا, النشأة, اللائي, منسأته, مؤصدة, كفوا, سأل, ضيزى, al-Bazzī's لما / عنه …: left for their batches).
    1-11: KFGQPC open 0, unchanged.
  - **Engine / table rules added, each from its page** (`pipeline/unify_gaps.py: usul_debt_from_the_page`, `pipeline/anchor.py` PINS,
    `mushaf_data/`):
    1. **The ruʾūs al-āy of the eleven sūrahs** (the table's case `imala_ras_ay` had no engine category): `cases.refine` gives a verse-end
       dhawāt al-yāʾ / fuʿlā alif of طه النجم الشمس الأعلى الليل الضحى العلق النازعات عبس القيامة المعارج (wafi 146) its case: Warsh taqlīl
       one wajh, Abū ʿAmr taqlīl (wafi 148-149), Ḥamzah and al-Kisāʾī imālah; after a rāʾ it stays imala_ya_ra; new case
       **`imala_ras_ay_ha`** for those with the feminine ها: Warsh fatḥ and taqlīl «غير ما ها فيه» (wafi 148-149), the rest as the
       ruʾūs case. Not under Warsh's badal taḥrīr (constraints.yaml's own cond). 300 words.
       **The count (audit, 2026-12-02):** «ورشا يعتمد في عد رءوس الآي على المدنى الأخير … وأما أبو عمرو فيعتمد … على العدد البصرى، وذهب
       الجعبرى تبعا للداني إلى أن ورشا وأبا عمرو يعتمدان المدنى الأول. والقول الأول أرجح وعليه العمل» (budur 203; ghayth-1 182, Ibn
       al-Jazarī's); Ḥamzah and al-Kisāʾī go by the Kūfī but «لا يخرجان عن أصولهما» (ghayth-1 182): no word changes for them. The engine
       places the ruʾūs by Ḥafṣ's (Kūfī) count; ghayth-1 182-183 gives the nine verses the counts differ on in these sūrahs (طه 20:1,
       موسى 20:77, وإله موسى 20:88, هدى 20:123, الدنيا 20:131, تولى and الدنيا 53:29, طغى 79:37, ينهى 96:9). Read one by one, two change a
       reading of Warsh or Abū ʿAmr from the Kūfī count, now listed entries in data/usul/imala.yaml (`ras_ay_count`): **79:37:3 من طغى**
       (budur 337, ghayth-1 300: counted by the Baṣrī, Shāmī, Kūfī, not by the two Madanīs or the Makkī): **Warsh** ruʾūs taqlīl →
       **fatḥ and taqlīl** (not a verse end in the Madanī akhīr; the same on both views); **Abū ʿAmr** taqlīl, **fatḥ the second wajh** (the
       Madanī awwal view, «وعلى هذا عمل شيوخنا المغاربة», ghayth-1 300). **20:131:12 الدنيا** (every count but the Kūfī): **Warsh** fatḥ and
       taqlīl → **taqlīl** (ruʾūs, both views); Abū ʿAmr unchanged (fuʿlā). The others: 20:1 طه is read as a letter (budur 203-204); 20:77
       موسى (Shāmī only) and 20:123 هدى (tanwīn: no imālah in waṣl) change nothing; 53:29 and 96:9 the Kūfī counts too; **20:88 وإله موسى**
       (Makkī and Madanī awwal only, budur 207): on the stronger view Warsh keeps fatḥ and taqlīl (the data), on the Madanī awwal his taqlīl
       alone: no new text, a note in the table. KFGQPC's al-Dūrī and al-Sūsī print fatḥ at 79:37 (the second wajh, so it agrees) and
       **KFGQPC's al-Dūrī numbering does not end a verse at «من طغى»** (its 79:37 runs «مَن طَغَىٰ وَءَاثَرَ …»), against al-Budūr's and
       Ghayth's statement that the Baṣrī counts it: reported, not resolved. (The `ras_ay_count` group of kfgqpc_explained.yaml is gone: the
       words agree now.)
    2. wafi 146: Shuʿbah's أعمى the second of al-Isrāʾ (17:72:9); سوى and سدى are «في الوقف» (tanwīn in waṣl): not placed.
    3. wafi 68: «لم يصلوا ها مضمر قبل ساكن»: no ṣilah of a listed hāʾ before a hamzat waṣl (بيده 67:1); فيه مهانا 25:69's entry now names
       everyone (Ḥafṣ and Ibn Kathīr ṣilah, the rest none: Ḥafṣ's written ṣilah had stood for all); يوجهه 16:76 (a merged sākin hāʾ:
       Ibn Kathīr's ṣilah after a sākin).
    4. Yāʾāt al-zawāʾid misplaced by their words (KFGQPC showed them), placed where the page names them: wafi 194 بالواد «في الفجر», الجوار
       «في الشورى», يهدين / يؤتين / تعلمن «بالكهف», أخرتن «بالإسراء»; wafi 195 كيدون «في الأعراف»; wafi 196 يتق «بيوسف»; wafi 197 Warsh's
       list (نذير، لتردين، ترجمون، فاعتزلون، عذابي ونذر ×6، وعيد ×3، ينقذون، يكذبون، نكير ×4) and «يهديني … في السورة التي تحت النمل» (28:22;
       it had reached 18:24 and 26:78 for everyone); wafi 195 «فما آتاني الله» (27:36). **al-Sūsī's فبشر عباد 39:17: ḥadhf first, the verse's
       open yāʾ the other wajh** (wafi 197: al-Sayyid Hāshim / al-Nashr: the fatḥ «ليس من طريق الحرز»; judgement call, below).
    5. **Yāʾāt al-iḍāfah of 12-114:** two Sonnet readers read the end-of-sūrah lists of al-Wāfī (pp. 293-381; build/usul_debt_yaat/{a,b}.json,
       150 items, every one with its slot; al-Wāfī gives no per-sūrah zawāʾid lists, only pp. 193-199). Those no named entry holds became
       three `per_surah` entries by case (before maftūḥah 45, maksūrah 18, lām 7; wafi 185, 188, 189 and the list pages), pinned to their
       slots. Named entries re-placed from wafi 186-192: ليبلوني (27:40), أتعدانني (46:17), مالي أدعوكم (40:41), بيتي بنوح (71:28), Ibn Kathīr's
       شركائي / ورائي «في فصلت … في مريم» only (it had reached every شركاء), Ḥafṣ's ولي نعجة / ما كان لي / «مع معي ثمان» (+14:22, 21:24),
       «والظلة اثنان» (26:62 with 26:118, Warsh and Ḥafṣ), يا عبادي الذين آمنوا (29:56), دعائي / آبائي (71:6, 12:38), ورسلي إن (58:21: Nāfiʿ and
       Ibn ʿĀmir open, «وأسكنها غيرهما»: the entry names all fourteen).
    6. hamz: أعجمي is Fuṣṣilat's (41:44:9; wafi 85, it had reached 16:103), Ḥafṣ named with «الباقين» (tas-hīl), and the transform no longer
       adds a third alif to Ḥafṣ's already-eased ءَا۬; al-Sūsī's تؤوي / تؤويه (wafi 101) and Warsh's (wafi 99) placed with فأووا; al-Sūsī's
       نبئ (15:49, wafi 100); two hamzahs across words with an alif after the second (جاء آل 15:61, 54:41): one alif, wafi 94's first wajh
       «حذف إحدى الألفين … يتعين القصر» (the ishbāʿ not modelled).
    7. Warsh's naql onto a tanwīn written before a final ى (هُدًى أَوۡ 34:24, مُّسَمًّى إِنَّ 39:42, 71:4, عَمًى أُوْلَٰٓئِكَ 41:44; wafi 103-104);
       onto the mīm of الٓمٓ before أَحَسِبَ 29:2 (wafi 81 «ومثل ذلك الم أحسب الناس … فى مذهب ورش لأنه ينقل حركة همزة أحسب إلى الميم»,
       wafi 104; the mīm's madd or qaṣr after it is not modelled).
    7b. (audit) **No joining rule crosses two sūrahs** (`usul._across_suras`): between two sūrahs the basmalah readers read the basmalah
       (wafi 45) and for Warsh, Abū ʿAmr and Ibn ʿĀmir «السكت … هو المختار المقدم على الوصل» (wafi 47): idghām kabīr, naql and two
       hamzahs across words stop at a sūrah's end (al-Sūsī's ٱلۡفَجۡرِ لَمۡ 97:5 → 98:1 had merged); a ṣilah before it stays.
       **ران 83:14** for Shuʿbah, Ḥamzah, al-Kisāʾī (wafi 150 «وقل صحبة بل ران»): the listed entry is read by the engine now (imala_fiil
       entries join the listed imālah places). **Qunbul's وأمنتم 67:16** (wafi 86 «وإليه النشور وأمنتم في الملك», the wāw in waṣl, the
       second eased): placed, the hamzatayn transform has the wajh.
    7c. (audit) **Options from the page:** **جاء آل** 15:61, 54:41 (wafi 94): Warsh and Qunbul tas-hīl, then the ibdāl with qaṣr (one alif
       dropped), then the ibdāl with ishbāʿ (both alifs and a third: written with a maddah, new wajh `ibdal_thaniya_ishba`), the page's
       order; **أأعجمي 41:44 for Warsh**: tas-hīl and ibdāl (wafi 84 «ولورش وجه آخر وهو الإبدال»; wafi 85 names no exception), tas-hīl
       first; KFGQPC prints the ibdāl in both, which now agree as switches.
    8. imālah: الناس is the word itself (not ٱلۡخَنَّاسِ, أُنَاسِۭ; wafi 154); no imala_ra on الجوار / تمار (rāʾ «متوسطة» once the yāʾ goes,
       wafi 151-152) or a sākin root letter after the rāʾ (وَشَارِكۡهُمۡ 17:64); the alif between two rāʾs only where the second is majrūr
       (wafi 153: القرار 14:29, 38:60 and the manṣūb الأبرار were in); رَءَاكَ before a sākin is the moving-letter case (pronoun; 21:36);
       ونأى (17:83 Shuʿbah, 41:51; wafi 147).
    9. Listed entries placed now instead of "when the sūrah is built" (STATUS's list): 12:90, 17:83, 26:61 تراءى, 27:36, 27:39-40 آتيك, 33:4 /
       58:2 / 65:4 اللائي (idah 113-114, three tables), 33:51, 33:53 إناه, 36:1 يس والقرآن, 39:10, 40:41, 41:9, 41:51, 70:13, 79:43, 88:5 آنية.
       `pipeline.anchor --flags`: none 27 → 13 (descriptions, waqf-only يأبت, the Durrah's أءذا … (الواقعة) / أول الذبح, idah 112's أرأيت
       for Abū Jaʿfar, ولو أراكهم / مجراها / دحاها carried elsewhere).
  - **Explained (data/kfgqpc_explained.yaml), +130 words:** hamzatayn_kal_ibdal_on_alif 72 → 154 (أخيه 12:76, أفتوني 12:43, أم 25:17,
    آلهة 21:99, آية 26:4 …: wafi 96), kfgqpc_hamzah_unmarked 2 → 26 (أئمة ×4 and أئنكم / أئنا / أئذا: KFGQPC prints the eased second hamzah
    in full), warsh_ibdal_marked 16 → 28 (مؤذن، يؤخر، يؤاخذ، لئلا), kfgqpc_rasm_alif +4, kfgqpc_tokens +2 (ألن 73:20), kfgqpc_spelling +4
    (لقاي 30:8, 30:16), kfgqpc_madd_dagger +1 (58:13); after the audit: kfgqpc_alan_order +1 (12:51 Qālūn), warsh_ibdal_marked +1 (63:11),
    new **kfgqpc_sura_wasl** 3 (Warsh's 94:1, 97:1, 105:1: KFGQPC prints the naql of the waṣl from the sūrah before; sakt is preferred,
    wafi 47), new **kfgqpc_qunbul_amintum** 2 (20:71: wafi 86 gives Qunbul one hamzah in Ṭāhā, KFGQPC prints two with the second eased;
    67:16: KFGQPC's verse division starts a verse there, the wāw is waṣl only), new **kfgqpc_susi_izhar** 1 (36:27 غفر لي: wafi 64 gives the
    idghām «بلا خلاف», KFGQPC prints iẓhār).
  - **Farsh the split took for uṣūl (left for the batches, not fixed):** farsh rows 246, read as farsh 102, unread 112; their lists are in
    build/usul_debt.md. The audit's uṣūl-looking unread rows were all read: farsh on its page (72:20 قل/قال wafi 373, 43:24 wafi 357,
    33:6 / 33:50 / 33:53 after النبيء wafi 204, 96:7 wafi 380, 27:44 wafi 335, 47:15 wafi 361, 34:52 wafi 347, 56:66 wafi 367, 12:11 wafi
    294, 18:88 جزاء wafi 314, 40:26 wafi 354), fixed (29:2, 83:14, 97:5, 67:16), or print (the groups above).
  - **Not done:** the twelve ruwāt KFGQPC doesn't print get these rules from the same rows (the ruʾūs case's Durrah readers copied to the
    ـها case; per-sūrah yāʾāt by the case rows); no reading for them was read anew beyond that. The yāʾāt lists of sūrahs with none found
    (13, 16, 24, 30-33, 35, 42, 45, 47-57, 60, 62-66, 68-70, 73-88, 90-108, 110-114) were located by search, not page by page; KFGQPC shows
    no open yāʾ in them for its eight.
  - **Questions:** none left: al-Sūsī's فبشر عباد was ruled by Eisa (Decisions); the count of the ruʾūs, جاء آل and أأعجمي were settled
    from the pages at the audit, above.
  - **Left:** the mīm's madd / qaṣr after Warsh's naql at الٓمٓ أَحَسِبَ (wafi 81) is not modelled; the Madanī awwal view at 20:88 is a note
    (a narrower set of Warsh's wujūh, not a new text); the ishbāʿ of جاء آل is written with a maddah (no print to check it against).
  - **Checks:** `checks.usul_debt` 12-114 open 0; checks.api 1-11 open 0; guard 1 (frozen 1-11 against HEAD) 0 words changed; guard 3 0 of
    every kind but the existing info; guard 2: 111 changed data/usul entries with their cites (build/usul_debt_guard2.txt); tests
    (build/usul_debt_tests.txt). Timings and final numbers: build/usul_debt_run.txt.

- **Batch 2: sūrahs 10-11 (Yūnus, Hūd) with the uṣūl guards (2026-12-02, uncommitted for the auditor; notes: side-session notes
  `batch2-usul-guards.md`).** Eisa asked for a smaller batch whose focus is that farsh work cannot silently change or contradict uṣūl.
  - **The guards (`pipeline/usul_guard.py`, run by `pipeline.batch` after both halves; tests `tests/test_usul_guard.py`):**
    (1) *frozen sūrahs*: every word of 1-9 for all twenty (default text, every single-switch text, the rules) through the API, the base
    revision (`--base`, default HEAD, unpacked with `git archive`) against the working tree, a hash per rāwī per sūrah, each changed word
    put to the file that caused it (the tree re-read with that one file put back); (2) *data/usul*: every changed entry (wujūh, a case per
    rāwī, a listed entry) with its cite; (3) *farsh against uṣūl*: per written farsh group and rāwī, the engine on the farsh text against
    the engine on Ḥafṣ's word: `restates` (the uṣūl already give it), `contradicts` (a rule on a letter the farsh left alone is lost; an
    uṣūl mark, ṣilah / imālah / tas-hīl, that the group's text adds but neither his uṣūl give nor the reading states; Ḥafṣ's own imālah sign
    left in another rāwī's word), `double`, and info kinds `masked` / `feature_changed`; (4) *KFGQPC's small wāw / yāʾ*
    (`checks.kfgqpc.small`, compared in `checks.api` where the key agrees: all eight prints write them).
  - **What they found in 1-9 (baseline, before this batch's farsh):**
    guard 4: **159 words** newly visible: 152 Ibn Kathīr's ṣilah of the hāʾ after a sākin letter or a dagger alif (منهُۥ، أنزلناهُۥ; the
    detector knew only a madd letter: wafi 68's fourth state, «منه اسمه» its example of a sākin; checked against KFGQPC's al-Bazzī over the
    whole Qurʾān: every place agrees but one root hāʾ, الوجوه, now excluded with وجه، إله، الله، نفقه، ينته) and 7 yāʾāt al-zawāʾid misplaced
    in data/usul (الداع is al-Qamar's 54:8, wafi 194, not 2:186; «قد هدان» 6:80 was unanchored, wafi 195; «واخشون ولا» is 5:44, not 5:3,
    wafi 196, idah 180). All fixed; agreement unchanged (210,071), open 0.
    guard 3: **1 place restating uṣūl** (8:72:25 ولايتهم: the Durrah group carried Abū Jaʿfar's ṣilah of the mīm from al-Futūḥ's bracket:
    `restates` for Abū Jaʿfar, `contradicts` for Yaʿqūb and Khalaf, whose uṣūl have no ṣilah; merged into the base group, idah 268
    «بفتح الواو»); contradicts otherwise 0; double 0 (the first heuristic's 26 hits at 9 places were all a farsh vowel then a munfaṣil / naql:
    tightened to "the farsh text already holds the rule's result"); info: masked 2 (4:81:7, 6:27:11 al-Sūsī's idghām hides the farsh
    vowel), feature_changed 43 at 7 places (هأنتم ×3, شركا 7:190, طيف 7:201, السوء 9:98, وليحكم 5:47).
    guard 1 against HEAD after everything (with the audit fix: **175 words**; the audit's six are Isḥāq and Idrīs at 4:32:18 and 7:163:1, idah 120-121, and Hishām and Ibn Dhakwān at 7:146:3, wafi 190; and 4 more rules-only words, Warsh's سوءات, wafi 83): 180 (rāwī, sūrah) texts, all 180 hashes differ (the rules); **169 words change their text, each a deliberate fix with its page**: 152 Ibn Kathīr's ṣilah (mushaf_data/usul.py, wafi 68), 11 yāʾāt al-zawāʾid (data/usul/ya_zaida.yaml with the matcher: 2:186:9 Qālūn, al-Bazzī, Qunbul lose the yāʾ; 5:3:39 al-Dūrī, al-Sūsī, Ibn Wardān, Ibn Jammāz lose it, idah 180; 6:80:8 the same four gain it), 6 at 8:72 (Yaʿqūb and Khalaf lose the baked ṣilah; Abū Jaʿfar's مِّن 8:72:26 loses the shaddah the baked text had kept: with his ṣilah there is no idghām); **40 other texts** (the new tas-hīl option of آلذكرين 6:143, 6:144 for all twenty, wafi 87); **1,986 rules only**, no text: the silah_ha rule now on 1,368 words (its wajh "none" for all but Ibn Kathīr), 600 yāʾ al-iḍāfah rules gone from words with no yāʾ (صراط …), 16 ya_zaida rules placed, 2 at 8:72. The guard run took 613 s.
    guard 2: 54 entries in 5 tables: imala +2 cases × 20 rāwī (imala_fawatih_ra wafi 284, idah 140-144; imala_adra wafi 285); hamzatayn +the wajh wasl_ibdal_qasr, +آلآن's listed entry for Qālūn and Warsh (wafi 87, 107), ءالهتنا and السحر re-placed (idah 89, wafi 87); ya_idafa +2 per-sūrah entries for 10-11 (wafi 185, 188, 289, 293), wafi 186's two flagged entries placed; ya_zaida 3 entries re-placed (wafi 194-196); idgham_saghir 1 entry's places (+واتخذتموه, wafi 137). No reading of an existing case changed.
  - **The batch** (wafi 284-293, idah 274-283; `farsh_class.CHAPTERS` 010-011): four Sonnet readers (wafi 285-289, 290-293; idah 275-279,
    280-283) 330,448 tokens, 0 rows rejected in 10-11 (6 rejected rows are Yūsuf's and al-Ṭāriq's, for their batches); data/farsh_books
    010: 53 places, 011: 48; text cases 803 in all (10-11: 126 slots): fill 64 (reuse 34, footnote 22, rule 4, label 4), two Sonnet
    writers 45 cases (241,100 tokens), 5 written here from the Ḥafṣ word and the stated letter change (k700 أنه, k708 ولا, k798 وإن, k799
    لما, k803 يعملون) and k720's readers moved after the idah 276 fix; the al-Budūr reader 42 places (130,550 tokens). Sonnet in all
    **702,098 tokens**. Wall time per stage (s): validate 0.1, combine 26.5, gate 10.8, text 1.7; text check 3.9, coverage 11.4, pilot 8.4,
    KFGQPC batch 18.4, KFGQPC 1-9 51.8, guard 1 613 (its attribution re-reads 1-9 once per changed file), guard 2 3.7, guard 3 29; the
    readers ran 1.3-2.2 min each in parallel, the writers 0.6 and 7.5 min, the al-Budūr reader 2.8 min.
  - **Results:** KFGQPC 10-11 **29,978 / 30,000, the 22 that differ explained, open 0** (groups in data/kfgqpc_explained.yaml: الٓر's print
    for Qālūn and Warsh 4, the ikhtilās mark 3, Warsh's آٰ 1, his marked wāw 1, the second hamzah on its alif 6, the eased first hamzah 2,
    تلقاي's spelling 2, new `ishmam_mark` 2 (11:77 سيء), new `qunbul_wala_print` 1: wafi 286 gives Qunbul ولا أدراكم's dropped alif without
    khulf, KFGQPC's Qunbul prints it; the page kept). 1-6 153,724 / 153,808 and 7-9 56,347 / 56,418 unchanged, open 0. Coverage wafi
    284-293 7 items, idah 274-283 1, all explained, open 0. Pilot: both state 76 places; pairs agree 915, agree_inferred 299, aspect 40,
    partial 2, differ 25, maybe 24; only the footnotes 11, only the books 50. al-Budūr: 42 places, 41 confirm the books, 17 no difference,
    1 with the footnote against the books (10:94 فسأل), settled by idah 120-121 at the audit (below). Guard 3 on 10-11: 0 of every kind. Tests 291 OK (tests/test_engine_batch2.py 12, tests/test_usul_guard.py 10).
  - **Engine and uṣūl gaps 10-11 exposed, fixed as general rules from the page** (`pipeline/unify_gaps.py: batch2_from_the_page`,
    `ya_idafa_per_surah`; `pipeline/anchor.py` PINS; `mushaf_data/usul.py`):
    the fawātiḥ الر / المر (new case `imala_fawatih_ra`, wafi 284: Abū ʿAmr, Ibn ʿĀmir, Shuʿbah, Ḥamzah, al-Kisāʾī imālah, Warsh taqlīl;
    idah 143-144 Yaʿqūb and Abū Jaʿfar fatḥ; Khalaf his aṣl, idah 140-141); أدرى wherever it comes (new case `imala_adra`, wafi 285: the
    same five with Ibn Dhakwān [fatḥ, imālah], Warsh taqlīl; KFGQPC's Shuʿbah prints it); the article's hamzat al-waṣl after the istifhām
    (new engine category `hamzatayn_wasl` on the table's existing case: ibdāl with madd first, tas-hīl, wafi 87; آلآن after Nāfiʿ's naql
    madd or qaṣr, a listed entry for Qālūn and Warsh, wafi 87, 107; the naql detector now sees ءَآلۡـَٰٔنَ: Qālūn ءَآلَٰنَ and Warsh's qaṣr
    ءَالَٰنَ are KFGQPC's prints); Yūnus's and Hūd's yāʾāt al-iḍāfah (wafi 289, 293 lists; wafi 185, 188 rules) and two flagged entries
    placed (wafi 186's eight incl. «في ضيفي أليس» and four incl. «ولكني أراكم … إني أراكم بخير»: Qunbul sākin, al-Bazzī open, as KFGQPC);
    a yāʾ al-iḍāfah place must end in a yāʾ (صراط, شركاء, لعال, إن أريد had been anchored); تسألن's yāʾ zāʾidah (wafi 195, idah 179: the
    matcher missed the hamzah on a tatweel); واتخذتموه's idghām (wafi 137 forms); a hāʾ between two mutaḥarriks once a farsh text gives the
    next word a mutaḥarrik start (new `silah_ha_mutaharrik` on silah_ha's case 0, wafi 68 «لكل القراء»: Abū ʿAmr's به ءآلسحر 10:81, with
    the munfaṣil's maddah; never on a farsh word's own hāʾ, اقتده 6:90); تارك 11:12 (a root kāf with tanwīn is not a pronoun: no imālah);
    Warsh's ibdāl of the second hamzah has no maddah before a mutaḥarrik (ءَالِدُ 11:72); two hamzahs across words with a rasm alif between
    (نشاؤا إنك 11:87); Ḥafṣ's own imālah sign is replaced, not doubled, by a rāwī's imālah (مجراها 11:41). Misanchors removed: the
    two-hamzah ءالهتنا is al-Zukhruf 43:58 only (idah 89, wafi 358; it had reached 11:53 بتاركي آلهتنا), Abū ʿAmr's السحر is 10:81 only
    (wafi 87; it had reached 10:2, 10:76, 2:102 …).
  - **Farsh fixes from the page** (`farsh_books.PINS`, `FORMS`, rows in pipeline/out): wafi 265's ليضلون «في يونس» (10:88), wafi 287 تتلو
    (10:30 تبلوا), wafi 291 تسألن (11:46), idah 282 تعملون (11:123), wafi 264 «كلاهما في سورة يونس» (10:33 and 10:96), wafi 274 «بكل سحار
    عليم … في يونس» (10:79, not 10:2) and wafi 285 لساحر (10:2) with its "rest" row from the statement's continuation on wafi 286, wafi 221
    يضاعف in every muḍāriʿ incl. the passive «كما في سورة هود» (11:20), idah 282's four-place لمّا (11:111:3; it had taken every لما / كلما
    of Hūd), idah 276 يهدّي (10:35:22; it had landed on another يهدي), idah 281's row is of وإنّ (it had been put on كلا), idah 274 أنه and
    wafi 286 ولا are their quotes' other word. مجراها 11:41: the writer's text carried Ḥafṣ's imālah sign for the ḍamm group (removed).
  - **Judgement calls:** (1) Ibn Wardān at آلآن: his naql (idah 118-119) with the ibdāl's madd or tas-hīl; the qaṣr wajh after the naql
    is given to Nāfiʿ only (wafi 87 speaks of Nāfiʿ; al-Īḍāḥ silent). (2) Khalaf al-ʿĀshir's imālah of الر and أدرى from his aṣl (idah
    140-141 do not list them among his departures). (3) Ibn Dhakwān's أدرى: [fatḥ, imālah], wafi 285's order. (4) The eased hamzat al-waṣl
    written as an alif with U+06EC (KFGQPC prints only the ibdāl). (5) k708: Qunbul's (and al-Bazzī's khulf) ولا written وَلَ with `wanted`
    (the lām joins أدراكم). (6) The writers' notes: k743 Abū Jaʿfar's آلسحر written ءَٱلسِّحۡرُ (the quote is silent on the waṣl
    hamzah), k784 / k785 ثمود: the Durrah readers take al-Īḍāḥ's option where combine's aṣl fill and idah differ.
  - **Audit fix (2026-12-02): 10:94 فسأل is not for Eisa.** idah 120-121 (the Durrah's naql chapter) give Khalaf al-ʿĀshir the naql in
    the imperative of السؤال «حيث وقع، وكيف ورد» after a wāw or a fāʾ (its examples include al-Nisāʾ 32 and Yūnus 94), Abū Jaʿfar and
    Yaʿqūb on their aṣl without it; budur 151 agrees at 10:94. Now a general farsh rule beside wafi 245's row of the same word (two
    `EXTRA` rows citing idah 120 and 121 under the same `FORMS` pattern), so every later place gets it: **Isḥāq and Idrīs read وَسَلُواْ
    4:32, وَسَلۡهُمۡ 7:163, فَسَلِ 10:94** (the only such words in 1-11; the bare سَلۡ 2:211 is outside the rule).
    **Why it was missed:** data/usul/naql.yaml had the rule as a listed entry (واسأل، فاسأل, idah 120-121) that the anchor never placed
    (flagged "no Ḥafṣ words match"), so the engine applied it nowhere, and `pipeline.coverage --rows rules` counted every uṣūl row as
    covering its statement without asking whether its entry had places. Fixed: an uṣūl row naming words counts only if its entry has
    places (`coverage.rule_placed`); the report lists, row by row, the uṣūl rows the engine applies nowhere; the naql entry is retired
    (the farsh rows are its one home, a note in the table says so).
    **The same pattern elsewhere:** 40 listed entries in data/usul have no places. In 1-11 two changed a reading and are fixed from the
    page: **7:146 آياتي الذين** (wafi 190: Ibn ʿĀmir and Ḥamzah sākin; the engine had opened it for Ibn ʿĀmir) and **Warsh's wāw in سوءات**
    7:20, 7:22, 7:26, 7:27 (wafi 83: qaṣr or tawassuṭ, the muḥaqqiqūn's view; the engine gave his general tawassuṭ / ṭūl; text-invisible),
    with wafi 83's pairing with the badal as constraints `warsh_sawaat_*` in data/constraints.yaml. Carried elsewhere or no effect: wafi
    57-58 هو (al-Sūsī; the detector applies it), wafi 104 "mīm al-jamʿ" (a description), wafi 167's tafkhīm list (the engine's default),
    أرأيت for Abū Jaʿfar (idah 112; the farsh gives it), مجراها for Ḥafṣ (his spine text), wafi 77 Warsh's آلآن badal (the engine detects
    no badal after the naql: qaṣr in effect; the page's general three lengths are missing, text-invisible: left), أراكهم 8:43 (Warsh's
    dhawāt al-yāʾ case gives the same). Outside 1-11, placed when their sūrahs are built: 12:90, 17:83, 20:121 (سوءات, pinned now),
    26:61, 27:36, 27:39-40, 33:51, 33:53, 36:1, 39:10, 40:41, 41:51, 58:2, 65:4, 67:3, 69:8, 70:13, 79:43, 88:5, the يا أبت waqf (wafi
    181), Yaʿqūb's hāʾ al-sakt words (idah 152, Hūd 72 يا ويلتى among them, waqf only), the basmalah and istiʿādhah descriptions.
  - **Left:** 133 listed rows wait for unbuilt sūrahs; wafi 293's al-Ṭāriq row lost لما to the OCR (rejected, for its batch);
    `pipeline.unify_gaps`'s `main()` re-records open_sort.yaml and undoes answered questions: run `apply()` then `unify_merge` (as this batch
    did); idgham_saghir's named entry still anchors the verbs أَخَذَتِ (fem.: no idghām there; the transform changes nothing, the rule
    shows in `rules`); the ya_idafa misanchors are ignored by the engine but still stored.

- **Full coverage of 1-9, round 2 (2026-12-02, uncommitted for the auditor; round 1 is e0f5ec9).** Both measures now at
  **open 0**: coverage (farsh 48 / 48, uṣūl 124 / 124 explained) and KFGQPC (**1-6 153,724 / 153,808: the 84 that differ all
  explained; 7-9 56,347 / 56,418: the 71 all explained**), no word that agreed at round 1's start now differs; tests 269 OK;
  `unify_merge` leaves data/usul unchanged; **data/farsh_books 001-009 are byte for byte what `pipeline.farsh_books combine`
  rebuilds** (no spliced file), data/farsh_text what `pipeline.farsh_text build` writes.
  - **The rebuild's reading changes, each from its page with al-Budūr as second witness (all agreed; none left for Eisa):**
    3:23:13 ليحكم Abū Jaʿfar (idah 214; budur 48), 3:140:7 and 3:172:9 قرح Shuʿbah and the brothers (wafi 238 "the three in this
    sūrah"; budur 70, 73), 3:27 الميت Yaʿqūb tashdīd (idah 204-205; budur 61), 5:3:3 الميتة Abū Jaʿfar (idah 205; budur 89), 6:138:11
    بزعمهم al-Kisāʾī (wafi 266; budur 111), 6:163:6 وأنا Nāfiʿ's alif (wafi 222 lists al-Anʿām's among his ten; budur 114; nothing
    on a page was in doubt: 1-6 had only been held at the reviewed data), المحصنات al-Kisāʾī at 4:25 ×2 and 5:5 ×2, not 4:24 (wafi
    245; budur 78, 89: `FORMS` + `UNPIN`), 6:141:11 أكله: **the rebuild was the one wrong** (idah 210 names أكله [الأنعام:141] in
    Abū Jaʿfar's ḍamm; budur 111 only Nāfiʿ and Ibn Kathīr sākin): `FORMS` idah 209 widened, the data's ḍamm kept. Bookkeeping only
    (labels, no reader moves): الصراط (but Qunbul's ṣād wajh at 6:39, 6:87, 6:126, 6:161, 7:16, 7:86 is gone: wafi 50 "حيث وقع"),
    رضوان 5:2 / 5:16, طيرا 5:110, نغفر 7:161, ليميز 8:37, 6:122. The al-Budūr lookup missed 3:172 (budur 73) and 6:163
    (budur 114); found by search.
  - **Placement fixed in pipeline/farsh_books.py from the pages:** "في غير هذه السورة" no longer falls back to its own sūrah
    (wafi 239: Ḥafṣ's kasr of متم had been placed at 3:157, moving him to kasr); `FORMS` wafi 204 (النبيء in every form: 2:136,
    2:247, 2:248, 3:39, 3:84, 5:44; not the verb نُبَيِّنُ), wafi 245 (وسل: 7:163), wafi 206 (ينزل at 3:93, 4:153, round 1, now
    rebuilt); `PINS` 7:44 أن لعنة (wafi 271, idah 259: both words); `EXTRA` idah 115 Abū Jaʿfar's yāʾ also at 2:247, 2:248, 3:39,
    5:20; `EXTRA` 6:153 صراطي (wafi 50, idah 53). data/spine/slots.yaml 9:100:17a has its word مِن (wafi 283, budur 139).
  - **Uṣūl from the page (pipeline/unify_gaps.py, then unify_merge):** wafi 109 عاداً الأولى's start (naql listed, page order);
    wafi 155 the stop keeps the imālah (imala case); wafi 178-179 rawm / ishmām in the pronoun hāʾ: the first madhhab the case,
    the second the option `ha_damir_rawm_ishmam` (default off, the page's order only); آلآن: Qālūn's naql Yūnus only (wafi 107,
    idah 118-119; the entry had all seven places) and الآن elsewhere Ibn Wardān's; أئمة (wafi 89: no idkhāl for Nāfiʿ, Ibn Kathīr,
    Abū ʿAmr; Hishām's madd with khulf); رأى's two cases (wafi 259-260; the Durrah three by idah 40, 143-144); الجار / جبارين al-Dūrī
    ʿan al-Kisāʾī alone (wafi 152-153); Warsh's fatḥ and taqlīl in al-Kisāʾī's words (wafi 148, with its four exceptions); هداي،
    محياي، مثواي، رؤياك (wafi 145); التوراة as round 1. Anchors fixed (`pipeline/anchor.py` PINS): المأوى and تسؤ forms (wafi
    99-100), آمنتم (wafi 86: 7:123, 20:71, 26:49; it had matched أَمِنتُمۡ), Qunbul's wāw there, خطايا / تقاة / أحيا spellings.
  - **Engine (tests/test_engine_gaps_full.py, 17 tests):** categories read from listed places where no detector can see the word:
    `hamzatayn_listed` (ءامنتم, أأن), `imala_listed` (al-Kisāʾī's words), `ya_zaida_listed` (wafi 194-197; only words ending in the
    dropped yāʾ's kasrah), `imala_raa`; Warsh's naql into قُلۡ before two hamzahs and inside the joined أَوۡأَمِنَ; the munfaṣil of
    هَٰٓا۬نتُمۡ; الحوايا as dhawāt al-yāʾ (wafi 141); the verb يحيى not fuʿlā (wafi 141); the like letters' tanwīn stop with iqlāb.
    The check: a pair of switches on one word (6:162), آ precomposed, إِلّٗا's lām is not an article's.
  - **Explained (data/kfgqpc_explained.yaml, 16 groups, 155 words, each a KFGQPC print matter with a cite or a mechanical reason):**
    the round-1 groups less `to_eisa` (gone), plus Qālūn's الآن letter order (4), Warsh's آٰ (3), 6:19's unmarked hamzah (2),
    6:70's pause maddah (1), 3:15 and 4:136 added to their groups.
  - **Spot-check of the subagent's 120 uṣūl explanations: 20 random, 20 held** (verified against the page or the table each cites).
  - **التوراة, Qālūn's order:** wafi 230 gives fatḥ first (offset 994, «واختلف فيها عن قالون», the two wujūh at 1035); al-Budūr
    gives taqlīl first (budur 60 offset 303, «ولقالون بالخلاف» at 401, «والوجه الثاني لقالون الفتح» at 418; budur 63 offset 1144 also
    taqlīl first). The data keeps wafi 230's order (fatḥ default); the two books differ, **settled by Eisa 2026-12-02: fatḥ first** (Decisions).
  - **Left, for the auditor:** the check cannot see a small yāʾ / wāw (`letters()` drops U+06E5/E6 with the marks), so a ṣilah or
    a yāʾ zāʾidah is not tested; Qunbul still has a "كحفص" ṣād option at 1:6:2 from combine (the data text gives him sīn only, as
    wafi 50); `hamzatayn_listed` also reaches 11:53, 16:103, 46:20, 68:14 (outside 1-9, unchecked); the test-suite timing item
    was dropped (the user, 2026-12-02).

- **Full coverage of 1-9 (2026-12-02, uncommitted for the auditor; notes: side-session notes `full-coverage-1-9.md`,
  `open-kfgqpc-1-9.md`).** Eisa's condition before batch 2: the books fully read and KFGQPC agreement. Not reached in full:
  **part A open 4 (uṣūl, below), part B open 128 words**; everything else is fixed or explained, and both checks now report
  explained and open apart.
  - **Part A (`pipeline.coverage`; explained list `data/coverage_explained.yaml`, page, verse, reason, no book text).** Farsh
    chapters (wafi 50-284, idah 52-274): 48 items, **48 explained, open 0** (runs of verses whose rows are in the next unit 22,
    running chapter titles read as verses 4, uṣūl carried by data/usul 6, rows the data carries whose quotes fall outside the
    unit 11, remarks / OCR fragments 4, sūrah 10 2, headings 2). Read and fixed: **wafi 206 ينزل** placed nowhere at 3:93
    تُنَزَّلَ and 4:153 تُنَزِّلَ (the page names both): `FORMS` key widened to sūrahs 3, 4; their two entries spliced into
    data/farsh_books 003 / 004 alone (a rebuild of 1-6 brings STATUS's 23 pending slots); texts k202 (from 9:64's) and k317. Footnote pilot (3, 4): 3:93 differs for Yaʿqūb only (v1 p337 fn 1 tashdīd; the books his aṣl's takhfīf); al-Budūr 68 gives the takhfīf to Ibn Kathīr and both Baṣrīs: settled with the books. 4:153 agrees.
    Uṣūl chapters (wafi 25-198, idah 30-186): 124 items read by a subagent page by page (its list checked for keys, not
    re-read), **120 explained, 4 open = 3 rules no table carries**: wafi 109 (عادا الأولى, the start on الأولى: Qālūn three
    wujūh, Warsh two, Abū ʿAmr three), wafi 155 (imālah for a kasrah kept at a stop with sukūn or rawm: بدينار, الأبرار),
    wafi 177-179 (rawm / ishmām in the pronoun hāʾ: two madhāhib of ahl al-adāʾ, which needs Eisa's default). Its notes, not
    yet checked: naql.yaml's آلآن gives Qālūn naql in all seven places, idah 119 implies Yūnus only; ya_idafa's مالي أدعوكم
    has no place.
  - **Part B (`checks.api`; explained list `data/kfgqpc_explained.yaml`, groups with their (rāwī, slot) words).** 2,046 words
    differed (1,441 + 605); now **1-6 differ 174 = explained 75 + open 99; 7-9 differ 99 = explained 70 + open 29**; no word
    that agreed at HEAD differs (checked against a HEAD copy each step). Fixed, by cause (words):

    | cause | words | fix | cite |
    |---|---|---|---|
    | munfaṣil: the ṣilah's wāw / yāʾ, the yāʾ of nidāʾ, the hāʾ of tanbīh (incl. after أ) | 818 | engine (`_inner_munfasil`, detector) | wafi 73-74, 236 v17; budur 28 |
    | two hamzahs across words: the engine had none | 132 | engine (`hamzatayn_kal_*`, 7 categories on the two tables) | wafi 92-97, idah 96-98 |
    | taḥrīr: a single switch ruled out alone (Warsh's taqlīl needs a non-qaṣr badal) | 283 | check (`candidates` tries a 2nd switch) | mechanical |
    | dhawāt al-yāʾ with a pronoun after the alif; two pronouns; ىٰ + نِ | 130 | engine (`_ya_before_pronoun`) | wafi 140 |
    | التوراة | 45 | data/usul/imala.yaml listed (unify_gaps) + detector | wafi 230, idah 142-144 |
    | yāʾāt al-iḍāfah of 2-9 at their places (+ the OCR's إلي أمرت, 6:14) | 98 | data/usul/ya_idafa.yaml (unify_gaps) | wafi 185-192, 230, 242, 255, 269, 278, 281, 284 |
    | إبراهيم's small yāʾ | 64 | check (U+06E7 is a yāʾ) | mechanical |
    | لِلَّهِ after وَ / فَ (KFGQPC drops the conventional shaddah) | 28 | check | mechanical |
    | the muttaṣil maddah missing in 16 written texts (النبيء, زكرياء, طائرا, كائن, دكاء), أتحاجوني's | 29 | pipeline/out/farsh_text | mechanical |
    | idghām ṣaghīr inside a word (أخذتم, لبثت, أورثتموها …) | 33 | engine (`idgham_saghir_word`, the table's listed places) | wafi 136-137, idah 130-133 |
    | the hāʾ between two mutaḥarriks (يؤده …, أرجه) | 24 | engine (`silah_ha_listed`) | wafi 69-71, idah 71-79 |
    | يحكم is not a mīm al-jamʿ | 18 | engine | (STATUS's open gap) |
    | sākin hamzah on a tatweel / the line; naql in ٱلۡـَٰٔنَ, لِلۡإِيمَٰنِ | 19 | engine | wafi 98-99, 104 |
    | KFGQPC's ṣād with sīn, ٰٔ seat, dot-below on a yāʾ seat | 19 | check | mechanical |
    | madd lāzim (al-Bazzī's tāʾāt), sākin yāʾ before a hamzah (Shuʿbah), محياي | 9 | engine | wafi 79 |
    | أولى read as إلى / as fuʿlā; iqlāb tanwīn as a stop; تلوۥا; restored أنا; hamz_mufrad (Warsh's wāw, النسيء, listed words) | ~25 | engine | wafi 99, 103, 141-143, 222; wafi 54 |
    | wafi 206 ينزل at 3:93, 4:153 | 8 | placement (part A) | wafi 206 |

    Explained (145 words, `data/kfgqpc_explained.yaml`): ibdāl of the second hamzah on its alif (66), Warsh's wāw / yāʾ marked
    U+06EC (15), the ikhtilās marks (11), KFGQPC tokens (9), KFGQPC's eased first hamzah U+06DF (6), its eased hamzah without a
    seat 7:81 / 7:113 (6), الٓمٓ (6), ٱلَّٰتِي (6), spellings (6), the rasm alif (4), the check's tanwīn at 9:30 (4), missing vowels
    (3), **to Eisa** (3: قرح 3:140 / 3:172 Shuʿbah, أنا 6:163 Warsh).
    **Open (128, by cause, in `open-kfgqpc-1-9.md`):** single imālah words (أحيا, هداي, خطايا, الحوايا, تقاة, سيماهم, جبارين,
    الجار for Abū ʿAmr, يحيى 8:42, رأى 6:76-78: wafi 141-159 to read), farsh texts lacking tas-hīl (هأنتم Qālūn / Abū ʿAmr,
    أرأيت Qālūn / Warsh), النبيء's six places (wafi 204), Warsh's المأوى without ibdāl and al-Sūsī's تسؤ (wafi 98-100
    exceptions), ءامنتم 7:123 (three hamzahs), the yāʾāt al-zawāʾid (2:186, 3:175), 4:16 ٱلَّذَانِّ's maddah, farsh slips (2:37
    كلمات, 5:67 رسالاته's hāʾ, 3:157 متم, 7:163 وسل, 3:73 أأن, 7:44 أنّ, 9:100 من), Qālūn's ٱلۡـَٰٔنَ (naql.yaml, the subagent's note),
    Warsh's naql before ءَأَنتُمۡ / ءَآلذَّكَرَيۡنِ.
  - **Judgement calls, for the auditor:** (1) the madd before a dropped first hamzah follows the munfaṣil (wafi 95's preferred);
    the other wajh is not an option yet. (2) The changed second hamzah is written with its letter (wāw / yāʾ) where KFGQPC
    keeps the alif seat: explained, not matched. (3) `data/place_wujuh.yaml` Warsh at 2:31:12, 24:33:32: tas-hīl and ibdāl
    (wafi 93-94); the yāʾ (wafi 94, "some ahl al-adāʾ") stays the off option `warsh_ya`, whose listed entry had made it his only
    wajh. (4) التوراة: Qālūn [fath, taqlil] in wafi 230's order (default fatḥ; KFGQPC's Qālūn prints fatḥ) — a default, for
    Eisa. (5) 3:41 لي آية given wafi 186's "eight" readers (its entry is placed nowhere). (6) معي 7:105, 9:83: Ḥafṣ alone opens
    (wafi 192), Abū Jaʿfar as Qālūn (idah 161, 167), Yaʿqūb and Khalaf left to the case row.
  - Checks: `unify_merge` leaves data/usul unchanged (with the two new unify_gaps functions); tests: tests/test_engine_gaps_full.py
    (13 tests, new).

- **A farsh batch made mechanical (2026-12-02, after batch 1; uncommitted for the auditor).** `python3 -m pipeline.batch`
  (validate, combine, the gate, the text fill; `--after`: text check and build, coverage, pilot, KFGQPC), timed, one report.
  `pipeline.farsh_books` now places a listed row in every sūrah its sites name (a phrase site found from the spine; rows for
  sūrahs not built yet listed by `pending`), checks a stated count, holds a general row to its word's own form (ending, the
  letters of a short word, the vowels of the quoted place, the article), chooses among a row's places by the page's order,
  the quote's other rows and the word's ending, and reads "إلا الموضع الثاني في …". Tests: tests/test_farsh_placement.py.
  **Replay of batch 1** (rows as the readers wrote them, batch 1's table entries stripped): of its errors and the 5 losses,
  placed by the code alone: the 14 placement errors and 7:35, 8:17, 8:42; reported by name: 9:64 and 9:117 (gate short
  list; their FORMS stay), the unanchorable rows 7:69, 7:98, 7:141, 7:188 (idah 264), 8:42 حيّ (their PINS stay); still
  silent: Qunbul's kasr only at 8:9 (wafi 278), a row fix of the reading, not placement. Batch 1's other hand fixes are
  gone (38 of 40 FORMS, 7 of 12 PINS, both EXTRA rows; removing them changes no place of 1-9). The gate on batch 1's
  first table lists 16 places only al-Futūḥ states, the five losses among them; through `pipeline.batch` the replay needs
  80 s to the writers, 12 combine lines and 8 places to read, 76 writer cases (batch 1: 115).
  **Text fill** (`pipeline.farsh_text fill`): of the 115 cases batch 1 sent to writers, 47 now come identical from a written
  case of the same word and readings (18), al-Futūḥ (19) or two measured rules (10, `pipeline/farsh_ops.py`: mudāriʿ letter
  52/52, one letter's vowel 83/84 against all 681 written cases); 1 differs and is listed (7:149:13, the garbled bracket).
  **data/farsh_books and data/farsh_text are unchanged.** Rebuilt with the new code, 23 slots of 1-9 differ; none was
  written. Bookkeeping only (no rāwī moves): the صراط entries, 6:122, 7:161, 8:37. **Would change a reading, for Eisa**
  (each read in its row): 3:23:13 ليحكم Abū Jaʿfar (idah 214 names Āl ʿImrān 23); 3:140:7, 3:172:9 قرح (wafi 238's
  phrase sites); 5:3:3 الميتة Abū Jaʿfar (idah 205 names al-Māʾidah); 6:138:11 بزعمهم al-Kisāʾī (wafi 266's
  second site); 6:163:6 وأنا (wafi 222, known); 3:27 الميت Ruways/Rawḥ lose the takhfīf (idah 205: the indefinite only);
  6:141:11 أكله Abū Jaʿfar ḍamm → his aṣl's iskān (idah 210 speaks of the word with the feminine pronoun only). Not placed and not in the data: wafi 245 al-Kisāʾī's kasr at
  ٱلۡمُحۡصَنَٰتِ 4:25 ×2, 5:5 ×2 (read the page). Found by the gate, not farsh: 7:111 أرجه for Abū ʿAmr is in
  data/usul (silah_ha, ibdal_sakin; wafi 71) but the engine doesn't give it (an engine gap). Details:
  side-session notes `batch-mechanical.md`. `checks.budur_lookup` (now a required stage, Decisions): right sentence on top for 9 of the
  pilot's 13 differing places and 15 of the 52 books-only ones (hand-checked). `data/farsh_futuh/` deleted with
  `checks/futuh/farsh_kfgqpc.py` and its test (nothing else read it).

  **The al-Budūr stage on batch 1 (two Sonnet readers, 308,227 tokens; verdicts pipeline/out/budur_verdicts/7-8-9.json).**
  The acceptance places agree with the books: 8:11 (budur 129), 9:107 (budur 139), 9:128 (judged at budur 141, al-Tawbah's
  own statement at 9:117, which 9:128 refers back to; the tool also finds budur 42 at 2:143). After the audit's follow-ups
  (below) the 7-9 places sort into: confirmed 31, to Eisa 0, uṣūl not farsh 3 (7:81 إنكم and 7:113 إن, the two hamzahs'
  idkhāl / tas-hīl; 7:193 يتبعوكم, the ṣilah of the mīm), to the auditor 2 (not found: 7:157 يأمرهم, 7:178 فهو), no difference
  at the place 27 (every rāwī has the base text: later هو / هي and two others; not sent to the reader).
- **Fixed from the page after the audit (2026-12-02):** **9:70:12 إبراهيم**: Hishām's long form in al-Tawbah is the last two only
  (wafi 210, read on the page; budur 141 the same), so 9:70 has no farsh entry now (all twenty the yāʾ form) and 9:114 ×2 keeps
  his; the placement code reads the row's "last two" site (`site_targets`' ordinals with a count); al-Nisāʾ's 4:54 and al-Anʿām's
  earlier places are unchanged (the yāʾ form). **نبي / أنبياء for Abū Jaʿfar** at 2:91:24, 3:146:3, 6:112:4, 7:94:6: the yāʾ
  (idah 115: his ibdāl in the النبيء family; al-Budūr gives Nāfiʿ alone the hamz at each: budur 36, 71, 109, 120), `EXTRA`
  rows citing idah 115; the books' table had given him his aṣl's hamz. The open idah 115 item is closed. data/farsh_books
  002, 003, 006, 007, 009 changed at these slots only (spliced from the new code's entries); data/farsh_text rebuilt (cases
  carried by signature; the five changed cases derived from their written texts, no writer; the `from` refs of later entries
  in those sūrahs renumber).

- **Settled from al-Budūr (2026-12-02; were under "Waits on Eisa")**: where al-Īḍāḥ is silent the books give the Durrah rāwī his
  aṣl (idah 226) and al-Futūḥ's footnote put him with "والباقون"; al-Budūr sides with the books each time, read on the page:
  **8:11 وينزل** Yaʿqūb takhfīf (budur 129: Ibn Kathīr and both Baṣrīs; aṣl wafi 206; v2 p311 fn 1 had tashdīd), **9:107
  والذين** Abū Jaʿfar without the wāw (budur 139: both Madanīs and Ibn ʿĀmir; wafi 283; v2 p417 fn 1 had it), **رءوف 9:117,
  9:128** Yaʿqūb qaṣr (budur 42 at 2:143, stated once, both Baṣrīs; wafi 211; v2 p434 fn 1 had madd; the same at
  2:143, 2:207). The data follows the books, unchanged. (Pages are tools/book.py's TXT pages, the numbering data/farsh cites;
  batch 1's notes gave them as 130, 140 and 43, one higher.) Found again by `checks.budur_lookup` on each place.

- **The farsh of sūrahs 7-9 from the books (2026-12-02, first batch of step 2; uncommitted for the auditor).** Pages: al-Wāfī
  269-284 (al-Aʿrāf 269-278, al-Anfāl 278-281, al-Tawbah 281-284; p269 was extracted with al-Anʿām), al-Īḍāḥ 257-274
  (al-Aʿrāf 257-264, al-Anfāl 264-269, al-Tawbah 269-274); `farsh_class.CHAPTERS` 007-009. Packed as wafi p269 was (no
  pack.py change). Four Sonnet readers, prompts unchanged: al-Wāfī 252 rows, al-Īḍāḥ 156, 0 rejected; 9 rows dropped by hand
  (wafi 284, Yūnus's fawātiḥ imālah: uṣūl). **data/farsh_books 007-009: 85 / 34 / 54 places**; `combine`'s problems all read
  (only the usual ha_mim_jam note left). **data/farsh_text 007-009: 191 cases**, no null text, 8 groups with a feature, 7
  `wanted`: al-Futūḥ's footnote bracket 69, its row labels 11, an existing text 1, by hand from texts in the data and the
  page 7, Sonnet writers 103 (three writers, 115 cases written, some since replaced). 1-6's 490 cases carried over unchanged
  (data/farsh_books and farsh_text 001-006 byte-identical). data/farsh (al-Budūr) is not needed: the API reads farsh_books +
  farsh_text; nothing in the engine reads al-Budūr's table for 7-9 (`checks.futuh.footnote_pilot` only prints its column,
  empty here; data/farsh/007.yaml still holds budur 114's two places).
  - **Table errors fixed from the page** (pipeline/out rows, `PINS`, `FORMS`, `EXTRA`; tests `FarshBooksArafToTawbah`): rows a
    chapter files under one sūrah but whose word is another's (wafi 211 أرني أنظر → 7:143; wafi 272 and 277 al-Naḥl rows that
    had given Ḥafṣ the rafʿ at 7:54 and al-Kisāʾī the fatḥ at 7:180); rows listing a later sūrah's site, which `combine` reads in
    their own sūrah only (wafi 203 Ibn ʿĀmir's تُغۡفَرۡ at 7:161, wafi 240 يُمَيِّزَ at 8:37: `EXTRA`); listed rows placed at
    their first site only (wafi 279 ولكن الله ×2, بالعدوة ×2: `PINS`); general rows reaching the wrong word (نعم → ٱلۡأَنۡعَٰمِ,
    غيره → every غَيۡر, هو → لَهۡوٗا, يأمركم → bare يَأۡمُرُ, رضوان → the verb رَضُواْ, تمسوهن → تَمَسُّوهَا, الأذن → ٱئۡذَن, wafi 222's
    أنا → إِنۡ; `FORMS`) or missing it (أذن 9:61, لا خوف 7:35, تُنَزَّلَ 9:64, العسرة 9:117, أنا 7:143 / 7:188); Qunbul's
    kasr only at 8:9 (wafi 278); pins for 7:3, 7:96, 7:98, 7:141, 7:69 (idah 217), 7:149, 8:42 حي, 9:100 ×2.
  - **Checks.** Coverage (`--pages 269-284`, `257-274`): al-Wāfī 41 units, 6 with no row, 5 statements; al-Īḍāḥ 9 / 1 / 0;
    placed nowhere 0 / 0. Read on the pages, **no farsh statement is lost**: the uncovered units are verses whose rows fall in the
    next unit (272, 274 ×2, 275, 282; idah 266 → 267), a heading (273), and uṣūl (278's yāʾāt al-iḍāfah verse; 284's fawātiḥ).
    **Footnote pilot** (`build/footnote_pilot_7-8-9.md`, triage `build/footnote_pilot_triage_7-8-9.md`): both state 169 places,
    agree 1,530 + 1,392 from a described group, differ 46 → **38 pairs at 13 places**: 3 table errors fixed (above), 1 footnote
    wrong (7:169 تعقلون, idah 245 names al-Aʿrāf for Yaʿqūb), 3 Durrah aṣl against the footnote (for Eisa, below), the rest
    text-can't-show (tas-hīl, the small sīn of بصطة, al-Bazzī's tāʾ), the pilot's limits and 7:94 (idah 115; settled 2026-12-02, below).
    **KFGQPC 7-9** (`checks.api --surah 7 8 9`): **55,448 → 55,813 / 56,418 (98.9%)**; agree / differ per rāwī: Ḥafṣ 7,051 / 1,
    Shuʿbah 7,046 / 6, al-Dūrī 7,003 / 49, Qunbul 6,967 / 86, al-Bazzī 6,964 / 89, Qālūn 6,957 / 95, al-Sūsī 6,934 / 118, Warsh
    6,891 / 161. At farsh slots 32 differences, no data error left (three fixed: 7:142 the dropped wāw of وَوَعَدۡنَا, 7:201 طَيۡفٞ,
    9:98 ٱلسُّوٓءِ): 17 KFGQPC's own print (أَوۡ أَمِنَ as two tokens 7:98, Nāfiʿ's كَلِمَةُ 7:137, خَطَٰيَىٰكُمۡ 7:161, حَـِۧيَ 8:42,
    the sign order of بَصۡۜطَةٗ, tas-hīl signs 7:81 / 7:113), 15 engine matters (Warsh's naql inside أَوۡأَمِنَ; the madd mark on
    Warsh's restored alif of أنا 7:143; the ṣilah's maddah kept for the qaṣr readers at غَيۡرُهُۥٓ 7:59 / 7:65; al-Dūrī's ikhtilās
    mark). `checks.farsh --books`: 174 / 88 / 123 agree; table-only 7:69 (the small sīn) and 9:14 (a jussive ينصركم). **1-6**:
    KFGQPC 152,367 / 153,808 unchanged; `unify_merge` leaves data/usul unchanged; `tools/test.py` 239 OK.
  - **Against the provisional data/farsh_futuh/007-009**: places only al-Futūḥ's rows have 230 (173 one text for all twenty;
    33 the hāʾ / mīm of the plural pronoun; 10 yāʾāt al-iḍāfah; 14 others, each read: stop forms, hamz and hamzatayn uṣūl
    (ءامنتم is data/usul/hamzatayn), the first-sākin rule 7:143:15 / 7:195:20, أن before لعنة 7:44 (a `wanted` note), and the
    farsh losses found here and fixed: 7:35, 8:17:10-11, 8:42:6, 9:64, 9:117); places only the books have 39 (later places of
    هو / هي and words al-Futūḥ's rows don't contrast). (place, rāwī) pairs: sure 2,959 agree / 160 differ, maybe 338 / 78; the
    differences read are al-Futūḥ's rows (its own footnotes agree with the books at 8:19, 9:12, 9:30, 9:106, 9:107 for the seven)
    and print. **The books' 7-9 are complete enough to delete data/farsh_futuh/** (the auditor's call).
  - **Not applied to 1-6, listed**: wafi 222's أنا row would now reach **6:163:6** وَأَنَا۠ أَوَّلُ (Nāfiʿ's alif before a hamzah
    maftūḥah) on a rebuild of al-Anʿām; idah 208 / 46's العسرة covers **2:280:4** عُسۡرَةٖ for Abū Jaʿfar (its FORMS is keyed to
    sūrah 9 so al-Baqarah stays as reviewed); al-Futūḥ gives Yaʿqūb the madd in رءوف, as at 9:128 (**2:143:44, 2:207:10**).
    The yāʾāt al-iḍāfah these chapters list (wafi 278: 7:33 ربي, 7:59 إني, 7:105 معي, 7:144 إني, 7:146 آياتي, 7:150 بعدي,
    7:156 عذابي; wafi 281: 8:48 إني ×2; wafi 284: 9:83 معي ×2) would add, to data/usul/ya_idafa.yaml, the places it lacks
    (7:33:4, 7:105:16, 7:150:12, 9:83:16 and the إني places; it has 7:144:4, 7:156:13, 9:83:12).
  - **Cost**: readers 389,630 Sonnet tokens (al-Wāfī 198,382 for 15 pages = 13.2k a page; al-Īḍāḥ 191,248 for 18 = 10.6k;
    11.8k a page), writers 321,437 for 115 cases (2.8k a case): **~711k**. For 10-114 (al-Wāfī 285-383, al-Īḍāḥ 275-395,
    ~220 pages): readers ~2.6M; writers at this batch's ~3.5 cases a page and 54% footnote-filled ~2.1M: **~4.7M**, above the
    3M estimate, which had no writers in it.

- **Rendering slice (bdcd725; report `build/render_slice.md`, images `build/render_slice/`):** page 19 (2:120-126) drawn for
  Ḥafṣ, Warsh and al-Sūsī from `Mushaf.read()` alone, letters coloured from the new `Rule.at` (opt-in `marks=True`: +75% per
  read). Every rule that changes letters was placeable; feature-only rules (madd lengths, līn, sakt, ʿāriḍ) are not yet:
  the detectors find words, not letters. Ḥafṣ's line breaks (from KFGQPC's own PDF, `render/layout.py`) hold every reading of
  all twenty within 2% on page 19. DigitalKhatt lacks only the open-tanwīn code points the spine keeps (U+0656/0657/065E,
  mapped to U+08F0-08F2 at the font); everything else shapes as stored. Left for later: per-riwāyah āyah ends and numbering,
  per-riwāyah pause-sign sets (Ḥafṣ's are in the text today), letter positions for length-only features, `text_visible` per
  wajh, word-level refs for pages that start mid-āyah, and waṣl / waqf at āyah ends (one stop per read). About 0.5 s per page.
- **Text plus a feature, sūrahs 1-6 (2026-12-01, Decisions).** The 62 null slot groups (44 cases; 182 word-readings, 163
  outside khulf: the slice's count) are filled through the written cases (`pipeline/out/farsh_text`, carried over by
  signature to the re-packed keys, 490 cases) and `pipeline.farsh_text build`: **28 cases with a feature** (ishmām of the ṣād:
  الصراط / صراط for Khalaf and Khallād's khulf, أصدق, يصدفون; ishmām of قيل; ikhtilās: بارئكم, يأمركم / ينصركم, أرنا / أرني for
  al-Dūrī, نعما for Qālūn, Abū ʿAmr, Shuʿbah, تعدوا for Qālūn), Ḥamzah's and al-Kisāʾī's four added to the ishmām at يصدفون (wafi 247, every sākin ṣād before a dāl); the letters the reading is pronounced on taken from the Ḥafṣ
  word or the group that reads them in full; **14 with letters from a source**: KFGQPC (النبيئين, نبيء, النبوءة for Nāfiʿ; زكرياء;
  al-Bazzī's tas-hīl لَا۬عۡنَتَكُمۡ; بَيَّت), al-Futūḥ (هُزۡؤٗا v2 p8 fn 1; Abū Jaʿfar's ٱجۡلِ v1 p564 r15); **2 flagged `wanted`**: 4:81:7
  بيت (the idghām's shaddah on طائفة) and 5:32:2 أجل (the kasrah moved onto مِنۡ). Two places were wrong and are gone (each read
  on its page): **4:122:21 قِيلٗا** (wafi 201: the noun has no ishmām; `FORMS` keeps the verb) and **6:34:21 نَبَإِي** (not wafi
  204's النبيء; `UNPIN`, a new table of places a page excludes). The API returns text for every rāwī at every farsh word and
  gives the feature as a rule (`cat: farsh_feature`, `at` its letter in the word as read, `feature` the stored dict); a farsh
  khulf is chosen by group key (`text +name@letter`). `render.slice --ruwat` draws it (page 3, Hishām's قيل:
  `build/render_slice/hisham_p003.png`). `checks.kfgqpc.letters` now reads a hamzah under its seat (U+0655, KFGQPC's
  ٱلنَّبِيٓـِٕۧنَ) as a hamzah. **KFGQPC (1-6): 152,317 / 153,761 (47 unknown) → 152,367 / 153,808 (0 unknown)**; no word that
  agreed differs; 4 new differences, all KFGQPC's mark for ikhtilās (al-Dūrī's أَر۪نَا / أَر۪نِي with U+06EA in place of the kasrah;
  Qālūn's تَع۬دُّواْ with U+06EC in place of the fatḥah), not compared as features yet. Footnote pilot: differ 143 → 143 (→ **139** with the يصدفون
  readers: al-Futūḥ v2 p83 fn 1 and p167 fn 1 give the ishmām to the same seven), partial 13 → 24 (ikhtilās khulfs the footnotes don't state), agree + agree_inferred 6,821 → 6,900.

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
- **The plan of 2026-12-01, steps 1-2 (no model tokens):**
  - **Footnote pilot, 1-6** (`python3 -m checks.futuh.footnote_pilot --surah 1 2 3 4 5 6`; reports
    `build/footnote_pilot_1-2-3-4-5-6.md`, hand triage `build/footnote_pilot_triage.md`). Footnote side: `checks.futuh.footnotes`
    only (no filler); book side: data/farsh_text; comparison vowel-aware (`checks.kfgqpc.key`; `strict_same` folds any vowel
    next to a hamzah, so شَنۡـَٔانُ / شَنَـَٔانُ were "the same"). Places both state 397; pairs: agree 4,374, agree from a described
    group 2,320, the bracket differing on another point 93, partial 3, **differ 164** (54 places), text can't show 18, maybe 37;
    places only the footnotes state 131 (48 of them in data/farsh or farsh_books without text), only the books 215 (mostly
    later places of a recurring word, which al-Futūḥ footnotes once); footnote items not read 158. **Shuʿbah's شنآن is flagged
    at 5:2:29 and 5:8:11** (with Hishām, Ibn Dhakwān). Of the 54 places: **9 where the books' table is wrong** (2:54 ×2, 2:259,
    2:260, 3:80:2, 4:58, 5:2:29 / 5:8:11, 5:2:31, 5:110, 6:98: mostly a Durrah rāwī given an al-Wāfī page or his aṣl where
    al-Īḍāḥ states his own reading, pages in the triage), 6 where the footnote is short or wrong (books followed), 3 already
    open; the rest the text can't show (tas-hīl, ishmām, ikhtilās) or the pilot's own limits (waqf statements, conditional
    items, anchoring). Nothing in data/ changed.
  - **Why شنآن was lost:** not the extraction. pipeline/out/farsh/wafi/p250.json has both rows (where: listed, "في الموضعين").
    `pipeline.farsh_books.anchor` places them nowhere: for a listed row it keeps only places with no more alifs than the
    **longest** of the book's words (`bw = max(words, key=len)`, here يجرمنكم, 0 alifs), so شَنَـَٔانُ (1) is dropped; `combine`
    then skips a listed row with no place without a word. **Fixed** (next bullet).
  - **Step 1 of the plan done (2026-12-01): the anchor fix, the nine places, 1-6 rebuilt.** `anchor`'s alif filter now judges
    a listed / "all" row's places by the row's own word (`raw[target]`), the longest only when the row names none; what it was
    written for (e39caa7: يحسب ≠ يُحَاسِبۡكُم, مت ≠ مَّاتَ) still holds (tests with planted twins). `combine` now reports every row of
    its sūrah it places nowhere (`unplaced_listed`, `unplaced_all` with the sūrahs its word is in, `unplaced_*_condition`),
    and wafi 230's التوراة as `imala_word` (its imālah is uṣūl, as رأى's: no farsh entry; data/usul/imala.yaml lacks the
    fourteen's, a gap). Code-only dry run before rebuilding: places gained only at wafi 207 (2:98:8 ميكال, `FORMS`), wafi 210
    (al-Baqarah's 15 إبراهيم, spelt إِبۡرَٰهِـۧم; `FORMS` keyed by sūrah) and wafi 250 (شنآن 5:2:29, 5:8:11); none lost. The
    nine, each read on its page: 5:2:29 / 5:8:11 by the anchor fix alone; the rest by hand fixes of the extraction rows
    (pipeline/out/farsh, the private repo, uncommitted) or farsh_books' `PINS` / `EXTRA`: 2:54 بارئكم Yaʿqūb's itmām (idah 195,
    a PIN: the OCR's بَارِيكُمْ); 2:259 يتسنه Yaʿqūb drops the hāʾ in waṣl (idah 153; `EXTRA`, also 6:90 اقتده, with his stop
    from idah 154; wafi 223 speaks of the seven only); 2:260 جزءا Abū Jaʿfar marked `usul: hamz_mufrad` (idah 110), as النبيء
    (`USUL_TOPIC` takes a reading about the zāy) — his text stays Ḥafṣ's until the engine applies hamz_mufrad, so the pilot
    still flags it; 3:80:2 ولا يأمركم Abū ʿAmr's iskān / al-Dūrī's ikhtilās (wafi 202-203 "حيث ذكرت", rows added at the place,
    whose own row of the iʿrāb had blocked the general one); 4:58 نعما the Durrah three (idah 219 "في الموضعين", rows added);
    5:2:31 أن صدوكم Yaʿqūb fatḥ (idah 239: the row's word was صدوكم); 5:110:37 طيرا Nāfiʿ طائرا (wafi 235 "في الموضعين", row
    added, PIN); 6:98:7 فمستقر Abū Jaʿfar and Khalaf fatḥ like Ruways (idah 251 fn 1 "والباقيان كرويس من الوفاق", read on the
    PDF; the row had كسر). farsh_text: 492 cases, 479 carried over by signature, 13 written by hand from existing texts, KFGQPC
    (ميكال, شَنۡـَٔانُ, يَأۡمُرۡكُمۡ) and al-Futūḥ's bracket (Hishām's إِبۡرَٰهَـٰمَ, v1 p136 fn 1); no model writer. **Numbers:**
    KFGQPC 152,308 → **152,317** (+9: 2:98:8 Shuʿbah, Warsh, Qālūn, al-Bazzī, Qunbul; 3:80:2 al-Dūrī, al-Sūsī; 5:2:29, 5:8:11
    Shuʿbah; no rāwī worse); pilot differ 164 → **143** (of the nine only 2:260:30 Abū Jaʿfar, above, and 4:58:18 Abū Jaʿfar,
    an unread footnote item, remain; one new pair at a gained place: 2:260:3 Ibn Dhakwān, whose row prints one of his two
    wujūh); coverage "placed nowhere" al-Wāfī 5 → **1** (wafi 230 التوراة, above); `checks.farsh --books` al-Baqarah 386 → 391
    agree, al-Māʾidah 125 → 129, table-only 0. Not settled from the page, data unchanged: none of the brief's; wafi 235's
    هأنتم and idah 248's التنجية (6:63, 6:64) already agree with the table.
  - **Coverage check** (`python3 -m pipeline.coverage`; `build/coverage_farsh.md`): al-Wāfī pp. 50-52, 199-269: 160 units
    (191 verses), 139 with rows, **21 with none**; 341 "قرأ" statements, 7 with no row, **5 whose rows farsh_books places
    nowhere** (wafi 250's شنآن among them, and wafi 207, 210 ×2, 230). al-Īḍāḥ pp. 52-55, 187-256: 26 units (37 verses), 23 with
    rows, 3 with none; 178 statements, 6 with none, 0 placed nowhere. **wafi 213's iltiqāʾ verses (51-54) are uncovered**, as
    is idah 206's statement (Yaʿqūb's قل). Read against the pages, 4 of al-Wāfī's 21 uncovered units are real (213's two, and the
    per-sūrah yāʾāt al-iḍāfah verses at wafi 230 and 242, which no data/usul table cites); the rest are verses printed in a run
    whose commentary follows the last (the OCR lost a number or the dash), chapter headings read as verses, and uṣūl matters
    classed elsewhere. At statement level about 3 of 11 are real (idah 206; idah 248 and wafi 235 to check). The uṣūl
    chapters (`--rows rules`, `build/coverage_rules.md`): their rows keep quotes, so the same check runs (wafi 252 units, 96
    with none; idah 31, 8), but much of what it lists is the introduction's verses and rules later read by hand into
    data/usul: indicative only.
- **al-Futūḥ's rows and footnotes** (the route of 2026-11-28, now a test only: Decisions; `fill.py` and `farsh_futuh.py` frozen,
  `data/farsh_futuh/` provisional):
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
  - **Sūrahs 7-9 from al-Futūḥ alone** (provisional; made with `checks.futuh.farsh_futuh --surah 7 8 9 --write` before the plan changed,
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

## Upper half: rendering (2026-12-03)

Its own line of sessions (orchestrated apart from the farsh batches); touches only `render/`, `web/`, `data/layout/`,
`tests/test_page.py`, `tests/test_lines.py`, `tools/sources.tsv`. Nothing frozen was changed.

- **Stack (decided):** HarfBuzz + DigitalKhatt New Madina (`hb-madina.otf`). Python is build-time only: `render/page.py`
  turns `Mushaf.read()` into a JSON page view (schema 1, its docstring is the contract); `web/` (TypeScript, harfbuzzjs
  1.6.4 = HarfBuzz 15.0.0) shapes, lays out to a plain draw list and paints (SVG, Canvas). Shaping is identical to
  Python's on 2,980,849 glyphs (`npm test` in `web/`). Demo: `npm run dev` in `web/` (port 8795).
- **Line breaks:** `data/layout/madinah15.json`, all 604 pages, spine word ids and line types only, built by
  `python3 -m render.lines build` from DigitalKhatt's per-line text (proof: `build/lines_proof.json`). **Open (Eisa):** 78
  pages where DigitalKhatt's lines differ from KFGQPC's own line data (18 put a sūrah header on line 15, each shifting the
  next page; 42 arrange the lines otherwise): which typesetting the app follows.
- **Justification:** `web/src/justify.ts`, a port of DigitalKhatt's `just.service.ts` (MIT, pinned be4e771): spaces to a
  cap, kashida / alternate features (`cv01`-`cv18`) by re-shaping, the rest to spaces, an overfull line scaled
  horizontally. All 38,666 exported text lines reach their width (`npm run justify-report`, `build/justify_report.md`).
  Known: 52% of Ḥafṣ's lines are scaled (to 0.706 at worst; DigitalKhatt's own text behaves the same); 234 lines of other
  readings need more than Ḥafṣ's same line (worst al-Bazzī / Qunbul p7:12, 0.938); the ṣilah small wāw nearly touches
  the next word; ḥizb and sajdah signs are not drawn; sūrah headers are a placeholder band.
- **Exports:** `PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python -m render.page --pages 1-604 --ruwat hafs warsh susi
  --shape-dump` (and `--pages 1-49 --all`), then `npm run assets` in `web/`.
- **API wishes collected (need a thaw, none blocking):** `Rule.at` computed after the waqf form (wrong indices at
  2:118:24 for Khalaf); āyah ends per rāwī's count on the word; word-level refs; `added` / `is_farsh` flags; empty slots
  in `read()`; stable rule ids; pause signs as their own field; the basmalah between sūrahs per rāwī.
- **Options MVP (2026-12-03):** `render/pack.py` builds reading packs for all twenty ruwāt over pages 1-267 (sūrahs 1-15):
  the default view plus each word's variants under every uṣūl and farsh choice, the options catalogue and the taḥrīr
  constraints as data (`python -m render.pack build --jobs 8`, about 3 min; `prove`: 16,908 random choices equal the
  engine). `web/src/pack.ts` resolves a choice by lookup (1,280 vectors), `options.ts` / `demo.ts` are the options panel
  (per page and all, refusals with fixes, highlight of changed words, word card, state in the URL hash). Cites are cut to
  book and page before publishing (no book text on the site). Eisa keeps DigitalKhatt's lines on the 78 pages for now.
  Engine behaviours the UI shows as they are (a thaw would fix): a place-fixed wajh leaks to its whole page (Ruways p4
  idghām kabīr; Ibn Dhakwān p3 زاد); `waqf` is not listed by `choices()`; a constraint binds only where all its
  categories occur, so a choice can pass one page and be refused on the next; listed keys without labels
  (`imala_listed`, `ya_zaida_listed`, waqf forms).
- **API thaw (2026-12-03, Eisa's approval; audited):** three fixes in `mushaf_data/api.py`, tests `tests/test_thaw_api.py`.
  (A) a `data/place_wujuh` word whose wujūh differ from the category's elsewhere is its own choice `cat@slot`
  (`idgham_kabir@2:20:17` Ruways, `imala_zad@2:10:4` Ibn Dhakwān), so its wujūh no longer reach the span's other places nor
  theirs it; (B) `Rule.at` of a stop word is mapped onto its waqf form (no live case today: a contract); (C) `choices()`
  lists `waqf` (the default reading's forms at the stop word, where >1) and `read()` refuses an unknown label
  (`render/pack.py` takes it from `choices()`; the client still reads an unknown label as the first form). Proof: golden
  before / after, 11 differences, all (A), none unexplained (`build/thaw_api_diff.md`); no default reading changed; the only
  new texts are Ruways's idghām at 2:20:17-18 under its choice (guard 1's 2 words). checks.api 1-15 272,894 / 273,140, open 0;
  399 tests; packs rebuilt and proven; `npm test` 27. Problems `place_wujuh_leaks_to_span`, `rule_at_before_waqf_form`,
  `waqf_not_in_choices` fixed. **Moved out of the engine, to do in `render/` / `web/`:** a global choice checked against all
  of the rāwī's constraints at once (not page by page); labels for `imala_listed`, `ya_zaida_listed`, the waqf forms. The
  `waqf` choice cites `mushaf_data.waqf`, not a page: give it the chapter's pages. **Found by the auditor, not fixed (lower
  half, check on the page and KFGQPC first):** وَزَادَهُۥ 2:247:31 gets no `imala_zad` for anyone (Khalaf, Khallād, Ibn Dhakwān):
  the ṣilah's small wāw is its own cluster, so the skeleton is not `زاده` and `WORD_IMALA`'s pattern misses it (wafi 150-151);
  the same would hold for any listed past verb ending in هُۥ / هِۦ.
- **Layer 1 (2026-12-03, audited; `render/`, `web/` only):** (1) a choice set for all pages is checked against all of the
  rāwī's constraints at once: the catalogue lists how each constraint binds on the built pages (`binds`), `web/src/options.ts`
  (`wholeChoice`, `globalConflicts`, `globalFixes`) refuses it on every page with fixes; a tied key follows its parent on
  pages that lack the parent (Warsh's faʿlā words take the user's `imala_ya`). Proof: Warsh and Khallād, 45 pairs, 35
  refused, the global check equals "refused on some built page" (`web/test/global.test.ts`). (2) Every key and wajh has a
  label, all from data/usul (`render.pack labels`: none missing, none written by hand); the `waqf` key cites the pages
  `mushaf_data/waqf.py` names. (3) **Page view schema 2**: the pause sign (U+06D6-06DB) out of `text` into
  `pause: {mark, at}`; the client puts it back and shapes one run; all 2,645 exported views give the same draw list as
  schema 1, the justify report the same 38,666 lines. 402 tests, `npm test` 31, `prove` 16,908. Looked at in the built demo
  (`npm run build`, port 8796): Ḥafṣ p3, Warsh p3 and p19 draw with their pause signs. **Found, not fixed:**
  `khallad_sakt_al_waqf` names `waqf_al`, which is no key any more (the waqf form is the `waqf` key), so that taḥrīr is
  enforced nowhere (lower half: data/constraints.yaml or the engine); `warsh_sawaat_20_121_5` waits on sūrah 20;
  `render/page.py` still adds the stale `mark_on_waqf_form` note; the catalogue's `place_fixed` is redundant with the
  `cat@slot` keys; the refusal box is a wall of text (layer 5). Not in schema 2 yet: āyah ends per rāwī's count (decided
  for KFGQPC's eight, Waits on Eisa 2), the basmalah per rāwī, sajdah and ḥizb signs.
- **Justification, second pass (2026-12-03, audited; `web/` only):** the measured cause of the squeezed lines: this font at
  DigitalKhatt's text width is too wide for the Madinah line breaks (median Ḥafṣ line 1.006 × the width at natural spacing,
  p95 1.194; 31.8% of lines too wide even with no spaces). The font's shrink features need DigitalKhatt's own HarfBuzz
  build (`shr2`, `sch1` do nothing in stock HarfBuzz; `shrr` draws wrongly; `shr1` gains little, off). New default fit
  (`DEFAULT_JUSTIFY`: `spaceFloor` 50, `silahPad` 60, each a marked DEVIATION): an overfull line's spaces tighten to a
  50-unit ink floor before it is scaled, and a word ending in a ṣilah letter (U+06E5 / U+06E6, drawn with no side bearing)
  gets 60 units more after it. Ḥafṣ: scaled lines 52.1% → 45.4%, below 0.8 142 → 75, worst 0.706 → 0.721. DigitalKhatt's
  exact fit stays selectable in the demo. A wider text block is a parameter, off (16,500 units, letters 6.4% smaller:
  22.7% scaled, 6 below 0.8, but half the lines with spaces over cap). Options table `build/justify_options.md`, sheets
  `build/justify_sheets/`; `npm test` 33. **Waits on Eisa's eye:** the floor (tightened lines sit beside loosely stretched
  ones on a page, and at the floor words nearly touch); the wider text block; fetching the print's page images
  (dm.qurancomplex.gov.sa) to measure its real proportions, none is on disk; whether to try DigitalKhatt's own HarfBuzz
  build, the one thing that would run the font's shrink features. Not fixable by spacing: the worst lines (Ḥafṣ p579:3,
  about 0.72) are too wide with no spaces at all.
- **Āyah ends and numbers per rāwī's count (2026-12-03, audited; `render/numbering.py`, `data/layout/numbering.yaml`,
  `render/page.py`, `web/`):** the mapping derived from KFGQPC's own files (`python3 -m render.numbering check`,
  `build/numbering_check.md`) equals the one recorded: Ḥafṣ, Shuʿbah Kūfī (6236); Warsh, Qālūn Madanī akhīr (6214); al-Bazzī,
  Qunbul Makkī (6220); al-Dūrī, al-Sūsī Madanī awwal (6217). Every count fits all 114 sūrahs apart from five khulf places,
  where the page follows KFGQPC's print as explicit overrides (**ruled by Eisa, 2026-12-03: follow the print at all five**, after faraid, bayan, al-Mukhallalātī's sharḥ of Nāẓimat al-Zuhr (Aljam3 16495) and Maʿālim al-Yusr (Eisa's own PDF, not in tools/books.tsv) were read: counting 73:15:11 is the sound report from the Makkī, bayan 257 and Maʿālim al-Yusr 202; no book prefers a side at the other four; Maʿālim al-Yusr 17: the Madanī awwal is 6217 in the Kūfans' riwāyah, which the print's total equals): Makkī, an end after 73:15:11 and
  78:40:4, none after 91:14:2; Madanī awwal, an end after 3:92:7, none after 3:97:5. **Finding:** KFGQPC's al-Sūsī file ends
  71:25 after فَأُدۡخِلُواْ (71:25:4); every count of data/counts.yaml and KFGQPC's al-Dūrī file end it after نَارٗا (71:25:5);
  not followed, `known_differences`. The other twelve ruwāt: `kufi`, no ruling yet. Schema stays 2 (`ayah` items and
  `ayah_count` change value only; `slot` stays the spine id). Words unchanged in all 12,080 views. 409 tests, `npm test`
  34, `prove` 16,908. The word card gives the rāwī's own verse and Ḥafṣ's. Lines newly under 0.8 from a marker more: p251:7,
  p369:8, p598:1 (Warsh, al-Sūsī), p439:12 (Warsh). Left: on a few pages per riwāyah (p34, 85, 258, 317, 354, 355) the
  rāwī's verse runs over the page and the page's last word is still read as a stop; `render/slice.py` and the options
  panel's place-key header still show Ḥafṣ's verse.
- **Layer 5, options UI (2026-12-03, audited; `web/` only):** (1) **Public text:** `web/src/publish.ts` publishes of a
  catalogue's free text only labels: a key's `label` (the head of its table's `what`, cut before its first gloss or note by
  `publicLabel`; nothing added) and `sublabel` (the head of its `case` in data/usul, since 18 imālah keys share one table
  label), each wajh's labels, cites as book and page. `what`, `table`, `rule`, `whole` are gone; a constraint's `cond` is
  `exception: true`. `assertPublic` (in `scripts/assets.mjs` and the tests) fails the publish on a prose field or a string
  with "Eisa", "Yusuf" or a date. All 74 key labels read by the auditor. (2) **Refusals** sit in the panel: one row per
  conflict by label, its cite and pages, each fix a button naming its change; what is refused is unchanged. (3) **Mobile
  (375 px):** no horizontal scroll, the options a closable bottom sheet with a "refused" badge, controls ≥ 44 px, the
  word card away from its word; desktop keeps the side panel, the URL hash as before. `npm test` 35. Screenshots
  `build/layer5/`. **Found, not fixed:** the bar labels under words on the page are raw ids ("muttasil ishba", layout /
  style code, layer 4); `farsh_feature` (ishmām, ikhtilās) has no label in the catalogue, the word card shows the id;
  `hamz_mufrad_listed`, `naql_word`, `silah_ha_listed` carry their sibling's sublabel, `imala_listed`, `ya_zaida_listed`,
  `waqf` none. Not deployed.
- **Layer 4, marks and paint (2026-12-03, audited; `render/`, `web/`, `data/layout/`):** (1) **Labels under words** are the
  catalogue's labels (`web/src/labels.ts`), never an id; `farsh_feature` has none and gets no legend text. (2) **Ḥizb and
  sajdah signs** per rāwī from KFGQPC's eight prints: `data/layout/signs.json`, `python3 -m render.marks build|check|prove-views`
  (the build checks Ḥafṣ's print against the spine's own signs). Ḥafṣ, Shuʿbah, al-Bazzī, Qunbul: 199 ḥizb signs, 15 sajdahs,
  26 words under the sajdah line; Warsh 434 / 11 / 0; Qālūn 440 / 11 / 0; al-Dūrī, al-Sūsī 433 / 15 / 26. Warsh's and Qālūn's
  prints have no sajdah at 22:77:11, 41:38:12, 53:62:3, 84:21:6, 96:19:5 and one at 41:37:19. The twelve ruwāt without a print
  take Ḥafṣ's places (`own: false`): **no ruling yet**. **Page view schema 3**: the ḥizb sign its own item before its word, the
  sajdah sign out of `text` into `sajdah`, `overline` on the words under the line, `signs` naming the print; against schema 2,
  360,416 items of 2,645 views draw the same, the differences are the 1,428 new ḥizb items and Warsh's 6 sajdah changes. The
  sajdah line as DigitalKhatt draws it, measured on the final draw list on all 15 lines (`web/test/overline.test.ts`). No
  margin (ḥizb / juzʾ names): no source on disk. (3) **Sūrah header**: a drawn double frame with the name from KFGQPC's field,
  without "سورة" (neither the font nor DigitalKhatt's sources have a frame); colours and proportions the writer's, **waits on
  Eisa's eye**. Justify: Ḥafṣ scaled 45.45% → 45.62%, below 0.8 75 → 77; lines of other readings Ḥafṣ's breaks can't hold
  305 → 374 (the extra ḥizb signs of Warsh's, Qālūn's and Abū ʿAmr's prints). 423 tests, `npm test` 39, `prove` 16,908. Sheets
  `build/layer4/`. (4) **The basmalah between sūrahs per rāwī: blocked on the engine** (needs a thaw, Eisa's call):
  `Mushaf.choices()` lists no basmalah option at a sūrah boundary, `read()` returns no rule for it, `usul_tables.profiles()` has
  no basmalah category; only `usul_tables.tables()["basmalah"]` holds each rāwī's wujūh. The basmalah line is drawn for everyone,
  Khalaf and Khallād included. Not deployed.
- **Rukūʿ signs (Eisa, 2026-12-03): extracted (audited), not drawn yet.** Source: Eisa's scan of a 13-line Indo-Pak muṣḥaf,
  `sources/indopak13/complete_quran_13line.pdf` (848 pages, images only; not in tools/sources.tsv; **Eisa, 2026-12-03: its rukūʿāt are the same as the Waterval edition's** (his word; the scan itself
  does not name its edition: no publisher or year printed, the colophon p848 names the calligrapher only)).
  `data/layout/ruku_indopak13.json` (`python3 -m render.ruku build|check`, `tests/test_ruku.py`): **558 rukūʿāt**, each its end
  (sūrah:āyah and the spine id of the āyah's last word), its number in the sūrah, in the juzʾ, its āyāt count, PDF page and line.
  The print: a small ع over the āyah end and a margin ع with the number in the sūrah above, the āyāt inside, the number in the
  juzʾ below. Checks: per sūrah the marks equal the header band's رکوعاتها and run 1..n, the last ends at the sūrah's last āyah,
  the āyāt counts equal the distances and sum to the sūrah's, the in-juzʾ numbers run 1..n in all 30 juzʾ, all 114 āyāt counts
  equal the spine's. Read by Sonnet readers (`pipeline/prompt_ruku13.md`, outputs `pipeline/out/ruku13/`); 13 corrections
  settled from the image and logged; known: al-Fātiḥah's mark has no in-juzʾ number (p2), al-Baqarah's band count is illegible
  (p3). Auditor's own spot check: 4 random marks on their pages, all right. Sheet `build/ruku13/sheet.html`. **Next for it:** a
  field in the page view and a margin sign (the Madinah page has no margin yet); which ruwāt get it and what a mark does where
  a rāwī's own count has no āyah end there: Eisa.
- **Rukūʿ marks drawn (2026-12-03, audited; Eisa's rulings of the day: for all twenty ruwāt, an option, off by default; the
  print's margin ع with its three numbers; where a rāwī's count has no āyah end at the place the mark stays after the same
  word):** `render/ruku_marks.py` puts the set in the page view, **schema 4**: `ruku: {set, file, marks: {word id: {in_surah,
  ayat, in_juz}}}`, the same for every rāwī; 2,645 views identical to schema 3 apart from it (`prove-views`), each of the 558
  marks once over the 604 pages. Drawn in `web/`: a small ع over the āyah end (the font's ع at 0.45: `hb-madina.otf` has no
  small high ʿayn U+08D6) and in the outer margin (right on odd pages, left on even) a ع with the number in the sūrah above,
  the āyāt in its bowl, the number in the juzʾ below. The margin is 56 px beside the 1,040 px page and absent when the option
  is off; with it on, the text's glyphs, lines and word boxes are identical on 2,646 views (`web/scripts/ruku_proof.ts`). The
  toggle is view state in the URL hash (`ruku=1`), not a reading choice; the word card gives the three numbers. **Finding:** no
  rukūʿ end falls where the Madanī akhīr, Makkī or Madanī awwal count lacks an āyah end (`build/ruku_draw/not_ayah_ends.md`),
  so the "no āyah end" case is drawn only in a test. 427 tests, `npm test` 47, `prove` 16,908. Sheets
  `build/ruku_draw/sheet/`. **Waits on Eisa's eye:** the margin stack stands about 20 px from the text with no frame; on pages
  1-2 (narrow centred lines) it is far from its line; the sizes (`SLICE_STYLE.ruku`). Not deployed.
- **Wider text block the default (Eisa's ruling, 2026-12-03, on the sheets `build/justify_rule/`; audited; `web/` only):**
  `justify.ts` `DEFAULT_TEXT_WIDTH = 16500` (a marked DEVIATION; letters 6.4% smaller, the page's pixel size and line pitch
  unchanged); DigitalKhatt's fit keeps its own 15,437.65 (`fitWidth`), its draw lists byte-identical on 2,646 views
  (`build/justify_wide/dk_proof.json`). Ḥafṣ: lines scaled 45.6% → 22.8%, below 0.8 77 → 6, worst 0.721 → 0.771 (p579:3); all
  readings 41.4% → 19.9%, below 0.8 291 → 19. Cost: lines with spaces over the cap 26.9% → 49.8% (Ḥafṣ), mostly by a few units
  (median over-cap space 2.14 × the natural one, cap 2 ×), but 134 lines more than 50 units past the cap, the widest 4.70 ×
  (p145:14). `spaceFloor` 50 and `silahPad` 60 unchanged. `npm test` 47, the rukūʿ on / off proof 0 failures. Old report
  `build/justify_report_w15437.md`, sheets `build/justify_wide/`. **Applied (Eisa, 2026-12-03; audited):** `skipOverflow`, a marked
  DEVIATION on in `DEFAULT_JUSTIFY`, off in DigitalKhatt's fit: a kashida / alternate step that would overflow the line is
  skipped and the stretch goes on with the remaining steps (DigitalKhatt ends the whole stretch there and gives the rest to
  the spaces). Ḥafṣ: lines more than 25 / 50 / 100 units past the cap 932 / 134 / 46 → 31 / 0 / 0, the widest space 4.70 × →
  2.38 ×; all readings 4,415 / 691 / 246 → 177 / 0 / 0; scaled lines unchanged. 8,526 of 38,679 lines change, every one a
  line where a step overflowed; with the option off the default, and `--dk` always, are byte-identical to 599c56e on 2,646
  views. Layout per Ḥafṣ page 7.4 → 17.0 ms cold, 1.6 → 4.2 ms warm (half of it shaping steps never seen). `npm test` 48.
  Sheets `build/justify_skip/` (the loosest lines, and the lines with the most kashida steps: p191:14 23, p69:12 17 kashida
  and 20 alternates): **Eisa's eye** on whether any is over-stretched. Not deployed.
- **Next:** feedback from the deployed MVP; ṣilah-wāw spacing and less scaling (text width, shrink features); marks design (docs/04 §2);
  the reading-pack spike (static per-rāwī data so the client needs no Python); mobile shells.

## Thaw of 2026-12-04: sakt on the openings, Yaʿqūb's hāʾ, the yāʾ of tanbīh (Eisa's approval)

Eisa read the live site on 2026-12-04 and approved one thaw for three engine faults; uncommitted, for the audit. Each is an
entry of `data/usul_problems.yaml` (sakt_huruf_openings, ha_jam_yaqub_misses, ya_tanbih_muttasil; with the orchestrator's
go-ahead, Ḥamzah's ha_jam_hamzah_bare_mim and ha_jam_hamzah_dual). Proof: `build/thaw_1204/` (`before.json.gz` from a clean
copy of 5672006, `after.json.gz`, every rāwī's text and rules per slot over 114 sūrahs, `tools/thaw_diff.py`; `diff.md`: every
changed slot in one of the thaw's groups, other 0; `hamzah.md`: every changed slot of Khalaf and Khallād).

- **Sakt** (idah 188; budur 16, 114, 142, 168, 197, 201, 234, 239, 264, 271, 278, 285, 325): the detector now takes the thirty
  unvowelled āyah-first words (was: only الم، المص); the small sīn on every letter, the last too, before a pause sign. The
  font does not anchor U+06DC over a maddah or a bare letter; `web/src/layout.ts` `pieces` sets it over the letter (`SAKT`,
  0.75 size), as the Abū Jaʿfar print draws it (`build/print_sheets/ibn_wardan_p*.png`). Eisa found the first drawing
  (p235) too cluttered: each sīn now stands centred over its own letter at 0.7 size, 45 units above its marks, 90 clear
  of any other letter's sign and 120 of the pause sign (set to the left, level with the highest sīn, as the print has
  it); where two would come closer the join gets a tatweel, or an unjoined letter 40 units of space. Checked on every
  opening shape, also on lines justified 1,500 units tighter (x-scale down to 0.85): `build/print_sheets/sakt_openings.png`,
  `sakt_openings_tight.png` (`tools/sakt_sheet.py`); `web/test/sakt_sign.test.ts` fails on two signs overlapping. 60 slots of Abū Jaʿfar's change;
  the 18 others get the rule with `none` at 23 openings, text unchanged.
- **Yaʿqūb's hāʾ** (idah 54-60, wafi 51): a mīm with no sukūn sign (before a bāʾ or mīm) is sākin; the dual and the
  feminine plural keep ha_jam_yaqub before a hamzat waṣl; Ruways' fifteen dropped-yāʾ places pinned (`pipeline/anchor.py`)
  and read by the new `ha_jam_dropped`. Text: Ruways 76, Rawḥ 64 slots (Rawḥ 12 more rule-only: kasr at the fifteen); none
  left with a kasrah after a sākin yāʾ in 114 sūrahs.
- **Ḥamzah's عليهم، إليهم، لديهم** (wafi 51; the orchestrator's go-ahead the same day; its own entry, ha_jam_hamzah_bare_mim): the
  same bare-mīm cause in ha_jam_yaa. Khalaf and Khallād 47 slots each (42 عليهم, 5 إليهم), all kasr → ḍamm; every slot of theirs
  that changed is in `build/thaw_1204/hamzah.md` (`tools/thaw_diff.py list`), nothing else moves for them but the thaw's
  rule-only rows. The other sixteen, Khalaf al-ʿĀshir included (kasr before a mutaḥarrik, idah 54), get the rule with kasr,
  text unchanged. Print: `build/print_sheets/khalaf_an_hamzah_p013.png`, 2:85 عَلَيۡهُم as in the Ḥamzah book.
- **Ḥamzah's dual عليهما reads kasr** (the orchestrator's audit; ha_jam_hamzah_dual, fixed): wafi 51 names the plural only, and the
  Ḥamzah print leaves عَلَيۡهِمَا plain (p111, 5:23 line 14; p36, 2:229 and 2:230). The listed entry «عليهم، إليهم، لديهم» had been
  anchored by skeleton, which drops the dual's alif, at all eight duals (Ḥamzah ḍamm at seven before the thaw; 5:23:8 too once it
  became an occurrence) and at seven other words (وليهم، أولىهم …, no rule there). `pipeline.anchor` now pins it to the Ḥafṣ
  word (`word_re`): 279 → 264 places. Khalaf and Khallād: seven slots each ḍamm → kasr (diff group 5), 5:23:8 kasr as before;
  Ruways and Rawḥ keep ḍamm by ha_jam_yaqub. The feminine plural عليهن، إليهن (14 places) was kasr for Ḥamzah before and after,
  as the print has it (p36, 2:228).
- **Yāʾ of tanbīh** (wafi 73, budur 28, 65; Eisa): the muttaṣil detector skips the vocative's and tanbīh's alif; 3,639
  slots lose the rule, no text changes.
- **Checks** (logs in `build/thaw_1204/`): `tools/test.py` 457 tests, 44 modules, OK (`tests/test_thaw_1204.py` 14: 13 fail
  on the clean base); `checks.api --surah 1-15` 272,894 / 273,140 agree, explained 246, open 0 (unchanged); `checks.usul_debt`
  open 0; guard 1 over 1-15: words changed, text 110 and rules only 2,645, every one in diff.md's groups; guard 2: two ha_mim_jam
  entries changed («فتاتهم …», idah 56-57; «عليهم، إليهم، لديهم», wafi 51-52); `checks.usul_listed` open 592 pairs in 44 entries →
  371 in 43, all in ha_mim_jam (229 → 8; the same run on the clean base for the before; the 8: أيديهن 12:31, 12:50 for Yaʿqūb, where
  the yāʾ moves and the hāʾ is already ḍamm, and 76:21:1 عاليهم for all four, to reread when sūrah 76's farsh is built); packs rebuilt, `render.pack prove`
  16,908 cases, 1,732 refused, 0 failures; `npm test` 55, `npm run typecheck` clean.

## Upper half: print sheets, farsh marks, letter joins (2026-12-04)

Eisa read the live site on 2026-12-04; this session took the rendering faults. Uncommitted, not deployed.

- **Print sheets.** `tools/print_sheet.py RAWI PAGE…` puts the print's page beside ours (`build/print_sheets/`);
  `--key QARI` dumps the pages after 604, `--offsets` the foot's page numbers. `tools/print_books.json` (file names and
  numbers only): muṣḥaf page n is PDF page n + 4 in all twelve books, read by eye at pages 1, 302 and 604
  (`build/print_sheets/offsets.png`). Main text and margin, from the covers: Qālūn; Warsh (al-Azraq); al-Bazzī /
  Qunbul; al-Sūsī / al-Dūrī; Hishām / Ibn Dhakwān; Ḥafṣ / Shuʿbah; Khalaf / Khallād; al-Layth / al-Dūrī ʿan al-Kisāʾī
  (two books: the ijmālī and tafṣīlī madhhab in the imālah of hāʾ al-taʾnīth); Ibn Wardān / Ibn Jammāz; Ruways / Rawḥ;
  Khalaf al-ʿĀshir (the book's own description, muṣḥaf p615: no khulf between Isḥāq and Idrīs). Not told by the
  covers: how a margin rāwī's difference is drawn where it is not a margin note (not read yet), and the Qālūn book
  prints one wajh each of the munfaṣil (tawassuṭ) and mīm al-jamʿ (ṣilah), so its main text is not the default reading.
- **Farsh mark only where the reading differs (page view schema 5, pack schema 5).** Schema 4 set `farsh` on every
  slot the books have an entry for, and the client drew a dashed bar under it, so Yaʿqūb's وَهُوَ 2:29:16 (Ḥafṣ's text)
  read as a different reading. `render/page.py farsh_mark` now sets it only where a letter differs from Ḥafṣ's (and no
  differing rule colours that letter), the word has no text or is added, or the rāwī has a khulf at the slot; `diff`
  carries the differing letters (`diff_ranges`, letter by letter; the whole word where under half the letters match).
  The client colours `diff` in the farsh colour and draws the bar only for a `farsh` word with no `diff`. Decided in
  the view, not the client, so the pack (which carries word items as they are) and the word card agree. Default
  readings, pages 1-267, after: 174-401 marked farsh words a rāwī (Ḥafṣ 0, was 1,148), all but 22 with letters
  coloured; the other 22 keep the bar (no letter differs: a khulf, no text, or an added word). Packs rebuilt (680
  bundles), `render.pack prove` 16,908 cases, 1,732 refused, 0 failures; `npm test` 52.
- **Joins.** The stroke into a coloured letter stayed black: in DigitalKhatt each glyph carries its exit stroke at its
  left end (a medial hāʾ's advance is all connector, its loop overhangs; the kashida features lengthen that exit), so
  the entry into a letter is the previous glyph's. `layout.ts exitEnd` measures the connector on the outline (the thin
  baseline run from the origin: cut ≤ 100 units thick, top ≤ 130) and `DrawGlyph.join` draws that part in the next
  letter's colour, the glyph split in two clipped halves (SVG clip paths, Canvas clip). MuPDF ignores SVG clips, so
  `npm run render --png` now uses rsvg-convert. Before / after beside the print: `build/print_sheets/joins/`.
- **Render against print, first four sheets (not fixed; each by rāwī, print page, line):**
  - Ibn Wardān p235 L11: the print marks the sakt on each letter of الٓر 12:1:1 (three small sīn); ours draws none.
  - Ibn Wardān p235 L1-2: the āyah end after مُخۡتَلِفِينَ 11:118 is drawn with the key's sign for an end only the Kūfī
    counts, with a foot note that the count does not count it; ours draws a plain end (Kūfī numbering, no ruling).
  - Ibn Wardān p235 L14: a waqf-with-hāʾ sign over the tāʾ of يَٰٓأَبَتِ 12:4:5; ours has none.
  - Ibn Wardān p235 L15: أَحَدَ عَشَرَ 12:4 under the key's arrow for what the qirāʾah alone reads; ours colours the ʿayn
    only (no arrow kind of mark exists).
  - Rawḥ (Yaʿqūb book) p5 L13 هُوَ 2:29:1, L15 وَهُوَ 2:29:16 and فَسَوَّىٰهُنَّ 2:29: a hāʾ al-sakt sign over the word
    (Yaʿqūb's stop with hāʾ al-sakt) and margin notes; ours draws nothing (the farsh bar it had is gone, rightly, but
    the stop form has no mark).
  - Rawḥ p5: four margin notes (L13-15) and the arrows under ترجعون 2:28 and هو; ours has no margin notes at all.
  - Warsh p3, every āyah number: the print numbers by the Kūfī count (the series' rule, its description p614) with
    signs for the other counts' ends; ours numbers by the Madanī akhīr (KFGQPC's Warsh print, Eisa's ruling
    2026-12-03), one less on this page (L2 ٥ against ٦).
  - Warsh p3 L1 ءَأَنذَرۡتَهُمۡ and L4 ءَامَنَّا: underlines with margin notes (another wajh written out; Warsh's three badal
    wujūh); ours none (the wujūh are in the options panel).
  - Khalaf ʿan Ḥamzah p3 L1 (2:6:5 عَلَيۡهِمۡ before ءَأَنذَرۡتَهُمۡ, and ءَأَنذَرۡتَهُمۡ before أَمۡ) and L7 (عَذَابٌ أَلِيمُۢ):
    ours draws sakt bars on the sākin before a hamzah of the next word; the print shows no sakt sign there, but does
    over ٱلۡأٓخِرِ (L4) and ٱلۡأَرۡضِ (L8). Which wajh the print takes is to be checked on its key page, not here.
  - Khalaf ʿan Ḥamzah p3 L1, L10-11, L13: numbered signs over سَوَآءٌ, ٱلسُّفَهَآءُ (twice), يَسۡتَهۡزِئُ for Ḥamzah's stop on
    the hamzah, with margin notes counting the wujūh; ours marks a waqf form only at the page's last word.
  - All four: the print colours a differing word whole (red) with the differing letter in blue; ours colours letters.
  - Line breaks differ on Ibn Wardān p235 L11-12 (DigitalKhatt's lines, one of the 78 pages).

## Batch 5: sūrahs 16-17 (al-Naḥl, al-Isrāʾ) under the freeze (2026-12-04)

No `--thaw`. An Opus agent ran the batch, Sonnet readers / writers / al-Budūr reader; audited by the orchestrator.

- **Pages:** wafi 305-310 (al-Naḥl 305, al-Isrāʾ 307, al-Kahf's heading mid-310); idah 290-297 (al-Naḥl 290, al-Isrāʾ
  293, al-Kahf 299; idah 298 is blank). `farsh_class.CHAPTERS` 016-017. Places: 016 50, 017 47; text cases 1,022.
- **Results (re-run by the auditor):** `tools/test.py` 461 OK, 45 modules; KFGQPC 16-17 27,168 / 27,200, explained
  30, open 2; 1-15 unchanged (272,894 / 273,140, open 0); guards 1-3 0; coverage open 0; freeze passed. The tanwīn
  line's "4 differ" is in 1-15 and was there before.
- **New open uṣūl problem `imala_ruya_wasl_sakin`:** الرؤيا 17:60:10 before ٱلَّتِي gets its taqlīl / imālah in waṣl;
  wafi 155 drops the alif there (no fatḥ, taqlīl or imālah). The 2 open KFGQPC words (al-Dūrī, al-Sūsī). Needs a thaw.
- **Audit fix:** Bazzī's شركائي 16:27:7 was stored with the no-hamz wajh as his default; wafi 305 states that wajh
  and rejects it as not read (as budur 178). Now hamz only, no khulf; the row in `pipeline/out` carries the note.
- **Read from the verse over the prose:** ولنجزين 16:96 (wafi 306: nūn for Ibn Kathīr and ʿĀṣim, two wujūh for Ibn
  Dhakwān, the rest yāʾ); the five verbs of 17:68-69 (wafi 309's prose gives the nūn to both sides; the verse and
  budur 187 give the rest the yāʾ).
- **Fix tables:** `PINS` wafi 306, 308, 309, 234, 299, idah 295, 296; `UNPIN` wafi 272 (16:79:5), wafi 286 (16:54:10);
  `FORMS` رسل with a shaddah on the rāʾ (wafi 251); `farsh_rasm` `OPEN` + 16:76:28, 16:121:6, `RASM` Hishām's
  16:120:2, 16:123:7 (wafi 210). `kfgqpc_explained` + 32 words, `coverage_explained` + 4.
- **al-Budūr:** confirmed 43, to Eisa 0, to the auditor 4: فهو 16:63:12, 16:75:15, 17:72:6, 17:97:4, where al-Budūr
  has no sentence; the books stand (wafi 201-202, idah 192-193).
- **Left:** `wanted` on باق 16:96:7 (waqf-only yāʾ); Ibn Dhakwān's default at 16:96:8 and Ḥafṣ's four sakt rows
  (wafi 310, pending) wait on Eisa; al-Futūḥ v3 p306 fn 3 (17:44:12) not opened; `pipeline/out` wafi p293 rows 4-5
  still rejected by the validator (older); packs for pages of 16-17 not built.

## Second thaw of 2026-12-04, and the upper half for sūrahs 16-17 (Eisa's approval)

- **Thaw (9944965):** (1) a listed imālah entry's wujūh (its stop reading) reached the waṣl-before-a-sākin cases, and
  listed-only words were never sorted into that case: `usul_tables.listed_wujuh` returns None for `imala_wasl_sakin`
  and `_ra`, `api._occs` refines `imala_listed` (wafi 155-156; تراءا 26:61 kept, wafi 146). Marks in waṣl before a sākin
  144 → 0 over 114 sūrahs × 20. (2) the word-list imālah verbs matched with the ṣilah's small wāw / yāʾ removed: وزاده
  2:247:31, جاءه at six places (wafi 150-151). 309 slots changed, other 0 (`tools/thaw_diff.py --thaw 1204b`,
  `build/thaw_1204b/`); KFGQPC 1-17 300,063 / 300,340, open 0; `tests/test_thaw_1204b.py`. Left open:
  `khallad_sakt_al_waqf_unenforced`; listed-only imālah words get no rule at a stop (`usul_listed` 373 pairs).
- **Upper half:** `render.pack` scope follows the built sūrahs (`last_surah()`); packs pages 1-293, 740 bundles; prove
  16,922 cases, 1,574 refused, 0 failures; 3,157 views; `npm test` 74, typecheck clean; pause signs 0, bar overlaps
  0 / 0. New farsh choices: Ibn Dhakwān 16:96:8, Ibn Wardān 17:69:13, Warsh 17:62:2. Nine sheets beside the prints
  (`build/print_sheets/s16-17/`): farsh, khulf, sajdah and الرؤيا 17:60 agree; differences are the known classes
  (margin notes, stop-form signs, engine gaps: tarqīq / taghlīẓ, idghām ṣaghīr across words, ikhfāʾ) and one new
  observation: the prints' mid-verse line breaks differ from ours on pages 272, 273, 278, 282, 289, 293 (not checked
  against KFGQPC per word). New open problem `ya_idafa_lalli_wrong_places` (a bar under ٱلۡأَعۡلَىٰ 16:60:9). Not deployed.

## Thaw of 2026-12-05 (Eisa's approval and rulings of that day)

The proposal `build/thaw_1205/proposal.md` (patches 01-06 against 71b6ffe), applied with Eisa's rulings
(`docs/decisions.md`, "Eisa's rulings of 2026-12-05"); every page that changes a reading re-read.

- **01 لعلي:** a PINS entry keeps the row's six places; the 21 others (العلي، الأعلى، العلى) lose the ya_idafa rule
  (wafi 187). 420 slot records, no text.
- **02 Khallād's stop** (wafi 106, budur 24-25; Eisa): `constraints.at_stop` adds `waqf_al` from the stop form; the
  allowed pairs (sakt, naql), (sakt, sakt), (none, naql). With no stop form chosen the stop takes the first form the
  constraints allow (naql without sakt): `Mushaf.read`, `render/pack.py indices`, `web/src/pack.ts stopForm`; an explicit
  taḥqīq stop without sakt is refused. The stop on شيء stays outside. No change to a reading without a stop.
- **03 al-Sūsī 41:50:6-7** merged (wafi 62, budur 286): the Hūd 11:10 iẓhār pin had taken the Fuṣṣilat place too.
  `checks.mudgham` reports a list item with no pair that can merge (wafi 53) or a place cut by an item's edge as
  `no_pair`: missed 14 → 3 (4:81:7 ×2, a farsh word; 97:5:5, across sūrahs), no_pair 10.
- **04** `data/profiles.yaml`'s twelve flow cites quoted; the loader reports a key with no value. **05** the guard's
  optional file named rightly in the docs and docstrings. **06** «إلى ربي إن» at 41:50:19, not 41:50:18 (idah 162, wafi 356).
- **07 4:34:21** rafʿ for Ruways, Rawḥ, Isḥāq, Idrīs (budur 79, Eisa; idah 232 fn 3 says naṣb for them; both prints
  p84 show rafʿ, `build/thaw_1205/s434/`): the farsh row and case k286.
- **08 the rasm's open slots** spelt as the rāwī's print: Qunbul's and Ruways' سراط with a ṣād and small sīn (22 slots
  in 1-17), Ibn Dhakwān's 5:89:10 a dagger alif, 10:16:8 the alif kept with U+0652 (KFGQPC's own never-read mark,
  not U+06DF; Qunbul and al-Bazzī's first wajh; KFGQPC's Qunbul now agrees, its explained entry removed), حيي 8:42:29
  the small yāʾ (ten ruwāt; KFGQPC's Warsh writes the full form, not flagged by checks.api). `OPEN` keeps 9:19:2, 9:19:4;
  7:161:18 moved to `RASM`.
- **09** `usul_problems`: fixed (commit pending) `ya_idafa_lalli_wrong_places`, `ya_idafa_fussilat_rabbi_on_ila`,
  `khallad_sakt_al_waqf_unenforced`, `idgham_kabir_list_misses`, `jaa_al_ishba_spelling` (no change: the maddah stands);
  new open, causes written, not fixed (out of scope): `listed_sura3_unapplied`, `munfasil_on_opened_ya_idafa` (148
  slots, 998 pairs), `jaa_al_badal_free_of_ibdal`, `alan_badal_one_choice`, `idgham_kabir_label_mithlayn`.
- **10** Ḥafṣ's four sakt places as farsh rows and no basmalah wujūh: written for batch 18 in docs/extraction.md §2.
- **Proof:** `tools/thaw_diff.py --thaw 1205`, 114 sūrahs × 20 (`build/thaw_1205/diff.md`): 01 420, 03 2, 06 40, 07 4,
  08 57 (سراط 44, 8:42 10, 10:16 2, 5:89 1), other 0. KFGQPC 1-17 300,064 / 300,340 (+1, Qunbul 10:16:8), open 0;
  quick 3,474 / 3,481; usul_debt 1-17 open 0, unread 0; usul_listed 373 pairs in 44 entries (unchanged); farsh_written
  0 / 0, 2 slots wait; guard 1 on 1-17: 61 texts, 40 rules-only, all accounted for above. Tests: 492 in 50 modules.
  New: `tests/test_thaw_1205_{lalli,kabir,fussilat,farsh}.py`, `test_mudgham` (cut and stray items),
  `test_data` (an unquoted cite), the Khallād tests in `test_api`, `test_pack`, `web/test/global.test.ts`.
  Packs rebuilt (740 bundles), `render.pack prove` 16,922 cases, 1,574 refused, 0 failures; constraint proof 0
  failures (Khallād 1,601); `npm test` 80, typecheck clean. Not committed, not deployed.

## The rasm's marks: 9:19 on the rasm, the round zero (Eisa, 2026-12-05)

- **Ruling** (docs/decisions.md, "The rasm's marks"): a wajh on the ʿUthmānī rasm, a letter never read with the round
  zero, an alif the rasm lacks a dagger alif.
- **Code point:** the round zero is U+0652 in KFGQPC's Ḥafṣ text and so in the spine (3,988 letters: the wāw of
  2:5:1, the alif of 27:21:5; the oval zero U+06E0, 66; the sukūn U+06E1). Unicode's "rounded zero" U+06DF is not used
  by KFGQPC's Ḥafṣ text, and its Qunbul and al-Bazzī texts use it for another sign (13:5). DigitalKhatt's own text uses
  U+06DF for the round zero and U+0652 for the sukūn, and hb-madina draws them so. The data keeps U+0652.
- **9:19:2, 9:19:4** (Ibn Wardān's khulf wajh, the order as the data has it; idah 269, budur 134): on Ḥafṣ's letters,
  the yāʾ of the first and the alif after the mīm of the second with U+0652; out of `farsh_rasm.OPEN` (now empty).
  `tests/test_farsh_written.py` plants the old full-letter spellings (refused). **10:16:8** unchanged: it already had
  U+0652 (commit 53107d1).
- **Found:** the app draws every U+0652 sukūn-shaped (no `0x0652 → 0x06df` in `MADINA.map` / `FONT_MAP`), Ḥafṣ's
  own never-read letters included; not changed (web/src). Sheets `build/eisa_questions/13g_*`, `13h_*` (the app now,
  and plain shaping with the map).
- **Proof:** `tools/thaw_diff.py --thaw 1205b` (`build/thaw_1205b/diff.md`): Ibn Wardān 9:19:2, 9:19:4, other 0.
  KFGQPC 9-10 34,629 / 34,650, open 0, the same before and after (Qunbul 10:16:8 agrees); quick 3,474 / 3,481, open 0;
  farsh_written 0 / 0, 0 slots wait. Packs rebuilt (740 bundles), `render.pack prove` 16,922 cases, 1,574 refused,
  0 failures. Not committed.

## Third thaw of 2026-12-05: the five documented uṣūl problems (Eisa, «fix all»)

Each page re-read for this thaw (wafi 53, 74, 76-77, 94, 109, 145, 152-157; idah 119-120, 140; budur 146-147).

- **E1 `listed_sura3_unapplied`:** the cause was general: `usul_tables._imala_listed_places` read an imālah entry only when it
  gave al-Dūrī ʿan al-Kisāʾī imālah; now any entry that gives some rāwī taqlīl or imālah. Six anchor pins keep the newly read
  entries to their pages' places (wafi 154-156, idah 140, wafi 145: no context words of «من أنصارى إلى الله», «ترى المؤمنين»; القهار
  majrūr only; not ٱلۡقَاهِرُ, the bare مثوى, بِإِذۡنِهِۦ مَا 42:51; the khulf entry of المحراب on 3:37, 38:21 only, the majrūr's
  imālah alone). A one-word naql entry with the hamzah inside the word (ملء 3:91 Ibn Wardān, idah 120; ردءا 28:34, wafi 109,
  idah 119) is the new category `naql_listed`, at a stop too. Text: Ibn Dhakwān 10 slots (wujūh imālah, fatḥ; 3:39, 19:11 imālah
  only), al-Dūrī ʿan al-Kisāʾī 6 (أنصاري ×2, الجوار ×3, تترا), Khalaf, Khallād, Abū al-Ḥārith تترا, Warsh تترا taqlīl, Ibn Wardān
  مِلُ and رِدٗا, Qālūn, Warsh, Ibn Jammāz رِدٗا (KFGQPC prints رِداٗ). Left: Abū Jaʿfar's tanwīn as alif in ردءا in waṣl (idah 119),
  the unplaced آذانهم، آذاننا، البارى، مشكاة، هداى.
- **E2 `munfasil_on_opened_ya_idafa`:** no munfaṣil where the rāwī only opens the yāʾ (`Mushaf._occs`); with a khulf (Qālūn 41:50:19,
  al-Bazzī and Qunbul 28:78:6) `read` drops it when the yāʾ is opened (`Mushaf._live`). 148 slots, 998 pairs, no text.
- **E3 `jaa_al_badal_free_of_ibdal`:** wafi 94 ties the length of the alif after the second hamzah of جاء آل to that hamzah's
  wajh: tas-hīl → a badal with its three lengths; ibdāl → qaṣr (one alif dropped) or ishbāʿ (a third alif), «يتعين». On an
  ibdāl wajh the badal occurrence goes (`Mushaf._live`); no constraint (the badal key is the span's). Default unchanged.
- **E4 `alan_badal_one_choice`:** the lām of آلآن is Warsh's own key (`badal@10:51:7`, `badal@10:91:1`); `data/constraints.yaml`
  `warsh_alan_*`: budur 147's first state (7) and its third and fifth (13 with the span's other badal; the same tuples before or
  after). Reachable: 10:51 13, 10:91 alone 7, 10:91-92 13; the rest refused. The lām keeps the ʿāriḍ and līn bindings it had as
  the span's badal (a question, below). al-Ḍabbāʿ 178-180 (`data/tahrir/dabba.yaml`) counts 14 with a tawassuṭ of the first alif:
  not modelled.
- **E5 `idgham_kabir_label_mithlayn`:** `usul.Occ.case`; a mutaqārib merge carries the table's «mutaqāribayn» case (wafi 53, 62).
  8,818 records (al-Sūsī's 439 merges), label only.
- **Proof:** `tools/thaw_diff.py --thaw 1205c` (`build/thaw_1205c/diff.md`), 114 sūrahs × 20, other 0. Tests:
  `tests/test_thaw_1205c.py` (14, all fail on 27360a5). Numbers in `build/thaw_1205c/` and STATUS. Not committed.

## Render loose ends, and the questions prepared for Eisa (2026-12-05)

Moved here from STATUS.md at its cleanup of 2026-12-07; the commit is 31a8d71.

- **Render loose ends closed** (audited): the stale `mark_on_waqf_form` note removed; a rāwī's verse that runs over the
  page is read in waṣl (`render/page.py page_span`; 26 crossing pages, 2 word texts change, al-Sūsī 24:36:14 /
  24:37:1, as his print's p355 opens); place keys show the rāwī's verse with Ḥafṣ's beside it; `farsh_feature`
  labelled in `web/src/labels.ts`; the font's OFL 1.1 notice published beside it (`hb-madina.otf.LICENSE.txt`).
  Recorded then as not deployed; the site deployed with the packs of 1-604 (2026-12-07) is built after it.
- **Prepared for Eisa:** `build/eisa_questions/questions.md` (27 of the reading items settled from the pages and
  prints, 7 questions left; `settled.md` lists the data changes implied). His rulings of that day are in
  `docs/decisions.md`; `build/thaw_1205/proposal.md` was applied in the thaw of 2026-12-05.

## The repo for a human engineer (Eisa, 2026-12-05, «do all 7»)

Eisa asked for the repo to suit a human engineer's workflow; seven changes from the review of that day, no reading changed.

- **Packaging:** `pyproject.toml` (PyYAML; extras `render`: uharfbuzz 0.57.0, fonttools, pymupdf <2, numpy, Pillow) and
  the repo's own `.venv`; 26 files no longer point at `../mushaf/.venv`. **CI:** `.github/workflows/ci.yml` fetches
  `sources/`, builds the spine and runs `tools/test.py -j 4` (tests needing `books/` skip), and typechecks `web/`.
  **Commit subjects:** 72 characters at most, details in the body (CLAUDE.md, docs/README.md).
- **`data/usul` is the source:** the unify scripts, `pipeline/unified/`, `open_sort.yaml` and `prompt_unify.md` retired
  (`unify_merge` was first shown to rebuild `data/usul` byte for byte); `python3 -m pipeline.anchor --write` recomputes
  listed places and rewrites nothing on the committed tables (`tests/test_anchor_write.py`, with a planted lost place).
  The farsh hand fixes (`PINS`, `FORMS`, `UNPIN`, `EXTRA`) moved to `pipeline/farsh_fixes.py`; sūrahs 1-17 combine as
  before (004 and 005 built the same by HEAD's code).
- **Legacy deleted:** `render/slice.py`, `pipeline/sheet.py`, `rules_sheet.py`, `unified_sheet.py`,
  `crosscheck_budur.py`, `categories_proposal.yaml`; the old renderer's reference outputs committed as
  `tests/fixtures/old_renderer/` (numbers only), so `test_lines` and `layout.test.ts` no longer skip.
- **`usul.py`:** `_detect` (248 lines) and `_step` (253) split into 33 detectors and 32 transforms, each its own
  function, run from `_DETECTORS` and `_TRANSFORMS` in the old order (largest function now 49 lines).
- **Thaws:** the eight dated `tests/test_thaw_*.py` regrouped by behaviour into ten modules (`test_sakt`,
  `test_ha_mim_jam`, `test_munfasil`, `test_imala`, `test_listed_entries`, `test_badal`, `test_idgham_kabir`,
  `test_ya_idafa`, `test_farsh_rulings`, `test_api_choices`; the same 57 tests); `tools/thaw_diff.py` labels each
  change itself and takes the thaw's `--tables` and `--slots` (the third thaw's snapshots: 10,168 slots, other 0, as
  recorded; `tests/test_thaw_diff.py` with planted changes outside the thaw). `render/` uses the public
  `Mushaf.prepare`, `farsh_texts`, `stop_word` (docs/api.md).
- **Proof:** `tools/golden.py` before (a clean copy of 2dc345e with the same data and rows) and after: every rāwī's 114
  sūrahs, `checks.api` 1-114, `usul_debt`, `usul_listed`, counts, farsh 12-13, guard 3 and the footnotes identical;
  guard 1 the same six changed words, named in the after as caused by `data/farsh_books/005.yaml` (the drift below), not
  by any changed engine file. The subagent's own run: the same, plus 1,560 random-choice `apply` runs on sūrahs 1-3 with
  identical text and the same order of `choice.get` calls. Packs rebuilt: 741 bundles identical but for the input hash,
  the 20 catalogues but for the method's name in a cite. Tests 515 OK (55 modules), web 88 OK (none skipped), typecheck clean.
- **Found and fixed:** `combine 4` and `combine 5` no longer rebuilt the committed files (HEAD's code built the same):
  004 lost its hand comment at 4:34:21, 005 gained أكل 5:3:17, which `tests/test_pipeline.py` calls planted (idah 209).
  The rebuild of 1-17 that checked the `farsh_fixes` move showed it. Cause: wafi 224's row on الأكل had no form, so it
  reached the verb أَكَلَ; the page's examples (6:141, 13:4, 34:16) are the noun, so it now takes idah 209's noun-only
  form (`farsh_fixes.UKUL`). The comment is `farsh_fixes.NOTES`, written above the entry. `python3 -m
  pipeline.farsh_books stale` lists built sūrahs whose file combine no longer makes (1-17: none; 5 min); a batch's first
  half runs it on the other built sūrahs; `tests/test_farsh_rebuild.py` plants a hand edit and the form's removal.
- **Book text out of `farsh_fixes.py` (Eisa, «fix those two»):** `EXTRA`'s 65 rows, each with its page's quote,
  moved whole to the private rows repo (`pipeline/out/farsh/extra.yaml`, a comment above each row) and loaded from
  there: `combine` reads the quotes (rows sharing a quote are paired, rows ordered on their page), so they could not
  simply be dropped. The 93 quoted comments are English with their page cites. Proof: every table equal to HEAD's
  (`EXTRA` loaded from the file included), `farsh_books stale` 1-17 none. Still in the public repo: about 577 quoted
  Arabic phrases of three words or more elsewhere (prompts, `pipeline/anchor.py`, `data/usul`, the history files, …),
  and everything already pushed stays in git history. The subagent worktree of the cleanup removed.

## Tools for hand edits: `tools/check.py`, `data/farsh_edits`, the farsh editor (Eisa, 2026-12-06)

Moved here from STATUS.md at its cleanup of 2026-12-07. Commits 5e422b4, a6bb036, ce4616a.

- **`tools/check.py`** (5e422b4): one command after any edit to the farsh or the uṣūl, by hand or by an agent: the
  changed files checked (problems the base did not have), every rāwī's reading at the base and now with KFGQPC's and
  al-Futūḥ's verdicts, guard 3, farsh_written, stale; exit 1 on a problem. Tried on a wrong farsh edit (Warsh moved to
  Ḥafṣ's group at 2:10:12: caught by the file check, KFGQPC and al-Futūḥ; about 1 min) and a misspelt uṣūl wajh
  (Qālūn's munfaṣil: caught; 3,218 words counted; about 5½ min). `tests/test_check.py`; docs/checks.md §4.
- **`data/farsh_edits/SSS.yaml`** (a6bb036): hand corrections by Eisa or an agent, applied last by `combine` and the
  text build, so they survive any rebuild; three kinds (a group's text, a place's statements, no place). `python3 -m
  pipeline.farsh_edits show SLOT | apply N | check`; `tools/check.py` reports a built file that is not what its
  rebuild makes (a hand edit, or edits not applied) as a problem. First file: 009.yaml, the two 9:19 corrections of
  4014d21, which a text rebuild had silently dropped (their written texts fail the rasm check); now status `edited`.
  `tests/test_farsh_edits.py`; docs/data.md, extraction.md §2.
- **The farsh editor, `.venv/bin/python tools/editor.py`** (ce4616a): a local page (127.0.0.1:8765) with each place
  beside its book page and KFGQPC's word; forms for the three kinds, checked as typed (the file's rules and the
  writers' checks, through `farsh_text.case_at` / `case_groups`); Save, Apply, Check in the page. Tried in the
  browser: save → Apply → remove → Apply at 9:36:7 left `data/` byte-identical. Found on the way: a text with its
  marks stripped passes the writers' check (a bare letter reads as sākin), so the editor warns at two bare letters
  (no written text does); a rāwī with khulf in one option only is now refused (the books never have it, 0 of 186).
  `tests/test_editor.py`. Next then: the review of sūrahs 18 on in it ("models draft, Eisa reviews", decisions.md),
  then a qāriʾ shorthand in the rows if wanted.

## Farsh of sūrahs 18-114 (2026-12-06/07, one batch)

Eisa: all the farsh in one go, the uṣūl table in one go afterwards. `python3 -m pipeline.batch --surah $(seq 18 114)`,
writers on Sonnet, settling and triage on Opus, audit by the orchestrator. No frozen file changed; 1-17 byte-identical.

- **Built:** 1,378 places; 2,448 written cases on 2,918 slots, validator 0 problems, 43 flagged `wanted`. Nine sūrahs
  have no farsh (93, 95, 100, 103, 105, 109, 110, 113, 114).
- **al-Budūr** (third reading, 388 verdicts): 308 confirmed. The disagreeing places were re-read on the pages; about
  23 row errors fixed, most of them a Durrah rāwī given Ḥamzah's wajh where his aṣl stands.
- **KFGQPC**, all 114: 618,591 / 619,390 agree; 706 explained, 93 open, all under open `usul_problems` entries.
- **Guards:** guard 1: 0 differences in 1-17; guard 3: 40 contradictions and 42 feature changes, all explained
  (`data/farsh_usul_explained.yaml`, new); guard 4: 8 words documented. Coverage: al-Wāfī 35, al-Īḍāḥ 12 explained, 0 open.
- **Code:** `farsh_books.mark_base`; `farsh_text.sakin_after` (the rāwī's own next word decides the waṣl vowel,
  27:66); `farsh_marks` reads KFGQPC's merged tanwīn; `tools/check.py` accepts a sūrah with no farsh; the pilot's
  file name. Rasm entries for about 25 slots (`farsh_rasm.RASM`), each with its page.
- **The uṣūl list** (open in `data/usul_problems.yaml`, 21 entries, 63 slots): imālah of the openings' letters; three
  words al-Kisāʾī tilts alone; imālah on a yāʾ-spelt alif; أحيا at a verse end; imālah before a sākin across a sūrah's
  end; two hamzahs after a farsh hamzah (19:3, 19:7); iltiqāʾ before a farsh waṣl; أخذتها 22:48; معي 26:62; يا عبادي
  43:68; two yāʾāt zawāʾid (27:36, 54:8); the nūn of يس and ن; idghām kabīr across a yāʾ zāʾidah 18:24; أأعجمي; عادا
  الأولى; Ḥamzah's idghām at 37:1-3, 51:1, 77:5, 100:3; ṣilah of the mīm before a farsh hamzah 40:26; يألتكم 49:14;
  رأى in al-Najm; لؤلؤ 56:23; al-Bazzī's tāʾ 80:10.

**Questions the pages do not settle** (data as stated; nothing here is a ruling):

1. 19:19:6 لأهب: whether the yāʾ of Warsh and Abū ʿAmr (and Qālūn's khulf) is written on the rasm (wafi 317, idah 306). In `OPEN`.
2. 33:4:12 اللائي: how the tas-hīl is spelt (wafi 342; KFGQPC's Warsh form), against 58:2 and 65:4.
3. 55:56 / 55:74 يطمثهن: al-Kisāʾī's three ways tie two places (wafi 365-366, budur 311); only the first is built.
4. 19:41:8, 19:51:10 نبيا for Abū Jaʿfar (idah 115; budur 120, 253).
5. 43:85:13: budur 291 names the tāʾ and yāʾ the other way round from the books and gives Abū Jaʿfar a different
   reading from idah 359-360; the data follows al-Īḍāḥ.
6. 69:42: the dhāl applied from idah 327 fn 2, which states it at al-Naml.
7. 81:24:5 بظنين: how the ẓāʾ is encoded (wafi 378, idah 388; Abū ʿAmr's print p. 586).
8. 57:24:10: how a whole dropped word is stored (wafi 368).
9. 80:25: Ruways' kasr at the start and fatḥ in waṣl (idah 287); the data has no start condition.
10. Waqf-only forms (58:2, 58:4, 76:4, 76:15-16, 101:10, هاد / واق): whether they split a place's groups.
11. Shuʿbah's ishmām on the sākin dāl (18:2, 18:76): a text mark or a feature.
12. 46:17: how Hishām's idghām is marked (wafi 361).
13. 29:32:10: which nūn wafi 304's kasr falls on.
14. 47:7 (and 3:160:2): wafi 202's general sukūn row reaches jussive places.
15. 46:12 al-Bazzī's khulf (wafi 350); 45:6 Ruways (idah 251 fn 4 against 360).
16. 41:44: the idkhāl in أأعجمي for Qālūn and Abū ʿAmr (wafi 85, 89).
17. `pipeline/farsh_fixes.py` keys at 55:74 and 55:78: Qurʾān-word skeletons that `tools/check.py` counts as book text.

## The uṣūl pass (thaw of 2026-12-07)

Eisa, 2026-12-07: «Ok, I approve the thaw. Fix all usul». The 23 open entries of `data/usul_problems.yaml`, each from
the pages it cites; written by a subagent, audited by the orchestrator. Base 419c3f0.

- **Fixed (22):** the openings' letters (six engine cases, all twenty ruwāt, wafi 284-285, idah 141, 144); al-Kisāʾī's
  four places (anchor PINS, a new `also_slots` key); the yāʾ-spelt words with an alif (three listed entries) and the
  imālah mark placed before a pronoun suffix (also moves the mark at 5:32:23, 41:39:15 أحياها and 17:23:15 كلاهما onto
  the word's own alif, wafi 148); أحيا at 53:44; 20:135 across the sūrah's end (`cases.refine`); a new engine case
  `iltiqa_sakinayn_kasr` (أَنِ 20:77, 26:52; also Abū Jaʿfar's مِنِ ٱجۡلِ 5:32:1, idah 239); أخذتها 22:48; معي 26:62; يا
  عبادي 43:68 (all twenty, the yāʾ written where Ḥafṣ has none); the yāʾāt zawāʾid at 27:36 and 54:8; the label on يس and
  ن; no idghām kabīr across a kept yāʾ zāʾidah (18:24); أأعجمي (idkhāl for Qālūn and Abū ʿAmr, settled by budur 284;
  Hishām's isqāṭ written); عادا الأولى (the tanwīn merged, Qālūn's ؤ); Ḥamzah's idghām at 37:1-3, 51:1, 77:5, 100:3 (wafi
  350, idah 68); 40:26 and 49:14 through two farsh edits (`data/farsh_edits/040.yaml`, `049.yaml`); رأى in al-Najm; لؤلؤ
  56:23; al-Bazzī's ṣilah before his tāʾ (80:10); Abū Jaʿfar's ردا (idah 119). 19:3 / 19:7 were already right on the
  base: a regression test only.
- **Proof:** `build/thaw_1207/diff.md`, 753 changed (rāwī, slot) pairs at 63 slots, `other: 0`; every slot under its
  entry in `build/thaw_1207/slots_by_entry.md`. Each fix has a test that fails on 419c3f0 (`tests/test_imala.py`,
  `test_ya_idafa.py`, `test_idgham_kabir.py`, `test_engine_gaps_iltiqa.py`, `test_usul_problems_fixed.py`).
- **KFGQPC**, all 114: 618,591 → 618,664 / 619,390 agree; 799 → 726 differ, explained 706 → 726, open 93 → 0; guard 4
  8 → 2 words. 1-17 unchanged (300,064 / 300,340). `data/kfgqpc_explained.yaml`: kfgqpc_muqattaat 49 → 74 words (the
  openings' marks), kfgqpc_tokens 64 → 58 (40:26:14 gone), kfgqpc_sura_wasl 8 → 9 (20:135:11).
- **Listed entries:** 325 → 322 open pairs, 34 → 32 entries (`usul_listed_open_after_thaw` stays open as the standing list).
- **Not done:** Abū Jaʿfar's wujūh in عادا الأولى (idah 117 does not name them); the madd before a merged tāʾ (Ḥamzah's
  idghām, al-Sūsī's); Shuʿbah's sākin yāʾ at a stop at 43:68:1 is not under test (read refs are whole verses).

## Packs for the whole muṣḥaf and the pack contract (2026-12-07)

For the apps (Eisa, 2026-12-07: they wrap the web renderer and download the packs at runtime). Written by a subagent
for the orchestrator to audit. No frozen file touched; no engine or data change.

- **`render.pack prove` crashed** (FileNotFoundError near p393-400): it sampled `pages_in_scope()`, which follows
  `data/farsh_books` and became 604 pages with the farsh of 18-114, while packs existed to 293. It now samples what is
  built (`built_pages`, from `index.json`; 42 pages a rāwī or one in seven, plus every page with a word on 3+ keys)
  and lists the scope's unbuilt pages. `tests/test_pack.py ProvePages` (fails on the old code: it asks for pages
  past the 16 built).
- **One page could not be packed:** al-Sūsī p355. His verse 24:36 runs over from p354 (`page_span`), and the idghām of
  24:36:14 colours 24:37:1, the page's first word: a rule `off_page` in the view, which pack form refused. Not an
  engine fault (the view is right). Pack form now carries such a rule first on the page's first word with its own
  `slot`, and `resolve` (pack.py and pack.ts) keeps a rule's own `slot`; older packs have none, so an older resolver
  reads them the same. Schema kept at 5 (no app exists yet; the web ships with the packs). `SAMPLE` gains ("susi", 355).
- **Packs for pages 1-604**, twenty ruwāt: 1,520 bundles, 0 errors, 712 s wall with `--jobs 8` (5,578 worker-s).
  `prove`: 35,079 cases, 2,703 refused (all Warsh's), 0 failures; constraint proof 0 mismatches for every rāwī
  (Warsh 14,234 compared, Qālūn 11,717, …); unbuilt 0. `vectors`: 64 a rāwī.
- **Views:** all twenty ruwāt exported on 294-604 too (and the older exports redone after the farsh of 18-114 and the
  uṣūl pass: Ḥafṣ, Warsh, al-Sūsī 1-604; all twenty 1-49, 268-293), with shape dumps, for the corpus checks and the
  parity test; none is published (every page of every rāwī has a pack). 8,412 views. Pause signs: 53,808, 0 within
  40 units of another glyph (`pause_collisions.ts`); mark overlaps over 12,080 pack pages, default and worst-case
  choice (413 keys set): 0 and 0 (`mark_overlaps.ts`).
- **A bundle's bytes followed the hash seed.** `as_base` was a dict made from a set, so two builds of the same content
  could write it in different orders. It is now in the page's keys order. Proof: two full builds with different input
  hashes (before and after the fix), 792 of 1,520 bundles byte-identical as published, and every one of the other 728
  has a page with two `as_base` keys; against the deployed packs of 1-293 (a third input hash), 385 of 740 identical,
  the other 355 all with such a page (the twenty p289-296 bundles also gained pages 294-296);
  `tests/test_pack.py SameBytes` builds one page under two hash seeds (fails on the old code).
- **The pack contract** ([packs.md](packs.md)): `web/public/pack/v5/index.json` (per bundle: file, pages, sha256,
  bytes; per rāwī: the catalogue), files named by the first 16 hex digits of their sha256, `_headers` caching them for
  good. The build's input hash is not published (it is one value for every bundle and changes with any edit). The
  web app reads the same index (`pack.ts PACK_SCHEMA`, `packIndexPath`; `site.json` schema 2 keeps views and sūrahs).
  The publish fails if a bundle's schema is not the resolver's or the tree is not its index (`pack_contract.ts
  packTreeProblems`); `web/test/pack_contract.test.ts` with broken inputs.
- **Sizes:** 1,541 files under `pack/v5/` (index, 1,520 bundles, 20 catalogues), 197.7 MB raw, 22.6 MB gzip; one rāwī
  9.1-12.3 MB raw, 1.0-1.3 MB gzip; the index 289 KB (91 KB gzip); 1,545 files in `web/public/`.
- **Sheets** (print beside ours): `build/mobile_packs/sheets/` (Ḥafṣ 400, Warsh 450, Qālūn 520, al-Dūrī 600, Ibn
  Wardān 500, Khallād 350).
- **A test's expectation moved with the data:** `web/test/global.test.ts` expected Warsh's `imala_ya` to fill only
  `imala_alif_tanith`; over 1-604 the catalogue also ties `imala_ras_ay_ha` to it (pp584, 595, where the engine gives
  the two the same wujūh, `api.tied`). The test now takes the ties from the catalogue. Not judged here.
- **Test time:** `npm test` reads every exported view and shape dump (8,412 views, 953 MB of dumps): 93 tests pass, about
  6 min (the layout and labels tests some 2 min each). Python: 628 tests OK (61 modules, 3½ min).
- **Not decided:** how long an old schema stays published and where its files come from (STATUS, Waits on Eisa).
  (Ruled 2026-12-07: an old schema stays published, frozen; decisions.md.)
- **Deployed:** the live site's `pack/v5/index.json` (al-mushaf.pages.dev) is byte-identical to the local
  `web/public/pack/v5/index.json` (1,520 bundles to p604), checked 2026-12-07 at the STATUS cleanup; the Android run's
  check c (`mobile/report/android/result.json`) found the live site to be the build its seed was made from.

## The app entry and the mobile shells (2026-12-07)

Moved here from STATUS.md at its cleanup of 2026-12-07. Decisions: docs/decisions.md, Rendering (the apps wrap the web
renderer in a Capacitor shell that bundles the web build and the packs of all twenty ruwāt, and syncs changed packs).

- **The app entry** (9902d64, 6843f61): `web/src/app.ts`, `store.ts`; `npm run build:app` (docs/render.md "The app
  entry"). Web `npm test` 111 (110 run in full, the 111th with `store.test.ts` alone), typecheck clean.
- **The Android shell** (1686f72; `mobile/`, `node mobile/scripts/android.mjs`): built and run unattended in the
  emulator, all checks pass (offline start on the bundled packs, pages of six ruwāt, sync of changed files into device
  storage and reading them back, a wrong file refused); debug APK 38.4 MB (`mobile/README.md`,
  `mobile/report/android/result.json`; emulator only).
- **iOS:** the spike passed on the simulator (branch `mobile-spike`, not merged). The iOS shell, to be built and run on
  a GitHub Mac runner (Eisa's choice), is written on branch `ios-shell` (6e096be: `.github/workflows/ios.yml`,
  `mobile/scripts/ios.mjs`, a test-only probe, `web/scripts/assets_from_site.mjs`) and tested on Linux only; nothing
  has run on a Mac: run 47899600743 sat queued during a GitHub Actions incident (2026-12-07).

## The reader's shell, step 1 of 2 (2026-12-07)

From the critique of the web reader (`.impeccable/critique/2026-12-07T20-29-43Z__web-index-html.md`) and Eisa's
"Madinah print" mock-ups of the same day. `web/index.html` and `web/src/demo.ts` (docs/render.md "The reader's
shell"): the page fitted to the screen both ways (F2); on a phone the page alone with a running head and folio, two
bars on a tap; on a wide screen one bar and a View menu (F4, F17); swipes, edge taps and a labelled pager in the muṣḥaf's
direction (F1, F8, F21), arrows after a select (F13), scroll to the top and a placeholder on a turn (F15, F28); a
marked word's card on a tap, any word's on a long press; resume of rāwī and page, a first-visit line (F3); line numbers,
timings, Painter and the slot range behind `?dev` (F10, F16, F11); the rise only on a turn (F19); a plain error with
Try again (F23); Beside Ḥafṣ off for Ḥafṣ (F18). The juzʾ in the running head comes from KFGQPC's Ḥafṣ data
(`site.json juz`, `assets.mjs`; it fails unless the juzʾ run 1 to 30 over the 604 pages). Step 2 (Go to sheet, grouped
rāwī picker, Compare with…) is next.

## The reader's shell, step 2 of 2 (2026-12-07)

`web/index.html`, `web/src/demo.ts` (docs/render.md "The reader's shell"). A rāwī picker (F5): the twenty under their
qāriʾ, two a row, the seven then the three, Latin and Arabic names, arrow keys in the grid; the bar reads "Warsh ʿan
Nāfiʿ" with ورش. Order, pairs and Arabic names are published into `site.json` by `assets.mjs` from
`mushaf_data/ruwat.py` and `data/readers.yaml` (`src/ruwat.ts`; the publish fails unless the twenty are there once);
the hidden `<select id="rawi">` keeps its option texts. Go to (F6, F7): sūrah search with an optional āyah in the
rāwī's own numbering (four indexes, kufi / madani2 / madani1 / makki, about 24 KB each, `ayat/`, built from the packs'
default views; Ḥafṣ's equals KFGQPC's page at all 6,236 āyāt), a juzʾ grid (`juzStart`: p121 and p502 are mid-page
starts that the per-page `juz` alone would have skipped), a page field and slider; an āyah out of range is said, never
jumped. Deliberate jumps are history entries (F12). Compare with… (F26, F9) in place of Beside Ḥafṣ: any second rāwī,
side by side on a wide screen (the chosen one on the right), a two-segment switch on a phone; `cmp=` in the hash,
`side=1` still Ḥafṣ. The page's rise animates the transform only (a throttled animation left the page invisible), and
arrow keys in a sheet never turn the page. Example from the indexes: al-Kahf 45 starts on p299 in Warsh's count, p298
in Ḥafṣ's; al-Kahf has 105 āyāt in Warsh's count, 110 in Ḥafṣ's.

## The reader's page size, and a polish of the shell (2026-12-07)

Eisa, on a full-size screen: "the text is too small with no zoom option". At 1667x1040 (2000x1250 at 120%) the page
fitted to the height was 404 CSS px wide beside the options panel; at 1280x800, 298 px. `web/index.html`,
`web/src/demo.ts` (docs/render.md "The reader's shell", "View options"): a page size (− , Fit page / Fit width / Default,
+ in the bar; a row in the View sheet on a phone; keys + = − 0), kept per device in `al-mushaf:reader:v1`, not in the
hash. With nothing chosen a screen wider than a phone opens at a comfortable width when the fitted page would be under
560 px: now 680 px at 1667x1040 and at 1280x800 (169% and 228% of the fitted page), 554 px at 1024x768, 680 at 820x1000;
a phone still opens on the whole page. A larger page scrolls inside the reading area (both ways), the bar stays; a turn
starts at the top. The running head, folio and Compare captions scale with the page. The canvas painter (`?dev`) draws at
the size shown. Pinch on the page was left out (the panning a zoomed page needs and a two-finger pinch cannot be told
apart reliably with pointer events; the browser's own pinch stays). The wide bar measures itself (`fitBar`): one row,
dropping the brand, then the rāwī's "ʿan qāriʾ", then his Arabic name; past that two deliberate rows. The rāwī's own name
stays whole on a phone (his Arabic name gives way first). Sūrah Latin names: KFGQPC's ‘ ’ are written ʿ ʾ (`nav.ts latinMarks`, checked over all 114:
17 names with ‘, all ʿayn; 8 with ’, all hamzah; the publish fails on any other quote mark).

## The engine switch: stage 4 of the uṣūl model (2026-12-10)

Eisa, present: "The checks moved over, KFGQPC re-baselined, push and deploy; acceptance: `docs/checks.md` passes". The
details, the commands and the numbers are in docs/usul-model.md, "Stage 4: the switch".

- **The engine is the model.** `render/engine.py` picks the engine for everything: `mushaf_model.api` by default,
  `mushaf_data.api` with `--engine old` (`render.pack`, `render.page`, `checks.api`) or `MUSHAF_ENGINE=old`. `checks.api`,
  `checks.usul_debt`, `tools/check.py`, `tools/editor.py`, `tools/golden.py`, `tools/thaw_diff.py`, guard 1 and
  `pipeline.farsh_text_sheet` follow it; the result caches name the engine. Pinned to the old engine until stage 5:
  `checks.usul_listed`, `checks.mudgham`, guard 3 and `pipeline.gate` (`NoFarsh`), `checks.futuh.fill`.
- **Three words that opened on the model, all a sūrah's last word read on into the next** (`stop=False`):
  20:135:11 (al-Dūrī, al-Sūsī) lost its imālah before 21:1's hamzat al-waṣl, and 47:38:29 (Warsh) got the ṣilah of
  the mīm without its madd. Both were the model joining over a sūrah's end against its own rule; fixed in
  `mushaf_model/imala.py` and `rules.py` (wafi 46-47, 52, 155; decisions.md, Reading rulings, the session's, for
  Eisa's review). 47:38:29 is now explained with KFGQPC's other waṣl prints (`kfgqpc_sura_wasl`). No page changed.
- **KFGQPC re-baselined on the model:** 618,663 / 619,390 agree, 727 differ, all explained, open 0 (the old engine,
  `--engine old`: 618,664 / 619,390, open 0, as recorded).
- **The packs:** build/pack is the model's build: 1,520 bundles, 0 errors, 1,915 s with 7 jobs, equal to
  stage 3's audited model build apart from the input-hash string; `prove`: 35,079 cases, 2,703 refused, 0 failures,
  0 mismatches; `pack_diff` against the old engine's build: 112,880 differences, 0 not named. The exported views
  (build/page, for the tests and corpus checks) are the model's too; the old ones are in build/stage2/page_old.
- **The options panel** says "the data's exceptions to this rule are taken into account" for a constraint with a
  condition when the catalogue has `relations`, and keeps "the data notes an exception not checked here" for one
  without (`options.ts exceptionNote`).
- **Two differing rules on one letter** show one colour, the later rule's (10 words on the model's views: al-Dūrī's
  and al-Sūsī's munfaṣil under the isqāṭ, Warsh's naql under the hamzatayn). `layout.test.ts` names them; how to
  show both waits on Eisa (docs/render.md §8).
- Not done here (the orchestrator's): the commit, the tag, the push and the deploy.

## Qālūn's ṣilah of the mīm made one choice (2026-12-10)

Eisa's ruling of 2026-12-09 (decisions.md, Reading rulings; wafi 51), on the model after the switch. A new hand-kept
file, `data/ties.yaml` (not frozen), holds one row, `qalun_silah_mim`; `mushaf_model.relations_build` makes it the
equality row `tie:qalun_silah_mim` (silah_mim_hamza follows silah_mim, Qālūn only). His wujūh under both keys are
[sukun, silah], so the default (sukūn) did not change; Warsh keeps his two keys. No frozen file and not the old
engine changed. The packs were rebuilt: only Qālūn's files changed (75 bundles, 75 facts, the catalogue; `tied` and
`var` on 421 pages, no default view). The old engine's missing tie is the parity tools' `tie:model_only`. Details and
numbers: docs/usul-model.md, "After the switch: Qālūn's ṣilah tie".

## The badal's wāw and yāʾ (2026-12-11)

Eisa's ruling of 2026-12-09 (decisions.md, Reading rulings; wafi 75-77), on the model after the switch. The badal rule
finds a wāw or yāʾ of madd after a hamzah as it finds the alif (`_badal_waw_ya` in mushaf_model/rules.py), with wafi
76-77's exceptions: no site where the hamzah follows a sākin ṣaḥīḥ in its word, إسرائيل with Warsh's qaṣr by its
listed row. A survey first (build/badal/survey_warsh.txt): 345 such words without a site for Warsh; the fix gives 336
of them one (293 with his three wujūh), and leaves the ṣaḥīḥ six, two munfaṣil and 14:40:9 (a question). The same
survey found alifs the old detector never read (205 after a hamzah on a kashida, 12 more, and القرآن offered the three
against wafi 76): reported to Eisa, not changed. No text changes; the old engine's missing sites are the parity tools'
`badal:waw_ya` (pack_diff 9,046, 0 not named; facade_parity `--quick` 2,912, 0 differ). `prove` 0 failures, 0
constraint mismatches; Warsh's rows over badal now bind on 19 pages; `checks.api` for Warsh as before (77,233 /
77,420, open 0). Details: docs/usul-model.md, "After the switch: the badal's wāw and yāʾ".

## Khalaf ʿan Ḥamzah against the print (2026-12-12)

`tools/print_audit.py` (docs/checks.md §6, "The engine's page beside the print"; 13 tests) writes the engine's reading
of a print page in words, with the stop forms of every word, and the print's page in two halves. Used on 67 pages of the
printed Ḥamzah muṣḥaf against `khalaf_an_hamzah` (every tenth page from 3 to 603, and 1, 2, 50, 312, 440, 604): 95
differences; each cause was then counted over all 604 pages from the dumps and read on the book pages. Baselines for
the fixes: `build/print_audit/baseline/{khalaf_an_hamzah,khallad,hisham}/` (dumps at 16125a5, not in git).
- **Farsh:** no difference on the 67 pages.
- **Rendering** (11 sheets): every `hafs=` and waṣl rule of the dump is drawn; no missing glyph, wrong join or misplaced
  mark. Differences that are the print's: line breaks on most pages and the page boundary at 123, 533, 583, 593; stop
  readings only on the page's last word; tight lines; two stacked bars read as one line.
- **Not errors:** the default takes the sakt on the separated sākin, the print's text takes none (its own description,
  printed p615).
- **Waṣl, idghām ṣaghīr across words has no rule** (usul-model.md §9): about 163 places for Khalaf by letter pattern
  (قد 99, feminine tāʾ 26, إذ 22, هل/بل 16); wafi 130-134, idah 128.
- **Listed idghām places that fire no rule:** 28 of Khalaf's 66 listed slots (3:145 twice, the six places of the 2:284
  kind, 69:28-29, one more); wafi 135, 137; idah 130, 134, 135.
- **No imālah on جاء before a pronoun wāw:** 22 places (wafi 151); none on الربوا: 7 places (wafi 145).
- **No sakt on شيء with a prefix:** about 8 places (wafi 105, budur 38 name the word, not the prefix); none on the word
  of 38:13 and 26:176 read with lām al-taʿrīf (wafi 332; budur 232-233).
- **A page's opening word is read without the word before it:** on 96 of Khalaf's pages it lacks the shaddah of the
  idghām without ghunnah from the previous page's last word (the page view, not the engine: read joined it has it).
- **3:1:** the two wujūh of the mīm are not offered (wafi 80-81; the `madd_lazim_haraka` item of STATUS "Found in the
  rewrite").
- **Stop on a hamzah** (Ḥamzah's two ruwāt and Hishām share the chapter):
  - a root letter taken for a zāʾid prefix (the بئس, بأس, كأس, سأل, سؤل, بئر words): about 88 words offered the kept
    hamzah, and first; muradi 74, 144; wafi 122-123.
  - the hamzah after a zāʾid yāʾ or wāw (النسيء, بريء): naql is first; wafi 115; budur 101, 105, 145; muradi 100.
  - a final hamzah after an alif with fatḥ tanwīn written with the iqlāb sign: 9 places give ibdāl, the other 68
    tas-hīl; wafi 114; muradi 204-205.
  - the final ḍamm hamzah after a kasrah on a yāʾ (the يستهزئ kind): about 50 words lack the rasm yāʾ with rawm and
    ishmām; budur 22-23; muradi 192-193.
  - the hamzah after istifhām plus fāʾ (أفأنت kind): only the eased form; muradi 156; budur 70, 217.
  - 20:10:2: ibdāl first, the tas-hīl unlabelled; the stop is not named on the pages (parallel: muradi 219-220).
  - `choices.stop_forms` does not pass the word before to the waqf derivation, while the waqf rules do: at an āyah end
    whose last word opens with a hamzah after a sākin (2:84:2 cut there) the listed stop forms and the rules can differ.
- **Stop forms the engine derives but that carry no label**, so no choice can name them (counts by form pattern,
  approximate): the tawassuṭ beside madd and qaṣr about 1,019 words (wafi 115; muradi 94-95); the kept hamzah after
  istifhām 160 (muradi 156); ishmām after naql or idghām and on the rasm wāw about 250 (wafi 113, 124-125; muradi 161,
  192, 203-204); the rasm wāw of the هزؤا / كفؤا kind 12 (muradi 195-198; budur 34, 349).
- **Needs a ruling** (the books differ; STATUS, Needs a ruling 13):
  - يومئذ / حينئذ, 71 words, the kept hamzah first now (budur 72 tas-hīl only; wafi 116, 122; muradi 145).
  - a sākin hamzah after a true zāʾid, about 25 words, kept first now (wafi 123, muradi 155 both; budur 24, 190 ibdāl
    only).
  - the sākin hamzah after hamzat al-waṣl when the word before ends in a vowel, 18:96:16 (wafi 123, muradi 159-160;
    budur 57, 104, 119, 136).
  - which book governs the stop where al-Budūr gives one reading and al-Wāfī and al-Murādī two.
  - between two sūrahs Ḥamzah joins without basmalah (wafi 45-46; budur 14) while the reading shown joins nothing and
    keeps the sūrah-final sign (decisions.md 2026-12-09).
- Nothing in the engine or the data changed; the order for the fixes is in STATUS, Next steps 2.

## Idghām ṣaghīr across two words; the page end joined (2026-12-12)

- **The rule family** (`mushaf_model/idgham.py` `find_saghir`, `data/statements/saghir_letters.yaml`, 16 keys): the
  sākin letter of إذ, قد, the feminine tāʾ, هل and بل, the sākin rāʾ before lām, and the named pairs, each class read
  on wafi 129-137 and idah 126-136; the place overrides checked on the same pages; 67:3 and 69:8 added (wafi 133).
  The 13 listed places of the rāʾ before lām became the class (52 places; wafi 136, idah 130); 2:85:31-32 left its
  listing (wafi 136). 11:42:14 and 7:176:20, merged in Ḥafṣ's text, are unmerged in the base words so that each
  rāwī's own value writes them.
- **Sites in the default reading:** al-Dūrī and al-Sūsī 235, Abū al-Ḥārith 202, al-Dūrī ʿan al-Kisāʾī 195, Hishām
  178, Khallād 176, Khalaf ʿan Ḥamzah 167, Isḥāq and Idrīs 145, Ibn Dhakwān 37, Warsh 23, Qālūn 2, al-Bazzī, Ibn
  Wardān, Ibn Jammāz 2, Qunbul 1, the rest none. Khalaf's 604 pages against the dump taken before: 429 words
  differ, each a merge's first or second word or a page's opening word.
- **Rulings** (decisions.md): Qālūn idghām first at 7:176 and 11:42; 69:28-29 built for the 16 who keep the hāʾ
  (wafi 135; budur 326-327; idah 152), the default as each KFGQPC print has it, sakt first for the other twelve.
- **Against KFGQPC's eight prints** (merged or not at 276 places each; `checks.api` does not see a word's first
  shaddah): 493 differences before, 1 after (al-Dūrī 43:78:1, where the print has a sukūn and a shaddah).
- **The page end** (`render/page.py` `page_span`, `page_stop`; `render/pack.py`): a page is read from one āyah
  before and joined to the next page within a sūrah; a sūrah's last word alone is read at its stop. First words
  changed: Khalaf 92 pages, Warsh 26, al-Sūsī 3; last words: Khalaf 43, Warsh 22, Ibn Wardān 25, al-Sūsī 26; Ḥafṣ
  no word. A page's pack keeps only keys with a site on the page. Stop forms are in the packs on the 50 sūrah-end
  pages only (accepted; the stop of any tapped word is to come).
- **Left:** Warsh's 69:28 with his naql at 69:19-20 (budur 327); 4:81; 37:2, 51:1, 100:3; the opening letters.

## The open questions of 18-114 against the prints (2026-12-12/13)

The seventeen questions the farsh batch of 18-114 left ("Farsh of sūrahs 18-114", above) were put beside the printed
muṣḥafs (`books/*-ED-6.pdf`) and KFGQPC, the line of each place in the muṣḥaf of every qāriʾ the question names; the
cited page was read where print and data disagreed. Sheets: `build/farsh_questions/`.

- **Settled, the data wrong (5), corrected in `data/farsh_edits/`:** 19:41:8, 19:51:10 and ten more places of the
  same word (Abū Jaʿfar as Ḥafṣ: idah 115, wafi 204); 43:85:13 (idah 359 fn 4, wafi 358); 19:19:6 (the alif kept
  with a small yāʾ; `farsh_rasm.OPEN` is empty); the tas-hīl's spelling at 58:2:12, 65:4:1, 65:4:12 as 33:4:12
  (wafi 342); 29:32:10 (the nūn bare, as three prints, against wafi 304's wording). decisions.md, Reading rulings.
- **Settled, the data stands (6):** 69:42 the dhāl; 81:24:5's typing; 80:25 Ruways; 47:7; 46:12 and 45:6; 41:44.
- **The print answers, not ruled (4):** 55:56 / 55:74; Shuʿbah's ishmām at 18:2, 18:76; 57:24:10; 46:17 Hishām.
- **Not a print matter (2):** the waqf-only forms; the `farsh_fixes.py` keys `tools/check.py` counts as book text.
- **Typing only:** Nāfiʿ's hamzah between the yāʾ and a following letter typed on the join at 19:41:8, 19:51:10,
  19:54:11, 19:56:8, 3:80:6, 4:163:8; a standalone hamzah broke the word in the render.
- **Proof:** `farsh_edits check` 57 edits, 0 problems; `tools/check.py` no problems, KFGQPC 0 new differences;
  the record retaken for sūrahs 3, 4, 19, 22, 25, 29, 37, 40, 43, 49, 58, 65 after the moved readings were accepted.
- **Left:** the twelve per-place edits for Abū Jaʿfar could be one list in `data/statements/hamz_mufrad.yaml`;
  al-Budūr 291's print has the tāʾ and yāʾ of 43:85 the other way round.

## The older ruling questions against the prints (2026-12-15)

The questions STATUS still held from 1-6 and the farsh of 7-17, put beside the printed muṣḥafs, KFGQPC and the pages.
Sheets: `build/ruling_questions/`.

- **Settled, the data stands:** Warsh's آلآن 10:51, 10:91, three lengths on the lām (budur 146-147; qaṣr only is the
  view of some, wafi 77); 7:169 (idah 245); 5:69 (wafi 204, budur 95); 6:161 (budur 113); 3:37:13 (budur 62); 7:49
  (idah 194, budur 117); 8:9 (wafi 278); 9:117 (idah 46, budur 141); 8:59 (idah 266, fn 3); 7:142 (budur 123, idah
  194); 2:222 (budur 49); 2:210 (budur 48); 2:208 (wafi 213, budur 43); 3:195 (wafi 242, budur 75); 2:58 (wafi 203,
  budur 32); 2:48 (budur 32); 4:90 (idah 233; its stop with hāʾ is a waqf-only form); 4:103 (prints and KFGQPC; the
  page not reread); the spelling of Nāfiʿ's hamz (prints and KFGQPC).
- **Settled, wujūh missing:** Warsh at 2:31:12 and 24:33:32, and the second ibdāl length at 33:32 and 33:50 (wafi
  93-94). decisions.md, Reading rulings. A listed statement held the yāʾ with kasrah, but the place entry beside it had
  the same rank and won, so it was never offered; each place now has one statement, and `mushaf_model.validate` names
  any value lost this way (`shadowed`).
- **A ruling corrected:** al-Dūrī's أرنا / أرني is ikhtilās alone (wafi 211, budur 40).
- **Left:** whether the taḥrīr of the ʿāriḍ and the līn binds the lām of آلآن; the flagged listed statements (the tool
  that listed them is gone).

## Imālah and sakt missing for Khalaf and others (2026-12-15)

Found beside the Ḥamzah print on 2026-12-12; each fixed at its cause, for every rāwī it touched. Crops:
`build/khalaf_fix/`. Tests: `tests/test_imala_sakt_words.py`.

- **جاء and زاد with the plural wāw** (22 and 3 places): the word pattern asked for an alif after the wāw, which the
  rasm drops before a pronoun. Imālah for Ḥamzah and Ibn Dhakwān (زاد with his khulf), جاء for Khalaf al-ʿĀshir (wafi
  150-151; idah 141).
- **الربا** (7): no statement covered it. Ḥamzah, al-Kisāʾī, Khalaf al-ʿĀshir (wafi 145; budur 11, 57, 87); the sign
  goes on the bāʾ, not on the rasm wāw.
- **شيء with a one-letter prefix** (11) and **الأيكة** at 26:176, 38:13 (2): the sakt asked for the shīn, or a letter
  before the article's lām, as the word's start (wafi 105-106, 332; budur 38, 232-233).
- **Khalaf al-ʿĀshir** at 3:28, 17:23, 17:83, 23:44, 41:51, 53:44: listed imālah with no value for him (budur 62, 186,
  189, 219, 286, 309). The other 50 words he reads unlike Khalaf ʿan Ḥamzah each have a page (idah 140-141; budur 105).
- **ونأى** 17:83, 41:51: the nūn is tilted with the hamzah for Khalaf, al-Kisāʾī and Khalaf al-ʿĀshir, the hamzah alone
  for Khallād, and for Shuʿbah at 17:83 only (wafi 147; budur 189, 286).
- **At a stop** a listed word lost its imālah: 26:130, 38:21, 53:44, 55:27, 55:78, 88:5, 91:15 (wafi 155-157).
- **Seen, not fixed:** 30:39:4, tilted at a stop only, has no letter for the sign; the Warsh fatḥ statement citing wafi
  148 names slots of other words (4:161:6, 5:62:8, 5:63:8, 10:99:8, 15:30:3, 19:95:1, 26:80:2, 38:73:3) and does
  nothing; 23:44 for Abū ʿAmr at a stop has two wujūh (budur 219), fatḥ offered.

## Yaʿqūb against the print (2026-12-17)

`tools/print_audit.py` on the same 67 pages as the Khalaf run (every tenth page from 3 to 603, and 1, 2, 50, 312, 440,
604) of the printed Yaʿqūb muṣḥaf: Ruways against the main text, Rawḥ against the margin (`--book yaqub`). 246
differences; each cause was read on the book pages and counted over all 114 sūrahs. Working files (not in git):
`build/print_audit/ruways/`, `rawh/`, `findings_yaqub/`, `yaqub_key_notes.md`.
- **The print:** its key is the series' (pp. 608-614, as in the Ḥamzah volume); p615 says what is black with red is what
  Yaʿqūb stops on with a hāʾ; the same page describes Abū Jaʿfar's verse count, not Yaʿqūb's. Its āyah numbers are Kūfī
  with stars for the other count, and agreed with ours everywhere. Every margin entry of Rawḥ agreed with the engine; no
  difference between the two ruwāt was missing from the margin.
- **Fixed** (0186239 and the commit after it):
  - `silah_ha.yaml`: two `kasr_ha` statements held 22 places of أهله and 27:7, 28:29 (first) that idah 76-79 do not
    name (the pages name only the word before امكثوا, 20:10 and 28:29, where the three read as Ḥafṣ); six ruwāt (Ibn
    Wardān, Ibn Jammāz, Ruways, Rawḥ, Isḥāq, Idrīs) lost the ṣilah at all 24 and read a kasrah for a ḍammah at 13.
    Removed. 67:1:3 left the بيده list (idah 76: four places) and 90:7:4 the يره list (wafi 71): Hishām now reads 90:7
    with ḍammah and ṣilah.
  - `idgham_kabir.yaml`, Ruways: khulf at 2:20, 2:79, 2:176 only; 2:213, 3:3, 4:105, 5:48, 39:2, 42:17 unmerged (idah
    64-65); 12:29 out of his no-khulf list (idah 63). The tāʾ of 34:46:11 (Ruways) and 53:55:4 (both) merges when the
    word is read on from the one before, and stays two tāʾs when started on (idah 66-67; budur 262, 308): a row
    `at: first` in `kabir_letters.yaml`, `idgham.py` `_word_pair`; the statement had stood on 34:46:10.
  - `ya_zaida.yaml`, Yaʿqūb: 13:30:27 out (the yāʾ is 13:30:28's, idah 176); the 17 words kept at a stop only (idah
    155-156) are all `kept_waqf` now (20:12 and 79:16 had been kept in both states, 13 were in no statement); 10:71,
    12:94, 23:98, 26:81 added (idah 176-177); 39:16 by word (Ruways keeps the first word's yāʾ, both keep the second's;
    idah 178, 184); slots that were the words before a named word removed from the lists (no reading moved by that
    except 13:30:27).
  - 2:269:6: Yaʿqūb's kasrah on the tāʾ and the yāʾ at a stop (idah 155, budur 55), `data/farsh_edits/002.yaml`.
    22:54:16 and 50:41:3 follow idah 156 over the rows citing wafi 301 and 363 (decisions.md, "For the three, the
    Durrah with al-Īḍāḥ is final", 2026-12-17).
  - Record: the first commit changed 415 of 2,280 rows, 58 (word, group of ruwāt) texts; the second 60 rows, the text at
    2:269:6 only; KFGQPC no new difference. `tests/test_yaqub_print.py` (12 tests).
- **Known gaps, counted again, not fixed:** 111 of the 246 are stop signs the engine gives no form for (the hāʾ al-sakt
  on هو, هي, the feminine plural pronoun and the doubled first-person yāʾ; the tāʾ stopped on as hāʾ at 3:103, 58:8-9;
  أيه 43:49; وكأين 29:60); the way between two sūrahs (the print's text takes sakt, the margin gives waṣl and the
  basmalah for both ruwāt); 3:1's second wajh. 65 rows carry the `farsh` flag with Ḥafṣ's own text (the print is plain
  there; not an error). The print's page boundary differs at 123, 533, 583, 593.
- **Left open:**
  - The order of Ruways's two wujūh at the ḍammah-then-kasrah pair of hamzahs (2:213 kind): the print's text takes the
    ibdāl to wāw and gives the tas-hīl as his second; ours the reverse (idah 98, wafi 96-97, budur 41 list tas-hīl
    first; idah 98 and wafi 97 call the ibdāl the way of most). The order at Ruways's khulf places of idghām: no page
    says which is first.
  - By eye, not yet set beside our render: the ishmām dot the print draws on قيل and its kind, where our record marks
    the feature as not drawn; how the yāʾ of the second hamzah is drawn at 7:28, 67:16-17; 72:20's full alif.
  - Seen, not touched: al-Bazzī and Qunbul at 22:54:16 (the wafi 301 row gives them the yāʾ at a stop; the engine gives
    none) and Ibn Kathīr's khulf at 50:41:3.

## Waits on Eisa

- **From the verse counts (2026-12-02):** (1) ~~Abū ʿAmr's default count for the ruʾūs al-āy~~ settled from the pages (Decisions, 2026-12-02: 79:37 taqlīl first, fatḥ
  second). (2) ~~Which count numbers each rāwī's muṣḥaf~~ **settled (Eisa, 2026-12-03): follow KFGQPC's own choice** for the eight riwāyāt it prints (below); still open: the count for the other twelve ruwāt, which KFGQPC does not print (sources/kfgqpc/mirror has eight), (3) for the page numbering: ruled 2026-12-03, the print's side at its five khulf places (Upper half, āyah ends); data/counts.yaml's own defaults are unchanged. Was (for the
  numbering milestone): KFGQPC numbers Ḥafṣ and Shuʿbah by the Kūfī, Warsh and Qālūn by the Madanī akhīr, al-Bazzī and Qunbul by the
  Makkī, al-Dūrī and al-Sūsī by the Madanī awwal; the books give no numbering per rāwī. (3) **The khulf defaults**: the Madanī awwal's
  Shaybah / Abū Jaʿfar places (3:92, 3:97, 37:167, 67:9, 80:24, 81:26; faraid 33 fn. 1) and the Makkī's (22:78, 73:15, 78:40, 91:14), the
  Baṣrī's 38:84: the table takes the side al-Bayān's sūrah total counts; KFGQPC's prints take Shaybah's side at Āl ʿImrān and the Makkī's
  counting side at 73:15 and 78:40.

- **From sūrahs 7-9 (2026-12-02)**: **7:169 تعقلون** Yaʿqūb: idah 245 gives him the tāʾ "في الأعراف [١٦٩]"; v2 p285 fn 1 the yāʾ (data follows idah 245).
  Judgement calls to look at: **7:49 لا خوف عليكم** for Yaʿqūb — idah 194 quotes "لا خوف عليهم حيث وقع"; the data takes every
  لا خوف (al-Futūḥ v2 p207 r12 gives him the fatḥ there); **8:9 مردفين** Qunbul kasr only (wafi 278 says his fatḥ is not
  relied on); **9:117 العسرة** for Abū Jaʿfar from idah 46 ("معرفين … أم منكرين نحو ذو عسرة"). idah 266 fn 3 (Khalaf's and
  Yaʿqūb's sīn of يحسبن 8:59) was not extracted; data/farsh_books gives them their sūrah-2 rows (idah 219-220).

- **From text plus a feature (2026-12-01):** 3:37:13 زكرياء for Yaʿqūb: the books' table puts Ruways and Rawḥ with the hamz;
  al-Futūḥ v1 p298 fn 2 leaves them `maybe` in the group without it.

Nothing below is guessed in the data; each item's page and reasons are in docs/history.md (2026-11-28
entries) unless given here.
- **5:69 الصابئون** (new, the footnote pilot): al-Futūḥ's footnote (v2 p20 fn1) and its rows (r2, r5) give the naql to
  Qālūn alone; wafi 204 gives the tark al-hamz to Nāfiʿ (Qālūn and Warsh), al-Budūr 95 to Nāfiʿ and Abū Jaʿfar. The data
  follows the books. Also from the pilot, al-Futūḥ shorter than the books (books followed, no question unless Eisa wants
  one): 2:208 خطوات (wafi 213), 3:49 أني (wafi 235), Khallād's ishmām after al-Fātiḥah (wafi 50), 6:64 ينجيكم for
  Yaʿqūb (idah 248). ~~Where should Ḥamzah's and al-Kisāʾī's ishmām of a sākin ṣād before dāl (wafi 247: يصدفون, أصدق)
  live?~~ Settled by "text plus a feature" (2026-12-01): in farsh, a feature at each place. wafi 247's row now reaches every
  sākin ṣād directly before a dāl (`FORMS`, the page's own condition), so 6:46:23, 6:157:28, 6:157:35 يصدفون have Khalaf,
  Khallād, Abū l-Ḥārith and al-Dūrī ʿan al-Kisāʾī with the ishmām beside idah 232's Ruways, Isḥāq, Idrīs; no other such word
  in 1-6 (the spine has five: these and أصدق 4:87, 4:122, which had them).
- **6:161 قيما, Yaʿqūb** (new): al-Futūḥ's footnote (v2 p171) gives "والباقون" قِيَمًا, which takes in
  Yaʿqūb; the books' table gives him قَيِّمًا. The data follows the books.
- **7:142 وواعدنا** (new): al-Futūḥ's box v2 pp261-262 has a second "الجميع عدا من سيأتي" row whose
  rebuilt text gives وعدنا to Ibn ʿĀmir and ʿĀṣim; read as a structure of the box, not a reading.
- From 1-3: يطهرن 2:222 (Isḥāq / Idrīs), ترجع 2:210, خطوات 2:208 (Khalaf ʿan Ḥamzah), 3:195 قاتلوا /
  قتلوا, نغفر 2:58.
- From 1-6: the 54
  flagged listed entries (`python3 -m pipeline.anchor --flags`); ٱطۡمَأۡنَنتُمۡ 4:103; Yaʿqūb at 2:48
  يقبل; the spelling of Nāfiʿ's hamz where the book says only "بالهمز"; idah 232 fn 3 (4:34 حفظ الله);
  wafi 240 يحزن (6:33; al-Futūḥ's 5:41 footnote prints Nāfiʿ's word for "والباقون" too, a slip its
  own words and rows contradict); Yaʿqūb's حصرةً 4:90; the writers' judgement calls (k368…).

- **al-Sūsī's idghām kabīr**: the questions of 2026-12-01 are answered (Decisions 7). Still flagged in the table: هو (wafi 57),
  applied by the detector; the 12 listed places the engine misses are the lists' OCR (`build/mudgham_check.md`).
- **Engine gaps** (2026-12-01; the questions of 2026-11-30 are answered above): what remains is a list of the words that are not mīm al-jamʿ (يَحۡكُم, 5:42-49); Ruways's ḍamm of the hāʾ where the yāʾ was dropped (idah 56: 15 words, listed entries, not detected); the sākin yāʾ's madd mark before a hamzat qaṭʿ where Shuʿbah is sākin (يَدِيٓ 5:28:9, KFGQPC has it, the transform leaves it); page questions in `build/yaat_fixes.md`.

## Next steps, in order

The plan of 2026-12-01 (Decisions). Nothing here runs `farsh_futuh --write` on new sūrahs: that route is frozen.

0. ~~Text plus a feature~~ (done 2026-12-01, Where we are). Left from it: the two `wanted` groups (4:81:7, 5:32:2) need a
   way to change the neighbouring word (or the engine's `idgham_saghir`); KFGQPC's ikhtilās marks (U+06EA under, U+06EC over,
   the vowel left out) could be read as the feature, as `checks.api` reads the tanwīn's vowel; wafi 204's النبيء misses six
   places in 1-6 (2:136:21, 2:247:3, 2:248:3, 3:39:18, 3:84:19, 5:44:9, where KFGQPC's Warsh and Qālūn print the hamz: 12
   differences), and the writers' النبيء texts at 3:68, 3:79, 3:80, 3:146, 4:163, 5:81, 6:112 lack the maddah KFGQPC prints
   (ٱلنَّبِيٓءُ): rewrite them from KFGQPC as the null ones were.
1. ~~Fix what the pilot and the coverage check found in 1-6~~ (done 2026-12-01, Where we are). Left from it: read
   `combine`'s new `unplaced_*` lines for 1-6 on their pages (wafi 211's أرني أنظر listed in al-Baqarah, placed nowhere:
   2:128 / 2:260 أرنا / أرني; wafi 222's أنا rows whose "before a hamzah" condition no place meets; the rest are "all" rows
   whose word starts in a later sūrah, listed with `word_in_suras`); التوراة's imālah for the fourteen (wafi 230) into
   data/usul/imala.yaml; the engine's hamz_mufrad (جزءا 2:260, النبيء); Nāfiʿ's طائرا spelt as KFGQPC (3:49:21, 5:110:37 still
   counted as differing on the dagger alif).
2. **The remaining farsh chapters of al-Wāfī (pp. 285-383) and al-Īḍāḥ (pp. 275-395)** (7-9 done 2026-12-02; al-Wāfī
   p284 and al-Īḍāḥ p274 already hold Yūnus's first rows), one session per batch of sūrahs. **The procedure (2026-12-02):**
   1. Add the batch's chapters to `pipeline/farsh_class.CHAPTERS`; pack the pages (`pipeline/work/{wafi,idah}`, as wafi p269
      was) and start the Sonnet readers (`pipeline/prompt_farsh.md`, 7-9 pages each; `python3 -m pipeline.batch --surah N …`
      lists the pages that still lack rows). Readers set `sura` per site when a statement spans sūrahs.
   2. `python3 -m pipeline.batch --surah N …`: validate, combine (writes data/farsh_books), the gate, the text fill. Read
      `build/batch_N.md`: combine's lines to read (a row placed nowhere, two places for one row, fewer places than it counts,
      a site not read …), the gate's short list of places only al-Futūḥ states (possible lost farsh; the uṣūl ones are
      labelled by the engine and listed apart), coverage, KFGQPC against the table. Fix from the page (a row fix in
      pipeline/out, or `PINS` / `FORMS` / `EXTRA` only for what a row's words can't say), rerun.
   3. The writers: the cases `pipeline.batch` lists, one Sonnet writer per `pipeline/work/farsh_text/batch_NN.md`
      (`pipeline/prompt_farsh_text.md`).
   4. `python3 -m pipeline.batch --surah N … --after`: text check and build, coverage, the pilot, KFGQPC on the batch and on
      1-6 (unchanged), and al-Budūr: the first `--after` writes `pipeline/work/budur/<label>.md`; one Sonnet reader
      (`pipeline/prompt_budur.md`) writes `pipeline/out/budur_verdicts/<label>.json`; the second `--after` sorts the verdicts
      (confirmed / to Eisa with the three pages / to the auditor). Settled without Eisa where footnote and books agree or
      al-Budūr confirms the books; al-Wāfī wins a disagreement until he rules.
   Listed rows naming a sūrah not yet built are applied when it is (`pipeline.farsh_books.pending`, in the gate's report).
   5. **The uṣūl guards run with both halves** (batch 2): read `build/guards_N.md` / the report's last section. Any changed word of the
      frozen sūrahs, any changed data/usul entry and any guard-3 finding is either a deliberate fix with its page or a bug; KFGQPC's line
      `small wāw / yāʾ` must stay 0. An uṣūl gap a new sūrah exposes (since the debt was closed: only after the batch has stopped and reported it, step 6) goes into `pipeline/unify_gaps.py` (then `unify_gaps.apply()` and
      `pipeline.unify_merge`; not `unify_gaps`'s `main()`, which re-records open_sort.yaml).
   6. **Uṣūl are frozen (Eisa, 2026-12-02), enforced by `pipeline.batch` (`pipeline/usul_freeze.py`, tests
      `tests/test_usul_freeze.py`).** The frozen set (`usul_freeze.FROZEN`) is everything that decides an uṣūl reading: data/usul/,
      data/categories.yaml, profiles.yaml, place_wujuh.yaml, constraints.yaml, tahrir/, counts.yaml, spine/; pipeline/unified/,
      open_sort.yaml, the unify*.py builders, anchor.py; and the engine (mushaf_data/usul.py, usul_tables.py, cases.py, generate.py,
      occurrences.py, waqf.py, constraints.py, profiles.py, counts.py, ruwat.py, spine.py, text.py, api.py). Both halves of the batch:
      (a) **refuse to start** (exit 2, the files named) when any frozen file differs from `--base` (default HEAD), changed, staged,
      deleted or new; `python3 -m pipeline.usul_freeze` says the same alone; (b) **stop at the end** (exit 3, the report's "uṣūl
      freeze" section) when guard 1 finds a changed word of the frozen sūrahs, or `checks.usul_debt` on the batch's sūrahs (about 8 s)
      an open uṣūl-only row, or (after the writers) an unread row or an open guard-3 finding, that **data/usul_problems.yaml** does not
      document. Guard 1 puts each changed word to its file only when a frozen file changed; otherwise the farsh is the only cause and
      the per-file re-reads (613 s in batch 2) are skipped. `--no-guards` skips guards 1-3 but not (a) or the debt check, and marks the
      run incomplete. **`--thaw "reason"` is the only way past**, for the orchestrator's audited fixes: a banner at the start and the
      end, the reason in the report. An uṣūl problem the batch meets (an engine bug, a wrong placement of a listed entry, a farsh row
      that restates or contradicts a rule) is not fixed in the batch: write its entry (slots, ruwāt, what the engine reads, what the page
      or KFGQPC says with cites, how found, status open / ruled / fixed with the commit) and rerun; `python3 -m pipeline.usul_problems`
      validates and lists them, and the report lists the ones the batch met. A fix in the uṣūl goes in (as before, `unify_gaps.apply()`
      then `pipeline.unify_merge`) only with a thaw, and then sets the entry's status to fixed. Not frozen on purpose: the farsh files,
      the explained registers (data/kfgqpc_explained.yaml and the others: an entry there hides a difference from the checks, so a batch
      adds one only for a print convention), the checks and the guards themselves.
      **Since the thaw of 2026-12-02** the stop also covers every open `checks.api` row of the batch's sūrahs after the writers (an uṣūl rule
      that changes a letter, Warsh's الذيب, had hidden among the debt check's farsh-like rows), and `checks.usul_debt` reports apart "a letter
      differs, the sūrah built, no farsh place at the word" (it stops the batch too). `python3 -m checks.usul_listed` (about 40 s) reports
      every listed entry of data/usul the engine places and does not read; run it after any change to data/usul or the engine.
      **Since 2026-12-03** checks.api, checks.usul_debt and guard 1 keep results in build/cache/ (any input file changed: all
      recomputed; `--no-cache` to force), and an engine change meant to change no reading is proven with `tools/golden.py`
      (`take` before and after, `compare`: byte-identical). A thaw's full check is about 4 minutes cold (Where we are, 2026-12-03).
3. **Option text** (`data/farsh_text`): `pipeline.farsh_text fill` (a written text for the same word and readings, al-Futūḥ's
   brackets, two measured rules in `pipeline/farsh_ops.py`); a Sonnet writer for the rest. Every group has letters
   (`pipeline/prompt_farsh_text.md`: a feature for ishmām and ikhtilās, `wanted` where a letter can't be told);
   `python3 -m pipeline.farsh_text validate` rejects a null text. `data/farsh_futuh/` was deleted on 2026-12-02.
4. **The engine's gaps** (each moves KFGQPC differences and the row test's `maybe` / "no row" to sure; measure with
   `checks.api` and `fill_check` on 1-6): not yet in the engine are hāʾ al-sakt, al-Kisāʾī's hāʾ al-taʾnīth at a stop
   (`imala_ha_tanith`), `idgham_saghir`, the yāʾāt al-zawāʾid, the general (unlisted) yāʾāt al-iḍāfah, and the print
   conventions of al-Futūḥ the gap words mostly are (يَٰٓأَيُّهَا, بِـَٔايَٰتِ, وَكَفَىٰ…); `build/engine_gaps.md` lists what closed and
   what is left. The footnote parser's limits (`checks.futuh.footnotes`: conditional items "في الموضعين", "ووافقه في الكلمة
   الأولى", waqf-only statements, a bracket printed after the other group's statement) now matter for the pilot, not a filler.
5. ../mushaf (its own repo): footnotes emitted as text records; 63 footnote references still unmatched.
6. Then milestones 5- (occurrences, constraints, marks and counts, the engine's API). The old three-book plan's procedure is in
   docs/history.md ("The plan as it stood on 2026-11-28").

Working notes: subagents get their own scratch folders; reviewed data stands until Eisa rules;
book text is never committed here (pipeline/out and pipeline/work are gitignored; pipeline/out is backed up to the private al-mushaf-extractions repo, pipeline/work is rebuilt by `pack`).

## Working with Eisa

- For anything judged by eye, send the PDF crop beside the output (side-by-side sheets).
- Before calling something taḥrīr, an omission, or a khulf, check the data first (dropped rows,
  colour-only marks, labels against text, footnotes). Ask only what the data can't answer.
- Never write Qurʾānic text or qirāʾāt facts from memory; every fact cites a page.

## The reader's critique of 2026-12-07: all findings

The critique the reader's shell answers (18/40 on the old demo page; two independent passes, a design review and the
detector). The skill keeps its snapshot untracked (`.impeccable/critique/`, ignored by its own `.gitignore`), so the
table is kept here. Addressed on 2026-12-07 (ce72a3b, 29c170b, 4aed20f): F1-F6, F26, and F10, F11, F12, F13, F15, F16,
F17, F18, F19, F20, F23, F27, F28 on the way. Open: F8 (first-run hint), F9 on a phone (now a switch; check), F14,
F21, F22 (text layer, live region), F24, F25, F29 (dark / sepia).

| ID | P | H | Where | What | Fix |
|---|---|---|---|---|---|
| F1 | P0 | 7/3 | demo.ts:162-170; index.html:61 | no swipe; pager only in a static header on phone | swipe, edge taps, bottom pager |
| F2 | P1 | 8 | index.html:53/63/74/174 | page sized to width; never whole | fit to height by default |
| F3 | P1 | 3 | demo.ts:100-136 | rāwī and page not persisted; opens Warsh p1 | store and resume; first-run rāwī |
| F4 | P1 | 8 | index.html:18-20, 61-68 | phone header 169 px, 377 px with View | one compact bar; settings sheet |
| F5 | P1 | 2/6 | demo.ts:28-33, 58-59 | rāwī list flat, by key, no qāriʾ | group by qāriʾ, canonical order, Arabic names |
| F6 | P1 | 6/2 | index.html:206-213 | no juzʾ, ḥizb, āyah navigation | one Go to sheet |
| F7 | P2 | 6 | demo.ts:148-155 | 114-item sūrah select, no Latin name, no search | searchable list |
| F8 | P2 | 4 | index.html:208-210 | Next on the left unexplained | page-turn cues; first-run hint |
| F9 | P2 | 4 | demo.ts:329; index.html:45 | side-by-side: Ḥafṣ first; rāwī off-screen on phone | chosen rāwī first; stack or swap on phone |
| F10 | P2 | 2/8 | page SVG | line numbers 1-15 drawn | hide unless study mode |
| F11 | P2 | 2/1 | demo.ts:371 | ref is Ḥafṣ word slots | sūrah and āyāt in the rāwī's count, juzʾ |
| F12 | P2 | 3 | demo.ts:134 | replaceState on jumps; Back leaves | pushState on deliberate jumps |
| F13 | P2 | 4/5 | demo.ts:165 | arrows ignored after a select/input has focus | blur after change |
| F14 | P2 | 1 | demo.ts:156 | sūrah select can name the wrong sūrah | sūrah at the page top, or both |
| F15 | P2 | 1 | demo.ts:316-331 | no loading feedback on a page turn | update pager at once; placeholder |
| F16 | P2 | 8 | index.html:42, 222; demo.ts:350 | dev stats and Painter visible on desktop | behind ?dev |
| F17 | P2 | 8 | index.html:204-226 | about 11 header controls, three rows | one row; View menu |
| F18 | P3 | 5 | index.html:219 | Beside Ḥafṣ enabled for Ḥafṣ | disable, or Beside… picker |
| F19 | P2 | 8 | demo.ts:368; index.html:49 | rise animation on every toggle | animate page turns only |
| F20 | P3 | 8 | index.html:176-181 | fixed Options handle covers the page bottom | into the bottom bar |
| F21 | P2 | 6/10 | index.html:208, 210 | shortcut only in a title; no aria-label | aria-label; one-time hint |
| F22 | P2 | 1 | demo.ts:380-382 | page SVG unlabelled; turns not announced | role=img + label; text layer; live region |
| F23 | P2 | 9 | demo.ts:355 | raw stack trace shown | plain message with Retry |
| F24 | P3 | 9 | demo.ts:117 | unknown rāwī silently becomes Warsh | notice |
| F25 | P2 | 10/2 | index.html:205-206 | colours unexplained; "options preview" | one line or first-run card |
| F26 | P1 | 7 | demo.ts:329 | comparison fixed to Ḥafṣ | Compare with… picker |
| F27 | P2 | a11y | index.html:12, 41, 52 | --muted 3.6:1 | darken to about #6f6a60 |
| F28 | P2 | 3 | demo.ts:157 | page turn keeps window scroll | scroll to page top |
| F29 | P3 | 8 | index.html:9 | light theme only | dark and sepia |
