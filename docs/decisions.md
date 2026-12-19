# Decisions

The project's standing rules, by topic. Each says the rule, its date and where it lives. A reading is "ruled" and an
engineering or design choice "decided", each with its date. The reasons and the story are in
[history-2026-12.md](history-2026-12.md) (from 2026-12-01) and [history.md](history.md) (to 2026-11-28); search there by
the date. Questions still open are in [../STATUS.md](../STATUS.md), not here.

## Scope and product

- **Twenty riwāyāt** of the ten qurrāʾ (al-Shāṭibiyyah and al-Durrah): a rāwī plus his uṣūl and taḥrīr options gives
  one valid reading of any passage. See [../README.md](../README.md).
- **Ikhtilāf is an option.** Where ṭuruq or commentators differ, the wajh is an app option with the book's preferred
  reading as default (first case: Idrīs's sakt). The data stays ṭarīq-aware; a kubrā version comes later.
  (The old engine's `profiles.yaml` held it as `option: true`; it is deleted, tag `old-engine-final`.)
- **Madd lengths are three** (2026-11-25): qaṣr 1, tawassuṭ 2, ṭūl 3 alifs (al-Shāṭibī's way, budur 18). The
  four-degree way waits for the kubrā version. **Ishbāʿ is ṭūl** (ruled 2026-12-04): the tables keep each book's
  word (`ishba` for munfaṣil, muttaṣil and their like; `tul` for badal and līn), one length, 3 alifs.
- **Marks, not bars** (decided 2026-12-04; a direction, the design is still open): the page shows what you chose to
  recite by signs in the text. No "either is allowed" signs and no mark that an option exists (the menu says so). The
  madd length is shown by the maddah: qaṣr none, tawassuṭ the ordinary maddah, ṭūl a second shape of our own (the
  doubled maddah reads best but is ugly; shape not chosen); finer grades by a digit or colour when a choice needs
  them. The ʿāriḍ and līn lengths at a stop are not shown, or optional, unless they matter to another choice (a
  badal not longer than the ʿāriḍ). Difference from Ḥafṣ: one optional layer at most.
  **The ṭūl sign and where it is live** (decided 2026-12-19): the second shape is `boat` (`web/src/madd_shapes.ts`).
  The signs are drawn in the reader for Warsh first, on by default, with a view setting that turns them off (the
  text's own maddahs and the madd bars again). Another rāwī is added once his pages have a clean count of signs
  touching other ink (`MADD_RUWAT`, `render/madd_data.py`; docs/packs.md, "Madd data").
- **The order of a khulf is its default** (2026-12-01): the first group of a khulf in `data/farsh_text` is the
  default; the API's `farsh:<slot>` takes the first.
- **This repo stands alone**: no dependency on the archived `~/Projects/mushaflab`; `../mushaf` (al-Futūḥ extractor) is
  used only by the checks.

## Sources and their roles

- **Uṣūl of record:** al-Wāfī (`wafi`) for the seven, al-Īḍāḥ (`idah`) for the three; one set of rules for both
  poems (2026-11-26): 37 categories, one table each for all twenty (now `data/statements/`, one file per table and `keys.yaml`). An
  unstated reading is Ḥafṣ's (a Durrah rāwī: his aṣl, idah 40). Where a fresh reading disagreed with the reviewed
  profile, the reviewed wujūh stand (recorded under `disagreements`).
- **aṣl versus farsh** is taken from al-Wāfī's and al-Īḍāḥ's uṣūl sections, not from al-Budūr's places. Idghām ṣaghīr
  and the yāʾāt are per word; مالك / الصراط are farsh.
- **Farsh of record for 7-114: al-Wāfī and al-Īḍāḥ** (ruled 2026-12-01). **al-Wāfī wins a disagreement** between the
  books (and against al-Futūḥ, e.g. 6:33 يحزن) unless ruled otherwise. 1-6 were built from the three books.
  `data/farsh_books/`, `data/farsh_text/`; the API reads these two.
- **For the three, the Durrah with al-Īḍāḥ is final** (ruled 2026-12-17): Abū Jaʿfar, Yaʿqūb and Khalaf al-ʿĀshir
  read as al-Īḍāḥ says. al-Wāfī states only the seven, so a farsh row that gives one of their six ruwāt a value on a
  `wafi` cite (their aṣl carried into a seven's option) does not stand against `idah`. First cases: Yaʿqūb's stop
  yāʾ at 22:54 and 50:41 (idah 156, over wafi 301 and 363) and 2:269 (idah 155, budur 55), in
  `data/statements/ya_zaida.yaml`.
- **al-Budūr is a targeted third reading per batch** (decided 2026-12-02), not extracted in full: `checks.budur_lookup`
  finds the sentences, a reader gives verdicts (`pipeline/prompt_budur.md`, `pipeline/out/budur_verdicts/`),
  `checks.budur_lookup --sort` sorts them. No reading changes on al-Budūr alone. Read al-Budūr's terms page first
  (budur 11).
- **al-Futūḥ al-Bāhira is a test** (2026-12-01): its footnotes are the second reading of the farsh
  (`checks.futuh.footnote_pilot`), its rows a test only. `data/farsh_futuh/` was deleted 2026-12-02.
- **KFGQPC's eight prints are a test**, compared word by word and vowel-aware (`checks.api`, `checks/kfgqpc.py`).
  A difference that is the print's own convention is listed with a cite in `data/kfgqpc_explained.yaml`; a batch adds
  an entry there only for a print convention.
- **Each book names ruwāt its own way**: read its terms page before reading it (wafi 23, idah 40-43, budur 11,
  faraid 25-27).
- **Verse counts:** al-Qāḍī's نفائس البيان (`faraid`) is the main source, al-Dānī's al-Bayān (`bayan`) the second
  witness, مرشد الخلان (`murshid`) a third check. Where faraid and bayan disagree the table keeps faraid, both pages
  in the cite.
- **Rukūʿāt:** a private scan of a 13-line Indo-Pak muṣḥaf (`sources/indopak13/`); its rukūʿāt are the Waterval
  edition's (ruled 2026-12-03).

## Data model

- **Farsh / uṣūl / taḥrīr:** farsh per place (`data/farsh_books`, `data/farsh_text`), uṣūl per category
  (`data/statements/`), taḥrīr as allowed tuples (`data/relations/`; `data/tahrir/` holds the books' statements), wujūh tied to one place
  (`data/statements/place_wujuh.yaml`).
- **Text plus a feature** (decided 2026-12-01): every farsh group has letters; a reading the letters can't show
  carries `feature: {name, at, of, into}` on one letter, `name` from a closed set: `ishmam`, `ikhtilas`.
  Tas-hīl is not a feature (U+06EC on the seat). A group whose text is not yet the whole reading says so in
  `wanted`. `mushaf_core/farsh_features.py`; validated by `pipeline.farsh_text validate`.
- **The rasm is kept** (ruled 2026-12-04, on 2:148:4 مولاها for Ibn ʿĀmir): a farsh text keeps the letters of
  Ḥafṣ's word; a reading that changes only a vowel, a madd or a hamzah is written with the small marks the printed
  muṣḥafs use (a dagger alif on the dotless yāʾ مُوَلَّىٰهَا, as Ibn ʿĀmir's print p. 23 and KFGQPC's texts write
  such words; a dagger alif, a small yāʾ, a small zero, the hamzah on the line or the word's own seat). A full letter
  Ḥafṣ's word lacks (or a letter dropped) only where the rāwī's muṣḥaf differs, each slot listed with its page or
  print in `pipeline/farsh_rasm.py` `RASM`; slots not yet settled in `OPEN` (Needs a ruling). Enforced by
  `pipeline.farsh_text validate` and `python3 -m checks.farsh_written`. The hamzah-seat cases (رؤف, هزؤا, جبرءيل, ننسئها, أئنكم, أرأيتم) were confirmed on the
  print sheet the same day.
- **The Uthmani rasm decides the letters; a print is evidence for it** (ruled 2026-12-17, on 17:93:19): where a
  rāwī's word has letters Ḥafṣ's lacks, or lacks one of his, it is written as the Uthmani rasm of the rāwī's regional
  muṣḥaf, as the rasm books report it (al-Dānī's al-Muqniʿ, Abū Dāwūd's Mukhtaṣar al-Tabyīn). The coloured printed
  muṣḥafs (`books/*-ED-6.pdf`) are evidence for that rasm and are set aside where they depart from it, so this
  narrows "the rasm's open slots take the rāwī's own print's spelling" (2026-12-05) to slots the rasm books leave
  open. A `RASM` entry cites the rasm book where one has been read; one that cites only a print is still to be
  checked. First case: qāla at 17:93:19 for Ibn Kathīr and Ibn ʿĀmir, with an alif in the muṣḥafs of Makkah and
  al-Shām and without one in the others (al-Muqniʿ, ed. Qamḥāwī p. 108), as their prints write it (p. 291).
- **Hishām's Ibrāhīm with the alif is spelled as his print spells it** (approved 2026-12-17; the reading wafi 210): at
  the 18 places outside al-Baqarah, where Ḥafṣ's rasm has a yāʾ, his print has none (pp. 98, 104, 150, 205, 260, 281,
  308, 309, 400, 484, 521, 527, 541, 549), so all 18 are listed in `RASM`. The print stretches the joint after the hāʾ
  under a dagger alif; the text writes a tatweel under the dagger alif, as his 15 places in al-Baqarah are written.
  This replaced a dotless yāʾ at the nine slots of 18-114, a letter the print does not have. Checked against the
  rasm books the same day (the ruling above): al-Nashr (ed. al-Tijāriyyah 2/221) gives these places as written
  without the yāʾ in the Shāmī muṣḥafs, as Ibn al-Jazarī saw them; Ibn Ghāzī's sharḥ of al-Jazariyyah (p. 235) has
  the muṣḥafs agree on the yāʾ outside al-Baqarah, and al-Muqniʿ and Abū Dāwūd name the Shāmī muṣḥafs for
  al-Baqarah only. Ruled 2026-12-17 to follow al-Nashr: no yāʾ at all 33 places.
- **Ibn Dhakwān's Ibrāhīm keeps its yāʾ tooth at the 18 places outside al-Baqarah** (ruled 2026-12-18): he reads the
  yāʾ there (wafi 210) and his word stays as Ḥafṣ's, a full yāʾ, as Ibn ʿĀmir's print draws it in its margin (pp. 98,
  484); in al-Baqarah his yāʾ wajh is a small yāʾ over the joint, as the print's margin has it (p. 19). The pages do
  not settle it: al-Muqniʿ (ed. Qamḥāwī pp. 41, 96), Mukhtaṣar al-Tabyīn (p. 206), Ibn Ghāzī (p. 235) and Samīr
  al-Ṭālibīn (p. 49) limit the Shāmī omission to al-Baqarah, and al-Nashr 2/222 has some muṣḥafs omit it there only;
  al-Nashr 2/221 has the Shāmī muṣḥafs omit it at all 33, and Kitāb al-Naqṭ (in al-Muqniʿ, p. 141) adds a letter the
  rasm lacks in red; Dalīl al-Ḥayrān (pp. 393, 442) and al-Ṭirāz (p. 286) take the letter omitted from a yāʾ-less
  Ibrāhīm to be the alif. No book read speaks of his word at these places. So the entry above (no yāʾ at all 33) is
  of Hishām's word.
- **The agreed idghām of two like letters follows each reading's own word before** (accepted 2026-12-18): two like
  letters, the first sākin, merge for every reader (wafi 134-135), so the doubling Ḥafṣ's text writes on the next word
  goes where a reading vowels the letter before, and is written where a reading makes it sākin. 25:10:16 loses the
  doubling for Ibn Kathīr's two, Shuʿbah, Hishām and Ibn Dhakwān, who read the verb before with a rafʿ (wafi 330;
  Ibn Kathīr's and ʿĀṣim's prints, p. 360); 20:39:20-21 merge for Abū Jaʿfar's two, who read the verb with a jazm
  (idah 309 and its note 4; his print, p. 314). No other place moved, over 20 ruwāt and 114 sūrahs. 65:4:1 on the
  ibdāl is left as it was (the next entry).
- **65:4:1 on the ibdāl is read with iẓhār only, plain, the yāʾ wajh first** (ruled 2026-12-18), for al-Bazzī,
  al-Dūrī and al-Sūsī: the yāʾ put for the hamzah is not merged into the yāʾ of the next word, no sakt is written
  between them, and the ibdāl stays before the tas-hīl for all three, as the engine and KFGQPC have it. Iẓhār only by
  the ṭuruq of the Ḥirz: budur 322, ghayth-1 287, dabba 167; wafi 58 (iẓhār for al-Sūsī by the Nāẓim, both called
  read). Not followed: the idghām as a second wajh and the sakt with the iẓhār (dabba 164, rawd 566; Ibn Kathīr's and
  Abū ʿAmr's prints, p. 558), and the tas-hīl first for al-Sūsī (his print). The order of the two wujūh is named by
  no page read (wafi 342 lists the ibdāl first; wafi 58, budur 253, ghayth-1 226 the tas-hīl). In the engine the
  iẓhār is `find_mithlayn`'s exclusion of a listed hamzah's word; the statement `idgham_kabir@65:4:1` (al-Sūsī,
  wafi 58) records the page and finds no site. al-Nashr was not read. Crops: `build/q_65_4/`.
- **A place-fixed wajh is its own choice** `cat@slot` (2026-12-03 thaw): its wujūh do not reach the rest of the
  span (`mushaf_model/statements.py`).
- **Verse counts for the whole Qurʾān** (2026-12-02): `data/counts.yaml` (seven counts, 276 differing places, each a
  spine slot), loader `mushaf_core/counts.py`, check `python3 -m checks.counts`.
- **Ruʾūs al-āy by count** (2026-12-02): Warsh by the Madanī akhīr, al-Dūrī and al-Sūsī by the Baṣrī (budur 203
  «أرجح وعليه العمل»), each with the Madanī awwal as a second wajh where it adds one (its own choice `cat@slot`);
  everyone else by the Kūfī (the `count` statement, `data/statements/`).
- **Āyah numbering per rāwī** (ruled 2026-12-03): the eight riwāyāt KFGQPC prints follow its numbering: Ḥafṣ and
  Shuʿbah Kūfī, Warsh and Qālūn Madanī akhīr, al-Bazzī and Qunbul Makkī, al-Dūrī and al-Sūsī Madanī awwal. At the
  five khulf places the page follows the print (ruled 2026-12-03): Makkī an end after 73:15:11 and 78:40:4, none
  after 91:14:2; Madanī awwal an end after 3:92:7, none after 3:97:5. KFGQPC's al-Sūsī end at 71:25:4 is not
  followed (`known_differences`). `render/numbering.py`, `data/layout/numbering.yaml`.
- **No joining rule crosses two sūrahs** (2026-12-02): idghām kabīr, naql and two hamzahs across words stop at a
  sūrah's end (wafi 45, 47); a ṣilah before it stays. `usul._across_suras`.
- **Storage conventions:** the standalone tas-hīl dot is tatweel + U+06EC (drawn centred between its neighbours'
  ink, 80 units each side, dot at 85%, vowel above). The tanwīn's vowel before a hamzat waṣl opening with ḍamm
  (4:49:14) is a feature of the reading (`iltiqa_sakinayn_tanwin`), the text unchanged. Glyph 135 is the tas-hīl
  dot, glyph 383 lām-alif with maddah, #76923c the imālah green.
- **The eased hamzah on a yāʾ seat is drawn as KFGQPC draws it** (2026-12-15): a bare seat with the dot under it (أئنكم,
  أئمة), as KFGQPC's Ibn Kathīr and Abū ʿAmr and the printed muṣḥafs (Warsh print p609); one form for every rāwī, though
  KFGQPC's Warsh and Qālūn keep the yāʾ's two dots beside it. Drawing only (`web/src/shape.ts` `easedYa`); the text
  stays ي + U+06EC. On a wāw seat (3:15) the dot is over the wāw, as KFGQPC's al-Bazzī and al-Dūrī and the prints (p51).
- **Stop forms keep the rasm** (Eisa, 2026-12-16; Ḥamzah print pp. 49, 72, 218, 303): a stop form of Ḥamzah or Hishām
  that changes a hamzah keeps the word's rasm letters. Into its seat's own letter: the plain letter (ٱلۡمُومِنِينَ). Into
  another letter: the seat bare (a yāʾ seat dotless, ى) with the small letter over it, wāw U+08F3, yāʾ U+06E7, alif
  U+0670 (10:79:3, 2:283:16). No seat: a small letter in its place (U+0670 at 18:96:16; ۥ ۦ with their vowel); where
  nothing is left to write (ٱلسَّمَآ) as before. Tas-hīl: the seat with the dot (ي۬ 3:167:20, و۬ 5:18:7); on an alif
  U+06EC, U+065C below it for a kasr hamzah (10:83:12), in stop forms only; no seat, the dot on a kashida as before.
  Where naql, idghām or ḥadhf drops a wāw or yāʾ seat, the seat stays with the round zero, written and not read: the
  print keeps the seat in its text with the naql sign over it (هزؤا 2:67, p. 10; موئلا 18:58, p. 300, whose margin
  writes the idghām form without it) and the alif's sign over the kept wāw after an alif (أبنؤا 5:18, جزؤا 5:29,
  pp. 111-112). The one rasm change left is the alif after a fatḥ tanwīn (muradi 204-205). A tas-hīl on a seat shows
  the dot only, as in waṣl (`write.py`), so a rawm form there no longer shows its vowel, and the option
  `akhfash_tashil` on a yāʾ seat is written as the regular tas-hīl. `mushaf_model/waqf.py` (`rasm_problems`),
  `segments.small_on_seat`; drawing `web/src/layout.ts` `HAMZAH_PLACE` (each sign where the font sets the full hamzah, Eisa 2026-12-16), `DOT_BELOW`.
- **The same rule in waṣl** (Eisa, 2026-12-16; built 2026-12-17): where our waṣl text replaces or adds a rasm letter
  for a changed hamzah, the written letter stays and the small wāw or yāʾ goes on it. The places are the groups
  `hamzatayn_kal_ibdal_on_alif` (166 words), `kfgqpc_susi_ibdal_small_waw` (7) and `kfgqpc_open_rasm_lihab` (3) of
  `data/kfgqpc_explained.yaml`. The writer is the stop forms' (`segments.small_on_seat`), in `mushaf_model/hamz.py`
  `_as_letter`, for every rāwī and value of the two rules that wrote a letter: the second of two hamzahs across words
  made a wāw or yāʾ (on its alif: the alif with its vowel and U+08F3 / U+06E7 over it; on the line, ءَالِهَةٗ 21:99 and
  ءَايَةٗ 26:4: the own-base ۦ with its vowel), and a sākin hamzah with no seat made a madd letter (رؤيا: ۥ; on a
  kashida, يستأذن, يستأخر, استأجر, مستأنسين for Warsh, al-Sūsī and Abū Jaʿfar, a small alif on the kashida, and Abū
  Jaʿfar's تؤوي 33:51, 70:13 a high wāw on it). The prints write them so (Ibn Kathīr p3, p330; Abū ʿAmr p236;
  Warsh p194; Abū Jaʿfar p569). لأهب 19:19 was already typed so (2026-12-12) and does not move. The reading does not
  move; the small letter over a seat is no madd letter (`rules.madd_letter`). 580 (rāwī, word) pairs moved, 407 of them beyond
  the 176; against KFGQPC 77 now agree (the wāw on the alif, رؤيا), 96 still differ (its U+06EC for our small yāʾ).
- **Abū Jaʿfar's رؤيا is merged** (accepted 2026-12-17): the hamzah made a wāw, the wāw a yāʾ, merged into the yāʾ after
  it, in all seven places (12:5, 12:43 twice, 12:100, 17:60, 37:105, 48:27), in waṣl and at a stop, both ruwāt: idah 104,
  budur 160, 187; his print p236, 240, 247, 288, 450, 514. `ibdal_idgham` of `ibdal_sakin_ayn`; until then read as al-Sūsī's.
- **An eased hamzah gets no letter the rasm lacks** (ruled 2026-12-16): the second hamzah of أءذا, أءنا, أءله, أءنزل and the
  like is written as a standing dot (tatweel + U+06EC, no vowel), not on an added yāʾ or wāw, as KFGQPC and the prints
  have it (al-Makkī p160, p249, p382; Nāfiʿ p453, p529); 32 places. A yāʾ or wāw of the rasm stays the seat (6:19,
  3:15), and a maftūḥah stays on an alif (Abū Jaʿfar's 36:19, his print p441). `mushaf_model/hamz.py` `_eased`. The
  farsh text of أؤشهدوا 43:19:8 the same (p490).
- **The alif between two hamzahs at 43:19, 46:20, 68:14** (2026-12-16): Abū Jaʿfar has it at all three, with tas-hīl (idah
  88, 91; budur 289, 295; his print p490, p504, p564); Hishām at 46:20 with tas-hīl then with taḥqīq (wafi 85; budur
  295; his print p504), at 68:14 with tas-hīl (his print p564). The engine had dropped it at the last two.
- **A hamzah before a read alif is medial at the stop** (Eisa, 2026-12-16; budur 107, 150, 188, 232; wafi 114, 116;
  the Ḥamzah and Ibn ʿĀmir prints p137): in رَءَا، تَرَٰٓءَا، تَبَوَّءَا، وَنَـَٔا the alif after the hamzah is read, so the
  hamzah is not final: Hishām keeps its taḥqīq, Ḥamzah's two ruwāt ease it (26:61: with madd and qaṣr, budur 232).
  The engine had passed over the alif and counted it final. Al-Murādī gives rasm branches for these words as well
  (an ibdāl alif for رأى and نأى, Hishām's ibdāl at تراءى: muradi 109, 213-220) and himself prefers the qiyās;
  al-Budūr and the prints have the tas-hīl only, so they are not built. 14 places, 6 texts. A small alif left where
  the hamzah stood on the line takes no kashida (ٱٰتُونِي 18:96, فَٱدَّٰرَٰٰتُمۡ 2:72); one written on a kashida keeps it.
- **Extraction conventions** (2026-11-25, `pipeline/PILOT.md`): general rules and words elsewhere are rows;
  references and "leaving a rule" take the rule's category (mafṣūl khāṣ = `sakt_al`, mafṣūl ʿām = `sakt_mafsul`);
  at a stop on fatḥ tanwīn the stop is on the alif.
- **Stop forms are named from their parts** (Eisa, 2026-12-12; not built). Every derivation of the stop on a hamzah
  gets a name composed of what the hamzah becomes, the stop mode and the length, so none can be derived without a
  name; the 25 hand-written labels are renamed to the same scheme and `Derivation.old` goes. The print audit found
  about 1,400 derived forms that no choice could name. Packs, label texts and the record change once.
- **Zāʾid letters come from a table, not from a guess** (Eisa, 2026-12-12; built 2026-12-16:
  `data/statements/zaid_letters.yaml`, 902 forms of the spine and the farsh texts, 55 with a root letter; the madd
  letter before a hamzah, 29 forms zāʾid and 16 of the root, wafi 115; `waqf.zaid_count`, `validate.zaid_problems`). A file in `data/statements/`
  lists every word form with a candidate letter before a hamzah and how many of its letters are zāʾid, each
  correction citing its page; the validator fails on such a word that is not listed. Stripping و ف ب ل ك س was wrong
  for root letters (the بئس, سأل, فئة kind: muradi 74, 144; wafi 122-123). The Quranic Arabic Corpus morphology is
  a cross-check only, read from a local gitignored copy when present: its terms (GNU licence, verbatim copies) keep
  it out of the repo, it covers Ḥafṣ's words only, and where it differs from the pages (the كأن family, muradi
  152-156) the pages decide. Tested against it on 2026-12-12: 2,967 words agree, 228 (60 forms) to review.

## Process rules

- **Every fact cites a page.** Never write Qurʾānic text or qirāʾāt facts from memory. Check the data (dropped
  rows, colour-only marks, labels against text, footnotes) before calling something taḥrīr, an omission or a
  khulf.
- **No book text in the public repo.** `pipeline/out/` and `pipeline/work/` are gitignored; `pipeline/out/` is the
  private `al-mushaf-extractions` repo (commit and push there after each extraction run). The site publishes cites
  as book and page only (`web/src/publish.ts` `assertPublic` fails a publish on prose, the maintainers' names or a date).
- **Uṣūl are frozen for all 114 sūrahs** (decided 2026-12-02; **ended 2026-12-11**: the freeze, `pipeline.batch`, its guards and the old engine were removed, tag `old-engine-final`; `tools/recorded.py` now shows which rāwī and sūrah a change moved), enforced by `pipeline.batch`
  (`pipeline/usul_freeze.py`, `FROZEN`): it refuses to start on a changed frozen file (exit 2) and stops (exit 3)
  on a changed frozen word, an undocumented open uṣūl-only or "no farsh place" row, an open `checks.api` row of the
  batch, or a guard-3 finding. An uṣūl problem met in a batch is documented in `data/usul_problems.yaml`, not
  fixed there.
- **Non-negotiable tests are frozen** (2026-12-14, after an audit of the tests): the files in `tests/frozen.lock` (the
  reading rulings' test, the page-cited uṣūl tests, the KFGQPC and spine checks, the registers' ceilings, the runner's
  and the record's guards) change only through `tools/frozen.py` in the maintainer's terminal, logged in
  `tests/frozen.log`; a test that states a finding not yet fixed is an expected failure outside the frozen files
  ([checks.md §7](checks.md)).
- **Thaws** (ended 2026-12-11 with the freeze): `--thaw "reason"` was the only way past the freeze, for reviewed fixes with the maintainers' approval. A table fix was
  an edit of `data/usul/*.yaml` citing its page (then `pipeline.anchor --write` if listed words changed); it is proven
  with `tools/thaw_diff.py` (`other: 0`) and a test that fails on the base, sets the problem's status to fixed, and is
  followed by `python3 -m checks.usul_listed`.
- **An engine change meant to change no reading** is proven with `tools/golden.py` (`take` before from a copy of the
  base, `after` with the cache off, `compare`: identical).
- **The uṣūl guards ran with every batch** (`pipeline/usul_guard.py`, removed 2026-12-11): any changed frozen word, changed `data/usul`
  entry or guard-3 finding is a deliberate fix with its page, or a bug. KFGQPC's small wāw / yāʾ line stays 0.
- **Settled by the pages:** footnote and books agree, or al-Budūr confirms the books. **Put for a ruling, with the
  pages:** they disagree, or only one states the place and KFGQPC can't confirm it. Reviewed data stands until a
  ruling is made.
- **Show by eye:** anything judged by eye is shown as the PDF crop beside the output.
- **Review:** work is done in batch- or milestone-sized pieces and reviewed before it is committed. The rendering
  work touches only `render/`, `web/`, `data/layout/` and its tests; the facade (`mushaf_model/api.py`) is
  built on, with new modules on top.
- **Hand corrections to the farsh** (decided 2026-12-06): a correction to a built sūrah's farsh, made by hand or by an
  agent, goes in `data/farsh_edits/SSS.yaml` and is applied last on every rebuild (`combine` and the text build), so it
  survives a rebuild from the model rows; `data/farsh_books` and `data/farsh_text` stay generated, never edited by
  hand. `python3 -m pipeline.farsh_edits apply S` rebuilds them; `python3 tools/check.py` shows what the edit changed.
- **Sūrahs 18 onwards** (decided 2026-12-06): models draft the farsh in batches as before; it is reviewed against the
  page and corrected in `data/farsh_edits`.
- **The farsh editor** (decided 2026-12-06; the requirement: no hand-editing of YAML, a form interface): a local page,
  `tools/editor.py`, writes `data/farsh_edits` from forms beside the book page and checks each edit as it is typed.
  The YAML file stays the record, so an agent edits the same file and either can continue the other's work.
  The editor complements agents' corrections and does not replace them (decided 2026-12-07): an agent that finds a
  fault the pages settle fixes it in `data/farsh_edits` itself, citing the page, and reports it.
- The batch procedure is in [extraction.md](extraction.md).
- **The repo for a human engineer** (decided 2026-12-05): a `pyproject.toml` and the repo's own `.venv`
  (no `../mushaf` venv); CI on every push (`.github/workflows/ci.yml`); commit subjects of 72 characters at most, details
  in the body; `data/statements/` is the edited source (the unify scripts and drafts retired); hand fixes as data beside the
  code (`pipeline/farsh_fixes.py`); dead code deleted, not archived (git keeps it); tests named for the behaviour, not
  the thaw; `render/` uses only the engine's public methods.

## Reading rulings

al-Futūḥ's conventions (they govern the row test):

- A bare "خلف" in al-Futūḥ is Khalaf ʿan Ḥamzah.
- "الجميع عدا من سيأتي" / "الجميع عدا أصحاب X" still cover a rāwī another row names for one wajh, for his other wajh
  (Qālūn's iskān at 2:3, 2:18); applied only with khulf evidence; it leaves out the later rows' readers only for the
  wajh those rows give (37:157, v5 p120).
- "X واندرج من اندرج" = X and every rāwī whose own wujūh give the row's text (2:29, v1 pp68-69); a rāwī the box
  doesn't list goes into the row his uṣūl and farsh reproduce (5:5, v1 p540), else "no row" (2026-11-29).
- صحاب / صحبة: decided per word from the footnote (37:155, v5 p120 against the symbols table v1 p42); with no
  footnote the Durrah three stay possible.
- Print conventions, not readings: the sakt form ٱلۡأَخِرِ; the naql's first word across words (خَلَوۡاْ for خَلَوِاْ,
  tolerance `naql_print` in `checks/futuh/readings.py`). 2:11 row 10's shadda is a print error
  (`data/corrections/futuh_print_errors.yaml`). 2:8:11 بِمُؤۡمِنِين has no final fatḥah (a pausal form).

Uṣūl rulings (2026-12-01, from the reviewer's check of the engine gaps):

- `data/statements/ya_idafa.yaml` rows are read from the page (wafi 185-192, idah 161-169); `as_hafs` is not a wajh.
- `ha_mim_jam` case 0 is two cases: Ḥamzah's ḍamm in عليهم إليهم لديهم (wafi 51); Yaʿqūb's ḍamm of the hāʾ of a
  plural, feminine-plural or dual pronoun after a sākin yāʾ (idah 54-55).
- Iltiqāʾ al-sākinayn is its own category (`data/statements/iltiqa_sakinayn.yaml`, wafi 213-216, idah 206).
- al-Sūsī's mutaqāribayn across two words are read from `data/statements/kabir_letters.yaml` key `mutaqaribayn`
  (wafi 59-65); the ṣilah of a mudgham hāʾ is dropped and the idghām stands (wafi 53, 68).
- al-Sūsī's idghām kabīr: at 19:27 جئتِ شيئا idghām first, iẓhār the other wajh (budur 200); a tāʾ marbūṭah before a
  tāʾ is two like letters (budur's ten places); the hamzah is never in the idghām kabīr.
- Ruways: no idghām kabīr except a khulf at the places al-Īḍāḥ lists (2:20). `data/statements/place_wujuh.yaml`.
- Ibn Dhakwān's زَادَ: uṣūl with khulf in the whole Qurʾān; imālah only at 2:10 (a place entry). (README)

Places:

- **نعما** 2:271:4, 4:58:18 (2026-12-01; wafi 227): ikhtilās first for Qālūn, al-Dūrī, al-Sūsī, Shuʿbah; iskān the
  other. al-Dūrī's بارئكم / يأمركم / ينصركم stay iskān first (wafi 202-203).
- **أرنا / أرني for al-Dūrī** (2026-12-15; 2:128:10, 2:260:5, 4:153:17, 7:143:9, 41:29:5): ikhtilās alone, no khulf
  (wafi 211; budur 40; Abū ʿAmr's print, margin; KFGQPC). It corrects the line of 2026-12-01, which listed the word
  with بارئكم as iskān first on pages that do not name it.
- **Warsh's two hamzahs with kasrah in two words** (2026-12-15; wafi 93-94), in al-Wāfī's order, tas-hīl first:
  2:31:12 tas-hīl, ibdāl, the yāʾ with kasrah; 24:33:32 tas-hīl, ibdāl with madd and with qaṣr, the yāʾ with kasrah;
  33:50 and 33:32 (there Qunbul too) tas-hīl, ibdāl with madd and with qaṣr. His print has the yāʾ as its main text
  at the first two (p6, p354); the default stays al-Wāfī's first.
- **التوراة for Qālūn** (2026-12-02): fatḥ first, taqlīl the option (wafi 230's order; budur 60 has the other).
  `data/statements/imala.yaml` (Qālūn: fatḥ, taqlīl).
- **فبشر عباد 39:17 for al-Sūsī** (2026-12-02): ḥadhf in both states first; the open yāʾ in waṣl the option
  (wafi 197). `data/statements/ya_zaida.yaml` (al-Sūsī: dropped, kept_both).
- **آتيك 27:39-40 and ضعافا 4:9** (2026-12-02): al-Budūr is right, al-Wāfī had been misread (wafi 153-154,
  budur 76, 237). Khalaf ʿan Ḥamzah imālah; Khallād fatḥ and imālah, fatḥ first (a judgement call: no page
  orders them); Khalaf al-ʿĀshir imālah at آتيك, fatḥ at ضعافا (idah 140).
- **Abū Jaʿfar at الٓمٓ ٱللَّهُ 3:1-2** (2026-12-02; budur 58): the mīm with ishbāʿ only, ٱللَّهُ with its hamzah in
  waṣl, written أَللَّهُ (the spelling a judgement call).
- **79:37 من طغى for Abū ʿAmr** (2026-12-02): taqlīl first, fatḥ second (budur 337).
- **ءأمنتم 67:16 for Yaʿqūb** (2026-12-02): Rawḥ taḥqīq of the second hamzah, Ruways tas-hīl (idah 86-87).
- Settled from al-Budūr (2026-12-02; data follows the books): 8:11 وينزل Yaʿqūb takhfīf (budur 129); 9:107 والذين
  Abū Jaʿfar without the wāw (budur 139); رءوف 2:143, 2:207, 9:117, 9:128 Yaʿqūb qaṣr (budur 42).
- 10:94 فسأل: Khalaf al-ʿĀshir's naql in the imperative of السؤال after wāw or fāʾ is a general farsh rule
  (idah 120-121; budur 151): `EXTRA` rows (`pipeline/out/farsh/extra.yaml`).
- 15:49:3 أنّي (reviewed thaw, approved 2026-12-03): fatḥ for Qālūn, Warsh, al-Bazzī, Qunbul, al-Dūrī,
  al-Sūsī, Ibn Wardān, Ibn Jammāz (wafi 185-187, idah 161-168).
- **The yāʾ of tanbīh (and the hāʾ of tanbīh) is munfaṣil only** (ruled 2026-12-04; wafi 73 «يا أيها» its example of
  the munfaṣil; budur 28, 65): يَٰٓأَيُّهَا، يَٰٓأَبَتِ، هَٰٓأَنتُمۡ carry no muttaṣil; هَٰٓؤُلَآءِ keeps the muttaṣil of its last
  alif. Applied in the thaw of 2026-12-04 (`usul_problems` ya_tanbih_muttasil); no text changed.
- **Abū Jaʿfar's sakt on the openings** (thaw of 2026-12-04, approved; idah 188, budur 16 and each opening's
  place): every one of the twenty-nine openings and عسق, a single letter too, the small sīn on every letter, the
  last included, drawn over the letter and its maddah (the Abū Jaʿfar print).

- **Rulings of 2026-12-05** (the collated list; pages in `build/eisa_questions/` and `build/thaw_1205/`):
  - Order of wujūh, as the data had it: Ibn Dhakwān's ولنجزين 16:96 nūn first (budur 182; wafi 306 names the yāʾ
    first); Khallād's ضعافا 4:9 and آتيك 27:39-40 fatḥ first; Ibn Wardān's سقاة / عمرة 9:19 first (idah 269, budur
    134; his print's order is the reverse); Warsh's أرأيتم tashīl first (his print's line has the ibdāl).
  - Abū Jaʿfar's kept hamzah of the Name at 3:2 stays written with a hamzah on the alif (his print has the waṣl sign).
  - Rawm / ishmām in the pronoun hāʾ: the first madhhab is the default, the second the option (wafi 179).
  - Khallād stopping on an al- word with no sakt and no stop form chosen: the app takes naql by itself, it does not
    refuse (wafi 106, budur 24-25). The stop on شيء stays outside that constraint.
  - Ḥafṣ's four sakt places are farsh (wafi 310, budur 190): farsh rows for the other nineteen, no uṣūl rule.
  - The basmalah between sūrahs: no wujūh for now. Each sūrah is written as ended on, and the next as begun on its
    own. No engine thaw for it.
  - 4:34 حفظ الله: Yaʿqūb and Khalaf al-ʿĀshir read rafʿ (budur 79).
  - The rasm's open slots take the rāwī's own print's spelling: سراط for Qunbul and Ruways as a ṣād with a small sīn;
    Ibn Dhakwān's عاقدتم 5:89 with a dagger alif; Qunbul's ولأدراكم 10:16 keeps the alif with a small zero; حيي 8:42
    with the small yāʾ.
  - The rasm's marks (ruled 2026-12-05, on 9:19 and 10:16): a wajh is written on the ʿUthmānī rasm, never respelt
    in full letters. A letter of the rasm the wajh does not read at all carries the round zero (the circle sukūn); an
    alif the wajh reads that the rasm does not have is a dagger alif. So Ibn Wardān's سقاة / عمرة 9:19 sit on the
    rasm's letters, and Qunbul's ولأدراكم 10:16 has the round zero on its alif. The data's code point for the round
    zero is U+0652, as KFGQPC writes it; the font's round zero is U+06DF, so the font map must carry 0652 → 06DF.
  - Thaw approved for: لعلي's 21 wrong places, al-Sūsī's 41:50:6-7, the profile cites, 41:50:19, and Khallād's
    constraint as ruled above.
  - Verse counts (the Madanī awwal and Makkī khulf defaults, the twelve ruwāt's numbering): left as they are; a
    maintainer will consult a book on the counts.
  - Madd signs (on hold with the shape): ṣilat al-mīm before a hamzah takes the munfaṣil's length for every rāwī who
    reads it; līn before a hamzah is not drawn, except Warsh's at tawassuṭ or ṭūl.
- **Farsh of 18-114 in one batch, the uṣūl in one pass after it** (decided 2026-12-06): every remaining sūrah's farsh
  is extracted under the freeze; what it shows wrong in the uṣūl tables is listed in `data/usul_problems.yaml` and
  fixed together in one thaw, which still needs approval.
- **10:89:7, Ibn Dhakwān** (ruled 2026-12-07): with the light nūn (wafi 288) the alif is madd aṣlī, qaṣr, no madd
  sign; with the shaddah it is madd lāzim kalimī muthaqqal, ṭūl. His text lost its madd sign (`data/farsh_edits/010.yaml`).
- **The lower half is rewritten, not patched** (decided 2026-12-07: finish the rewrite and transfer the engine
  over): the old engine's faults, found by comparing the two, got no thaw; they go when `mushaf_model/` takes
  over. Nothing is pushed until then (decided: push once the engine rewrite is done).
- **Provisional rulings made on the precedents in that batch (2026-12-07), to be reviewed:**
  - The verse's code over the prose where al-Budūr confirms it (batch 5's rule): Ibn Kathīr with the yāʾ at 22:47:14
    (wafi 325's verse, budur 216, his print p. 338; the prose names two readers only); Abū ʿAmr with the khafḍ at
    51:46:1 (wafi 363's verse, budur 304).
  - A Durrah rāwī the Durrah does not name reads as his aṣl, not as Ḥamzah's wajh by default: Khalaf al-ʿĀshir at
    19:7, 19:60, 19:69, 19:72, 20:10, 20:13, 20:80, 40:40 (idah 224, 305, 77, 309, 195, 337; al-Budūr agrees).
  - Where Ḥafṣ has a khulf across two options, only his first wajh in the book's order is the base text (30:54,
    52:37, 76:4); a later wajh is base only if all its readers read the first too (12:11).
  - هزوا: the written texts carry the hamzah; the rows are left, since changing them would change sūrahs 2 and 5.
  - نكرا 18:87 is split from 18:74 as idah 211 has it.
  - 19:19:6 stayed in `farsh_rasm.OPEN` until 2026-12-12 (below: five places of 18-114 against the prints).
- **The uṣūl pass, thaw of 2026-12-07** (approved 2026-12-07: fix all uṣūl): the thaw that
  batch 18-114 asked for. Scope: every `open` entry of `data/usul_problems.yaml` (23; 22 fixed, the standing
  `usul_listed_open_after_thaw` updated), each from its own pages, in the old tables, the old engine (its `usul`, `usul_tables`, `api` and `cases` modules), the anchor `PINS` (both since deleted), and two farsh edits (40:26:14, 49:14:20).
  Settled under the precedent «al-Budūr confirms the books»: the idkhāl of Qālūn and Abū ʿAmr in أأعجمي 41:44
  (wafi 89, budur 284), the question of the batch's list.
- **The rasm letter of a medial hamzah after an alif is an option, off by default** (ruled 2026-12-08): in the waqf of
  Ḥamzah, a medial hamzah after an alif written on a wāw or yāʾ read as that letter (muradi 206, 208, 225) goes behind
  `rasm_letter` in `mushaf_model/waqf.py`, with the same letter after a vowel (al-Jaʿbarī's rule, muradi 125). wafi 119
  follows the rasm only in transmitted words and names words of this class as not read so; the transmitted ones it
  lists (wafi 119-120) are final hamzahs, which keep their rasm forms by default (`rasm_waw`, `rasm_ya`).
- **A taḥrīr binds per whole reading, not per span** (decided 2026-12-08, [usul-model.md §10](usul-model.md#10-decisions)): a selection is valid or
  not as a whole, and the app will refuse a combination even on a page where only one side of it occurs. Decided from
  the proof's numbers: only Warsh changes; by whole reading 1,639 of his 14,234 enumerated (page, selection) cases and
  517 of his 4,422 random draws are refused that the span allows, none the other way (by constraint, enumeration:
  warsh_badal_dhawat_ya 584, warsh_badal_arid 375, the آلآن līn rows 364, the rest mixtures). In the new model
  `scope="reading"` is the default of the validity function (`mushaf_model/relations.py`); the proof against the old
  engine, which judges by span, passes `scope="span"`. Nothing in `mushaf_core/`, `render/`, `web/` or the packs
  changes until the swap (history-usul-model.md, "Stage 2"), which must restate the packs' per-page constraint lists and `binds` (docs/packs.md).
- **Qālūn's ṣilah of the mīm is one choice** (ruled 2026-12-09): he reads the ṣilah before a hamzat al-qaṭʿ and
  before any other mutaḥarrik, or neither (wafi 51 gives him the choice in every mīm al-jamʿ before a mutaḥarrik,
  hamzah or not; the split of wafi 52 matters for Warsh alone). The engines offered `silah_mim` and `silah_mim_hamza`
  apart with no tie, so the site accepted one without the other. Done 2026-12-10, after the switch, in the model
  alone: the equality row `tie:qalun_silah_mim` of
  `data/relations/equalities.yaml`. Qālūn is offered `silah_mim` alone and
  `silah_mim_hamza` follows it; his default (sukūn, the first of both keys' wujūh) is unchanged. Warsh keeps the two
  keys. The old engine was left without it.
- **The way between two sūrahs is to be an option** (ruled 2026-12-09), asked over the sakt on a sūrah's last word
  before a sūrah opening with a hamzah (93:11:4 into 94:1:1). The example given, Ḥamzah: the two sūrahs read as two
  sittings (no connection), or pure waṣl with no basmalah. The pages: Qālūn, al-Kisāʾī, ʿĀṣim and Ibn Kathīr read the
  basmalah between two sūrahs, Ḥamzah joins them without it (wafi 45-46); Ibn ʿĀmir, Warsh and Abū ʿAmr have waṣl
  or sakt without it, by the shuyūkh's choice and not by a naṣṣ, with a khilāf in the basmalah (wafi 46), the sakt
  preferred, and the basmalah chosen by some before four sūrahs (wafi 47); Khalaf's sakt on 93:11:4 belongs to
  that waṣl alone (wafi 46). The three of al-Durrah are not read for this yet. Until the option exists the reading
  shown is the first, as before («No joining rule crosses two sūrahs», Data model): nothing joins over a sūrah's
  end, the sakt included. «No connection» is the default for all twenty ruwāt (ruled 2026-12-10). A new visible key,
  so it waits for after the engine swap (history-usul-model.md, "Stage 4", done 2026-12-10); `rules.Ctx.sura_end` is the one place the model
  asks, and the option will set it. The old engine keeps the sakt at 93:11:4 (page 596).
- **Badal after a hamzah with a wāw or a yāʾ: fixed right after the switch** (ruled 2026-12-09, from Warsh's 20:48:3
  on the site). The rule covers the three madd letters, after a hamzah kept or changed, a naql included (wafi 75-76);
  `data/statements/badal.yaml` says so, but both engines' detectors find the badal only before an alif. No thaw of the old
  engine for it: the first fix on the new engine after the switch, as its own change with its own diff, with the
  exceptions of wafi 76 (the two listed words, and a hamzah after a sākin ṣaḥīḥ in its word). **Done 2026-12-11** in
  the model alone (`mushaf_model/rules.py` `_badal_waw_ya`; docs/history-usul-model.md, "After the switch: the badal's wāw
  and yāʾ"): 336 more words for Warsh (293 with his three wujūh; إسرائيل's 43 with his qaṣr by the listed row); a
  hamzah kept after a sākin ṣaḥīḥ in its word gives no site (7:18:4, 37:24:3, مسئولا); no text changes.
- **39:56:4, Abū Jaʿfar's added yāʾ is typed on the rasm** (ruled 2026-12-10): the word's last letter is already
  the yāʾ's shape, so the yāʾ is that letter with its vowel after the dagger alif, as the non-Kūfīs' 12:19:8 is typed
  in `data/farsh_text`, and not a small high yāʾ (U+06E7) added beside it. The print of Abū Jaʿfar draws it so
  (page 464: the yāʾ with a fatḥah in the line; Ibn Wardān's other wajh, sukūn with the madd, in the margin; idah
  353). Both texts typed so load in the new decoder. Approved 2026-12-10, to be done right after the
  engine switch (chosen the same day): the farsh is not frozen, so it is an edit in `data/farsh_edits/039.yaml`
  (`pipeline.farsh_edits apply 39`), but before the switch the word is the engine comparisons' example of a text
  the decoder cannot read, and the old-engine baseline would have to be rebuilt. It changes page 464 for Ibn
  Wardān and Ibn Jammāz; with it the model writes the madd of Ibn Wardān's sukūn wajh.
- **43:58:2 is not ruled on its typing yet** (2026-12-10): the word cannot be read as drawn. The print draws
  a full alif, the tas-hīl dot above it, and the small alif after it (Qālūn, page 493); ours draws the dot beside a
  thin alif, in either order of the two marks. The same holds for the other farsh texts with a small alif and the
  dot (35 texts, the أرأيت family among them). The drawing is fixed first (Rendering), the typing ruled after.
- **Warsh's آلآن and the līn** (2026-12-10): the rows `warsh_alan_lin_10_51_7` / `_10_91_1` stand only if
  dabba says it plainly. Read: dabba 201-202 give the rule between the badal and the līn in general and name no
  آلآن; dabba 177-183 treat آلآن against the other badal only, and there the lām may be short beside a long badal.
  Put for a ruling with these pages; no change until it is made.
- **A sūrah's last word read on into the next sūrah is read unjoined in the model** (provisional, 2026-12-10, stage
  4; to be reviewed; reversible, `mushaf_model/`). Where a passage runs over a sūrah's end (`stop=False`, as
  `checks.api` reads a sūrah), the imālah stratum no longer drops the alif before the next sūrah's hamzat al-waṣl
  (20:135:11 keeps the ruʾūs' imālah of al-Dūrī, al-Sūsī and Warsh as at the sūrah's end; wafi 155: the alif drops
  only in waṣl), and the next sūrah's hamzah no longer calls Warsh's ṣilah of the mīm (47:38:29: only before a hamzat
  al-qaṭʿ and only in waṣl, wafi 52; between two sūrahs he has waṣl or the sakt, the sakt preferred, wafi 46-47). The
  ṣilah before a mutaḥarrik stays («No joining rule crosses two sūrahs», Data model). The model had read 47:38:29 with
  the ṣilah and without its madd, a form no wajh reads. KFGQPC's Warsh prints the waṣl there (`kfgqpc_sura_wasl`).
  No page changes: on pages 321 and 510 both words end the page and are read at their stop.
- **The stop on a hamzah, Ḥamzah's two ruwāt and Hishām: eight rulings** (Eisa, 2026-12-12, after the Ḥamzah print
  was read against `khalaf_an_hamzah`; log, "Khalaf ʿan Ḥamzah against the print"). The rule behind them: where the
  books differ, both readings are offered and the takhfīf is the default.
  1. A sākin hamzah after a true zāʾid (the فأتوا, وأمر kind) and the sākin hamzah after hamzat al-waṣl when the word
     before ends in a vowel (18:96:16 and the five of wafi 123): ibdāl first, then taḥqīq (wafi 123, muradi 155,
     159-160 give both; budur 24, 190, 57, 104, 119, 136 the ibdāl alone). Built 2026-12-16.
  2. يومئذ and حينئذ: tas-hīl first, then taḥqīq (wafi 116, 122 with fn. 1; muradi 144-145; budur 72 tas-hīl only).
     Built 2026-12-16.
  3. A vowelled hamzah after a true zāʾid (the وإذ, بإذن, كأنهم kind; هؤلاء too): both, in the order of the Ḥamzah
     print's key (p. 615; Eisa, 2026-12-16): taḥqīq first for Khalaf, takhfīf first for Khallād (and Hishām)
     (muradi 143-156; wafi 122-123; budur 45, 48, 72, 73). The order is the statement `waqf_zaid_order`
     (`data/statements/fixed.yaml`), not a rāwī in the rule; within each half the equal pairs of ruling 7 stay before
     the unequal ones. Built 2026-12-16 for the letters of the table, ها and يا; after the article and the hamzah of
     istifhām the taḥqīq stays first. Rulings 1 and 2 keep the takhfīf first: the print gives one sign there (فأتوا
     2:23:9 a single ibdāl circle, p. 4; 2:283:16, p. 49; يومئذ the tas-hīl circle alone, p. 72).
  4. A hamzah after a zāʾid yāʾ or wāw (النسيء, بريء, قروء): idghām first, then naql (wafi 115; budur 101, 105, 145
     idghām only; muradi 100 reports the naql as weak). It was naql first. Built 2026-12-16.
  5. The رؤيا kind: the ibdāl first, then the wāw merged into the yāʾ as a second stop form (wafi 117; muradi 118-119,
     186 put it outside the qaṣīd). The taḥqīq of رئيا for the meaning (muradi 119, 186) stays unbuilt. Built
     2026-12-16 (label `idgham`).
  6. The rasm wāw of a final hamzah after an alif stays a default at 5:18:5 and 40:47:6, though wafi 119-120's list
     does not name the two words.
  7. Two eased hamzahs after alifs in one word: the equal lengths first, the unequal pairs offered after them (budur
     65 the equal ones; muradi 225 both). The unequal pairs were refused. Built 2026-12-16 (the relation row kept,
     not enforced).
  8. Between two sūrahs for Ḥamzah (waṣl without basmalah: wafi 45-46; budur 14): the pages stay unjoined by default;
     the join becomes a choice the reader can turn on. Not built.
  Not ruled, the pages settle them: a hamzah after the word's own first root letter has no taḥqīq (muradi 74, 144;
  wafi 122-123; built 2026-12-16 with the table); the counting stays al-Murādī's regular way with the mixed product an option (muradi 225-226).
- **Five places of 18-114 against the prints** (Eisa, 2026-12-12: fix the five; `data/farsh_edits/` 019, 029, 043,
  058, 065; sheets `build/farsh_questions/`). Each open question of the batch was put beside the printed muṣḥafs and
  KFGQPC; where they and the page showed the data wrong it was corrected:
  1. 19:41:8, 19:51:10: Abū Jaʿfar reads as Ḥafṣ, not with Nāfiʿ's hamz (idah 115; wafi 204; his print p308). The
     same at the ten other places of 18-114 that had it (2026-12-13: 19:30:8, 19:49:14, 19:53:7, 19:54:11, 19:56:8,
     22:52:8, 25:31:4, 37:112:3, 43:6:4, 43:7:4; his print p307, p338, p450).
  2. 43:85:13: idah 359 fn 4 ties Khalaf to Ruways and Abū Jaʿfar to Rawḥ in the verb's first letter only; the fatḥ
     and kasr are Yaʿqūb's rule (wafi 358; prints p495). al-Budūr 291 has the two letters the other way round.
  3. 19:19:6: the yāʾ reading is typed on Ḥafṣ's alif with a small yāʾ above it (wafi 317, idah 306; prints p306;
     KFGQPC keeps the alif), as the small yāʾ of 8:42:29; no round zero on the alif. `farsh_rasm.OPEN` is empty.
  4. The tas-hīl of the word at 33:4:12, 58:2:12, 65:4:1, 65:4:12 (wafi 342) has one spelling, 33:4:12's, as Warsh's
     print draws all four (p418, p542, p558).
  5. 29:32:10: the nūn before the light jīm is written bare, as the prints of Ḥamzah, al-Kisāʾī and Yaʿqūb have it
     (p400), though wafi 304's wording names a kasrah there (idah 248 does not name the nūn's vowel).
  Typing only (2026-12-13): Nāfiʿ's hamzah between the yāʾ and a following letter is typed on the join (tatweel),
  not as a standalone letter, so the word joins as his prints draw it: 19:41:8, 19:51:10, 19:54:11, 19:56:8, 3:80:6,
  4:163:8, as the word already was at 19:30:8 and 3:81:5 (Warsh's print p308, p60).
  Settled with no change: 69:42 the dhāl; 81:24:5's typing; 80:25 Ruways (the start condition is not built); 47:7;
  46:12 al-Bazzī; 45:6 Ruways. Not ruled: 55:56 / 55:74, Shuʿbah's ishmām (18:2, 18:76), 57:24:10, 46:17 Hishām,
  the waqf-only forms.
- **Idghām ṣaghīr across two words: two defaults** (Eisa, 2026-12-12, with the rule family built that day). Qālūn
  at 7:176:20 and 11:42:14: idghām first, then iẓhār (wafi 137; budur 127, 156 give both without order; his KFGQPC
  print merges). 69:28-29: both wujūh for all (wafi 135), the default as KFGQPC prints for the eight it prints
  (sakt: Ḥafṣ, Shuʿbah, al-Bazzī, Qunbul; idghām: Warsh, Qālūn, al-Dūrī, al-Sūsī), sakt first for the other twelve.

- **تراءا 26:61:2 for Warsh and al-Kisāʾī** (Eisa, 2026-12-17; built the same day): Warsh reads fatḥ alone in waṣl,
  and at a stop fatḥ or taqlīl of the hamzah; al-Kisāʾī reads fatḥ in waṣl and imālah of the hamzah at a stop (budur
  232; wafi 146-147 agrees for al-Kisāʾī). The hamzah at the stop is its own key, `imala_listed_stop` (fatḥ by default,
  `fixed.yaml`; the readers in `imala.yaml`); the rāʾ stays `imala_listed`, Warsh's fatḥ alone. Warsh's taqlīl of the
  hamzah is tied to his badal as in dhawāt al-yāʾ (`warsh_badal_dhawat_ya`; budur 232: qaṣr with fatḥ, tawassuṭ with
  taqlīl, ṭūl with both; wafi 148). Before, the data gave Warsh taqlīl of the rāʾ in waṣl and al-Kisāʾī no imālah at
  the stop. `tests/test_taraa_stop.py`.

## Rendering

- **Three signs for what was one dot** (Eisa, 2026-12-17, from the sketch `build/waqf_rulings/diamond_taqlil.png`):
  the eased hamzah (tas-hīl), at a stop and in waṣl, for every rāwī, is a hollow diamond wherever the round dot was
  (on a kashida, over an alif, a wāw or a small alif, under a yāʾ seat, under an alif with kasr); imālah kubrā keeps
  the full round dot; taqlīl (imālah ṣughrā) is an empty round dot. Before, all three were the font's dot, and an
  eased hamzah with its imālah (رٜـٜ۬ا) read as two imālah dots. Drawing only: the text, the record and the packs are
  unchanged. Which of imālah and taqlīl a sign is comes from the value of the rule its mark names (`taqlil`,
  `taqlil_both`), so an option switched in the app and a stop form follow it (render.md, "Three signs"). A sign the
  letters write themselves has its value in the data as well (built 2026-12-17, the pages settling it): Ḥafṣ's imālah
  at 11:41:6 (wafi 147, budur 155) is his place statement in data/statements/imala.yaml, his word as written; the farsh
  word 12:19:8 carries a farsh feature, `imala` or `taqlil`, naming the degree of the sign its letters write
  (mushaf_core/farsh_features.py): Warsh's taqlīl, and Abū ʿAmr's three wujūh as three choices, fatḥ first and the
  default, then imālah, then taqlīl (wafi 295: fatḥ preferred; budur 162: in that order). A choice saved as the bare
  text reads imālah, the first group with it. Moves the record and the packs (hafs 11 and the ruwāt who read the
  imālah there as Ḥafṣ does, warsh 12, duri_abuamr 12, susi 12): accepted 2026-12-17 with the stop forms.

- **Published packs are versioned by git tags** (decided 2026-12-10): each published pack build has a tag on the
  commit it was built from, and that is where a pack version is looked up (the last pack/v5 build before a schema
  bump included). How the built files themselves are kept beside the tag is to be set at the switch (proposed: a
  tarball attached to the tag's release, since `build/` is not in git).
  Set up 2026-12-10 (provisional, to be reviewed): annotated tags `pack-v5-DATE` on the commit a
  published build was made from: `pack-v5-2026-12-07` (4aed20f, the old engine's last) and `pack-v5-2026-12-10`
  (34a6962, the model's first). No files are attached to a tag yet.
  Since the deploy moved to CI (2026-12-17, docs/deploy.md) the `deploy` job sets the tag, on a push to main, when the built
  `pack/vN/index.json` differs from the live one; later the same day `.2`, `.3` (UTC date).

- **Stack** (decided): HarfBuzz + DigitalKhatt New Madina (`hb-madina.otf`). Python is build-time only
  (`render/page.py` → a JSON page view, its docstring the contract); `web/` (TypeScript, harfbuzzjs) shapes, lays out
  to a draw list and paints SVG / Canvas. See [render.md](render.md).
- **Line breaks:** `data/layout/madinah15.json` from DigitalKhatt's per-line text, all 604 pages. DigitalKhatt's
  lines are kept on the 78 pages where they differ from KFGQPC's "for now" (2026-12-03).
- **Justification:** a port of DigitalKhatt's justifier (`web/src/justify.ts`, MIT, pinned be4e771) with marked
  deviations on by default: `spaceFloor` 50, `silahPad` 60, `skipOverflow` (decided 2026-12-03).
  DigitalKhatt's exact fit stays selectable and byte-identical.
- **Default text width 16,500 units** (decided 2026-12-03, on `build/justify_rule/`): `DEFAULT_TEXT_WIDTH`;
  DigitalKhatt's fit keeps its own 15,437.65.
- **Rukūʿ marks** (decided 2026-12-03): for all twenty ruwāt, a view option off by default (`ruku=1` in the URL hash);
  a small ع over the āyah end and the print's margin ع with its three numbers; where a rāwī's count has no āyah end
  there, the mark stays after the same word. `render/ruku.py`, `render/ruku_marks.py`,
  `data/layout/ruku_indopak13.json`, page view schema 4.
- **Ḥizb and sajdah signs** per rāwī from KFGQPC's eight prints: `data/layout/signs.json` (`render/marks.py`).
- **Public text:** only labels (from `data/labels.yaml`) and book-and-page cites are published.
- **2026-12-05:** the sūrah header stays as it is; the rukūʿ margin's top and bottom numbers are made smaller;
  pages past the built sūrahs are not rendered for a rāwī until their farsh is in; justification and the 78 differing
  pages wait on sample sheets.
- **Stops, the details** (ruled 2026-12-05; pages in `build/thaw_stops/proposal.md`):
  - al-Bazzī at لم / عم / فيم / مم / بم: the hāʾ al-sakt first (wafi 183; his print has the plain stop in the line).
  - The stops made only when tested or forced (مال، أيا ما، ويكأن، كأين) are offered on a tap. ويكأن: the whole word
    first. مال and أيا ما: either part for every rāwī (al-Nashr, as wafi 181 and 183 quote it). None of the three
    carries a sign; they show on the tap only.
  - أيه takes the prints' circled alif.
  - Yāʾāt al-zawāʾid: no boxed or circled yāʾ; on a tap the yāʾ that is not there at a stop is dropped (or shown).
  - A hāʾ al-sakt written in the rasm (كتابيه and its like): the open sukūn-style default for waṣl, the stop form on a
    tap. Tied to an open question: what a verse end shows by default, the stop form or the waṣl form (Hishām's and
    Ḥamzah's stops are everywhere).
  - The open-tāʾ word list comes from a sharḥ of al-Muqaddimah al-Jazariyyah (Mullā ʿAlī al-Qārī's or its like), its
    chapter on the tāʾāt, cited by page.
- **Justification** (decided 2026-12-05): the space floor stays; DigitalKhatt's newer elongation order is tried as an
  option; shortened letters added to the font is an idea kept for later; neither DigitalKhatt build is adopted.
- **Deploys** (decided 2026-12-05): push and deploy at the end of each reviewed step.
- **Line breaks** (decided 2026-12-05): the app keeps DigitalKhatt's lines on the 78 pages where KFGQPC's differ (the
  Ḥafṣ print sides with DigitalKhatt on most; `build/print_sheets/lines/summary.md`). The rukūʿ numbers at digitScale
  1.3 are accepted. The space floor waits on the trial of DigitalKhatt's own shaping build.
- **Stops** (decided 2026-12-05): tap a word to stop on it: the word is redrawn in its stop form and the next word as a
  fresh start. A word whose stop goes against the rasm or takes a hāʾ al-sakt carries the prints' circled sign over
  its end. Where the rāwī has a choice at the stop, the choice is in the menu and only the chosen form is drawn and
  signed. Ordinary stops (sukūn, rawm, ishmām, the ʿāriḍ's length) carry no sign and show on the tap. The engine has
  no detector for either kind yet (`build/engine_gaps.md`); each needs a thaw.

- **Mobile apps wrap the web renderer** (decided 2026-12-07). The iOS and Android apps are
  shells around `web/` (one resolver, one shaper, one layout); the iOS side is built in Xcode, the Android build may be
  outsourced. No live API: the static reading packs stay the contract between the data and the apps, and the apps
  download them from the site at runtime (by `index.json`'s hashes) rather than bundling them, so a change to the
  uṣūl or farsh tables reaches the apps by a pack rebuild and deploy, with no app rebuild. The schema-versioned pack
  path and the sync rule are written down in [packs.md](packs.md) (2026-12-07). Not yet ruled: how long an old
  schema stays published (STATUS, Needs a ruling), which ruwāt ship inside the app. Native shaping may come later for one platform without changing the packs.
- **The shell is Capacitor** (decided 2026-12-07), without the Ionic UI framework for now
  (to be looked at again when the app's screens are designed). The renderer demo stays as the workbench; the app is
  a second entry point on the same renderer modules. First step: a spike on its own branch built in
  Xcode around the demo, to find the platform risks (shaping and font in the iOS web view, draw speed, pack download
  and storage) before any screen is designed.
- **The spike's result is accepted on the simulator; no phone run is required** (decided 2026-12-07: it works
  simulated, which is enough). Branch `mobile-spike`, `mobile/SPIKE_REPORT.md`: checks a-d pass twice on the
  iOS 27.2 simulator (engine and font by hash, page turns, a 40-turn run, a rāwī downloaded and stored). Not
  measured, and so to be watched in the first real build: a phone's draw speed, memory over a long run, the pages
  by eye in the web view.
- **The app bundles the web build** (decided 2026-12-07), it does not load it from the site: the renderer
  (about 3.4 MB: font, HarfBuzz, JS) ships inside the app, so it opens with no network; the packs are still
  downloaded from the site at runtime, so a data correction needs no app release, and a renderer fix does. The site
  stays as the web app and the packs' host. Follows from it: an installed app keeps asking for the pack schema it
  was built for (next item).
- **The app ships with the packs of all twenty ruwāt inside, and syncs for updates** (decided 2026-12-07): the packs as built when the app was (about 22.6 MB compressed, the app about 26 MB)
  are the starting copy, so every rāwī reads offline from the first launch; the same sync against the site's index
  then replaces whatever has changed since. This settles "which ruwāt ship inside the app" above.
- **An old pack schema stays published, frozen** (decided 2026-12-07, if feasible): when the schema becomes 6, the last `pack/v5/` build is kept as it is and stays served, so
  apps built for 5 keep working; they get no further corrections and are told to update. Feasible, but not built:
  `build/` is not kept and a deploy publishes only `web/public/`, so the last build of a schema needs a home (an
  archive that `assets.mjs` copies in, or a second Pages project or bucket), to be made at the first bump.
- **No visual design for the app yet** (decided 2026-12-07): the web app is worked on first and the app's interface is
  unified with it; the app's entry point reuses the web app's screens as they are.

- **What a word becomes at a stop goes on the word card; a waqf toggle later** (decided 2026-12-09, from Khalaf ʿan
  Ḥamzah's page 312, where the imālah of 20:4:6, 20:7:7 and 20:10:18 holds only at a stop: wafi 156). The page stays
  read in waṣl. One mechanism for everything that differs at a stop (imālah on an alif dropped in waṣl, Ḥamzah's waqf
  on a hamzah, a stop with hāʾ against the rasm), not a mark for each: the card of a word shows its stopped form or
  forms with their rules and pages. A toggle that redraws a page with its āyah ends stopped comes after. The packs
  carry the stopped reading only for a page's last word today, so this is a pack-format change, after the switch.
- **A page end on a verse end is read joined** (Eisa, 2026-12-12), like any other verse end inside a page: the
  page's last word is read before the next page's first word and that word after it, in the same sūrah. A sūrah's
  last word stays unjoined. Before, the last word was read at a stop and the next page began afresh, so a joining
  rule showed on neither side or on one (Khalaf's idghām of the tanwīn on 96 pages, Warsh's naql on 28, al-Sūsī's
  idghām kabīr on 3).
  Accepted with it (Eisa, same day): the packs carry a stop reading only for a sūrah's last word (50 pages), so the
  stop forms leave the word card and the options elsewhere; this replaces the decision of 2026-12-09 that a page's
  last word carries the stopped reading. To come: the stop reading of any word the reader taps.

## No longer in force

- "al-Futūḥ first for sūrahs 7-114" (2026-11-28): superseded 2026-12-01 by the books as farsh of record.
  What stays from it: al-Wāfī wins over al-Futūḥ.
- "Farsh from al-Budūr first, al-Wāfī / al-Īḍāḥ second" (data-layer plan, 2026-11): for 7-114 al-Budūr is only the
  third reading; `data/farsh/` (deleted) was read only with `Mushaf(farsh="budur")`, never by default.
- The hand-placed `ras_ay_count` entries (79:37, 20:131) and the 20:88 note: retired 2026-12-02 by `data/counts.yaml`.
- The repeated-istifhām entries in `hamzatayn.yaml`: retired 2026-12-02; the pairs are farsh (`EXTRA` rows, idah 94).
- The naql listed entry for واسأل / فاسأل in `data/statements/naql.yaml`: retired 2026-12-02; farsh rows are its home.
- Ḥafṣ's line breaks from KFGQPC's own PDF (`render/layout.py`, the rendering slice): replaced by
  `data/layout/madinah15.json`.
- Page view schemas 0-3: the current schema is 4.

## Unclear — needs a ruling

- Nothing recorded as unclear after the rulings of 2026-12-05 (below, under Reading rulings and Rendering).
