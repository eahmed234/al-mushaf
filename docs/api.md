# The reading API (`mushaf_data/api.py`)

`mushaf_data.api.Mushaf` answers one question: what does a given [rāwī](glossary.md) read in a given
passage, word by word, and why. It applies the rāwī's [uṣūl](glossary.md) (general rules) and
[farsh](glossary.md) (word-specific readings) to the Ḥafṣ text, picks one [wajh](glossary.md) per open
choice, and returns each word's text with the rules, citations and alternatives behind it. The web
renderer (`render/page.py`, `render/pack.py`) and the checks (`checks/api.py`) are built on it.

**Two engines, one call signature.** Since stage 4 (2026-12-10) render, the checks and the tools read the uṣūl model's
facade, `mushaf_model.api.Mushaf`, which answers the calls documented here from the model (docs/usul-model.md,
"Stage 1" and "Stage 4"); `render/engine.py` picks it (`MUSHAF_ENGINE`, `--engine old` for this one). This document
describes the old engine, `mushaf_data.api.Mushaf`, frozen and kept selectable until stage 5. The facade reads the
sughrā edition with no options and the books' farsh only; its rule records name the old engine's categories.

## Minimal example

```python
from mushaf_data.api import Mushaf

m = Mushaf()                                  # sughrā edition, no options, farsh from the books
for w in m.read("warsh", "2:4"):
    print(w.slot, w.text, [(r.cat, r.chosen) for r in w.rules])
```

The same from the command line (real output, trimmed):

```
$ python3 -m mushaf_data.api warsh 2:1-5
2:1:1      الٓمٓ                  sakt_huruf=none
2:2:1      ذَٰلِكَ
…
2:3:2      يُومِنُونَ             ibdal_sakin=ibdal
…
2:4:10     وَبِٱلَاخِرَةِ         naql=naql, sakt_al=none*, badal=qasr
2:4:11     هُمۡ                   silah_mim=sukun
…
2:5:8      ٱلۡمُفۡلِحُونَ         madd_arid=qasr* ■

36 words; 11 categories; 9 combinations, 6 after taḥrīr
```

`cat=wajh` is a rule and the wajh taken; `*` marks a rule the written text cannot show (a madd length,
a sakt); `■` marks the word the reading stops on.

## Setup

The API reads only files inside the repo:

| Input | Committed? | Made by | Used for |
| --- | --- | --- | --- |
| `sources/spine/hafs.jsonl` | no (gitignored) | `python3 -I tools/fetch_sources.py`, then `python3 tools/build_spine.py` | the Ḥafṣ word spine: every word id and its text (`mushaf_data/spine.py`). Missing → `FileNotFoundError` on the first read. |
| `data/spine/slots.yaml` | yes | — | slots added or emptied per rāwī (the projection) |
| `data/usul/`, `data/categories.yaml`, `data/profiles.yaml` | yes | — | uṣūl tables and per-rāwī wujūh |
| `data/place_wujuh.yaml` | yes | — | wujūh fixed at named places |
| `data/constraints.yaml` | yes | — | [taḥrīr](glossary.md): which wujūh may go together |
| `data/tahrir/budur.yaml`, `data/tahrir/dabba.yaml` | yes | — | taḥrīr statements, returned as information (optional: missing → empty) |
| `data/counts.yaml` | yes | — | verse ends per count (ruʾūs al-āy) |
| `data/farsh_books/`, `data/farsh_text/` | yes | — | farsh entries and their written text (`farsh="books"`) |
| `data/farsh/` | yes | — | al-Budūr's farsh entries (`farsh="budur"`) |

`sources/kfgqpc/` (also from `tools/fetch_sources.py`) is not read by the API; `checks/api.py` and
the tests marked `@sources` need it. `books/` is not read by the API. Python needs PyYAML
(`mushaf_data/yamlio.py`).

Load time is about two seconds for the first call in a process (the CLI example above runs in 2.3 s);
indexes are cached per process with `lru_cache`, so reuse one `Mushaf` and one process.

### Constructor

```python
Mushaf(edition: str = "sughra", options=(), farsh: str = "books")
```

| Argument | Values | Meaning |
| --- | --- | --- |
| `edition` | `"sughra"`, `"kubra"` | `kubra` switches on the uṣūl tables' `kubra` extras (see [glossary](glossary.md): ṭuruq). Today the only modelled ones are `sakt_al:idris_sakt` and `sakt_mafsul:idris_sakt` (Idrīs). Any other value raises `ValueError` (from `usul_tables.active`). |
| `options` | iterable of `"<table>:<id>"` | extra wujūh named in the tables' `options` lists. Accepted names today: `badal:aadan_ula_qasr`, `basmalah:arba_zuhr`, `hamz_waqf:rasm`, `hamzatayn_kalimatayn_muttafiq:warsh_ya`, `imala_ha_tanith:kisai_all_letters`, `rawm_ishmam:ha_damir_rawm_ishmam`. None of these has an `adds` entry, so none changes a reading yet. An unknown name raises `ValueError`. |
| `farsh` | `"books"`, `"budur"` | where farsh comes from. `books`: `data/farsh_books` (al-Wāfī and al-Īḍāḥ) with written text from `data/farsh_text`. `budur`: `data/farsh` (al-Budūr), which has no written text, so its farsh words come back with `text=None`. Anything else raises `ValueError`. |

Attributes a caller may read: `edition`, `options`, `source` (the farsh value), `profiles` (per-rāwī
wujūh after edition and options), `constraints` (parsed `data/constraints.yaml`), `places` (parsed
`data/place_wujuh.yaml`). Treat them as read-only; they are shared.

## Identifiers

### Rāwī ids

From `mushaf_data/ruwat.py` (`RUWAT`, in the order of the qurrāʾ; `QARI` maps each qāriʾ to his two).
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
| an uṣūl category, e.g. `badal`, `madd_arid`, `imala_zad` | that category's wujūh, e.g. `qasr`, `tawassut`, `tul` | every category the span holds for the rāwī, one choice for the whole span. The 83 engine categories and their possible wujūh are `mushaf_data.usul.WUJUH`. |
| `<category>@<slot>`, e.g. `imala_zad@2:10:4` | that place's own wujūh | a place whose wujūh differ from the category's elsewhere (see [Place-fixed wujūh](#place-fixed-wujuh)) |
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
value of each is the default. `waqf` values cite `["mushaf_data.waqf"]`; `farsh:` values cite the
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
stop word can give it other forms; `read` then raises for a label that word does not have.

### `count(rawi, ref, stop=None, limit=200_000) -> dict`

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

It reruns only the engine steps the changed keys reach (`mushaf_data/switches.py`). A choice with a
`farsh:` or `waqf` key, or a span where the recorded walk cannot be reused (`Trace.ok` false), is read
whole with `read`.

### `who(slot) -> list[dict]`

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

### `explain(slot) -> dict`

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

`tests/test_api.py PublicFirstHalf` checks that `prepare` is exactly `read`'s first half.

### Module-level helpers

| Name | Meaning |
| --- | --- |
| `parse_ref(ref)` | see [References](#references) |
| `span(rawi, ref)` | the rāwī's slots in the reference |
| `hafs_text(slot)` | Ḥafṣ's text of a slot (added slots: their stored text) |
| `tied(occs, avail)` | finer cases folded into their parent category (used by `render/pack.py`) |
| `show(words)` | the CLI's text table for a `read` result |
| `FARSH_FEATURE` | `"farsh_feature"`, the `Rule.cat` of a farsh feature |

## How a reading is chosen

1. **The words.** The span is the rāwī's projection of the spine (`span`). Each word starts from
   Ḥafṣ's text, or, where the rāwī has a farsh reading other than the muṣḥaf's, from the
   `data/farsh_text` group he reads (the first group, or the one named by `farsh:<slot>`). A farsh
   word with no written text keeps Ḥafṣ's text for detection, drops its own rules, and returns
   `text=None`, `source="none"`.
2. **The rules.** The engine (`mushaf_data/usul.py`) detects every uṣūl occurrence in the words and
   gives each its wujūh for this rāwī, in this order: a `data/place_wujuh.yaml` entry for that very
   word; a listed entry of the uṣūl table anchored at the word; the place entry's `elsewhere`; the
   rāwī's profile (`data/profiles.yaml`). A category the rāwī has no entry for reads as Ḥafṣ (cite
   `as_hafs`).
3. **One wajh per key for the whole span.** The convention is the profiles': a category's choice
   applies to every occurrence in the span. The default is the first wajh listed (the book's
   preferred one). `choice` overrides it. Keys the span does not hold are ignored; a wajh the key
   does not offer raises `ValueError`.
4. **Tied keys.** A finer table case (`mushaf_data/cases.py`, e.g. a sub-case of an imālah or ibdāl
   category) whose wujūh for this rāwī are the same as its parent category's is *tied*: `choices()`
   leaves it out and `read` gives it the parent's wajh. A value passed for a tied key is checked
   against its wujūh but then replaced by the parent's.
5. **Taḥrīr.** After the reading is built, the full set of chosen wujūh is tested against
   `data/constraints.yaml` (`constraints.allowed`). A constraint binds only when the choice has every
   category it names and it is not `enforced: false`; a finer case also counts as its parent category
   for this test (`constraints.as_base`). A forbidden combination raises
   `ValueError("taḥrīr: {...} is not an allowed combination for <rāwī>")`. There is no repair: the
   caller must change the related keys together. For Warsh in 2:1-5, `{"badal": "tul"}` alone is
   refused (the default `madd_arid` is `qasr`), while `{"badal": "tul", "madd_arid": "ishba"}` reads.
   The statements in `Word.tahrir` and `explain()["tahrir_rules"]` are not enforced.
6. **The stop.** With a stop, the last word is detected in its pausal state; for
   `khalaf_an_hamzah`, `khallad` and `hisham` the waqf forms of `mushaf_data/waqf.py` are applied to
   the word as read (first form by default, or `choice["waqf"]`). `waqf` with no stop is ignored.
   Without a stop the next word (outside the span) is read as context, so rules across the word
   boundary (naql, idghām) apply.

### Place-fixed wujūh

`data/place_wujuh.yaml` (four entries today) fixes a rāwī's wujūh at one word. Where they differ from
the category's wujūh elsewhere, the place becomes its own key `<category>@<slot>`, so a choice for the
category never reaches the place and vice versa, whatever the span's order. From `m.choices("ibn_dhakwan",
"2:10")`: `"imala_zad@2:10:4": {"imala": ["place_wujuh"]}`. The same `@` key is used where a listed
uṣūl entry gives a word its own wujūh, and where the second count of the ruʾūs al-āy adds a wajh to an
imālah (`RAS_COUNT`: Warsh, al-Dūrī ʿan Abī ʿAmr, al-Sūsī).

## Command line

```
python3 -m mushaf_data.api RAWI REF [--farsh {books,budur}] [--edition EDITION] [--explain SLOT] [--json]
```

| Flag | Effect |
| --- | --- |
| `RAWI REF` | print `read(RAWI, REF)` as a table (default reading, default stop), then a line from `count` |
| `--farsh` | farsh source (default `books`) |
| `--edition` | `sughra` (default) or `kubra` |
| `--json` | print `read`'s words as JSON (`dataclasses.asdict`) instead of the table |
| `--explain SLOT` | print `explain(SLOT)` as JSON and nothing else; `RAWI` and `REF` are still required but unused |

There are no flags for `choice`, `stop`, `options` or `marks`; use Python for those.

## Known limits

- **Farsh exists for sūrahs 1–17 only** (`data/farsh_books/` and `data/farsh_text/` hold
  `001.yaml`–`017.yaml`; `data/farsh/`, al-Budūr's, `001`–`007`). Elsewhere there is no error and no
  warning: every rāwī reads Ḥafṣ's words with his uṣūl applied, `Word.farsh` is `[]`, `source` is
  `"hafs"`. Such output is wrong wherever a farsh difference exists.
- **`farsh="budur"`** gives no written text: every non-muṣḥaf farsh word comes back `text=None`.
- **`options`** are accepted but none is modelled yet, so they change nothing.
- **Taḥrīr** covers only what `data/constraints.yaml` encodes; `Word.tahrir` and `tahrir_rules` are
  statements for a reader, not checks.
- **`stop=None`** with a span whose last āyah ends on a slot that is empty for the rāwī: the code
  compares the last slot read with the next Ḥafṣ word, so it may read waṣl there. Not verified
  whether any such slot exists.
- **Private use.** `checks/api.py` temporarily replaces `Mushaf._occs` and `Mushaf.read` on an
  instance; changes to those private methods affect it. `render/` uses only the public methods.

## The uṣūl freeze

`api.py`, `switches.py` and the engine modules it uses (`usul.py`, `usul_tables.py`, `cases.py`,
`generate.py`, `occurrences.py`, `waqf.py`, `constraints.py`, `profiles.py`, `counts.py`, `ruwat.py`,
`spine.py`, `text.py`), together with the uṣūl data (`data/usul/`, `data/profiles.yaml`,
`data/place_wujuh.yaml`, `data/constraints.yaml`, `data/tahrir/`, `data/counts.yaml`, `data/spine/`…),
are listed in `FROZEN` in `pipeline/usul_freeze.py`. `python3 -m pipeline.usul_freeze` reports any
frozen file that differs from `HEAD`, and a farsh batch stops on one. Changing them needs the
procedure in [extraction.md](extraction.md). A new need (a new view, a new output shape) goes in a
module built on top of the API, as `render/page.py` and `render/pack.py` are.

See also: [glossary.md](glossary.md), [architecture.md](architecture.md),
[06-api-spike.md](06-api-spike.md) (the first-cut note; superseded by this page).
