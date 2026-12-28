# Wujūh

Wujūh ("ways of reading"; this repository is `al-mushaf`) is a muṣḥaf for the twenty riwāyāt of the ten qurrāʾ (al-Shāṭibiyyah and al-Durrah). Pick a rāwī and
the options you want, and get one valid reading of any passage, drawn as a muṣḥaf page in the
browser. Built by Eisa and Yusuf, with Claude.

Three things live here:

- **Data** (`data/`): what each rāwī reads, taken from the qirāʾāt books, every row with its page.
- **An engine** (`engine/`, Rust, the uṣūl model): for a rāwī, a passage and a choice it gives the text of that
  reading, word by word, with the rules that made it ([docs/usul-model.md](docs/usul-model.md)). From Python it is
  `Mushaf.read(rawi, passage, choice)`.
- **A renderer** (`render/`, `web/`): the reading laid out on the 15-line Madinah page or a 13-line or 16-line Indo-Pak one with
  HarfBuzz and DigitalKhatt's fonts, in the Madinah or the IndoPak script, with an options panel.

## Where it stands

Uṣūl (the general rules) cover the whole Qurʾān for all twenty ruwāt. Farsh (the word-by-word
differences) is built for all 114 sūrahs. The readings cover every page of three page layouts (the 604-page Madinah
print, a 13-line Indo-Pak print and a 16-line one) with options for
all twenty ruwāt; the site publishes them as one set of files, which the web demo and the apps read
([docs/packs.md](docs/packs.md)). The day-to-day state, open questions and next steps are in [STATUS.md](STATUS.md).

## Quick start

Python 3.12 or later; a stable Rust toolchain ([rustup](https://rustup.rs)) for the engine; Node 22 or later for `web/`.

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
took (the first run builds the engine). The engine's own command reads it too: `./mushaf read warsh 1:1-3`. From Python:

```python
from mushaf_model.api import Mushaf
m = Mushaf()
m.read("warsh", "2:1-5")      # the words, each with its text and rules
m.choices("warsh", "2:1-5")   # the options this passage has
```

The full API is in [docs/api.md](docs/api.md).

To run the tests:

```bash
python3 tools/test.py                                  # the Python tests
cargo test --release --manifest-path engine/Cargo.toml   # the engine's tests
```

To see pages in the browser, build the page views and packs (`./mushaf build`) and start the demo; the other
commands and the second Python environment they need are in [docs/render.md](docs/render.md).

The books themselves (`python3 -I tools/fetch_books.py`, into `books/`) are needed only to read a page a row
cites: `python3 tools/book.py wafi 74`.

## Map of the repo

```
the books → data/ → engine/ (+ render/) → web/, mobile/
              ▲
       checks/, tests/
```

| Folder | Holds | Doc |
| --- | --- | --- |
| `data/` | the facts: the statements (what each rāwī reads), the relations (which wujūh go together), farsh, the page ledger, verse counts, page layout, the two poems | [docs/data.md](docs/data.md) |
| `engine/` | the engine in Rust: the uṣūl model, the builds of the packs, page views and stop data, the record | [docs/usul-model.md](docs/usul-model.md) |
| `mushaf_model/` | the Python client of the engine (`api.py`) and helpers for the checks | [docs/api.md](docs/api.md) |
| `mushaf_core/` | the shared base of the Python tools: the spine, paths, ruwāt, YAML, text, verse counts, farsh features | [docs/architecture.md](docs/architecture.md) |
| `render/`, `web/` | the layout tools and data, the TypeScript client and demo | [docs/render.md](docs/render.md) |
| `mobile/` | the app's Capacitor shell around the web app build (Android and iOS) | [mobile/README.md](mobile/README.md) |
| `checks/`, `tests/` | the engine against KFGQPC's eight published riwāyāt and every ruling read off the books | [docs/checks.md](docs/checks.md) |
| `tools/` | fetch sources and books, build the spine, run tests, read a book page, the farsh editor, `check.py` | [docs/checks.md](docs/checks.md) |
| `docs/` | reference docs, decisions | [docs/README.md](docs/README.md) |

Not in git: `books/`, `sources/` (fetched), `build/`, `web/public/` (generated).

How these fit together, and what the web render does and does not depend on:
[docs/architecture.md](docs/architecture.md).

## Ground rules

- **Every fact cites a book and page**, read from the page. Nothing is written from memory.
- **This repo is public; book text is never committed.** Data holds cites, not quotations; the one exception is the
  text of the two poems, `data/matn/`.
- **The books are the record; everything else is a test.** al-Wāfī and al-Īḍāḥ give the uṣūl and
  farsh. KFGQPC's texts are what the engine is checked against.
- **A change to a reading is shown, then accepted**: `./mushaf record check` shows which rāwī and sūrah moved
  ([docs/checks.md](docs/checks.md)).
- **Decisions on readings are recorded**, with their pages and dates, by topic in
  [docs/decisions.md](docs/decisions.md).

## Contributing

Read [STATUS.md](STATUS.md) for what is open, then the doc for the part you want to touch.

To correct the farsh, open the farsh editor:

```bash
.venv/bin/python tools/editor.py     # opens http://127.0.0.1:8765 in your browser
```

Pick a place: it shows Ḥafṣ's word in its āyah, what al-Wāfī and al-Īḍāḥ say, how each group of ruwāt
reads it, KFGQPC's word, and the book page. Correct a text, the statements, or say there is no farsh
there; each correction is checked as you type and saved to `data/farsh_books/` and `data/farsh_text/`
([docs/data.md](docs/data.md)).

A value in `data/statements/` or `data/relations/` is edited by hand
([docs/data.md](docs/data.md#how-to-add-a-wajh-by-hand)).

After either, `python3 tools/check.py` checks the files you changed and shows what the edit changes in every rāwī's
reading, with KFGQPC's verdict. Before a push, `python3 tools/ship.py` runs everything
([docs/checks.md](docs/checks.md)). Terms are in [docs/glossary.md](docs/glossary.md).

## Licence

The code is under the [MIT licence](LICENSE). The data, and the readings published from it, are under
[CC BY 4.0](data/LICENSE.md): use them with credit. What is not ours (the fonts, HarfBuzz, DigitalKhatt's line setting,
KFGQPC's texts, QUL's layout) keeps its own terms: [`web/licenses/`](web/licenses/),
[`tools/sources.tsv`](tools/sources.tsv), and the table at the end of [docs/render.md](docs/render.md).

**The name Wujūh and its logo** (the wāw, and the icons made from it) are not under these licences. If you publish your own
version, give it another name and logo. You may name Wujūh to credit it, or to say what your work is made from.
