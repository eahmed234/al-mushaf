# The uṣūl model: the engine

This is the design of the engine (`engine/`): what render, the checks and the tools read. Rulings on readings are in
[decisions.md](decisions.md), open questions in [STATUS.md](../STATUS.md).

## 1. Why

The kubrā (Ṭayyibah) adds ṭuruq, taḥrīrāt and new rules. Ḥafṣ's are in, as an experiment nobody has ruled on (§9); the others' wait
until the maintainers have studied the book. The goal is that each addition is data with a small computed diff.

**The test for this design:** a new ṭarīq, taḥrīr, wajh or rule can be added without re-reading twenty ruwāt over 114
sūrahs to prove nothing else moved.

## 2. What the design avoids

A change must be provable without reading twenty ruwāt over the whole Qurʾān again. Four things would break that, and
the layers below rule each out:

- Rules that pattern-match the whole Qurʾān and name readers: a change to a detector could then move any word of any
  rāwī.
- A unit of choice defined in code: each finer distinction a book makes would be an engine change.
- Detection that reads Ḥafṣ's ḍabṭ: farsh text written in it would hand the detectors inputs they never saw.
- A place exception that can be written in several ways, or a mark recovered by comparing the text before and after.

## 3. What the books add (shapes for the kubrā; only the waqf of Ḥamzah is built)

These are the shapes the data must be able to hold, not rulings (`python3 tools/book.py rawd PAGE`, `muradi PAGE`; the
pages were read from OCR text not checked against the PDFs). No value from them is entered.

**Kubrā, from al-Mutawallī's al-Rawḍ al-Naḍīr (`rawd`).**

| The book has | Pages | So the model holds |
|---|---|---|
| Ṭuruq as a tree: rāwī → ṭarīq → sub-ṭarīq → book and reading chain; about a thousand, from 37 books | rawd 133-134, 41, 67 | sources (book + chain) as the unit, in a tree under each rāwī |
| A wajh attributed to a list of books; a restriction derived by intersecting such lists | rawd 185, 336 | attributions as the data; restrictions computed |
| Restrictions stated outright in the naẓm (one wajh requires, excludes or is confined to another) | rawd 172, 179, 394 | authored implications, used to check the computed result |
| Numbered awjuh at a place | rawd 176, 185, 287 | test oracles |
| Muḥarrirūn who differ, and hedged attributions | rawd 172, 234-235, 336, 394 | an authority and a certainty on each attribution; the muḥarrir followed is an option |
| Sakt in graded scopes (Ḥamzah, Idrīs, Ibn Dhakwān, Ḥafṣ) | rawd 206, 287, 336, 394 | ordered scope values, not a switch |
| Al-Azraq's badal split by whether the hamzah is intact or altered | rawd 234-235 | a statement splittable by a tag, as data |
| The waqf form on a hamzah, and farsh khulf, bound to waṣl choices or to the ṭarīq | rawd 176, 287, 336, 394 | waqf forms and farsh variants in the same relation as the uṣūl |
| Rules the engine lacks: takbīr, ghunnah in lām and rāʾ, madd al-taʿẓīm, tawassuṭ of lā, hāʾ al-sakt for Yaʿqūb, rawm required at a stop | rawd 172, 176, 179, 185, 206 | new rule families, each with statements |

**Waqf of Ḥamzah, from al-Murādī (`muradi`)**: the kinds of takhfīf (tas-hīl, ibdāl, naql, ḥadhf that follows the rasm);
two madhhabs (by taṣrīf and by rasm, muradi 71-72); hamz initial, medial or final; a sākin hamzah in nine classes and
a mutaḥarrik after a mutaḥarrik in nine (79, 102); the three lengths of the ibdāl after an alif (94); al-Jaʿbarī's rule
for when rasm and qiyās agree (125); counts built as products of takhfīf × stop mode × length, with forms that sound
alike merged (199, 221); two hamzahs in a word as a product within one madhhab, the mixed product doubted (225-226, 47);
the waṣl choice on an earlier hamzah multiplying the count (224); about fifty worked masāʾil (185-232). [§6](#6-waqf-of-ḥamzah)
builds this.

## 4. The principle

**The text of a word depends only on parameters local to it. A ṭarīq never changes how a parameter acts; it only
restricts which combinations of parameters are valid.**

So text and validity are separate problems. Adding a ṭarīq or a taḥrīr touches validity alone and cannot move a letter.
Adding a wajh touches a known list of sites. Only a new or corrected rule can change text, and its effect is a diff of
one table that does not depend on the rāwī.

## 5. The layers

| # | Layer | Is | Names a rāwī? | Where |
|---|---|---|---|---|
| 1 | Base words | built from the spine at run time | no | `base.rs`, `decode.rs`, `seg.rs`; tags: `patterns.rs`, `data/statements/tags.yaml`, `lexicon.yaml` |
| 2 | Variants | built from `data/farsh_text` at run time | by reading group | `variants.rs` |
| 3 | Rules | Rust code, in strata | no | `rules/` |
| 4 | Statements | data, edited by hand | yes | `data/statements/`, `statements.rs` |
| 5 | Relation | data, edited by hand | yes | `data/relations/`, `relations.rs` |
| 6 | Ḍabṭ writer | Rust code | no | `write.rs` |
| 7 | Boundary signs | data, from the spine | no | `seg.rs` (`Boundary`), `data.rs` |

The files are in `engine/src/`. Above the layers, a few turn them into the engine's answers: `span.rs` (the passage a
rāwī reads: slots, stop, farsh selection, context word), `choices.rs` (the choice keys of a passage, the default
selection, ties, refusals, stop forms), `words.rs` (a reading's words with the rules that made them, which the page view draws from) and `api.rs`
(the questions the apps, checks and tools ask; [api.md](api.md)). `stops/` has the readings at a stop: `unread.rs` (the
rules a stop drops; the audit asks it too), `reads.rs`, `plan.rs` (a page's stops), `format.rs` (the file) and `checks.rs`.
`record.rs` and `recorded.rs` are the record of all readings. `data.rs` reads the data files and `text.rs` holds the mark
constants.

**A new key** is a name in `vocab.rs`, its entry in `data/statements/keys.yaml` (what it is of the reading: table, values,
where it is a choice) and its arm in `keys.rs` (what the code that reads its rules makes of it: the family, the madd sign,
whether the page draws a bar, what a stop lists, whether the record has it). The `match` there has no arm for the rest, so
the engine does not compile until the key has one.

**A choice that is not read** is `NotRead` (`choices.rs`): `Refused`, where the relations do not allow the values together, or
any other error. The proof, the packs and the audit tell the two apart by it; the library answers with its text.

### 5.1 Base words

Each spine word is decoded (`decode.rs`) into **segments** (`seg.rs`, `Seg`): one written letter with the rasm letter it
stands on, the sound it carries and its tags; the small letters drawn inside a cluster (a small alif, a high yāʾ or
nūn) are segments of their own. The rasm letter stays on the segment through every rule: the rules, the waqf of Ḥamzah
and the writer all need it. A base word is Ḥafṣ's word with his uṣūl un-applied for the families whose ḍabṭ the rules
write:

- no madd sign on a letter (a sign on a hamzah, أٓ, stays: it writes the alif after the hamzah for every reader, and is drawn as the prints have the form, with no maddah: [render.md](render.md));
- no ṣilah letter after a pronoun hāʾ;
- a yāʾ al-iḍāfah neutral (no vowel, no sukūn, no sign), and a neutral yāʾ added where Ḥafṣ drops it, so that dropping
  is a value like the others;
- a final nūn with sukūn and a closed tanwīn, and no shaddah on the next word's first letter from a nūn or tanwīn; the
  idghām stratum writes these from the next word as the reading has it;
- no pause or sajdah sign (§5.7).

A **tag** is a fact about a letter, never about a rāwī (`seg.rs`, `tag`, lists them). Three sources: the word's own
segments or a pattern over its written clusters (`patterns.rs`; its known faults: §9); a place list a table gives
(`data/statements/tags.yaml`); a word list (`data/statements/lexicon.yaml`). The imālah class of a word is a tag on
the letter that takes the sign.

**Proof:** Ḥafṣ is an ordinary rāwī here. His values applied to the base words and written by the writer give the
spine back. `engine/tests/words.rs` holds it: every word of the spine and every farsh text decodes and writes back
(`every_word_comes_back`), and Ḥafṣ's reading of chosen passages is the spine (`hafs_reads_the_spine`).

### 5.2 Variants

A farsh place replaces the segments of a base word for a group of readers. Each group's text in `data/farsh_text` is
decoded once, by the same decoder as the spine, and un-applied the same way, so no rule sees a spelling convention. A
variant can be lexical: where two groups of a place differ only in a mark a rule owns (6:90:6 with and without the ṣilah,
9:36:6 with and without the madd), the variant is itself the choice and the rule is blocked there.

A text that cannot be loaded without a guess is listed in the engine's `problems` (none today) and is read bare. A text is checked by the decoder as it
is loaded, never read for signs.

### 5.3 Rules

A rule is a pair of Rust functions: `find` lists its sites in one word, `act` applies one value and returns the
segments it touched, so marks are exact and nothing is diffed. A rule:

- never names a rāwī and never reads a place list; its parameters come from the statements, through the reader that
  `run_stratum` asks for each site's value (`rules/mod.rs`);
- reads its own word, the next word as the stratum before left it (most rules its first segment; the naql and the two
  hamzahs across words, the idghām the whole word), the word before as its own stratum left it (`Ctx::prv`: the naql's
  tanwīn before, the waqf stratum's class) and whether the boundary after its word is a stop or a join (`rules::Ctx`:
  `stop`, `joined`, `sura_end`); it writes its own word and the next, the next only through the stratum that owns the
  mark;
- runs in a fixed stratum. A rule may read what earlier strata left, never another rule's choice.

Rules are code. A rule language in YAML would be a second engine to maintain.

| Stratum | Rules | Module |
|---|---|---|
| a | word shape: the three madd keys that change no text (`lin_hamz` and `madd_lazim_haraka` first; `madd_arid` last, once the last letter is settled: none where the last letter read, a silent alif passed over, is sākin in the reading itself or is a madd letter (a yāʾ zāʾidah kept at the stop, a wāw before a silent alif), nor where no stop on the rasm leaves a madd letter before it), yāʾ al-iḍāfah, the ṣilah of the hāʾ and the mīm, the plural pronoun's hāʾ and mīm, the yāʾāt al-zawāʾid | `rules/madd.rs`, `rules/pronouns.rs` |
| b, b2 | hamz inside a word (ibdāl of a sākin hamzah, two hamzahs, the article's naql, the single hamzah's changes, sakt of the openings), then across words (naql into the word before, two hamzahs of two words) | `rules/hamz.rs` |
| c | idghām: the agreed idghām of two like letters where the reading's word before ends otherwise than Ḥafṣ's (wafi 134-135: the doubling of Ḥafṣ's text, tag `merged_before`, goes after a vowelled letter; a sākin letter merges into its like, or into the second of a near pair wafi 134 names, `saghir_letters.yaml` `agreed`), the ḍabṭ of a final nūn or tanwīn (and of a nūn sākinah before غ or خ inside a word: Abū Jaʿfar's ikhfāʾ there, `dabt` = `ikhfa_ghayn_kha`, idah 138; the word's record names it where the two are read joined, and places it on no letter: `marks: false` in keys.yaml), iltiqāʾ al-sākinayn, al-Sūsī's idghām kabīr, idghām ṣaghīr inside one word and across two words (`saghir_letters.yaml`; its `openings`: the ṣād of 19:1:1 into 19:2:1), Khalaf's idghām without ghunnah | `rules/idgham.rs` |
| d | imālah: one rule for every imālah category (fatḥ, taqlīl, imālah), al-Kisāʾī's letter before hāʾ al-taʾnīth at a stop among them | `rules/imala.rs` |
| e | madd, computed last from what is left: muttaṣil, munfaṣil (a ṣilah letter included), lāzim (its līn letter, the ʿayn of 19:1 and 42:2 and Ibn Kathīr's 28:27, 41:29, by a key of its own with two lengths: `madd_lazim_lin`, wafi 81), badal (its sites are found; nothing is drawn); then the rāʾ and the lām | `rules/madd.rs`, `rules/ra_lam.rs` |
| f | the waqf of Ḥamzah and Hishām (§6) and the stops the books state for a word, on the stopped word only | `rules/waqf.rs`, `rules/rasm.rs` |

**A stop on a sākin hamzah:** the hamzah sākin inside the word is read at a stop by the keys of waṣl (`ibdal_sakin`,
`_ayn`, `_lam` and their listed places: wafi 99-101, idah 102-104, budur 17; `ibdal_idgham`: Abū Jaʿfar's رؤيا in its
seven places, the wāw made a yāʾ and merged, idah 104, budur 160, 187); Ḥamzah's and Hishām's stop on it is their stop
forms' (§6). A hamzah sākin only at the stop is no site of these keys (idah 103).

**A stop inside a passage:** the word after a stop is still in the passage (`Passage`), but a rule that reads it as
joined finds no site on the stopped word: `find_ghunna`, `find_ha_jam` (the mīm sākin, the hāʾ as before a sākin: wafi
51-52) and `ya_case` check `Ctx::stop` as the others (idghām kabīr and ṣaghīr, iltiqāʾ, naql, sakt, two hamzahs across
words, the ṣilah of the mīm) already did. Written at a stop as in waṣl, by the muṣḥaf's writing of an āyah's end, and
so at any stop: the ḍabṭ of a tanwīn or nūn, the munfaṣil's sign, the ṣilah of a hāʾ between two mutaḥarriks and of a
listed hāʾ (`tests/test_stops.py`).

**Writing a changed hamzah on the rasm** (decisions.md, "The same rule in waṣl"): where a waṣl rule reads a hamzah as a
letter its rasm lacks (the second of two hamzahs across words made a wāw or yāʾ; a seatless sākin hamzah made a madd
letter), `as_letter` (`rules/hamz.rs`) writes it as the stop forms do (2a in §6): the seat kept with the small letter over it, or a
small letter in the hamzah's place. The small letter over a seat is no madd letter (`madd_letter` in `sound.rs`).

Where one rule depends on another it reads the segment state the earlier strata left: a ṣilah letter before a hamzah
blocks naql and sakt because the ṣilah stratum has already run; isqāṭ of the first of two hamzahs leaves a munfaṣil
because the madd stratum sees the word as it is.

**A madd letter before a changed hamzah** (wafi 94-95, idah 112-113; statements in `madd_mughayyar.yaml`). The madd stands
for the hamzah that was there, the qaṣr for its change. Two keys, because the page orders the two by the cause:
`muttasil_tashil` before a hamzah eased (إسرائيل, كائن, اللائي, the first of two like hamzahs across words), the madd first;
its rule is still named a muttaṣil (`cat: muttasil` in `keys.yaml`), with a choice the ordinary muttaṣil's does not reach;
`muttasil_isqat` where the first of two like hamzahs is dropped, the qaṣr first. The second takes `as_munfasil` (the
letter is left to the munfaṣil's rule) or `tawassut` (the rule `isqat` writes the sign and the munfaṣil's rule passes the
letter by), so a tawassuṭ of the munfaṣil gives the tawassuṭ alone with no row to refuse it. For the first the tie is a
row: `munfasil_muttasil_tashil` in `implications.yaml`. The hāʾ of tanbīh before an eased hamzah is a munfaṣil (wafi 236).

**Joining.** A rule that joins a word to the next reads `Ctx::joined`: not at a stop and not over a sūrah's end. A
passage that runs over a sūrah's end (a page) reads the last word unjoined by default, for every rāwī (decisions.md,
"No joining rule crosses two sūrahs", "The way between two sūrahs is an option").

**Between two sūrahs** (`joins.rs`, `data/statements/bayn_suratayn.yaml`; wafi 45-50, idah 49-52, budur 13-15): the way is a
choice of the whole passage, as a `farsh:` choice is (`is_part` in `choices.rs`): `bayn_suratayn`, and
`bayn_anfal_tawbah` after al-Anfāl. `span.rs` puts it on the passage (`Passage::join`, a sūrah's last word → how it is
read on) and `Ctx::sura_end` asks it. Two ways change a word: `wasl` (no `sura_end`: the two words are joined and every rule across words holds) and
`basmalah_wasl` (the last word meets the basmalah's bāʾ). The three ways of a stop or a sakt leave the page as it is. The
way that joins the basmalah to the sūrah before it and stops there is barred and is no value. Ḥafṣ's run that a reading is compared with
is read joined at the same words, though he has no such way (`hafs_run` in `choices.rs`). Whether a reading that starts
at a slot opens with the basmalah is `basmalah` in `joins.rs`: an answer, drawn nowhere.

**A start** (`starts.rs`, `data/statements/starts.yaml`): a passage that begins on a word reads it as the rules leave it with
no word before it, and that is his start except at the words the file names (al-ūlā 53:50, al-ism 49:11, a vowel moved
onto the lām of al-, a sākin hamzah after hamzat al-waṣl, and the readings only the word before brings). A form of a start sets
values at the word before the reader's choice (the choice key `start:<key>@<slot>`), or reads it as another rāwī does
(`start:as@<slot>`), or writes it; no passage asks one by itself. `Engine::starts` gives a slot's forms, the first the
default; `Engine::resumes` where he starts again after a stop he does not go on from (wafi 181-183, idah 155, 157).

**The verse count** is the reading's, not the rule's: `Passage::ras_ay`, set from the `count` statement (Warsh's Madanī,
Abū ʿAmr's Baṣrī, the Kūfī otherwise).

**The hāʾ al-taʾnīth at a stop** (wafi 157-160, 180; budur 25-26) is the reading's too: `Passage::ha_tanith`, set from the
`waqf_ha_tanith` statement (al-Kisāʾī's two ruwāt), so the rule has no site for anyone else and nobody else's reading
moves. The word's class is a tag on the letter before the hāʾ (`ha_tanith:<class>`, `ha_tanith` in `patterns.rs`; the letters
in `lexicon.yaml`, the words with an open tāʾ in `tags.yaml` `ha_tanith_open`), and the class is the key:
`imala_ha_tanith` where both madhhabs tilt (imālah), `imala_ha_tanith_all` where only the madhhab of every letter but the
alif does (fatḥ first: the first madhhab is the default, the second an option; decisions.md, 2026-12-20).

**A stop the books state for a word** (`rules/rasm.rs`; wafi 204, 295, 301, 363, 375; idah 230): where a rāwī stops on something other
than the word as read (Qālūn's hamzah at 33:50, Ibn Kathīr's yāʾ in هاد), or in two ways, `span.rs` puts the forms on
the passage (`Passage::rasm`), as it does the hāʾ al-taʾnīth. The rule `waqf_rasm` (stratum f) writes the one chosen. The
chapter on stopping on the rasm (wafi 179-183, idah 145-158: hāʾ for an open tāʾ, hāʾ al-sakt, a stop on a part of the
word) gives its forms in the same way, written from the word as read by `data/statements/waqf_rasm.yaml`; so do the stop
on اللائي in three ways (wafi 342-343, idah 113), each naming its own length, so that the word then has neither a madd
ʿāriḍ nor a `muttasil_tashil`. They are
stop forms like the hamzah's: each has a label (`waqf_rasm` in `data/labels.yaml`), the reader chooses with the `waqf` key,
and the packs' stop data carries them with no change of schema. A word that has both kinds is refused. The farsh places'
come from the `stops` of the farsh files ([data.md](data.md#farsh_textsssyaml)).

**A reading that is not stopped on** (`joined_only` of `waqf_rasm.yaml`): Warsh's ibdāl of أرأيت and أفرأيت is read joined alone, and
a stop has the tas-hīl (budur 194, 227, 345; al-Dānī's leave, which wafi 85 reports, is not taken). At a stop on the word `Engine::read_at` leaves it out, so
it is not offered; chosen for the passage, it is not refused, and the stop reads his first of the others.

**The end of a stopped word** (`ends.rs`; wafi 79-83, 173-179; budur 15, 19, 24; idah 85, 145): sukūn, ishmām and rawm, and
the length of the madd or līn letter before the last. It is no rule and no key: `Mushaf.stop_ways` reads it off a run whose
word is stopped on, and only the stop data asks it ([packs.md](packs.md), "Stop data"). The cites, the words whose last
kasrah is not their own and those whose hāʾ has a vowel in waṣl only are in `data/statements/stop_ends.yaml`. The madd's lengths are
`madd_arid`'s, in its order; where the madd letter is Warsh's badal none is under the badal's own, and rawm keeps it (budur 21-22, 59),
and `Choices::ways_by_badal` gives the ways by each of its lengths. A stop on a word that opens with two hamzahs asks the keys of waṣl;
`hamzatayn_waqf` is asked at the two words tagged `hamzatayn_stop` alone (wafi 85).

**What is left of a merged letter's vowel** (`rules/idgham/ends.rs`, stratum c, after the idghām kabīr; wafi 65-67, 80, 350): the
merge tags its letter `kabir:<vowel>`, and one key is asked by the vowel it lost and the letter before it. The seven keys
write nothing (`record.drawn: false`) and get no bar (`bar` in `keys.rs`). They are al-Sūsī's choices; Ḥamzah's
merged tāʾ has one way, so a record and no choice; for any other rāwī the value is `none`, the key's `absent` in keys.yaml,
which `keeps` in `choices.rs` turns into no choice and no record.

**The rāʾ and the lām** (`rules/ra_lam.rs`; wafi 161-173, idah 146-147). The rules `tarqiq_ra` and `taghliz_lam` are the last of
stratum (e): they read every letter, vowel and tilt as the word is read, and write nothing. A site is only where the
readers part or a wajh may be chosen: Warsh's rāʾ after a yāʾ sākinah or its word's kasrah, his lām after ṣād, ṭāʾ or ẓāʾ,
and the few words all readers read in two ways (firq; miṣr and al-qiṭr at a stop). The shapes that stop the cause (a
prefix's kasrah, a letter of istiʿlāʾ between or after) are in the code, the words the page names (Ibrāhīm, dhikran …) in
the statements. Three points of the design:

- keys.yaml `only_where: differs`: a site is kept (`keeps` in `choices.rs`) only where the reader has two wujūh or his one is not
  Ḥafṣ's, so the eighteen who read as he does carry no record.
- The lām before an alif from a yāʾ has no key: with taqlīl the rule finds no site (a tilted lām), so the imālah's
  choice gives taghlīẓ with fatḥ and tarqīq with taqlīl (wafi 172).
- The last lām has two wujūh at a stop alone: the tag `lam_stop`, which `span.rs` leaves only on the stopped word.

The ruling of every rāʾ and lām, for any reader, in waṣl and at a stop with sukūn or rawm, is asked and never recorded:
`Mushaf.letters(rawi, ref, choice, stop, rawm)` (`letters.rs`) gives each letter's wujūh with their pages.

### 5.4 Statements

One shape for everything a book says about a rule: a statement has an `id` (the choice key), a `rule` (a key a rule
asks, or `table:<name>`: every key of that table), a `where` selector, `values` per rāwī (the first is the default) and a
`cite`. The schema is in [data.md](data.md#statements).

- **Most specific wins.** A place beats a lemma, a lemma beats a tag, a tag beats the empty selector; a key's own
  statement beats its table's. Two statements of equal rank on one site are an error, and the
  validator checks every site a selector names.
- **Exceptions have three verbs:** replace the input (a variant, layer 2); set a parameter at a selector (a statement);
  trigger or block a rule at a selector (a statement whose value is on/off). Where a listed entry and a case of the
  same table meet at equal rank, the statement is split so that no two are of equal rank on one site.
- **The statement id is the choice key.** Packs and saved choices hold these ids, so an id is not renamed. A finer
  distinction is a new statement with a narrower selector, perhaps a new tag: no engine change, and the text is
  identical until its values differ.
- **Edited by hand, and checked.** `data/statements/` is the authored record: to change what a rāwī reads, edit the
  statement and cite the page. `python3 -m mushaf_model.validate` (stage `statements` of `tools/check.py`) fails on an
  unknown key, rule or rāwī, a value a key cannot take, a slot not on the spine, a statement with no cite and two
  statements of equal rank on one site ([data.md](data.md#statements)). What a table stated that no key takes is kept in
  the statement's `unread`, and never read (the engine gaps of §9).
- `keys.yaml` also carries what the choices need as data: the order in which a span lists its keys (`order`), the
  record's table and case (`record`, named in `cases.yaml`), which keys belong to the stop's hamzah and which keys the
  packs do not show (`hidden`).

### 5.5 The relation

What may be read together, over statement values. Three kinds of row (`data/relations/`):

1. **Ways** (`sources.yaml`, `engine/src/ways.rs`), for a reading beside the twenty: each way (book + chain) with what it gives for every
   option the ways differ on. A choice stands where one way gives all of it, so the restrictions follow and nobody writes them. The ways
   themselves are judged, never the combinations they allow. A way that is silent on an option has the default there. What is refused
   is named by a smallest set of the choices not at their default that no way gives. The rāwī's own implications are not taken over:
   the ways stand in their place. Built for `hafs-tayyibah`; the twenty have one source each and no row. The rulings al-Rawḍ states
   outright are the test of the data (`engine/tests/ways.rs`).
2. **Implications** (`implications.yaml`): "this tuple of values may be read together", each row with its page. Warsh,
   al-Sūsī, Khallād, Qālūn and al-Dūrī ʿan Abī ʿAmr have enforced rows (Khallād's: his sakt_al against the stop form of the
   hamzah after lām al-taʿrīf, and against the ṣād of 1:6:2, dabba 162);
   Khalaf's is not enforced. With his ways entered they would become checks on the computed result.
3. **Equalities** (`equalities.yaml`): choices that move together. `tied` (a finer case follows the
   category it refines where the span offers both the same values), al-Budūr 65 (the stop form's tas-hīl derivations
   take one length), and the model's own ties, rows with a `decision` (`tie:qalun_silah_mim`: Qālūn's ṣilah of the
   mīm is one choice, wafi 51).

Farsh variants and waqf forms are values like any other, so both can be bound here. The stop form's derivations are
positions in a row (the waqf seam of §6). Ordered values ("at least", "no longer than") are not built: no constraint
needs them yet.

**Scope.** `Relations::check` judges a selection. The default is `Scope::Reading` (`scope="reading"`): validity is
a property of the whole selection, with the rāwī's other keys at their defaults, even on a page where only one side
of it occurs (decided 2026-12-08). `Scope::Span` is the narrower rule (a row binds
only where the span holds every key it names). One read is judged in span scope, because the packs read their
tables through it. The whole-reading verdict is carried in each rāwī's catalogue (the `relations` field) and judged by
the web (`readingConflicts` in `web/src/options.ts`); see [packs.md](packs.md) and [render.md](render.md).

### 5.6 The ḍabṭ writer

Segments → printed text and marks, in the KFGQPC Madinah ḍabṭ the spine is written in. `write.rs` is the only file
that knows which code point draws which state (`decode.rs` takes its tables from there). The KFGQPC comparison
(`checks/api.py`, figures in STATUS.md) stays as the external check.

A hamzah with a kasrah on a kashida that has the small yāʾ too (Nāfiʿ's النبيئين) is written below, the yāʾ having the place
above: `hamzah_under_small_ya` (`choices.rs`), on the words once the rules before the stop have run. The farsh texts write
such a hamzah above, as every other on a kashida.

### 5.7 Boundary signs

Pause signs and sajdah signs are not part of a reading: they differ between prints (the 13-line prints place more stops)
and sajdah places differ by madhhab. What stands at the boundary after a word belongs to no letter (`Boundary`): the
writer is given it, and base words, variants and rules carry none. The only source today is the spine (`Data::sign`),
which is KFGQPC's Ḥafṣ. What a rule may need is whether the reader stops, which is the passage's (`Ctx::stop`), not a sign.

## 6. Waqf of Ḥamzah

`rules/waqf.rs`, stratum (f): after madd, on the stopped word only, for Ḥamzah's two ruwāt and Hishām. Which hamzahs a reader
changes is a parameter (`waqf_hamz`: none, final, all), a statement, not a rāwī in the rule. Under `final` a hamzah
after an alif before the alif of a fatḥ tanwīn (دعاءً) is medial and left (wafi 114, 117).

1. **Classify** each hamzah after the word's first letter from its segments (`Hamzah`): position, own vowel or sukūn,
   what precedes it (alif, a sākin, a vowel), its rasm seat, made medial by a zāʾid letter. The classes are the book's
   (muradi 72, 79, 102). A class `initial` covers a stopped word that opens with a hamzah after a sākin (Khalaf's naql,
   wafi 105-107). Its naql writes the word before too, by the function that writes Warsh's (`take_vowel` in `rules/hamz.rs`): the
   vowel on the sākin, a tanwīn as it was (decisions.md, "The word before a stop by naql is written with the vowel"). The vowel is
   that of Ḥamzah's own hamzah, at the fourteen places where his text is no measure too (`NO_TWIN` in `engine/tests/stops.rs`). Which of the letters و ف ب ل ك س before a hamzah are zāʾid is read from a table,
   `data/statements/zaid_letters.yaml`, by word form (`word_form` in `rules/waqf/hamzah.rs`): a root letter written the same (the بئس,
   سأل, فئة kind) does not make the hamzah medial, so it gets no taḥqīq (wafi 122; muradi 74, 144); a form the table
   does not list is refused, and the validator lists every such form of the spine and the farsh texts. The same file
   says which wāw or yāʾ before a hamzah (a madd letter) is zāʾid (wafi 115). A sākin hamzah after hamzat al-waṣl, the
   word before ending in a vowel (read joined: `prev`), is medial as after a zāʾid letter, after that vowel (wafi 123;
   muradi 159-160). A hamzah is final when only unread letters follow it: a silent alif (after the wāw of the plural),
   the fatḥ tanwīn's alif, a small wāw or yāʾ. Before the fatḥ tanwīn's alif it is final for Ḥamzah's forms but not for
   Hishām, who keeps it (budur 24; wafi 114). A read alif after it keeps it medial (رَءَا، تَرَٰٓءَا، تَبَوَّءَا، وَنَـَٔا: budur
   107, 150, 188, 232; wafi 114, 116), so Hishām keeps its taḥqīq and Ḥamzah eases it; al-Murādī's rasm branches
   for these words (muradi 109, 213-220) are not taken (decisions.md 2026-12-16).
2. **Derive**: each class yields `Derivation` records, each a madhhab (qiyāsī q, rasmī r, or both), a takhfīf, a stop
   mode (iskān, rawm, ishmām) and a length. The modes a result allows are one function (`Mode::of`), the lengths another
   (`Mode::lengths`, both in `rules/waqf/derive.rs`). Al-Jaʿbarī's rule (muradi 125) settles the madhhab: a class with no rasmī derivation is both madhhabs'.
   A derivation that recurs carries its pages (muradi 94, 221). A final hamzah after an alif has its ibdāl at three lengths,
   each with a label (wafi 114-115), and so has the rasm's letter there, with sukūn and with ishmām (budur 91-92, 209). The order is the rulings of 2026-12-12 (decisions.md,
   Reading rulings) and of 2026-12-28: a sākin hamzah after a zāʾid letter or after hamzat al-waṣl has its ibdāl alone; in يومئذ
   and حينئذ the takhfīf comes first and the taḥqīq after it; after a zāʾid wāw or yāʾ the idghām alone; the wāw of رؤيا
   merged into the yāʾ a second form (`idgham`) after the ibdāl, and رئيا's and تؤوي's like letters the same (wafi 117). After the article the taḥqīq stays first (the
   rulings do not name it); a vowelled hamzah after a zāʾid letter (ruling 3, هؤلاء
   included, and the hamzah of istifhām: 2026-12-26, wafi 123; budur 20) is ordered per rāwī by the statement `waqf_zaid_order` (`data/statements/fixed.yaml`, read by the rule
   `waqf_order` and passed on as the stop's `order`): taḥqīq first for Khalaf, takhfīf first for Khallād and Hishām, as the
   Ḥamzah print's key has it (p. 615; decisions.md 2026-12-16). يومئذ keeps the takhfīf first (the
   print gives it one sign: p. 72). The qiyās's forms come before the rasm's, but where `waqf_madhhab_order` (the same
   file; the rule `waqf_madhhab`, passed on as `madhhabs`) says `rasm_first`: Khallād at the eleven places of huzuwan, the wāw and then
   the naql (wafi 204-205; budur 34 has the naql first; the Ḥamzah print divides the two ruwāt, pp. 10, 300), not at 112:4 (p. 604).
2a. **Write** a stop form keeping the rasm (decisions.md, "Stop forms keep the rasm"): a hamzah changed into its own
   seat's letter is that letter; into another letter, the seat stays bare (a yāʾ seat dotless, ى) with the small
   letter over it (`on_seat` in `rules/waqf/derive.rs`: wāw U+08F3, yāʾ U+06E7, alif U+0670); with no seat, a small letter in its
   place (a small alif, or the own-base ۥ ۦ with its vowel; a kashida hamzah takes the kashida and a small high
   letter). Tas-hīl keeps its seat with the dot (و۬ ي۬; on an alif U+06EC, and U+065C below it for a kasr hamzah,
   `alt::DOT_BELOW`); with no seat, the dot on a kashida as before. Where naql, idghām or ḥadhf drops a wāw or yāʾ seat, the
   seat stays with the round zero (written, not read; print pp. 10, 300). The test `every_stop_form_keeps_the_rasm`
   (`engine/tests/stops.rs`) checks it: the form's
   rasm letters (ى as ي, small letters left out) are the word's, but for the alif after a fatḥ tanwīn (muradi 204-205).
2b. **Keep the imālah** of a hamzah that the stop changes: on tas-hīl the dot keeps it (رٜـٜ۬ا, وَنٜـٜ۬ا, تَرٰٜٓـٜ۬ا; budur 107,
   189, 232; the Ḥamzah print p. 137), and where naql or idghām gives the hamzah's fatḥah to the letter before, that
   letter takes it (ٱلسُّوٜاىٰ, ٱلسُّوّٜاىٰ; budur 247). The rāʾ verb (رأى before a sākin) is read at a stop as before a moving
   letter, so the rāʾ and the hamzah are both tilted (`case` in `rules/imala.rs`; budur 107), and the hamzah of تراءا is tilted at
   the stop only, a key of its own beside the rāʾ's `imala_listed` (`imala_listed_stop`, its `imala_stop:` tag; budur
   232: Ḥamzah, al-Kisāʾī and Khalaf al-ʿĀshir tilt it, Warsh fatḥ or taqlīl, tied to his badal as dhawāt al-yāʾ). The test `a_stop_keeps_the_imala` (`engine/tests/stops.rs`)
   compares every stop form of every rāwī with the waṣl text: no imālah lost, none gained but by a stop-only class.
3. **Merge** derivations whose segments, modes and lengths come out the same; each result keeps the combinations behind
   it, which is what the word card can explain.
4. **Combine** hamzahs of one word by product within one madhhab (muradi 225-226). Two tas-hīls after alifs with
   unequal lengths come after the equal ones (budur 65 the equal; muradi 225 both; ruling 7).
5. **Bind** to the waṣl choices through the relation: `khallad_sakt_al_waqf` is a row over `sakt_al` and the takhfīf of
   the hamzah after lām al-taʿrīf; al-Budūr 65 is an equality over the lengths of two tas-hīls, kept but not enforced
   since ruling 7 offers the unequal pairs; Khalaf's
   `khalaf_sakt_mafsul_waqf` is a row over `sakt_mafsul` and the initial hamzah's takhfīf, not enforced (it would refuse
   nothing).

**Options**, one per kind of derivation the books give with a reservation (`Options` in `rules/waqf/derive.rs`, each
with its page): `mixed`, `extra_length`, `tahqiq_sakin`, `next_letter_image`, `hadhf_kasr`, `akhfash_tashil`,
`rasm_letter`. They are off in the forms a reading takes and on where a form is asked for by its label;
`Mushaf.stop_results` lists their results.

**Proofs.** `engine/tests/stops.rs`: al-Murādī's masāʾil (muradi 185-233) as a test table of (place, count),
read from the pages, with the options the page takes (`the_masail_are_counted_as_the_book_does`); a test that each
class behind an option is read only with it, and adds to the count (`a_derivation_with_a_reservation_is_an_option`);
that each ibdāl after an alif has its three lengths (`an_ibdal_after_an_alif_has_three_lengths`);
and `every_stop_form_keeps_the_rasm`, over every hamzah word of the spine and the farsh texts, both orders, every option,
with a broken form.

**Not matched by the masāʾil, kept as the model has them** (the model's count against the book's): 8:34 (12 against
20), 60:4 (13 against 16), 17:83 (1 against 4), 26:61 (2 against 5; for Hishām 1 against 4). The notes of the test
table say what each page derives that is not read. The rulings of 2026-12-12 (decisions.md, Reading rulings) are
built, the eighth (the join between two sūrahs) as an option (§5, "Between two sūrahs"); the rasm wāw at 5:18:5 and
40:47:6 stays a default form (ruling 6). Not built: the taḥqīq of رئيا (muradi 119, 186), أئمة, and Abū al-ʿAlāʾ's
easing after a vowel (muradi 73), which is outside the qaṣīd.

## 7. What a change costs

| Change | Touches | What shows it (`./mushaf record check`) |
|---|---|---|
| New ṭarīq, source or taḥrīr | layer 5 | no text moves: the check shows the choices' and options' hashes, not the default's |
| New wajh | layer 4 | the rows that read the statement's sites differ in `options`, and in `default` if it changes the default |
| Finer distinction | layer 4 (maybe a tag) | the text is identical: no row differs in `default` |
| New rule | layer 3, then layer 4 | only the rows with a site the rule matches differ, with their words |
| Rule correction | layer 3 | the rows the rule reaches, word by word, the same for every rāwī who reads it |
| New farsh place | layer 2 | the word and its two neighbours, in the rāwī's rows of that sūrah |

`check` names each row that differs (rāwī, sūrah), the part that moved (`default`, `options`, `stops`) and the words
that differ (slot, field, before → after) where the capture of the recorded state is on disk; `take --accept` records
a change once it is read ([checks.md](checks.md)). The tests, the validator and `checks.api` against KFGQPC cover the
rest.

## 8. How it is proved

The record, KFGQPC, the validator and the tests prove the model.

- **The record** (`./mushaf record check`, `engine/src/record.rs`, `tests/recorded/model.json`): hashes of the model's own output for every
  (rāwī, sūrah): the default reading with marks and its choices; every other reading a single switch gives (and the
  pairs that meet on a word, and those a refused switch needs); each āyah stopped on with every stop form, and each word by itself. A change
  to a rule, a statement or a relation shows which rāwī and sūrah moved and the words; the record is retaken once the
  change is read ([checks.md](checks.md)).
- **KFGQPC** (`checks.api`, `checks.usul_debt`): the model's text against the eight riwāyāt KFGQPC prints, word by word;
  every difference is explained in `data/kfgqpc_explained.yaml` with a page or a print convention, or is open.
- **The validator** (`python3 -m mushaf_model.validate`): `data/statements/` and `data/relations/` are well formed
  (known keys, rules, rāwī ids, slots, values, cites; no two statements of equal rank on one site).
- **The tests** (`engine/tests/`, `tests/`): each stratum with broken inputs that must fail, the decoder and writer
  round trip, and the pack and page tests on top ([checks.md](checks.md)).

The record shows that a reading moved, not that it was right. `./mushaf audit` holds what the engine says of a word (its
text, its rule lines, its choices) against itself, with the contradictions still to mend in `data/audit_open.yaml`
([checks.md](checks.md#the-engine-against-itself-mushaf-audit)).

**A switched reading.** A passage's choices keep the run of its default reading. A choice that gives every site the
value already read reuses that run; any other choice runs the rules over the passage again (`resolve` in `choices.rs`).
`Mushaf.switches` reads this way. A choice with `farsh:`, `start:` or join keys is another passage (`is_part`), and the
passages read last are kept (`api.rs`).

The Python client (`mushaf_model/api.py`) asks the engine ([api.md](api.md)). A key with two values or more is no
choice where every one of its sites is one that `hidden` in `keys.yaml` names (`hidden` in `choices.rs`); the rules
still read it at its first value. The rule records the page view draws from (`words.rs`) mark letters by running the
rule's `act` with the value read and with Ḥafṣ's value, and keeping the letters that differ. Validity rows and
`as_base` in the packs come from the relation (`validity.rs`, `pack.rs`); the catalogue carries the `relations` field,
and the web judges the whole reading by it (schema 5, [packs.md](packs.md)).

`./mushaf who`, `explain` and `export` (`tell.rs`) tell a word's reading across the twenty, the rules, pages, verses and
choices behind one rāwī's, and a whole reading as JSON Lines ([api.md](api.md#what-a-word-is-told)). They ask the engine as the
record does. The verse of a ruling is found by `shahid.rs`, the same rule as the app's, held to the same cases.

## 9. What this does not settle

- **Lexical tags.** The imālah classes and some word patterns are lexical knowledge in code (`patterns.rs`: word
  patterns over written clusters, with their weaknesses). Kept though known wrong or unproved, for correction with
  their pages: the sākin hamzah's fāʾ, ʿayn or lām told by stripping prefixes; the speaker's or addressee's tāʾ told
  from a noun's by the letter before it; `faala` by a skeleton suffix; the five never-tilted words by their letters;
  the exclusions of `imala_ra` and `imala_nas`; `sakin_stems` (a word only a farsh text has is not found); a closed
  list of root hāʾ words; hāʾ al-taʾnīth told by the letter ة, or by a place list for an open tāʾ (`ha_tanith_open`:
  the singular nouns budur names as stopped on with hāʾ, found on the spine by their letters; a word not on it is not
  found). Whether a letter is zāʾid (the istifhām hamzah, a zāʾid wāw or yāʾ) is a tag still to enter.
- **Unread values.** A value a table states that no rule takes is kept in the statement's `unread` and never read. A
  rule family for it costs what §7 says.
- **Many ways.** What may be read together by about fifty ways cannot be written out as combinations (past twenty options it takes
  seconds, past twenty-five it does not finish), so the ways are judged (§5.5): sixty of twenty-five options take well under a
  millisecond. The form does not hold values tied to each other inside one way, nor a way of stopping (27:36 and 76:4 are free). The four lengths of `munfasil` and the three of `muttasil` that `hafs-tayyibah`
  has are values of their own; 3 and 5 ḥarakāt are drawn as the tawassuṭ is.
- **The readings to come.** Two kinds, on the same mechanism:
  - *Wider*: a rāwī by al-Ṭayyibah, whose own reading is one of its ways (`hafs-tayyibah`, and the others the same; al-Azraq too).
    It inherits everything; the data adds values and the ways.
  - *Another*: al-Aṣbahānī (`warsh-asbahani`), of whose ways al-Azraq's reading is none. He inherits from Warsh as well, because the
    book that states him does: al-Qawl al-Aṣdaq (al-Ḍabbāʿ, printed after Fatḥ al-Muʿṭī; Aljam3 book 16151, not in `books/`) gives what he
    differs from al-Azraq in and leaves what they agree on to al-Shāṭibiyyah (its file's p. 123; the chapters to about 157). His farsh
    differs too (37:153, rawd 520). His ways: rawd 140-141.
  - What is missing for him: a default that is not the parent's (`ways.rs` takes the parent's); the muttaṣil of 3 (p. 124 there); and a check that
    names every place where Warsh has a ruling of his own and al-Aṣbahānī neither a value nor a page that says he agrees. Without it
    a ruling nobody entered would be read as al-Azraq's, and nothing would say so.
- **Known, not fixed.** The three madd keys that change no text are found on the word before any rule, not on what an
  earlier rule left. The lemma match for أرجئه. Five listed entries wholly shadowed by an earlier entry of their table
  (`ha_mim_jam` listed[4], `idgham_kabir` listed[18], `imala` listed[26] and [36], `ya_idafa` listed[51]). Farsh texts
  typed with a madd or ṣilah sign the model does not need (37:102:17, 4:135:29, 16:66:6, 23:21:6): whether a farsh
  text should carry such a sign is a convention question.
- **The waqf items** at the end of §6.
- **Two differing rules on one letter** show one colour (docs/render.md §8).

## 10. Decisions

1. **Validity is per whole reading** (decided 2026-12-08; `scope="reading"` is the default; decisions.md, Reading
   rulings).
2. **Which muḥarrir is the default** where they differ (rawd 235, 336), and whether the others are options or left out.
   For now al-Rawḍ is followed where another book denies it (the head of `data/relations/sources.yaml`).
3. **Whether al-Rawḍ al-Naḍīr is the kubrā source**, or the class's own text. The design needs only that the source
   lists books per wajh. Al-Rawḍ gives most madds as qaṣr or madd alone; their lengths are from two modern books.
4. **Waqf counting.** Built: al-Murādī's regular way (a product within a madhhab) is the default, the mixed product an
   option (muradi 225-226, 47). Open to a ruling.
