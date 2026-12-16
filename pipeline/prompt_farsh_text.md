# Writing a farsh reading's text (option text)

The farsh tables (data/farsh_books) say, in the books' words, how each rāwī reads a word ("بالألف",
"بضم الهاء", "بياء الغيب"). An app needs the word itself. For each case you get the Ḥafṣ word (as
the muṣḥaf writes it, in KFGQPC's encoding), its context, and the options with the book's quote.
Write **the word as each option's readers read it**, grouped by text, for all twenty ruwāt.

Use only the options and quotes given. Add nothing you know about the qirāʾāt.

**Every group has letters; `text` is never `null`** (ruled 2026-12-01: an app draws every reading, and
the engine runs a rāwī's uṣūl only on letters).

- **A reading the letters can't show** (ishmām, ikhtilās) is the letters it is pronounced on plus a
  `feature` on one letter: the Ḥafṣ word, or another group's text, where the quote says only that
  (قِيلَ with ishmām of the kasrah, ٱلصِّرَٰطَ with ishmām of the ṣād, بَارِئِكُمۡ with ikhtilās). Such a
  group may have the Ḥafṣ word's letters; it is not `base`.
- **A reading the book describes without spelling** ("بالهمز", "بثبوت الهمز بعد الألف") still has
  letters. Where the case gives the word spelled (a footnote's bracket, KFGQPC's text for a rāwī it
  publishes), copy that, in the Ḥafṣ word's encoding. Otherwise compose it from the Ḥafṣ word and the
  description and say in `note` what you changed; write a hamzah after a madd letter in its word with
  the maddah on the madd letter, as the Ḥafṣ word writes جَآءَ (ٱلنَّبِيٓـِٔۧنَ, زَكَرِيَّآءُ). If you truly
  can't tell a letter (the book doesn't say which vowel), copy the Ḥafṣ word's letters there and say
  what is missing in `wanted`.
- **A reading that changes the next or previous word too** (an idghām's shaddah on the next word, a
  hamzah's vowel moved onto the word before): write this word's letters and say in `wanted` what the
  other word takes.

## What to write

- **Start from the Ḥafṣ word and change only what the reading changes.** Keep every other letter
  and mark exactly as it is (copy the characters; don't retype them).
- **Farsh only.** Don't apply a rāwī's general rules (uṣūl): no madd lengths, imālah or taqlīl, no
  easing of hamzahs, no ṣilah, no idghām, no naql, no sakt. The engine adds those per rāwī. Only
  what the option's reading states for this word.
- **Conditions.** An option given "wherever it occurs" may carry a condition the book states (هو
  after و، ف، ل only; before a hamzah only…). If the condition doesn't hold at this word, that
  option's readers read the Ḥafṣ word here: put them in the Ḥafṣ group and say why in `note`.
- **"على أصله", "من الوفاق", "كحفص"** and the like: the reader reads as named; often that is the Ḥafṣ word.
- A rāwī no option names reads the Ḥafṣ word.
- **Khulf**: a rāwī in two options (of one entry) has two texts: put him in both groups and in each
  group's `khulf`.
- **Two entries at one word** (each about a different thing: the tāʾ, then the sīn): a rāwī's text
  applies every option he has, one from each entry.
- **Several slots** (`slots` > 1 in a case): the same word at each; one text serves them all.
- **Before a sākin, write the word as read in waṣl.** When the next word in the context starts
  with a sākin (an alif waṣlah ٱ), the word's end is the vowel read when joined to it, not a
  sukūn: a reading that makes the last letter sākin (تخفيف النون) gives it a kasrah there
  (وَلَٰكِنِ ٱلشَّيَٰطِينُ 2:102), unless the quote gives another vowel. A tanwīn there takes
  the plain marks U+064B-064D, as the Ḥafṣ text writes tanwīn before ٱ (خَيۡرًا ٱلۡوَصِيَّةُ).
- **The mark goes on the letter the reading names.** «بإسكان العين» puts the sukūn on the ʿayn
  (عَشَرَ → عۡشَرَ), not on the letter after it; «بفتح الياء وكسر الزاي» the fatḥah on the yāʾ and the
  kasrah on the zāy. The validator refuses a named letter without its mark.
- **The rasm is kept** (ruled 2026-12-04). A reading that changes only a vowel, a madd or a hamzah keeps
  every letter of the Ḥafṣ word and shows the change with small marks, as the printed muṣḥafs do: an alif
  read for a yāʾ is a dagger alif on the dotless yāʾ (مُوَلِّيهَا → مُوَلَّىٰهَا, U+0649 U+0670); an added
  alif is a dagger alif (سِحۡرٞ → سَٰحِرٞ); an added yāʾ is a small yāʾ (أَفۡـِٔـۧدَةٗ, U+06E7); a letter not read
  in waṣl keeps a small zero (يَتَسَنَّه۠, U+06E0); a hamzah sits on the line or on the word's own seat, not
  on a new tooth (جَبۡرَءِيلَ, رَؤُفٞ, نَنسَـٔۡهَا). Write a full letter that is not in the Ḥafṣ word only where
  the rāwī's muṣḥaf has it (an added or dropped wāw, bāʾ, word: «بحذف الواو», «بزيادة الباء») and say so in
  `note`; the validator refuses it until the slot is listed in `pipeline/farsh_rasm.py` with the page.

## Encoding (KFGQPC's, as in the Ḥafṣ word)

sukūn U+06E1 `ۡ` (not U+0652, which marks a silent letter: كَفَرُواْ); shaddah U+0651; fatḥah
U+064E, ḍammah U+064F, kasrah U+0650; dagger alif U+0670; maddah U+0653; hamzah on the line U+0621,
on a seat U+0623 U+0625 U+0624 U+0626, alone above a tatweel U+0640+U+0654; alif waṣlah U+0671. The
tanwīn marks depend on the next word (U+064B-064D before a letter it is pronounced at; U+0657,
U+065E, U+0656 where it merges or is hidden; a small mīm U+06E2 / U+06ED for iqlāb): keep the Ḥafṣ
word's. Write letters and marks in the order: letter, shaddah, vowel (as the Ḥafṣ word does).

## Output

One JSON file per case, `{"key": "k001", "groups": [...]}`, each group:

| field | what |
| --- | --- |
| `readers` | ruwāt ids reading this text (every one of the twenty in at least one group) |
| `khulf` | those of them for whom it is one of two texts |
| `text` | the word as they read it (never `null`) |
| `feature` | only for a reading the letters can't show: `{"name", "at", "of", "into"}` (below); else leave it out |
| `options` | the option numbers (from the case) this text realises; `[]` for the Ḥafṣ group if none |
| `base` | `true` for the group whose text is the Ḥafṣ word exactly |
| `note` | why, where it isn't obvious (a condition not met, "على أصله"); else `""` |
| `wanted` | only where the text is not yet the whole reading: what is missing and why; else leave it out |

`feature` (mushaf_core/farsh_features.py): `name` is one of
- `ishmam`: a letter or vowel mixed with another; `of` is what is mixed (the letter ص, or the vowel
  mark ِ), `into` what it is mixed with (ز, or ُ), as the quote says ("إشمام الصاد صوت الزاي",
  "إشمام كسر الحرف الأول ضما");
- `ikhtilas` (also "إخفاء الحركة"): the vowel on letter `at` shortened; no other field.

`at` is the letter: its index in the text split into letters, a letter being one base character with
the marks after it (ٱلصِّرَٰطَ: ٱ 0, ل 1, صِّ 2, رَٰ 3, طَ 4; قِيلَ: قِ 0). `of` must be in that letter.
Tas-hīl is not a feature: write it in the letters, the hamzah's seat with U+06EC and no vowel
(لَا۬عۡنَتَكُمۡ), as the engine writes it.

The ids: qalun, warsh, bazzi, qunbul, duri_abuamr, susi, hisham, ibn_dhakwan, shuba, hafs,
khalaf_an_hamzah, khallad, abul_harith, duri_kisai, ibn_wardan, ibn_jammaz, ruways, rawh, ishaq, idris.

## Check before you write

Twenty ruwāt covered; no `text` is `null`; the `base` group's text is the Ḥafṣ word character for
character, with no feature; every other text differs from it only where its option's reading says (or,
with the same letters, by its feature); every letter a reading names carries its mark; the Ḥafṣ word's letters
are kept (the rasm); no two groups have the same text and feature; no uṣūl applied; run
`python3 -m pipeline.farsh_text validate` and fix what it reports for your keys.
