# The reading API (`mushaf_model/api.py`)

`Mushaf` answers one question: what does a given [rāwī](glossary.md) read in a given passage, word by word, and why.
It applies the rāwī's [uṣūl](glossary.md) (general rules) and [farsh](glossary.md) (word-specific readings) to the Ḥafṣ
text, picks one [wajh](glossary.md) per open choice, and returns each word's text with the rules, citations and
alternatives behind it. The checks (`checks/api.py`) are built on it.

The engine is the Rust crate `engine/`, the uṣūl model ([usul-model.md](usul-model.md)). `mushaf_model.api.Mushaf` is
its Python client: every method is a question to the compiled library, which it builds with cargo when a source is
newer than the library. The pack, page view and stop data builds are the engine's own (`engine/src/pack.rs`,
`engine/src/page.rs`, `engine/src/stops.rs`). The engine reads the sughrā statements and the books' farsh only.

Some keys have a single value, and a key with more is left out of the choices where every one of its sites is one that
`hidden` in `data/statements/keys.yaml` names ([usul-model.md §8](usul-model.md#8-how-it-is-proved)).

## Minimal example

```python
from mushaf_model.api import Mushaf

m = Mushaf()                       # the data of this repository
for w in m.read("warsh", "2:4"):
    print(w.slot, w.text, [(r.cat, r.chosen) for r in w.rules])
```

Real output, trimmed (the first call builds the library where needed and loads the data):

```
2:4:2 يُومِنُونَ [('ibdal_sakin', 'ibdal')]
2:4:3 بِمَآ [('munfasil', 'ishba')]
…
2:4:10 وَبِٱلَاخِرَةِ [('naql', 'naql'), ('sakt_al', 'none'), ('badal', 'qasr'), ('tarqiq_ra', 'tarqiq')]
2:4:11 هُمۡ [('silah_mim', 'sukun')]
2:4:12 يُوقِنُونَ [('madd_arid', 'ishba')]
```

`(cat, wajh)` is a rule and the wajh taken.

## Setup

The engine needs a stable Rust toolchain ([rustup](https://rustup.rs)) and no Python package; where it cannot be
built, `EngineError`. The Python client and the checks run on `python3` with PyYAML. The engine reads only files
inside the repo:

| Input | Committed? | Made by | Used for |
| --- | --- | --- | --- |
| `sources/spine/hafs.jsonl` | no (gitignored) | `python3 -I tools/fetch_sources.py`, then `python3 tools/build_spine.py` | the Ḥafṣ word spine: every word id and its text. Missing → `ValueError` on the first call. |
| `data/spine/slots.yaml` | yes | — | slots added or emptied per rāwī (the projection) |
| `data/farsh_books/`, `data/farsh_text/` | yes | — | farsh entries and their written text |
| `data/statements/` | yes (edited by hand) | `./mushaf check` checks it | what each rāwī reads at each site: values, keys, tags, word lists, the idghām kabīr letter tables; its place statements give `Mushaf.places` ([data.md](data.md#statements)) |
| `data/relations/` | yes (edited by hand) | `./mushaf check` checks it | [taḥrīr](glossary.md): which wujūh may go together, and which choices move together ([data.md](data.md#relations)) |
| `data/counts.yaml`, `data/layout/numbering.yaml` | yes (edited by hand) | `python3 -m checks.counts` checks the first, `python3 -m render.numbering check` the second | `Mushaf.numbering`; the first also gives the verse ends the imālah of the ruʾūs al-āy is read at |

A change to a statement or a relation row reaches the model at once; the validator (`./mushaf check`, or
`python3 -m mushaf_model.validate`) and the record (`./mushaf record check`) show what it moved.

`sources/kfgqpc/` (also from `tools/fetch_sources.py`) is not read by the API; `checks/api.py` and
the tests marked `@sources` need it. `books/` is not read by the API.

The first call in a process loads and indexes the data; the library keeps it, and the passages read last, so reuse
one process.

### Constructor

```python
Mushaf(root: Path = ROOT, spine: Path = SPINE)
```

`root` is the repository whose `data/` is read; `spine` the Ḥafṣ word spine (`mushaf_core/paths.py` gives both
defaults). `Mushaf.places` is the list of place statements of `data/statements/place_wujuh.yaml`.

## Identifiers

### Rāwī ids

From `mushaf_core/ruwat.py` (`RUWAT`, in the order of the qurrāʾ; `QARI` maps each qāriʾ to his two).
The first fourteen (`SEVEN`) are the Shāṭibiyyah's, the last six the Durrah's.

| Qāriʾ (`QARI` key) | Rāwī ids |
| --- | --- |
| Nāfiʿ (`nafi`) | `qalun`, `warsh` |
| Ibn Kathīr (`ibn_kathir`) | `bazzi`, `qunbul` |
| Abū ʿAmr (`abu_amr`) | `duri_abuamr`, `susi` |
| Ibn ʿĀmir (`ibn_amir`) | `hisham`, `ibn_dhakwan` |
| ʿĀṣim (`asim`) | `shuba`, `hafs` |
| Ḥamzah (`hamzah`) | `khalaf_an_hamzah`, `khallad` |
| al-Kisāʾī (`kisai`) | `abul_harith`, `duri_kisai` |
| Abū Jaʿfar (`abu_jafar`) | `ibn_wardan`, `ibn_jammaz` |
| Yaʿqūb (`yaqub`) | `ruways`, `rawh` |
| Khalaf al-ʿĀshir (`khalaf_ashir`) | `ishaq`, `idris` |

An unknown id raises `ValueError` ("not a question: … is not a rāwī").

### References

A reference is a sūrah, an āyah, a run of āyāt, or words (`engine/src/span.rs`, `Ref::parse`). Another string raises
`ValueError`.

| `ref` | the passage |
| --- | --- |
| `"2"` | the whole sūrah |
| `"2:255"` | one āyah |
| `"2:1-20"`, `"2:1-2:5"` | a run of āyāt |
| `"1:1-2:20"` | across sūrahs |
| `"2:5:3"`, `"2:5:3-2:6:1"` | a word, or the words from one to another |
| `"2:255@2:255:7"` | the passage from that word on |

`span(rawi, ref)` returns the rāwī's slot ids in the reference, in order: `span("hafs", "2:1-5")` has
36 slots, `span("hafs", "1")` 29.

### Slot ids

A slot is one word position: `"sūrah:āyah:word"`, numbered on the Ḥafṣ spine (`"2:4:10"`). A word some
ruwāt read and Ḥafṣ does not is an *added* slot with a letter suffix after the Ḥafṣ word it follows
(`"9:100:17a"`: in `span("bazzi", "9:100")`, not in `span("hafs", "9:100")`). A Ḥafṣ word a rāwī does not
read is an *empty* slot for him and is missing from his span. Both lists live in
`data/spine/slots.yaml`.

### Choice keys

`choices()` returns, and `read(choice=…)` accepts, a dict keyed by:

| Key | Values | Where it appears |
| --- | --- | --- |
| an uṣūl category, e.g. `badal`, `madd_arid`, `imala_zad` | that category's wujūh, e.g. `qasr`, `tawassut`, `tul` | every key a rule asks in the span, one choice for the whole span. The keys and their values are `data/statements/keys.yaml` and the statements. |
| `<category>@<slot>`, e.g. `imala_zad@2:10:4` | that place's own wujūh | a place whose wujūh differ from the category's elsewhere (see [Place-fixed wujūh](#place-fixed-wujūh)) |
| `farsh:<slot>`, e.g. `farsh:1:6:2` | the text keys of the rāwī's farsh groups at that slot | a farsh word where the rāwī has more than one reading ([khulf](glossary.md)) |
| `start:<key>@<slot>`, `start:text@<slot>`, `start:as@<slot>` | what the form of a start sets | read by `read`, not listed by `choices()`: `starts` gives each form's `choice`. They act on a passage that begins on the word |
| `bayn_suratayn`, `bayn_anfal_tawbah` | the rāwī's ways between two sūrahs (`between`), `none` or `waqf` the default | read by `read`, not listed by `choices()`: `between` lists them. They act where the span runs over a sūrah's end |
| `waqf` | stop form labels, e.g. `tashil`, `ibdal_ya`, `hadhf` | the stop word, when it has more than one [waqf](glossary.md) form: the hamzah forms of `khalaf_an_hamzah`, `khallad` and `hisham`, and the forms of the stops on the rasm |

Single-wajh categories are listed too (`{"ibdal_sakin": {"ibdal": [...]}}`); they are not a real choice
but show which rules the span holds.

A farsh text key is the group's text, plus ` +<feature>@<letter>` when the reading carries a feature
the letters cannot show (`farsh_features.group_key`). Real example, `m.choices("khallad", "1:6")`
(citations trimmed):

```
{"madd_arid": {"ishba": [...], "tawassut": [...], "qasr": [...]},
 "farsh:1:6:2": {"ٱلصِّرَٰطَ +ishmam@2": [...], "ٱلصِّرَٰطَ": [...]}}
```

## Methods

### `read(rawi, ref, choice=None, stop=None, marks=False) -> list[Word]`

One reading of the span: one `Word` per slot of `span(rawi, ref)`, in order.

| Argument | Meaning |
| --- | --- |
| `rawi` | a rāwī id |
| `ref` | a reference (see above) |
| `choice` | `{key: wajh}` (see [Choice keys](#choice-keys)); missing keys take the default, keys the passage lacks are ignored, and what is no key at all is an error |
| `stop` | `True`: stop ([waqf](glossary.md)) on the last word; `False`: read it joined ([waṣl](glossary.md)) to the next word, which is used as context but not returned; `None`: stop when the span ends at an āyah end, which for a whole-āyah reference is always |
| `marks` | fill `Rule.at` with the letters each rule changed |

`Word` fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `slot` | `str` | slot id |
| `hafs` | `str` | Ḥafṣ's text at the slot (an added slot: its stored text) |
| `text` | `str \| None` | the word as this rāwī reads it, after farsh, uṣūl and (at the stop) the waqf form. `None`: a farsh reading with no written text |
| `farsh` | `list[dict]` | the rāwī's farsh options here (below); `[]` where no farsh entry covers the slot |
| `rules` | `list[Rule]` | the uṣūl rules at this word, plus a `farsh_feature` rule where the farsh text carries one |
| `stop` | `bool` | this is the word the reading stops on |
| `waqf` | `str \| None` | the stop form label taken, where the stop word has one |
| `source` | `str` | where the word's text before the uṣūl came from: `"hafs"`, `"farsh_text"`, or `"none"` (farsh with no text) |
| `wanted` | `str \| None` | `data/farsh_text`'s `wanted`: what the stored farsh text still lacks (flagged data) |

`Word.farsh` items: `reading` (the book's words for the reading), `cite`, `base` (True: the muṣḥaf's own
reading), `khulf` (True: this rāwī has it with a khulf), `entry` (`"<file>:<first place slots>"`).

`Rule` fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `cat` | `str` | a choice key (`data/statements/keys.yaml`), or `"farsh_feature"` (`api.FARSH_FEATURE`, `words.rs`'s `FARSH_FEATURE`) |
| `table` | `str` | the table of the key (`table` in `data/statements/keys.yaml`; `"farsh_text"` for a farsh feature) |
| `case` | `str` | the case's name: `data/statements/cases.yaml`, by table and the key's `case` (or `record`) number in `keys.yaml` |
| `wujuh` | `dict` | `{wajh: [cites]}` available to this rāwī here (for a farsh feature: `{group key: [cites]}`) |
| `chosen` | `str` | the wajh taken (for a farsh feature: the feature name, e.g. `ishmam`) |
| `text_visible` | `bool` | False: the text cannot show it |
| `at` | `list[dict]` | with `marks=True`: `[{"slot", "clusters"}]`, the letter clusters (indices into `text.clusters(Word.text)`) this rule changed, in its own word or a neighbour; `[]` where it changed none. A farsh feature always gives its letter |
| `feature` | `dict \| None` | farsh feature only: `{name, at, of, into}` from `data/farsh_text` (`at` there indexes the farsh text before the uṣūl; `Rule.at` is the same letter in `Word.text`) |

Example, `m.read("warsh", "2:4", marks=True)` at `2:4:10` (via `dataclasses.asdict`, trimmed):

```
{"slot": "2:4:10", "hafs": "وَبِٱلۡأٓخِرَةِ", "text": "وَبِٱلَاخِرَةِ", "farsh": [],
 "rules": [
  {"cat": "naql", "table": "naql", "case": "naql to a sākin at the end of a word before a hamzah …",
   "wujuh": {"naql": ["wafi 104"]}, "chosen": "naql", "text_visible": true,
   "at": [{"slot": "2:4:10", "clusters": [3, 4]}], "feature": null},
  {"cat": "sakt_al", …, "chosen": "none", "text_visible": false, "at": []},
  {"cat": "badal", "table": "badal", "case": "madd letter after a hamzah",
   "wujuh": {"qasr": ["wafi 75"], "tawassut": ["wafi 75"], "tul": ["wafi 75"]}, "chosen": "qasr", …}],
 "stop": false, "waqf": null, "source": "hafs", "wanted": null}
```

A farsh feature, `m.read("khalaf_an_hamzah", "1:7")` at `1:7:1`: `text` `صِرَٰطَ`, `source`
`"farsh_text"`, and a rule with `cat="farsh_feature"`, `chosen="ishmam"`, `text_visible=False`,
`at=[{"slot": "1:7:1", "clusters": [0]}]`, `feature={"name": "ishmam", "at": 0, "of": "ص", "into": "ز"}`.

Errors (`ValueError`): unknown rāwī; a choice key that is no key at all, such as a misspelt one (`"badl" is not a key`); a wajh the key does not offer here; a `farsh:` text the rāwī does
not have at that slot; a `waqf` label the stop word does not have; a combination taḥrīr forbids.

### `choices(rawi, ref, stop=None) -> dict[str, dict]`

The span's open choices: `{key: {value: [cites]}}`, keys as in [Choice keys](#choice-keys). The first
value of each is the default. `farsh:` values cite the
farsh_text group's `from` list.

```
>>> m.choices("warsh", "2:1-5")          # trimmed
{"sakt_huruf": {"none": ["idah 188"]}, "silah_ha": {"none": ["wafi 68"]}, "idgham_kabir": {"izhar": ["wafi 53"]}, …,
 "badal": {"qasr": ["wafi 75"], "tawassut": ["wafi 75"], "tul": ["wafi 75"]},
 "madd_arid": {"ishba": ["wafi 79", "wafi 80"], "tawassut": [...], "qasr": [...]}}
>>> list(m.choices("khalaf_an_hamzah", "2:14")["waqf"])
["tashil", "ibdal_ya", "hadhf"]
```

The `waqf` forms are those of the stop word in the *default* reading. Another choice that changes the
stop word can give it other forms; `read` then raises for a label that word does not have. A `waqf` value cites the
pages of its derivations.

### `switches(rawi, ref, stop=None) -> callable`

A fast way to read the same span under many choices. `sw = m.switches(rawi, ref)` returns a function;
`sw(choice)` returns `{slot: text}` for each slot whose `Word.text` differs from the default reading, the same
result as `read(rawi, ref, choice, stop)` compared word by word, and raises the same `ValueError`.

```
>>> sw = m.switches("warsh", "2:1-5")
>>> sw({"badal": "tul", "madd_arid": "ishba"})
{"2:4:10": "وَبِٱلَآخِرَةِ"}
```

The engine keeps the passage, and runs the rules again only where the choice changes a value a rule asks.

### `candidates(rawi, ref, stop=None) -> dict[str, set[str]]`

Every text the rāwī's reading gives each word: the default's, and those of one switch at a time, of a switch the relations
refuse alone with one of another key, and of two switches whose rules meet on a word. A word with no written text has none.

### The stop

| Method | Returns |
| --- | --- |
| `stop_word(rawi, ref, stop=None) -> str \| None` | the span's stop word as the default reading reads it, before its stop form; `None` where the span does not stop, the word is a farsh one with no text, or there is no stop form to choose (a rāwī outside the waqf chapter, on a word with no stop of the rasm) |
| `stop_ways(rawi, ref, choice=None) -> Ways \| None` | how the last letter is read where the passage stops: `ways`, a list of `(end, length or None)` (sukūn, ishmām, rawm and the length before it), the default first; `more`, those of the second madhhab alone; `why`; `cites` (`engine/src/ends.rs`) |
| `stop_results(rawi, ref) -> dict \| None` | every distinct result of a stop on the last word that changes its hamzah: `{"results": [{"text", "labels"}], "count"}`; a result the forms have no name for has no labels, `count` is the number of distinct readings without the options, each result with the ways of the stop itself. `None` where the stop changes no hamzah |
| `resumes(rawi, slot, waqf=None) -> dict \| None` | where he starts again after a stop on the word (`waqf`: its form), where that is not the next word: `{"slot", "text", "cites"}`, `text` the rest of the word where he starts inside it |

### The start and the join

| Method | Returns |
| --- | --- |
| `starts(rawi, slot) -> list[dict]` | how he starts on a word, his default first: `{"label", "cites", "text", "word", "choice"}`, `word` its `Word` and `choice` what makes a passage that begins there begin so; one form with label `None` where he starts on it as he reads it (`engine/src/starts.rs`) |
| `between(rawi, sura, nxt=None) -> dict[str, list[str]]` | the ways from the end of a sūrah to the start of the next, or of `nxt`: way → cites, the one shown first (`engine/src/joins.rs`) |
| `basmalah(rawi, slot) -> dict[str, list[str]]` | whether a reading that starts at the slot opens with the basmalah: `basmala`, `no_basmala`, or both where he chooses |

### For renderers and checks

| Method | Returns |
| --- | --- |
| `span(rawi, ref) -> list[str]` | the passage's slots in the rāwī's reading |
| `farsh_texts(rawi, slot) -> dict[str, list[str]]` | the rāwī's farsh readings at the slot, the default first: each text (a `farsh:<slot>` choice value) → the options it realises |
| `unreadable(text) -> str \| None` | why the engine cannot read a farsh text; `None` where it can |
| `letters(rawi, ref, choice=None, stop=None, rawm=False) -> list[dict]` | every rāʾ and lām as it is read: `{"slot", "letter", "values", "cite", "own"}`, the value read first; `own`: a reader's own statement, not the rule of all; `rawm`: the stop is made with rawm where its vowel has it |
| `numbering(rawi) -> dict` | his āyah numbering as the pages are drawn with it: `{"name", "ends"}`, the count and slot → the number of the verse that ends after the word (`counts` in `engine/src/layout.rs`; [data.md](data.md#layoutnumberingyaml)) |
| `sites(rawi, ref, stop=None) -> list[tuple[str, str]]` | the words at which a rule asks what the reader may choose: `(slot, choice key)`, hidden keys left out |

`ask(call, **question)` sends any call of `engine/src/ffi.rs`; the other methods are built on it.

### Module-level helpers

| Name | Meaning |
| --- | --- |
| `span(rawi, ref)` | the rāwī's slots in the reference |
| `hafs_text(slot)` | Ḥafṣ's text of a slot (added slots: their stored text) |
| `FARSH_FEATURE` | `"farsh_feature"`, the `Rule.cat` of a farsh feature |

## How a reading is made

In the model ([usul-model.md](usul-model.md) has the design):

1. **The words.** The span is the rāwī's projection of the spine (`span`). Each word is a base word (Ḥafṣ's word as
   segments, his uṣūl un-applied) or, where the rāwī has a farsh reading other than the muṣḥaf's, the variant of the
   `data/farsh_text` group he reads (the first group, or the one named by `farsh:<slot>`). A farsh word with no written
   text is read bare and returns `text=None`, `source="none"`. The word after the span is read as context.
2. **The rules.** The strata run in order over the segments: word shape, hamz, idghām, imālah, madd, and at a stop the
   waqf of Ḥamzah. Each site asks the statements for the rāwī's values there: a place entry beats a lemma, a lemma
   a tag, a tag the general case. A key the rāwī has no statement for reads as Ḥafṣ (cite `as_hafs`).
3. **One wajh per key for the whole span.** A key's choice applies to every site of it in the span. The default is the
   first value listed (the book's preferred one). `choice` overrides it. Keys the span does not hold are ignored; what
   is no key at all, and a value the key does not offer, raise `ValueError`.
4. **Tied keys.** A key tied to another by the relation (a finer case whose values equal its parent's, or a tie such as
   Qālūn's ṣilah of the mīm) is left out of `choices()`, and `read` gives it the parent's value.
5. **Taḥrīr.** The selection is checked against the relation (`data/relations/`), in span scope: a row binds only
   where the span holds every key it names, a finer case counting as its parent. A refused combination raises a
   `ValueError` ("taḥrīr: {...} is not an allowed combination for <rāwī>"). There is no repair: the caller must change
   the related keys together. For Warsh in 2:1-5, `{"badal": "tul", "madd_arid": "qasr"}` is refused, while `{"badal":
   "tul"}` (the default `madd_arid` is `ishba`) reads. The app
   judges the whole reading, which is stricter ([usul-model.md §5.5](usul-model.md#55-the-relation)).
6. **The stop.** With a stop, the last word is read in its pausal state; for `khalaf_an_hamzah`, `khallad` and `hisham`
   the hamzah forms are the waqf stratum's (the first form by default, or `choice["waqf"]`). `waqf` with no stop is
   ignored. Without a stop the next word (outside the span) is context, so rules across the word boundary (naql, idghām)
   apply. Nothing joins over a sūrah's end.

### Place-fixed wujūh

The place statements of `data/statements/place_wujuh.yaml` fix a rāwī's wujūh at one word. Where they differ from the
category's wujūh elsewhere, the place becomes its own key `<category>@<slot>`, so a choice for the category never
reaches the place and vice versa, whatever the span's order. From `m.choices("ibn_dhakwan", "2:10")`:
`"imala_zad@2:10:4": {"imala": ["wafi 151"]}`. The same `@` key is used where a listed uṣūl entry gives a word its own
wujūh, and where the second count of the ruʾūs al-āy adds a wajh to an imālah (Warsh, al-Dūrī ʿan Abī ʿAmr, al-Sūsī:
the `count` statement).

## Command line

`./mushaf` at the root runs the engine's own commands (`./mushaf help` lists them; `engine/src/main.rs`): `read` and
`page` read a passage and a page, `build` writes the packs, page views and stop data ([render.md](render.md),
[packs.md](packs.md)), `record` holds every reading against its record, `check` validates the statements and relations.
`who`, `explain` and `export` tell a reading to a person or to another program.

### What a word is, told

```bash
./mushaf who 2:6:5                       # how each of the twenty reads a word, or every word of an āyah (2:6)
./mushaf explain warsh 2:14 badal=tul    # why he reads it so; of an āyah, the words with something to tell
./mushaf export warsh                    # his whole reading, in build/export/warsh.jsonl
```

`who` and `explain` print text, and with `--json` the shapes below. All three read each sūrah joined throughout, as the
record does, so what only a stop makes (`madd_arid`) is not among the rules; `explain` lists the forms of a stop on each
word by themselves. They only read (`engine/src/tell.rs`). Ids are those of `choices()`; a cite is `book page`. An unknown
rāwī, place, key or value is an error that says what is accepted (exit 2).

**`who REF --json`**: a list of words.

| Field | Holds |
|---|---|
| `slot`, `hafs` | the word, and the muṣḥaf's text of it (`""` for a word Ḥafṣ does not read) |
| `groups` | one for each text, Ḥafṣ's first; each of the twenty is in one |
| `groups[].text`, `ruwat` | the text (`null`: they do not read the word) and who reads it |
| `groups[].lines` | what makes it other than Ḥafṣ's: `{category, on, value, cites, written, ruwat}` |
| `groups[].choices` | who of them has another way here: `{rāwī: {key: [value…]}}`, the default first |

`on` is the word the rule is on: this one, or a neighbour whose rule changes it. `written: false` is a difference the text does
not show (a length, a sakt), so it may be in Ḥafṣ's own group. The category `farsh` has the farsh text as its value (`none` for a
word he drops).

**`explain RAWI REF [KEY=VALUE …] --json`**: `{rawi, choice, refused, words}`. `refused` is not empty where the relation does not
allow the choice itself over the whole reading. A word is:

| Field | Holds |
|---|---|
| `slot`, `hafs`, `text` | the word as Ḥafṣ reads it and as he does; `null` where one does not read it |
| `rules` | `{category, on, case, value, cites, written, at, values, shahid}`; `at`: the letters of this word the value decides, by cluster; `values`: what he has here, the default first, `{value: [cite…]}` |
| `choices` | `{key: {value: [cite…]}}`, the default first: the keys that `KEY=VALUE` takes |
| `forbidden` | the values he may not take with those in force: `{key, value, rows}` |
| `stops` | the forms of a stop on the word, where there is one to tell: `{form, text, before, cites, shahid, refused}`; `before`: the word before, where the stop changes it; `text` is `null` where `refused` has a row |

A row of `refused`, `rows` is `{row, keys, values, cites, shahid}`: the relation's id and the values it does not allow together. It is
judged as the app does: over the whole reading, what is not chosen at its default and a tied key at the value of the one it follows.
`shahid` is `{poem, verses, agrees}`, or `null` where no verse gives the ruling (`data/shawahid`); `agrees` names his aṣl, where the
Durrah is silent and the verse is his aṣl's.

**`export RAWI [KEY=VALUE …] [--out FILE]`**: JSON Lines, one for each word he reads, in order, and no header:

```json
{"slot":"1:1:1","text":"…","rules":[{"category":"…","value":"…"}]}
```

`text` is `null` for a farsh word with no written text. The same data gives the same bytes. The file is
`build/export/RAWI.jsonl`, with eight more letters in its name for a choice; `--out` may not name a place in the repository
outside `build/`. A choice the relation refuses over the whole reading is an error that names its rows.

## Known limits

- **Farsh covers all 114 sūrahs** (`data/farsh_books/`, `data/farsh_text/`). The sūrahs from 18 on
  are held by the checks and the page ledger, not by a review by hand.
- **Taḥrīr** covers only what `data/relations/implications.yaml` and `equalities.yaml` encode.

## Adding to the API

A new question is a method in `engine/src/api.rs`, a call in `engine/src/ffi.rs` and a method in
`mushaf_model/api.py`.

See also: [glossary.md](glossary.md), [architecture.md](architecture.md), [usul-model.md](usul-model.md).
