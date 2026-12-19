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
python3 tools/test.py --before-push       # what tools/ship.py runs: GitHub runs the rest on the push (section 4)
python3 tools/test.py --isolated          # each module in a fresh interpreter instead of forked from the runner
python3 tools/test.py --strict            # CI: also fail on any skipped test that tests/ci_skips.txt does not list
python3 -m unittest                       # the same tests in one process (slower)
python3 -m unittest tests.test_data tests.test_api   # one or two modules alone
```

`tools/test.py` reads the Ḥafṣ spine once and forks each module's process from there. It prints one line per module
(tests that ran, then `(S skipped, X expected failures)` when either is not zero, wall seconds, CPU seconds, OK/FAILED),
the output of any failed module, and a total: `total: N tests ran, S skipped, X expected failures in …`. After the total
come the skipped tests grouped by reason (the reason, its count, then the tests by class) and the expected failures by
name. Exit status 1 if anything failed, and also when:

- a module ran nothing: it selects no test, or every test skipped (`NOTHING RAN`);
- an `@expectedFailure` test passes (`UNEXPECTED SUCCESS`: take the decorator off, the bug is fixed);
- a `-k` or a module name matches no module (`--changed` that selects none exits 0 with "0 modules");
- with `--strict`, a test skipped that `tests/ci_skips.txt` does not list (`UNLISTED SKIP`).

So "N tests, all OK" cannot hide a test that did not run: a skip is counted and named, and a module that ran nothing fails.

A slow module does not hold the pool. Every run writes the seconds each test took to `build/test_times.json`
(gitignored); a module that took 25 s or more last time is split, by test, into jobs that run in parallel in forked
children, longest first (a class with a `setUpClass` stays whole; a module with `setUpModule` or `load_tests` is not
split; a subTest loop inside one test cannot be). The line then ends "in N shards", and the run fails if the shards'
tests do not add up to the module's. Until there are times, the modules in `HEAVY` (in `tools/test.py`) and every `test_model_*` are split.
The `test_model_*` modules also share what they would each build for themselves (every base word, the sign set, the
farsh variants, each rāwī's data files, and whatever a module's own `warm()` function looks up, such as the statements): the runner builds it once, while the first modules run, and forks them from
it. A case list (`CASES`) is one test per case, not a subTest loop (`one_test_per_case` in
`tests/test_model_rules.py`), so its cases spread over the shards. A new slow module needs nothing added; it is split
from its second run.

The runner also reads KFGQPC's eight prints once (`checks.spine.kwords`, `render.numbering.kfgqpc_verses`) before it forks, and
computes once the KFGQPC checks (`checks.api.check` of a rāwī and a sūrah) that several modules read. `tests/shared.py`'s
`kfgqpc_check` records, per test, which checks it asked for (`build/test_checks.json`, gitignored: which checks and how long each
took, never a result). The next run computes each of them in a few forked children, one after the other (the later ones run on
what the first warmed), and forks the modules that read them once they are in, so the results are inherited by fork and live in
memory only. The output line `(checks read by several)` gives how many and their CPU seconds. A first run has no record and the
modules compute their own; `python3 -m unittest` and `--isolated` always do. A test run under a `mock.patch` (every planted twin)
recomputes, and a `Mushaf` that is not the default one (a subclass, other state) is never served a result computed for another
(`tests/test_runner_checks.py` plants each of these). `python3 -m unittest` does none of this and runs the same tests.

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
| `needs.rows` | `pipeline/out/farsh/wafi` | the private extractions repo at `pipeline/out` | the farsh rebuild and edit tests skip |

A few tests carry their own guard for one input: `pipeline/work/farsh_text` with `pipeline/out`, the ruku scan and its
page readings (`pipeline/out/ruku13`), `build/pack`, the render extras (uharfbuzz, pymupdf; §5), the DigitalKhatt and
KFGQPC sources for `test_lines`.

On a machine with every input, a full run reports 0 skipped. A run with skips is not a full run: say so when you report it.

**On GitHub's runner** (`.github/workflows/ci.yml`: `python tools/test.py -j 4 --strict`) `sources/` is fetched and the
spine built, and nothing private is there, so the tests that need `books/`, `../mushaf`, `pipeline/out`, `pipeline/work`
or `build/` skip. `tests/ci_skips.txt` lists exactly those tests, one `module.Class.test` per line, grouped under a
comment naming the missing input. With `--strict`:

- a skipped test that is not listed fails the run (a new skip must be a decision: add the line, with its input);
- a listed test that did not skip is only a note (right on a machine with the inputs);
- a module in which no test ran fails unless every one of its skips is listed.

`tests/test_runner.py` plants each of these in throwaway modules and asserts the runner catches it, and checks that
every id in `tests/ci_skips.txt` names a test that exists.

### The planted-error twin

Every check has a twin test that plants an error and asserts the check catches it: a missing rāwī, a missing cite, an
unknown wajh, a missing relation, a rule planted out, a changed word, a shuffled list (`test_planted_*` in
`tests/test_data.py`; `tests/test_validate.py` plants each fault the validator names; `tests/test_engine_gaps_*.py` run the KFGQPC check with each rule in
place and planted out). A check that has never failed on bad input may be passing for the wrong reason. When you add a
check, add its twin. `tests/shared.py` caches results only while no `mock.patch` is active, so a planted run always
recomputes.

### The web tests

```bash
cd web && npm test          # the client: layout, justification, packs, labels, rukūʿ …; a page unchanged since it passed is not checked again (WEB_NO_CACHE=1: all)
cd web && npm run typecheck # tsc --noEmit
```

The web tests read the page views and packs under `build/`: build them first (§5). CI's `site` job runs them, after it has built the packs, the views, the stop data and the madd data from the commit (`.github/workflows/ci.yml`; [deploy.md](deploy.md)); its `web` job only typechecks, on Node 24, as the quick answer; the `site` job runs on Node 26, which `npm test` needs. Run `npm test` here before a `web/` change is committed.

### The madd data

```bash
python3 -m render.madd_data build            # where each madd rule puts its sign, per page (the ruwāt of MADD_RUWAT; 2 s for Warsh)
python3 -m render.madd_data check --sample 0 # the files against the pack bundles beside them: pages, bases, index; every page placed again
```

Both need the packs built (§5). `tools/ship.py` runs them in its `madd` step and CI in the `site` job
([packs.md, "Madd data"](packs.md#madd-data)). The check exits 1 on a file that is not its index, a `base` that is not the
pack page's, a page missing either way, or a place that is not what the pack page gives.

## 2. The checks

**The engine they read:** the uṣūl model (`mushaf_model.api.Mushaf`). `checks.api`, `checks.usul_debt`, `tools/check.py`,
`tools/editor.py`, `tools/golden.py` and `pipeline.farsh_text_sheet` call it directly.
The model reads the books' farsh and the sughrā only. See [usul-model.md §8](usul-model.md#8-how-it-is-proved).

Status: **required** (run before finishing a change of that kind), **occasional** (run when its subject changes),
**library** (imported by other checks), **legacy** (from the spike; kept for tests or history).
"Inputs" beyond `data/` and the code: `S` = `sources/` (spine, KFGQPC), `B` = `books/`, `M` = `../mushaf` (al-Futūḥ's
rows), `O` = `pipeline/out/` (rows), `E2` = the render extras (section 5).

### `checks/`

| Command | Compares | Inputs | Status |
| --- | --- | --- | --- |
| `python3 -m checks.api [--surah N …] [--rawi R …] [--show N] [--jobs N] [--no-cache]` | the API's reading of whole sūrahs against KFGQPC's eight riwāyāt, word by word, vowel-aware; a word agrees if any single switch of the rāwī's wujūh gives KFGQPC's form. Default sūrahs 1-3, all eight ruwāt | S | required |
| `python3 -m checks.api --quick` | the same for warsh, sūrah 3 | S | between edits |
| `python3 -m checks.usul_debt [--surah …] [--rawi …] [--out build/usul_debt]` | every open `checks.api` difference: uṣūl-only (the engine's or a statement's debt) or farsh-like; groups by cause; default all 114 | S | required (statements and engine) |
| `python3 -m checks.farsh --surah N [--report] [--show N]` | `data/farsh_books` against KFGQPC: farsh differences KFGQPC shows that the table lacks, and the reverse. One sūrah per run (default 2). `--source futuh` against al-Futūḥ's rows | S (M for `futuh`) | occasional (farsh data) |
| `python3 -m checks.budur_lookup --surah N … [--places S:A:W …] [--hits] [--packet] [--sort] [--label L]` | finds al-Budūr's sentences for places the books and al-Futūḥ do not settle; `--packet` writes the reader's packet, `--sort` sorts the verdicts. No model call | B, M, O | occasional (farsh data) |
| `python3 -m checks.counts [--surah N …]` | `data/counts.yaml`: arithmetic against the spine, and each count's verse ends against KFGQPC's eight prints; `build/counts.md` | S | occasional (counts or spine change) |
| `python3 -m checks.spine [--show]` | KFGQPC's eight riwāyāt align with the spine's projections without gaps | S | occasional (spine change) |
| `checks/kfgqpc.py` | KFGQPC's texts, the key a word is compared by and the normalising helpers `checks.api` uses | S | live library |
| `checks/budur_lists.py` | al-Budūr's per-rubʿ "المدغم" lists tied to the spine's rubʿs (the library of `checks.budur_lookup`) | S, B | live library |
| `python3 -m checks.futuh.footnote_pilot --surah N … [--out FILE]` | al-Futūḥ's footnotes and stating row labels against `data/farsh_text`, per (place, rāwī); no rows filled; `build/footnote_pilot_*.md` | S, M | occasional (farsh data; its claims feed `farsh_text fill` and `usul_debt`) |
| `python3 -m checks.futuh.footnotes --surah N … [--show N] [--problems N]` | parses al-Futūḥ's footnotes and row labels into per-place statements; reports what it cannot parse | M | live (library of the pilot) |
| `python3 -m checks.futuh.farsh_text [--surah N …] [--rawi R] [--show N]` | the written option text against the forms al-Futūḥ's rows print for each rāwī (uṣūl folded); the only check for the twelve ruwāt KFGQPC lacks; `strict_same` is used by `usul_debt` | S, M | occasional |
| `python3 -m checks.farsh_written` | `data/farsh_text` as built: every letter a reading names («بإسكان العين») carries its mark; every group keeps Ḥafṣ's skeleton outside `farsh_rasm.RASM` (the muṣḥafs' real differences) and `OPEN` (waiting for a ruling); exit 1 on any | S | occasional (`tests/test_farsh_written.py` runs it) |
| `python3 -m checks.futuh.rows [--show]` | loads al-Futūḥ's rows for the spike passage, rebuilds elided rows; `build/rows.jsonl` | M | live library; CLI legacy |
| `python3 -m checks.futuh.farsh [--show]` | farsh places found from the rows' letters (spike day 2). Docstring says `checks.farsh`, which is a different module: stale | M | legacy |
| `checks/sheets/review_profiles.py` | library only (no command): the Arabic names, page images and sheet template that `pipeline/farsh_text_sheet.py` uses | M, E2 | live library |
| `checks/sheets/render.py` | a small HarfBuzz preview renderer | E2 | live library (`render/page.py`, `tests/test_page.py`) |

### Checks outside `checks/`

| Command | Compares | Inputs | Status |
| --- | --- | --- | --- |
| `python3 -m mushaf_model.validate` | `data/statements` and `data/relations`: unknown key, rule or rāwī, a value a key cannot take, a slot off the spine, a lemma or tag naming nothing, a statement with no cite, two statements of equal rank on one site, a value a statement of the same rank shadows; relations: an unknown rāwī, key or tag, an `allowed` row of the wrong length or value (`tests/test_validate.py` plants each) | S | required (statements and relations; also a stage of `tools/check.py`) |
| `python3 -m pipeline.usul_problems` | `data/usul_problems.yaml` well formed; lists entries | — | required (after an edit of the file) |
| `python3 -m pipeline.farsh_text validate` | every written case: letters, features from the closed set, no duplicate groups, the letter a reading names carries its mark (`pipeline/farsh_marks.py`), the rasm kept (`pipeline/farsh_rasm.py`) | O | required (farsh text) |
| `python3 -m pipeline.farsh_books validate DIR` | rows: quote on the page, known ruwāt, fields | B, O | required (farsh rows) |
| `python3 -m pipeline.farsh_books stale [N]` | each built `data/farsh_books` file is what `combine` makes from today's rows, fixes and `data/farsh_edits` (a hand edit or an unrebuilt change is caught); exit 1 on any; about 5 minutes for 1-17 | S, O | required (farsh data) |
| `python3 -m pipeline.farsh_edits check` | `data/farsh_edits` well formed: names, slots on the spine and in the sūrah, one kind per edit, cites, every rāwī with a reading, khulf; a text edit at a place that exists | S | `tools/check.py` |
| `python3 -m render.ruku check` | the committed rukūʿ data against the print's own counts and numbering | S | occasional |
| `python3 tools/recorded.py check [--quick] [--surah …] [--rawi …] [--jobs N]` / `take [--accept]` | the model's own output against `tests/recorded/model.json` (§ "The model's recorded output") | S | required for any change to a rule, a statement or the data they read |
| `python3 tools/golden.py take` / `compare` | engine output and check output, byte for byte, before and after a refactor | S, M | required for refactors meant to change nothing |

### The model's recorded output (`tools/recorded.py`)

What it proves: the model's reading of every sūrah for every rāwī is what it was when the record was taken. For each (rāwī, sūrah) the capture is `tools/golden.py`'s (`golden.capture`: every word read
with marks, the reading at the sūrah's end, `choices()`, and every non-default reading `checks.candidates.candidates`
asks for: single switches, pairs, taḥrīr fallbacks, each read whole) and, for the stops, each āyah read as its own passage
stopping on its last word (default choice, with marks; and once per label of the `waqf` choice where `choices()` offers
one). `tests/recorded/model.json` holds three hashes per row (2,280 rows, format 2, about 175 KB): `default` (the default reading,
its end, `choices()`), `options` (every other reading) and `stops` (the āyah-by-āyah stops, every rāwī: madd ʿāriḍ, hāʾ
al-taʾnīth, tanwīn and the stop forms of the hamzah), so a failure says which moved. The file holds hashes only, no text.

```bash
python3 tools/recorded.py check                          # the rows the edits since the last run reach (below), against the record
python3 tools/recorded.py check --all                    # every row read, and proof that nothing moved unreached (§ "What an edit reaches")
python3 tools/recorded.py check --quick                  # between edits: the fixed subset QUICK, 24 rows, about 65 s of CPU (11 s on 6 cores)
python3 tools/recorded.py check --rawi warsh --surah 2   # one rāwī or sūrah (--rawi, --surah take lists and ranges)
python3 tools/recorded.py take --accept                  # re-record after an intended change (reads nothing `check` has just read)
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

### What an edit reaches (`mushaf_core/reach.py`)

A full read of the record or a full build of the packs takes minutes of every core, and most edits move a handful of
places. So `tools/recorded.py` and `render/pack.py` note, for each unit (a (rāwī, sūrah) row; a (rāwī, page) pack), the lines
of the engine it ran and the files it opened, and keep that beside a copy of those files (`build/recorded/state.json.gz`,
`build/pack/state.json.gz`; gitignored). The next run compares the files with today's and reads again only the units
an edit reaches:

| The edit | Reaches |
| --- | --- |
| a statement inside a function of a narrowed file (`reach.TRACKED`: the strata, records, choices, the page) | the units that ran that place |
| a constant of one | the units that ran a function naming it |
| an entry of `data/farsh_text`, `data/farsh_books`, `data/statements`; a place of `tags.yaml` or `lemmas.yaml` | the units holding its slots, for the ruwāt it names |
| a value added in `keys.yaml` | nothing, until a statement says it |
| a row of `data/relations` | the ruwāt it names (Ḥafṣ, or no name: everyone) |
| `base.py`, `base_tags.py`, `patterns.py`, `variants.py`, `lexicon.yaml` | the slots whose base word or variants differ between the old files and the new (both tables are made, about 15 s) |
| comments, docstrings, layout | nothing |
| anything else: `statements.py`, the segments and the writer, the spine, a cached function … | everything (a full read: about 8 minutes for the record, 9 for the packs) |

The default is the last row: only what is understood is narrowed. `tests/test_reach.py` holds each rule to an edit it must
reach. The proof on the whole is `check --all`: it reads every row and fails with `REACH MISSED` where a row moved that the
edit was said not to reach. Run it after changing `reach.py`. On every push GitHub reads every row too, with nothing kept
(the `record` job of `.github/workflows/ci.yml`: `check --part 1/10` … `10/10`), so a row an edit moved unseen fails there.
With no state (a fresh clone, `build/` emptied) the first run reads everything.

`tools/check.py`, `checks.api` and `checks.usul_debt` build on the same: `check.py` compares word by word only the rows whose
hashes are not the base's record, and the KFGQPC verdicts are cached by the reading itself (`checks.api.reading_key`), not by the
state of the whole tree.

### Where the headline numbers print

Do not copy numbers into docs; run the command.

| Number | Printed by |
| --- | --- |
| KFGQPC agreement, explained and open | `checks.api`: lines `total: …`, `of the N that differ: explained … open …` |
| Guard 4 (small wāw / yāʾ) | `checks.api`: line `small wāw / yāʾ …` (must be 0) |
| Uṣūl debt | `checks.usul_debt`: counts at the top of `build/usul_debt.md` |
| Test count | `python3 tools/test.py`: the total line (each test counted once, shards included) |

## 3. The explained registers

A difference a check finds is **open** until someone reads it on its page and decides. It then becomes one of:

| Finding | Goes to |
| --- | --- |
| an error in a farsh row or text | a fix in `pipeline/out/` or the `pipeline/farsh_fixes.py` tables, rebuilt (extraction.md §2) |
| an error in the uṣūl or the engine | an entry in `data/usul_problems.yaml` (status `open` or `ruled`); then fixed by an edit of the statements or the engine (extraction.md §3) |
| not an error: the print's convention, or a limit of the check | an entry in an explained register, with a cite and a reason |

| Register | Read by | Entry | Rule |
| --- | --- | --- | --- |
| `data/kfgqpc_explained.yaml` | `checks.api` (and `usul_debt`) | a group: `id`, `reason`, `cite`, `words` (a count), `ruwat` (rāwī → slots) | a (rāwī, slot) is explained only if listed; there are no patterns, so a new word stays open. An entry is added only for a print convention. |
| `data/usul_problems.yaml` | `pipeline.usul_problems`, `tools/check.py` | see extraction.md §3 | `open`/`ruled` entries cover their (rāwī, slot) pairs; it is a list of known problems, not of explanations |

Rules:

1. Never add an explained entry to make a number go down. The entry must name a page or a print and say why.
2. An entry in a register hides a difference from every check, so each new one needs a review.
3. No book text in a register: page, verse number and an English reason only.
4. When a fix makes an explained difference agree, remove the entry.

## 4. What to run before finishing a change

### One command: `tools/ship.py`

```bash
python3 tools/ship.py            # everything between an edit and a push; a reading that moved is shown, and it stops there
python3 tools/ship.py --accept   # the maintainer accepts the moved readings: the record is retaken, the tests run
python3 tools/ship.py --all      # the same, trusting nothing kept from earlier runs
```

On 7 cores (2026-12-16): about 1 minute for one farsh place, 2 for an edit of several places in
long sūrahs (144 rows, 224 pages), 4 to 5 for a rule that reaches an eighth of the record (274 rows, 470 pages), and 20 to 30 for an
edit that reaches everything, and for `--all`. Where a reading moved, that is the time until it stops and shows the words;
`--accept` then adds the tests. While fixing, read `tools/recorded.py check --quick`, not the whole record: an edit to the
engine's shared code reads all of it again each time (about 8 minutes).

Steps that do not need each other run side by side, and the first failure stops the rest: the record; then the report
(`tools/check.py`), the KFGQPC debt, the packs and the tests; then the vectors, the proof, the stop data, the madd data and the web's tests. Each step's whole
output is `build/ship/STEP.log`; the CPU seconds of each are printed at the end (where to look when it gets slow).

**What it leaves to GitHub.** `ship.py` runs `tools/test.py --before-push`: the tests that read the edit itself, the modules that
use a changed tool, what GitHub cannot run (the tests that need the books), and the shortest frozen tests. It prints the
modules it left out. GitHub runs the whole suite on every push, and the whole record, and builds the packs and the site
from the commit (the `site` job: packs, vectors, `prove`, page views, stop data, madd data, `checks.api`, web's typecheck, tests and
build), so **a push is the deploy**: on `main`, with every job green, CI publishes that build to Cloudflare Pages and tags the
packs ([deploy.md](deploy.md)). `ship.py --all` or `python3 tools/test.py` runs all of it here.

The table below says what each kind of change needs when the steps are run by hand.

### After any edit to the farsh or the statements: `tools/check.py`

One command for an edit of the farsh or the statements: it finds what changed, checks those files, and reports what the
edit changes in the readings, word by word, with KFGQPC's and al-Futūḥ's verdicts beside each change.

```bash
python3 tools/check.py                  # your uncommitted edits against HEAD
python3 tools/check.py --base main      # everything since main, committed or not
python3 tools/check.py --surah 18       # read these sūrahs, whatever the edit touched
python3 tools/check.py --tests          # also run tools/test.py --changed (after a data edit: the whole suite, minutes)
python3 tools/check.py --json           # the report as JSON
```

It prints a summary and writes the whole report to `build/check/report.md` (and `report.json`). Exit 1 means
something to fix (**Problems**); **To look at** lists what a person should read but need not block (exit 0).

| Stage | What it checks | Reported as |
| --- | --- | --- |
| What changed | `git diff BASE` and untracked files; changed farsh places, farsh texts (a moved case key or `from` index is not a change), farsh edits, statements and relations; farsh rows changed in `pipeline/out` | the list |
| Well formed | `data/farsh_books` (fields, rāwī ids, cites, places on the spine and in the sūrah), `data/farsh_edits` (`farsh_edits check`), `data/farsh_text` (all twenty, one base group with Ḥafṣ's word, khulf, each `from` naming an option whose readers include the group's: catches the two files disagreeing and an entry inserted above others), `data/statements` and `data/relations` (`python3 -m mushaf_model.validate`: keys, rules, values, rāwī ids, slots, lemmas, tags, cites, two statements of equal rank on one site, a shadowed value; run whenever `data/statements`, `data/relations` or `mushaf_model` change), the `usul` note of a farsh entry against `keys.yaml` `table`, `data/usul_problems.yaml` | a problem, only when the base did not already have it |
| Readings | every rāwī's reading of the sūrahs the edit reaches (a farsh file: its sūrah; the statements, the relations or the engine: all 114), at the base and now: text, the texts of his other wujūh, rules, farsh statements; KFGQPC's verdict for the eight it prints | the changes, grouped by word; a word that agreed with KFGQPC and now differs (not in `kfgqpc_explained.yaml`) is a problem |
| Stops | the same rows where the reader stops: each āyah's last word by default, and each stop form (`waqf` label), from the captures `tools/recorded.py` keeps in `build/recorded`. After `recorded.py take` the old captures are gone: the rows are named as not compared | the changes, the ruwāt of one change together; a moved row with no change in either list is named |
| Witnesses | al-Futūḥ on each farsh word whose text changed (needs `../mushaf`); `checks.farsh_written` on the farsh sūrahs (all built ones after a statement change) | a new farsh_written finding is a problem; al-Futūḥ newly differing is to look at |
| Stale | the built farsh files against what their rebuild makes now: `farsh_books stale` for an edited farsh file or edits file (every built sūrah when rows or `pipeline/farsh_*.py` changed, about 3 min), and `data/farsh_text` against the text build (about 5 s), naming the slots. Needs the private rows and written texts | a problem: a hand edit of a built file (move it to `data/farsh_edits`), an edit not applied (`python3 -m pipeline.farsh_edits apply N`), or an edit the build refuses |
| Book text | Arabic runs added to changed files: 15 words or more in `data/`, 6 or more elsewhere (Ḥafṣ's and a reading's words skipped) | to look at |
| Tests (with `--tests`) | `tools/test.py --changed`: after a data edit the whole suite (minutes), so off by default; run `python3 tools/test.py` before you commit | a failure is a problem |

Only the (rāwī, sūrah) rows whose reading is not the base's record are read word by word, at the base and now (`--surah` reads
all it is given; a change to `checks/` reads all). Readings are cached per tree in `build/cache/check/`. A statement change lists every changed word, so the report counts them by kind
of change first.

`python3 -m checks.api --quick` and `python3 tools/test.py --changed` are for between edits. Before you finish:

| Change | Run | Also |
| --- | --- | --- |
| Docs only | nothing (`python3 tools/test.py --changed --dry` shows 0 modules) | check the links |
| Farsh data (`data/farsh_edits`, rows, `farsh_fixes.py` tables; the built `data/farsh_books`, `data/farsh_text`) | `python3 tools/check.py`; then `python3 tools/test.py` | `checks.api --surah` on the sūrahs touched; `checks.farsh --surah N` per sūrah; `python3 -m pipeline.farsh_books stale` |
| Statements and relations (`data/statements`, `data/relations`) | `python3 -m mushaf_model.validate`; `python3 tools/check.py` (the rows the change reaches, at the base and now); `checks.api` and `checks.usul_debt` on every built sūrah; `python3 tools/test.py` | update `data/usul_problems.yaml` (status `fixed`, commit) |
| An explained register | `python3 tools/test.py`; the check that reads it | the entry is reviewed |
| Engine (`mushaf_model/`; the shared base `mushaf_core/`) | `python3 tools/test.py`; `python3 tools/recorded.py check`; `checks.api` on every built sūrah; `checks.usul_debt`; `python3 -m mushaf_model.validate` | meant to change no reading: `tools/golden.py` take before and after, `compare`; an intended change: `recorded.py take --accept` |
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
| `checks.sheets.review_profiles` (library), `checks.sheets.render` | pymupdf and uharfbuzz |
| `tools/book.py SLUG --pdf PAGE OUT.png` | pymupdf |
| `render.page … --shape-dump`, `render.layout` | uharfbuzz, pymupdf (the plain views of `render.page` run with `python3`) |
| `tools/print_sheet.py` | pymupdf (run it as `.venv/bin/python -I tools/print_sheet.py …`), Node for `web/`, rsvg-convert for the PNG (§6) |
| `tools/print_audit.py` | pymupdf for the print images (none with `--no-images`; §6) |
| `tests/test_page.py` glyph tests | skip unless the environment is there |

The checks that read al-Futūḥ (`checks.futuh.*`, the pilot) need `../mushaf/out/vol1-6.jsonl`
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

### The engine's page beside the print

`tools/print_audit.py` writes, for a rāwī and pages, the engine's reading of the print's page in words and the print's
page in two halves, for reading the one against the other (13 tests in `tests/test_print_audit.py`):

```bash
.venv/bin/python -I tools/print_audit.py khalaf_an_hamzah 3 19      # build/print_audit/khalaf_an_hamzah/p003.txt, …
.venv/bin/python -I tools/print_audit.py hisham --pages 100-110 --jobs 7 --no-images   # the dumps only
```

`pNNN.txt` has one row per word in the page's 15 lines: the waṣl text, `hafs=` where Ḥafṣ's differs, `farsh`, the waṣl
rules that differ from Ḥafṣ's. `stop:` is how the word reads if the reader stops on it, also in the middle of an āyah:
each stop form with its label, the first being the default, then the forms the engine derives that carry no label as
`(unlabelled)`, `forms=` the number of distinct results and `n=` the count of readings. `pNNN_top.png` and
`pNNN_bottom.png` are the print's page (margin included), lines 1-8 and 8-15. The mid-āyah stop is the tool's own
construction (the span cut after the word; the engine is unchanged); its test proves it only at āyah ends, where the
facade gives the same forms. A dump kept before a change, compared with one after, is the way to see stop forms move
in the middle of an āyah: `tools/recorded.py` records only each āyah's last word at a stop.
About 11 s a page on one core.

### The print's colours against the engine (`tools/print_colour.py`)

The check the other tools are not: it needs no reader. The twelve printed muṣḥafs colour a word red, with the letter
that differs in blue, wherever the main rāwī differs from Ḥafṣ (key, muṣḥaf p612); the engine's page view carries `hafs`
on the same words. For the twelve ruwāt KFGQPC does not print this is the only independent test of *which words differ*
that needs no model (the audit of 2026-12-17, §1.2-1.3, found five wrong words of Hishām's with its prototype).
pymupdf and numpy only; the PDFs and `build/page/madinah15/` are local inputs.

```bash
.venv/bin/python tools/print_colour.py check warsh 3-30                       # build/print_colour/warsh/{summary,mismatches,skipped}.tsv, sheets/
.venv/bin/python tools/print_colour.py run hisham ruways --pages 293-604 --jobs 7 --out build/print_colour   # several rāwīs
.venv/bin/python tools/print_colour.py places hisham 42:13:15 53:37:1          # the verdict at named words
.venv/bin/python tools/print_colour.py report --out build/print_colour         # report.md, findings.tsv and hidden.tsv over a run
```

How a page is read, in the order the code does it:

1. The page renders at 150 dpi; the text frame is found from its border lines and cut into 15 equal bands. Lines the
   view calls `surah_header` or `basmalah` are skipped. Long thin horizontal strokes (the underlines of the margin
   notes) are removed from the ink first.
2. In the middle of each band the ink's column profile gives *pieces*. One dynamic programme over the whole page lays
   the view's items (words, āyah markers, hizb signs) on the pieces in reading order. It weighs the width of the gap
   between two pieces (a word boundary at a wide gap costs little), how many pieces a word's letters allow (one, plus one
   after each non-joining letter that is not last), and the width of the span against a per-letter estimate
   (`LETTER_PX`, fitted to the print's own font). A line break forces a boundary but the items of a line are not fixed,
   so a print that breaks a line differently from the app still aligns by word order (the Warsh print starts 2:12 one
   line later: `test_a_line_the_print_breaks_differently_still_aligns_by_word_order`). The weights were tuned on the
   five calibration prints by how much red and blue falls inside words the engine marks, never by a count of
   mismatches the tool was meant to find.
3. Red, blue and green pixels are counted per word box (a coloured pixel belongs to the line its connected component is
   centred on, so a mark above a word does not go to the line above). A word is **coloured** when red + blue reach
   `MINPX` (60 px: the green hamzah and other green marks leave 40-50 red pixels of edge, real words 80 or more). Green
   alone is another class of the key (a wajh of the same letters) and is not a difference. Two more counts are taken
   from the same pixels, for the labels below: the blue pixels that are the mark inside a **red ring** (a blue mark of at
   most 60 px with red pixels all round it, in each of the eight 45-degree sectors, 4-11 px from its centre: the print's
   stop signs of the key, pp. 610-611), and the coloured pixels that are **stray** (belong to a mark whose centre lies
   beside the word's box or in the top or bottom 8-10% of the band, `EDGE`: the foot of the line above or the head of the
   line below poking in). `EDGE` was read off the words where print and engine agree: of their coloured pixels about
   1.1% have a centre outside it (0.2% in the top 5% of the band, 0.3% in 5-10%, 0.6% in 10-15%, 0.7% in the bottom 10%).
4. The verdicts: *match* (coloured and marked), *print-only* (coloured, the engine does not mark it), *engine-only*
   (marked, not coloured), *both plain* (neither, and the word has a box), *not placed* (the alignment gave the word no box
   and the engine does not mark it: the print was not read there, so it is **not agreement**; the count is printed and
   written to `summary.tsv`). A marked word with no box is engine-only and is labelled `not_placed`.

What a run prints for each rāwī (`check`, `run` with or without `--jobs`, and again in `report.md`): the pages read, how
many are flagged `align?`, how many were **skipped** (no view exported, or the PDF has no such page; listed in
`skipped.tsv`), the words not placed; then the precision and recall **raw** first and then **with the causes left
out**, each over the clean pages and over all pages; then the mismatches per label, marking the labels the second
figure leaves out.

**Causes the tool names.** A label is a reading aid, not a filter: every mismatch is in the tsv. The causes are tried
in the order below (the specific ones first, `ayah_end` last); a `wajh:` label, which the engine proves by reading the
āyah under the switch, replaces any of them except `surah_edge`, `marks_only`, `vowel_differs`, `sign_differs` and
`not_placed`. A mismatch with no label, or with one of the labels marked **kept**, is a finding.

| label | meaning | in "causes left out" |
|---|---|---|
| `surah_edge` | the first word of a sūrah or the last of one: the way between two sūrahs (open in STATUS) | left out |
| `imala` | Warsh and Qālūn only: a yāʾ-class word coloured red with blue where the engine's default is fatḥ and no switch of the relations reaches the print's taqlīl | left out |
| `ra_lam`, `red_only` | print-only, pure red (no blue letter): the key's class of a word that agrees with Ḥafṣ but has another wajh (rāʾ tarqīq, lām taghlīẓ; no rule yet, `UNRECORDED`) | left out |
| `ring_sign` | print-only; all of the word's blue pixels (80% or more) are the mark inside a red ring: the stop signs of the key (pp. 610-611: the ring with a small blue letter, digit or dot in it, over or under a red letter). Read by shape, not by the pixel count of the mark | left out, **listed in `hidden.tsv`** |
| `stray_colour` | print-only; take out the pixels that are stray (see step 3) and what is left of the word's own red and blue is under `MINPX`: the colour is a neighbour's letter or another line's mark | left out, **listed in `hidden.tsv`** |
| `small_mark` | print-only; a small coloured mark (under 30 blue px, under 40% of the word's ink) on a word that stays black, no ring round it and nothing stray: **not told apart by shape**. Seen by eye (68 words of the old `partial_mark`, 2026-12-18) the old label was ring signs for about nine in ten; what is left here after the ring and the stray test is the rest, whose cause is not shown (a neighbour's colour that sits over the box, a red word with a small blue sign). A real one-sign difference would sit here | **kept** (a finding) |
| `small_blue` | print-only; under 40 blue px on a word where none of the āyah's rules reads as differing from Ḥafṣ, no ring and nothing stray. Seen by eye, what remains is a mostly red word with one small blue sign (a dot, a circle or a stroke under a letter): in the prints not yet verified (Ibn Wardān, Isḥāq, Hishām, Khalaf) these look like coloured letters the print means, so a real one-sign difference would sit here. Not a reading judged: the maintainer names what the sign is | left out, **listed in `hidden.tsv`** |
| `ayah_end_stop` | the word before an āyah marker, and the engine's stop reading of **that word** differs from its waṣl reading: another text, a rule it carries at a stop and not when read on, or a choice that exists at a stop only and sits on its slot (madd ʿāriḍ, a hamzah at a stop, the stop word's own forms). A rule that only the waṣl reading has (an idghām or a ṣilah into the next word) is no stop form, and a stop-only choice on another word of the āyah is no reason for this one. The print gives the stop form; the views are waṣl. Found by reading the āyah twice (`read` with and without the stop, `prepare` for the slots a choice touches), so `--no-wajh` leaves every such word `ayah_end` | left out |
| `ayah_end` | the word before an āyah marker, the print colours it, and nothing more specific applies **and the engine gives no stop difference for it**: no reason to expect a stop-form colouring | **kept** (a finding) |
| `wajh:cat=value` | one switch (or two where the relations refuse the one) of the āyah makes the engine agree with the print: the default wajh is not the one the print uses (or the print does not colour it) | left out |
| `marks_only` | engine-only; the letters are Ḥafṣ's and every sign that differs is a madd sign (U+0653, U+06E4), a shaddah (U+0651) or a ṣilah sign (U+06E5, U+06E6): the print does not colour these (al-Bazzī, al-Sūsī, Qālūn's qaṣr) | left out |
| `vowel_differs` | engine-only; the letters are Ḥafṣ's but a vowel, a sukūn or jazm, a tanwīn or a dagger alif differs (fatḥah for kasrah, the ṣilah of mīm al-jamʿ, which swaps a sukūn for a ḍammah). That the print does not colour it is no explanation of a different vowel | **kept** (a finding) |
| `sign_differs` | engine-only; the letters are Ḥafṣ's and a sign other than those above differs | **kept** (a finding) |
| `not_placed` | engine-only, but the word got no box: the print was not read there | **kept** (a finding) |

`marks_only` used to mean "the letters are Ḥafṣ's" and so covered a vowel too; on the calibration prints of 2026-12-17,
56 of al-Bazzī's 488 `marks_only` words, 35 of al-Sūsī's 374 and 11 of Qālūn's 365 were of the vowel kind (and 20 of
Warsh's 22, 13 of Shuʿbah's 15). They are now `vowel_differs`.

**What is left out is listed.** `report` writes `hidden.tsv` beside `findings.tsv`: every mismatch the "causes left out"
figure leaves out, with its label, page, slot and pixel counts, so that what a label swallowed can be read. The labels
that rest on a pixel threshold (`small_mark`, `small_blue`, `red_only`) are not retuned; they are made visible
this way, and by their per-label count in every printed summary. `small_mark`, which is not told apart by shape, is
**kept**, so it stays in the headline.

A page is flagged `align?` when its alignment cost per word is above `ALIGN_FLAG` (2.5) or more than 10 pieces were left
unplaced; mismatches on it are suspect. They are not left out: `findings.tsv` lists the findings of **every** page, the
flagged ones with `page_flag` = `flagged`, and `report.md` gives the findings clean / flagged. Sheets
(`sheets/RAWI_pNNN.png`) show, per mismatch, the engine's word (left, with Ḥafṣ's form beneath) beside the print's crop
(right), and are made for every page with a mismatch, flagged or not.

**What the five calibration prints say** (the five of KFGQPC's eight that the prints colour inline. Shuʿbah's differences are the colours of Ḥafṣ's own
book, so he is read with `--book asim` against his own views. Qunbul and al-Dūrī ʿan Abī ʿAmr are margin rāwīs of
al-Bazzī's and al-Sūsī's books and have no inline colour, so they cannot be calibrated this way). 68 pages each, every fourth of 3-47 and
every sixth of 270-604, run again with the tool as described above (`build/print_colour/calibration/`, 2026-12-18; the run
of 2026-12-17 under the old labels is kept beside it as `calibration_2026-12-17/`; no page was skipped; the same pages
under the labels of the commit before `ring_sign`, `stray_colour` and `small_mark` are in `calibration_2026-12-18_before/`).

*Precision* is the share of the print's coloured words the engine marks; *recall* the share of the engine's marked words
the print colours. **The raw figures are the ones that say how far the print and the engine agree.** The figures "with
causes left out" take out the mismatches that carry a label the table above marks *left out*: they measure how much of the
disagreement the tool can **explain**, not agreement with the print, and they are only as good as the labels (a label
that rests on a pixel count, or on the engine's own switch, explains by the engine's own account). They are a
measure of the engine only where it is known to be right, and KFGQPC says it is for these five. Words not placed are
not counted as agreement or as a mismatch.

Over the **clean pages** (not flagged `align?`):

| rāwī | clean / flagged pages | match | print-only: left out / kept | engine-only: left out / kept | precision, raw | recall, raw | precision, causes left out | recall, causes left out |
|---|---|---|---|---|---|---|---|---|
| warsh | 49 / 19 | 618 | 176 / 10 | 0 / 0 | 0.769 | 1.000 | 0.984 | 1.000 |
| qalun | 50 / 18 | 126 | 516 / 4 | 266 / 2 | 0.195 | 0.320 | 0.969 | 0.984 |
| bazzi | 52 / 16 | 721 | 22 / 3 | 339 / 5 | 0.966 | 0.677 | 0.996 | 0.993 |
| susi | 47 / 21 | 492 | 32 / 11 | 230 / 3 | 0.920 | 0.679 | 0.978 | 0.994 |
| shuba | 52 / 16 | 75 | 10 / 1 | 0 / 0 | 0.872 | 1.000 | 0.987 | 1.000 |

Over **all 68 pages**, flagged ones included (their mismatches are suspect):

| rāwī | match | print-only: raw / causes left out | engine-only: raw / causes left out | precision, raw | recall, raw | precision, causes left out | recall, causes left out |
|---|---|---|---|---|---|---|---|
| warsh | 811 | 351 / 76 | 52 / 51 | 0.698 | 0.940 | 0.914 | 0.941 |
| qalun | 150 | 654 / 16 | 369 / 15 | 0.187 | 0.289 | 0.904 | 0.909 |
| bazzi | 840 | 67 / 19 | 494 / 61 | 0.926 | 0.630 | 0.978 | 0.932 |
| susi | 681 | 130 / 60 | 383 / 43 | 0.840 | 0.640 | 0.919 | 0.941 |
| shuba | 81 | 34 / 18 | 16 / 15 | 0.704 | 0.835 | 0.818 | 0.844 |

(In the "causes left out" columns of this table the figure after the slash is what the label step leaves, not what it
takes out.) What the relabelling of 2026-12-18 changed in the five, row by row (the same mismatches, the raw figures
unchanged): of the 25 words that were `partial_mark` or `small_blue` (Warsh 7, al-Bazzī 4, al-Sūsī 14), 15 are
`ring_sign`, 1 `stray_colour`, 4 `small_mark` (kept) and 5 stay `small_blue`; 17 words that had no label became
`stray_colour` (Warsh 8, Qālūn 4, al-Bazzī 1, al-Sūsī 4: the box held a neighbour's letter or another line's mark;
two of them on clean pages, Warsh and al-Sūsī p498 44:58:3, a mark of the line below). So the shares the new labels
take are small in these five and the causes-left-out precision moves by 0.002 at most on clean pages (Warsh 0.986 to
0.984, al-Sūsī 0.976 to 0.978) and by 0.022 on Qālūn's flagged ones; recall does not move. In Hishām's print
(`hisham_2026-12-18/`, pages 293-604, the 990 mismatches of the earlier run) 588 of the old 589 `partial_mark` and 15
of the 20 `small_blue` are `ring_sign` (620 in all, with 17 that were `ayah_end_stop`), 1 `partial_mark` is
`small_mark` (the only one left in the kept label), 5 `small_blue` stay, and `stray_colour` takes 15: the label
that took 64% of his print-only words (589 of 918) was, by eye, the ring signs of the key. Raw 0.461 / 0.401 precision and 0.990 / 0.895 recall,
causes left out 0.925 / 0.856 and 0.992 / 0.914 (clean / all pages).

Against the table of 2026-12-17 (clean pages) the "causes left out" figures fall a little (precision: Warsh 0.990 to 0.986,
Qālūn 0.977 to 0.969, al-Bazzī 0.997 to 0.996, al-Sūsī 0.980 to 0.976; recall: Qālūn 0.992 to 0.984, al-Bazzī 0.999 to
0.993, al-Sūsī 0.998 to 0.994) because three kinds of mismatch are no longer left out: a coloured word before an āyah marker for which the engine's stop reading gives no difference (`ayah_end`), a
vowel that differs (`vowel_differs`: al-Bazzī 4 on the clean pages, al-Sūsī 1, Qālūn 0; on the flagged pages 50, 29, 10)
and a marked word with no box (`not_placed`). Qālūn's raw precision is low almost wholly for one cause: the print reads
the ṣilah of mīm al-jamʿ (`silah_mim=silah`) where the engine's default is sukūn, so the switch that agrees is named on
each word (`silah_mim=silah` is in the `wajh` label of 482 of the 520 print-only words on the clean pages).

**Looked at by eye, 2026-12-18.** Every finding (unlabelled, or one of the kept labels `ayah_end`, `small_mark`,
`vowel_differs`, `sign_differs`, `not_placed`) on the **clean pages** of the five calibration prints, 39 in all: no
sample was needed (under 80), so none was drawn. One contact sheet per rāwī, each row the print's crop beside the
engine's word with a caption of rāwī, page, slot, verdict, label and the red and blue counts, in
`build/print_colour/findings_by_eye/` (`warsh_01.png`, `warsh_02.png`, `qalun_01.png`, `bazzi_01.png`, `susi_01.png`,
`susi_02.png`, `shuba_01.png`), with the verdict of each row in `verdicts.tsv`. Each was put in one class by looking:
(1) the tool's own fault (the box on the wrong word or too narrow, the colour a neighbour's, no box at all); (2) the print
colours this word and the engine does not mark it, or the reverse: a real disagreement between the print and the
engine (which of the two is right is not said here, it is the maintainer's); (3) cannot be told.

| rāwī | findings on clean pages | (1) the tool's own | (2) print and engine disagree | (3) cannot tell |
|---|---|---|---|---|
| warsh | 10 | 2 | 8 | 0 |
| qalun | 6 | 4 | 2 | 0 |
| bazzi | 8 | 6 | 2 | 0 |
| susi | 14 | 9 | 5 | 0 |
| shuba | 1 | 0 | 1 | 0 |
| all five | 39 | 21 | 18 | 0 |

So 21 of 39, over half and not a third, are the tool's own and 18 are the print and the engine disagreeing: the old by-eye estimate
(on an earlier sample, "about a third are the tool's own") is replaced; the 39 are the findings of the clean pages only,
and the flagged pages' findings, which are suspect, were not looked at. The tool's faults are of four
kinds: no box for the word (the two words of 2:74 in Qālūn and al-Sūsī: `not_placed` and the next word's box holding
its colour; and 33:55:11 for Qālūn, al-Bazzī and al-Sūsī, the last word of its line, which the print does colour: first
counted as a disagreement, by mistaking the same word three places on for it), a box on the wrong word or over two words (lines whose first word the print and the view divide
differently, or a neighbour's colour overlapping a thin box), a box too narrow for the red ṣilah wāw beside a word (al-Bazzī,
three `vowel_differs` that are the red ṣilah wāw outside the box), and a box that is a few pixels wide. The class-2
rows are of two kinds: print-only (the print colours a word the engine leaves plain: a word red with its last letter or
its tanwīn red or blue, or with the kasrah of its first letter blue, or with a small blue sīn-like sign above it at the
end of an āyah); none is engine-only.
Pages and slots are in `verdicts.tsv`. This is a sample of the
**findings** of the clean pages, not of every word: it says what a finding is, not how many words are wrong.

**Read against the books, 2026-12-18** (`build/print_colour/findings_by_eye/read_against_books.md`, one section per
row). Of the 18 class-2 rows, 16 are the same reading with the colour on another letter or word: the tanwīn that takes
Warsh's naql (wafi 104), the tanwīn's ḍamm before a hamzat waṣl (25:8, wafi 213-214), the sakt between two sūrahs
that the print draws at a sūrah's last word (wafi 46-50; the joins between sūrahs are not modelled), the words either
side of a dropped word (57:24, wafi 368), the bāʾ after al-Sūsī's hidden mīm (wafi 64). Two were an engine fault:
25:10:16 kept the doubling of Ḥafṣ's text after the rafʿ of Ibn Kathīr, Shuʿbah and Ibn ʿĀmir (wafi 330), fixed in
stratum c ([usul-model.md](usul-model.md) §5.3, `tests/test_merge_across_words.py`); the same search found the mirror
at 20:39 for Abū Jaʿfar (idah 309). So a print-only finding with no label is mostly the print colouring more than the
engine marks, and now and then a real fault.

**Known limits.** The print colours more than "differs from Ḥafṣ" (pure red is a wajh, black with a red mark a stop
form), which is why `red_only` and `ra_lam` exist and why a clean `print-only` list is not a clean engine. A word
before an āyah marker that the print colours as a stop form and the engine gives no stop difference for is a finding
(`ayah_end`), not a cause. The wajh
lookup tries one switch or a pair; a word that needs three switches stays unlabelled. A coloured word the tool lays
on its neighbour appears as a pair (print-only here, engine-only beside it when the neighbour is marked), but when the
neighbour is plain it is a lone false flag: look at the sheet before believing a flag on a page marked `align?`.
The views are the exported ones (`render.page`); a view older than the data under it shows the old reading (the
Hishām places showed it on 2026-12-17: the print coloured all five, the old views marked none, the re-exported views
mark them).

## 7. Frozen tests

A frozen file is one whose content may not change without the maintainer: the tests that hold a rule fixed, and the
freeze's own files. The point is an agent that edits a test so its own change passes: a failing frozen test means the
change is wrong, not the test. `tests/frozen.lock` lists the files (JSON, sorted: path to the sha256 of its bytes);
`tests/frozen.log` is the tracked record of every thaw (date, paths, reason). Frozen from the start: `tools/frozen.py`,
`tools/frozen_hook.py`, `tests/test_frozen.py` and `.claude/settings.json`.

```bash
python3 tools/frozen.py check                    # every listed file exists with its hash (exit 1 names each that does not)
python3 tools/frozen.py check --history          # also: the lock against HEAD and HEAD^ and the log (below)
python3 tools/frozen.py freeze tests/test_x.py   # add protection: any time, by anyone, no terminal needed
python3 tools/frozen.py list                     # the frozen paths
python3 tools/frozen.py thaw tests/test_x.py --reason "why"            # maintainer, in a terminal: re-hash after a change
python3 tools/frozen.py thaw tests/test_x.py --remove --reason "why"   # maintainer: drop the entry
```

`freeze` adds files not yet listed and never changes an entry (an already-listed file that has changed is refused).
`thaw` refuses unless stdin and stdout are both a terminal, shows `git diff --stat HEAD` of each file, asks for the word
`thaw` and today's date, then writes the new hash and one line to `tests/frozen.log`. No flag or environment variable
skips the terminal check, on purpose: an agent that needs a frozen file changed asks the maintainer to run it.

What stands in the way, from the soft end to the hard one:

- `tools/frozen_hook.py` is a Claude Code `PreToolUse` hook (`.claude/settings.json`, with matching `permissions.deny`
  rules). It refuses Edit, Write and NotebookEdit of a frozen path, the lock, the log, the two tools and the settings
  file, and a shell command that mentions `frozen` with `thaw` or that names such a file with a writing form (a
  redirect into it, `tee`, `sed -i`, `mv`, `rm`, `cp`, `git checkout`/`restore`/`apply`, `truncate`, `perl -pi`,
  python run with `-c` or a heredoc). Reading and running tests pass. It is a speed bump: it is blunt, it gives false
  refusals, and it only sees what the agent's own tools do.
- `python3 tools/frozen.py check` fails on a changed or missing file, and on a malformed lock or one that names a path
  outside the repo. `tests/test_frozen.py` runs it, so the full test run and CI do.
- A lock rewritten to match a tampered file has the right hashes, so `check` cannot see it. `tests/test_frozen.py` also
  compares the lock with the one in `HEAD` and in `HEAD^` (a pull request's merge commit has the base as `HEAD^`): an
  entry whose hash changed or that is gone must have a line in `tests/frozen.log` gained since, naming its path, and no
  older log line may disappear. When git or a committed lock is missing the test skips and says why in the reason.

What it cannot stop: someone with a shell can still edit the lock, the log and the files together, delete the hook, or
set `disableAllHooks` in a local settings file; a script that builds its path at run time passes the hook; a thaw can be
driven through a pseudo-terminal by a program that knows the word. None of that is silent: it shows in git as a change to
`tests/frozen.lock` or `.claude/settings.json`, and the lock-against-history test fails unless the log names the path.
Read a diff that touches either as a request for the maintainer's attention.
