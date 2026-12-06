Reference outputs of the first Python renderer, kept so the checks that compare against them always run:

- `hafs15_p003.json`, `hafs15_p019.json`: Ḥafṣ's line breaks of pages 3 and 19 recovered from KFGQPC's PDF by
  `render/layout.py` (slot ids only). Read by `tests/test_lines.py` and `render.lines`'s old-method check.
- `measures_p019_widths.json`: the natural line widths `render/slice.py` measured on page 19 (that module was retired
  on 2026-12-05; see `git log -- render/slice.py`). Read by `web/test/layout.test.ts`.
