# The reading API (`mushaf_model/api.py`)

`Mushaf` answers one question: what does a given [rāwī](glossary.md) read in a given passage, word by word, and why.
It applies the rāwī's [uṣūl](glossary.md) (general rules) and [farsh](glossary.md) (word-specific readings) to the Ḥafṣ
text, picks one [wajh](glossary.md) per open choice, and returns each word's text with the rules, citations and
alternatives behind it. The web renderer (`render/page.py`, `render/pack.py`) and the checks (`checks/api.py`) are
built on it.

**One engine.** The engine is the uṣūl model's facade, `mushaf_model.api.Mushaf` ([usul-model.md](usul-model.md)); the
render, the checks and the tools all use it. It answers `read`, `prepare`, `choices`, `farsh_texts`, `stop_word`,
`switches`, `places`, `tied`, `parse_ref`, `span` and `hafs_text`. It has no `count`, `who`, `explain` or `show`, and no
command line. `edition="kubra"`, `options` and `farsh="budur"` raise `ValueError`: it reads the sughrā statements and
the books' farsh only.

The model offers a few single-valued keys, and hides (`api.HIDE`) multi-valued keys whose every site is one its own
reading shows to be none ([usul-model.md §8](usul-model.md#8-how-it-is-proved)).

## Minimal example

```python
from mushaf_model.api import Mushaf

m = Mushaf()                       # sughrā edition, no options, farsh from the books
for w in m.read("warsh", "2:4"):
    print(w.slot, w.text, [(r.cat, r.chosen) for r in w.rules])
```

Real output, trimmed (the first call in a process loads the data and takes a while):

```
2:4:2 يُومِنُونَ [('ibdal_sakin', 'ibdal')]
2:4:3 بِمَآ [('munfasil', 'ishba')]
…
2:4:10 وَبِٱلَاخِرَةِ [('naql', 'naql'), ('sakt_al', 'none'), ('badal', 'qasr')]
2:4:11 هُمۡ [('silah_mim', 'sukun')]
2:4:12 يُوقِنُونَ [('madd_arid', 'qasr')]
```

`(cat, wajh)` is a rule and the wajh taken.

## Setup

The API reads only files inside the repo:

| Input | Committed? | Made by | Used for |
| --- | --- | --- | --- |
| `sources/spine/hafs.jsonl` | no (gitignored) | `python3 -I tools/fetch_sources.py`, then `python3 tools/build_spine.py` | the Ḥafṣ word spine: every word id and its text. Missing → `FileNotFoundError` on the first read. |
| `data/spine/slots.yaml` | yes | — | slots added or emptied per rāwī (the projection) |
| `data/farsh_books/`, `data/farsh_text/` | yes | — | farsh entries and their written text |
| `data/statements/` | yes (edited by hand) | `python3 -m mushaf_model.validate` checks it | what each rāwī reads at each site: values, keys, tags, word lists, the idghām kabīr letter tables; its place statements give `Mushaf.places` ([data.md](data.md#statements)) |
| `data/relations/` | yes (edited by hand) | `python3 -m mushaf_model.validate` checks it | [taḥrīr](glossary.md): which wujūh may go together, and which choices move together ([data.md](data.md#relations)) |
| `data/tahrir/budur.yaml` | yes | — | taḥrīr statements, returned as information (optional: missing → empty) |
| `data/counts.yaml` | yes | — | the seven verse counts |

A change to a statement or a relation row reaches the model at once; the validator and the recorded output
(`tools/recorded.py`) show what it moved.

`sources/kfgqpc/` (also from `tools/fetch_sources.py`) is not read by the API; `checks/api.py` and
the tests marked `@sources` need it. `books/` is not read by the API. Python needs PyYAML.

The first call in a process loads and indexes the data; indexes are cached per process, so reuse one
`Mushaf` and one process.

### Constructor

```python
Mushaf(edition: str = "sughra", options=(), farsh: str = "books")
```

| Argument | Values | Meaning |
| --- | --- | --- |
| `edition` | `"sughra"` | the only value; any other raises `ValueError` (the kubrā edition is not modelled) |
| `options` | `()` | none is accepted; a non-empty value raises `ValueError` |
| `farsh` | `"books"` | where farsh comes from: `data/farsh_books` (al-Wāfī and al-Īḍāḥ) with written text from `data/farsh_text`; any other value raises `ValueError` |

`Mushaf.places` is the list of place statements of `data/statements/place_wujuh.yaml`; `edition`, `options` and
`source` are read-only attributes.

## Identifiers

### Rāwī ids

From `mushaf_core/ruwat.py` (`RUWAT`; `mushaf_model/sources.py` has a copy; in the order of the qurrāʾ; `QARI` maps each qāriʾ to his two).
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
| an uṣūl category, e.g. `badal`, `madd_arid`, `imala_zad` | that category's wujūh, e.g. `qasr`, `tawassut`, `tul` | every key a rule asks in the span, one choice for the whole span. The keys and their values are `data/statements/keys.yaml` and the statements. |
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
| `waqf` | `str \| None` | the waqf form label taken (`khalaf_an_hamzah`, `khallad`, `hisham` only) |
| `tahrir` | `list[dict]` | al-Budūr's taḥrīr statements stored at this slot (`data/tahrir/budur.yaml` entries as stored: `place`, `readers`, `khulf`, `reading`, `condition`, `cite`, `quote`, `status`). Information only; not enforced |
| `source` | `str` | where the word's text before the uṣūl came from: `"hafs"`, `"farsh_text"`, or `"none"` (farsh with no text) |
| `wanted` | `str \| None` | `data/farsh_text`'s `wanted`: what the stored farsh text still lacks (flagged data) |

`Word.farsh` items: `reading` (the book's words for the reading), `cite`, `base` (True: the muṣḥaf's own
reading), `khulf` (True: this rāwī has it with a khulf), `aspect`, `entry` (`"<file>:<first place slots>"`).

`Rule` fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `cat` | `str` | a choice key (`data/statements/keys.yaml`), or `"farsh_feature"` (`api.FARSH_FEATURE`) |
| `table` | `str` | the table of the key (`table` in `data/statements/keys.yaml`; `"farsh_text"` for a farsh feature) |
| `case` | `str` | the case's name: `data/statements/cases.yaml`, by table and the key's `case` (or `record`) number in `keys.yaml` |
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
{"sakt_huruf": {"none": ["idah 188"]}, "silah_ha": {"none": ["wafi 68"]}, "idgham_kabir": {"izhar": ["wafi 53"]}, …,
 "badal": {"qasr": ["wafi 75"], "tawassut": ["wafi 75"], "tul": ["wafi 75"]},
 "madd_arid": {"qasr": ["wafi 79", "wafi 80"], "tawassut": [...], "ishba": [...]}}
>>> list(m.choices("khalaf_an_hamzah", "2:14")["waqf"])
["tashil", "ibdal_ya", "hadhf"]
```

The `waqf` forms are those of the stop word in the *default* reading. Another choice that changes the
stop word can give it other forms; `read` then raises for a label that word does not have. A `waqf` value cites the
pages of its derivations.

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

`switches` reads the span again under the choice and compares it with the default.

### For renderers: `prepare`, `farsh_texts`, `stop_word`

`render/pack.py` precomputes every choice of a page, so it needs what `read` works from rather than one reading.

| Method | Returns |
| --- | --- |
| `prepare(rawi, ref, stop=None, choice=None) -> Prepared` | the first half of `read`, which a choice reaches only through its `farsh:` keys: a named tuple `(slots, words, stop, sub, farsh, occs, avail)`: the span's slots and words, the stop slot, the farsh texts (`sub`), each slot's farsh entries, the rule occurrences, and each choice's wujūh |
| `farsh_texts(rawi, slot) -> dict[str, list[str]]` | the rāwī's farsh readings at the slot: each text (a `farsh:<slot>` choice value) → the options it realises |
| `stop_word(rawi, ref, stop=None) -> str \| None` | the span's stop word as the default reading reads it, before its waqf form; `None` where there is no waqf form to choose (not a rāwī of the waqf chapter, no stop, a farsh word with no text) |

`occs` is a list of one `Occ` (category, word, next word, key, the key it is tied to) per site of a choice key,
carrying the relation's ties, and `tied(occs, avail)` reads them. `tests/test_api.py` (`PublicFirstHalf`) checks `prepare` against `read`.

### Module-level helpers

| Name | Meaning |
| --- | --- |
| `parse_ref(ref)` | see [References](#references) |
| `span(rawi, ref)` | the rāwī's slots in the reference |
| `hafs_text(slot)` | Ḥafṣ's text of a slot (added slots: their stored text) |
| `tied(occs, avail)` | finer cases folded into their parent category (used by `render/pack.py`) |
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

### Place-fixed wujūh

The place statements of `data/statements/place_wujuh.yaml` (four today) fix a rāwī's wujūh at one word. Where they differ from
the category's wujūh elsewhere, the place becomes its own key `<category>@<slot>`, so a choice for the
category never reaches the place and vice versa, whatever the span's order. From `m.choices("ibn_dhakwan",
"2:10")`: `"imala_zad@2:10:4": {"imala": ["place_wujuh"]}`. The same `@` key is used where a listed
uṣūl entry gives a word its own wujūh, and where the second count of the ruʾūs al-āy adds a wajh to an
imālah (Warsh, al-Dūrī ʿan Abī ʿAmr, al-Sūsī: the `count` statement).

## Command line

None. The model is read from Python (`from mushaf_model.api import Mushaf`), or through the page views
(`python3 -m render.page`, [render.md](render.md)).

## Known limits

- **Farsh is built for all 114 sūrahs** (`data/farsh_books/`, `data/farsh_text/`); the sūrahs from 18 on are not yet reviewed
  against the pages: [STATUS.md](../STATUS.md).
- **Taḥrīr** covers only what `data/relations/implications.yaml` and `equalities.yaml` encode; `Word.tahrir` is a
  statement for a reader, not a check.
- **Private use.** `checks/api.py` patches `read` on an instance to read the default reading once. `render/` uses only
  the public methods.

## Adding to the API

A new need (a new view, a new output shape) goes in a module built on top of the API, as `render/page.py` and
`render/pack.py` are.

See also: [glossary.md](glossary.md), [architecture.md](architecture.md), [usul-model.md](usul-model.md),
[06-api-spike.md](06-api-spike.md) (history: the first-cut note, superseded by this page).
