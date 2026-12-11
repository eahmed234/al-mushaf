# The files under `data/`

This is the schema reference for every tracked file under `data/`: what each file holds, where it comes from, which code
reads it, and what its fields mean. Qirāʾāt terms (uṣūl, farsh, wajh, rāwī, taḥrīr, khulf, aṣl …) are explained in
[the glossary](glossary.md).

The engine is `mushaf_model/` (`mushaf_model.api.Mushaf`, picked by `render/engine.py`; the frozen old engine `mushaf_data/` is
selectable with `--engine old`). The page renderer is `render/`. The
builders that write most of these files are in `pipeline/`. The checks are in `checks/`.

## Overview

"Frozen" means the path is listed in `pipeline/usul_freeze.py` `FROZEN`. A farsh batch (`pipeline.batch`) stops if a
frozen file differs from the base revision.

"Read by" names the old engine's modules (`mushaf_data/`) where the table is read as it is. The model does not read most
of the uṣūl files at run time: it reads the `statements/` and `relations/` generated from them (see below).

| File | Holds | Source / built by | Read by | Frozen |
|---|---|---|---|---|
| `usul/*.yaml` (37) | One uṣūl rule table per category: wujūh, cases per rāwī, listed words and their places, options | al-Wāfī, al-Īḍāḥ; edited by hand, citing the page; `python3 -m pipeline.anchor --write` places listed words | engine (`usul_tables`, `usul`) | yes |
| `categories.yaml` | The category list: which old row names belong to which table | hand-maintained (reviewed 2026-11-26) | engine (`usul_tables.where`), `render/pack.py`, `pipeline/tahrir.py` | yes |
| `profiles.yaml` | The reviewed rāwī × category profiles (the older form of the uṣūl) | hand-maintained, reviewed 2026-11-24 | engine reads only its category names; tests and `checks/futuh` read the rows | yes |
| `place_wujuh.yaml` | Wujūh fixed at one named place | hand-maintained | engine (`Mushaf.places`, `generate`), `checks/futuh` | yes |
| `constraints.yaml` | Taḥrīr: which wujūh of different categories go together | hand-maintained | engine (`constraints.allowed`) | yes |
| `tahrir/budur.yaml`, `tahrir/dabba.yaml` | Taḥrīr statements from al-Budūr and al-Ḍabbāʿ (candidates, not enforced) | `python3 -m pipeline.tahrir build` | engine attaches them to results (`tahrir_index`) | yes |
| `farsh_books/SSS.yaml` | The farsh per sūrah: places, options, readers | al-Wāfī, al-Īḍāḥ farsh chapters; `pipeline.batch` (`farsh_books.combine`) | engine (default farsh source) | no |
| `farsh_text/SSS.yaml` | The written text of each farsh option, readers grouped by text | `python3 -m pipeline.farsh_text build` | engine (`text_index`) | no |
| `farsh_edits/SSS.yaml` | Hand corrections to the farsh: a place's text, its statements, or no place | edited by hand (a person or an agent), citing the page; applied last by both builds above | `farsh_books.combine`, `farsh_text` build | no |
| `farsh/SSS.yaml` (1-7) | **Legacy** farsh table from al-Budūr | `python3 -m pipeline.farsh` | engine only with `farsh="budur"`; two checks; tests | no |
| `counts.yaml` | ʿAdd al-āy: where the seven verse counts differ | *Nafāʾis al-Bayān*, al-Dānī's *al-Bayān*; `python3 -m pipeline.counts build` | engine (ruʾūs al-āy), `render/numbering.py`, `checks/counts.py` | yes |
| `spine/slots.yaml` | Word slots some ruwāt add to or drop from Ḥafṣ's text | hand-maintained, found by `checks/spine.py` | engine (`spine.projection`) | yes |
| `readers.yaml` | How al-Budūr names the ruwāt (Arabic name → ids) | hand-maintained | extraction prompt (`pipeline/prompt.md`), one test | no |
| `corrections/futuh_print_errors.yaml` | Confirmed typesetting errors in al-Futūḥ's print | hand-maintained | `checks/futuh/rows.py` | no |
| `kfgqpc_explained.yaml` | KFGQPC differences that are not errors | hand-maintained | `checks/api.py`, `checks/usul_debt.py`, `pipeline/usul_freeze.py` | no |
| `coverage_explained.yaml` | Coverage items that need no row | hand-maintained | `pipeline/coverage.py` | no |
| `usul_problems.yaml` | Documented uṣūl problems (the freeze register) | hand-maintained; `python3 -m pipeline.usul_problems` validates | `pipeline.batch`, `pipeline.usul_freeze` | no |
| `layout/madinah15.json` | Line breaks of the 15-line Madinah muṣḥaf, as slot ranges | DigitalKhatt; `python3 -m render.lines build` | renderer (`render/lines.py`, `page.py`, `pack.py`) | no |
| `layout/numbering.yaml` | Each rāwī's āyah numbering count and overrides | hand-maintained; `python3 -m render.numbering check` proves it | renderer (`render/numbering.py`) | no |
| `layout/signs.json` | Ḥizb and sajdah sign places per KFGQPC print | `python3 -m render.marks build` | renderer (`render/marks.py`) | no |
| `layout/ruku_indopak13.json` | Rukūʿ places of a 13-line Indo-Pak print | `python3 -m render.ruku build` | renderer (`render/ruku.py`, `ruku_marks.py`) | no |
| `statements/*.yaml` | The model's statements layer ([usul-model.md §5.4](usul-model.md#54-statements)): each rāwī's values per rule key and selector, the keys, the lemmas, the place tags, the word lists of the tags' patterns | generated: `python3 -m mushaf_model.statements_build` from `usul/`, `place_wujuh.yaml` and the engine's constants; never edited | `mushaf_model/statements.py`, `mushaf_model/base.py` (`tags.yaml`), `mushaf_model/patterns.py` (`lexicon.yaml`), `tools/model_parity.py` | no |
| `relations/*.yaml` | The model's relation layer ([usul-model.md §5.5](usul-model.md#55-the-relation)): implications (allowed tuples over statement keys and stop derivations), equalities (`tied`, `ties.yaml`'s rows, budur 65), the empty sources scaffold | generated: `python3 -m mushaf_model.relations_build` from `constraints.yaml`, `ties.yaml` and the old engine's `tied`; never edited | `mushaf_model/relations.py`, `tools/model_parity.py` | no |
| `ties.yaml` | The model's own ties: two choice keys a rāwī reads as one choice, decided after the switch (Qālūn's ṣilah of the mīm, wafi 51) | by hand, one row per decision in `decisions.md` | `mushaf_model/relations_build.py` (→ `relations/equalities.yaml`) | no |

### Which files make a reading

- **Live inputs of a reading, in the model** (`mushaf_model.api.Mushaf.read`): `statements/`, `relations/`,
  `place_wujuh.yaml`, `spine/slots.yaml`, `farsh_books/`, `farsh_text/`, and from `usul/` the table `idgham_kabir.yaml`
  as it is. `tahrir/budur.yaml` is attached to results as notes; it changes no text. `statements/` and `relations/` are
  generated from `usul/`, `categories.yaml`, `profiles.yaml`'s category names, `place_wujuh.yaml`, `constraints.yaml`,
  `counts.yaml`, `ties.yaml` and the old engine's constants, so a change to one of those reaches a reading only after
  the two builds are rerun (`--check` says if they are stale).
- **Live inputs of the old engine** (`mushaf_data` `Mushaf.read`): `usul/`, `categories.yaml`, the category names in
  `profiles.yaml`, `place_wujuh.yaml`, `constraints.yaml`, `counts.yaml`, `spine/slots.yaml`, `farsh_books/`,
  `farsh_text/`; `tahrir/` as notes.
- **Renderer inputs**: `layout/`, plus everything the engine reads.
- **Check-only registers**: `kfgqpc_explained.yaml`, `coverage_explained.yaml`, `usul_problems.yaml`,
  `corrections/futuh_print_errors.yaml`. They decide what a check counts as open and never change a reading.
- **Reference only**: `readers.yaml` (extraction prompts and one test).
- **Legacy**: `farsh/` (al-Budūr's farsh, sūrahs 1-7). Only the old engine reads it, with `Mushaf(farsh="budur")`; the
  default is `"books"` (`mushaf_data/api.py` `FARSH_SOURCES = {"books": "farsh_books", "budur": "farsh"}`). Some
  headers still call `data/farsh` the farsh store (`spine/slots.yaml`); read that as `farsh_books`.

### Inputs outside `data/` (gitignored)

| Path | What | Built by | Needed by |
|---|---|---|---|
| `sources/spine/hafs.jsonl` | The Ḥafṣ word spine: one JSON line per word, āyah end and rubʿ sign (`{"id", "kind", "clusters": [{"id", "cps"}]}`) | `python3 -I tools/fetch_sources.py`, then `python3 tools/build_spine.py` (from KFGQPC's `UthmanicHafs_v2-0.zip`) | everything; `mushaf_data/spine.py` raises `FileNotFoundError` without it |
| `sources/kfgqpc/mirror/*/` | KFGQPC's eight printed riwāyāt (text, fonts) | `tools/fetch_sources.py` (`tools/sources.tsv`) | `checks/api.py`; the `render.numbering` and `render.marks` builds |
| `books/` | Local copies of the books, read page by page with `tools/book.py` | `tools/fetch_books.py` (`tools/books.tsv`) | pipeline and checks, not the engine |
| `sources/indopak13/complete_quran_13line.pdf` | The 13-line scan | supplied by hand | `render.ruku build` only |

## Conventions that span files

**Slot ids.** A word is `"surah:ayah:word"`, all 1-based, in Ḥafṣ's text and the Kūfī numbering (`"2:9:6"`): the
spine's id. A word some ruwāt add after a Ḥafṣ word has a letter suffix (`"9:100:17a"`, see `spine/slots.yaml`). In
`hafs.jsonl` a rubʿ sign is `surah:ayah:0`. In YAML a slot id is quoted where it would otherwise parse as a YAML 1.1
base-60 number (`'2:13:13'` is quoted, `2:235:10` is not); both load as strings.

**Rāwī ids.** The twenty ids of `mushaf_data/ruwat.py` `RUWAT`, in the order of the qurrāʾ: `qalun warsh bazzi
qunbul duri_abuamr susi hisham ibn_dhakwan shuba hafs khalaf_an_hamzah khallad abul_harith duri_kisai ibn_wardan
ibn_jammaz ruways rawh ishaq idris`. The first fourteen (`SEVEN`) are the Shāṭibiyyah's, covered by al-Wāfī; the last
six are the Durrah's, covered by al-Īḍāḥ. `QARI` maps each qāriʾ to his two ruwāt. Reader lists in the data are in
`RUWAT` order.

**Cite strings.** `"<book slug> <page>"`: `"wafi 94"`, `"idah 110"`, `"dabba 201-202"`. Pages are file pages of the
local copies, which equal the printed pages. The slugs are in `tools/books.tsv`: `wafi`, `idah`, `budur`, `ghayth-1`,
`ghayth-2`, `dabba`, `buhur`, `faraid`, `bayan`, `murshid`. Registers may also cite `KFGQPC`, `STATUS <date> …` or
`build/…` (`pipeline/usul_problems.py` `CITE`). A few older fields hold free text (`place_wujuh.yaml` `source`).

**Wajh names.** Each uṣūl table declares its wujūh as `wujuh: [{id, ar, en}]`. The engine's own list per category is
`mushaf_data/usul.py` `WUJUH` (finer cases share their parent's list: `mushaf_data/cases.py` `SUBCATS`). When the
engine reads a table it keeps only the wajh ids `WUJUH` knows for that category. **The first wajh listed for a rāwī
is his default** (the book's preferred one). `constraints.yaml`, `place_wujuh.yaml` and `tahrir/dabba.yaml` use the
same ids.

**Category keys.** A category id is a `usul/` table name (`munfasil`) or an engine category inside one (`imala_ya`,
`hamzatayn_madmumah`). `mushaf_data/usul_tables.py` `where()` maps each engine category to `(table, case index)`. A
key `cat@slot` (`lin_hamz@7:20:10`) is that category at one place; `constraints.yaml` uses it, and `Mushaf._key`
builds such keys.

**Generated files.** A file whose header says "Generated by …" is rewritten by its builder. Fix the input and
rebuild; do not edit it by hand.

---

## `usul/*.yaml`

One file per uṣūl category (37), each giving the rule for all twenty ruwāt, from the uṣūl chapters of al-Wāfī (the
seven) and al-Īḍāḥ (the three). They were built once from the model rows (2026-11-26); since 2026-12-05 they are the
source and are edited directly, by review, citing the page (a change is a thaw: extraction.md §3). After changing a
listed entry's words, `python3 -m pipeline.anchor --write` recomputes its places (and rewrites nothing else). The engine reads them through `mushaf_data/usul_tables.py` (`tables()`, `profiles()`, `listed_at()`,
`extras()`); `idgham_kabir.yaml`'s extra blocks are read by `mushaf_data/usul.py`.

Top level:

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `category` | str | the table id, same as the file stem | yes |
| `what` | str | one-line description | yes |
| `wujuh` | list of `{id, ar, en}` | the table's wajh vocabulary | yes |
| `cases` | list | the rule's cases (below); code refers to cases by index or name prefix, so order matters | yes |
| `listed` | list | words the books name, with their places (below); may be `[]` | yes |
| `options`, `kubra` | list | extras (below): ikhtilāf views offered as options (6 files), other ṭuruq for the kubrā edition (4 files) | no |
| `notes`, `filled_notes` | list of str | how slots were read; an answered question ends "— answered: …"; `filled_notes` from the fill step of 2026-11-26 | yes |
| `status` | str | `merged 2026-11-26` | yes |
| `questions` | list of `{id, q, from}` | open questions for a ruling (`iltiqa_sakinayn`) | no |
| `disagreements` | list of `{table, category, case, rawi, reviewed, kept, why}` | where the reviewed profile was kept over the table (2 files) | no |
| `order_exception` | str | the one place where the default is not the book's first wajh (`hamzatayn`) | no |
| `mithlayn`, `mutaqaribayn`, `silah` | mapping | idghām kabīr letter rules (stops, letter pairs, scope), read by `mushaf_data/usul.py` (`idgham_kabir` only) | no |

A case (`cases[]`) has `case` (str: its name; many start with an engine category and a colon, `"imala_ra: …"`,
which `where()` matches by prefix), `ruwat` (rāwī id → slot, all twenty in practice), and optional `note` and `cite`.
A rāwī slot:

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `wujuh` | list of wajh ids | his wujūh, default first | yes |
| `cite` | list of cite strings | pages that state it | yes |
| `via` | str | how a slot no row states was filled (below) | no |
| `option` | bool | an ikhtilāf the app offers as a setting | no (2 slots) |

`via` values in the files: `asl`, `asl_unstated` (a Durrah rāwī reads as his aṣl, al-Īḍāḥ pp. 40-43); `as_hafs` (no
row states it; read as Ḥafṣ, ruled 2026-11-26); `as_wasl`, `wasl` (a stop read as in waṣl); `reviewed` (kept from the
reviewed profile, see `disagreements`); `model_qalun`, `model_yaqub` (read as Qālūn's / Yaʿqūb's; labelled كقالون /
كيعقوب on the review sheet of 2026-11-26). The engine does not read `via`; it uses it only as a cite when `cite` is empty.

A listed entry (`listed[]`): words the book names one by one, with the slots `pipeline/anchor.py` found for them.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `words` | list of str | the book's words or phrases, as in the book | yes |
| `case` | str | the case it belongs to (a `cases[].case` name or its prefix) | yes |
| `ruwat` | mapping rāwī → list of wajh ids | the wujūh at these words; a rāwī not named falls to the table case | 408 of 416 |
| `cite` | list | pages | yes |
| `anchor` | `all` \| `some` \| `none` | whether every form, some, or none matched Ḥafṣ's text | yes |
| `places` | list of slot ids | the matched slots, `[]` when flagged. The engine reads these, never the bare words | yes |
| `unanchored` | list of str | forms that matched nothing (when `anchor` is not `all`) | no |
| `flag`, `candidates` | str, list of slot ids | why the places cannot be told from the entry; its matches, which nothing reads as places | no |
| `note`, `place` | str | remarks; a sūrah or āyah named here narrows the anchoring | no |
| `why`, `via`, `per_surah`, `round2`, `usul_debt`, `kisai_ruus`, `ruling` | str / mapping | review notes | no |

An extra (`options[]`, `kubra[]`), checked by `usul_tables.extras()`:

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | addressed as `<table>:<id>`, e.g. `Mushaf(options=("basmalah:arba_zuhr",))`; must be unique | yes |
| `about`, `reads` | str | what it concerns; the reading in words | yes |
| `ruwat` | list of rāwī ids | whom it applies to; must be known ids | yes |
| `cite` | list | pages | yes |
| `adds` | `{category, wujuh}` | wujūh it adds to an engine category (must be in `WUJUH[category]`). Without `adds` the extra is recorded but not modelled. Only `sakt_al:idris_sakt` and `sakt_mafsul:idris_sakt` have it | no |
| `view`, `default`, `why` | str | `ahl al-adāʾ` and `'off'` in every option; remark | no |

Options are off unless named; `kubra` extras are on only with `edition="kubra"` (`usul_tables.active`).

```yaml
category: munfasil
wujuh:
- id: qasr
  ar: القصر
  en: qaṣr, 1 alif (2 ḥarakāt)
cases:
- case: madd letter at a word end before hamzah at the start of the next word
  ruwat:
    qalun:
      wujuh:
      - qasr
      - tawassut
      cite:
      - wafi 74
```

```yaml
listed:
- words:
  - المنشئون
  case: hamzah maḍmūmah after a kasrah followed by a long wāw (al-Wāqiʿah 72)
  ruwat:
    ibn_wardan:
    - hadhf
    - tahqiq
    ibn_jammaz:
    - hadhf
  cite:
  - idah 110
  anchor: all
  places:
  - 56:72:6
```

## `categories.yaml`

The category list of the reading model, hand-maintained from the review of 2026-11-26. It has 38 keys: the 37
table names of `usul/` and `to_farsh` (rows moved to the farsh, no table and no `kind`). `usul_tables.where()` uses
`rows` to map the older `profiles.yaml` names onto a table case; `render/pack.py` shows `what` as a source label.

| Key | Type | Meaning |
|---|---|---|
| `<category>.what` | str | description |
| `.kind` | `rule` \| `per_word` | `rule`: general wujūh plus listed words; `per_word`: stored word by word (`idgham_saghir`, `ya_idafa`, `ya_zaida`) |
| `.rows` | list of str | the category names the extraction and `profiles.yaml` used that belong here |
| `.note` | str | optional remark |

```yaml
istiadha:
  what: 'the istiʿādhah: its wording, aloud or silent'
  kind: rule
  rows:
  - istiadha_jahr
  - istiadha_lafz
```

## `profiles.yaml`

The reviewed uṣūl profiles: for 35 categories, rows of rāwī → wujūh read from al-Wāfī and al-Īḍāḥ, reviewed on
2026-11-24. It is the older form of the uṣūl, which `usul/` was checked against when it was built. At read time the
engine uses only its category names (`usul_tables.where()`). `mushaf_data.profiles.load()` expands the rows to every
rāwī and raises on a missing or doubled rāwī; `checks/futuh/readings.py` and tests call it.

Top level: `review` (status, reviewer, date, comments), `durrah_rule` (`aṣl`: each Durrah rāwī's aṣl, e.g.
`ibn_wardan: nafi`; `cite`), `categories` (category → list of rows), `not_read_yet` (list of str). A row:

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `who` | list of rāwī ids, `rest7` or `rest_as_wasl` | `rest7`: the seven's ruwāt not named in an earlier row; `rest_as_wasl`: everyone not named stops as in waṣl (`wasl` names the category to copy) | yes |
| `wujuh` | list of wajh ids | default first | yes, but some `rest_as_wasl` rows |
| `cite` | str | pages; `load()` reports a row without one | yes |
| `cond`, `place`, `note`, `inherited` | str | the book's condition; a word-specific exception; remarks | no |
| `option` | bool | an ikhtilāf offered as a setting | no |

Rows in flow style with commas in an unquoted `cite` (`cite: wafi 84, 89, 116-117`) would load as `cite: wafi 84`
plus stray keys (`89`, `116-117`), losing the pages after the first comma; none exist now, so quote such a cite.

```yaml
    - {who: [hisham], wujuh: [tahqiq], cite: wafi 116-117, cond: "Hishām changes only a final hamzah: there ibdāl, as Ḥamzah"}
```

## `place_wujuh.yaml`

Wujūh tied to one place, overriding a rāwī's category there (four entries), each confirmed against its page. Read by the engine
(`Mushaf.places`, `mushaf_data.generate`) and `checks/futuh/readings.py`.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `rawi`, `category`, `word` | rāwī id, category id, slot id | who, which category, where | yes |
| `wujuh` | list of wajh ids | what he reads at the place | yes |
| `elsewhere` | list of wajh ids | what he reads at the category's other places | yes |
| `source`, `also`, `cite` | str | sources, free text (`also`, `cite` optional) | `source` |
| `confirmed` | str | who confirmed it and when | yes |

```yaml
- rawi: ruways
  category: idgham_kabir
  word: "2:20:17"
  wujuh: [izhar, idgham]
  elsewhere: [izhar]
```

## `constraints.yaml`

Taḥrīr as data: allowed tuples of wujūh across categories for a rāwī, each from a page (14 entries, hand-maintained).
`mushaf_data/constraints.py` `allowed(rawi, choice)` rejects a choice that breaks one; `Mushaf.read` and
`Mushaf.count` apply it. A constraint binds only when the passage has every category it names, and only if it has
`cats` and `enforced` is not `false`. `validate()` checks rāwī ids, tuple lengths, wajh ids and cites.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | name | yes |
| `rawi` | list of rāwī ids | whom it binds | yes (not `madd_degrees`) |
| `cats` | list of category keys | the categories in tuple order; may be `cat@slot` | to be enforced |
| `allowed` | list of lists of wajh ids | the allowed tuples | with `cats` |
| `cite`, `source`, `cond` | str | pages; the statement quoted; where it does not apply | `cite` |
| `status` | `candidate` \| `decided` | review state | yes |
| `enforced` | `true` \| `false` \| `implicit` \| absent | `false` turns it off; absent counts as on | no |
| `note`, `decision` | str | remarks; an entry with a note and no `cats` records a rule the engine already keeps | no |

```yaml
- id: warsh_badal_lin  # tarbīʿ (review note on badal and lin_hamz)
  rawi: [warsh]
  cats: [badal, lin_hamz]
  allowed: [[qasr, tawassut], [tawassut, tawassut], [tul, tawassut], [tul, tul]]
  cite: dabba 201-202
```

## `tahrir/budur.yaml` and `tahrir/dabba.yaml`

Taḥrīr statements a model read from the books, kept as candidates for `constraints.yaml`; nothing enforces them.
`dabba.yaml` has 225 rows from al-Ḍabbāʿ, *Sharḥ Itḥāf al-Bariyyah* (pp. 153-296); `budur.yaml` has 69 rows from
al-Budūr's places (pp. 15-75). Both are written by `python3 -m pipeline.tahrir build`. The engine's `tahrir_index()`
puts al-Budūr's rows on `Word.tahrir` by slot and shows al-Ḍabbāʿ's in `Mushaf.explain` by category.

A `budur.yaml` row has `place` (slot ids, `[]` for a general statement), `readers`, `khulf`, `reading` (the book's
words), `condition` (`null` \| `wasl` \| `waqf`), `cite` (`budur <page>`), `quote` (`{page, at, len}`: character
offsets of the statement in the page text) and `status` (`checked`: from reviewed pages \| `extracted`: one model
reading). A `dabba.yaml` row (allowed values from `pipeline/tahrir.py` `KINDS`, `CONDITIONS`, `SOURCES`):

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `kind` | `combination` \| `restriction` \| `place` | tuples across categories / which wujūh the Shāṭibiyyah's ṭarīq reads / the wujūh of one word | yes |
| `readers` | list of rāwī ids | whom it concerns | yes |
| `cats` | list of category ids | `usul/` ids, or new ones listed in `new_ids` | yes |
| `allowed`, `forbidden` | lists of wajh-id tuples | at least one of the two | one |
| `words`, `sura`, `ayah` | list of str, int, int | the word a `place` or `restriction` row is about | no |
| `condition` | `null` \| `wasl` \| `waqf` \| `start` \| `junction` | when it holds | no |
| `source` | `commentary` \| `verse` \| `footnote` | where on the page | yes |
| `via` | str | the authority a footnote reports | no |
| `usul_check` | list of str | wujūh `usul/` gives a rāwī that this ṭarīq does not allow | no |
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
`pipeline.farsh_books validate`) and `python3 -m pipeline.batch --surah N` combines them into this file
(`farsh_books.combine`). This is the engine's default farsh source (`farsh_index("books")`). The file is built, never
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
| `usul` | mapping rāwī → `"<table>: <case>"` | ruwāt left as Ḥafṣ here because an uṣūl table gives their reading | no |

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
writes the file, with `farsh_edits/SSS.yaml` applied last; it is never edited by hand. The engine reads it (`text_index()`, `Mushaf._groups`) with the `books` farsh source only;
`mushaf_data/farsh_features.py` defines and checks the features.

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
| `feature` | `{name, at, of, into}` | a difference the letters cannot show: `name` `ishmam` (with `of`, `into`) or `ikhtilas`; `at` is a cluster index (`mushaf_data.text.clusters`) | no |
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

Hand corrections to the farsh of one sūrah (decided 2026-12-06), by a person or by an agent. Both builds apply them last, so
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
| `options` | the place is wrong | its statements, replacing every entry the rows give the slot: `readers` (rāwī ids or qāriʾ names; `rest`: everyone no other option names), `khulf`, `reading` (the book's words, short), `cite` (`wafi 200`), and `text` (with `feature` where the letters cannot show it) for every option but Ḥafṣ's, or for none (a writer writes them at the next batch). With texts, each rāwī is in one option, or in several with khulf. A rāwī with khulf is in two options or more |
| `remove: true` | there is no farsh here | the slot leaves every entry; `cite` is the page that shows it |

A text keeps Ḥafṣ's letters and is checked as a writer's is. An edit with a problem (an unknown name, a slot off the
spine, a rāwī with no reading, a text the checks refuse) stops `apply` and is a problem in `tools/check.py`.

```yaml
# Ibn Wardān's سقاة on Ḥafṣ's letters: idah 269, budur 134 (commit 4014d21, thaw 1205b)
- at: '9:19:2'
  note: ḍammah on the sīn, the yāʾ not read; on the rasm, the yāʾ with the round zero …
  text:
    ibn_wardan: سُقَايْةَ
```

## `farsh/SSS.yaml` (legacy)

The first farsh table, from al-Budūr al-Zāhirah, sūrahs 1-7, last changed 2026-11-28; written by `python3 -m
pipeline.farsh budur <pages>`. `farsh_books/` replaced it as the default (decided 2026-11-27). Read only by
`Mushaf(farsh="budur")`, `checks/farsh.py`, `checks/futuh/footnote_pilot.py` and `tests/test_farsh.py`. It has no
`farsh_text`, so a farsh word read from it has `text: None`.

Fields as in `farsh_books`, except: `scope` (`here` \| `all`) for `where`; `also` (the same word elsewhere in the
sūrah); `status` (`checked`: pages reviewed by a person \| `extracted`); `class` (`{kind: rule | farsh | unclear, rule, farsh,
note, recurs_from}`: whether an uṣūl table or a farsh chapter of al-Wāfī / al-Īḍāḥ treats the place,
`pipeline/farsh_class.py`); `recurs` (`{forms, cite, slots}`: every place of the word, stored at build time). Options
add `from` (`gold` \| `run` \| `implied`), `condition` (`wasl` \| `waqf`), `aspect` (one part of a word chosen on its
own) and `second` (ruwāt al-Budūr leaves unstated, added from al-Wāfī / al-Īḍāḥ, per the file header).

```yaml
- place: ['2:6:5']
  words: عَلَيۡهِمۡ
  scope: here
  status: checked
```

## `counts.yaml`

ʿAdd al-āy: the places where the seven verse counts (`madani1`, `madani2`, `makki`, `basri`, `dimashqi`, `himsi`,
`kufi`; `mushaf_data/counts.py` `COUNTS`) disagree on a verse end. The spine is in the Kūfī numbering, so agreed ends
have no entry. Main source *Nafāʾis al-Bayān* (`faraid`), second witness al-Dānī's *al-Bayān* (`bayan`). Built by
`python3 -m pipeline.counts build` from readers' files in `pipeline/out/counts/`. The engine uses it to place the
ruʾūs al-āy of the eleven sūrahs for imālah (`mushaf_data/api.py` `RAS_COUNT`); the renderer numbers āyāt by it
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
sequence (`mushaf_data/spine.py` `slots()`, `projection(rawi)`). Hand-maintained; places found by aligning KFGQPC's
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
engine (25 groups). `checks/api.py` `explained()` reads it into `(rāwī, slot) → group id` and counts those words as
explained rather than open; `checks/usul_debt.py` and the freeze's KFGQPC step set them aside too. There are no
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

### `coverage_explained.yaml`

Items of the coverage report (verses of the matn whose commentary produced no kept row) that were read on the page
and need no row (184 entries). `pipeline/coverage.py` lists them apart and counts only open items. No book text.

| Key | Type | Meaning |
|---|---|---|
| `book` | `wafi` \| `idah` | the book |
| `rows` | `farsh` \| `rules` | which extraction: the farsh chapters or the uṣūl chapters |
| `kind` | `unit` \| `statement` \| `unplaced` | a verse unit, one statement in it, or a statement placed nowhere |
| `page`, `verse` | int, int or null | the unit's page; its printed verse number |
| `at`, `n` | int or null | a statement's page and its 1-based place in the unit |
| `reason` | str | why no row is needed |

```yaml
- book: wafi
  rows: farsh
  kind: unit
  page: 52
  verse: 6
  reason: uṣūl (mīm al-jamʿ before a sākin), carried by data/usul/ha_mim_jam.yaml (wafi 51-52)
```

### `usul_problems.yaml`

The register of uṣūl problems (18 entries). Since the freeze of 2026-12-02 a farsh batch records an uṣūl problem here
instead of fixing it. An `open` or `ruled` entry covers its (rāwī, slot) pairs, so an uṣūl-only difference there does
not stop `pipeline.batch`; a `fixed` entry covers nothing. `python3 -m pipeline.usul_problems` validates and lists it.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | unique, snake_case | yes |
| `status` | `open` \| `ruled` \| `fixed` | state | yes |
| `category` | str | a `usul/` table, or `engine` | yes |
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
engine uses for imālah is `mushaf_data/api.py` `RAS_COUNT`.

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

## `statements/` (generated)

The statements layer of the model ([usul-model.md §5.4](usul-model.md#54-statements)). Written by `python3 -m
mushaf_model.statements_build` from today's tables, never by hand: a test fails when a file differs from what the tables
give now (`--check`). Read by the resolver, `mushaf_model/statements.py`, which imports nothing of `mushaf_data`. A
statement holds no description, quote or note of its row: only its id, rule, selector, values, cite and the row it came
from. Arabic appears only as a selector (`where.lemma`, the keys of `lemmas.yaml`), one Qurʾānic word each, and in
`lexicon.yaml`'s word lists (Qurʾānic words and the old engine's patterns over them, copied from its code).

`<table>.yaml` (one per `usul/` table some key reads), `place_wujuh.yaml`, `engine.yaml`: a list of statements.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | the choice key: a key (`badal`), or a template, `{key}` (the key asked) and `{key}@{place}` (`<key>@<slot>` where the values differ, as a set, from what the rāwī reads there without it: `api.Mushaf._key`) | yes |
| `rule` | str | a key a rule asks (`keys.yaml`), or `table:<name>`: every key whose `listed` is that table | yes |
| `kind` | str | where it came from: `case` (a table case), `listed` (a listed entry), `place` and `elsewhere` (`place_wujuh.yaml`), `extra` (an option or kubrā entry with `adds`), `refile`, `count` (the wajh a second count of the ruʾūs al-āy adds, `Mushaf._occ_wujuh`), `engine` (a constant of the old engine or of the build, `statements_build.FIXED`, `WAQF_SCOPE`) | yes |
| `where` | map | the selector: `{}` every site; `{place: [slot…]}`; `{lemma: [word…]}` (slots in `lemmas.yaml`); `{tag: [tag…]}` (the word carries one) | yes |
| `when` | map | only with `{edition: kubra}` or `{option: <table>:<id>}` | no |
| `values` | map | rāwī id → values in order (the first is the default); `default` → values for a rāwī it does not name (empty-selector statements only) | yes |
| `as` | list of keys | `refile` only: at these places a key of the table that is not among them is read as the first (the table's own case of the place) | `refile` |
| `own_key` | bool | the place's choice is its own whatever the values (آلآن's lām; a place entry a listed entry also covers) | no |
| `cite` | list, or rāwī id → list | the row's cites as the table has them (book and page) | yes |
| `cites` | rāwī id → value → list | where the old engine cites a value otherwise than `cite`: a case's per-value cites in its profile, `as_hafs` for a rāwī with no profile of the key (`Build.old_cites`), the second count's added value (`count`). Read by mushaf_model/choices.py for `Mushaf.choices`' cites; no rule reads it | no |
| `row` | str | the row: `usul/badal cases[0]`, `usul/badal listed[5]`, `place_wujuh[2]`, or the constant's name | yes |

Resolution (`Statements.resolve(rawi, key, slot)`): the statements whose rule is the key or its table and whose selector
and `when` hold; of those naming the rāwī with a value the key takes (`keys.yaml` `values`), the most specific: place >
lemma > tag > empty, then the key's own over its table's, then a `when` that holds over none. Two left: an error
(`Conflict`; the build checks every site a selector names). None: the empty-selector statement's `default`. Where two
rows of a table would be of equal rank on one site, the build keeps the old engine's precedence by splitting a
statement and lists each split in its report.

```yaml
- id: '{key}@{place}'
  rule: table:badal
  kind: listed
  values:
    warsh: [qasr]
  cite: [wafi 76]
  row: usul/badal listed[0]
  where:
    place: ['2:40:2', '2:47:2']
```

| File | Holds |
|---|---|
| `keys.yaml` | key → `table` and `case` (the case statement it reads), `listed` (the table whose listed statements apply; null: none), `values` (the values the rule takes; null: any); for a choice key (an old engine category), `order`: [group, rank], the place the old engine lists it in (`Mushaf.prepare`'s `avail`: group 0 detected, 1 added at the stop, 2 listed; the rank its detector's; `class`: the group and rank of the site's letter's `imala:<class>`, a detector's class before `imala_listed`; keys of one word with one rank go by letter), `order_at`: [[condition, [group, rank]], …] for a key ranked by its site, the first condition that holds (`{seg: n}`: the site's segment; `{listed_only: t}`: the rule finds no site of the key on the word once the listed tag `t` is taken off, so the site is the listed place's alone; `{stop_tag: prefix}`: a tag of the site's letter at the stop), `waqf_form: true` for a key of the stop's hamzah, none for a rāwī whose stop forms are his choice there (`statements_build.KEY_ORDER_*`, `KEY_WAQF_FORM`; mushaf_model/choices.py); `record`: what a word's rule record names (mushaf_model/records.py): `table` and `case` (data/usul's table and the index of its case, the old `usul_tables.where`), `cases` (a site's own case by name: idgham_kabir's mutaqāribayn), `drawn: false` for a key the text cannot show (the old `FEATURE_ONLY`) |
| `lemmas.yaml` | word → the spine slots whose word it is with the hamzah left out, where another table's listed entry writes the hamzah (a listed word Ḥafṣ writes without it: `statements_build.unanchored_slots`) |
| `tags.yaml` | tag → slots: the base words' tags that come from a place list or a table (`mushaf_model/base_tags.py`; `base.KIND` b) |
| `lexicon.yaml` | name → a word list the old engine kept in its code, read by the tags' patterns (`mushaf_model/patterns.py` through `base_tags.lexicon`; `base.KIND` c). Each has `from` (the old object, `mushaf_data.usul.ROOT_HA`), `cite` (book and page), and its list: `pattern` (the old regular expression's text: `root_ha`, `ha_yaa`), `words` (`faala`, `never_mumal`, with `only_at`: skeleton → the āyāt where the word counts, from the old function's output over the spine), `openings` (opening → [category, letter index]: `fawatih_letters`) or `entries` ([{category, pattern}]: `word_imala`) |

## `relations/` (generated)

The relation layer of the model ([usul-model.md §5.5](usul-model.md#55-the-relation)): which statement values a rāwī may read together.
Written by `python3 -m mushaf_model.relations_build` from `constraints.yaml` (its `id`, `rawi`, `cats`, `allowed`, `cite`,
`enforced`, `status`; never `source`, `note`, `cond` or `decision`, which quote the books) and the old engine's `tied`
(`mushaf_data.cases.SUBCATS`), never by hand: a test fails when a file differs from what the sources give now (`--check`).
Read by `mushaf_model/relations.py`, which imports nothing of `mushaf_data`. The build reports every constraint it could
not express, with the reason (`build/relations/report.txt`).

`implications.yaml`: one row per constraint with `cats` that could be expressed.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | the constraint's id | yes |
| `ruwat` | list | the ruwāt it names (its `rawi`) | yes |
| `over` | list | the positions: `{key, also}` (a choice key; `also`: finer cases that stand for it where the span has not the key itself, `constraints.as_base`), or `{waqf: {Hamzah fields}, field}` (the stop form's derivation of the hamzah whose fields match, mushaf_model/waqf.py: its `field`) | yes |
| `allowed` | list of lists | the tuples allowed, in `over` order; a stop position's value is the derivation field's (`waqf_al` "naql" → `naql`; the hamzah kept → `tahqiq`) | yes |
| `cite` | list | book and page, split from the constraint's `cite` | yes |
| `enforced`, `status` | bool, str | the constraint's flags (`enforced` true when the constraint has none) | yes |
| `not_keys`, `cond_places` | list | a `cond` carried by keys: the keys it keeps out of the row and the places it names (a test checks each place is read under such a key) | no |

`equalities.yaml`: two kinds of row.

| Key | Type | Meaning | Req. |
|---|---|---|---|
| `id` | str | `tied:<a>=<b>[@<tag>]`, `tie:<id>` (from `ties.yaml`), or the constraint's id | yes |
| `keys` | [a, b] | `tied`: where the span holds both, `a` follows `b` | one of |
| `where` | map | `{tag: [t], not_tag: [u]}`: only at a site of `a` whose word carries a tag `t` (or `t:…`) and no `u` (the word's imālah class) | with `keys` |
| `when` | str | `same_values`: only where the span offers `a` and `b` the same values, as a set (the khulf convention) | with `keys` |
| `waqf`, `field` | map, str | the stop form's derivations whose fields match (`{takhfif: tashil}`) take one value of `field` (`length`): budur 65 | one of |
| `ruwat` | list | the ruwāt it binds (all twenty for `tied`) | yes |
| `cite` | list | book and page (`tied`: none; `from` names the old rule) | yes |
| `enforced`, `status` | bool, str | as above | `enforced` |
| `as_base` | bool | on a `tied` row from `mushaf_data.cases.SUBCATS`: a row written for `b` also binds `a` where the span has not `b` itself (the packs' `as_base`, `Relations.as_base`) | no |

A row from `ties.yaml` has `id` `tie:<its id>`, `keys` [follows, leads], `where: {}`, `when: same_values`, its `ruwat`
and `cite`, `from: data/ties.yaml`, its `decision` (title and date), `enforced: true`. The builder writes it only where
every rāwī it names has both keys with the same wujūh in the same order (else the report lists it, no row).

`ties.yaml` (by hand; not frozen): a list of `{id, ruwat, keys: [a, b], cite, decision}`; `a` follows `b` for those
ruwāt (the reader is offered `b` alone). No book text.

`sources.yaml`: `[]`. The scaffold for §5.5's sources (a tree per rāwī ending in book + chain, with attributions); the
ṣughrā has one source per rāwī and none is entered.

Validity (`Relations.check(rawi, selection, scope=…, span=…, offered=…, sites=…, waqf=…)`): a list of `Refusal`s (row, keys,
values), empty when the selection is valid. `scope="reading"` (the default, decided 2026-12-08, [usul-model.md §10](usul-model.md#10-decisions)): an implication binds on the whole
selection; `scope="span"` (the old engine's, which the proof passes explicitly): only where the span holds every key it names.
Equalities bind in the span under either scope.

## Not verified

- `usul/` listed-entry keys `why`, `via`, `per_surah`, `round2`, `usul_debt`, `kisai_ruus`, `ruling`: no loader reads
  them by name; they look like review notes.
- `usul/` extra keys `view` and `default`: no code reads them. That options stay off unless named is verified
  (`usul_tables.active`); the fields themselves are descriptive.
- `profiles.yaml` row key `inherited`: copied through by `profiles.load()`, meaning not verified.
- `ruku_indopak13.json` `ruku[].text_sign` (`false` on 3 entries) and `surahs[].other_number` (stored as printed, "not
  interpreted" per `how_marked`): meaning not verified.
