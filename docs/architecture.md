# How the repo fits together

One picture, then what each folder is and whether the web render depends on it.

```
 books/ (gitignored)                     sources/ (gitignored)
 al-Wāfī, al-Īḍāḥ, al-Budūr, …           KFGQPC texts, DigitalKhatt font and lines
        │                                        │
        │ pipeline/  model readers + builders     │ tools/build_spine.py
        ▼                                        ▼
 data/  the facts, each with a page cite    sources/spine/hafs.jsonl  (the Ḥafṣ words)
   usul/  farsh_books/  farsh_text/              │
   farsh_edits/ (hand fixes the builds apply)    │
   constraints, counts, layout/ …                │
        └──────────────┬─────────────────────────┘
                       ▼
 mushaf_model/  the engine:  Mushaf.read(rawi, ref, choice) → words + rules      docs/api.md, usul-model.md
                (render/engine.py picks it; the old engine mushaf_data/ with --engine old)
                       │
                       ▼
 render/        page.py → page view JSON (one rāwī, one page)                    docs/render.md
                pack.py → reading packs (every choice of a page, as tables)
                       │   build/page, build/pack  (gitignored)
                       ▼
 web/           scripts/assets.mjs → web/public/  (cites cut to book + page)
                browser: resolve the choice → shape (HarfBuzz) → lay out, justify → paint

 checks/, tests/   compare the engine with KFGQPC's eight riwāyāt, al-Futūḥ and the books' own lists
```

Python runs at build time only. The browser gets static JSON and a font; it knows no qirāʾāt rule.

## The folders

| Folder | What it is | On the path to the web render? |
| --- | --- | --- |
| `data/` | The facts: uṣūl tables, farsh places and their text, taḥrīr constraints, verse counts, page layout. Committed, reviewed, every row cited. Schemas: [data.md](data.md) | yes |
| `mushaf_model/` | The engine since stage 4 (2026-12-10): the uṣūl model, and `api.py`, its facade with the old engine's call signature. `render/engine.py` picks the engine for render, the checks and the tools (`MUSHAF_ENGINE`, `--engine old`). [usul-model.md](usul-model.md) | yes |
| `mushaf_data/` | The old engine (frozen; selectable until stage 5) and the loaders both read (spine, paths, cache, ruwāt). `api.py` is its entry point (`Mushaf`); `usul.py` detects where each rule applies and transforms the text; `usul_tables.py`, `cases.py`, `profiles.py`, `constraints.py`, `counts.py`, `waqf.py`, `spine.py` load the data. [api.md](api.md) | yes |
| `render/` | From a reading to a page: `page.py` (page view), `pack.py` (reading packs), `lines.py` / `numbering.py` / `marks.py` / `ruku*.py` (layout data). [render.md](render.md) | yes (`layout.py`, off the live path, recovers KFGQPC's line breaks for `tools/line_samples.py`; the old renderer's reference outputs are in `tests/fixtures/old_renderer/`) |
| `web/` | The TypeScript client and demo: `src/` is the renderer, `scripts/` are build and report tools, `test/` its tests. [render.md](render.md) | yes |
| `mobile/` | The apps: a Capacitor shell around `web/`'s app build with the packs of all twenty ruwāt inside. [mobile/README.md](../mobile/README.md) | yes |
| `pipeline/` | How book pages became `data/`: prompts for the model readers, validators, builders, the farsh batch, the uṣūl freeze and its guards. [extraction.md](extraction.md) | no: it writes `data/`, nothing reads it at render time |
| `checks/` | The engine against other sources (KFGQPC, al-Futūḥ, al-Budūr's lists). [checks.md](checks.md) | no (one helper, `checks.kfgqpc.skel`, is imported by `render/lines.py`) |
| `tests/` | `unittest` modules for all of the above. [checks.md](checks.md) | no |
| `tools/` | Fetching sources and books, building the spine, the test runner, the page reader `book.py`, the farsh editor `editor.py` (with `editor/`), the check of a data edit `check.py`, the proofs `golden.py` and `thaw_diff.py` | setup only |
| `docs/` | These documents. `01`-`06` and `spike/` are from the project's first weeks and are kept as history | no |
| `spike/` | The report of the data-model spike (2026-11-24) | no |
| `books/`, `sources/`, `build/`, `pipeline/out/`, `pipeline/work/`, `web/public/` | Gitignored: fetched inputs and generated outputs | inputs and outputs |

## What a reading is made of

`Mushaf.read("warsh", "2:1-5")` does this, per word of the passage:

1. Take the Ḥafṣ word from the spine.
2. **Farsh**: if `data/farsh_books/` has a place at this word, pick the option this rāwī reads and
   take its text from `data/farsh_text/`.
3. **Uṣūl**: for each category, find where it applies (`usul.detect`, plus the words the tables
   list), look up the rāwī's wujūh in `data/usul/`, take the chosen wajh (the first is the book's
   preferred one) and apply it to the text.
4. **Taḥrīr**: refuse a choice that `data/constraints.yaml` does not allow.
5. **Waqf**: at a stop, apply the stop forms.

The result is the word's text plus the list of rules that made it, each with its cite. The renderer
turns rules into marks and options; the checks compare the text with KFGQPC's.

## Two rules that shape everything

- **The repo is public and book text is never committed.** Model outputs that quote the books live
  in `pipeline/out/` (its own private repo). `data/` holds page cites, not quotations, and the web
  build fails if Arabic is left in a published cite.
- **Uṣūl are frozen.** The files that decide an uṣūl reading (most of `mushaf_data/`, `data/usul/`
  and others; the list is `pipeline/usul_freeze.py`) do not change while farsh batches run, except
  in an audited thaw. New needs go in new modules on top of `Mushaf.read()`. See
  [extraction.md](extraction.md).

## The Python environment

Most things run on plain `python3` with PyYAML. Anything that shapes text or reads PDFs
(`render.page --shape-dump`, the review and print sheets) needs the `render` extras of `pyproject.toml`:
`python3 -m venv .venv && .venv/bin/pip install -e ".[render]"`, then `.venv/bin/python` from the repo root.
The sibling repo `../mushaf` (the al-Futūḥ extractor) is optional: only the al-Futūḥ checks need it, and they
skip without it.
