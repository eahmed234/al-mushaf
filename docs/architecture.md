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
                reads data/statements, data/relations (generated from data/usul, constraints)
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
| `mushaf_model/` | The engine (since 2026-12-10): the uṣūl model, and `api.py`, its facade (`Mushaf`). [usul-model.md](usul-model.md) | yes |
| `mushaf_data/` | The old engine (no longer selectable; to be retired) and what the build and render still take from it (spine, paths, cache, ruwāt, the uṣūl tables the generators read). `api.py` is its entry point (`Mushaf`); `usul.py` detects where each rule applies and transforms the text; `usul_tables.py`, `cases.py`, `profiles.py`, `constraints.py`, `counts.py`, `waqf.py`, `spine.py` load the data. [api.md](api.md) | yes |
| `render/` | From a reading to a page: `page.py` (page view), `pack.py` (reading packs), `lines.py` / `numbering.py` / `marks.py` / `ruku*.py` (layout data). [render.md](render.md) | yes (`layout.py`, off the live path, recovers KFGQPC's line breaks for `tools/line_samples.py`; the old renderer's reference outputs are in `tests/fixtures/old_renderer/`) |
| `web/` | The TypeScript client and demo: `src/` is the renderer, `scripts/` are build and report tools, `test/` its tests. [render.md](render.md) | yes |
| `mobile/` | The apps: a Capacitor shell around `web/`'s app build with the packs of all twenty ruwāt inside. [mobile/README.md](../mobile/README.md) | yes |
| `pipeline/` | How book pages became `data/`: prompts for the model readers, validators, builders, the farsh builds. [extraction.md](extraction.md) | no: it writes `data/`, nothing reads it at render time |
| `checks/` | The engine against other sources (KFGQPC, al-Futūḥ, al-Budūr's lists). [checks.md](checks.md) | no (one helper, `checks.kfgqpc.skel`, is imported by `render/lines.py`) |
| `tests/` | `unittest` modules for all of the above. [checks.md](checks.md) | no |
| `tools/` | Fetching sources and books, building the spine, the test runner, the page reader `book.py`, the farsh editor `editor.py` (with `editor/`), the check of a data edit `check.py`, the proof `golden.py` | setup only |
| `docs/` | These documents. `01`-`06` and `spike/` are from the project's first weeks and are kept as history | no |
| `spike/` | The report of the data-model spike (2026-11-24) | no |
| `books/`, `sources/`, `build/`, `pipeline/out/`, `pipeline/work/`, `web/public/` | Gitignored: fetched inputs and generated outputs | inputs and outputs |

## What a reading is made of

`Mushaf.read("warsh", "2:1-5")` does this (the model; [usul-model.md](usul-model.md) has the design):

1. **The passage** (`span.py`): the rāwī's slots in the span, the word after them as context, where the passage stops,
   and for each farsh word the group of readers he follows.
2. **Words as segments**: each word is a base word (the Ḥafṣ word from the spine, decoded into letters with their tags,
   his uṣūl un-applied) or, at a farsh place in `data/farsh_books/`, the variant decoded from `data/farsh_text/`.
3. **Rules, by stratum**: word shape, hamz, idghām, imālah, madd, and at a stop the waqf of Ḥamzah. Each site asks
   `data/statements/` for the rāwī's values there; the first is the default, `choice` overrides it. Rules change
   segments and say which ones, so each change is recorded with its cite.
4. **Taḥrīr**: `data/relations/` refuses a selection that is not an allowed combination and says which row refused it.
5. **The writer** turns the segments back into text with the Madinah ḍabṭ and the spine's pause signs.

The result is the word's text plus the list of rules that made it, each with its cite. The renderer turns rules into
marks and options; the checks compare the text with KFGQPC's.

`data/statements/` and `data/relations/` are generated from `data/usul/`, `data/place_wujuh.yaml` and
`data/constraints.yaml`: edit a table, then run the builds (`python3 -m mushaf_model.statements_build`,
`python3 -m mushaf_model.relations_build`; [data.md](data.md)).

**The old engine** (`mushaf_data/`) took another path to the same answers: for each word it took the
Ḥafṣ word, substituted the farsh text, detected where each rule applies (`usul.detect`, 35 detectors on Ḥafṣ's ḍabṭ,
plus the words the tables list), looked up the rāwī's wujūh in `data/usul/`, applied them to the text, checked
`data/constraints.yaml` and applied the stop forms. Nothing selects it any more; it will be retired (stage 5).

## Two rules that shape everything

- **The repo is public and book text is never committed.** Model outputs that quote the books live
  in `pipeline/out/` (its own private repo). `data/` holds page cites, not quotations, and the web
  build fails if Arabic is left in a published cite.
- **A change to a reading is shown, then accepted.** `tools/recorded.py` records the model's own output (which rāwī
  and sūrah moved), `checks.api` compares it with KFGQPC's prints, and the pages decide. See
  [extraction.md](extraction.md) section 3.

## The Python environment

Most things run on plain `python3` with PyYAML. Anything that shapes text or reads PDFs
(`render.page --shape-dump`, the review and print sheets) needs the `render` extras of `pyproject.toml`:
`python3 -m venv .venv && .venv/bin/pip install -e ".[render]"`, then `.venv/bin/python` from the repo root.
The sibling repo `../mushaf` (the al-Futūḥ extractor) is optional: only the al-Futūḥ checks need it, and they
skip without it.
