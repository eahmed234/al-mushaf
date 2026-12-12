# Extraction: from book pages to `data/`

How the qirāʾāt books become the files under `data/`. For what each data file holds, see [data.md](data.md); for the
terms (uṣūl, farsh, rāwī, wajh, khulf, taḥrīr …), see [glossary.md](glossary.md); for the checks named here, see
[checks.md](checks.md); for the standing rulings behind the rules below, see [decisions.md](decisions.md).

Two rules hold everywhere in this document:

- **Book text is never committed to this repo.** The repo is public. `books/`, `pipeline/work/` and `pipeline/out/`
  are gitignored. Rows store page offsets or short quotes only inside `pipeline/out/`, which is its own private git
  repo (`al-mushaf-extractions`); commit and push there after each extraction run.
- **No fact from memory.** Every reading in `data/` cites a book and page. Model readers are told to use only the page.

## 1. The flow

```
 tools/books.tsv ──tools/fetch_books.py──► books/<slug>.txt + .pdf      (gitignored; MANIFEST.json: URL, size, sha256)
                                              │   tools/book.py: print a page, search, render a PDF page
                                              ▼
                        page packs: pipeline/work/<slug>/pNNN.txt       (gitignored; rebuilt, never committed)
                                              │   model readers (Sonnet subagents), one prompt per job
                                              ▼
                        rows: pipeline/out/<job>/<slug>/pNNN.json        (private repo al-mushaf-extractions)
                                              │   validate (quote on the page, known ruwāt, fields)
                                              ▼
                        builders ──► data/…                              (committed; facts with cites, no book text)
                                              │
                                              ▼
                        checks (checks.md) ◄── KFGQPC, al-Futūḥ, al-Budūr lookups
```

Two lines of work ran on this flow:

| Line | Prompt | Rows | Builders | Output | State |
| --- | --- | --- | --- | --- | --- |
| Uṣūl tables | `prompt_rules.md` (a second, unifying prompt and its scripts were retired on 2026-12-05) | `pipeline/out/rules/`, `pipeline/out/unified/` | built once from the rows (2026-11-26); since 2026-12-05 `data/usul/` is edited by hand, citing the page, and `anchor --write` places its listed words | `data/usul/` | goes with the old engine (stage 5, [usul-model.md](usul-model.md) §8); section 3 |
| Farsh | `prompt_farsh.md` (readers), `prompt_farsh_text.md` (writers), `prompt_budur.md` (al-Budūr verdicts) | `pipeline/out/farsh/{wafi,idah}/`, `pipeline/out/farsh_text/`, `pipeline/out/budur_verdicts/` | `farsh_books`, `farsh_text`, `farsh_ops`, `coverage` | `data/farsh_books/`, `data/farsh_text/` | the import is finished (all 114 sūrahs); corrections by hand (section 2) |
| Smaller lines | see below | | | | mostly done |

The smaller lines:

| Line | Prompt | Rows | Builder | Output | State |
| --- | --- | --- | --- | --- | --- |
| Taḥrīr (al-Ḍabbāʿ) | `prompt_tahrir.md` | `pipeline/out/tahrir/dabba/` | `python3 -m pipeline.tahrir pack A B` / `validate` / `build` | `data/tahrir/dabba.yaml`, `data/tahrir/budur.yaml` | done; output frozen |
| Verse counts | `prompt_counts.md` | `pipeline/out/counts/*.json` | `python3 -m pipeline.counts check FILE` / `build` | `data/counts.yaml` | done; output frozen |
| Rukūʿ marks (13-line scan) | `prompt_ruku13.md` (vision reader) | `pipeline/out/ruku13/pNNN.json` | `pipeline.ruku13_prep` (page images), `python3 -m render.ruku build` | `data/layout/ruku_indopak13.json` | done |
| al-Budūr gold set and pilot | `prompt.md` + `schema.json` | `pipeline/out/<run>/budur/` | `pipeline.pack budur`, `validate`, `gold`, `score` (its review sheet retired 2026-12-05) | `pipeline/gold/budur/` | done (pilot of 2026-11-25, `pipeline/PILOT.md`) |
| al-Budūr farsh (sūrahs 1-7) | `prompt.md` | `pipeline/out/baqarah/budur/` and others | `python3 -m pipeline.farsh budur PAGES`, `farsh_class --write` | `data/farsh/` | legacy: the API reads it only with source `budur` (`checks.api --farsh budur`) |

### Prompts

| File | Job |
| --- | --- |
| `pipeline/prompt.md` (+ `schema.json`) | one page of al-Budūr → rows (the pilot's extraction prompt, frozen) |
| `pipeline/prompt_rules.md` | one page of an uṣūl chapter of al-Wāfī or al-Īḍāḥ → rule rows |
| `pipeline/prompt_farsh.md` | one page of a farsh chapter of al-Wāfī or al-Īḍāḥ → farsh rows |
| `pipeline/prompt_farsh_text.md` | a writer batch (`pipeline/work/farsh_text/batch_NN.md`) → the option text of each farsh case |
| `pipeline/prompt_budur.md` | a lookup packet (`pipeline/work/budur/<label>.md`) → al-Budūr's verdict per place |
| `pipeline/prompt_tahrir.md` | one page of al-Ḍabbāʿ → taḥrīr rows |
| `pipeline/prompt_counts.md` | the ʿadd al-āy books → verse-count places per sūrah |
| `pipeline/prompt_ruku13.md` | page images of the 13-line scan → rukūʿ marks |

### Page packs

A reader gets one page file: `# <slug> page N`, then `## PAGE` (the page text from `tools.book.pages(slug)[N]`), then
`## NEXT PAGE BEGINS (context only)` (the first 600 characters of the next page). `python3 -m pipeline.pack budur A-B`
writes these for al-Budūr only, with the Ḥafṣ words the page speaks of; for any other book it raises
`NotImplementedError`. No command in the repo writes the al-Wāfī and al-Īḍāḥ farsh packs: they are written in that
format by a short script (not committed). `pipeline.tahrir
pack` writes al-Ḍabbāʿ's.

TXT page *n* = PDF page *n* = Aljam3 page *n*; for al-Wāfī and al-Īḍāḥ it is also the printed page.

```bash
python3 -I tools/fetch_books.py            # all books in tools/books.tsv into books/ (or name slugs)
python3 tools/book.py wafi 74              # print a page (or a range: wafi 74 76)
python3 tools/book.py budur -s 'REGEX'     # search; diacritics and tatweel ignored, alif forms folded
python3 tools/book.py wafi --pdf 74 p.png  # render a PDF page (needs pymupdf: the render extras, checks.md §5)
```

## 2. The farsh

`data/farsh_books/` holds all 114 sūrahs (one file per sūrah, `001.yaml` … `114.yaml`) and `data/farsh_text/` every sūrah
with a farsh place. They were built from the readers' rows (`pipeline/out/farsh/`, private) and the writers' texts; the import
is finished. The chapter pages are registered for all 114 (`pipeline.farsh_class.CHAPTERS`, Python ranges, end excluded):
al-Kahf's heading is on wafi 310 and idah 299 (idah 298 is blank), and the last chapters end at al-Wāfī p. 382 and
al-Īḍāḥ p. 395. The two files are generated: `farsh_books` from the rows, the fix tables below and `data/farsh_edits`;
`farsh_text` from those and the written texts.

The fix tables in `pipeline/farsh_fixes.py`, each entry with its page in a comment:

| Name | For |
| --- | --- |
| `PINS` | a row whose words fit more than one place: (book, page, keys) → the slots, from the quote |
| `FORMS` | a general row whose word takes forms the row's words cannot list: (book, page, key[, sūrah]) → a regex |
| `UNPIN` | places a row's words fit that its page excludes: (book, page, key) → slots removed |
| `EXTRA` | farsh an uṣūl chapter states and the farsh chapters do not repeat: whole rows with their quotes, so kept in the private rows repo (`pipeline/out/farsh/extra.yaml`, a comment above each row) and loaded here |
| `NOTES` | a remark the built file shows above a place's entry: first slot → lines |

`data/farsh_books/` is built, never edited by hand: a fix goes in a row or in these tables, a remark in `NOTES`; a
correction a row cannot make (a place's statements or text, or no place) goes in `data/farsh_edits/` (below).

Two rules decide a case's text without a row. **The base** (`farsh_books.mark_base`): the options Ḥafṣ is among
read his word (`base: true`); where he has a khulf across options only his first wajh in the book's order is base, so
the other readers of his second wajh get their own text (ضعف 30:54, wafi 281). **A sākin after the word**
(`farsh_text.sakin_after`, used by the writers' check): a text ending in a sukūn is refused before a sākin, and the
next word is the rāwī's own farsh text there when one is written, else Ḥafṣ's (بل 27:66: the readers of أَدۡرَكَ with
a hamzat qaṭʿ keep the lām sākin, wafi 336, idah 327).

Settled by the pages: al-Futūḥ's footnote and the books agree, or al-Budūr confirms the books. Everything else is put
for a ruling with the pages. **al-Wāfī wins a disagreement** until it is ruled. No reading changes on al-Budūr's verdict
alone (`checks.budur_lookup`: a packet of the places to look up, `pipeline/prompt_budur.md` for the reader, its sorted verdicts).

### Rulings from sūrah 18 on (ruled 2026-12-05; `docs/decisions.md`)

- **Ḥafṣ's four sakt places are farsh, not uṣūl** (wafi 310, the first verses of al-Kahf's farsh; budur 190): 18:1, 36:52,
  75:27, 83:14. Each is a farsh row whose other readers, the nineteen besides Ḥafṣ, read without the sakt. The rows come
  from the readers at each sūrah's batch (al-Kahf's at batch 18); no uṣūl rule and no engine change.
- **No basmalah wujūh for now.** Each sūrah is written as ended on, the next as begun on its own; no engine thaw for it.
  The basmalah table's two listed entries with no places stay as they are.

### Correcting the farsh by hand: `data/farsh_edits` (decided 2026-12-06)

From sūrah 18 on, the models drafted a sūrah's farsh and a person reviews it against the page. A correction,
a person's or an agent's, goes in `data/farsh_edits/SSS.yaml`, which both builds apply last, so it survives every rebuild
(the built files stay generated). The format is in [data.md](data.md#farsh_editssssyaml).

The farsh editor writes the file for you: `.venv/bin/python tools/editor.py` opens a page with each place of a sūrah,
its statements and texts, KFGQPC's word, and the cited book page. It checks an edit as it is typed (the file's rules,
and the writers' checks on its texts) and warns on a text that lost its marks, which the writers' check would read as
sākin. **Apply** rebuilds the sūrah, **Check** runs `tools/check.py`; a place whose edit was taken out shows as not
built until Apply. An agent edits the same file, so either can pick up where the other left off.

```bash
.venv/bin/python tools/editor.py              # the editor (http://127.0.0.1:8765)
python3 -m pipeline.farsh_edits show 9:19:2   # the place as an edit to copy: (1) its texts, (2) its statements, (3) none
python3 -m pipeline.farsh_edits apply 9       # rebuild data/farsh_books/009.yaml and data/farsh_text with the edits
python3 tools/check.py                        # the edit's problems, and what it changes in every rāwī's reading
```

A wrong text: an edit of kind 1. A reader in the wrong statement, a missed khulf, a wrong cite: kind 2 with the place's
statements (with texts, or without them for a writer at the next batch). A place the rows invented: kind 3. When the
row itself is wrong and a later sūrah repeats it (a "wherever it occurs" row), fix the row too: an edit covers only
the slots it names.

### The commands

```bash
python3 -m pipeline.farsh_books validate pipeline/out/farsh/wafi   # rejected rows by page
python3 -m pipeline.farsh_books combine 16 [--wafi A-B --idah C-D]  # writes data/farsh_books/016.yaml, prints problems
python3 -m pipeline.farsh_books stale [16]                          # built sūrahs whose file combine no longer makes (exit 1)
python3 -m pipeline.farsh_books compare 2                           # the books' table against al-Budūr's (data/farsh: sūrahs 1-7)
python3 -m pipeline.farsh_text pack 1 2 … 17                         # cases of every built sūrah; written cases carried by signature
python3 -m pipeline.farsh_text fill [--dry]                          # reuse, footnote brackets, farsh_ops' trusted rules; rest → batch_NN.md
python3 -m pipeline.farsh_text validate                              # pipeline/out/farsh_text/kNNN.json
python3 -m pipeline.farsh_text build                                 # data/farsh_text/SSS.yaml (data/farsh_edits applied last)
python3 -m pipeline.farsh_edits check | show SLOT | apply [N…]       # the hand corrections: check them, print a place as one, rebuild
python3 -m pipeline.farsh_ops measure                                # each rule against every written case (which rules are trusted)
python3 -m pipeline.coverage --book wafi --pages A-B [--rows farsh|rules] [--out FILE]
python3 -m checks.budur_lookup --surah 16 17 --packet | --sort       # al-Budūr's packet / its sorted verdicts
```

`farsh_text pack` numbers cases over all the sūrahs it is given, so give it every built sūrah.

## 3. Changing the uṣūl

The uṣūl are not frozen (decided 2026-12-11). What shows a change is `tools/recorded.py` (the model's own recorded output:
which rāwī and sūrah moved), `checks.api` against KFGQPC, and the pages ([usul-model.md](usul-model.md) §8). The old engine
and `data/usul/` go in stage 5; until then:

1. A table fix is an edit of its `data/usul/*.yaml` file, citing the page; if a listed entry's words changed,
   `python3 -m pipeline.anchor --write` recomputes its places. Add a test that fails without the fix, in the test module
   for that behaviour (`tests/test_imala.py`, `tests/test_badal.py`, …).
2. A known uṣūl problem is an entry of `data/usul_problems.yaml` (fields: `id` (unique, snake_case), `status` (`open` |
   `ruled` | `fixed`), `category` (a `data/usul` table, or `engine`), `slots`, `ruwat`, `engine` (what the engine reads),
   `page` (what the page or KFGQPC says), `cite`, `found` are required; `ruling` (for `ruled`: the ruling and its date),
   `commit` (for `fixed`), `note` are optional). Check with `python3 -m pipeline.usul_problems [--slot S:A:W] [--status open]`.
3. After any change to `data/usul` or the engine, run `python3 -m checks.usul_listed` (listed entries placed and never read).
4. An engine change meant to change no reading is proven with `tools/golden.py`:
   `python3 tools/golden.py take --label before` in a clean checkout of the base (`git worktree add`), copied into this
   checkout's `build/golden/before`, then `MUSHAF_NO_CACHE=1 python3 tools/golden.py take --label after`, then
   `python3 tools/golden.py compare before after` (byte for byte; exit 1 on any difference). `--only checks` takes about
   3 min, the whole run about 20 (the module's own estimate). It writes `build/golden/<label>/`.
5. `checks.api` and `checks.usul_debt` cache results in `build/cache/` keyed by one hash of every input file
   (`data/`, `sources/`, `books/`, and the code). Any change recomputes everything; `--no-cache` forces it;
   `python3 -m mushaf_data.cache clear` empties it.

## 4. Modules

Status: **live** (used now), **builder** (one-time builder; output committed), **sheet** (review-sheet generator,
writes `build/*.html` for marking by eye), **legacy** (kept for history or tests; not part of
current work).

### `pipeline/`

| File | Does | Status |
| --- | --- | --- |
| `farsh_books.py` | farsh rows → places → `data/farsh_books/`; `validate`, `combine`, `compare` | live |
| `farsh_fixes.py` | the hand fixes `farsh_books` applies, each read on its page: `PINS`, `FORMS`, `UNPIN`, `NOTES`, and `EXTRA` loaded from `pipeline/out/farsh/extra.yaml` | live (data) |
| `farsh_class.py` | `CHAPTERS` (farsh chapter pages per sūrah, read by `farsh_books`) and `END`; its CLI classes places of `data/farsh/` as rule or farsh (`--write`) | live (`CHAPTERS`, `END`); CLI legacy |
| `farsh_text.py` | option text: `pack`, `fill`, `validate`, `build`, `measure` → `data/farsh_text/` | live |
| `farsh_edits.py` | the hand corrections in `data/farsh_edits/` (decided 2026-12-06): checks them, applies them in `combine` and the text build; `show`, `apply`, `check` | live |
| `farsh_ops.py` | single-change rules for option text; `TRUSTED` is used by `farsh_text fill`; `measure` | live |
| `farsh_marks.py` | the (mark, letter) pairs a reading names, checked against a text; `READ` the page-read exceptions | live |
| `farsh_rasm.py` | the rasm kept (ruled 2026-12-04): `skeleton`, `RASM` (the muṣḥafs' real differences, with pages), `OPEN` (waiting for a ruling) | live |
| `coverage.py` | matn verses / statements with no kept row; reads `data/coverage_explained.yaml` | live |
| `validate.py` | quote-on-page checks, quotes → offsets; library for `coverage`, `farsh_books`, `score` | live (library) |
| `usul_problems.py` | validates and lists `data/usul_problems.yaml` | live |
| `anchor.py` | listed words of `data/usul` → places: `--write` rewrites the tables' places, else it reports (`--show`, `--flags`) | live (until `data/usul` goes) |
| `rules.py` | validates the uṣūl-chapter rule rows, compares with `data/profiles.yaml` | legacy (the uṣūl run of 2026-11-25) |
| `tahrir.py` | al-Ḍabbāʿ: `pack`, `validate`, `build` → `data/tahrir/` | builder |
| `counts.py` | verse-count readers' helper: `ayah`, `find`, `check`, `build` → `data/counts.yaml` | builder |
| `ruku13_prep.py` | page and margin images of the 13-line scan for the rukūʿ readers | builder (`render.ruku` builds the data) |
| `ruku13_sheet.py` | random rukūʿ marks beside crops of the scan; `build/ruku13/sheet.html` | sheet |
| `pack.py` | al-Budūr page packs with their Ḥafṣ words (al-Budūr only) | legacy (al-Budūr line); `parse_pages` is a library |
| `gold.py` | writes the gold set (`pipeline/gold/budur/`) from reviewed rows | builder |
| `score.py` | a run against the gold set: recall, precision | legacy (the pilot) |
| `farsh.py` | al-Budūr farsh rows → `data/farsh/` (sūrahs 1-7) | legacy |
| `farsh_text_sheet.py` | option texts beside KFGQPC; `build/farsh_text_review.html` | sheet |
| `PILOT.md` | the model pilot on al-Budūr pp. 16-25 and its conventions | record |
| `gold/`, `reviews/` | the gold set (offsets only) and review answers pasted back as JSON | record |
| `work/`, `out/` | packs (gitignored) and rows (private repo) | — |

### `tools/`

| File | Does | Status |
| --- | --- | --- |
| `fetch_books.py`, `books.tsv` | download the books into `books/`; `MANIFEST.json` | live (setup) |
| `book.py` | print, search, render pages of `books/` | live |
| `fetch_sources.py`, `sources.tsv` | KFGQPC texts and fonts, DigitalKhatt into `sources/`, sha256-checked (`--from DIR` copies) | live (setup) |
| `build_spine.py` | the Ḥafṣ spine `sources/spine/hafs.jsonl` from KFGQPC's official text | live (setup) |
| `test.py` | the test runner (checks.md §1) | live |
| `golden.py` | golden snapshot of engine output and check output; `take`, `compare` | live (engine refactors) |
| `check.py` | any edit to the farsh or the uṣūl, by hand or by an agent: its files checked, every rāwī's reading at the base and now with KFGQPC's and al-Futūḥ's verdicts ([checks.md §4](checks.md)) | live |

## 5. Sources and their roles

| Source | Slug | Role |
| --- | --- | --- |
| al-Wāfī (al-Qāḍī), on the Shāṭibiyyah | `wafi` | **record** for the uṣūl of the seven and, with al-Īḍāḥ, the farsh; aṣl versus farsh comes from its uṣūl sections; wins a disagreement until it is ruled |
| al-Īḍāḥ (al-Qāḍī), on the Durrah | `idah` | **record** for the uṣūl and farsh of the three |
| al-Budūr al-Zāhirah (al-Qāḍī) | `budur` | farsh of 1-6 was built with it; since 2026-12-02 a targeted third reading (looked up, never extracted in full); its per-rubʿ lists feed `checks.mudgham` and the imālah lists |
| al-Ḍabbāʿ, Sharḥ Itḥāf al-Bariyyah | `dabba` | taḥrīr of the Shāṭibiyyah (`data/tahrir/`) |
| Ghayth al-Nafʿ (al-Ṣafāqusī) | `ghayth-1`, `ghayth-2` | cited for single points; not extracted |
| al-Buḥūr al-Zākhirah | `buhur` | the matn verses behind al-Budūr; not extracted |
| Nafāʾis al-Bayān (al-Qāḍī) | `faraid` | **record** for verse counts |
| al-Bayān (al-Dānī) | `bayan` | second witness for verse counts |
| Murshid al-Khillān | `murshid` | third check for verse counts |
| al-Futūḥ al-Bāhira (via `../mushaf`) | — | **check only**: footnotes are the second reading of the farsh; rows are a test (`checks.futuh.readings`); never a source of data |
| KFGQPC's eight riwāyāt | `sources/kfgqpc/` | **check only**, word by word; its Ḥafṣ text is the source of the spine |
| 13-line Indo-Pak scan | `sources/indopak13/` | record for rukūʿ marks |

Each book names the ruwāt its own way: read its terms page before reading it (pages in [decisions.md](decisions.md)).
The surveys of the sources are in [03-usul-sources.md](03-usul-sources.md); `tools/books.tsv` and `tools/sources.tsv`
list where each file comes from.
