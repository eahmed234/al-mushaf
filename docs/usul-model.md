# The uṣūl model: the engine

**Status: built, and the engine since 2026-12-10.** Proposed 2026-12-07 as a rewrite of the lower half; the switch
made it the engine that render, the checks and the tools read. This document is the design as built. The dated record
of how it was built and proved is in [history-usul-model.md](history-usul-model.md). The old engine was deleted on
2026-12-11; it is under the git tag `old-engine-final`.

## 1. Why

Entering the furūsh forced the uṣūl to be re-proved again and again. The kubrā (Ṭayyibah) will add ṭuruq, taḥrīrāt and new rules; its data waits until the
maintainers have studied the book (January to June 2027). The goal is that when it is entered, each addition is data
with a small computed diff.

**The test for this design:** a new ṭarīq, taḥrīr, wajh or rule can be added without re-reading twenty ruwāt over 114
sūrahs to prove nothing else moved.

## 2. What caused the churn in the old engine

A word went: Ḥafṣ spine word → farsh text substitution → `usul.detect` (35 regex detectors on clusters in Ḥafṣ's ḍabṭ,
plus listed places) → `cases.refine` → filters in `Mushaf._occs` → wujūh lookup → `usul.apply` (ordered transforms) →
`waqf.forms` → the taḥrīr check `constraints.allowed`. Three properties of that pipeline caused the cost:

1. **Rules were code that pattern-matched the whole Qurʾān.** A change to a detector could move any word of any rāwī,
   so the only proof was to re-read everything.
2. **The unit of choice was defined in code** (`WUJUH`, `SUBCATS`, `ENGINE_ONLY`, `where()`). Each finer distinction a
   book made became an engine change.
3. **Detection read Ḥafṣ's ḍabṭ.** Farsh text written in that ḍabṭ handed the detectors inputs they had never seen.

Smaller leaks: a place exception could be written four ways (a listed entry, `place_wujuh`, a filter in `_occs`, a
filter in `_live`); rules read each other's choices at eight places; a taḥrīr bound only when all its categories
occurred in one span; the marks a rule caused were recovered by diffing the text before and after.

## 3. What the books add (shapes for the kubrā; not built)

Read on 2026-12-07 (`python3 tools/book.py rawd PAGE`, `muradi PAGE`; about forty pages, from OCR text not yet checked
against the PDFs). These are the shapes the data must be able to hold, not rulings. No value from these pages is entered.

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
| 1 | Base words | built from the spine at run time | no | `base.py`, `decode.py`, `segments.py`; tags: `patterns.py`, `data/statements/tags.yaml`, `lexicon.yaml` |
| 2 | Variants | built from `data/farsh_text` at run time | by reading group | `variants.py` |
| 3 | Rules | Python code, in strata | no | `rules.py`, `shape.py`, `hamz.py`, `idgham.py`, `imala.py`, `waqf.py` |
| 4 | Statements | data, edited by hand | yes | `data/statements/`, `statements.py` |
| 5 | Relation | data, edited by hand | yes | `data/relations/`, `relations.py` |
| 6 | Ḍabṭ writer | Python code | no | `write.py` |
| 7 | Boundary signs | data, a set per print | no | `signs.py` |

Above the layers, the facade turns them into the engine's answers: `span.py` (the passage a rāwī reads: slots, stop,
farsh selection, context word), `choices.py` (the choice keys of a passage, the default selection, ties, refusals,
stop forms), `records.py` (the per-word rule records render draws from) and `api.py` (the call surface render and the pack build
use). `sources.py` reads the data files and `text.py` holds the mark constants; the run-time modules import nothing of
`mushaf_core`.

### 5.1 Base words

Each spine word is decoded (`decode.py`) into **segments** (`segments.Seg`): one written letter with the rasm letter it
stands on, the sound it carries and its tags; the small letters drawn inside a cluster (a small alif, a high yāʾ or
nūn) are segments of their own. The rasm letter stays on the segment through every rule: the rules, the waqf of Ḥamzah
and the writer all need it. A base word is Ḥafṣ's word with his uṣūl un-applied for the families whose ḍabṭ the rules
write:

- no madd sign on a letter (a sign on a hamzah, أٓ, stays: it writes the alif after the hamzah for every reader);
- no ṣilah letter after a pronoun hāʾ;
- a yāʾ al-iḍāfah neutral (no vowel, no sukūn, no sign), and a neutral yāʾ added where Ḥafṣ drops it, so that dropping
  is a value like the others;
- a final nūn with sukūn and a closed tanwīn, and no shaddah on the next word's first letter from a nūn or tanwīn; the
  idghām stratum writes these from the next word as the reading has it;
- no pause or sajdah sign (§5.7).

A **tag** is a fact about a letter, never about a rāwī (`base.TAGS` says where each comes from; `base.KIND` sorts them).
Three sources: the word's own segments or a pattern over its written clusters (`patterns.py`, restated from the old
detectors, with their known faults kept: §9); a place list a table gives (`data/statements/tags.yaml`);
a word list (`data/statements/lexicon.yaml`). The imālah class of a word is a tag on the
letter that takes the sign.

**Proof:** Ḥafṣ is an ordinary rāwī here. His values applied to the base words and written by the writer regenerate the
whole spine (77,430 words). `tools/model_roundtrip.py` (`--quick`) also decodes and rewrites every rāwī's default reading.

### 5.2 Variants

A farsh place replaces the segments of a base word for a group of readers. Each group's text in `data/farsh_text` is
decoded once, by the same decoder as the spine, and un-applied the same way, so no rule sees a spelling convention. A
variant can be lexical: where two groups of a place differ only in a mark a rule owns (6:90:6 with and without the ṣilah,
9:36:6 with and without the madd), the variant is itself the choice and the rule is blocked there.

A text that cannot be loaded without a guess is listed by `variants.problems()` (today 39:56:4 and 43:58:2) and is read
bare; the typing of those two is open (decisions.md; STATUS.md). Texts are validated against the sign set, never read for signs.

### 5.3 Rules

A rule is a Python function pair: `find(ctx)` lists its sites in one word, `act(ctx, site, value)` applies one value
and returns the segments it touched, so marks are exact and nothing is diffed. A rule:

- never names a rāwī and never reads a place list; its parameters come from the statements through
  `statements.Params`;
- reads its own word, the next word as the stratum before left it (most rules its first segment; the naql and the two
  hamzahs across words, the idghām the whole word), the word before as its own stratum left it (`Ctx.prv`: the naql's
  tanwīn before, the waqf stratum's class) and whether the boundary after its word is a stop or a join (`rules.Ctx`:
  `stop`, `joined`, `sura_end`); it writes its own word and the next, the next only through the stratum that owns the
  mark (`rules.run_word`, which the fast path of §8 relies on);
- runs in a fixed stratum. A rule may read what earlier strata left, never another rule's choice.

Rules stay Python. A rule language in YAML would be a second engine to maintain.

| Stratum | Rules | Module |
|---|---|---|
| a | word shape: the three madd keys that change no text (`madd_arid`, `lin_hamz`, `madd_lazim_haraka`), yāʾ al-iḍāfah, the ṣilah of the hāʾ and the mīm, the plural pronoun's hāʾ and mīm, the yāʾāt al-zawāʾid | `rules.py`, `shape.py` |
| b, b2 | hamz inside a word (ibdāl of a sākin hamzah, two hamzahs, the article's naql, the single hamzah's changes, sakt of the openings), then across words (naql into the word before, two hamzahs of two words) | `hamz.py` |
| c | idghām: the agreed idghām of two like letters where the reading's word before ends otherwise than Ḥafṣ's (wafi 134-135: the doubling of Ḥafṣ's text, tag `merged_before`, goes after a vowelled letter; a sukūn on the letter the next word opens with merges), the ḍabṭ of a final nūn or tanwīn, iltiqāʾ al-sākinayn, al-Sūsī's idghām kabīr, idghām ṣaghīr inside one word and across two words (`saghir_letters.yaml`), Khalaf's idghām without ghunnah | `idgham.py` |
| d | imālah: one rule for every imālah category (fatḥ, taqlīl, imālah) | `imala.py` |
| e | madd, computed last from what is left: muttaṣil, munfaṣil (a ṣilah letter included), lāzim, badal (its sites are found; nothing is drawn) | `rules.py` |
| f | the waqf of Ḥamzah and Hishām, on the stopped word only (§6) | `waqf.py` |

**A stop on a sākin hamzah** (2026-12-17): the hamzah sākin inside the word is read at a stop by the keys of waṣl
(`ibdal_sakin`, `_ayn`, `_lam` and their listed places: wafi 99-101, idah 102-104, budur 17; `ibdal_idgham`: Abū
Jaʿfar's رؤيا in its seven places, the wāw made a yāʾ and merged, idah 104, budur 160, 187); Ḥamzah's and Hishām's stop
on it is their stop forms' (§6). A hamzah sākin only at the stop is no site of these keys (idah 103). There was a key of
the stop's own, `ibdal_sakin_waqf`, ibdāl for Warsh, al-Sūsī and Abū Jaʿfar whatever the word: removed.

**A stop inside a passage** (2026-12-17): the word after a stop is still in the passage (`Passage`), but a rule that reads
it as joined finds no site on the stopped word: `find_ghunna`, `find_ha_jam` (the mīm sākin, the hāʾ as before a sākin:
wafi 51-52) and `_ya_case` check `Ctx.stop` as the others (idghām kabīr and ṣaghīr, iltiqāʾ, naql, sakt, two hamzahs
across words, the ṣilah of the mīm) already did. Written at a stop as in waṣl, by the muṣḥaf's writing of an āyah's end,
and so at any stop: the ḍabṭ of a tanwīn or nūn, the munfaṣil's sign, the ṣilah of a hāʾ between two mutaḥarriks and of a
listed hāʾ (`tests/test_stop_next_word.py`).

**Writing a changed hamzah on the rasm** (decisions.md, "The same rule in waṣl"): where a waṣl rule reads a hamzah as a
letter its rasm lacks (the second of two hamzahs across words made a wāw or yāʾ; a seatless sākin hamzah made a madd
letter), `hamz._as_letter` writes it as the stop forms do (2a in §6): the seat kept with the small letter over it, or a
small letter in the hamzah's place. The small letter over a seat is no madd letter (`rules.madd_letter`).

The cross-rule reads of the old engine became reads of the segment state the earlier strata left: a ṣilah letter before
a hamzah blocks naql and sakt because the ṣilah stratum has already run; isqāṭ of the first of two hamzahs leaves a
munfaṣil because the madd stratum sees the word as it is.

**Joining.** A rule that joins a word to the next reads `Ctx.joined`: not at a stop and not over a sūrah's end. A
passage that runs over a sūrah's end (a page) reads the last word unjoined, and `Ctx.sura_end` is the one place the
later option for the way between two sūrahs will set (decisions.md, "No joining rule crosses two sūrahs", "The way
between two sūrahs is to be an option").

**The verse count** is the reading's, not the rule's: `Passage.count`, set from the `count` statement (Warsh's Madanī,
Abū ʿAmr's Baṣrī, the Kūfī otherwise).

**Not ruled by a rule.** The rāʾ (tarqīq) and the lām (taghlīẓ) have tables (`data/statements/tarqiq_ra.yaml`,
`taghliz_lam.yaml`, statements files like the others) but no rule reads them: no occurrence of either in the
whole Qurʾān reaches `Mushaf.choices`. They are new rule families (§9).

### 5.4 Statements

One shape for everything a book says about a rule: a statement has an `id` (the choice key), a `rule` (a key a rule
asks, or `table:<name>`: every key of that table), a `where` selector, `values` per rāwī (the first is the default) and a
`cite`. The schema is in [data.md](data.md#statements).

- **Most specific wins.** A place beats a lemma, a lemma beats a tag, a tag beats the empty selector; a key's own
  statement beats its table's. Two statements of equal rank on one site are an error (`statements.Conflict`), and the
  validator checks every site a selector names.
- **Exceptions have three verbs:** replace the input (a variant, layer 2); set a parameter at a selector (a statement);
  trigger or block a rule at a selector (a statement whose value is on/off). Where a listed entry and a case of the
  same table meet at equal rank, the statement is split so that no two are of equal rank on one site.
- **The statement id is the choice key**, equal to the old engine's key wherever there was one, so the packs keep their
  keys. A finer distinction is a new statement with a narrower selector, perhaps a new tag: no engine change, and the
  text is identical until its values differ.
- **Edited by hand, and checked.** `data/statements/` is the authored record: to change what a rāwī reads, edit the
  statement and cite the page. `python3 -m mushaf_model.validate` (stage `statements` of `tools/check.py`) fails on an
  unknown key, rule or rāwī, a value a key cannot take, a slot not on the spine, a statement with no cite and two
  statements of equal rank on one site ([data.md](data.md#statements)). What a table stated that no key takes is kept in
  the statement's `unread`, and never read (the engine gaps of §9).
- `keys.yaml` also carries what the facade needs as data: the order in which a span lists its keys (`order`), the
  record's table and case (`record`, named in `cases.yaml`), which keys belong to the stop's hamzah and which keys the
  packs do not show (`hidden`).

### 5.5 The relation

What may be read together, over statement values. Three kinds of row (`data/relations/`):

1. **Sources**: a tree under each rāwī ending in leaves (book + chain); an attribution says which sources carry a value;
   a selection is valid when at least one in-scope leaf carries every value in it, so restrictions fall out and nobody
   writes them. **Not built**: `sources.yaml` is the empty scaffold (the ṣughrā has one source per rāwī).
2. **Implications** (`implications.yaml`): "this tuple of values may be read together", each row with its page. Warsh has 16 enforced rows and Khallād one (his sakt_al against the stop form of the hamzah
   after lām al-taʿrīf); Khalaf's is not enforced. With sources entered they would become checks on the computed result.
3. **Equalities** (`equalities.yaml`): choices that move together. `tied` (a finer case follows the
   category it refines where the span offers both the same values), al-Budūr 65 (the stop form's tas-hīl derivations
   take one length), and the model's own ties, rows with a `decision` (`tie:qalun_silah_mim`: Qālūn's ṣilah of the
   mīm is one choice, wafi 51).

Farsh variants and waqf forms are values like any other, so both can be bound here. The stop form's derivations are
positions in a row (the waqf seam of §6). Ordered values ("at least", "no longer than") are not built: no constraint of
today needs them, and `madd_degrees` holds by itself under three lengths.

**Scope.** `Relations.check(rawi, selection, scope=…)` judges a selection. The default is `scope="reading"`: validity is
a property of the whole selection, with the rāwī's other keys at their defaults, so the app refuses a combination even
on a page where only one side of it occurs (decided 2026-12-08). `scope="span"` is the narrower rule (a row binds
only where the span holds every key it names). The facade judges one read in span scope, because the packs read their
tables through it. The whole-reading verdict is carried in each rāwī's catalogue (the `relations` field) and judged by
the web (`readingConflicts` in `web/src/options.ts`); see [packs.md](packs.md) and [render.md](render.md).

### 5.6 The ḍabṭ writer

Segments → printed text and marks, in the KFGQPC Madinah ḍabṭ the spine is written in. `write.py` is the only module
that knows which code point draws which state (`decode.py` takes its tables from there). The KFGQPC comparison
(`checks/api.py`, figures in STATUS.md) stays as the external check.

### 5.7 Boundary signs

Pause signs and sajdah signs are not part of a reading: they differ between prints (the 13-line prints place more stops)
and sajdah places differ by madhhab. A **sign set** (`signs.py`) is a table `ref → sign` named for the print or madhhab
it follows; the writer is given one, and base words, variants and rules carry none. The set the spine uses is
`kfgqpc-hafs`. What a rule may need is whether the reader stops, which is the passage's (`Ctx.stop`), not a sign.

## 6. Waqf of Ḥamzah

`waqf.py`, stratum (f): after madd, on the stopped word only, for Ḥamzah's two ruwāt and Hishām. Which hamzahs a reader
changes is a parameter (`waqf_hamz`: none, final, all), a statement, not a rāwī in the rule.

1. **Classify** each hamzah after the word's first letter from its segments (`Hamzah`): position, own vowel or sukūn,
   what precedes it (alif, a sākin, a vowel), its rasm seat, made medial by a zāʾid letter. The classes are the book's
   (muradi 72, 79, 102). A class `initial` covers a stopped word that opens with a hamzah after a sākin (Khalaf's naql,
   wafi 105-107). Which of the letters و ف ب ل ك س before a hamzah are zāʾid is read from a table,
   `data/statements/zaid_letters.yaml`, by word form (`waqf.word_form`): a root letter written the same (the بئس,
   سأل, فئة kind) does not make the hamzah medial, so it gets no taḥqīq (wafi 122; muradi 74, 144); a form the table
   does not list is refused, and the validator lists every such form of the spine and the farsh texts. The same file
   says which wāw or yāʾ before a hamzah (a madd letter) is zāʾid (wafi 115). A sākin hamzah after hamzat al-waṣl, the
   word before ending in a vowel (read joined: `prev`), is medial as after a zāʾid letter, after that vowel (wafi 123;
   muradi 159-160). A hamzah is final when only unread letters follow it: a silent alif (after the wāw of the plural),
   the fatḥ tanwīn's alif, a small wāw or yāʾ. A read alif after it keeps it medial (رَءَا، تَرَٰٓءَا، تَبَوَّءَا، وَنَـَٔا: budur
   107, 150, 188, 232; wafi 114, 116), so Hishām keeps its taḥqīq and Ḥamzah eases it; al-Murādī's rasm branches
   for these words (muradi 109, 213-220) are not taken (decisions.md 2026-12-16).
2. **Derive**: each class yields `Derivation` records, each a madhhab (qiyāsī q, rasmī r, or both), a takhfīf, a stop
   mode (iskān, rawm, ishmām) and a length. The modes a result allows are one table (`MODES`), the lengths another
   (`LENGTHS`). Al-Jaʿbarī's rule (muradi 125) settles the madhhab: a class with no rasmī derivation is both madhhabs'.
   Recurring bundles are named (`BUNDLES`: muradi 94, 221). The order is the rulings of 2026-12-12 (decisions.md,
   Reading rulings): after a zāʾid letter (the table's, ها, يا), in يومئذ and حينئذ, and after hamzat al-waṣl, the
   takhfīf first and the taḥqīq after it; after a zāʾid wāw or yāʾ the idghām first, then the naql; the wāw of رؤيا
   merged into the yāʾ a second form (`idgham`) after the ibdāl. After the article and the hamzah of istifhām the
   taḥqīq stays first (the rulings do not name them). A vowelled hamzah after a zāʾid letter (ruling 3, هؤلاء
   included) is ordered per rāwī by the statement `waqf_zaid_order` (`data/statements/fixed.yaml`, read by the rule
   `waqf_order` and passed to `derive(order=…)`): taḥqīq first for Khalaf, takhfīf first for Khallād and Hishām, as the
   Ḥamzah print's key has it (p. 615; decisions.md 2026-12-16). يومئذ and hamzat al-waṣl keep the takhfīf first (the
   print gives them one sign: pp. 4, 49, 72).
2a. **Write** a stop form keeping the rasm (decisions.md, "Stop forms keep the rasm"): a hamzah changed into its own
   seat's letter is that letter; into another letter, the seat stays bare (a yāʾ seat dotless, ى) with the small
   letter over it (`segments.small_on_seat`: wāw U+08F3, yāʾ U+06E7, alif U+0670); with no seat, a small letter in its
   place (a small alif, or the own-base ۥ ۦ with its vowel; a kashida hamzah takes the kashida and a small high
   letter). Tas-hīl keeps its seat with the dot (و۬ ي۬; on an alif U+06EC, and U+065C below it for a kasr hamzah,
   `dot_below`); with no seat, the dot on a kashida as before. Where naql, idghām or ḥadhf drops a wāw or yāʾ seat, the
   seat stays with the round zero (written, not read; print pp. 10, 300). `waqf.rasm_problems` checks it: the form's
   rasm letters (ى as ي, small letters left out) are the word's, but for the alif after a fatḥ tanwīn (muradi 204-205).
2b. **Keep the imālah** of a hamzah that the stop changes: on tas-hīl the dot keeps it (رٜـٜ۬ا, وَنٜـٜ۬ا, تَرٰٜٓـٜ۬ا; budur 107,
   189, 232; the Ḥamzah print p. 137), and where naql or idghām gives the hamzah's fatḥah to the letter before, that
   letter takes it (ٱلسُّوٜاىٰ, ٱلسُّوّٜاىٰ; budur 247). The rāʾ verb (رأى before a sākin) is read at a stop as before a moving
   letter, so the rāʾ and the hamzah are both tilted (`imala._case`; budur 107), and the hamzah of تراءا is tilted at
   the stop only, a key of its own beside the rāʾ's `imala_listed` (`imala_listed_stop`, its `imala_stop:` tag; budur
   232: Ḥamzah, al-Kisāʾī and Khalaf al-ʿĀshir tilt it, Warsh fatḥ or taqlīl, tied to his badal as dhawāt al-yāʾ). `ImalaAtStop` (tests/test_model_waqf.py)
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

**Options**, all off by default, one per kind of derivation (`waqf.OPTIONS`, each with its page): `mixed`,
`extra_length`, `tahqiq_sakin`, `next_letter_image`, `hadhf_kasr`, `akhfash_tashil`, `rasm_letter`. The facade does
not offer them yet (`Mushaf(options=…)` raises).

**Proofs.** `tests/test_model_waqf.py`: al-Murādī's masāʾil (muradi 185-233) as a test table of (place, count),
read from the pages, with the options the page takes; and a test per derivation that takes it away and sees the count change.
`KeepsRasm` runs `rasm_problems` over every hamzah word of the spine and the farsh texts, every offered form, both orders,
with a broken writer each.

**Not matched by the masāʾil, kept as the model has them:** 8:34 (12 against 20), 60:4 (13 against 16), 17:83 (2 against
4); the reasons are in the build log ("Waqf of Ḥamzah, done 2026-12-08"). The rulings of 2026-12-12 (decisions.md,
Reading rulings) are built but the eighth (the join between two sūrahs); the rasm wāw at 5:18:5 and 40:47:6 stays a
default form (ruling 6). Not built: the taḥqīq of رئيا (muradi 119, 186), أئمة, and Abū al-ʿAlāʾ's easing after a
vowel (muradi 73), which is outside the qaṣīd.

## 7. What a change costs

| Change | Touches | What shows it (`python3 tools/recorded.py check`) |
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

The record, KFGQPC, the validator and the tests prove the model; no other engine does.

- **The record** (`tools/recorded.py`, `tests/recorded/model.json`): hashes of the model's own output for every
  (rāwī, sūrah): the default reading with marks, the reading at the sūrah's end, `choices()`, every other reading
  `checks.candidates` asks for, and each āyah's stops. A change to a rule, a statement or a relation shows which
  rāwī and sūrah moved and the words; the record is retaken once the change is read ([checks.md](checks.md)).
- **KFGQPC** (`checks.api`, `checks.usul_debt`): the model's text against the eight riwāyāt KFGQPC prints, word by word;
  every difference is explained in `data/kfgqpc_explained.yaml` with a page or a print convention, or is open.
- **The validator** (`python3 -m mushaf_model.validate`): `data/statements/` and `data/relations/` are well formed
  (known keys, rules, rāwī ids, slots, values, cites; no two statements of equal rank on one site).
- **The tests** (`tests/test_model_*.py` and the rest of `tests/`): each stratum with broken inputs that must fail, the
  decoder and writer round trip, and the pack and page tests on top ([checks.md](checks.md)).

**The fast path.** A reading under a switched choice is computed from the default reading's walk (`walk.py`), not read
whole: `Mushaf.switched` gives the words it may change (every other word is the default reading's), `Mushaf.switches`
and `checks.candidates` read through it, and `tools/recorded.py` captures every non-default reading with it. A step of
the rules (one stratum on one word) reads only that word, the word before as the stratum left it, the word after as the
stratum before left it and the values it asks, and writes only that word and the next (§5.3). So the walk keeps every
word's state before and after its step in every stratum, and a switched reading runs again only the steps that ask a
value the choice changes, then every step whose inputs differ from the walk's, widening word by word until a step leaves
its word and the next as the walk had them; the rest is reused. A `farsh:` choice that changes only the text of its
words (the span keeps its slots and its stop) is read the same way: the replay starts from the words it changes
(`Walk.farsh_span`), its Choices are taken from the walk's run of strata a-e under the `farsh:` part alone
(`Walk.farsh_choices`, as `choices.of` gives them), and every word whose farsh group, keys or values change is rebuilt; a
`farsh:` choice that adds or empties a slot, and any reading with `marks`, is read whole. The walk itself is the default
reading's own run: `run_records` keeps its steps for the default reading without marks (`Run.walk`, `Mushaf.run`), so
the rules are not run again for it. `Mushaf.read_whole` stays the full pass, the reference:
`tests/test_model_incremental.py` proves every reading `checks.candidates` asks for equal to it word for word, the kept
walk equal to a walk run alone, and the farsh Choices equal to `choices.of`'s, each with a broken twin; the record,
taken the slow way, is the proof over every (rāwī, sūrah). Two shortcuts of the full pass share a run of
the rules: `run_records` makes `choices.of`'s Choices from its own run of strata a-e where the selection gives every
site the value `choices.of` reads (`records.same_values`), and `Choices.resolve` reads the stop word's stop forms from
that run on the same condition (`Choices.same_run`); otherwise each runs the rules again.

The facade (`mushaf_model/api.py`) keeps the call signature render and the pack build use: `read`, `prepare`,
`choices`, `farsh_texts`, `stop_word`, `switches`, `places`, `tied` ([api.md](api.md)). Where the model has a key with
more than one value that no earlier build offered, the facade hides it (`hidden` in `keys.yaml`, read into `api.HIDE`;
the conditions are `api.HIDDEN_WHEN`); the rules still read it at its first value. The rule records render draws from
(`records.py`) mark letters by running the rule's `act` with the value read and with Ḥafṣ's value, and keeping the
letters that differ. Validity rows and `as_base` in the packs come from the relation (`render/validity.py`); the
catalogue carries the `relations` field, and the web judges the whole reading by it (schema 5, [packs.md](packs.md)).

**History.** The model was built beside the old engine in stages 0 to 4 (2026-12-07 to 2026-12-10): the passage, choices
and records; the facade; packs built from both engines and diffed; whole-reading validity; the checks moved over; then, on 2026-12-11,
the old engine, the parity tools and the freeze were deleted. Until the switch the old engine was the oracle, and each
difference between the two was named by a reason; the figures per stage are in
[history-usul-model.md](history-usul-model.md). The old engine's code and tables are under the git tag
`old-engine-final`.

Left from the rewrite ([STATUS.md](../STATUS.md), Next steps): statements still carry `cites`, and `keys.yaml` still
holds the old listing order (`order`) and the record names (`record`); `who` and `explain` are not on the model.

## 9. What this does not settle

- **Lexical tags.** The imālah classes and some word patterns are lexical knowledge in code (`patterns.py`: word
  patterns over written clusters, restated from the old detectors, with their weaknesses kept). Kept though known wrong or unproved, for correction
  with their pages: the sākin hamzah's fāʾ, ʿayn or lām told by stripping prefixes; the speaker's or addressee's tāʾ told
  from a noun's by the letter before it; `faala` by a skeleton suffix; the five never-tilted words by their letters;
  the exclusions of `imala_ra` and `imala_nas`; `sakin_stems` (a word only a farsh text has is not found); a closed list
  of root hāʾ words. Whether a letter is zāʾid (the istifhām hamzah, a zāʾid wāw or yāʾ) is a tag still to enter.
- **Engine gaps.** Categories with a table but no rule: tarqīq of the rāʾ and taghlīẓ of the lām, Abū Jaʿfar's ikhfāʾ
  before غ and خ, the hāʾ al-taʾnīth at a stop (`imala_ha_tanith`), waqf_rasm, rawm/ishmām,
  the basmalah (the `unread` values of the statements keep what their tables stated). They become new rule families, at the cost in §7.
- **Packs with sources.** Today a pack tabulates every choice of a page; with hundreds of sources the valid set may need
  another encoding. A pack schema bump is expected when the kubrā arrives, not before.
- **Found in the rewrite, not fixed.** `madd_lazim_haraka` is offered at 29:1:1 to every rāwī, though the table names
  the mīm before the name Allāh and wafi 81, 104 give the two wujūh there by Warsh's naql only. The three madd keys that
  change no text are found on the word before any rule, not on what an earlier rule left. The lemma match for أرجئه.
  Five listed entries wholly shadowed by an earlier entry of their table (`ha_mim_jam` listed[4], `idgham_kabir`
  listed[18], `imala` listed[26] and [36], `ya_idafa` listed[51]). Farsh texts typed with a madd or ṣilah sign the
  model does not need (37:102:17, 4:135:29, 16:66:6, 23:21:6): whether a farsh text should carry such a sign is a
  convention question. The way between two sūrahs as a visible option (the reading shown joins nothing).
- **The waqf items** at the end of §6.
- **Two differing rules on one letter** show one colour (docs/render.md §8).

## 10. Decisions

1. **Validity: per whole reading** (decided 2026-12-08; `scope="reading"` is the default; decisions.md, Reading rulings).
2. **Which muḥarrir is the default** where they differ (rawd 235, 336), and whether the others are options or left out.
   Not needed before the kubrā.
3. **Whether al-Rawḍ al-Naḍīr is the kubrā source**, or the class's own text. The design needs only that the source
   lists books per wajh.
4. **Waqf counting.** Built: al-Murādī's regular way (a product within a madhhab) is the default, the mixed product an
   option (muradi 225-226, 47). Open to a ruling.
