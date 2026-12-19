# Rendering: from the engine to the screen

How a page of one [riwāyah](glossary.md) gets from `Mushaf.read()` ([api.md](api.md)) to pixels in the browser, which
files take part, and the formats on the way. Figures carry the date they were recorded on (§2, §4 and §7 were last checked against the code in December 2026). Field tables for the committed layout data are in [data.md](data.md). What the apps download,
and the rule for syncing it: [packs.md](packs.md).

Two rules hold on the whole path:

- **The renderer knows no [qirāʾāt](glossary.md) rule.** Python reshapes engine output into plain JSON at build time.
  The browser only looks things up, shapes, lays out and paints.
- **No book text is published.** Cites reach the site as book and page only (see [What is never published](#9-what-is-never-published)).

## 1. The path

```
Mushaf.read(rawi, ref, choice, marks=True)            mushaf_model/api.py
        │
        ▼
render/page.py  view() / page_view()                  page view, schema 5
   ├─ render/lines.py      ← data/layout/madinah15.json      line breaks (spine word ids)
   ├─ render/numbering.py  ← data/layout/numbering.yaml      āyah ends and numbers per rāwī
   │                         + data/counts.yaml
   ├─ render/marks.py      ← data/layout/signs.json          ḥizb, sajdah, overline places per print
   └─ render/ruku_marks.py ← data/layout/ruku_indopak13.json rukūʿ mark set (same for every rāwī)
        │
        ├──► python -m render.page   → build/page/madinah15/{rawi}_pNNN.json   (default readings)
        │                              build/page/shape/{rawi}_pNNN.json       (--shape-dump: HarfBuzz reference)
        │
        └──► python -m render.pack build                     (calls render.page.view in-process, once per choice
               │                                              combination; it does not read build/page/)
               ├─ build/pack/madinah15/{rawi}/pAAA-BBB.json   page packs, 8 pages a bundle
               ├─ build/pack/madinah15/index.json             bundles, pages, hashes of their files
               ├─ build/pack/options/{rawi}.json              options catalogue
               └─ build/pack/facts/{rawi}/…                   catalogue inputs (not published)
             python -m render.pack vectors → build/pack/vectors/{rawi}.json   (tests only)
             python -m render.pack prove   → build/pack/proof.json            (tests only)
        │
        ▼
web/scripts/assets.mjs  (npm run assets; run by predev and prebuild)
   uses web/src/publish.ts: reduce cites, slim catalogues, assertNoBookText, assertPublic
   and web/scripts/pack_contract.ts: files named by content, the index, the tree checked against it
        │
        ▼
web/public/  hb-madina.otf · site.json · _headers · 404.html
             · pack/v5/index.json · pack/v5/madinah15/{rawi}/{bundle}.{sha16}.json · pack/v5/options/{rawi}.{sha16}.json
             · page/madinah15/{rawi}_pNNN.json (only pages with no pack)
        │   vite dev (port 8795) or vite build → web/dist/ → wrangler pages deploy, run by CI (docs/deploy.md)
        ▼
browser: web/src/web.ts (the guard: a start-up failure shows the error box with its cause and a Retry) → web/src/demo.ts
   fetch hb-madina.otf + site.json + pack/v5/index.json → shape.ts Shaper.load (harfbuzzjs WASM)
   per page: pack bundle → options.ts wholeChoice / globalConflicts → pack.ts resolve   (pages with a pack)
             or the published default view                                       (pages without one)
   → layout.ts layoutPage  (fitLine: justify.ts fitMadina | fitDigitalKhatt | layout.ts fitNatural;
                            style.ts colours, labels.ts legend names)
   → paint.ts toSVG | toCanvas
```

Corrections to the usual picture:

- `render.pack` does not read the exported views. It builds every page from the engine through `render.page.view`
  (`PageReader` in `render/pack.py`, which also uses the engine's `Mushaf.prepare`, `farsh_texts` and `stop_word`).
- The browser draws from packs where they exist: since 2026-12-07 every page, 1-604, of all twenty ruwāt. The
  exported views in `build/page/` reach the site only for a page that has no pack (none today), and show the default
  reading only, with no options.
- The shape dump (`build/page/shape/`) is never published. It is the reference for the shaping parity test.

## 2. Commands

### Environment

| What | Needs | Why |
| --- | --- | --- |
| Engine, `render.page` views, `render.pack` | Python 3 with PyYAML | the engine's loaders import `yaml`. `render/page.py`: "Plain python3 is enough for the views". |
| `render.page --shape-dump` | `uharfbuzz` | The `render` extras of `pyproject.toml`, pinned to 0.57.0 (the parity test compares harfbuzzjs with its dumps). |
| `render.layout`, `web/scripts/*_sheets.py` | `pymupdf` | The same extras. |
| `web/` | Node that runs `.ts` files directly (type stripping), npm | `npm test` runs `scripts/test.ts`: the corpus checks on 7 workers with a pass cache (`test/corpus.ts`), then `node --test test/`. Developed on Node 26; CI's `site` job uses 26 (Node 24 does not take `node --test test/`), its `web` job 24. Dependencies: harfbuzzjs 1.6.4, vite 7.1.12, typescript 5.9.3 (`web/package-lock.json`). |

Below, `PY` stands for `.venv/bin/python` (`python3 -m venv .venv && .venv/bin/pip install -e ".[render]"`), run from
the repo root.

### Gitignored inputs and outputs

| Path | Made by | Holds |
| --- | --- | --- |
| `sources/` | `python3 -I tools/fetch_sources.py` (sha256-checked against `tools/sources.tsv`), then `python3 tools/build_spine.py` | the font `sources/digitalkhatt/digitalkhatt-js/hb-madina.otf`, KFGQPC texts (sūrah names, prints), DigitalKhatt's line text, the spine `sources/spine/hafs.jsonl` |
| `build/` | the commands below | views, shape dumps, packs, catalogues, vectors, proofs, reports, sheets |
| `web/public/` | `npm run assets` | what the site fetches |
| `web/dist/` | `npm run build` | the built site |
| `web/dist-app/` | `npm run build:app` | the app entry's build: the same screens and the packs as the seed ([§7](#the-app-entry)) |

### From a clean checkout to the demo

```bash
python3 -I tools/fetch_sources.py
python3 tools/build_spine.py

# default page views + shape dump (what the web tests and the corpus checks read; the site publishes a view only
# for a page with no pack, and since 2026-12-07 every page of every rāwī has one). Read from the model since stage 4
# (2026-12-10): the two commands below, split by pages into 7 processes on cores 0-6, took 361 s wall
# (build/stage4/page_export/run.sh, 0 errors); one process alone takes about 0.25 s a view. 38 more views of single
# ruwāt on pages 50-267 (build/stage4/page_export/extra_cmds.txt) were exported for corpus checks, 8,412 in all.
# CI's `site` job (docs/deploy.md) exports every rāwī on every page instead, 12,080 views: web's tests name pages of single
# ruwāt by hand (qalun 106, khalaf_an_hamzah 137, ibn_wardan 189 …) and fail on a smaller set: `$PY -m render.page --pages 1-604 --all --shape-dump`
$PY -m render.page --pages 1-604 --ruwat hafs warsh susi --shape-dump
# all 20 ruwāt on pages 1-49, on 268-293 (the farsh of 16-17) and on 294-604 (the farsh of 18-114), so the corpus
# checks and the shaping parity test read every rāwī's word texts there (pages 50-267: the three above only)
$PY -m render.page --page 1-49 268-604 --all --shape-dump

# reading packs and catalogues from the uṣūl model (the only engine since stage 4, 2026-12-10):
# 20 ruwāt × pages 1-604, 1,520 bundles; about 9 min from nothing on 7 cores, else only the pages the edits reach (20-30 s)
# The pages are render.pack.pages_in_scope(): every page with a word of sūrahs 1..last_surah() (the run of
# data/farsh_books/NNN.yaml)
$PY -m render.pack build --jobs 7
$PY -m render.pack vectors          # build/pack/vectors/, needed by web/test/pack.test.ts
$PY -m render.pack validity         # build/pack/vectors/validity.json, needed by web/test/reading.test.ts
$PY -m render.pack prove            # random choices against the engine and the relation (--all: about 35,000)

cd web
npm ci
npm run dev                         # predev runs scripts/assets.mjs; http://127.0.0.1:8795
```

`assets.mjs` stops with a message if the font, the views or the packs are missing.

### Build and deploy

| Command (in `web/`) | Does |
| --- | --- |
| `npm run assets` | refreshes `web/public/` from `build/` and `sources/` |
| `npm run build` | `prebuild` (assets), `tsc --noEmit`, `vite build` → `web/dist/` |
| `npm run build:app` | `prebuild:app` (assets), `tsc --noEmit`, `vite build --mode app` → `web/dist-app/` (195 MB with the seed; [The app entry](#the-app-entry)); never deployed |
| `npm run deploy` | retired: prints that the site is deployed by CI and fails. CI's `deploy` job runs `wrangler pages deploy` on the artifact of its `site` job, on a push to `main` with every job green ([deploy.md](deploy.md)) |
| `npm run typecheck` | `tsc --noEmit` |
| `npm test` | `node scripts/test.ts` (`WEB_NO_CACHE=1`: every page again); reads `build/page/`, `build/pack/`, `web/public/pack/v5/` and `sources/`, so run the exports and `npm run assets` first |

The packs of pages 1-604 are live; each deploy is made by CI from the commit, tagged `pack-v5-DATE` where the packs changed, and recorded
in STATUS.md. The build's commit is in `/build.json` on the site. Whether a reader's cached web code is the current build is not checked.

`.claude/launch.json` configurations: `web` (`npm run dev`, port 8795), `web-dist` (static server for `web/dist`,
8796), `web-8797` (vite on 8797 without the `predev` asset refresh), `build` (static server for `build/`, 8794, for
the sheets).

### Rebuilding the committed layout data (rare)

| Command | Writes | Needs |
| --- | --- | --- |
| `python3 -m render.lines build` / `check` | `data/layout/madinah15.json`, `build/lines_proof.json` | `sources/digitalkhatt/digitalkhatt-js-be4e771/` |
| `python3 -m render.numbering check` / `derive` | `build/numbering_check.md` (proves the data file; does not write it) | KFGQPC prints in `sources/kfgqpc/mirror/` |
| `python3 -m render.marks build` / `check` / `prove-views OLD [NEW]` | `data/layout/signs.json`, `build/signs_proof.json` | KFGQPC prints |
| `python3 -m render.ruku build` / `check` | `data/layout/ruku_indopak13.json` | `build`: the vision readings in `pipeline/out/ruku13/` (gitignored); `check`: the spine only |
| `python3 -m render.ruku_marks report` / `prove-views OLD [NEW]` | `build/ruku_draw/not_ayah_ends.md` | the data file |

## 3. The page view (schema 5)

One page of one reading as plain JSON. The contract is the docstring of `render/page.py` (`SCHEMA = 5`). Files:
`build/page/madinah15/{rawi}_pNNN.json`, and inside each pack as `view` (pack form, §4).

### Top level

| Field | Type | Meaning |
| --- | --- | --- |
| `schema` | int | 5 |
| `rawi` | str | rāwī id (`hafs`, `warsh`, …) |
| `layout` | str | `madinah15`, the only layout |
| `page` | int | 1-604 |
| `ref` | str | first and last spine (Ḥafṣ) word id on the page, `"2:6:1-2:16:11"` |
| `ayah_count` | str | the count ([ʿadd al-āy](glossary.md)) whose ends and numbers the `ayah` items carry: `kufi`, `madani2`, `makki`, … (`render.numbering`) |
| `choice` | object | the choice passed to the API; `{}` is the default reading |
| `font` | object | `file`, `sha256`, `map`: code-point remapping to apply before shaping, one to one (`render/page.py FONT_MAP`, `web/src/shape.ts MADINA.map`): KFGQPC's open tanwīn U+0656 / 0657 / 065E → the font's U+08F2 / 08F0 / 08F1; the imālah sign U+06EA → U+065C; the sajdah-overline mark U+06E4 → U+034F (draws nothing); the round zero U+0652 (a letter never read) → U+06DF, since the font draws U+0652 as its sukūn (ruled 2026-12-05; `web/test/round_zero.test.ts`). The oval zero U+06E0 is not mapped |
| `signs` | object | `file`: the KFGQPC print whose ḥizb and sajdah places the page carries; `own: false` when the rāwī has no print and Ḥafṣ's is used |
| `ruku` | object | schema 4. `set` (`"indopak13"`), `file`, `marks`: `{spine word id: {in_surah, ayat, in_juz}}` for each rukūʿ ending after a word of the page. `in_juz` is null where the print has none. Not a reading: no choice changes it |
| `lines` | array | 15 lines (8 on pages 1-2), below |
| `rules` | array | `{id, cat, wajh, slot, differs, text_visible, placed[, off_page]}`: every rule of a page word, and rules of off-page words whose letters land on the page. `differs`: Ḥafṣ has no rule with the same (cat, wajh) at the slot. `placed`: it coloured at least one letter |
| `notes` | array | what could not be put on the page: `{kind, rule, slot, …}`, kinds `mark_off_page`, `mark_on_word_without_text`, `mark_cluster_out_of_range` (`mark_on_waqf_form` is gone: since the API thaw of 2026-12-03 `Rule.at` indexes the waqf form; a mark past it is `mark_cluster_out_of_range`) |

### Lines

| `type` | Fields | Meaning |
| --- | --- | --- |
| `text` | `n`, `items`, optional `width` | `width` < 1: set to that fraction of the full line and centred (pages 1-2, short last lines of 600-604, a few others); otherwise justified to the full width |
| `surah_header` | `n`, `surah`, optional `name` | `name` from KFGQPC's `hafsData_v18.json` `sora_name_ar` (omitted if the file is absent) |
| `basmalah` | `n`, `surah`, `text`, optional `width` | the spine's 1:1 words joined by spaces, drawn for every rāwī (the per-rāwī [basmalah](glossary.md) is not modelled) |

### Items of a text line (reading order)

| `t` | Fields | Meaning |
| --- | --- | --- |
| `word` | `slot`, `text` | `text`: the word as read, without its pause and sajdah signs, `font.map` not applied; null for a [farsh](glossary.md) word with no written text |
| | `pause` | `{mark, at}`: pause sign U+06D6-U+06DB at code-point index `at` of the drawn text (`text`, else `hafs`) |
| | `sajdah` | code-point index where U+06E9 stands, only where the rāwī's print has a sajdah at the word |
| | `overline` | the word is under the sajdah line; draw one rule over each run of consecutive `overline` words |
| | `hafs` | Ḥafṣ's text at the slot (no pause or sajdah sign), only when it differs from `text` |
| | `added` | a slot Ḥafṣ does not read (slot ids like `9:100:17a`) |
| | `farsh` | schema 5: a farsh place of this rāwī where the reading is marked: some letter differs from Ḥafṣ's (`diff`), the word has no text or is `added`, or the rāwī has a khulf there (a `farsh:` choice). A books' entry whose reading here is Ḥafṣ's text gets no flag (schema 4 flagged every entry) |
| | `diff` | schema 5, on a `farsh` word: `[start, end)` code-point ranges of `text` that differ from `hafs`, compared letter by letter (`page.diff_ranges`; the whole word where fewer than half the letters match), less the letters a differing rule colours. Drawn in the farsh colour; a `farsh` word with no `diff` gets the dashed bar |
| | `marks` | `[{rule, cp: [[start, end), …]}]`: code-point ranges into `text` coloured for rule `rule` |
| | `bars` | ids of this word's rules that differ from Ḥafṣ but placed no letter: drawn as bars under the word |
| | `dot` | `[start, end)` ranges of the standalone tas-hīl dot letter (tatweel + U+06EC), drawn as the eased hamzah's hollow diamond (§8, "Three signs") |
| `empty` | `slot`, `hafs` | a Ḥafṣ slot this rāwī does not read; draws nothing |
| `hizb` | `slot`, `text` | the ḥizb sign U+06DE, its own run before spine word `slot`, where the rāwī's print has one |
| `ayah` | `n`, `slot`, `text` | āyah end after word `slot`; `n` is the verse number in `ayah_count`; `text` is U+06DD + Arabic-Indic digits, shaped as one run |

**Drawn text.** A renderer shapes `text` (else `hafs`) with the sajdah sign put back at `sajdah` as one run, and shifts
`marks`, `dot` and `diff` by one at and after the insertion. The pause sign is drawn apart, in the gap after the word
(web/ since 2026-12-04, on feedback that it should stand between the words rather than on the last letter; the view is unchanged):

- **Where.** Its own glyph at the font's size, its foot `PAUSE_SIGN.foot` = 850 units up (the alif is 783 high; the
  font and the prints raise the sign about there over the last letter), centred between the two words' ink over the
  baseline, and `clear` = 80 units sideways from every glyph of either word that reaches above `reach` = 200 units
  (so only a low tail or a mark under the line may run under it). `layout.ts` `PAUSE_SIGN`, `placePause`.
- **The gap.** `lineRuns` gives the word's run `gapMin` (`pauseFloor`: the sign's width and twice `clear`, less the
  white each word has there at its edge). The default fit starts that gap at its floor and never tightens it below
  (`JustifyOptions.pauseGap`, a DEVIATION), so it is not the first to shrink; `fitNatural` and `naturalWidth` use
  the floor too. Before an āyah end or a ḥizb sign the same rule holds (the āyah end is tall: its gap widens).
- **A line's end.** No gap: the sign stands over the word's end, its left ink edge at the word's leftmost ink, its
  foot `clear` over the ink under it, as the prints set it there, rather than out in the 20 px margin.
- **Ṣilah, sakt.** al-Bazzī's sign before his ṣilah (`at` before U+06E6) goes after the whole word; the ṣilah pad and
  the floor are one gap (the larger). The sakt sīn (Ḥafṣ's U+06DC, Abū Jaʿfar's openings) stays in the word; the
  sign keeps `clear` from it sideways. `placeSakt`'s pause placement now runs only in "word" mode.
- **DigitalKhatt's fit** keeps the sign in the word (`fitDigitalKhatt.pause` "word": its text writes it there, and its
  gaps stay one width); so does a custom `--fit` without `"pauseGap": true`. `LayoutOptions.pause` / `npm run render
  -- --pause word` force either. Shaping parity (`parity.test.ts`) shapes the dump's words as the dump has them, sign
  included: untouched.
- **Check.** `node scripts/pause_collisions.ts [--word] [--list]` (`pauseCollisions`: every sign's ink box at least
  40 units from every other glyph's box), over every exported view: 2,717 pages, 20,680 signs; 3,335 within 40 units
  on 1,795 pages with the sign in the word, 0 in the gap (the closest 60 units, on lines the fit squeezes). After
  the 16-17 packs (3,157 views: all twenty on pages 268-293 too): 23,528 signs, 0 in the gap. With the packs of
  1-604 (2026-12-07; 8,412 views: all twenty on 1-49 and 268-604): 53,808 signs, 0 in the gap.
  DigitalKhatt's fit (sign in the word): 3,413. Sheets: `build/print_sheets/pause/` (print | before | after).
- **Cost.** Ḥafṣ's 8,807 text lines: 2,331 scaled (was 2,002), mean scale 0.942 (was 0.944), 4,083 past the space
  cap (was 4,389).

**Bars and the key** (2026-12-04; feedback: the underlines and keys overlapped). The prints write nothing under
a word: they key their colours on their own pages after 604 (an underline, where they draw one, points to a margin
note). So the page writes no text under a word either: a rule that differs but placed no letter is a bar in its
colour, and its name (the catalogue's label) is in the legend, the word card and the bar's SVG tooltip.

- **Bars.** Each stops `style.bar.inset` (5 px, at most a fifth of the word) short of both ends of its word, so the
  bars of neighbouring words stand at least 10 px apart; a further bar on the same word is `step` 6 px lower; a word
  whose ink reaches below the bars' level (`offset` 620 units) has its bars 2 px under that ink.
- **Legend.** Measured cells that wrap (`legendCells`: each entry as wide as its text at `TEXT_W` 0.6 × 12 px a
  character, an upper bound for the sans-serif face; as many rows as it needs). The demo draws none in the page
  (`legend: false`) and writes `DrawList.legend` as an HTML list under the page, where the browser wraps it at any
  width (at 375 px the page is drawn at about a third of its size, and text inside it would be some 4 px high). The
  headless `npm run render` and the canvas painter draw the cells.
- **Check.** `node scripts/mark_overlaps.ts` (`src/marks_check.ts` `markOverlaps`: a label under a word over another
  label, a bar or a glyph's ink; legend entries over each other; bars of different words on one level closer than
  `BAR_GAP` 6 px; a bar over a glyph's ink, by outline). All twenty ruwāt, every pack page, the default
  choice and a worst case per rāwī (every offered key at a non-default wajh, kept while no constraint breaks). Pages
  1-267 (5,340 pages, 242 keys): before 3,384 (default) and 5,290 (worst), after 0 and 0; pages 1-293 (5,860 pages,
  250 keys): 0 and 0; pages 1-604 (12,080 pages, 413 keys, 2026-12-07): 0 and 0. Sheets: `build/print_sheets/bars/`.

**Colours.** A rule's letters (`marks`, rules with `differs`) take the rule's colour, a farsh word's `diff` letters the
farsh colour (a rule's colour wins where both fall). A coloured letter also colours its entry stroke: in DigitalKhatt
the stroke into a letter belongs to the glyph before it (each glyph carries its exit at its left end, lengthened there
by the kashida features), so `layout.ts` measures that glyph's connector on its outline (`exitEnd`: the thin baseline
run from its origin, ending where the cut thickens past 100 units or rises past 130) and draws that part again in the
letter's colour (`DrawGlyph.join`, clipped in both painters). Only between letters that join (`joinColours`: a
dual-joining letter before a joining one). The prints' limits (2026-12-17; Abū Jaʿfar p236, 247): no stroke into an
alif, a final yāʾ with its whole head (`yaHeadEnd`), and the dots of the letter before in that letter's colour. MuPDF ignores SVG clip paths, so `npm run render --png` uses rsvg-convert.
Python: `render.page.drawn_item`; TypeScript: `layout.ts drawnItem`.

**Numbering.** Ḥafṣ and Shuʿbah use the Kūfī count, Warsh and Qālūn the Madanī akhīr, al-Bazzī and Qunbul the Makkī,
al-Dūrī and al-Sūsī the Madanī awwal, each with the print's side at its khulf places (`numbering.yaml` `overrides`).
The other twelve ruwāt keep the Kūfī numbering (no ruling yet). Line breaks never move: a count's extra or missing
end adds or removes one run on the line, and justification absorbs it.

### Example (trimmed, `build/page/madinah15/warsh_p003.json`)

```json
{"schema": 4, "rawi": "warsh", "layout": "madinah15", "page": 3, "ref": "2:6:1-2:16:11",
 "ayah_count": "madani2", "choice": {},
 "font": {"file": "hb-madina.otf", "sha256": "c99d91d61a17d0a6ecc2f9e7eb565e0977b15ec18b9f4c284c7922c129f4dcbb",
          "map": {"U+0652": "U+06DF", "U+0656": "U+08F2", "U+0657": "U+08F0", "U+065E": "U+08F1", "U+06E4": "U+034F",
                  "U+06EA": "U+065C"}},
 "signs": {"file": "kfgqpc/mirror/warsh/warshData_v10.json", "own": true},
 "ruku": {"set": "indopak13", "file": "ruku_indopak13.json",
          "marks": {"2:7:12": {"in_surah": 1, "ayat": 7, "in_juz": 1}}},
 "lines": [
  {"n": 1, "type": "text", "items": [
   {"t": "word", "slot": "2:6:1", "text": "إِنَّ"},
   {"t": "word", "slot": "2:6:4", "text": "سَوَآءٌ", "bars": [1]},
   {"t": "word", "slot": "2:6:5", "text": "عَلَيۡهِمُۥٓ", "hafs": "عَلَيۡهِمۡ", "marks": [{"rule": 2, "cp": [[8, 12]]}]},
   "…"]},
  {"n": 2, "type": "text", "items": [
   {"t": "ayah", "n": 5, "slot": "2:6:11", "text": "۝٥"},
   {"t": "word", "slot": "2:7:6", "text": "سَمۡعِهِمۡ", "pause": {"mark": "ۖ", "at": 10}},
   "…"]},
  "…"],
 "rules": [
  {"id": 1, "cat": "muttasil", "wajh": "ishba", "slot": "2:6:4", "differs": true, "text_visible": false, "placed": false},
  {"id": 2, "cat": "silah_mim_hamza", "wajh": "silah", "slot": "2:6:5", "differs": true, "text_visible": true, "placed": true},
  "…"],
 "notes": []}
```

Other line and item shapes, from `hafs_p050.json`, `hafs_p005.json` and `hafs_p176.json`:

```json
{"n": 1, "type": "surah_header", "surah": 3, "name": "آل عِمران"}
{"n": 2, "type": "basmalah", "surah": 3, "text": "بِسۡمِ ٱللَّهِ ٱلرَّحۡمَٰنِ ٱلرَّحِيمِ"}
{"t": "hizb", "slot": "2:26:1", "text": "۞"}
{"t": "word", "slot": "7:206:11", "text": "يَسۡجُدُونَۤ", "overline": true, "sajdah": 12}
```

Warsh's āyah 5 ends after spine word 2:6:11 because the Madanī count does not count 2:1 as an āyah. The `ayah` item's
`slot` is still a spine id.

## 4. Reading packs and the options catalogue

The format spec is the docstring of `render/pack.py` (`PACK_SCHEMA = 5`: the views inside are page view schema 5).
A pack lets a client with no engine compute the page view of any rāwī, page and choice by lookup and substitution.
`web/src/pack.ts` is a line-for-line port of the Python client (`indices`, `violated`, `resolve`, `canonical`,
`digest`).

### Files

| File | Content |
| --- | --- |
| `madinah15/{rawi}/pAAA-BBB.json` | `{schema, rawi, layout, bundle, hash, pages: {"19": pack, …}}`, 8 pages a bundle (`bundle_of`) |
| `madinah15/index.json` | `{schema, bundles: {"rawi/pAAA-BBB": {pages, widen, bytes, files}}}`: the build's own record (`files`: hashes of the bundle and its facts); the site and the apps read the published index instead (§7, [packs.md](packs.md)) |
| `options/{rawi}.json` | the options catalogue |
| `facts/{rawi}/pAAA-BBB.json` | per page: what the catalogue needs (tables, cites, stop word); remakes the catalogue without the engine (`render.pack catalogue`) |
| `vectors/{rawi}.json` | 64 test cases per rāwī (default, single switches, farsh, multi-key, one disallowed, one unknown wajh), 10 with the whole expected view, the rest by sha256 |
| `proof.json`, `build.json` | `prove`'s result; the last build's summary (`render.pack sizes` prints the sizes) |

### A page pack

| Field | Meaning |
| --- | --- |
| `page`, `rawi` | |
| `view` | the default page view in pack form: top-level `rules` and `notes` moved into the word that owns them; rule references (`marks[].rule`, `bars[]`, `notes[].rule`) become stable ids `"{owner slot}#{k}"`; no `choice`. A rule `off_page` (owned by a word read before the page, its letters on it: al-Sūsī p355, the idghām of 24:36:14 on 24:37:1; Khalaf ʿan Ḥamzah's idghām of a tanwīn on 67:13:1, p563, and 95 pages more; Warsh's naql and al-Sūsī's idghām kabīr on 28 and 3) is carried first by the page's first word and keeps its own `slot` |
| `keys` | `[[name, [wajh, …], kind], …]`, default wajh first. Kind `u`: an [uṣūl](glossary.md) key (single-wajh keys included, since a constraint binds on presence); `f`: a farsh [khulf](glossary.md) `farsh:{slot}` whose wujūh are word texts; `w`: `waqf`, the forms at the page's stop word |
| `tied` | `{key: parent}`: a finer case read with the category it refines; never offered, takes the parent's wajh |
| `as_base` | `{key: category}`: page keys that a constraint written for `category` also binds (the equality rows of `data/relations/` marked `as_base`) |
| `constraints` | `[{id, cats, allowed, cite}]`: enforced [taḥrīr](glossary.md) constraints that can bind on this page (the implications of `data/relations/`, `render/validity.py`, the same rows) |
| `var` | `{slot: [deps, {"i.j…": item}]}`: per word a choice can change, the key indices it depends on and, per combination of their wajh indices, the word item in pack form (only where it differs from the default) |

### Resolving a choice

`resolve(pack, choice)` in both languages:

1. **Indices.** For each key: a `w` key takes the index of `choice.waqf`. A `u` or `f` key named in the choice must
   name one of its wujūh on this page, else an error (Python `ValueError`, TypeScript `Refused` of kind `no_wajh`). Any
   other key takes 0. A tied key copies its parent's index. When the choice names no stop form the stop word has, the
   `w` key takes the first form the page's constraints allow with the other keys, else 0 (`indices` / `stopForm`; the
   engine the same): Khallād with no sakt on al- stops on an al- word with naql (ruled 2026-12-05).
2. **Constraints.** The resolved `u` wujūh and the `w` key's form, plus each `as_base` key's wajh for its category where the page lacks the
   category itself, must satisfy every constraint whose `cats` are all present: the tuple of their wujūh, in `cats`
   order, must be in `allowed`. Otherwise `Disallowed` / `Refused` of kind `disallowed`, naming the constraints.
3. **Substitution.** Each word with a `var` entry takes the item at `deps` joined by `"."`, or keeps the default.
4. **Numbering.** Rules are numbered 1, 2, … in reading order of their owners (a rule's `slot` is its word's, unless
   the rule carries its own: an off-page rule). The `"slot#k"` references become those
   numbers, and top-level `rules` and `notes` are rebuilt.

It differs from the engine in two ways: a `farsh:` key for a slot on another page is not checked against that slot's
texts, and an unknown `waqf` label reads as no label (step 1), so one global waqf choice resolves on every page.
A constraint on a key the stop adds (`waqf_al`, Khallād's sakt at the stop) is written on the
page's own keys, its `cats` ending in `waqf` and its rows the engine's verdicts; the catalogue's
binding carries them as `at_stop`. The rows are the relation's (`render/validity.py page_rows`:
`khallad_sakt_al_waqf` over the takhfīf of the article's hamzah, each label's derivations from the facade's stop forms),
equal row for row (`tests/test_pack_relations.py`).

**Whole-muṣḥaf choice.** The site keeps one choice per rāwī for every page. A constraint binds only on pages where
all its categories occur, so a choice could pass on one page and fail on the next. The catalogue therefore lists
under `constraints.enforced[].binds` every distinct way each constraint binds on the built pages. `options.ts`
`wholeChoice` (unset tied keys follow their parent) and `globalConflicts` check the choice against all of them at once,
and `globalFixes` proposes changes. `web/test/global.test.ts` proves that the global check refuses exactly the choices
some built page refuses.

**The whole reading** (built from the model; docs/usul-model.md §5.5, §10). Validity is a property of the
whole reading, so a row binds even where its keys never meet on one page (`warsh_alan_lin_10_91_1`: no page has both
keys, and `binds` never refuses it). A catalogue built from the model carries `relations` (`render/validity.py
reading`): `{scope: "reading", rule, rows: [{id, over: [{key, also?}], allowed, cite}]}`, the rāwī's enforced
implications over choice keys. `options.ts readingConflicts` judges the choice made whole (`readingChoice`: `wholeChoice`,
then every uṣūl key not set at the catalogue's first wajh) by them, a port of `Relations.check(scope="reading")`; rows
on the stop stay with their pages (`binds` with `at_stop`). `globalConflicts` takes that path when the catalogue has
`relations` and keeps the `binds` path for a catalogue without (a pack/v5 built before 2026-12-10). The proof: `python3 -m render.pack --out DIR validity` writes `vectors/validity.json`
(every selection of the offered keys a row names, with every stop label for a rāwī with a stop row, judged by the
relation alone; 2,000 random partial choices each), and `web/test/reading.test.ts` (build/pack, or `MODEL_PACK=DIR`)
checks `globalConflicts` against all of them, and that the binds-only check, unset keys skipped, a row dropped or a tuple
removed would each fail. Warsh: 93,312 selections, 91,627 refused; the binds-only check differs on 12.

**How the tables are made.** `find_deps` compares each key's wujūh two at a time, from the default and from every
single switch of another key. `fill` then reads every allowed combination of a word's deps, at most `PRODUCT_CAP`
(4096). That a word depends on nothing else is tested, not derived: `prove` draws random multi-key choices (20 per
page by default) on 40+ pages per rāwī, plus every page where a word depends on 3+ keys. It compares `resolve` with
the engine and checks `violated` against the relation's
implications in span scope (`_relation_proof`, the stop label's derivations from the facade). Last result
(`build/pack/proof.json`, pages 1-604, 2026-12-11): 35,017 cases, 2,795 refused (all Warsh's), 0
failures; constraint proof 0 mismatches for every rāwī. The refused count follows which pages the spread samples
(pages 1-293 on 2026-12-04: 16,922 / 1,574 / 0).

**Vectors** are for another resolver (`web/test/pack.test.ts` runs `pack.ts` against all of them, with no tolerance).
Canonical JSON: the view without `choice`, `json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))`,
UTF-8, sha256 hex. `pack.ts canonicalJSON` reproduces Python's key order by code point.

**Incremental build.** A page is built again when an edit since the last build reaches it: it ran the engine lines that
changed, or holds the slots (`mushaf_core/reach.py`; [checks.md](checks.md), "What an edit reaches"; kept in
`build/pack/state.json.gz`), or the pack-making functions of `pack.py`, the spine or the font changed. A bundle whose files are not as the
build left them is built again. A rāwī's catalogue, vectors and validity vectors are remade when his bundles or what else
they are made from changed (`build/pack/made.json`). `build --force` builds everything. `prove` reads every page built
since it was last proved (a page built again to the same bytes with a quarter of the draws) and three others per rāwī; `--all` its whole choice of pages. A bundle's bytes are the same whenever its
content is (no field follows the process's string hash seed: `tests/test_pack.py SameBytes`), and the published index names
each file by the sha256 of its bytes (§7), so an app downloads only what changed.

**`prove` samples what is built** (`built_pages`, from `index.json`): 42 pages per rāwī, or one in seven where more
are built, and every built page where a word depends on 3+ keys; the scope's pages with no pack are listed as
`unbuilt`. (It sampled `pages_in_scope()` until 2026-12-07, which with the farsh of 18-114 became 604 pages while the
packs ended at 293: FileNotFoundError.)

### The options catalogue (`build/pack/options/{rawi}.json`)

`{schema, rawi, layout, pages: [first, last], keys, tied, constraints, relations (model only), sources}`. Each key row has `key`, `kind`
(`usul` / `farsh` / `waqf`), `scope` (`rawi`, `place` for `cat@slot` and `farsh:` keys, `stop` for `waqf`),
`wujuh: [{wajh, cites}]`, `switchable`, `pages`, `visible_on`, and where they apply: `category`, `table`, `case`,
`what`, `labels` (`{wajh: {ar, en}}` from `data/labels.yaml`), `as_base`, `tied_to`, `slot`, `word`, `verse` (the place's
verse number in the rāwī's own numbering, `render.numbering.verses`; the slot's own is Ḥafṣ's), `wujuh_vary` (the wujūh
differ between pages), `stops`, `place_fixed`, `labels_from`, `tables_seen`. `constraints` holds `rule` and `whole`
(prose), `enforced` (with `binds`), `as_base` and `not_evaluated` (constraints with no `cats` or `enforced: false`).
Built from the model these come from the relation: a stop row's `cats` name the derivation's field (`waqf.takhfif`), a
`cond` is the keys that carry it (`not_keys`, `cond_places`), and `not_evaluated` lists the relation's rows the client is
not given (an implication not enforced; the budur 65 equality over the stop form, which the stop forms offered keep).
Waqf cites come from `WAQF_CITES` in `pack.py`. `python -m render.pack labels` lists keys or wujūh with no label.

The site gets a slimmed copy (`publish.ts slimCatalogue`): `label` and `sublabel` cut from `what` and `case` by
`publicLabel`, cites reduced to book and page, `pages` as a count, and a constraint's `cond` replaced by
`exception: true`.

## 5. Layout data (`data/layout/`, committed)

Field tables: [data.md](data.md). All four are keyed by spine word id and hold no text from their sources.

| File | What | Built by | From |
| --- | --- | --- | --- |
| `madinah15.json` | 604 pages of rows: `text` (`first`, `last` slot, optional `width`), `surah_header`, `basmalah` | `render.lines build` | DigitalKhatt's `quran_text_madina.ts` and `qurantext.service.ts` widths, pinned at be4e771, parsed as text. Three spine words DigitalKhatt splits are joined back (`TOKEN_RULES`) |
| `numbering.yaml` | per rāwī: `count`, the KFGQPC `source` it was derived from, `overrides` at khulf places, `known_differences`; the twelve without a print `count: kufi`, `ruling: none` | written by hand, proven by `render.numbering check` | KFGQPC's eight prints, `data/counts.yaml` |
| `signs.json` | per print: ḥizb, sajdah and overline places; per rāwī: which print (`own`) | `render.marks build` | KFGQPC's prints, aligned to the spine by consonantal skeleton |
| `ruku_indopak13.json` | 558 rukūʿ ends: spine word, `in_surah`, `ayat`, `in_juz`, scan page and line; `known`, `corrections` | `render.ruku build` | `sources/indopak13/complete_quran_13line.pdf` (a private scan, not in `tools/sources.tsv`), read page by page by a vision reader, then checked |

## 6. Modules

### `render/`

| File | Does | Status |
| --- | --- | --- |
| `page.py` | page view schema 5 (`view`, `page_view`); CLI export to `build/page/`; shape dump | live |
| `pack.py` | reading packs, catalogue, `prove`, `vectors`, `sizes`, `catalogue`, `labels` | live |
| `stops.py` | the stop on any word for the word card ([packs.md, "Stop data"](packs.md#stop-data)): `build` (incremental, like `pack.py`), `check` (sampled words against whole passages), `labels` (offered forms with no label), `nextword` (rules a stopped word carries because of the next word), `sizes`; `end_of` (how a word's end is read at a stop) | live (three ruwāt) |
| `madd_data.py` | where each madd rule puts its sign, per page, for the ruwāt of `MADD_RUWAT` ([packs.md, "Madd data"](packs.md#madd-data)): `build` (a bundle again only where its pack bundle or the code changed), `check` (the files against the pack bundles beside them) | live (Warsh) |
| `lines.py` | builds and reads `madinah15.json` (`page_rows`) | live (reader); build is rare |
| `numbering.py` | `count`, `ends`, `numbers` per rāwī; `check` / `derive` against KFGQPC | live |
| `marks.py` | `signs(rawi)`, `source(rawi)` from `signs.json`; build and proofs | live |
| `ruku_marks.py` | `view_field` (the view's `ruku`); `report`, `prove-views` | live |
| `ruku.py` | builds and checks `ruku_indopak13.json` | data build only; not imported by the page path |
| `layout.py` | Ḥafṣ's line breaks recovered from KFGQPC's PDF (`pdf_rows`, used by `tools/line_samples.py`) | off the live path |

The first spike, `render/slice.py` (one page drawn to PNG in Python), was retired on 2026-12-05. The outputs of the
old renderer that checks compare against are committed in `tests/fixtures/old_renderer/` (numbers only, no text):
`hafs15_p003.json` and `hafs15_p019.json` (read by `tests/test_lines.py test_old_method_pages` and `lines.py
old_method_check`) and `measures_p019_widths.json` (`web/test/layout.test.ts`). `web/scripts/render.ts`, `layout.ts
sliceGeometry` and `style.ts` keep slice.py's page geometry and colour table by name.

Python tests: `tests/test_page.py`, `test_pack.py`, `test_stops.py`, `test_lines.py`, `test_marks.py`, `test_ruku.py`,
`test_ruku_marks.py` (run all with `python3 tools/test.py`).

### `web/src/` (all live)

| File | Does |
| --- | --- |
| `demo.ts` | the reader: loads font, `site.json` and the pack index (from a pack source, below), reads packs or views; the page fitted to the screen with its running head, the bars, page turns (swipe, edge taps, pager, arrow keys), options panel, key, refusals with fixes, word card, URL hash, resume; the timing line under `?dev` |
| `source.ts` | `PackSource`: where the demo gets the index and the pack files (`webSource`: the site's own `pack/v5/`; the app names its own with `usePackSource`) |
| `load.ts` | `fetchJson` / `fetchBytes`: a limit on the response beginning and a limit on silence in the body (no bytes for 20-30 s; a slow body that keeps moving is never cut off; a response with no body stream has a total limit of six times that), a retry for a stall or a lost connection, and an error (`LoadError`) that says missing (404), web page where data was asked for (a 200 with the app's HTML), HTTP status, timeout, network or bad file; `during` names a start-up step; `startupMessage` is the cause as a sentence |
| `startup.ts`, `web.ts` | the start-up guard: `web.ts` (the site's entry, `index.html`) loads `demo.ts` inside `guarded`; a failure fills `#error` with the cause and a Retry (`startupErrorHtml`), never a blank page. `app.ts` guards its own start the same way. `index.html` has a `<noscript>` line |
| `version.ts` | `versionLine`: the pack schema, commit and day of the published index's `build`, shown at the end of the View sheet |
| `app.ts` | the app's entry: opens the pack store over the bundled seed, names it as the pack source, starts the background sync and its status line, then loads `demo.ts`; all of it inside `guarded` (a storage the device will not open is a `StorageError` in the error box) |
| `store.ts` | the pack store: `PackStore` (docs/packs.md's sync for one schema over a bundled `Seed`: checked download of what the seed lacks, resume, switch only when complete, no network as a value) over a `FileStorage` (`IndexedDbStorage`, `CapacitorStorage`, `MemoryStorage` for tests) |
| `pack.ts` | resolver port of `pack.py`; `pageChoice` (drops a wajh the page lacks), `changedSlots`, canonical JSON, `bundleOf` |
| `stops.ts` | the stop on a word: `StopData` (the stop index and bundles fetched once, a failed fetch tried again; `lookup` says ok, `unbuilt` or `stale`; `covers`: whether the index has the rāwī's page), `baseHash` (the hash of the pack page view the stop data was made against), `stopForms` (default first), `stopBlockers` (an option of the reader's that changes a redrawn word), `stoppedView` (the page with the stop's items in) |
| `madd_data.ts` | the madd data of a page: `MaddData.side(pack)` (index and bundle fetched once, a failed fetch tried again) gives the `MaddSide` for `maddView`, or `unbuilt` (no data for the rāwī or the page), `failed` or `stale` (made against another build of the page); `useMaddOrigin` names the site the data comes from (the app's, as for the stop data); no interface | live (read by the reader) |
| `madd.ts`, `madd_shapes.ts`, `madd_check.ts` | the madd signs: `maddView` rewrites a resolved view's graded madd places by their length (qaṣr no maddah, tawassuṭ the ordinary maddah, ṭūl a second sign; code-point ranges moved; the ʿāriḍ not drawn), a letter with two rules of different lengths takes the longer; `layoutPage` with `maddForm` draws the second sign as a shape of `madd_shapes.ts` (the reader's is `boat`, raised over a dagger alif; the old candidates are kept for `scripts/madd_sheet.ts`) and with `noBars` leaves the madd kinds' bars off; `clearance` measures each second sign against all other ink by outline | live (the reader's, decided 2026-12-04) |
| `madd_reader.ts` | the reader's path for the madd signs, shared with the tests: `readMadd` (the page's madd data, fetched with the page, put in its view), `maddShown` (`on`, `off`, `none`, `failed`, `stale`: the view drawn and the options added to `layoutPage`'s, none where the signs are not drawn), `maddBarSlots` (the words that had a madd bar, still tappable on a phone), `maddNotice`, and the key's lines (`KEY_SIGNS`, `lengthNames`: the catalogue's own length names) | live |
| `ruwat.ts` | the picker's twenty ruwāt from `mushaf_core/ruwat.py` and `data/readers.yaml` (read as text), the Latin names, `ruwatProblems`; run by `assets.mjs` |
| `nav.ts` | `ayahStarts` (the page each āyah starts on, from page views), `ayahIndexProblems`, `ayahPage`; the sūrah search (`foldLatin`, `foldArabic`, `matchSurahs`) |
| `options.ts` | hash encode/decode (`cmp`; `side=1` is Ḥafṣ), `pageKeys`, `conflicts` / `fixes`, `wholeChoice`, `globalConflicts` / `globalFixes` |
| `shape.ts` | `Shaper` over harfbuzzjs: `shapeWord` (cluster level MONOTONE_CHARACTERS, feature ranges), glyph paths and ink bounds; `MADINA` font config (same map and sha256 as `page.py`); optional `engine` for `shapeWord` (a trial, off) |
| `dkhb.ts` | TRIAL, off: DigitalKhatt's `hb.wasm` (be4e771) as the shaping engine, own loader; node scripts with `HB_ENGINE=dk` (`scripts/node.ts loadShaper`); not in the web app |
| `layout.ts` | view schema types; `layoutPage` → draw list (glyphs, decorations, word boxes, legend); the pause sign in the gap (`PAUSE_SIGN`, `pauseFloor`, `placePause`, `pauseCollisions`); `drawnItem`, `verseOf`, `hitTest`, `fitNatural`, `sliceGeometry`, headers, tas-hīl dot, the small alif with the tas-hīl dot (`SEAT`, `seatLetters`, `seatFault`: a letter carrying U+0670 and U+06EC, in either order, is shaped in one order: on an alif as alif, U+06EC, CGJ, U+0670, so the font puts the dot over the alif and the small alif after it; on another letter (a rāʾ: 6:40:2 and the 33 like it) the small alif's glyph is set on the line and the dot centred `gap` 90 above it; [§8](#8-known-limits-and-open-items)), the sakt sīn (`SAKT`, `placeSakt`, `saktFault`: U+06DC the font leaves on the baseline, over a maddah or a bare letter, is set centred over its own letter at 0.7 size, `gap` 45 above the letter's marks, `clear` 90 from any other letter's sign and 120 from the pause sign, which stands to the left level with the highest sīn; where two would come closer the join gets a tatweel, or an unjoined letter `step` 40 of space, never a sign moved off its letter; only where the code point sits, no rule), rukūʿ marks |
| `justify.ts` | port of DigitalKhatt's `just.service.ts` (MIT, be4e771) with marked DEVIATIONs; `fitMadina` (default), `fitDigitalKhatt`, `madinaGeometry`, `fitWidth` |
| `paint.ts` | draw list → SVG string (`toSVG`) or Canvas 2D (`toCanvas`) |
| `style.ts` | `SLICE_STYLE`: colours per category prefix (provisional, from slice.py), bar, overline, header, rukūʿ geometry |
| `labels.ts` | `catalogueLabeller`: legend text and bar names (tooltips) from the published catalogue's labels, never an id |
| `marks_check.ts` | `markOverlaps`: labels, bars, legend entries and glyph ink against each other (the bars-and-key check) |
| `publish.ts` | `reduceCite`, `slimCatalogue`, `publicLabel`, `assertNoBookText`, `assertPublic` |

### `web/scripts/`

| File | Does | Status |
| --- | --- | --- |
| `assets.mjs` | publishes `web/public/` (§7) | live (predev, prebuild) |
| `stop_contract.ts` | the published stop tree: `publishStops` (cites reduced to book and page, no book text, no working note), `baseProblems` (each page's `base` against the pack bundle about to be published), `stopTree` / `stopTreeProblems`, `stopHeaders` | live (assets) |
| `pack_contract.ts` | the published pack tree: `publishBundle`, files named by content (`named`), `packTree` (the index), `packTreeProblems` (the tree against its index), `cacheHeaders` ([packs.md](packs.md)) | live (assets) |
| `node.ts` | Node helpers: font, views, shape dumps from `sources/` and `build/` | test and script helper |
| `render.ts` | `npm run render`: a view to SVG (PNG via pymupdf) with no browser | dev tool |
| `bench.ts` | `npm run bench`: cold start, layout and paint timings | dev tool |
| `measure.ts` | `npm run measure`: natural line widths → `build/lines_report.md` | report |
| `mark_overlaps.ts` | every pack page of every rāwī, default and worst-case choice, `markOverlaps` counted; `build/mark_overlaps.json` | corpus check |
| `pause_collisions.ts` | every exported view laid out, `pauseCollisions` counted (`--word`: the sign in the word, as before 2026-12-04; `--dk`; `--list`); `build/pause_collisions*.json` | corpus check |
| `justify_report.ts` | `npm run justify-report`: every exported line justified, `build/justify_report.md`/`.json`; exits 1 on a missed width, `.notdef` or ink overflow; `--fit JSON` runs the default with options over it (also on `pause_collisions.ts` and `mark_overlaps.ts`; trials in `build/print_sheets/justify/`) | report and corpus check |
| `line_samples.ts` | lays out page views given as files (PNG and per-line āyah-end places) for `tools/line_samples.py`: DigitalKhatt's lines against KFGQPC's beside the print, `build/print_sheets/lines/` | by-eye report |
| `ruku_sizes.ts` | the rukūʿ stacks' sizes before and after the numbers were made smaller, for `tools/ruku_size_sheet.py` | by-eye report |
| `ruku_proof.ts` | rukūʿ on/off draw-list proof over every view → `build/ruku_draw/draw_proof.json` | proof (not an npm script) |
| `app_try.mjs` | tries `dist-app/` in a headless Chrome with no dependency: opens a page with the site blocked (drawn from the seed), then with the site reachable (the sync's status); a screenshot to `build/app_entry/` | by-eye check (not an npm script) |
| `madd_contract.ts` | the published madd tree: `maddTree`, `maddBaseProblems`, `maddTreeProblems`, `maddHeaders` ([packs.md, "Madd data"](packs.md#madd-data)) | live (assets) |
| `madd_collisions.ts` | the ṭūl sign against other ink over every page of a rāwī as the reader draws it (`--sample N`, `--jobs J`, `--worst K`; 604 pages about 20 s on seven threads, 75 s on one); exit 1 where a sign touches | corpus check (also `web/test/madd_collisions.test.ts`) |
| `madd_stop_count.ts` | the redrawn words of a rāwī's stop data that carry a graded madd rule and have no row in the madd data, per kind, with examples (`--stop DIR`) | one-off report |
| `madd_sheet.ts` | the madd signs' mockup renders and clearances for each candidate shape (`--spec`, `--corpus`, `--shapes`); reads the old `build/madd/{rawi}.json` | one-off report |
| `justify_probe.ts`, `justify_probe_words.ts` | shrink-feature investigation | one-off |
| `justify_sheets.py`, `ruku_sheets.py` | side-by-side PNG sheets against KFGQPC's page or the rukūʿ scan | one-off report |
| `sakt_crop.ts` | single words cut from a justified page, zoomed, with `saktFault` on the word as its line's fit shaped it (`--tight UNITS` for a tight line); feeds `tools/sakt_sheet.py` → `build/print_sheets/sakt_openings.png` (the Abū Jaʿfar print above, ours below, every opening shape) | by-eye report |

### `web/test/` (`npm test`)

| File | Checks |
| --- | --- |
| `corpus.ts`, `corpus_units.ts`, `view_checks.ts`, `pack_checks.ts`, `sections.ts`, `corpus_worker.ts` | not tests: the checks over every page view, shaping dump and rāwī, run once on 7 workers before the test files, which read the totals. An item whose bytes are those it passed under is not checked again; any change to `web/src`, the checks, the font or HarfBuzz checks all (`build/cache/web/`; a failure is never kept) |
| `corpus.test.ts` | that cache and those checks: a broken input for each, an altered page checked again, a page's layouts sharing one fit equal to their own |
| `parity.test.ts` | harfbuzzjs against the Python shape dumps, every word, glyph for glyph; font sha256 |
| `round_zero.test.ts` | every U+0652 of every exported view's words shapes to the font's round zero (U+06DF) and every U+06E1 to its sukūn (`zeroFaults`); the font still draws U+0652 sukūn-shaped; the oval zero untouched; broken input: `MADINA` without 0652 → 06DF |
| `pack.test.ts` (+ `packs.ts` helper) | `pack.ts resolve` against every rāwī's vectors (`vectors/validity.json` is `reading.test.ts`'s) |
| `global.test.ts` | whole-choice refusal equals "refused on some built page" (a catalogue without `relations`) |
| `reading.test.ts` | the whole reading (`relations`): small catalogues for each rule and its broken input (binds alone, an unset key skipped, `also`, a row dropped, a tuple removed, the stop rows by `binds`); `globalConflicts` against every validity vector of a model build: build/pack's since stage 4, or `MODEL_PACK=DIR` (skipped, and says so, where it has none) |
| `nav.test.ts` | the twenty ruwāt once each in order, paired, labels as before (broken inputs: a rāwī twice, a pair out of order, a rāwī with no name of his own, SEVEN splitting a qāriʾ); the āyah index (broken inputs: an end skipped, pages out of order, words after the last end, a hole); Ḥafṣ's index from the views equals KFGQPC's page at every āyah; the sūrah search |
| `options.test.ts` | hash round trip (with `cmp=` and `side=1`), cite sanitiser on real catalogues, page keys, fixes, hit-testing; place keys name the rāwī's own verse (`placeOf`, the catalogue's `verse` against the views' āyah ends; broken input: no `verse` gives Ḥafṣ's) |
| `pause_gap.test.ts` | the pause sign in the gap: no sign near another glyph on the sheets' pages (broken inputs: the sign in the word, moved over its letter or onto the next word), centred past its word and before the next, at its height; every fit keeps the floor; DigitalKhatt's fit keeps it in the word; both painters draw it |
| `sakt_sign.test.ts` | Abū Jaʿfar's sakt sīn over its own letter and marks on every opening shape, clear of the others (`saktFault`); broken inputs: two signs overlapping, a sīn off its letter, the pause sign stacked; كهيعص widens with a tatweel; a sīn the font anchors left alone |
| `seat.test.ts` | the small alif with the tas-hīl dot on every exported view's words, shaped and as its line's fit shapes it (`seatFault`); both mark orders draw alike and as wide as the font shapes the word; broken inputs: the font's own placement, a dot moved back level with the small alif, a small alif left raised, a small alif before its alif |
| `layout.test.ts` (+ `dot_reference.json` from `dot_reference.py`) | layout invariants over every exported view (a differing rule is drawn, or lies under a later one's colour on its letters: §8, `undrawn` names them); tas-hīl dot against Python; widths against the old renderer's measures (`tests/fixtures/old_renderer/`) |
| `justify.test.ts` | justification invariants on a fixed sample |
| `overline.test.ts` | the sajdah line on every Ḥafṣ line that has one |
| `labels.test.ts` | legend text is catalogue labels, no text under a word (needs the published catalogues, `web/public/pack/v5/`); every farsh feature of `mushaf_core/farsh_features.py` has a `FEATURE_LABELS` name (broken input: a name it lacks) |
| `fontlicence.test.ts` | the font's name table names the OFL 1.1 and the licence file carries its notice and the OFL text (broken inputs: another licence or none in ID 13, no copyright, a non-OFL text, no name table) |
| `marks_layout.test.ts` | the Warsh p3 choice and the sheets' pages have no overlap (`markOverlaps`); broken inputs: a sentence under two bars, bars end to end, a bar across a line's letters, two legend cells on one; `legendCells` wraps; bar names as SVG tooltips; `legend: false` lists but draws none |
| `ruku.test.ts` | rukūʿ marks: text unchanged on/off, placement, no collisions |
| `madd.test.ts`, `madd_data.test.ts`, `madd_reader.test.ts`, `madd_collisions.test.ts` (+ `madd_built.ts` helper) | the madd signs: `maddView` on Warsh's published data (build/madd_data served as the site serves it; skipped where not built), the forms and the shapes; the data's transport and publish contract with a broken input for each; the reader's path on Warsh p3, p77 and p497 (signs, no madd bar) and the setting off, stale, unbuilt, failed and a rāwī without data drawn byte for byte as before; the link's `madd=0`; the key's names; every Warsh page with no sign touching other ink, and the faults the check must catch (a sign on the line above, no lift over a small alif, the lift over a wāw's hamzah) |
| `startup.test.ts` | `load.ts`: a missing file, a 200 web page, an error status, a stall (headers or body), a lost connection and a bad file each give their own `LoadError`; the retry of a stall and not of a 404; the error box names the cause, has Retry and escapes it; `index.html` has the `<noscript>` and starts through the guard, and the app build's entry swap still finds its text; `versionLine` |
| `site_files.test.ts` | `notFoundPage` has no script, the asset headers cover `/assets/*` and the font and nothing revalidated, the build stamp (commit, day, dirty only for the published inputs, "unknown" outside git); once published, the index carries `build` and `404.html` / `_headers` are the generated ones |
| `store.test.ts` | the app's pack store against an in-memory storage, a fake site and a fake seed; broken inputs: a file whose bytes or length are not the index's (never stored, rāwī not available), a download cut off (resumes, fetches only what is missing, a damaged stored file is fetched again), no network with a rāwī stored (still served) and with nothing stored (a value), index 404 (stored kept), a changed index (one file fetched, the old one removed only when the new set is in), a deploy under the download, a download that stalls (a limit on silence, a retry, a message) and a slow one that keeps moving (stored), a slow index that keeps moving (read) and one that stalls (offline, not a bad index), the status line of an update that throws, an index or a file answered with a web page, storage that will not open; with a seed: no network and an empty store still reads every rāwī, a seed file is never downloaded or copied, a changed bundle is read from the store and the rest from the seed, an app update with another seed drops the old state (a seed that differs only in its build stamp is the same seed); the app build's `pack/v5/index.json` lists only files the build holds with the right sha256, and no `page/` (once built) |
| `stops.test.ts` | the stop on a word, against build/pack and build/stop (skipped where not built): a stop redraws only its slots and Read on gives the page back; forms default first; an option of the reader's or a stop key away from its default blocks the stop; Python's `base` equals `baseHash`; `StopData` with a failed download (tried again), a rāwī not built, a pack page it was not made for; the publish refuses a page made against another pack page and book text in a cite |
| `pack_contract.test.ts` | the pack contract: `pack/v{PACK_SCHEMA}/` (pack.py's schema equals pack.ts's), a bundle's sha256 and name unchanged when only the build's input hash changes and changed with its content; broken inputs: a byte changed, an unlisted file, a missing file, wrong pages, the index in another schema's folder; the published tree is its index and holds every built bundle |

## 7. What the site publishes, and the demo

`assets.mjs` writes into `web/public/`:

| Path | From | Notes |
| --- | --- | --- |
| `hb-madina.otf` | `sources/digitalkhatt/digitalkhatt-js/hb-madina.otf` | sha256 `c99d91d6…`, as in `shape.ts MADINA` |
| `hb-madina.otf.LICENSE.txt` | the font's name table and `sources/digitalkhatt/digitalkhatt-js-be4e771/fonts-madina/LICENSE` | `fontlicence.ts`; the publish fails if the font does not name the OFL 1.1 |
| `pack/v5/madinah15/{rawi}/{bundle}.{sha16}.json` | `build/pack/madinah15/` | the build's input `hash` dropped, constraint cites reduced, compact JSON (`pack_contract.ts publishBundle`); named by the first 16 hex digits of its sha256 |
| `pack/v5/options/{rawi}.{sha16}.json` | `build/pack/options/` | `slimCatalogue`; named the same way |
| `pack/v5/index.json` | generated | `{schema, layout, build: {commit, date, dirty?}, bundles: {"rawi/pAAA-BBB": {file, pages: [first, last], sha256, bytes}}, options: {rawi: {file, sha256, bytes}}}` (`pack.ts PackIndex`); the folder is `v{PACK_SCHEMA}`; the publish fails if a bundle's schema is not `pack.ts PACK_SCHEMA` or the tree is not its index (`packTreeProblems`). The contract for the apps: [packs.md](packs.md) |
| `stop/v1/madinah15/{rawi}/{bundle}.{sha16}.json`, `stop/v1/index.json` | `build/stop/madinah15/` | only when built; each page's `base` checked against the pack bundle published beside it (a mismatch fails the publish); cites reduced (`stop_contract.ts`; [packs.md, "Stop data"](packs.md#stop-data)) |
| `madd/v1/madinah15/{rawi}/{bundle}.{sha16}.json`, `madd/v1/index.json` | `build/madd_data/madinah15/` | only when built; each page's `base` checked against the pack bundle published beside it, and a page for every page of it (`madd_contract.ts`; [packs.md, "Madd data"](packs.md#madd-data)) |
| `_headers` | generated (`scripts/site_files.ts`, `pack_contract.ts`) | Cloudflare Pages: the content-named files `Cache-Control: public, max-age=31536000, immutable` (packs, stop data, Vite's `/assets/*`, and the font, which is requested as `hb-madina.otf?v={hash}`: `vite.config.ts __FONT_V__`); the indexes, `site.json` and the page keep the default (`max-age=0, must-revalidate`) |
| `404.html` | generated (`site_files.ts notFoundPage`) | what Pages serves, with status 404, for a path the site does not have; without it Pages answers 200 with the app's page (checked live 2026-12-17: `/pack/v9/index.json`), so a missing pack read as a JSON error and a retired schema could never be seen. A plain page with no script |
| `page/madinah15/{rawi}_pNNN.json` | `build/page/madinah15/` | only pages no pack covers |
| `site.json` | generated | `{schema: 2, views: {file, ruwat: {rawi: [pages]}}, surahs: [{n, name, en, page}], juz: [j per page], ruwat: [{id, en, ar, full, label, qari, qariEn, group}], ayat: {rawi: {file, count, name, ruling?}}, juzStart: [page per juzʾ]}`; sūrahs from Ḥafṣ's `surah_header` lines; `en` (the Latin name, KFGQPC's ‘ ’ written ʿ ʾ: `nav.ts latinMarks`, one to one over the 114; the publish fails on any other quote mark) and `juz` (the juzʾ each page begins in: KFGQPC's `jozz` of the āyah of the page's first word) from `sources/kfgqpc/mirror/hafs/hafsData_v18.json`, both left out without it; the publish fails if `juz` does not run 1 to 30 over every page without a step back. `ruwat` (2026-12-07, `src/ruwat.ts buildRuwat`): the twenty in `mushaf_core/ruwat.py`'s order, paired by `QARI`, `group` seven/three from `SEVEN`, `ar` the first name in `data/readers.yaml ruwat:` that means that rāwī alone; the Latin names are `ruwat.ts`'s transliterations (`full` "Warsh ʿan Nāfiʿ"; `label` is the short name except the two al-Dūrīs and Khalaf ʿan Ḥamzah: the select's and the page heading's text, unchanged); the publish fails unless each of the twenty is there once and paired in order. `ayat`: per rāwī his numbering's index file, the count (`ayah_count` of his views), its name (`mushaf_core/counts.py NAMES`), `ruling: false` for the twelve kept on the Kūfī count with no ruling (`data/layout/numbering.yaml`). `juzStart`: the page of each juzʾ's first āyah (KFGQPC's `jozz`, Ḥafṣ's index; p121 and p502 are mid-page starts) (schema 1 also held the pack paths, now in the index) |
| `ayat/{count}.json` | generated | `{schema: 1, count, surahs: [[page per āyah] per sūrah]}`: the page each āyah starts on in that numbering (`src/nav.ts ayahStarts` over the packs' default views: a word belongs to the verse after its sūrah's last āyah end); one file per distinct index, named by its count (four today: kufi, madani2, madani1, makki, about 24 KB each, 1.6 KB gzipped); the publish fails if an āyah end skips a number, an āyah has no page, or Ḥafṣ's index differs from KFGQPC's `page` at any āyah (0 differ). `build:app` ships them; the app does not sync them (like `site.json`) |

The rāwī list is the ruwāt with packs in the index. A rāwī's pages are his pack pages plus his published views. A
bundle's sha256 is that of its published bytes, which hold no build hash: a rebuild that leaves a bundle's content the
same leaves its name and sha256 the same (the build's own `hash` field is dropped).

### The app entry

The mobile apps are a Capacitor shell that bundles a web build, carries the packs of all twenty ruwāt inside, and syncs
updates from the site ([decisions.md](decisions.md), Rendering, 2026-12-07); the app has no design of its own: it shows
these screens. The build for the shell is the same `index.html` and `demo.ts`, entered through `src/app.ts`:

```
cd web && npm run build:app    # → web/dist-app/: index.html, assets/ (renderer, harfbuzz wasm), hb-madina.otf and its licence, site.json, ayat/ (the āyah indexes), pack/v5/ (195 MB: the seed); no page/
```

`vite build --mode app` (`vite.config.ts`) swaps the script of `index.html` for `/src/app.ts`, writes to `dist-app/`
with no public folder, copies in the font, its licence, `site.json` (the sūrah names and first pages) and `public/pack/`
(from `npm run assets`). It fails if `site.json` lists a page view without a pack (`page/` is not shipped).

Reading: the seed is the build's own `pack/v5/`, read same-origin. `store.ts`'s `PackStore` is the app's pack source
(`source.ts`; the web demo's source is the site's `pack/v5/`, unchanged). Its current index starts as the seed's; a
file is read from the store if the store holds it, else from the seed. The seed is never copied into storage.

Syncing, in the background at launch (`PackStore.update`, `keepOld`; reading never waits on it): the live index is
fetched (`no-cache`); if it differs from the current one, every file that is neither in the seed (by name: names carry
the hash) nor already stored and correct is downloaded, each checked against sha256 and length (a wrong file is retried
and never stored; a cut-off download resumes without refetching); only when all of them are in is `state.json` written
(the switch, for the whole index, all twenty ruwāt together) and the files no longer listed removed. The page keeps
reading the files it started with, so the removal waits for the next launch and what changed applies then. A state made
over an older seed is dropped when an app update ships another seed. One plain status line (`#pack-status`) says: up to
date, updated: N files downloaded (reopen the app), offline using the built-in copy, this version of the app is too old
(the index answers 404: schema retired), or the failure. The Download / Try again UI of the first design was removed: with a
full seed nothing can be missing.

Storage: `IndexedDbStorage` in a browser; in the shell, the Filesystem plugin found at `window.Capacitor.Plugins.Filesystem`
(`CapacitorStorage`, directory `LIBRARY_NO_CLOUD`, `packs/v5/…`, base64). The Capacitor storage ran on the Android emulator unchanged
([mobile/README.md](../mobile/README.md), `mobile/report/android/result.json`); on the iOS simulator too (`mobile/scripts/ios.mjs`); not on a device. The site the updates come from is
`https://al-mushaf.pages.dev`, `VITE_SITE_ORIGIN` at build time, or `?site=` for a pack host on localhost only.

Trying it (no shell needed): `npm run build:app`, then `node scripts/app_try.mjs --chrome /path/to/chrome` serves
`dist-app/` on 127.0.0.1:8801, opens a page of Warsh with the site blocked (drawn from the seed, status "Offline…"), then
with the site reachable and prints the sync's status (screenshot in `build/app_entry/`). By hand: serve `dist-app/` with
any static server and open it with `#r=warsh&p=3`; to try an update, serve another build's `web/public/` on another port
and open the app with `?site=http://127.0.0.1:PORT`.

### The reader's shell (`index.html`, `demo.ts`; 2026-12-07)

Look ("Madinah print", chosen 2026-12-07): CSS custom properties in `index.html` `:root`: ground `#F7F1E1`, paper
`#FBF7EC`, green `#1F5B45` (what acts, the selected), ink `#2A2118`, muted text `#5E5345`, gold `#B08D3C` for hairlines
only, outlines `#C9B98F`, selected fill `#E1EADB`, refusal `#8A2F1B` on `#F8E9E1`. A system UI font stack (no web
font); the marks' colours on the page are `style.ts`'s, unchanged. The mock-ups were 390x844 phone screens (Main,
Controls, Options, WordCard, Key).

- **The page size** (`fitPages`, 2026-12-07; feedback: "on full size computer screen the text is too small with no zoom
  option"): first the page is fitted whole (Fit page: the largest size at which all fifteen lines fit the width and the
  height left for it; two pages, Compare on a wide screen, share the width), then sized by the zoom: Fit page; Fit width
  (as wide as the reading area, at most 900 CSS px a page: a longer line is hard to follow); or a step of − / +, about
  12% apart (`ZOOM_STEPS`), from the fitted size to 1,400 px. The bar's control (wide screens) is −, a button showing the
  state ("Fit page", "Fit width" or "125%" of the fitted page) that opens a menu of Fit page / Fit width / Default, and +;
  on a phone the same is a row of the View sheet (− state + and a Fit page / Fit width switch). Keys: + or = larger,
  − smaller, 0 Fit page (not in a field or a sheet; Ctrl/⌘ with them stays the browser's own zoom, and Ctrl+wheel is not
  taken). Kept per device in `al-mushaf:reader:v1` (`zoom`), never in the hash. **Default** (nothing chosen): the fitted
  page, except on a screen 720 px or wider where it would be narrower than 560 px: then min(the area's width, 680 px).
  Measured: 1667x1040 (a 2000x1250 screen at 120%) 404 px before, 680 now; 1280x800 298 before, 680 now; 1024x768 554;
  820x1000 680; 390x844 349 (the whole page, as before). Comparing: both pages take the same size (Fit page fits two,
  Fit width two side by side). A page larger than the reading area scrolls inside it, both ways (the bar stays put); a
  size change keeps the point at the centre of the view where it was scrolled, else starts at the top (and at the right
  edge, where the lines begin; two pages: the left one). Pinch on the page is not taken: one finger must pan a larger
  page, and a two-finger pinch could not be told apart from that pan reliably with pointer events; the browser's own pinch
  stays (`touch-action`). The SVG is sharp at any size; the canvas painter (`?dev`) is drawn again at the size shown.
- **The running head and folio**: above the page a running head in Arabic (the sūrah of the page's first word on the
  right, the juzʾ the page begins in on the left, from `site.json`), below it the page number in Arabic digits; both
  2.6% of the page's width (13 to 22 px), the head's ends in line with the text block. The page's `h2` ("Warsh · page 3 ·
  Al-Baqarah", read by `mobile/scripts/android.mjs`) is visually hidden for one page and a caption over each of two.
- **A phone** (narrower than 720 px): nothing but the page. A tap brings up two bars over it: at the top the rāwī
  (`#rawi-open`: "Warsh ʿan Nāfiʿ" and ورش; where it does not fit, "ʿan Nāfiʿ" goes, then the Arabic name: the rāwī's
  own name stays whole), Compare and View; at the bottom the pager (Next on the left with a left
  chevron, the position "Page N of 604 · Juzʾ J", Previous on the right) and Go to / Options / Key. Another tap, a swipe
  or an edge tap hides them; the bar's own Next / Previous keep them. Options, Key, View, the rāwī picker and Go to are
  sheets from the bottom (rounded top, grabber, gold hairline), with a scrim.
- **A wide screen**: one top bar stays: the brand, the rāwī, the pager (Next, the page field, "of 604 · Juzʾ J",
  Previous), Go to; at the right end Compare, Key, the page size and View (and Options below 961 px, where the panel is a
  sheet). `fitBar` measures it: where one row does not fit, the brand goes, then the rāwī's "ʿan qāriʾ", then his Arabic
  name; past that (about 720-1180 px, or comparing with a long name) two rows (`#bar.rows`): the rāwī with Compare, Key,
  Options and View above, the pager and Go to below with the page size at the right. Key, View, the picker and Go to
  drop down under the bar; the page size's menu under its button.
- **The rāwī picker** (`#rawi-sheet`, step 2, F5): the twenty from `site.json ruwat`, two a row beside their qāriʾ,
  under "The seven · al-Shāṭibiyyah" and "The three · al-Durrah"; each button the Latin and the Arabic name, the current
  one filled green (`aria-current`). Arrow keys move in the grid (roving tabindex), Enter or Space chooses, Escape closes;
  focus is trapped while open and goes back to the button that opened it. `<select id="rawi">` stays in the DOM, visually
  hidden and out of the tab order, its option texts unchanged (the scripts read it). A rāwī change is a history entry.
- **Go to** (`#goto`, F6, F7): three tabs (← → between them). Sūrah: a search (the number; the Latin name without
  diacritics, ʿ ʾ marks or the article; the Arabic name without vowel marks: `nav.ts matchSurahs`), each row number,
  Arabic name, Latin name and first page, the current one marked "you are here"; an optional Āyah field: with it, the page
  that āyah starts on in the rāwī's own numbering (`ayat/` index, fetched when Go to opens); out of range, a plain line
  ("Al-Kahf has 105 āyāt in Warsh's count: choose 1 to 105.") and no jump. A line under the fields names whose count the
  numbers follow. Enter in either field takes the first sūrah listed. Juzʾ: thirty buttons to `juzStart` (the current one
  marked). Page: a field 1-604 with Go, and a slider that sets the field. Example: al-Kahf 45 is p299 for Warsh, p298 for
  Ḥafṣ.
- **History** (F12): Go to, a sūrah, a juzʾ, the page field, a rāwī change and an example page (`data-go`, a refusal's
  page link) push an entry (`pushState`), so Back returns; a page turn, a toggle and a compare change replace it.
  `popstate` and `hashchange` both apply a hash the page did not write itself.
- **Compare** (F26, F9; in place of Beside Ḥafṣ): Compare opens the picker for a second rāwī (focus starts on the
  current one, else the other rāwī of the same qāriʾ; Ḥafṣ first as a shortcut; the rāwī read is not offered). A wide
  screen draws the two side by side, the rāwī read on the left, the one chosen on the right, each captioned; the bar
  shows "Compare with Qālūn" (change) and Done. A phone shows one page at a time and keeps the top bar up with a
  two-segment switch (`#cmp-a`, `#cmp-b`; the short names where they tell the two apart, the two al-Dūrīs in full) that
  flips the reading in place, Change and Done. Choosing as the rāwī read the
  one compared swaps the two. The marks keep their meaning (difference from Ḥafṣ); the Key says so in one line.
- **Turning the page**: dragging the page to the right brings the next page (a muṣḥaf opens right to left), to the
  left the previous (by touch, not while the page is wider than the area: that drag pans it); on a phone a tap in the left 15% of the reading area is the next page, in the right 15% the
  previous; ← and → as before (after a select or the page field is used too: they are blurred on change). The
  position updates at once; a page not read within 120 ms shows a placeholder ("Opening page N…"); a turn scrolls to
  the top and plays the short rise (only a turn: an option toggled on the same page does not; none with
  `prefers-reduced-motion`). The rise moves the page only (no opacity), so a throttled or unfinished animation never
  leaves it invisible. Arrow keys in a sheet, the panel or the card never turn the page.
- **Taps on the page** (a phone): a word with a mark (a letter in a colour other than the ink, or a bar) opens its word
  card; a press of 500 ms on any word opens its card; any other tap toggles the bars (the edges turn the page; with a
  card open, the tap closes it). A wide screen keeps the click: a word opens its card, elsewhere closes it.
- **Resume**: the last rāwī and page are kept in `localStorage` (`al-mushaf:reader:v1`) and opened when the URL has no
  `r=` / `p=` (the hash wins). The very first visit (nothing stored, no hash) opens Warsh p1 as before with a
  dismissible note (`#firstrun`): "Reading Warsh ʿan Nāfiʿ. Change the rāwī here." and, on a phone, "Tap for the
  controls; next page is to the left." (F8; dropped if it would not stay on two lines at that width: it is two at 375 px).
- **Notes at the top** (`.topnote`: `#firstrun`, and `#linknote` for F24): a link naming a rāwī the app does not have
  (`#r=nonesuch`, `?rawi=`) still opens Warsh, and now says so: "The link names “nonesuch”, which is not a rāwī here.
  Showing Warsh ʿan Nāfiʿ instead." (`src/link.ts`: `requestedRawi`, `unknownRawiNotice`; the id escaped and cut at 24
  characters). Dismissible; it goes at a change of rāwī or a link that names a good one. On a wide screen it is a line under
  the bar; on a phone a card over the top of the page, shown with the bars hidden (hidden while they are up, like the first
  visit's), clear of a notch (`env(safe-area-inset-*)`). A note on a phone does not cover the page: `syncNote` measures the
  page's top against the note's bottom; where they would meet, the reading area gets `--note-pad` (the note's height) at
  the top and the page is laid out below it; where the page already stands clear (375x812 and 360x600 for the first visit:
  the page is centred, with 60 to 100 px above it) nothing changes, so nothing moves or resizes when it is dismissed. Where
  the page is limited by the height (a phone about 470 px tall, tried at 360x470) the page is 281 px wide with the note and
  330 px after it: a small refit on dismissal.
- **For a screen reader** (F22, `src/a11y.ts`): the drawing (`.surface`) is `aria-hidden`; in its place each page has a
  visually hidden text layer (`.text-layer.sr-only`, `lang="ar" dir="rtl"`), built from the page view the page is drawn
  from (`r.view`, after the reading's choices), so an option changes it. One `<p>` per āyah or part of an āyah, the words
  in reading order with the āyah end's sign and number last (the rāwī's own count, as drawn); a part with no end where the
  āyah goes on to the next page; an `<h3>` "سورة" and the name where a sūrah begins (the view's header line, mid-page too),
  then the basmalah line. The words are the view's (`text`, else `hafs`); the stop and pause signs (U+06D6-U+06DB) are left
  out (read aloud they would be noise; they are not words and the picture keeps them), and so is the ḥizb sign; the sajdah
  sign U+06E9 is kept (a listener should hear that there is a prostration). Compare shows a layer per reading drawn. The
  page's `h2` ("Warsh · page 3 · Al-Baqarah") stays as the heading, and `svg path` is as before. A page turn, a change
  of rāwī and the phone's A/B switch are said once in `#live` (polite): "Warsh ʿan Nāfiʿ, page 4, Al-Baqarah" ("Comparing
  A with B, …" with two); not the first page, an option toggle or a word tap. Tried in a browser's tree and with the live
  text read back, not with a screen reader.
- **An error** drawing a page: a plain sentence and "Try again" in `#error`; the stack goes to the console (and under
  the sentence with `?dev`).
- **`?dev`**: the margin line numbers (the page passes `style.ts` with `lineNumbers: null` otherwise; the scripts'
  default is unchanged), the timing line (`#stats`), the Painter choice, the slot range in the heading, "options
  preview" beside the name.
- The app's sync line (`#pack-status`, `app.ts`) sits under the bar on a wide screen and shows with the bars on a phone.

### View options (the View menu, handled in `demo.ts`)

| Control | Effect | Hash |
| --- | --- | --- |
| Rāwī (picker), Go to (sūrah and āyah, juzʾ, page), the page field, Next / Previous (the bar) | which page (arrow keys, swipes and edge taps too); jumps are history entries | `r=`, `p=` |
| Options (panel on a wide screen, sheet below 961 px) | the reading choice; refusals listed with one-click fixes; the last valid choice is shown while refused | `c=key.wajh,…`; a farsh wajh is written as its index |
| Key | the page's marks: a colour and its label per coloured letter, word bar or farsh word; with the madd signs on the page, the three signs drawn from the same outlines as the page's (no maddah, the ordinary maddah, the ṭūl sign), each named by the catalogue's length name | |
| Page size (the bar: − , Fit page / Fit width / Default, +; View on a phone; keys + − 0) | the page's width: the whole page, the area's width to 900 px, or steps of about 12% to 1,400 px; larger than the area, it scrolls there | not in the hash: `al-mushaf:reader:v1` `zoom` (per device) |
| Marks (View) | letter colours and bars where the reading differs from Ḥafṣ (on by default) | `m=0` when off |
| Compare (the bar) | a second rāwī's page beside (wide) or switched in place (phone) | `cmp=<rawi>`; Ḥafṣ is `side=1` (the older Beside Ḥafṣ link, still read and written) |
| Madd signs (View) | the length of each madd by its sign (src/madd_reader.ts): qaṣr no maddah, tawassuṭ the ordinary maddah, ṭūl a sign of its own, and no bar for the madd kinds, for a rāwī whose madd data the index lists (today Warsh; the data's index decides, no name in the code), each reading by its own data; on by default. Where the rāwī has no madd data the box is disabled and says so; where the data is `unbuilt` for the page, or the setting is off, the page is drawn as it was (the text's own maddahs, the madd bars), the same draw list; where it `failed` or was made for another build of the page (`stale`) a notice says so and the page is drawn without signs. The data is fetched with the page, so a page is drawn once. The highlight, the card and the refusals read the view the options resolved to, not the drawn one | `madd=0` when off; a link without it means on |
| Highlight what my choices change (View) | tints words that differ from the rāwī's default (`changedSlots`) | `hl=1` |
| Rukūʿ marks (View) | small ع over the āyah end and a 56 px outer margin (right on odd pages, left on even) with in-sūrah number, āyāt and in-juzʾ number; off by default; the text's draw list is the same on or off. The top and bottom numbers are drawn at `SLICE_STYLE.ruku.digitScale` 1.3 (1.9 until 2026-12-05; feedback: make the top and bottom numbers smaller); the stack is still fitted at `frameScale` 1.9, so the ع and the āyāt count keep their size and place (`ruku.test.ts`; at a 375 px viewport the smallest number is a 6.7 CSS px tall digit, sheets `build/print_sheets/ruku/`) | `ruku=1` |
| Lines: Justified (View) | `fitMadina` at `DEFAULT_TEXT_WIDTH` 16,500 font units (DEVIATIONs `spaceFloor` 50, `silahPad` 60, `skipOverflow`) | default, not written |
| Lines: Justified (DigitalKhatt exact) | `fitDigitalKhatt` at DigitalKhatt's 15,437.65 units | `fit=digitalkhatt` |
| Lines: Natural | no justification; font size so the widest line fits 1000 px | `fit=natural` |
| Painter (SVG / Canvas) | `toSVG` or `toCanvas`; only with `?dev` | not stored |
| Copy link (View) | copies the URL with the hash | |
| a word (click; on a phone a tap on a marked word or a long press) | word card: text, Ḥafṣ's text, the rāwī's verse and Ḥafṣ's, rules with labels and cites (each madd rule with its length), rukūʿ numbers; the text is the reading's, not the drawn page's (no sign added, no maddah taken off). A word that had a madd bar stays a marked word on a phone with the signs on | not stored |
| Stop here (word card) | the word redrawn in its stop form and the next word as a fresh start, the word framed by a dashed box; where the rāwī has several forms, a radio group of them (labels, cites; default first, then the engine's order) and only the chosen one drawn; a word with one form says how its end is read (the writing the same: the tanwīn, the vowel, the tāʾ marbūṭah), with the pages; Read on, a page turn, another rāwī or an option ends it. The stop data is fetched on the first press ([packs.md, "Stop data"](packs.md#stop-data)); no control where the stop index has no data for the rāwī's page. The stopped word lists no munfaṣil and no ṣilah of a hāʾ, and draws no bar or colour of theirs (decided 2026-12-17): the engine keeps them at a stop as writing, since the muṣḥaf writes the waṣl form there, but both rest on the next word, which a stop does not read; the letters and signs stay as written. Where the stop form changes a hamzah, the word lists no rule that speaks of that hamzah as read in waṣl (its ibdāl or taḥqīq, the muttaṣil or līn before it, whose length the form's own name gives: wafi 114, the madd al-badal after it, which no page read settles there), and a word with one such form names it with its pages. `render/stops.py` `writing_only` takes them off in the data, and `render.stops nextword` (in `tools/ship.py`'s `stops` step) fails on any rule a stopped word keeps only because of the word after it; where the download failed, the data was made for another page version, or an option of the reader's changes a redrawn word, the card says so and the page is not touched | not stored |

Example from `options.ts`: `#r=warsh&p=19&c=badal.tul,madd_arid.ishba,farsh:10:50:2.1&hl=1` (`&madd=0` for the madd signs off). The text-block width is
not a separate control: it follows the Lines setting. Pages are laid out 1,040 px wide with 20 px margins
(`madinaGeometry`) and drawn at the size the page size gives (above).

## 8. Known limits and open items

| Item | State |
| --- | --- |
| Pack coverage | Pages 1-604, all twenty ruwāt (2026-12-07; every sūrah's farsh is built). Published under `pack/v5/` for the site and the apps ([packs.md](packs.md)); how long an older schema stays published is not decided |
| Basmalah between sūrahs | not per rāwī: the engine offers no basmalah choice; the line is drawn for everyone |
| Margin | ḥizb and juzʾ names not drawn in the margin; only the rukūʿ margin exists. The juzʾ each page begins in is in the reader's running head (`site.json juz`, from KFGQPC's Ḥafṣ data, the same for every rāwī; on p121 and p502 a juzʾ starts mid-page and the head names the earlier one) |
| Reader shell | steps 1 and 2 done (2026-12-07). The bar on a 720-1000 px screen wraps to two rows; on a phone a long name in the rāwī button is cut with an ellipsis (its accessible name is whole). Swipes, taps and the sheets' keys were tried with synthetic events in a desktop browser at 390x844 and 1280x800, not on a phone or with a screen reader (the text layer and live region: read back from the page, 2026-12-16, not heard). The āyah indexes ship in the app build but are not synced. Comparing on a phone, View is reached after Done |
| Sūrah header | drawn frame with the name, provisional design (waits on a review by eye) |
| Twelve ruwāt without a KFGQPC print | Kūfī numbering and Ḥafṣ's ḥizb/sajdah places (`own: false`), no ruling yet |
| Line breaks | DigitalKhatt's lines on all 604 pages. 78 pages differ from KFGQPC's line data; DigitalKhatt's are kept for now (decisions.md) |
| Page end | (ruled 2026-12-12) a page end is read as a verse end inside the page: in waṣl, for every rāwī whatever his count. `render.page.page_span` reads the covering āyahs from one āyah before the page (the previous page's last word, context, not drawn; none where the page opens a sūrah) and with no stop on the last, which the API joins to the next word as context: the last word of a page carries the junction rules that need the next word (Khalaf ʿan Ḥamzah's idghām of a tanwīn, 67:12:9 into 67:13:1, p562-563; al-Sūsī's idghām kabīr, 2:105:25 into 2:106:1, p16-17; Warsh's naql, 3:121:11 into 3:122:1, p65-66) and no stop-only rule (madd ʿāriḍ), and the first word has what the word before gives it. A rule of an earlier word is kept only where its letters land on the page (`off_page`). Only a sūrah's last word is read at its stop (`page_stop` None: 50 pages), nothing joins across two sūrahs. Consequence: the pack's `waqf` key and the stop rows exist only on those 50 pages (Hishām's stop forms on a hamzah and Khallād's sakt_al × waqf_al elsewhere are no longer offered); the pack's keys are those with a site on a page word or beside one (`PageReader`). No word of Ḥafṣ changes |
| Justification | at 16,500 units 22.8% of Ḥafṣ's lines are still scaled horizontally (worst about 0.77, p579:3); the font's shrink features (`shr2`, `sch1`) run in neither stock HarfBuzz nor DigitalKhatt's `hb.wasm` (plain HarfBuzz 10.4.0, same glyphs and advances, tried 2026-12-05: `build/print_sheets/justify/dk_hb/`); the ṣilah small wāw sits close to the next word (`silahPad` mitigates) |
| Labels | `farsh_feature` (ishmām, ikhtilās, imālah, taqlīl) is no catalogue key (no choice; the catalogue's labels come from `data/labels.yaml`): its labels are `web/src/labels.ts` `FEATURE_LABELS`, the feature's name transliterated ("farsh · ishmām"). A farsh choice's wajh is its group key (`text +name@at` where the group has a feature): the option shows the word and the feature's name, never the key (`demo.ts` `featureLabel`); a bare text saved before a split reads the first group with it (`pack.ts` `wajhIndex`, `render/pack.py` `wajh_index`, `mushaf_model/span.py` `pick`) |
| Madd signs | decided 2026-12-04, live since the reader reads the data. A stopped word (Stop here) and the word after it are drawn from the stop data's items, whose text may differ from the page's and then has no row in the madd data: such a word is left as its text has it (its own maddahs, no sign, no bar); `scripts/madd_stop_count.ts` counts them over a rāwī's stop data. A letter with two madd rules of different lengths (a qaṣr badal and a ṭūl muttaṣil on one alif, 6 words of Warsh at the default) takes the longer sign. The ʿāriḍ is not shown. Where the data's index cannot be had the page is drawn without signs and nothing is said unless the rāwī is known to have them. `web/test/madd_collisions.test.ts` measures every Warsh page: no ṭūl sign touches other ink (5,173 signs, 581 within 40 font units, closest 22) |
| Bar colours | Several madd bars are close blues (badal, munfaṣil, muttaṣil, ʿāriḍ): with no text under the word, telling them apart rests on the legend and the word card. The colour table is provisional (`SLICE_STYLE`) |
| Taḥrīr | constraints with a `cond` are published as `exception: true`. Since stage 4 the published catalogues are the model's, with `relations`: a relation's row holds the condition by keys and places (`not_keys`, `cond_places`), so the page's refusal and the whole-reading check leave the excepted places out, and the options panel says so (`options.ts exceptionNote`); a catalogue without `relations` (an older build) leaves them unevaluated. `khallad_sakt_al_waqf` binds through the stop's form (above); the stop on شيء stays outside it (ruled 2026-12-05) |
| Two differing rules on one letter | a letter takes the last mark's colour (`layout.ts`), so where two rules that differ mark the same letters one colour shows; the word card names both. Since stage 4 (the model's views and packs) 10 words: al-Dūrī's and al-Sūsī's munfaṣil under the isqāṭ of the first hamzah (2:31:12, 17:102:6, 34:40:7, 38:15:3), Warsh's naql under the hamzatayn (2:140:14, 58:13:1); `layout.test.ts` names them. How to show both is open |
| Colours | `SLICE_STYLE` colour table is provisional. The prints colour a whole differing word red with the differing letter blue; the render colours only the letters (rules and farsh `diff`) |
| By-eye check | `tools/print_sheet.py`: the printed muṣḥafs beside the render ([checks.md §6](checks.md#6-the-by-eye-check-for-rendering-print-sheets)) |
| Tas-hīl dot on a yāʾ seat | fixed 2026-12-15: the font sets U+06EC on the baseline after the yāʾ, over the next letter. `easedYa` (`shape.ts`; `render/page.py` `font_text` for the shape dump) gives the font ى + U+065C, its low dot, one code point to one (`web/test/eased_ya.test.ts`). On a wāw seat (أؤنبئكم 3:15, and the stop forms' و۬) the dot is set on the hamzah's place (`HAMZAH_PLACE`, below), fixed 2026-12-16; it was set 90 units over the wāw's head and raised over a maddah before it (`WAW_DOT`), which put it above the maddah of وَأَحِبَّٰٓؤُهُۥ 5:18 (feedback 2026-12-16; `web/test/waw_dot.test.ts`, the 224 engine stop forms in `waw_dot_reference.json` and the views' 3:15:2, with both placements before as broken inputs) |
| Small wāw or yāʾ on a kept seat; the dot below an alif | added 2026-12-16 with the stop forms that keep the rasm (decisions.md); since 2026-12-17 waṣl writes them too (decisions.md, "The same rule in waṣl": اَࣳلَا, اَۧوۡ, رُۥيٜاكَ, a small alif or high wāw on a kashida), drawn by the same code: `seatSmalls` / `seatSmallFault` find no fault on the sixteen words of `build/wasl_rasm/sheet.png`. A kashida of the word's own (no tas-hīl dot on it) is drawn where the font leaves its tatweel glyph alone (`KASHIDA_DRAWN`, fixed 2026-12-17): every tatweel was taken for a dot letter's and gave way to a zero-width slot, which cut the stroke of Abū Jaʿfar's تُـࣳوِيهِ 70:13 (his print p569 joins it), of the stop forms' ـُࣳ, ـَۧ, and of Ḥafṣ's يَسۡتَـۡٔذِنُكَ 9:44 (his print p194: the hamzah on the stroke); 59 of 33,074 view and reference words are drawn differently, all such kashidas (`web/test/kashida_small.test.ts`, the drawing before as the broken input). The font anchors U+06E7 after a wāw on the next letter and U+08F3 on a yāʾ's tooth against the alif before it; `pieces` sets each on the hamzah's place (`HAMZAH_PLACE`, below; until 2026-12-16 `gap` 50 above the seat and its marks, `SMALL_ON_SEAT`, which floated the small yāʾ of 2:283:16 over the ḍammah; `seatSmalls`, `seatSmallFault`). HarfBuzz can merge the small letter's cluster into the vowel before it (بِاَۧسۡمَآ): it is then found by its glyph on its letter. A kasr hamzah's tas-hīl on an alif in a stop form is U+065C (the font's imālah dot): the font sets it right of the alif, under the letter before; `pieces` centres it under the alif; where the wāw's tail before it (وَاٜبۡرَٰهِيمَ, وَاٜذَا) comes within `clear` 25 by the outlines, the dot is lowered until its top is 25 under the tail's foot (300 at most), and only then is room made after that letter (room alone read as a word gap, 2026-12-16; `DOT_BELOW`); lām-alif keeps the font's. `web/test/seat_small.test.ts` checks every such stop form the engine writes (`seat_small_reference.json`, made by `seat_small_reference.py`) and the views' words (Warsh لِاَۧهَبَ 19:19:6), with the font's own placement and the lifted placement before as broken inputs. The text layer (`a11y.ts`) carries the code points as written |
| Signs of the stop forms, all kinds | added 2026-12-16. The font sets U+06EC at the foot of an alif joined to the letter before (سَا۬لۡتَهُم, يَٰٓا۬يُّهَا) and of lām-alif's (ٱلۡمَلَا۬): `pieces` sets it on the hamzah's place (`HAMZAH_PLACE`), as the dot over a wāw and the small wāw or yāʾ over a seat: the font shapes the same word with its full hamzah on that seat (أ ؤ ئ, the letter's sign, vowel and sukūn left out, `fullHamzah`) and the sign's ink is centred on that hamzah's, on the seat's head and low, as the prints set the hamzah (أحباؤه, muṣḥaf p. 111 line 1; feedback 2026-12-16). Where it then comes within `clear` 25 of other ink (or 10 of its seat), it is drawn at 0.85, then moved by up to 30 units, never lifted over a maddah or a ḍammah, and last given room on the line: after its seat for a later letter, after the letter before where that one joins nothing on its left; the seat's own vowel over its hamzah (لِأُمِّهِ) is raised over the sign. Where the letter also carries a small alif (`SEAT`) the dot stays over the stem head (`ALIF_DOT`). In waṣl the dots over an alif that move from the deployed build (the font's, at the alif's foot when joined) are those of the alif joined to the letter before and of lām-alif (`build/waqf_rulings/corrections.png`). Under a yāʾ seat the dot is lowered under a kasrah or a letter's dot within `clear` 30 (`YA_DOT`: بَارِي۬كُمۡ, بِغَاي۬بِينَ); a small alif over a kept wāw seat under the maddah of a joining letter before gets a tatweel after it (`SEAT_ALIF`, بُرَـ۬ـٰٓوٰاْ). Imālah and taqlīl signs (U+065C; KFGQPC's U+06EA), fixed 2026-12-17: a letter's sign beside its small alif (تَرٰٜٓءَا 26:61:2, عِمۡرٰٜنَ, إِكۡرٰٜهِهِنَّ) was hung by the font on the small alif, on the rāʾ's tail; `pieces` sets it where the font sets it on the same letter without the small alif (`DAGGER_IMALA`). Then every sign of a letter other than an alif, from the right of the word, is lowered until `clear` 10 from all other ink of the word (by `drop` 220 at most), and where that is not enough, or another sign is within `apart` 150 (40 until 2026-12-17: too close at رٜأٜىٰ, whose alif stands over the rāʾ's tail), room is made on the line between its letter and the other's, so each sign stays under its own letter (`IMALA_CLEAR`); inside a joined stroke, which room would cut (وَنٜـٜٔا), 40 is enough (`joined`): the hamzah's sign of waṣl رٜءٜا and رٜأٜىٰ sat on the rāʾ's tail or over its dot, one dot where the reading has two (Ḥamzah print p. 137: two low dots side by side); the font's sign under a joined rāʾ (ذِكۡرٜىٰ) touched its tail. A standing dot's sign opens its slot further until it is `clear` too. `signFaults` measures every such sign against all ink of the word and every other sign; `web/test/stop_signs.test.ts` runs it over the views' 1022 words with one and the stop forms, with the drawing before as the broken input (26:61:2, 6:76:5, 53:11:5), and `build/waqf_rulings/imala_signs_wasl.png` shows eight places before, now and in the prints. Under the standing dot on a kashida, a hamzah's imālah (U+065C, رٜـٜ۬ا) is set at the line's low-dot level, the dy the font gives it under a kashida (`lowDotY`), clear below the dot as the print keeps the tas-hīl sign apart from the imālah dots (Ḥamzah print p. 137); `signFaults` names it when it is not. `signsAt` / `signFaults` check each sign a stop form adds (the tas-hīl dot over an alif, a wāw, a small alif or a kashida, under a yāʾ or an alif; the small wāw and yāʾ on a seat; the small alif and the round zero on a kept wāw or yāʾ) by the outlines: on its side of its own letter, no other glyph's ink within 20, and for a sign on a hamzah's place its centre within `near` 45 units of the full hamzah's; a standing dot's vowel wholly on its side (a kasrah below the dot, any other above: drawn above until 2026-12-16 for هَٰؤُلَآـِ۬ and its kind, 122 waṣl places of Qālūn, al-Bazzī, Ibn Wardān and Ibn Jammāz); `web/test/stop_signs.test.ts` runs it over the 3180 stop forms in `stop_signs_reference.json` (made by `seat_small_reference.py`) and the views' 103 waṣl words with ا۬, with the font's own placement and signs moved onto their letter or next to another glyph as broken inputs |
| Three signs for one dot | ruled 2026-12-17 (decisions.md, Rendering): the eased hamzah a hollow diamond, imālah the font's full dot, taqlīl an empty dot. The font has neither outline: `shape.ts` `SIGN_GLYPH` gives three glyph ids past the font's (diamond for U+06EC, a low diamond and the ring for U+065C), each centred on the ink of the dot it replaces, answered by `glyphCommands` and so by `glyphPath` and `inkBounds`, which the SVG and canvas painters, `demo.ts`' word card, the checks and `inkMeets` all use; `fontGlyph` maps one back to the font's dot. Proportions: the diamond `R` 108 units centre to corner, hole 52 (the sketch's); the ring the dot's radius (90), hole 0.56 of it (the sketch had 1.08 × the dot: kept at 1, so taqlīl and imālah are placed alike and nothing moves). `pieces` swaps the glyphs as shaped, before any placement (`SIGN_FORMS`, `signForms`): U+06EC over an alif, a wāw, a small alif or a kashida → diamond, under a yāʾ seat → low diamond, U+065C under a bare alif with no U+06EC → low diamond (53:11:5 at Ḥamzah's stop: its U+065C is the imālah, a full dot); U+06EC on any other letter (the mīm of تَأۡمَ۬نَّا 12:11:6) stays the font's dot. So `HAMZAH_PLACE`, `ALIF_DOT`, `YA_DOT`, `DOT_BELOW`, `DAGGER_IMALA`, `IMALA_CLEAR` and `signFaults` measure the outline drawn; the standing dot's slot is opened for the diamond's width (the Python preview renderer `checks/sheets/render.py` the same: `dot_reference.json`) and further until it is `STAND_DOT.clear` 25 from every other letter's ink (بُرَـ۬ـٰو۬اْ), and the dot on a small alif (`SEAT`) moves by up to `move` 120 to keep `clear` 20 (أَرَٰ۬يۡتَكُمُۥ under the rāʾ's fatḥah). Taqlīl: `signValues` gives each imālah sign the value of the narrowest mark over it whose rule's value is an imālah's (`imala…`, `taqlil…`); a `taqlil` or `taqlil_both` value draws the ring (`taqlilOf`). `layoutPage` and `widestLine` set it on the items (`withSignForms`, the item's `taqlil`, not in the view), `lineRuns` and the justifier pass it to `pieces`. No exported text, view field, pack or contract changes; an option switched in the app (`resolve`) and a stop form carry their rules' values. With no such mark, the value of the word's own rules where they give one (a rule marks only the letters its value reads unlike Ḥafṣ's, so Ḥafṣ's imālah at 11:41:6, and the same imālah of a rāwī who reads it as he does, is unmarked); a sign the letters write themselves takes its value from the farsh feature `imala` / `taqlil` (12:19:8, data.md `farsh_text`). `web/test/sign_values.test.ts` holds every sign of every pack (twenty ruwāt, default and options) to having a value, broken input the marking rule taken off; the engine's sweep is `build/waqf_rulings/tools/sign_values.py`. The Key sheet names the three signs. `web/test/sign_forms.test.ts`: each kind in waṣl and the stop forms, 12:11:6, 2:11:1, 53:11:5, Warsh's 6:76:5 against Khalaf's, Warsh's imala_ya switched to taqlīl on p. 137, signFaults over all view words and stop forms, each with a broken input |
| Small alif with the tas-hīl dot | fixed 2026-12-10 (feedback: Qālūn p493 43:58:2 unreadable). HarfBuzz sorts a letter's marks by combining class (U+0670 35 before U+06EC 230), so swapping the two in the text changes nothing; the font makes the small alif after a non-joining letter a spacing glyph (`glyph00103`, raised, ink 150-449) and anchors U+06EC on it at about 249 units, over its ink: a dot at mid height and the small alif hidden. The font has a dot anchor on the alif (the dot over it) but none above its small alif. `pieces` now shapes such a letter in one order (`SEAT`): 4 places on an alif (7:123:3, 20:71:2, 26:49:2, 43:58:2) and 34 on a rāʾ, 145 words over the exported views; only the dot and the small alif moved, no other word on 512 pages (`build/tashil_alif/`: print beside ours before and after, `drawlist_diff.txt`). The prints agree for Qālūn, Warsh, al-Bazzī, Qunbul, al-Sūsī, Hishām, Ibn Wardān and Ruways. The data is unchanged (U+0670 then U+06EC, as typed) |
| Tatweel under a dagger alif | fixed 2026-12-17 (Hishām's print stretches the joint at his Ibrāhīm read with the alif, p19, p98, p205, p484 beside our page; the other 23 words, of 16 ruwāt, beside their prints the same day: each print that colours the word inline stretches it; al-Dūrī ʿan al-Kisāʾī's saḥḥār has none, he stands in the margin). The font ligates U+0640 U+0670 into the dagger alif alone (ccmp) and shapes the letter before plain: a short join. With U+06E7 after the tatweel it takes its long form (123 units wider, its marks carried with it: Ḥafṣ's Ibrāhīm of al-Baqarah). `Shaper.withKashidaAlif` (`shape.ts`; `kashida_alif` in `render/page.py` for the shape dump, the same rule) shapes the word with U+06E7 in the dagger alif's place and puts the dagger alif's glyph, as the plain shaping sets it, back on that glyph, moved by what its base moved (advance, offset, rise), one code point to one, so clusters and indices are unchanged. Only U+0640 directly before U+0670: a tatweel with a vowel and a hamzah of its own before the dagger alif is another letter's seat and keeps its drawing. 28 distinct words change, 172 places on 124 pages of the views of 16 ruwāt (his Ibrāhīm, 33 places in four spellings, and Ibn Dhakwān's 15 of the same; 24 other words in which the data writes the tatweel under the dagger alif, none of them checked against its print yet); the lines that carry one re-justify (161 of the 1,860 lines of those pages), no other line moves, and 367 sample pages of twelve ruwāt are byte-identical. `KASHIDA_ALIF.on = false` is the drawing before; `web/test/kashida_alif.test.ts` (the font's short join and a dagger alif left behind its letter as broken inputs), `tests.test_page` `test_kashida_alif`. The shape dump (`build/page/shape`) holds the stretched glyphs for these words: rebuild it with `render.page --shape-dump` before the web parity check |
| Deployment | packs 1-604 live; each deploy is made by CI from the commit ([deploy.md](deploy.md)), tagged `pack-v5-DATE` where the packs changed, and recorded in STATUS.md (the site row); whether a reader's cached web code is the current build is not checked here |

## 9. What is never published

Book text (quotations from al-Wāfī, al-Budūr and the others) stays out of the site:

- `publish.ts reduceCite` cuts a cite such as `"010#26 wafi 257: <quotation>"` to `"wafi 257"`, and throws if the head
  still holds an Arabic character.
- `assets.mjs` reduces every pack constraint cite and runs `assertNoBookText` on every pack bundle and catalogue: any
  `cite` / `cites` field with an Arabic character fails the publish.
- `assertPublic` fails if a published catalogue keeps a prose field (`what`, `case`, `description`, `note(s)`, `cond`,
  `rule`, `whole`, `why`, `sources`, `labels_from`, `tables_seen`, `not_evaluated`, …) or any string with the maintainers' names or a date.
- Farsh wujūh, place words and stop-word texts are Qurʾānic word texts and are published.
- `data/layout/` holds no source text: `tests/test_lines.py` checks that `madinah15.json` has no Arabic character.

Licences in use:

| Component | Licence | Where recorded |
| --- | --- | --- |
| `hb-madina.otf` (DigitalKhatt New Madina, digitalkhatt-js 78372d7) | OFL-1.1 (the font's own name table, IDs 0, 13, 14: copyright Amine Anane and Tarteel Inc., OFL 1.1) | `tools/sources.tsv`; `assets.mjs` publishes `hb-madina.otf.LICENSE.txt` beside the font: its name-table notice and the OFL text of `fonts-madina/LICENSE` (`web/src/fontlicence.ts`; the publish fails if the font does not name the OFL 1.1) |
| `web/src/justify.ts` (port of `just.service.ts` and page geometry, be4e771) | MIT | `web/licenses/digitalkhatt-js-MIT.txt`, header of `justify.ts` |
| `madinah15.json` line breaks (from `quran_text_madina.ts`) | MIT (only ids and widths taken) | `tools/sources.tsv`, `render/lines.py` |
| KFGQPC texts (spine, sūrah names, prints for numbering and signs) | no licence file; treated as redistributable by the maintainers (2026-10-21) | `tools/sources.tsv` |
| harfbuzzjs 1.6.4 | MIT | `web/node_modules/harfbuzzjs/package.json` |
| Indo-Pak 13-line scan (rukūʿ places) | not in `tools/sources.tsv`; only places and numbers are committed | `render/ruku.py` |
