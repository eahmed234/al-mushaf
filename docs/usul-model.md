# The uṣūl model: a proposed rewrite of the lower half

**Status: built; the engine since stage 4 (2026-12-10).** Proposed 2026-12-07; §8 and the dated sections below say
what was built and how it was proved. The old engine, frozen and still selectable until stage 5, is described in
[architecture.md](architecture.md) and [api.md](api.md). This document says what is wrong with its model, what
would replace it, and in what order. The decisions it needs from Eisa are listed in [§10](#10-decisions-for-eisa).

## 1. Why

Entering the furūsh forced the uṣūl to be re-proved again and again, which is why the freeze exists
([extraction.md](extraction.md)). The kubrā (Ṭayyibah) will add ṭuruq, taḥrīrāt and new rules. Eisa studies it
from January to June 2027; nothing kubrā is entered before then. The goal is that when it is, each addition is
data with a small computed diff.

**The test for this design:** a new ṭarīq, taḥrīr, wajh or rule can be added without re-reading twenty ruwāt
over 114 sūrahs to prove nothing else moved.

## 2. What causes the churn today

Today a word goes: Ḥafṣ spine word → farsh text substitution → `usul.detect` (35 regex detectors on clusters in
Ḥafṣ's ḍabṭ, plus listed places) → `cases.refine` → filters in `Mushaf._occs` → wujūh lookup → `usul.apply`
(ordered transforms) → `waqf.forms` → the taḥrīr check `constraints.allowed`.

Three properties of that pipeline cause the cost:

1. **Rules are code that pattern-matches the whole Qurʾān.** A change to a detector can move any word of any
   rāwī, so the only proof is to re-read everything (`tools/thaw_diff.py`, `tools/golden.py`). Of 197 commits,
   32 touch `usul.py`, `api.py`, `usul_tables.py` or `cases.py`, and 27 touch `data/usul`.
2. **The unit of choice is defined in code** (`WUJUH`, `SUBCATS`, `ENGINE_ONLY`, `where()`). Each finer
   distinction a book made became an engine change.
3. **Detection reads Ḥafṣ's ḍabṭ.** Farsh text written in that ḍabṭ handed the detectors inputs they had never
   seen (restated, contradicted or doubled rules).

Smaller leaks of the same kind:

- A place exception can be expressed four ways: a listed entry, `place_wujuh`, a filter in `_occs`, or a
  filter in `_live`.
- Rules read each other's choices at eight places inside transforms (`munfasil` six times, `badal`,
  `hamzatayn`).
- A taḥrīr is a table of allowed tuples that binds only when all its categories occur in one span. One
  recorded constraint (`madd_degrees`, budur 18-19) cannot be expressed that way.
- The marks a rule caused are recovered by diffing the text before and after.

## 3. What the books add

Read for this design on 2026-12-07 (`python3 tools/book.py rawd PAGE`, `muradi PAGE`). About forty pages of
the two books were read, from OCR text not yet checked against the PDFs. **These are the shapes of the data,
not rulings**; no value from these pages is entered anywhere.

### 3.1 Kubrā, from al-Mutawallī's al-Rawḍ al-Naḍīr (`rawd`)

| The book has | Pages | So the model holds |
|---|---|---|
| Ṭuruq as a tree: rāwī → ṭarīq → sub-ṭarīq → book and reading chain; about a thousand, from 37 books | rawd 133-134, 41, 67 | sources (book + chain) as the unit, in a tree under each rāwī |
| A wajh attributed to a list of books; a restriction derived by intersecting such lists | rawd 185, 336 | attributions as the data; restrictions computed |
| Restrictions stated outright in the naẓm (one wajh requires, excludes or is confined to another) | rawd 172, 179, 394 | authored implications, used to check the computed result |
| Numbered awjuh at a place | rawd 176, 185, 287 | test oracles |
| Muḥarrirūn who differ, and hedged attributions | rawd 172, 234-235, 336, 394 | an authority and a certainty on each attribution; the muḥarrir followed is an option |
| Books out of scope for a rāwī | rawd 176, 185 | scope of (book, rāwī) as data |
| A general statement narrowed by a specific one | rawd 176 | "most specific wins" among attributions, as among statements |
| Sakt in graded scopes (Ḥamzah, Idrīs, Ibn Dhakwān, Ḥafṣ) | rawd 206, 287, 336, 394 | ordered scope values, not a switch |
| Al-Azraq's badal split by whether the hamzah is intact or altered | rawd 234-235 | a statement splittable by a tag, as data |
| The waqf form on a hamzah bound to waṣl choices | rawd 287, 394 | waqf forms in the same relation as the uṣūl |
| Farsh khulf bound to the ṭarīq | rawd 176, 336 | farsh variants in the same relation |
| Rules the engine lacks: takbīr, ghunnah in lām and rāʾ, madd al-taʿẓīm, tawassuṭ of lā, hāʾ al-sakt for Yaʿqūb, rawm required at a stop | rawd 172, 176, 179, 185, 206 | new rule families (§5.3), each with statements |

### 3.2 Waqf of Ḥamzah, from al-Murādī (`muradi`)

| The book has | Pages |
|---|---|
| The kinds of takhfīf: tas-hīl, ibdāl, naql, and ḥadhf that follows the rasm only | muradi 71 |
| Two madhhabs: by taṣrīf (qiyāsī) and by rasm | muradi 72 |
| Hamz is initial, medial or final | muradi 72 |
| A sākin hamz in nine classes; a mutaḥarrik after a mutaḥarrik in nine classes | muradi 79, 102 |
| The three lengths of the ibdāl after alif, derived from two alifs meeting | muradi 94 |
| When the rasm and the qiyās agree, differ, or cannot both be followed (al-Jaʿbarī's rule) | muradi 125 |
| Counts built as products: takhfīf × stop mode × length, forms that sound alike merged | muradi 199, 221 |
| Two hamzahs in a word: product within one madhhab; the mixed product doubted | muradi 225-226, 47 |
| The waṣl choice on an earlier hamzah multiplying the count | muradi 224 |
| Counting conventions that differ (a fourth length left out; al-Nashr's count against his) | muradi 224 |
| Interaction with imālah, differing between Khalaf and Khallād | muradi 219 |
| About fifty worked masāʾil with their counts | muradi 185-232 |

## 4. The principle

**The text of a word depends only on parameters local to it. A ṭarīq never changes how a parameter acts; it
only restricts which combinations of parameters are valid.**

So text and validity are separate problems. Adding a ṭarīq or a taḥrīr touches validity alone and cannot move
a letter. Adding a wajh touches a known list of sites. Only a new or corrected rule can change text, and its
effect is a diff of one table that does not depend on the rāwī.

## 5. The layers

| # | Layer | Is | Names a rāwī? | Changes when |
|---|---|---|---|---|
| 1 | Base words | data, generated once | no | never, once proved |
| 2 | Variants | data | by reading group | a farsh place is entered |
| 3 | Rules | Python code | no | a rule is added or corrected |
| 4 | Statements | data | yes | a wajh or a finer distinction is entered |
| 5 | Relation | data | yes (sources) | a ṭarīq or taḥrīr is entered |
| 6 | Ḍabṭ writer | Python code | no | a mark convention changes |
| 7 | Boundary signs | data, a set per print or madhhab | no | a print's signs are entered |

### 5.1 Base words

Each spine word decoded into **segments**: the rasm letter, the sound it carries, and tags (hamzah and its
seat, madd letter, sākin, tanwīn, word-final, āyah-final, and the lexical tags rules need, such as
"dhāt al-yāʾ" or "yāʾ al-iḍāfah"). It is Ḥafṣ's word with his uṣūl un-applied: his madd, his ṣilah and his
sakt are not in it.

The rasm letter stays on the segment through every rule. Rules and the waqf of Ḥamzah both need it, and the
writer needs it to place marks.

**Proof:** Ḥafṣ is an ordinary rāwī here. His statements applied to the base words must regenerate the spine,
all 77k words. That is the oracle for the decoder and the writer together.

### 5.2 Variants

A farsh place replaces segments of a base word for a group of readers. The replacement is written as
segments, not as text in Ḥafṣ's ḍabṭ, so no rule ever sees a spelling convention. Today's `farsh_text` is
decoded into this once, by the same decoder as the spine.

### 5.3 Rules

About 35 families (today's detectors, regrouped), each a function `pattern → action` over segments, with
parameters. A rule:

- never names a rāwī and never reads a place list;
- reads its own word and its neighbours' edge segments only;
- reports which segments it touched, so marks are exact and nothing is diffed;
- runs in a fixed stratum. A rule may read what earlier strata left, never another rule's choice.

Strata, in order: (a) word shape (variants, yāʾāt, hāʾ al-kināyah, mīm al-jamʿ); (b) hamz (single, double,
naql, sakt, badal); (c) idghām; (d) imālah, rāʾ and lām; (e) madd, computed last from what is left: a madd
letter before a hamzah that survived, or was altered, or before a sukūn. The eight cross-rule reads of today
become reads of the segment state.

Rules stay Python. A rule language in YAML would be a second engine to maintain.

A site is `(rule, ref, segment)`. The full list of sites is a table computed from layers 1-3 with no rāwī in
it. That table is what a rule change is diffed against.

### 5.4 Statements

One shape for everything a book says about a rule:

```yaml
- id: badal                    # the choice key
  rule: madd_badal
  where: {}                    # a selector over tags and places; empty = every site
  values:
    warsh: [qasr, tawassut, tul]
    default: [qasr]
  cite: wafi NN
- id: badal@israil             # a narrower selector wins over a wider one
  rule: madd_badal
  where: {lemma: israil}
  values: {warsh: [qasr]}
  cite: wafi NN
```

(The values shown are placeholders for the shape, not data.)

- **Most specific wins.** A place beats a lemma, a lemma beats a tag, a tag beats the empty selector. Two
  statements of equal rank on one site are an error the build reports.
- **Exceptions have three verbs and no others:** replace the input (a variant, layer 2); set a parameter at a
  selector (a statement); trigger or block a rule at a selector (a statement whose value is on/off). These
  replace listed entries, `place_wujuh` and the filters in `_occs` and `_live`.
- **The statement id is the choice key.** A finer distinction (badal by intact or altered hamzah, rawd
  234-235) is a new statement with a narrower selector, perhaps a new tag. No engine change, and text
  identical until its values differ.
- Ids are kept equal to today's keys wherever today's key exists, so the packs do not change.
- Generated from today's tables (193 table cases, 421 listed entries, 6 options, 4 kubrā extras), not
  re-read from the books.

### 5.5 The relation

What may be read together. Three kinds of row, all over statement values:

1. **Sources.** A tree under each rāwī ending in leaves (book + chain). An attribution says: this value of
   this statement is carried by these sources, according to this authority, with this certainty. A selection
   is valid when at least one in-scope leaf carries every value in it. Restrictions fall out; nobody writes
   them.
2. **Implications.** "A requires B", "A excludes B", as the naẓm states them. With sources entered they are
   checks on the computed result. Without sources (the ṣughrā today: 22 entries in `data/constraints.yaml`)
   they are the data.
3. **Equalities.** Statements that move together (today's `tied`).

Farsh variants and waqf forms are statement values like any other, so both can be bound here (rawd 176, 287,
336, 394). Ordered values (sakt's scopes, madd lengths) are declared ordered, so "at least" and "no longer
than" can be said; that is what `madd_degrees` lacks today.

The ṣughrā is the case where each rāwī has one source and the implications are few. Nothing in layers 1-4
knows which case it is in.

### 5.6 The ḍabṭ writer

Segments → printed text and marks, for one muṣḥaf convention. It is the only place that knows how a madd, a
tas-hīl or an imālah is drawn. The KFGQPC comparison (618,664 of 619,390 words agree today) stays as its
external check.

### 5.7 Boundary signs

Pause signs and sajdah signs are not part of a reading. They differ between prints (the 13-line prints place
more stops) and sajdah places differ by madhhab (Eisa, 2026-12-07). So they are not in the base words and no
rule reads them. A **sign set** is its own table, `ref → sign`, named for the print or madhhab it follows; the
writer is given one. The set in the spine is KFGQPC's for Ḥafṣ. Spike B already moved these signs off the
letters onto the word's end; the next step takes them out of the word altogether.

What a rule may need is whether the reader stops, which is a choice of the reader (`at_stop`), not a sign.

## 6. Waqf of Ḥamzah

Rebuilt as a stratum of its own after (e), on the stopped word only. Today `mushaf_data/waqf.py` returns flat
label strings from nested conditions, has no tawassuṭ, carries the madhhab only as a label prefix, and takes
an unrestricted product across hamzahs. It is in the frozen list, so it is replaced with the rest, not
patched.

1. **Classify** each hamzah from its segment: position; sākin or its vowel; what precedes (alif, another madd
   or līn letter, a sound sākin, a vowel); its rasm seat. The classes are the book's (muradi 72, 79, 102).
2. **Each class yields derivations**, each a record: madhhab (qiyāsī / rasmī), takhfīf (ibdāl, tas-hīl,
   naql, idghām, ḥadhf), stop mode (iskān, rawm, ishmām), length. Which stop modes a vowel allows is one
   general table, not repeated per class.
3. **Merge** derivations whose segments come out the same (muradi 199). The count shown is of distinct
   results; each keeps the list of derivations behind it, which is what the word card can explain.
4. **Combine** hamzahs of one word by product within one madhhab (muradi 225-226). The mixed product and the
   extra length are options, since the books differ on them (muradi 47, 224).
5. **Bind** to the waṣl choices (sakt, naql) through the relation, not in this code (muradi 224; rawd 287,
   394).

The recurring bundles become named sets of derivations: the three lengths of ibdāl after alif (muradi 94),
the five that add tas-hīl with rawm (muradi 221), the rasm sets. A class refers to bundles; it does not list
labels.

**Proof:** al-Murādī's masāʾil (muradi 185-232) as a test file of (ref, count), read from the pages and
checked against the PDF; and today's `waqf.forms` as oracle wherever the two are meant to agree, with each
difference listed and explained.

## 7. What a change costs

| Change | Touches | Proof needed |
|---|---|---|
| New ṭarīq, source or taḥrīr | layer 5 | none on text; the valid selections before and after, diffed |
| New wajh | layer 4 | the statement's sites, listed by the build |
| Finer distinction | layer 4 (maybe a tag) | text identical; the build asserts it |
| New rule | layer 3, then layer 4 | only sites the rule matches differ |
| Rule correction | layer 3 | a diff of the site table, which has no rāwī in it |
| New farsh place | layer 2 | the word and its two neighbours |

The freeze is replaced by these typed diffs: each kind of change declares what it may move, and the build
fails if anything else moved.

## 8. Order of work

The old engine stays in place and is the oracle throughout. Nothing frozen is edited; the new code is a new
package beside `mushaf_data/`.

1. **Spike.** Segments, the decoder, the writer, and the Ḥafṣ round trip over the whole spine. Then three
   families that interact (yāʾ al-iḍāfah, ṣilah, madd) to word-for-word parity with the old engine for all
   twenty ruwāt. The spike answers whether the segment model holds; if it does not, this document changes
   before more is built.
2. **Port the remaining families**, one stratum at a time, each to parity.
3. **Generate tags and statements** from today's tables; the build reports any table row it could not
   express.
4. **The relation layer**, with today's 22 constraints as implications and the packs' refusals (2,703, all
   Warsh's) as the check.
5. **Waqf of Ḥamzah** as in §6.
6. **Swap** the `Mushaf` facade onto the new package. Acceptance: the reading packs are byte-identical
   (pack/v5), all checks in [checks.md](checks.md) pass. (Warsh's packs will not be: validity is now per whole reading
   (§10.1), but pack/v5 stores the taḥrīr per page, as constraints that bind where their keys occur, and the catalogue's
   `binds` by page, so those tables must be restated and the schema probably bumped; the other nineteen stay identical.) Then retire the old engine and the freeze.

**Step 6 in stages** (the survey of 2026-12-08 found the model could not yet stand alone as an engine: the parity fed
it the old engine's span, farsh selection, resolved choice and stop label, and three choice keys had no site). Each
stage can ship and be undone alone; nothing reaches the site before stage 4, and the switch itself waits for Eisa.

| Stage | What | Acceptance |
|---|---|---|
| 0 | Close the model's gaps, no output change: the three keys' sites (part 1, below); the slot projection and page stops; the farsh selection (khulf, the `farsh:` keys); each rule hit mapped to the per-word rule record the render draws from; the default selection and ties from the relation | the parity runs with no old-engine input |
| 1 | A facade in the new package with today's call signature | old against new on every page of every rāwī: 0 unexplained differences |
| 2 | Packs built from both engines and diffed | the pack diff equals a listed diff, page by page, each reason named |
| 3 | Whole-reading validity in the packs | the web's global check equals the new validity function |
| 4 | The checks moved over, KFGQPC re-baselined, push and deploy (with Eisa) | `docs/checks.md` passes (done 2026-12-10: "Stage 4", below) |
| 5 | The old engine and the freeze retired, the checks still pinned to it ported or retired ("Stage 4", "For stage 5") | — |

Not in the swap: correcting the detectors kept as they were, new rule families, kubrā, new visible keys.

Kubrā data (sources, attributions, the new rule families) comes after step 6 and after Eisa's class.

### Spike A, done 2026-12-07

`mushaf_model/` holds the segment type, the decoder and the writer; `python3 tools/model_roundtrip.py` (about
70 s; `--quick`) decodes and rewrites the spine and every rāwī's default reading: 1,626,016 words, no failure. (The first run
found one, a misplaced kasrah in Hishām's farsh text at 73:20:8, since fixed in `data/farsh_edits/073.yaml`.)

What it found, to carry into step 1's second half and §5.1:

- The texts use 72 code points; an unknown one is an error.
- 873 words keep a mark order the writer would not write (`Seg.order`): 863 from `data/farsh_text`, typed
  with unsorted marks, and 10 from the old engine's imālah. Layer 2 written as segments removes them.
- Two glyphs have two meanings: the tas-hīl dot is also the ishmām of 12:11, and the small sīn is sakt
  except on a ṣād. The segment stores the meaning; the writer picks the glyph.
- A hamzah with tas-hīl on a seat hides its vowel and which hamzah it was. So base words come from the spine
  only, never from a reading's text.
- Open or closed tanwīn and a missing sukūn depend on the next word. They belong to the idghām stratum, not
  to the base word.
- Pause and sajdah signs sit on a letter in the text. They should be properties of the word boundary that
  the writer places; the old engine writes a ṣilah letter after the pause sign at 154 words.
- A segment is now one written cluster; it should be one letter, with small letters as segments of their
  own (the decoder already makes them so).

## 9. What this does not settle

- Whether lexical tags are entered by hand, derived from a morphology source, or generated from today's
  listed entries only. Step 3 will show how many tags are needed.
- How the packs carry a relation with hundreds of sources. Today a pack tabulates every choice of a page;
  with sources the valid set may need a different encoding. A pack schema bump is expected when kubrā
  arrives, not before.
- The engine gaps in `build/engine_gaps.md` (idghām ṣaghīr across words, tarqīq, taghlīẓ, …). They become
  new rule families after the swap, at the cost in §7.

## 10. Decisions for Eisa

1. **Decided 2026-12-08 (Eisa): per whole reading** (decisions.md, Reading rulings; `scope="reading"` is the default).
   **Validity: per span or per reading.** Today a constraint binds only when its categories meet in the span
   read. The book ties restrictions to the source a reading follows (rawd 133 fn 1, 336), which makes
   validity a property of the whole selection. The design assumes the second; the app would then refuse a
   combination even on a page where only one side of it occurs.
2. **Which muḥarrir is the default** where they differ (rawd 235, 336), and whether the others are options
   or left out. Not needed before the class.
3. **Whether al-Rawḍ al-Naḍīr is the kubrā source**, or the class's own text. The design needs only that the
   source lists books per wajh.
4. **Waqf counting:** al-Murādī's regular way (product within a madhhab) as the default, with the mixed
   product as an option or left out (muradi 225-226, 47).
5. **Go-ahead for the spike** (§8 step 1), in a new package, by a writing session audited here.

### Spike B, done 2026-12-07

`mushaf_model/base.py` (base words and tags), `rules.py` (yāʾ al-iḍāfah, ṣilah, madd; no rāwī id and no slot,
which a test checks) and `adapter.py` (throwaway: each rāwī's values from today's tables).
`python3 tools/model_parity.py` (about 4 min; `--quick`) compares with the old engine.

- **Ḥafṣ:** base words + his values + the writer give all 77,430 spine words.
- **Twenty ruwāt, default choices:** 1,492,102 words compared (56,484 skipped: another family or a farsh text
  changed them), 1,489,326 equal, 2,756 differ only in where a pause sign is written, 20 differ.
- **Non-default wujūh, sampled:** 9,244 compared, 18 differ.

The 38 differences, none special-cased in a rule:

1. 31:13:6, seventeen ruwāt: the next word is a farsh text typed with its marks out of order, so the rule sees
   no vowel on it. Goes away when layer 2 is segments.
2. 99:8:6, Hishām: the old engine applies no listed rule to the last word of the span it is asked to read,
   so it prints Ḥafṣ's ṣilah there (and sukūn when the span runs on into sūrah 100). The new rule writes
   Hishām's listed value. The page settles it for the new rule: sukūn in both words, joined and at a stop
   (wafi 71). An old-engine fault, at any span's last word that has a listed rule.
3. 57:13:6, Ḥamzah's two ruwāt: their farsh text of the next word opens with a hamzah (wafi 367). The old
   munfaṣil detector fires only where Ḥafṣ's text has a madd sign; the new rule sees the hamzah. The books
   say nothing of the madd here; the Ḥamzah print (books/, its page 539) draws the madd sign, as the new
   rule does. An old-engine fault wherever a farsh text creates a munfaṣil Ḥafṣ does not have.
4. Eighteen under non-default choices (Qālūn's ṣilah of the mīm before a hamzah at three places, Ibn Jammāz's
   27:28:4): the old engine draws the madd sign or not depending on whether the āyah has another munfaṣil. That
   is the cross-rule read this design removes.
5. The pause-sign cases: the old engine drops or misplaces the sign beside a ṣilah letter.

What it changes above:

- **§5.3:** four of the eight cross-rule reads became reads of segment state (the three ṣilah kinds and
  yāʾ al-iḍāfah → munfaṣil); the other four belong to families not yet ported. A rule may *write* a neighbour
  only through the stratum that owns the mark (the ṣilah of a mīm removes the next word's idghām shaddah).
- **§5.1:** the neighbour interface is the next word's first segment plus lexical tags on it (the article).
  Nine tags so far; three come from patterns hidden in the old code (`ROOT_HA`, the mīm al-jamʿ regex,
  `_inner_munfasil`), which step 3 must turn into data.
- **§5.4:** which case a site falls in is a selector, not a fixed fact: four yāʾāt are filed under "before a
  hamzah" where the next word has none.
- **§5.6:** what a stop does to written forms needs stating: the spine writes waṣl forms at an āyah's end.
- **§8:** layer 2 as segments should come before the remaining families, since one mis-typed farsh text
  caused 17 of the 20 default differences.
- The new rules find 17-25 muttaṣil sites a rāwī (a hamzah on a kashida) and a few badal sites the old
  detectors miss; no text changes, but the statements layer will carry them.

### Spike C, done 2026-12-07

`mushaf_model/signs.py` (the sign set of §5.7; the spine's is named `kfgqpc-hafs`) and `variants.py` (layer 2:
5,801 reading groups at 2,920 places as segments, 2,881 of them not Ḥafṣ's). Base words and variants carry no
boundary sign; the writer is given a set. `tools/model_parity.py` now compares farsh words.

- **Default choices, after the farsh fixes below:** 1,514,969 words compared (33,617 skipped: another
  family), 1,511,466 equal, 578 the same segments in another mark order, 2,885 sign-only, 3 old-engine faults
  (99:8:6, 57:13:6), 37 plain differences. Non-default sample: 9,339 compared, 0 plain differences, 18 under
  the cross-rule fault. Ḥafṣ still regenerates the spine; the round trip has 0 failures.
- **Variants against Ḥafṣ's word:** 1,074 differ in letters, 1,589 in vowels only, 84 in ḍabṭ only, 134 only
  by a feature (ishmām, ikhtilās).
- **Farsh texts fixed:** 36 groups had a vowel or shaddah typed after the small alif, which no decoder can
  read as meant. Fixed in `data/farsh_edits` (mark order only, 35 places). Left: 39:56:4 (Abū Jaʿfar, a vowel
  on the high yāʾ, which the writer cannot draw yet) and 43:58:2 (a tas-hīl dot on a small alif after a bare
  alif: whether that alif is the hamzah's seat is not on the page read).
- **The plain differences left** are places where the old detectors misread a farsh text because it lacks
  Ḥafṣ's marks: a madd lāzim before a shaddah the farsh creates (2:236:9, 2:237:6, 33:49:12, 17:23:10), a
  munfaṣil the farsh creates (4:135:29, 10:11:8, 37:102:17), Abū Jaʿfar's ṣilah of the mīm before an idghām
  (16:66:7, 23:21:7). Today's tables support the new text in each. The tenth, Ibn Dhakwān's 10:89:7, was
  a data fault and is fixed: his nūn is light (wafi 288), so the alif is madd aṣlī and takes no madd sign;
  where the nūn has a shaddah it is madd lāzim, read long (Eisa, 2026-12-07).

What it changes above:

- **§5.2:** a variant can be *lexical*: where two groups of a place differ only in a mark a rule owns
  (6:90:6 with and without the ṣilah, 9:36:6 with and without the madd), the variant is itself the choice and
  the rule is blocked there. Un-applying removes only marks some rule can write back.
- **§5.7:** fourteen farsh texts lack the spine's sign and none carries another, so texts are validated
  against the sign set, never read for signs.
- **§5.6:** the writer cannot yet draw a vowel on an attached small letter.

### Hamz stratum, done 2026-12-07

`mushaf_model/hamz.py`: strata (b) inside a word, then (b2) across words, both before madd (e). Ported: ibdāl of a
sākin hamzah, naql (the article, across words, the listed ones), two hamzahs in a word (with the listed and the
article-after-istifhām cases), two hamzahs across words (agreeing and differing), the single hamzah's listed changes,
the fāʾ after a ḍammah, ḥadhf of the ḍammah, sakt of the openings; sakt_al and sakt_mafsul write nothing, so their
rules find sites only. Left out: the waqf of Ḥamzah (§6). The tests are `tests/test_model_hamz.py`.

- **Ḥafṣ:** still all 77,430 spine words; the round trip has 0 failures.
- **Default choices:** 1,525,943 words compared (was 1,514,969); 22,643 skipped (was 33,617), none for a hamz
  family. 1,522,406 equal, 580 order, 2,918 sign-only, 3 old-engine faults, 36 plain differences. The 36 are
  spike C's farsh-madd words (2:236:9, 2:237:6, 4:135:29, 10:11:8, 17:23:10, 33:49:12, 37:102:17, 16:66:7,
  23:21:7). No hamz word differs.
- **Non-default sample:** 39,572 compared, 0 plain differences. There are 24 old-engine faults: 18 cross-reads of
  spike B's kind, and 6 under a new heading, `fault:naql_wasl`. At Warsh's 6:143:10 and 10:59:14, with tas-hīl
  of the article's hamzat al-waṣl, the old naql_word writes the waṣl as its ibdāl alif whatever the wajh. The
  page gives both wujūh to every reader (wafi 87).

Each old special case below now follows from the order of the strata, not from code that names it:

- A ṣilah letter before a hamzah blocks naql and sakt. The old transform checked the word before for a small
  wāw or yāʾ. Here the ṣilah stratum has already run, so no sākin is left. About 8,800 naql and sakt sites
  are "old only after silah_mim" over the twenty ruwāt: the old detector found them, its transform did nothing.
  The reverse, where a listed sukūn ends the word (3:75, Ḥamzah's ruwāt and others), gives a few "new only" sites.
- Isqāṭ of the first of two hamzahs leaves a munfaṣil, not a muttaṣil (wafi 92). The madd stratum sees the
  word as it is now; about 140 sites over the twenty ruwāt move from muttaṣil to munfaṣil.
- After naql, qaṣr of the badal drops the glyph of أٓ (tag `naql_madd`). The old transform read the badal's
  choice inside the naql.
- The ḥarakah naql gives is ʿāriḍ, so the madd lāzim before it stays (ءَآلَٰنَ). The sākin is tagged
  `naql_vowel`.
- Two hamzahs in a word are handled before naql across words, as the old "consumed" path did. The
  hamzatayn_kal ibdāl of the second hamzah removes the badal (the old `_live`). The alif from an ibdāl is not
  a badal (`from_hamzah`).

Found on the way:

- al-Sūsī's أرجئه (7:111:2, 26:36:2) is taḥqīq (wafi 100). The listed entry of `ibdal_sakin` has no places, and
  its word has a hamzah the spine word lacks. The adapter matches it with the hamzah left out (`unanchored`); a
  step-3 selector should carry this.
- The old badal detector over-reaches at 6:54:18 (a tanwīn's alif) and 60:4:14 (the madd between two hamzahs).
  The old ibdal_sakin detector misses 35:43:5 for Ḥamzah's ruwāt. The new rules find muttaṣil sites on kashida hamzahs,
  as in spike B. These are site differences only; no text changes.
- For Ḥamzah's two ruwāt and Hishām, the waqf chapter's categories come from §6's tables. The adapter answers
  them with the chapter's first wajh, and the parity leaves those sites out of the comparison.

Left for later: hamz_waqf (§6); madd_lazim_haraka; the badal after a hamzah eased by hamzatayn_listed (42 sites
"old only", no text change, since the badal is not drawn).

### Idghām stratum, done 2026-12-07

`mushaf_model/idgham.py`, stratum (c): after the hamz strata (b, b2) and before madd (e). It holds the ḍabṭ of a final
nūn sākinah or tanwīn, the iltiqāʾ al-sākinayn, al-Sūsī's idghām kabīr (across words, the mīm before bāʾ, inside a
word), the named idghām ṣaghīr inside one word, and Khalaf's idghām without ghunnah. `mushaf_model/shape.py` adds two
word-shape families to stratum (a), the hāʾ and mīm of the plural pronoun and the yāʾāt al-zawāʾid. Neither was tied to
waqf. The yāʾ zāʾidah had to come first: al-Sūsī's يَهۡدِيَنِۦ رَبِّي (18:24) has no idghām only because the kept yāʾ
ends the word. Left out: imālah, rāʾ, lām, the waqf of Ḥamzah, and the idghām ṣaghīr across words (an engine gap). The
tests are `tests/test_model_idgham.py`.

The ḍabṭ that depends on the next word is now the stratum's (§5.1; spike A's finding). Base words carry a final nūn with
sukūn and a tanwīn closed, and drop the shaddah that a nūn or tanwīn put on the next word's first letter within an
āyah. The rule writes each back from the next word as the reading has it: iẓhār, iqlāb, ikhfāʾ, or idghām with the
shaddah on ر ل م ن (wafi 138). It is the same for every rāwī; Abū Jaʿfar's ikhfāʾ before غ خ is not an engine
category. Ḥafṣ's spine fits it with one exception, his sakt in مَنۡۜ رَاقٖ. A sūrah's last word is written for the
basmalah's bāʾ (tag `before_basmalah`).

- **Ḥafṣ:** all 77,430 spine words; the round trip has 0 failures.
- **Default choices:** 1,533,874 words compared (was 1,525,943); 14,712 skipped (was 22,643), all imālah but 21.
  1,529,009 equal, 575 order, 2,926 sign-only, 1,324 old-engine faults, 40 plain differences. 36 are spike C's
  farsh-madd words; the other 4 are 27:36:5 (Ḥamzah's two ruwāt, Ruways, Rawḥ), the same kind: a madd lāzim before the
  shaddah their farsh text creates, compared now that the yāʾ zāʾidah is ported.
- **Non-default sample:** 44,548 compared, 0 plain differences, 26 faults (spike B's 18, the hamz stratum's 6, 2
  `fault:dabt`).

Two new fault headings, each checked against the old text itself:

- `fault:ghunna_alif` (1,051 words, Khalaf ʿan Ḥamzah): the old idgham_ghunna detector reads only a word's last written
  letter, so a fatḥ tanwīn written before its alif is never a site. wafi 138 gives Khalaf idghām without ghunnah for
  every nūn sākinah and tanwīn before wāw and yāʾ. The same miss gives about 1,000 "new only" ghunna sites a rāwī,
  where the text does not change.
- `fault:dabt` (270 words): the old text breaks the nūn's rules against its own next word, and the new text keeps them.
  The old engine kept Ḥafṣ's ḍabṭ where the reading's next letter is another (دَرَجَٰتِ مَن, Qālūn 12:76; مَن رَّاقٖ
  for all but Ḥafṣ, 75:27), or a farsh text was typed with the closed tanwīn (رَفَثٞ وَلَا, 2:197). KFGQPC writes the
  new text wherever its numbering lets the word be found: Qālūn 12:76, 104:8, 11:111, 64:9, 8:18, al-Bazzī and
  al-Dūrī 2:197, al-Dūrī 40:35. A test checks that a broken ḍabṭ rule there still counts as a plain difference.

Interactions the old engine handled with special cases or not at all, which now follow from the order:

- A kept yāʾ zāʾidah before a hamzah is a munfaṣil. The old transform read the munfaṣil's choice; here stratum (e)
  finds the small yāʾ.
- Naql into a tanwīn leaves the next letter as the hamzah's seat, so the tanwīn keeps a hamzah's ḍabṭ.
- The mīm's ṣilah ends the word in a madd letter. The hāʾ, mīm and in-word idghām sites the old detector found on
  Ḥafṣ's sākin mīm (about 500 "old only after silah_mim") change no text.
- Before al-Sūsī's merged letter, a madd letter takes madd, tawassuṭ or qaṣr (wafi 66), a madd not drawn. The merged
  letter is tagged `merged` and the madd lāzim rule leaves it, as the old engine did.

Left for later: imālah (14,691 words skipped), rāʾ and lām, the waqf of Ḥamzah (§6), the idghām ṣaghīr across words
and Abū Jaʿfar's ikhfāʾ before غ خ (engine gaps, which need the statements layer), the mīm sākinah's ḍabṭ (still
Ḥafṣ's in the base). Two farsh-text fixes are possible but not made, since the new model no longer reads those marks:
the closed tanwīn typed before an idghām or ikhfāʾ letter (2:197 and the like), and the iqlāb typed at 104:8.

### Imālah stratum, done 2026-12-08

`mushaf_model/imala.py`, stratum (d): after idghām (c), before madd (e). One rule, `imala`, for every imālah category of
the old engine: fatḥ, taqlīl and imālah of dhawāt al-yāʾ and al-rāʾ, the alif before a final rāʾ, the word lists (جاء،
شاء، زاد, Ḥamzah's verbs, al-Dūrī ʿan al-Kisāʾī's words, التوراة, الناس, الكافرين), أدرى, the letters of the openings, رأى,
the listed words, the ruʾūs al-āy of the eleven sūrahs and the alif before a sākin in waṣl. The word's class is a tag of
its base word (`imala:<class>` on the letter that takes the sign, found by the old detectors in the word's own text); the
rule decides the case from what is around it: a stop, a hamzat waṣl next, the verse count. Left out: the hāʾ al-taʾnīth
at a stop (no engine category), rāʾ and lām. The tests are `tests/test_model_imala.py`.

- **Ḥafṣ:** all 77,430 spine words; the round trip has 0 failures (his مجراها stays in his base word).
- **Default choices:** 1,548,565 words compared (was 1,533,874); 21 skipped (was 14,712): variant_data 13, waqf 8, no
  imālah. 1,542,942 equal, 1,303 order (was 575), 2,927 sign-only, 1,353 old-engine faults, 40 plain differences: the
  same 40 farsh-madd words as before. No imālah word differs, and no imālah site is in one engine only. The faults are
  the earlier headings; ghunna_alif is 1,080 (was 1,051), the same miss on words now compared.
- **Non-default sample:** 71,566 compared (was 44,548), 0 plain differences, 38 faults (spike B's 18, the hamz
  stratum's 6, `fault:dabt` 14 on words now compared). Every imālah key in the sample reached a value other than its
  first.

The verse count is the reading's, not the rule's: `Passage.count`, which the parity sets from the old engine's
`RAS_COUNT` (Warsh's Madanī, Abū ʿAmr's Baṣrī). A test gives the rules the Kūfī count instead and sees the difference.

One new fault heading, checked against the old text and KFGQPC:

- `fault:stop_madd` (0 in both runs; found at 20:73:14 when the sample changed): an āyah's last word before an āyah
  that opens with a hamzah, read at a stop. KFGQPC writes the munfaṣil's waṣl form there per rāwī: 20:73's last word
  (its 20:72 in the Madanī count) with the madd sign for Ḥafṣ, Shuʿbah and Warsh, without it for Qālūn and al-Bazzī
  (qaṣr, wafi 74). The old engine has no munfaṣil occurrence at a stop and keeps the spine's sign for everyone. The
  munfaṣil rule now writes its sign at a stop too, but not after a sūrah's last word (tag `sura_end`). A test checks
  that a broken munfaṣil value there (Ḥafṣ given qaṣr) is still a plain difference.

Interactions the old engine handled by detecting on the text before any transform, which here follow from the class
being a tag of the base word, and from the order:

- al-Sūsī's idghām of a rāʾ with kasrah does not stop the imālah of the alif before it: the idghām is ʿāriḍ (wafi 65).
  The class was read before stratum (c) took the kasrah off.
- An eased, dropped or moved hamzah (ibdāl in المأوى, naql in الأولى) does not change the class; the tag stays on its
  letter through stratum (b). The old `_imala` recomputed its cluster index after a naql; segments need not.
- Idghām reads the next word's first letter with its fatḥah, not the sign; madd (e) reads a fatḥah with the sign as a
  fatḥah (جاء's muttaṣil for Ḥamzah).
- The old engine's filters are the rule's: the five words never tilted (wafi 142-143, tag `never_mumal`); a listed word
  only where no class marks it and not at a stop; أدرى over dhawāt al-yāʾ (wafi 285); the alif before a sākin in waṣl
  (wafi 155-156; al-Sūsī's khulf after a rāʾ, wafi 156); the ى after a tanwīn at a stop only.

Found on the way:

- The old engine writes the sign after a dagger alif (on الكافرين, ديارهم …), KFGQPC before it. The decoder now reads a
  sign after a dagger whose letter has no vowel as the letter's (its fatḥah's place), keeping the order, so these words
  compare as `order` (575 → 1,303); the writer puts the sign on the letter, as KFGQPC does.
- 23:44:4 and 3:28:21 are listed words whose old transform marks no letter (the alif carries a fatḥ tanwīn); the rule
  finds the site and changes nothing, as the old engine did (tag `…:void`).

Left for later: rāʾ (tarqīq) and lām (taghlīẓ), next; the waqf of Ḥamzah (§6); the hāʾ al-taʾnīth at a stop
(`data/usul/imala_ha_tanith.yaml`, not an engine category); whether a stopped reading should carry the munfaṣil's waṣl
form at an āyah's end (KFGQPC's convention, followed here) is a print convention the statements layer should own.

### Rāʾ and lām, 2026-12-08: nothing to port

The old engine has the two categories, `tarqiq_ra` and `taghliz_lam`, and nothing else. Their values are in
`mushaf_data.usul.WUJUH` through `FEATURE_ONLY` (the categories that leave the text alone); no detector emits them,
`usul_tables.listed_cats` reads none of their listed entries, and no transform writes them. Over the 114 sūrahs, each
read whole, the twenty ruwāt have 627,120 occurrences and none of either, so `Mushaf.choices` never offers them and no
text depends on them. No module and no test was added for them: two rules that find nothing would prove nothing. The
parity numbers are the imālah stratum's, unchanged.

After this, the only words the parity still skips for an unported family are the waqf of Ḥamzah's (`hamz_waqf_final`,
`hamz_waqf_mid`, `hamz_waqf_zaid`; §6). `madd_lazim_haraka` is still on the hamz stratum's left-for-later list.

Left for later: everything the books and the two tables say about the rāʾ and the lām, an engine gap (§9) that becomes a
rule family after the swap. None of it changes the muṣḥaf's letters; it is a feature of the reading.

- The rāʾ: Warsh's tarqīq after a sākin yāʾ or a joined kasrah (wafi 161-162), its exceptions (a ḥarf istiʿlāʾ between,
  the foreign names, a repeated rāʾ: wafi 163-164) and its khulf words (wafi 164-165); a sākin rāʾ after a lāzim kasrah
  for all, and before a ḥarf istiʿlāʾ (wafi 165-166); a kasrah in another word or ʿāriḍ (wafi 167); the rāʾ with kasrah,
  and the rāʾ at a stop, by what is before it: a kasrah, a tilted letter, a sākin yāʾ, or rawm (wafi 168-170); Abū
  Jaʿfar as Qālūn (idah 146), Yaʿqūb and Khalaf by agreement (idah 147).
- The lām: Warsh's taghlīẓ after ṣ, ṭ, ẓ (wafi 171); his khulf with an alif between and on a final lām at a stop, and
  the lām before an alif of dhawāt al-yāʾ, taghlīẓ with its fatḥ and tarqīq with its taqlīl (wafi 172); the lām of the
  name Allāh after a kasrah, and after a fatḥah or ḍammah (wafi 173).
- The data waiting for it: `data/usul/tarqiq_ra.yaml` (11 cases, 22 listed entries), `data/usul/taghliz_lam.yaml` (4
  cases, 6 listed entries), and al-Ḍabbāʿ's taḥrīr rows that tie Warsh's tarqīq to his badal (`data/tahrir/dabba.yaml`).

### Waqf of Ḥamzah, done 2026-12-08

`mushaf_model/waqf.py`, stratum (f): after madd (e), on the stopped word only, as §6 sets it out. The old engine read the
three ruwāt's stopped word by `mushaf_data.waqf.forms` (its `hamz_waqf_*` categories are dropped for them and taḥqīq for
everyone else), so that function is the stratum's oracle. The tests are `tests/test_model_waqf.py`.

- **Classify:** each hamzah after the word's first letter (Hishām: the final one only) is a `Hamzah` computed from the
  segments: position, own vowel, what is before it (alif, sākin, a vowel), seat, made medial by a zāʾid letter. Which
  hamzahs a reader changes is a parameter, `waqf_hamz` (none / final / all), the adapter's, not a rāwī in the rule.
- **Derive:** each class yields `Derivation` records (madhhab q / r / b, takhfīf, stop mode, length) with the clusters
  they write; the modes a final result allows are one table (`MODES`), the lengths another (`LENGTHS`: three with iskān
  and ishmām, muradi 94; two with rawm, muradi 207-208, 222). Al-Jaʿbarī's rule (muradi 125) settles the madhhab: a class
  with no rasmī derivation is both madhhabs'. Bundles are named (`BUNDLES`: muradi 94, 221, the rasm wāw and yāʾ).
- **Merge:** results with the same segments, modes and lengths are one (`forms`), each with every combination behind it:
  the ḥadhf of a hamzah with no image after an alif sounds as the ibdāl with madd or qaṣr (muradi 225).
- **Combine:** the product within one madhhab (muradi 225-226): هؤلاء 15 + 4 = 19 for Ḥamzah, 5 for Hishām.
- **Options** (`OPTIONS`, all off; one per kind of derivation, each with its page): `mixed` (the product across
  madhhabs, muradi 226), `extra_length` (the madd for the sākin, muradi 222, 224), `tahqiq_sakin` (taḥqīq of a final
  hamzah sākin in the word: outside the qaṣīd, muradi 187), `next_letter_image` (the madd wāw after a ḍamm hamzah with
  no image read as its image: the other rasm hypothesis, muradi 205, 231), `hadhf_kasr` (the ḥadhf keeping the kasrah:
  the qaṣīd calls it fallen, wafi 121; muradi 231), `akhfash_tashil` (tas-hīl toward the letter of the vowel before:
  muʿḍal, wafi 120-121; muradi 230, 232), `rasm_letter` (the rasm letter of a medial hamzah after a vowel or an alif:
  al-Jaʿbarī's rule, muradi 125; after a vowel 232, after an alif 206, 208, 225; wafi 119 takes the rasm only where
  transmitted and names words after an alif as not read so: Eisa's ruling of 2026-12-08, decisions.md).
- **The rāwī's own word:** the stratum, the tests' `stopped` and the oracle take the word as the rāwī reads it, his
  farsh text's variant where he has one (`tools/model_parity.rawi_word`, as `compare` builds the passage).
- **Bind (step 5): not built.** The relation layer does not exist yet. The stratum reads the stopped word as the earlier
  strata left it and names only its own derivations (`Result.derivations`, each with an `id`); a relation row binding a
  derivation id to a waṣl value (sakt, naql on an earlier hamzah: muradi 207, 224, 232) is the seam.
- **The adapter:** `waqf` is the old label (`Word.waqf` of `Mushaf.read`, "+"-joined per hamzah). Every derivation the
  old function has carries its label (`Derivation.old`); the rule takes the combination with that label (mixed ones too).

Parity (`python3 tools/model_parity.py`; before and after in `build/waqf/`):

- **Ḥafṣ:** still all 77,430 spine words; the round trip has 0 failures (Ḥafṣ's `waqf_hamz` is none).
- **Default choices:** 1,548,573 words compared (was 1,548,565); 13 skipped (was 21), all variant_data: the 8 `waqf`
  skips are now compared, all equal. 40 plain differences, the same farsh-madd words; 1,353 faults, the earlier headings.
- **Non-default sample:** 71,587 compared (was 71,566), 0 skipped (was 21, all waqf), 0 plain differences, 38 faults as
  before.
- **The waqf part** (new): āyāt ending in a word the stop changes, up to 12 per shape (the old labels and the new classes), each
  read with every stop form the old engine offers: 730 (word, form) pairs, 0 plain differences, 5 `fault:ghunna_alif` (the
  word itself, not its hamzah), 20 `boundary`. Stopped words: Khalaf 182 and Khallād 182 (338 pairs each); Hishām 17, which
  are all the āyah-final words whose final hamzah he changes (54 pairs).
- **The oracle part** (new): every word with a hamzah after its first letter, as the rāwī reads it (his farsh variant,
  2026-12-08; before, Ḥafṣ's base word), through his strata a-e, its old form set against the new default set. Khalaf
  and Khallād 8,815 words each (was 8,801), 7,717 equal (7,155 while the rasm letter after an alif, 608 words, was a
  default form, until 2026-12-08); Hishām 1,503 (was 1,483), 492 equal. The farsh word changes the forms of 83 words
  for each of Ḥamzah's ruwāt (23 gain a hamzah to change, 9 lose it, 51 another word) and 29 for Hishām (21, 1, 7).
  Every old label is a new combination with the old text (0 `differ`); a word counts once under each reason it has
  (Khalaf / Hishām): tawassuṭ after an alif (muradi 94, 221) 883 / 890; taḥqīq after the istifhām hamzah (wafi 123;
  muradi 232) 69 / –; madd of the madd letter with naql (muradi 198-199) 64 / 63; `budur65` (two tas-hīls with
  different lengths: the old engine leaves them out, budur 65; al-Murādī keeps them, 225) 46 / –; ishmām after naql 45
  / 44 and after idghām 40 / 39 (muradi 194, 199, 204); the rasm wāw's ishmām after a vowel (muradi 192) 25; rawm with
  madd and tawassuṭ of a rasm letter after an alif (muradi 222) 25 each; the final alif read at the stop (muradi 109,
  210, 217, 219) 15 / 15; the rasm letter after a sākin (muradi 195-196, 202) 13 / –; ḥadhf of a sākin hamzah with no
  image (muradi 185-186) 10 / –; the wāw of the ibdāl merged into a yāʾ (wafi 117) 7 / –; idghām after the ibdāl
  (muradi 117, 185) 3 / –; `mixed` 0; `fault:imala_vowel` 1 / –. The options' derivations are not in the default set.

The masāʾil (muradi 185-233, 32 headings, read from the pages by a sub-session, pp. 187, 192-194, 198, 218 as images;
spot-checked at pp. 206, 209, 222, 225-226; the twelve that differed re-read on 2026-12-08 with the chapters they lean
on, muradi 109, 117-125, and wafi 110-127). Counted here: the stop on the word (each distinct result × the stop's own
modes and madd ʿāriḍ on the last letter), and where the book multiplies a waṣl choice on an earlier hamzah, its count
divided by that (20:130 30 = 3 × 10; 8:34 60 = 3 × 20; 3:15 27 = 3 × 9). 33 (place, count) entries in the test (the 31,
and Hishām's 26:61, muradi 217, and 17:83, muradi 219-220): 20 give the book's count with no option, 30 with the options
the page takes (`MASAIL` records both). The derivations added for them, each a class (a test per derivation takes it
away and the count changes; words whose forms it adds, over the spine, Ḥamzah's ruwāt / Hishām):

- default: idghām after the ibdāl of a sākin hamzah into the same letter (muradi 117, 185; wafi 117) 3; the wāw of that
  ibdāl merged into a following yāʾ (wafi 117; muradi 118-119, 186 put it outside the qaṣīd) 7; ḥadhf of a sākin hamzah
  with no image before a wāw or yāʾ (muradi 185-186) 10; the rasm letter of a hamzah after a sākin (muradi 195-196, the
  nāẓim's choice; 202) 13; madd or qaṣr of a madd letter with naql, iskān and ishmām (muradi 198-199; the qaṣīd's rule for
  a madd letter before a changed hamzah, wafi 114) 64 / 63; a final alif after the hamzah read at the stop, the hamzah
  medial on the qiyās (muradi 109, 210, 219; Hishām: taḥqīq, 217), the final reading now the rasm's 15 / 15; taḥqīq after
  the hamzah of istifhām, a zāʾid letter (wafi 123; muradi 232) 69.
- options: `tahqiq_sakin` 19 / 18, `next_letter_image` 100, `hadhf_kasr` 32, `akhfash_tashil` 82, `rasm_letter` 795
  (187 after a vowel; 608 after an alif, a default form until Eisa's ruling of 2026-12-08: wafi 119).
- 19:74, 17:60 3; 2:67 2; 3:174, 24:35 8; 26:61 5 (Hishām 4) by default; 18:10 2 with `tahqiq_sakin`; 4:142 12 with
  `next_letter_image`; 2:14 16 with `next_letter_image`, `hadhf_kasr`, `akhfash_tashil`; 3:15 9 with `akhfash_tashil` and
  `rasm_letter` (default 4); with `rasm_letter` (the rasm letter after an alif) 4:23 12 (default 6), 5:18 24 (12), 2:31
  19 (15; 25 with `mixed`), 8:34 12 (6).
- Still differing, recorded with the model's count: 8:34 (12 with `rasm_letter` against 20: the view that the hamzah
  has no image, muradi 207-208, is the word's rasm, not the class's: muradi 209 refuses it in 5:18's word); 60:4 (13
  against 16: the second rasm hypothesis, muradi 227-230, reads both hamzahs together, the wāw the first's image and
  the alif the second's); 17:83 (2 against 4: the rasm's alif with madd, qaṣr and tawassuṭ, muradi 220, where the
  model has the ibdāl alone and wafi 114 gives an alif from a final hamzah after a fatḥah qaṣr only).
- Open (for Eisa, with pages): the idghām of the wāw into the yāʾ (wafi 117 on; muradi 118-119, 186 against); the
  final rasm wāw after an alif (`rasm_waw`, a default) at 5:18:5 and 40:47:6, words wafi 119-120's list of the
  transmitted ones does not name (its other 23 words over the spine are on the list, the disputed ones included); أئمة
  (5 words) takes the istifhām taḥqīq (wafi 122: a pattern letter is not zāʾid); a zāʾid wāw or yāʾ (بريء، قروء،
  النسيء, 12 words) takes naql and its lengths, wafi 115 only idghām; تبوءا 10:87's alif is the dual's, not a lām (the
  pages speak of رأى، نأى، تراءى); the taḥqīq of رئيا for the meaning (muradi 119, 186) is not built.

Found on the way:

- `fault:imala_vowel`: the old function reads a hamzah whose fatḥah is drawn as the imālah sign as sākin, so its naql
  and idghām move no vowel (ٱلسُّوٓأَىٰٓ 30:10 for Ḥamzah's ruwāt). The naql moves the hamzah's vowel (wafi 112-113; muradi
  194). Not at an āyah's end, so the parity never meets it; the oracle counts it, and a test checks that a naql broken to
  give another vowel there is still `differ`.
- The old function counts a voweled و ف ب ل ك س before the hamzah as a zāʾid prefix whatever the word (لؤلؤ: its first
  lām; كفؤا: its kāf and fāʾ), so it adds taḥqīq there. Kept, as the old engine's behaviour; whether a letter is zāʾid is a
  lexical tag for step 3 (wafi 122-123 names the letters, not the words).
- At an āyah's end the old engine drops the sajdah sign of the stopped word with its waqf form (22:18, 38:24, 13:15):
  counted as `boundary`.
- Only āyah ends are stops in the harness, and few end in a word the stop changes (Hishām: 17 in the Qurʾān; no rawm
  form at all). The rawm, rasm and naql-with-rawm forms are proved by the oracle, which writes every old label over every
  word.

Left for later: 8:34, 60:4, 17:83 and the open items above; the zāʾid letters (and the istifhām hamzah, a zāʾid wāw or
yāʾ) as tags; step 5, the binding through the relation layer.

### Step 3: statements, done 2026-12-08

`python3 -m mushaf_model.statements_build` (about 10 s; `--check` says whether the files are current) reads today's tables
and writes `data/statements/` (schema: [data.md](data.md), "statements/"): one file of statements per `data/usul` table some
key reads, `place_wujuh.yaml`, `engine.yaml`, and `keys.yaml`, `lemmas.yaml`, `tags.yaml`. Its report (rows expressed, every
row not expressed with its reason, every split) is printed; a copy is in `build/statements/report.txt`.
`mushaf_model/statements.py` resolves a (rāwī, key, slot) from those files alone (it imports nothing of `mushaf_data`, which
a test checks) and gives the rules their parameters (`statements.Params`). `tools/model_parity.py` now takes them from there;
`--params adapter` gives the old way. The tests are `tests/test_model_statements.py`.

- **Statements:** 587: case 91, listed 469, place 4, elsewhere 3, extra 2, refile 6, engine 11, count 1. Keys 97 (the 92 engine
  categories, madd_lazim and madd_lazim_harfi, dabt, waqf_hamz, count); lemmas 3.
- **Rows:** 628 (193 cases, 421 listed entries, 6 options, 4 kubrā extras, 4 place entries); 449 expressed (cases 86, listed
  357, kubrā 2, place 4), 179 not:
  - 107 cases no rule asks, so no rule can be named (waqf_rasm 20, idgham_saghir 19, tarqiq_ra 10, rawm_ishmam 6,
    nun_sakina 6, idgham_kabir 6, basmalah 6, imala_ha_tanith 4, …): the engine gaps of §9 and the families not ported.
  - 19 listed entries of tables no rule reads (waqf_rasm 8, imala_ha_tanith 3, madd_hamz_mughayyar 3, basmalah 2,
    nun_sakina 2, istiadha 1).
  - 18 listed entries that name no rāwī (no `ruwat`); 10 with no place and no word to match (flagged or unanchored).
  - 12 hamz_waqf entries that name only the waqf chapter's ruwāt: the old engine reads their stop by
    `mushaf_data.waqf.forms` and never these rows; the waqf stratum (§6) does not read them either.
  - 5 entries wholly shadowed by an earlier entry of their table at every place (ha_mim_jam listed[4], idgham_kabir
    listed[18], imala listed[26] and [36], ya_idafa listed[51]): `listed_wujuh` takes the first.
  - 8 extras with no `adds` (the six options, kubrā `three_harakat` and `qalun_talaq`): not modelled by the engine.
- **Values a key does not take:** 100 (ikhtilas, idgham_ishmam, izhar/idgham on idgham_kabir entries for rāwīs and
  categories outside the key's list, hadhf, raf, …): left in the statements as the tables have them; the resolver
  skips them, as `usul_tables` filters them through `WUJUH`.

Selectors and devices needed, each the old engine's behaviour in data, none a rāwī in a rule:

- **place** (listed entries, place entries, the per-key splits), **lemma** (al-Sūsī's أرجئه, `adapter.unanchored`: a word
  matched with its hamzah left out; 3 lemmas), **empty** (cases, `elsewhere`, constants), and **when** ({edition: kubra}: Idrīs's
  sakt, 2 statements). The **tag** selector is built and tested but no row needs it: the key a rule asks already names
  the case (the old category).
- **The rule names its table** (`table:<name>`): a listed entry speaks of every key of its table, as
  `usul_tables.listed_wujuh` reads it; at equal selector rank the key's own statement beats its table's (place_wujuh's
  entry over a listed entry at 2:31:12, 24:33:32, 2:20:17; the per-key splits).
- **refile** (6 statements, `as`): the yāʾ's table case at its listed places where the next word gives another (ذريتي, تدعونني;
  `adapter.place_key`). It sets which case the place is read as, a parameter at a selector.
- **own_key**: the place's choice is its own (آلآن's lām, budur 146-147; Warsh's place entries at 2:31:12, 24:33:32, where
  a listed entry also names him).
- **count** (1 statement): the second count's wajh at a ruʾūs al-āy (below).
- **The waqf chapter** and **the verse count** are statements of `engine.yaml` (`waqf_hamz`, `count`), so the parity takes
  `Passage.count` and the waqf scope from them; the chapter's ruwāt are left out of the hamz_waqf table's rows.
- **Splits** (93 lines in the report): where two rows would be of equal rank on one site, the old precedence is kept by
  splitting: place entries' `elsewhere` over the case (3), the chapter over its table (5 cases and 17 entries), and an
  earlier listed entry over a later at a shared place (74 statements, or one per key where the entries win for different
  keys: 12:5:5 al-Dūrī ʿan Abī ʿAmr and al-Sūsī, 93:2:3 Warsh). The build checks every site a selector names: 0 conflicts.

The checks (`python3 tools/model_parity.py`; before and after in `build/statements/`):

- **Resolver against the adapter** (`--part statements`, about 2½ min): 2,008,256 (rāwī, key, site) compared, 0 differ in
  values, their order or the key read: every site the rules ask over the whole spine for each rāwī (about 47,000 each),
  every place the tables name (raw: flagged and filtered places too) with every key of its table, and every key away from
  any place, in the ṣughrā and the kubrā. Choice keys against `Mushaf._key`: 1,726,467 compared, 0 differ (the waqf
  chapter's keys of its ruwāt have no choice: `_occs` drops them). `tests/test_model_statements.py` runs a sample (seven
  ruwāt, a few sūrahs each).
- **Parity, the parameters from the statements:** today's numbers, unchanged (before and after in `build/statements/`):
  Ḥafṣ 77,430 of 77,430; default choices 1,548,573 compared, 13 skipped (variant_data), 40 differ (farsh-madd), 1,353
  faults; non-default sample 71,587 compared, 0 differ, 38 faults; waqf 730 pairs, 0 differ; oracle 0 `differ`.
- **Broken inputs** the tests catch: a value reordered, a listed statement dropped, a place selector widened, a twin
  statement of equal rank (`Conflict`, and the build's check lists it), a generated file edited or missing, three Arabic
  words in a cite, a munfaṣil value changed (the parity's text differs), a tag's place taken out of `tags.yaml`.

**Tags** (`base.KIND`; §9's first point). Of the 41 entries of `base.TAGS`, 14 are (a) the word's own segments or its place
in the spine (mim_jam, article, madd_harfi, fawatih, wasl_istifham, before_basmalah, iltiqa_aw, iltiqa_qul,
ya_zaida_hafs, imala_stop, ha_end, alif_end, sura_end, taraa); 14 are (b) a place list or a table, now read from
`data/statements/tags.yaml` (`mushaf_model/base_tags.py`): silah_listed, ya_idafa (and ya_absent), badal_listed,
hamz_mufrad_listed, hamzatayn_listed, naql_listed, hadhf_listed, kabir_listed, saghir_listed, ha_dropped, ya_zaida,
the imala_listed class, verb_yahya (a place list in `cases.py`), ras_ay:<count> (counts.yaml); 13 are (c), an old-engine
detector or lexical list called as it is, which step 6 must replace: pronoun_ha (`usul.ROOT_HA`), inner_munfasil
(`_inner_munfasil`), hamz_ayn and hamz_lam (`cases.case_for`), fa_damm (`_fa_hamzah_after_damm`), wasl_damm (`_iltiqa`),
sakin_stem (`_sakin_stems`), ha_yaa (`HA_YAA`), imala:<class> (the `_find_imala_*` detectors, `FAWATIH_LETTERS`,
`_imala`), imala_hamza (`_raa_ya`), never_mumal (`occurrences.imala_excluded`), faala (`cases.faala`), stem_ra
(`cases.stem`). So §9's answer for today: the listed entries give 14 tags mechanically; 13 are lexical knowledge in
code (word lists and patterns) that has no table yet, and the imālah classes are most of it.

Found on the way:

- The lemma match (`adapter.unanchored`) is wider than أرجئه: its letters-without-the-hamzah test also matches هي (47
  slots, for the entry's هيء) and Ḥafṣ's نبي (7 slots, for نبيء), giving al-Sūsī taḥqīq there. No rule finds a hamzah at
  those words, so no text changes; kept, as the adapter's, and listed here.
- Five listed entries are wholly shadowed by an earlier entry of the same table (above): duplicates or overlaps in
  `data/usul` to look at; not changed.
- The hamz_waqf table's listed entries for Ḥamzah's ruwāt and Hishām (12 rows whole, others in part) are read by neither
  engine.
- Two place entries carry no `cite` (place_wujuh[0], [1]: their `source` is free text): their statements' cite is empty.
- The ruʾūs al-āy's second count (`_occ_wujuh`'s `alt`, budur 203) adds a wajh from the old engine's occurrence, not from
  a row. The first parity run with the statements found it: 79:37:3 for al-Dūrī ʿan Abī ʿAmr and al-Sūsī (fatḥ besides
  taqlīl, from imala_ya on the Madanī count) was missing, 2 plain differences in the non-default sample. It is now a
  place statement of kind `count`, read from the old engine (`adapter.alt_wujuh`); the only site where the second count
  adds a value (Warsh's 20:88:11 adds none).

Judgement calls: the reader's selection is not a statement. The parity hands `statements.Params` the old engine's resolved
choice (`Mushaf._resolve`: the choice, else the first value, the tied cases joined) as the selection; the values and their
order come from the statements. Which selections are valid, and the ties, are the relation layer's (step 4). The `waqf`
stop form stays the reader's choice (§6).

Left for step 4: the 22 constraints and the `tied` cases as relation rows over statement ids, with the packs' 2,703 refusals as
the check; the selection (defaults, ties) from the relation instead of the old `_resolve`. Left for step 6: the 13 (c) tags; the
107 cases and 19 tables' entries no rule reads (new families, §9); the adapter, which only `--params adapter` and the
direct check still use, and the build reads its constants (FIXED, TABLE_CASES, WAQF_SCOPE, `unanchored`'s matching,
`alt_wujuh`): it can go with the old engine at step 6, once those constants are the build's own.

### Step 4: the relation, done 2026-12-08

`python3 -m mushaf_model.relations_build` (about 3 s; `--check` says whether the files are current) reads
`data/constraints.yaml` (ids, ruwāt, `cats`, `allowed`, cites and flags only: never `source`, `note`, `cond` or `decision`)
and the old engine's `tied` and writes `data/relations/` (schema: [data.md](data.md), "relations/"): `implications.yaml`,
`equalities.yaml` and `sources.yaml`, the empty scaffold (the ṣughrā has one source per rāwī; none is entered). Its report
is in `build/relations/report.txt`. `mushaf_model/relations.py` judges a selection from those files alone (it imports
nothing of `mushaf_data` and names no rāwī; tests check both): `Relations.check(rawi, selection, scope=…, span=…,
offered=…, sites=…, waqf=…)` gives the rows that refuse it, each named. `scope` defaults to `"reading"` (§10.1, decided
2026-12-08); the proof against the old engine, which judges by span, passes `scope="span"` explicitly. The tests are
`tests/test_model_relations.py`.

- **Implications:** 17, all enforced (Warsh 16, Khallād 1): allowed tuples over statement keys as the constraints state
  them. A constraint written for a category binds its finer case where the span has not the category itself (`also`:
  today's `as_base`; only `imala_alif_tanith` for `imala_ya` is used). warsh_badal_dhawat_ya's `cond` is carried by keys:
  the ruʾūs al-āy are `imala_ras_ay(_ha)`, 53:50:4 is read under `imala_ras_ay`, and آلآن's badal is its own key at 10:51:7
  and 10:91:1 (`not_keys`, `cond_places`; a test checks each). No ordered values: no constraint of today needs "at least".
- **Equalities:** 46. 45 are `tied` (a finer case moves with the category it refines where the span offers both the same
  values): the five sub-categories with a base, the two ruʾūs al-āy cases, and the waṣl before a sākin with the word's
  imālah class (a tag selector; the listed class only where no detector class marks the word). One is budur 65
  (`hamzah_hishm_two_tashil`): the stop form's tas-hīl derivations take one length.
- **Not expressed (4):** `khalaf_sakt_mafsul_waqf` (enforced false): `waqf_initial` is no derivation of the waqf stratum
  (its `spots` skip a word's first letter and read no previous word); `khallad_sirat_sakt_al` (enforced false):
  `sirat_1_6` is no statement key; `badal_equal` (implicit): holds by the one key `badal`; `madd_degrees` (decided, not
  enforced): holds by itself under three lengths.
- **data/tahrir/** (budur 69 rows, dabba 225): read by the old engine for display only (`Word.tahrir`, `explain`); it
  refuses nothing, so nothing of it is a relation row.

**The waqf seam (§6 step 5).** khallad_sakt_al_waqf is a row over `sakt_al` and the `takhfif` of the derivation of the
hamzah after lām al-taʿrīf (`Hamzah.zaid`, `before: sakin`): the old `waqf_al` "naql" is takhfīf `naql`, the hamzah kept
(`waqf_al` = the sakt_al value) is `tahqiq`. budur 65 is an equality over the derivations' `length`. Both are proved over
every word with a hamzah (`waqf_seam`): Khallād 5,368 (word, stop label, sakt_al) cases, 1,342 refused, 0 differ; the
two tas-hīls 1,201 combinations of words with two hamzahs or more for each of Ḥamzah's ruwāt, 92 refused, each exactly
the old engine's missing label, 0 differ (Hishām changes one hamzah only). Missing: Khalaf's `waqf_initial` (above); the
stopped word in the proof is decoded from the old engine's reading of it (step 6 gives it from the new strata).

**The proof** (`python3 tools/model_parity.py --part relations`, about 50 s alone; on every built page pack):
- render.pack's own enumeration (constraint_proof's: every combination of a page's switchable uṣūl and waqf keys up to
  4,096, else 2,000 drawn): 60,349 compared (its recorded total), refused 9,011 by the old engine (Warsh 8,964, Khallād 47)
  and 9,011 by the relation, the same rows named, 0 differ.
- prove's random draws, replayed (its pages, seed 1, 20 cases a page, the old engine's verdict deciding a draw, the stop
  form picked as `Mushaf.read` picks it): 35,079 cases, 2,703 refused (all Warsh's: badal_arid 1,261, badal_dhawat_ya
  1,258, badal_lin 767), 0 differ: the recorded figures.
- Ties: the equality rows give each pack's `tied` on all 12,080 pages (0 differ). The first runs found three faults of
  mine, each a broken tie: `imala_ya_ra` is no sub-category (the detector names it, with no base); a listed word with a
  detector class is that class; and a farsh word's class is read from the rāwī's variant (21:104:2 for Abū Jaʿfar).
- Broken inputs the tests catch: a tuple removed, a row dropped, a rāwī removed from a row, an equality dropped, a stale
  or missing file, the scope flipped, three Arabic words in a file, the seam's rows broken.

**Scope (§10.1), decided by Eisa 2026-12-08: the whole reading.** The same cases judged with `scope="reading"`: the page's selection made whole with the
rāwī's other keys at their defaults (a key tied to one it follows takes its value). Only Warsh differs: 1,639 of the
14,234 enumerated cases and 517 of the 4,422 draws are refused by the whole reading and allowed on the page; none the
other way. By row (enumeration): badal_dhawat_ya 584, badal_arid 375, آلآن's lin rows 364 (lin_hamz ṭūl with the
place's badal at its default qaṣr), and mixtures. Examples: p2 (2:1:1) badal tawassuṭ, madd_arid tawassuṭ: no imala_ya on
the page, refused by badal_dhawat_ya with imala_ya fatḥ; p4 (2:17:1) badal ṭūl, lin_hamz ṭūl, madd_arid ishbāʿ: refused
by warsh_alan_lin_10_51_7 and _10_91_1; p24 (2:154:1) lin_hamz ṭūl alone: also by badal_lin.

Left: Khalaf's `waqf_initial` and `sirat_1_6` (neither enforced today); the selection's defaults from the relation instead
of `_resolve` (step 6); sources when kubrā data comes.

### Before the swap, part 1, done 2026-12-08

Three of the things in step 6's way (the fourth, the 13 tags that still call old detectors, is not here).

**1. The 40 plain differences at default choices.** Eisa, 2026-12-07: no thaw for the old engine's faults; the rewrite
carries the right text. Each was read from its farsh place, the madd or ṣilah rule on its page, and KFGQPC where it prints
the shape. In all 40 the new text is right; they are two old-engine faults, now headings of the parity:

- `fault:farsh_madd`, 36: a farsh text's own madd letter without its madd sign. The old engine takes a farsh text's signs
  as typed: its munfaṣil detector needs the sign already there, and it has no lāzim detector inside a word (Ḥafṣ's text
  carries them). Lāzim (every reader: wafi 73, 79; idah 85): 2:236:9, 2:237:6, 33:49:12 (wafi 220) and 17:23:10 (wafi
  307) for Ḥamzah's, al-Kisāʾī's and Khalaf al-ʿĀshir's six ruwāt; 27:36:5 for Khalaf, Khallād, Ruways and Rawḥ (wafi 335;
  idah 67; the shape of wafi 73's example of 6:80). Munfaṣil, where the rāwī's is not qaṣr (wafi 74; idah 83): 4:135:29
  for Hishām, Ibn Dhakwān, Khalaf, Khallād (wafi 249); 10:11:8 (wafi 286; idah 274) and the vocative's 37:102:17 (wafi
  293; idah 283) for Hishām and Ibn Dhakwān (Ruways, Rawḥ and Abū Jaʿfar there read qaṣr: equal). KFGQPC prints none of
  these ruwāt; it draws the sign in the same shapes (Ḥafṣ 6:80:4, 4:135:29; Warsh 37:102:17).
- `fault:farsh_silah`, 4: 16:66:7 and 23:21:7 for Ibn Wardān and Ibn Jammāz: Abū Jaʿfar's farsh text before them writes
  the mīm al-jamʿ with its ṣilah (idah 57; the farsh, idah 291), and the old engine keeps Ḥafṣ's doubled mīm after it.
  KFGQPC's al-Bazzī, with the ṣilah, writes both undoubled; its Qālūn, without it, doubled.

Each is checked against the old text itself, restated from the pages and not from the rules (`_farsh_madd`: the letter
is a madd letter in the old text and what follows it there makes the madd; `fault:farsh_silah`: the old text of the word
before ends in the voweled mīm and its ṣilah, Ḥafṣ's in a sākin mīm). `tests/test_model_variants.py` `FarshFaults`: one
place per shape under its heading, and a broken rule there a plain difference (a sign for a qaṣr rāwī; a madd letter
read before a doubled letter where there is none; Qālūn's ṣilah given where his text has none).

Found on the way, farsh texts typed against their siblings, not edited (the reading is right, the engine computes the
sign; for the auditor): 37:102:17's text drops Ḥafṣ's maddah, which 12:4 and 19:42's keep (wafi 293 and idah 283 name
the fatḥ of the tāʾ only); 4:135:29's drops it (wafi 249 names the wāw and the lām's ḍamm only); 16:66:6 and 23:21:6
write Abū Jaʿfar's ṣilah, an uṣūl feature (idah 291 names the tāʾ only; docs/data.md: a text is before the uṣūl). Whether
a farsh text should carry such a sign at all is the open convention question; the old engine needs it, the new does not.

**2. Khalaf's stop on a word that starts with a hamzah after a sākin** (`waqf_initial`). The pages: wafi 105-107 (the
khulf of the qaṣīd at a stop: naql or not; Khalaf three, naql, sakt on the mafṣūl by Abū al-Fatḥ's way, neither by Ibn
Ghalbūn's; Khallād naql or taḥqīq; with the sakt read in waṣl, the stop has sakt or naql, without it naql or taḥqīq;
not after the mīm al-jamʿ, wafi 105 n. 1); budur 21 (the same at 2:10); muradi 72-73 (the initial hamzah is not eased but
by that naql; al-Ḍabbī's taḥqīq always and Abū al-ʿAlāʾ's easing after any letter are other madhhabs).

- `mushaf_model/waqf.py`: a class `initial` (`initial_spot`): the stopped word opens with a voweled hamzah, the word
  before, read joined (`Ctx.prv`), ends in the sākin or tanwīn Warsh's naql takes (hamz `_sakin_end`), not the mīm
  al-jamʿ; only under `waqf_hamz` all. Two derivations, both default (both the qaṣīd's), taḥqīq first as the old
  `forms_initial` lists them: taḥqīq (with or without the sakt: the sakt_mafsul site's own value) and naql (the word
  written without its hamzah, as the old function writes it; the vowel the sākin takes is not written on the word
  before, as there). Combined with the word's other hamzahs by product; labels as the old function's (`naql+…`). Not
  built: Abū al-ʿAlāʾ's easing after a vowel (muradi 73, outside the qaṣīd).
- Text parity: the oracle part now gives these words to `forms_initial`: every old form is a new combination with the
  old text.
- The relation: `khalaf_sakt_mafsul_waqf` is a row over sakt_mafsul and the initial hamzah's `takhfif` (as waqf_al's: naql,
  or the sakt_mafsul value → tahqiq), `enforced: false` kept. Its four tuples become (sakt, naql), (sakt, tahqiq), (none,
  naql), (none, tahqiq): every combination. The two the constraint leaves out (taḥqīq at the stop with a sakt other than
  the waṣl's) cannot be made, since the sakt before the stopped word is the sakt_mafsul site itself. So enforcing it
  would refuse nothing: the seam (`_initial_seam`), judging it as if enforced, finds Khalaf's 2,209 such words, 9,580
  (word, stop form, sakt_mafsul) cases, 0 refused, 0 differ from the constraint's own tuples. Tests: `Initial` in
  test_model_waqf.py (the class, its two forms, not after a stop, not for Hishām's scope, not after the mīm al-jamʿ; a
  broken naql caught by the oracle), `Seam.test_initial*` in test_model_relations.py (a tuple removed is caught).

**3. The adapter's constants.** FIXED, TABLE_CASES, WAQF_SCOPE, UNANCHORED_TABLES, the hamzah-less matching and
`alt_wujuh` are `statements_build.py`'s now; `adapter.py` imports them from there. The unanchored lemma is tightened: a
slot whose word is the listed word without its hamzah counts only where another table's listed entry names the place
(the rule that writes the hamzah: silah_ha's at 7:111:2, 26:36:2). Lemmas 3 → 1 (أرجئه); هيء (47 slots) and نبيء (7) are
gone, the adapter's `unanchored` tightened the same way. No rule asked ibdal_sakin at those 54 slots, so no text moved.
What imports `adapter.py` now: `tools/model_parity.py` (`--params adapter`, and `--part statements`, the resolver
against it) and `tests/test_model_statements.py` (that comparison's sample). A test in test_model_rules.py checks it, with
a broken import caught.

Parity (`python3 tools/model_parity.py`, all parts; output in `build/blockers/`): Ḥafṣ 77,430 of 77,430; default 1,548,573
compared, 13 skipped, 0 differ (fault 1,393: farsh_madd 36, farsh_silah 4 new), exit 0; sample 71,587, waqf 730, oracle
(Khalaf and Khallād 10,912 words, 2,209 of them initial; Hishām 1,503), statements (2,005,054 sites: 3,202 fewer, the
dropped lemma slots' ibdal_sakin keys; choice keys 1,723,227), relations (60,349 enumerated, 35,079 drawn): 0 differ.

Tests: 922 OK (70 modules); `python3 -m checks.api --quick` clean.

### Before the swap, part 2, done 2026-12-08

The run-time model imports nothing of `mushaf_data` now: base.py, base_tags.py, decode.py, segments.py, write.py, signs.py,
variants.py, rules.py, shape.py, hamz.py, idgham.py, imala.py, waqf.py, statements.py, relations.py and the three new
modules below. What still imports the old engine is the oracle and the build: `statements_build.py`, `relations_build.py`,
`adapter.py`, `tools/model_parity.py`, `tools/model_tags_oracle.py` and the tests. Nothing frozen was edited.

**The inventory** (the names the run-time modules imported at 123851c, by kind; about 45 import lines):

- (i) **helpers and constants**, 17: `text.clusters`, `usul._plain`, `_core`, the ten mark constants (MADDAH … HAMZA_ABOVE),
  `farsh_features.group_key`, `ruwat.RUWAT`, `usul._iqlab_tanwin`, `_plural_ha`. Copied unchanged: the marks and helpers
  into `mushaf_model/text.py` (with `normalize`, `fold`, `skel`, which the loaders and patterns need), `group_key` into
  variants.py, `RUWAT` into sources.py, `_iqlab_tanwin` into idgham.py, `_plural_ha` into shape.py.
- (ii) **loaders**, 6: `spine.words`, `spine.passage`, `api.text_index`, and the idghām table's readers `usul._mutaq_table`,
  `_mithlayn_rule`, `_mithlayn_stops`. `mushaf_model/sources.py` reads the same files itself (`sources/spine/hafs.jsonl`,
  `data/farsh_text/*.yaml`, `data/usul/<table>.yaml`); the table readers are idgham.py's over `sources.usul_table`. And
  `base_tags.generate` (5 imports: the place functions, `cases.VERB_YAHYA`, `ras_ay`, `counts.COUNTS`, the spine), build
  code in a run-time module, moved to `statements_build.tag_places`.
- (iii) **lexical lists**, 6: `usul.ROOT_HA`, `HA_YAA`, `FAWATIH_LETTERS`, `WORD_IMALA`, `cases.FAALA` (inside `faala`) and
  `occurrences.NEVER_MUMAL_PLAIN` (inside `imala_excluded`). Now data: `data/statements/lexicon.yaml`, written by the
  statements build from the old objects (a pattern is the old regular expression's text; nothing added), read through
  `base_tags.lexicon`; `--check` and the stale test cover it. imala_excluded's one place in code (زكى only at 24:21) is
  the list's `only_at`, taken from the old function's output over the spine, so no tag code names a place.
- (iv) **detectors**, 21: `usul._inner_munfasil`, `_fa_hamzah_after_damm`, `cases.case_for` (ibdal_sakin: `sakin_hamzah`,
  `LAM_TAIL`), the next-word half of `_iltiqa` (with `_iltiqa_arid`'s table read), `_sakin_stems`, `_hafs_small_zaida`,
  the seven imālah finders (`_find_imala_adra`, `_fawatih_ra`, `_ra`, `_nas`, `_kafirin`, `_ya` with
  `_dagger_faala_pronoun` and `_ya_before_pronoun`, `_word_lists`), `_raa_ya`, `_imala`, `cases.faala`, `cases.stem`,
  `occurrences.imala_excluded`, and the rules' `_yaqub_ha`, `_pronoun_taa`, `_silah_goes`. Restated in
  `mushaf_model/patterns.py` (the tags'; idgham.py and shape.py keep their rules' own), each a copy of the old function
  over the word's written clusters, its source named in its docstring, with the citations and none of the quotations.

What became data and what was restated: the six named lists became data; every detector was restated, none became places.
The finders that match a handful of words (أدرى, the two openings with الر, الناس, the kāf of الكافرين, الحوايا, رأى and
رءا, the الجوار / تمار exclusion) are lexical facts in disguise, but each also reads marks (the genitive kasrah, the
dagger on the kāf, the spelling of رأى) and must work on a farsh text at any slot, which a list of spine places would
not: they stay patterns with their words in the code, as the old ones are, and are listed here. They were restated over
the written clusters, not over segments: the segments are decoded from the same text, and a rewrite over segments would
change the code with nothing to gain in this step; that can come with the corrections.

`base.KIND` says where each of the 41 tags comes from now: (a) 23 (10 of them a pattern of patterns.py), (b) 14 as before,
(c) 4 a word list of lexicon.yaml with its pattern (pronoun_ha, ha_yaa, never_mumal, faala; imala:<class>, an (a), reads
two lists too). None calls the old engine; the 13 that did are marked «was c».

**The proof.**

- `python3 tools/model_parity.py --part tags` (about 30 s): every spine word's base word, segments and tags, against the
  code of 123851c kept as `tools/model_tags_oracle.py` (base.py's `make` then, its imports absolute, every detector the old
  engine's): 77,430 compared, 0 differ; and every text the farsh variants hand `base.make` (each group's text as
  `variants.make` and `variants.lexical` build it): 5,702 compared, 0 differ. `tests/test_model_text.py` runs the same over
  the whole spine (eight tests, a slice each) and the farsh texts.
- Broken inputs it catches (`BrokenDetectors`): each moved detector broken in turn (root_ha, ha_yaa, inner_munfasil,
  hafs_small_zaida, fa_hamzah_after_damm, ibdal_sakin_case, wasl_damm, iltiqa_arid, sakin_stems, raa_ya, fawatih_letters,
  imala_mark, stem, faala, never_mumal, word_imala, and each of the twelve classes the finders give dropped), each changes
  the base word of words that carry its tag and the comparison sees it. The copies themselves are held to their
  originals over the whole spine (`Copies`: clusters, normalize, plain, fold, skel, the loaders, every usul table,
  group_key, the idghām and shape helpers, the spine-wide lists, the lexicon against the old objects), each with a
  broken copy caught; a module with an import of `mushaf_data` in its code is caught (`Imports`), and so is a place in
  the tags' code.
- **Without the old engine** (`WithoutTheOldEngine`, `tests/model_no_old_engine.py`): a fresh interpreter puts a finder on
  `sys.meta_path` that refuses `mushaf_data`, imports all 18 run-time modules and reads Warsh 2:1-7, al-Sūsī 1 and
  Khallād 2:1-7 end to end: base words or the rāwī's variant, the rules with the statements' first values, the writer
  with the spine's signs, the relation's verdict. Its text is the old engine's `Mushaf.read` word for word (or the same
  segments with the marks in another order, the parity's `order`); the default selection is refused by no row, and a
  tuple warsh_badal_lin does not allow is refused by it. No module of `mushaf_data` is loaded there.
- **Full parity** (all parts with tags; output in `build/blockers2/`): Ḥafṣ 77,430 of 77,430; default 1,548,573 compared, 13
  skipped, 0 differ, 1,393 faults; sample 71,587, 0 differ; waqf 730, 0 differ; oracle 0 differ; statements 2,005,054 sites,
  0 differ (choice keys 1,723,227); relations 60,349 enumerated, 35,079 drawn, 0 differ; tags 77,430 + 5,702, 0 differ;
  exit 0. `python3 -m checks.api --quick`: unchanged (3,474 of 3,481, 7 explained, open 0).
- Performance: the whole spine's base words build in 8.5 s (10.4 s before; the warm step reads the spine a second time,
  1.1 s, for the new loader); `python3 tools/test.py -k test_model` takes 89.9 s (77.9 s before): the
  new module test_model_text (319 tests, 25 new; about 45 s of CPU in five shards) is the difference.

Tests: 947 OK (71 modules)..

Behaviour kept though known wrong or unproved (the old code's own notes: usul debt, or "the engine's, not the page's"),
for correction later with their pages:

- the sākin hamzah's fāʾ / ʿayn / lām (`sakin_hamzah`) told by stripping prefixes by their letters and vowels, not by
  the word's root;
- `_pronoun_taa`: the speaker's or addressee's tāʾ told from a noun's by the letter before it;
- `faala`: a skeleton suffix match with at most three prefix letters of وفبلكي, and أَوۡلَىٰ excluded by its spelling;
- the five never-tilted words by their letters, زكى by its āyah;
- `imala_ra`'s exclusions (الجوار, تمار, a sākin root letter after the rāʾ, a root letter with a tanwīn) and `imala_nas`
  (the word itself in the genitive), each a usul-debt note;
- `sakin_stems`: a final kasrah is the iltiqāʾ's only if Ḥafṣ writes the same word sākin elsewhere (a word only a farsh
  text has is not found);
- `ROOT_HA`: a closed list of words.

Left: nothing of the old engine on the run-time path. `tools/model_tags_oracle.py`, `adapter.py` and the generators go
with the old engine at step 6; the generated `lexicon.yaml` and `tags.yaml` then need their lists kept as data by hand
(or by a generator that reads the tables only).

### Stage 0, part 1, done 2026-12-09

The engine swap's stage 0 closes the gaps that keep the new model from standing alone, with no output changed (the old
engine, the packs, the site). Part 1: the three choice keys only the old engine found, and the two farsh places behind the
parity's 13 skipped words. Nothing frozen was edited; no statement or relation file changed.

**1. The three madd keys that change no text.** `madd_arid` (at a stop), `lin_hamz` and `madd_lazim_haraka` had statements
(`data/statements/madd_arid.yaml`, `lin_hamz.yaml`, `madd_lazim.yaml`) but no rule asked them, so the new model could not
offer them, nor judge Warsh's taḥrīr rows over them (warsh_badal_lin, warsh_badal_arid, the five listed līn rows, the four
آلآن rows) by itself. Added, from the model's own base words and statements:

- **Tags** (`base.py`, kind a): `arid` on the madd letter or dagger alif before a word's last letter, not before a hamzah
  (`patterns.madd_arid`, the madd_arid branch of the old `detect`), and `lin` on a word's first līn letter before a hamzah
  (`patterns.lin_hamz`, the old `_find_sakt_shay_lin_hamz`); both read from the word's text before the uṣūl, as the old
  detectors read it, so a farsh text gets them through `variants.make`. `base.NEW_TAGS` names them: the tags oracle
  (`tools/model_tags_oracle.py`, the code of 123851c) leaves them out of its comparison.
- **Rules** (`rules.MADD_KEY_RULES`, first in stratum a, `act_none`): `madd_arid` at a stopped word's `arid` letter;
  `lin_hamz` at a `lin` letter; `lazim_haraka` at the last letter of a sūrah's opening letters when it is a mīm with
  `madd_harfi`, read joined (not at a stop) before a word opening with a hamzat waṣl or a hamzah. On the spine that is 3:1:1
  and 29:1:1 only, the two words the old detector names (every opening that ends in a mīm was checked). They run on the
  word as given, before any rule, because the old engine finds them on the text before the uṣūl; a madd stratum (e) rule
  would read what naql or the waqf left, which is a correction for later (below).
- The values, their order and the choice key (`lin_hamz@<slot>` at Warsh's listed places) come from the statements as
  for every other key.

**The proof** (`python3 tools/model_parity.py --part sites`; output in `build/stage0_1/`):

- The tags against the old detectors on the word alone (each word as the stop): 77,430 spine words (arid 18,321, lin 300), 0 differ; every farsh group's text as
  data/farsh_text stores it against its variant's segments: 5,837 texts (arid 1,505, lin 8), 0 differ. The three texts with no variant
  (`variants.problems`, task 2) have neither key.
- The sites, for all twenty ruwāt and 114 sūrahs, against the old engine's occurrences (`Mushaf.prepare`; each
  occurrence's own wujūh): each sūrah read whole (waṣl, a stop at its end): 7,491 sites (lin_hamz 6,011, madd_arid 1,440, madd_lazim_haraka 40); each āyah read alone with a stop
  at its end: 96,771 (lin_hamz 6,011, madd_arid 90,760). Same slots, same choice keys, same values in the same order: 0 differ.
- **The relation from the model's sites** (`--part relations`): for a rāwī with a row over one of these keys (Warsh), the
  page's span and offered values of the three keys are the new model's (`_RelPage._from_model`, `key_sites` over the
  page's span as render.pack reads it), not the pack's. Warsh: 708 (page, key) on 604 pages, 0 differ from the pack's; the verdicts as before, 60,349 enumerated (9,011 refused) and 35,079 drawn (2,703 refused), 0 differ.
- **Without the old engine** (`tests/model_no_old_engine.py`): the scenario now also reads Warsh 3:1-3, 2:106 and 7:20-22,
  and reports the three keys' sites with `mushaf_data` refused; `WithoutTheOldEngine.test_madd_key_sites` holds them to
  the old engine's (each key found, and a listed līn's own key).
- **Broken inputs** the tests catch (`tests/test_model_madd_keys.py`): the dagger alif's branch of `madd_arid` dropped and
  a līn yāʾ not read (the tags against the old detectors); `madd_arid` found without a stop and `lazim_haraka` at a stop
  (new-only sites); the lin_hamz rule dropped (old-only sites); madd_arid's values reversed; the model's lin_hamz sites
  dropped in the relation proof (the pack's keys differ and the verdicts differ).

Numbers that moved, none of them a text: the Ḥafṣ part's site counts (madd_arid 72, lin_hamz 300, lazim_haraka 2 added);
the statements part compares more sites (2,005,054 → 2,006,934 (rāwī, key, site), choice keys 1,723,227 → 1,725,107, 0 differ: 94 a rāwī, as table_places already held 287 lin_hamz and 85 madd_lazim_haraka places), since the rules now ask these keys.

Old-engine behaviour copied, for the corrections (listed, not changed):

- `madd_lazim_haraka` at 29:1:1 is offered to every rāwī with the case's two values (all but Ibn Wardān and Ibn Jammāz),
  though the table's case (madd_lazim case 3, wafi 80) names only the mīm before the name Allāh, and wafi 81 and 104 give
  the two wujūh at 29:1-2 by Warsh's naql only (at 3:1-2 to every reader). Without the naql the mīm stays sākin there; the
  old detector names the word for everyone.
- The keys are found on the text before the uṣūl, never on what an earlier rule left (an eased or moved hamzah after a
  līn; the yāʾ a rāwī adds or keeps at a stop before which a madd letter was the ʿāriḍ's).

**2. The two farsh places behind the 13 skipped words** (`variants.problems`; the default part's `variant_data`). Both
readings are right by their pages; each text is typed so that the decoder cannot read it without a guess. Not fixed: the
fix is in `data/farsh_text`'s text, which the old engine reads as it is, so it would change the packs (stage 0 changes no
output). For Eisa, with the proposed text:

- **39:56:4** (Ibn Wardān 2 words, Ibn Jammāz 2 with 43:58:2): idah 353 has Abū Jaʿfar add a yāʾ after the alif, Ibn
  Jammāz with fatḥ, Ibn Wardān with fatḥ or sukūn (a khulf; with the sukūn the alif before it is drawn out, mushbaʿ). The
  two texts write the added yāʾ as U+06E7 (the small high yāʾ, which the spine uses only over a tatweel, with no vowel)
  with the fatḥah or sukūn after it, which the decoder gives to an attached small letter (`small_vowel`). Proposed: U+06E6,
  the small yāʾ the spine writes with a vowel once (27:36:8, Ḥafṣ's kept yāʾ zāʾidah): both texts then load as variants.
  What would change: Ibn Wardān's and Ibn Jammāz's word at 39:56:4 on page 464 (one code point), and Ibn Wardān's two
  `farsh:39:56:4` choice labels there (the group keys are the texts). Whether to type it so is a convention question.
- **43:58:2** (Qālūn, Warsh, al-Bazzī, Qunbul, al-Dūrī ʿan Abī ʿAmr, al-Sūsī, Hishām, Ibn Dhakwān, Ibn Wardān, Ibn Jammāz,
  Ruways: 11 words): wafi 358 has the second hamzah eased between the two (tas-hīl); the group's note says the alif seat
  carries U+06EC. The text has the dagger alif before U+06EC, so the dot is the small alif's and the bare alif reads as a
  madd letter (`tashil_after_alif`). KFGQPC's six prints of this group write U+06EC before U+0670 (the seat's dot, then
  the small alif). Proposed: the two marks in KFGQPC's order, which loads as a variant (the seat a hamzah with tas-hīl,
  then the small alif). What would change: the eleven ruwāt's word at 43:58:2 on page 493 (two marks swapped; it renders
  the same and is KFGQPC's own order).

Parity (all parts; output in `build/stage0_1/`): Ḥafṣ 77,430 of 77,430; default 1,548,573 compared, 13 skipped
(variant_data: the two places above), 0 differ; sample 71,587, waqf 730, oracle, statements, relations, tags (77,430 +
5,702) and sites: 0 differ, every part exit 0. `python3 -m checks.api --quick`: unchanged (3,474 of 3,481, 7 explained,
open 0). Tests: 960 OK (72 modules).

### Stage 0, part 2, done 2026-12-09

The passage: until now the parity fed the new rules the old engine's span (`Mushaf.prepare`: its slots, the word after
them, the stop, the farsh text chosen at each slot). Now the model has its own, `mushaf_model/span.py`, and the parity can
take it from there. Nothing frozen was edited; no data file changed; no output changed.

**What was added.**

- `mushaf_model/span.py` (a run-time module: no `mushaf_data`), `read(rawi, ref, stop=None, choice=None) → Span`, a
  restatement of `Mushaf.prepare`'s first half (`_span`, `_keyed`, `_context`, `_farsh`, `_groups`, `_texts`,
  `_base_texts`, and `stop_word`'s choice of word) and of the parity's `_passage`, each copied as it is:
  - **the slot projection**: the rāwī's slots (`projection`, from data/spine/slots.yaml: a slot added for him is in it, a
    spine word empty for him is not), the span's run of them (`span`, any reference `parse_ref` takes), and the context
    word: Ḥafṣ's spine word after the last slot, read joined where the passage does not stop and for its first letter
    after a stop (`Span.all`, the slots the rules read);
  - **the stops**: `stop` None (on the last slot where the span ends an āyah), True, False; the page as render.page
    asks for it is a reference `S:A-S:A` with `stop` None or False (`page_span`; the page span itself stays render's: it
    needs the layout and the verse ends); `Span.stop_word`, the stop slot where the rāwī chooses a stop form there (a rāwī
    whose `waqf_hamz` statement is not `none`, the old `WAQF_RAWI`; not a farsh word with no text) — the word
    `Mushaf.stop_word` reads; its text is the rules';
  - **the farsh selection**: each slot's options from data/farsh_books (`Span.farsh`, `Mushaf._farsh`'s), and at a farsh
    word the group read (`Span.sub`, `chosen`: the `farsh:<slot>` value, else the first of his groups in the file's
    order, which is his default in a khulf), a value he lacks refused as `prepare` refuses it; the span's `farsh:` keys
    with their values (group keys) and options in order (`Span.keys`, what `Mushaf.choices` and render.pack list); the
    words the rules run on (`Span.words()`: the base word, or the variant of the group, `variants.lookup`; a text on
    `variants.problems` decoded bare and named in `Span.nodata`).
- `mushaf_model/sources.py`: `slot_data()` (data/spine/slots.yaml) and `farsh_books()` (data/farsh_books, the old
  `farsh_index("books")`), the files the old engine reads. Only the books' farsh: al-Budūr's legacy table
  (`Mushaf(farsh="budur")`) is not read by the model.
- `tools/model_parity.py --passage old|model` (default old): under `model`, `compare`, `key_sites` and `rawi_word` take
  the slots, the stop, the farsh selection and the words from span.py instead of `Mushaf.prepare`; and `--part passage`.

**The proof** (`python3 tools/model_parity.py --part passage`; output in `build/stage0_2/passage.txt`, 335 s), every
rāwī, compared with `Mushaf.prepare` (`passage_diff`: the slots, the words before the uṣūl, the stop, each slot's farsh
options, the text, source and group read at each farsh word, the `farsh:` keys with their values and options in order,
the words given to the rules (slots, segments, stops, the texts with no variant) and the stop word), 0 differ in every
kind:

- each sūrah read whole: 2,280 spans, 1,548,586 slots (2 added, 16 empty), 342 stop words, 23,310 farsh words (13 with
  no variant: the two places of part 1), 156 `farsh:` keys;
- each of the 604 pages as render.page reads it (`page_span`): 12,080 spans, 1,549,146 slots, 12,054 stopped and 26 read
  on (a verse of the rāwī runs over the page), 1,812 stop words;
- each āyah alone: 124,720 spans (18,708 stop words);
- ranges (`_sample_refs`: in each sūrah its first half, a run to its end read on, one āyah read on, one stopped, its
  last āyah into the next sūrah's first two; and around the added and empty slots, each stop): 11,920 spans, 1,963,500
  slots (20 added, 160 empty), 7,180 stopped;
- every non-default value of every `farsh:` key on its own (157 values of 156 keys, Abū ʿAmr al-Dūrī's 7:157:13 with
  three), each over its sūrah, its āyah and its page: 471 spans.

**The other parts under both passages** (`build/stage0_2/full_*.txt`, `sites_*`, `relations_*`): the same numbers under
`--passage old` and `--passage model`, line for line: Ḥafṣ 77,430 of 77,430; default 1,548,573 compared, 13 skipped
(variant_data), 0 differ (fault 1,393); sample 71,587, waqf 730, oracle: 0 differ; sites 7,491 + 96,771, 0 differ;
relations 60,349 enumerated (9,011 refused) and 35,079 drawn (2,703 refused), Warsh's 708 (page, key) from the model's
sites, 0 differ. The one textual difference of the two full outputs is the order of two reasons with the same count (25)
in the oracle's line for Hishām: `Counter.most_common` keeps ties in the order first seen, and that order already varied
between earlier runs under the old passage (build/stage0_1 against build/blockers2). Statements (2,006,934 sites, choice
keys 1,725,107) and tags (77,430 + 5,702) read no passage: 0 differ. `python3 -m checks.api --quick`: unchanged (3,474 of
3,481, 7 explained, open 0). Tests: 978 OK (73 modules).

**Broken inputs** the tests catch (`tests/test_model_span.py`): an added slot dropped and an empty slot kept (the slots
differ), the wrong group read for a khulf (`sub` and `chosen`), a `farsh:` key's values reversed (`keys`), the stop moved
on an āyah and on a page read on (`stop`), the context word dropped (`passage`), a stop word given to a rāwī outside the
waqf chapter (`stop_word`), a loader that indexes an entry at its first slot only; under `--passage model` a group
reversed in span.py changes `compare`'s result, and `compare`, `key_sites` and `rawi_word` give the same under both
passages. **Without the old engine** (`tests/model_no_old_engine.py`, now reading through span.py): al-Bazzī 9:100 (an
added slot), Qālūn 40:26 (an empty slot), Hishām 6:80 (a farsh khulf, at a stop he chooses a stop form on) and Warsh
39:38 (a khulf) are read with `mushaf_data` refused; `WithoutTheOldEngine.test_passage` holds the slots, stop, stop word,
groups read, `farsh:` keys and each non-default value's text to the old engine's.

**Still from the old engine** after this part (the parity's docstring, "Where the inputs come from"): the occurrences and
`avail` (which keys a span has), the resolved choice handed to the statements, the stop form chosen (`Word.waqf`),
`Mushaf.choices` (the wujūh and waqf parts' choice lists), the stop word's text (the relations part), the built packs,
and the old text itself (the oracle). Part 3 is the rule records and the defaults and ties from the relation.

Old-engine behaviour copied, listed, not changed:

- The context word is Ḥafṣ's spine word after the span, never the rāwī's farsh text there, nor skipped where it is empty
  for him: a span that does not stop reads the next word's first letter from Ḥafṣ's text.
- The default stop compares the āyah number of the last slot and the next word, not (sūrah, āyah); no sūrah has one āyah,
  so it never misreads a sūrah's end.
- A `farsh:` key is listed wherever data/farsh_text gives the rāwī more than one group, while the text read comes from
  data/farsh_text only where data/farsh_books gives him a non-base option: the two agree today (0 slots where one has a
  khulf and the other reads the base), but nothing ties them.
- The default group of a khulf is the first group in the file that has the rāwī, whatever its `khulf` list says (no group
  today lists him in `khulf` before one that does not).

### Stage 0, part 3a, done 2026-12-09

The choices: until now the parity took a passage's choice keys, the choice read and the stop form from the old engine
(`Mushaf.choices`, `Mushaf.prepare`'s `avail`, `Mushaf._resolve`, `Word.waqf`, the built packs). Now the model has its
own, `mushaf_model/choices.py`, and the parity can take them from there. Nothing frozen was edited; no rule, no value
and no output changed. data/statements gained fields no rule reads (below).

**What was added.**

- `mushaf_model/choices.py` (a run-time module: no `mushaf_data`):
  - `of(rawi, ref, stop=None, choice=None) → Choices`: the passage (span.py) run through strata a-e with the default
    values, each site the rules ask recorded with its answer (statements.Params). `avail`: key → {value: cites}, every
    choice key asked in the span, values in order (the statements'), in the old engine's order; `tied`: the relation's
    `R.tied` over them; `farsh`: span.py's `farsh:` keys; `forms`: the stop word's forms (label, combination);
    `choices()`: `Mushaf.choices`' dict (the untied keys, `farsh:`, `waqf` where there is more than one form).
  - `Choices.resolve(choice) → Resolved`: each key at the value asked where it offers it, else its first; a tied key at
    its parent's (the relation's `tied`, scope "span"); a value a key does not offer, a stop form the word lacks, a
    `farsh:` text the rāwī lacks: `ValueError` with `Mushaf._resolve`'s and `Mushaf.read`'s messages; the stop form: the
    one asked for, else the first the relation allows with the selection, else the first; then `R.check(scope="span")`:
    a selection it refuses raises `Refused`, a `ValueError` whose message is `Mushaf.read`'s ("taḥrīr: {selection} is not
    an allowed combination for {rawi}"), with `.rows` (the relation's refusals).
  - `read(rawi, ref, choice=None, stop=None) → [(slot, text)]`: passage → choices → resolved choice → every stratum (the
    stop form given to the waqf stratum) → the writer with the spine's signs (text only: the per-word records are 3b).
- `data/statements/keys.yaml`: per choice key `order` ([group, rank]: group 0 detected, 1 added at the stop, 2 listed;
  the rank its old detector's, `class` for imālah's finer cases), `order_at` (sakt_al on the yāʾ of shayʾ, a badal or ḥadhf
  of the ḍammah found only by its listed tag, `listed_only`, the ى tilted at the stop only) and `waqf_form` (the five keys of the stop's hamzah), from
  `statements_build.KEY_ORDER_*`, `KEY_WAQF_FORM` (checked against `mushaf_data.generate`'s sets at build). Statements
  gained `cites` where the old engine cites a value otherwise than `cite` (a profile's per-value cites, `as_hafs`, the
  second count's added value): 1 statement (imala `count` at 79:37:3).
- `tools/model_parity.py --choices old|model` (default old) and `--part choices`; under `model`, `compare` resolves the
  choice with the model (first: a choice it refuses is refused there), `_rawi_default`'s keys, the `wujuh` and `waqf`
  parts' choice lists (`choices_of`) and `relations`' page keys, ties, stop forms and stop word text
  (`_RelPage._from_choices`) are the model's. The docstring lists what the old engine still supplies with
  `--passage model --choices model`: the old text and what tells which words to compare (its occurrences, resolved
  choice and `apply`), the occurrences `sites` and `statements` compare with, the list of built page packs and the old
  constraint verdict (`relations`), `waqf.forms` (`oracle`).

**Judgement calls** (each listed, not changed):

- *Which keys.* The sites asked in strata a-e of the default reading, on the span's slots and on the context word where
  the passage reads on (not after a stop: the old engine has no context word then). Not a key: what keys.yaml gives no
  `order` (dabt, the madd_lazim cases, waqf_hamz, count: engine parameters); a `waqf_form` key for a rāwī whose
  `waqf_hamz` is not none (`Mushaf._occs` drops them for the old `WAQF_RAWI`); on the context word, the stop's keys
  (group 1 and `waqf_form`: `rules.Ctx.stop` reads the run's last word as stopped).
- *Munfaṣil on a letter a rule wrote* (a ṣilah letter, yāʾ al-iḍāfah, yāʾ zāʾidah): offered only where Ḥafṣ's reading of
  the span has a munfaṣil on that word. A copied fault: the old engine detects it on Ḥafṣ's text, so it offers one where
  Ḥafṣ writes the madd letter (the hāʾ's ṣilah, 2:109:27) and none where only the rāwī reads one (Qālūn's ṣilah of the
  mīm), whose madd is then read from the span's munfaṣil choice (compare's `cross`). Checked against the old
  occurrences in sūrahs 1, 2, 18: 790 sites, 0 differ.
- *Cites.* The statement's `cite`, else the old labels: `as_hafs` (a value from a case statement's `default`, an
  engine statement), `place_wujuh`, `usul/<table> listed`.
- *Stop forms.* `waqf.combos` of the stopped word as strata a-e leave it, every option on, `prev` None (the old engine
  reads the word alone: no form of a first hamzah after the word before), those with an old label (`waqf.label`), less
  those an equality over the stop form refuses (budur 65), each label once; one form `tahqiq` where the word has no
  hamzah the stop changes (as `waqf.forms`). Cites: the derivations' pages (the old engine cites `mushaf_data.waqf`; not
  compared).
- *Order* is the old engine's (`_occs`: detectors word by word in `_DETECTORS` order, then the stop's additions, then the
  listed places), kept as data so the facade lists keys as today. Three refinements found by the proof: an imālah finer
  case is placed with its class's group as well as rank (a listed `imala_listed` refined in place to imala_wasl_sakin,
  5:32:25, stays among the listed places), a detector's class before `imala_listed` on one letter (5:46:4), and the
  opening letters' keys go letter by letter; a badal or ḥadhf of the ḍammah is the listed places' only where the rule
  finds nothing on the word without the listed tag (`listed_only`: at 26:61:2 the detector finds the listed badal too).

**The proof** (`--part choices`; `build/stage0_3a/choices.txt`, 1,254 s, exit 0): every rāwī; each sūrah whole (2,280
spans, 58,014 keys, 3,519 ties, 156 `farsh:` keys, 342 default stop forms), each page as render.page reads it (12,080
spans, 214,314 keys, 49 `waqf` keys), each āyah alone (124,720 spans, 543,829 keys, 664 `waqf` keys with 1,434 forms,
18,708 default stop forms), and 1,916 choices resolved by both (1,523 accepted; refused 38 by taḥrīr, 336 a value not
offered, 19 a stop form the word lacks): **0 differ** in values and their order, cites, ties, `farsh:` keys, waqf
labels, defaults, stop forms and refusals. 77,948 (span, key) differences have a stated cause and are counted under it,
per reason and per rāwī. A built pack lists every uṣūl key of a page, one value or more (render.pack `keys`, kind "u"),
so a single-valued key one engine has adds or drops a key with no choice in it on that page; taḥrīr reads such a key
only where a row binds on its presence.

| Reason | Count | At fault | In a built pack |
|---|---|---|---|
| site:silah_ha_mutaharrik | 43,746 | old: its detector skips a hāʾ whose ṣilah Ḥafṣ's text writes (it reads the written letter as text; `usul._find_silah_ha`) | a one-value key added on the page |
| site:idgham_ghunna | 18,950 | old: its detector misses the nūn or tanwīn the model's ḍabṭ stratum marks (sites part, «new only after dabt») | a one-value key added |
| order:sites | 5,089 | neither: follows from the site differences in this table (a key's first word moves); the ordering rule is the same | a key's position |
| site:sakt_mafsul, site:naql_word | 2,683, 2,498 | old: detects on Ḥafṣ's text, where the mīm has no ṣilah; after the rāwī's ṣilah the word ends in a madd letter (sites part, «old only after silah_*») | a one-value key dropped |
| site:munfasil | 890 | as the two munfasil rows below, with one value | a one-value key added or dropped |
| site:hamz_waqf_zaid, _mid, _final | 867, 694, 214 | old: stop keys detected for ruwāt outside the waqf chapter at sites no rule of the model asks them (2:14:16, where the model asks hadhf_damm) | a one-value key dropped |
| site:ha_jam_yaqub, site:idgham_kabir_word | 810, 317 | old: detected on Ḥafṣ's text before the mīm's ṣilah the rāwī reads | a one-value key dropped |
| fault:span_end | 421 | old: `Mushaf._listed_occs` leaves the stop slot out unless BOTH_STATES (99:8:6, already FAULTS' span_end) | a one-value key added on a page ending on a listed word |
| site:muttasil | 388 | the hamzatayn_kal seam (sites part, «muttasil old only after hamzatayn_kal») and kashida hamzahs («Hamz stratum») | a one-value key added or dropped |
| site:ha_jam_dropped | 161 | model: asks the listed dropped yāʾ's hāʾ before a hamzat waṣl too (15:3:4, 24:32:11), where `_listed_occs` leaves the hāʾ to ha_jam_sakin_kasra (its comment cites idah 58-60); the model asks both there | a one-value key added |
| munfasil:hamzatayn_kal | 125 | the seam: the old has a muttaṣil where hamzatayn_kal left the model a madd before the next hamzah (Qālūn, al-Dūrī; sites part) | the munfaṣil **choice** offered on an āyah alone where the old offers none (on a page the span has another munfaṣil) |
| site:badal | 45 | old: the badal detector over-reaches (6:54:18, 60:4:14; «Hamz stratum», found on the way) | a one-value key dropped |
| site:ibdal_sakin | 20 | old: al-Dūrī's farsh word with a hamzah the spine word lacks (7:111:2, 26:36:2; «Hamz stratum») | a one-value key added |
| site:idgham_kabir | 13 | old on a kept yāʾ zāʾidah (18:24:12); model after ibdal_sakin (2:247:22, al-Sūsī) | a one-value key dropped or added |
| order:word | 7 | the model's detection: the badal of the istifhām's hamzah at āl-ān (10:51:7, 10:91:1; Qālūn, Warsh, Ibn Wardān) is found by the model's badal rule itself (the hamz stratum has made the waṣl alif after it a madd letter, `wasl_istifham`), so it ranks with the detected keys; the old detector, on Ḥafṣ's text, has only the listed occurrence (group 2), after the stop's madd_arid | a key's position (badal before madd_arid) |
| variant_data | 6 | data: 39:56:4 (Ibn Wardān, Ibn Jammāz) is on variants.problems, decoded bare (the parity's variant_data, 13 words) | a one-value key dropped until the text is fixed |
| munfasil:silah_listed | 2 | old: 3:75:8, 3:75:16 (sites part, «old only after dabt+silah_listed») | the munfaṣil choice dropped on that āyah alone |
| badal:old_overreach | 2 | old: 6:54:18, 60:4:14 with Warsh's three values | the badal choice dropped on that āyah alone |

**The other parts under both modes**: (`build/stage0_3a/{full,sites,relations,passage,statements,tags}_{old,model}.txt`; model =
`--passage model --choices model`): the same numbers line for line: Ḥafṣ 77,430 of 77,430; default 1,548,573 compared,
0 differ (fault 1,393, 13 skipped variant_data); wujūh 71,587, waqf 730, oracle: 0 differ; sites 7,491 + 96,771, 0
differ; relations 60,349 enumerated (9,011 refused) and 35,079 drawn (2,703 refused), 0 differ; passage, statements
(2,006,934 sites) and tags: 0 differ. The textual differences (no number): the wujūh part's list of Warsh's
combinations "refused by taḥrīr whatever the other keys" (396 both, the same combinations) prints each combination's
keys in another order (the 26:61 combinations; the āyah's choice lists themselves are equal, the order comes from
how the part gathers the keys); in an earlier run the oracle's lines also listed two reasons of equal count in another order (`Counter.most_common`, as in part 2). The relations part
first differed under `model` (a few more enumerated combinations on 4 ruwāt): the model asked the madd ʿāriḍ on the
context word of a page read on (24:32-24:36); fixed by leaving the stop's keys off the context word (above). `python3 -m
checks.api --quick`: 3,474 of 3,481, 7 explained, open 0. `statements_build --check`, `relations_build --check`: as
generated. Tests: 992 OK (74 modules), run after the last edit with `--part choices` (0 differ) and the full parity
under `--passage model --choices model` (build/stage0_3a/status.txt, «after the pause»).

**Broken inputs** the tests catch (`tests/test_model_choices.py`): a key dropped (`key old only`), a key's values
reversed (`values`, and the default selection or its refusal), a default from the wrong row (a listed or place row's key
given the case statement's values: `values`), a tie not followed (`tied`, and the resolved choice), a refused choice
accepted (the relation's check emptied: `refusal`), the wrong stop form (labels reversed: `waqf labels`; the forms
reversed in `stop_forms`: `default stop form`); `compare` gives the same under both `--choices`. **Without the old
engine** (`tests/model_no_old_engine.py`, `RAWI:REF@CHOICE`): a non-default value, a tied key following its parent, a
choice taḥrīr refuses (refused, with its rows) and a stop form other than the first, read from (rāwī, ref, choice) with
`mushaf_data` refused; `WithoutTheOldEngine.test_choice_reads` holds the choice lists, text, refusal and stop form to the
old engine's.

**Still from the old engine** after this part: only what the model is compared against (the parity's docstring). Part
3b is the per-word rule records.

### Stage 0, part 3b, done 2026-12-09

The per-word rule records: until now `Mushaf.read(marks=True)` was the only source of what render/ draws from a word
(its rule rows, bars and marks). Now the model has its own, `mushaf_model/records.py`, compared word by word. Nothing
frozen was edited; no rule, no value and no text changed. data/statements gained fields no rule reads (below).

**What was added.**

- `mushaf_model/records.py` (a run-time module: no `mushaf_data`): `read(rawi, ref, choice=None, stop=None) → [Word]`
  and `run_records` (the same with the run kept: span, choices, hits, marks). The passage, its choices and the
  resolved choice (part 3a) are run through every stratum with the selection read; each site of a choice key that
  `choices.keeps` keeps (on the span's slots, in `choices.sort_key`'s order) becomes a record, then a farsh text's
  feature (data/farsh_text `feature`).
- `data/statements/keys.yaml`: per choice key `record` — `table` and `case` (data/usul's table and the index of its
  case: the old `usul_tables.where`; the case's name is read from data/usul at run time, so no text is copied),
  `cases` (a site's own case by name: al-Sūsī's mutaqāribayn in idgham_kabir, found by `idgham.kabir_case`), `drawn:
  false` (the old `usul.FEATURE_ONLY`); `statements_build.record`.
- `mushaf_model/sources.py`: `tahrir_budur()` (data/tahrir/budur.yaml by slot, the Word's `tahrir`).
- `mushaf_model/choices.py`: `keeps` and `sort_key` taken out of `of` (records reads the same filter and order);
  `Choices.hits`. `mushaf_model/idgham.py`: `kabir_case`.
- `tools/model_parity.py`: `--part records`, `--engine model`, the choices part's reasons tied to their conditions
  (below); the spine's words and the ruwāt read from `mushaf_model.sources` everywhere (the same data file; equal).

**The record.** Word: `slot`, `hafs`, `text` (at the stop the stop form; None for a farsh word with no written text),
`farsh`, `rules`, `stop`, `waqf`, `tahrir`, `source`, `wanted`. Rule: `cat` (the statements' `Answer.base`), `table`,
`case`, `wujuh` (value → cites: `Choices.avail`), `chosen`, `text_visible`, `at` ([{slot, clusters}]), `feature`.
render/ reads of a word `slot`, `text`, `stop`, `farsh`, `source` (render.page `view`, `is_farsh`) and of a record
`cat`, `chosen`, `text_visible`, `at` (render.page's bars and marks, render.madd_place through the view's rows),
`table`, `case` (render.pack `facts`); nothing reads `hafs`, `waqf`, `tahrir`, `wanted`, `wujuh`, `feature`. All are
compared; the report counts the differences by field, render's first.

**Where a record marks.** The old engine diffs `apply` with and without the occurrence. The model runs the rule's
`act` twice at the site: with the value read, and on a copy of the word and its neighbours with Ḥafṣ's value there
(the statements', where Ḥafṣ's own reading of the span has the site: `hafs_sites`). The segments that differ are
followed to the written word by an id tag and kept where the cluster differs from the word before the uṣūl (marks
sorted). A site read with Ḥafṣ's value marks nothing, as in the old (it marks only what changed in the text it read).

**Judgement calls** (each listed, not changed):

- *Marks by Ḥafṣ's value*, not by the old with/without diff: the same where one rule writes a letter; where two do
  (at:shared, at:alike, at:silah_vowel, at:silah_letter) the engines mark different letters, each counted.
- *Which records.* The choice keys' sites (`choices.keeps`: Ḥafṣ's munfaṣil words for a munfaṣil on a written
  letter, as part 3a), one record per site; the stop's waqf key and the engine keys make none.
- *Table and case by index* in keys.yaml, the case's name read from data/usul at run time (no text copied).
- *Pairing* in the comparison: by category in order, records that mark the same letters first.
- *The parity reads the spine and the ruwāt from mushaf_model.sources* in every mode (the same file and list; equal).

**The proof** (`--part records --engine model`; `build/stage0_3b/records.txt`, 1,397 s, exit 0): every rāwī; each
sūrah whole (2,280 spans, 1,548,586 words, 627,514 old records of which 617,751 paired and compared, 90,269 with
marks), each of the 604 pages as render.page reads it (12,080 spans, 1,549,146 words, 633,774 records, 90,192 with
marks), and 1,916 non-default choices and stop forms of the waqf ruwāt (`_resolve_samples`, the choices part's: 25,124
words, 13,613 records; 393 refused by both, by the same kind): **0 differ**. 165,087 differences have a stated cause and
are counted under it, per reason and per rāwī. By field: a record one engine has alone 152,723 (new only 132,775, old
only 19,948), the word's text 11,951, the marks 377, the order of a word's records 36; in a field nothing in render/
reads: 0. In a built pack a record one engine has alone adds or drops a rule row on the page (render.page `view`; the
catalogue's facts, render.pack), with a bar where the value is not Ḥafṣ's; a mark difference moves a highlighted
letter.

| Reason | Count | At fault | In a built pack |
|---|---|---|---|
| site:silah_ha_mutaharrik | 85,623 | old (as part 3a) | a rule row added (one value, Ḥafṣ's: no bar) |
| site:idgham_ghunna | 44,713 | old (as part 3a); and 85:22:3, the stop's tanwīn the spine writes for the next basmalah: the model asks a waṣl key at a stop | a row added |
| site:naql_word, site:sakt_mafsul | 9,073, 9,069 | old: detects on Ḥafṣ's text before the rāwī's ṣilah (of the mīm, or a listed hāʾ read with a vowel: 27:28:4); new only on a listed hāʾ whose ṣilah the rāwī drops (3:75, 90:7) and after Abū Jaʿfar's sakt on the opening letters (3:2:1) | a row dropped or added |
| text:boundary, text:order | 5,919, 2,683 | neither: the default part's `boundary` and `order` (§5.7; a farsh text typed unsorted) | none (the same letters) |
| fault:* (ghunna_alif 2,116, dabt 1,035, farsh_madd 72, cross_read 61, stop_madd 27, span_end 21, farsh_silah 8, naql_wasl 6, farsh_munfasil 4) | 3,350 | old: the default part's FAULTS, read on the model's run; cross_read also under a choice that leaves munfaṣil out (the old transform reads the missing key as «not qaṣr»; 2:6 for Qālūn with silah_mim_hamza silah) | the text |
| site:muttasil | 1,434 | old: a hamzah written as a combining mark (kashida, yāʾ seat) or eased by a listed rule (al-lāʾī, Warsh), which its detector does not read; old only where a listed hamzah becomes a letter (9:37:2); the hamzatayn_kal seam | a row (muttaṣil is not drawn) |
| site:ha_jam_yaqub, site:idgham_kabir_word | 846, 265 | old (as part 3a) | a row dropped |
| model:across_suras | 649 | **model**, fixed in part 3c (the reason is gone): on a page read on over a sūrah's end it read joining rules across it (Warsh's naql at 93:11:4/94:1:1, 102:1:1, 105:1:1, 107:1:1; al-Sūsī's idghām into 98:1:1; the ḍabṭ of 36:1:1; the munfaṣil's madd at 98:8:21; idgham_kabir and naql_word keys); the old drops occurrences that join two sūrahs (`usul._across_suras`) | was **the text** of those words on those pages, and a row |
| site:munfasil | 567 | the seam; the stop word; a farsh text without the maddah (42:3:2); the mīm's ṣilah on a word where Ḥafṣ has a munfaṣil (3:119:1, part 3a's copied fault); a next word whose farsh text begins with a hamzah (57:13:6); old only on a listed hāʾ whose ṣilah the rāwī drops (4:92:19, 7:83:2, …: the old detects on Ḥafṣ's madd letter) | a row, and the munfaṣil's bar |
| site:badal | 197 | old: the over-reach (6:54:18, 60:4:14); the badal after a hamzah eased by hamzatayn_listed («Hamz stratum», left for later); after al-Sūsī's idghām kabīr | a row dropped (badal not drawn) |
| at:pause_sign | 172 | neither: the old marks the letter the pause sign sits on when a letter is written after it; the model's segments carry no sign | one more highlighted letter in the old |
| at:silah_letter | 122 | the old marks nothing for a munfaṣil on a ṣilah letter (its ṣilah transform writes the letter with the munfaṣil read, `cross`); the model marks it against Ḥafṣ's value | a highlight added |
| site:ha_jam_dropped | 120 | as part 3a | a row added |
| site:hamz_waqf_zaid, _mid, _final | 61, 21, 20 | as part 3a (the model's stop hamzah is a stop form) | a row dropped |
| at:silah_vowel | 60 | the model marks the letter before a ṣilah too (its vowel is not Ḥafṣ's sukūn); the old only the ṣilah letter, another occurrence giving that vowel | a highlight added |
| order:same_key | 36 | neither: two munfaṣil records of one word (the vocative's inner one and the end, 12:17:2, 12:81:5) listed otherwise | the order of two rows |
| site:ibdal_sakin | 36 | old: a hamzah the spine word lacks (7:111:2, 26:36:2: al-Dūrī's farsh word, the listed ṣilah rule's arjiʾhu; 35:43:5 for Ḥamzah's ruwāt) | a row added |
| at:shared | 19 | neither: a letter two rules write, marked under one of them (madd_lazim at 6:162:5, munfaṣil at 20:30:2) | the highlight under another row |
| site:silah_mim | 16 | old: a farsh text that writes the mīm's ṣilah, read as text (23:8:3, 70:32:3, 16:66:6, 23:21:6) | a row added |
| site:idgham_kabir | 8 | as part 3a | a row |
| at:alike, variant_data | 4, 4 | as named | a highlight; a row until the text is fixed |

**Part 3a's check tightened.** The five `CHOICE_SITE_KEYS` with no count (ibdal_sakin_waqf, hadhf_damm,
hamz_mufrad_listed, idgham_saghir_word, ya_idafa_wasl) are gone. Every reason now holds only where the model's
reading shows its condition at every word of the key (`_site_holds`; `choice_reason(d, C)` runs in the worker, with
the span's `Choices`); a key's name alone names nothing. That exposed 995 differences in the first full run, each then
tied to its condition: 222 munfaṣil keys with one value on a stop word (the āyah read alone), 86 with their values
(`munfasil:stop`, new: part 3a had counted them under munfasil:hamzatayn_kal by name, which now keeps 39), 100
`model:across_suras` (new: naql_word into 94:1:1, idgham_ghunna and idgham_kabir over a sūrah's end on a page; fixed in part 3c), and
the farsh, listed and combining-hamzah cases of the table above. `--part choices --engine model`
(`build/stage0_3b/choices.txt`): the same spans, keys, ties, stop forms and refusals as part 3a, **0 differ**, 77,948
under a reason (as before; idgham_ghunna 18,870 and naql_word 2,478 now that across_suras takes 80 and 20).

**Broken inputs** the tests catch (`tests/test_model_records.py`): a record dropped (`rule old only`), a record on the
wrong cluster or the wrong word (`rule.at`), a wrong value (`rule.chosen`), a wrong cite or case (`rule.wujuh`,
`rule.case`), a wrong text (`word.text`), and a record under a reason whose condition does not hold (a ṣilah of the hāʾ
on a word that writes none, a ghunnah on a word the ḍabṭ did not mark, a mark lost where no pause sign is: unnamed);
`tests/test_model_choices.py` `test_reason_whose_condition_does_not_hold` (munfaṣil new only with the hamzatayn_kal
hits taken away, a one-value key at a word without its condition: unnamed). **Without the old engine**
(`tests/model_no_old_engine.py`, `+RAWI:REF@CHOICE`; `records` in RUNTIME): defaults, a non-default value, a refusal
and a stop form of a waqf rāwī, and a span with reasons; `WithoutTheOldEngine.test_records` holds every word's fields
and records to the old engine's where the parity names nothing, and to the in-process model's everywhere.

**What the parity still takes from the old engine** under `--engine model`: only what is compared against, listed
call by call in tools/model_parity.py's docstring («`--engine model`»), and two open items: which words the default,
wujūh and waqf parts compare (`compare`'s family skips use the old occurrences and `usul.apply`; it would take the
skip read from the model's hits, or dropped now that every family is ported), and which spans are pages
(render.page.page_span and render.numbering import mushaf_data; it would take the page table read by the model, or
render moved onto it). Full parity, both modes (`build/stage0_3b/full_{old,model}.txt`, run after the last edit, with every part below):
the same totals line for line: Ḥafṣ 77,430 of 77,430; default 1,548,573 compared, 0 differ (fault 1,393, 13 skipped
variant_data); wujūh 71,587, waqf 730, oracle: 0 differ. Under `--engine model`: choices 0 differ, passage 0, sites 0,
statements 2,006,934 sites 0, relations 60,349 enumerated and 35,079 drawn 0, tags 0. `statements_build --check`,
`relations_build --check`: as generated; `checks.api --quick`: 3,474 of 3,481, 7 explained, open 0. Tests: 1,004 OK
(75 modules).

### Stage 0, part 3c, done 2026-12-09

Part 3b found a model fault, `model:across_suras`: on a span that runs over a sūrah's end (a page), the model's joining
rules read the next sūrah's first word. Warsh's naql joined 93:11:4 to 94:1:1 (and 102:1:1, 105:1:1, 107:1:1), al-Sūsī's
idghām kabīr ran into 98:1:1, the ḍabṭ of 36:1:1 followed 35:45's last tanwīn, and the munfaṣil's madd sat on
98:8:21. The old engine drops every occurrence that joins two sūrahs (`usul._across_suras`; docs/decisions.md, «No
joining rule crosses two sūrahs», 2026-12-02). Its ground: between two
sūrahs the basmalah readers read the basmalah (wafi 45); Ḥamzah joins the two sūrahs, and Ibn ʿĀmir, Warsh and Abū ʿAmr
either join or pause (wafi 46); the pause is preferred over joining (wafi 47). So the default reading joins neither
word to the other. A ṣilah before the boundary stays, because the next sūrah and the basmalah both open with a
mutaḥarrik.

**The design.** The passage already knows where a sūrah ends: the spine tags every letter of a sūrah's last word
`sura_end`. `rules.Ctx` now reads that tag once. `Ctx.sura_end` is true when the word ends its sūrah and the passage
reads on into the next one with no stop after it (a page). `Ctx.joined` is true when there is no stop after the word
and it is not at a sūrah's end. Each rule that joins a word to the next reads `joined` (or `sura_end`) instead of
`stop`:

- naql_word, hamzatayn_kal and sakt_mafsul (hamz.py);
- idgham_kabir (`idgham._find_kabir`) and the ghunnah (`find_ghunna`, which is asked at a stop as before);
- the munfaṣil (`rules.find_munfasil`), which tested the tag only at a stop and now tests it whatever follows.

`sura_end` leaves a stop to `Ctx.stop`, so a sūrah read whole (its last word a stop, the next sūrah's first word only
context) reads as before: nothing moves outside a span that runs over a sūrah's end. One consequence kept: the ghunnah
is still asked on a sūrah's last tanwīn at its stop (85:22:3; 3b's site:idgham_ghunna, «the model asks a waṣl key at a
stop»). Dropping `not stop` from `sura_end` would drop that too, a change outside this part.

The ḍabṭ (`act_dabt`) keeps its `before_basmalah` branch from the whole-sūrah read, now on `not joined`. At a sūrah end
on a page, the last word is written for the basmalah's bāʾ, as the spine writes it, and the next sūrah's first letter
gets no shadda from it. The rules that only read whether the next word opens with a mutaḥarrik or a hamzah do not read
`joined`, and the ṣilah stays (the old docstring's point).

I chose this over making the sūrah's end a stop. A stop changes more than joining: madd ʿāriḍ, the stop forms, the
waqf of Ḥamzah and Hishām. The old engine does none of that at a sūrah end inside a page: it reads the last word in
waṣl, unjoined. The rule is stated once, in `Ctx`, and the tag it reads is the one the whole-sūrah read already uses.

**8:75 → 9:1** (no basmalah: `before_basmalah` is not on 8:75:22). The old engine joins nothing there either:
`_across_suras` tests only that the sūrah differs, not whether a basmalah follows. It writes 8:75:22 as the spine does,
with the iqlāb sign before 9:1:1's bāʾ, and 9:1:1 with no rule from the word before. The model does the same: the ḍabṭ
takes the next letter's class (bāʾ: iqlāb), and no joining rule fires. No page reads across this end (8:75 ends page
186), so it was checked on the range 8:75-9:1 (`records_diff`, Warsh, al-Sūsī, Khalaf ʿan Ḥamzah, Ḥafṣ, Qālūn): nothing
differs at 8:75:22 or 9:1:1, before the fix or after.

**sakt_mafsul at a sūrah's end** (changed the same day, after Eisa's ruling). The old `_JOINING` does not hold
sakt_mafsul, so the old engine keeps it across a sūrah's end where its detector finds it: after a sākin (93:11:4
before 94:1:1), not after a tanwīn, since the spine writes a sūrah's last tanwīn for the basmalah's bāʾ and the old
`TANWIN` set does not hold that form (101:11:2, 104:9:3, 106:4:7). The first version of this part kept the site as the
old engine does and so found all four (60 records new only, `sakt_mafsul:basmalah_tanwin`). Put to Eisa, he ruled
that the way between two sūrahs is to be an option (no connection, or waṣl: docs/decisions.md, 2026-12-09); wafi 46
gives Khalaf's sakt on 93:11:4 as part of his waṣl of the two sūrahs. The reading shown until that option exists joins
nothing, so `hamz.find_sakt_mafsul` now reads `Ctx.joined` like the other joining rules, and the model has no
sakt_mafsul on a sūrah's last word read on. What is left is the old engine's one site: `sakt_mafsul:sura_end`
(RECORD_REASONS), a record old only, on a sūrah's last word with no stop after it and the span reading on into the
next sūrah (`_sura_end_read_on`). In a pack: the sakt_mafsul record at 93:11:4 on page 596 goes, for every rāwī (a
choice for Khalaf, one value for the others).

**The parity.** The reason `model:across_suras` is gone, along with `JOINING_KEYS`, `_across_suras` and `_text_across`
(nothing else used them). `tests/test_model_records.py` `test_across_suras`: on the page from 93 into 94 (Warsh), the
records equal the old engine's at both words. With `Ctx.sura_end` mocked to False (the boundary taken away), the naql
across it differs and no reason names it. `test_sakt_sura_end`: on that page the old engine's sakt_mafsul at 93:11:4
is named `sakt_mafsul:sura_end`, and the page from 101 into 102 shows no difference at 101:11:2. Broken: the condition
does not hold on the word at its stop (sūrah 93 read whole) or on a word inside the sūrah; with the boundary taken away
the model finds the site again.

**The proof** (targeted, `build/stage0_3c/`; the sūrahs on the 24 pages the fix changes, 4-5, 8-9, 17-20, 24-25,
34-36, 38-39, 48-49, 54-55, 67-68, 73-74, 76-79, 84-87, 90-94, 96-114). Every one of those pages for each of the twenty
ruwāt, `records_diff` (`pages.txt`): 0 unnamed, 60 under sakt_mafsul:basmalah_tanwin, nothing under a sūrah-end reason
otherwise. `--part default` over the sūrahs, against the same run on 7e24767 (`default.txt`, `before_default.txt`):
identical, 0 differ.

**The audit** (the full run, `build/stage0_3c/audit/`, every command exit 0). `tools/test.py`: 1,005 OK.
`--part records --engine model`: **0 differ**, 164,321 under a reason (3b: 165,087). `--part choices --engine model`:
**0 differ**, 77,898 under a reason (3b: 77,948). Every other part under `--engine model` and the whole parity in the
old mode print what they printed for part 3b (default 1,548,573 compared, 13 skipped, 0 differ; passage, sites,
statements, relations and tags 0 differ). `checks.api --quick` 3,474 / 3,481, open 0; `statements_build --check` and
`relations_build --check` as generated.

What moved between the two audits, reason by reason; nothing else changed by one:

| reason | 3b | 3c | why |
|---|---|---|---|
| model:across_suras (records) | 649 | gone | 359 fixed; 290 were the ghunnah on a sūrah's last tanwīn at its stop (below), which this reason took first because the next sūrah's first word is in the span as context |
| site:idgham_ghunna (records) | 44,713 | 45,003 | those 290, back under the reason part 3a gave them |
| fault:dabt (records) | 1,035 | 568 | 467 were not the old engine's fault: on a page read on over a sūrah's end the model wrote the last tanwīn or nūn for the next sūrah's first letter, and the reason's condition (the new text fits the next word, the old does not) held across the end. Ḥafṣ had 23 of them and now has none |
| sakt_mafsul:basmalah_tanwin (records) | – | 60 | new, above |
| model:across_suras (choices) | 100 | gone | 20 fixed (naql_word into a sūrah's first word); 80 the stop's ghunnah |
| site:idgham_ghunna (choices) | 18,870 | 18,950 | those 80, as in part 3a |
| order:sites (choices) | 5,089 | 5,059 | the key order that followed from the 20 keys now gone |

The 467 under `fault:dabt` are the lesson of this part: a reason whose condition reads the next word must not read it
over a sūrah's end, or it hides a fault of the model under a fault of the old engine. `_fault` now holds `fault:dabt`
only where the word and the neighbour it reads are of one sūrah (`tests/test_model_records.py`
`test_dabt_across_suras`: Ḥafṣ's page from 101 into 102; with the boundary taken away the text of 101:11:2 differs
and no reason names it; with the new condition taken out, `fault:dabt` names it and the test fails). The records part
run again after that change: the same counts, 568 under `fault:dabt`, 0 differ (`build/stage0_3c/audit2/`).

**After the ruling on sakt_mafsul** (the change described above; `build/stage0_3d/`, every command exit 0).
`--part records --engine model`: **0 differ**, 164,281 under a reason (the 60 of `sakt_mafsul:basmalah_tanwin` gone,
20 under `sakt_mafsul:sura_end`: 93:11:4 for each rāwī). `--part choices --engine model`: **0 differ**, 77,918 under a
reason (20 more: on the page from 93 into 94 the old engine has the sakt_mafsul key and the model does not, the
same reason, `choice_reason`; `tests/test_model_choices.py` `test_sakt_sura_end`). Relations, statements, sites and
`--quick` under `--engine model`: 0 differ, the totals unchanged. The counts in the acceptance below and in STATUS.md
are these.

**Stage 0's acceptance** (§8's table: «the parity runs with no old-engine input»). Met: under `--engine model` the
model reads its own span, stop, farsh selection, choices, defaults, ties and per-word records from `mushaf_model/`
and `data/`, and the old engine is called only for the side that is compared (the list is in the docstring of
`tools/model_parity.py`). Two things the parity itself still takes from old code, neither an input of the model:
`compare`'s family skips read the old occurrences (the records part compares every word's text with no skip), and
the page spans come from `render.page`, which imports `mushaf_data` (stage 1's matter: the facade is what the render
will call).

### Stage 1: the facade, done 2026-12-09

The old engine's call signature over the model: `mushaf_model/api.py` answers the calls render/ and the pack build make
on `mushaf_data.api.Mushaf`, from span.py, choices.py and records.py. It imports nothing of `mushaf_data`. Nothing calls
it yet: the default engine everywhere is still the old one, and nothing in render/, web/ or `mushaf_data/` changed.
Nothing frozen was edited; no data file changed.

**The survey** (what render/ and the pack build call; build/stage1/NOTES.md lists every caller):

- render/page.py: `Mushaf()`, `read(rawi, ref, choice, stop, marks=True)` (the rāwī's words), `read("hafs", ref,
  stop)` (Ḥafṣ's words over the rāwī's page span, without marks), `farsh_texts(rawi, slot)`; of a word `slot`, `text`,
  `rules`, `farsh` (each option's `base`), `source`, `stop`; of a record `cat`, `chosen`, `at`, `text_visible`.
- render/pack.py: `prepare(rawi, ref, stop)` unpacked as the 7-tuple (it uses the slots, the stop, `occs` and `avail`:
  the page's uṣūl keys in order with every value and its cites), `mushaf_data.api.tied(occs, avail)`, `farsh_texts`,
  `read(..., marks=True)`, `choices(...)["waqf"]` (its labels), `stop_word(rawi, ref)` (no stop given), `places`
  (data/place_wujuh.yaml, for the catalogue); of a record `table` and `case`.
- checks/ and tools/ call `read`, `choices`, `switches` and, in checks/api.py, checks/mudgham.py and checks/futuh/fill.py,
  the old engine's private methods (`_occs`, `_context`, `_key`, `_wujuh`, `_resolve`, `_live`) and the kubrā edition.
  Nothing outside the old engine's own command line calls `count`, `who` or `explain`.

**What the facade covers.** `Mushaf()` (edition sughrā, no options, the books' farsh) with `read`, `prepare`
(`Prepared`, the same 7-tuple), `choices`, `farsh_texts`, `stop_word`, `switches`, `places`; the module's `tied(occs,
avail)`, `Word`, `Rule`, `Prepared`, `span`, `parse_ref`, `hafs_text`, `FARSH_FEATURE`.

- `read`: records.py's words. Without `marks` every rule's `at` is empty but a farsh feature's, whose letter is the one
  in the word before its stop form, as the old engine gives it.
- `prepare`: the passage (span.py) and the default reading's choices under the `farsh:` part of the choice
  (choices.py). The model has no occurrences; `occs` is a list of one `Occ` (category, word, next word, key, the key it
  is tied to) per site of a choice key, carrying the relation's ties. The old `mushaf_data.api.tied` gives the same ties
  from it, so render.pack runs unchanged.
- `choices`: the untied keys, the `farsh:` keys and the `waqf` key, its labels in the old order (each label's cites
  are the pages of its derivations; the old engine names its module there; render reads the labels only).
- `stop_word`: the stop word after strata a-e of the default reading, written with the spine's signs.
- `switches`: the reading read again under the choice and compared with the default (the old one promises the same).

**What it does not cover, and why.** `count`, `who` and `explain` (no caller in render/, checks/ or tools/); the old
engine's private methods (checks/ call them; stage 4 moves the checks); the kubrā edition, options and al-Budūr's farsh
table (`Mushaf(edition=…, options=…, farsh=…)` raises ValueError: the model's choices and records read the sughrā
statements and the books' farsh only). The other `mushaf_data` modules render/ imports (paths, ruwat, spine, text,
usul's letter constants, constraints, cases.SUBCATS, usul_tables, counts) are not the facade's: stage 2 lists them.

**Hidden keys.** Where the model has a key with more than one value and the old engine has none, the facade hides it
(§8: no new visible keys). The key is left out of `choices()` and of `prepare`'s `avail` and `occs` (render.pack lists a
page's keys from `avail`), and a choice of it is ignored, as the old engine ignores a key its span lacks. The rules still
read it at its first value, and its records stay. `HIDE` lists each case with its condition, read on the model's own
run: `munfasil:stop` (every site on the stop word) and `munfasil:hamzatayn_kal` (every site left by the second hamzah
across words). The comparison checks each hidden key against the old engine: the old engine must lack it, and the
parity's own reason for that must hold. In the proof below no key was hidden: on a page, a sūrah or the sample every
munfaṣil key has a site of its own besides these. The cases arise on shorter spans (Qālūn's 93:5 read alone:
`munfasil:stop`, checked in the tests).

**The proof** (`python3 tools/facade_parity.py --jobs 7`; build/stage1/audit2/facade_full.txt, 2,083 s; exit 0). Old against new,
call by call, for every rāwī:

- each of the 604 pages as render.page reads it (`page_span`): 12,080 spans, 1,549,146 words, 633,774 records
  (623,914 paired and compared, 90,192 with marks), each read with and without marks; Ḥafṣ over the rāwī's span where
  it is not Ḥafṣ's own page, 46 spans; `prepare` 214,314 keys and 6,629 ties; `choices` 207,890 keys and 49 `waqf`
  keys; `farsh_texts` 58,420 calls; `stop_word` 24,160 calls (3,624 stop words);
- each sūrah read whole: 2,280 spans, 1,548,586 words, 627,514 records (617,751 compared, 90,269 with marks);
  `prepare` 58,014 keys and 3,519 ties; `choices` 54,659 keys and 8 `waqf` keys; `stop_word` 4,560 calls (684 stop
  words);
- the choices part's sample of non-default choices and stop forms (`_resolve_samples`): 1,916 choices (393 refused by
  both, by the same kind), 25,124 words, 13,613 records; `prepare` 13,004 keys; `switches` 1,916 calls.

Compared on each page and sūrah: `read` with and without marks (every field of every word and record), Ḥafṣ's read over
the rāwī's span where it is not Ḥafṣ's own page, `prepare` (slots, words, stop, sub, farsh, the keys of `avail` with their
order, values and cites, the ties through each engine's `tied`), `choices` (keys, values, cites, the `waqf` labels),
`farsh_texts` at each slot, `stop_word` with and without the span's stop; under each sample choice `read`, `prepare` and
`switches`; once, `places` (equal). **0 unexplained** (the first full run found 8, below). Each difference with a
cause is counted under a reason whose condition
is tested at the word on the model's run of the same span. The reasons are tools/model_parity.py's (`record_reason`,
`choice_reason`, the default part's FAULTS); `choice_reason` gained the key-level `sakt_mafsul:sura_end` (the sakt_mafsul
key at 93:11:4 on page 596, where the page has no other).

**The stop word.** The first full run (build/stage1/audit/) found 8 differences of `stop_word` with no reason, all named since: Hishām's 99:8:6 (sūrah 99
read whole, with and without the stop given) is `fault:span_end`. The old engine leaves the listed rule of the hāʾ off
the span's last word (`_listed_occs`: silah_ha_listed is not in BOTH_STATES), so its stop word keeps Ḥafṣ's ṣilah.
Hishām reads that hāʾ sākin in both states (wafi 71; data: `sukun`, wafi 71, idah 79). Khalaf ʿan Ḥamzah's stop words
of pages 119 and 420 and sūrah 99 (5:70:19, 33:22:18, 99:8:6) are `fault:ghunna_alif`. After a fatḥ tanwīn written
before its alif, read without ghunnah, the model doubles the stop word's first letter; the old engine's detector reads
only the word's last written letter. Khalaf merges the tanwīn into wāw and yāʾ without ghunnah (wafi 138).
`stop_word_reason` names such a difference by `_fault`, the function the read's text reasons come from, with its
condition tested at the stop word before its stop form (the model's words before the waqf stratum). The tests take each
condition away and the difference is unnamed. After the fix, `--surah 5,33,99 --rawi hisham,khalaf_an_hamzah`
(build/stage1/affected.txt): 0 differ, stop_word 8 named.

Differences by call: read 164,281, read without marks 162,162, prepare 19,448, choices 18,359, Ḥafṣ's read over the
rāwī's span 354, switches 77, stop_word 10. The reasons (364,691 differences under one). A difference
counts once per call that shows it, so one word read with and without marks counts twice:

| Reason | Count | In a built pack |
|---|---|---|
| site:silah_ha_mutaharrik | 197,539 | a one-value key and a rule row added (Ḥafṣ's value: no bar) |
| site:idgham_ghunna | 90,624 | a one-value key and a row added |
| site:sakt_mafsul, site:naql_word | 18,442, 18,335 | a key and a row dropped or added |
| text:boundary, text:order | 11,803, 5,329 | none (the same letters) |
| order:sites | 7,510 | a key's position in the page's key list |
| fault:ghunna_alif | 4,238 | the text: the wāw or yāʾ doubled (Khalaf ʿan Ḥamzah) |
| site:muttasil | 2,915 | a one-value key and a row (muttaṣil is not drawn) |
| site:ha_jam_yaqub | 2,538 | a one-value key and a row dropped |
| site:munfasil | 1,131 | a row, and the munfaṣil's bar |
| fault:dabt | 1,102 | the text: the ḍabṭ before the next word's letter |
| site:idgham_kabir_word | 916 | a key and a row dropped |
| site:ha_jam_dropped | 448 | a one-value key and a row added |
| site:badal | 401 | a key and a row dropped (badal is not drawn) |
| site:hamz_waqf_zaid, _mid, _final | 227, 84, 72 | a one-value key and a row dropped at the stop |
| at:pause_sign | 172 | one highlighted letter fewer (the old marks the letter under the pause sign) |
| fault:farsh_madd | 144 | the text: a farsh word's madd sign |
| at:silah_letter | 122 | a highlight added on the ṣilah letter |
| fault:cross_read | 103 | the text: a madd sign |
| sakt_mafsul:sura_end | 80 | the sakt_mafsul row at 93:11:4 on page 596 goes (and its key where the page has no other: a choice for Khalaf ʿan Ḥamzah, one value for the others) |
| site:ibdal_sakin | 76 | a key and a row added |
| at:silah_vowel | 60 | a highlight added on the letter before a ṣilah |
| fault:stop_madd | 54 | the text: the stop word's madd sign |
| fault:span_end | 46 | the text of 99:8:6 at a span's end; a one-value key added on a page ending on a listed word |
| order:same_key | 36 | the order of two rows of one key |
| site:silah_mim | 32 | a row added |
| site:idgham_kabir | 20 | a key and a row |
| at:shared | 19 | a highlight under another row |
| order:word | 17 | a key's position |
| fault:farsh_silah, variant_data | 16, 16 | the text; a row until the farsh text is fixed |
| fault:naql_wasl, fault:farsh_munfasil, at:alike | 12, 8, 4 | the text; the text; a highlight |

**Broken inputs** the tests catch (`tests/test_model_api.py`): a word's text, a record dropped, its marks moved, its
value changed (`read`); a rule's letters left on a read without marks; a key's values reversed, a key dropped, the ties
emptied, the slots cut (`prepare`); a key added to `choices()` and the stop forms reversed; the stop word cut; the farsh
texts reversed; a switch with an extra word; a stop word under `fault:span_end` with the old text read on made
another, under `fault:ghunna_alif` with the ghunnah's hit taken away, and a doubled first letter planted on a stop word
with no such neighbour (each unnamed); a key hidden that the old engine shows (`hidden key`); the key-level
`sakt_mafsul:sura_end` at its stop (sūrah 93 read whole) and inside the sūrah (unnamed; now in
tests/test_model_choices.py); `places` with an entry
missing; the old engine imported (the facade reads with `mushaf_data` refused, and a planted import fails there).

**Stage 2** (what pointing render/ at the facade takes; not done here):

- render/page.py already takes the engine as an argument (`view`, `page_view`, `hafs_read`); `export` builds
  `Mushaf()` itself. render/pack.py builds it in `_worker`, `_prove_job`, `constraint_proof`, `vectors` and
  `catalogue` (`Mushaf().places`). One engine factory (an argument or an environment variable, old by default) for those
  six places is the switch.
- render/pack.py imports `mushaf_data.api.tied` (works on the facade's occs as they are; better the engine's own
  `tied`), and `mushaf_data.constraints` (`CONSTRAINTS`, `allowed`, `at_stop`) for the page's constraint rows and the
  rows over the stop's keys (`PageReader._at_stop`, `constraint_proof`): the model's relation (`relations.load().check`
  with the stop form's combination) is the replacement, and stage 3's whole-reading validity changes these tables anyway.
- `input_hash` hashes `mushaf_data/*.py`; with the model it must hash `mushaf_model/*.py` (data/statements and
  data/relations are under data/ already).
- Type and helper imports render/ takes from mushaf_data (Word for annotations, text.clusters, usul.PAUSE and the letter
  constants in render.madd_place, spine.words/wid, ruwat.RUWAT, paths, counts in render.numbering) have model
  counterparts in part (mushaf_model.sources, .text, .span) and can move module by module; none is the engine.
- The pack diff of stage 2 is this proof's reasons, page by page (the table above gives what each changes in a pack).

Also run for this stage: `tools/test.py` 1,034 OK (76 modules); `checks.api --quick` 3,474 / 3,481, open 0.

### Stage 2: packs from both engines, diffed, done 2026-12-10

Done 2026-12-10. The pack build can read either engine; all twenty ruwāt, pages 1-604, were built from each and compared
at the level of what a pack holds. In round 1, every difference but 21 was named by a stage-1 reason. The 21 came
from three findings stage 1 did not predict. Round 2 settled them: two were faults of the model, now fixed, and one
was a fault of the old engine, now a reason. A wider sample found a fourth fault of the model, also fixed (below).
After round 2, all 112,854 differences are named (`tools/pack_diff.py` exits 0).

#### The factory

`render/engine.py` picks the engine: `old` (`mushaf_data.api`, the default) or `model` (`mushaf_model.api`). It reads
the environment variable `MUSHAF_ENGINE`, which `--engine` on `render.pack` and `render.page` sets, so a forked build
worker reads the same engine as its parent. It gives `Mushaf()`, `tied(occs, avail)` and `hash_files()`.

The engine is created through the factory in render/pack.py's `_worker`, `_prove_job`, `constraint_proof`, `vectors`
and `catalogue` (for `places`), and in render/page.py's `export`. `PageReader.tied` is the engine's own `tied`. For the
model, that is the ties `prepare` read from the relation. `render.pack --out DIR` writes somewhere other than
build/pack/.

`input_hash` hashes render/engine.py too. For the model it also hashes `mushaf_model/*.py` and the engine's name.
Nothing else changed in render/: 39 lines in pack.py and 7 in page.py.

**The old default is unchanged.** At HEAD (edad1be) a sample was built with the old engine: all 20 ruwāt × bundles
p001-008, p297-304 and p593-600 (60 bundles, their facts and catalogues), vectors for three ruwāt, and `render.page`
views of pages 1, 3, 297 and 596 for every rāwī. The same sample was built again after the change (build/stage2/
sample_build.py) and 224 files compared:

- 163 are byte-identical as written: catalogues, vectors and views.
- The 60 bundles are byte-identical once the new input hash string is replaced by the old one.
- index.json is equal as parsed JSON after the same replacement. Its key order is the pool's completion order, which
  varied from run to run before the change too.

The input hash changes because the hashed pack code changed (PageReader's tie line, page.py, engine.py). The next
build of build/pack therefore rebuilds every bundle once. The published bundles hold no build hash (docs/render.md §7),
so their names and sha256 stay the same. The full old build in build/stage2/pack_old also equals the HEAD sample's 60
bundles and facts after the same replacement.

#### What the model build still takes from mushaf_data

The engine object and `tied` come from the facade. Everything below still comes from mushaf_data. Stage 3 replaces the
constraint rows with the whole reading's validity.

- **render/pack.py:**
  - `constraints.CONSTRAINTS`: the page's constraint rows, in PageReader and the catalogue.
  - `constraints.allowed` and `constraints.at_stop`: the rows on a key the stop adds (`_at_stop`, `constraint_proof`).
  - `cases.SUBCATS`: `as_base`, in PageReader and the catalogue.
  - `usul_tables` (`tables`, `LISTED_ONLY`), `yamlio` and `paths.DATA`: the catalogue's labels and `what`.
  - `paths.SPINE`: the input hash.
  - `ruwat.RUWAT`: the CLI's default list.
- **render/page.py:**
  - `api.Mushaf` and `api.Word`: type hints only; the module is imported, no old engine is made.
  - `paths` (BUILD, SOURCES), `ruwat.RUWAT`, `spine` (wid, words), `text.clusters` and `usul.PAUSE`.
- **render/lines.py, numbering.py, marks.py, ruku_marks.py:** `spine`, `paths`, `ruwat`, and `counts` (numbering).

As far as the diff can see, keeping the old constraint rows made no page wrong or impossible to build. The build's one
error is not a refusal (below). If the model refused a combination that the old rows allow, and the old item there
differs from the default, the diff would show the refusal as a difference stage 1 leaves unnamed. There is none. The
prove and vectors steps were not run on the model build.

#### Builds

| | old | model |
|---|---|---|
| wall, before the memo (`--jobs 7`, `nice`, cores 0-6) | 648 s | 5,721 s (8.8×) |
| worker seconds, before the memo | 4,435 | 39,935 |
| with the memo (round 3; the audit's build, `--jobs 8`) | | 2,185 s wall, 17,359 worker seconds (3.9× the old engine's worker seconds) |
| bundles / errors | 1,520 / 0 | 1,520 / 1 in round 1 (Ibn Wardān p464, below); 0 after round 2's rebuild |
| packs, raw / gzip | 196,135,966 / 22,199,584 B | 202,820,939 / 22,490,787 B (+3.4% / +1.3%) |
| catalogues, raw / gzip | 3,376,459 / 439,572 B | 3,403,094 / 439,709 B |

**Why the model build is slower (measured, not optimised).** Sixteen pages (Qālūn, Warsh, al-Dūrī and Khalaf; pages
100, 250, 400 and 550) took 10.5 s with the old engine and 45.5 s with the model, for the same 110 reads. Almost all of
the model's time is in `records.run_records` (96% under cProfile), which the facade calls once per read and once for
`prepare`. That is 126 calls on these pages, about 0.8 s each under the profiler. Each call runs the rules over the
whole span about five times:

- the call's own two passes (strata a-e, then f);
- `choices.of`, inside `run_records` (35% of the time). It depends only on the rāwī, the span, the stop and the farsh
  part of the choice, yet it is run again for every read: 137 calls, 22 distinct;
- `hafs_sites`, Ḥafṣ's default run of the span (19%). It depends only on the span, yet it is run again for every read
  and every rāwī: 137 calls, 5 distinct.

The cheapest fix is to memoise those two per key inside `run_records`. `hafs_sites` must still set the run's
`_hafs_munfasil`. With both memoised as a measurement only (no code changed), the same pages take 23.2 s: 2.2× the old
engine's time, not 4.3×. What remains is the rule passes themselves: `Seg.but` (`dataclasses.replace`), and `write()`
called from inside the finders (idgham's `_clusters`, about 30,000 calls per page).

**The fix (round 3).** `records.run_records` now memoises both reruns:

- `choices.of`, keyed on the rāwī, span, stop and farsh part of the choice (`_of_key`);
- Ḥafṣ's run, keyed on the span and stop (`_hafs_key`).

Each memo holds at most `MEMO` = 32 entries and drops the least recently used. Each process has its own, so a forked
pool worker keeps its own copy. Nothing a caller can change is shared:

- each run gets a shallow copy of the memoised `Choices` (`dataclasses.replace`), so setting a field on a Run's
  `choices` does not reach the next run. No caller changes its lists or dicts in place: `prepare` copies `avail`;
- Ḥafṣ's sets are frozen in the memo, and `hafs_sites` and `_hafs_munfasil` hand out fresh sets.

Tests that patch what the memo depends on wrap the patch in `records.fresh()`, which empties the memo when the patch
starts and ends.

**Proof that nothing changed.**

- `test_model_records.Memo` uses broken inputs. A key without the farsh choice, or without the stop, makes the records
  comparison differ (Qālūn 43:19 under his second text; Khallād 2:14 at its stop). No read comparison catches Ḥafṣ's
  key without the stop: the sites the stop decides (madd_arid at the stop word and its kind) decide no mark. So that
  test compares the memo with his run directly.
- `facade_parity --quick` (all four kinds) and `--kind farsh` give the same output, line for line apart from the
  times.
- `model_parity --engine model --quick` gives the same output, apart from the order of two count-1 items in two lines.
- 76 sample bundles were rebuilt: the 16 profiled pages, and pages 464, 490 and 596 for all 20 ruwāt. Each is
  byte-identical to its pre-change build apart from the input-hash string, and a tampered copy is caught.

**New timing** (the 16 pages, warm, quiet machine, two runs): old engine 3.7 s; model before the memo 18.4-18.6 s
(5.0×); model with it 10.6 s (2.9×). Stage 2's figures (10.5 / 45.5 / 23.2 s) were taken with a diff running.

#### The diff: tools/pack_diff.py

Each page pack is compared rāwī by rāwī, part by part:

- **The view:** its fields and lines; for each word item, its fields, rule rows, row order, marks, bars and notes. A
  row is identified by its owner, category and rank, so an added row does not renumber the others.
- **Keys:** presence, kind, values in order, and the order of the keys both packs have. For the waqf key, its labels.
- **`tied`, `as_base` and the constraints.**
- **Var items:** each word's item under every choice either pack's tables name, looked up the way the client looks it
  up. A choice one pack's constraints refuse and the other's take is one `refused` difference (the reader gets the
  refusal there), named by stage 1's refusal of it; one both refuse, the items of the first assignment of the
  constraint partners both take (since 2026-12-11).
- **On a whole run, the catalogue and the index.**

A difference takes the reason of the stage-1 difference it comes from. The tool runs stage 1's comparisons
(facade_parity's `read_diff`, `prepare_diff`, `choices_call_diff`, `farsh_texts_diff` and `stop_word_diff`) on the
page's own span. A match needs the same word, or the rule's owner, and a stage-1 kind that makes that part of the pack
(`ASPECT_KINDS`). A var item takes the reason found by the read of its own choice. The exception is an item that differs
exactly as the default item does, which takes the default's reason (`carried`). The tool writes no reason of its own.

The tool also checks the other direction: stage-1 differences on the page that the pack should show but no pack
difference took. Its output is build/stage2/diff/:

- summary.txt
- pages/pNNN.txt: every difference on the page, per rāwī, old and new
- catalogue.txt
- diff.json

Its tests are in tests/test_pack_diff.py (12 tests, 10 s). Each tampers a pack and checks the tool catches it:

- a text, including on a word where stage 1 names only a rule row
- a rule row and a mark
- a key's values, and a key dropped
- a var item
- a constraint added, and one of its rows removed
- a catalogue field

Two more tests: the old pack against itself is equal, and a carried difference is named while a difference in the var
item alone is caught.

#### Stage 1's prediction against the packs

**Prediction.** The packs would differ only where stage 1's comparisons of the same page spans differ, under the
reasons of stage 1's table (its 37 reasons). The calls they would show are the marked read, Ḥafṣ's read over the span,
the keys and the ties. Anything else would be a finding.

**Result (round 1).** There were 112,863 differences:

- 112,842 were under a reason: 108,716 named directly and 4,126 carried into var items.

**After round 2** (pages 457-464 of Ibn Wardān and 489-496 of Qālūn rebuilt from the fixed model, then one full run, 30
min with 7 jobs): there are 112,854 differences, all under a reason (108,728 named directly, 4,126 carried), with no
pages missing. They fall under 37 reasons: round 1's 36 and the new `at:farsh_hafs_value` (6, al-Dūrī under a choice).
Round 1's 21 unnamed differences are gone. Ibn Wardān's page 464 adds 11 named ones, and 43:19:8's muttaṣil
differences are gone. The other direction is unchanged: the 2 `text:boundary` differences at 41:38:12.
- The reasons are 36 of stage 1's 37. The missing one, `fault:span_end`, comes only from a whole sūrah read or
  `stop_word`, never from a page view.
- No reason appears that stage 1 did not list.
- In the other direction, 2 stage-1 differences are not in the packs. Both are `text:boundary` on Khalaf's and
  Khallād's word at 41:38:12 (p480), which differ only in the sajdah sign. The view always takes that sign out of the
  text.

**Unpredicted in round 1: 21, three findings, settled in round 2.** Each was judged from the code and the pages:

1. **Ibn Wardān, page 464: no model pack (a fault of the model's writer).** A chosen farsh text on
   `variants.problems` already took the default text's path (read bare with its kept mark order, `Span.nodata`). The
   writer raised because a rule then added a mark: his sukūn text at 39:56:4 takes the madd lāzim (idah 353), so the
   cluster had four marks while the kept order (from decode) was a permutation of three. `write.write_cluster` now
   writes the writer's order when a rule changed the mark count, and still raises on an order that does not fit the
   marks the source wrote. A text difference on a `Span.nodata` word is named `variant_data`. Every text on
   `variants.problems` (39:56:4, 43:58:2) was read under each farsh choice of its place by every rāwī: all equal or
   `variant_data`. The typing of both texts still waits on Eisa. Page 464 now builds; its diff is 11 differences, all
   named (6 `variant_data`, 5 `site:silah_ha_mutaharrik`).
2. **Qālūn, 43:19:8, his second farsh text (a fault of the model).** The text writes the alif al-faṣl between the two
   hamzahs. wafi 357 gives Qālūn the madd between the two hamzahs with a khulf (idkhāl and its omission). wafi 84 and
   89-90 give Qālūn's idkhāl in one word (tashīl of the second with an alif between). When the uṣūl write that alif
   (hamz.py), it is tagged `idkhal` and `find_muttasil` skips it: 2:6:6, 3:15:2 and 27:60:21 have no muttaṣil in either
   engine. The farsh text's alif had no tag, so the model read a muttaṣil. `base.make` now tags it (TAGS and KIND
   `idkhal`; no spine word has it; 43:19:8 is the only farsh text that does). The page's diff has no muttaṣil left.
3. **Al-Dūrī, munfaṣil tawassuṭ, 11:69:3, 29:31:3, 43:45:7 (a fault of the old engine).** Tawassuṭ is Ḥafṣ's value,
   and the model marks no letter for a site read with Ḥafṣ's value (records: the letters are as Ḥafṣ reads them). It
   does the same on every spine word, where the old engine also marks nothing. Al-Dūrī's farsh text (sukūn of the sīn)
   is typed without the madd sign, so the old engine's with/without diff sees the sign appear and marks it. New reason
   `at:farsh_hafs_value`, which holds only where all of these are true at the word:
   - it is a farsh word;
   - the model marks nothing and the old engine's lost marks are on letters the typed text writes otherwise than the
     text read;
   - the model's value is Ḥafṣ's first value for the key at that slot, and Ḥafṣ's reading has the site.

**The widened sample.** `tools/facade_parity.py --kind farsh` reads each āyah that has a farsh word of the rāwī. It
reads it with every other text of each `farsh:` key there, and with every non-default value of each multi-valued key
that has a site on such a word, one choice at a time (`read` with marks, and `prepare`): 3,126 choices over the 20
ruwāt, 3 min with 6 jobs. Before the fixes, 9 differed: al-Dūrī's 3 (finding 3) and 6 for Qālūn, `hidden key … the
old engine has it` at 25:17, 33:45 and 34:40. That was a fourth fault of the model: `api._munfasil_seam` hid every
munfaṣil on a word that had a hamzatayn_kal hit on it or on the next word. So with the seam it also hid the inner
munfaṣil of هَٰٓؤُلَآءِ and يَٰٓأَيُّهَا, and a ṣilah before the seam's word. All of these the old engine offers. The seam is
now only the site the rule touched. Of all 473 āyāt with two hamzahs across words, read alone, 22 wrong hides
are gone (Qālūn 11, al-Dūrī 11) and the 45 right ones stay. A scan of all 604 page spans of both ruwāt shows no
page's hidden keys change, so no pack changes. After the fixes the farsh kind has 0 differences.

#### The listed diff

In the table:

- **count:** default view / under a choice / catalogue.
- **pages:** how many pages, or which.
- **aspects:** the main ones.
- **reader sees:** what changes on the site.

| reason | count | split | ruwāt | pages | aspects | reader sees |
|---|---|---|---|---|---|---|
| site:silah_ha_mutaharrik | 54,600 | 53,573 / 1,007 / 20 | 20 | 558 | row+ 43,423, key+ 11,156 | a ṣilah-of-hāʾ row on the word card and a one-value option; no text, mark or bar changes (1 bar) |
| site:idgham_ghunna | 26,884 | 24,451 / 2,413 / 20 | 20 | 428 | row+ 24,925, mark 1,071, bar 321, key+ 343 | an idghām row on the nūn/tanwīn word; some new highlights and bars |
| site:naql_word | 7,762 | 5,493 / 2,264 / 5 | 19 | 426 | row− 6,568, bar 1,042, key− 130 | after a ṣilah of the mīm: a naql row and its bar gone |
| site:sakt_mafsul | 6,716 | 4,653 / 2,052 / 11 | 19 | 425 | row− 6,485, key− 180 | the same words: the sakt row and option gone |
| text:boundary | 3,864 | 2,940 / 914 / 10 | 19 | 390 | pause 3,840 | the pause sign stands at another index in the word (`pause.at`) |
| order:sites | 3,137 | 3,137 / 0 / 0 | 20 | 259 | key order | options listed in another order |
| fault:ghunna_alif | 2,186 | 2,111 / 72 / 3 | Khalaf | 399 | text 1,071, hafs 1,035 | Khalaf's wāw/yāʾ after a fatḥ tanwīn written doubled (the old text was wrong) |
| text:order | 1,678 | 1,387 / 224 / 67 | 19 | 237 | text 1,515, diff 96 | the same glyphs, marks in another code-point order; some farsh colouring ranges |
| at:shared | 1,332 | 13 / 1,319 / 0 | 6 | 179 | mark 448, placed 443, bar 441 | under some choices a letter two rules write is highlighted under the other rule (mark ↔ bar) |
| site:muttasil | 1,031 | 879 / 132 / 20 | 20 | 86 | row+ 575, row− 254, bar 152 | muttaṣil rows added or gone, with their bars |
| site:ha_jam_yaqub | 885 | 734 / 146 / 5 | 6 | 81 | row− 559, key− 317 | a row and option gone after the ṣilah of the mīm |
| site:munfasil | 790 | 567 / 223 / 0 | 20 | 66 | row+ 349, bar 219, mark 142 | munfaṣil rows, bars and highlights added (seam, farsh text) |
| fault:dabt | 465 | 461 / 4 / 0 | 19 | 29 | text 266, diff 99, hafs 86 | the nūn/tanwīn ḍabṭ fits the next letter (the old text was wrong) |
| site:idgham_kabir_word | 295 | 250 / 40 / 5 | 6 | 29 | row− 171, key− 119 | a row and option gone after the ṣilah of the mīm |
| at:silah_letter | 183 | 183 / 0 / 0 | 9 | 11 | mark, placed, bar 61 each | the munfaṣil on a ṣilah letter highlighted instead of a bar |
| site:ha_jam_dropped | 145 | 123 / 0 / 22 | 20 | 262, 354, 468 | key+ 60, row+ 60 | a row and one-value option |
| site:badal | 127 | 100 / 26 / 1 | 20 | 9 | row− 114, bar 10 | badal rows gone where the old detector over-reached |
| site:hamz_waqf_zaid | 119 | 102 / 0 / 17 | 17 | 511, 527, 579 | key− 51, row− 51 | a one-value stop option and row gone |
| site:hamz_waqf_mid | 97 | 46 / 34 / 17 | 17 | 270, 308 | row− 55, key− 21 | the same |
| at:pause_sign | 86 | 84 / 2 / 0 | 12 | 28, 52, 137, 292, 295, 301, 318, 335, 494, 529 | mark 86 | a highlight on another letter |
| fault:farsh_madd | 80 | 76 / 0 / 4 | 10 | 38, 100, 209, 284, 380, 424, 449 | text 36, diff 36 | a farsh word's madd sign written |
| fault:cross_read | 74 | 52 / 22 / 0 | 5 | 55, 194, 461, 498, 513 | text 37, mark 37 | a madd sign gone |
| sakt_mafsul:sura_end | 50 | 41 / 1 / 8 | 20 | 596 | row− 21, key− 20 | no sakt option at 93:11:4 |
| fault:stop_madd | 48 | 48 / 0 / 0 | 9 | 313, 526, 597 | text 27, hafs 21 | no madd sign on the stop word |
| site:hamz_waqf_final | 45 | 30 / 0 / 15 | 15 | 258 | key− 15, row− 15 | a one-value stop option gone |
| site:ibdal_sakin | 40 | 38 / 0 / 2 | 10 | 164, 368, 439 | row+ 18, bar 18 | a row and bar added |
| order:same_key | 36 | 36 / 0 / 0 | 9 | 237, 245 | mark 36 | two munfaṣil rows of one word in the other order (the same highlights) |
| at:silah_vowel | 31 | 30 / 1 / 0 | Warsh | 29 | mark 31 | the letter before a ṣilah highlighted too |
| site:silah_mim | 16 | 16 / 0 / 0 | 4 | 274, 342, 343, 569 | row+ 8, bar 4, mark 4 | a ṣilah row on a farsh text |
| site:idgham_kabir | 10 | 9 / 0 / 1 | 4 | 40 | row+ 4, bar 4 | an idghām row |
| fault:farsh_silah | 8 | 8 / 0 / 0 | 2 | 274, 343 | text 4, hafs 4 | a mīm left undoubled |
| at:alike | 8 | 8 / 0 / 0 | 2 | 295 | mark, placed, bar, diff 2 each | a highlight instead of a bar |
| fault:farsh_munfasil | 4 | 4 / 0 / 0 | Ḥamzah's two | 539 | text 2, hafs 2 | a madd sign written |
| variant_data | 11 | 6 / 3 / 2 | Ibn Wardān, Ibn Jammāz | 464 | key−, row−, bar, text | 39:56:4 read bare (round 2: Ibn Wardān's page) |
| at:farsh_hafs_value | 6 | 0 / 6 / 0 | al-Dūrī | 229, 400, 492 | mark | under munfaṣil tawassuṭ, no highlight on the farsh word (round 2) |
| fault:naql_wasl | 3 | 0 / 3 / 0 | Warsh | 147, 215 | text 3 | under a choice, the hamzat al-waṣl's form |
| order:word | 2 | 2 / 0 / 0 | Warsh | 214, 219 | key order | two options of one word in the other order |

#### For stage 3

- **The constraint rows** are the page's from the whole reading's validity (`relations.check`). Today they come from
  `mushaf_data.constraints`, along with `allowed`/`at_stop` in `_at_stop` and `constraint_proof`, and `SUBCATS` in
  `as_base` and the catalogue.
- **39:56:4 and 43:58:2:** the typing still waits on Eisa. Until then the model reads them bare (`variant_data`).
- **Rebuilding part of a model build:** a bundle whose input hash changed is rebuilt from the pages asked only. So
  `--pages` on a stale bundle drops its other pages: rebuild whole bundles.
- **Build time:** with the memo the model build is about 36 min with 8 workers (the old engine's: 11 min with 7), and
  any change to `mushaf_model/*.py` rebuilds every bundle. What remains is the rule passes themselves (`Seg.but`,
  `write()` inside the finders). The prove step (`render.pack prove`) and `vectors` have not been run against the model
  build.
- **Re-checking:** after any engine change, `tools/pack_diff.py` with both builds rebuilt, about 27 min with 8
  workers.
- **The parity's `munfasil:hamzatayn_kal` reason** still holds on the wide condition (a hamzatayn_kal hit on the
  word or the next); only the facade's hide was narrowed to the site the rule touched.

#### The audit (2026-12-10, on the final code with the memo)

One run, every step exit 0:

- `tools/test.py`: 1,055 OK (77 modules). `checks.api --quick`: 3,474 / 3,481, open 0. `pipeline.usul_freeze`: 23
  paths, none changed.
- `tools/model_parity.py --engine model`: the full run and the parts tags, passage, sites, statements, relations,
  records and choices, each 0 differ. The default read is 1,548,573 compared, 13 skipped. Records 164,281 and choices
  77,918 under a reason: the counts per reason are stage 0's, line for line (only two reasons' wording changed).
- `tools/facade_parity.py`: 0 differ, 368,807 under a reason. That is stage 1's 364,691 plus the 4,116 of the new
  farsh kind (3,126 choices).
- A fresh model build of all 1,520 bundles, 0 errors. Every bundle is byte-identical to the build made before the
  memo apart from the input-hash string, and the facts and catalogues are identical as written. So the memo changed
  no output on any page of any rāwī.
- `tools/pack_diff.py`, the old build against the fresh one: 112,854 differences, all under a reason (108,728 named
  directly, 4,126 carried), 37 reasons, no page missing. The table above holds this run's counts.

### Stage 3: whole-reading validity in the packs, 2026-12-10

The model build now takes every validity row from the relation (`data/relations/`). The catalogue it writes also
carries the rows of the whole reading. The web judges a choice by those rows when the catalogue has them, and by
`binds` as before when it does not. Page packs are unchanged. The schema stays 5. The old engine's build path and
its output do not change. The survey this follows, with its probes and counts, is in `build/stage3/SURVEY.md`.

#### What changed

- **`data/relations/`**: the five `tied` rows from `mushaf_data.cases.SUBCATS` carry `as_base: true`.
  `Relations.as_base(rawi)` reads them. These are the pairs a page's `as_base` lists; the other `tied` rows
  (`imala_ras_ay`, `imala_ras_ay_ha`, …) carry no flag. `mushaf_model/relations_build.py` writes the field and reports any pair left without a row.
- **`render/validity.py`** (new) holds everything the model build needs for validity:
  - `page_rows`: a page's `as_base` and constraint rows.
  - `catalogue_constraints`: the catalogue's `constraints` part.
  - `reading`: the catalogue's new `relations` field.
  - `judge` and `vectors`: the validity vectors.

  `render/engine.py` hashes `render/validity.py` into a model build's input hash.
- **The page rows** (`page_rows`):
  - An implication over choice keys binds on the page where every key it names is there. A key also counts as its
    `as_base` category where the page lacks the category. This is span scope, the old rule.
  - The stop row (`khallad_sakt_al_waqf`) is written on the page's own keys and `waqf`. Each tuple is a combination
    of its keys' wujūh and a stop label. A tuple is written when the row, judged in span scope with that label's
    derivations, allows it; the derivations come from the facade's `choices_of(...).forms`. The row is written only
    where some label's derivations have the hamzah it names.
- **`render/pack.py`**: `PageReader` takes `as_base` and the rows from `validity.page_rows` in a model build, and from
  `_old_rows` otherwise. `_old_rows` is the old code moved into a method, unchanged.
- **The catalogue** (model build):
  - `as_base` comes from the relation.
  - The `constraints` part comes from the relation. A stop row's `cats` name the derivation's field
    (`sakt_al`, `waqf.takhfif`). `warsh_badal_dhawat_ya`'s `cond` is the keys that carry it (`not_keys`,
    `cond_places`) instead of the prose. `not_evaluated` lists the relation's rows the client is not given:
    `khalaf_sakt_mafsul_waqf` (not enforced) and the budur 65 equality.
  - New field `relations`: `{scope: "reading", rule, rows}`. The rows are the rāwī's enforced implications over
    choice keys: Warsh 16, everyone else 0. Khallād's stop row stays with its pages.
  - `reading` raises ValueError when a row names a key whose wujūh differ by page, because such a key has no single
    default for the whole reading. No such key exists today.
- **`render.pack` commands**:
  - `constraint_proof` (`prove`) on a model build compares `violated` with the relation's implications in span scope
    (`_relation_proof`). The stop label's derivations come from the facade. It takes `pages=`.
  - New: `render.pack --engine model --out DIR validity` writes `DIR/vectors/validity.json`. For each rāwī with an
    enforced implication, it covers every selection of the offered keys the rows name. For a rāwī with a stop row it
    also covers every stop label, with "unset" first. Each selection is judged by the relation alone (`judge`). The
    file also holds the refusing rows of every 31st selection, and 2,000 random partial choices that leave each key
    unset half the time.
- **Web**:
  - `publish.ts slimCatalogue` passes `relations` through, with cites reduced.
  - `options.ts` gets three new functions:
    - `readingChoice`: `wholeChoice`, then every uṣūl key the choice leaves unset at the catalogue's first wajh.
    - `readingConflicts`: the implication loop of `Relations.check(scope="reading")`. A position reads its key and each
      `also` key present. A position that reads nothing leaves the row unbound. Otherwise the row refuses at the first
      tuple, in product order, that `allowed` lacks.
    - `globalConflicts`: with `relations`, the rows plus the `binds` that carry `at_stop`. Without, every `binds` as
      before (`bindsConflicts`, the old loop unchanged).
  - `GlobalConflict.binding` is now optional. A whole-reading conflict's `pages` are the pages its `binds` name, if
    any.
  - `globalFixes` works unchanged on both kinds of conflict.
- **`tools/pack_diff.py`**: a catalogue difference in the constraint part or the `relations` field is named
  `stage3:relation` when the new catalogue's part is exactly what `render/validity.py` writes from the relation now,
  and an entry's `binds` are the old catalogue's. Anything else stays unpredicted.

**Unset keys** keep today's behaviour: an unset key reads at its default, and a refused choice is offered fixes. This
is reversible and was decided by the orchestrating session; Eisa is asked separately.

**The facade stays at span scope.** `choices.Choices.resolve` judges one read in span scope, and the pack build reads
its tables through it. A whole reading is a verdict over the catalogue, not over one read. Suppose the facade judged
a read in reading scope, with the keys off the page at their defaults. Then `fill` would lose every `var` entry that
no assignment of the page's own keys makes valid: 1,383 of the 5,012 entries on a key a row names, on 394 Warsh
pages. All `lin_hamz` ṭūl items would go, because the badal of 10:51:7 and 10:91:1 defaults to qaṣr
(`build/stage3/p6_trap.txt`).

#### What the whole reading changes

The survey (`build/stage3/SURVEY.md`; probes in `build/stage3/probe/`) compared the web's check before stage 3, which
used `binds` alone, with `Relations.check(scope="reading")` on the whole selection:

| rāwī | selections | refused before | refused by the whole reading | differ |
|---|---|---|---|---|
| Warsh (every selection of the 13 offered keys the rows name) | 93,312 | 91,615 | 91,627 | 12, all `warsh_alan_lin_10_91_1` |
| Khallād (sakt_al × the stop label, unset or each of the catalogue's 11) | 24 | 1 | 1 | 0 (the pages refusing are the same) |
| the other eighteen | no enforced implication | | | 0 |

- **The 12 selections.** `warsh_alan_lin_10_91_1` (`badal@10:91:1` × `lin_hamz`; cite as the data gives it: dabba
  201-202) binds on no page: page 219 has no `lin_hamz`. So `binds` never refused it, and the site allowed līn ṭūl
  with 10:91:1's badal at qaṣr or tawassuṭ. The whole reading refuses these 12, as the data stands (the row is
  enforced).
- **This waits on Eisa.** Whether the badal's taḥrīr with the līn binds the lām of آلآن: dabba 201-202 give the
  general rule and name no آلآن; dabba 177-183 treat آلآن against the other badal only (decisions.md, Reading
  rulings, 2026-12-10). Until he rules the rows stand as the data has them.
- **The page tables need nothing.** No combination a page refuses has a valid whole reading (0 of 10,974 on 601 Warsh
  pages). No `var` entry is beyond every valid whole reading (0 of 5,012). 115 combinations on 46 pages are allowed by
  the page alone and by no whole reading, and the global check already refused them before.
- **The stop row.** It reads a stop word on exactly its 16 binding pages. (The survey counted 26 Khallād selections over the 12 labels the facade gives on any page; `ibdal` is on no page with more than one form, so the catalogue does not offer it and the vectors take the 11 it offers.) The whole reading and `binds` agree on every
  label.

#### Proofs

- **The old engine's build is unchanged.** At HEAD, before any edit, a sample was built with the old engine and
  built again after the change (`build/stage2/sample_build.py`). The sample is 20 ruwāt × p001-008, p297-304 and
  p593-600: 60 bundles with their facts and catalogues, vectors for three ruwāt, and `render.page` views of pages 1,
  3, 297 and 596. All 224 files compare equal, the catalogues among them byte-identical. Only the 60 bundles differ,
  and only in the input-hash string; index.json is equal as parsed JSON after the same replacement
  (`build/stage3/old_sample_cmp.txt`).
- **The model's packs are unchanged.** A model sample was built:
  - Warsh p001-020, p214 and p219. That includes every Warsh page with a constraint among p001-020, and p8, 10, 11
    and 14, where `imala_alif_tanith` stands for `imala_ya`.
  - Khallād's 16 stop-binding pages.
  - Khalaf p189 and Hishām p258, which are waqf pages.

  All 40 page packs are byte-identical to `build/stage2/audit/pack_model` (`build/stage3/model_sample_cmp.txt`).
- **The model catalogues** were remade over the stage-2 model packs (`render.pack --engine model --out
  build/stage3/pack_model catalogue`). Compared with the old build's, every difference is `stage3:relation`. Keys and
  `tied` are equal.
- **The web.** `web/test/reading.test.ts` was run with `MODEL_PACK=build/stage3/pack_model` against all the vectors.
  `globalConflicts` equals the whole reading on all 93,312 Warsh selections and 2,000 partial choices, and on
  Khallād's 24 and 2,000. The refusing rows are equal on the 3,011 + 1 sampled selections and every partial choice.
  On the real rows, each broken input fails:
  - the check over `binds` alone (12 of 93,312 differ);
  - unset keys skipped (partial choices differ);
  - `warsh_alan_lin_10_91_1` dropped;
  - a tuple of `warsh_badal_lin` removed.

  The small catalogues of the same file each catch their own broken input. The field-less catalogue keeps the
  `binds` path, and `global.test.ts` still proves it equal to "refused on some built page" on build/pack.
- **`tests/test_pack_relations.py`**:
  - **Page rows.** On Warsh p2, p8 and p214 and Khallād p32, read by the model's facade, `page_rows` equals the old
    rows (`_old_rows`) row for row. Broken inputs: a row dropped, a tuple removed, the `as_base` pair dropped (p8),
    and a stop-row tuple removed (p32).
  - **Span proof.** `_relation_proof` on the same pages finds 0 mismatches. Broken inputs: a row dropped from the
    pack, a tuple cut, and a stop-row tuple added.
  - **`as_base`.** It equals `SUBCATS`'s pairs; a pair dropped is caught.
  - **The `relations` field.** Warsh has 16 rows. A key with wujūh that vary by page is refused.
  - **The 12.** `judge` refuses only by `warsh_alan_lin_10_91_1`, and the same selection passes in span scope.
- **`tests/test_pack_diff.py`**: `test_stage3_relation` names the model catalogue's restatement, and a `relations`
  field tampered with stays unpredicted.

#### Commands

```
python3 -m mushaf_model.relations_build --check                         # data/relations as generated
python3 -m unittest tests.test_pack_relations tests.test_model_relations tests.test_pack_diff tests.test_pack
python3 -m render.pack --engine model --out DIR build --jobs 7          # full model build (about 36 min)
python3 -m render.pack --engine model --out DIR validity                # vectors/validity.json (about 30 s)
python3 -m render.pack --engine model --out DIR prove --jobs 7          # constraint proof against the relation
python3 tools/pack_diff.py --new DIR                                    # every difference named; catalogue: stage3:relation
(cd web && MODEL_PACK=DIR npm test && npm run typecheck)
```

#### For stage 4

(Done in stage 4: the switch, the panel's text, the checks; "Stage 4: the switch", below.)

- When the site switches to the model's packs, the web's check becomes the whole reading. The 12 Warsh selections
  above are then refused. An app built before stage 3 keeps reading `binds` and allows them.
- The slim catalogue still publishes `exception: true` on `warsh_badal_dhawat_ya`. The options panel then says the
  data notes an exception not checked, but in the model build the relation carries that `cond` by keys. The text
  belongs to stage 4's look at the panel.
- `validity.json` covers the rāwī-wide and place keys the rows name. A new row kind (ordered values, sources) needs
  its port in `readingConflicts` and its own vectors. Kubrā's sources would come as a new row kind in `relations`
  (§9; the survey's option C).

#### The audit (2026-12-10, seven cores)

One run on the final code; every step exit 0 unless said:

- `tools/test.py`: 1,065 OK (78 modules). `checks.api --quick`: 3,474 / 3,481, open 0. `pipeline.usul_freeze`: none
  changed. `relations_build --check`: as generated.
- `tools/model_parity.py --engine model`: the full run 0 differ (default 1,548,573 compared, 13 skipped); the
  relations part 0 differ. `tools/facade_parity.py --quick`: 0 differ.
- The old engine's build of p001-008 for all 20 ruwāt: the 20 bundles identical to `build/stage2/pack_old` apart from
  the input-hash string.
- A fresh model build of all 1,520 bundles (1,944 s with 7 jobs), 0 errors: every bundle byte-identical to stage 2's
  apart from the input-hash string. The catalogues differ from stage 2's only in `relations` (all 20) and in the
  `constraints` part (Warsh, Khallād, Khalaf, Hishām).
- `render.pack validity`: Warsh 93,312 selections, 91,627 refused; Khallād 24, 1 refused.
- `render.pack prove` on the model build: 35,079 random choices, 2,703 refused (all Warsh's), 0 failures, 0
  constraint mismatches.
- `tools/pack_diff.py`: 112,880 differences, 0 not named: stage 2's 112,854 and 26 in the catalogues. The run named
  24 of the 26 `stage3:relation` and two restated entries (`warsh_badal_dhawat_ya`, `khallad_sakt_al_waqf`) by a
  page reason of their keys, because the fallback was tried first. The stage-3 condition is now tested first
  (`test_stage3_relation` has the case); the catalogue comparison re-run for those ruwāt names all 26
  `stage3:relation`. The full diff was not run again after that three-line change.
- `web`: `MODEL_PACK=<the fresh build> npm test`: 126 pass, none skipped; `npm run typecheck` clean.

### Stage 4: the switch, 2026-12-10

Eisa, 2026-12-10: "The checks moved over, KFGQPC re-baselined, push and deploy; acceptance: `docs/checks.md` passes".
The engine everything reads is now the model's facade (`mushaf_model.api.Mushaf`). The old engine (`mushaf_data.api`)
stays, frozen, selectable by name until stage 5. Nothing frozen was edited (`pipeline.usul_freeze`: none changed).
The writer's outputs are under `build/stage4/`; the commit, the tag, the push and the deploy are the orchestrator's.

#### Part 1: the three newly open words

The orchestrator's measurement before the switch: `checks.api` on the model, all 8 ruwāt × 114 sūrahs, 618,661 agree /
729 differ / open 3; the old engine 618,664 / 726 / 0. The three open words are a sūrah's last word read the way
`checks.api` reads a sūrah: whole, `stop=False`, so the passage runs on into the next sūrah's first word.

| word | rāwī | `stop=False` before | default stop; on the page | verdict |
|---|---|---|---|---|
| 20:135:11 | al-Dūrī ʿan Abī ʿAmr, al-Sūsī | no imālah (`imala_wasl_sakin`) | `imala_ras_ay`, as the old engine and KFGQPC; page 321 ends with it (stop) | (a) a fault of the model in that mode |
| 47:38:29 | Warsh | the ṣilah of the mīm without its madd (`silah_mim_hamza`) | sukūn, as the old engine; page 510 ends with it (stop) | (a) then (b) |

- **20:135:11.** The imālah stratum read the next sūrah's hamzat al-waṣl as joined: `imala._case` took `wasl` from
  `not ctx.stop`, not from `Ctx.joined`, so the alif dropped before 21:1's sākin (wafi 155: it drops only in waṣl; at
  the end of the word, each reader's own way). Nothing joins over a sūrah's end (decisions.md, «no connection», Eisa
  2026-12-10; `rules.Ctx.sura_end`). The old engine had the same fault and lost it in the uṣūl pass
  (`imala_wasl_sakin_across_sura_end`, thaw of 2026-12-07); the model, ported before, had kept it. Fixed: both places in
  `imala.py` read `Ctx.joined`. Both ruwāt now agree with KFGQPC, which prints their imālah there. Warsh's 20:135:11
  stays explained (`kfgqpc_sura_wasl`: KFGQPC prints his waṣl into 21:1).
- **47:38:29.** `find_silah_mim` keyed the site `silah_mim_hamza` from the next sūrah's hamzah, while `find_munfasil`
  rightly reads no hamzah over a sūrah's end, so Warsh got the ṣilah without its madd: a form no wajh reads. His ṣilah
  comes only before a hamzat al-qaṭʿ and only in waṣl, the mīm sākin at a stop (wafi 52); between two sūrahs he has
  waṣl or the sakt, the sakt preferred (wafi 46-47). Fixed: on a sūrah's last word the next sūrah's hamzah is not read,
  so the site is `silah_mim` (the ṣilah before a mutaḥarrik stays, as decided 2026-12-02: «No joining rule crosses two
  sūrahs»), and Warsh, whose `silah_mim` is sukūn, reads the mīm sākin. Al-Bazzī keeps his ṣilah. What remains is (b):
  KFGQPC's Warsh prints the waṣl into 48:1 (the ṣilah with its madd), as at the group's other words; 47:38:29 joins
  `kfgqpc_sura_wasl` in `data/kfgqpc_explained.yaml` (cite wafi 46, 47, 52).
- **The test.** `tests/test_model_api.SuraEndUnjoined`: on the model, both words read with `stop=False` as at their
  stop, Warsh without `silah_mim_hamza`, al-Bazzī with `silah_mim` and his ṣilah. It fails without the fix (run with
  the two files put back: 1 failure). Broken input: `Ctx.sura_end` never true brings back `imala_wasl_sakin` and
  Warsh's `silah_mim_hamza`.
- **Nothing else moved.** `tools/model_parity.py --engine model` (`build/stage4/model_parity.txt`) prints the same
  lines as stage 3's audit (`build/stage3/audit/full_model.txt`) once the times are dropped and the lines sorted: only
  the order of some example lines in the oracle part differs. Default read: 1,548,573 compared, 0 differ, 13 skipped.
  `tools/facade_parity.py --quick` (`build/stage4/facade_quick.txt`): 0 differ, the same lines as stage 3's. The pack
  diff (part 3) covers every page.
- The choice is recorded as the session's for Eisa's review (decisions.md, Reading rulings, 2026-12-10).

#### Part 2: the checks on the model

**One place picks the engine:** `render/engine.py` (kept where it was; checks and tools import it). `name()` reads
`MUSHAF_ENGINE`, default `model`; `use(n)` sets it for the process and the workers it forks; `add_argument(ap)` gives a
command `--engine model|old`; `of(m)` names the engine of an object (None for a subclass, such as a test's patched
engine). `render.pack`, `render.page` and `checks.api` take `--engine`.

**Moved to the default engine** (public calls only):

- `checks.api`: `_init` makes `engine.Mushaf()`. `_occs_once` patches `_occs` only where the engine has it (the old
  one); on the model it only reads the default reading once. `check_rows`' cache key names the engine (`engine.of`),
  and a subclass is still never cached. `mushaf_data.cache` now hashes `mushaf_model/` too, so a change to the model's
  code is a miss. The last line of the output names the engine.
- `checks.usul_debt` (reads `checks.api.check_rows` and `_init`: it follows).
- `tools/check.py`: the readings of both trees (`_init`; the key names the engine; the engine is set in the
  environment before the trees are read, so a base whose factory defaults to the old engine reads the same one).
  `mushaf_model/` counts as an engine file (all 114 read).
- `tools/editor.py` (`kfgqpc`: its cache key names the engine), `tools/golden.py`, `tools/thaw_diff.py`,
  `pipeline.farsh_text_sheet`.
- `pipeline.usul_guard` guard 1 (the snapshot): its trees now hold `mushaf_model/` and `render/` too; the snapshot key
  names the engine; `mushaf_model/` is watched for causes.

**Pinned to the old engine**, each by name in its docstring, for stage 5:

| check | what it reaches into | why the facade does not answer it |
|---|---|---|
| `checks.usul_listed` | `StopAt._context`; mushaf_data/usul.py's detectors (`engine_tables`) | a stop inside an āyah: `span.parse_ref` takes āyāt, not words |
| `checks.mudgham` | `_context`, `_occs`, `_wujuh` | every detected occurrence with all its wujūh, not a reading |
| `pipeline.usul_guard` guard 3, `pipeline.gate._UsulOnly` | `NoFarsh` overriding `_base_texts`, `_farsh`, `_groups` | a reading with no farsh is no public call |
| `checks.futuh.fill` | the kubrā edition, `tied` | the model reads the sughrā only |

No call was added to the facade.

**Tests.** The tests that test the old engine import `mushaf_data.api` by name and stay on it. New:
`tests/test_engine_switch.py`: the factory's default and `use` (a bad name refused); `of`; the cache keeps the two
engines' rows apart (broken input: a key without the engine serves the old rows to the model); `checks.api.check` on
the model catches the planted vowel error of `tests.test_api` (sūrah 1 for speed) and `_occs_once` patches only what
the engine has. `tests/test_check.py`: `mushaf_model/` is an engine file. `tests/test_pack.py`'s `Packs` builds
from the old engine and compares with `mushaf_data.constraints`: it now sets `MUSHAF_ENGINE=old` while it runs (it
failed under the new default, the model's rows asked of the old engine's object).

**Runs on the model** (`build/stage4/`):

| run | line printed | file |
|---|---|---|
| `checks.api --surah $(seq 1 114)` (model, 8 ruwāt) | `total: 618663/619390 agree (99.9%), 0 unknown, 28 unaligned`; `of the 727 that differ: explained 727 …, open 0`; guard 4: 2; tanwīn 414 tested, 8 differ (9 min with 7 jobs) | `api_model.txt` |
| the same, `--engine old` | `total: 618664/619390 agree`; `of the 726 that differ: explained 726 …, open 0`: the recorded baseline | `api_old.txt` |
| sūrahs 1-17 of the model's run | 300,064 / 300,340 agree, as recorded for the old engine | `api_model.txt` |
| `checks.usul_debt` | `differ: 727; explained: 727`; uṣūl-only open 0, unread 0, a letter differs with no farsh place 0 | `usul_debt.txt`, `usul_debt.md` |
| `checks.usul_listed` (old engine, pinned) | `all`: 322 open pairs in 32 entries, as recorded (exit 1, the standing list) | `usul_listed.txt`, `usul_listed.md` |
| `checks.counts` | `114 sūrahs, 276 differing places, 0 problems` | `counts.txt` |
| `pipeline.usul_freeze` | `frozen files as at HEAD: 23 paths, none changed` | `freeze.txt` |
| `mushaf_model.relations_build --check` | `data/relations: as generated` | `relbuild.txt` |

Against the old engine the model agrees on one word fewer: 47:38:29, Warsh (part 1, now explained). The two other
words open before the fix (20:135:11, al-Dūrī and al-Sūsī) now agree. The orchestrator's comparison of the rows
before the fix found 14 more rows whose status is the same and whose text differs (a pause sign kept, a mark's code
point: the kinds stage 1 calls `text:boundary` and `text:order`; not re-checked row by row here).

#### Part 3: the packs

`python3 -m render.pack build --jobs 7`, with no `--engine`, built build/pack from the model (`build.json`: engine
`model`, 1,520 bundles, 0 errors, 1,915 s wall, 13,311 worker seconds; packs 202,820,939 B raw / 22,486,401 B gzip).
build/stage2/pack_old, the old engine's full build, stays as it was: the pack diff's other side.

- **The same as stage 3's audited model build.** Every bundle (1,520), facts file (1,520) and catalogue (20) of
  build/pack equals build/stage3/audit/pack_model byte for byte once the input-hash string is put back, so part 1's
  fix changed nothing on any page of any rāwī; a tampered copy is caught (`build/stage4/same_as_stage3.py`,
  `same_as_stage3.txt`). `vectors/validity.json` is byte-identical to stage 3's.
- `render.pack validity`: Warsh 93,312 selections, 91,627 refused; Khallād 24, 1 refused (`validity.txt`).
- `render.pack vectors`: 20 ruwāt written (`vectors.txt`).
- `render.pack prove --jobs 7`: 35,079 cases, 2,703 refused (all Warsh's), 0 failures, 0 constraint mismatches, 0
  unbuilt; 386 s (`prove.txt`).
- `tools/pack_diff.py --old build/stage2/pack_old --new build/pack --out build/stage4/diff`: `112880 differences:
  112880 under a reason, 0 not`, no page missing, `0 not named` (1,390 s; `pack_diff.txt`). The count is stage 3's
  112,880, and every reason's count is stage 3's but three: two restated catalogue entries (Khallād's under
  `site:idgham_ghunna`, Warsh's under `at:shared`, 1 each) are now named `stage3:relation` (24 → 26), as stage 3's
  audit expected after its three-line change to the order the reasons are tried. Nothing moved because the bundles
  are stage 3's (above); the diff's own code is unchanged since that change.
- **The exported views** (what the web tests and the corpus checks read; the site does not publish them):
  build/page re-exported from the model, 8,412 views with their shape dumps, 0 errors, 361 s wall in 7 processes
  (`build/stage4/page_export/`: `run.sh`, the 38 single views in `extra_cmds.txt`, one summary a process). The old
  engine's export of 2026-12-07 is in build/stage2/page_old. Why: `labels.test.ts` lays the exported views out with
  the published catalogue's labels, now the model's, and 4 bars of the old views (`hamz_waqf_mid:tahqiq`, as at
  16:34:10 on Ḥafṣ's p270) have no label there: the model's views have no such rule. The census: 70 views carry a
  `mark_off_page` note, where the old export had 2. 68 are Khalaf ʿan Ḥamzah's idghām bilā ghunnah of a page's last
  word into the next page's first word (the model's rule also marks the letter merged into, and the next page's view
  draws that part); 2 are al-Sūsī's 24:36:14, as before. `build/stage4/views_diff.py` compares the two exports
  (`views_diff.txt`), but the old one predates the uṣūl pass and the changes since, so the engines' comparison is the
  pack diff above.
- **`web/test/pack.test.ts`** read every file in `build/pack/vectors/` as a rāwī's vectors. Stage 3 wrote
  `validity.json` only into the model's build, which that test did not read; now build/pack is that build, and the
  test stopped at it (`vec.cases is not iterable`). It skips `validity.json`; its count of 20 ruwāt still catches a
  missing rāwī.
- **`web/test/layout.test.ts`** asserted that every differing rule colours a glyph. On the model's views 10 words
  have two differing rules on the same letters, and a letter takes the last mark's colour (`layout.ts`): al-Dūrī's
  and al-Sūsī's munfaṣil under the isqāṭ of the first hamzah (2:31:12, 17:102:6, 34:40:7, 38:15:3) and Warsh's naql
  under the hamzatayn (2:140:14, 58:13:1). The old engine's views had none (`build/stage4/mark_overlap_differs.txt`);
  the pack diff names them (`site:munfasil` and `site:muttasil`; Warsh's `at:shared`). The drawing is unchanged. The
  test now lets a rule lie under a later differing rule's colour over all its letters, names each such rule in its
  output, and still fails on a differing rule left in ink (`undrawn`; broken input: a drawn rule's glyphs stripped of
  it). How to show both is a question for Eisa (docs/render.md §8, "Two differing rules on one letter").
- **web** (after `npm run assets`, which copies build/pack to `web/public`), with no `MODEL_PACK`: `npm test` 133
  tests, 133 pass, 0 skipped (`build/stage4/npm_test.txt`): `reading.test.ts` checks build/pack's validity vectors
  (Warsh 93,312 selections, 91,627 refused; binds alone differ on 12); `pack.test.ts` 20 ruwāt, 1,280 cases;
  `labels.test.ts` 8,412 views, 16,637 rule bars, all labelled. `npm run typecheck` clean (`typecheck.txt`).

#### The options panel's exception text (part 3)

`web/src/demo.ts` said "the data notes an exception not checked here" for every constraint with `exception: true`.
In a catalogue with `relations` (the model's) the relation's row carries the condition by keys (`not_keys`,
`cond_places`), on the page and on the whole reading, so the refusal already leaves the excepted places out.
`options.ts exceptionNote(cat, constraint)` now says "the data's exceptions to this rule are taken into account" for
such a catalogue and keeps the old text for one without (`web/test/options.test.ts`: both kinds, no flag, and the real
Warsh catalogue; the old unconditional text fails the `relations` case).

#### Commands

```
N="nice -n 19 taskset -c 0-6"
$N python3 tools/model_parity.py --engine model --jobs 7          # part 1: as stage 3's, sorted (about 20 min)
$N python3 tools/facade_parity.py --quick --jobs 7                 # part 1: 0 differ (about 4 min)
$N python3 -m checks.api --surah $(seq 1 114) --jobs 7             # the model (9 min): `total: …`, `of the N …`
$N python3 -m checks.api --engine old --surah $(seq 1 114) --jobs 7   # the old engine's baseline
$N python3 -m checks.usul_debt --jobs 7; $N python3 -m checks.usul_listed --jobs 7; python3 -m checks.counts
python3 -m pipeline.usul_freeze; python3 -m mushaf_model.relations_build --check
$N python3 -m render.pack build --jobs 7                           # build/pack from the model (32 min)
python3 -m render.pack validity; python3 -m render.pack vectors; $N python3 -m render.pack prove --jobs 7
python3 build/stage4/same_as_stage3.py                             # build/pack against stage 3's model build
$N python3 tools/pack_diff.py --old build/stage2/pack_old --new build/pack --out build/stage4/diff --jobs 7
build/stage4/page_export/run.sh                                    # build/page (views, shape) from the model
(cd web && npm run assets && npm test && npm run typecheck)        # no MODEL_PACK: build/pack is the model's
```

#### Final runs

`python3 tools/test.py -j 7` on the final code: 1,074 tests, 79 modules, all OK, none skipped, 214 s
(`build/stage4/tests_final.txt`); `checks.api --quick` (model): 3,474 / 3,481 agree, 7 explained, open 0
(`api_quick.txt`, from the result cache).

#### After the switch: Qālūn's ṣilah tie (2026-12-10)

Eisa's ruling of 2026-12-09 (docs/decisions.md, «Qālūn's ṣilah of the mīm is one choice»; wafi 51: his two wujūh,
ṣilah and sukūn, in every mīm al-jamʿ before a mutaḥarrik, hamzah or not), on the model alone. `data/ties.yaml` (new,
not frozen) holds the row `qalun_silah_mim`: for `qalun`, `silah_mim_hamza` follows `silah_mim`, cite wafi 51.
`mushaf_model.relations_build` makes it the equality row `tie:qalun_silah_mim` (`when: same_values`), only where every
rāwī it names has both keys with the same wujūh in the same order: Qālūn's are [sukun, silah] under both, so his
default (sukūn) did not change. Warsh (sukūn / ṣilah, wafi 52) keeps two one-wajh keys. `data/constraints.yaml` and
the old engine are untouched; the parity tools name the old engine's missing tie `tie:model_only`
(`tools/model_parity.py` CHOICE_REASONS, its condition `_model_only_ties`). Tests: `tests/test_qalun_silah_tie.py`
(2:6 holds both keys for Qālūn; the row removed, a tie over unequal wujūh), web `global.test.ts` «Qālūn:
silah_mim_hamza is tied».

```
python3 -m mushaf_model.relations_build --check
N="nice -n 19 taskset -c 0-6"
$N python3 -m render.pack build --jobs 7          # every bundle rebuilt (the input hash changed)
python3 -m render.pack validity; python3 -m render.pack vectors; $N python3 -m render.pack prove --jobs 7
$N python3 tools/pack_diff.py --old build/stage2/pack_old --new build/pack --out build/tie/diff --jobs 7
python3 build/tie/against_live.py                  # build/pack against build/stage3/audit/pack_model (live)
```

Numbers (outputs in `build/tie/`): the build 1,520 bundles, 0 errors (2,086 s); `prove` 35,019 cases (35,079 before:
the tied key is no longer enumerated), 2,703 refused (Warsh's), 0 failures, 0 constraint mismatches; `validity` as
before (Warsh 93,312 selections, 91,627 refused). Against the live build (`against_live.txt`): Qālūn's alone, 75 of
his 76 bundles, their 75 facts files and his catalogue; in the bundles only `tied` and `var` (the tied key's words now
look up silah_mim's index) on 421 pages; no page's default view changed (Qālūn's view of page 3, re-exported, is
byte-identical, so the exported views were left). The catalogue: `silah_mim_hamza` gets `tied_to: [silah_mim]`,
`switchable: false`, `visible_on` [305, 597] (the two pages with the hamzah's key and no other mīm al-jamʿ: untied
there, the whole choice gives it silah_mim's wajh). A byte planted in a copy of a Warsh bundle is caught.
`tie:model_only`: pack_diff 18,759 (421 default view / 18,334 under a choice / 4 catalogue), 0 not named;
facade_parity `--quick` 114, 0 differ; model_parity `--engine model` part wujūh 96 (counted as a fault heading), 0
differ (its other parts 0 differ); `--part relations`: ties differ 0 for every rāwī (Qālūn: 6,843 enumerated, 1,740
draws, differ 0). `checks.api --rawi qalun`, all 114: 77,270 / 77,419 agree, the 149 that differ all explained, open
0 (his default reading is unchanged). Python tests 1,081 (80 modules), web `npm test` 134 pass, typecheck clean.

#### After the switch: the badal's wāw and yāʾ (2026-12-11)

Eisa's ruling of 2026-12-09 (docs/decisions.md, «Badal after a hamzah with a wāw or a yāʾ»; wafi 75-77), on the model
alone. `find_badal` (mushaf_model/rules.py) keeps its alif sites as they were and, on a word with none, asks
`_badal_waw_ya`: a wāw of madd after a hamzah with a ḍammah or a yāʾ of madd after one with a kasrah, the hamzah kept,
eased, made a letter (`second_changed`) or moved by naql (the article's, or into the word before: 20:48:3). Unlike the
alif's, a hamzah on a kashida counts (wafi 76's own examples are written on one). As the alif's: not before a sākin or
a doubled letter, not a madd letter ending its word before a hamzah (the munfaṣil's: 9:64:12, 12:16:1), not a letter
made of a hamzah. Exceptions (wafi 76-77): a hamzah kept after a sākin ṣaḥīḥ in its word gives no site (`_after_sahih`;
7:18:4, 37:24:3 and the listed row's four words; the article's lām is not of the word); إسرائيل's yāʾ is a site whose
listed statement gives Warsh qaṣr alone (`badal@<slot>`, one value: no choice); يؤاخذ has no site (Warsh's wāw is the
hamzah); the madd after hamzat al-waṣl is read joined (no site); the tanwīn's alif at the stop is the alif's. Left out,
a question: a letter a rule writes that is not in the word (the ṣilah, the yāʾ zāʾidah of 14:40:9). No new key, no
frozen file, the old engine untouched; the badal is not drawn, so no text changes. The parity tools name the old
engine's missing sites `badal:waw_ya` (tools/model_parity.py CHOICE_REASONS; its condition `_waw_ya_slots`: the
model's badal sites under the reading's choice less those with `_badal_waw_ya` planted out). facade_parity names by it
a choice of badal the model alone refuses where the old engine has no badal key in the span (`refusal_reason`: the new
sites bring Warsh's badal rows onto the span), and pack_diff compares a choice one pack refuses as the reader gets it
(§8, Var items). Tests: `tests/test_badal_waw_ya.py` (20:48:3's record; a word of each class; a word of each exception
without a site; the detection planted out; the reason's condition), `tests/test_pack_diff.py` `test_refused`.

```
PYTHONPATH=. python3 build/badal/survey.py warsh        # survey_warsh.txt / .tsv (before), .after.* (after)
PYTHONPATH=<checkout> python3 build/badal/dump_texts.py DIR --jobs 7; python3 build/badal/dump_texts.py --compare A B
python3 -m unittest tests.test_badal_waw_ya
N="nice -n 19 taskset -c 0-6"
$N python3 -m render.pack build --jobs 7; python3 -m render.pack validity; python3 -m render.pack vectors
$N python3 -m render.pack prove --jobs 7
$N python3 tools/pack_diff.py --old build/stage2/pack_old --new build/pack --out build/badal/diff --jobs 7
python3 build/badal/against_live.py                  # build/pack against build/badal/pack_live (the tie's, live)
$N python3 tools/facade_parity.py --quick --jobs 7; $N python3 tools/model_parity.py --engine model --jobs 7
$N python3 -m checks.api --jobs 7 --surah $(seq 1 114) --rawi warsh
```

Numbers (outputs in `build/badal/`). The survey (Warsh, before): 1,925 words with a madd letter after a hamzah, 1,334
with a site, 589 without: 345 with a wāw or yāʾ and 244 alifs (not changed, a question for Eisa: 205 after a hamzah on
a kashida, 12 after ؤَ or with a dagger alif, 2 more with a dagger alif, 9 muttaṣil, Warsh's ibdāl forms of يؤاخذ).
After: 1,670, +336 (wāw kept 183, wāw by naql 30, yāʾ kept 103 with إسرائيل's 43, yāʾ by naql 20), none lost; left
without a site 9 (the six ṣaḥīḥ, 9:64:12, 12:16:1, 14:40:9). The text and stop form of every word of all twenty ruwāt
over the 114 sūrahs as at HEAD (`texts_compare.txt`: 0 differ; badal records added 273-336 per rāwī, none dropped or
changed; a planted letter is caught). The build 1,520 bundles, 0 errors (1,849 s); `prove` 35,017 cases, 2,795 refused
(2,703: Warsh's, where his rows now bind), 0 failures, 0 constraint mismatches; `validity` as before (Warsh 93,312
selections, 91,627 refused); `vectors` the same lines. Against the live build (`against_live.txt`): 1,496 of 1,520
bundles (75 of 76 per rāwī; Ibn Wardān and Ibn Jammāz 73), their facts files and the twenty catalogues; page fields
view 4,401, keys 1,786, var 734, constraints 19; no page's default text. The badal key is new on 21-25 pages per rāwī
(Warsh's three wujūh on 21); his rows over badal now bind on 19 of them (`constraints_pages.txt`: 9, 30, 53, 74, 115,
129, 147, 164, 222, 261, 272, 277, 296, 314, 379, 462, 489, 511, 567). Warsh's catalogue: badal on 547 pages (526
before), 43 keys `badal@<slot>` for إسرائيل (qaṣr, not switchable). `badal:waw_ya`: pack_diff 9,046 (6,940 default
view / 2,039 under a choice / 67 catalogue; 57 of them `refused`), 0 not named of 146,637 (the other direction 423, as
before); facade_parity `--quick` 2,912, 0 differ; model_parity `--engine model` 0 differ in each part (the new sites
are in its site list, not counted: the badal is not drawn). `checks.api --rawi warsh`, all 114: 77,233 / 77,420 agree,
the 187 that differ all explained, open 0 (per sūrah as stage 4's). Python tests 1,092 (81 modules), web `npm test`
134 pass, typecheck clean; `pipeline.usul_freeze` none changed; `relations_build --check` as generated. The page views
re-exported (build/page, 8,412). For Eisa: `build/badal/warsh_p314_20-48-3.png` (the print's line with 20:48:3 above
ours under qaṣr and under ṭūl).

#### For stage 5

- Retire the old engine and the freeze: the pinned checks above need their port (a stop inside an āyah, the
  occurrences with their wujūh, a reading with no farsh, the kubrā edition) or their retirement.
- `checks.api --quick` takes about 1½ min on the model (seconds on the old engine).
