# al-Mushaf

A muṣḥaf for the twenty riwāyāt of the ten qurrāʾ (al-Shāṭibiyyah and al-Durrah). Pick a rāwī and
the options you want, and get one valid reading of any passage, drawn as a muṣḥaf page in the
browser. Built by Eisa and Yusuf, with Claude.

Three things live here:

- **Data** (`data/`): what each rāwī reads, taken from the qirāʾāt books, every row with its page.
- **An engine** (`mushaf_model/`, the uṣūl model): `Mushaf.read(rawi, passage, choice)` gives the text of that
  reading, word by word, with the rules that made it ([docs/usul-model.md](docs/usul-model.md)).
- **A renderer** (`render/`, `web/`): the reading laid out on the 15-line Madinah page with
  HarfBuzz and the DigitalKhatt font, with an options panel.

## Where it stands

Uṣūl (the general rules) cover the whole Qurʾān for all twenty ruwāt. Farsh (the word-by-word
differences) is built for all 114 sūrahs. The reading packs cover all 604 pages with options for
all twenty ruwāt; the web demo and the apps read them ([docs/packs.md](docs/packs.md)). The day-to-day state, open questions and next steps are in
[STATUS.md](STATUS.md).

## Quick start

Python 3.12 or later; Node 22 or later for `web/`.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[render]"   # PyYAML, plus HarfBuzz and PyMuPDF for rendering
```

The commands below run with `.venv/bin/python` (or with the venv activated) from the repo root.

```bash
python3 -I tools/fetch_sources.py   # KFGQPC texts and fonts, DigitalKhatt → sources/ (sha256-checked)
```

```bash
python3 tools/build_spine.py        # the Ḥafṣ word spine → sources/spine/hafs.jsonl
```

```bash
.venv/bin/python -c "
from mushaf_model.api import Mushaf
m = Mushaf()
for w in m.read('warsh', '1:1-3'): print(w.slot, w.text, [(r.cat, r.chosen) for r in w.rules])
"
```

The last command prints Warsh's reading of 1:1-3, one word a line, with the rules that applied and the wajh each
took. From Python:

```python
from mushaf_model.api import Mushaf
m = Mushaf()
m.read("warsh", "2:1-5")      # the words, each with its text and rules
m.choices("warsh", "2:1-5")   # the options this passage has
```

The full API is in [docs/api.md](docs/api.md).

To run the tests:

```bash
python3 tools/test.py
```

To see pages in the browser, export the page views and packs and start the demo; the commands and
the second Python environment they need are in [docs/render.md](docs/render.md).

The books themselves (`python3 -I tools/fetch_books.py`, into `books/`) are needed only to extract
new data or to read a page a row cites: `python3 tools/book.py wafi 74`.

## Map of the repo

```
books → pipeline/ → data/ → mushaf_model/ → render/ → web/
                              ▲
                     checks/, tests/
```

| Folder | Holds | Doc |
| --- | --- | --- |
| `data/` | the facts: the statements (what each rāwī reads), the relations (which wujūh go together), farsh, verse counts, page layout | [docs/data.md](docs/data.md) |
| `mushaf_model/` | the engine: the uṣūl model and its facade `api.py` | [docs/usul-model.md](docs/usul-model.md), [docs/api.md](docs/api.md) |
| `mushaf_core/` | the shared base: the spine, paths, cache, ruwāt, YAML, text, verse counts, farsh features | [docs/architecture.md](docs/architecture.md) |
| `render/`, `web/` | page views, reading packs, the TypeScript client and demo | [docs/render.md](docs/render.md) |
| `mobile/` | the app's Capacitor shell around the web app build (Android; iOS on branch `ios-shell`) | [mobile/README.md](mobile/README.md) |
| `pipeline/` | how book pages become `data/`: prompts, validators, builders, the farsh builds | [docs/extraction.md](docs/extraction.md) |
| `checks/`, `tests/` | the engine against KFGQPC's eight published riwāyāt, al-Futūḥ and the books' lists | [docs/checks.md](docs/checks.md) |
| `tools/` | fetch sources and books, build the spine, run tests, read a book page, the farsh editor, `check.py`, `recorded.py` | [docs/checks.md](docs/checks.md) |
| `docs/` | reference docs, decisions, history | [docs/README.md](docs/README.md) |

Not in git: `books/`, `sources/` (fetched), `build/`, `web/public/` (generated), `pipeline/out/`,
`pipeline/work/` (model outputs that quote the books).

How these fit together, and what the web render does and does not depend on:
[docs/architecture.md](docs/architecture.md).

## Ground rules

- **Every fact cites a book and page**, read from the page. Nothing is written from memory.
- **This repo is public; book text is never committed.** Data holds cites, not quotations.
- **The books are the record; everything else is a test.** al-Wāfī and al-Īḍāḥ give the uṣūl and
  farsh. KFGQPC's texts and *al-Futūḥ al-Bāhira* are what the engine is checked against.
- **A change to a reading is shown, then accepted**: `tools/recorded.py` shows which rāwī and sūrah moved
  ([docs/extraction.md](docs/extraction.md) section 3).
- **Decisions on readings are recorded**, with their pages and dates, by topic in
  [docs/decisions.md](docs/decisions.md).

## Contributing

Read [STATUS.md](STATUS.md) for what is open, then the doc for the part you want to touch. A
correction to the farsh goes in `data/farsh_edits/`. The easy way is the farsh editor:

```bash
.venv/bin/python tools/editor.py     # opens http://127.0.0.1:8765 in your browser
```

Pick a place: it shows Ḥafṣ's word in its āyah, what al-Wāfī and al-Īḍāḥ say, how each group of ruwāt
reads it, KFGQPC's word, and the book page. Correct a text, the statements, or say there is no farsh
there; each correction is checked as you type, saved to the edits file, and built with **Apply**.
Without the editor, `python3 -m pipeline.farsh_edits show 9:19:2` prints a place as an edit to copy
and `apply 9` rebuilds the sūrah's farsh files with it
([docs/data.md](docs/data.md#farsh_editssssyaml)). After
an edit to the farsh or the statements, `python3 tools/check.py` checks the files
you changed and shows what the edit changes in every rāwī's reading, with KFGQPC's and al-Futūḥ's
verdicts ([docs/checks.md §4](docs/checks.md)). A value in `data/statements/` or `data/relations/` is edited by hand ([docs/data.md](docs/data.md#how-to-add-a-wajh-by-hand)) and checked with `python3 -m mushaf_model.validate` and `python3 tools/recorded.py check --quick`. Run `python3 tools/test.py` before you finish, and
the checks [docs/checks.md](docs/checks.md) lists for your kind of change. Terms are in [docs/glossary.md](docs/glossary.md).

Sources and licences are listed in [`tools/sources.tsv`](tools/sources.tsv) and
[`web/licenses/`](web/licenses/).
