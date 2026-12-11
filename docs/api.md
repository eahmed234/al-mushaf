# The reading API (`mushaf_model/api.py`)

`Mushaf` answers one question: what does a given [rāwī](glossary.md) read in a given passage, word by word, and why.
It applies the rāwī's [uṣūl](glossary.md) (general rules) and [farsh](glossary.md) (word-specific readings) to the Ḥafṣ
text, picks one [wajh](glossary.md) per open choice, and returns each word's text with the rules, citations and
alternatives behind it. The web renderer (`render/page.py`, `render/pack.py`) and the checks (`checks/api.py`) are
built on it.

**Two engines, one call signature.** The engine is the uṣūl model's facade, `mushaf_model.api.Mushaf`
([usul-model.md](usul-model.md)). The old engine, `mushaf_data.api.Mushaf`, is frozen and selectable until it is
retired. Both answer the calls below, and `render/engine.py` picks one: the environment variable `MUSHAF_ENGINE`
(`model`, the default, or `old`), or `--engine` on `render.pack`, `render.page` and `checks.api`. This page documents
the shared signature and marks what only the old engine has:

| | model (`mushaf_model.api`) | old (`mushaf_data.api`) |
|---|---|---|
| `read`, `prepare`, `choices`, `farsh_texts`, `stop_word`, `switches`, `places`, `tied`, `parse_ref`, `span`, `hafs_text` | yes | yes |
| `count`, `who`, `explain`, `show`, the command line | no | yes |
| `edition="kubra"`, `options`, `farsh="budur"` | `ValueError` | yes |
| the choice keys | statement ids (`data/statements/keys.yaml`) | the categories of `usul.WUJUH` |
| the private methods `checks/` once patched (`_occs`, `_context`, `_wujuh`, …) | no | yes |

The model offers a few single-valued keys the old engine did not, and hides (`api.HIDE`) the multi-valued keys the old
engine lacked, so a page's keys are the same in both ([usul-model.md §8](usul-model.md#8-how-it-was-built-and-proved)).

## Minimal example

```python
from render import engine          # picks the model unless MUSHAF_ENGINE=old

m = engine.Mushaf()                # sughrā edition, no options, farsh from the books
for w in m.read("warsh", "2:4"):
    print(w.slot, w.text, [(r.cat, r.chosen) for r in w.rules])
```

Real output, trimmed (the first call in a process loads the data and takes several seconds):

```
2:4:2 يُومِنُونَ [('ibdal_sakin', 'ibdal')]
2:4:3 بِمَآ [('munfasil', 'ishba')]
…
2:4:10 وَبِٱلَاخِرَةِ [('naql', 'naql'), ('sakt_al', 'none'), ('badal', 'qasr')]
2:4:11 هُمۡ [('silah_mim', 'sukun')]
2:4:12 يُوقِنُونَ [('madd_arid', 'qasr')]
```

`(cat, wajh)` is a rule and the wajh taken. The old engine also has a command line,
`python3 -m mushaf_data.api RAWI REF` (see [Command line](#command-line)); the model has none.

## Setup

The API reads only files inside the repo:

| Input | Committed? | Made by | Used for |
| --- | --- | --- | --- |
| `sources/spine/hafs.jsonl` | no (gitignored) | `python3 -I tools/fetch_sources.py`, then `python3 tools/build_spine.py` | the Ḥafṣ word spine: every word id and its text. Missing → `FileNotFoundError` on the first read. |
| `data/spine/slots.yaml` | yes | — | slots added or emptied per rāwī (the projection) |
| `data/farsh_books/`, `data/farsh_text/` | yes | — | farsh entries and their written text |
| `data/statements/` | yes (generated) | `python3 -m mushaf_model.statements_build` | what each rāwī reads at each site: values, keys, tags, word lists ([data.md](data.md#statements-generated)) |
| `data/relations/` | yes (generated) | `python3 -m mushaf_model.relations_build` | [taḥrīr](glossary.md): which wujūh may go together, and which choices move together ([data.md](data.md#relations-generated)) |
| `data/usul/` | yes | — | the model reads the tables of a few word-shape lists directly (`sources.usul_table`) |
| `data/tahrir/budur.yaml` | yes | — | taḥrīr statements, returned as information (optional: missing → empty) |
| `data/place_wujuh.yaml` | yes | — | `Mushaf.places`, for the catalogue |

The old engine reads instead `data/usul/`, `data/categories.yaml`, `data/profiles.yaml`, `data/place_wujuh.yaml`,
`data/constraints.yaml`, `data/counts.yaml` and, with `farsh="budur"`, `data/farsh/`. The model's `data/statements/` and
`data/relations/` are generated from those tables, so a change to a table reaches the model only after the two builds
(`--check` says whether they are current; a test fails when they are not).

`sources/kfgqpc/` (also from `tools/fetch_sources.py`) is not read by the API; `checks/api.py` and
the tests marked `@sources` need it. `books/` is not read by the API. Python needs PyYAML.

The first call in a process loads and indexes the data (several seconds); indexes are cached per process, so reuse one
`Mushaf` and one process.

### Constructor

```python
Mushaf(edition: str = "sughra", options=(), farsh: str = "books")
```

| Argument | Values | Meaning |
| --- | --- | --- |
| `edition` | `"sughra"`, `"kubra"` | Model: only `"sughra"`. Old engine: `kubra` switches on the uṣūl tables' `kubra` extras (see [glossary](glossary.md): ṭuruq); the only modelled ones are `sakt_al:idris_sakt` and `sakt_mafsul:idris_sakt` (Idrīs). Any other value raises `ValueError`. |
| `options` | iterable of `"<table>:<id>"` | Model: none accepted. Old engine: extra wujūh named in the tables' `options` lists (`badal:aadan_ula_qasr`, `basmalah:arba_zuhr`, `hamz_waqf:rasm`, `hamzatayn_kalimatayn_muttafiq:warsh_ya`, `imala_ha_tanith:kisai_all_letters`, `rawm_ishmam:ha_damir_rawm_ishmam`); none has an `adds` entry, so none changes a reading. An unknown name raises `ValueError`. |
| `farsh` | `"books"`, `"budur"` | where farsh comes from. `books`: `data/farsh_books` (al-Wāfī and al-Īḍāḥ) with written text from `data/farsh_text`; the only source the model reads. `budur` (old engine only): `data/farsh` (al-Budūr, sūrahs 1-7), which has no written text, so its farsh words come back with `text=None`. Anything else raises `ValueError`. |

The model's `Mushaf.places` is `data/place_wujuh.yaml`'s entries. The old engine's object also exposes `edition`,
`options`, `source`, `profiles`, `constraints`; treat them as read-only.

## Identifiers

### Rāwī ids

From `mushaf_data/ruwat.py` (`RUWAT`; the model has its own copy in `mushaf_model/sources.py`; in the order of the qurrāʾ; `QARI` maps each qāriʾ to his two).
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

An unknown id raises `ValueError("unknown rāwī …")`.

### References

`parse_ref(ref)` turns a reference into `((sūrah, āyah), (sūrah, āyah or None))`; `None` means "to the
end of the sūrah". References are whole āyāt; there is no word-level reference.

| `ref` | `parse_ref(ref)` |
| --- | --- |
| `"2"` | `((2, 1), (2, None))` — the whole sūrah |
| `"2:255"` | `((2, 255), (2, 255))` |
| `"2:1-20"` | `((2, 1), (2, 20))` |
| `"1:1-2:20"` | `((1, 1), (2, 20))` — across sūrahs |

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
| an uṣūl category, e.g. `badal`, `madd_arid`, `imala_zad` | that category's wujūh, e.g. `qasr`, `tawassut`, `tul` | every key a rule asks in the span, one choice for the whole span. The model's keys and their values are `data/statements/keys.yaml` and the statements; the old engine's are `mushaf_data.usul.WUJUH`. |
| `<category>@<slot>`, e.g. `imala_zad@2:10:4` | that place's own wujūh | a place whose wujūh differ from the category's elsewhere (see [Place-fixed wujūh](#place-fixed-wujūh)) |
| `farsh:<slot>`, e.g. `farsh:1:6:2` | the text keys of the rāwī's farsh groups at that slot | a farsh word where the rāwī has more than one reading ([khulf](glossary.md)); books source only |
| `waqf` | waqf form labels, e.g. `tashil`, `ibdal_ya`, `hadhf` | the stop word of `khalaf_an_hamzah`, `khallad`, `hisham` when it has more than one [waqf](glossary.md) form |

Single-wajh categories are listed too (`{"ibdal_sakin": {"ibdal": [...]}}`); they are not a real choice
but show which rules the span holds.

A farsh text key is the group's text, plus ` +<feature>@<letter>` when the reading carries a feature
the letters cannot show (`farsh_features.group_key`). Real example, `m.choices("khallad", "1:6")`
(citations trimmed):

```
{"madd_arid": {"qasr": [...], "tawassut": [...], "ishba": [...]},
 "farsh:1:6:2": {"ٱلصِّرَٰطَ": [...], "ٱلصِّرَٰطَ +ishmam@2": [...]}}
```

## Methods

### `read(rawi, ref, choice=None, stop=None, marks=False) -> list[Word]`

One reading of the span: one `Word` per slot of `span(rawi, ref)`, in order.

| Argument | Meaning |
| --- | --- |
| `rawi` | a rāwī id |
| `ref` | a reference (see above) |
| `choice` | `{key: wajh}` (see [Choice keys](#choice-keys)); missing keys take the default |
| `stop` | `True`: stop ([waqf](glossary.md)) on the last word; `False`: read it joined ([waṣl](glossary.md)) to the next word, which is used as context but not returned; `None`: stop when the span ends at an āyah end, which for a whole-āyah reference is always |
| `marks` | fill `Rule.at` with the letters each rule changed (about 75% slower) |

`Word` fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `slot` | `str` | slot id |
| `hafs` | `str` | Ḥafṣ's text at the slot (an added slot: its stored text) |
| `text` | `str \| None` | the word as this rāwī reads it, after farsh, uṣūl and (at the stop) the waqf form. `None`: a farsh reading with no written text |
| `farsh` | `list[dict]` | the rāwī's farsh options here (below); `[]` where no farsh entry covers the slot |
| `rules` | `list[Rule]` | the uṣūl rules at this word, plus a `farsh_feature` rule where the farsh text carries one |
| `stop` | `bool` | this is the word the reading stops on |
| `waqf` | `str \| None` | the waqf form label taken (`khalaf_an_hamzah`, `khallad`, `hisham` only) |
| `tahrir` | `list[dict]` | al-Budūr's taḥrīr statements stored at this slot (`data/tahrir/budur.yaml` entries as stored: `place`, `readers`, `khulf`, `reading`, `condition`, `cite`, `quote`, `status`). Information only; not enforced |
| `source` | `str` | where the word's text before the uṣūl came from: `"hafs"`, `"farsh_text"`, or `"none"` (farsh with no text) |
| `wanted` | `str \| None` | `data/farsh_text`'s `wanted`: what the stored farsh text still lacks (flagged data) |

`Word.farsh` items: `reading` (the book's words for the reading), `cite`, `base` (True: the muṣḥaf's own
reading), `khulf` (True: this rāwī has it with a khulf), `aspect`, `entry` (`"<file>:<first place slots>"`).

`Rule` fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `cat` | `str` | engine category (a key of `usul.WUJUH`), or `"farsh_feature"` (`api.FARSH_FEATURE`) |
| `table` | `str` | the `data/usul` table that gives it (`"farsh_text"` for a farsh feature) |
| `case` | `str` | the table's case description |
| `wujuh` | `dict` | `{wajh: [cites]}` available to this rāwī here (for a farsh feature: `{group key: [cites]}`) |
| `chosen` | `str` | the wajh taken (for a farsh feature: the feature name, e.g. `ishmam`) |
| `text_visible` | `bool` | False: the text cannot show it (the `*` in the CLI) |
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
 "stop": false, "waqf": null, "tahrir": [{"place": ["2:4:10", "2:4:12"], "cite": "budur 19", …}],
 "source": "hafs", "wanted": null}
```

A farsh feature, `m.read("khalaf_an_hamzah", "1:7")` at `1:7:1`: `text` `صِرَٰطَ`, `source`
`"farsh_text"`, and a rule with `cat="farsh_feature"`, `chosen="ishmam"`, `text_visible=False`,
`at=[{"slot": "1:7:1", "clusters": [0]}]`, `feature={"name": "ishmam", "at": 0, "of": "ص", "into": "ز"}`.

Errors (`ValueError`): unknown rāwī; a wajh the key does not offer here; a `farsh:` text the rāwī does
not have at that slot; a `waqf` label the stop word does not have; a combination taḥrīr forbids.

### `choices(rawi, ref, stop=None) -> dict[str, dict]`

The span's open choices: `{key: {value: [cites]}}`, keys as in [Choice keys](#choice-keys). The first
value of each is the default. `farsh:` values cite the
farsh_text group's `from` list.

```
>>> m.choices("warsh", "2:1-5")          # trimmed
{"sakt_huruf": {"none": ["idah 188"]}, "silah_ha": {"none": ["wafi 68"]}, …,
 "badal": {"qasr": ["wafi 75"], "tawassut": ["wafi 75"], "tul": ["wafi 75"]},
 "muttasil": {"ishba": ["wafi 73"]},
 "madd_arid": {"qasr": ["wafi 79", "wafi 80"], "tawassut": [...], "ishba": [...]}}
>>> list(m.choices("khalaf_an_hamzah", "2:14")["waqf"])
["tashil", "ibdal_ya", "hadhf"]
```

The `waqf` forms are those of the stop word in the *default* reading. Another choice that changes the
stop word can give it other forms; `read` then raises for a label that word does not have. A `waqf` value cites the
pages of its derivations in the model, `mushaf_data.waqf` in the old engine.

### `count(rawi, ref, stop=None, limit=200_000) -> dict` (old engine only)

How many readings the span's choices make.

| Key | Meaning |
| --- | --- |
| `categories` | number of keys `choices()` returned (single-wajh ones included) |
| `product` | product of the number of values per key |
| `exact` | how many of those combinations taḥrīr allows (`farsh:` keys are not checked); `None` when `product > limit` |

`m.count("warsh", "2:1-5")` → `{"categories": 11, "product": 9, "exact": 6}`.

### `switches(rawi, ref, stop=None) -> Switches`

A fast way to read the same span under many choices. `sw = m.switches(rawi, ref)` records the default
reading once; `sw(choice)` returns `{slot: text}` for each slot whose `Word.text` differs from the
default, the same result as `read(rawi, ref, choice, stop)` compared word by word, and raises the same
`ValueError`. `sw.default` is `{slot: text}` of the default reading.

```
>>> sw = m.switches("warsh", "2:1-5")
>>> sw({"badal": "tul", "madd_arid": "ishba"})
{"2:4:10": "وَبِٱلَآخِرَةِ"}
```

The old engine reruns only the steps the changed keys reach (`mushaf_data/switches.py`; a choice with a `farsh:` or
`waqf` key, or a span where the recorded walk cannot be reused, is read whole with `read`). The model has no recorded
walk: it reads the span again under the choice and compares it with the default.

### `who(slot) -> list[dict]` (old engine only)

The twenty ruwāt grouped by what they read at one slot.

With `farsh="books"` and a `data/farsh_text` entry for the slot, each group is
`{text, feature, readers, khulf, base, from, note}` (plus `wanted` where set):

```
>>> m.who("1:4:1")                        # trimmed
[{"text": "مَٰلِكِ", "feature": null, "readers": ["shuba", "hafs", …], "khulf": [], "base": true, "from": [...], "note": null},
 {"text": "مَلِكِ", "feature": null, "readers": ["qalun", "warsh", …], "khulf": [], "base": false, …}]
```

Otherwise groups are built from the farsh entries' book words:
`{reading, cite, base, aspect, readers, khulf}`, with `reading` `"as the muṣḥaf (no farsh here)"` for
ruwāt with no farsh at the slot, and a group `{reading: "the word isn't in his reading", readers}` for
ruwāt for whom the slot is empty. Readers in every case add up to twenty.

### `explain(slot) -> dict` (old engine only)

Everything stored about one word, for debugging and review:

| Key | Meaning |
| --- | --- |
| `slot`, `hafs` | the slot and Ḥafṣ's text |
| `spine` | `data/spine/slots.yaml` entries (empty or added) for this slot |
| `farsh` | `{"books": [...], "budur": [...]}`: entries of both farsh tables at the slot (`place`, `words`, `where`, `class`, `options`, `file`) |
| `rules` | `{category: {table, case, ruwat: {rawi: wujuh}}}`: each rāwī's default reading of the āyah, per rule at this slot |
| `tahrir` | al-Budūr's statements at the slot |
| `tahrir_rules` | `{category: [{cite, note}]}`: al-Ḍabbāʿ's rows about the categories found |

`explain` reads the whole āyah for each of the twenty, so it costs twenty `read` calls.

### For renderers: `prepare`, `farsh_texts`, `stop_word`

`render/pack.py` precomputes every choice of a page, so it needs what `read` works from rather than one reading.

| Method | Returns |
| --- | --- |
| `prepare(rawi, ref, stop=None, choice=None) -> Prepared` | the first half of `read`, which a choice reaches only through its `farsh:` keys: a named tuple `(slots, words, stop, sub, farsh, occs, avail)`: the span's slots and words, the stop slot, the farsh texts (`sub`), each slot's farsh entries, the rule occurrences, and each choice's wujūh |
| `farsh_texts(rawi, slot) -> dict[str, list[str]]` | the rāwī's farsh readings at the slot: each text (a `farsh:<slot>` choice value) → the options it realises |
| `stop_word(rawi, ref, stop=None) -> str \| None` | the span's stop word as the default reading reads it, before its waqf form; `None` where there is no waqf form to choose (not a rāwī of the waqf chapter, no stop, a farsh word with no text) |

The old engine's `occs` are its rule occurrences. The model has none: its `occs` is a list of one `Occ` (category, word,
next word, key, the key it is tied to) per site of a choice key, carrying the relation's ties, and `tied(occs, avail)` reads
them. `tests/test_api.py` (`PublicFirstHalf`) checks the old engine's `prepare` against `read`; `tests/test_model_api.py`
and `tools/facade_parity.py` check the model's against the old engine.

### Module-level helpers

| Name | Meaning |
| --- | --- |
| `parse_ref(ref)` | see [References](#references) |
| `span(rawi, ref)` | the rāwī's slots in the reference |
| `hafs_text(slot)` | Ḥafṣ's text of a slot (added slots: their stored text) |
| `tied(occs, avail)` | finer cases folded into their parent category (used by `render/pack.py`) |
| `show(words)` | the CLI's text table for a `read` result (old engine only) |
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
   first value listed (the book's preferred one). `choice` overrides it. Keys the span does not hold are ignored; a
   value the key does not offer raises `ValueError`.
4. **Tied keys.** A key tied to another by the relation (a finer case whose values equal its parent's, or a tie such as
   Qālūn's ṣilah of the mīm) is left out of `choices()`, and `read` gives it the parent's value.
5. **Taḥrīr.** The selection is checked against the relation (`data/relations/`), in span scope: a row binds only where
   the span holds every key it names, a finer case counting as its parent. A refused combination raises `Refused`, a
   `ValueError` ("taḥrīr: {...} is not an allowed combination for <rāwī>") with the refusing rows in `.rows`. There is no
   repair: the caller must change the related keys together. For Warsh in 2:1-5, `{"badal": "tul"}` alone is refused
   (the default `madd_arid` is `qasr`), while `{"badal": "tul", "madd_arid": "ishba"}` reads. The statements in
   `Word.tahrir` are not enforced. The app judges the whole reading, which is stricter
   ([usul-model.md §5.5](usul-model.md#55-the-relation)).
6. **The stop.** With a stop, the last word is read in its pausal state; for `khalaf_an_hamzah`, `khallad` and `hisham`
   the stop forms are the waqf stratum's (the first form by default, or `choice["waqf"]`). `waqf` with no stop is
   ignored. Without a stop the next word (outside the span) is context, so rules across the word boundary (naql, idghām)
   apply. Nothing joins over a sūrah's end.

**The old engine** (`mushaf_data`, frozen) gets the same answers by another path: `usul.detect` finds every occurrence
in the words (35 regex detectors on Ḥafṣ's ḍabṭ, plus the places the tables list), each gets its wujūh in this order (a
`place_wujuh.yaml` entry, a listed entry anchored at the word, the place entry's `elsewhere`, the rāwī's profile),
`usul.apply` applies the chosen wujūh as ordered text transforms, `waqf.forms` gives the stop forms, and
`constraints.allowed` checks the selection (a constraint binds only when the choice holds every category it names).

### Place-fixed wujūh

`data/place_wujuh.yaml` (four entries today) fixes a rāwī's wujūh at one word. Where they differ from
the category's wujūh elsewhere, the place becomes its own key `<category>@<slot>`, so a choice for the
category never reaches the place and vice versa, whatever the span's order. From `m.choices("ibn_dhakwan",
"2:10")`: `"imala_zad@2:10:4": {"imala": ["place_wujuh"]}`. The same `@` key is used where a listed
uṣūl entry gives a word its own wujūh, and where the second count of the ruʾūs al-āy adds a wajh to an
imālah (Warsh, al-Dūrī ʿan Abī ʿAmr, al-Sūsī: the `count` statement; `RAS_COUNT` in the old engine).

## Command line

Only the old engine has one:

```
python3 -m mushaf_data.api RAWI REF [--farsh {books,budur}] [--edition EDITION] [--explain SLOT] [--json]
```

| Flag | Effect |
|---|---|
| `RAWI REF` | print `read(RAWI, REF)` as a table (default reading, default stop), then a line from `count` |
| `--farsh` | farsh source (default `books`) |
| `--edition` | `sughra` (default) or `kubra` |
| `--json` | print `read`'s words as JSON (`dataclasses.asdict`) instead of the table |
| `--explain SLOT` | print `explain(SLOT)` as JSON and nothing else; `RAWI` and `REF` are still required but unused |

There are no flags for `choice`, `stop`, `options` or `marks`; use Python for those. The model is read from Python
(`from render import engine`), or through the page views (`python3 -m render.page`, [render.md](render.md)).

## Known limits

- **Farsh is built for all 114 sūrahs** (`data/farsh_books/`, `data/farsh_text/`), but the batch of 18-114 is
  not yet reviewed against the pages: [STATUS.md](../STATUS.md). `data/farsh/` (al-Budūr's, sūrahs 1-7) is the old
  engine's `farsh="budur"` only.
- **`farsh="budur"`** (old engine) gives no written text: every non-muṣḥaf farsh word comes back `text=None`.
- **`options`** are accepted by the old engine but none is modelled yet, so they change nothing; the model accepts none.
- **Taḥrīr** covers only what `data/constraints.yaml` encodes (the relation is generated from it); `Word.tahrir` and
  `explain()["tahrir_rules"]` are statements for a reader, not checks.
- **Private use.** `checks/api.py` patches the old engine's private methods on an instance (`_occs`, `read`); on the model
  it only reads the default reading once. `render/` uses only the public methods.

## The uṣūl freeze

The old engine (`mushaf_data/api.py`, `switches.py`, `usul.py`, `usul_tables.py`, `cases.py`, `generate.py`,
`occurrences.py`, `waqf.py`, `constraints.py`, `profiles.py`, `counts.py`, `ruwat.py`, `spine.py`, `text.py`) and the
uṣūl data (`data/usul/`, `data/profiles.yaml`, `data/place_wujuh.yaml`, `data/constraints.yaml`, `data/tahrir/`,
`data/counts.yaml`, `data/spine/`…) are listed in `FROZEN` in `pipeline/usul_freeze.py`. `python3 -m pipeline.usul_freeze`
reports any frozen file that differs from `HEAD`, and a farsh batch stops on one. Changing them needs the procedure in
[extraction.md](extraction.md). The model's code (`mushaf_model/`) is not frozen. A new need (a new view, a new output
shape) goes in a module built on top of the API, as `render/page.py` and `render/pack.py` are.

See also: [glossary.md](glossary.md), [architecture.md](architecture.md), [usul-model.md](usul-model.md),
[06-api-spike.md](06-api-spike.md) (the first-cut note; superseded by this page).
