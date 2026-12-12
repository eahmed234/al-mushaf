# The uṣūl model: the engine

**Status: built, and the engine since 2026-12-10.** Proposed 2026-12-07 as a rewrite of the lower half; the switch
(stage 4) made it the engine that render, the checks and the tools read. This document is the design as built. The
dated record of how it was built and proved is in [history-usul-model.md](history-usul-model.md). The old engine
(`mushaf_data/`) is frozen and selectable with `--engine old` until it is retired (stage 5, [§8](#8-how-it-was-built-and-proved));
it is described in [architecture.md](architecture.md) and [api.md](api.md).

## 1. Why

Entering the furūsh forced the uṣūl to be re-proved again and again, which is why the freeze exists
([extraction.md](extraction.md)). The kubrā (Ṭayyibah) will add ṭuruq, taḥrīrāt and new rules; its data waits until the
maintainers have studied the book (January to June 2027). The goal is that when it is entered, each addition is data
with a small computed diff.

**The test for this design:** a new ṭarīq, taḥrīr, wajh or rule can be added without re-reading twenty ruwāt over 114
sūrahs to prove nothing else moved.

## 2. What caused the churn in the old engine

A word went: Ḥafṣ spine word → farsh text substitution → `usul.detect` (35 regex detectors on clusters in Ḥafṣ's ḍabṭ,
plus listed places) → `cases.refine` → filters in `Mushaf._occs` → wujūh lookup → `usul.apply` (ordered transforms) →
`waqf.forms` → the taḥrīr check `constraints.allowed`. Three properties of that pipeline caused the cost:

1. **Rules were code that pattern-matched the whole Qurʾān.** A change to a detector could move any word of any rāwī,
   so the only proof was to re-read everything (`tools/thaw_diff.py`, `tools/golden.py`).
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
stop forms), `records.py` (the per-word rule records render draws from) and `api.py` (the call signature of the old
engine). `sources.py` reads the data files and `text.py` holds the mark constants; the run-time modules import nothing of
`mushaf_data`, and a test checks that.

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
`tools/model_parity.py --part tags` holds every tag to the old detectors' answer over the spine and the farsh texts.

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
- reads its own word, the first segment of the next word and whether the boundary after its word is a stop or a join
  (`rules.Ctx`: `stop`, `joined`, `sura_end`); it writes a neighbour only through the stratum that owns the mark;
- runs in a fixed stratum. A rule may read what earlier strata left, never another rule's choice.

Rules stay Python. A rule language in YAML would be a second engine to maintain.

| Stratum | Rules | Module |
|---|---|---|
| a | word shape: the three madd keys that change no text (`madd_arid`, `lin_hamz`, `madd_lazim_haraka`), yāʾ al-iḍāfah, the ṣilah of the hāʾ and the mīm, the plural pronoun's hāʾ and mīm, the yāʾāt al-zawāʾid | `rules.py`, `shape.py` |
| b, b2 | hamz inside a word (ibdāl of a sākin hamzah, two hamzahs, the article's naql, the single hamzah's changes, sakt of the openings), then across words (naql into the word before, two hamzahs of two words) | `hamz.py` |
| c | idghām: the ḍabṭ of a final nūn or tanwīn, iltiqāʾ al-sākinayn, al-Sūsī's idghām kabīr, idghām ṣaghīr inside one word, Khalaf's idghām without ghunnah | `idgham.py` |
| d | imālah: one rule for every imālah category (fatḥ, taqlīl, imālah) | `imala.py` |
| e | madd, computed last from what is left: muttaṣil, munfaṣil (a ṣilah letter included), lāzim, badal (its sites are found; nothing is drawn) | `rules.py` |
| f | the waqf of Ḥamzah and Hishām, on the stopped word only (§6) | `waqf.py` |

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
3. **Equalities** (`equalities.yaml`): choices that move together. The old engine's `tied` (a finer case follows the
   category it refines where the span offers both the same values), al-Budūr 65 (the stop form's tas-hīl derivations
   take one length), and the model's own ties, rows with a `decision` (`tie:qalun_silah_mim`: Qālūn's ṣilah of the
   mīm is one choice, wafi 51).

Farsh variants and waqf forms are values like any other, so both can be bound here. The stop form's derivations are
positions in a row (the waqf seam of §6). Ordered values ("at least", "no longer than") are not built: no constraint of
today needs them, and `madd_degrees` holds by itself under three lengths.

**Scope.** `Relations.check(rawi, selection, scope=…)` judges a selection. The default is `scope="reading"`: validity is
a property of the whole selection, with the rāwī's other keys at their defaults, so the app refuses a combination even
on a page where only one side of it occurs (decided 2026-12-08). `scope="span"` is the old engine's rule (a row binds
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
   wafi 105-107).
2. **Derive**: each class yields `Derivation` records, each a madhhab (qiyāsī q, rasmī r, or both), a takhfīf, a stop
   mode (iskān, rawm, ishmām) and a length. The modes a result allows are one table (`MODES`), the lengths another
   (`LENGTHS`). Al-Jaʿbarī's rule (muradi 125) settles the madhhab: a class with no rasmī derivation is both madhhabs'.
   Recurring bundles are named (`BUNDLES`: muradi 94, 221).
3. **Merge** derivations whose segments, modes and lengths come out the same; each result keeps the combinations behind
   it, which is what the word card can explain.
4. **Combine** hamzahs of one word by product within one madhhab (muradi 225-226).
5. **Bind** to the waṣl choices through the relation: `khallad_sakt_al_waqf` is a row over `sakt_al` and the takhfīf of
   the hamzah after lām al-taʿrīf; al-Budūr 65 is an equality over the lengths of two tas-hīls; Khalaf's
   `khalaf_sakt_mafsul_waqf` is a row over `sakt_mafsul` and the initial hamzah's takhfīf, not enforced (it would refuse
   nothing).

**Options**, all off by default, one per kind of derivation (`waqf.OPTIONS`, each with its page): `mixed`,
`extra_length`, `tahqiq_sakin`, `next_letter_image`, `hadhf_kasr`, `akhfash_tashil`, `rasm_letter`. The facade does
not offer them yet (`Mushaf(options=…)` raises).

**Proofs.** `tests/test_model_waqf.py`: al-Murādī's masāʾil (muradi 185-233) as a test table of (place, count),
read from the pages, with the options the page takes; a test per derivation that takes it away and sees the count change;
and the old `mushaf_data.waqf.forms` as oracle wherever the two are meant to agree, every difference named.

**Not matched by the masāʾil, kept as the model has them:** 8:34 (12 against 20), 60:4 (13 against 16), 17:83 (2 against
4); the reasons are in the build log ("Waqf of Ḥamzah, done 2026-12-08"). Open for a ruling: the wāw merged into the yāʾ
(wafi 117; muradi 118-119, 186 put it outside the qaṣīd), the final rasm wāw at 5:18:5 and 40:47:6, أئمة, the zāʾid wāw
or yāʾ (بريء، قروء), and the taḥqīq of رئيا (muradi 119, 186; not built). Abū al-ʿAlāʾ's easing after a vowel
(muradi 73) is outside the qaṣīd and not built.

## 7. What a change costs

| Change | Touches | What shows it |
|---|---|---|
| New ṭarīq, source or taḥrīr | layer 5 | no text moves; the valid selections before and after, diffed |
| New wajh | layer 4 | the statement's sites, listed by the build |
| Finer distinction | layer 4 (maybe a tag) | the text is identical; the parity run shows it |
| New rule | layer 3, then layer 4 | only the sites the rule matches differ |
| Rule correction | layer 3 | a diff of the site table, which has no rāwī in it |
| New farsh place | layer 2 | the word and its two neighbours |

The aim is that each kind of change declares what it may move and the build fails if anything else moved, in place of
the freeze. That is stage 5. Today the proofs are the parity tools of §8, which name every difference.

## 8. How it was built and proved

**What was built differently from the proposal.**

- The facade (`mushaf_model/api.py`) answers the old engine's call signature, so render and the pack build were not
  rewritten: `read`, `prepare`, `choices`, `farsh_texts`, `stop_word`, `switches`, `places`, `tied`. It reads the
  sughrā edition with no options and the books' farsh only; `count`, `who`, `explain`, the old private methods and the
  kubrā edition are not there ([api.md](api.md)).
- **Hidden keys.** Where the model has a key with more than one value and the old engine had none, the facade hides it
  (`hidden` in `keys.yaml`, read into `api.HIDE`; the conditions are `api.HIDDEN_WHEN`), so no new choice appeared in
  the packs at the switch; the rules still read it at its first value.
- **Records.** The rule records render draws from (`records.py`) mark letters by running the rule's `act` with the
  value read and with Ḥafṣ's value, and keeping the letters that differ.
- **The model's packs** are built with `render.pack` (`render/engine.py` picks the engine). Validity rows and `as_base`
  come from the relation (`render/validity.py`); the catalogue carries the `relations` field, and the web judges
  the whole reading by it. Page packs did not change (schema 5, [packs.md](packs.md)).
- The model build of the packs still takes a few helpers from `mushaf_data` (paths, the spine, `text.clusters`); the
  catalogue's labels come from `data/labels.yaml`.

**Stages of the switch** (each could ship and be undone alone):

| Stage | What | State |
|---|---|---|
| 0 | the model's own passage, choices and records, with no old-engine input | done 2026-12-09 |
| 1 | the facade; old against new on every page of every rāwī | done 2026-12-09 |
| 2 | packs built from both engines and diffed; every difference named | done 2026-12-10 |
| 3 | whole-reading validity in the packs and the web | done 2026-12-10 |
| 4 | the checks moved over, KFGQPC re-baselined, push and deploy | done 2026-12-10 |
| 5 | the old engine and the freeze retired; the pinned checks ported or retired | open |

**How it was proved.** The old engine was the oracle throughout, and each difference between the two is named by a
reason whose condition the parity tool tests at the word. A reason is either a fault of the old engine (headings
`fault:…`, each checked against the pages; the model carries the right text and the old engine got no thaw) or a
difference in what the packs show (a one-value key, a rule row). At the switch there were no unexplained differences in
the 1.5 million words of the default readings, the non-default samples, the facade calls on every page, or the 1,520
bundles of the packs (112,880 differences, all under a reason). The tools:

| Tool | Compares |
|---|---|
| `tools/model_roundtrip.py` | decoder and writer: `write(decode(w)) == w` for every spine word and every reading |
| `tools/model_parity.py` | the model's rules, statements, relations, passage, choices and records against the old engine (`--part`, `--engine`) |
| `tools/facade_parity.py` | the facade against the old engine, call by call, for the calls render makes |
| `tools/pack_diff.py` | packs built from each engine, page by page |
| `tests/test_model_*.py`, `tests/model_no_old_engine.py` | each stratum, with broken inputs; the run-time model read with `mushaf_data` refused |

The figures per stage, and the lists of reasons, are in [history-usul-model.md](history-usul-model.md).

**Checks on the model.** `render/engine.py` picks the engine for render, the checks and the tools (`MUSHAF_ENGINE`,
default `model`; `--engine old`). Four things stay pinned to the old engine by name because they reach into its private
methods: `checks.usul_listed` (a stop inside an āyah), `checks.mudgham` (every detected occurrence with its wujūh),
`pipeline.usul_guard` guard 3 and `pipeline.gate` (a reading with no farsh), and `checks.futuh.fill` (the kubrā edition).

**Stage 5.**

Decided 2026-12-11: the model is no longer held to the old engine's output. What proves it is its own recorded output
(`tools/recorded.py`: a change shows which rāwī and sūrah moved, and the record is retaken once the change is
accepted), KFGQPC's prints (`checks.api`) and the pages.

- The old engine, the parity tools, `adapter.py` and the freeze go, after a tag (`old-engine-final`) on the last commit
  that has them. Tests of the old engine's internals go with it; a test of a fact is kept on the model.
- The pinned checks: a stop inside an āyah, the occurrences with their wujūh and a reading with no farsh are ported or
  retired; the kubrā edition's check is parked until the kubrā is rebuilt on the model.
- `data/statements/` and `data/relations/` are the authored record. **Done:** the uṣūl tables, `categories.yaml`,
  `profiles.yaml`, `constraints.yaml` and `ties.yaml` left the tree; the generators are gone and both directories are
  edited by hand and checked by `mushaf_model.validate`; statements lost `row` and `kind: engine` (now `kind: fixed`,
  `fixed.yaml`); relations rows lost `from`. **To do:** statements lose `cites`; the old listing order (`order`) and the
  record names (`record`) in `keys.yaml` leave once nothing needs them.
- The hidden keys stay hidden and the list is in data (`hidden` in `keys.yaml`); showing one is a ruling on a reading.
- The shared base (spine, paths, ruwāt, YAML, text, cache, counts) moves to its own package.
- `checks.api --quick` takes about 1½ min on the model (seconds on the old engine); a full model pack build is about
  30 to 35 minutes with seven workers, the old engine's about 11.

## 9. What this does not settle

- **Lexical tags.** The imālah classes and some word patterns are lexical knowledge in code (`patterns.py`: word
  patterns over written clusters, restated from the old detectors, with their weaknesses kept). Kept though known wrong or unproved, for correction
  with their pages: the sākin hamzah's fāʾ, ʿayn or lām told by stripping prefixes; the speaker's or addressee's tāʾ told
  from a noun's by the letter before it; `faala` by a skeleton suffix; the five never-tilted words by their letters;
  the exclusions of `imala_ra` and `imala_nas`; `sakin_stems` (a word only a farsh text has is not found); a closed list
  of root hāʾ words. Whether a letter is zāʾid (the istifhām hamzah, a zāʾid wāw or yāʾ) is a tag still to enter.
- **Engine gaps.** Categories with a table but no rule: tarqīq of the rāʾ and taghlīẓ of the lām, idghām ṣaghīr across
  words, Abū Jaʿfar's ikhfāʾ before غ and خ, the hāʾ al-taʾnīth at a stop (`imala_ha_tanith`), waqf_rasm, rawm/ishmām,
  the basmalah (`build/engine_gaps.md`; the statements build lists them). They become new rule families, at the cost in §7.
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
