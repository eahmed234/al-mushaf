# Decisions

The project's standing rules, by topic. Each says the rule, its date and where it lives. A reading is "ruled" and an
engineering or design choice "decided", each with its date. Cites are a book slug and page (`tools/books.tsv`).
Questions still open are in [../STATUS.md](../STATUS.md); an entry here that waits for one of them says so.

## Scope and product

- **Twenty riwāyāt** of the ten qurrāʾ (al-Shāṭibiyyah and al-Durrah): a rāwī plus his uṣūl and taḥrīr options gives
  one valid reading of any passage. See [../README.md](../README.md).
- **Ikhtilāf is an option.** Where ṭuruq or commentators differ, the wajh is an app option with the book's preferred
  reading as default. A kubrā comes later, in the same app (the next entry).
- **The kubrā is in this app, as readings beside the twenty** (decided 2026-12-28): not a second app, and not a mode of the whole
  app. A reading is a rāwī by a set of ṭuruq (`hafs-tayyibah`; the bare id stays al-Shāṭibiyyah's or the Durrah's), and takes his own
  reading wherever nothing else is stated of it. This replaces the `edition` a statement could name, which only Idrīs's sakt used (none
  or sakt on al- and on the mafṣūl, idah 121-123: entered again when his ways are). The ids: [packs.md](packs.md#the-ids-of-readings).
  Ḥafṣ is first, as an experiment: off until the reader turns it on in Settings, under a warning that it is incomplete (asked for the same day).
  Nothing public names it yet (the maintainer, 2026-12-28): its books and texts will still change. It is not on the site's pages, in the
  credits or in the README, and its row in Settings is hidden until it is asked for ([render.md](render.md)).
  The maintainer rules nothing on the kubrā, not having studied it (2026-12-28): what the books leave open there is read provisionally, by
  the pages, and kept apart for a teacher of it (STATUS.md, "Unruled in Ḥafṣ by al-Ṭayyibah").
- **Madd lengths are three** (2026-11-25): qaṣr 1, tawassuṭ 2, ṭūl 3 alifs (al-Shāṭibī's way, budur 18). The
  four-degree way is the kubrā's: `hafs-tayyibah` has 3 and 5 ḥarakāt as values of their own, drawn as the tawassuṭ for now. **Ishbāʿ is ṭūl** (ruled 2026-12-04): the tables keep each book's
  word (`ishba` for munfaṣil, muttaṣil and their like; `tul` for badal and līn), one length, 3 alifs.
- **Marks, not bars** (decided 2026-12-04; a direction, the design is still open): the page shows what you chose to
  recite by signs in the text. No "either is allowed" signs and no mark that an option exists (the menu says so), but for
  the triangle under a word that a stop changes ("Stops", Rendering). The
  madd length is shown by the maddah: qaṣr none, tawassuṭ the ordinary maddah, ṭūl a second shape of our own; finer
  grades by a digit or colour when a choice needs them. The ʿāriḍ and līn lengths at a stop are not shown, or
  optional, unless they matter to another choice (a badal not longer than the ʿāriḍ). Difference from Ḥafṣ: one
  optional layer at most.
  **The ṭūl sign and where it is live** (decided 2026-12-19): since 2026-12-23 the second shape is `mast`
  (`web/src/madd_shapes.ts`): the ordinary maddah, a little narrower and climbing, with an upright on it, so its base
  slants where that of the small high yāʾ of two hamzahs (U+06E7, 2:235:10, p. 38) is level, and the two are not taken
  for each other. The signs are drawn in the reader for all twenty ruwāt (the maintainer, 2026-12-23; until then for Warsh
  alone), and no setting turns them off (the maintainer, 2026-12-24: no other mark had a switch of its own; until then one
  did, for these and the squares together). No sign
  touches other ink on any page of any of them, in any page layout (docs/render.md, "Madd signs and the squares").
  **Every maddah has a length behind it** (2026-12-23): the ṣilah of Warsh's plural mīm before a hamzah is ṭūl, as his
  munfaṣil (budur 20), Qālūn's as the length chosen for his (the same page), and so is the second hamzah made a madd letter before a sākin, in one word (wafi 84, budur 20)
  or across two (wafi 93-94); before a vowelled letter it has no sign (wafi 85, 93). The second is a madd lāzim, and
  by the same rule every lāzim is ṭūl (wafi 79, 80), the openings' letters with it, the ʿayn by its own choice (wafi
  81). So is a madd letter that ends its word before a doubled or a sākin letter of the next: al-Bazzī's tāʾ (wafi 226), Abū
  Jaʿfar's at 37:25 (idah 348) and his ʿayn at 9:36 (budur 135). In آلآن 10:51 and 10:91 the badal's sign is the lām's (budur 146-147, wafi 77) and not the first alif's, which
  keeps its maddah when the badal is read with qaṣr.
  **The badal's length is the page's to draw** (accepted by the maintainer, 2027-01-01): a word's text is the same at the badal's three
  lengths, and the sign over it is drawn as every other length's is: in its letter's colour (ink, unless another rule coloured that
  letter, as the naql does at 2:8:8), with no letter coloured for the badal. The key writes nothing
  (`record.drawn: false` in `data/statements/keys.yaml`), and `./mushaf audit` holds every such key to it (`unseen_written`). The record
  moved with it: 866 option texts of 207 of Warsh's words under tawassuṭ and ṭūl, which had the maddah written in, and the badal's
  `text_visible` on every line; no default reading and no stop.
- **The order of a khulf is its default** (2026-12-01): the first group of a khulf in `data/farsh_text` that
  has the rāwī is his default, unless a group's `first` names him.
- **This repo stands alone**: it depends on no other project.
- **Licences** (the maintainer, 2026-12-27): the code MIT, the data and the published readings CC BY 4.0, both in the names of
  Eisa and Yusuf ([../LICENSE](../LICENSE), [../data/LICENSE.md](../data/LICENSE.md)).
- **The app's id** is `app.wujuh`, after the site's name (the maintainer, 2026-12-28, before any store had the app). It does not
  change once a store has it: another id is another app on the phone.
- **A mistake is reported without an account** by sharing its details (the maintainer, 2026-12-27): no address of ours is
  published, and the GitHub form stays beside it.

## Sources and their roles

- **Uṣūl of record:** al-Wāfī (`wafi`) for the seven, al-Īḍāḥ (`idah`) for the three; one set of rules for both poems
  (2026-11-26): one table per category for all twenty (`data/statements/`, one file per table and `keys.yaml`). An
  unstated reading is Ḥafṣ's (a Durrah rāwī: his aṣl, idah 40).
- **aṣl versus farsh** is taken from al-Wāfī's and al-Īḍāḥ's uṣūl sections, not from al-Budūr's places. Idghām ṣaghīr
  and the yāʾāt are per word; مالك / الصراط are farsh.
- **Farsh of record for 7-114: al-Wāfī and al-Īḍāḥ** (ruled 2026-12-01; the farsh of 1-6 cites the same two).
  **al-Wāfī wins a disagreement** between the books unless ruled otherwise. `data/farsh_books/` (what the books state)
  and `data/farsh_text/` (the word as each group reads it); the engine reads these two.
- **For the three, the Durrah with al-Īḍāḥ is final** (ruled 2026-12-17): Abū Jaʿfar, Yaʿqūb and Khalaf al-ʿĀshir
  read as al-Īḍāḥ says. al-Wāfī states only the seven, so a farsh row that gives one of their six ruwāt a value on a
  `wafi` cite (their aṣl carried into a seven's option) does not stand against `idah`. First cases: Yaʿqūb's stop
  yāʾ at 22:54 and 50:41 (idah 156, over wafi 301 and 363) and 2:269 (idah 155, budur 55), in
  `data/statements/ya_zaida.yaml`.
- **al-Budūr is a targeted third reading** (decided 2026-12-02), not extracted in full: it is read where the farsh is
  in question. **What it decides** (the maintainer, 2027-01-01, when every row that cites it alone was read against the
  two books): where al-Wāfī or al-Īḍāḥ states a place, that page governs and is cited first, and al-Budūr changes
  nothing against it; where neither states it, al-Budūr's page is the row's ground. Until then the rule read "no
  reading changes on al-Budūr alone", which these rows did not keep.
  Neither book states: the stop into al-Tawbah from a later sūrah (`bayn_tawbah_back`, budur 15); Warsh's ways together
  at 26:61:2, with the ʿāriḍ, at 10:51:7, 10:91:1 and 2:233:36 (nine rows of `relations/implications.yaml`, budur 21-22,
  50, 146-147, 232; wafi 78 sends the reader to al-Budūr for the word of 10:51:7 and 10:91:1); the muttaṣil that ends in
  a hamzah, stopped on (`stop_ends.yaml` `muttasil`, budur 19); Abū ʿAmr's fatḥ at 79:37:3 (budur 203, 337);
  `hamzah_hishm_two_tashil` (budur 65, which names Ḥamzah alone); Shuʿbah at 18:76:12 (budur 195); al-Sūsī at 77:20:2
  ("Single words"). The governing book states a part only, and is cited with it: `madd_lazim_haraka` for Abū Jaʿfar
  (idah 188), `tie:qalun_dai_daani` (wafi 196), the starts `ajl` and `isjudu` (idah 239, 326), the start `ism` for the
  three and Isḥāq and Idrīs at 17:83:6, 41:51:6 and 18:33:1 (idah 43: an unnamed reader agrees with his aṣl).
  Two rows follow al-Budūr beside a page of al-Wāfī that is to be read with it, and are not ruled (STATUS.md, "Needs a
  ruling"): the rāʾ stopped on at five places, and the order of Ḥamzah's two ways at huzuwan and kufuwan.
- **KFGQPC's eight prints are a test**, compared word by word and vowel-aware (`checks.api`, `checks/kfgqpc.py`). A
  difference that is no error of ours is listed in `data/kfgqpc_explained.yaml` with its reason: a convention or a slip of the
  print, a place where it reads otherwise than the page, a limit of the check. No word is left unexplained.
- **Six riwāyāt are read against KFGQPC's v3.0** (the maintainer, 2026-12-26: Warsh, then Ḥafṣ, Shuʿbah, Qālūn, al-Bazzī and al-Sūsī,
  so that all it has are on one version), from KFGQPC's own site. It has no v3.0 of al-Dūrī and nothing of Qunbul: those two stay on the
  texts of 2021. No reading of ours moved. v3.0 is a Word file in letters Unicode added for these muṣḥafs, which `mushaf_core/kfgqpc.py`
  puts back as the older texts write them. 618,764 of the eight's 619,400 words agree; the 636 others are explained in
  `data/kfgqpc_explained.yaml` (48 of them by "The hamzah below its kashida"; before v3.0 there were 645, most of the difference
  al-Sūsī's أَوَلَمۡ and its like, now one word). What v3.0 changes:
  - **al-Bazzī's 10:16:8-9:** it writes his ḥadhf, where the text of 2021 had his ithbāt. Both are his (wafi 286), and the ḥadhf is the
    one the app gives him first.
  - **al-Sūsī's 36:27:** it merges the rāʾ into the lām, as wafi 64 has it and as we read; the text of 2021 did not.
  - **al-Sūsī's verses:** his al-Mulk has 31, a verse ending at 67:9:5, a khulf of the Madanī awwal (Shaybah counts it, Abū Jaʿfar does
    not: faraid 66, bayan 251). It is followed, by the rule of 2026-12-03 ("Āyah numbering per rāwī"); al-Dūrī's text has 30. The slip of
    2021 at 71:25, a verse ending a word early, is mended.
  - **Qālūn's ḥizb signs:** 437 for 440, and 121 of them at other words, nearly always the start of a verse near by. They are drawn as v3.0 has them.
  - **Spelling:** the second nūn of 12:110 and 21:88 written full for Warsh and Qālūn (wafi 297, 323), Warsh's 2:72 typed without a fatḥah
    and the small alif, مَا لِي in two words at 27:20 and 36:22 in some and one in others.
  - **Sajdahs of the Mufaṣṣal:** Warsh's has 84:21 and 96:19 and Qālūn's 53:62, and they are drawn (the maintainer, 2026-12-26): 13 for Warsh, 12 for Qālūn, 15
    for the others. KFGQPC's releases differ on them: the texts of 2021 have none, Warsh's v2.1 has all three, Qālūn's 53:62.
  - **52:37 for Ḥafṣ: the ṣād first, the small sīn below it** (the maintainer, 2026-12-26); the sīn second, with the small sīn above the ṣād. wafi
    364 and budur 306 give both, the sīn named first, and prefer neither; v3.0, the printed Madinah muṣḥaf (p. 525; its note, Aljam3 16593 p. 609:
    the ṣād is the better known) and ʿĀṣim's coloured print (p. 525) have the ṣād.
  - The text of 2021 of Ḥafṣ (`hafsData_v18.json`) is still used for what v3.0 does not have: the pages and lines, the names of the
    sūrahs, the juzʾ and the plain text for the search.
- **Each book names ruwāt its own way**: read its terms page before reading it (wafi 23, idah 40-43, budur 11,
  faraid 25-27).
- **Verse counts:** al-Qāḍī's نفائس البيان (`faraid`) is the main source, al-Dānī's al-Bayān (`bayan`) the second
  witness; مرشد الخلان (`murshid`) is there for a third, and no count cites it yet. Where faraid and bayan disagree the table keeps faraid, both pages
  in the cite.
- **Rukūʿāt:** a private scan of a 13-line Indo-Pak muṣḥaf (`sources/indopak13/`); its rukūʿāt are the Waterval
  edition's (ruled 2026-12-03; the scan itself names no publisher, `not_established` in `data/layout/ruku_indopak13.json`).

## Data model

- **Farsh / uṣūl / taḥrīr:** farsh per place (`data/farsh_books`, `data/farsh_text`), uṣūl per category
  (`data/statements/`), taḥrīr as allowed tuples (`data/relations/`), wujūh tied to one place
  (`data/statements/place_wujuh.yaml`).
- **Text plus a feature** (decided 2026-12-01): every farsh group has letters; a reading the letters can't show
  carries `feature: {name, at, of, into}` on one letter, `name` from a closed set: `ishmam`, `ikhtilas`, `imala`, `taqlil`. Tas-hīl is
  not a feature (U+06EC on the seat). A group whose text is not yet the whole reading says so in `wanted`.
  `mushaf_core/farsh_features.py`.
- **The rasm is kept** (ruled 2026-12-04, on 2:148:4 مولاها for Ibn ʿĀmir): a farsh text keeps the letters of Ḥafṣ's
  word; a reading that changes only a vowel, a madd or a hamzah is written with the small marks the printed muṣḥafs
  use (a dagger alif on the dotless yāʾ مُوَلَّىٰهَا, as Ibn ʿĀmir's print p. 23 and KFGQPC's texts write such words;
  a dagger alif, a small yāʾ, a small zero, the hamzah on the line or the word's own seat). A full letter Ḥafṣ's word
  lacks (or a letter dropped) only where the rāwī's muṣḥaf differs, each slot listed with its page or print in `RASM`
  (`checks/farsh_rasm.py`); a slot not yet settled says so there and is in STATUS.md. `python3 -m checks.farsh_written`
  holds the texts to it. The hamzah-seat cases (رؤف, هزؤا, جبرءيل, ننسئها, أئنكم, أرأيتم) were confirmed on a print
  sheet on 2026-12-04.
- **The Uthmani rasm decides the letters; a print is evidence for it** (ruled 2026-12-17, on 17:93:19): where a
  rāwī's word has letters Ḥafṣ's lacks, or lacks one of his, it is written as the Uthmani rasm of the rāwī's regional
  muṣḥaf, as the rasm books report it (al-Dānī's al-Muqniʿ, Abū Dāwūd's Mukhtaṣar al-Tabyīn). The coloured printed
  muṣḥafs (`books/*-ED-6.pdf`) are evidence for that rasm and are set aside where they depart from it, so this
  narrows "the rasm's open slots take the rāwī's own print's spelling" (2026-12-05) to slots the rasm books leave
  open. A `RASM` entry cites the rasm book, or says what the books leave open ("the rasm letters", below). First case: qāla at 17:93:19 for Ibn Kathīr and Ibn ʿĀmir, with an alif in the muṣḥafs of Makkah and
  al-Shām and without one in the others (al-Muqniʿ, ed. Qamḥāwī p. 108), as their prints write it (p. 291).
- **Hishām's Ibrāhīm with the alif is spelled as his print spells it** (approved 2026-12-17; the reading wafi 210): at
  the 18 places outside al-Baqarah, where Ḥafṣ's rasm has a yāʾ, his print has none (pp. 98, 104, 150, 205, 260, 281,
  308, 309, 400, 484, 521, 527, 541, 549), so all 18 are listed in `RASM`. The print stretches the joint after the hāʾ
  under a dagger alif; the text writes a tatweel under the dagger alif, as his 15 places in al-Baqarah are written.
  The rasm books (the ruling above): al-Nashr (ed. al-Tijāriyyah 2/221) gives these places as written without the yāʾ
  in the Shāmī muṣḥafs, as Ibn al-Jazarī saw them; Ibn Ghāzī's sharḥ of al-Jazariyyah (p. 235) has the muṣḥafs agree
  on the yāʾ outside al-Baqarah, and al-Muqniʿ and Abū Dāwūd name the Shāmī muṣḥafs for al-Baqarah only. Ruled
  2026-12-17 to follow al-Nashr: no yāʾ at all 33 places.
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
  doubling for Ibn Kathīr's two, Shuʿbah, Hishām and Ibn Dhakwān, who read the verb before with a rafʿ (wafi 330; Ibn
  Kathīr's and ʿĀṣim's prints, p. 360); 20:39:20-21 merge for Abū Jaʿfar's two, who read the verb with a jazm (idah
  309 and its note 4; his print, p. 314).
- **65:4:1 on the ibdāl is read with iẓhār only, plain, the yāʾ wajh first** (ruled 2026-12-18), for al-Bazzī, al-Dūrī
  and al-Sūsī: the yāʾ put for the hamzah is not merged into the yāʾ of the next word, no sakt is written between
  them, and the ibdāl stays before the tas-hīl for all three, as the engine and KFGQPC have it. Iẓhār only by the
  ṭuruq of the Ḥirz: budur 322, ghayth-1 287, dabba 167; wafi 58 (iẓhār for al-Sūsī by the Nāẓim, both called read).
  Not followed: the idghām as a second wajh and the sakt with the iẓhār (dabba 164, rawd 566; Ibn Kathīr's and Abū
  ʿAmr's prints, p. 558), and the tas-hīl first for al-Sūsī (his print). The order of the two wujūh is named by no
  page read (wafi 342 lists the ibdāl first; wafi 58, budur 253, ghayth-1 226 the tas-hīl). In the engine the iẓhār is
  `find_mithlayn`'s exclusion of a listed hamzah's word; the statement `idgham_kabir@65:4:1` (al-Sūsī, wafi 58)
  records the page and finds no site. al-Nashr was not read.
- **Farsh, not uṣūl** (2026-12-02): the repeated-istifhām pairs (idah 94) and the naql of واسأل / فاسأل.
- **A place-fixed wajh is its own choice** `cat@slot` (2026-12-03): its wujūh do not reach the rest of the span
  (`engine/src/statements.rs`).
- **Verse counts for the whole Qurʾān** (2026-12-02): `data/counts.yaml` (where the seven counts differ, each place a
  spine slot), loader `mushaf_core/counts.py`, check `python3 -m checks.counts`.
- **Ruʾūs al-āy by count** (2026-12-02): Warsh by the Madanī akhīr, al-Dūrī and al-Sūsī by the Baṣrī (budur 203:
  the more preferred view, on which the practice rests), each with the Madanī awwal as a second wajh where it adds one (its own choice `cat@slot`);
  everyone else by the Kūfī (the `count` statement, `data/statements/`).
- **Āyah numbering per rāwī** (ruled 2026-12-03): the eight riwāyāt KFGQPC prints follow its numbering: Ḥafṣ and
  Shuʿbah Kūfī, Warsh and Qālūn Madanī akhīr, al-Bazzī and Qunbul Makkī, al-Dūrī and al-Sūsī Madanī awwal. At the
  khulf places the page follows the print (ruled 2026-12-03): Makkī an end after 73:15:11 and 78:40:4, none
  after 91:14:2; Madanī awwal an end after 3:92:7, none after 3:97:5, and for al-Sūsī alone an end after 67:9:5 (his v3.0,
  2026-12-26). **The other twelve take their own city's count** (the maintainer, 2026-12-26): Ibn ʿĀmir's two the Dimashqī, 6,226 (faraid
  26, murshid 28, bayan 69-70); Yaʿqūb's two the Baṣrī (bayan 69), with 38:84:4 a verse end, since faraid 55 and murshid 146 say he
  counts it, so 6,205 (al-Dānī, bayan 69 and 214, names Ayyūb and not him: Yaʿqūb with ʿĀṣim al-Jaḥdarī, who on the sounder report leaves it; the total 6,204, bayan 80); Abū Jaʿfar's two the first Madanī (Nāfiʿ has it from him, bayan 67; his print names it for his reading, p. 615), with his own
  side at the six places he and Shaybah differ on (faraid 33 fn. 1, murshid 64 fn. 1), so 6,214; Ḥamzah's, al-Kisāʾī's and Khalaf's the Kūfī (faraid
  26-27, bayan 69, 71, 80). The last Madanī is handed down from Abū Jaʿfar too (bayan 67-68, 79) and was not taken. Their coloured
  prints number by the Kūfī and mark the other count. Only the numbers move, no reading. `render/numbering.py`, `data/layout/numbering.yaml`.
- **No joining rule crosses two sūrahs** (2026-12-02): idghām kabīr, naql and two hamzahs across words stop at a
  sūrah's end (wafi 45, 47); a ṣilah before it stays. `Ctx::sura_end` in the engine. A reader can choose otherwise
  ("Between two sūrahs, as an option").
- **Storage conventions:** the standalone sign of tas-hīl is stored as tatweel + U+06EC and drawn, as every sign of tas-hīl, as the
  diamond of "Three signs" (Rendering; `web/src/layout/word.ts` `DOT`); the entries below that say "dot" mean it. The tanwīn's vowel
  before a hamzat waṣl opening with ḍamm (4:49:14) is a feature of the reading (`iltiqa_sakinayn_tanwin`), the text unchanged; its
  sign is under Rendering.
- **The eased hamzah on a yāʾ seat is drawn as KFGQPC draws it** (2026-12-15): a bare seat with the dot under it
  (أئنكم, أئمة), as KFGQPC's Ibn Kathīr and Abū ʿAmr and the printed muṣḥafs (Warsh print p609); one form for every
  rāwī, though KFGQPC's Warsh and Qālūn keep the yāʾ's two dots beside it. Drawing only (`web/src/shape.ts` `easedYa`); the text stays ي + U+06EC. On a wāw seat (3:15) the dot is
  over the wāw, as KFGQPC's al-Bazzī and al-Dūrī and the prints (p51).
- **The hamzah below its kashida** (2026-12-30): a hamzah with a kasrah stands above its kashida, but below it (U+0655) where
  the kashida has the small yāʾ too, which takes the place above: Nāfiʿ's النبيئين, 13 places, as Qālūn's and Warsh's prints
  draw it (2:61, p. 9 of each). The same prints have it above in خاسئين (2:65, p. 10), أفئدتهم (6:110, p. 141), الخاطئين (12:29,
  p. 238) and متكئين (18:31, p. 297), where KFGQPC's texts of the two write it below: 24 words of each, in
  `data/kfgqpc_explained.yaml` (`kfgqpc_hamzah_below_kashida`). The letters and the reading are the same. usul-model §5.6.
- **Stop forms keep the rasm** (the maintainer, 2026-12-16; Ḥamzah print pp. 49, 72, 218, 303): a stop form of Ḥamzah
  or Hishām that changes a hamzah keeps the word's rasm letters. Into its seat's own letter: the plain letter
  (ٱلۡمُومِنِينَ). Into another letter: the seat bare (a yāʾ seat dotless, ى) with the small letter over it, wāw
  U+08F3, yāʾ U+06E7, alif U+0670 (10:79:3, 2:283:16). No seat: a small letter in its place (U+0670 at 18:96:16; ۥ ۦ
  with their vowel); where nothing is left to write (ٱلسَّمَآ) as before. Tas-hīl: the seat with the dot (ي۬ 3:167:20,
  و۬ 5:18:7); on an alif U+06EC, U+065C below it for a kasr hamzah (10:83:12), in stop forms only; no seat, the dot on
  a kashida as before. Where naql, idghām or ḥadhf drops a wāw or yāʾ seat, the seat stays with the round zero,
  written and not read: the print keeps the seat in its text with the naql sign over it (هزؤا 2:67, p. 10; موئلا
  18:58, p. 300, whose margin writes the idghām form without it). So too a final hamzah made an alif after an alif (the
  maintainer, 2026-12-24; ٱلۡعُلَمَٰٓوْاْ 35:28, تِلۡقَآيْ 10:15; 25 places, Ḥamzah's two and Hishām): the two are read as one alif
  with its length (muradi 94, 221), so the maddah on the alif before says it all. Until then the seat had a small alif, after the
  print's sign for the ibdāl over the hamzah it keeps in its text (pp. 111-112, 437). After a fatḥah (يَعۡبَوٰاْ) the small alif
  stays: it is the only one. The one rasm change left is the alif after a fatḥ tanwīn (muradi 204-205). A
  tas-hīl on a seat shows the dot only, as in waṣl (`write.rs`), so a rawm form there no longer shows its vowel, and
  the option `akhfash_tashil` on a yāʾ seat is written as the regular tas-hīl. `on_seat` in
  `engine/src/rules/waqf/derive.rs` (checked by `every_stop_form_keeps_the_rasm`); drawing `web/src/layout/seats.ts`
  `HAMZAH_PLACE` (each sign where the font sets the full hamzah, the maintainer 2026-12-16), `DOT_BELOW`.
- **The same rule in waṣl** (the maintainer, 2026-12-16): where our waṣl text replaces or adds a rasm letter for a
  changed hamzah, the written letter stays and the small wāw or yāʾ goes on it. Among the places are the groups
  `hamzatayn_kal_ibdal_on_alif` and `kfgqpc_open_rasm_lihab` of `data/kfgqpc_explained.yaml`. The writer is the stop
  forms' (`on_seat`), in `as_letter` (`engine/src/rules/hamz.rs`), for every rāwī and value of the two rules that
  wrote a letter: the second of two hamzahs across words made a wāw or yāʾ (on its alif: the alif with its vowel and
  U+08F3 / U+06E7 over it; on the line, ءَالِهَةٗ 21:99 and ءَايَةٗ 26:4: the own-base ۦ with its vowel), and a sākin
  hamzah with no seat made a madd letter (رؤيا: ۥ; on a kashida, يستأذن, يستأخر, استأجر, مستأنسين for Warsh, al-Sūsī
  and Abū Jaʿfar, a small alif on the kashida, and Abū Jaʿfar's تؤوي 33:51, 70:13 a high wāw on it). The prints write
  them so (Ibn Kathīr p3, p330; Abū ʿAmr p236; Warsh p194; Abū Jaʿfar p569). لأهب 19:19 is typed so too (2026-12-12).
  The small letter over a seat is no madd letter (`madd_letter` in `sound.rs`).
- **Abū Jaʿfar's رؤيا is merged** (accepted 2026-12-17): the hamzah made a wāw, the wāw a yāʾ, merged into the yāʾ
  after it, in all seven places (12:5, 12:43 twice, 12:100, 17:60, 37:105, 48:27), in waṣl and at a stop, both ruwāt:
  idah 104, budur 160, 187; his print p236, 240, 247, 288, 450, 514. `ibdal_idgham` of `ibdal_sakin_ayn`.
- **An eased hamzah gets no letter the rasm lacks** (ruled 2026-12-16): the second hamzah of أءذا, أءنا, أءله, أءنزل and the
  like is written as a standing dot (tatweel + U+06EC, no vowel), not on an added yāʾ or wāw, as KFGQPC and the prints
  have it (al-Makkī p160, p249, p382; Nāfiʿ p453, p529); 32 places. A yāʾ or wāw of the rasm stays the seat (6:19,
  3:15), and a maftūḥah stays on an alif (Abū Jaʿfar's 36:19, his print p441). `eased` in `engine/src/rules/hamz.rs`. The
  farsh text of أؤشهدوا 43:19:8 the same (p490).
- **The alif between two hamzahs at 43:19, 46:20, 68:14** (2026-12-16): Abū Jaʿfar has it at all three, with tas-hīl
  (idah 88, 91; budur 289, 295; his print p490, p504, p564); Hishām at 46:20 with tas-hīl then with taḥqīq (wafi 85;
  budur 295; his print p504), at 68:14 with tas-hīl (wafi 86; his print p564).
- **The word before a stop by naql is written with the vowel** (the maintainer, 2027-01-01). Where Khalaf or Khallād stop by
  the naql on a word that opens with a hamzah, the word before is written as the text of Warsh writes his naql: the vowel on
  a sākin consonant or a līn letter, a tanwīn left as it is (about 1,128 of some 2,209 such stops each). His text is the
  measure wherever he has the same naql, at 2,195 of the 2,209 (held on every stop by `engine/tests/stops.rs`); there is none
  onto the mīm of the plural (the maintainer, the same day; wafi 105; budur 67). At 14 places his text is no measure, since he reads
  the word before or the hamzah otherwise (2:259:61, 3:75:8, 3:75:16, 9:109:1, 9:109:11, 20:77:5, 23:114:1, 26:52:4, 27:28:4,
  34:23:6, 36:35:5, 40:26:13, 69:19:9, 72:20:1; budur 54, 66, 140, 205, 220, 231, 235, 260, 266, 279, 326, 330): they are
  written by the same rule, with the vowel of Ḥamzah's own hamzah (the maintainer, the same day, shown each of them drawn); 29:1:1 is written as his text has it, unchanged
  (budur 244; wafi 81, 104). The books give the
  reading, not the writing (wafi 104-106; budur 21, 67; muradi 72); Ḥamzah's print leaves the word before as it is and keeps
  the hamzah, in red (pp. 16, 615).
- **A hamzah before a read alif is medial at the stop** (the maintainer, 2026-12-16; budur 150, 188, 232; wafi
  114, 116; for رَءَا the Ḥamzah and Ibn ʿĀmir prints p137): in رَءَا، تَرَٰٓءَا، تَبَوَّءَا، وَنَـَٔا the alif after the hamzah
  is read, so the hamzah is not final: Hishām keeps its taḥqīq, Ḥamzah's two ruwāt ease it (26:61: with madd and qaṣr,
  budur 232). Al-Murādī gives rasm branches for these words as well (an ibdāl alif for رأى and نأى, Hishām's ibdāl at
  تراءى: muradi 109, 213-220) and himself prefers the qiyās (210); al-Budūr and the prints have the tas-hīl only, so they
  are not built. A small alif left where the hamzah stood on the line takes no kashida (ٱٰتُونِي 18:96,
  فَٱدَّٰرَٰٰتُمۡ 2:72); one written on a kashida keeps it.
- **Conventions of the data** (2026-11-25): general rules and words elsewhere are rows; references and "leaving a
  rule" take the rule's category (mafṣūl khāṣ = `sakt_al`, mafṣūl ʿām = `sakt_mafsul`); at a stop on fatḥ tanwīn the
  stop is on the alif.
- **Stop forms keep their hand-written names** (the maintainer, 2026-12-26): the packs, saved choices and the record hold them, and a way left
  unnamed has its reason beside it. A name made of the form's parts (planned 2026-12-12) is not built.
- **Zāʾid letters come from a table, not from a guess** (the maintainer, 2026-12-12): `data/statements/zaid_letters.yaml` lists
  every word form with a candidate letter before a hamzah and how many of its letters are zāʾid (wafi 115), each correction with
  its page; the validator fails on one that is not listed (`zaid_count` in `rules/waqf.rs`, `validate.zaid_problems`). Stripping
  و ف ب ل ك س is wrong for root letters (the بئس, سأل, فئة kind: muradi 74, 144; wafi 122-123), and the كأن family is by
  muradi 152-156.

## Process rules

- **Every fact cites a page.** Never write Qurʾānic text or qirāʾāt facts from memory. Check the data (dropped
  rows, colour-only marks, labels against text, footnotes) before calling something taḥrīr, an omission or a
  khulf.
- **No book text in the public repo.** The site publishes cites as book and page only (`web/src/publish.ts`
  `assertPublic` fails a publish on prose, the maintainers' names or a date). What counts as book text (decided
  2026-12-22, provisional): a **quote** is a run of five or more consecutive Arabic words standing in a book's text
  (`books/*.txt`, marks and letter forms normalised) that is not Qurʾānic, and a shorter phrase of three or four words
  set in quotation marks as a book's words. Allowed: Qurʾānic words and lists of them, book titles
  (`tools/books.tsv`), readers' names (`data/readers.yaml`), the terms of `data/labels.yaml`, and a farsh option's
  `reading` in `data/farsh_books` and `data/farsh_text` (the `from` lines and notes of the last): the standard terms
  for the reading, at most 14 words (`docs/data.md`). Those phrases stay
  (the maintainer, 2026-12-26). Everything else says "page N" and, where the sentence needs it, a short English paraphrase. `python3 -m
  checks.book_quotes` keeps it so (`docs/checks.md` §2); its allowlist (`checks/book_quotes_allow.yaml`) gives a
  reason per entry.
- **The two poems** (decided 2026-12-23): the text of al-Shāṭibiyyah (1,173 verses) and the Durrah (241) is the one
  book text the repository holds and the site shows: `data/matn/`, from al-Zuʿbī's editions, without his letters,
  brackets or notes. A ruling shows its **shāhid**, the verse that gives it, with the poem and its number, in place of
  a page of a commentary.
  - The page stays in the data as the proof of a reading, and is shown only where no verse gives the ruling (a taḥrīr of the
    later books, a reading neither poem speaks of; `none` in `data/shawahid/usul.yaml` says which).
  - Where the Durrah is silent of Abū Jaʿfar, Yaʿqūb or Khalaf he reads as his aṣl (idah 43): al-Shāṭibiyyah's verse for the aṣl is
    shown, and labelled: "Agrees with Nāfiʿ: al-Shāṭibiyyah 359". Khalaf is held to his own narration from Ḥamzah, not Khallād's.
  - The link from a ruling to its verse is `data/shawahid/`; schema and checks: [data.md](data.md#shawahid).
- **A finding not yet fixed** (2026-12-14): a test that states it is an expected failure.
- **An engine change meant to change no reading** is proven identical to the base: the record (`./mushaf record
  check`), and for the built files two builds compared byte for byte.
- **Settled by the pages:** the books agree, or al-Budūr confirms them. **Put for a ruling, with the pages:** they
  disagree in a way that "al-Wāfī wins a disagreement" and "al-Īḍāḥ is final" (Sources) do not settle, or only one states the
  place and KFGQPC can't confirm it. Reviewed data stands until a ruling is made.
- **Show by eye:** anything judged by eye is shown as the PDF crop beside the output.
- **Review:** work is done in milestone-sized pieces and reviewed before it is committed.
- **The farsh is authored** (2026-12-23): `data/farsh_books/SSS.yaml` (what the books state) and
  `data/farsh_text/SSS.yaml` (the word as each group reads it) are edited by hand or in the farsh editor, citing the
  page. Nothing rebuilds them. `python3 tools/check.py` shows what an edit changes.
- **The farsh editor** (decided 2026-12-06; the requirement: no hand-editing of YAML, a form interface): a local page,
  `tools/editor.py`, writes the farsh files from forms beside the book page and checks each edit as it is typed. The
  YAML files stay the record, so a tool that edits the files works on the same ones and either can continue the other's
  work. The editor complements corrections made that way and does not replace them (decided 2026-12-07): a fault the
  pages settle is fixed in the files, citing the page, and reported.
- **The repo for a human engineer** (decided 2026-12-05): a `pyproject.toml` and the repo's own `.venv`; CI on every
  push that changes more than documents (`.github/workflows/ci.yml`); commit subjects of 72 characters at most, details in the body; `data/statements/`
  is the edited source; dead code is deleted, not archived; tests are named for the behaviour; `render/` uses only the
  engine's public methods.
- **Provisional, the page ledgers as a net** (2026-12-22; to be reviewed): every ruling read off idah 38-395 and wafi
  40-382 has its state in `data/ledger/` (no book text). `python3 -m checks.ledger` tests each against the engine as
  it is now. A ruling that held and no longer does fails; losing it on purpose is for the maintainer to accept.
  `--unbuilt` lists the rulings not built, by page.

## Reading rulings

Uṣūl rulings (2026-12-01):

- `data/statements/ya_idafa.yaml` rows are read from the page (wafi 185-192, idah 161-169); `as_hafs` is not a wajh.
- `ha_mim_jam` case 0 is two cases: Ḥamzah's ḍamm in عليهم إليهم لديهم (wafi 51); Yaʿqūb's ḍamm of the hāʾ of a
  plural, feminine-plural or dual pronoun after a sākin yāʾ (idah 54-55).
- Iltiqāʾ al-sākinayn is its own category (`data/statements/iltiqa_sakinayn.yaml`, wafi 213-216, idah 206).
- al-Sūsī's mutaqāribayn across two words are read from `data/statements/kabir_letters.yaml` key `mutaqaribayn`
  (wafi 59-65); the ṣilah of a mudgham hāʾ is dropped and the idghām stands (wafi 53, 68).
- al-Sūsī's idghām kabīr: at 19:27 جئتِ شيئا idghām first, iẓhār the other wajh (budur 200); a tāʾ marbūṭah before a
  tāʾ is two like letters (budur's ten places); the hamzah is never in the idghām kabīr.
- Ruways: idghām kabīr at the places al-Īḍāḥ lists alone: four without khulf (20:33, 20:34, 20:35, 23:101), the rest with it
  (2:20, 2:79, 2:176, eight in al-Naḥl, 27:37, four in al-Najm), the idghām first (idah 63-64, budur 26; 2:20:17 since 2026-12-23).
- Ibn Dhakwān's زَادَ: imālah alone at 2:10 (a place entry); everywhere else fatḥ, then imālah (wafi 151).

Places:

- **نعما** 2:271:4, 4:58:18 (2026-12-01; wafi 227): ikhtilās first for Qālūn, al-Dūrī, al-Sūsī, Shuʿbah; iskān the
  other. al-Dūrī's بارئكم / يأمركم / ينصركم stay iskān first (wafi 202-203).
- **أرنا / أرني for al-Dūrī** (2026-12-15; 2:128:10, 2:260:5, 4:153:17, 7:143:9, 41:29:5): ikhtilās alone, no khulf
  (wafi 211; budur 40; Abū ʿAmr's print, margin; KFGQPC).
- **Warsh's two hamzahs with kasrah in two words** (2026-12-15; wafi 93-94), in al-Wāfī's order, tas-hīl first:
  2:31:12 tas-hīl, ibdāl, the yāʾ with kasrah; 24:33:32 tas-hīl, ibdāl with madd and with qaṣr, the yāʾ with kasrah;
  33:50 and 33:32 (there Qunbul too) tas-hīl, ibdāl with madd and with qaṣr. His print has the yāʾ as its main text
  at the first two (p6, p354); the default stays al-Wāfī's first.
- **التوراة for Qālūn** (2026-12-02): fatḥ first, taqlīl the option (wafi 230's order; budur 60 has the other).
  `data/statements/imala.yaml` (Qālūn: fatḥ, taqlīl).
- **فبشر عباد 39:17 for al-Sūsī**: ḥadhf in both states, alone (the maintainer, 2026-12-26): the open yāʾ in waṣl is outside al-Shāṭibī's ṭarīq
  (wafi 197; budur 275).
- **A way outside al-Shāṭibī's ṭarīq is not offered** (the maintainer, 2026-12-26), at these places: Qālūn's yāʾ at 40:15:16 and 40:32:6 (wafi 196; budur
  278-279), Qunbul's at 12:12:4 (wafi 197; budur 161), al-Sūsī's at 39:17:12 (above) and his imālah of the rāʾ of raʾā (wafi 260), al-Dūrī ʿan
  al-Kisāʾī's imālah at 5:31 (wafi 154), Ibn Kathīr's idghām at 2:284 (wafi 137; budur 60). And, on 2026-12-27: Hishām's qaṣr at 20:75:2 (wafi 70; budur
  205), iskān at 39:7:13 (budur 274), dropped yāʾ at 7:195:24 (wafi 195; budur 127) and ḍamm of the tāʾ at 12:23:11 (budur 161, though wafi 295 gives
  both); Ibn Dhakwān's kasr without ishbāʿ at 6:90:6 (wafi 262; budur 106) and his ḍamm of the tāʾ at 30:19:14 (budur 248); in raʾā before a sākin the
  imālah of the hamzah for Shuʿbah and every imālah for al-Sūsī (wafi 261; budur 107, 182); at 28:78:6 al-Bazzī's fatḥ and Qunbul's iskān (budur
  243). Ibn ʿĀmir's coloured print still has three of these: the iskān of 39:7, first (p. 459), the ḍamm of 12:23 (p. 238) and that of 30:19 (p. 406),
  second. They may come back with the kubrā. Two more were taken off the same day,
  where the pages refuse the way: Ibn Dhakwān's idghām at 22:36:16 (wafi 132, budur 215, ghayth-1 192, dabba 232; his print, p. 336, has no
  second way) and Warsh's stop with ibdāl on أرأيت ("Single words"). **Ruways keeps his waṣl at 10:71:20** ("The open readings" (c)):
  it is the Durrah's own verse.
- **Two combinations of one verse** (the maintainer, 2026-12-27). Warsh at 2:233: the lām of 2:233:36 is tied to the badal of 2:233:55 as budur 50
  counts them, five ways: tarqīq with the three lengths, taghlīẓ with tawassuṭ and ṭūl. So with his default, the qaṣr, the tarqīq is read, though wafi 172 (which
  does not name the badal), budur 50 and verse 361 of the Shāṭibiyyah all prefer the taghlīẓ. Qālūn's التوراة with a munfaṣil and the mīm of the plural (3:93, 5:46, 5:66, 5:68, 5:110, 7:157,
  48:29, 61:6): all eight ways stay, though budur 63, 68, 93-95 and al-Ḍabbāʿ (ghayth-2 41) have five of them and bar the default (fatḥ, qaṣr, sukūn);
  ghayth-1 70 lists the eight, and KFGQPC prints the default at 3:93.
- **آتيك 27:39-40 and ضعافا 4:9** (2026-12-02): al-Budūr is right, and al-Wāfī agrees when read with care (wafi
  153-154, budur 76, 237). Khalaf ʿan Ḥamzah imālah; Khallād fatḥ and imālah, fatḥ first (a judgement call: no page
  orders them); Khalaf al-ʿĀshir imālah at آتيك, fatḥ at ضعافا (idah 140).
- **Abū Jaʿfar at الٓمٓ ٱللَّهُ 3:1-2** (2026-12-02; budur 58): the mīm with ishbāʿ only, ٱللَّهُ with its hamzah in
  waṣl, written أَللَّهُ (the spelling a judgement call).
- **79:37 من طغى for Abū ʿAmr** (2026-12-02): taqlīl first, fatḥ second (budur 337).
- **ءأمنتم 67:16 for Yaʿqūb** (2026-12-02): Rawḥ taḥqīq of the second hamzah, Ruways tas-hīl (idah 86-87).
- Settled from al-Budūr (2026-12-02; data follows the books): 8:11 وينزل Yaʿqūb takhfīf (budur 129); 9:107 والذين
  Abū Jaʿfar without the wāw (budur 139); رءوف 2:143, 2:207, 9:117, 9:128 Yaʿqūb qaṣr (budur 42).
- 10:94 فسأل: Khalaf al-ʿĀshir's naql in the imperative of السؤال after wāw or fāʾ is a general farsh rule (idah
  120-121; budur 151).
- 15:49:3 أنّي (approved 2026-12-03): fatḥ for Qālūn, Warsh, al-Bazzī, Qunbul, al-Dūrī, al-Sūsī, Ibn Wardān, Ibn
  Jammāz (wafi 185-187, idah 161-168).
- **The yāʾ of tanbīh (and the hāʾ of tanbīh) is munfaṣil only** (ruled 2026-12-04; wafi 73 «يا أيها» its example of
  the munfaṣil; budur 28, 65): يَٰٓأَيُّهَا، يَٰٓأَبَتِ، هَٰٓأَنتُمۡ carry no muttaṣil; هَٰٓؤُلَآءِ keeps the muttaṣil
  of its last alif.
- **Abū Jaʿfar's sakt on the openings** (approved 2026-12-04; idah 188, budur 16 and each opening's place): every one
  of the twenty-nine openings and عسق, a single letter too, the small sīn on every letter, the last included, drawn
  over the letter and its maddah (the Abū Jaʿfar print).

- **Rulings of 2026-12-05**:
  - Order of wujūh: Ibn Dhakwān's ولنجزين 16:96 nūn first (budur 182; wafi 306 names the yāʾ first); Khallād's ضعافا
    4:9 and آتيك 27:39-40 fatḥ first; Ibn Wardān's سقاة / عمرة 9:19 first (idah 269, budur 134; his print's order is
    the reverse); Warsh's أرأيتم tashīl first (wafi 257; his print's line has the ibdāl).
  - Abū Jaʿfar's kept hamzah of the Name at 3:2 stays written with a hamzah on the alif (his print has the waṣl sign).
  - Rawm / ishmām in the pronoun hāʾ: the first madhhab is the default, the second the option (wafi 179).
  - Khallād stopping on an al- word with no sakt and no stop form chosen: the app takes naql by itself, it does not
    refuse (wafi 106, budur 24-25). The stop on شيء stays outside that constraint.
  - Ḥafṣ's four sakt places are farsh (wafi 310, budur 190): farsh rows for the other nineteen, no uṣūl rule.
  - 4:34 حفظ الله: Yaʿqūb and Khalaf al-ʿĀshir read rafʿ (budur 79).
  - The rasm's open slots take the rāwī's own print's spelling (narrowed 2026-12-17 to the slots the rasm books leave
    open): سراط for Qunbul and Ruways as a ṣād with a small sīn; Ibn Dhakwān's عاقدتم 5:89 with a dagger alif;
    حيي 8:42 with the small yāʾ.
  - The rasm's marks (ruled 2026-12-05, on 9:19 and 10:16): a wajh is written on the ʿUthmānī rasm, never respelt in
    full letters. A letter of the rasm the wajh does not read at all carries the round zero (the circle sukūn); an
    alif the wajh reads that the rasm does not have is a dagger alif. So Ibn Wardān's سقاة / عمرة 9:19 sit on the
    rasm's letters, and Qunbul's ولأدراكم 10:16 has the round zero on its alif. The data's code point for the round
    zero is U+0652, as KFGQPC writes it; the font's is U+06DF, and `web/src/shape.ts` maps the one to the other.
  - Madd signs: ṣilat al-mīm before a hamzah takes the munfaṣil's length for every rāwī who reads it; līn before a
    hamzah is not drawn, except Warsh's at tawassuṭ or ṭūl.
- **10:89:7, Ibn Dhakwān** (ruled 2026-12-07): with the light nūn (wafi 288) the alif is madd aṣlī, qaṣr, no madd
  sign; with the shaddah it is madd lāzim kalimī muthaqqal, ṭūl. His text lost its madd sign there.
- **Rulings made on precedents** (2026-12-07; kept by the maintainer, 2026-12-26):
  - The verse's code over the prose where al-Budūr confirms it: Ibn Kathīr with the yāʾ at 22:47:14 (wafi 325's verse,
    budur 216, his print p. 338; the prose names two readers only); Abū ʿAmr with the khafḍ at 51:46:1 (wafi 363's
    verse, budur 304).
  - Khalaf al-ʿĀshir reads as al-Īḍāḥ names him at 19:7 (idah 224), 19:69 and 19:72 (305), 20:10 (77) and 20:13 (309), and where
    the Durrah does not name him as his aṣl, Ḥamzah (idah 40): 19:60 and 40:40 (235-236), 20:80 (195). al-Budūr agrees.
  - Where Ḥafṣ has a khulf across two options, only his first wajh in the book's order is the base text (30:54; 52:37 is ruled
    on apart, above); a later wajh is base only if all its readers read the first too (12:11).
- **The idkhāl of Qālūn and Abū ʿAmr in أأعجمي 41:44** (approved 2026-12-07; wafi 89, budur 284): settled under the
  precedent «al-Budūr confirms the books».
- **The rasm letter of a medial hamzah after an alif is an option, off by default** (ruled 2026-12-08): in the waqf of
  Ḥamzah, a medial hamzah after an alif written on a wāw or yāʾ read as that letter (muradi 206, 208, 225) goes behind
  `rasm_letter` in `engine/src/rules/waqf/derive.rs`, with the same letter after a vowel (al-Jaʿbarī's rule, muradi 125). wafi 119
  follows the rasm only in transmitted words and names words of this class as not read so; the transmitted ones it
  lists (wafi 119-120) are final hamzahs, which keep their rasm forms by default.
- **A taḥrīr binds per whole reading, not per span** (decided 2026-12-08, [usul-model.md
  §10](usul-model.md#10-decisions)): a selection is valid or not as a whole, even on a page
  where only one side of it occurs. How the app shows one that is not: "dimmed, not refused" (Rendering). `scope="reading"` is the default of the validity function
  (`engine/src/relations.rs`).
- **Qālūn's ṣilah of the mīm is one choice** (ruled 2026-12-09): he reads the ṣilah before a hamzat al-qaṭʿ and before
  any other mutaḥarrik, or neither (wafi 51 gives him the choice in every mīm al-jamʿ before a mutaḥarrik, hamzah or
  not; the split of wafi 52 matters for Warsh alone). The equality row `tie:qalun_silah_mim` of
  `data/relations/equalities.yaml` holds it. Qālūn is offered `silah_mim` alone and `silah_mim_hamza` follows it; his
  default (sukūn, the first of both keys' wujūh) is unchanged. Warsh keeps the two keys.
- **The way between two sūrahs is an option** (ruled 2026-12-09), asked over the sakt on a sūrah's last word before a
  sūrah opening with a hamzah (93:11:4 into 94:1:1). The example given, Ḥamzah: the two sūrahs read as two sittings
  (no connection), or pure waṣl with no basmalah. The pages: Qālūn, al-Kisāʾī, ʿĀṣim and Ibn Kathīr read the basmalah
  between two sūrahs, Ḥamzah joins them without it (wafi 45-46); Ibn ʿĀmir, Warsh and Abū ʿAmr have waṣl or sakt
  without it, by the shuyūkh's choice and not by a naṣṣ, with a khilāf in the basmalah (wafi 46), the sakt preferred,
  and the basmalah chosen by some before four sūrahs (wafi 47); Khalaf's sakt on 93:11:4 belongs to that waṣl alone
  (wafi 46). «No connection» is the default for all twenty ruwāt (ruled 2026-12-10). The ways are built: "Between two
  sūrahs, as an option", below.
- **Badal after a hamzah with a wāw or a yāʾ** (ruled 2026-12-09, from Warsh's 20:48:3). The rule covers the three
  madd letters, after a hamzah kept or changed, a naql included (wafi 75-76); The statement is
  `data/statements/badal.yaml`, the detector `waw_ya_badal` in `engine/src/rules/madd.rs`, with the exceptions of wafi
  76 (the two listed words, and a hamzah after a sākin ṣaḥīḥ in its word). إسرائيل keeps Warsh's qaṣr by its listed
  row. A hamzah kept after a sākin ṣaḥīḥ in its word gives no site (7:18:4, 37:24:3, مسئولا).
- **39:56:4, Abū Jaʿfar's added yāʾ is typed on the rasm** (ruled 2026-12-10): the word's last letter is already the
  yāʾ's shape, so the yāʾ is that letter with its vowel after the dagger alif, as the non-Kūfīs' 12:19:8 is typed in
  `data/farsh_text`, and not a small high yāʾ (U+06E7) added beside it. The print of Abū Jaʿfar draws it so (page 464:
  the yāʾ with a fatḥah in the line; Ibn Wardān's other wajh, sukūn with the madd, in the margin; idah 353). Applied
  2026-12-27, both wujūh; it changed page 464 for Ibn Wardān and Ibn Jammāz.
- **43:58:2 is typed with the dot on the alif**, the hamzah's seat, and the small alif after it (the maintainer, 2026-12-26), so that the engine reads its
  tas-hīl (wafi 358), and Warsh's three badal lengths there (wafi 76). The drawing is unchanged, and as the print's (Qālūn, page 493;
  render.md).
- **A sūrah's last word read on into the next sūrah is read unjoined in the model** (2026-12-10; kept by the maintainer,
  2026-12-27). Where a passage runs over a sūrah's end (`stop=False`, as `checks.api` reads a sūrah), the imālah stratum
  does not drop the alif before the next sūrah's hamzat al-waṣl (20:135:11 keeps the ruʾūs' imālah of al-Dūrī, al-Sūsī
  and Warsh as at the sūrah's end; wafi 155: the alif drops only in waṣl), and the next sūrah's hamzah does not call
  Warsh's ṣilah of the mīm (47:38:29: only before a hamzat al-qaṭʿ and only in waṣl, wafi 52; between two sūrahs he
  has waṣl or the sakt, the sakt preferred, wafi 46-47). The ṣilah before a mutaḥarrik stays («No joining rule crosses
  two sūrahs», Data model). Read with the ṣilah and without its madd, 47:38:29 would be a form no wajh reads. KFGQPC's
  Warsh prints the waṣl there (`kfgqpc_sura_wasl`). No page of the Madinah layout changes: on pages 321 and 510 both words
  end the page and are read at their stop. In the 13-line layout 47:38:29 stands inside page 710, and there the page shows
  it with the ṣilah (four ruwāt).
- **The stop on a hamzah, Ḥamzah's two ruwāt and Hishām: eight rulings** (the maintainer, 2026-12-12). The rule behind
  them: where the books differ, both readings are offered and the takhfīf is the default, but as rulings 1, 3 and 4 have it.
  1. A sākin hamzah after a true zāʾid (the فأتوا, وأمر kind) and the sākin hamzah after hamzat al-waṣl when the word
     before ends in a vowel (18:96:16 and the five of wafi 123): the ibdāl alone (the maintainer, 2026-12-28; budur 24, 57, 104,
     119, 136, 190; Ḥamzah's print, pp. 4, 49, 303). The taḥqīq of wafi 123 and muradi 155, 159-160 is not offered: the
     editor of dabba 232 calls it shādhdh. 47 words.
  2. يومئذ and حينئذ: tas-hīl first, then taḥqīq (wafi 116, 122 with fn. 1; muradi 144-145; budur 72 tas-hīl only).
  3. A vowelled hamzah after a true zāʾid (the وإذ, بإذن, كأنهم kind; هؤلاء too): both, in the order of the Ḥamzah
     print's key (p. 615; the maintainer, 2026-12-16): taḥqīq first for Khalaf, takhfīf first for Khallād (and Hishām)
     (muradi 143-156; wafi 122-123; budur 45, 48, 72, 73). The order is the statement `waqf_zaid_order`
     (`data/statements/fixed.yaml`), not a rāwī in the rule; within each half the equal pairs of ruling 7 stay before
     the unequal ones. This holds for the letters of the table, ها and يا; after the article
     the taḥqīq stays first. The hamzah after that of istifhām (2:6:6 and its like) goes by this ruling too: the taḥqīq first for Khalaf, the tas-hīl first for
     Khallād, as the key of his print has it (p. 615; wafi 122-123 names both ways; the maintainer, 2026-12-26). Ruling 2 keeps the takhfīf first: the print gives one sign
     there (the tas-hīl circle alone, p. 72).
  4. A hamzah after a zāʾid yāʾ or wāw (النسيء, بريء, قروء, and medial, as خطيئته and بريئون): the idghām alone (the maintainer,
     2026-12-28; wafi 115, 125; budur 50, 101, 105, 145; Ḥamzah's print, pp. 193, 618). The naql, which muradi 100 reports from
     some and calls weak, is not offered. 24 words for Ḥamzah, 11 of them for Hishām too.
  5. The رؤيا kind: the ibdāl first, then the wāw merged into the yāʾ as a second stop form (wafi 117; muradi 118-119,
     186 put it outside the qaṣīd). The taḥqīq of رئيا for the meaning (muradi 119, 186) stays unbuilt. The second
     form has the label `idgham`.
  6. The rasm wāw of a final hamzah after an alif stays a default at 5:18:5 and 40:47:6, though wafi 119-120's list
     does not name the two words.
  7. Two eased hamzahs after alifs in one word: the equal lengths first, the unequal pairs offered after them (budur
     65 the equal ones; muradi 225 both). The relation row is kept, not enforced.
  8. Between two sūrahs for Ḥamzah (waṣl without basmalah: wafi 45-46; budur 14): the pages stay unjoined by default;
     the join is a choice the reader can turn on ("Between two sūrahs, as an option", below).
  A fifth way after an alif (the maintainer, 2026-12-25): the ibdāl of a final hamzah after an alif is offered with
  tawassuṭ too (`ibdal_tawassut`), between its madd and its qaṣr, for the three ruwāt; the madd stays the first (wafi
  114-115, 117; muradi 94, 221; budur 65, 91). It is written as the madd is, so its name alone says the length.
  The rasm's letter with tawassuṭ too (the maintainer, 2026-12-25): where that hamzah is written on a wāw or a yāʾ, the
  letter it is written on is offered with tawassuṭ beside its madd and its qaṣr (`rasm_tawassut`), on a wāw with ishmām as
  well (`rasm_ishmam_tawassut`): twelve ways on a wāw, five of the qiyās and seven of the rasm (budur 91-92), nine on a yāʾ
  (budur 182, 209); muradi 222-224. The rawm of that letter stays with qaṣr alone: with madd it is called weak (muradi 222).
  **Every other stop held to the pages** (accepted by the maintainer, 2026-12-25). al-Budūr was read through for what it counts or
  names at each stop, with wafi 82-91, 112-126, 173-183 beside it. Added:
  - ishmām after the naql and the idghām of a final hamzah with a ḍammah (budur 58, 67, 169, 176; wafi 125), and ishmām and rawm of
    the wāw or yāʾ a hamzah is written on after a vowel (budur 22, 64, 142, 222); 6:34:21 in four ways (budur 101-102; wafi 120);
  - the ḥadhf of a hamzah with a ḍammah and no seat before a wāw (budur 22, 43, 47, 72, 188), but not in raʾūf (budur 42, 62);
  - the taḥqīq after the hamzah of istifhām with a fāʾ or a wāw, in each rāwī's order of ruling 3 (wafi 123; budur 70, 217); the sakt, the naql and the naql with qaṣr
    at 10:51:7 and 10:91:1 (budur 146); the ibdāl into an alif at 29:20:12, 53:47:3, 56:62:3 and 33:20:14 (budur 244, 255, 308);
  - Hishām's tas-hīl and idkhāl of two hamzahs in a word, as he reads them joined (wafi 84-85, 89-91);
  - the lengths of the stop after an eased hamzah (budur 15, 59; wafi 82-83); at 72:9:9, 6:134:4 and 29:5:9 too, eased or not;
  - both ways of the rāʾ at 11:81:9, 15:65:1 and 44:23:1, and at 20:77:6 and 26:52:5 where the hamzah is one of qaṭʿ (budur 157, 206, 231).
  Corrected: Yaʿqūb's hāʾ keeps its ḍammah at 2:167:14, 14:44:4, 16:104:8 and 24:25:2 (idah 60; budur 43); no idkhāl for Qālūn and Abū
  ʿAmr's two at 9:12:11 and its like, and tas-hīl alone for Ḥamzah (budur 133-134); al-Sūsī's 39:75:1 and 57:12:2 with imālah alone
  (budur 278, 314); the imālah or taqlīl of an alif only a stop reads at 17:1:11, 28:20:4, 36:20:3, 69:11:3, 30:39:4, 23:44:4
  (budur 185, 219, 240, 250, 265, 328; wafi 140, 148, 157); a tanwīn of fatḥ before a bāʾ makes no hamzah the last letter (budur 24, 282,
  334). Taken away: the naql with a taḥqīq of the second hamzah (budur 41, 61, 282); rawm and ishmām of a vowel that only joins, at
  24:31:75, 43:49:2, 55:31:3 (budur 223), 6:90:6 (budur 106), 6:39:9 and 42:24:8 (budur 102; wafi 177); the lengths before an alif he
  stops on (budur 254, 258, 332-333). **Warsh's badal before the last letter**: no length of the stop is under the badal's own, and
  rawm keeps it (budur 21-22, 59); budur 59 counts a qaṣr with the taqlīl at 3:14:24 besides, against budur 22 and 30, and it is not offered.
  **The lengths before the last letter, for all twenty** (accepted by the maintainer, 2026-12-25; al-Wāfī's rule for every reader,
  79-80, 82-83; budur 15). Added where the
  madd or līn letter was passed over: 18:23:3 after its silent alif; 10:15:11 and 26:10:6 where the hamzah is made a madd letter
  (budur 143); 38:17:9 with the naql; 20:63:3 for Abū ʿAmr; at 12:31:23 and 12:51:10 once his alif is dropped (budur 163), and at
  28:82:7 and 28:82:23 on the kāf (wafi 182). Qālūn's hamzah at 33:50:33 and 33:53:7, read at the stop alone (budur 257), is stopped
  on as any final hamzah is. Taken away for Ḥamzah: lengths with the naql at 4:23:9 and with the yāʾ at 12:59:6, where no madd letter is.
  Held by `engine/tests/stops.rs` (what the derivation gives and is not offered is a list, with its pages),
  `engine/tests/stop_ends.rs` (the lengths against the written word, every form of the twenty) and `tests/test_stop_ways.py`. **Where the books
  differ, no way was added or taken away** (the maintainer, 2026-12-26): what al-Budūr counts, or the ruling before it, stands. Not offered: (a) madd of the
  madd letter with the naql, 67 words (muradi 198-199; budur 224, 281 count six ways); (b) the ḥadhf of the hamzah of ruʾyā (muradi 186);
  (c) the rasm's yāʾ at 18:58:19 (muradi 202; budur 194 has two ways, the naql and the idghām); (d) twelve ways at 18:88:7, 20:76:10, 39:34:7, whose hamzah some muṣḥafs write on a wāw
  (budur 196, 205, 276); (e) qaṣr at 28:27:8 and 41:29:6 (budur 240, 283-284); (f) qaṣr with taqlīl at 3:14:24 (budur 59, against 22 and 30);
  (g) tarqīq of the rāʾ of 9:122:10 with al-Kisāʾī's imālah of the hāʾ, beside the tafkhīm (budur 141, by analogy); (h) rawm on the yāʾ of
  3:146:1 and its like (wafi 181; idah 43; budur 297 name the letter alone). And the app stops where the reader taps, on the first part of
  37:130:3 and at 42:1:1 too, though no one stops there by choice (budur 270, 285).
  Not ruled, the pages settle them: a hamzah after the word's own first root letter has no taḥqīq (muradi 74, 144;
  wafi 122-123; the table); the counting stays al-Murādī's regular way with the mixed product an option (muradi
  225-226).
- **Five places of 18-114 against the prints** (the maintainer, 2026-12-12). Each was set beside the printed muṣḥafs
  and KFGQPC:
  1. 19:41:8, 19:51:10: Abū Jaʿfar reads as Ḥafṣ, not with Nāfiʿ's hamz (idah 115; wafi 204; his print p308). The same
     at ten other places (2026-12-13: 19:30:8, 19:49:14, 19:53:7, 19:54:11, 19:56:8, 22:52:8, 25:31:4, 37:112:3,
     43:6:4, 43:7:4; his print p307, p338, p450).
  2. 43:85:13: idah 359 fn 4 ties Khalaf to Ruways and Abū Jaʿfar to Rawḥ in the verb's first letter only; the fatḥ
     and kasr are Yaʿqūb's rule (wafi 358; prints p495). al-Budūr 291 has the two letters the other way round.
  3. 19:19:6: the yāʾ reading is typed on Ḥafṣ's alif with a small yāʾ above it (wafi 317, idah 306; prints p306;
     KFGQPC keeps the alif), as the small yāʾ of 8:42:29; no round zero on the alif.
  4. The tas-hīl of the word at 33:4:12, 58:2:12, 65:4:1, 65:4:12 (wafi 342) has one spelling at all four for each
     rāwī, 33:4:12's, as Warsh's print draws them (p418, p542, p558).
  5. 29:32:10: the nūn before the light jīm is written bare, as the prints of Ḥamzah, al-Kisāʾī and Yaʿqūb have it
     (p400), though wafi 304's wording names a kasrah there (idah 248 does not name the nūn's vowel).
  Typing only (2026-12-13): Nāfiʿ's hamzah between the yāʾ and a following letter is typed on the join (tatweel),
  not as a standalone letter, so the word joins as his prints draw it: 19:41:8, 19:51:10, 19:54:11, 19:56:8, 3:80:6,
  4:163:8, as the word already was at 19:30:8 and 3:81:5 (Warsh's print p308, p60).
  Settled with no change: 69:42 the dhāl; 81:24:5's typing; 80:25 Ruways; 47:7; 46:12 al-Bazzī; 45:6 Ruways; 57:24:10, which
  the six do not read (wafi 368, budur 315; Warsh's print, p. 540). (18:2 is below, and 18:76 and 46:17; 55:56 / 55:74:
  "The open readings".)
- **Three places left as they are** (the maintainer, 2026-12-28). 18:2:6 for Shuʿbah: the sākin dāl with ishmām alone (wafi 311; budur 190;
  ghayth-1 171). ʿĀṣim's print (p. 293) has the ikhtilās of its ḍammah too, as at 18:76, where budur 195 names it; no page read names it here.
  16:96:8 for Ibn Dhakwān: the nūn first (budur 182; his print, p. 278), though wafi 306 names the yāʾ first. 9:19:2 and
  9:19:4 for Ibn Wardān: his own way first (idah 269; budur 134), though his print has it second (p. 189).
- **Idghām ṣaghīr across two words: two defaults** (the maintainer, 2026-12-12). Qālūn at 7:176:20 and 11:42:14:
  idghām first, then iẓhār (wafi 137 and budur 127, 156 give both and name the iẓhār first; ghayth-1 121 calls the idghām the sounder at 7:176; his KFGQPC print merges at both). 69:28-29: both
  wujūh for all who read the hāʾ in waṣl (wafi 135; not Ḥamzah and Yaʿqūb, budur 326), the default as KFGQPC prints for the eight it prints (sakt: Ḥafṣ, Shuʿbah, al-Bazzī,
  Qunbul; idghām: Qālūn, al-Dūrī, al-Sūsī), sakt first for the other eight. **Warsh has the iẓhār with the sakt first** (the maintainer, 2026-12-26), against
  KFGQPC's: the pages tie it to his reading with no naql at 69:19-20, which is his first, and the idghām to the naql (wafi 109-110; budur
  326-327; his print, p. 567; ghayth-1 290-291 puts the kept hamzah first at 69:19-20), and so the app ties them.

- **تراءا 26:61:2 for Warsh and al-Kisāʾī** (the maintainer, 2026-12-17): Warsh reads fatḥ alone in waṣl, and at a
  stop fatḥ or taqlīl of the hamzah; al-Kisāʾī reads fatḥ in waṣl and imālah of the hamzah at a stop (budur 232; wafi
  146-147 agrees for al-Kisāʾī). The hamzah at the stop is its own key, `imala_listed_stop` (fatḥ by default,
  `fixed.yaml`; the readers in `imala.yaml`); the rāʾ stays `imala_listed`, Warsh's fatḥ alone. Warsh's taqlīl of the
  hamzah is tied to his badal as in dhawāt al-yāʾ (its own row, `warsh_badal_dhawat_ya_26_61_2`, since 2026-12-23;
  budur 232: qaṣr with fatḥ, tawassuṭ with taqlīl, ṭūl with both; wafi 148). `tests/test_imala_waqf.py`.

- **al-Kisāʾī against the print** (2026-12-20; read again for the maintainer, 2026-12-26): (1) Khalaf al-ʿĀshir at 6:80:8, 19:30:5,
  27:36:8 reads fatḥ: al-Nashr (2:37) names the three among the words al-Kisāʾī tilts without Ḥamzah and Khalaf, and idah 142-143 has him
  as Ḥamzah in every word it does not list (wafi 144-145; budur 107, 200, 237). His print (pp. 137, 307, 380) has no imālah there. At
  12:43:23, 17:60:10, 37:105:3, 48:27:5 he keeps his imālah (idah 142). (2) The five words never tilted (wafi 142-143) stay untilted with
  a lām before (22:67:15, 34:24:12, 68:4:2; 3:158:5, 37:68:4), though no page names them with the lām. In `imala.yaml` and `patterns.rs`;
  `tests/test_imala.py`.
- **al-Kisāʾī's imālah of hāʾ al-taʾnīth at a stop** (2026-12-20; kept by the maintainer, 2026-12-26): the books give two
  madhhabs (wafi 158-160; budur 25-26) and both prefer the first (wafi 160; budur 25), so it is the default: the
  fifteen letters tilted, ء ك ه ر tilted after a kasrah or a sākin yāʾ (a sākin between is no barrier), the ten not.
  The second, every letter but the alif, is an option: the key `imala_ha_tanith_all`, fatḥ first, one choice for the
  whole reading. Neither tilts after an alif. Words written with an open tāʾ that al-Kisāʾī stops on with hāʾ count
  (wafi 158, 180; budur at each place, e.g. 48, 62, 65, 248, 282); 30:30:5 has imālah first and fatḥ second, a key of
  its own (wafi 159 and budur 248 call it disputed; ghayth-1 222: the imālah is the majority's). At a stop only, for his two ruwāt only (`waqf_ha_tanith`). The imālah sign is drawn
  on the letter before the hāʾ (budur 26: the hāʾ itself is not tilted, or the dispute is only verbal). The printed
  volume 1 follows the second madhhab, volume 2 the first (their p615). `tests/test_imala_waqf.py`. How it is shown was
  ruled on 2026-12-23 (Rendering, "The two madhhabs of hāʾ al-taʾnīth").

- **The al-Īḍāḥ ledger** (2026-12-21; kept by the maintainer, 2026-12-26): (a) 53:50 for Abū Jaʿfar and Yaʿqūb follows their
  aṣl in waṣl, on idah 117 footnote 2 and the Durrah's method (idah 40-43); the start on the second word is under
  "Starts". (b) At 36:23 the data follows idah 183, the sharḥ on
  the verse (Abū Jaʿfar keeps the yāʾ, open in waṣl, sākin at a stop; budur 265 the same), over idah 156 footnote 2, the editor's general
  note (Abū Jaʿfar and Khalaf drop it in both states in all seventeen). (c) Abū Jaʿfar's ikhfāʾ before ghayn and khāʾ
  (idah 137-138) is written across an āyah's end and at a stop as in waṣl, as every ḍabṭ is (usul-model §5), and as
  his print draws 56:2 (print p534). (d) The word card names the ikhfāʾ (the maintainer, 2026-12-26), and the page colours its nūn or the letter of its tanwīn as it
  colours an idghām, in either script (the maintainer, 2026-12-29: the IndoPak script writes that nūn with its sukūn, so nothing on the
  page said it); the parameter key `dabt` holds it. `tests/test_hamz.py`, `test_yaat.py`, `test_idgham_saghir.py`.

- **The al-Wāfī ledger** (2026-12-21; kept by the maintainer, 2026-12-26): (a) at 18:70:5 the six ruwāt of the three are
  given the kept yāʾ: no al-Īḍāḥ page names the word, and budur 194 has all ten agree on it but Ibn Dhakwān (the seven's
  values are wafi 197); their text is unchanged. (b) Isḥāq and Idrīs have imālah at 36:13:7 (idah 141; wafi 150-151), with Khalaf,
  Khallād and Ibn Dhakwān. (c) Warsh's badal is found by the rule of wafi 76, 83, at more words than those pages name;
  his print colours 2:39:4, 11:43:2, 3:14:24, 17:83:6 green, and none at 2:185:6, 4:82:3. (d) The ibdāl wajh before a
  sākin at 2:31 is read with ishbāʿ (wafi 93). `tests/test_badal.py`, `test_hamz.py`, `test_imala.py`, `test_yaat.py`.
- **The farsh ledger** (2026-12-22; kept by the maintainer, 2026-12-26): (a) 45:35:12 for the six ruwāt of the three is
  written with Ḥafṣ's yāʾ: Abū Jaʿfar and Yaʿqūb passive, Khalaf active (budur 294 gives all ten the yāʾ, active for Ḥamzah, al-Kisāʾī and Khalaf, passive for the rest). idah 257 rules passive or active for three
  places in one sentence and words the letter as the other two have it; the prints of all three have the yāʾ (Khalaf's
  p502 colours only the vowels; the other two leave the word plain) and wafi 270 gives the seven the yāʾ. (b) A
  reading a page gives "at a stop only" or "in waṣl only" is written as the waṣl reading alone, because a farsh option
  has no stop condition; the stop is in the place's `stops`, next entry (12:31:23, 12:51:10 wafi 295; 33:50:33,
  33:53:7 wafi 204; 50:41:3 wafi 363; 43:41:2 idah 230). (c) Qālūn at 4:154:13 has ikhtilās first and iskān second:
  wafi 250 adds the second from al-Taysīr to the poem's one. (d) At 10:81:8 Abū Jaʿfar's two wujūh are in the order
  Abū ʿAmr's have, ibdāl first: wafi 87 prefers it in every word of this kind and budur 150 names it first, while idah 278 names
  the tashīl first and prefers neither. (e) The alif signs at 33:10:16 and 76:4:4,
  76:15:8, 76:16:1 follow each rāwī's page for the two states (wafi 344, 375-376; idah 336 fn 1, 381-383). (f) A sukūn
  sign is taken off a nūn before an ikhfāʾ letter inside a word and off a long yāʾ or wāw in every written farsh word,
  as the spine draws them (none of its own such words has the sign). (g) 18:87:13 has the readers of 18:74: idah 211 names the two together, while
  wafi 252's prose names only 18:74. `tests/test_farsh_ledger.py`.
- **The stops of farsh words** (2026-12-22; kept by the maintainer, 2026-12-27): (a) a stop is a list of its own on a farsh
  place (`stops`), not a condition on an option: the options go on naming each rāwī once, as read in waṣl, and nothing
  that reads them changes. (b) The stops the entry above lists are built. (c) Where a page gives two ways, the first
  it names is the default: at 50:41:3 the yāʾ, then without it (wafi 363); at 76:4:4 without the alif, then with it
  (the verse on wafi 375 names the qaṣr, and ʿĀṣim's print, p. 578, has it in the line; the summary on that page and budur 332 name the alif first, and no page
  prefers one). (d) A stop's word is written with the letter that is read (43:41:2 with an
  alif for the nūn), not with a small letter over the rasm's: the ruling "Stop forms keep the rasm" speaks of a
  changed hamzah. The prints draw the rasm with a circled sign over it (Yaʿqūb's, p492). (e) al-Kisāʾī's yāʾ at a stop
  at 27:18:5 is a `ya_zaida` statement, as Yaʿqūb's there: wafi 183 (the verse; the prose passes over it), budur 234.
  `tests/test_stops.py`.
- **The stop on the rasm** (2026-12-22; kept by the maintainer, 2026-12-26): (a) the forms are labels of the `waqf` key, no new key.
  (b) Yaʿqūb's hāʾ on an open tāʾ, yāʾ of kaʾayyin and alif of ayyuhā rest on idah 41, 43 (a reader the Durrah is
  silent about reads as his aṣl, here Abū ʿAmr: wafi 180-182); al-Budūr names him (48, 223, 290, 297). (c) An open tāʾ
  takes the hāʾ where the rāwī reads the singular, so 12:7:6 is Ibn Kathīr's (budur 160). (d) The words of the hāʾ al-sakt
  are every word of the kind on the spine, not the pages' examples alone (4:97:8 idah 147 fn; 15:54:7 by the rule);
  Yaʿqūb's speaker's yāʾ leaves out yā bunayya, which he reads with kasr, and 15:41:4, where his word is another.
  (e) mā li, as ruled on 2026-12-05: first the part wafi 181 and idah 157 give him. (f) ayyan mā
  needs no form: it is two words, and each can be stopped on. (g) al-lāt at 53:19:2 with hāʾ (al-Kisāʾī, wafi 180) is
  drawn like the divine Name but for the small alif, with the empty square of tarqīq under its middle lām, for its lām is light (the maintainer,
  2026-12-26).
- **Stop forms of Ḥamzah and Hishām** (2026-12-22; kept by the maintainer, 2026-12-27, but for Khallād's order at هزوا): (a) two kinds of form the pages state can
  be chosen: the wāw at the two words whose hamzah stands on a wāw after a sākin (wafi 204-205 names the wāw first, budur 34, 349 the naql first, and
  neither parts his ruwāt), in the order of his print: at the eleven places of هزوا the naql first for Khalaf and the wāw first for Khallād (pp. 10, 37, 117, 118, 300,
  304, 325, 363, 411, 499, 502), at 112:4:4 the naql first for both (p. 604); the merge of like letters after the ibdāl at
  19:74:9, 33:51:5, 70:13:3 (wafi 117 the ibdāl first, budur 327 too; budur 201 the merge first); the taḥqīq after the
  hamzah of istifhām is no more of these: it goes by ruling 3 of 2026-12-12 since 2026-12-26. (b) Hishām changes no hamzah before the alif
  of a fatḥ tanwīn, whatever letter is before it: al-Budūr says so of both kinds (24), and names Ḥamzah alone at each
  such word (32, 39, 50, 76, 334).
- **A verse end with tanwīn at a stop** (2026-12-22; kept by the maintainer, 2026-12-26): in the eleven sūrahs its alif is a verse
  end's like the others, so Warsh and Abū ʿAmr have the taqlīl alone (wafi 148-149, 155-157), at 20:10:18, 20:58:14,
  20:59:8, 20:129:9, 75:36:5. al-Budūr lists each word among the verse ends (203, 206, 209, 333).
- **The order of a rāwī's wujūh** (2026-12-22; kept by the maintainer, 2026-12-26): (a) the first wajh is the one the book
  prefers, in performance or by ṭarīq; if it only lists them, the order of mention. al-Wāfī decides for the fourteen,
  al-Īḍāḥ for the six (the ruling of 2026-12-17 stands); a preference in al-Budūr or al-Ghayth settles a place where
  al-Wāfī gives only an order. (b) A wajh the commentator puts outside the
  ṭarīq is not offered (the maintainer, 2026-12-26 and 27, in place of "offered, last"; the places are above, "A way outside al-Shāṭibī's ṭarīq"). (c) Applied at the named words,
  each by its page: 2:220:22, 3:169:2, 6:90:6, 7:165:15, 12:23:11, 14:37:17, 43:19:8, 43:35:5 and the five places of
  al-Bazzī of 12:80-13:31 (wafi 219, 240, 262, 276, 293, 295-297, 303, 357; the preference at 2:220:22 is budur 49's, and at 7:165:15 budur 125 has the other order); 1:6:2 for Khallād, the ishmām first (wafi
  50-51; `first` names a reading by its feature where two have the same letters); 20:75:2 Hishām (wafi 70), 89:15:11,
  89:16:10 Abū ʿAmr's two (wafi 194-195), 28:78:6 al-Bazzī (wafi 187); 53:5:3 and 93:1:1 Warsh with the taqlīl alone
  (wafi 149). 33:4:12, 58:2:12, 65:4:1, 65:4:12: Warsh's
  qaṣr after the madd is offered, the ishbāʿ stays first (wafi 342-343; budur 253). (d) Not applied where it would
  change a rāwī's whole muṣḥaf on an order of mention alone: the default of the madd ʿāriḍ (ruled the same day, next
  entry), Warsh's līn (wafi 82), the naql before the taḥqīq of Ḥamzah (wafi 106-107,
  123; ruling 3 of 2026-12-12 keeps the taḥqīq). **Khallād reads without the sakt on al- and shayʾ first**, the sakt second (the maintainer,
  2026-12-26; wafi 105-107, against budur 24's order), so that his stop after the article has the naql first; and the sakt goes with the
  plain ṣād at 1:6:2, its absence with the ishmām, for al-Mutawallī has the one from Abū al-Ḥasan and the other from Abū al-Fatḥ (dabba 162
  n. 1): the other two pairs are dimmed. (e) The dated rulings stand: 11:42:14, 7:176:20 (2026-12-12) and Ḥamzah's stop rulings. (f) Ibn
  Dhakwān's ten words of wafi 154-155, of which the page names the fatḥ first and prefers neither, go by his print (the maintainer, 2026-12-26):
  the imālah first at 2:259:45, 3:37:14, 38:21:7 and 62:5:9, the fatḥ first at 3:33:9, 3:35:4, 24:33:46, 55:27:6, 55:78:6 and 66:12:3
  (pp. 43, 54, 354, 454, 532, 534, 553, 561; rawd 341, 366 and 486-487 divide them so). (g) A farsh group takes `first`, the rāwīs whose default it is; a farsh
  option may cite al-Budūr.
- **Madd ʿāriḍ: ishbāʿ first, for all twenty** (ruled 2026-12-22), then tawassuṭ, then qaṣr: the order of wafi 79-80
  (two wujūh well known, the qaṣr the third) and of budur 15, for every reader; idah 85 gives the three no order of
  their own. No text moves; the length shows on the tap (2026-12-04). Warsh's tawassuṭ or ṭūl in the badal, refused
  beside a shorter ʿāriḍ, is now read at a verse end without a second choice.
- **No madd ʿāriḍ where the stop makes no vowelled letter sākin** (the maintainer, 2026-12-27). The ʿāriḍ is of a letter vowelled in the
  reading that the stop makes sākin right after a madd letter (wafi 79-80), so its three lengths are not offered:
  - before a letter that is always sākin, where the madd is lāzim, the full length alone, joined and stopped on: 6:162:5 with the sākin
    yāʾ (wafi 79, budur 113, ghayth-2 16), 39:56:4 for Ibn Wardān's sukūn (idah 353), 2:233:23 and 2:282:112 for Abū Jaʿfar's two (idah
    215, budur 50, 57);
  - where the word stopped on ends in the madd letter itself: a yāʾ zāʾidah kept at the stop (105 words: Yaʿqūb's at
    2:40:13 and its like, Ibn Kathīr's at 13:9:5), and the kept yāʾ of 43:68:1. The pages give the definition and do not name these words;
  - at 3:144:10 and 21:34:7, whose last letter is a nūn always sākin and whose written yāʾ is not read;
  - where that madd letter is a wāw with a silent alif written after it: the plural wāw (2:14:5, 2:13:4), a verb's own wāw (18:110:14,
    12:86:3; 43 places a rāwī, 44 for Ruways) and 2:275:3 with its six like it (the maintainer, 2026-12-27, first for the plural wāw,
    then for the other two). It is the same rule: the silent alif is not read, so the last letter read is the madd letter. The pages do not name these words either.

  Whoever has a fatḥah on the yāʾ, or drops it, keeps the three; so does a vowelled letter before a silent alif, which the stop does make
  sākin (11:68:7 for Ḥafṣ).
- **The rasm letters** (2026-12-22; kept by the maintainer, 2026-12-27, with the exception of (c)): (a) each `RASM` entry cites al-Muqniʿ and al-Tabyīn
  or says what they leave open (the ruling of 2026-12-17: the rasm decides over a print). (b) 7:141:2 for Hishām and
  Ibn Dhakwān has the alif of the Shāmī muṣḥafs (al-Muqniʿ 108, 115); 71:25:2 for Abū ʿAmr's two has two teeth, as
  every muṣḥaf and KFGQPC have it (al-Muqniʿ 24; al-Tabyīn 1232). (c) 10:22:3, 21:4:1, 81:24:5 and 3:184:11 keep their
  letters. At 10:22:3 and 21:4:1 the reading cannot be written on the letters of the reader's own city, so it has those of the muṣḥafs that
  hold it: the Shāmī nūn and shīn for Abū Jaʿfar's two (al-Muqniʿ 108, 115; his print, p. 211), and no alif for Shuʿbah, whom al-Tabyīn 857-858
  counts with the muṣḥafs that leave it out, as KFGQPC writes him. That a reading may go against its city's letters is said by al-Muqniʿ 117-118.
  At 3:184:11 both of Ibn ʿĀmir's ruwāt have a Shāmī report behind them (al-Muqniʿ 106; al-Tabyīn 385-386; al-Nashr 2:245-246). The ẓāʾ of
  81:24:5 is no letter of the rasm (al-Muqniʿ 95-96; al-Tabyīn 1274). (d) 7:161:18 for Abū ʿAmr's two has two teeth, as every muṣḥaf
  (al-Tabyīn 579-580; al-Muqniʿ 24), against his print's one (p. 171): the maintainer, 2026-12-26, in place of the ruling of 2026-12-05. (e)
  61:14:5 and 61:14:6: the books name no difference; the letters are the same and only the word division moves.
- **46:17:6 for Hishām** (2026-12-22; kept by the maintainer, 2026-12-26): one nūn with shaddah and kasrah after a long madd
  (wafi 361, budur 295); his print (p. 504) writes one nūn and the maddah. The rasm books (al-Muqniʿ 106-116,
  al-Tabyīn 1119) report no difference of the muṣḥafs here, so `RASM` names the place.
- **23:101:6 for Ruways** (2026-12-22; kept by the maintainer, 2026-12-26): the idghām with a madd mushbaʿ on the alif before it (idah
  63; budur 221; his print p. 348 draws the sign), a new value of `idgham_kabir`, `idgham_ishba`, at that statement alone.
- **12:11:6 and 18:76:12** (2026-12-22; kept by the maintainer, 2026-12-26): at 12:11:6 the seven read the idghām with ishmām and the
  ikhfāʾ (wafi 294 calls the first the better known; budur 161 names it first); Yaʿqūb and Khalaf have the same two, the ikhfāʾ
  first, in the order of the verse al-Īḍāḥ quotes (idah 66; budur 161 names the idghām with ishmām first for them too); Abū Jaʿfar's pure idghām is alone (idah 65). The two are drawn
  alike, so a choice is added and no text moves. At 18:76:12 Shuʿbah's sākin dāl with ishmām is first, the ikhtilās of its
  ḍammah second (wafi 313; budur 195).
- **The nūn before the ṭāʾ with kasr for Abū Jaʿfar** (2026-12-22; kept by the maintainer, 2026-12-26): the first sākin of the two
  takes a ḍammah at 2:173:13, 5:3:51, 6:145:30 and 16:115:13, with the kasrah of the ṭāʾ after it: the ḍammah
  is his aṣl's, which the poem leaves unsaid because it is known (idah 206 fn 3; budur 44, 183).
- **7:98:1 for Warsh** (2026-12-22; kept by the maintainer, 2026-12-26): the naql alone, with no līn madd: the wāw and the
  hamzah belong to two words (wafi 82, 273; budur 120). wafi 273 does not say "two words" of this place, but both
  books write it as two words, and wafi 82 limits the līn's madd to one word. `patterns.lin_hamz` passes over the wāw
  of the joined word; `data/farsh_text/007.yaml` keeps one token. No text moves.
- **The shaddah of an agreed merge** (2026-12-22; kept by the maintainer, 2026-12-26): where a rāwī's own word ends sākin on
  a letter that wafi 134 merges for every reader into the next word's first, that letter takes the shaddah, as Ḥafṣ's
  text has it at 17:24:8: 21:4:2, 21:112:2, 83:14:3, 4:81:8 (wafi 247, for Abū ʿAmr and Ḥamzah); and 19:2:1 for those who merge the dāl of the ṣād's name
  (wafi 137, idah 131). al-Īḍāḥ does not name the agreed merges; the six follow their aṣl (idah 41). An opening's nūn
  before the wāw (36:2:1, 68:1:2) stays without a shaddah, as at 2:8:4.
- **The rāʾ and the lām.** Decided 2026-12-22; kept by the maintainer, 2026-12-26. Built from wafi 161-173, with idah 146-147 for the three. A
  record and a choice stand only where the reader has two wujūh or his one is not Ḥafṣ's; the ruling of every other rāʾ and lām
  is asked (`letters` in `engine/src/letters.rs`). They change no letter and draw no bar: the word card says them. Defaults, each
  the wajh the page prefers or, where it prefers none, names first: tafkhīm in dhikran and its five sisters (wafi 164) and
  ḥayrān (wafi 164); taghlīẓ where an alif stands between, on the last lām at a stop (wafi 171-172) and with fatḥ in
  the words of a yāʾ (wafi 172: with taqlīl, tarqīq); tafkhīm at a stop on miṣr, tarqīq on al-qiṭr (wafi 169); tafkhīm in
  firq (wafi 166). al-Sūsī's lām of the Name after a rāʾ he tilts: taghlīẓ first, tarqīq second (wafi 156, 173).
- **Dhikran with the badal**: tawassuṭ with tafkhīm only (dabba 257), a relation at the seventeen places.
- **The end of a stopped word** (decided 2026-12-22; kept by the maintainer, 2026-12-26): iskān, ishmām and rawm for all twenty (wafi 174, 176;
  idah 145), none but iskān where wafi 177 says so, the pronoun's hāʾ by the two madhhabs (wafi 178-179, the first the
  default); said on the word card at a stop, never drawn, and no choice key (`engine/src/ends.rs`). The lengths before
  it: the madd's three as `madd_arid` orders them, a līn's ṭūl, tawassuṭ, qaṣr (wafi 82-83), rawm with qaṣr (budur 15); a
  madd before a hamzah its waṣl length, three beside two, rawm at the waṣl length (budur 19).
- **al-Sūsī's merged letter** (decided 2026-12-22; kept by the maintainer, 2026-12-26): the pure idghām stays the default; ishmām, rawm and the
  three lengths before the letter are his options (wafi 65-67, 80; budur 31). The length read is signed as a joined madd's
  is: the ṭūl sign at the first value, the maddah at tawassuṭ, none at qaṣr (the maintainer, 2027-01-01; Abū ʿAmr's print sets
  a maddah there, its key p. 615); ishmām and rawm have no sign on the page. By al-Shāṭibī the
  four meetings of bāʾ and mīm have neither ishmām nor rawm. After a sākin ṣaḥīḥ the second way is ikhfāʾ (wafi 67).
- **Ḥamzah's merged tāʾ** (decided 2026-12-22; kept by the maintainer, 2026-12-26): a full madd and no rawm (wafi 79, 350); its sign is drawn since
  2026-12-23 ("The open readings").
- **Between two sūrahs, as an option.** Decided 2026-12-22; kept by the maintainer, 2026-12-26. Two keys of the whole passage: `bayn_suratayn`, and
  `bayn_anfal_tawbah` after al-Anfāl. The default of all twenty stays no connection (2026-12-10), so no page's default moves.
  The ways, in the pages' order: the three allowed of the basmalah for Qālūn, Ibn Kathīr, ʿĀṣim, al-Kisāʾī (wafi 45, 49-50)
  and Abū Jaʿfar (idah 50, 52); those, then the sakt, then waṣl for Warsh, Abū ʿAmr, Ibn ʿĀmir (wafi 46-47, 50; budur
  13-14) and Yaʿqūb (idah 50, 52); waṣl alone for Ḥamzah (wafi 45-46, 50) and Khalaf (idah 51). The sakt stands before waṣl as budur
  14 and idah 52 list it and as wafi 47 prefers it; wafi 50 lists waṣl first. The fourth way of the basmalah is barred and not
  offered. al-Anfāl to Barāʾah: waqf, sakt, waṣl for all (wafi 50, idah 51-52, budur 14-15).
- **The four sūrahs (75, 83, 90, 104)** have no key of their own: the pages' verdict is that they are as the others (wafi
  48, idah 51, budur 14). The other view would change no letter of the page. Kept by the maintainer, 2026-12-26.
- **Starts.** Decided 2026-12-22; kept by the maintainer, 2026-12-26. The start on a word is his reading of it with no word before it, but at the
  words of `data/statements/starts.yaml`, each with its page. al-Ūlā (53:50:4): the original form is the default for
  Qālūn, Abū ʿAmr, Abū Jaʿfar, Yaʿqūb, as wafi 107-108 prefers it for the first two and idah 117 puts the other two on
  their aṣl; wafi 109 and budur 308 list it third. A start from the lām is written with the alif kept under the round zero:
  the pages give the sound, not a sign.
- **Where a reading starts again after a stop** (kept by the maintainer, 2026-12-26). After ayyan or mā (17:110), at ayyan (wafi 183, idah 155); after māl at its four places, at
  the word itself (wafi 181-182, idah 157); after al-Kisāʾī's stop on the yāʾ of wayka'anna, from the kāf, and Abū
  ʿAmr's on the kāf, from the hamzah (wafi 182).
- **The madd before a changed hamzah** (decided 2026-12-22; kept by the maintainer, 2026-12-26): madd and qaṣr, the madd first where the
  hamzah is eased, the qaṣr first where it is dropped (wafi 92, 94-95; Abū Jaʿfar's إسرائيل, كائن, اللائي idah
  112-113). Two keys and not one, because the page orders the two by the cause and no default moves: `muttasil_tashil`
  and `muttasil_isqat`. The first keeps the category `muttasil` in the record of a word (`cat` in `keys.yaml`), its
  choice apart from the ordinary muttaṣil's. With a tawassuṭ of the munfaṣil the tawassuṭ alone (wafi 95): a relation
  for the first (Qālūn, al-Dūrī); for the second the value `as_munfasil`, so the munfaṣil's own choice is never
  refused.
- **The stop on اللائي** (decided 2026-12-22; kept by the maintainer, 2026-12-26): three ways, the yāʾ sākin with the full madd, the tashīl with
  rawm with the madd and with the qaṣr (wafi 342-343, idah 113), for Warsh, al-Bazzī, Abū ʿAmr's two and Abū Jaʿfar's
  two; the yāʾ first for all of them since 2026-12-23 ("The open readings"); no madd ʿāriḍ on the word.
- **The ʿayn of 19:1 and 42:2, and Ibn Kathīr's 28:27:8 and 41:29:6** (decided 2026-12-22; kept by the maintainer, 2026-12-26): the full madd, then the
  tawassuṭ (wafi 81; for the six idah 85 with it). One key, `madd_lazim_lin`. The sign follows the length since
  2026-12-23.
- **Single words** (decided 2026-12-22; kept by the maintainer, 2026-12-26): Warsh's 8:43:8 with two ways (order: "The open readings"); Ḥamzah's stop on
  2:33:3, 15:51:1, 54:28:1 with ḍammah of the hāʾ, then kasrah (wafi 118 names both sound, the kasrah first; ghayth-1 38 and
  muradi 119 hold the ḍammah nearer his madhhab); 77:20:2 the full idghām, then the idghām that keeps
  the qāf's istiʿlāʾ (wafi 61), for nineteen ruwāt: budur 335 leaves al-Sūsī the full idghām alone. Warsh stops on
  أرأيت and أفرأيت with the tas-hīl alone (the maintainer, 2026-12-27; budur 194, 227, 345, dabba 207; wafi 85 reports that bar, and that al-Dānī allowed the
  ibdāl at this word); joined, both his ways stand.
- **Warsh's badal, further words** (2026-12-22; kept by the maintainer, 2026-12-26): a hamzah on a wāw before an alif, fuʾād and suʾāl (budur 159, 239,
  272); al-ʾān at 2:187, 4:18, 8:66 (budur 46, 77, 132); the yāʾ zāʾidah of 14:40 in waṣl (budur 174, which settles
  what wafi 75-77 leave open). Each page names his three lengths; no text moves. The same day, the alif written as a
  yāʾ: raʾā at 53:18, and at a stop raʾā at 53:11 (wafi 75, green in his print, p526) and al-sūʾā at 30:10 (budur
  247-248, which gives the three at a stop and the munfaṣil when joined).
- **76:21:1 is not one of Ḥamzah's three words** (ruled 2026-12-21; wafi 51, 376): his list
  (`tests/test_pronouns.py`) is 263 places.
- **سحار at 7:112:3 and 10:79:5** (the maintainer, 2026-12-23): the ḥāʾ has a fatḥah with shaddah for Ḥamzah's two, al-Kisāʾī's
  two and Khalaf's two (wafi 273; budur 121, 150, which name Khalaf); the text had a kasrah there against its own row and the page. Twelve rows of the record moved.
- **The options audited** (2026-12-23): a default is held by the record, the prints and KFGQPC, a second way only by
  its page. `tests/test_farsh_options.py` holds the farsh to this; Ḥamzah's and Hishām's stops and the starts are not
  covered. What the audit settled (these, and Ruways's order at 2:20, accepted 2026-12-23):
  - 27:28:4 for Ibn Jammāz: the sukūn alone, the ṣilah off (ruled 2026-12-23; idah 72, 77, budur 235). The ishbāʿ idah
    72 gives him is that of 24:52:7. The sister words lost it by the ruling of 2026-11-26.
  - 10:51:7, 10:91:1 for Ibn Wardān: three ways, as Qālūn's (budur 145-146; ruled 2026-11-26). The ibdāl with qaṣr is
    one of the three.
  - 3:80:8, 6:109:16, 7:157:13 for al-Dūrī ʿan Abī ʿAmr: the sukūn, then the ikhtilās (wafi 202-203, budur 67, 108).
    The full ḍammah is not offered him.
  - 2:186:9 and 2:186:11 for Qālūn: the yāʾ dropped in both, or kept in both in waṣl, the first better known (wafi
    196, budur 46). Both are offered.
- **The open readings** (2026-12-23, by the rule of the order of the wujūh of 2026-12-22; kept by the maintainer, 2026-12-27, but for 7:58:10). A default moves at
  (a)-(f); at (a) and (c) the prints have the other order.
  - (a) 39:7:13 Hishām: the ḍammah without ṣilah, alone (the maintainer, 2026-12-27). wafi 70 has both; budur 274, after al-Nashr, puts the sukūn
    outside the ways of al-Taysīr and al-Shāṭibiyyah and would keep to the ḍammah.
  - 7:58:10 for Ibn Wardān: the fatḥah first, then the ḍammah (the maintainer, 2026-12-27). idah 259 n. 4 calls the ḍammah one transmitter's way and
    the fatḥah the better known, idah 260 reads both, and his print (p. 158) has the fatḥah in the line; budur 118 names the ḍammah first.
  - (b) 8:43:8 Warsh: fatḥ, then taqlīl, as his other alifs of the yāʾ (wafi 148-149; budur 132).
  - (c) 10:71:20 Ruways: the hamzat al-qaṭʿ as the rest, then the waṣl of the Durrah's verse. idah 277 calls the first the sound way
    from him, and names several who accept the other; budur 149 names the waṣl alone; his print has the waṣl first, the qaṭʿ second (p. 217). Both are kept, the qaṭʿ
    first (the maintainer, 2026-12-27).
  - (d) The stop on اللائي (33:4:12, 58:2:12, 65:4:1, 65:4:12): the yāʾ sākin first for Warsh and Abū Jaʿfar's two as for the
    rest (wafi 342-343, idah 113; budur 253 names the tashīl with rawm first).
  - (e) 6:39:9, 42:24:8 at a stop: Abū Jaʿfar's two change the hamzah to an alif, its sukūn being its own (idah 103; budur 286).
  - (f) Khalaf ʿan Ḥamzah's stop with nothing chosen is the first way of his list, the taḥqīq, at 52 verse ends (wafi
    122-123; the ruling of 2026-12-16).
  - (g) Ḥamzah's full madd before his merged tāʾ is drawn at 37:1:1, 37:2:1, 37:3:1, 51:1:1, and for Khallād 77:5:1,
    100:3:1, as before any lāzim sākin (wafi 79, 350); al-Sūsī's three lengths there have no sign.
  - (h) Second ways added: kiltā 18:33:1 at a stop, fatḥ, then imālah for Ḥamzah, al-Kisāʾī and Khalaf al-ʿĀshir, taqlīl for Abū
    ʿAmr's two and Warsh (wafi 150, budur 193). Yā asafā 12:84:4 for al-Dūrī ʿan Abī ʿAmr, taqlīl, then fatḥ: wafi 149 has the
    taqlīl alone, and ghayth-1 153, quoted in budur 167, calls the fatḥ the sounder; the taqlīl stays first (the maintainer, 2026-12-26).
  - (i) Warsh's ṭūl of the līn beside the qaṣr of āl-āna's lām is allowed (`warsh_alan_lin_10_51_7`, `_10_91_1` in
    `data/relations/implications.yaml`). No page names the pair: budur 147 and dabba 177-183 let that lām be short beside a long
    badal, while the general rule of dabba 202 gives the līn tawassuṭ with a short badal. It stays allowed (the maintainer, 2026-12-26).
  - (j) The madd of a ṣilah or a yāʾ the rāwī reads and Ḥafṣ does not is named munfaṣil on the card (wafi 74, idah 83).
  - (k) The word after a passage is the rāwī's own: the tanwīn of 9:106:12 for the six who read 9:107 without the wāw (wafi 283;
    budur 139), the madd of 20:30:2 for Ibn ʿĀmir's two (wafi 319).

  Looked at and left as they are:
  - Warsh's līn, tawassuṭ first: the ṭūl goes only with the ṭūl of the badal (dabba 202, budur 43), and his badal's first is the
    qaṣr. The ṭūl of the wāw of sawʾāt is not offered: no transmitter reads it (wafi 83).
  - Two hamzahs, ḍammah then kasrah: the tashīl first, for the seven's six and for Ruways (wafi 96, idah 98 and budur 41 all
    name it first; none prefers the ibdāl for being the majority's).
  - A slip of one sentence of a page against the other pages: 25:17:2 (idah 323's text, corrected by its note 2; wafi 330, budur 226);
    22:47:14 and 51:46:1 ("Rulings made on precedents"); 45:35:12 ("the farsh ledger").
  - al-Sūsī after a sākin ṣaḥīḥ, the full idghām first (ghayth-1 53-54, budur 31; Abū ʿAmr's print, p. 28; wafi 67 has al-Shāṭibī follow the later
    scholars' ikhfāʾ; the maintainer, 2026-12-27).
  - Ḥamzah's stop after the article and at a separate word, the taḥqīq first: ruling 3 of 2026-12-12. A stop on yarah 99:7-8:
    the word keeps its joined form on the page, as every hāʾ of a pronoun, and the card gives the sukūn.

  55:56:5 and 55:74:2 for al-Kisāʾī's two (built 2026-12-30): each of the two ways at each place, never ḍammah at both or
  kasrah at both (wafi 365-366, budur 311). The defaults are al-Dūrī's ḍammah then kasrah, Abū al-Ḥārith's the reverse. The
  tie is the row `kisai_yatmith` of `data/relations/implications.yaml`; choosing one word moves the other, on whatever page
  it is.
- **How 31 words are written** (the maintainer, 2026-12-31; none a change of reading, each found by `./mushaf audit`): a sākin
  letter carries its sukūn where it was left bare (the yāʾ of 6:162:5 for Qālūn, Abū Jaʿfar's two and Warsh's sukūn, wafi 79,
  191, as KFGQPC's Qālūn and Warsh; the mīm of 23:8:3 and 70:32:3 stopped on by Ibn Kathīr's two; the wāw a stop's ḥadhf
  leaves, 20 words of Ḥamzah's two). al-Dūrī of al-Kisāʾī's imālah at 7:112:3 and 10:79:5 (wafi 273) is the low dot on the
  ḥāʾ in its fatḥah's place, as on every other letter before an alif read with imālah and as his print's margin has it.
  The tas-hīl dot is written before the small alif (7:123:3, 20:71:2, 26:49:2, as KFGQPC), the maddah before it
  (60:4:14 at a stop), and the yāʾ of 20:114:11 for Yaʿqūb's two (idah 312) is U+064A. 39 rows of the record moved.
- **The last eight words of the audit's register** (the maintainer, 2026-12-31; how each is written, no reading changed):
  - 19:19:6: the fatḥah before the small yāʾ, as every rule writes the pair.
  - 2:72:4 stopped on by Ḥamzah's two: one small alif on the rāʾ, as al-Sūsī's text has the same ibdāl.
  - 35:43:5 for Ḥamzah's two (wafi 348): the sākin hamzah over its yāʾ with its sukūn, as 15:49:1 is written.
  - 69:28:4 for Ḥamzah's two and Yaʿqūb's two, who drop the hāʾ when they join (wafi 372, idah 152): no sign of the
    sakt there; where they stop they read it, and the stop is written as the others' is. The other sixteen keep the
    sign wherever the reading is iẓhār with the sakt.
  - 33:4:12, 58:2:12, 65:4:1, 65:4:12 for Yaʿqūb's two and Abū Jaʿfar's two (idah 113-114, budur 253): the yāʾ of the
    rasm is written after the hamzah with the round zero of a letter not read, as Qālūn's and Qunbul's texts have it;
    Abū Jaʿfar's two stops with the tas-hīl keep it too. 24 rows of the record moved.

## Rendering

- **A pause sign follows its word** (the maintainer, 2026-12-30): it is not on the last letter and does not belong to
  it. It stands after the word at its usual height, within a line and at a line's end alike, and the line keeps room for
  it there. How: [render.md](render.md), "Pause signs".
- **The iqlāb under a final jīm or ḥāʾ** (the maintainer, 2026-12-31): the kasrah and the low mīm stand together under the
  whole letter, below its stroke, and the jīm's dot where it stands with no mark under it; the font set both marks inside
  the bowl, the mīm on the stroke (22:5:68, 50:7:10, 54:50:5, 4:114:14). A look, not a reading (`BOWL_IQLAB`). The
  IndoPak script matches the Madinah one (the maintainer, 2026-12-31): the same two marks under the letter, the mīm from
  the vowel as its font writes the pair under a bāʾ, which is beside it and lower.
- **The maddah on the long kāf of 2:98:8** (the maintainer, 2026-12-31): where the font sets it on the kāf's arm
  (al-Kisāʾī's, Ḥamzah's and others' وَمِيكَٰٓـِٔيلَ, p. 15) it looks ugly. It stands in the room between the arm and the
  hamzah, over the small alif, centred and low, not up beside the arm's tip; Ḥamzah's ṭūl sign in the same place
  (`MADDAH_OWN`).
- **al-lāʾī's eased hamzah** (the maintainer, 2026-12-31): the dot hovering between a lām and a yāʾ drawn apart is
  awkward. A plain kashida with no hamzah seat joins them, to match the rasm, and the dot sits on it, the kasrah under
  the stroke (Abū Jaʿfar's two at 33:4:12, 58:2:12, 65:4:1, 65:4:12, and Ḥamzah's stops on the word, pp. 418, 542,
  558; `JOINED_DOT`).
- **The small alif over the diamond at 60:4:14** (the maintainer, 2026-12-31): in the stop forms of Khalaf and Khallād that
  ease the hamzah, the small alif and its maddah are stacked over the diamond, so that they are not read as the wāw's.
  The Warsh print sets the two side by side on a seat (pp. 165, 301); no print has this stop form. A look, for this
  word's eight forms (`DOT_STACK`).
- **Squares for the lām and the rāʾ** (the maintainer, 2026-12-23): a lām read with taghlīẓ has a full square under
  it, a rāʾ read with tarqīq an empty one. The other reading of each (the lām's tarqīq, the rāʾ's tafkhīm) is not
  signed, nor is a rāʾ with a kasrah, which all read thin (wafi 164). Drawn with the madd signs, from the same data,
  under the letter, in the text's own ink, and always drawn, as those are. The sign follows the
  reading chosen (2:233:36 with tarqīq has none, wafi 172; 2:200:10 with tarqīq has one, wafi 164). Drawing only: the
  text, the record and the packs are unchanged. A word stopped on takes its square where it is written as the page writes it, as with the madd signs (render.md), and so does
  the lām of al-lāt stopped on with hāʾ (above, "The stop on the rasm").
- **The divisions of the juzʾ are a choice** (the maintainer, 2026-12-29): the Indo-Pak muṣḥafs divide a juzʾ into four
  quarters and have no ḥizb. The reader's setting "Juzʾ divisions" offers that beside the Madinah print's ḥizb and its
  quarters, for every rāwī; the Indo-Pak layouts bring it. The places are read off a 13-line print
  (`data/layout/juz_quarters_indopak13.json`). Five are uncertain, where its line has two āyah ends or none (scan pp. 42,
  190, 518, 633, 688): they are used as recorded until the maintainer rules.
- **The quarters' margin word** (the maintainer, 2026-12-30): large enough to read on a 600 by 800 black-and-white phone at
  Fit width; in plain naskh, the face of the sūrah names; on the print's side, the left of an odd page and the right of an
  even one (pp. 10, 16, 22, 29, 35, 427). Each word is drawn out by long strokes to about a line, as the print draws them
  (pp. 10, 16, 22, 50, 91, 208, 295), alone or beside a rukūʿ mark. With the Indo-Pak divisions the rukūʿ marks are on
  that side too, every mark drawn smaller, at one size; where a line has both, the word is set snug against it, with white between
  the pair and the text and between the word and the page's edge (pp. 10, 35, 50, 78, 208, 295), and the margin only as
  wide as that needs, the word no smaller. With the Madinah divisions the marks stay on the right of an odd page. The
  margin's الثلٰثة is drawn without its dagger alif; the word and the running head keep it. Weight and size as built:
  [render.md](render.md).
- **A new reader's page colour is as the device** (the maintainer, 2026-12-29): so that the launch screen, which follows a
  phone's dark mode, and the first page agree. A reader who had the app before keeps the white page until he chooses, and a
  colour once chosen is kept (`web/src/theme.ts` `readColour`).
- **Signs that need no colour, and a black-and-white page** (the maintainer, 2026-12-24): what the letters cannot show has a
  sign over its letter, the same in every page colour. The eased hamzah (tas-hīl) is a **full diamond**; **ishmām and
  ikhtilās an empty one** (until then a colour alone, but at 12:11:6, whose letters write the sign; KFGQPC's texts of Qālūn
  and al-Dūrī write U+06EC over the letter of an ikhtilās, 4:154 and 10:35); **every sakt inside a sūrah the small sīn** that Abū Jaʿfar's
  openings and Ḥafṣ's four have, now Ḥamzah's before a hamzah too. It stands on the
  sākin the sakt is made on (Ḥamzah print p. 3 over the lām of the article, its key p. 609), and takes the place of the bar
  under the word. At a stop it goes with the hamzah: none in the naql, none into a word that is not read on to. **Page
  colour** has a fourth choice, black and white: every letter black, a line under each letter that would have a colour.
  Drawing only: the text, the record and the packs are unchanged (render.md, "Signs over a letter", "Page colour").
- **The ḍammah of a tanwīn before a sākin has a small ḍammah on the tanwīn** (the maintainer, 2026-12-24;
  `iltiqa_sakinayn_tanwin` read `damm`: 12 places, 134 readings of twelve ruwāt), as the printed muṣḥafs set it: on the upper of the tanwīn's
  two strokes, over the letter for a fatḥ (4:49:14, print p. 86) and, for a kasr, between the letter and the strokes, which
  stand lower for it (15:45:5, p. 264; al-Kisāʾī's and Warsh's prints, the key p. 609). It takes the place of the bar
  under the word. The prints' red box is left out: here the ḍammah has the rule's colour. At a stop on the word it goes with the
  tanwīn. Both scripts have it; where the IndoPak script writes the nūn with its ḍammah before the next word (14:26:5) there is no
  second. Drawing only (render.md, "Signs over a letter").
- **Khalaf ʿan Ḥamzah's sakt before a letter not read** (the maintainer, 2026-12-24): his sakt on the sākin that ends a word
  before a hamzah opening the next (wafi 105-106) stands wherever Warsh's naql has its place (budur 19: the last of its
  word, no letter of madd, the hamzah first in the next), so also where a letter is written after the sākin and not read. The
  engine looked at the word's last written letter and left out 468 places: 41 of a wāw before a silent alif (2:14:8; budur 19,
  22), 427 of a fatḥ tanwīn before its alif or ى (2:185:20; budur 45). With them the mīm of الم before أحسب, 29:1:1 (budur
  244: stopping on أحسب he has with the hamzah kept the sakt and its leaving). The default and the khilāf are those of his
  other places (sakt, then none; wafi 106), under the one choice; Khallād has none (wafi 106). The other nineteen have the
  place in their data with no sakt; no letter of any rāwī's text changed. Drawn: the small sīn on the letter of the sukūn or
  the tanwīn, not on the letter after it.
- **Three signs for what was one dot** (the maintainer, 2026-12-17; the diamond full since 2026-12-24, above): the eased hamzah (tas-hīl), at a stop and in
  waṣl, for every rāwī, is a diamond wherever the round dot was (on a kashida, over an alif, a wāw or a small
  alif, under a yāʾ seat, under an alif with kasr); imālah kubrā keeps the full round dot; taqlīl (imālah ṣughrā) is
  an empty round dot. With one dot for all three, an eased hamzah with its imālah (رٜـٜ۬ا) would read as two imālah
  dots. Drawing only: the text, the record and the packs are unchanged. Which of imālah and taqlīl a sign is comes
  from the value of the rule its mark names (`taqlil`, `taqlil_both`), so an option switched in the app and a stop
  form follow it (render.md, "Three signs"). A sign the letters write themselves has its value in the data as well
  (2026-12-17): Ḥafṣ's imālah at 11:41:6 (wafi 147, budur 155) is his place statement in data/statements/imala.yaml,
  his word as written; the farsh word 12:19:8 carries a farsh feature, `imala` or `taqlil`, naming the degree of the
  sign its letters write (mushaf_core/farsh_features.py): Warsh's taqlīl, and Abū ʿAmr's three wujūh as three choices,
  fatḥ first and the default, then imālah, then taqlīl (wafi 295: fatḥ preferred; budur 162: in that order). A choice
  saved as the bare text reads imālah, the first group with it.

- **The published readings have a semantic version, apart from the app's** (the maintainer, 2026-12-28): MAJOR the schema, MINOR a
  change of the words, stops or options, PATCH any other ([packs.md](packs.md#the-version)). The `deploy` job works it out from the
  files, writes it into the index and tags the commit `data-vMAJOR.MINOR.PATCH`, with no files attached. It begins at 6.0.0; the
  builds before it are tagged by date (`data-v6-DATE`, `pack-vN-DATE`).

- **Stack** (decided): HarfBuzz + DigitalKhatt New Madina (`hb-madina.otf`). Rust and Python are build-time only
  (`engine/src/page.rs` → a JSON page view); `web/` (TypeScript, harfbuzzjs) shapes, lays out
  to a draw list and paints SVG / Canvas. See [render.md](render.md).
- **A page comes in its print's script and with its pause signs** (the maintainer, 2026-12-29): choosing a page layout in Settings sets
  the script and the pause signs to those of the print whose pages it is; the reader may then change either, and the three stay
  settings of their own. The Madinah page: the Madinah script and signs. The 13 lines and Qudratullah's 15: the IndoPak script and the
  Indo-Pak signs (the 13-line print's, below). Darussalam's 16: the IndoPak script and the Madinah set, which on its pages is drawn as
  that print has it ("The 16-line pages"). Free text is of the pages that are open and changes neither. A reader who has a layout already
  keeps what he had set. Drawing only.
  **A link brings its print too** (the maintainer, 2027-01-01): a link to a page of another layout than the reader's own is drawn in
  that print's script, signs and divisions for the visit, and nothing of it is stored; until then it opened in the reader's own, a
  13-line page in the Madinah script for whoever had no layout yet, which no print has.
- **In the IndoPak script, a letter only this rāwī leaves unread has the small round zero** (the maintainer, 2026-12-29, on Abū Jaʿfar's
  106:1): the Indo-Pak muṣḥafs leave an unread letter bare and write the zero on 18 words where an alif would else be read long. A letter that
  Ḥafṣ reads and the rāwī does not had only its colour; it now has that zero, in every page colour. Drawing only (render.md, "The IndoPak
  script").
- **The 13-line pages and the IndoPak script** (the maintainer, 2026-12-23): two settings of the reader, for
  all twenty ruwāt. The layout is the 13-line Indo-Pak print's (`data/layout/indopak13.json`, pages 2 to 848, read off the
  scan). The script writes the marks of the Indo-Pak muṣḥafs **by rule** and **keeps each rāwī's rasm**: where those muṣḥafs
  have another letter (an alif that the Madinah rasm writes small, as in الإنسان: 1,794 words of Ḥafṣ, 710 pairs), the app's
  word keeps its own, for all twenty (the maintainer again, 2026-12-26; `node web/scripts/indopak_text.ts` lists the words). Imālah, tas-hīl,
  ishmām and sakt have the same signs as in the Madinah script, since those muṣḥafs have none. The rules were tested on Ḥafṣ against DigitalKhatt's
  IndoPak text: 75,566 of the 75,636 words with the same letters are the same, and the other 70 are each named with a reason
  (`web/test/indopak.test.ts`). Drawing only: the text, the record and the first layout's readings are unchanged. How it is
  done: [render.md](render.md), "The IndoPak script".
- **Why the Indo-Pak muṣḥafs have other letters** (looked into for the maintainer, 2026-12-26). 564 of the 710 pairs (1,546 of 1,794
  places) are one thing: a small alif in the Madinah muṣḥaf, a full one there. The Madinah muṣḥaf follows al-Dānī and Abū Dāwūd and
  prefers the second where they differ (its own closing note, Aljam3 16593, p. 605); Abū Dāwūd drops many alifs of which al-Dānī reports no
  drop, or which he writes by pattern (al-Muqniʿ 50-51; al-Tabyīn 400 and its notes). The Indo-Pak muṣḥafs go with al-Dānī, with al-Shāṭibī's
  ʿAqīlah and al-Arkātī's Nathr al-marjān, as one publisher in Pakistan states. In 65 of those words (641 places), the 40 commonest and 25 at
  random, al-Dānī reports the drop in none, and Abū Dāwūd has it in each of the 61 whose page was found. Another 90 pairs are the reverse, most
  of them duals, whose alif al-Dānī drops and Abū Dāwūd writes. Not all is explained: some words go against al-Dānī, some 40 pairs of
  the hamzah's seat were not traced, and the prints of the region differ among themselves. So it is a rasm with books behind it, not an error, and not
  Ḥafṣ's alone; but it is reported word by word, so that giving it to all twenty needs a ruling at each doubtful word. The app keeps its rasm.
- **The 16-line pages** (asked for by the maintainer, 2026-12-26; how it was built waits for the maintainer's eye): a third page layout,
  for all twenty ruwāt in either script. The print is Darussalam's 16-line muṣḥaf, pages 2 to 549, whose pages are the Taj
  Company's (`data/layout/indopak16.json`). QUL has the lines of Taj's; where they differ from the images of Darussalam's (97
  breaks inside a sūrah on 57 pages, 15 of them on page 334) **the images are followed**. A scan of Taj's print, first seen on 2026-12-26,
  shows that 88 of the 97, on 48 pages, are Taj's own setting and 9 are slips in QUL's file. Five other scans of 16-line prints, looked at
  on page 334 or 335, have Taj's lines there, so Taj's is the common setting; but it often ends a line in a lone wāw whose word goes on
  in the next (some 300 lines, estimated from a sample), which our page cannot show, while Darussalam's breaks no word.
  Darussalam's are kept (the maintainer, 2026-12-26). In 80 sūrahs the print has the basmalah in the header, on one
  row, and so has the page: the name at the right, the basmalah in the middle; the print's own counts of āyāt and rukūʿāt there are
  left out, since the āyāt are Ḥafṣ's. The rukūʿ marks stay those of the 13-line print; every rukūʿ
  of it past the ornate pages 2 and 3 ends on a row where this print has a tab in the margin. **Its pause signs are the Madinah
  muṣḥaf's**, the jīm, ṣalā, qalā, mīm and three dots, with none of the Indo-Pak ṭāʾ, lā or zāy found; they differ from those of the app's text at
  229 places (`data/layout/pause_darussalam16.json`), at ten of which the print has no sign and the text has one; there too the print is followed. So on these pages the reader's Madinah set follows this print, and the Indo-Pak set stays the 13-line print's (the
  maintainer, 2026-12-26).
- **The 15-line Indo-Pak pages** (asked for by the maintainer and seen beside the print, 2026-12-28): a fourth page layout, for all
  twenty ruwāt in either script. Two settings of fifteen lines are common in Indo-Pak script, Qudratullah's of Lahore and the King Fahd
  Complex's; the maintainer chose **Qudratullah's** (2026-12-28). Its lines began as DigitalKhatt's (`data/layout/indopak15.json`). They were compared
  by machine with a colour-coded scan by the Islamic Academy of Plano, in the same hand, which is **another setting**: of 8,284 breaks, 404 on
  225 pages are elsewhere in it. Each of the 404 was then looked at on Qudratullah's own print: 398 are as DigitalKhatt has them. At five the
  print has the break a word away, in both scans of it, and is followed: page 280 row 12, 458 row 14, 461 row 14, 529 row 1, 547 row 1. At
  the last, page 235 row 3, the print divides a word (11:110) between two rows; our page keeps it whole, on the row where it begins. The
  short last lines of sūrahs are as wide as in the print, measured on its pages. Any rāwī's page may be read in either script, as with the others; the rukūʿ marks and the Indo-Pak pause signs stay those of the 13-line print.
- **Free text and scrolling** (the maintainer, 2026-12-26): beside the printed layouts, a free one with letters of any size, so that
  the words in a line follow from the size. By pages, every screen is filled and the next starts where it ended; the printed page's
  number is still shown. Pages or scrolling is a setting of its own, for every layout: the printed pages stand one under another with
  their printed lines, the free text runs on as one. The reader may set the line spacing, the width of the text, the printed page numbers in
  the margin and each āyah on a new line. How it was built, which waits for the maintainer's eye: it takes the place of the earlier "large
  text"; a new reader still gets the 15 lines by pages; a pinch changes the size in free text only; none of it is in a shared
  link. Drawing only: no reading changes. How it is done: [render.md](render.md), "The reader's shell".
- **Both sets of pause signs** (the maintainer, 2026-12-23): the app's own, the Madinah print's, and those of the 13-line
  Indo-Pak print, the reader's choice. How it was built, which waits for the maintainer's eye: the choice is a setting of its own, which a new page sets to its print's
  ("A page comes in its print's script", above), and the Madinah set is a new reader's. The second set is that print's as it stands on the scan, at the same words
  for all twenty ruwāt, though it is a print of Ḥafṣ (as with the rukūʿ marks): `data/layout/pause_indopak13.json`, taken from
  DigitalKhatt's text of a 15-line Indo-Pak print and held to the scan on every line. The two prints differ at 37 places, listed
  in the file with the page of each; there the scan is followed, but at the 15 where it has no sign the other's is taken (the maintainer,
  2026-12-26). Where a rāwī's count has no āyah end at one of the print's, its
  signs stand after the word; where his count has one and the print has its small ٥ (an āyah end of another count), his circle
  takes the ٥'s place. The print's word saktah at 18:1, 36:52, 75:27 and 83:14 is left out: it is Ḥafṣ's reading, drawn from the
  readings' data; at its four other places (7:23, 7:184, 12:29, 28:23) it is shown for Ḥafṣ alone (the maintainer, 2026-12-23).
  Drawing only. How it is done: [render.md](render.md), "The Indo-Pak pause signs".
- **Line breaks:** `data/layout/madinah15.json` from DigitalKhatt's per-line text, all 604 pages. DigitalKhatt's lines are kept
  on the 78 pages where KFGQPC's differ (decided 2026-12-05; the Ḥafṣ print sides with DigitalKhatt on most). How wide the lines of
  page 2 are is measured off the prints of Ḥafṣ and Warsh (2026-12-27): DigitalKhatt's even steps closed up its line of 2:2-3.
- **Justification:** a port of DigitalKhatt's justifier (`web/src/justify.ts`, MIT, pinned be4e771) with marked
  deviations on by default: `spaceFloor` 50, `silahPad` 60, `skipOverflow` (decided 2026-12-03).
  DigitalKhatt's exact fit stays selectable and byte-identical.
- **Text width, line pitch and word spaces** (2026-12-22; the values are the renderer's and wait for the maintainer's
  eye): `DEFAULT_TEXT_WIDTH` 17,500 units (DigitalKhatt's fit keeps its own 15,437.65), the lines at the print's own
  pitch, 0.109 of a line's length (`LINE_PITCH` 1,900), more on a phone so that fifteen lines fill it, and the white
  of a line shared out more evenly ([render.md](render.md), "The page's setting"). The space floor stays 50.
- **Rukūʿ marks** (decided 2026-12-03): for all twenty ruwāt, a view option off by default (`ruku=1` in the URL hash);
  a small ع over the āyah end and the print's margin ع with its three numbers; where a rāwī's count has no āyah end
  there, the mark stays after the same word. `render/ruku.py`, `render/ruku_marks.py`,
  `data/layout/ruku_indopak13.json`.
- **Ḥizb and sajdah signs** per rāwī from KFGQPC's eight prints: `data/layout/signs.json` (`render/marks.py`).
- **Whose sajdahs are marked is the reader's choice, for all twenty ruwāt** (the maintainer, 2026-12-25): the count goes by the
  reader's madhhab, not by the rāwī. As each muṣḥaf has them stays the default. Each school's relied-on view, from its own books
  (`data/layout/sajdahs.json`, with the pages): Ḥanafī 14 (Marāqī al-falāḥ 183-184; Radd al-muḥtār 2:575-576), Mālikī 11 (al-Kharshī
  2:97-98), Shāfiʿī 14 (al-Muhadhdhab 1:162; al-Majmūʿ 3:382), Ḥanbalī 14 (Kashshāf al-qināʿ 1:447-448). The place differs too: in
  Fuṣṣilat the Mālikīs' is the end of 41:37, the others' of 41:38; in Ṣād the Ḥanafīs' is the end of 38:25, the Mālikīs' of 38:24.
  **Ṣād has a sign of its own under the Shāfiʿī and Ḥanbalī counts** (the maintainer, 2026-12-26), at the end of 38:24: for them it is a
  sajdah of thanks, not one of the fourteen (al-Muhadhdhab 1:162; Kashshāf 1:447; al-Mustawʿib 1:212). No sign made for this was
  found: KFGQPC's prints sign it as the others, and U+08DB, the word السجدة, is the sign of all fifteen in DigitalKhatt's text of a
  15-line Indo-Pak print. So it is the app's own, the usual sign left empty, as the empty dot and diamond are beside the full ones
  (its look approved, 2026-12-26). **Al-Naml's is at 27:26 for every rāwī** (the maintainer, 2026-12-26), though for al-Kisāʾī's
  reading al-Shurunbulālī (184) and Ibn ʿĀbidīn (2:575) give 27:25: al-Ṭaḥṭāwī's relied-on view is the end of the āyah there too
  (Ḥāshiyah on Marāqī, 482). Drawing only. How it is done: [render.md](render.md), "The reader's shell", Sajdahs.
- **An option that cannot stand is dimmed, not refused** (2026-12-22): what the reader set stays, what is not set
  follows it, and a wajh that clashes with something set is shown dimmed; pressing it says what is in the way, with
  its pages, and offers to switch ([render.md](render.md), "The options panel").
- **The marks' colours** (2026-12-23): those that were faint on the cream page are darker, each in its own hue: idghām, ṣilah,
  hamzah, badal, idghām kabīr, taqlīl. Every mark has 3:1 or more; the imālah green stays. Ikhtilās is a darker brick, to stay
  apart from hamzah's orange.
- **The sūrah header** (2026-12-23; in ink since 2026-12-27): a double rule, a cartouche for the name and a star at each side. The look of
  the page (header, spacing, sizes) is open to change; a reading is not.
- **Rukūʿ margin** (2026-12-05): its top and bottom numbers are made smaller; the numbers at digitScale 1.3 are accepted.
- **Stops, the details** (ruled 2026-12-05):
  - al-Bazzī at لم / عم / فيم / مم / بم: the hāʾ al-sakt first (wafi 183; his print has the plain stop in the line).
  - The stops made only when tested or forced (مال، أيا ما، ويكأن، كأين) are offered on a tap. ويكأن: the whole word
    first. مال and أيا ما: either part for every rāwī (al-Nashr, as wafi 181 and 183 quote it). They are
    drawn on the tap only.
  - Yāʾāt al-zawāʾid: no boxed or circled yāʾ; on a tap the yāʾ that is not there at a stop is dropped (or shown).
  - A hāʾ al-sakt written in the rasm (كتابيه and its like): the open sukūn-style default for waṣl, the stop form on a
    tap. The page stays read in waṣl ("What a word becomes at a stop", below).
  - The open-tāʾ word list was to come from a sharḥ of al-Muqaddimah al-Jazariyyah. It is built from al-Budūr's places instead
    (`ha_tanith_open` in `data/statements/tags.yaml`; usul-model.md).
- **Justification** (decided 2026-12-05): the space floor stays; shortened letters added to the font is an idea kept for later; neither
  DigitalKhatt build is adopted.
- **Deploys** (decided 2026-12-05; by CI since 2026-12-17): push at the end of each reviewed step. CI publishes a push
  to main whose jobs pass, and nobody deploys by hand ([deploy.md](deploy.md)).
- **Stops** (decided 2026-12-05; the sign 2026-12-25): tap a word to stop on it: the word is redrawn in its stop form and the
  next word as a fresh start. Where the rāwī has a choice at the stop, the choice is on the card and only the chosen form
  is drawn. **One sign for every stop that changes a word:** a small filled triangle under a word that has more than one way to
  stop, a form of its own there, or an imālah or taqlīl that the word has not when read on (al-Kisāʾī's of a hāʾ with one way, that of
  20:4:6: the maintainer, 2026-12-26), on by default, with a setting of its own; it takes the place of the prints' circled signs.
  An ordinary stop (sukūn, rawm, ishmām, the ʿāriḍ's length) and a yāʾ zāʾidah dropped at the stop (above) have none and show on the tap.

- **Mobile apps wrap the web renderer** (decided 2026-12-07). The iOS and Android apps are shells around `web/` (one
  resolver, one shaper, one layout). No live API:
  the published readings stay the contract between the data and the apps, and the apps take what has changed from the site
  (by `index.json`'s hashes), so a change to the uṣūl or farsh tables reaches the apps by a rebuild
  and deploy, with no app rebuild. The path, which carries the schema's number, and the sync rule are written down in
  [packs.md](packs.md). Native shaping may come later for one platform without changing the files.
- **The shell is Capacitor** (decided 2026-12-07), without the Ionic UI framework for now (to be looked at again when
  the app's screens are designed). The app is a second entry point on the web reader (`web/src/app.ts`).
- **The shell was accepted on the simulator** (2026-12-07), and has been run on an Android phone since (2026-12-24 to 26). What is
  still to run on a device is in [STATUS.md](../STATUS.md) and [mobile/README.md](../mobile/README.md).
- **The app bundles the web build** (decided 2026-12-07), it does not load it from the site: the renderer (about 6
  MB: two fonts, HarfBuzz, JS) ships inside the app, so it opens with no network; changed readings come from the
  site at runtime, so a data correction needs no app release, and a renderer fix does. The site stays as the web app
  and the readings' host. Follows from it: an installed app keeps asking for the schema it was built for ("An old
  schema is removed", below).
- **The app ships with the readings of all twenty ruwāt inside, and syncs for updates** (decided 2026-12-07): the readings
  as built when the app was are the starting copy, so every rāwī reads offline from the first launch; a sync
  against the site's index then replaces whatever has changed since. Every page layout is inside (the maintainer asked for
  the 13 lines in the app, 2026-12-24; the 16 lines and the Indo-Pak 15 follow the same rule). There is one index for all of it, the stops, the signs
  and the verses of the rulings with it, and the app goes over to a new one whole or not at all: how, in
  [render.md](render.md#the-app-entry). A page keeps what it was opened with until the app is reopened. A change of the renderer
  still needs a new app.
- **The text is published once, for all the ruwāt and all the page layouts** (2026-12-27; the maintainer asked for a smaller site
  and app before the kubrā, and left the format open). Schema 6, `data/v6/` ([packs.md](packs.md)). Until then each of the three
  layouts held each rāwī's whole text again, with its stops and its signs: 15,218 files and 1,041 MB on a site that may have
  20,000 files, and the same in the app. Between two layouts 32 to 452 of a rāwī's 77,430 words differ, all by where a page
  begins or ends or by the key a word goes under, and at one place the twenty ruwāt have between them fewer than two forms on average. So a file
  holds a stretch of the text for all twenty, and a layout holds only its lines and what differs. The site is 366 files and
  57 MB. Nothing is left out: the publish puts every page of every rāwī together again with the reader's own code and fails
  where one is not the build's. The files are cut by the length of the text, so more ways of reading make them larger, not more.
- **An old schema is removed when a new one is published, until the app is stable** (the maintainer, 2026-12-27; it was to stay
  published, frozen, by a decision of 2026-12-07, which was meant for a stable app). An app built for the old one keeps reading what
  it holds, offline too, gets no more corrections, and says that it needs updating. `pack/v5/` went so when `data/v6/` came. Once the
  app is stable (the maintainer says when), the last build of a schema stays published for the apps that read it, and needs a
  home then: `build/` is not kept, and a deploy publishes only `web/public/`.
- **A page of the places where the books differ** (the maintainer asked for it, 2026-12-27, to have at hand for a teacher): `/decisions/`,
  not linked from anywhere and not indexed, but open to whoever has the address. Its entries are `data/reconciled.yaml`: what each
  source says with its page, what is read, and why. It says whose decisions they are, and gives no book's words. This file stays
  the record; an entry whose reading moves fails the check until it is read again.
- **One design for the site and the apps** (accepted by the maintainer, 2026-12-27): ink on white with one red, the readers
  shown by the letters the two poems give them, and every control in one margin that never covers the page. It is
  written down in [DESIGN.md](../DESIGN.md) and [design.md](design.md). The apps show the web app's screens as they are.
- **The name is Wujūh**, وجوه, and the mark a wāw (the maintainer, 2026-12-27). It is what is shown; the repository
  and the storage keys keep `al-mushaf`, so no installed app is lost. The site is at wujuh.app (bought by the maintainer,
  2026-12-28); the apps still take their readings from al-mushaf.pages.dev, since a bought name can lapse and be bought by another
  ([deploy.md](deploy.md)).

- **The two madhhabs of hāʾ al-taʾnīth** (the maintainer, 2026-12-23): the page keeps to the joined reading and
  draws no imālah of a stop, though al-Kisāʾī's print rings each such word; the triangle says a stop changes
  it. The stop draws it: "Stop here"
  puts the imālah sign on the letter before the hāʾ, and where the two madhhabs differ (wafi 158-160; budur 25-26) the
  card has a choice between them, the first by default. The one chosen is kept for the rāwī's other stops.
- **What a word becomes at a stop goes on the word card** (decided 2026-12-09, from Khalaf ʿan
  Ḥamzah's page 312, where the imālah of 20:4:6, 20:7:7 and 20:10:18 holds only at a stop: wafi 156). The page stays
  read in waṣl. One mechanism for everything that differs at a stop (imālah on an alif dropped in waṣl, Ḥamzah's waqf
  on a hamzah, a stop with hāʾ against the rasm), not a mark for each: the card of a word shows its stopped form or
  forms with their rules and pages. A setting draws the stops on the page: the next entry.
- **The page with its stops drawn** (the maintainer, 2026-12-24): a setting, off by default, that draws the stop forms at every
  āyah's end, or there and at every pause sign that allows a stop. Which signs do is read off these pages, provisional, for the
  maintainer to look over. The Madinah print's: م must stop, قلى stopping better, ج allowed, صلى allowed though joining is better;
  not لا (the Aseem print, "علامات الوقف", 608; al-Ḥamad, Sharḥ al-Muqaddimah al-Jazariyyah, 572; al-Muyassar 133). The Indo-Pak
  print's: م, ط, ج, and ز, for which there is a reason though joining is better (al-Qāriʾ, Qawāʿid al-tajwīd, 114; al-Ṭayyār,
  al-Muḥarrar, 273-274); قف, where a stop is liked (Daryān, al-Tabyīn, 565-566); ق, where some said to stop, and صلى (Sulaymān,
  Durūs al-tajwīd al-mukhtaṣarah, 33); and ص (the maintainer, 2026-12-24; left out until then), for one whose breath runs out, who
  then reads on without going back, as at 2:22:7 (al-Ṭayyār, al-Muḥarrar, 274; al-Qāriʾ 115): one page allows it at need and not
  by choice (Ṭāhir al-Jazāʾirī, Tawjīh al-naẓar, 846), another counts it a kind of kāfī (al-Marʿashī, Juhd al-muqill, 230). Not
  سكتة and وقفة, which keep the breath (Sulaymān 33). The three dots are one stop of two places: neither is drawn, the reader taps
  the one he wants. A stop is drawn by its default way, or by the one chosen for all the reader's stops; an āyah's end is a stop
  whatever sign is over it. صلى, ز, ق and ص allow a stop without leaning to it, so they have a switch of their own under All stops, on by
  default (the maintainer, 2026-12-24): off, they are read on. A word with one of them beside a sign that does lean to it, as ج with ز, is
  stopped on either way.
- **A page end on a verse end is read joined** (the maintainer, 2026-12-12), like any other verse end inside a page:
  the page's last word is read before the next page's first word and that word after it, in the same sūrah. A sūrah's
  last word stays unjoined. So a joining rule across the page break shows. With it (the maintainer, the same day): the
  packs carry a stop reading only for a sūrah's last word; the stop of any word the reader taps is in the stop data
  ([packs.md](packs.md), "Stop data").
- **A tap never turns the page** (the maintainer, 2027-01-01): a tap on a word opens its card wherever it is; the edge
  tap made the first and last word of most lines unopenable by a tap. Swipes, keys and the margin's controls turn.
