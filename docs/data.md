# The files under `data/`

This is the schema reference for every tracked file under `data/`: what each file holds, where it comes from, which code
reads it, and what its fields mean. Qirāʾāt terms (uṣūl, farsh, wajh, rāwī, taḥrīr, khulf, aṣl …) are explained in
[the glossary](glossary.md).

The engine is `mushaf_model/` (`mushaf_model.api.Mushaf`). `mushaf_core/` is the shared base (spine, paths, ruwāt, YAML, text, verse counts, farsh features). The page renderer is `render/`. The
builders that write most of these files are in `pipeline/`. The checks are in `checks/`.

## Overview

| File | Holds | Source / built by | Read by |
|---|---|---|---|
| `statements/*.yaml` | The model's statements layer ([usul-model.md §5.4](usul-model.md#54-statements)): each rāwī's values per rule key and selector, the keys, the case names, the lemmas, the place tags, the word lists of the tags' patterns, the idghām kabīr and ṣaghīr letter tables | edited by hand, citing the page; checked by `python3 -m mushaf_model.validate` | `mushaf_model/statements.py`, `base.py` (`tags.yaml`), `patterns.py` (`lexicon.yaml`), `idgham.py` (`kabir_letters.yaml`, `saghir_letters.yaml`), `records.py` (`cases.yaml`), `pipeline/farsh_books.py` |
| `relations/*.yaml` | The model's relation layer ([usul-model.md §5.5](usul-model.md#55-the-relation)): implications (allowed tuples over statement keys and stop derivations), equalities (`tied`, the ties, budur 65), the empty sources scaffold | edited by hand, citing the page; checked by `python3 -m mushaf_model.validate` | `mushaf_model/relations.py` |
| `tahrir/budur.yaml`, `tahrir/dabba.yaml` | Taḥrīr statements from al-Budūr and al-Ḍabbāʿ (candidates, not enforced) | built once by a model reader; the builder is gone | the model's records attach `budur.yaml`'s rows to results; nothing reads `dabba.yaml` |
| `farsh_books/SSS.yaml` | The farsh per sūrah: places, options, readers | al-Wāfī, al-Īḍāḥ farsh chapters; `farsh_books.combine` | the model (farsh source) |
| `farsh_text/SSS.yaml` | The written text of each farsh option, readers grouped by text | `python3 -m pipeline.farsh_text build` | the model |
| `farsh_edits/SSS.yaml` | Hand corrections to the farsh: a place's text, its statements, or no place | edited by hand or with the farsh editor, citing the page; applied last by both builds above | `farsh_books.combine`, `farsh_text` build |
| `labels.yaml` | Per rule table: its `what` and the Arabic and English label of each of its wujūh, for the options catalogue ([below](#labelsyaml)) | hand-maintained | `render/pack.py` (`catalogue`) |
| `counts.yaml` | ʿAdd al-āy: where the seven verse counts differ | *Nafāʾis al-Bayān*, al-Dānī's *al-Bayān*; `python3 -m pipeline.counts build` | the model (the `ras_ay:<count>` tags of `mushaf_model/base_tags.py`), `render/numbering.py`, `checks/counts.py` |
| `spine/slots.yaml` | Word slots some ruwāt add to or drop from Ḥafṣ's text | hand-maintained, found by `checks/spine.py` | the model (spine projection) |
| `readers.yaml` | How al-Budūr names the ruwāt (Arabic name → ids) | hand-maintained | extraction prompt (`pipeline/prompt.md`), `web/scripts/assets.mjs`, tests |
| `corrections/futuh_print_errors.yaml` | Confirmed typesetting errors in al-Futūḥ's print | hand-maintained | `checks/futuh/rows.py` |
| `kfgqpc_explained.yaml` | KFGQPC differences that are not errors | hand-maintained | `checks/api.py`, `checks/usul_debt.py` |
| `usul_problems.yaml` | Documented uṣūl problems: a register of known faults (most entries describe faults of the old engine and its tables, all but one fixed) | hand-maintained; `python3 -m pipeline.usul_problems` validates | `pipeline/usul_problems.py`, `tools/check.py` |
| `layout/madinah15.json` | Line breaks of the 15-line Madinah muṣḥaf, as slot ranges | DigitalKhatt; `python3 -m render.lines build` | renderer (`render/lines.py`, `page.py`, `pack.py`) |
| `layout/numbering.yaml` | Each rāwī's āyah numbering count and overrides | hand-maintained; `python3 -m render.numbering check` proves it | renderer (`render/numbering.py`) |
| `layout/signs.json` | Ḥizb and sajdah sign places per KFGQPC print | `python3 -m render.marks build` | renderer (`render/marks.py`) |
| `layout/ruku_indopak13.json` | Rukūʿ places of a 13-line Indo-Pak print | `python3 -m render.ruku build` | renderer (`render/ruku.py`, `ruku_marks.py`) |

The uṣūl tables the books give (one file per category) are not in the tree: `statements/` holds what a rāwī reads, with
the pages.

### Which files make a reading

- **Live inputs of a reading** (`mushaf_model.api.Mushaf.read`): `statements/`, `relations/`, `spine/slots.yaml`,
  `farsh_books/`, `farsh_text/`, `counts.yaml`. `tahrir/budur.yaml` is attached to results as notes; it changes no text.
  `Mushaf.places` comes from the place statements of `statements/place_wujuh.yaml`.
- **Renderer inputs**: `layout/`, `labels.yaml` (catalogue only), plus everything the engine reads.
- **Check-only registers**: `kfgqpc_explained.yaml`, `usul_problems.yaml`, `corrections/futuh_print_errors.yaml`. They
  decide what a check counts as open and never change a reading.
- **Reference only**: `readers.yaml` (extraction prompts, the web asset script and tests), `tahrir/dabba.yaml`.

### Inputs outside `data/` (gitignored)

| Path | What | Built by | Needed by |
|---|---|---|---|
| `sources/spine/hafs.jsonl` | The Ḥafṣ word spine: one JSON line per word, āyah end and rubʿ sign (`{"id", "kind", "clusters": [{"id", "cps"}]}`) | `python3 -I tools/fetch_sources.py`, then `python3 tools/build_spine.py` (from KFGQPC's `UthmanicHafs_v2-0.zip`) | everything; `mushaf_core/spine.py` raises `FileNotFoundError` without it |
| `sources/kfgqpc/mirror/*/` | KFGQPC's eight printed riwāyāt (text, fonts) | `tools/fetch_sources.py` (`tools/sources.tsv`) | `checks/api.py`; the `render.numbering` and `render.marks` builds |
| `books/` | Local copies of the books, read page by page with `tools/book.py` | `tools/fetch_books.py` (`tools/books.tsv`) | pipeline and checks, not the engine |
| `sources/indopak13/complete_quran_13line.pdf` | The 13-line scan | supplied by hand | `render.ruku build` only |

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

**Cite strings.** `"<book slug> <page>"`: `"wafi 94"`, `"idah 110"`, `"dabba 201-202"`. Pages are file pages of the
local copies, which equal the printed pages. The slugs are in `tools/books.tsv`: `wafi`, `idah`, `budur`, `ghayth-1`,
`ghayth-2`, `dabba`, `buhur`, `faraid`, `bayan`, `murshid`. Registers may also cite `KFGQPC`, `STATUS <date> …` or
`build/…` (`pipeline/usul_problems.py` `CITE`). A statement's `source` holds free text (pages not shown in the packs).

**Wajh names.** A statement's values are wajh ids (`qasr`, `tawassut`, …), the first being the rāwī's default (the
book's preferred one). The values a key takes are its `values` in `statements/keys.yaml`; `labels.yaml` gives their
Arabic and English labels. `relations/` and `tahrir/dabba.yaml` use the same ids.

**Choice keys.** A key is a name in `statements/keys.yaml` (`munfasil`, `imala_ya`, `hamzatayn_madmumah`). A key
`key@slot` (`lin_hamz@7:20:10`) is that key at one place, where the values there differ from what the rāwī reads
elsewhere (`mushaf_model/statements.py`).

**Hand-edited files.** `statements/` and `relations/` are edited by hand; their headers say so. `python3 -m mushaf_model.validate` checks them.

---

## `tahrir/budur.yaml` and `tahrir/dabba.yaml`

Taḥrīr statements a model read from the books, kept as candidates for `relations/`; nothing enforces them.
`dabba.yaml` has 225 rows from al-Ḍabbāʿ, *Sharḥ Itḥāf al-Bariyyah* (pp. 153-296); `budur.yaml` has 69 rows from
al-Budūr's places (pp. 15-75). Both were written once by a model reader (the builder is gone). The model's records put al-Budūr's rows on `Word.tahrir` by slot; nothing reads `dabba.yaml`.

A `budur.yaml` row has `place` (slot ids, `[]` for a general statement), `readers`, `khulf`, `reading` (the book's
words), `condition` (`null` \| `wasl` \| `waqf`), `cite` (`budur <page>`), `quote` (`{page, at, len}`: character
offsets of the statement in the page text) and `status` (`checked`: from reviewed pages \| `extracted`: one model
reading). A `dabba.yaml` row (`kind`: combination, restriction, place; `condition`: wasl, waqf, start, junction; `source`: commentary, verse, footnote):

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
| `note`, `cite`, `quote`, `status` | | as in `budur.yaml`; every `status` is `extracted` | yes |

```yaml
- place: []
  readers:
  - qalun
  - duri_abuamr
  khulf: []
  reading: بمد المنفصل ثلاث حركات تعين في المتصل مده كذلك
  condition: null
  cite: budur 18
```

## `farsh_books/SSS.yaml`

The farsh (word-by-word differences) of one sūrah from the farsh chapters of al-Wāfī and al-Īḍāḥ; `SSS` is the
zero-padded sūrah number, 001-114 exist. Model readers write rows per page (`pipeline/prompt_farsh.md`, checked by
`pipeline.farsh_books validate`) and `farsh_books.combine` combines them into this file. This is the model's farsh source. The file is built, never
edited by hand: a fix goes in the rows, `pipeline/farsh_fixes.py` (a remark in its `NOTES`, written above the entry)
or [`farsh_edits/SSS.yaml`](#farsh_editssssyaml) (shown as `# edited in …` above the entry); `python3 -m
pipeline.farsh_books stale` lists any built sūrah whose file `combine` no longer makes.

An entry is one place:

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `place` | list of slot ids | the words the entry covers (a recurring word lists each place) | yes |
| `words` | str | Ḥafṣ's text of the first six slots, for the human reader | yes |
| `where` | `here` \| `all` \| `listed` | this place / wherever the word occurs / the places the book lists | yes |
| `options` | list | the readings (below); together they name all twenty | yes |
| `usul` | mapping rāwī → `"<table>: <case>"` | ruwāt left as Ḥafṣ here because an uṣūl table gives their reading; `<table>` is a `table` of `statements/keys.yaml`, `<case>` the name `statements/cases.yaml` or a listed statement's `case` gives (`pipeline/farsh_books.py` `usul_row`; `tools/check.py` checks the table) | no |

An option:

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `readers`, `khulf` | lists of rāwī ids | who reads it; those of them who also have another option here | yes |
| `reading` | str | the book's words for the reading | yes |
| `cite`, `book` | str, `wafi` \| `idah` | page; the book (absent on `from: implied` options) | yes |
| `base` | bool | `true`: Ḥafṣ's reading, the muṣḥaf's own text | no |
| `as_asl` | list of rāwī ids | Durrah ruwāt added because they read as their aṣl | no |
| `implied` | list of rāwī ids | ruwāt no row names, added to Ḥafṣ's option (read as Ḥafṣ) | no |
| `from` | `implied` | an option made for unnamed ruwāt when Ḥafṣ is not named | no |
| `recurs` | bool | from a "wherever it occurs" row of another sūrah | no |

```yaml
- place: ['2:10:12']
  words: يَكۡذِبُونَ
  where: here
  options:
  - readers: [shuba, hafs, khalaf_an_hamzah, khallad, abul_harith, duri_kisai, ishaq, idris]
    khulf: []
    reading: بتخفيف الذال وفتح الياء
    cite: wafi 200
    book: wafi
    as_asl: [ishaq, idris]
    base: true
```

## `farsh_text/SSS.yaml`

The text of each farsh word as each group of ruwāt reads it, before their uṣūl (the engine applies those). One file per
sūrah that has a farsh place (105 of the 114). Model writers produce the cases (`pipeline/prompt_farsh_text.md`); `python3 -m pipeline.farsh_text build`
writes the file, with `farsh_edits/SSS.yaml` applied last; it is never edited by hand. The engine reads it through `mushaf_model/span.py` and `variants.py`;
`mushaf_core/farsh_features.py` defines and checks the features.

The file maps slot id → entry: `hafs` (Ḥafṣ's word), `case` (the writer's case key, `k004`, from `farsh_text pack`),
`status` (`written`: one model's writing, not reviewed; `edited`: from `farsh_edits`) and `groups`, one per distinct
text. A text keeps Ḥafṣ's
letters (the rasm, ruled 2026-12-04): a vowel, madd or hamzah change is shown with small marks (مُوَلَّىٰهَا), a letter
the muṣḥaf adds or drops only at a slot listed in `pipeline/farsh_rasm.py`; `python3 -m checks.farsh_written` checks
this and that each letter a reading names carries its mark:

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `text` | str | the word as these readers read it, in the spine's encoding | yes |
| `readers`, `khulf` | lists of rāwī ids | who reads this text; those of them who also have another group | `readers` |
| `base` | bool | the group that holds Ḥafṣ | one per entry |
| `from` | list of str | the `farsh_books` options it realises: `"<SSS>#<entry index> <cite>: <reading>"` | yes |
| `feature` | `{name, at, of, into}` | a difference the letters cannot show: `name` `ishmam` (with `of`, `into`), `ikhtilas`, or `imala` / `taqlil` (the degree of the imālah sign the letter at `at` writes, U+065C or U+06EA: one sign for both; 12:19:8, 2026-12-17); `at` is a cluster index (`mushaf_core.text.clusters`). The group's key, and so its `farsh:<slot>` choice value, is `text +name@at` (`group_key`); a choice given as the bare text reads the first group with that text | no |
| `wanted` | str | what the stored text still lacks (a change in a neighbouring word) | no |
| `note` | str | the writer's remark | no |

```yaml
'2:9:6':
  hafs: يَخۡدَعُونَ
  case: k004
  status: written
  groups:
  - text: يُخَٰدِعُونَ
    readers:
    - qalun
```

## `farsh_edits/SSS.yaml`

Hand corrections to the farsh of one sūrah (decided 2026-12-06). Both builds apply them last, so
a correction survives every rebuild from the model rows: `farsh_books.combine` (a place's statements, or no place) and
the `farsh_text` build (the texts). `pipeline/farsh_edits.py` reads and checks them; its docstring is the full
reference. The farsh editor (`.venv/bin/python tools/editor.py`, [README](../README.md#contributing)) writes this file
from forms; by hand, the commands are:

```bash
python3 -m pipeline.farsh_edits show 9:19:2   # the place as the built files have it, as each kind of edit to copy
python3 -m pipeline.farsh_edits apply 9       # rebuild data/farsh_books/009.yaml and data/farsh_text with the edits
python3 tools/check.py                        # what the edit changes in every rāwī's reading
```

The file is a list of edits. Every edit has `at` (a slot id, quoted or not, or a list of slots) and `note` (why, with
the pages; in English, since the repo is public), and exactly one of:

| Key | Kind | Meaning |
|---|---|---|
| `text` | a text is wrong | mapping readers → the word as they read it. The readers are exactly a group of the place's texts other than Ḥafṣ's (as `show` prints them); its statements stay |
| `options` | the place is wrong | its statements, replacing every entry the rows give the slot: `readers` (rāwī ids or qāriʾ names; `rest`: everyone no other option names), `khulf`, `reading` (the book's words, short), `cite` (`wafi 200`), and `text` (with `feature` where the letters cannot show it) for every option but Ḥafṣ's, or for none (a writer fills them in). With texts, each rāwī is in one option, or in several with khulf. A rāwī with khulf is in two options or more |
| `remove: true` | there is no farsh here | the slot leaves every entry; `cite` is the page that shows it |

A text keeps Ḥafṣ's letters and is checked as a writer's is. An edit with a problem (an unknown name, a slot off the
spine, a rāwī with no reading, a text the checks refuse) stops `apply` and is a problem in `tools/check.py`.

```yaml
# Ibn Wardān's سقاة on Ḥafṣ's letters: idah 269, budur 134
- at: '9:19:2'
  note: ḍammah on the sīn, the yāʾ not read; on the rasm, the yāʾ with the round zero …
  text:
    ibn_wardan: سُقَايْةَ
```

## `counts.yaml`

ʿAdd al-āy: the places where the seven verse counts (`madani1`, `madani2`, `makki`, `basri`, `dimashqi`, `himsi`,
`kufi`; `mushaf_core/counts.py` `COUNTS`) disagree on a verse end. The spine is in the Kūfī numbering, so agreed ends
have no entry. Main source *Nafāʾis al-Bayān* (`faraid`), second witness al-Dānī's *al-Bayān* (`bayan`). Built by
`python3 -m pipeline.counts build` from readers' files in `pipeline/out/counts/`. The engine uses it to place the
ruʾūs al-āy of the eleven sūrahs for imālah (the `count` statement and `mushaf_model/base_tags.py`); the renderer numbers āyāt by it
(`render/numbering.py`); `checks/counts.py` checks it.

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

Terminology: how al-Budūr names the ruwāt (its terms page, p. 11), as Arabic name → list of rāwī ids, in three
sections: `qurra` (a qāriʾ's name, meaning both his ruwāt), `ruwat` (one rāwī's names) and `groups` (group names).
Other books use names differently (a bare خلف means different ruwāt in al-Budūr and al-Futūḥ), so this file is
al-Budūr's only. It is the reference for the extraction prompt (`pipeline/prompt.md`); `tests/test_pipeline.py`
checks that every id is a real rāwī. No module loads it at run time.

```yaml
qurra:   # a qāriʾ's name means both his ruwāt
  نافع: [qalun, warsh]
```

## `corrections/futuh_print_errors.yaml`

Typesetting errors in al-Futūḥ's print, each confirmed against the page (one entry). `checks/futuh/rows.py`
applies them when it loads al-Futūḥ's rows. Fields: `row` (al-Futūḥ row id, `v1-p057-r13`: volume, page, row),
`printed` (the word as printed), `read` (as it should read), `where` (slot and page in words), `why`, `confirmed`.

```yaml
- row: v1-p057-r13
  printed: "لَّهُمۡ"
  read: "لَهُمۡ"
```

## Check registers

These files tell a check which of its findings are already explained. They never change a reading.

### `kfgqpc_explained.yaml`

Words where the engine's text differs from KFGQPC's print for a reason that is not an error in the data or the
engine (33 groups). `checks/api.py` `explained()` reads it into `(rāwī, slot) → group id` and counts those words as
explained rather than open; `checks/usul_debt.py` sets them aside too. There are no
patterns: a word not listed stays open. A group has `id`, `reason` (why the print differs), `cite`, `words` (the
number of pairs listed) and `ruwat` (rāwī → list of slot ids).

```yaml
- id: hamzatayn_kal_ibdal_on_alif
  cite: wafi 96
  words: 158
  ruwat:
    bazzi:
    - '2:13:13'
```

### `usul_problems.yaml`

The register of uṣūl problems (54 entries, one open; most describe faults of the old engine's tables, found while entering the farsh). An uṣūl problem found while entering the farsh is recorded here. An `open` or `ruled` entry covers its (rāwī, slot) pairs; a `fixed` entry covers nothing. `python3 -m pipeline.usul_problems` validates and lists it.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | unique, snake_case | yes |
| `status` | `open` \| `ruled` \| `fixed` | state | yes |
| `category` | str | a statements table (`statements/<table>.yaml`), or `engine` | yes |
| `slots` | list of slot ids | the places; `[]` if none yet | yes |
| `ruwat` | list of rāwī ids, or `[all]` | whom it concerns | yes |
| `engine`, `page` | str | what the engine reads; what the page or KFGQPC says | yes |
| `cite` | list | pages; each must match `CITE` | yes |
| `found` | str | how and when it was found | yes |
| `ruling`, `commit` | str | the ruling and its date; the fixing commit | when `ruled`; when `fixed` |
| `fix` | str | what was changed (14 entries; not in the validator's field list) | no |
| `note` | str | remark | no |

```yaml
- id: jaa_al_ishba_spelling
  status: open
  category: hamzatayn_kalimatayn_muttafiq
  slots: ['15:61:2', '15:61:3', '54:41:2', '54:41:3']
  ruwat: [warsh, qunbul]
```

## `layout/`

Page data for the renderer, keyed by spine slot ids. None of it is a reading.

### `layout/madinah15.json`

The line breaks of the 15-line Madinah muṣḥaf, 604 pages, from DigitalKhatt's per-line text (`digitalkhatt-js`, MIT,
commit pinned in the file and in `tools/sources.tsv`), parsed as text. Only slot ids, line types and widths are stored,
no text. Built by `python3 -m render.lines build` (proof in `build/lines_proof.json`); loaded by `render.lines.load()`
for `render/page.py` and `render/pack.py`.

Top level: `layout` (`madinah15`), `source` (`{repo, commit, files, licence}`), `note`, `pages` (`[{page, lines}]`).
A line has `type` (`text` \| `surah_header` \| `basmalah`); a `text` line has `first` and `last` (slot ids); a header
or basmalah line has `surah` (int); `width` (float below 1, on 31 lines) means the line is justified to that fraction
of the full width and centred.

```json
{"page": 3, "lines": [{"type": "text", "first": "2:6:1", "last": "2:6:9"}, {"type": "text", "first": "2:6:10", "last": "2:7:7"}]}
```

### `layout/numbering.yaml`

Each rāwī's āyah numbering on the page. By the rule of 2026-12-03 it follows the count KFGQPC's print of that
riwāyah uses. Hand-maintained; `python3 -m render.numbering check` derives the counts from the prints and compares
(`derive` prints the overrides the file should hold). Read by `render/numbering.py`. Display only: the count the
engine uses for imālah is the `count` statement's (`statements/`).

| Key | Type | Meaning |
|---|---|---|
| `ruwat.<rawi>.count` | count id | a count of `counts.yaml` (its default side at a khulf place) |
| `.source` | `{file, derived}` | the KFGQPC print (path under `sources/`) and how the count was derived (eight ruwāt) |
| `.ruling` | `none` | no print, no ruling yet: the Kūfī numbering (twelve ruwāt) |
| `.overrides[]` | `{slot, word, end, kind, reason}` | khulf places where the print takes the other side; `end: true` = a verse ends after the slot |
| `.known_differences[]` | `{slot, word, count_slot, print, count}` | where the print differs from its count without a khulf: reported, not followed |

```yaml
  bazzi:
    count: makki
    source:
      file: kfgqpc/mirror/bazzi/BazziData_v07.json
```

### `layout/signs.json`

Ḥizb (U+06DE), sajdah (U+06E9) and sajdah-overline (U+06E4) places in KFGQPC's eight prints, mapped onto the spine.
Built by `python3 -m render.marks build` (proof in `build/signs_proof.json`); read by `render/marks.py`. Top level:
`about`; `prints` (print file → `{hizb, sajdah, overline}`: slot lists of the word the ḥizb sign stands before, the word
the sajdah sign follows, the words under the line); `ruwat` (rāwī → `{print, own}`: whose places he takes; `own:
false` means he has no print and takes Ḥafṣ's).

```json
{"print": "kfgqpc/mirror/hafs/hafsData_v18.json", "own": false}
```

### `layout/ruku_indopak13.json`

The 558 rukūʿ places of a 13-line Indo-Pak print (a private scan, 2026-12-03). A vision model read each page;
the readings were checked against the print's own counts and numbering, and the rejected ones looked at again. Built
by `python3 -m render.ruku build`; `render.ruku check` re-runs the checks with only the spine. Read by `render/ruku.py`
and `render/ruku_marks.py` (an optional mark set of the page view, off by default).

| Key | Type | Meaning |
|---|---|---|
| `about`, `how_marked` | str, mapping | field descriptions; how the print marks a rukūʿ |
| `source` | mapping | the PDF: `file`, `pages`, `sha256`, `zip_sha256`, `title_page`, `colophon`, `numbering_notes`, `not_established` |
| `surahs[]` | `{surah, ayat, rukuat, other_number, page, line}` | each sūrah's header band |
| `ruku[]` | `{end, word, in_surah, in_juz, juz, ayat, page, line}` | one per rukūʿ: `end` is `"surah:ayah"` in the print's numbering, `word` the slot of that āyah's last word, `in_surah`/`in_juz` the margin numbers (`in_juz` may be null), `ayat` the printed āyāt count, `page`/`line` the PDF page and line (1-13); 3 entries add `text_sign` |
| `known[]` | `{check, key, page, line, what}` | print peculiarities kept as printed |
| `corrections[]` | `{page, line, field, read, printed, how}` | readings corrected against the scan |
| `reader_notes[]` | `{page, note}` | the readers' remarks per page |

```json
{"end": "1:7", "word": "1:7:9", "in_surah": 1, "in_juz": null, "juz": 1, "ayat": 7, "page": 2, "line": 12}
```

## `statements/`

The statements layer of the model ([usul-model.md §5.4](usul-model.md#54-statements)). Edited by hand, citing the
page; `python3 -m mushaf_model.validate` checks it (below). Read by the resolver, `mushaf_model/statements.py`. A
statement holds no description or quote of a book: its id, rule, selector, values and cite. Arabic appears only as a
selector (`where.lemma`, the keys of `lemmas.yaml`), one Qurʾānic word each, in the case names of `cases.yaml`, and in
`lexicon.yaml`'s, `kabir_letters.yaml`'s, `saghir_letters.yaml`'s and `zaid_letters.yaml`'s word and letter lists.

`<table>.yaml` (one per rule table some key reads), `place_wujuh.yaml`, `fixed.yaml`: a list of statements.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | the choice key: a key (`badal`), or a template, `{key}` (the key asked) and `{key}@{place}` (`<key>@<slot>` where the values differ, as a set, from what the rāwī reads there without it: `mushaf_model/statements.py`) | yes |
| `rule` | str | a key a rule asks (`keys.yaml`), or `table:<name>`: every key whose `listed` is that table | yes |
| `kind` | str | `case` (a table case), `listed` (a listed entry), `place` and `elsewhere` (a rāwī's wujūh at one named place, and at the key's other places), `extra` (an option or kubrā entry with `adds`), `refile`, `count` (the wajh a second count of the ruʾūs al-āy adds), `fixed` (a key with no table case: the first value, as Ḥafṣ; `fixed.yaml`) | yes |
| `where` | map | the selector: `{}` every site; `{place: [slot…]}`; `{lemma: [word…]}` (slots in `lemmas.yaml`); `{tag: [tag…]}` (the word carries one) | yes |
| `when` | map | only with `{edition: kubra}` or `{option: <table>:<id>}` | no |
| `values` | map | rāwī id → values in order (the first is the default); `default` → values for a rāwī it does not name (empty-selector statements only) | yes |
| `as` | list of keys | `refile` only: at these places a key of the table that is not among them is read as the first (the table's own case of the place) | `refile` |
| `own_key` | bool | the place's choice is its own whatever the values (آلآن's lām; Warsh's and Qunbul's places of two hamzahs across words in `place_wujuh.yaml`) | no |
| `cite` | list, or rāwī id → list | book and page the values come from | yes, unless `fixed`, `refile` or `source` |
| `source` | list | pages not shown in the packs, on a statement whose `cite` is empty (two `place_wujuh.yaml` place statements, 2:10:4 and 2:20:17) | no |
| `unread` | map | rāwī id → values the table stated that no key takes: kept for the record, never read (20 statements) | no |
| `case` | str | on a listed statement of `ha_mim_jam`, `hamz_mufrad`, `ya_idafa`, `ya_zaida`: the name of the case it belongs to, as `pipeline/farsh_books.py` writes it in a farsh file's `usul` note | no |
| `cites` | rāwī id → value → list | where a value is cited otherwise than `cite`: a case's per-value cites, `as_hafs` for a rāwī with no profile of the key, the second count's added value (`count`). Read by `mushaf_model/choices.py` for `Mushaf.choices`' cites; no rule reads it. Left to do ([STATUS.md](../STATUS.md), Next steps) | no |

Resolution (`Statements.resolve(rawi, key, slot)`): the statements whose rule is the key or its table and whose selector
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
| `keys.yaml` | key → `table` and `case` (the case statement it reads; `cases.yaml` names it), `listed` (the table whose listed statements apply; null: none), `values` (the values the rule takes; null: any); `hidden`: the conditions under which a multi-valued key is not shown in the packs (`munfasil`: `[stop, hamzatayn_kal]`; `api.HIDE` is built from it, the conditions are `api.HIDDEN_WHEN`); for a choice key, `order`: [group, rank], the place the key is listed in (`Mushaf.prepare`'s `avail`: group 0 detected, 1 added at the stop, 2 listed; the rank its detector's; `class`: the group and rank of the site's letter's `imala:<class>`, a detector's class before `imala_listed`; keys of one word with one rank go by letter), `order_at`: [[condition, [group, rank]], …] for a key ranked by its site, the first condition that holds (`{seg: n}`: the site's segment; `{listed_only: t}`: the rule finds no site of the key on the word once the listed tag `t` is taken off, so the site is the listed place's alone; `{stop_tag: prefix}`: a tag of the site's letter at the stop), `waqf_form: true` for a key of the stop's hamzah, none for a rāwī whose stop forms are his choice there (mushaf_model/choices.py); `record`: what a word's rule record names (mushaf_model/records.py): `table` and `case` (the table and the number of its case in `cases.yaml`), `cases` (a site's own case by name: idgham_kabir's mutaqāribayn), `drawn: false` for a key the text cannot show |
| `cases.yaml` | META (no statements): table → case number → the case's name, the record's `case` that `records.py` and the catalogue show, and the case a farsh reading is held by (`pipeline/farsh_books.py` `usul_row`). Names carry bracketed Arabic examples |
| `kabir_letters.yaml` | META: al-Sūsī's idghām kabīr letter tables read by `mushaf_model/idgham.py`: `mutaqaribayn` (each first letter, the letters it merges into, `scope` all or places, `needs`, `except`; `in_word` the same inside one word, `at: first` for the word's first two letters, merged only when read on from the word before; `stops` the conditions that stop it), `mithlayn` (the stops and rules of two like letters) and `silah` (a merged hāʾ's ṣilah rule) |
| `saghir_letters.yaml` | META: the idghām ṣaghīr across two words read by `mushaf_model/idgham.py` (`find_saghir`): `classes` (each class's last sākin letter, the words it ends, `after`, and the key each letter it meets asks: إذ، قد، the feminine tāʾ، هل وبل، the rāʾ before lām) and `named` (the near pairs the chapter names, and the hāʾ before hāʾ of ماليه هلك, merged only where both words carry the tag `saghir_pair`; at ماليه the idghām also drops the sakt) |
| `zaid_letters.yaml` | META: the zāʾid letters before a hamzah by word form (`waqf.word_form`: a word's letters, its hamzahs on their seats, alif al-waṣl as ٱ, no vowel or sign), read by `mushaf_model/waqf.py` for the stop of Ḥamzah and Hishām. `prefix`: every form whose first letters of و ف ب ل ك س (each with a vowel) stand before a hamzah, `zaid` (form → how many of them are zāʾid, all those written; `cite` for the part) and `root` (form → `{zaid: n, cite}`, fewer than written: a root letter among them, the بئس, سأل, فئة kind); `madd`: every form with a madd letter (wāw after ḍammah, yāʾ after kasrah) before a hamzah, in `zaid` (added between the ʿayn and the lām, the فعيل kind: idghām first) or `asli`. A form not listed is refused by the engine (`Unsupported`), not guessed |
| `place_wujuh.yaml` | statements of kind `place`: a rāwī's wujūh at one named place (six today, seven entries with Qunbul at 33:32; `Mushaf.places` lists them) |
| `fixed.yaml` | statements of kind `fixed`: a key with no table case, read as `values.default`, its first value (Ḥafṣ's), for every rāwī; no cite |
| `lemmas.yaml` | word → the spine slots whose word it is with the hamzah left out, where another table's listed entry writes the hamzah (a listed word Ḥafṣ writes without it) |
| `tags.yaml` | tag → slots: the base words' tags that come from a place list or a table (`mushaf_model/base_tags.py`; `base.KIND` b) |
| `lexicon.yaml` | name → a word list read by the tags' patterns (`mushaf_model/patterns.py` through `base_tags.lexicon`; `base.KIND` c). Each has `cite` (book and page) and its list: `pattern` (a regular expression's text: `root_ha`, `ha_yaa`), `words` (`faala`, `never_mumal`, `iltiqa_arid`: the ʿāriḍ-ḍamm words of iltiqāʾ al-sākinayn; `only_at`: skeleton → the āyāt where the word counts), `openings` (opening → [category, letter index]: `fawatih_letters`) or `entries` ([{category, pattern}]: `word_imala`) |

**The validator** (`python3 -m mushaf_model.validate`; module `mushaf_model/validate.py`, test `tests/test_validate.py`; run
by `tools/check.py` as the stage `statements` whenever `data/statements`, `data/relations` or `mushaf_model` change). It
prints one problem per line and exits 1 when there is one: an unknown key or rule, a value a key cannot take, an
unknown rāwī, a slot not on the spine, a lemma or tag that names nothing, a statement with no cite (kinds `fixed` and
`refile` excepted, and one whose `source` gives its pages), an unknown kind, selector or `when`, and two statements of
equal rank on one site (`statements.Conflict`). In `relations/`: an unknown rāwī or key, an `allowed` row of the wrong
length or with a value its key cannot take, an unknown tag. In `zaid_letters.yaml` (`validate.zaid_problems`, against
every word of the spine and of `farsh_text`): a form with a candidate letter before a hamzah, or a madd letter before
one, that is not listed; a form listed that no word has, or in both lists; a `zaid` count other than the letters
written; a `root` count not fewer than written, or with no cite.

## `relations/`

The relation layer of the model ([usul-model.md §5.5](usul-model.md#55-the-relation)): which statement values a rāwī may
read together. Edited by hand, citing the page; checked by `python3 -m mushaf_model.validate`. Read by
`mushaf_model/relations.py`. A row quotes no book.

`implications.yaml`: one row per allowed set of tuples.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | the row's id | yes |
| `ruwat` | list | the ruwāt it names | yes |
| `over` | list | the positions: `{key, also}` (a choice key; `also`: finer cases that stand for it where the span has not the key itself), or `{waqf: {Hamzah fields}, field}` (the stop form's derivation of the hamzah whose fields match, mushaf_model/waqf.py: its `field`) | yes |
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
| `cite` | list | book and page (`tied`: none) | yes |
| `decision` | str | a tie: its title and date, as in `decisions.md` | no |
| `enforced`, `status` | bool, str | as above | `enforced` |
| `as_base` | bool | on a `tied` row for a finer case: a row written for `b` also binds `a` where the span has not `b` itself (the packs' `as_base`, `Relations.as_base`) | no |

A tie is a row whose `keys` are [follows, leads], `where: {}`, `when: same_values`: `a` follows `b` for those ruwāt
(the reader is offered `b` alone). `tie:qalun_silah_mim` makes Qālūn's ṣilah of the mīm one choice (wafi 51).

`sources.yaml`: `[]`. The scaffold for §5.5's sources (a tree per rāwī ending in book + chain, with attributions); the
ṣughrā has one source per rāwī and none is entered.

Validity (`Relations.check(rawi, selection, scope=…, span=…, offered=…, sites=…, waqf=…)`): a list of `Refusal`s (row, keys,
values), empty when the selection is valid. `scope="reading"` (the default, decided 2026-12-08, [usul-model.md §10](usul-model.md#10-decisions)): an implication binds on the whole
selection; `scope="span"`: only where the span holds every key it names. Equalities bind in the span under either scope.

## `labels.yaml`

The names the options catalogue shows ([packs.md](packs.md)). A map from a rule table (a `table` of `statements/keys.yaml`) to
`what` (one line saying what the table governs) and `wujuh`, a list of `{id, ar, en}`: the Arabic and English label of each wajh id. A
key's labels come from its own table; a wajh id its table does not label is taken from the first other table (in name
order) that labels the same id, then from `LABELS` in `render/pack.py` (empty now); `python3 -m render.pack labels` lists
the wujūh nothing labels. Edited by hand; a new wajh id of a statement needs its label here before the packs are built.

## How to add a wajh by hand

An example of the steps, with a placeholder place: it is not a ruling. The case is a rāwī who reads a second wajh at a
place a listed statement already covers.

1. **Read the page.** `python3 tools/book.py wafi 76` prints the page the statement cites. The wajh and its order come
   from the page, never from memory.
2. **Find the statement.** The key is a name in `statements/keys.yaml` (here `badal`); `grep -n "2:40:2" data/statements/badal.yaml`
   finds the listed statement that holds the place. Its `values` are `rāwī: [wujūh]`, the first being the default.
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
4. **Validate.** `python3 -m mushaf_model.validate` fails on a wajh the key does not take (`'bogus' is not a value of
   table:badal`), an unknown key, rāwī or slot, a statement with no cite, two statements of equal rank on one site, and a value a place or lemma statement states that a statement of its rank shadows (`shadowed`).
5. **See what moved.** `python3 tools/recorded.py check --quick` reads 24 rows; a place those rows do not read needs its
   own: `python3 tools/recorded.py check --rawi warsh --surah 61`. It prints `DIFFERS warsh 61: default, options, stops` and
   the words that differ. Read them against the page; when they are the intended change, `python3 tools/recorded.py take
   --accept --rawi warsh --surah 61` records them (all rows, for a change that reaches every sūrah).
6. **Test.** Add a test that fails without the edit in the module for that behaviour, then `python3 tools/test.py`.

## Not verified

- `ruku_indopak13.json` `ruku[].text_sign` (`false` on 3 entries) and `surahs[].other_number` (stored as printed, "not
  interpreted" per `how_marked`): meaning not verified.
