# The files under `data/`

The schema of every tracked file under `data/`: what each holds, what writes it, what reads it, and what its fields mean.
Qirāʾāt terms (uṣūl, farsh, wajh, rāwī, taḥrīr, khulf, aṣl …) are in [the glossary](glossary.md); the books are in
[sources.md](sources.md); the checks are in [checks.md](checks.md).

The engine is `engine/` (Rust); from Python it is `mushaf_model.api.Mushaf`. `mushaf_core/` is the shared base of the Python
tools (spine, paths, ruwāt, YAML, text, verse counts, farsh). The layout tools are in `render/`.

## Overview

| File | Holds | Written by | Read by |
|---|---|---|---|
| [`statements/*.yaml`](#statements) | what each rāwī reads: values per rule key and selector, the keys, case names, lemmas, place tags, word lists, letter tables | by hand, citing the page | the engine |
| [`relations/*.yaml`](#relations) | which wujūh may be read together | by hand, citing the page | `engine/src/relations.rs` |
| [`farsh_books/SSS.yaml`](#farsh_bookssssyaml) | the farsh per sūrah: places, options, readers | by hand or the farsh editor, citing the page | the engine, `checks/` |
| [`farsh_text/SSS.yaml`](#farsh_textsssyaml) | the word as each group of ruwāt reads it | the same | the engine, `checks/` |
| [`ledger/*/*.yaml`](#ledger) | every ruling read off the pages of al-Wāfī and al-Īḍāḥ | by hand; `state` and `reason` by the check | `checks/ledger.py` |
| [`tahrir/budur.yaml`, `tahrir/dabba.yaml`](#tahrirbuduryaml-and-tahrirdabbayaml) | taḥrīr statements from al-Budūr and al-Ḍabbāʿ (candidates, not enforced) | by hand | the engine attaches `budur.yaml`'s rows to results; nothing reads `dabba.yaml` |
| [`matn/shatibiyyah.yaml`, `matn/durrah.yaml`](#matn) | the text of the two poems, the one book text here | by hand | `render/shawahid_data.py`, `checks/matn.py` |
| [`shawahid/farsh.yaml`, `shawahid/usul.yaml`](#shawahid) | the verse that gives each farsh word and each uṣūl rule | by hand | `render/shawahid_data.py` |
| [`shawahid/pages.yaml`, `shawahid/pages_except.yaml`](#shawahid) | where al-Wāfī and al-Īḍāḥ print and comment each verse; the verses right though no cite fits | `checks.shawahid_pages index`; by hand | `checks/shawahid_pages.py` |
| [`labels.yaml`](#labelsyaml) | per rule table, its `what` and the Arabic and English label of each wajh | by hand | `engine/src/labels.rs`, `catalogue.rs` |
| [`counts.yaml`](#countsyaml) | ʿadd al-āy: where the seven verse counts differ | by hand | `engine/src/data.rs`, `engine/src/layout.rs`, `mushaf_core/counts.py`, `checks/counts.py` |
| [`spine/slots.yaml`](#spineslotsyaml) | word slots some ruwāt add to or drop from Ḥafṣ's text | by hand | the engine, `mushaf_core/spine.py` |
| [`reconciled.yaml`](#reconciledyaml) | where the books or the prints differ and what is read: the entries of the page `/decisions/` | by hand; `ways` by `render.reconciled_data pin` | `render/reconciled_data.py`, `web/scripts/decisions_html.ts` |
| [`readers.yaml`](#readersyaml) | how al-Budūr names the ruwāt (Arabic name → ids) | by hand | `web/scripts/assets.mjs`, `checks/book_quotes.py` |
| [`kfgqpc_explained.yaml`](#kfgqpc_explainedyaml) | KFGQPC differences that are not errors | by hand | `checks/api.py`, `checks/usul_debt.py` |
| [`layout/madinah15.json`](#layoutmadinah15json) | line breaks of the 15-line Madinah muṣḥaf, as slot ranges | `python3 -m render.lines build` | `engine/src/layout.rs`, `render/lines.py` |
| [`layout/indopak13.json`](#layoutindopak13json) | line breaks of a 13-line Indo-Pak muṣḥaf, as slot ranges | by hand | `engine/src/layout.rs`, `render/lines13.py` |
| [`layout/indopak16.json`](#layoutindopak16json) | line breaks of Darussalam's 16-line Indo-Pak muṣḥaf, as slot ranges | by hand | `engine/src/layout.rs`, `render/lines16.py` |
| [`layout/indopak15.json`](#layoutindopak15json) | line breaks of Qudratullah's 15-line Indo-Pak muṣḥaf, as slot ranges | DigitalKhatt's lines, then by hand | `engine/src/layout.rs`, `render/lines15.py` |
| [`layout/margin_indopak16.json`](#layoutindopak16json) | the rows of that print with a tab in the margin | measured off its images | `render/lines16.py` |
| [`layout/numbering.yaml`](#layoutnumberingyaml) | each rāwī's āyah numbering count and overrides | by hand | `engine/src/layout.rs`, `render/numbering.py` |
| [`layout/signs.json`](#layoutsignsjson) | ḥizb and sajdah sign places per KFGQPC print | `python3 -m render.marks build` | `engine/src/layout.rs`, `render/marks.py` |
| [`layout/sajdahs.json`](#layoutsajdahsjson) | the sajdahs each of the four madhhabs counts, and after which word | by hand | `web/src/sajdahs.ts` |
| [`layout/hizb_quarters.yaml`](#layouthizb_quartersyaml) | the 41 quarters of the ḥizb that begin with a sūrah | by hand | `web/src/hizb.ts` |
| [`layout/ruku_indopak13.json`](#layoutruku_indopak13json) | rukūʿ places of a 13-line Indo-Pak print | by hand | `engine/src/layout.rs`, `render/ruku.py` |
| [`layout/juz_quarters_indopak13.json`](#layoutjuz_quarters_indopak13json) | where the same print begins each juzʾ and each quarter of one | by hand | `render/juz_quarters.py` |
| [`layout/pause_indopak13.json`](#layoutpause_indopak13json) | the pause signs of the same print, by name | by hand | `web/src/pause_table.ts`, `render/pause_signs.py` |
| [`layout/pause_darussalam16.json`](#layoutpause_darussalam16json) | where Darussalam's 16-line print has another pause sign than the text | by hand | `web/src/pause_print16.ts`, `engine/src/layout.rs`, `render/pause_signs.py` |

### Which files make a reading

- **Inputs of a reading** (`mushaf_model.api.Mushaf.read`): `statements/`, `relations/`, `spine/slots.yaml`,
  `farsh_books/`, `farsh_text/`. `tahrir/budur.yaml` is attached to results as notes and changes no text.
- **Renderer inputs**: `layout/`, `counts.yaml`, `labels.yaml` (the catalogue and the stop data), plus everything a
  reading reads.
- **Shown beside a reading**: `matn/`, `shawahid/`, `reconciled.yaml`. They change no reading: the page cites of the data
  stay its proof.
- **Used by checks only**: `ledger/`, `kfgqpc_explained.yaml`. They never change a reading.

### Inputs outside `data/` (gitignored)

| Path | What | Built by | Needed by |
|---|---|---|---|
| `sources/spine/hafs.jsonl` | the Ḥafṣ word spine: one JSON line per word, āyah end and rubʿ sign (`{"id", "kind", "clusters": [{"id", "cps"}]}`) | `python3 -I tools/fetch_sources.py`, then `python3 tools/build_spine.py` | everything |
| `sources/kfgqpc/mirror/*/`, `sources/kfgqpc/official/` | KFGQPC's eight printed riwāyāt (text, fonts): the v3.0 zips of six in `official/`, Qunbul's and al-Dūrī's in `mirror/` | `tools/fetch_sources.py` (`tools/sources.tsv`) | `checks/api.py`, the `render.numbering` and `render.marks` commands |
| `books/` | local copies of the books | `tools/fetch_books.py` (`tools/books.tsv`) | `tools/book.py`, the editor, `checks.book_quotes`, `checks.mudgham`; not the engine |
| `sources/indopak13/` | the 13-line scan | supplied by hand | reading a rukūʿ mark, a line break or a pause sign against the print |

## Conventions that span files

**Slot ids.** A word is `"surah:ayah:word"`, all 1-based, in Ḥafṣ's text and the Kūfī numbering (`"2:9:6"`): the
spine's id. A word some ruwāt add after a Ḥafṣ word has a letter suffix (`"9:100:17a"`, see `spine/slots.yaml`). In
`hafs.jsonl` a rubʿ sign is `surah:ayah:0`. In YAML a slot id is quoted where it would otherwise parse as a YAML 1.1
base-60 number (`'2:13:13'` is quoted, `2:235:10` is not); both load as strings.

**Rāwī ids.** The twenty ids of `mushaf_core/ruwat.py` `RUWAT`, in the order of the qurrāʾ: `qalun warsh bazzi
qunbul duri_abuamr susi hisham ibn_dhakwan shuba hafs khalaf_an_hamzah khallad abul_harith duri_kisai ibn_wardan
ibn_jammaz ruways rawh ishaq idris`. The first fourteen (`SEVEN`) are the Shāṭibiyyah's, covered by al-Wāfī; the last
six are the Durrah's, covered by al-Īḍāḥ. `QARI` maps each qāriʾ to his two ruwāt. Reader lists in the data are in
`RUWAT` order.

**Reading ids.** A reading beside the twenty is a rāwī's id and a set of ways after a hyphen (`hafs-tayyibah`), and stands after the twenty in
every list. The list is `BESIDE` in `engine/src/rawi.rs`: a new one is a row there and its data. Wherever a file does not name it (a farsh
group, a statement's `values`, a join, a print's signs) it reads as its rāwī, with his pages. A place that names it gives all it reads
there: both groups of a farsh word under `khulf`, all the values of a statement, the rāwī's own default first. The rāwī's rows of
`implications.yaml` are not taken over. One marked `experimental` is built and proved with the others and is not in the record of readings.

**Cite strings.** `"<book slug> <page>"`: `"wafi 94"`, `"idah 110"`, `"dabba 201-202"`. Pages are the pages of the local
copies (`tools/book.py SLUG PAGE`). The slugs are in `tools/books.tsv`.

**Wajh names.** A statement's values are wajh ids (`qasr`, `tawassut`, …), the first being the rāwī's default (the
book's preferred one). The values a key takes are its `values` in `statements/keys.yaml`; `labels.yaml` gives their
Arabic and English labels. `relations/` and `tahrir/dabba.yaml` use the same ids.

**Choice keys.** A key is a name in `statements/keys.yaml` (`munfasil`, `imala_ya`, `hamzatayn_madmumah`). A key
`key@slot` (`lin_hamz@7:20:10`) is that key at one place, where the values there differ from what the rāwī reads
elsewhere (`engine/src/statements.rs`).

---

## `farsh_books/SSS.yaml`

The farsh (word-by-word differences) of one sūrah, as the books state it; `SSS` is the zero-padded sūrah number. It is the
source, edited by hand or with the [farsh editor](#editing-the-farsh), citing the page. `mushaf_core/farsh.py` defines
the form of this file and of `farsh_text/`, and reads and writes both.

A file is a list of entries, each a statement about one or more places. The entries that hold a slot together name the
twenty.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `place` | list of slot ids | the words the entry covers (a recurring word lists each place) | yes |
| `words` | str | the spine's words of the first six places | yes |
| `options` | list | the readings (below) | yes |
| `usul` | mapping rāwī → `"<table>: <case>"` | ruwāt whose reading of the place is an uṣūl rule's, not farsh. `<table>` is a `table` of `statements/keys.yaml` (checked); `<case>` is a case name of `statements/cases.yaml` or of a listed statement | no |

| Option key | Type | Meaning | Req. |
|---|---|---|---|
| `readers`, `khulf` | lists of rāwī ids | who reads it; those of them who have another reading here too | yes |
| `reading` | str | the book's words for the reading: the standard terms, short (`checks.book_quotes` reads 15 or more Arabic words here as a quote) | yes |
| `cite` | str | `wafi`, `idah` or `budur` and the page | yes |
| `base` | bool | `true`: his readers read Ḥafṣ's word | no |

```yaml
- place: ['2:10:12']
  words: يَكۡذِبُونَ
  options:
  - readers: [shuba, hafs, khalaf_an_hamzah, khallad, abul_harith, duri_kisai, ishaq, idris]
    khulf: []
    reading: بتخفيف الذال وفتح الياء
    cite: wafi 200
    base: true
  - readers: [qalun, warsh, bazzi, qunbul, duri_abuamr, susi, hisham, ibn_dhakwan, ibn_wardan, ibn_jammaz, ruways,
      rawh]
    khulf: []
    reading: بضم الياء وتشديد الذال
    cite: wafi 200
```

## `farsh_text/SSS.yaml`

The word of each farsh place as each group of ruwāt reads it, before their uṣūl (the engine applies those). The source,
edited the same way. A sūrah with no farsh word has no file. The file maps slot id → place:

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `hafs` | str | the spine's word | yes |
| `note` | str | why it is written so, with the pages; a correction's reason goes here | no |
| `groups` | list | one per distinct reading; together the twenty | yes |
| `stops` | list | where a rāwī's stop is not the word as read (below) | no |

| Group key | Type | Meaning | Req. |
|---|---|---|---|
| `text` | str | the word as these readers read it, in the spine's encoding | yes |
| `readers`, `khulf` | lists of rāwī ids | who reads this text; those of them who are in another group too | `readers` |
| `first` | list of rāwī ids | those of `khulf` whose default is this group, where it is not the file's first group they are in. A link to a choice counts in the file's order, which `first` does not change | no |
| `base` | bool | the group that holds Ḥafṣ's word | no |
| `feature` | `{name, at, of, into}` | a difference the letters cannot show: `ishmam` (with `of`, `into`), `ikhtilas`, or `imala` / `taqlil` (the degree of the imālah sign the letter at `at` writes, one sign for both). `at` is a cluster index (`mushaf_core.text.clusters`). The group's key, and so its `farsh:<slot>` choice value, is `text +name@at` (`mushaf_core/farsh_features.py`) | no |
| `from` | list of str | the options of `farsh_books` it writes: `'<cite>: <reading>'` | yes |
| `wanted` | str | what the text still lacks (a change in a neighbouring word) | no |

| Stop key | Meaning |
|---|---|
| `readers`, `khulf` | only the readers whose stop the page states; a reader with two ways is in two rows with `khulf`, the first his default |
| `reading`, `cite` | the book's words, short, and the page |
| `form` | a wajh of `waqf_rasm` in `labels.yaml` |
| `text` | the word as it is written at the stop (none: the word as read), with its madd signs: no uṣūl rule reads it |

The groups stay the word as read in waṣl, each rāwī counted once; only a passage that stops on the word reads `stops`
(`engine/src/rules/rasm.rs`).

```yaml
'2:9:6':
  hafs: يَخۡدَعُونَ
  groups:
  - text: يُخَٰدِعُونَ
    readers: [qalun, warsh, bazzi, qunbul, duri_abuamr, susi]
    from:
    - 'wafi 199: وما يخادعون بألف بعد الخاء'
```

**The letters of a text** (checked by `checks/farsh_written.py`):

- It keeps Ḥafṣ's letters (the rasm; [decisions.md](decisions.md)): a vowel, madd or hamzah change is shown with small
  marks (مُوَلَّىٰهَا). A letter the muṣḥaf adds or drops is allowed only at the slots listed in `checks/farsh_rasm.py`.
- It uses only the spine's characters. A nūn before an ikhfāʾ letter inside a word, and a long yāʾ or wāw, have no sukūn.
- It does not end in a sukūn before a sākin: it is written as read in waṣl.
- Each letter a reading of `from` names carries the mark it names (`checks/farsh_marks.py`).

## Editing the farsh

```bash
.venv/bin/python tools/editor.py       # the editor, http://127.0.0.1:8765
python3 -m mushaf_core.farsh 2 18      # after an edit by hand: write these sūrahs' files (default: all) in the standard form
python3 -m checks.farsh_written 2      # what is wrong in a sūrah's two files
python3 tools/check.py                 # what the edit changes in every rāwī's reading
```

The editor shows each place of a sūrah: Ḥafṣ's word in its āyah, the statements, the texts, KFGQPC's word and the cited
book page. It takes three corrections (a text, the statements with their texts, or no farsh here), checks each as it is
typed and writes only the lines of that place. A reader whom a statement names and the texts do not give its way (one
outside the ṭarīq: 30:19), or whose word they write apart (52:37), is said under the statement and kept so. A file has no
comment but its first line.

## `ledger/`

`data/ledger/{idah,wafi,idah_farsh,wafi_farsh}/*.yaml`: one row for each ruling read off al-Īḍāḥ 38-395 and al-Wāfī
40-382, one file per page range, each a list under `rulings`. A row holds no words of the book. `python3 -m checks.ledger`
tests every row against the engine ([checks.md](checks.md#the-page-ledger-checksledger), which also says how
`engine_checked` is written).

| Key | Meaning | Req. |
|---|---|---|
| `page`, `n` | the page, and the ruling's number on it: with the book, the row's id | yes |
| `state`, `reason` | what the check last found; written by `--write`, never by hand | |
| `data`, `engine` | the judgement against the page: of the data (`agrees`, `differs`, `missing`, `not_built`, `not_ours`) and of the engine at the places tried (`agrees`, `differs`, `not_checked`) | yes |
| `ruling` | what the page rules, in English; a farsh row says it in `readings`, with the `word` and its `sura` | no |
| `places` | the words the page names, as slot ids | no |
| `engine_checked` | what the engine gave there when the row was judged: the expected values, each entry in a form of `checks/ledger.py` | no |
| `not_asked`, `partly_asked` | what a row says of the engine in words no question is made of; the words of an entry asked only in part. The check counts and lists them (`--unasked`) and reads neither | no |
| `stop`, `same_as` | the ruling is about a stop or a start; the rows this one repeats | no |

## `tahrir/budur.yaml` and `tahrir/dabba.yaml`

Taḥrīr statements read from the books, kept as candidates for `relations/`; nothing enforces them. `dabba.yaml` has rows
from al-Ḍabbāʿ, *Sharḥ Itḥāf al-Bariyyah* (pp. 153-296); `budur.yaml` has rows from al-Budūr's places (pp. 15-75). The
engine puts al-Budūr's rows on `Word.tahrir` by slot.

A `budur.yaml` row has `place` (slot ids, `[]` for a general statement), `readers`, `khulf`, `reading` (an English
statement of the wujūh), `condition` (`null` \| `wasl` \| `waqf`), `cite` (`budur <page>`), `quote` (`{page, at, len}`:
character offsets of the statement in the page text) and `status` (`checked`: from reviewed pages \| `extracted`: one
reading).

```yaml
- place: []
  readers:
  - qalun
  - duri_abuamr
  khulf: []
  reading: "with madd of the munfaṣil three ḥarakāt, the muttaṣil is fixed at the same"
  condition: null
  cite: budur 18
```

A `dabba.yaml` row:

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `kind` | `combination` \| `restriction` \| `place` | tuples across categories / which wujūh the Shāṭibiyyah's ṭarīq reads / the wujūh of one word | yes |
| `readers` | list of rāwī ids | whom it concerns | yes |
| `cats` | list of category ids | statement key names, or new ones listed in `new_ids` | yes |
| `allowed`, `forbidden` | lists of wajh-id tuples | at least one of the two | one |
| `words`, `sura`, `ayah` | list of str, int, int | the word a `place` or `restriction` row is about | no |
| `condition` | `null` \| `wasl` \| `waqf` \| `start` \| `junction` | when it holds | no |
| `source` | `commentary` \| `verse` \| `footnote` | where on the page | yes |
| `via` | str | the authority a footnote reports | no |
| `usul_check` | list of str | wujūh the statements give a rāwī that this ṭarīq does not allow | no |
| `note`, `cite`, `quote`, `status` | | as in `budur.yaml` | `cite`, `quote`, `status` |

## `counts.yaml`

ʿAdd al-āy: the places where the seven verse counts (`madani1`, `madani2`, `makki`, `basri`, `dimashqi`, `himsi`,
`kufi`; `mushaf_core/counts.py` `COUNTS`) disagree on a verse end. The spine is in the Kūfī numbering, so agreed ends
have no entry. Main source *Nafāʾis al-Bayān* (`faraid`), second witness al-Dānī's *al-Bayān* (`bayan`). Edited by hand.
The readings depend on it: the engine makes the `ras_ay:<count>` tags, the ruʾūs al-āy of the imālah, from it when it loads
(`engine/src/data.rs`), and the `count` statement chooses each rāwī's. The pages number āyāt by it (`engine/src/layout.rs`);
`checks/counts.py` checks it.

`ras_ay` gives the eleven sūrahs whose verse ends are those (`surahs`) and the page (`cite`, wafi 146).

`surahs` maps each of the 114 sūrah numbers to `totals` (count → verses, from al-Bayān; no `himsi`), `cite`, optional
`note`, and `places` (may be `[]`):

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `slot`, `word` | slot id, str | the word after which some count ends a verse; the spine's word there | yes |
| `ends` | list of count ids | the counts that end a verse there | yes |
| `cite` | list | pages | yes |
| `khulf`, `khulf_default` | list of count ids, bool | counts the book reports a khulf in; the side the book's total counts | no |
| `bayan_ends`, `note` | list, str | al-Bayān's own ends where they differ; remark | no |

```yaml
    - slot: '1:1:4'
      word: ٱلرَّحِيمِ
      ends:
      - makki
      - kufi
```

## `spine/slots.yaml`

The whole words some ruwāt add to Ḥafṣ's text or drop from it, so that each rāwī's text is a projection of one slot
sequence (`mushaf_core/spine.py` `slots()`, `projection(rawi)`). Hand-maintained; places found by aligning KFGQPC's
other riwāyāt with the spine (`checks/spine.py`), readers from the books. A letter added or dropped inside a word is
farsh, not a slot.

| Key | Type | Meaning |
|---|---|---|
| `added[]` | `{id, after, readers, text, cite, note}` | a word Ḥafṣ lacks: slot `id` (`"9:100:17a"`) after Ḥafṣ's slot `after`, read by `readers`; `text.value` is the word the API uses, `text.source` and `text.word` say where `checks/spine.py` finds it in KFGQPC |
| `empty[]` | `{slot, readers, cite, note}` | a Ḥafṣ word that `readers` do not read: empty in their projection |

```yaml
  - slot: "57:24:10"           # فَإِنَّ ٱللَّهَ هُوَ ٱلۡغَنِيُّ
    readers: [qalun, warsh, ibn_wardan, ibn_jammaz, hisham, ibn_dhakwan]
    cite: [wafi 368, budur 315]
```

## `readers.yaml`

How al-Budūr names the ruwāt (its terms page, p. 11), as Arabic name → list of rāwī ids, in three sections: `qurra` (a
qāriʾ's name, meaning both his ruwāt), `ruwat` (one rāwī's names) and `groups` (group names). Other books use names
differently, so this file is al-Budūr's only. The web asset script takes each rāwī's Arabic name from it.

```yaml
qurra:   # a qāriʾ's name means both his ruwāt
  نافع: [qalun, warsh]
```

## `kfgqpc_explained.yaml`

Words where the engine's text differs from KFGQPC's print for a reason that is not an error in the data or the engine.
`checks/api.py` `explained()` reads it into `(rāwī, slot) → group id` and counts those words as explained rather than
open; `checks/usul_debt.py` sets them aside too. There are no patterns: a word not listed stays open. A group has `id`,
`reason` (why the print differs), `cite`, `words` (the number of pairs listed) and `ruwat` (rāwī → list of slot ids). The
rules for an entry are in [checks.md §3](checks.md#3-the-explained-register). It changes no reading.

```yaml
- id: hamzatayn_kal_ibdal_on_alif
  cite: wafi 96
  words: 96
  ruwat:
    bazzi:
    - '2:13:13'
```

## `layout/`

Page data for the renderer, keyed by spine slot ids. None of it is a reading.

### `layout/madinah15.json`

The line breaks of the 15-line Madinah muṣḥaf, 604 pages, from DigitalKhatt's per-line text (`digitalkhatt-js`, MIT,
pinned in the file and in `tools/sources.tsv`), parsed as text. Only slot ids, line types and widths are stored, no text.
Built by `python3 -m render.lines build` (proof in `build/lines_proof.json`); `check` runs the proof alone.

Top level: `layout` (`madinah15`), `source` (`{repo, commit, files, licence}`), `note`, `pages` (`[{page, lines}]`).
A line has `type` (`text` \| `surah_header` \| `basmalah`); a `text` line has `first` and `last` (slot ids); a header
or basmalah line has `surah` (int); `width` (float below 1) means the line is justified to that fraction of the full
width and centred. The widths are DigitalKhatt's, but for the text of page 2, which has the proportions of the print's circle
(`render/lines.py` `CIRCLE`).

```json
{"page": 3, "lines": [{"type": "text", "first": "2:6:1", "last": "2:6:9"}, {"type": "text", "first": "2:6:10", "last": "2:7:7"}]}
```

### `layout/indopak13.json`

The line breaks of a 13-line Indo-Pak muṣḥaf, pages 2 to 848 as the print numbers them (there is no page 1), 10,995 lines. The
file is the source, edited by hand; it was read off the scan in `sources/indopak13/`. `python3 -m render.lines13 check` checks
it with only the spine: every word once and in order, 13 lines a page, and each rukūʿ on the page and line that
`ruku_indopak13.json`, read apart from it, has. No text is stored. The keys are `madinah15.json`'s, with `broken`: the 138 words
the print splits over a line's end, which stand whole on the line they begin.

### `layout/indopak16.json`

The line breaks of Darussalam's 16-line Indo-Pak muṣḥaf, pages 2 to 549 as the print numbers them (page 1 is its title), 8,746
lines; the Taj Company's 16 lines have the same pages. The file is the source, edited by hand. It began as QUL's layout of Taj's
16 lines (CC BY 4.0) and was set right against Darussalam's page images: 97 breaks inside a sūrah are elsewhere in the print
(`render/lines16.py` says how each was found and what was compared by eye). `source` names the two repositories, their commits and
the images' digest; neither is fetched by a tool, and no text or image is stored here. The keys are `madinah15.json`'s, with
`basmalah: true` on the 80 headers that have the basmalah in them, on one row; the others have it on a row of its own.

`python3 -m render.lines16 check` checks it with only the spine: every word once and in order, 16 lines a page (8 on the ornate
pages 2 and 3, 10 on the last), and each rukūʿ's end on a row that has a tab in the outer margin. Those rows are
`margin_indopak16.json`'s (`pages`: `[{page, rows}]`), measured by the tab's colour apart from the words; a tab may also be a
sajdah's, a named stop's or a part of a juzʾ, so the check is that no rukūʿ ends where there is none.

### `layout/indopak15.json`

The line breaks of Qudratullah's 15-line Indo-Pak muṣḥaf (Lahore), pages 2 to 611 as the print numbers them (page 1 is its title),
9,131 lines. The breaks began as those of DigitalKhatt's per-line text (`quran_text_indopak_15.ts`, MIT; `source` names the commit),
whose page n is the print's n + 1; five that the print has a word away follow the print. The print ends every page on an āyah and
gives each sūrah's header and basmalah a row of their own; it divides one word between two rows (page 235, rows 3 and 4), which
stands whole here on the first. No text is stored. The keys are `madinah15.json`'s; the 57 widths, measured on the print, are of the
ornate pages 2 and 3 (14) and of the last lines of 43 sūrahs that are centred and short.

`python3 -m render.lines15 check` checks it with only the spine: every word once and in order, 15 lines a page (8 on pages 2 and 3,
10 on the last), and an āyah's end at the foot of every page. What it was compared with: [decisions.md](decisions.md), "The
15-line Indo-Pak pages".

### `layout/numbering.yaml`

Each rāwī's āyah numbering on the page. By the rule of 2026-12-03 it follows the count KFGQPC's print of that
riwāyah uses; where there is none, the count of his qāriʾ's city. Edited by hand; `python3 -m render.numbering check` derives the counts from the prints and compares
(`derive` prints the overrides the file should hold). Read by `engine/src/layout.rs`, which `render/numbering.py` asks for the ends. Display only: the count the
engine uses for imālah is the `count` statement's (`statements/`).

| Key | Type | Meaning |
|---|---|---|
| `ruwat.<rawi>.count` | count id | a count of `counts.yaml` (its default side at a khulf place) |
| `.source` | `{file, derived}` | the KFGQPC print (path under `sources/`) and how the count was derived (eight ruwāt) |
| `.pages` | string | no print: the pages that give his qāriʾ this count (twelve ruwāt, ruled 2026-12-26) |
| `.overrides[]` | `{slot, word, end, kind, reason}` | khulf places where the print, or for the twelve his qāriʾ by the books, takes the other side; `end: true` = a verse ends after the slot |

```yaml
  bazzi:
    count: makki
    source:
      file: kfgqpc/official/bazzi-3.0.zip
```

### `layout/signs.json`

Ḥizb (U+06DE), sajdah (U+06E9) and sajdah-overline (U+06E4) places in KFGQPC's eight prints, mapped onto the spine.
Built by `python3 -m render.marks build` (proof in `build/signs_proof.json`); read by `render/marks.py`. Top level:
`about`; `prints` (print file → `{hizb, sajdah, overline}`: slot lists of the word the ḥizb sign stands before, the word
the sajdah sign follows, the words under the line); `ruwat` (rāwī → `{print, own}`: whose places he takes; `own:
false` means he has no print and takes Ḥafṣ's). Every sign a print has is kept: the build fails where the counts placed
are not the file's.

```json
{"print": "kfgqpc/official/hafs-3.0.zip", "own": false}
```

### `layout/sajdahs.json`

The sajdahs of recitation by madhhab, for the reader's setting of whose count is marked. By hand, from the pages it cites; read by
`web/src/sajdahs.ts`; no page pack carries it. `counts`: madhhab → `{at, thanks, cites}`, `at` from the āyah that calls for the sajdah to
the word its sign follows, `thanks` the same for a sajdah of thanks, outside the count and with a sign of its own; `lines`: the same āyahs to the words under the line, and `no_line`: the ruwāt whose prints draw none, both
as `signs.json` has them; `differ`: the places where the schools, or views within one, differ, with what is followed;
`books`: the key of each cite, its title and address (fiqh books, read on Aljam3: they are not in `books/`, and `tools/book.py` does
not open them). `web/test/sajdahs.test.ts` holds it to `signs.json` and to the schools' numbers.

```json
{"at": {"38:24": "38:25:9", "41:37": "41:38:12"}, "cites": ["maraqi 184", "radd 576"]}
```

### `layout/hizb_quarters.yaml`

`unsigned`: sūrah to page, for the quarters of the ḥizb that begin with a sūrah, where KFGQPC's Ḥafṣ text has no sign; read by eye off the
margins of the ʿĀṣim print. With the 199 signs of `signs.json` they are the 240. `web/src/hizb.ts` (`buildQuarters`) refuses any other
number, and any juzʾ whose first quarter is more than an āyah from where KFGQPC's own table begins it: the table is one āyah off at two,
juzʾ 4 (3:92, the print's margin 3:93, p. 62) and juzʾ 11 (9:94, the print's 9:93, p. 201), and there the print is followed.

### `layout/ruku_indopak13.json`

The 558 rukūʿ places of a 13-line Indo-Pak print. The file is the source, edited by hand, read off the scan in
`sources/indopak13/`. `python3 -m render.ruku check` checks it with only the spine. Read by `engine/src/layout.rs`,
`render/ruku.py` and `render/ruku_marks.py` (an optional mark set of the page view, off by default).

| Key | Type | Meaning |
|---|---|---|
| `about`, `how_marked` | str, mapping | field descriptions; how the print marks a rukūʿ |
| `source` | mapping | the PDF: `file`, `pages`, `sha256`, `zip_sha256`, `title_page`, `colophon`, `numbering_notes`, `not_established` |
| `surahs[]` | `{surah, ayat, rukuat, other_number, page, line}` | each sūrah's header band |
| `ruku[]` | `{end, word, in_surah, in_juz, juz, ayat, page, line}` | one per rukūʿ: `end` is `"surah:ayah"` in the print's numbering, `word` the slot of that āyah's last word, `in_surah`/`in_juz` the margin numbers (`in_juz` may be null), `ayat` the printed āyāt count, `page`/`line` the PDF page and line (1-13) |
| `known[]` | `{check, key, page, line, what}` | print peculiarities kept as printed |
| `corrections[]` | `{page, line, field, read, printed, how}` | readings corrected against the scan |
| `reader_notes[]` | `{page, note}` | the readers' remarks per page |

```json
{"end": "1:7", "word": "1:7:9", "in_surah": 1, "in_juz": null, "juz": 1, "ayat": 7, "page": 2, "line": 12}
```

`surahs[].other_number` is stored as printed and not interpreted; three `ruku[]` entries carry `text_sign: false`, which
no code reads.

### `layout/juz_quarters_indopak13.json`

The 13-line print has no ḥizb: its margin names each juzʾ and the three quarters inside it, by four words (`words`). `marks`: 120 entries
in Qurʾān order, each with its `juz`, the `mark` (an id of `words`), the scan's `page` and the `line` it stands beside, and `at`, the āyah
that begins the new part (the āyah after the āyah end on that line). `alternative` and a `confidence` under high: the five quarters where
the line has two āyah ends or none (juzʾ 2, 7, 19, 23 and 25; scan pp. 42, 190, 518, 633, 688), which wait for the maintainer.
`differs_from_kfgqpc`: the six juzʾ the print begins at another āyah than KFGQPC's table (1, 7, 14, 20, 21, 23). Read by eye off the margins
of every page of the scan; no text or image of it is stored.

`render/juz_quarters.py` checks the file (every juzʾ, the marks in order and inside their juzʾ, each `at` an āyah that begins on the stated
page and line by `indopak13.json`) and holds it to the 16-line print, read apart from it: `margin_indopak16.json` has a tab at 88 of the 90
quarters, and at the other two one āyah on (2:203 for 2:202, 26:119 for 26:118), which are two of the five above. The web build reads it into each
layout's `site.json` (`juzQuarters`; `web/src/juzquarters.ts`), for the reader's setting "Juzʾ divisions"
([render.md](render.md#7-what-the-site-publishes-and-the-reader)).

### `layout/pause_indopak13.json`

The pause signs of the same print: the reader's second set (the first is in the page packs). The file is the source, edited by hand.
It was made from DigitalKhatt's text of a 15-line Indo-Pak print and held to the scan sign by sign on every line; where the two differ
the scan is followed, but where it has no sign the other's is taken ([decisions.md](decisions.md), "Both sets of pause signs"). `python3 -m
render.pause_signs check` checks it with the committed data alone: the places are spine words, `ends` are Ḥafṣ's āyah ends,
the three dots come in pairs, a `five` stands where another count of `counts.yaml` ends an āyah, and each place of `differs`
has what it says. Read by `web/src/pause_table.ts`.
No Arabic text is in it.

| Key | Type | Meaning |
|---|---|---|
| `about`, `read`, `source` | str, str, mapping | what the file is, how it was read, the scan |
| `words` | `{slot: signs}` | the signs between a word and the next: names, the lowest first (5,244 words) |
| `ends` | `{slot: signs}` | the signs over the circle of the āyah a word ends (2,212) |
| `hafs_only` | list | the signs only Ḥafṣ's pages show: `sakta` |
| `differs[]` | `{word, page, here, text, taken}` | the 37 places where the two prints differ: the scan's signs (`here`) and the text's. The file has `here`; where `here` is empty (15 places) it has `text`, and the entry has `taken: true` |

The names: `mim` م, `ta` ط, `jim` ج, `zay` ز, `sad` ص, `la` لا, `sala` صلے, `qaf` ق, `qif` قف, `waqfa` وقفة, `sakta` سكتة, `three` the three
dots, `five` ٥ (an āyah end of another count).

### `layout/pause_darussalam16.json`

Where Darussalam's 16-line muṣḥaf has another pause sign than the Ḥafṣ spine (U+06D6-U+06DB): on its pages the reader's Madinah set
follows the print ([decisions.md](decisions.md), "The 16-line pages"). The file is the source, edited by hand; `about`
says how it was read off the page images and what is left out (saktah and the small sīn at 69:28, which are readings). `python3 -m
render.pause_signs check` checks it with the committed data alone: the names are the signs they say, the places are spine words, `ends`
are the Kūfī āyah ends and `words` are not, no entry is what the spine has already, and each place's page is that of
`indopak16.json`. Read by `web/src/pause_print16.ts`, and by the engine, which keeps the forms of a stop at these words on the
16-line pages. No text or image of the print is in it.

| Key | Type | Meaning |
|---|---|---|
| `about`, `source` | str, mapping | what the file is and how it was read; the images |
| `signs` | `{name: code point}` | the signs used, as `U+06D6` |
| `words` | `{slot: name}` | the sign after a word; `""` where the spine has one and the print none (215 words) |
| `ends` | `{slot: name}` | the sign over the circle of the āyah a word ends: a mīm (14) |
| `pages` | `{slot: page}` | the print's page of each of the 229 places |

```json
"words": {"2:2:4": "jim sala three", "2:2:5": "jim three"}
```

## `statements/`

The statements layer of the model ([usul-model.md §5.4](usul-model.md#54-statements)). Edited by hand, citing the
page; `python3 -m mushaf_model.validate` checks it (below). Read by the resolver, `engine/src/statements.rs`. A
statement holds no description or quote of a book: its id, rule, selector, values and cite. Arabic appears only as a
selector (`where.lemma`, the keys of `lemmas.yaml`), one Qurʾānic word each, in the case names of `cases.yaml`, and in
`lexicon.yaml`'s, `kabir_letters.yaml`'s, `saghir_letters.yaml`'s and `zaid_letters.yaml`'s word and letter lists, the words and endings of `waqf_rasm.yaml`, and two written words of `starts.yaml`.

`<table>.yaml` (one per rule table some key reads), `place_wujuh.yaml`, `fixed.yaml`: a list of statements.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | the choice key: a key (`badal`), or a template, `{key}` (the key asked) and `{key}@{place}` (`<key>@<slot>` where the values differ, as a set, from what the rāwī reads there without it: `engine/src/statements.rs`) | yes |
| `rule` | str | a key a rule asks (`keys.yaml`), or `table:<name>`: every key whose `listed` is that table | yes |
| `kind` | str | `case` (a table case), `listed` (a listed entry), `place` and `elsewhere` (a rāwī's wujūh at one named place, and at the key's other places), `refile`, `count` (the wajh a second count of the ruʾūs al-āy adds), `fixed` (a key with no table case: the first value, as Ḥafṣ; `fixed.yaml`) | yes |
| `where` | map | the selector: `{}` every site; `{place: [slot…]}`; `{lemma: [word…]}` (slots in `lemmas.yaml`); `{tag: [tag…]}` (the word carries one) | yes |
| `values` | map | rāwī id → values in order (the first is the default); `default` → values for a rāwī it does not name (empty-selector statements only) | yes |
| `as` | list of keys | `refile` only: at these places a key of the table that is not among them is read as the first (the table's own case of the place) | `refile` |
| `own_key` | bool | the place's choice is its own whatever the values (آلآن's lām; Warsh's and Qunbul's places of two hamzahs across words in `place_wujuh.yaml`) | no |
| `cite` | list, or rāwī id → list | book and page the values come from | yes, unless `fixed`, `refile` or `source` |
| `source` | list | pages not shown in the packs; the validator takes it in place of `cite` (no statement uses it) | no |
| `unread` | map | rāwī id → values the table stated that no key takes: kept for the record, never read | no |
| `case` | str | on a listed statement: the name of the case it belongs to; a farsh entry's `usul` may name it | no |
| `cites` | rāwī id → value → list | where a value is cited otherwise than `cite`: a case's per-value cites, `as_hafs` for a rāwī with no profile of the key, the second count's added value (`count`). Read by `engine/src/choices.rs` for `Mushaf.choices`' cites; no rule reads it | no |

Resolution (`Statements::resolve`, for a rāwī, a key and a slot): the statements whose rule is the key or its table and whose selector
and `when` hold; of those naming the rāwī with a value the key takes (`keys.yaml` `values`), the most specific: place >
lemma > tag > empty, then the key's own over its table's, then a `when` that holds over none. Two left: an error
(`Conflict`; the validator checks every site a selector names). None: the empty-selector statement's `default`.

```yaml
- id: '{key}@{place}'
  rule: table:badal
  kind: listed
  values:
    warsh: [qasr]
  cite: [wafi 76]
  where:
    place: ['2:40:2', '2:47:2']
```

| File | Holds |
|---|---|
| `keys.yaml` | key → `table` and `case` (the case statement it reads; `cases.yaml` names it), `listed` (the table whose listed statements apply; null: none), `values` (the values the rule takes; null: any), `cat` (the category its rule is named by, where the key is a choice of its own inside one: `muttasil_tashil`); `only_where`: `differs` (the rāʾ, the lām and `dabt`): a site is a choice key's and a record only where the rāwī has two wujūh or his one is not Ḥafṣ's; `hidden`: the conditions under which a multi-valued key is not shown in the packs (`munfasil`: `[stop, hamzatayn_kal]`; `hidden` in `engine/src/choices.rs` applies them); for a choice key, `order`: [group, rank], the place the key is listed in (group 0 detected, 1 added at the stop, 2 listed; the rank its detector's; `class`: the group and rank of the site's letter's `imala:<class>`, a detector's class before `imala_listed`; keys of one word with one rank go by letter), `order_at`: [[condition, [group, rank]], …] for a key ranked by its site, the first condition that holds (`{seg: n}`: the site's segment; `{listed_only: t}`: the rule finds no site of the key on the word once the listed tag `t` is taken off, so the site is the listed place's alone; `{stop_tag: prefix}`: a tag of the site's letter at the stop), `waqf_form: true` for a key of the stop's hamzah, none for a rāwī whose stop forms are his choice there (`engine/src/choices.rs`); `record`: what a word's rule record names (`engine/src/records.rs`): `table` and `case` (the table and the number of its case in `cases.yaml`), `cases` (a site's own case by name: idgham_kabir's mutaqāribayn), `drawn: false` for a key the text cannot show, `marks: false` for one whose rule is named on the word and placed on no letter (`dabt`); `absent`: the value that says the rāwī has none of the key's ways, which gives neither a choice nor a record (`kabir_ends.yaml`) |
| `cases.yaml` | META (no statements): table → case number → the case's name, the record's `case` that `words.rs` and the catalogue show, and a farsh entry's `usul` may name. Names carry bracketed Arabic examples |
| `kabir_letters.yaml` | META: al-Sūsī's idghām kabīr letter tables read by `engine/src/rules/idgham/table.rs`: `mutaqaribayn` (each first letter, the letters it merges into, `scope` all or places, `needs`, `except`; `in_word` the same inside one word, `at: first` for the word's first two letters, merged only when read on from the word before; `stops` the conditions that stop it), `mithlayn` (the stops and rules of two like letters) and `silah` (a merged hāʾ's ṣilah rule) |
| `saghir_letters.yaml` | META: the idghām ṣaghīr across two words read by `engine/src/rules/idgham/table.rs` for `find_saghir` (`rules/idgham.rs`): `classes` (each class's last sākin letter, the words it ends, `after`, and the key each letter it meets asks: إذ، قد، the feminine tāʾ، هل وبل، the rāʾ before lām) and `named` (the near pairs the chapter names, and the hāʾ before hāʾ of ماليه هلك, merged only where both words carry the tag `saghir_pair`; at ماليه the idghām also drops the sakt); `agreed` (the near pairs every reader merges, wafi 134: no key and no choice, read by `find_mithlayn`; Ḥafṣ's text writes his own) and `openings` (the opening letter whose name ends in a letter that merges into the next word's first, where its `idgham_saghir_word` statement says idghām: ص before ذ, 19:1:1) |
| `zaid_letters.yaml` | META: the zāʾid letters before a hamzah by word form (`word_form` in `engine/src/rules/waqf/hamzah.rs`: a word's letters, its hamzahs on their seats, alif al-waṣl as ٱ, no vowel or sign), read by `engine/src/rules/waqf.rs` for the stop of Ḥamzah and Hishām. `prefix`: every form whose first letters of و ف ب ل ك س (each with a vowel) stand before a hamzah, `zaid` (form → how many of them are zāʾid, all those written; `cite` for the part) and `root` (form → `{zaid: n, cite}`, fewer than written: a root letter among them, the بئس, سأل, فئة kind); `madd`: every form with a madd letter (wāw after ḍammah, yāʾ after kasrah) before a hamzah, in `zaid` (added between the ʿayn and the lām, the فعيل kind: idghām first) or `asli`. A form not listed is refused by the engine, not guessed |
| `waqf_rasm.yaml` | META: the stops of the chapter on stopping on the rasm (wafi 179-183, idah 145-158) that differ from the word as read, read by `engine/src/rules/rasm.rs`. `write`: how a form is written from the word as read (`cut` letters at its end, `keep` letters at its start, `add` after them, `madd`: the sign on the last letter kept, true put there, false taken off; `lengths: false`: the form names its own length, so the stop has no madd ʿāriḍ; `label` where it is not the form's name). `rows`: the words (`place`, a `tag` of `tags.yaml`, or `words` / `ends` as the rāwī reads them before the uṣūl, in the spine or in a farsh text; `after_fath`: a singular's fatḥah before its last letter) and `who`: groups of `readers`, their `forms` (the first the default) and `cite`. `joined_only`: farsh readings (`words`) that `readers` have joined alone, with `cite`: a stop on the word reads the rāwī's first of the others |
| `stop_ends.yaml` | META: how a stopped word's last letter is read, read by `engine/src/ends.rs`. `cites`: the pages of each rule, a list or by rāwī with `default`. `arid`: the words whose last kasrah, before a hamzat waṣl, is not their own (wafi 177) and that the spine does not write sākin elsewhere. `idhin`: the letters two words end in. `ayyuh`, `iqtadih`: the words whose hāʾ has a vowel in waṣl only (budur 106, 223). `left`: words no page read settles, given no ways |
| `bayn_suratayn.yaml` | META: no rule asks its keys, so they are not in keys.yaml and the record (`./mushaf record`) holds only the default way (`tests/test_starts_joins.py` holds the others). Per key the `values` and `cite` of each rāwī or `default`, read by `engine/src/joins.rs`: `bayn_suratayn` and `bayn_anfal_tawbah`, each rāwī's ways between two sūrahs, `none` (no connection) or `waqf` first; `bayn_suratayn_back` and `bayn_tawbah_back`, the ways to a sūrah before or to the same one; `basmalah_start`, `basmalah_start_tawbah`, `basmalah_inside`, the basmalah where a reading starts |
| `starts.yaml` | META: the words a reading starts on otherwise than as they are read joined, read by `engine/src/starts.rs`. `forms`: how a start is read (`set` values at the word, `as` another rāwī's reading of it, `text`, `drop_wasl`; `label`, a wajh of `start` in labels.yaml). `rows`: the words (`place`, or `when`: a kind of word) and each group's `readers`, `forms` (the first the default) and `cite`. `resume`: where he starts again after a stop on the word (`from` a slot or `self`; `form`, only after that stop; `keep`, inside the word after so many letters) |
| `place_wujuh.yaml` | statements of kind `place`: a rāwī's wujūh at one named place (`Mushaf.places` lists them), with their `elsewhere` statements |
| `fixed.yaml` | statements of kind `fixed`: a key with no table case, read as `values.default`, its first value (Ḥafṣ's), for every rāwī it does not name; a rāwī named reads his own, with a cite (`waqf_ha_tanith`: al-Kisāʾī's two; `dabt`: Abū Jaʿfar's `ikhfa_ghayn_kha`, with a listed statement of the three places he excepts; `waqf_madhhab_order`: with one of Khallād's eleven places) |
| `lemmas.yaml` | word → the spine slots whose word it is with the hamzah left out, where another table's listed entry writes the hamzah (a listed word Ḥafṣ writes without it) |
| `tags.yaml` | tag → slots: the base words' tags that come from a place list or a table (`engine/src/data.rs`); the `ras_ay:<count>` tags are made from [`counts.yaml`](#countsyaml) |
| `lexicon.yaml` | name → a word list read by the tags' patterns (`engine/src/patterns.rs`, `Lexicon`). Each has `cite` (book and page) and its list: `pattern` (a regular expression's text: `root_ha`, `ha_yaa`), `words` (`faala`, `never_mumal`, `iltiqa_arid`: the ʿāriḍ-ḍamm words of iltiqāʾ al-sākinayn; `iltiqa_arid_kasr`: the word whose third letter's kasr is ʿāriḍ over a lāzim ḍamm; `only_at`: skeleton → the āyāt where the word counts), `openings` (opening → [category, letter index]: `fawatih_letters`), `entries` ([{category, pattern}]: `word_imala`) or `letters` (group → letters: `ha_tanith`, the letters before hāʾ al-taʾnīth by al-Kisāʾī's imālah at a stop) |

**The validator** (`python3 -m mushaf_model.validate` or `./mushaf check`; `engine/src/validate.rs`, asked from Python by
`mushaf_model/validate.py`; run by `tools/check.py`
as the stage `statements` whenever `data/statements`, `data/relations` or `engine/src/validate.rs` change). It
prints one problem per line and exits 1 when there is one: an unknown key or rule, a value a key cannot take, an
unknown rāwī, a slot not on the spine, a lemma or tag that names nothing, a statement with no cite (kinds `fixed` and
`refile` excepted, and one whose `source` gives its pages), an unknown kind, selector or `when`, and two statements of
equal rank on one site. In `relations/`: an unknown rāwī or key, an `allowed` row of the wrong
length or with a value its key cannot take, an unknown tag. In `zaid_letters.yaml` (`validate.zaid_problems`, against
every word of the spine and of `farsh_text`): a form with a candidate letter before a hamzah, or a madd letter before
one, that is not listed; a form listed that no word has, or in both lists; a `zaid` count other than the letters
written; a `root` count not fewer than written, or with no cite. In `waqf_rasm.yaml` (`validate.rasm_problems`): an unknown
field, place, tag, reader or label, a form with no `write`, a group with no cite, a word form or ending the spine has not,
and a rāwī two rows name at one word. In `starts.yaml` (`validate.starts_problems`): the same faults, a value its key does not
have, and several forms of which one has no label. In `bayn_suratayn.yaml` (`validate.joins_problems`): a key missing or unknown, a rāwī
with no way, one twice, one labels.yaml does not name, or no cite.
In `stop_ends.yaml` (`validate.ends_problems`): a rule of `ends.rs` with no page, or a
rule it has not; an unknown rāwī; a word of `arid` listed twice, never before a hamzat waṣl, not ending in a kasrah, or
written sākin elsewhere in the spine; a word of `left` nobody reads.

## `relations/`

The relation layer of the model ([usul-model.md §5.5](usul-model.md#55-the-relation)): which statement values a rāwī may
read together. Edited by hand, citing the page; checked by `python3 -m mushaf_model.validate`. Read by
`engine/src/relations.rs`. A row quotes no book.

`implications.yaml`: one row per allowed set of tuples.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | the row's id | yes |
| `ruwat` | list | the ruwāt it names | yes |
| `over` | list | the positions: `{key, also}` (a choice key; `also`: finer cases that stand for it where the span has not the key itself), or `{farsh: slot}` (the farsh word's reading: a value is a group's key, its text as `choices` gives it; `khallad_sakt_al_sirat`), or `{waqf: {Hamzah fields}, field}` (the stop form's derivation of the hamzah whose fields match, `engine/src/rules/waqf.rs`: its `field`) | yes |
| `allowed` | list of lists | the tuples allowed, in `over` order; a stop position's value is the derivation field's (`waqf_al` "naql" → `naql`; the hamzah kept → `tahqiq`) | yes |
| `cite` | list | book and page | yes |
| `enforced`, `status` | bool, str | the row's flags | yes |
| `not_keys`, `cond_places` | list | a condition carried by keys: the keys it keeps out of the row and the places it names (a test checks each place is read under such a key) | no |

`equalities.yaml`: two kinds of row.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | `tied:<a>=<b>[@<tag>]`, `tie:<id>` (a decided tie: `tie:qalun_silah_mim`), or the row's own id | yes |
| `keys` | [a, b] | `tied`/`tie`: where the span holds both, `a` follows `b` | one of |
| `where` | map | `{tag: [t], not_tag: [u]}`: only at a site of `a` whose word carries a tag `t` (or `t:…`) and no `u` (the word's imālah class) | with `keys` |
| `when` | str | `same_values`: only where the span offers `a` and `b` the same values, as a set (the khulf convention) | with `keys` |
| `waqf`, `field` | map, str | the stop form's derivations whose fields match (`{takhfif: tashil}`) take one value of `field` (`length`): budur 65 | one of |
| `ruwat` | list | the ruwāt it binds (all twenty for `tied`) | yes |
| `cite` | list | book and page (a `tied` row whose two keys never meet on a word: none) | yes |
| `decision` | str | a tie: its title and date, as in `decisions.md` | no |
| `enforced`, `status` | bool, str | as above | `enforced` |
| `as_base` | bool | on a `tied` row for a finer case: a row written for `b` also binds `a` where the span has not `b` itself (the packs' `as_base`, `Relations::as_base`) | no |

A tie is a row whose `keys` are [follows, leads], `where: {}`, `when: same_values`: `a` follows `b` for those ruwāt
(the reader is offered `b` alone). `tie:qalun_silah_mim` makes Qālūn's ṣilah of the mīm one choice (wafi 51).

`sources.yaml`: one row per reading with ways ([usul-model.md §5.5](usul-model.md#55-the-relation)); today `hafs-tayyibah`'s 46. The
head of the file lists what is provisional in it and what is left out, with the pages. The twenty have no row.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `reading` | str | the reading's id | yes |
| `over` | map | the options the ways differ on: a choice key, or `farsh:<slot>`, → all the values the reading has for it (a farsh value is a group's key, as `choices` gives it). Or `{values, also}`: `also` names keys that take the same values, and a way gives a value for all of them | yes |
| `ways` | list | `{id, name, via, cite, gives}`: the book, the chain from the rāwī to it, the pages that name the way | yes |
| `gives` | map | for each option of `over`, `{values, cite}`: what the way gives and the pages; or `silent`, where no page says: the way then has the reading's default and nothing else | yes |

The validator refuses an option the reading does not have, values that are not the reading's, a way or a value with no page, a value no
way gives, an option no two ways differ on, and ways none of which gives the reading's own default.
Values that a way gives only together with a value of another option cannot be written. The one such pair the pages have is in the qaṣr
of al-Kāmil by al-Ḥammāmī and al-Fīl, with the madd of taʿẓīm (ahsan 87-88, ithaf 80), which is left out.

Validity (the engine's `Relations::check`, for a rāwī and a selection): a list of `Refusal`s (row, kind, keys,
values), empty when the selection is valid; Python's `check(rawi, choice)` (`mushaf_model/relations.py`) gives the ids of the rows, for the
whole reading, and `refusals` the keys and values too. The ways of a reading refuse under the id `ways:<reading>`, for the whole reading
alone (`engine/src/ways.rs`). `scope="reading"` (the default, decided 2026-12-08, [usul-model.md §10](usul-model.md#10-decisions)): an implication binds on the whole
selection; `scope="span"`: only where the span holds every key it names. Equalities bind in the span under either scope.

## `matn/`

`shatibiyyah.yaml` (1,173 verses) and `durrah.yaml` (241): `chapters`, a list of `{first, name}` (the first verse of the
chapter and its heading without vowels), and `verses`, `n: [first half, second half]`. The text is al-Zuʿbī's edition's,
without the editor's letters, brackets or notes. The files are the text's source: a correction is made here against the
page, and `python3 -m checks.matn` holds the count and the metre ([checks.md](checks.md)).

## `shawahid/`

Which verse gives which ruling. al-Shāṭibiyyah's are for the seven, the Durrah's for Abū Jaʿfar, Yaʿqūb and Khalaf (`abu_jafar`,
`yaqub`, `khalaf_ashir`); where the Durrah says nothing of one of them his aṣl's verse is shown and labelled
([decisions.md](decisions.md), "The two poems").

`farsh.yaml`, a list with a row per word:

| Field | Type | Meaning |
|---|---|---|
| `word` | str | the word as Ḥafṣ has it, for the eye |
| `places` | list of slots | every place the row speaks of |
| `shatibiyyah` | list of int | the verses for the seven; needed wherever they differ |
| `durrah` | imām → list of int | needed for each imām who does not read as his aṣl; `[]` says the poem passes him over there, and he is given his aṣl's verse |

`usul.yaml`, by rule. A rule is a key's category (`madd_munfasil`), or a thing of the stop panel: `form:X` (a stop form; a label joined by
`+` is two rules; naql and taḥqīq offered against each other are `form:naql_tahqiq` and `form:tahqiq_naql`), `start:X`, `ends:X`,
`ways:X`, `stopopt:X`, `resume:`; `rel:X` is a row of the relation.

| Field | Type | Meaning |
|---|---|---|
| `shatibiyyah`, `durrah` | list of entries | `verses`, and what narrows them: `readers` (ruwāt or imāms), `wujuh`, `words` (slots), `but_wujuh`, `but_words`; `note` is for the editor. A reader is shown the verses of **every** entry that fits him, the way he reads and the word |
| `silent` | list of imāms or ruwāt | whom the Durrah does not speak of where none of its entries fits: they take their aṣl's verses |
| `none` | str, or a list | what no verse gives and where it is said: for the whole rule, or `{why, readers?, wujuh?, words?}`. The site shows the page there |

`pages.yaml`: for each poem, `verse: [the page that prints it, the last page of its commentary]`, in al-Wāfī for
al-Shāṭibiyyah and al-Īḍāḥ for the Durrah; made by `python3 -m checks.shawahid_pages index`, not edited by hand.
`pages_except.yaml`: a list of `{poem, verses, why, at}`, `at` being `farsh S:A:W` (a row's first word) or `usul RULE`:
the verses no cite of that ruling fits and that are right all the same ([checks.md](checks.md#the-verses-of-the-rulings-and-the-two-poems)).

## `reconciled.yaml`

The entries of the site's page `/decisions/` ([deploy.md](deploy.md#the-pages)), in our own words: what each source
says, what is read, and why. The head of the file gives the fields of an entry. Beside `entries` it has `rules`
(`{title, text}`, how a place is decided) and `groups` (`{id, title, lead?}`, the page's parts in order). A print is one of
`qalun`, `warsh`, `ibn_kathir`, `abu_amr`, `ibn_amir`, `asim`, `hamzah`, `kisai`, `abu_jafar`, `yaqub`, `khalaf`,
`kfgqpc`; its `pages` may be left out. An `other` source names a work whose printing is in
`render/reconciled_data.py` (`OTHERS`).

A word of an entry is asked of the engine (`stop`: the passage ends at it). `ways` is what the engine gave when the entry
was last read: the values of `key` in its order with the text of each, or the one text where there is no key or the key has
no choice left. When a reading moves, the check names the entry: read it again, then pin it.

```bash
python3 -m render.reconciled_data pin      # writes `ways`, nothing else in the file
python3 -m render.reconciled_data check    # the fields, the pages (where the books are on disk), the words
python3 -m render.reconciled_data build    # the same, then build/reconciled/reconciled.json for the page
```

## `labels.yaml`

The names the options catalogue shows ([packs.md](packs.md)). A map from a rule table (a `table` of `statements/keys.yaml`) to
`what` (one line saying what the table governs) and `wujuh`, a list of `{id, ar, en}`: the Arabic and English label of each wajh id. A
key's labels come from its own table; a wajh id its table does not label is taken from the first other table (in name
order) that labels the same id (`engine/src/labels.rs`); a wajh nothing labels gets none. The build reports a stop or
start form with no name. Edited by hand; a new wajh id of a statement needs its label here before the packs are built.

## How to add a wajh by hand

A change to the uṣūl is an edit of a statement in `data/statements/` (or a row of `data/relations/`), citing the page; a
listed statement's places are written by hand. The steps, with a placeholder place (it is not a ruling): a rāwī reads a
second wajh at a place a listed statement already covers.

1. **Read the page.** `python3 tools/book.py wafi 76` prints the page the statement cites. The wajh and its order come
   from the page, never from memory.
2. **Find the statement.** The key is a name in `statements/keys.yaml` (here `badal`); `grep -n "2:40:2"
   data/statements/badal.yaml` finds the listed statement that holds the place. Its `values` are `rāwī: [wujūh]`, the
   first being the default.
3. **Edit it.** Add the wajh after the others, and its page to `cite`:

   ```yaml
   - id: '{key}@{place}'
     rule: table:badal
     kind: listed
     values:
       warsh: [qasr, tawassut]      # was [qasr]
     cite: [wafi 76]                # add the page of the new wajh
     where:
       place: ['2:40:2', '2:47:2']
   ```

   A wajh must be one the key takes (`values` of `badal` in `keys.yaml`: `qasr`, `tawassut`, `tul`). A new wajh id is added
   to `keys.yaml` first, with its label in `labels.yaml`. If the place needs different values from the table's other
   places, give it its own statement (a narrower `where`) rather than changing a shared one.
4. **Validate.** `./mushaf check` fails on a wajh the key does not take (`'bogus' is not a value of table:badal`), an
   unknown key, rāwī or slot, a statement with no cite, two statements of equal rank on one site, and a value a place or
   lemma statement states that a statement of its rank shadows (`shadowed`).
5. **See what moved.** `./mushaf record check warsh --surah 61` holds that rāwī's sūrah against the record (with no rāwī
   or sūrah it reads every row). It names each row that moved, the part (`default`, `options`, `stops`) and the words
   that differ. Read them against the page; when they are the intended change, `./mushaf record take warsh --surah 61
   --accept` records them (all rows, for a change that reaches every sūrah).
6. **Test.** Add a test that fails without the edit, in the module of `tests/` for that behaviour, then `python3
   tools/test.py`. Run `python3 -m checks.api` on the sūrahs the change reaches.

An engine change meant to change no reading is proven by `./mushaf record check` (every row against the record). For the
built files, run `./mushaf build --out DIR` before and after and compare the two trees byte for byte.
