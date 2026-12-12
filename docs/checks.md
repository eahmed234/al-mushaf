# Checks: how correctness is established

What the tests and checks compare, what each needs, and which to run before you finish a change. For how the data is
made, see [extraction.md](extraction.md); for the data files, [data.md](data.md); for terms, [glossary.md](glossary.md).

Nothing in `data/` is trusted because a model wrote it. A reading counts as right when the book page says so (a cite in
the data) and the independent sources agree, or when the difference is read on its page and recorded with a reason.

## 1. Tests

### The suite

```bash
python3 tools/test.py                     # every tests/test_*.py, one process per module, across the cores (run before finishing)
python3 tools/test.py -j 4                # at most 4 processes (default: the CPU count)
python3 tools/test.py test_api test_farsh # only these modules
python3 tools/test.py -k engine_gaps      # only modules whose name contains it (repeatable)
python3 tools/test.py --changed           # only the modules the changed files reach (between edits)
python3 tools/test.py --changed --dry     # what --changed would run, and why; runs nothing
python3 tools/test.py --isolated          # each module in a fresh interpreter instead of forked from the runner
python3 -m unittest                       # the same tests in one process (slower)
python3 -m unittest tests.test_data tests.test_engine   # one or two modules alone
```

`tools/test.py` reads the Ḥafṣ spine once and forks each module's process from there. It prints one line per module
(tests, wall seconds, CPU seconds, OK/FAILED), the output of any failed module, and a total; exit status 1 if anything
failed.

A slow module does not hold the pool. Every run writes the seconds each test took to `build/test_times.json`
(gitignored); a module that took 25 s or more last time is split, by test, into jobs that run in parallel in forked
children, longest first (a class with a `setUpClass` stays whole; a module with `setUpModule` or `load_tests` is not
split; a subTest loop inside one test cannot be). The line then ends "in N shards", and the run fails if the shards'
tests do not add up to the module's. Until there are times, the modules in `HEAVY` (in `tools/test.py`) and every `test_model_*` are split.
The `test_model_*` modules also share what they would each build for themselves (every base word, the sign set, the
farsh variants, each rāwī's data files, and whatever a module's own `warm()` function looks up: the old engine's
occurrences the cases' places come from): the runner builds it once, while the first modules run, and forks them from
it. A case list (`CASES`) is one test per case, not a subTest loop (`one_test_per_case` in
`tests/test_model_rules.py`), so its cases spread over the shards. A new slow module needs nothing added; it is split
from its second run. `python3 -m unittest` does none of this and runs the same tests.

`--changed` maps each file `git status` shows (changed or untracked, against `HEAD`) to the test modules that import
it, through local imports too. A test module maps to itself. Docs, `build/`, the README and `STATUS.md` map to none.
Anything under `data/`, `sources/` or `tools/`, a test helper, or a Python file no test imports runs everything.
`--changed` is for between edits; the full run is what you run before finishing.

### What skips (`tests/needs.py`)

| Decorator | Needs | Set up with | Without it |
| --- | --- | --- | --- |
| `needs.sources` | `sources/spine/hafs.jsonl` and `sources/kfgqpc/` | `python3 -I tools/fetch_sources.py`, `python3 tools/build_spine.py` | most engine, KFGQPC, farsh and render tests skip |
| `needs.books` | `books/budur.txt` | `python3 -I tools/fetch_books.py` | tests that read book pages skip (coverage, placement, al-Budūr lookups …) |
| `needs.futuh` | the spine and al-Futūḥ's rows `../mushaf/out/vol1.jsonl` … `vol6.jsonl` | the sibling repo `../mushaf`, `./rebuild.sh` there | al-Futūḥ tests skip (`test_futuh*`, footnote pilot, waqf) |

`tests/test_page.py`'s glyph tests also skip without the render extras (uharfbuzz, pymupdf; §5). A run with skips is not a
full run: say so when you report it.

### The planted-error twin

Every check has a twin test that plants an error and asserts the check catches it: a missing rāwī, a missing cite, an
unknown wajh, a missing constraint, a rule planted out, a changed word, a shuffled list (`test_planted_*` in
`tests/test_data.py`, `tests/test_engine.py`; `tests/test_engine_gaps_*.py` run the KFGQPC check with each rule in
place and planted out). A check that has never failed on bad input may be passing for the wrong reason. When you add a
check, add its twin. `tests/shared.py` caches results only while no `mock.patch` is active, so a planted run always
recomputes.

### The web tests

```bash
cd web && npm test          # node --test test/ (the client: layout, justification, packs, labels, rukūʿ …)
cd web && npm run typecheck # tsc --noEmit
```

The web tests read the page views and packs under `build/`: build them first (§5). CI runs them on Node 24 (`.github/workflows/ci.yml`).

## 2. The checks

**The engine they read** (since 2026-12-10): `checks.api` and what reads its rows or calls the engine through public
calls (`checks.usul_debt`, `tools/check.py`, `tools/editor.py`, `tools/golden.py`, `tools/thaw_diff.py`, guard 1 of
`pipeline.usul_guard`, `pipeline.farsh_text_sheet`) read the engine `render/engine.py` picks: the uṣūl model by default,
the old engine with `--engine old` (on `checks.api`, `render.pack`, `render.page`) or `MUSHAF_ENGINE=old`. The checks
that reach into the old engine's own methods stay on it by name until stage 5: `checks.usul_listed` (a stop inside an
āyah), `checks.mudgham` (`_context`, `_occs`, `_wujuh`), `checks.futuh.fill` (the kubrā edition), guard 3 of
`pipeline.usul_guard` and `pipeline.gate` (`NoFarsh`). The model reads the books' farsh and the sughrā only:
`checks.api --farsh budur` needs `--engine old`. See [usul-model.md §8](usul-model.md#8-how-it-was-built-and-proved).

Status: **gate** (run by `pipeline.batch` or required before a commit of that kind), **occasional** (run when its
subject changes), **frozen** (no new work; kept runnable), **legacy** (from the spike; kept for tests or history).
"Inputs" beyond `data/` and the code: `S` = `sources/` (spine, KFGQPC), `B` = `books/`, `M` = `../mushaf` (al-Futūḥ's
rows), `O` = `pipeline/out/` (rows), `E2` = the render extras (section 5).

### `checks/`

| Command | Compares | Inputs | Status |
| --- | --- | --- | --- |
| `python3 -m checks.api [--surah N …] [--rawi R …] [--farsh books\|budur] [--show N] [--jobs N] [--no-cache] [--engine model\|old]` | the API's reading of whole sūrahs against KFGQPC's eight riwāyāt, word by word, vowel-aware; a word agrees if any single switch of the rāwī's wujūh gives KFGQPC's form. Default sūrahs 1-3, all eight ruwāt | S | gate |
| `python3 -m checks.api --quick` | the same for warsh, sūrah 3 (on the model about 1½ min cold, the old engine seconds) | S | between edits |
| `python3 -m checks.usul_debt [--surah …] [--rawi …] [--out build/usul_debt]` | every open `checks.api` difference: uṣūl-only (the engine's or a table's debt) or farsh-like; groups by cause; default all 114 | S | gate (the freeze, on the batch's sūrahs) |
| `python3 -m checks.usul_listed [--table T …] [--out build/usul_listed]` | every listed entry of `data/usul` with places, read through the API: applied, other, not read, misanchored …; exit 1 when an entry is not applied | S | gate after any change to `data/usul` or the engine |
| `python3 -m checks.farsh --books --surah N [--report] [--show N]` | `data/farsh_books` against KFGQPC: farsh differences KFGQPC shows that the table lacks, and the reverse. One sūrah per run (default 2). Without `--books`: `data/farsh` (al-Budūr); `--source futuh` against al-Futūḥ's rows | S (M for `futuh`) | gate (inside `pipeline.gate`) |
| `python3 -m checks.budur_lookup --surah N … [--places S:A:W …] [--hits] [--packet] [--sort] [--label L]` | finds al-Budūr's sentences for places the books and al-Futūḥ do not settle; `--packet` writes the reader's packet, `--sort` sorts the verdicts. No model call | B, M, O | gate (`batch --after`) |
| `python3 -m checks.counts [--surah N …]` | `data/counts.yaml`: arithmetic against the spine, and each count's verse ends against KFGQPC's eight prints; `build/counts.md` | S | occasional (counts or spine change) |
| `python3 -m checks.spine [--show]` | KFGQPC's eight riwāyāt align with the spine's projections without gaps | S | occasional (spine change) |
| `python3 -m checks.mudgham [--show N]` | al-Sūsī's idghām kabīr places in the engine against al-Budūr's per-rubʿ lists, whole Qurʾān; a list item with no pair that can merge (wafi 53) is reported apart (`no_pair`), not as a miss; `build/mudgham_check.md` | S, B | occasional (idghām change) |
| `python3 -m checks.kfgqpc [--show N]` | the spike's generator against KFGQPC on 1:1-2:20; also the alignment and normalising helpers `checks.api` uses | S (M for the CLI: not verified) | legacy CLI; live library |
| `python3 -m checks.waqf [--show N] [--rawi R]` | `mushaf_data.waqf` against every waqf form al-Futūḥ prints for Ḥamzah's ruwāt and Hishām (docstring names it `checks.waqf_check`: stale) | S, M | occasional (waqf change) |
| `python3 -m checks.futuh.footnote_pilot --surah N … [--out FILE]` | al-Futūḥ's footnotes and stating row labels against `data/farsh_text`, per (place, rāwī); no rows filled; `build/footnote_pilot_*.md` | S, M | gate (`batch --after`; its claims feed the gate and `farsh_text fill`) |
| `python3 -m checks.futuh.footnotes --surah N … [--show N] [--problems N]` | parses al-Futūḥ's footnotes and row labels into per-place statements; reports what it cannot parse | M | live (library of the pilot and the gate) |
| `python3 -m checks.futuh.farsh_text [--surah N …] [--rawi R] [--show N]` | the written option text against the forms al-Futūḥ's rows print for each rāwī (uṣūl folded); the only check for the twelve ruwāt KFGQPC lacks; `strict_same` is used by `usul_debt` | S, M | occasional |
| `python3 -m checks.farsh_written` | `data/farsh_text` as built: every letter a reading names («بإسكان العين») carries its mark; every group keeps Ḥafṣ's skeleton outside `farsh_rasm.RASM` (the muṣḥafs' real differences) and `OPEN` (waiting for a ruling); exit 1 on any | S | occasional (`tests/test_farsh_written.py` runs it) |
| `python3 -m checks.futuh.readings --upto A [--test A-B] [--book] [--vs-rows] [--show]` | every row/rāwī pair of al-Futūḥ's 1:1-2:20 reproduced by the engine (`--book`: from `data/profiles.yaml`) | S, M | occasional (the row test) |
| `python3 -m checks.futuh.fill_check --surah N … [--futuh] [--out FILE]` | the filler against the books' farsh text (1-6), or al-Futūḥ alone (7-); `build/fill_check.json` | S, M | frozen (with `fill`) |
| `python3 -m checks.futuh.fill --surah N [--show N]` | fills al-Futūḥ's jamʿ rows with the ruwāt the engine places in them | S, M | frozen (library still imported by the pilot and `fill_check`) |
| `python3 -m checks.futuh.farsh_futuh --surah N … [--write]` | farsh from al-Futūḥ alone; `--write` made `data/farsh_futuh/` (deleted) | S, M | frozen: never `--write` on new sūrahs |
| `python3 -m checks.futuh.rows [--show]` | loads al-Futūḥ's rows for the spike passage, rebuilds elided rows; `build/rows.jsonl` | M | live library; CLI legacy |
| `python3 -m checks.futuh.learn [--upto A] [--show]` | profiles learned from rows (the spike's first approach). Docstring says `checks.profile`: stale | M | legacy (library of `readings`) |
| `python3 -m checks.futuh.farsh [--show]` | farsh places found from the rows' letters (spike day 2). Docstring says `checks.farsh`, which is a different module: stale | M | legacy (library of `readings`) |
| `checks/sheets/review_profiles.py` | the profile review sheet; its template and page images are reused by the `pipeline/` sheets | M, E2 | live library; CLIs legacy |
| `checks/sheets/render.py` | a small HarfBuzz preview renderer | E2 | live library (`render/page.py`, `tests/test_page.py`) |

### Checks outside `checks/`

| Command | Compares | Inputs | Status |
| --- | --- | --- | --- |
| `python3 -m pipeline.coverage [--book wafi idah] [--pages A-B] [--rows farsh\|rules] [--out FILE]` | every matn verse and reading statement of the books' chapters with no kept row; reads `data/coverage_explained.yaml` | B, O | gate |
| `python3 -m pipeline.gate --surah N …` | the pre-writer gate (extraction.md §2) | S, B, M, O | gate |
| `python3 -m pipeline.usul_freeze`, `pipeline.usul_guard frozen\|usul\|farsh` | frozen files; words of the frozen sūrahs; `data/usul` entries; farsh against uṣūl (extraction.md §3) | S | gate |
| `python3 -m pipeline.usul_problems` | `data/usul_problems.yaml` well formed; lists entries | — | gate |
| `python3 -m pipeline.farsh_text validate` | every written case: letters, features from the closed set, no duplicate groups, the letter a reading names carries its mark (`pipeline/farsh_marks.py`), the rasm kept (`pipeline/farsh_rasm.py`) | O | gate |
| `python3 -m pipeline.farsh_books validate DIR` | rows: quote on the page, known ruwāt, fields | B, O | gate |
| `python3 -m pipeline.farsh_books stale [N]` | each built `data/farsh_books` file is what `combine` makes from today's rows, fixes and `data/farsh_edits` (a hand edit or an unrebuilt change is caught); exit 1 on any; about 5 minutes for 1-17 | S, O | gate (`batch`'s first half, the other built sūrahs) |
| `python3 -m pipeline.farsh_edits check` | `data/farsh_edits` well formed: names, slots on the spine and in the sūrah, one kind per edit, cites, every rāwī with a reading, khulf; a text edit at a place that exists | S | `tools/check.py` |
| `python3 -m mushaf_data.occurrences` | al-Budūr's imālah lists against the detectors | S, B | occasional |
| `python3 -m mushaf_data.profiles` | the profile table, expanded and validated | — | occasional |
| `python3 -m render.ruku check` | the committed rukūʿ data against the print's own counts and numbering | S | occasional |
| `python3 tools/recorded.py check [--quick] [--surah …] [--rawi …] [--jobs N]` / `take [--accept]` | the model's own output against `tests/recorded/model.json`, with the old engine refused (§ "The model's recorded output") | S | gate for any change to a rule, a statement or the data they read |
| `python3 tools/golden.py take` / `compare` | engine output and check output, byte for byte, before and after a refactor | S, M | gate for refactors meant to change nothing |

### The model's recorded output (`tools/recorded.py`)

What it proves: the model's reading of every sūrah for every rāwī is what it was when the record was taken, and it needs
no other engine to say so. For each (rāwī, sūrah) the capture is `tools/golden.py`'s (`golden.capture`: every word read
with marks, the reading at the sūrah's end, `choices()`, and every non-default reading `checks.candidates.candidates`
asks for: single switches, pairs, taḥrīr fallbacks, each read whole) and, for the stops, each āyah read as its own passage
stopping on its last word (default choice, with marks; and once per label of the `waqf` choice where `choices()` offers
one). `tests/recorded/model.json` holds three hashes per row (2,280 rows, format 2, about 175 KB): `default` (the default reading,
its end, `choices()`), `options` (every other reading) and `stops` (the āyah-by-āyah stops, every rāwī: madd ʿāriḍ, hāʾ
al-taʾnīth, tanwīn and the stop forms of the hamzah), so a failure says which moved. The file holds hashes only, no text. The capture runs with `mushaf_data` refused (the
finder of `tests/model_no_old_engine.py`), and each job checks that nothing of it loaded.

```bash
python3 tools/recorded.py check --quick                  # between edits: the fixed subset QUICK, 22 rows, about 70 s of CPU
nice taskset -c 0-6 python3 tools/recorded.py check --jobs 7    # before finishing an engine or statement change: all 2,280 rows, about 60 min on 7 cores (the take: 3,616 s wall, 17,941 s CPU)
python3 tools/recorded.py check --rawi warsh --surah 2   # one rāwī or sūrah (--rawi, --surah take lists and ranges)
nice taskset -c 0-6 python3 tools/recorded.py take --accept --jobs 7   # re-record after an intended change
```

`tests/test_recorded.py` runs the quick subset inside `tools/test.py`, with broken rules and statements it must fail on.
`QUICK` is chosen so that every key of `data/statements/keys.yaml` is a rule of some row of it (the test asserts this
with `uncovered`); the keys no row of the record holds as a rule at all are named in `UNRECORDED`, with the reason:
`taghliz_lam` and `tarqiq_ra` (no rule yet), `hamzatayn_waqf` (no capture, stops included, holds it as a rule) and keys with no values or no table. A change to what reads those is not
caught by the record. The stop-form keys `hamz_waqf_final`, `hamz_waqf_mid`, `hamz_waqf_zaid` have no `Rule` (the waqf
stratum writes the word's `waqf` label): a row holds one where an āyah's stop forms change a hamzah of that class
(`stop_keys`: final, made medial by a zāʾid letter, medial).

After an intended change: `check` prints every row that differs and, where the full capture of the recorded state is on
disk (`build/recorded/<rāwī>/<sūrah>.json.gz`, written by `take`, gitignored), the words: rāwī, sūrah, slot, field,
before → after. Read them (a shown image for anything judged by eye), then `take --accept` for the rows touched (all if
unsure). `take` without `--accept` prints the rows whose hash changed and writes nothing. Commit the new
`tests/recorded/model.json` with the change that moved it; a diff of that file lists the (rāwī, sūrah) rows.

### Where the headline numbers print

Do not copy numbers into docs; run the command.

| Number | Printed by |
| --- | --- |
| KFGQPC agreement, explained and open | `checks.api`: lines `total: …`, `of the N that differ: explained … open …` |
| Guard 4 (small wāw / yāʾ) | `checks.api`: line `small wāw / yāʾ …` (must be 0) |
| Uṣūl debt | `checks.usul_debt`: counts at the top of `build/usul_debt.md` |
| Listed entries not read | `checks.usul_listed`: `build/usul_listed.md` |
| Coverage, open items | `pipeline.coverage`: the summary line ends with explained / open |
| A batch's state | `build/batch_<label>.md` |
| Test count | `python3 tools/test.py`: the total line (each test counted once, shards included) |

## 3. The explained registers

A difference a check finds is **open** until someone reads it on its page and decides. It then becomes one of:

| Finding | Goes to |
| --- | --- |
| an error in a farsh row or text | a fix in `pipeline/out/` or the `pipeline/farsh_fixes.py` tables, rebuilt (extraction.md §2) |
| an error in the uṣūl or the engine | an entry in `data/usul_problems.yaml` (status `open` or `ruled`); fixed only in a reviewed thaw (extraction.md §3) |
| not an error: the print's convention, or a limit of the check | an entry in an explained register, with a cite and a reason |

| Register | Read by | Entry | Rule |
| --- | --- | --- | --- |
| `data/kfgqpc_explained.yaml` | `checks.api` (and `usul_debt`, the freeze) | a group: `id`, `reason`, `cite`, `words` (a count), `ruwat` (rāwī → slots) | a (rāwī, slot) is explained only if listed; there are no patterns, so a new word stays open. A batch adds an entry only for a print convention. |
| `data/coverage_explained.yaml` | `pipeline.coverage` | `book`, `rows` (farsh \| rules), `kind` (unit \| statement \| unplaced), `page`, `verse`, `at`, `n`, `reason` | the item was read on its page and needs no row (an introduction, a rule a table already carries, a row in the next unit …) |
| `data/farsh_usul_explained.yaml` | guard 3, the freeze | a list of groups: `id`, `slots`, `ruwat`, `kind`, `cite` (`pipeline/usul_guard.py` `explained_farsh`) | a guard-3 finding read on its page and found right (the farsh changes the letters a rule needs, or the rule's loss is the reading); a `note` says why. Started by batch 18-114 |
| `data/usul_problems.yaml` | the freeze | see extraction.md §3 | `open`/`ruled` entries cover their (rāwī, slot) pairs so the batch can go on; it is a list of known problems, not of explanations |

Rules:

1. Never add an explained entry to make a number go down. The entry must name a page or a print and say why.
2. Explained registers are not frozen: an entry there hides a difference from every check, so each new one needs a
   review.
3. No book text in a register: page, verse number and an English reason only.
4. When a fix makes an explained difference agree, remove the entry.

## 4. What to run before finishing a change

### After any edit to the farsh or the uṣūl: `tools/check.py`

One command for an edit made by hand or by an agent: it finds what changed, checks those files, and reports what the
edit changes in the readings, word by word, with KFGQPC's and al-Futūḥ's verdicts beside each change.

```bash
python3 tools/check.py                  # your uncommitted edits against HEAD
python3 tools/check.py --base main      # everything since main, committed or not
python3 tools/check.py --surah 18       # read these sūrahs, whatever the edit touched
python3 tools/check.py --tests          # also run tools/test.py --changed (after a data edit: the whole suite, minutes)
python3 tools/check.py --json           # the report as JSON (for an agent)
```

It prints a summary and writes the whole report to `build/check/report.md` (and `report.json`). Exit 1 means
something to fix (**Problems**); **To look at** lists what a person should read but need not block (exit 0).

| Stage | What it checks | Reported as |
| --- | --- | --- |
| What changed | `git diff BASE` and untracked files; changed farsh places, farsh texts (a moved case key or `from` index is not a change), farsh edits, uṣūl entries (guard 2); farsh rows changed in `pipeline/out` | the list |
| Well formed | `data/farsh_books` (fields, rāwī ids, cites, places on the spine and in the sūrah), `data/farsh_edits` (`farsh_edits check`), `data/farsh_text` (all twenty, one base group with Ḥafṣ's word, khulf, each `from` naming an option whose readers include the group's: catches the two files disagreeing and an entry inserted above others), `data/usul` (wajh ids the table declares, cites), listed places `anchor --write` would change, `data/usul_problems.yaml` | a problem, only when the base did not already have it |
| Readings | every rāwī's reading of the sūrahs the edit reaches (a farsh file: its sūrah; an uṣūl table or the engine: all 114), at the base and now: text, the texts of his other wujūh, rules, farsh statements; KFGQPC's verdict for the eight it prints | the changes, grouped by word; a word that agreed with KFGQPC and now differs (not in `kfgqpc_explained.yaml`) is a problem |
| Witnesses | al-Futūḥ on each farsh word whose text changed (needs `../mushaf`); guard 3 and `checks.farsh_written` on the farsh sūrahs (all built ones after an uṣūl change) | a new guard-3 or farsh_written finding is a problem; al-Futūḥ newly differing is to look at |
| Stale | the built farsh files against what their rebuild makes now: `farsh_books stale` for an edited farsh file or edits file (every built sūrah when rows or `pipeline/farsh_*.py` changed, about 3 min), and `data/farsh_text` against the text build (about 5 s), naming the slots. Needs the private rows and written texts | a problem: a hand edit of a built file (move it to `data/farsh_edits`), an edit not applied (`python3 -m pipeline.farsh_edits apply N`), or an edit the build refuses |
| Book text | Arabic runs added to changed files: 15 words or more in `data/`, 6 or more elsewhere (Ḥafṣ's and a reading's words skipped) | to look at |
| Tests (with `--tests`) | `tools/test.py --changed`: after a data edit the whole suite, about 7 min with the result cache cold, so off by default; run `python3 tools/test.py` before you commit | a failure is a problem |

Timing on 8 cores: a farsh edit to one sūrah reads 20 (rāwī, sūrah) pairs at the base and now (sūrah 2: about 25 s
each; the whole check about 1½ min); an uṣūl edit reads all 114 sūrahs twice (about 2 min each; the whole check
about 5½ min). Readings and guard 3 are cached per tree in `build/cache/check/`: the base is read once, and a rerun with
no further edit takes about 10 s. An uṣūl change lists every changed word, so the report counts them by kind of change
first. A changed frozen file is reported as a thaw: the counts show what it touched, and the thaw's proof is still
`tools/thaw_diff.py diff --tables …` ending `other: 0` (extraction.md §3).

`python3 -m checks.api --quick` and `python3 tools/test.py --changed` are for between edits. Before you finish:

| Change | Run | Also |
| --- | --- | --- |
| Docs only | nothing (`python3 tools/test.py --changed --dry` shows 0 modules) | check the links |
| Farsh data (`data/farsh_edits`, rows, `farsh_fixes.py` tables; the built `data/farsh_books`, `data/farsh_text`) | `python3 tools/check.py`; in a batch, the half that covers it (`pipeline.batch --surah … [--after]`); then `python3 tools/test.py` | `checks.api --surah` on the sūrahs touched; `checks.farsh --books --surah N` per sūrah; `python3 -m pipeline.farsh_books stale` |
| Uṣūl data (`data/usul`, other frozen data) | only in a thaw: `python3 tools/check.py` (what the change touches), `pipeline.batch … --thaw "reason"` or the guards alone; `python3 -m checks.usul_listed`; `checks.api` and `checks.usul_debt` on every built sūrah; `python3 tools/test.py` | update `data/usul_problems.yaml` (status `fixed`, commit) |
| An explained register | `python3 tools/test.py`; the check that reads it | the entry is reviewed |
| Engine (`mushaf_model/`; the old `mushaf_data/` only in a thaw) | `python3 tools/test.py`; `python3 tools/recorded.py check --quick` between edits, the full `check` before finishing; `checks.api` on every built sūrah; `checks.usul_debt`; `checks.usul_listed`; guard 1 (`python3 -m pipeline.usul_guard frozen --surah 1-15`) | meant to change no reading: `tools/golden.py` take before and after, `compare`; an intended change: `recorded.py take --accept` |
| A check (`checks/`) | `python3 tools/test.py`, including its planted twin (add one if it has none) | run the check itself on the sūrahs it covers |
| Render (`render/`, `web/`) | `python3 tools/test.py`; `cd web && npm test && npm run typecheck` | packs changed: `render.pack prove` (see [render.md](render.md)); anything judged by eye: a print sheet (§6) of the pages it touches |

A run cut short, or with skips from missing inputs, is reported as such, with what did not run.

## 5. The render extras

Plain `python3` with PyYAML runs the engine, the tests and almost every check. Commands that shape text or read PDFs
need the `render` extras of `pyproject.toml` (uharfbuzz, pymupdf, fontTools, numpy, Pillow), installed in the repo's
own virtualenv:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[render]"
.venv/bin/python -m <module> …        # from the repo root
```

The al-Futūḥ checks (`checks/futuh`, optional) also import al-Futūḥ's reader lexicon from the sibling repo
`../mushaf`; they put it on the path themselves and skip when it is absent.

| Command | Why |
| --- | --- |
| `pipeline.farsh_text_sheet` | page images (pymupdf) beside the rows |
| `pipeline.ruku13_prep`, `pipeline.ruku13_sheet` | scan images (Pillow) |
| `checks.sheets.review_profiles`, `checks.sheets.render` | pymupdf and uharfbuzz |
| `tools/book.py SLUG --pdf PAGE OUT.png` | pymupdf |
| `render.page … --shape-dump`, `render.layout` | uharfbuzz, pymupdf (the plain views of `render.page` run with `python3`) |
| `tools/print_sheet.py` | pymupdf (run it as `.venv/bin/python -I tools/print_sheet.py …`), Node for `web/`, rsvg-convert for the PNG (§6) |
| `tests/test_page.py` glyph tests | skip unless the environment is there |

The checks that read al-Futūḥ (`checks.futuh.*`, `checks.waqf`, the gate, the pilot) need `../mushaf/out/vol1-6.jsonl`
(built there by `./rebuild.sh`) but run under plain `python3`: they add `../mushaf` to the path themselves.

## 6. The by-eye check for rendering: print sheets

The printed muṣḥafs (`books/*-ED-6.pdf`, gitignored, image-only, one per qāriʾ, two for al-Kisāʾī) are the main
thing a render is checked against by eye. Each is the Madinah 15-line page with the letters that differ from Ḥafṣ
coloured, waqf and count signs, notes in the outer margin, and after page 604 a colour key and the qāriʾ's uṣūl.

```bash
.venv/bin/python -I tools/print_sheet.py warsh 3 19      # build/print_sheets/warsh_p003.png, …_p019.png
.venv/bin/python -I tools/print_sheet.py rawh 5 --suffix before   # keep a sheet from before a change
.venv/bin/python -I tools/print_sheet.py --key yaqub      # build/print_sheets/key/: the pages after 604
.venv/bin/python -I tools/print_sheet.py --offsets        # the foot's page number at pages 1, 302, 604 of every book
```

A sheet is the print's page (left) beside ours (right, `npm run render --png`, justified, marks on). A missing view is
exported first with `render.page` (default reading). `tools/print_books.json` maps each book to its file, its offset
(muṣḥaf page n is PDF page n + 4 in all twelve, read at pages 1, 302 and 604 from the number printed at the foot,
2026-12-04) and whose text its main lines follow, read from the covers: Qālūn, Warsh (al-Azraq), al-Bazzī (Qunbul in
the margin), al-Sūsī (al-Dūrī), Hishām (Ibn Dhakwān), Ḥafṣ (Shuʿbah), Khalaf (Khallād), al-Layth (al-Dūrī ʿan
al-Kisāʾī; two books, the ijmālī and tafṣīlī madhhab in the imālah of hāʾ al-taʾnīth), Ibn Wardān (Ibn Jammāz),
Ruways (Rawḥ), and Khalaf al-ʿĀshir, whose own description (muṣḥaf p615) says Isḥāq and Idrīs do not differ in it. A
rāwī of the margin gets the same print page, labelled so. A missing PDF is a one-line message, not a traceback. The
series' colour key (muṣḥaf p612 in each): black is Ḥafṣ and what agrees with him; red with blue marks a word that
differs from Ḥafṣ, the blue on the letter that differs.

