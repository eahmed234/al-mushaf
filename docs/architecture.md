# How the repo fits together

One picture, then what each folder is and whether the web render depends on it.

```
 books/ (gitignored)                     sources/ (gitignored)
 al-Wāfī, al-Īḍāḥ, al-Budūr, …           KFGQPC texts, DigitalKhatt font and lines
        │                                        │
        │ read by hand, each fact with its page  │ tools/build_spine.py
        ▼                                        ▼
 data/  the facts, each with a page cite    sources/spine/hafs.jsonl  (the Ḥafṣ words)
   statements/  relations/                       │
   farsh_books/  farsh_text/                     │
   ledger/  counts, layout/, matn/ …             │
        └──────────────┬─────────────────────────┘
                       ▼
 engine/        the engine, in Rust: a rāwī and a passage → words + rules         docs/usul-model.md
                reads data/statements, data/relations, the farsh files
                mushaf_model/ asks it from Python                                docs/api.md
                       │
                       ▼
 ./mushaf build page views (one rāwī, one page), reading packs (every choice     docs/render.md
                of a page, as tables), stop data and madd data
                       │   build/page, build/pack, build/stop, build/madd_data  (gitignored)
                       ▼
 web/           scripts/assets.mjs → web/public/  (cites cut to book + page)
                the three builds cut again, stored once: data/v6/                 docs/packs.md
                browser: resolve the choice → shape (HarfBuzz) → lay out, justify → paint

 checks/, tests/   compare the engine with KFGQPC's eight riwāyāt, the page ledger and the books' own lists
```

Rust and Python run at build time only. The browser gets static JSON and the fonts; it knows no qirāʾāt rule.

## The folders

| Folder | What it is | On the path to the web render? |
| --- | --- | --- |
| `data/` | The facts: what each rāwī reads (statements), which wujūh go together (relations), farsh places and their text, verse counts, page layout. Committed, reviewed, every row cited. Schemas: [data.md](data.md) | yes |
| `engine/` | The engine (the uṣūl model), in Rust: the rules, the pack, page view, stop data and madd data builds, the record, the validator. Its command is `mushaf`, its tests `engine/tests/`. [usul-model.md](usul-model.md) | yes |
| `mushaf_model/` | The Python client of the engine: `api.py` (`Mushaf`) asks the compiled library; beside it the data files as they are written, and their check. [api.md](api.md) | no: the checks and tools use it |
| `mushaf_core/` | The shared base of the Python tools: the spine, paths, ruwāt, YAML, text and word skeletons, verse counts, farsh files and features. It holds no rule; `mushaf_model`, `render`, `checks` and `tools` import it, never the reverse | yes |
| `render/` | The layout tools: `lines.py` / `lines13.py` / `lines15.py` / `lines16.py` / `numbering.py` / `marks.py` / `ruku*.py` / `pause_signs.py` (layout data), the verses of the rulings, `shapes.py` (the shape dump). [render.md](render.md) | yes |
| `web/` | The TypeScript client: `src/` is the renderer and the reader (`reader.ts`, `reader/`), `scripts/` are build and report tools, `test/` its tests. [render.md](render.md) | yes |
| `mobile/` | The apps: a Capacitor shell around `web/`'s app build with the published readings of all twenty ruwāt inside. [mobile/README.md](../mobile/README.md) | yes |
| `checks/` | The engine against other sources (KFGQPC, the page ledger, al-Budūr's lists). [checks.md](checks.md) | no |
| `tests/` | `unittest` modules for all of the above. [checks.md](checks.md) | no |
| `tools/` | Fetching sources and books, building the spine, the test runner, the page reader `book.py`, the farsh editor `editor.py` (with `editor/`), the check of a data edit `check.py` | setup only |
| `docs/` | These documents | no |
| `books/`, `sources/`, `build/`, `web/public/` | Gitignored: fetched inputs and generated outputs | inputs and outputs |

## What a reading is made of

`Mushaf.read("warsh", "2:1-5")` does this (the engine; [usul-model.md](usul-model.md) has the design):

1. **The passage** (`engine/src/span.rs`): the rāwī's slots in the span, the word after them as context, where the passage stops,
   and for each farsh word the group of readers he follows.
2. **Words as segments**: each word is a base word (the Ḥafṣ word from the spine, decoded into letters with their tags,
   his uṣūl un-applied) or, at a farsh place in `data/farsh_books/`, the variant decoded from `data/farsh_text/`.
3. **Rules, by stratum**: word shape, hamz, idghām, imālah, madd, and at a stop the waqf of Ḥamzah. Each site asks
   `data/statements/` for the rāwī's values there; the first is the default, `choice` overrides it. Rules change
   segments and say which ones, so each change is recorded with its cite.
4. **Taḥrīr**: `data/relations/` refuses a selection that is not an allowed combination and says which row refused it.
5. **The writer** turns the segments back into text with the Madinah ḍabṭ and the spine's pause signs.

The result is the word's text plus the list of rules that made it, each with its cite. The page view turns rules into
marks and options; the checks compare the text with KFGQPC's.

`data/statements/` and `data/relations/` are edited by hand, each value with its page; `python3 -m mushaf_model.validate`
checks them ([data.md](data.md#statements)).

## Two rules that shape everything

- **The repo is public and book text is never committed.** `data/` holds page cites, not
  quotations, but for the few words in which a book names a farsh reading, kept with the cite; `checks.book_quotes` looks for a book's words in every tracked file, and the web build fails if Arabic is left in a published cite. The one exception is the text of al-Shāṭibiyyah and the Durrah
  (`data/matn/`; [decisions.md](decisions.md), "The two poems").
- **A change to a reading is shown, then accepted.** `./mushaf record check` holds the engine's output against its
  record (which rāwī and sūrah moved), `checks.api` compares it with KFGQPC's prints, and the pages decide. See
  [checks.md](checks.md).

## Setting up

The engine needs a stable Rust toolchain ([rustup](https://rustup.rs)) and no Python package: `./mushaf help` lists its
commands (the wrapper at the root runs `engine/` through cargo), and `mushaf_model` builds the library itself when a
source is newer.

The Python tools run on plain `python3` with PyYAML. Anything that shapes text or reads PDFs
(`render.shapes`, the review and print sheets) needs the `render` extras of `pyproject.toml`:
`python3 -m venv .venv && .venv/bin/pip install -e ".[render]"`, then `.venv/bin/python` from the repo root.
