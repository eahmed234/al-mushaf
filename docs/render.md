# Rendering: from the engine to the screen

How a page of one [riwāyah](glossary.md) gets from the engine ([api.md](api.md)) to pixels in the browser, which files
take part, and the formats on the way. Field tables for the committed layout data are in [data.md](data.md). What the
apps download, and the rule for syncing it: [packs.md](packs.md).

Two rules hold on the whole path:

- **The renderer knows no [qirāʾāt](glossary.md) rule.** The engine writes plain JSON at build time (`./mushaf build`).
  The browser only looks things up, shapes, lays out and paints.
- **No book text is published** but the two poems whose verses give the rulings. Cites reach the site as book and page
  only (see [What is never published](#9-what-is-never-published)).

## 1. The path

```
./mushaf build                                        the engine (engine/src/)
   │   reads the data and the committed layout:
   │     data/layout/madinah15.json       line breaks (spine word ids)
   │     data/layout/indopak13.json       the 13-line layout's: the same outputs under build/indopak13/
   │     data/layout/indopak16.json       the 16-line layout's, the same way
   │     data/layout/indopak15.json       the Indo-Pak 15-line layout's, the same way
   │     data/layout/numbering.yaml       āyah ends and numbers per rāwī (+ data/counts.yaml)
   │     data/layout/signs.json           ḥizb, sajdah, overline places per print
   │     data/layout/ruku_indopak13.json  rukūʿ mark set (same for every rāwī)
   │   (data/layout/pause_indopak13.json, the second set of pause signs, and pause_darussalam16.json, the 16-line print's own,
   │    are read by the reader itself: §6)
   │
   ├──► page.rs    build/page/madinah15/{rawi}_pNNN.json    page views, schema 5 (default readings)
   ├──► pack.rs    build/pack/madinah15/{rawi}/pAAA-BBB.json   page packs, 8 pages a bundle
   │               build/pack/madinah15/index.json          bundles, pages, hashes of their files
   │               build/pack/options/{rawi}.json           options catalogue
   │               build/pack/vectors/{rawi}.json, validity.json   (tests only)
   │               build/pack/proof.json                    the proof of the packs
   ├──► stops.rs   build/stop/madinah15/                    stop data
   └──► madd_data.rs   build/madd_data/madinah15/           where each madd rule puts its sign
python -m render.shapes          → build/page/shapes.json   HarfBuzz reference of the parity test
python -m render.shawahid_data build → build/shawahid/shawahid.json   the verse that gives each ruling
        │
        ▼
web/scripts/assets.mjs  (npm run assets; run by predev, prebuild and prebuild:app)
   uses web/src/publish.ts: reduce cites, slim catalogues, assertNoBookText, assertPublic
   and web/scripts/shelve.ts: the packs, stops and madd data of build/ cut again as one tree, every page proved
        │
        ▼
web/public/  hb-madina.otf · site.json · ayat/ · _headers · 404.html
             · data/v6/index.json · text/ · stop/ · pages/{layout}/ · options/{layout}/ · more/
        │   vite dev (port 8795) or vite build → web/dist/ → wrangler pages deploy, run by CI (deploy.md)
        ▼
browser: web/src/web.ts (the guard: a start-up failure shows the error box with what to do and Try again) → web/src/reader.ts
   fetch hb-madina.otf + site.json + data/v6/index.json → shape.ts Shaper.load (harfbuzzjs WASM)
   per page: its page file and text files → readings.ts (the page's pack, as built) → settle.ts settle
             → dress.ts (options.ts wholeChoice → pack.ts resolve → stops → madd → sajdahs → pause signs → IndoPak)
   → setting.ts layoutSpaced → layout/page.ts layoutPage  (fitLine: justify.ts fitMadina | fitDigitalKhatt |
                            layout/lines.ts fitNatural; style.ts colours, labels.ts legend names)
   → paint.ts toSVG | toCanvas
```

- The packs are not made from the exported views: the engine reads every page once per choice combination.
- What is served is not the build's files: `assets.mjs` cuts them again (`data/v6/`, [packs.md](packs.md)), and the
  browser puts each page's pack together from them (`readings.ts`), the same pack the engine built. The exported views in
  `build/page/` are not published: they are the reference of the web tests.
- The shapes (`build/page/shapes.json`) are never published. They are the reference for the shaping parity test.

### From a page's pack to the view drawn

`web/src/dress.ts` is the one way there, with no DOM: the reader (`reader.ts`), the scripts that draw pages (`landing.ts`,
`madd_collisions.ts`) and the checks of whole pages call it, and `web/test/dress.test.ts` fails a file that puts
a page together by hand. From Node, `drawn` in `scripts/drawn.ts` is the whole of it in one call: a resolved view to the
reader's draw list. `npm run render` is not that page: it draws a view of `build/page/` as the engine wrote it, with the
sajdahs counted and nothing else, so it has no stops and no madd signs, and a length is a bar under its word. In order:

| Step | Call | Takes |
| --- | --- | --- |
| the choice resolved | `choiceOn`, then `pack.ts` `resolve` | the pack, the catalogue, the choice (in the reader, the settled one) |
| the stops | `withStops` | the pause signs shown (`signsOf`), the page's stop data, the setting, the stop asked for and those read over |
| the madd signs | `withMadd` | the page's `MaddSide`; a word with a stop drawn is read as stopped on |
| the sajdahs, the pause signs, the IndoPak spelling | `dress` | the settings (layout, script, pause signs, sajdahs, divisions), the pack's `before` and `after`, the stops drawn |
| the options of the layout | `layoutOptions` | the madd signs' options and, with the Indo-Pak divisions, the margin's words |

`counted` (the sajdahs alone, for the screen reader's text) and `stopPlaces` (the words the setting stops on) are the two
steps the reader also asks for by themselves. The IndoPak spelling is for drawing only, so `dress` is called at each
drawing and the reading keeps the view before it.

## 2. Commands

### Environment

| What | Needs | Why |
| --- | --- | --- |
| The engine: `./mushaf build`, `./mushaf page` | a Rust toolchain (`cargo`) | `./mushaf` builds `engine/` first where its sources are newer than the program |
| `render.shapes` | `uharfbuzz` | the `render` extras of `pyproject.toml`, pinned to 0.57.0 (the parity test compares harfbuzzjs with its shapes) |
| `tools/book.py --pdf`, `tools/print_sheet.py` | `pymupdf` | the same extras. `npm run render -- --png` uses `rsvg-convert`, else `pymupdf` |
| `web/` | npm and Node that runs `.ts` files directly (type stripping) | CI uses Node 26. Versions are pinned in `web/package.json` (harfbuzzjs 1.6.4) |

Below, `PY` stands for `.venv/bin/python` (`python3 -m venv .venv && .venv/bin/pip install -e ".[render]"`), run from
the repo root.

### Gitignored inputs and outputs

| Path | Made by | Holds |
| --- | --- | --- |
| `sources/` | `python3 -I tools/fetch_sources.py` (sha256-checked against `tools/sources.tsv`), then `python3 tools/build_spine.py` | the fonts `sources/digitalkhatt/digitalkhatt-js/hb-madina.otf` and `…-d562f16/indopak.otf`, KFGQPC texts (sūrah names, prints), DigitalKhatt's line text, the spine `sources/spine/hafs.jsonl` |
| `build/` | the commands below | views, shapes, packs, catalogues, vectors, proofs, stop and madd data, reports, sheets |
| `web/public/` | `npm run assets` | what the site fetches |
| `web/dist/` | `npm run build` | the built site |
| `web/dist-app/` | `npm run build:app` | the app entry's build: the same screens and the readings as the seed ([§7](#the-app-entry)) |

### From a clean checkout to the reader

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[render]"
.venv/bin/python -I tools/fetch_sources.py
.venv/bin/python tools/build_spine.py

# the packs, options, vectors, page views, stop data and madd data of all twenty ruwāt, with their proof
./mushaf build
.venv/bin/python -m render.shapes                    # build/page/shapes.json, needed by the web tests
.venv/bin/python -m render.shawahid_data build       # the verses of the rulings (`npm run assets` stops without it)
.venv/bin/python -m render.reconciled_data build     # the entries of /decisions/ (`npm run build` stops without it)

cd web
npm ci
npm run dev                         # predev runs scripts/assets.mjs; http://127.0.0.1:8795 the landing page, /read/ the app
```

`assets.mjs` stops with a message if a font, the packs, the stop or madd data or the verses are missing. Without
`render.reconciled_data build`, `npm run build` stops and `npm run dev` cannot serve `/decisions/`.

It is not quick the first time. `./mushaf build` takes a few minutes. `build/` then holds about 2.4 GB, and `engine/target`
about 1 GB, which grows as the engine is changed. `npm run dev` first cuts the readings into `data/v6/`, puts every page
together again to check it and draws the landing page's pictures, so it is a few minutes before it serves. The first
`npm test` checks every page and takes several minutes more; later runs skip the pages that have not changed.

### Build and deploy

| Command (in `web/`) | Does |
| --- | --- |
| `npm run assets` | refreshes `web/public/` from `build/` and `sources/` |
| `npm run build` | `prebuild` (assets), `tsc --noEmit`, `vite build` → `web/dist/` |
| `npm run bundle` | `vite build` alone, from the assets as they are: CI's, which has published and checked them |
| `npm run build:app` | `prebuild:app` (assets), `tsc --noEmit`, `vite build --mode app` → `web/dist-app/` (about 59 MB with the seed; [The app entry](#the-app-entry)); never deployed |
| `npm run build:app:site` | the same, with the data taken from the live site (`scripts/assets_from_site.mjs`; `--dir` takes a built site in a folder), for a machine with no `build/` or `sources/` |
| `npm run typecheck` | `tsc --noEmit` |
| `npm test` | `node scripts/test.ts` (`WEB_NO_CACHE=1`: every page again; `-- --part 2/6`: one of six parts, which together are all of it); reads `build/page/` (with `shapes.json`), `build/pack/`, `web/public/data/v6/` and `sources/`, so run `./mushaf build`, `render.shapes` and `npm run assets` first |
| `npm run render` | a page view of `build/page/` to SVG (`--png` for PNG) with no browser, as the engine wrote it: not dressed as the reader's page is ([§1](#from-a-pages-pack-to-the-view-drawn)); the options are in the header of `scripts/render.ts` |

Nobody deploys by hand: CI's `deploy` job runs `wrangler pages deploy` on the artifact of its `site` job, on a push to
`main` with every job green ([deploy.md](deploy.md)). The build's commit is in `/build.json` on the site. Whether a
reader's cached web code is the current build is not checked.

`.claude/launch.json` configurations: `web` (`npm run dev`, port 8795), `web-dist` (static server for `web/dist`, 8796),
`build` (static server for `build/`, 8794, for the
sheets), `editor` (`tools/editor.py`, 8765).

### Rebuilding the committed layout data (rare)

| Command | Writes | Needs |
| --- | --- | --- |
| `python3 -m render.lines build` / `check` | `data/layout/madinah15.json`, `build/lines_proof.json` | `sources/digitalkhatt/digitalkhatt-js-be4e771/` |
| `python3 -m render.lines13 check`, and `lines15`, `lines16` | nothing: `data/layout/indopak13.json`, `indopak15.json` and `indopak16.json` are edited by hand | the spine only |
| `python3 -m render.numbering check` / `derive` | `build/numbering_check.md` (proves the data file; does not write it) | KFGQPC prints in `sources/kfgqpc/` |
| `python3 -m render.marks build` / `check` | `data/layout/signs.json`, `build/signs_proof.json` | KFGQPC prints |
| `python3 -m render.ruku check` | nothing: `data/layout/ruku_indopak13.json` is edited by hand | the spine only |
| `python3 -m render.pause_signs check` | nothing: `data/layout/pause_indopak13.json` and `pause_darussalam16.json` are edited by hand | the committed data only |
| `python3 -m render.ruku_marks report` | `build/ruku_draw/not_ayah_ends.md` | the data file |

## 3. The page view (schema 5)

One page of one reading as plain JSON. The contract is this section; the engine writes it (`engine/src/page.rs`, `SCHEMA
= 5`). `./mushaf build` writes the files: `build/page/madinah15/{rawi}_pNNN.json`, and inside each pack as `view` (pack
form, §4).

### Top level

| Field | Type | Meaning |
| --- | --- | --- |
| `schema` | int | 5 |
| `rawi` | str | rāwī id (`hafs`, `warsh`, …) |
| `layout` | str | `madinah15`, `indopak13`, `indopak16` or `indopak15` (`LAYOUTS` in `engine/src/layout.rs`) |
| `page` | int | the print's own number: 1-604, 2-848, 2-549 or 2-611 |
| `ref` | str | first and last spine (Ḥafṣ) word id on the page, `"2:6:1-2:16:11"` |
| `ayah_count` | str | the count ([ʿadd al-āy](glossary.md)) whose ends and numbers the `ayah` items carry: `kufi`, `madani2`, `makki`, … (`render.numbering`) |
| `choice` | object | the choice passed to the engine; `{}` is the default reading |
| `font` | object | `file`, `sha256`, `map`: code-point remapping to apply before shaping (below) |
| `signs` | object | `file`: the KFGQPC print whose ḥizb and sajdah places the page carries; `own: false` when the rāwī has no print and Ḥafṣ's is used |
| `ruku` | object | `set` (`"indopak13"`), `file`, `marks`: `{spine word id: {in_surah, ayat, in_juz}}` for each rukūʿ ending after a word of the page. `in_juz` is null where the print has none. Not a reading: no choice changes it |
| `lines` | array | the page's lines, below: 15 (8 on pages 1-2) on the Madinah print, 13 and 16 on the other two but for their ornate and last pages |
| `rules` | array | `{id, cat, wajh, slot, differs, text_visible, placed[, off_page]}`: every rule of a page word, and rules of off-page words whose letters land on the page. `differs`: Ḥafṣ has no rule with the same (cat, wajh) at the slot. `placed`: it coloured at least one letter. The ways of a letter merged by idghām kabīr (`bar` false in `engine/src/keys.rs`) are listed and never get a bar |
| `notes` | array | what could not be put on the page: `{kind, rule, slot, …}`, kinds `mark_off_page`, `mark_on_word_without_text`, `mark_cluster_out_of_range` (`Rule.at` indexes the waqf form; a mark past it is `mark_cluster_out_of_range`) |

**The font map** is one code point to one (`FONT_MAP` in `engine/src/layout.rs`, `MADINA.map` in `web/src/shape.ts`):

- KFGQPC's open tanwīn U+0656 / 0657 / 065E → the font's U+08F2 / 08F0 / 08F1.
- The imālah sign U+06EA → U+065C.
- The sajdah-overline mark U+06E4 → U+034F, which draws nothing.
- The round zero U+0652 (a letter never read) → U+06DF, since the font draws U+0652 as its sukūn
  (`web/test/round_zero.test.ts`). The oval zero U+06E0 is not mapped.

### Lines

| `type` | Fields | Meaning |
| --- | --- | --- |
| `text` | `n`, `items`, optional `width` | `width` < 1: set to that fraction of the full line and centred (pages 1-2, short last lines of 600-604, a few others); otherwise justified to the full width |
| `surah_header` | `n`, `surah`, optional `name`, `text` | `name` from KFGQPC's `hafsData_v18.json` `sora_name_ar` (omitted if the file is absent); `text`: the basmalah, where the print has it in the header and not on a line of its own (16 lines) |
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
| | `farsh` | a farsh place of this rāwī where the reading is marked: some letter differs from Ḥafṣ's (`diff`), the word has no text or is `added`, or the rāwī has a khulf there (a `farsh:` choice). An entry of the books whose reading here is Ḥafṣ's text gets no flag |
| | `diff` | on a `farsh` word: `[start, end)` code-point ranges of `text` that differ from `hafs`, compared letter by letter (`differing` in `engine/src/page.rs`; the whole word where fewer than half the letters match), less the letters a differing rule colours. Drawn in the farsh colour; a `farsh` word with no `diff` gets the dashed bar |
| | `marks` | `[{rule, cp: [[start, end), …]}]`: code-point ranges into `text` coloured for rule `rule` |
| | `bars` | ids of this word's rules that differ from Ḥafṣ but placed no letter: drawn as bars under the word. None for `tarqiq_ra` and `taghliz_lam` (`bar` in `engine/src/keys.rs`: a sound alone, on thousands of Warsh's words; the word card lists them, and the reader's squares are placed by the madd data), nor for the rules the card alone says (the ways of al-Sūsī's merged letter). Abū Jaʿfar's ikhfāʾ before ghayn and khāʾ (`dabt`, idah 138) marks its nūn or the letter of its tanwīn, in idghām's colour: the Madinah script writes it by the nūn's bare head, and the IndoPak script writes that nūn as any other |
| | `dot` | `[start, end)` ranges of the standalone tas-hīl dot letter (tatweel + U+06EC), drawn as the eased hamzah's diamond ([Three signs](#three-signs-for-one-dot)) |
| `empty` | `slot`, `hafs` | a Ḥafṣ slot this rāwī does not read; draws nothing |
| `hizb` | `slot`, `text` | the ḥizb sign U+06DE, its own run before spine word `slot`, where the rāwī's print has one |
| `ayah` | `n`, `slot`, `text` | āyah end after word `slot`; `n` is the verse number in `ayah_count`; `text` is U+06DD + Arabic-Indic digits, shaped as one run |

### What a renderer must know

**Drawn text.** Shape `text` (else `hafs`) with the sajdah sign put back at `sajdah` as one run, and shift `marks`,
`dot` and `diff` by one at and after the insertion (`drawn` in `render/shapes.py`, `drawnItem` in `web/src/layout/types.ts`).
The pause sign is drawn apart ([Pause signs](#pause-signs)). HarfBuzz's reference (`render/shapes.py`) shapes each word
with the pause sign and the sajdah sign put back where they stood, the pause sign first at one place. A `marks` range
over the letter a sign sits on covers the sign once it is put back.

**Pause signs** in the view: U+06D6-U+06DB, at most one a word; the ḥizb sign U+06DE and the sajdah sign U+06E9 are not
among them. `pause.at` is the length of the drawn text where the sign ends the word; the engine may put a ṣilah letter
after it.

**Rukūʿ marks** are an edition's marks, not a reading: no choice changes them. A renderer draws them only when asked
(off by default), after the word of `ruku.marks`: over the āyah-end item that follows it, or over the word's end where
the rāwī's count has no end there (`python3 -m render.ruku_marks report` lists those), with the three numbers in the
outer margin beside the line.

**Āyah items.** `slot` is a spine id, so its first two numbers are Ḥafṣ's verse, which need not end there under another
count (Warsh's verse 1 of al-Baqarah ends after Ḥafṣ's 2:2: `{"n": 1, "slot": "2:2:7"}`). A word card that shows the
rāwī's verse takes the `n` of the next `ayah` item of the word's sūrah (`verseOf` in `web/src/layout/types.ts`).

**Numbering.** Ḥafṣ and Shuʿbah use the Kūfī count, Warsh and Qālūn the Madanī akhīr, al-Bazzī and Qunbul the Makkī,
al-Dūrī and al-Sūsī the Madanī awwal, each with the print's side at its khulf places (`numbering.yaml` `overrides`). Of the
twelve without a print, Ibn ʿĀmir's two use the Dimashqī, Yaʿqūb's the Baṣrī, Abū Jaʿfar's the Madanī awwal, the other six the Kūfī. Line breaks never move: a count's extra or missing end adds
or removes one run on the line, and justification absorbs it. The basmalah of al-Fātiḥah is verse 1 in the Kūfī and the
Makkī only; for the other counts its words are drawn with no āyah end after them, the first end follows 1:2:4, and 1:7:4
ends verse 6. No Kūfī āyah crosses a page (`python3 -m render.lines check`), but a verse of another count can: the page
then ends with no marker and the verse goes on over the page.

**What is read for a page** (`read_of` in `engine/src/page.rs`). A page end is read as a verse end inside the page: in
waṣl, for every rāwī whatever his count. The page is read as whole āyahs, begun one āyah before it (none where the page
opens a sūrah) and with no stop on its last word, so that word is joined to the next page's first and the page's first
word follows the word before it. So Khalaf ʿan Ḥamzah's idghām of a tanwīn joins 67:12:9 into 67:13:1 (pages 562-563),
al-Sūsī's idghām kabīr 2:105:25 into 2:106:1 (16-17), Warsh's naql 3:121:11 into 3:122:1 (65-66), and no stop-only rule
(madd ʿāriḍ) falls on the last word. Only a sūrah's last word is read at its stop. Where the reader's own choice joins
two sūrahs and the page begins or ends between them, the span runs over the boundary as it does inside a sūrah. The
words before and after the page are context and are not in the view; a rule of such a word is kept only where its
letters land on the page (`off_page`). Ḥafṣ's reading, which the view compares with, is read over the same span with the
same stop. A consequence: a pack has a `waqf` key and stop-form rows only on a page where a sūrah ends.

### Example (trimmed, `build/page/madinah15/warsh_p003.json`)

```json
{"schema": 5, "rawi": "warsh", "layout": "madinah15", "page": 3, "ref": "2:6:1-2:16:11",
 "ayah_count": "madani2", "choice": {},
 "font": {"file": "hb-madina.otf", "sha256": "c99d91d61a17d0a6ecc2f9e7eb565e0977b15ec18b9f4c284c7922c129f4dcbb",
          "map": {"U+0652": "U+06DF", "U+0656": "U+08F2", "U+0657": "U+08F0", "U+065E": "U+08F1", "U+06E4": "U+034F",
                  "U+06EA": "U+065C"}},
 "signs": {"file": "kfgqpc/official/warsh-3.0.zip", "own": true},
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

The formats are this section, [packs.md](packs.md) and `engine/src/pack.rs` (`SCHEMA = 5`: the views inside are page
view schema 5). A pack lets a client with no engine compute the page view of any rāwī, page and choice by lookup and
substitution. `web/src/pack.ts` is the TypeScript form of `Pack::resolve`. The files here are the engine's; the site
publishes them cut again, and `web/src/readings.ts` gives a page's pack back as it is described here
([packs.md](packs.md#a-page-from-the-files)).

### Files

| File | Content |
| --- | --- |
| `madinah15/{rawi}/pAAA-BBB.json` | `{schema, rawi, layout, bundle, hash, pages: {"19": pack, …}}`, 8 pages a bundle (`BUNDLE`) |
| `madinah15/index.json` | `{schema, bundles: {"rawi/pAAA-BBB": {pages, widen, bytes, files}}}`: the build's own record; the site and the apps read `data/v6/` instead (§7, [packs.md](packs.md)) |
| `options/{rawi}.json` | the options catalogue |
| `vectors/{rawi}.json` | 64 test cases per rāwī (default, single switches, farsh, multi-key, one disallowed, one unknown wajh), 10 with the whole expected view, the rest by sha256 |
| `vectors/validity.json` | selections of the whole reading with their verdicts (below) |
| `proof.json` | the proof of the last build: `{cases, refused, failures}` |

### A page pack

| Field | Meaning |
| --- | --- |
| `page`, `rawi` | |
| `view` | the default page view in pack form: top-level `rules` and `notes` moved into the word that owns them; rule references (`marks[].rule`, `bars[]`, `notes[].rule`) become stable ids `"{owner slot}#{k}"`; no `choice`. A rule `off_page` (owned by a word read before the page, its letters on it) is carried first by the page's first word and keeps its own `slot` |
| `keys` | `[[name, [wajh, …], kind], …]`, default wajh first. Kind `u`: an [uṣūl](glossary.md) key (single-wajh keys included, since a constraint binds on presence); `f`: a farsh [khulf](glossary.md) `farsh:{slot}` whose wujūh are word texts; `w`: `waqf`, the forms at the page's stop word |
| `tied` | `{key: parent}`: a finer case read with the category it refines; never offered, takes the parent's wajh |
| `as_base` | `{key: category}`: page keys that a constraint written for `category` also binds (the equality rows of `data/relations/` marked `as_base`) |
| `constraints` | `[{id, cats, allowed, cite}]`: enforced [taḥrīr](glossary.md) constraints that can bind on this page (the rows of `data/relations/`, `engine/src/relations.rs`) |
| `var` | `{slot: [deps, {"i.j…": item}]}`: per word a choice can change, the key indices it depends on and, per combination of their wajh indices, the word item in pack form (only where it differs from the default) |

### Resolving a choice

`resolve(pack, choice)` in TypeScript, `Pack::resolve` in the engine:

1. **Indices.** For each key: a `w` key takes the index of `choice.waqf`. A `u` or `f` key named in the choice must name
   one of its wujūh on this page, else an error (engine `Refused::NoWajh`, TypeScript `Refused` of kind `no_wajh`). Any
   other key takes 0. A tied key copies its parent's index. When the choice names no stop form the stop word has, the
   `w` key takes the first form the page's constraints allow with the other keys, else 0 (`indices` / `stopForm`; the
   engine the same): Khallād with no sakt on al- stops on an al- word with naql.
2. **Constraints.** The resolved `u` wujūh and the `w` key's form, plus each `as_base` key's wajh for its category where
   the page lacks the category itself, must satisfy every constraint whose `cats` are all present: the tuple of their
   wujūh, in `cats` order, must be in `allowed`. Otherwise `Refused::Disallowed` / `Refused` of kind `disallowed`,
   naming the constraints.
3. **Substitution.** Each word with a `var` entry takes the item at `deps` joined by `"."`, or keeps the default.
4. **Numbering.** Rules are numbered 1, 2, … in reading order of their owners (a rule's `slot` is its word's, unless the
   rule carries its own: an off-page rule). The `"slot#k"` references become those numbers, and top-level `rules` and
   `notes` are rebuilt.

It differs from the engine in three ways:

- A `farsh:` key for a slot on another page is not checked against that slot's texts.
- An unknown `waqf` label reads as no label (step 1), so one global waqf choice resolves on every page.
- Where the reader joins the page's last word to the next sūrah, a constraint on the stop's keys still binds, though the
  engine has no stop there (the build's proof compares such a choice without them, `without_stop` in
  `engine/src/prove.rs`).

A constraint with a position on the stop form (Khallād's sakt at the stop) is written on the page's own keys, its `cats`
ending in `waqf` and its rows the engine's verdicts; the catalogue's binding carries them as `at_stop`. The rows are the
relation's (`rows_of` in `engine/src/pack.rs`: `khallad_sakt_al_waqf` over the takhfīf of the article's hamzah, each
label's derivations from the engine's stop forms), equal row for row (`the_rows_of_a_page` in `engine/tests/pack.rs`).

### A choice over the whole muṣḥaf

The site keeps one choice per rāwī for every page. A row over a farsh word is in a page's constraints where the page has all it names (55:56:5 and 55:74:2 for al-Kisāʾī's two, page 481 of the 16-line layout), else only in the catalogue's (the same two words in the other layouts; Khallād's sakt with the ṣād of 1:6:2). The web judges such a row by the catalogue's `relations` on every page (`violated` in `web/src/pack.ts` leaves farsh words out). A constraint binds only on pages where all its categories occur, so a
choice could pass on one page and fail on the next. The catalogue therefore lists under `constraints.enforced[].binds`
every distinct way each constraint binds on the built pages. `wholeChoice` (in `web/src/options.ts`; unset tied keys
follow their parent) and `globalConflicts` check the choice against all of them at once. `web/test/global.test.ts`
proves that the global check refuses exactly the choices some built page refuses (`globalFixes`, its proposals of
changes, is read by that test alone).

**What the reader set and what follows** (`web/src/settle.ts`). The reader never sees a refused choice. The choice kept
(hash, `localStorage`) holds only what was set; the page is read with `settle` of it:

- Every set wajh stays. Where a default breaks a constraint with them only unset keys move, the fewest, then the
  earliest in the catalogue (default first). The same link gives the same reading.
- A wajh that no completion has is dimmed (`open`; `offer` says what to clear to have it, and the constraints' cites).
- Pressing the default of a key leaves no entry unless something would move it (`press`).
- A stored or linked choice whose wajhs cannot stand together is cut to what can, the earlier first, and the page says
  what was left out (`admit`).

`settle.ts` compiles the rows and the stop bindings of the catalogue into clauses; `web/test/settle.test.ts` holds it to
`globalConflicts` and to brute force. Warsh's whole panel is answered in milliseconds.

**The whole reading** ([usul-model.md](usul-model.md) §5.5, §10). Validity is a property of the whole reading, so a row
binds even where its keys never meet on one page (`warsh_alan_lin_10_91_1`: no page has both keys, and `binds` never
refuses it). The catalogue carries `relations` (`reading` in `engine/src/catalogue.rs`): `{scope: "reading", rule, rows:
[{id, over: [{key, also?}], allowed, cite}]}`, the rāwī's enforced implications over choice keys. `readingConflicts`
(`options.ts`) judges the choice made whole (`readingChoice`: `wholeChoice`, then every uṣūl key not set at the
catalogue's first wajh) by them; rows on the stop stay with their pages (`binds` with `at_stop`). `globalConflicts`
takes that path when the catalogue has `relations` and keeps the `binds` path for a catalogue without.

The proof: `./mushaf build` writes `vectors/validity.json` (`engine/src/validity.rs`): every selection of the offered
keys a row names, with every stop label for a rāwī with a stop row, judged by the relation alone, and 2,000 random
partial choices each. Past 100,000 selections the keys the fewest rows name are left out of the full run, and each of
their rows is tried on every selection of its own keys instead. `web/test/reading.test.ts` (on `build/pack`, or
`MODEL_PACK=DIR/pack` after `./mushaf build RAWI --out DIR`) checks `globalConflicts` against all of them, and that the
binds-only check, unset keys skipped, a row dropped or a tuple removed would each fail.

### The build and its proof

**How the tables are made** (`engine/src/pack.rs`). The engine reads each option alone and beside the others to find the
options each word depends on, then every combination of a word's options the constraints allow, at most 4,096
(`PRODUCT`; more is an error).

**Vectors** are for another resolver (`web/test/pack.test.ts` runs `pack.ts` against all of them, with no tolerance).
Canonical JSON: the view without `choice`, keys sorted by code point, no spaces, non-ASCII unescaped, UTF-8, sha256 hex
(`canonical` and `digest` in `engine/src/prove.rs`; `canonicalJSON` in `pack.ts`).

**The proof** (`./mushaf build`, `engine/src/build.rs`). Every file is written again on each build. It then proves what
it wrote: for every page, 4 random choices (each option switched with probability 0.6) read by the pack and by the
engine, and the page's rows over every combination up to 4,096, else 2,000 random ones. The result is
`build/pack/proof.json`, and any failure makes the build exit 1. The publish names each file it writes by the sha256 of
its bytes (§7), so an app downloads only what changed.

### The options catalogue (`build/pack/options/{rawi}.json`)

`{schema, rawi, layout, pages: [first, last], keys, tied, constraints, relations, sources}` (`engine/src/catalogue.rs`).

- Each key row has `key`, `kind` (`usul` / `farsh` / `waqf`), `scope` (`rawi`, `place` for `cat@slot` and `farsh:` keys,
  `stop` for `waqf`), `wujuh: [{wajh, cites}]`, `switchable`, `pages`, `visible_on`, and where they apply: `category`,
  `table`, `case`, `what`, `labels` (`{wajh: {ar, en}}` from `data/labels.yaml`), `as_base`, `tied_to`, `slot`, `word`,
  `verse` (the place's verse number in the rāwī's own numbering; the slot's own is Ḥafṣ's), `wujuh_vary` (the wujūh
  differ between pages), `stops`, `place_fixed`, `labels_from`, `tables_seen`.
- `constraints` holds `rule` and `whole` (prose), `enforced` (with `binds`), `as_base` and `not_evaluated` (constraints
  with no `cats` or `enforced: false`). These come from the relation: a stop row's `cats` name the derivation's field
  (`waqf.takhfif`), a `cond` is the keys that carry it (`not_keys`, `cond_places`), and `not_evaluated` lists the
  relation's rows the client is not given (an implication not enforced; the budur 65 equality over the stop form, which
  the stop forms offered keep).
- Waqf cites come from `waqf_pages` in `engine/src/labels.rs`.

The site gets a slimmed copy (`slimCatalogue` in `web/src/publish.ts`): `label` and `sublabel` cut from `what` and
`case` by `publicLabel`, cites reduced to book and page, `pages` as a count, and a constraint's `cond` replaced by
`exception: true`.

## 5. Layout data (`data/layout/`, committed)

Field tables: [data.md](data.md). All are keyed by spine word id and hold no text from their sources.

| File | What | Built by | From |
| --- | --- | --- | --- |
| `madinah15.json` | 604 pages of rows: `text` (`first`, `last` slot, optional `width`), `surah_header`, `basmalah` | `render.lines build` | DigitalKhatt's `quran_text_madina.ts` and `qurantext.service.ts` widths, pinned at be4e771, parsed as text. Three spine words DigitalKhatt splits are joined back (`TOKEN_RULES`) |
| `indopak13.json`, `indopak16.json` | the rows of the 13-line and the 16-line print, in the same form; `basmalah` on a header that holds it | edited by hand; checked by `render.lines13 check`, `render.lines16 check` | the prints' page images ([data.md](data.md#layout)); the 16 lines began as QUL's layout |
| `indopak15.json` | the rows of Qudratullah's 15-line print, in the same form | DigitalKhatt's lines, then by hand; checked by `render.lines15 check` | `quran_text_indopak_15.ts`, compared with scans of the print ([data.md](data.md#layoutindopak15json)) |
| `margin_indopak16.json` | the rows of the 16-line print with a tab in the margin, to hold the breaks to its rukūʿ | measured off its images | the same images |
| `sajdahs.json`, `hizb_quarters.yaml` | the sajdahs each madhhab counts; the quarters of the ḥizb that begin with a sūrah | edited by hand | the pages they cite ([data.md](data.md#layout)) |
| `numbering.yaml` | per rāwī: `count`, the KFGQPC `source` it was derived from, `overrides` at khulf places; the twelve without a print have `pages` for it | written by hand, proven by `render.numbering check` | KFGQPC's eight prints, `data/counts.yaml` |
| `signs.json` | per print: ḥizb, sajdah and overline places; per rāwī: which print (`own`) | `render.marks build` | KFGQPC's prints, aligned to the spine by consonantal skeleton |
| `ruku_indopak13.json` | the rukūʿ ends: spine word, `in_surah`, `ayat`, `in_juz`, scan page and line; `known`, `corrections` | edited by hand; checked by `render.ruku check` | a 13-line Indo-Pak scan (`sources/indopak13/`, private, not in `tools/sources.tsv`) |
| `pause_indopak13.json` | the Indo-Pak print's pause signs by name: `words`, `ends`, and `differs`, the 37 places where the scan and the text it was taken from have different ones (the scan's followed; the text's at the 15 where the scan has none) | edited by hand; checked by `render.pause_signs check` | DigitalKhatt's `quran_text_indopak_15.ts`, held to the same scan |
| `pause_darussalam16.json` | where Darussalam's 16-line print has another sign than the text: `words`, `ends`, `pages` | edited by hand; checked by `render.pause_signs check` | the print's page images, read by eye |

DigitalKhatt's lines differ from KFGQPC's line data on 78 pages (§8); they are used on all 604 of the Madinah layout.

## 6. Modules

### `render/`

| File | Does |
| --- | --- |
| `madd_data.py` | where each madd rule puts its sign, per page ([packs.md, "Madd data"](packs.md#madd-data)): asks `engine/src/madd_data.rs`, which builds and checks it, for the tests |
| `madd_place.py` | asks `engine/src/madd_place.rs`, which has the stated rule per kind for which letter a sign sits on, and the letters of the squares (`SOUND`) |
| `shawahid_data.py` | the verse of al-Shāṭibiyyah or the Durrah that gives each ruling ([packs.md, "The shawāhid file"](packs.md#the-shawāhid-file)): `check` (every farsh place, every rule on every word of the site, as `engine/src/shown.rs` finds them in the build), `build` (the same, then the file) |
| `lines.py` | builds and reads `madinah15.json` (`page_rows`) |
| `numbering.py` | `count`, `ends`, `numbers` per rāwī, asked of the engine (`counts` in `engine/src/layout.rs`), so that `check` / `derive` hold to KFGQPC what the pages are drawn with |
| `marks.py` | `signs(rawi)`, `source(rawi)` from `signs.json`; `build` and `check` |
| `ruku.py` | checks `ruku_indopak13.json` |
| `pause_signs.py` | checks `pause_indopak13.json` and `pause_darussalam16.json` |
| `breaks.py`, `lines13.py`, `lines15.py`, `lines16.py` | check the line breaks of the three Indo-Pak prints: what both share, then each print's own |
| `ruku_marks.py` | `report`: the rukūʿ ends against each rāwī's āyah ends |
| `shapes.py` | HarfBuzz's shapes of every text the views draw → `build/page/shapes.json`, the parity test's reference (`font_text`, `kashida_alif`, `hamzah_join`, `drawn`) |

### `engine/src/` (the parts that make what the site reads)

| File | Does |
| --- | --- |
| `page.rs`, `layout.rs` | the page view (§3), over the committed layout data |
| `pack.rs`, `catalogue.rs` | the reading packs and the options catalogues (§4) |
| `stops.rs`, `stops/` | the stop on any word for the word card ([packs.md, "Stop data"](packs.md#stop-data)) |
| `build.rs`, `prove.rs`, `validity.rs` | `./mushaf build`: writes all of it, proves the packs, writes the test vectors |

`engine/examples/stop_references.rs` writes the stop-form reference files the web tests read.

### `web/src/`

| File | Does |
| --- | --- |
| `dress.ts` | a page of the pack made into the view drawn and the options of its layout ([From a page's pack to the view drawn](#from-a-pages-pack-to-the-view-drawn)) |
| `reader.ts` | the reader's core: the link and what is stored (`applyHash`, `saveState`), moving about, what a page is read as, drawing and drawing ahead, the free text's screens on the page, page colour, resume. It starts each part below ([§7](#the-readers-shell)) |
| `reader/` | the reader's parts, one file a feature (below). None imports `reader.ts`: what a part asks of it is handed to its `init…`, and its elements and listeners are set up by its `mount…`, in the order `reader.ts` calls them |
| `reader/book.ts` | what is read once at the start (`openBook`: font, `site.json`, the index of the readings from a data source, the layout asked for), and a reading's catalogue, packs and āyah index |
| `reader/state.ts`, `types.ts`, `dom.ts` | `state`, what changes and more than one file reads or sets; the shapes they share; the elements |
| `reader/sheet.ts`, `rawis.ts`, `goto.ts`, `card.ts`, `panel.ts`, `sets.ts`, `settings.ts`, `offline.ts` | the margin and its tabs; the rāwī picker; Go to and the bookmarks; the word card, the āyah's actions and stops; the Choices tab; saved sets; Settings; "On this device" and the credits |
| `reader/tour.ts`, `legend.ts`, `notes.ts`, `shawahid.ts`, `words.ts` | the introduction; the key; what is said of the choices over the page; the verse of a ruling; a word and a wajh drawn and named |
| `reader/scroll.ts`, `freetext.ts`, `zoom.ts`, `pinch.ts`, `keys.ts` | scrolling; free text's lines; page sizes and the `?dev` canvas; two fingers; the keyboard, the screen reader's words and the gestures |
| `web.ts`, `startup.ts` | the site's entry (`index.html`, served at `/read/`; it shows the ways to the front page and to `/about/`, which the app has not, takes up the install button (`install.ts`), reloads a tab a deploy has left without its code (`mend.ts`), and registers the service worker once the first page is drawn) and the start-up guard: `web.ts` loads `reader.ts` inside `guarded`; a failure fills `#error` with what the reader can do and Try again (`startupSaid`, `startupErrorHtml`), never a blank page. The cause, with the file's name, goes to the console, and into the box only with `?dev` |
| `app.ts` | the app's entry: opens the store of the readings over the build's own copy as the seed (`useSource`), starts the background sync and its status line, then loads `reader.ts`; all inside `guarded` (a storage the device will not open is a `StorageError` in the error box) |
| `store.ts` | the app's store: `ReadingsStore` (the sync of [packs.md](packs.md#syncing) over a bundled `Seed`: checked download of what the seed lacks, resume, switch only when complete, no network as a value) over a `FileStorage` (`IndexedDbStorage`, `CapacitorStorage`, `MemoryStorage` for tests); `syncLine`, `syncAsks` |
| `readings.ts` | the published readings: their types, `Readings` (a page's pack, madd places and stops put together from the files) and the steps the publish shares ([packs.md](packs.md#a-page-from-the-files)) |
| `source.ts` | `DataSource {index, json}`: where the reader gets the index and its files (`webSource`: the site's own `data/v6/`; the app names its own with `useSource`; `waysSource`: `data/v6-ways/` on the site) |
| `ways.ts`, `beside.ts` | the ways of a reading that has them: what a choice can stand with and which ways give it; the tree beside the twenty, opened when it is turned on, its names, the Ṭarīq switch and "Read so in" |
| `load.ts` | `fetchJson` / `fetchBytes`: a limit on the response beginning and a limit on silence in the body (a slow body that keeps moving is never cut off; a response with no body stream has a total limit of six times that), a retry for a stall or a lost connection, and a `LoadError` that says missing (404), web page where data was asked for (a 200 with the app's HTML), HTTP status, timeout, network or bad file; `during` names a start-up step; `firstThatLoads` takes the first rāwī of a list whose files load; `startupMessage` is the cause as a sentence, for the console and `?dev` |
| `edition.ts` | the settings of the edition: page layout, script, pause signs, sajdahs, stops and their sign, by pages or scrolling, free text ([§7](#the-readers-shell)): their stored values, the layouts a site.json offers, the layout a link names, and finding a word on another layout's pages |
| `notices.ts` | what the reader is told where a layout, a script or its signs could not be had |
| `version.ts` | `versionLine`: the data schema, commit and day of the index's `build`, shown at the end of the view settings |
| `pack.ts` | the resolver, as `Pack::resolve`; `pageChoice` (drops a wajh the page lacks), `changedSlots`, `canonicalJSON`, `bundleOf`, `wajhIndex` |
| `compare.ts`, `digits.ts` | the words two readers read differently on a page, and the rules that tell them apart; a number field shown in the interface's digits |
| `options.ts` | hash encode/decode, `pageKeys`, `wholeChoice`, `globalConflicts` / `globalFixes`, `citeLine` (a book's pages together) |
| `settle.ts` | the set choice against the taḥrīr (§4) |
| `shape.ts` | `Shaper` over harfbuzzjs: `shapeWord` (cluster level MONOTONE_CHARACTERS, feature ranges), glyph paths and ink bounds; it keeps up to `keep` 25,000 shaped words and lets them all go past that; the `MADINA` font config (same map and sha256 as the engine's `FONT_MAP`); the sign glyphs of our own (`SIGN_GLYPH`); `easedYa`, `KASHIDA_ALIF` |
| `layout.ts`, `layout/` | the layout, from a page view to a draw list; `layout.ts` gives the rest of the app what it imports from `layout/`, the rows below |
| `layout/types.ts` | view schema and draw list types; the word item as drawn (`drawnItem`, `verseOf`); the page's geometry (`sliceGeometry`) |
| `layout/word.ts` | `pieces`: the placement of a word and every sign of it ([How each sign is placed](#how-each-sign-is-placed)) |
| `layout/chars.ts`, `glyphs.ts` | a word's letters and marks by code point (`letterIndex`, `joinColours`); measures on a glyph's outline (`exitEnd`, `inkMeets`, `stemHead`) |
| `layout/signs.ts`, `seats.ts`, `sakt.ts`, `marks.ts` | the signs drawn for a dot or over a letter (`signForms`, `overSigns`); those on a hamzah's seat and of a stop form; the sakt's sīn; the steps that move a word's marks clear (`clearMarks`) |
| `layout/lines.ts` | runs and `fitNatural`; the pause signs in the gaps and at a line's end; neighbouring words kept clear (`inkGap`) |
| `layout/page.ts`, `margin_marks.ts` | `layoutPage` → draw list (glyphs, decorations, word boxes, legend), `hitTest`, headers; the rukūʿ marks and quarters' words of the outer margin |
| `layout/maddah.ts`, `over.ts` | what is placed on the set page: the ṭūl sign and a sign moved clear of the ink about it; the squares, the signs over a letter, the line under a letter |
| `indopak.ts` | the IndoPak script: `respell` (a word's marks written the Indo-Pak way, each code point with those it stands for), `indopakView` (a page), `moved` (a rule's ranges in the respelt word) ([The IndoPak script](#the-indopak-script)) |
| `sajdahs.ts` | whose count of the sajdahs is marked: `withSajdahs` (a page's own signs and lines taken out and the madhhab's put in), `wordWithSajdah` for one word |
| `pausesigns.ts`, `pause_table.ts`, `pause_print16.ts`, `pause_shapes.ts` | the pause signs shown in place of the text's own (`signsShown`): `withPauseSigns` (a page's own signs taken out and the Indo-Pak table's put in), `signsBefore`, and `withPrintSigns`, `printBefore` for the 16-line print's; the two tables, each loaded only when its pages are shown; the Indo-Pak signs' outlines, written by `scripts/pause_shapes.ts` ([The Indo-Pak pause signs](#the-indo-pak-pause-signs)) |
| `justify.ts` | port of DigitalKhatt's `just.service.ts` (MIT, be4e771) with marked DEVIATIONs; `fitMadina` (default), `fitDigitalKhatt`, `madinaGeometry`, `fitWidth` ([Justification](#justification)) |
| `optical.ts` | `opticalOffsets`: each gap of a line a little wider or narrower by the white its two words' ink leaves; a line's offsets add up to nothing |
| `setting.ts` | the page's setting: `pagePitch`, `readerGeometry`, `lineNeeds`, `lineShifts`, `layoutSpaced` (what the reader calls in place of `layoutPage`) |
| `paint.ts` | draw list → SVG string (`toSVG`) or Canvas 2D (`toCanvas`) |
| `style.ts` | `SLICE_STYLE`: colours per category prefix (provisional), bar, overline, header, rukūʿ geometry |
| `mono.ts` | `monoStyle`: the page in black and white, a line under each letter that has a colour on paper; `monoSample`: the Key's sample of each entry there |
| `night.ts` | `nightStyle`: the marks' colours for a dark page, from the day's (same hue, lighter until 7:1 on the ground); `PAPER`, `contrast` |
| `theme.ts` | the page colour: the setting, the theme it gives, `theme-color`, the colours of the boxes drawn over the page; whether anything is to move (`still`) |
| `labels.ts`, `labels_said.ts` | `catalogueLabeller`: legend text and bar names (tooltips) from the published catalogue's labels, never an id; `FEATURE_LABELS`. In English, as the checks of every page take it; `labels_said.ts` makes the reader's, in the interface's language, and the words for a farsh form and its feature |
| `madd.ts`, `madd_shapes.ts`, `outline.ts` | the madd signs and squares: `maddView` rewrites a resolved view's graded madd places by their length; `madd_shapes.ts` draws the ṭūl sign; `outline.ts` the distance between two glyphs' outlines ([Madd signs](#madd-signs-and-the-squares)) |
| `madd_reader.ts` | the madd step of the reader's path (`dress.ts` calls it): `maddShown` (the view drawn and the options added to `layoutPage`'s, from a page's `MaddSide`), `maddBarSlots` and `squareSlots` (the words that had a madd bar and those with a square, words that have a mark), the key's lines (`KEY_SIGNS`, `KEY_SQUARES`, `lengthNames`: the catalogue's own length names) |
| `stops.ts` | the stop on a word: the types of a page's stops (`StopRow`, `StopBundle`, `StopPage`), `stopForms` (default first), `stopValues` and `chosenValue` (the word's own option at a stop), `stopItems`, `stopBlockers` (an option of the reader's that changes a redrawn word), `composed`, `stoppedView` |
| `stopgroups.ts` | the ways to stop on a word in their groups for the card: `stopGroups` (by ruling, `RULE` and `RULING`), `eachAlone` |
| `shawahid.ts` | the verse of a ruling: `shahidOf` (an uṣūl rule), `farshShahid` (a farsh word), `formRules` (the rules behind a stop's forms), `shahidLine`; the same lookup as `render/shawahid_data.py`, both held to `tests/fixtures/shawahid_cases.json` |
| `ruwat.ts` | the reader tab's twenty ruwāt from `mushaf_core/ruwat.py` and `data/readers.yaml` (read as text), the Latin names, `ruwatProblems`; run by `assets.mjs` |
| `nav.ts` | `ayahStarts` (the page each āyah starts on, from page views), `ayahIndexProblems`, `ayahPage`, `noSuchAyah` (an āyah past the count); the sūrah search (`foldName`, `foldArabic`, `matchSurahs`); the sūrah a page is named after (`surahOfPage`); `placeAsked` and `surahPlaces` (the choices' filter by place, a number's or a named sūrah's); `carriedWord` (the word the place is kept by between layouts) |
| `publish.ts` | `reduceCite`, `slimCatalogue`, `publicLabel`, `assertNoBookText`, `assertPublic` |
| `fontlicence.ts` | the font's licence file from its name table |
| `ayat.ts` | the āyāt of a drawn page in the rāwī's own numbering (`ayatOf`, `ayahAt`, `wordsOfAyah`), and `runsOf`: a run of words as one box a line |
| `device.ts`, `backup.ts`, `offline.ts` | the Settings tab's "On this device": everything asked of the service worker to be kept (`keepAll`), and the copy of the bookmarks and sets (`copyOf`, `readCopy`, `withCopy`) |
| `send.ts` | a text or a file handed to the share sheet: the app's Share plugin, else the browser's |
| `credits.ts` | whose work is in the muṣḥaf and under what licence: the one list, whole in the Settings tab, with the privacy page and the address to write to under it; at `/about/` without the lines that page says itself (ours, and the books). A line's sentence of what it is there for is optional; Noto Sans Arabic has none yet |
| `bookmarks.ts`, `sets.ts` | the bookmarks, and the saved sets of choices, as kept in `localStorage`: read back whatever is there, added to, taken from. `sets.ts` also reads a link's choices beside the reader's own (`lentChoices`, `knownChoices`) and says which view boxes are ticked (`shownBoxes`) |
| `name.ts` | the name in both languages, the site's address (`SITE`), the address to write to (`CONTACT`) and the mail link of a report (`mailUrl`) |
| `search.ts` | the search of the text: `searchText` (written by `assets.mjs`), letters folded to their skeleton, whole words first, then words near them |
| `hizb.ts` | the 240 quarters of the ḥizb and where each begins; `quarterOn` a page |
| `juzquarters.ts`, `margin_words.ts` | the 30 juzʾ in four parts, as an Indo-Pak print has them: the table of `site.json`, the part a page is in, the running head, Go to's list and the margin's words; their outlines in Amiri Bold, written by `scripts/margin_words.ts` |
| `stopmarks.ts` | `wordsToMark` (the words whose stop has a name or several ways, or gives an imālah the joined word has not: `imalaAtStop`) and `stopMarks`, the triangle under each, clear of other ink and never reading as the next line's |
| `free.ts` | free text: its settings, its geometry, the printed pages' words broken into lines of the reader's own (`pageLines`), and the screens those fill (`screenFrom`, `screenBefore`) |
| `scroller.ts` | continuous scrolling: which pages are made, where each stands, and what is being read; no DOM |
| `share.ts` | an āyah as text with a link (`/read/#…`; the old `/#…` still opens), and the form for a mistake; `useLinkSite` gives the apps the site's address |
| `standard.ts` | the words in standard Unicode for text that leaves the app (`standardText`): the code points the page's font uses for other marks (`engine/src/layout.rs` `FONT_MAP`) put back where Unicode has them; the line over a sajdah's words, which has no character, left out |
| `landing.ts`, `site_lang.ts` | the landing page's choices (a cell that is not read says why when pressed, with the app's words and pages), the words a press changes, which it frames for a moment, and the reader pressed, kept under `al-mushaf:picked:v1` for the first opening to propose (`landing.html` reads whole without it); its install buttons, and the service worker once the site is installed from it (`registerWorker`, in the web build alone: the front page registers none otherwise), so that the installed site opens with no connection from its first start; the language pressed on it or on `/about/`, kept for the app |
| `install.ts` | installing the site from the page, on the front page and in the app page's Settings, never in the app: which way a browser has (`wayToInstall`: its own prompt, the steps on iPhone and iPad, or none, as when the page runs installed), and the wiring of the `[data-install]` buttons, their `[data-install-steps]` lines and the `[data-install-box]` around them, all `hidden` as written (`wireInstall`). It imports nothing |
| `lang.ts` | the two languages, which one a visitor gets, and the address of the site's two pages in each |
| `tour.ts`, `tour_view.ts` | the first opening ([§7](#the-readers-shell)): its states and what its third step says of a press, with no DOM; the HTML of each step |
| `flash.ts`, `opening.ts` | the words a choice changed, marked for 1.2 s, with no DOM (`reader/flash.ts` holds each page as it read before the press and draws the boxes); the bar under the mark while the first page is on its way: which of its five parts are in |
| `i18n.ts`, `ar.ts`, `ar_terms.ts` | the interface in English or Arabic: `t` and its sentences (`ar.ts`, by their English), `named` for what the data names in both languages, `term` for what it names in English alone (`ar_terms.ts`), `translate` for the markup |
| `a11y.ts`, `link.ts`, `card.ts` | the screen reader's text layer and the words as one tab stop; the notice for a link naming an unknown rāwī; where the word card says a word is |
| `roving.ts` | one tab stop for a group of controls and the arrow keys within it (`rove`, `stepTo`, `wireToolbars`) |
| `turn.ts`, `turner.ts`, `prepared.ts` | a turn's arithmetic; the slide of the page and its neighbour, one turn at a time; what a drawn page depends on, as one key, and the three drawn last or ahead |
| `margin.ts` | the margin's states and rules, with no DOM: which tab or the card shows, what takes the whole height, what a tap on the page does, how far the page is scrolled and where it is cut over an open margin, who takes the arrow keys, Go to's fields under a turn |
| `letters.ts` | the letter and outline of each imam and rāwī (al-Shāṭibiyyah 45, al-Durrah 8) and the seal drawn from them |
| `books.ts` | the name, in both languages, of each book a page is cited from, by the data's slug; and the bibliography of the twenty (`WORKS`), at `/about/` and in the credits |
| `backstack.ts`, `screen.ts`, `sheetdrag.ts`, `wake.ts` | Back closes the margin or the card; which screen is a phone, and the width a page opens at; the margin dragged down; the screen kept on |
| `mend.ts` | a lazy import that failed (`vite:preloadError`, wired by `web.ts`; never the app) reloads the page once: not offline, not where the site does not answer, not again until a start in which nothing failed. No DOM |
| `sw.ts`, `sw.register.ts`, `prefetch.ts` | the site offline (the service worker, [deploy.md](deploy.md)): its shell is the site's public pages with what they need to start, and the licence texts; the words of the pages beside the one read, fetched when idle |

### `web/scripts/`

| File | Does |
| --- | --- |
| `assets.mjs` | publishes `web/public/` (§7): `data/v6/` and `data/v6-ways/` from `build/`, `site.json` and the āyah indexes, and last draws `landing/` there |
| `landing.ts`, `og.ts`, `og_name.ts` | the landing page's pictures, each picture's words with their boxes and what they read (set into the page, for the frames), the three pressable words' cards, and the link-preview picture (`landing.ts`), its painter (`og.ts`) and the name's outlines for it (`og_name.ts`) |
| `drawn.ts` | the page as the reader draws it, from Node (`drawn`: the published readings of `web/public/`, dressed and set as the reader does); the landing page's pictures and the words of `/decisions/` are drawn through it. Not in `node.ts`, which the checks of the packs import |
| `landing_html.ts`, `landing_ar.ts` | fills the open places of `landing.html`, `about.html`, `privacy.html` and the link-preview part of `index.html` at build, and makes the first three in Arabic (`arabicPage`); the script that sets their page colour before the first paint is taken from `index.html`'s own (`themeScript`), so the three follow the colour chosen in the app; its sentences, by their English, and what the privacy page says of analytics and cookies (`ANALYTICS`) |
| `shelve_all.ts`, `shelve.ts` | `data/v6/`'s words, stops and pages from the build: the parts, then each layout's page files, every page put together again as a reader gets it and held to the built one ([packs.md](packs.md#checking)) |
| `shelve_cache.ts` | the publish's pass kept between runs (`build/cache/web/assets/`): a job whose inputs, runtime modules and node version are as they were is not done again; off with `WEB_NO_CACHE` or on CI |
| `pool.ts` | jobs on worker threads (`WEB_JOBS`, at most 7) |
| `data_tree.ts` | files named by content (`named`, `put`), the folder held to its index (`dataTreeProblems`), its `_headers` lines (`dataHeaders`) |
| `built.ts` | what the publish takes from the build: `cleanBundle` and `cleanStops` (cites reduced to book and page, no book text, no working note), `baseProblems` and `maddBaseProblems` (each page's stops and madd places made against that pack page) |
| `site_files.ts` | `404.html`, `sitemap.xml`, `robots.txt`, the `_headers` lines (assets, the unlisted page, the security headers with the hashes of the pages' own scripts, `noindex` on the pages.dev hosts), what `/read/` preloads, the fields of a layout's data a bundle carries (`APP_FIELDS`), the build stamp, the layouts |
| `assets_from_site.mjs` | takes the data for the app build from a built site: a folder (`--dir`, the iOS run) or the live one (`npm run build:app:site`) |
| `test.ts` | `npm test`: the corpus checks, then the test files; `--part k/n` |
| `sw_proof.ts`, `sw_proof_chrome.ts` | `npm run sw-proof`: the built `sw.js` of `web/dist` in a headless Chrome, offline and across a second build (`--self-test`: broken builds caught), and the client of the DevTools protocol it drives Chrome with ([deploy.md](deploy.md)); run by CI, not by `npm test` |
| `node.ts` | Node helpers: font, views and shapes from `sources/` and `build/`, the published readings from `web/public/` |
| `render.ts` | `npm run render`: a view to SVG or PNG with no browser |
| `indopak_text.ts` | DigitalKhatt's IndoPak text word by word against Ḥafṣ's slots, for the test; run by itself it writes `build/indopak_letters.md`, the words whose letters that text writes in another way |
| `pause_shapes.ts` | writes `src/pause_shapes.ts`, the outlines of the Indo-Pak pause signs, from the IndoPak script's font |
| `margin_words.ts` | writes `src/margin_words.ts`, the outlines of the margin's words, drawn out as the 13-line print draws them, from `Amiri-Bold.ttf` of the Amiri 1.002 release, which is not in the repository (its path as the argument, or among the user's fonts; another file is refused by its sha256) |
| `icons.ts` | draws the site's and the apps' icons and splash (tracked in `web/icons/` and `mobile/resources/`), and a browser tab's, `tab-2.svg` and `favicon.ico`: a browser keeps that one by its address, so another mark needs another name |
| `mark_pen.py` | draws the mark with FontForge's pen and writes `src/mark.ts`; run by hand, when the mark changes, and `icons.ts` after it |
| `madd_collisions.ts` | the ṭūl sign, or with `--signs lin` the sign on a līn letter, or with `--signs squares` the squares, or with `--signs tawassut` the ordinary maddah, against other ink over every page of a rāwī as the reader draws it (`--sample N`, `--jobs J`, `--worst K`; `--stops ends`, `signs` or `firm` for pages with their stops drawn; `--lengths` for both signs at every length the rāwī can choose); exit 1 where a sign touches, or a letter has no square or more than one |
| `mark_overlaps.ts` | bars, labels and legend entries against each other and the text, over every pack page, with the default choice and a worst case (`--ruwat`, `--list`) |
| `pause_collisions.ts` | pause signs nearer than half their clearance to another glyph, over every page view (`--list`, `--min UNITS`) |

### `web/test/` (`npm test`)

The corpus checks (`corpus.ts`, `corpus_units.ts` with the units of `units/`, each with a cache of its own, `view_checks.ts`, `pack_checks.ts`, `sections.ts`,
`corpus_worker.ts`) run over every page view, shape and rāwī and the madd signs of the built pages, once, on up to 7 workers,
before the test files, which read the totals. A unit names the test files that read it and what it costs, and `parts.ts` makes of
them the parts CI runs at the same time, balanced by those costs: a new test file needs no entry (one that takes seconds has its cost in `parts.ts`), a new unit does. An item whose bytes are those it passed under is not checked again (`build/cache/web/`; a failure is never kept). A change to
a module the checks import, directly or through others (`importsOf` in `corpus.ts`), to a font or to HarfBuzz checks all; one to
the rest of `web/src` (`reader.ts` and `reader/`, the word card, the interface's sentences and their Arabic) or to a test file checks none again. `loads.ts` records what node loads and
reads for an item of each kind, and `corpus.test.ts` fails where the key lacks one of those files. CI keeps no cache: it checks
every item on each push. Every check has a broken input it must catch.

| Files | Check |
| --- | --- |
| `corpus.test.ts`, `parts.test.ts` | that cache and those checks; that the parts are all of the checks, each once |
| `budget.test.ts` | what a test may cost (`budget.ts`, `slow.txt`; [checks.md](checks.md#what-a-new-test-may-cost)) |
| `parity.test.ts` | harfbuzzjs against Python HarfBuzz's shapes of every view text, glyph for glyph; the font's sha256 |
| `layout.test.ts` | layout invariants over every exported view (a differing rule of a word colours it or lies under a later one's colour, `undrawn`; every differing rule of the view is then shown by a letter, a sign, a bar or the line under a shared letter, `unshown`); the tas-hīl dot against the committed reference `dot_reference.json` |
| `indopak.test.ts` (+ `indopak_checks.ts`) | the IndoPak script: Ḥafṣ against the Indo-Pak text word by word, every exception named; every page of every rāwī laid out in it with the checks of `layout.test.ts`, his letters kept, no letter with signs that never stand together, no sign on another, a maddah on every letter read with ṭūl, the iqlāb's marks under a last jīm or ḥāʾ |
| `lines.test.ts` | the pages of the three Indo-Pak prints in both scripts, with the same checks: every page of Ḥafṣ and, of the other nineteen, each page in a fifth of them |
| `pause_signs.test.ts`, `pause_lines.test.ts` (+ `pause_checks.ts`) | the Indo-Pak pause signs: every page of Ḥafṣ and a fifth of the other nineteen's, on the Madinah print's pages in the Madinah script and on the three Indo-Pak prints' in the IndoPak one: the table's signs, each once and in its place, on no letter, the lines full; Ḥafṣ's words written with them as the Indo-Pak text writes them; the outlines against the font; the 16-line print's signs on its pages, at each place of their table and no other |
| `justify.test.ts` | justification invariants on a fixed sample |
| `setting.test.ts` | the pitch of real screens, word spaces even from line to line, and over every page view no line nearer to the next than `LINE_CLEAR` |
| `pause_gap.test.ts`, `marks_layout.test.ts` | pause signs in the gap, clear of other ink; bars, labels and legend cells without overlap. On a sample of pages, not all |
| `outline.test.ts` | the distance between two outlines (`src/outline.ts`), which passes over far segments, against measuring every one |
| `pack.test.ts` (+ `packs.ts`) | `resolve` against every rāwī's vectors |
| `global.test.ts`, `settle.test.ts`, `reading.test.ts` | the whole-muṣḥaf choice, the settled choice and the whole-reading relations (§4) |
| `shelve_cache.test.ts` | the publish's cache: a changed input, a changed module and a damaged entry are each done again |
| `data_tree.test.ts`, `shelve.test.ts`, `source.test.ts`, `store.test.ts`, `assets_from_site.test.ts`, `startup.test.ts`, `site_files.test.ts`, `sw.test.ts`, `prefetch.test.ts` | the published folder against its index, names by content, `_headers`; the publish's proof with faults put in; a page put together from the files, a failed fetch tried again; the app's store against an in-memory storage, a fake site and a fake seed (wrong bytes, cut-off and stalled downloads, no network, a changed index, a new seed); the app build's data taken from a site; load errors and the error box; `404.html`, the build stamp; the service worker and prefetch |
| `round_zero.test.ts`, `eased_ya.test.ts`, `waw_dot.test.ts`, `seat.test.ts`, `seat_small.test.ts`, `stop_signs.test.ts`, `sign_forms.test.ts`, `sign_values.test.ts` | the zeros, the tas-hīl dot on each kind of seat, the small letters on a kept seat, imālah, taqlīl and diamond signs ([How each sign is placed](#how-each-sign-is-placed)) |
| `sajdahs.test.ts` (+ `sajdah_checks.ts`) | whose sajdahs are marked: the data against the prints and the schools' numbers, every rāwī on every layout under each count, the signs drawn in both scripts (the pages are the corpus unit `sajdahs`), and the empty sign |
| `stopset.test.ts` | the stops drawn unasked: which signs allow one, many stops put together on a page, the pages they change most through the checks of the joined ones |
| `over_signs.test.ts` (+ `tanwin_checks.ts`) | the sīn of a sakt, the empty diamond of ishmām and ikhtilās, the small ḍammah on a tanwīn: on every page once and clear, on the right letter, gone at a stop with the hamzah or the tanwīn |
| `sakt_sign.test.ts`, `kashida_alif.test.ts`, `kashida_small.test.ts`, `hamzah_join.test.ts`, `farsh_join.test.ts`, `farsh_names.test.ts`, `overline.test.ts`, `ruku.test.ts` (+ `ruku_checks.ts`), `header.test.ts` | the sakt sīn; the stretched tatweel; a kashida of the word's own; a hamzah on a join; farsh letters and the joining stroke; farsh choices by group key; the sajdah line; rukūʿ marks (text unchanged on and off, placement, no collisions); every sūrah name inside its cartouche |
| `dress.test.ts` (+ `dressed.ts`) | a page is put together by `src/dress.ts` and nothing else; a test's built view written as the reader writes it |
| `madd.test.ts`, `madd_data.test.ts`, `madd_reader.test.ts`, `madd_collisions.test.ts`, `madd_lengths.test.ts` (+ `madd_built.ts`) | the madd signs on the built data (skipped where not built): forms and shapes, what the publish refuses, the reader's path, and the pages clear |
| `colours.test.ts`, `night.test.ts`, `mono.test.ts`, `theme.test.ts` | by day every mark's colour has 3:1 or more on the white page and no two are alike; at night 7:1; in black and white no hue, and a line under every letter that has a colour on paper; `index.html`'s head script, text contrast and the page's marks against `tokens.css` |
| `tokens.test.ts` | `app.css` and `index.html` name no colour of their own and no old variable; each face of `tokens.css` is in `src/fonts/` and has its licence, a bold its face's; the interface's Arabic has one face, next after Commissioner in `--ui`, fetched only where there is Arabic to set, and not for the other language's name on an English page of the site |
| `credits.test.ts` | every package, font and licence of the builds has a line, and none is of something gone; each licence linked names its holder; the lists in both languages, and the phone app's shell in the app alone; a credit with no sentence leaves nothing empty |
| `nav.test.ts`, `options.test.ts`, `link.test.ts`, `card.test.ts`, `labels.test.ts`, `shawahid.test.ts`, `stopgroups.test.ts`, `a11y.test.ts`, `fontlicence.test.ts`, `icons.test.ts` | the twenty ruwāt, the āyah index (Ḥafṣ's equals KFGQPC's page at every āyah) and the sūrah search; hash round trip, cite sanitiser and cite line; the unknown-rāwī notice; the card's place line; legend labels; the verse of a ruling (cases shared with Python); every stop's ways each in one group, named as the data names it; the screen reader's text layer; the font's licence; the icons |
| `standard.test.ts`, `keyboard.test.ts` | every entry of `FONT_MAP` decided, and no letter changed in the words of two sūrahs for every rāwī; the tab stops, the arrow keys and the focus wiring of the reader |
| `free.test.ts`, `scroller.test.ts` | free text: no word lost or doubled in the lines or from screen to screen, on and back the same screens; the scroller on a fake view: no gap between pages, nothing being read moved |
| `turn.test.ts`, `prepared.test.ts`, `backstack.test.ts`, `wake.test.ts`, `screen.test.ts`, `margin.test.ts` | the reader's feel, with fake boxes, timers, history and wake lock; phone or wide screen and the width a page opens at; the margin's states, taps and cut |
| `tour.test.ts` | the first opening: its steps, and that its word, its two choices, its count and what step 3 says of each press are what the built data gives; that it reads the reader pressed on the front page under the key the front page keeps it |
| `flash.test.ts`, `opening.test.ts` | the words a choice changed and how long they are marked; the opening's bar only goes forward, a part counting once |
| `compare.test.ts`, `digits.test.ts` | what Compare lists, on stored views and (in the pass over the pages) on every page beside Ḥafṣ; the number fields' digits |
| `install.test.ts` | installing from the page: the way each browser has, none once installed; what a press, the browser's event and the install do to the buttons, against a stand-in browser; every button and line of steps of `landing.html` and `index.html` `hidden` as written, and the front page's line on the apps to come, in both languages; that the app's entry reaches nothing of `install.ts`, and the front page registers the worker only after an install |
| `mend.test.ts` | a tab left without its code by a deploy: one reload, not a second until a start with nothing failed, none offline, unanswered or without storage; that `web.ts` wires it before the reader's code is asked for, and the app's entry reaches nothing of `mend.ts` |
| `routes.test.ts`, `landing.test.ts` | the site's pages: old links, a stored place, an installed app and the addresses; the reader's ways to the front page; the landing page's pictures and link preview, that the books and names are on `/about/` alone and no count of rulings on either, that the bibliography is whole, that no page links to a working file of the repository or names the readings beside the twenty, and the script of each layout's page; that the Arabic pages are Arabic throughout, and which language `/` opens in; that on a wide and short window the opening's page stays in view beside the letters, that from 1,240 px the Arabic heading is set smaller, and that the other language's name is 44 px to press |
| `reader_shell.test.ts` | a link's choices beside the reader's own, the view's boxes, the rāwī read where one cannot be loaded, the singular of "differs", and that the reader is wired to these |
| `site_pages.test.ts` | `/read/`'s head and preloads, the sitemap, the content policy's hashes, the `noindex` hosts, what stands before the first page, the screen's insets, forced colours, the fields a bundle carries, the privacy page and the address in the credits, the manifest |
| `letters.test.ts`, `books.test.ts`, `i18n.test.ts` | the imams' letters and seals; every book the published files cite has its name; every sentence of the interface has its Arabic |

Python tests of this path: `tests/test_lines.py`, `test_marks.py`, `test_numbering.py`, `test_ruku.py`, `test_pause_signs.py`,
`test_shapes.py`, `test_madd_data.py`, `test_madd_place.py`, `test_shawahid_data.py` (run with
`python3 tools/test.py`). Engine tests of it: `page.rs`, `page_keys.rs`, `pack.rs`, `proof.rs`, `stop_data.rs`, `madd_data.rs` in
`engine/tests/` (`cargo test --release` in `engine/`).

### How each sign is placed

The page view says what is marked; the layout (`web/src/layout/`: `pieces` and `layoutPage`) says where the ink goes. The named
constants are in `layout/` unless said otherwise, in font units (1000 to the em). Where a check below has a broken
input, it is usually the placement the font or an earlier constant gives. What measures a drawn word or page is the tests'
and is in no bundle of the app: `web/test/faults.ts` (`saktFault`, `seatFault`, `seatSmallFault`, `wawFault`, `signFaults`),
`pause_hits.ts` (`pauseCollisions`), `madd_check.ts` (`clearance`: a sign against all other ink by outline) and
`marks_check.ts` (`markOverlaps`: labels, bars, legend entries and glyph ink against each other); the scripts that count
over every page import them from there.

#### Colours and letters

A rule's letters (`marks`, rules with `differs`) take the rule's colour, a farsh word's `diff` letters the farsh colour
(a rule's colour wins where both fall; where two differing rules mark one letter, the last mark's colour shows). A rule
that then shows nowhere else on the page, on no letter, sign or bar, has a short line under that letter in its colour;
in black and white the letter has its line already and takes a second one under it (`layout/shared.ts`; a word's bar
that the line would meet moves under it, and the Key says what it is on a page that has one). The word card draws its
word in ink, with no colours, and names every rule. A
coloured letter also colours its entry stroke: in DigitalKhatt's font the stroke into a letter belongs to the glyph
before it (each glyph carries its exit at its left end, lengthened there by the kashida features), so `exitEnd` measures
that glyph's connector on its outline (the thin baseline run from its origin, ending where the cut thickens past 100
units or rises past 130) and that part is drawn again in the letter's colour (`DrawGlyph.join`, clipped in both
painters). Only between letters that join (`joinColours`). Limits taken from the printed muṣḥafs (Abū Jaʿfar pp. 236,
247): no stroke into an alif, a final yāʾ with its whole head (`yaHeadEnd`), and the dots of the letter before in that
letter's colour. MuPDF ignores SVG clip paths, so `npm run render -- --png` prefers `rsvg-convert`.

#### Bars and the key

The prints write nothing under a word: they key their colours on their own pages after 604 (an underline, where they
draw one, points to a margin note). So the page writes no text under a word either: a rule that differs but placed no
letter is a bar in its colour, and its name (the catalogue's label) is in the legend, the word card and the bar's SVG
tooltip.

- **Bars.** Each stops `style.bar.inset` (5 px, at most a fifth of the word) short of both ends of its word, so the bars
  of neighbouring words stand at least 10 px apart; a further bar on the same word is `step` 6 px lower; a word whose
  ink reaches below the bars' level (`offset` 620 units) has its bars 2 px under that ink.
- **Legend.** Measured cells that wrap (`legendCells`: each entry as wide as its text at `TEXT_W` 0.6 × 12 px a
  character, an upper bound for the sans-serif face; as many rows as it needs). The reader draws none in the page
  (`legend: false`) and writes `DrawList.legend` as an HTML list under it, where the browser wraps it at any width (on a
  phone the page is drawn at about a third of its size, and text inside it would be unreadable). `npm run render` and
  the canvas painter draw the cells.
- **Check.** `markOverlaps` (`web/test/marks_check.ts`): a label under a word over another label, a bar or a glyph's ink; legend
  entries over each other; bars of different words on one level closer than `BAR_GAP` 6 px; a bar over a glyph's ink, by
  outline.

#### Pause signs

The sign follows its word, between the words: it is not on the last letter and does not belong to it (the maintainer,
2026-12-30). `PAUSE_SIGN`, `pauseFloor`, `placePause`.

- **Where.** Its own glyph at the font's size, its foot `foot` 850 units up (the alif is 783 high; the font and the
  prints raise the sign about there over the last letter), centred between the two words' ink over the baseline, and
  `clear` 80 units sideways from every glyph of either word that reaches above `reach` 200 units (so only a low tail or
  a mark under the line may run under it).
- **The gap.** `lineRuns` gives the word's run `gapMin` (`pauseFloor`: the sign's width and twice `clear`, less the
  white each word has there at its edge). The default fit starts that gap at its floor and never tightens it below
  (`JustifyOptions.pauseGap`, a DEVIATION), so it is not the first to shrink; `fitNatural` and `naturalWidth` use the
  floor too. Before an āyah end or a ḥizb sign the same holds (the āyah end is tall: its gap widens).
- **A line's end.** The same: the sign follows its word at the same height, `clear` sideways from the word's ink there, and
  the line is fitted to its width less that room (`tailRoom`, `DrawLine.tail`; `LINE_END_PAUSE`), so nothing is past the
  text's edge. Where the word has a sakt the room is past its sīn too (`sinLeft`): the sīn stays over its letter and does
  not move back toward the sign. Khalaf's, as at 30:21:14 (Madinah p. 406) and 16:71:19 (16-line p. 248).
- **No sign before an āyah end.** The text's signs are those of the Kūfī count's print. Where the rāwī's own count ends an
  āyah on the word, none is drawn there and the gap before the circle is the ordinary one (`withoutEndSigns`; `END_SIGNS`):
  Warsh's 2:255:7 (p. 42), Qunbul's 2:219:17 (p. 34). So also for the 16-line print's signs. A sign before a ḥizb sign with
  no āyah end stays. The Indo-Pak set's sign there stands over the circle ([below](#the-indo-pak-pause-signs)).
- **Ṣilah, sakt.** al-Bazzī's sign before his ṣilah (`at` before U+06E6) goes after the whole word; the ṣilah pad and
  the floor are one gap (the larger). The sakt sīn stays in the word; in a gap the pause sign keeps `clear` from it sideways.
- **DigitalKhatt's fit** keeps the sign in the word (`fitDigitalKhatt.pause` "word": its text writes it there, and its
  gaps stay one width); so does a custom `--fit` without `"pauseGap": true`. `LayoutOptions.pause` or `npm run render --
  --pause word` force either. The shaping parity test shapes the view's words with the sign in them.
- **Check.** `pauseCollisions`: every sign's ink box at least 40 units from every other glyph's box. At a line's end,
  in the pass over the pages: after the word, at its height, inside the text's edge (`view_checks.ts` `line_end`).

#### The Indo-Pak pause signs

The reader's second set (`Pause.set`; `INDOPAK_PAUSE`, `tailRoom`, `rowOver`), as the 13-line print sets them. What was decided is in
[decisions.md](decisions.md), "Both sets of pause signs".

- **Which.** `withPauseSigns` takes a page's own signs out and puts the table's in, last of all but for the IndoPak spelling, so
  neither the engine nor the packs know of them: one table by spine word, the same for every rāwī, like the rukūʿ marks, but for
  the word saktah, which only Ḥafṣ's pages have (`hafs_only`). The
  rāwī's own page says where they stand: over the circle where his count ends an āyah after the word, else after the word.
- **After a word** they stand low, their foot 220 units up, `clear` 80 units sideways from both words' ink from `under` 60 units
  below that foot; several stand in a column, the lowest first in the data. The gap has a floor, as above.
- **A line's end.** The sign stays after the word: the line is fitted to its width less `tailRoom` (`DrawLine.tail`).
- **Over a circle** several stand in a row, the first at the right, `over` 60 units above it; where a row is wider than the circle the
  gaps beside it keep it off the next words. With the rukūʿ marks on, the small ع stands at their left (12 places).
- **Shapes.** The Madinah font has only some of these signs, so all are drawn from the outlines of the IndoPak font, in
  either script (`pause_shapes.ts`, 9 kB, in place of a font of 2.6 MB). A column or a row is one glyph of our own
  (`pauseGroupGlyph`), so every measure of ink sees it whole.
- **Check.** `pause_checks.ts`: no sign's box within 20 units of a letter's of its line.

#### The 16-line print's pause signs

On the 16-line pages the Madinah set is Darussalam's print's ([decisions.md](decisions.md), "The 16-line pages").
`withPrintSigns` changes only the places of `pause_darussalam16.json`: a sign after a word is the app's own and stands as the
text's do, so none is drawn where the rāwī's count ends an āyah on the word; a mīm of `ends` stands over the circle as the Indo-Pak signs do, in the
app's own glyph, or after the word where the count has no circle. The stops at the signs, the IndoPak spelling (`printBefore` for the
word before the page) and the stop forms go by them. Not in free text, which is no print's page, nor with the IndoPak set, which
stays the 13-line print's. The table is read when such a page is first shown with the Madinah set; without it the page has the
text's signs, with one line. Test: `web/test/pause_signs.test.ts`.

#### The sakt sīn

`SAKT`, `placeSakt`, `saktFault`; Ḥafṣ's U+06DC and Abū Jaʿfar's openings. U+06DC that the font leaves on the baseline,
over a maddah or a bare letter, is set centred over its own letter at `scale` 0.7, `gap` 45 above the letter's marks,
`clear` 90 from any other letter's sign and `pauseClear` 120 from the pause sign, which stands to the left level with
the highest sīn. Where two would come closer, the join gets a tatweel, or an unjoined letter `step` 40 of space: a sign
is never moved off its letter. Only where the code point sits, no rule. A sīn the font anchors itself is left alone
(`web/test/sakt_sign.test.ts`).

#### The tas-hīl dot and the other signs on a seat

- **The small alif with the dot** (`SEAT`, `seatLetters`, `seatFault`). HarfBuzz sorts a letter's marks by combining
  class (U+0670, 35, before U+06EC, 230), so swapping the two in the text changes nothing; and the font makes the small
  alif after a non-joining letter a spacing glyph and anchors U+06EC on it, which hides the small alif. So such a letter
  is shaped in one order: on an alif as alif, U+06EC, CGJ, U+0670, which puts the dot over the alif and the small alif
  after it; on another letter (a rāʾ, as at 6:40:2) the small alif's glyph is set on the line and the dot centred `gap`
  90 above it, moving by up to `move` 120 to keep `clear` 20 (`web/test/seat.test.ts`, over every exported view).
- **Over an alif** (`ALIF_DOT`). The font anchors the dot over an alif that stands alone, but at the foot of one joined
  to the letter before and of lām-alif's. Such a dot is set on the hamzah's place; where the letter also carries a small
  alif it stays over the stem head.
- **The hamzah's place** (`HAMZAH_PLACE`, `fullHamzah`). For the dot over a wāw or an alif seat, and the small wāw or
  yāʾ on a kept seat: the font shapes the same word with its full hamzah on that seat (أ ؤ ئ) and the sign's ink is
  centred on that hamzah's, on the seat's head and low, as the prints set the hamzah (muṣḥaf p. 111 line 1). Where it
  then comes within `clear` 25 of other ink (or `seat` 10 of its seat), it is drawn at `shrink` 0.85, then moved by up
  to `nudge` 30 units, never lifted over a maddah or a ḍammah, and last given room on the line: after its seat for a
  later letter, after the letter before where that one joins nothing on its left. The seat's own vowel over its hamzah
  (لِأُمِّهِ) is raised over the sign.
- **Small wāw or yāʾ on a kept seat** (`seatSmalls`, `seatSmallFault`). The font anchors U+06E7 after a wāw on the next
  letter and U+08F3 on a yāʾ's tooth against the alif before it; both go to the hamzah's place. HarfBuzz can merge the
  small letter's cluster into the vowel before it (بِاَۧسۡمَآ): it is then found by its glyph on its letter.
- **Under a yāʾ seat.** The font sets U+06EC on the baseline after the yāʾ, over the next letter, so `easedYa`
  (`shape.ts`; `font_text` in `render/shapes.py`) gives the font ى + U+065C, its low dot. It is lowered under a kasrah
  or a letter's dot within `clear` 30 (`YA_DOT`: بَارِي۬كُمۡ, بِغَاي۬بِينَ).
- **Below an alif** (`DOT_BELOW`). A kasr hamzah's tas-hīl in a stop form is U+065C, which the font sets right of the
  alif, under the letter before; it is centred under the alif. Where the wāw's tail before it (وَاٜبۡرَٰهِيمَ, وَاٜذَا)
  comes within `clear` 25, the dot is lowered until its top is 25 under the tail's foot (`drop` 300 at most), and only
  then is room made after that letter (room alone reads as a word gap). Lām-alif keeps the font's.
- **The round zero over a kept wāw seat** under the maddah of a joining letter before gets a tatweel after it
  (`SEAT_ZERO`, أَبۡنَٰٓوْاْ); not in the IndoPak script, where the code point is the sukūn.
- **A standing dot** (a dot letter on a kashida) has its slot opened for the sign's width, and further until it is
  `STAND_DOT.clear` 25 from every other letter's ink. Its vowel is wholly on its side: a kasrah below the dot, any other
  above. A hamzah's imālah under it (رٜـٜ۬ا) is set at the line's low-dot level (`lowDotY`), clear below the dot.
- **al-lāʾī's standing dot** (`JOINED_DOT`: a dot letter between a lām and the word's last letter, a yāʾ; 33:4:12,
  p. 418) has no slot: its tatweel is drawn and joins the two, as the rasm has them with no seat, the dot sits on the
  stroke, 50 units over it, and the kasrah under the stroke. Abū Jaʿfar's two, and Ḥamzah's stops that ease the hamzah.
  Every other standing dot breaks the joining and stands in a slot of its own.
- **Checks** (`signFaults`, `signsAt`). Each sign a stop form adds is measured by the outlines: on its side of its own
  letter, no other glyph's ink within 20, and for a sign on a hamzah's place its centre within `near` 45 units of the
  full hamzah's. `web/test/stop_signs.test.ts`, `waw_dot.test.ts` and `seat_small.test.ts` run over the stop forms in
  their `*_reference.json` files (made by `engine/examples/stop_references.rs`) and the views' words. The text layer
  (`a11y.ts`) carries the code points as written.

#### Imālah and taqlīl signs

`DAGGER_IMALA`, `IMALA_CLEAR`; U+065C (KFGQPC's U+06EA). A letter's sign beside its small alif (تَرٰٜٓءَا 26:61:2,
عِمۡرٰٜنَ, إِكۡرٰٜهِهِنَّ) is hung by the font on the small alif, on the rāʾ's tail; it is set where the font sets it on
the same letter without the small alif. Where the letter has a shaddah too and so no fatḥah (ٱلۡغَفّٰٜر 40:42:15, its one word:
`DAGGER_SHADDAH`), the font sets the small alif on the shaddah and a maddah under both; the two are set where it sets them with the
fatḥah, beside the shaddah, as the print has them (Abū ʿAmr's, p. 472). Then every sign of a letter other than an alif, from the right of the word, is
lowered until `clear` 10 from all other ink of the word (by `drop` 220 at most). Where that is not enough, or another
sign is within `apart` 150, room is made on the line between its letter and the other's, so each sign stays under its
own letter; inside a joined stroke, which room would cut (وَنٜـٜٔا), `joined` 40 is enough. Without this the two signs
of رٜءٜا and رٜأٜىٰ sit on the rāʾ's tail and read as one dot where the reading has two.

#### Three signs for one dot

The eased hamzah is a full diamond, imālah the font's full dot, taqlīl an empty dot ([decisions.md](decisions.md),
Rendering); an empty diamond is ishmām or ikhtilās ([below](#signs-over-a-letter)). The font has none of these outlines:
`SIGN_GLYPH` (`shape.ts`) gives glyph ids past the font's (a full and an empty diamond for U+06EC, a low full diamond and a
ring for U+065C), each centred on the ink of the dot it replaces and answered by
`glyphCommands`, so `glyphPath` and `inkBounds`, the painters, the word card, the checks and `inkMeets` all use them;
`fontGlyph` maps one back to the font's dot. Proportions (`SIGN_SHAPE`): the diamond `R` 108 units centre to corner,
the empty one's `hole` 52; the ring the dot's radius, its hole 0.56 of it, so taqlīl and imālah are placed alike.

Against the prints (seen 2027-01-01, `tools/print_sheet.py`): the prints of Yaʿqūb and al-Kisāʾī draw ishmām as a
dot, so where ours has the empty diamond theirs has a dot on the same letter (2:11:2 in both; eleven of the
twelve ṣāds before a dāl in al-Kisāʾī's, 99:6:2 not seen clearly), and where ours has the imālah dot under a ḥāʾ
(al-Dūrī of al-Kisāʾī: 3:17:6, 7:112:3, 10:79:5) al-Kisāʾī's print has it under the ḥāʾ too, in its margin (pp. 52, 164,
218). The sign is the one place they differ, and it is kept.

- The glyphs are swapped as shaped, before any placement (`SIGN_FORMS`, `signForms`), so `HAMZAH_PLACE`, `ALIF_DOT`,
  `YA_DOT`, `DOT_BELOW`, `DAGGER_IMALA`, `IMALA_CLEAR` and `signFaults` measure the outline drawn.
- U+06EC over an alif, a wāw, a small alif or a kashida → diamond; under a yāʾ seat → low diamond; U+065C under a bare
  alif with no U+06EC → low diamond. 53:11:5 at Ḥamzah's stop is imālah, a full dot. U+06EC on any other letter (the mīm
  of تَأۡمَ۬نَّا 12:11:6, the only one) → the empty diamond.
- **Taqlīl or imālah:** `signValues` gives each imālah sign the value of the narrowest mark over it whose rule's value
  is an imālah's (`imala…`, `taqlil…`); a `taqlil` or `taqlil_both` value draws the ring (`taqlilOf`). `layoutPage` and
  `widestLine` set it on the items (`withSignForms`, the item's `taqlil`, not in the view). With no such mark, the value
  comes from the word's own rules where they give one (a rule marks only the letters its value reads unlike Ḥafṣ's, so
  Ḥafṣ's imālah at 11:41:6 is unmarked). A sign the letters write themselves takes its value from the farsh feature
  `imala` / `taqlil` (12:19:8, [data.md](data.md), `farsh_text`).
- No exported text, view field or pack changes. `web/test/sign_values.test.ts` holds every sign of every pack
  to having a value; `web/test/sign_forms.test.ts` checks each kind. The Key names the three signs.

#### Signs over a letter

`overSigns`, `saktLetter`, `placeOver`, `placeDamma` (`layout/signs.ts`, `over.ts`): what a rule says and the text does not write, as a sign over the
letter. The text, the view and the packs are as they were; the sign is a glyph of the page (`mark: "over"`, with its rule).

- **Which.** The small sīn for `sakt_al`, `sakt_mafsul` and `sakt_mawsul` (a reading beside the twenty's, inside a word) read `sakt`; the empty diamond for the farsh features `ishmam` and
  `ikhtilas`. A word that writes its sign (12:11:6) has no second. The small ḍammah for a tanwīn before a sākin read with
  ḍammah (`iltiqa_sakinayn_tanwin`, `damm`), in a word written with its tanwīn: none at a stop on it, nor at 14:26:5 in the IndoPak
  script, whose next word opens with the nūn and its ḍammah.
- **Letter.** The diamond on the letter its rule marks. The sīn on the sākin right before the hamzah inside a word (`sakt_al`:
  the article's lām, the yāʾ of shayʾ; `sakt_mawsul`), and where the hamzah is the next word's on the word's last read letter: the letter of the
  sukūn or the tanwīn, not the alif or ى written after it (2:14:8, 2:126:7). A form of a stop with no such hamzah, or with
  no rule of the sakt, has none.
- **Place.** After the line's ink is laid: centred over the letter's highest mark, `gap` 40 above it; from there the least way up or
  aside (`reach` 400) that is 40 units clear of the line's ink by its outline, else 25, else 12, and 25 from the whole box of an
  Indo-Pak pause sign. The letters are not moved for it. No clear place is a warning of the layout, which no page gives.
- **A pause sign at a line's end** stands past the sīn, which keeps its letter ([Pause signs](#pause-signs), "A line's
  end").
- **The small ḍammah** (`TANWIN_DAMM`) is on the tanwīn's upper stroke, `gap` 24 from it by the outlines, at 0.85 of the font's ḍammah
  (a little larger than the prints', to be seen in black and white on a screen 600 pixels wide). Over the letter the strokes
  stay where they are. Under it the ḍammah is between the letter and the strokes, and the two go down together the least way
  that is clear of the line's ink; a way aside counts three times, so they stay under their letter.
- **Bar.** The sign stands for the bar its rule had under the word. The sīn is in ink; the diamond and the small ḍammah have their
  rule's colour.
- **Check.** `view_checks.ts` `over`, on every page of the corpus: each sign once, over its own word, its middle inside the text
  and not past the word's pause sign, clear of its line's ink; on a line's last word, the sīn over its letter, the pause
  sign not over it, neither past the text's edge. Where the other layouts are drawn a fifth at a time, every page of
  Khalaf's where such a word ends a line is drawn besides (`units/pairs.ts` `saktMeetsPause`).
  `web/test/over_signs.test.ts`: the letter, the forms of a stop, the pause signs, the small ḍammah at each of its places.

#### A word's marks clear of each other

The last step of `placeWord` (`clearMarks`, `MARK_CLEAR`): where a mark, a dot or a sign of a word meets another piece of
it by their outlines, a mark is moved the least that leaves it clear (20 units, else 10), by at most 280. No letter moves
and the advance stays; a mark over its letter never goes down, one under it never up; a dot moves only where no mark can.
Pinned: the signs the placements before it set, the sakt's sīn, a hamzah on a kashida, the maddah and a līn's sukūn (the
line places those). A maddah that still meets its own letter when the other marks are moved is set clear by the word itself
(`MADDAH_OWN`; the long kāf's arm, 2:98:8, p. 15): where the next letter carries a sign (that word's hamzah), centred
between the middle of that sign and the arm's leftmost ink, as low as 20 units from all ink allows; else by the line's
own rule (`tulMove`). A seat's vowel goes over the sign that
stands for its hamzah. A word in which nothing meets is left as the font set it. Not the IndoPak font. Two placements by
ruling come before it (decisions.md, "Rendering"): `underBowl` (`BOWL_IQLAB`, in both scripts) sets the kasrah and low mīm
of an iqlāb under a final jīm or ḥāʾ, and `stackOnDot` (`DOT_STACK`) the small alif and maddah over the diamond at
60:4:14. The unit `forms` holds all of it for the Madinah font (checks.md); in the IndoPak script the iqlāb is held by
`bowlFault` (`web/test/indopak_checks.ts`).

#### The stretched tatweel and the word's own kashida

- **Under a small (dagger) alif** (`withKashidaAlif` in `shape.ts`; `kashida_alif` in `render/shapes.py`, the same rule
  for the parity reference). The font ligates U+0640 U+0670 into the dagger alif alone and shapes the letter before
  plain: a short join, where the prints stretch it (Hishām's print pp. 19, 98, 205, 484). With U+06E7 after the tatweel
  the font takes its long form, so the word is shaped with U+06E7 in the dagger alif's place and the dagger alif's glyph
  put back on that glyph, one code point to one, so clusters and indices are unchanged. Only U+0640 directly before
  U+0670: a tatweel with a vowel and hamzah of its own is another letter's seat. `web/test/kashida_alif.test.ts`,
  `tests/test_shapes.py`. After a change here rebuild the shapes before the parity test.
- **A hamzah on a tatweel** (`hamzahJoinAt`, `HAMZAH_JOIN` in `shape.ts`; `hamzah_join`, `hamzahs_up`, `hamzah_beside` in `render/shapes.py`)
  stands clear above the join, as the prints set it (Ḥamzah's and ʿĀṣim's p. 200, 9:83). The font raises it only where it
  follows the tatweel or a vowel; with a sukūn between them in the text (U+0640 U+06E1 U+0654, 9:44) it left it on the line.
  So the word is shaped with the hamzah before the sukūn, each glyph then given its own mark's index; the text is not
  changed. After the long kāf of 2:98:8 the font hangs the hamzah and its kasrah too low: raised to the usual height. After
  a dagger alif with no maddah (2:33:2 read with qaṣr) it piles the hamzah on that alif; the prints set it beside the alif, over the
  join (Ibn Kathīr's p. 6), as the font does under a maddah: shaped with one, whose glyph is left out (`hamzahBesideAt`). Not
  in the IndoPak script, whose text has the hamzah first. `web/test/hamzah_join.test.ts`, `tests/test_shapes.py`.
- **A hamzah below the line on a tatweel** (U+0640 U+0655: Qālūn's and Warsh's ٱلنَّبِيٓـِٕۧنَ, Qālūn print p. 9; `HAMZAH_UNDER`
  in `layout/seats.ts`). The font leaves it on the baseline, inside the stroke. It keeps the font's place across and goes under
  the stroke, as far from it as a hamzah above stands over it (56 units), its kasrah under it where the font sets it under
  the alif's; the small yāʾ stays above. It goes right, along the stroke, from the tail of a letter after it (ـِٕي). The
  font's tatweel at a word's end after a lām (ٱلَّٰٓـِٕ) stops short of the lām: it is brought to meet it. The IndoPak
  script places its own hamzah, by its own rules, whichever of the two the text has. `web/test/hamzah_join.test.ts`.
- **A lām-alif whose alif is a hamzah and its own alif** (`lamHamzahAlif`, `LAM_HAMZAH_ALIF` in `shape.ts`; `lam_hamzah_alif`
  in `render/shapes.py`). KFGQPC's texts, and ours, write it أٓ (U+0623 U+0653: لِأٓدَمَ 20:116:5, ٱلۡأٓخِرِ 2:8:8, لَأٓيَةٗ 2:248:26; 277
  words of Ḥafṣ, all after a lām), and KFGQPC's font draws the hamzah with a fatḥah between the lām and the alif, as the
  prints do (ʿĀṣim's and Ibn Kathīr's pp. 3, 40, 320), with no maddah. This font draws the two code points as they stand, so
  that the spelling looked like the sign of a tawassuṭ. So the word is shaped as the font's own texts spell it, a hamzah and
  a fatḥah on a tatweel and then the alif, each glyph given its own letter's index; the text is not changed. A length read
  there is a second maddah (`maddView`), which stands on the alif as in Warsh's print (pp. 40, 320), and which
  the text read out or copied leaves out (`asSpelt`). Not in the IndoPak script, which writes a small alif
  there, whatever the length. `web/test/lam_hamzah_alif.test.ts`, `madd.test.ts`, `tests/test_shapes.py`, and the unit `forms`.
- **A kashida of the word's own** (no tas-hīl dot on it; `KASHIDA_DRAWN`) is drawn where the font leaves its tatweel
  glyph alone: the stroke joins the letters on both sides (Abū Jaʿfar's تُـࣳوِيهِ 70:13).
  Only a dot letter's tatweel gives way to the dot's slot (al-lāʾī's does not: [a dot on a seat](#the-tas-hīl-dot-and-the-other-signs-on-a-seat)).

#### Madd signs and the squares

`maddView` (`madd.ts`) rewrites a resolved view's graded madd places by the length read, whatever the madd's kind: qaṣr
no maddah, tawassuṭ the ordinary maddah, ṭūl a second sign (the lengths are decisions.md's: 1, 2, 3 alifs). A length
name with no number, and the ʿāriḍ, are left as they are. A letter with two rules of different lengths takes the longer.
Nothing here decides a reading: the places are the view's own rules and the letter each sits on is
`engine/src/madd_place.rs`'s.

al-Sūsī's length before a letter merged by the idghām kabīr is one of them (wafi 66-67, 80; budur 31): its sign stands on the madd
letter or the līn letter before the merged one, by the length read joined. The ending chosen with it (ishmām, rawm) has no sign.

The data has the page's words, and the words as its stops write them where that is otherwise ([packs.md](packs.md#madd-data)).
A word stopped on:

- written as the page writes it, takes its letters from the page's rows. Its rules may be fewer than the page's and so numbered
  anew; a row is then found by the rule's place among the word's rules of its kind (`rowFinder`), where the counts agree.
- written otherwise, has rows of its own: of the rules it keeps, and of a length its form's name gives.
- has no maddah on the letter the rows give to a munfaṣil where no hamzah follows in the
  word: the next word's hamzah is not reached (`parted`; also where the stop writes the word otherwise earlier on and ends
  it as before). Where the stop form reads a badal there instead, the letter has the badal's length (رَءَآ, budur 156).
- keeps the munfaṣil whose hamzah is inside the word (يَٰٓأَيُّهَا: wafi 73; budur 24), and its length, where the form leaves
  that hamzah.
- is left as its text has it where two forms write one text with two lengths: the ibdāl of a final hamzah, and the letter of
  the rasm in its place, with madd and with tawassuṭ (سَوَآ). The reader is given the text and not the form, so both show the
  ordinary maddah and the form's name alone says the length.

- `layoutPage` with `maddSign` draws the second form as the ṭūl sign (`tulShape`; the shape is in `madd_shapes.ts`: the
  font's maddah climbing a little more, with an upright on its level run), raised over a dagger alif and over the mīm's
  ḍammah on the ṣilah of the plural mīm. With `noBars` the madd kinds' bars are left off.
- On a small letter (a small wāw or yāʾ: U+06E5-U+06E7, U+08F3) the sign, of either length, is centred over that
  letter's ink (`SMALL_CENTRED`): the font sets its maddah right of it, 74 units on the small wāw, 24 on the small yāʾ
  and 102 on the small high yāʾ (2:61:52). Where it meets other ink there it goes up, never aside. The dagger alif keeps
  the font's maddah, within 35 units of its middle. A hamzah over a standing kasrah on a kashida is treated as a small
  letter: in the IndoPak script Warsh's badal after the hamzah of 2:61:52 and its like is written so, and the font would set its
  sign back over the yāʾ before, on its sukūn.
- The font makes room for its own maddah, not for the upright: where a sign would stand under `TUL_CLEAR` 20 units from
  other ink of its word, `tulMove` takes it the least way up or aside that is clear (the shaddah beside it in the IndoPak
  font, the small sīn of Abū Jaʿfar's openings). With the signs on, an ordinary maddah is held to the same 20: in the
  IndoPak script the short form stands for the length where the font has room for its long one alone (18:98:11).
  - The search steps by 12 units, to 156. Where no step has the 20, a place between the steps does if one is within
    `TUL_NEAR` 48 of where the steps left the sign, a little down allowed. A ṭūl sign is centred on the maddah where
    the word put it, so at 2:98:8 the two stand in one place.
  - A maddah between a small alif and a tas-hīl dot has no such place (Warsh's ءَا۬مَنتُم in the IndoPak script, 7:123:3,
    p. 165): it is placed as if the dot were not there and the dot goes up over it (`liftDot`).
- That is the sign against its own word. Once a line is drawn, each sign is held to the rest of it too (`clearOfLine`):
  where another word's ink or a pause sign comes nearer than 20, the sign goes the least way up or aside that is clear of
  all of the line's ink; every other sign stays. Warsh's badal read with tawassuṭ puts a maddah on the alif of آٰيَةٗ, on
  the round zero of يَرَوَاْ before it (54:2:2-3, p. 528).
- The checks hold every sign to 19 units (the move is by points along the sign, the measure by its outline): units `madd`
  and `madd_lengths`; `MADD_CLEARED` off is their broken input.
- The line above is kept off by the lines' own spacing: `lineNeeds` (`setting.ts`) measures each glyph as it is drawn, the
  ṭūl sign with its upright (53:37:3, 16-line p. 476).
- On a līn letter the sign, of either length, stands `MADD_OVER_SUKUN` 88 units above the letter's sukūn (the gap of the
  printed Warsh, p. 4, 2:20) where the font lets the two meet (the Madinah one sets them at one height); where it does not (the
  IndoPak one), its place is kept.
- The same data places two rules of a letter's sound: a lām with taghlīẓ (`thick`) gets a full square under it, a rāʾ
  with tarqīq (`thin`) an empty one, with `squares` ([decisions.md](decisions.md), Rendering). The letters move with the
  maddahs `maddView` puts in or takes out. `placeSquare` (`SOUND_SIGN`) sets the square under the middle of the letter's
  ink, as high as `clear` 40 units from all ink of its line lets it stand, or a little aside; no place at all is a
  warning of the draw list. The squares count as the line's ink, so `layoutSpaced` keeps the line below off them. The
  outlines are `SIGN_GLYPH`'s (`side` 150 units, the empty one's hole `sideHole` 86).
- One empty square is no rule's: under the second lām of al-lāt (53:19:2) stopped on with a hāʾ, which al-Kisāʾī's two do
  (wafi 180) and which is otherwise written as the divine Name but for the small alif. `lightLamAt` (`madd.ts`) reads it
  off the drawn word, in either script, so it is drawn with or without the madd data; no setting turns the squares off.
  The word card says it is a light lām (`web/test/light_lam.test.ts`).
- `web/test/madd_collisions.test.ts` measures every page of Warsh and of Khallād, and every page once among the other nineteen
  ruwāt on the Madinah print's pages and again on each Indo-Pak print's in the IndoPak script: no ṭūl sign, ordinary maddah, līn sign or square touches
  other ink, and each letter that should have a square has one. Those read the defaults, where Warsh's badal is qaṣr, so
  `web/test/madd_lengths.test.ts` reads every other length too: for every rāwī with madd data, each length it can choose for each graded madd
  kind (`lengthChoices`, the choice completed as the app completes it), both signs, on every page the choice changes, on the
  Madinah print's pages; Warsh's again on the Indo-Pak print's 15-line pages in the IndoPak script, and Khallād's ṭūl signs
  on the 16-line ones. `node web/scripts/madd_collisions.ts --rawi all --lengths` does the same from the command line
  (`--layout`, `--script` for the others).

### The IndoPak script

`indopak.ts`, and `INDOPAK` in `shape.ts`. The engine writes one text, KFGQPC's way, and everything before the drawing works on
it: packs, options, stops, madd signs. `indopakView` makes the drawn page from that view last of all (`dress.ts`), so neither the
engine nor the packs know of the script. What was decided is in [decisions.md](decisions.md), "The 13-line pages and the IndoPak script".

- **The letters stay the rāwī's rasm.** The marks are written by one set of rules for all twenty; the head of `indopak.ts` lists
  them. A hamzah on an alif is not written, a long vowel's wāw or yāʾ has a sukūn, a small wāw or yāʾ of ṣilah is the inverted
  ḍammah or the standing kasrah, tanwīn has one form, hamzat al-waṣl has its vowel where the word is begun on, a tanwīn before
  one has the small nūn.
- **A word is spelt by what is read beside it** (`Around`). It is joined to the next unless an āyah ends between them or a pause
  sign to stop at stands there. `stopsAt`: the last of the signs says, and all are ones to stop at but لا, صلى or صلے, ز, ص and the
  three dots. The spelling goes by the set of signs that is shown. Over an āyah's end with one of those four over its circle the
  Indo-Pak print reads on, and so does this script with that set, but at a page's edge, where the word beside it is not at hand (14
  words of Ḥafṣ's 15-line pages). For the first and the last word of a page the pack has the words beside it,
  `before` and `after` ([packs.md](packs.md)). A word with a stop drawn on it is spelt as stopped on, and the next as begun on (`stops`, `begun`).
- **Ranges.** `respell` gives, for each code point it writes, those of the source it stands for, and `moved` takes every range of the
  view (the colours, the dots) into the new word.
- **A pause sign written into a word** (or the sajdah's) is no sign of its letter. The page respells the word and gives it the sign after
  (`respellWord`); the card and the lists of words write the sign in first (`drawnText`), so `respell` takes it out before its rules read
  the letter and writes it after all the letter's own. Left among them it parted a maddah from its alif and held a dagger alif on its
  yāʾ (a stop on أَوۡلِيَآءَ at 11:20 read with the hamzah as an alif; بَلَىٰ with imālah). Every word with such a sign on every page of
  every rāwī is held to the page's word, stopped on or joined (`signFault` in `web/test/indopak_checks.ts`).
- **Signs the font lacks** (`StandIn`): imālah, tas-hīl, the small letters of a changed hamzah and the sign قلى. Each is shaped as a
  sign the font has, so the font places it, and drawn from the font's own letters; where it would meet another mark it moves clear.
  So is the small sīn below a ṣād (Ḥafṣ, 52:37), of which the font has only the one above: that sīn, where a kasrah stands.
  The imālah's dot is shaped as a kasrah, which the font's stacking of a dagger alif on a shaddah does not reach across (تَزَكّٰٜى): the
  signs over such a letter are placed as without the dot (`STACK`). Where HarfBuzz sorts two marks of a letter it gives both one
  cluster, and the sign's glyph is given its own again (`MERGED`; the tas-hīl of أَرٰ۬يْتَ was drawn as a sukūn).
- **The maddah** has two forms in this script, long before a hamzah in the same word and short before one in the next. Where the
  lengths are shown (the madd signs) it has the short one only, so that the sign says the length: that maddah for tawassuṭ, the ṭūl
  sign for ṭūl, as the Key explains them. Before a stop the munfaṣil's is not written; that of a hamzah of the word's own, read as its
  alif at the stop (ٱلسَّمَآ), is (`Around.madd`, from the word as read joined).
- **The small mīm of iqlāb at a line's end** stands to the left of its word, as within a line. So has the 13-line print: ten of the 54
  such line ends on its pages were looked at on 2026-12-27 (pp. 19, 34, 36, 44, 51, 84, 105, 113, 138, 180). Darussalam's 16-line
  print has it over the nūn (2:64:3, p. 10); this script follows the 13-line one.
- **A letter that is not read** is bare, as in those muṣḥafs, which keep the small round zero for an alif that would else be read long
  (18 words of the Indo-Pak text, ثَمُوْدَا۟, لَا۟اِلَى). Where the rāwī does not read a letter that Ḥafṣ reads, nothing in a muṣḥaf of Ḥafṣ says
  so, and the script writes that zero on it (`unreadOwn`: a round zero among the word's differing letters that Ḥafṣ's word has not; the
  alif of Abū Jaʿfar's لِإِيلَٰفِ, 68 words over the twenty). Ḥafṣ's own pages have none of these.
- **Not shown by this script, as in its muṣḥafs:** ikhfāʾ against iẓhār, since both have the sukūn. So Abū Jaʿfar's ikhfāʾ at خ and
  غ, which no colour marks, does not show in it (the Madinah script writes the nūn bare). Nor does the alif of أنا that is read at a
  stop alone.

### Justification

`justify.ts` is DigitalKhatt's `justifyLine`. A line short of the width stretches its spaces up to a cap, then tries the
font's OpenType features letter by letter (kashidas, wider final forms) while the line stays under the width, then gives
what is left to the spaces. A line over the width is, in DigitalKhatt, scaled horizontally. The default
(`DEFAULT_JUSTIFY`) departs from that; `DK_JUSTIFY` is the port exactly. Each departure is marked DEVIATION:

| Option | Default | Why |
| --- | --- | --- |
| `spaceFloor` | 50 | an overfull line first tightens its spaces until neighbouring words' ink would come closer than this; only the rest is scaled. At DigitalKhatt's width many of Ḥafṣ's lines are wider than the line, and the font's own space shrink (`shr2`) is not run by stock HarfBuzz |
| `silahPad` | 60 | more on the gap after a word ending in the small wāw or yāʾ, a spacing glyph with no side bearing |
| `pauseGap` | on | the pause sign's gap keeps its floor at every width |
| `inkFloor` | on | after the fit, a gap that leaves two neighbouring words' ink nearer than 20 units (`INK_FLOOR`, layout/lines.ts `inkGap`: a mark that overhangs, the round zero of وا over a kāf) is opened to what they need; the other gaps give it up, and what they cannot, the letters (`xScale`). The line's width stays. A line with no such gap is set as without it. Maddahs are not counted: the line places them after |
| `skipOverflow` | on | a feature step that would overflow is skipped and the passes go on |
| `spaceCap`, `ayaCap` | 80, 140 | a stretched line's spaces stop here (the second beside an āyah end) before the kashidas |
| `softStretch` | 1.02 | letters may widen by up to 2% before the kashidas take the rest |
| `comfort`, `softScale` | 90, 0.95 | an overfull line tightens its spaces to 90 units of white, then narrows its letters to 95%, and only then goes to `spaceFloor` and scales further, so a full line and a loose one look alike |
| `optical` | on | each gap moved by what the ink of its two words leaves between them |

- **The text width** (`textWidthOf`) is the layout's, the same in both scripts: 14,500 units for the 13-line pages, whose lines hold
  fewer letters, so that a line is as full there as here (the median line fills 0.89 of it, one in ten is narrowed), 18,000 for the 16-line pages, whose lines hold more (0.90), and for the
  15-line pages of both prints `DEFAULT_TEXT_WIDTH` 17,500 units (0.90 and 0.89), against DigitalKhatt's `MADINA_TEXT_WIDTH` 15,437.65: at
  DigitalKhatt's width this font is too wide for the Madinah line breaks and many full lines would be scaled.
  `fitDigitalKhatt` is drawn at DigitalKhatt's own (`fitWidth`).
- Lines are still narrowed at 17,500 (measured 2027-01-02, Ḥafṣ, every page): of 8,790 full lines 1,249 have their
  letters narrowed at all, 397 by more than 5%, 85 by more than 10%, the most to 0.817 (page 579, line 3).
- The font has four shrink features, and stock HarfBuzz runs two of them. `shr2` and `sch1` change nothing, on a word
  or on a line shaped whole, nor in DigitalKhatt's published `hb.wasm`. `shrr` runs and sets the separate letters of a
  word on top of each other: its cursive anchors all stand at the origin, for DigitalKhatt's own engine to move.
  `shr1` runs and draws a few pairs of letters in a stacked form (a dhāl under its lām, a fāʾ over its jīm). Turned on
  for the narrowed lines it changes 245 of them and leaves 48 not narrowed; of the ten most narrowed it changes one,
  from 0.846 to 0.872. It is not used: the gain is small, and its stacked forms are not held to a print.
- The ṣilah small wāw sits close to the next word (`silahPad` mitigates).
- The rules match on the base letters of each word; KFGQPC's precomposed hamzah letters are read as DigitalKhatt's text
  has them (`NORM`).

### The page's setting

`setting.ts`, `optical.ts`, `justify.ts`.

- **The line pitch** is the print's: lines 0.109 of a line's length apart (KFGQPC's Warsh, p. 7), `LINE_PITCH` 1,900
  font units at the width of 17,500, and the same on the 13-line pages: their print's is tighter (0.110 of a shorter line, 1,596
  units), too tight for the bars under Warsh's words. Where the width decides the page's size, as on a phone, `pagePitch` widens it, in
  steps of 20 up to `PITCH_MAX` 2,400, until the page's lines fill the height; the reader lays the page out again when its
  area asks for another pitch (`followArea`).
- **Lines that would touch** are moved apart. `lineNeeds` measures each two neighbouring lines on the outlines (a bar
  under a word and a sūrah header's frame count as ink); where the pitch leaves less than `LINE_CLEAR` 60 units,
  `lineShifts` opens that gap and takes the room from the page's other gaps, a hair each. The page keeps its height.
- Pages 1 and 2, of fewer lines, stand in the middle of the page's height.
- Pages are laid out 1,040 px wide with 20 px margins (`readerGeometry`) and drawn at the size the page size gives (§7).

## 7. What the site publishes, and the reader

`assets.mjs` writes into `web/public/`:

| Path | From | Notes |
| --- | --- | --- |
| `hb-madina.otf` | `sources/digitalkhatt/digitalkhatt-js/hb-madina.otf` | the sha256 of `MADINA` in `shape.ts` |
| `hb-madina.otf.LICENSE.txt` | the font's name table and `sources/digitalkhatt/digitalkhatt-js-be4e771/fonts-madina/LICENSE` | `fontlicence.ts`; the publish fails if the font does not name the OFL 1.1 |
| `indopak.otf`, `indopak.otf.LICENSE.txt` | `sources/digitalkhatt/digitalkhatt-js-d562f16/indopak.otf` | the IndoPak script's font; the licence is the one its own name table holds |
| `{font}.woff2.LICENSE.txt` | `web/licenses/{font}-OFL.txt`, for `{font}-bold.woff2` too | the app's own faces, written by the build (`vite.config.ts` `licences`), not by `assets.mjs` |
| `licenses/{name}.txt` | `web/licenses/{name}.txt`, and `LICENSE` as `wujuh.txt` | the licences of the code in the build that is not ours, and of ours; the credits link to them (`web/src/credits.ts`) |
| `indopak13/`, `indopak16/`, `indopak15/` | the same under `build/` | the other three layouts' `site.json` and `ayat/`; `indopak16/CREDIT.txt` too ([packs.md](packs.md#the-other-page-layouts)) |
| `data/v6/text/`, `stop/`, `pages/{layout}/` | every layout's `pack/`, `stop/` and `madd_data/` under `build/` | the words, stops and pages cut again (`shelve_all.ts`), compact JSON, each file named by the first 16 hex digits of its sha256; the publish fails unless every page of every rāwī, put together from them, is the built one ([packs.md](packs.md#what-is-published)) |
| `data/v6/options/{layout}/{rawi}.{sha16}.json` | every layout's `build/…/pack/options/` | `slimCatalogue`; named the same way |
| `data/v6/more/shawahid.{sha16}.json` | `build/shawahid/shawahid.json` | the verses of the rulings, one file; the publish fails without it or on a verse the poem does not have ([packs.md](packs.md#the-shawāhid-file)) |
| `data/v6/more/search.{sha16}.json` | `aya_text_emlaey` of `sources/kfgqpc/mirror/hafs/hafsData_v18.json` | every āyah in plain spelling, for the search in Go to (`src/search.ts`); left out where that file is not on disk |
| `data/v6/index.json` | generated | every file above with its sha256 and length, what all page views share, and `build: {commit, date, dirty?}` (`DataIndex` in `readings.ts`); the folder is `v{DATA_SCHEMA}`; the publish fails if the folder is not its index (`dataTreeProblems`). The contract for the apps: [packs.md](packs.md) |
| `data/v6-ways/` | the builds of the readings beside the twenty | a tree of the same form, with its own index ([packs.md](packs.md#the-readings-beside-the-twenty)); no app build carries it (`site_files.ts` `copySeed`) |
| `manifest.webmanifest`, `apple-touch-icon.png`, `favicon.ico`, `icons/` | `web/icons/` (tracked) | for adding the site to a home screen (the manifest's screenshots of the reader among them, which a browser asks for when it offers to install and which are not kept for offline use), and the icon of a browser's tab |
| `_headers` | `site_files.ts`, `data_tree.ts`, `sw.ts` | Cloudflare Pages: the content-named files are `immutable` for a year (the readings under `data/v6/` and `data/v6-ways/`, Vite's `/assets/*`, the landing pictures, and the fonts, requested as `hb-madina.otf?v={hash}`: `__FONT_V__` in `vite.config.ts`); the index, `site.json` and the page are revalidated; `sw.js` is `no-cache` and `/decisions/` `noindex`. The web build appends, for every address, a content security policy (the site's own files, WebAssembly and the pages' own inline scripts by their hashes), no framing, a permissions policy and an opener policy, no reading from another site but under `/data/` (where the apps fetch), and `noindex` for `al-mushaf.pages.dev` and its preview hosts |
| `404.html` | `notFoundPage` | what Pages serves, with status 404, for a path the site does not have. Without it Pages answers 200 with the app's page, so a missing file of the readings reads as a JSON error and a retired schema is never seen. A plain page in English and Arabic with no script; the web build writes it again with the site's face for Latin letters |
| `sitemap.xml`, `robots.txt` | `sitemap`, `robots` | written by the web build (`vite.config.ts`), not by `assets.mjs`: every public page in both languages (not `/decisions/`), and a `robots.txt` that allows all and names the sitemap |
| `site.json` | generated | below |
| `ayat/{count}.json` | generated | `{schema: 1, count, surahs: [[page per āyah] per sūrah], hafs}`: the page each āyah starts on in that numbering (`ayahStarts` over the built pages' default views: a word belongs to the verse after its sūrah's last āyah end); one file per distinct index. `hafs`: for each sūrah the count divides otherwise than Ḥafṣ's, his first and last āyah in each of its āyāt (`hafsAyat`). The publish fails if an āyah end skips a number, an āyah has no page, or Ḥafṣ's index differs from KFGQPC's `page` at any āyah. `build:app` ships them; the app does not sync them |

`site.json`: `{schema: 3, surahs: [{n, name, en, page}], pageSurah: [sūrah per page], juz: [juz per page], ruwat: [{id, en, ar, full, label, qari,
qariEn, group}], ayat: {rawi: {file, count, name, ruling?}}, juzStart: [page per juzʾ], hizb: {slots, pages, ruwat},
juzQuarters: {words, slots, before, pages, juz}, layouts: [{id, base, first, last, rows}], layout}`.

- Sūrahs come from Ḥafṣ's `surah_header` lines. `en` (the Latin name, KFGQPC's quote marks written ʿ ʾ: `latinMarks`;
  the publish fails on any other quote mark) and `juz` (the juzʾ each page begins in) come from
  `sources/kfgqpc/mirror/hafs/hafsData_v18.json`, both left out without it; the publish fails if `juz` does not run 1 to
  30 over every page without a step back. `pageSurah` is the sūrah of each page's first word, from the page's `ref`, indexed
  as `juz` is (`null` for a page the layout has not); a copy of the data without it is read by the sūrahs' start pages.
  `juzStart` is the page of the quarter each juzʾ begins with, and `hizb`
  the 240 quarters: the word each begins with, its page and the ruwāt they hold for (`hizb.ts`, `data/layout/hizb_quarters.yaml`).
- `juzQuarters` (`juzquarters.ts`, from `data/layout/juz_quarters_indopak13.json`, the same for every rāwī): the print's four
  words; per part (120) the word it begins with, the word before it and its page on this layout; and the juzʾ each page begins
  in by that print. The publish fails unless the file is 30 juzʾ of four parts in order.
- `ruwat` (`buildRuwat`): the twenty in `mushaf_core/ruwat.py`'s order, paired by `QARI`, `group` seven or three from
  `SEVEN`, `ar` the first name in `data/readers.yaml` `ruwat:` that means that rāwī alone; the Latin names are
  `ruwat.ts`'s (`full` "Warsh ʿan Nāfiʿ"; `label` is the short name except the two al-Dūrīs and Khalaf ʿan Ḥamzah). The
  publish fails unless each of the twenty is there once and paired in order.
- `ayat`: per rāwī his numbering's index file, the count, its name (`NAMES` in `mushaf_core/counts.py`), `ruling: false`
  for the twelve kept on the Kūfī count with no ruling.

The rāwī list is the ruwāt of the index, and each has every page of the layout. A file of the readings is named by its
published bytes, which hold no build hash: a rebuild that leaves a file's content the same leaves its name the same.

### The app entry

The mobile apps are a Capacitor shell that bundles a web build, carries the published readings (all twenty ruwāt, every
page layout) inside, and takes newer ones from the site ([decisions.md](decisions.md), Rendering, 2026-12-07); the app has
no design of its own: it shows these screens. The build for the shell is the same `index.html` and `reader.ts`, entered
through `src/app.ts`. The readings beside the twenty are not in the shell: it reads them from the site (`useWaysOrigin`,
`source.ts`); for a test, `?site=http://localhost:PORT` or `127.0.0.1` names another host, which must allow other origins.

```
cd web && npm run build:app    # → web/dist-app/: index.html, assets/ (renderer, harfbuzz wasm), hb-madina.otf and its
                               #   licence, indopak.otf and its licence, site.json, ayat/, data/v6/ (the seed); and
                               #   indopak13/, indopak16/ and indopak15/, each with its own site.json and ayat/ (indopak16/ its
                               #   CREDIT.txt too)
```

`vite build --mode app` (`vite.config.ts`) swaps the script of `index.html` for `/src/app.ts`, writes to `dist-app/`
with no public folder, and copies in the files above from `web/public/`. It drops the link-preview part of the head, and of the layouts' data a bundle carries only the fields read (`APP_FIELDS`, the site's build too). `dist-app/index.html` is the app's one page: the
landing page and `/read/` are the site's alone. It fails (`appSiteProblems`) if a layout's `site.json` is missing or does
not list them all.

**The readings in the app.** The seed is the build's own `data/v6/`, read same-origin, so the pages of every layout, the
stops, the signs, the verses and the search are all there offline from the first start. `ReadingsStore` (`store.ts`) is
what the reader reads from (`useSource`), one for all layouts and rāwīs. Its current index starts as the seed's; a file
is read from the seed where the seed has that name, else from the store. The seed is never copied into storage.

**Syncing**, in the background at launch (`ReadingsStore.update`; reading never waits on it), is that of
[packs.md](packs.md#syncing): the live index is fetched; where it differs, the files that neither the seed nor the store
holds are downloaded, each checked against sha256 and length (a wrong file is retried and never stored; a cut-off
download resumes without fetching again); and only when all are in is `state.json` written (the switch; a copy,
`state.next.json`, stands beside it while it is written, so that the app may be closed at any moment). The page keeps
reading the files it started with, so the ones no longer listed are removed at the next launch and what changed applies
then. A state made over an older seed is dropped when an app update ships another. The site is what counts: an app built
from data not yet published goes back to the site's while online. The āyah indexes and `site.json` are the build's until
the app is.

One plain status line (`#pack-status`, the foot of the view settings) says how the download stands, then how it ended: up
to date, updated (close and reopen the app), offline using what the app has, this version of the app is too old (the index
answers 404: schema retired), or the failure. What asks something of the reader (`syncAsks`: updated, too old, a failure)
is also a note over the page (`#pack-note`, `packnote.ts`), with a ✕ that puts it away until the next launch. Up to date
and offline are never over the page.

**Storage:** `IndexedDbStorage` in a browser; in the shell, the Filesystem plugin found at
`window.Capacitor.Plugins.Filesystem` (`CapacitorStorage`, directory `LIBRARY_NO_CLOUD`, `readings/v6/`, base64). It has
run on the Android emulator, not yet on iOS. The site the updates come from is `https://al-mushaf.pages.dev` (the links
it shares are to `https://wujuh.app`), or `VITE_SITE_ORIGIN` at build time, or `?site=` for a host on localhost only.

**Trying it** with no shell: `npm run build:app`, serve `dist-app/` with any static server and open it with
`#r=warsh&p=3`; to try an update, serve another build's `web/public/` on another port and open the app with
`?site=http://127.0.0.1:PORT`.

### The reader's shell

`index.html`, `reader.ts`, `reader/`. The look is [DESIGN.md](../DESIGN.md)'s. Its colours and faces are the custom properties and
`@font-face` rules of `src/tokens.css`, the only place a colour of the screen is written; the screen's style, `src/app.css`,
asks for them (`tokens.test.ts`). `index.html` links both in its head, where they hold back the first paint; written in the
page are only the script that sets the theme and the rules for a browser with no scripts. What is pressed or chosen is `--ink` with `--on` on it, `--madder` is the reader you are on, `--blush`
the word in hand and the words that differ. Commissioner, Noto Sans Arabic (the interface's Arabic, Regular and Bold),
Marhey (the readers' Arabic names) and Amiri (the poems' verses, the sūrahs' names, the page's head and number) are in
`src/fonts/`, built into `assets/` and so into the worker's shell. Noto Sans Arabic is declared for the Arabic block alone, so
a page asks for it only where it has Arabic to set. The marks' colours on the page are `style.ts`'s.

- **Before the first page:** `<main id="pages">` holds the mark, the name and "Opening…" in both languages (`#opening`),
  unseen for the first moment, until the first page is drawn; where scripts are off a `<noscript>` line, in both, says to
  turn them on. The head of `/read/` has a description, a canonical address and the tags of a link's preview, and the web
  build adds preloads of the Madinah font and the shaper's WebAssembly (`preloads`).
- **The screen's edges:** the page and the column keep clear of the safe-area insets at every width. Under forced colours
  the page keeps its ink and the paper under it, and what is chosen is outlined or underlined in the system's colours.
- **Page colour** (Settings): Paper (a white page), Night, Black and white or As the device (black and white on a screen that says it has no colour, else paper or night), kept per
  device (`al-mushaf:reader:v1` `colour`), never in the link. A new reader is as the device; one who had the
  app before keeps the white page until he chooses (`readColour`). `data-theme="night"` on `<html>` swaps the colours of
  `tokens.css` and `theme-color`; a script in the head sets it before the first paint; the page is drawn with
  `nightStyle`, and the words in the panel and card follow. Black and white is the same with `data-theme="mono"` and
  `monoStyle` (`mono.ts`): black on white, no hue anywhere, and with `Style.letterLine` a line right under each letter
  that has a colour on paper (`letterSpans`, `LETTER_LINE`; neighbours share one line), the word's bars below it. The Key
  shows each entry as that page draws it: a short line for a letter, a longer one for a word (`monoSample`). For a
  screen with no colour and for a reader who does not tell the colours apart. The signs are the same in the four.
- **Page, Script, Pause signs, Juzʾ divisions, Sajdahs, Stops and their sign, Browsing and free text** (Settings; `edition.ts`), each set on its own, but
  that a new page brings its print's script, pause signs and divisions; kept in `al-mushaf:edition:v1` `{layout, script, pauses, divisions, sajdahs, stops, light, stopMarks, flow, free, text}`.
  - **Page**: 15 lines (the Madinah print, `madinah15`, the default), 13 lines (an Indo-Pak print, `indopak13`,
    pages 2-848), 16 lines (Darussalam's Indo-Pak print, `indopak16`, pages 2-549) or 15 lines again (Qudratullah's Indo-Pak print,
    `indopak15`, pages 2-611; the two of 15 are named by their print under the number). `site.json` lists the layouts and the folder of each; the row is not shown where it lists one.
    Changing it sets the script, the pause signs and the juzʾ divisions to that print's (`onLayout`: the Madinah ones with the
    Madinah page, the Indo-Pak ones with the 13 and the 15 lines; with the 16 lines the IndoPak script, the Indo-Pak divisions
    and the Madinah set of signs, which on those pages is that print's own), and each can be changed after. A link that names another layout than the stored one (`l=`; one with a page and no `l=` names the Madinah page) is drawn the same way for that visit, and stores nothing of it (`visitOf`): the reader's own script, signs and divisions are there again on his next visit, and one he sets during the visit is kept as he set it. It loads the document again, on the page that holds the first word of the page shown before
    (`at=sūrah:āyah:word` in the hash, gone once that page is open). The saved place keeps its layout and that word, so
    a page number is never read under another layout. A link names a layout with `l=`; one that gives a page and no
    `l=` is of the 15-line print. One that comes while the reader is still starting is taken whole as well
    (`startLink`). The word is carried as it is, not as the first word of the page it lands on, until the reader moves
    (`carriedWord`), so changing there and back does not drift back a page. A change asks first for what it needs there
    (the layout's files, the rāwī's options and his page); where those cannot be had the reader stays as he is and a line
    says so. At the start, where the layout asked for is not offered or its files do not load, the default opens with one
    line that says so.
  - **Script**: Madinah (default) or Indo-Pak (`indopak.ts`, its own font, fetched only when chosen or saved as chosen).
    It changes in place. It is how the words are drawn, on the page and in the panel and card: the options, stops and
    madd signs work on the engine's text, and the screen reader's text layer is that text. Without the font the script
    stays Madinah, with one line.
  - **Pause signs**: Madinah (the packs' own, the default) or Indo-Pak (`pausesigns.ts`), in place like the script. The table is a
    file of the build, read only when chosen or saved as chosen, and kept by the service worker with the build's other files;
    without it the signs stay the Madinah ones, with one line. On the 16-line pages the Madinah set is that print's
    ([The 16-line print's pause signs](#the-16-line-prints-pause-signs)).
  - **Juzʾ divisions** (`juzquarters.ts`): the Madinah print's (the ḥizb and its quarters, the default) or the Indo-Pak one's (four
    quarters of the juzʾ, no ḥizb), for every rāwī on every layout, in place like the script. The table is
    [`juz_quarters_indopak13.json`](data.md#layoutjuz_quarters_indopak13json), in `site.json`; without it the row is not shown.
    With the Indo-Pak ones:
    - the juzʾ a page begins in, and Go to's thirty buttons, follow that print's starts (al-Fātiḥah's page is in none);
    - the running head names the juzʾ and the part of it, in the print's words (below);
    - the ḥizb sign is not drawn in the text (`withoutHizb`);
    - a quarter's word (not the juzʾ's own) is written sideways in a margin, beside the line that holds the āyah end
      before the quarter's first āyah, found on the page being drawn, the tops of the letters toward the text. It is on
      the 13-line print's side whatever the layout (`quarterSide`): the right of an even page, the left of an odd one
      (pp. 10, 16, 22 and pp. 29, 35, 427); free text has it on the left. The face is Amiri Bold, the plain naskh of the
      sūrah names in its bold, as heavy as the Indo-Pak text's stroke, as outlines (`margin_words.ts`, written by
      `scripts/margin_words.ts`; a juzʾ's own word has none, and الثلٰثة is drawn without its dagger alif, which the
      font sets high over the lām).
    - Each word is drawn out to one length (`WORD_LENGTH`), 0.96 to 0.97 of the usual line, as the print draws every one
      about a line long, alone or beside a rukūʿ mark (pp. 16, 22, 91, 120, 148; pp. 10, 50, 295). The long stroke is
      cut into the outline at a joining stroke (`KASHIDA`), its two edges curves that dip a little at the middle, and
      falls where the print has it: in الربع between bāʾ and ʿayn and, less, between lām and rāʾ (pp. 10, 35), in النصف
      in the last fāʾ (pp. 208, 295; little, as Amiri's fāʾ is already long), in الثلٰثة between the second thāʾ and tāʾ
      marbūṭah (pp. 50, 78). The print's lone الثلٰثة and النصف are as long with shorter strokes (pp. 22, 16); here each
      word has one form for both places. الربع's last ʿayn has a shallower tail than Amiri draws (`SHALLOW`), about as the
      print's (pp. 10, 91), so that the word is no thicker than it need be.
    - Every word has one size, its em 0.778 of the text's (`QUARTER`). Alone it stands in the middle of its column and the
      borrowed half of the page's white, clear of the page's edge; the column holds the thickest word at that size
      (`quarterColumnFor`): 57 px on the 13-line page, 44 or 45 on the others, on the 1,040 px page, on every page whether
      it has a word or not.
    - With these divisions the rukūʿ stacks are on the same side (`marginSide`), next to the text, white between them.
      Every stack, with a word beside it or with none, is drawn at 0.75 of its size, its numbers moved from the ع until it
      runs 0.8 of the line, a narrow number flush with the ع on the text's side; the word is set into its shape as the print sets
      the two (pp. 10, 35, 50, 78, 208, 295): as near the text as their outlines let it (`QUARTER.apart`, and more about
      a number), and slid along the stack where that lets it closer, at most a fifth of a line (الربع, whose lām stands
      where the upper number is). The pair is about 0.55 of a line across, the print's about half. A stack with no word
      keeps its size. The marks add 24 px to the margin (`RUKU_BESIDE`), so with them it is 81 px on the 13-line page and
      68 or 69 on the others, and the page's text is drawn 6 to 7% smaller at a given width than on a page with no margin.
  - **Sajdahs** (`sajdahs.ts`): whose count of the sajdahs is marked, the same for all twenty ruwāt: as each muṣḥaf (the packs' own signs,
    the default: 13 for Warsh, 12 for Qālūn, 15 for the others), Ḥanafī, Mālikī, Shāfiʿī or Ḥanbalī
    ([decisions.md](decisions.md), "Whose sajdahs are marked"). In place, at once: the page's signs and lines are taken out and the count's put in
    (`withSajdahs`, before the pause signs and the script), on the page, in the card and in the screen reader's text. A place
    is not a difference of reading, so Compare and the highlight pass over it (`changedSlots`). Warsh's and Qālūn's prints draw no line
    over the words, and their pages have none under any count. A sajdah of thanks (Ṣād's, under the Shāfiʿī and Ḥanbalī counts) has the
    sign empty: the font's own frame with its full middle for a hole (`thanks` on the item, `SIGN_GLYPH.sajdahThanks`, `openSajdah`),
    named in the Key on a page that has it.
  - **Stops** (`stopset.ts`): None (the default: each word as it is read into the next), Āyah ends, or All stops, which adds each word
    with a sign that allows one, of the set of signs shown ([decisions.md](decisions.md), "The page with its stops drawn"). Each
    such word is drawn in its stop form and the next as a fresh start, the page's first word too where the page before
    ends on a stop. The stop data comes with the page ([packs.md](packs.md#stop-data)); without it the page is joined and a line says so.
    A stop that an option of the reader's changes is left joined, and a line names the option. Under All stops a switch (`light`, on by
    default) leaves out the signs that allow a stop but do not lean to it: صلى, and ز, ق and ص with the Indo-Pak signs; it names those of the
    set shown.
  - The text is set to the layout's width (`textWidthOf`), the same in both scripts, on its own number of rows.
  - **Signs of the stop** (`stopMarks`, on by default): a small filled triangle under each word that has more than one way to
    stop, a form of its own there, or an imālah or taqlīl read only there (al-Kisāʾī's hāʾ al-taʾnīth; an alif that comes back
    at a stop, 20:4:6). The last is told by the page's own word and the stop's item: the stop's text has one imālah sign more.
    A stop that only drops the last vowel or changes a madd's length has none; nor has any other change that only undoes the
    joining to the next word (an idghām, a ṣilah, a hāʾ or a hamzah read otherwise in waṣl). A tap on such a word opens its card, and the Key lists the page's. The page does not
    wait for the stop data: the signs come when it is in, and without it there are none.
    - **Where it stands:** under the word's end, below its ink and bars; along the word toward its start where something is in
      the way. It never reads as the next line's: a sign placed so that ink of a later line (a waqf sign, a tall letter, a
      header's frame, the sajdah's line), nearer to it sideways than it is wide, reaches as high as its lowest point (or within
      the least white under it) is placed anew, as is one the first search left on ink, under its own word and clear of all
      ink: with the full white, else the least, else at 85% or 70% of its size
      (`STOP_MARK`; `web/test/stopmarks_line.test.ts`).
- **The page size** (`fitPages`). First the page is fitted whole (Fit page: the largest size at which all fifteen lines
  fit the width and the height left; two pages in Compare on a wide screen share the width), then sized by the zoom: Fit
  page; Fit width (as wide as the reading area, at most 900 CSS px a page: a longer line is hard to follow); or a step
  of − / +, about 12% apart (`ZOOM_STEPS`), from the fitted size to 1,400 px.
  - The control is in the Settings tab, on one row: Fit page / Fit width, then − and +; a percentage of the fitted page
    stands between − and + only at neither fit. Keys: + or = larger, − smaller, 0 Fit page (not in a field or the
    margin; Ctrl/⌘ with them stays the browser's own zoom, and Ctrl+wheel is not taken). Kept per device (`zoom`),
    never in the hash.
  - **Default** (nothing chosen; `screen.ts` `defaultWidth`): beside the column, and on an upright screen, the fitted
    page, whole between its head and the foot line (`fittedWidth`). On a screen wider than tall under the page, where it
    would be narrower than 560 px: the area's width, at most 680 px; a scrolled text likewise on any screen.
  - A page larger than the reading area scrolls inside it, both ways (the margin stays put); a size change keeps the point
    at the centre of the view, else starts at the top and the right edge, where the lines begin (two pages: the left
    one). A pinch on a printed page is not taken: the browser's own stays (`touch-action`). In free text it is (below).
- **Free text** (`free.ts`; Free in Settings, Free text in the page-size menu): letters of any size, 14 to 120 px, and so any number
  of words in a line. The printed pages' words are one text, broken anew to the width with the least unevenness over a whole page (`breaks`),
  and justified as the print's lines are. A sūrah header and its basmalah keep lines of their own; where the letters are so large that the name is longer than the header's frame, the frame grows with it. A line that only gaps wider
  than `WIDE` would fill (two short words of very large letters) stands at its own width at the right (`eased`).
  - **The size** by two fingers on the text, − / +, Ctrl or ⌘ with the wheel (a trackpad's pinch), or the slider in Settings. While
    the fingers are down the text is only scaled; it is broken anew when they are lifted, and the word between them stays where it was.
    The percentage is of the letters on a 15-line page as wide as the text.
  - **Set in Settings:** the letter size; the line spacing (from `SPACING.min`, where lines still clear each other); the text width, up to
    the whole screen, 760 px (`COLUMN`) where nothing is set; the printed page numbers, a small number in the margin at the line in which each page of
    the print begins; each āyah on a new line. One button takes all of it back.
  - **By pages**, each screen is filled and the next begins with the word after its last, as in an e-reader. The page number is that of
    the layout last used. In Compare the second reading's lines are broken where the first's are (`sameLines`).
  - A reader who had the earlier "large text" is given free text, scrolled, with letters of the same size.
- **By pages or scrolling** (Browsing in Settings), for every layout. Scrolled, the printed pages stand one under another with their own lines, and free
  text runs on as one text with one running head over it. `scroller.ts` makes the pages about one and a half screens ahead and takes away those far
  behind; a page not made yet has a guessed height, and what a wrong guess leaves is put right when the scrolling has stopped, so nothing being read moves. The page
  number, the options panel and the Key follow the line an eighth of the way down the view. The place kept is a word and its height on the
  screen: it holds through a reload, another size, another width of the window and another layout. ← and → go to the next and the
  previous printed page, Space and Page Down a screen on, ↓ and ↑ a line or so.
  - The page's SVG has each glyph written out (`defs: false`): with `<use>` the browser took ten times as long to style a page,
    for the same picture. A row's height is known from the page's shape and is not measured, and rows out of view are not laid out
    (`content-visibility`).
- **The sūrah named beside the page** (the foot line, the document's title, over the column's pager, the scrolling free text's
  head when the line being read gives none, "you are here" in Go to) is the one the page's first word is in, as the running head has it
  (`nav.ts` `surahOfPage`, from `site.json pageSurah`, so it is right before the page is read). A sūrah whose header is a page's
  last line names the next page.
- **The running head and folio**: above the page a running head in Arabic (the sūrah of the page's first word on the
  right; on the left the juzʾ the page begins in, from `site.json`, and the ḥizb, or on a page where a quarter begins that quarter, in
  the words of the print's margin. With the Indo-Pak divisions, the juzʾ by that print and the part of it the page is in (the one
  that begins on the page, if one does), in its words: the first part adds nothing, and a juzʾ that begins further down the page
  is named beside the one the page begins in), a ribbon between them where the page or an āyah of it is bookmarked, below it the page number in Arabic digits; both
  2.6% of the page's width (13 to 22 px). The page's `h2` ("Warsh · page 3 · Al-Baqarah", read by
  `mobile/scripts/android.mjs`) is visually hidden for one page and a caption over each of two.
- **The margin** (`#margin`, `margin.ts`): the one place for every control, in four tabs: the reader (his seal and
  name), Choices (with the page's count), Go to and Page (the key, then the view settings). Nothing lies over the page.
  - **Wider than 960 px** it is a column of 400 px beside the page, always open (on the left in the Arabic interface):
    the reader's seal and name, then Next, Previous, the sūrah and the page field, then the tabs.
  - **Else** the page has a foot line under it (`#foot`): the seal and name, "sūrah · page N" (the reader tab), "N
    choices" and Go to. A tab opened grows up from the foot. The reader and Go to take the whole height; Choices, Page
    and the card take what they need, at most 60%, and scroll inside; on a screen lower than 480 px a tab takes the
    whole height. The page keeps its size and is not laid out again: it is cut between two lines, with the tapped
    word's line in view (`cut`, `room`); a page taller than the reading area (a low screen, Fit width, a zoom) is first
    scrolled, at once, so that the line lies in it (`bring`). The lift is written by the turner together with its own
    sideways move (`turner.ts` `lift`), so a drag or a turn keeps it. After a choice whose changed words are all out of
    that view, as it comes or after a choice, the page is scrolled to the first word changed and the cut moved to it
    (`seek`); when the margin closes the page goes back to where it was (`unbring`). The tab row ends in a Close button; Go to's Page tab has
    Next and Previous. Under a pane of the whole height the page, the foot line and the page buttons are inert.
- **Closing the margin or the card** (under the page): Close (✕ on the card), Escape, a tap on the page off the words,
  or a drag down by the tabs or the card's head (it follows the finger and closes past a quarter of its height or on a
  flick; a drag inside scrolled content scrolls), or the open tab pressed again; the focus goes back to what opened it.
  Back from a card opened from a pane (a row of Differences) shuts the card alone, and the pane is there again.
  Back closes it: opening pushes one history entry, and closing it
  another way takes the entry off, so Back never needs two presses (`backstack.ts`). In the Android app Back reaches the
  page by a few lines put into the activity (`withBack`, `mobile/scripts/lib/resources.mjs`); with nothing left to go
  back to, the app goes to the background.
- **The screen stays on** on a touch screen: `navigator.wakeLock` after the first touch, released while the page is
  hidden and after ten minutes with no touch; a refusal is silent.
- **The reader tab** (`#pane-reader`): the twenty from `site.json ruwat`, a row an imam, right to left in either
  interface: the imam's letter and name, then his two ruwāt, each a seal and a name in the interface's language (both
  names are in the button's accessible name). Under "The seven · al-Shāṭibiyyah" and "The three · al-Durrah". The seals
  of the seven are square and of the three round; the one read is filled madder (`aria-current`). Arrow keys move in the
  table as it is drawn (roving tabindex), Enter or Space chooses. `<select id="rawi">` stays in the DOM, visually hidden
  and out of the tab order, its option texts unchanged (the scripts read it). A rāwī change is a history entry. A rāwī's
  options and a page of his are asked for before anything changes (`canRead`), for a change of rāwī and for Compare: where
  they cannot be had, the page, the rāwī and what is stored stay, and a line says so.
- **Still**: where the device asks for less motion, and in the black-and-white page colour (screens without colour redraw
  slowly, and need not report either), nothing slides or scrolls smoothly, and the marks after a choice and the opening do
  not fade. The script asks `theme.ts` `still`; each of `app.css`'s rules under `prefers-reduced-motion` is said again for
  `data-theme=mono` (`theme.test.ts` holds both). Less motion keeps the colour fades (the controls', a choice's ground); black
  and white has none, by one rule over every element.
- **A field above a list that scrolls**: its label is positioned (`.f`). An Android phone's web view (Chrome 159) drew the
  focus ring of a field in a block that is not with the row squashed to a few px (`margin.test.ts`).
- **The foot line's place** is never cut short: where there is no room it takes a second line. Under 360 px the foot
  line's parts stand closer and the arrow by the name is left out.
- **Number fields** (the page's, Go to's page and āyah): in the Arabic interface they show Arabic digits and take either
  kind typed (`digits.ts`; a text field with a numeric keyboard, ↑ and ↓ stepping it).
- **Go to** (`#goto`): four tabs (← → between them). Sūrah: a search (the number; sūrah and āyah together, `2:255`, `kahf 10`, in either
  digits, `splitQuery`; the Latin name by its common spellings, `foldName`: without
  diacritics, ʿ ʾ marks, spaces, hyphens or the article, a doubled vowel as one, ee and oo as i and u, aw and ay as au and ai;
  the Arabic name without vowel marks: `matchSurahs`, a name that is the query first, then those that start with it), each row number, Arabic name, Latin name
  and first page, the current one marked "you are here"; an optional Āyah field: with it, the page that āyah starts on
  in the rāwī's own numbering (`ayat/`, fetched when Go to opens). For an āyah the sūrah has not in that count, the list
  says how many it has in place of the row (`noSuchAyah`), or offers Ḥafṣ's āyah alone where his count has it, and there is
  no jump. A page number
  typed alone, or after the word for page in either language, is offered as a row (`pageAsked`): first where the word
  was typed, else after the sūrahs; out of the muṣḥaf's range with nothing else to list, the range is said. A sūrah gone
  to has its first word framed as a changed word is, for it may begin far down its page. A line under
  the fields names whose count the numbers follow. Enter in either field takes the first of the list. The āyah gone to is boxed until
  the page is touched or turned. Two Arabic words, or one of three letters or more, are looked for in the text too (`search.ts`, its
  file fetched then): the āyāt are listed under the sūrahs. Where the rāwī's count gives an āyah another number than Ḥafṣ's, the list
  shows both ("Al-Baqarah 255 · Ḥafṣ 256"), and a number typed also gives the āyah that has it in Ḥafṣ's (2:255 for Warsh: his 255, and
  "Al-Baqarah 253 · Ḥafṣ 255" under it). Juzʾ: thirty buttons to `juzStart`, the page of the āyah it begins with, and the eight quarters of one juzʾ, for the sixteen
  ruwāt whose prints divide it so; with the Indo-Pak divisions, the buttons go to that print's starts and each juzʾ lists its
  four parts by the print's words, for every rāwī. Page: a field 1-604 with Go, and a slider that sets it. al-Kahf 45 is p299 for Warsh, p298 for
  Ḥafṣ. Bookmarks: the page read, kept or removed, and the list, newest first, of every rāwī or his alone; each opens in the rāwī it
  was made in. A bookmark holds a word, not a page number, so it is the same place in every page layout. One removed can be put back
  until Go to closes. While it is up it follows a page turn or a change of rāwī (`followGoto`); a field in hand, a search
  and where a list is scrolled stay. After a jump from it in the column the focus goes back to the page, for its keys.
- **History**: Go to, a sūrah, a juzʾ, the page field, a rāwī change and an example page (`data-go`) push an entry
  (`pushState`), so Back returns; a page turn, a toggle and a compare change replace it. The margin open under the page, or the card there,
  adds its own entry for as long as it is open. `popstate` and `hashchange` both apply a hash the page did not write
  itself.
- **Compare**: "Compare with another reader" under the reader table, then the second rāwī (focus starts on the current
  one; a comparison begun starts on the shortcut; Ḥafṣ first as a shortcut; the rāwī read is not offered). A wide screen
  draws the two side by side, the rāwī read on the left, each captioned; the column's head shows both seals and "Read
  one only", and the Choices tab becomes Differences: the count, then under a head that stays in place, each reader's seal and name over his column,
  a row for each pair of words with its āyah (a press opens the card; the list is one Tab stop, moved through by the arrows), "Next page
  where they differ", then the choices. Under the page the foot line gives way to the count ("32 differ" below 420 px; a
  press on it opens the Differences tab),
  the next page that differs, ≡ (the margin, on Go to, as at rest) and Done; on a phone, which shows one reading at a
  time (`screen.ts` `PHONE`), a two-part switch over them (`#cmp-a`, `#cmp-b`) flips it in place, and a wider screen
  under 960 px has the two side by side and no switch. While the second is being chosen, Cancel at the pane's head,
  Escape and the Reader tab pressed again each go back to choosing who is read. Choosing as the rāwī read the one
  compared swaps the two. Each word the two read differently by the choices set has a box on both pages; its card
  shows the other's word and the rules it has there, and the Key lists the pairs. The other marks keep their meaning
  (difference from Ḥafṣ); the Key says so.
  - **What differs** (`compare.ts` `compareReadings`, which the count, the boxes, the list and "Next page where they
    differ" all use): the word is written differently, or a rule of it gives the two different values (`wajh`, by the
    rule's `cat`). A rule line only one reader's view has is no difference where its value is nothing done (`none`,
    `sukun`, `tahqiq`, `fath`, `izhar`), or where the rule is listed only beside Ḥafṣ (`keys.yaml` `only_where:
    differs`) and this one does not differ from him; where it does (`tarqiq_ra`, `taghliz_lam`) the other has the other
    of the two values. Any other line one reader alone has is listed, with "—" for the side that has none. This is not
    `changedSlots`, which says what a choice changed in one reader's page, every line included. In the list, two words
    written the same have under them the rule's name and each reader's value, in the card's labels.
- **Turning the page**: a finger or pen dragged sideways moves the page with it, 1:1, and the neighbouring page comes in
  beside it (a muṣḥaf opens right to left: a drag to the right brings the next page from the left). Past 30% of the
  width, or on a flick (0.35 px/ms), the turn completes, else the page springs back, in 180-260 ms; at the first and
  last page the drag gives way less and less (`turn.ts`). A mouse does not drag, and a page wider than the area pans
  instead. A tap turns no page. Next, Previous, ← → and Page Down / Page Up slide the same way once (a second press finishes the first at once); with a mouse on a wide screen
  the new page fades in. A jump (Go to, a link, a rāwī) plays a short rise, which moves the page only (no opacity), so a
  throttled animation never leaves it invisible. With `prefers-reduced-motion`, and in black and white, the page just
  changes. After a page is drawn, the next and the previous are read and laid out when idle (three kept, `prepared.ts`); a neighbour not ready
  shows "Opening page N…". Nothing drawn ahead is announced or written to the link or storage. ← and → turn the page
  wherever the focus is, except where what has it takes them (a text field, the slider, a select, the tabs, a radio
  group, the reader table, the juzʾ grid: `margin.ts` `arrowsTurn`) and under a pane of the whole height.
- **Taps on the page** (`margin.ts` `tap`): a tap or a press of 500 ms on a word opens its card, wherever the word
  is. Off the words a tap closes the margin or the card where one is open, and otherwise does nothing.
- **Resume**: the last rāwī and page are kept in `localStorage` (`al-mushaf:reader:v1`) and opened when the URL has no
  `r=` / `p=` (the hash wins). Kept with them: the layout and the word the place is carried by, the page colour and size,
  `had` (the last three rāwīs whose pages were shown) and `boxes` (Marks, Highlight and Rukūʿ marks as the reader set
  them; what a link names goes before them). At the start, where the rāwī asked for (the link's, else the stored one)
  cannot be loaded, those of `had` and then Warsh are tried (`firstThatLoads`), a line says which is shown, and the one
  asked for stays the stored one.
- **What a link says:** its `c=` is read for the visit (`lentChoices`): where it differs from the reader's own, his stay
  stored until he changes a choice, and a note says the page is read by the link's choices, with "Back to mine". The same
  note line says an unknown `cmp=`, a choice in `c=` that the rāwī has not (it is left out), and an `at=` that is not in
  the muṣḥaf.
- **The tab's title** is the sūrah, the page, the rāwī and the name.
- **The first opening** (`tour.ts`, `tour_view.ts`, `#tour`): where nothing is stored and the link names no page and no
  rāwī, four steps in the margin over the app's own page, each done by doing it, then a last
  screen; Skip, on every step, goes straight to the reader's page; a link with a page never shows it, and the Settings tab's "Show the introduction again" does. Step 1 is the
  Reader tab's table, with the reader pressed on the front page chosen (`al-mushaf:picked:v1`, removed at the end), else Ḥafṣ; steps 2 to 4 are Warsh on the page of 2:6 with the default choices: a tap on the
  ringed word gives the card's words and its ruling of the two hamzahs; two rows of the panel set taqlīl and the badal, the word the
  choice changes ringed in its turn, and the step says what the data moved (`says`); the two readers' switch shows the page as Ḥafṣ reads it and back, with
  the count of the words that differ. While it shows, nothing is stored and the link is left alone, the page is turned by
  pages whatever the reader set, and his choices for Warsh are put aside; all of it is put back at its end, which opens
  the rāwī chosen in step 1 on al-Fātiḥah (asked for again: on the page he was on). Each new step moves the focus to its
  heading; Escape and Back go a step back; no key or swipe turns the page. In the column the last screen speaks of keys
  and tabs. A step longer than the screen keeps its scroll bar drawn (the twenty on a small phone), where the browser
  draws a page's own bar; iOS draws its own, only while scrolled. A step that changes a word out of sight scrolls it
  into view, as a choice in the margin does. `mobile/scripts` and the iOS probe skip it on a fresh install.
- **The app's notes** (`#footnotes`: `#linknote`, `#editionnote`): over the foot line, or at the foot of
  the column (their own place there: the pane over them is the shorter), never over the page or a pane; hidden while
  the margin is open under the page. `#linknote`: a link naming a rāwī the
  app does not have (`#r=nonesuch`, `?rawi=`) still opens Warsh, and says so (`link.ts`: `requestedRawi`,
  `unknownRawiNotice`; the id escaped and cut at 24 characters); one naming a rāwī by ways the app does not have (`#r=hafs-elsewhere`)
  opens his own reading, with the same sentence and without the link's choices ([packs.md](packs.md#the-ids-of-readings)). Dismissible; it goes at a change of rāwī or a link that
  names a good one.
- **For a screen reader** (`a11y.ts`): the drawing (the SVG or canvas, and the margin's marks) is `aria-hidden`; over it
  each page has a text layer (`.text-layer`, `lang="ar" dir="rtl"`), unseen, built from the page view the page is drawn
  from, so an option changes it. Each word is an element lying over the word drawn, and so are the āyah ends and the
  sūrah headings (`layerBoxes`): touch exploration finds a word where it stands, and a double-tap presses it. The layer goes on once the page is
  painted (placing it takes some 40 ms on a slow phone), at once where the focus is on a word or a card goes back to
  one (`wordsHeld`). One `<p>`
  per āyah or part of one, the words in reading order with the āyah end's sign and number last (the rāwī's own count),
  with no text between the elements, so that reading by paragraph says the words; an `<h3>` "سورة" and the name where a
  sūrah begins, then the basmalah line. The words are the view's (`text`, else `hafs`); pause signs (U+06D6-U+06DB) and
  the ḥizb sign are left out; the sajdah sign U+06E9 is kept (a listener should hear that there is a prostration). A word
  read otherwise than by Ḥafṣ is described after it: "differs:" and the rules' names, the words Compare would shade
  (`unlikeHafs`); a word with choices says so. Compare shows a layer per reading drawn. A page turn, a change of rāwī and
  the phone's A/B switch are said once in `#live` (polite); not the first page, an option toggle or a word tap; the two
  notes are said once in `#note-live`. After a swipe the new page's heading takes the focus; the heading says the juzʾ.
  Under the page the header's page buttons are read before the words (`aria-owns`). With the card up under the page, what
  lies behind it is `aria-hidden`; by touch the focus starts on the card's word alone. Of several choices the one on is a
  checked radio in a radio group (`.pick`, Compare's two readings; the arrows there move without choosing). A row of Differences is named by whose word is which and the rules that part them; "Copied"
  and what a search found are said.
- **By keyboard**: a skip link (`#skip`) leads to the page. The page's words are one tab stop (one for each reading in
  Compare): the arrow keys move between them in reading order, up and down change line, Home and End go to the line's
  ends, and an arrow past the page's edge turns it. Enter or Space opens the word's card, which takes focus and gives it
  back to the word on Escape. A frame is drawn on the focused word for keyboard focus alone: what the reader moves the
  focus to after a finger's press shows no ring and no frame (`data-touch`). The words carry no role, so the page reads
  on without "button" after each; a click on a word's element with no press of a pointer before it opens its card
  (`aloneClicks`), and a press of the mouse or a finger on it is the page's own, however it ends (`keys.ts`). The sheets take focus and give it back, and under a sheet the foot line and the page
  bar are inert. The segmented controls, tabs and radio groups are each one tab stop with arrow keys (`roving.ts`).
  `web/test/keyboard.test.ts` holds the markup and the wiring. Tried by keyboard and in a browser's tree, with axe-core
  (none found in the reader at rest, with the card, the sheets and Settings, in both languages; before the layer lay over
  the drawing), and once with TalkBack on a phone; what was mended after that pass is proved in the tree, not yet by
  TalkBack.
- **An error** drawing a page: a plain sentence and "Try again" in `#error`; the stack goes to the console (and under
  the sentence with `?dev`).
- **`?dev`**: the margin line numbers, the timing line (`#stats`), the Painter choice, the Lines setting, the slot range
  in the heading, "options preview" beside the name. `window.__last` (the last draw's timings and warnings) is set only
  with `?dev` and in the app.
- The page's own notes (`#notices`) are at its head. On a phone at rest only those that must be said show, over the page
  (`.always`); with Choices or Page open all of them are at the head of that pane (`placeNotices`), so what is left of the
  page is not covered, and under the other panes and the card they wait.
- The app's note (`#pack-note`, `app.ts`) sits over the pages on a wide screen; on a phone it shows at the top while
  the margin is open, unless the page has a note of its own.
- On a phone a page larger than the screen scrolls under a strip of the ground kept behind the clock and the phone's icons
  (`body::before`).

- **The interface's language** (Settings, and the first thing of the first opening's first step; `i18n.ts`): English or Arabic; until one is
  chosen, the first of the device's languages that is one of the two, else English. Arabic sets the whole
  interface from the right (the column is then on the left); the page, the way it turns and the place of Next and
  Previous are the same. The names of ruwāt,
  sūrahs, rules and ways to stop are the data's own in that language; an option's, which the data has in English alone, is in `ar_terms.ts`, and a book's name in `books.ts`. A change loads the document again at the same place.

### The options panel

`reader/panel.ts`, `settle.ts`. The Choices tab of the margin.

- Its head says how many choices differ from the rāwī's default, with Reset all. Then the page's rāwī-wide options,
  its places, the saved sets, and at the foot "All of his choices".
- A row is the label, the sublabel and the wajhs: two or three short ones side by side as one segmented control (a madd
  length with its alifs drawn), longer ones or more as rows with a dot; one line that names its verse
  ("al-Shāṭibiyyah 171–172"; a press unfolds the text) or, where no verse gives it, the book's pages, by the book's name
  (`books.ts`); and, where it helps, one plain note.
- A wajh that cannot stand with what is set, or that the page does not have, keeps its place, hatched and dimmed (a
  dashed edge in Black and white), with `aria-disabled` and still focusable. Pressing it changes nothing on the page: one
  line under the row says why (and the cite), with Switch, which sets it and clears what was in the way; or "Not on this
  page." A press elsewhere closes the line; it is said to a screen reader once.
- A key moved to follow shows its wajh selected, with a line under the row naming the key it follows.
- A choice holds through the whole muṣḥaf, at one place or on one word: the headings say which.
- Saved sets (`sets.ts`): the choices set now, kept under a name for the rāwī, and put back by a press. A set that has a
  choice the data no longer has is taken in part, as a link is.
- Reset all, a set put in place of the choices, a set removed and a set replaced by another of its name can each be undone
  from the line under the head, until the next change.
- All choices: three folded groups with their counts (rāwī-wide, places, farsh), a filter over them (a name, a sūrah or
  sūrah:āyah in either numbering, or an Arabic word with vowel marks ignored; a place is matched whole, so `2:3` is not
  2:30, and lists the page's own choices there too, `placeAsked`; a sūrah's name in either language, whole or its first
  three letters or more, is its place as well, `surahPlaces`); a group's rows are drawn when it opens,
  and a filter with at most 40 matches opens its groups itself. What is open and typed is kept across redraws.
- A link or stored choice that cannot stand is admitted in part, with one dismissible line naming what was left out. A
  page that still refused the settled choice would be drawn in its default reading with a neutral line.
- **A rāwī with other ways** (with the experimental setting on; `beside.ts`): at the head, the switch Ṭarīq between his own
  reading and the other, the page staying. While the other is shown: its warning, which cannot be dismissed, and "Read so
  in …", the books whose ways give all that is read (`ways.ts` `standing`), by their chains with their pages. A wajh that no
  one way gives with what is set is dimmed; its line names what it cannot stand with and the books that have it (their pages
  are under "Read so in"). A ruling that is one of those ways' options shows its pages and no verse of al-Shāṭibiyyah (`verseReader`); what
  is inherited keeps its verse.

### Settings

| Control | Effect | Hash |
| --- | --- | --- |
| Reader tab, Go to, the page field, Next / Previous | which page (arrow keys, Page Up / Page Down and swipes too); jumps are history entries | `r=`, `p=` |
| Choices tab | the reading choice | `c=key.wajh,…`, what the reader set and nothing else; a farsh wajh is written as its index |
| Key | the page's marks: a colour and its label per coloured letter, word bar or farsh word; where the page has madd signs, the three lengths drawn from the same outlines as the page's, each named by the catalogue's length name, and the two squares where the page has one | |
| Page colour (Settings) | Paper, Night, Black and white or As the device | not in the hash: `al-mushaf:reader:v1` `colour` |
| Language (Settings) | English or Arabic | not in the hash: `al-mushaf:lang:v1` |
| Page (Settings) | 15 lines (Madinah or Indo-Pak), 13 or 16, or free; the reader stays at the same words | `l=indopak13`, `l=indopak16`, `l=indopak15`; none for the Madinah print. Free is not in the hash: `al-mushaf:edition:v1` `free` |
| Browsing (Settings) | by pages, or scrolling | not in the hash: `al-mushaf:edition:v1` `flow` |
| Letter size, Line spacing, Text width, Printed page numbers, Each āyah on a new line (Settings, in free text) | how free text is set | not in the hash: `al-mushaf:edition:v1` `text` |
| Script (Settings) | Madinah or Indo-Pak | not in the hash: `al-mushaf:edition:v1` `script` |
| Pause signs (Settings) | the Madinah print's or the 13-line Indo-Pak one's | not in the hash: `al-mushaf:edition:v1` `pauses` |
| Juzʾ divisions (Settings) | the Madinah print's (ḥizb and its quarters) or the 13-line Indo-Pak one's (quarters of the juzʾ) | not in the hash: `al-mushaf:edition:v1` `divisions` |
| Stops (Settings) | none, the āyah ends, or every pause sign that allows one too, with or without صلى, ز, ق and ص | not in the hash: `al-mushaf:edition:v1` `stops`, `light` |
| Sign the words a stop changes (Settings) | the triangle under them, on by default | not in the hash: `al-mushaf:edition:v1` `stopMarks` |
| Install Wujūh (Settings, "On this device"; the site alone, and only where the browser can) | the browser's own prompt; on iPhone and iPad the steps, shown and hidden by the press | not kept: asked of the browser each time |
| Bookmarks (Go to, the word card) | | not in the hash: `al-mushaf:bookmarks:v1` |
| Saved sets (Choices) | | not in the hash: `al-mushaf:sets:v1` |
| Other ways of Ḥafṣ (Settings, "Experimental") | off unless turned on, with a warning that it is unfinished. The row itself is hidden but for who has it on, followed a link to such a reading, or opened the app with `?dev`. On: `data/v6-ways/` is read (nothing of it before), the Ṭarīq switch appears, and Compare can set the two readings side by side. A link, place, bookmark or set of such a reading opens the rāwī's own while off, with a line for a link, and is kept; one that does not load (no connection) does the same, says so on the page, and is still the last reading next time | `r=hafs-tayyibah`, `cmp=hafs-tayyibah`; the setting: `al-mushaf:edition:v1` `ways` |
| Keep everything offline (Settings tab; the site alone) | every file of `data/v6/`, the four layouts' `site.json` and `ayat/`, the IndoPak font, eight at a time; Stop, and it goes on where it was | not kept: what the worker's cache holds is asked each time |
| Save a copy, Bring in a copy (Settings tab) | the bookmarks and the saved sets as `wujuh-{day}.json`; a copy is added to what is there and replaces nothing; what is of a rāwī's reading by ways this app does not have is kept | a file of the reader's own |
| Page size (Settings tab; keys + − 0) | the whole page, the area's width to 900 px, or steps to 1,400 px; in free text the size of its letters | not in the hash: `al-mushaf:reader:v1` `zoom` |
| Marks (Settings) | letter colours and bars where the reading differs from Ḥafṣ (on by default) | `m=0` when off; also kept, `al-mushaf:reader:v1` `boxes` (so are Highlight and Rukūʿ marks) |
| Compare (Reader tab) | a second rāwī's page beside (wide) or switched in place (phone) | `cmp=<rawi>`; Ḥafṣ is `side=1` (still read and written) |
| Highlight what my choices change (Settings) | tints words that differ from the rāwī's default (`changedSlots`) | `hl=1` |
| Rukūʿ marks (Settings) | a small ع over the āyah end and a 56 px outer margin (right on odd pages, left on even; with the Indo-Pak divisions the other way, in the margin of their quarter words, which it widens by 24 px, every stack drawn smaller) with in-sūrah number, āyāt and in-juzʾ number; off by default; the text's draw list is the same on or off. The numbers are drawn at `digitScale` 1.3 and the stack fitted at `frameScale` 1.9 (`SLICE_STYLE.ruku`), so the ع and the āyāt count keep their size and place | `ruku=1` |
| Lines: Justified (Settings; the setting is shown only with `?dev`) | `fitMadina` at `DEFAULT_TEXT_WIDTH` with `DEFAULT_JUSTIFY` | default, not written |
| Lines: Justified (DigitalKhatt exact) | `fitDigitalKhatt` at DigitalKhatt's width | `fit=digitalkhatt` |
| Lines: Natural | no justification; font size so the widest line fits 1000 px | `fit=natural` |
| Painter (SVG / Canvas; only with `?dev`) | `toSVG` or `toCanvas` | not stored |
| Copy link (Settings) | copies the URL with the hash; in the apps, the site's address | |
| Share āyah (word card) | the āyah's words as read, in standard Unicode (`standard.ts`; the eased yāʾ's seat goes out as a yāʾ with U+06EC, which plain text cannot draw as the page does), its place and a link, to the device's share sheet, else copied | the link: `r=`, `at=` and `ay=1`, which boxes the āyah; none of the sender's choices |
| a word (a tap or click, or a press held) | the word card (below) | not stored |
| Stop here (word card) | below | not stored |

Example: `#r=warsh&p=19&c=badal.tul,madd_arid.ishba,farsh:10:50:2.1&hl=1`. A field the reader does not know is passed
over: `madd=0` in links from before 2026-12-24 turned the madd signs off, which are now always drawn.

The Settings tab is the Key, folded, then four groups under headings: Page (its lines, browsing, size, script, pause signs, juzʾ
divisions, page colour, copy link), Marks (the marks, the highlight of what the choices change), Stops (the setting, its sign, the sajdahs,
the rukūʿ marks) and On this device (language, bookmarks and saved sets, credits, the introduction, About, the readings' version)
(`margin.test.ts`). "Key" in a word's card and at the foot of the choices opens the tab with the Key unfolded.

For 1.2 s after a choice the words it changed are tinted as the highlight tints them, then let go (`flash.ts`), whether or not the
highlight is on. "/" opens Go to on its search field; the list of sūrahs is one Tab stop. The page field emptied and left goes back
to the page shown (`typedPage`).

While the first page is on its way, a bar under the mark fills as the five parts come in (the code, the font, the site's files, the
layout's, the first page; `opening.ts`).

**Madd signs** have no setting. Their places come with the page (`Readings.page`), so a page is drawn once, with its
signs; a page whose files cannot be had is not drawn (the error box, with Try again). The highlight and the card read the
view the options resolved to, not the drawn one.

**The word card** is shown in the margin in place of the tabs, with its own close button. At its head the word as the
rāwī reads it, with Ḥafṣ's beside it; under it, scrolling: one line for where it is (the rāwī's āyah and word, the count's
name and Ḥafṣ's āyah where they differ); rukūʿ numbers; the rules, those that differ first, with labels (never an id)
and the verse that gives each (the pages where none does; each madd rule with its length), Change under one that has a
choice; then the stop. At its foot, always in sight: Stop here, bookmark, share and report. The rules are the word's own and those its marks stand for (`cardRules`): a rule that joins two
words is kept on one of them, and the other's card names it "with the next word" or "with the word before". The text is
the reading's, not the drawn page's (no sign added, no maddah taken off).

The card's foot bookmarks the āyah, shares it, or reports a mistake. A report is the place, the word, the choices and the build
(`reportBody`), handed over four ways: by email to `CONTACT` (a `mailto:` link, `mailUrl` in `name.ts`; the device's mail app opens with
the details in it), shared by the device's own sheet (`send.ts`), put in the form for a new issue on the project's GitHub page, or copied.
Nothing is sent from the reader.

**Stop here**, at the card's foot (the verses over it can be longer than a phone's card), with the number of ways where there are several, redraws
the word in its stop form and the next word as a fresh start, the word framed by a dashed box. A stop of the setting has no box; its
card is the same, a way chosen there makes it the reader's own stop, and Read on joins it until the page is turned. Stop here and
Read on are one button in one place at the card's foot.

- Where the rāwī has several forms, a radio group of them, and only the chosen one drawn. They are grouped by ruling
  (`stopgroups.ts`; the maintainer's choice of layout, 2026-12-24): a line for each, with its lengths and endings (madd,
  qaṣr, sukūn, rawm, ishmām) as buttons beside each other, so that the nine ways of العلمؤا 35:28 are three lines; rulings
  that share what is done with an earlier hamzah stand under it (هؤلاء 2:31). The default is first, then the engine's
  order. The chosen one's verse, or its pages, opens under its own ruling, and a button chosen stays where it was pressed
  if the card can scroll so far. A stop opens on the way it is drawn in. Where the next word
  can be started on in several ways (al-ūlā, al-ism, Warsh's moved vowel), a second radio group of those. Where he does
  not go on from the next word (17:110, māl, a stop inside wayka'anna), a line says where he starts again.
- Where the word has an option that only a stop reads (al-Kisāʾī's two madhhabs of the letter before hāʾ al-taʾnīth), a
  radio group of its values, the one chosen drawn and kept for the rāwī's other stops (`localStorage` `atStop`, not in
  the link; Reset all clears it).
- A word with one form says how its end is read, with the pages; under it the ways of the last letter (sukūn, ishmām,
  rawm, each with its lengths), a list with nothing to press: they are said and not drawn.
- Read on, a page turn, another rāwī or an option ends it. The stop files are fetched with the page where the
  signs of the stop are on, else on the first press ([packs.md, "Stop data"](packs.md#stop-data)). Where they cannot be
  fetched, the page is shown in the default reading, or an option of the reader's changes a redrawn word, the card says
  so and the page is not touched.
- The stopped word lists no munfaṣil at its end and no ṣilah of a hāʾ, and draws no bar or colour of theirs: the muṣḥaf writes
  the waṣl form there, so the engine keeps the writing, but both rest on the next word, which a stop does not read. A munfaṣil
  whose hamzah is in the word itself (يَٰٓأَيُّهَا) is read at the stop too (wafi 73; budur 24, 65) and listed. Where
  the stop form changes a hamzah, the word lists no rule that speaks of that hamzah as read in waṣl (its ibdāl or
  taḥqīq, the muttaṣil, munfaṣil or līn before it, whose length the form's own name gives: wafi 114; the madd al-badal after it,
  which no page read settles), and a word with one such form names it with its pages. `writing_only`
  (`engine/src/stops/unread.rs`) takes them off in the data, and `./mushaf build` fails on a rule a stopped word keeps only
  because of the word after it, on the pages it reads again.
- Where the form moves the word's opening hamzah onto the word before (Khalaf and Khallād), that word is redrawn with the
  hamzah's vowel, as the text of Warsh writes his naql: خَلَوِاْ before اِلَىٰ. A tanwīn is drawn as it was, and a hāʾ
  that his own rule reads sākin loses that rule's line there (3:75:8, 3:75:16, 27:28:4) ([decisions.md](decisions.md), "The word before a stop by naql is written with the vowel").

## 8. Known limits and open items

| Item | State |
| --- | --- |
| Pack coverage | Every page of the four layouts, all twenty ruwāt, published in `data/v6/` for the site and the apps ([packs.md](packs.md)); an older schema is removed until the app is stable ([decisions.md](decisions.md), "An old schema is removed") |
| Basmalah between sūrahs | the line is drawn for everyone, whatever the way chosen (`bayn_suratayn` in Options, on a page with a sūrah's end or start; the default is no connection). Waṣl redraws the last word and the first; the basmalah joined, the last word of al-Sūsī's two (13:43, 14:52); the other ways nothing |
| Margin | ḥizb and juzʾ names are not drawn in the margin; only the rukūʿ marks and, with the Indo-Pak divisions, a quarter's word. That print writes the juzʾ's own name and number at a juzʾ's beginning too, which is not drawn. The quarters are not shown for Warsh, Qālūn, al-Dūrī ʿan Abī ʿAmr and al-Sūsī, whose prints divide the ḥizb in eighths. The juzʾ each page begins in is in the running head (from KFGQPC's Ḥafṣ data, the same for every rāwī; on p121 and p502 a juzʾ starts mid-page and the head names the earlier one) |
| Free text and scrolling | tried in a headless browser at phone and desktop sizes, and on one Android phone (Android 14, 2026-12-26) with touches sent through its devtools: the pinch both ways, a long scroll with no blank between pages, a screen on and back, the place kept over a reload, each printed layout scrolled; not by hand, nor on an iPhone. With the processor slowed four times, a printed page coming in while scrolling holds the page's own work up for 0.2 to 0.5 s (the scrolling itself goes on), and on a desktop scrolled at three screens a second the next page came up to 1 s late, the place blank until then; laying pages out on a worker would take that away |
| Reader shell | swipes, taps and the margin's keys were tried with synthetic events in a desktop browser and by hand on one Android phone; with TalkBack once, before its faults were mended. A tap turns no page, so on a touch screen the swipe is the only turn that needs no margin open. Beside the column at 1024 px two compared pages are about 265 px wide each. The āyah indexes ship in the app build but are not synced. Comparing under the page, the margin's tabs are reached after Done |
| Sūrah header | a double rule, a cartouche for the name and a star at each side, in ink (decisions.md, 2026-12-23 and 2026-12-27); its look is left for the design pass |
| Twelve ruwāt without a KFGQPC print | their city's numbering (`numbering.yaml`); Ḥafṣ's ḥizb and sajdah places (`own: false`) |
| Line breaks | DigitalKhatt's lines on all 604 pages; they differ from KFGQPC's line data on some pages and are kept for now (decisions.md) |
| Stops on a page | only a sūrah's last word is read at its stop (§3), so the pack's `waqf` key and stop rows exist only on those pages |
| Justification | one full line in seven has its letters narrowed, one in a hundred by more than a tenth; of the font's shrink features stock HarfBuzz runs one that is of use, and it relieves little; the ṣilah small wāw sits close to the next word ([Justification](#justification)) |
| Labels | `farsh_feature` (ishmām, ikhtilās, imālah, taqlīl) is no catalogue key (no choice; the catalogue's labels come from `data/labels.yaml`): its labels are `FEATURE_LABELS` in `web/src/labels.ts`, the feature's name transliterated ("farsh · ishmām"). A farsh choice's wajh is its group key (`text +name@at` where the group has a feature): the option shows the word and the feature's name, never the key (`featureLabel` in `reader/words.ts`); a bare text saved before a split reads the first group with it (`wajhIndex` in `pack.ts`, `wajh_index` in `engine/src/pack.rs`, `pick` in `engine/src/span.rs`) |
| Madd signs | A word stopped on with the ibdāl of its final hamzah, or the rasm's letter for it, with madd has the ordinary maddah and not the ṭūl sign: the same text is the tawassuṭ's ("Madd signs and the squares"). The ʿāriḍ is not shown. |
| Bar colours | several madd bars are close blues (badal, munfaṣil, muttaṣil, ʿāriḍ): with no text under the word, telling them apart rests on the legend and the word card. The colour table is provisional (`SLICE_STYLE`); the prints colour a whole differing word red with the differing letter blue, the render colours only the letters |
| Taḥrīr | constraints with a `cond` are published as `exception: true`. A catalogue with `relations` holds the condition by keys and places (`not_keys`, `cond_places`), so the page's refusal and the whole-reading check leave the excepted places out; a catalogue without `relations` leaves them unevaluated. `khallad_sakt_al_waqf` binds through the stop's form; the stop on شيء stays outside it |
| By-eye check | `tools/print_sheet.py` puts the printed muṣḥafs beside the render ([checks.md §6](checks.md#6-the-by-eye-check-for-rendering-print-sheets)) |
| Deployment | whether a reader's cached web code is the current build is not checked |

## 9. What is never published

Book text (quotations from al-Wāfī, al-Budūr and the others) stays out of the site, but for the text of the two poems,
which is published in the shawāhid file and nowhere else ([decisions.md](decisions.md), "The two poems"):

- `reduceCite` (`publish.ts`) cuts a cite such as `"010#26 wafi 257: <quotation>"` to `"wafi 257"`, and throws if the
  head still holds an Arabic character.
- The publish reduces every constraint cite and every stop's cites and runs `assertNoBookText` on every pack bundle and
  catalogue (`built.ts`, `assets.mjs`): any `cite` / `cites` field with an Arabic character fails it, in the stops too.
- `assertPublic` fails if a published catalogue keeps a prose field (`what`, `case`, `description`, `note(s)`, `cond`,
  `rule`, `whole`, `why`, `sources`, `labels_from`, `tables_seen`, `not_evaluated`, …) or any string with a maintainer's
  name or a date.
- Farsh wujūh, place words and stop-word texts are Qurʾānic word texts and are published.
- `data/layout/` holds no source text: `tests/test_lines.py` checks that `madinah15.json` has no Arabic character.

Licences in use (the credits, `web/src/credits.ts`, name them to the reader; `web/test/credits.test.ts` holds every package and font to a line there):

| Component | Licence | Where recorded |
| --- | --- | --- |
| `hb-madina.otf` (DigitalKhatt New Madina, digitalkhatt-js 78372d7) | OFL-1.1 (the font's own name table, IDs 0, 13, 14: copyright Amine Anane and Tarteel Inc.) | `tools/sources.tsv`; `assets.mjs` publishes `hb-madina.otf.LICENSE.txt` beside the font: its name-table notice and the OFL text of `fonts-madina/LICENSE` |
| `web/src/justify.ts` (port of `just.service.ts` and the page geometry, be4e771) | MIT | `web/licenses/digitalkhatt-js.txt`, header of `justify.ts` |
| `madinah15.json` line breaks and widths (from `quran_text_madina.ts`) | MIT (only ids and widths taken) | `tools/sources.tsv`, `render/lines.py` |
| KFGQPC texts (spine, sūrah names, prints for numbering and signs) | no licence file; treated as redistributable by the maintainer | `tools/sources.tsv` |
| Commissioner, Noto Sans Arabic, Marhey, Amiri (`web/src/fonts/`, the app's own faces) | OFL-1.1 | `web/licenses/{commissioner,noto-sans-arabic,marhey,amiri}-OFL.txt`; the build publishes `{font}.woff2.LICENSE.txt` beside each file, a bold with its face's text (`web/vite.config.ts`) |
| harfbuzzjs 1.6.4, with HarfBuzz compiled in it | MIT, and HarfBuzz's "Old MIT" | `web/licenses/harfbuzz.txt` |
| Capacitor and its plugins (the apps alone) | MIT | `web/licenses/capacitor.txt` |
| AndroidX, the Kotlin standard library and kotlinx.coroutines (the Android app alone) | Apache-2.0 | `web/licenses/android.txt` |
| Ours: the code; the data | MIT; CC BY 4.0 | `LICENSE`; `data/LICENSE.md` |
| `indopak.otf` (DigitalKhatt's IndoPak font, digitalkhatt-js d562f16) | OFL-1.1 (the font's own name table) | `tools/sources.tsv`; `assets.mjs` publishes `indopak.otf.LICENSE.txt` beside the font |
| `web/src/pause_shapes.ts` (the outlines of 13 signs of `indopak.otf`, digitalkhatt-js d562f16) | OFL-1.1, as the font | its own head; `tools/sources.tsv`; `indopak.otf.LICENSE.txt` beside the font |
| `web/src/margin_words.ts` (the outlines of three words in Amiri Bold 1.002, each drawn out and one tail made shallower) | OFL-1.1, as the font | its own head (the file's sha256); `amiri.woff2.LICENSE.txt` on the site, the family's |
| Indo-Pak 13-line scan (rukūʿ places, line breaks, pause signs) | not in `tools/sources.tsv`; only places, numbers and the signs' names are committed | `render/ruku.py`, `render/lines13.py`, `render/pause_signs.py` |
| QUL's layout of the Taj Company's 16 lines (Quranic Universal Library, Tarteel), the first draft of `indopak16.json` | CC BY 4.0: credit, the licence's name and that it was changed | `source.first_draft` in `data/layout/indopak16.json`; published as `indopak16/CREDIT.txt` (`layoutCredit`), linked from the credits |
| DigitalKhatt's lines of Qudratullah's 15-line print (`quran_text_indopak_15.ts`, digitalkhatt-js d562f16) | MIT | `tools/sources.tsv`; `source` in `data/layout/indopak15.json`; its credit is in the credits |
| Darussalam's 16-line page images | none named; only slot ids and row numbers are committed, no image and no text | `source` in `data/layout/indopak16.json`, `render/lines16.py` |
