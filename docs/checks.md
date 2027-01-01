# Checks: how correctness is established

What the tests and checks compare, what each needs, and which to run before you finish a change. For the sources, see
[sources.md](sources.md); for the data files, [data.md](data.md); for terms, [glossary.md](glossary.md).

A reading counts as right when the book page says so (a cite in the data) and the other sources agree, or when the
difference is read on its page and recorded with a reason.

## 1. Tests

### The suite

```bash
python3 tools/test.py                     # every tests/test_*.py, one process per module, across the cores (run before finishing)
python3 tools/test.py -j 4                # at most 4 processes (default: the CPU count)
python3 tools/test.py NAME NAME           # only these modules
python3 tools/test.py -k PART             # only modules whose name contains it (repeatable)
python3 tools/test.py --strict            # CI: also fail on any skipped test that tests/ci_skips.txt does not list
python3 -m unittest                       # the same tests in one process (slower)
cargo test --release --manifest-path engine/Cargo.toml   # the engine's own tests (engine/tests/)
```

Every test of the engine is under `engine/tests/` (`unit.rs` for a part by itself): the crate is not built as a test of
itself, and `unit.rs` fails where a test is written under `engine/src/`. The files are modules of one program (`main.rs`),
which loads the data once (`crate::M`, or `crate::X` with a page layout) and runs them side by side; a new file is named there,
or `unit.rs` fails. `audit.rs`, `record.rs`, `statements.rs` (they load changed data or write a record) and `ways.rs` (it times a
call) are programs of their own, `[[test]]` in `engine/Cargo.toml`. One file's tests: `cargo test --release --test main stops::`.

`tools/test.py` reads the Ḥafṣ spine and KFGQPC's eight prints once (a print taken apart is kept under
`build/cache/kfgqpc/`, named by the hash of its file and of the reader), builds the engine's library, and forks each
module's process from there, the slowest of last time first (`build/test_times.json`). It prints one line per module,
the output of any failed module, a total, the skipped tests by reason and the expected failures by name. Exit status 1 if
anything failed, and also when:

- a module ran nothing: it selects no test, or every test skipped (`NOTHING RAN`);
- an `@expectedFailure` test passes (`UNEXPECTED SUCCESS`: take the decorator off, the bug is fixed);
- a `-k` or a module name matches no module;
- a test takes more processor time than it may (`TOO SLOW`, [below](#what-a-new-test-may-cost));
- with `--strict`, a test skipped that `tests/ci_skips.txt` does not list (`UNLISTED SKIP`).

### Two rules for tests

- **A test that states a reading is never edited to make a change pass.** Where it fails the change is wrong, or the
  maintainer changes the ruling.
- **Every check has a twin test that plants an error** and asserts the check catches it: a missing cite, an unknown
  wajh, a rule planted out, a changed word. A check that has never failed on bad input may be passing for the wrong
  reason. When you add a check, add its twin. `tests/shared.py` caches results only while no `mock.patch` is active, so a
  planted run always recomputes.

### What a new test may cost

The checks grew to an hour on GitHub once, and the engine was written again in Rust to bring them down. So a test has a price, counted in
seconds of processor time, which a busy machine changes less than the clock's.

- **A test takes under a second.** It reads a few pages or words chosen for what they show, and plants its error in one of them.
- **What must cover every page, sūrah or rāwī is not a test of its own.**
  - A reading or data: a check in `engine/`, run by `./mushaf` (`record check`, `build`, `madd check`), in Rust and on every core.
  - What the engine says of a word against itself: an invariant of `./mushaf audit`, or a widening of one
    ([below](#the-engine-against-itself-mushaf-audit)).
  - What is drawn: a section of the pass over every page that is there (`web/test/view_checks.ts`, the units of `web/test/units/` listed in `corpus_units.ts`), which draws a page once
    for all the sections of a unit. That pass imports no sentence of the interface, so that a changed wording checks no page again.
- **Work that several tests need is done once** (`tests/shared.py`, or the top of the file).
- **A commit that adds more than ten seconds to a run says so in its message, and why.**

Both runs hold each test to it. `python3 tools/test.py` and `npm test` fail a test that takes more than **five** seconds (`TOO SLOW`, by name):
five and not one, because the same test was seen to take nearly three times as many beside other work. The slow tests there were when this was written are in
[`tests/slow.txt`](../tests/slow.txt) and [`web/test/slow.txt`](../web/test/slow.txt), each with its seconds, and fail past two and a half times that.
A line is taken out when its test is made faster; one is added only with its reason beside it. What each test took last is in
`build/test_cpu.json` and `build/web_test_cpu.txt`.

Not held: the engine's own tests (`cargo test` gives no time for each), the pass over every page, and a program that a web test starts.

### What skips

| Needs | Set up with | Without it |
| --- | --- | --- |
| `sources/spine/hafs.jsonl` and `sources/kfgqpc/` (`needs.sources` in `tests/needs.py`) | `python3 -I tools/fetch_sources.py`, `python3 tools/build_spine.py` | most engine, KFGQPC, farsh and render tests skip |
| `books/` (`needs.books`) | `python3 -I tools/fetch_books.py` | tests that read book pages skip |

A few tests carry their own guard: the packs and stop data under `build/` (`./mushaf build`), the printed muṣḥafs with
the page views, the render extras (section 5), the DigitalKhatt source. A run with skips is not a full run: say so when
you report it.

**On GitHub** (`.github/workflows/ci.yml`), the `tests` job runs `cargo test`, `./mushaf check`, `./mushaf record
check --audit` (the record and the audit, of one reading), `python tools/test.py -j 4 --strict`, `checks.ledger` and `checks.api --all` (every sūrah). `sources/` is fetched there and `books/`
and `build/` are absent, so `tests/ci_skips.txt` lists exactly the tests that skip, one `module.Class.test` per line,
under a comment naming the missing input. A skipped test that is not listed fails the run: a new skip is a decision.

### The web tests

```bash
cd web && npm test          # layout, justification, packs, labels …; a page unchanged since it passed is not checked again (WEB_NO_CACHE=1: all)
cd web && npm run typecheck # tsc --noEmit; what it found in an unchanged file is kept (build/cache/tsc/)
```

**The page pass** is the first part of `npm test`: the units of `web/test/units/`, listed in `corpus_units.ts`, each a
family of checks over its pages, with its totals read by the test files it names. Its cache (`build/cache/web/`) keeps a
page that passed under a hash of what its check read; an edit to code a unit runs makes that unit draw every page again,
which for all of them takes minutes. `WEB_PAGES=cached` (set by `tools/ship.py --site`, never by CI:
`tests/test_ci_deploy.py`) keeps that short: a unit with at most a few items the cache does not answer (`FEW` in
`web/test/corpus.ts`) has them drawn, and one with more is **left to CI**: nothing of it is drawn, its tests are skipped,
saying so, and the run ends with `web pages: N units from cache, M with a few pages drawn here (I items), K left to CI:`
and their names. It is the whole unit and not the page, since the totals, floors and registers are a unit's. A unit left
to CI stays cold until a run without the variable (`npm test`, or `tools/ship.py --site --pages`). A test that reads a unit is
written with `pageTest` (`web/test/page_test.ts`), which skips it there; written with `test`, it fails there.

The web tests read what is built: run `./mushaf build`, `python3 -m render.shawahid_data build`,
`python3 -m render.reconciled_data build`, `python3 -m render.shapes` and `npm run assets` first
([render.md §2](render.md#2-commands)). CI runs them in its six `web` jobs, a part each (`npm test -- --part 2/6`), on Node 26 ([deploy.md](deploy.md)).

`npm run assets` proves every page it writes, and keeps a pass cache of its own (`build/cache/web/assets/`,
`web/scripts/shelve_cache.ts`). It writes `data/` in jobs: a part of the text, for every rāwī and layout, or a file of one
layout's pages. A job is not run again where the code its worker runs and every byte of the build it reads are those of a
run in which it passed; an entry whose files are not their bytes is not taken. `WEB_NO_CACHE=1` runs every job, and CI keeps no
cache. The published folder is held to its index on every run.

### Where the books differ

```bash
python3 -m render.reconciled_data check      # data/reconciled.yaml: its fields, its pages, its words against the engine
```

It exits 1 on a word whose reading is not the pinned one (the entry is read again, then `pin`), a value said to be absent
that is offered, an unknown book or slot, or a page past a book's end where the book is on disk (CI has none: its line
says so). The page's build then fails on a word the published readings do not draw as that reading ([data.md](data.md#reconciledyaml)).

### The madd data

`./mushaf build` writes where each madd rule puts its sign, per page, then holds every page to the pack bundles beside it and
places it again (its line `madd:`). `./mushaf madd check` does the second part alone, on a build that is there
([packs.md, "Madd data"](packs.md#madd-data)).

### The verses of the rulings, and the two poems

```bash
python3 -m render.shawahid_data check        # data/shawahid against every farsh place and every rule on every word of the site
python3 -m render.shawahid_data build        # the same, then build/shawahid/shawahid.json; the publish needs it
python3 -m checks.shawahid_pages             # each verse of data/shawahid on the pages its ruling cites
python3 -m checks.matn                       # the poems of data/matn: the count and the metre
```

The first two need `./mushaf build`. The check exits 1 on a farsh word the seven differ on with no verse of
al-Shāṭibiyyah, an imām who leaves his aṣl and is not named under `durrah`, a verse the poem does not have, or a rule
the site shows with no verse for a reader and no `none` saying why. It says that a verse is given, not that it is the
right one.

`checks.shawahid_pages` holds each verse to the pages its ruling cites. `data/shawahid/pages.yaml` (numbers only, made by
`python3 -m checks.shawahid_pages index` from `books/`) gives, for each verse of the two poems, the page of al-Wāfī or
al-Īḍāḥ that prints it and the last page of its commentary: al-Wāfī comments verse by verse, al-Īḍāḥ prints a block of
verses and then comments on all of them. A verse fits a cite inside that range: a farsh verse against the cites of its
row's places, an uṣūl verse against the cites of every ruling of its rule that it is shown for (read from `build/`, so
`./mushaf build` comes first). What is right and does not fit is listed with its reason in
`data/shawahid/pages_except.yaml` (a farsh word whose reading an uṣūl verse gives; a verse said once for every place of
a word; a rule stated once and cited elsewhere), and a listing no longer needed fails. Where `books/` is here,
`pages.yaml` is made again and compared; in CI that part is skipped and the line says so. 2,684 farsh and 743 uṣūl verses
are held, 111 listed. It holds a verse to a page, not to a word: a wrong verse commented on the same page passes, and so
does a verse too many from the same block.

`checks.matn` holds the count (1,173 and 241 verses, each two halves) and the metre. The metre catches a lost or doubled
word and a vowel on a sukūn almost always, a lost shaddah two times in three, and one short vowel for another almost
never, so the vowels rest on proofreading against the page. Two halves are out of measure in the print (Durrah 194,
al-Shāṭibiyyah 930) and are listed in the check.

## 2. The checks

The checks read the engine in `engine/`, run as `./mushaf` or asked from Python through `mushaf_model.api.Mushaf`. See
[usul-model.md §8](usul-model.md#8-how-it-is-proved). "Needs" beyond `data/` and the code: `S` = `sources/` (spine,
KFGQPC), `B` = `books/`.

| Command | Compares | Needs | When |
| --- | --- | --- | --- |
| `python3 -m checks.api [--surah N …] [--rawi R …] [--show N] [--jobs N]` | the reading of whole sūrahs against KFGQPC's eight riwāyāt, word by word, vowel-aware; a word agrees if the default or a switch of the rāwī's wujūh gives KFGQPC's form. Default sūrahs 1-3, all eight; `--all`: every sūrah. `--quick`: Warsh, sūrah 3. Exit status 1 on an open word, or on an entry of `data/kfgqpc_explained.yaml` whose rāwī and sūrah were run and that explains no word of the run, or on a rāwī's sūrah with other unaligned words (KFGQPC dividing them otherwise) than `UNALIGNED` lists | S | statements, farsh, engine |
| `python3 -m checks.usul_debt [--surah …] [--rawi …] [--out build/usul_debt]` | every open `checks.api` difference, split into uṣūl-only and farsh-like and grouped by cause; default all 114 sūrahs | S | statements, engine |
| `python3 -m checks.ledger [--write [--accept]] [--quick]` / `--unbuilt` / `--unasked` `[--book B]` | every ruling of `data/ledger` against the engine (below) | S | statements, farsh, engine |
| `python3 -m checks.farsh_written [SŪRAH …]` | `data/farsh_books` and `data/farsh_text`: their shape and their agreement with each other; each text's characters, rasm (`checks/farsh_rasm.py`) and the mark on each letter a reading names (`checks/farsh_marks.py`); exit 1 on any problem | S | farsh |
| `python3 -m checks.farsh --surah N [--show N] [--report]` | `data/farsh_books` against KFGQPC: farsh differences KFGQPC shows that the table lacks, and the reverse; one sūrah a run | S | farsh |
| `./mushaf check` (or `python3 -m mushaf_model.validate`) | `data/statements` and `data/relations` are well formed ([data.md](data.md#statements)) | S | statements, relations |
| `./mushaf record check [--audit]` | the engine's own output against its record (below) | S | rules, statements, farsh |
| `./mushaf audit [RAWI …] [--surah LIST] [--show N]` | what the engine says of a word against itself (below) | S | engine, statements, farsh |
| `python3 -m checks.book_quotes [--base REV] [--history] [--show]` | no book's words in a tracked file (below) | S, B | any file with Arabic in it |
| `python3 -m checks.counts [--surah N …]` | `data/counts.yaml`: arithmetic against the spine, and each count's verse ends against KFGQPC's prints; `build/counts.md` | S | counts or spine |
| `python3 -m checks.spine [--show]` | KFGQPC's eight riwāyāt align with the spine's projections without gaps | S | spine |
| `python3 -m checks.mudgham [--surah N …] [--show N]` | al-Sūsī's idghām kabīr as the engine merges it against al-Budūr's per-rubʿ lists (`checks/budur_lists.py`); `build/mudgham_check.md` quotes the book and is not tracked; a few minutes | S, B | idghām kabīr data or rule |
| `python3 -m render.lines check`, `render.lines13 check`, `render.lines15 check`, `render.lines16 check`, `render.numbering check`, `render.marks check`, `render.ruku check`, `render.pause_signs check` | the files of `data/layout` against their sources or their own counts ([data.md](data.md#layout)) | S | layout data |

`checks/kfgqpc.py` holds KFGQPC's texts and the key a word is compared by. The key reads a hamzah above its seat and one below
it as the same letter. Where the seat is a kashida `checks.api` compares the two apart (`below`), and a word that differs only
there is a difference as any other.

**Book quotes.** A quote is five or more consecutive Arabic words that stand in a book's text (`books/*.txt`) and are not
the Qurʾān's, or a three- or four-word phrase in quotation marks that stands in a book. In `data/farsh_books` and
`data/farsh_text` a farsh `reading` is the standard terms, so only 15 words or more count there. Titles, labels and
readers' names are allowed, and `checks/book_quotes_allow.yaml` holds the rest, one entry per run (the path and a hash,
never the text) with its reason. Without `books/` or `sources/` the check prints `skipped` and exits 0; GitHub has no
`books/`. `tools/check.py` run by hand runs it on the changed files, and `tools/ship.py` on the whole tree.

### The page ledger (`checks.ledger`)

`data/ledger/{idah,wafi,idah_farsh,wafi_farsh}/*.yaml` holds one row for each ruling read off al-Īḍāḥ 38-395 and
al-Wāfī 40-382, without the book's words: the page, the ruling in English, the places it names, the verdict on the data
and on the engine when the row was judged, and what the engine gave there (`engine_checked`). The check reads the engine
again at those places and writes each row's `state`:

- `holds`: judged right and reads as recorded. A `holds` that is lost fails the run;
- `differs`: the engine does not read what was judged right, or was judged wrong;
- `not_built`: judged wrong, still reads as recorded, and the data says it is not built;
- `not_testable`: nothing to test, or judged wrong and the text has since moved, with the `reason`.

`state` and `reason` are written by `--write`, never by hand; `--accept` with it accepts a lost `holds`. The check also
fails on a stored state that is not the one found. `--unbuilt` lists the rulings not built, by page.

The check holds the engine to the readings the ledger found right. It does not decide what a page says: a row judged
wrong stays so until someone reads its page again and edits the row. An entry of `engine_checked` can ask for a word's
text, for every form at a stop or a start inside an āyah, and for what is no text (the ends of a stop, the way between
two sūrahs, a choice, a rule, two choices that are refused together). The forms of each are in the docstring of
`checks/ledger.py`; an entry that fits none of them is an error, with its row.

**What is not asked is counted.** What a row says of the engine in words that make no question stands under `not_asked`; the
words of an entry that said more than the questions made of it (a rule's name, another wajh) stand under `partly_asked`. The
check reads neither: its summary counts them and `--unasked` lists them. Each number has a ceiling in `tests/test_ledger.py`
and only shrinks: an entry leaves when its question is written in one of the forms, from the page.

The ledger tests what KFGQPC cannot: every ruling of a chapter, not only the words that eight prints write.

### The model's recorded output (`./mushaf record`)

The record proves that the model's reading of every sūrah for every rāwī is what it was when the record was taken. For
each (rāwī, sūrah) the capture (`engine/src/record.rs`) is the sūrah read through with its marks and choices, every other
reading a single switch gives (and the pairs of switches that meet on a word, and those a refused switch needs), and each
āyah stopped on with every stop form. `tests/recorded/model.json` holds three hashes per row (2,280 rows): `default`,
`options` and `stops`, so a failure says which moved. It holds no text.

```bash
./mushaf record check                    # every row read again, against the record
./mushaf record check warsh --surah 2    # one rāwī or sūrah (several rāwīs; --surah takes lists and ranges: 2,18-20)
./mushaf record check --audit            # and `./mushaf audit` (below), of the same reading: a fifth less work than the two
./mushaf record take --accept            # record the readings as they are now, after an intended change
```

A check of the whole record also fails where a key of `data/statements/keys.yaml` is a rule of no row, so that a change
of what reads it would go unseen; the few keys no row can hold say so, with the reason, in `engine/src/keys.rs`
(`recorded`). `engine/tests/record.rs` plants a changed statement, a missing row, a record of another format
and a `take` without `--accept`.

After an intended change, `check` names every row that differs (exit 1) and, where the capture of the recorded state is
on disk (`build/recorded/`, written by `take`), the words: slot, field, before → after. Read them (a shown image for
anything judged by eye), then `take --accept`. `take` without `--accept` writes nothing where a reading moved. Commit the
new `tests/recorded/model.json` with the change that moved it.

With `--audit` the record's lines come first and the audit's after them, each as its own command prints them. The exit status
says which is wrong: 1 the record, 3 the audit, 4 both (2: the command could not run). An audit that cannot be made, as with
a register that is not well formed, is said and counts as wrong; the record keeps its verdict.

### The engine against itself (`./mushaf audit`)

The engine writes a word's text, lists its rule lines with a value each, and offers choices. Where two of these
contradict each other one is wrong, and no book is needed to see it. The audit (`engine/src/audit.rs`) reads what the
record reads, for every rāwī and sūrah, and also each word inside an āyah that has a hamzah or a stop of its own, stopped
on in each of its forms. It holds eleven invariants (`CHECKS`):

- `dead_choice`: a value offered changes what is read, and no two values of a key are one reading;
- `twice_offered`: no two keys offer one reading;
- `lost_line`: a letter a rule decided, and left as it was, has the rule's line;
- `line_says_drawn`: the value a line gives is the state of its letter in the word;
- `choice_exact`: the choices offered are the lines' values, and a line of two values is offered;
- `round_trip`: a word's text is its letters, and a mark is on a letter it has;
- `neighbours_only`: a word is read the same with only the words beside it;
- `farsh_tie`: of farsh words a row of `data/relations` ties to one another (55:56:5 and 55:74:2), the defaults stand together, each
  way offered stands with some way of the others, and what the row does not allow is refused, in one passage and over the whole
  reading. A row that is written and not enforced is found by it; a row nobody wrote is not.

Three hold how a word is written, which for the twelve readings KFGQPC does not print is held to no outside text:

- `mark_order`: of two marks on one letter, one order is written in every reading, option and stop form. The order fewer
  distinct words have is the one reported, which does not say it is the wrong one. Not counted: a dagger alif before the
  tas-hīl dot on a consonant, where the dot is the small alif's (KFGQPC's Qālūn at 6:40:2);
- `signs_known`: the marks a letter carries are a set that one of the eight readings held to KFGQPC writes, read on.
  Consonants are one kind; seats, hamzahs, vowel letters, the kashida and tāʾ marbūṭah are each their own; whether the
  letter ends its word counts, the letter after it does not. What is right and proper to one reading is a row of `PROPER`
  (`audit/proper.rs`): who, where, whether at a stop only, and why, with its page. A row its reading no longer writes is a fault;
- `bare_letter`: a letter read as a sākin of its own has a mark. "Read" is the engine's own model (`sound.rs`): not a madd
  letter, not merged, not unread, not an alif, not an opening letter; nor what the ḍabṭ leaves bare (a hidden or merged
  nūn, a mīm before bāʾ, ط before ت, ق before ك, the letter a stop's ḥadhf leaves last).

The first two compare every word with every other, so they are held on a whole run only; a partial run skips them and
does not call their entries stale.

```bash
./mushaf audit                           # every rāwī and sūrah
./mushaf audit warsh --surah 33          # one rāwī or sūrah (several rāwīs; --surah takes lists and ranges)
./mushaf audit hisham --show 500         # print more than the first 200 new contradictions
```

**The register.** `data/audit_open.yaml` holds the contradictions that are known and not yet mended: the invariant, the
rule's key, `why`, under what it is read, and the words by rāwī, or their count where the fault is of every word of a
kind. The run exits 1 on a contradiction that is not listed, and on a listed one that is no longer found. A partial run
holds only the listed places it read; a count and an `under` are held only where every sūrah of the rāwī was read.

**Not covered.** Of a stop inside an āyah on a word with no hamzah and no stop of its own, nothing is read.
`line_says_drawn` says nothing where a value names no state of one letter:

- lengths that no sign tells apart (`badal`, `lin_hamz`, `madd_arid`, `madd_lazim*`, the `kabir_*` ways, of which only
  the merge is held); of the other madds only qaṣr against the rest;
- what the text never shows (`tarqiq_ra`, `taghliz_lam`, `iltiqa_sakinayn_tanwin`, a sakt that is not of the opening
  letters beyond the reading of the hamzah after it, and that there is none);
- `dabt` and `idgham_saghir_word`; `mim_jam_sakin` where the mīm follows the hāʾ and `muttasil_isqat` where it follows
  the munfaṣil; taqlīl against imālah; which hamzah a stop form's name changes (`stops::checks::contradictions` reads
  those names);
- of a letter tilted that a stop form took away, it holds only that some letter of the word is.

`engine/tests/audit.rs` plants a broken input for each invariant and for the register, and for the run with the record's.
`tools/ship.py` (its step `report`) and CI run it with the record check (`./mushaf record check --audit`).

**The working rule.** An engine fault found by eye is first stated as an invariant the audit holds, or as a widening of
one, so that the run shows every place of its kind. Then it is mended, and its entry leaves the register with the fault.
The register only shrinks: nothing is added to it to make a run pass. The one exception is a fault the audit newly finds
when an invariant is added or widened, which goes in with its `why`.

### The drawn page against itself (`forms` and `ink`)

The checks of the drawing were each written after a fault was seen: a sign of one kind against the ink around it. Two
checks ask the general question instead, of all ink, and need no fault to have been seen first. Both are parts of the pass
over every page (`web/test/units/`) and have a register, as the audit has.

- **`forms`** (`web/test/form_checks.ts`, held by `forms.test.ts`): every form of every word the app can draw, for every
  rāwī: the default reading's, each item of a page's option tables, and each a stop draws in its place. Each is placed
  once, alone, as the page places it, and its marks, dots and signs are held against each other and against its letters.
  A touch has a class, the two pieces' relation and their characters (`mark on another letter U+064F U+06E5`), which
  reads the same when the font changes. 2,545,770 word items; `web/test/forms_open.json` has the classes known and the
  number of distinct words of each: it has none.
- **`ink`** (`web/test/ink_checks.ts`, the section `ink` of `checkView`): on every page of every unit that draws page
  views, in its layout and script, no two glyphs of different runs touch: a word against its neighbour, a sign against
  a word of another line, a pause sign against text. The page is read with its lines set apart as the reader sets them
  (`setting.ts` `layoutSpaced`; `INK_AS_SET` in `view_checks.ts`), not at the even pitch, which no screen shows.
  `web/test/ink_open.json` has the places known, by unit, with the rāwīs that have each, and is empty; each unit's own
  test file holds its part (`inkHeld`). A page is made into the view drawn as the reader makes it (`web/src/dress.ts`,
  [render.md](render.md#from-a-pages-pack-to-the-view-drawn)): in the IndoPak script with the words beside it and its madd
  signs, so its first and last words are the ones read.

```bash
cd web && node scripts/registers.ts forms ink    # after a fault is mended: takes entries out and counts down, adds nothing
cd web && node scripts/registers.ts ink --add    # only for a check that is new or widened: writes all that was found
```

**The registers.** A class or a place found that is not registered fails, and so does more words of a class than
registered; an entry no longer found fails too, until it is taken out.

**Not covered.** `forms` places a word alone, so it does not see what the page adds to it (the sīn of a sakt, the
diamonds, a madd sign's second form); `ink` sees those, on the page as `checkView` draws it: the default reading, joined,
with no length chosen and no stop, the Madinah-script pages without their madd signs (and, on the 16 lines, without that
print's pause signs), no page with a count of sajdahs or the quarters of the juzʾ. The madd signs at each length and the
signs of a stop have their own checks (the units `madd` and `madd_lengths`, `stopmarks_line.test.ts`). A count of words is
held for a class, not the words: one mended and one new in a class pass as none. Neither says a word is drawn as the print
draws it where nothing touches: that is still judged by eye, the print beside ours
([§6](#6-the-by-eye-check-for-rendering-print-sheets)).

**The working rule.** A drawing fault found by eye is first a check of the page pass, or a widening of one, so that the
run shows every place of its kind. Then it is mended, and its entry leaves the register. The registers only shrink,
but for what a new or widened check finds.

### Where the headline numbers print

Do not copy numbers into docs; run the command.

| Number | Printed by |
| --- | --- |
| KFGQPC agreement, explained and open | `checks.api`: lines `total: …`, `of the N that differ: explained … open …` |
| Small wāw / yāʾ | `checks.api`: line `small wāw / yāʾ …` |
| The first letter's shaddah (the merge of the word before; Warsh's and Qālūn's on a wāw or yāʾ after a nūn is their print's convention, `nun_shaddah` in `checks/kfgqpc.py`) | `checks.api`: line `first letter's shaddah …` |
| Uṣūl debt | `checks.usul_debt`: counts at the top of `build/usul_debt.md` |
| Ledger rulings | `python3 -m checks.ledger` |
| Test count | `python3 tools/test.py`: the total line |

## 3. The explained register

A difference a check finds is **open** until someone reads it on its page and decides. It then becomes one of:

| Finding | What to do |
| --- | --- |
| an error in the farsh | correct `data/farsh_books` or `data/farsh_text` ([data.md](data.md#farsh_bookssssyaml)), citing the page |
| an error in the uṣūl or the engine | edit the statements or the engine ([data.md](data.md#how-to-add-a-wajh-by-hand)), with a test that fails without the fix |
| not an error: the print's convention, or a limit of the check | a group in `data/kfgqpc_explained.yaml`, with a cite and a reason |

`checks.api` and `checks.usul_debt` read the register; its form is in [data.md](data.md#kfgqpc_explainedyaml). Rules:

1. Never add an entry to make a number go down. It must name a page or a print and say why.
2. An entry hides a difference from every check, so each new one needs a review.
3. No book text in it: page, verse number and an English reason only.
4. When a fix makes an explained difference agree, remove the entry: `checks.api` fails on an entry that explains no word of the
   sūrahs it ran (CI runs all 114, `--all`). `tests/test_registers.py` holds the register's size to a ceiling, which is
   lowered with it.

## 4. What to run before finishing a change

### One command: `tools/ship.py`

```bash
python3 tools/ship.py            # what moved, then every check of the data and the engine; stops at a reading that moved
python3 tools/ship.py --accept   # the maintainer accepts the moved readings: the record is retaken, the tests run
python3 tools/ship.py --site     # the packs and the web app too, for a change to how a page is built or drawn
python3 tools/ship.py --site --pages   # and every page drawn here: none left to CI
```

Steps that do not need each other run side by side, and the first failure stops the rest. First the engine is built, then
the report (`tools/check.py --ship`, which leaves the validator and the book quotes to the steps below, and has the audit made
with the record check) and the page ledger (`checks.ledger`); where a reading moved, the run stops here and shows the words. A
contradiction the audit found is a problem of the report: it is shown with the words, and stops the run where they are accepted
or none moved, before the record is retaken. (The audit does not read the record, so a retake leaves it as it is.) Then: `./mushaf check` and, once it has
passed, the record retaken (with `--accept`); the engine's tests, KFGQPC over every sūrah
(`checks.api --all`; where it fails, `python3 -m checks.usul_debt` writes the differences sorted for reading),
`checks.book_quotes`, and the Python tests. With `--site` also `./mushaf build`, the verses of the rulings,
`python -m render.shapes`, and web's typecheck, assets and tests (units with many uncached pages left to CI unless
`--pages`: [the web tests](#the-web-tests); the `web` line says which); the test modules that read the build (`BUILD_TESTS` in
`tools/ship.py`) then run after it, the others at once. Each step's whole output is `build/ship/NAME.log`.

**A ruling the ledger lost.** Where the edit moved readings that are not accepted yet, the lost rulings are listed with
them. With `--accept`, or where no reading moved, they stop the run: read the ruling's page; where the ruling still stands
and only the recorded word changed, correct the row's `engine_checked` in `data/ledger`, else the edit is wrong.

**On the push** GitHub runs most of the checks again, builds the packs and the site from the commit and proves them, so a push is
the deploy: on `main`, with every job green, CI publishes that build ([deploy.md](deploy.md)). Two things only `ship.py`
covers: `tools/check.py`'s report, and the tests that need `books/` (`checks.book_quotes` among them).

### After an edit to the farsh or the statements: `tools/check.py`

It finds what changed, checks those files, and reports what the edit changes in the readings, word by word, with KFGQPC's
verdict beside each change.

```bash
python3 tools/check.py                  # your uncommitted edits against HEAD
python3 tools/check.py --base main      # everything since main, committed or not
python3 tools/check.py --surah 18       # read these sūrahs, whatever the edit touched
python3 tools/check.py --json           # the report as JSON
python3 tools/check.py --ship           # as tools/ship.py runs it: no validator, no book quotes (its own steps)
```

It prints a summary and writes the whole report to `build/check/report.md` (and `report.json`). Exit 1 means something to
fix (**Problems**); **To look at** lists what a person should read but need not block (exit 0).

| Stage | What it checks | Reported as |
| --- | --- | --- |
| What changed | `git diff BASE` and untracked files; the farsh entries and places changed | the list |
| Well formed | the farsh files (`checks/farsh_written.py`); `data/statements` and `data/relations` (the validator). Each is asked of the base too | a problem, only when the base did not already have it |
| Book text | long Arabic runs added to changed files: 15 words or more in `data/`, 6 or more elsewhere | to look at |
| Book quotes | `checks.book_quotes` on the changed files; skipped, with the reason, where `books/` or `sources/` is not | a problem |
| Readings | the (rāwī, sūrah) rows `./mushaf record check` says moved, those retaken since the base and those whose explained KFGQPC words changed, read at the base and now: text, the texts of the other wujūh, rules, farsh statements; KFGQPC's verdict for the eight it prints | the changes, grouped by word; a word that agreed with KFGQPC, now differs and is not explained is a problem |
| Stops | the same rows where their stops moved: each āyah's last word at a stop, in each stop form. Where the engine's source changed, the base cannot be read with it: the report gives the words the record names | the changes |

A key that no row of the record has a rule of is also a problem.

### What each kind of change needs beside it

Between edits: `./mushaf record check` and the test modules of what you changed. Before a push `tools/ship.py` runs what "Run"
lists (with `--site` for `engine/`, `render/` and `web/`), so do not run it again by hand; "Also" is what it does not do.

| Change | Run | Also |
| --- | --- | --- |
| Docs only | nothing | check the links |
| Farsh (`data/farsh_books`, `data/farsh_text`) | `python3 tools/check.py`; `python3 tools/test.py`; `python3 -m checks.ledger` | `checks.api --surah` and `checks.farsh --surah N` on the sūrahs touched |
| Statements and relations (`data/statements`, `data/relations`) | `./mushaf check`; `python3 tools/check.py`; `checks.api --all`; `checks.ledger`; `python3 tools/test.py` | |
| The explained register | `python3 tools/test.py`; `checks.api --all` | the entry is reviewed |
| Engine (`engine/`; its Python face `mushaf_model/`; the shared base `mushaf_core/`) | `cargo test --release --manifest-path engine/Cargo.toml`; `python3 tools/test.py`; `./mushaf record check`; `./mushaf audit`; `checks.api --all`; `checks.ledger`; `./mushaf check` | meant to change no reading: the record stays as it is; an intended change: `./mushaf record take --accept` |
| A check (`checks/`) | `python3 tools/test.py`, including its planted twin (add one if it has none) | run the check itself on what it covers |
| Render (`render/`, `web/`) | `python3 tools/test.py`; `cd web && npm test && npm run typecheck` (`npm test` draws every page the cache does not have; `ship.py --site` leaves them to CI where they are many) | the packs: `./mushaf build` (it proves them; [render.md](render.md)); anything judged by eye: a print sheet (§6) of the pages it touches |

A run cut short, or with skips from missing inputs, is reported as such, with what did not run.

## 5. The render extras

The engine needs `cargo`; with it, plain `python3` with PyYAML runs the tests and almost every check. Commands that
shape text or read PDFs need the `render` extras of `pyproject.toml` (uharfbuzz, pymupdf, numpy), installed in the repo's
own virtualenv:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[render]"
.venv/bin/python -m <module> …        # from the repo root
```

They are needed by `render.shapes`, `tools/book.py SLUG --pdf PAGE OUT.png`, the editor's page images and the print tools
of §6. `tests/test_shapes.py` skips without them.

## 6. The by-eye check for rendering: print sheets

The printed muṣḥafs (`books/*-ED-6.pdf`, not in git and not fetched by any command; image-only, one per qāriʾ, two for
al-Kisāʾī) are the main thing a render is checked against by eye. Each is the Madinah 15-line page with the letters that
differ from Ḥafṣ coloured, waqf and count signs, notes in the outer margin, and after page 604 a colour key and the
qāriʾ's uṣūl.

```bash
.venv/bin/python -I tools/print_sheet.py warsh 3 19      # build/print_sheets/warsh_p003.png, …_p019.png
.venv/bin/python -I tools/print_sheet.py rawh 5 --suffix before   # keep a sheet from before a change
.venv/bin/python -I tools/print_sheet.py --key yaqub      # build/print_sheets/key/: the pages after 604
.venv/bin/python -I tools/print_sheet.py --offsets        # the foot's page number at pages 1, 302, 604 of every book
```

A sheet is the print's page (left) beside ours (right, `npm run render`, justified, marks on). A missing view is exported
first with `./mushaf page`. `tools/print_books.json` maps each book to its file, its page offset and whose text its main
lines follow; a rāwī whose differences stand in the margin gets the same print page, labelled so. The series' colour key
(muṣḥaf p612 in each): black is Ḥafṣ and what agrees with him; red with blue marks a word that differs from Ḥafṣ, the
blue on the letter that differs.

### The engine's page beside the print

`tools/print_audit.py` writes, for a rāwī and pages, the engine's reading of the print's page in words and the print's
page in two halves, for reading one against the other:

```bash
.venv/bin/python -I tools/print_audit.py khalaf_an_hamzah 3 19      # build/print_audit/khalaf_an_hamzah/p003.txt, …
.venv/bin/python -I tools/print_audit.py hisham --pages 100-110 --jobs 7 --no-images   # the dumps only
```

`pNNN.txt` has one row per word: the waṣl text, Ḥafṣ's where it differs, farsh, the waṣl rules that differ from Ḥafṣ's,
and how the word reads if the reader stops on it, also in the middle of an āyah (the tool's docstring gives the form of a
row). A dump kept before a change, compared with one after, shows stop forms move in the middle of an āyah, where
`./mushaf record` holds only each āyah's last word.

### The print's colours against the engine (`tools/print_colour.py`)

This check needs no reader. The printed muṣḥafs colour a word wherever the main rāwī differs from Ḥafṣ, and the engine's
page view carries `hafs` on the same words. For the twelve ruwāt KFGQPC does not print it is an independent test of which
words differ. It needs the printed muṣḥafs and `build/page/madinah15/`.

```bash
.venv/bin/python tools/print_colour.py check warsh 3-30                       # build/print_colour/warsh/{summary,mismatches,skipped}.tsv, sheets/
.venv/bin/python tools/print_colour.py run hisham ruways --pages 293-604 --jobs 7 --out build/print_colour   # several rāwīs
.venv/bin/python tools/print_colour.py places hisham 42:13:15 53:37:1          # the verdict at named words
.venv/bin/python tools/print_colour.py report --out build/print_colour         # report.md, findings.tsv and hidden.tsv over a run
.venv/bin/python tools/print_colour.py green warsh 3-604                       # the green rāʾ and lām
```

How a page is read:

1. The page renders at 150 dpi; the text frame is cut into 15 equal bands. Sūrah headers and basmalahs are skipped, and
   the underlines of the margin notes are removed from the ink.
2. The ink of each band gives *pieces*, and one dynamic programme over the page lays the view's words, āyah markers and
   ḥizb signs on them in reading order. A print that breaks a line differently still aligns by word order.
3. Red, blue and green pixels are counted per word box. A word is **coloured** when red + blue reach `MINPX` (60 px: the
   green hamzah and other green marks leave 40-50 red pixels of edge, real words 80 or more). Green alone is a wajh of
   the same letters and is not a difference. Two counts serve the labels: blue pixels that are the mark inside a red ring
   (the print's stop signs, muṣḥaf p610-611), and stray pixels, of a mark centred beside the box or in the top or bottom
   of the band (`EDGE`: of the coloured pixels of words where print and engine agree, about 1.1% have a centre there).
4. The verdicts: *match*, *print-only*, *engine-only*, *both plain*, and *not placed* (the alignment gave the word no
   box: the print was not read there, so it is not agreement).

A run prints, for each rāwī, the pages read, flagged and skipped, the words not placed, then precision (the share of the
print's coloured words the engine marks) and recall, raw first and then with the explained causes left out. The raw
figures say how far print and engine agree; the others only how much of the disagreement the labels explain.

**Labels.** A label is a reading aid: every mismatch is in the tsv. A mismatch with no label, or with a label marked
**kept**, is a finding.

| label | meaning | in "causes left out" |
|---|---|---|
| `surah_edge` | the first or last word of a sūrah: the way between two sūrahs | left out |
| `imala` | Warsh and Qālūn: a yāʾ-class word coloured where the engine's default is fatḥ and no switch reaches the print's taqlīl | left out |
| `naql_from` | pure red before a hamzah whose vowel went by naql (muṣḥaf p612) | left out |
| `red_only` | pure red, no naql after it: a word that agrees with Ḥafṣ and has another wajh or stop form | left out |
| `ring_sign` | all the word's blue is the mark inside a red ring: a stop sign | left out, listed in `hidden.tsv` |
| `stray_colour` | what colours the word is a neighbour's letter or another line's mark | left out, listed in `hidden.tsv` |
| `small_mark` | a small coloured mark on a word that stays black, no ring and nothing stray; a real one-sign difference would sit here | **kept** |
| `small_blue` | under 40 blue px on a word where no rule differs from Ḥafṣ; a real one-sign difference would sit here | left out, listed in `hidden.tsv` |
| `ayah_end_stop` | the word before an āyah marker, and the engine's stop reading of it differs from its waṣl reading; the print gives the stop form | left out |
| `ayah_end` | the word before an āyah marker, coloured, with no stop difference in the engine | **kept** |
| `wajh:cat=value` | one switch (or two) of the āyah makes the engine agree with the print | left out |
| `marks_only` | engine-only; the letters are Ḥafṣ's and only a madd sign, shaddah or ṣilah sign differs | left out |
| `vowel_differs` | engine-only; the letters are Ḥafṣ's but a vowel, sukūn, tanwīn or dagger alif differs | **kept** |
| `sign_differs` | engine-only; another sign differs | **kept** |
| `not_placed` | engine-only, and the word got no box | **kept** |

**The green letters.** Warsh's print keeps a word black and draws one letter green for the rāʾ with tarqīq and the lām
with taghlīẓ (and for the badal and the līn before a hamzah). It is the one print that shows these two sounds, which no
text carries. `green` holds each word's green pixels against the rules `tarqiq_ra` and `taghliz_lam` of its view and
writes `green.tsv`: `match`, `print_only`, `engine_only`, `shared` (a badal or līn in the same word) and `choice` (two
wujūh).

**Limits.** The print colours more than "differs from Ḥafṣ" (pure red is a wajh, black with a red mark a stop form), so a
print-only finding is often the print colouring more than the engine marks. The wajh lookup tries one switch or two. A
coloured word laid on its neighbour shows as a pair of mismatches, or as a lone false one where the neighbour is plain:
look at the sheet. A page is flagged `align?` when its alignment cost is high; its mismatches are suspect and are listed
as flagged. Shuʿbah is compared with `--book asim`; Qunbul and al-Dūrī ʿan Abī ʿAmr have no inline colour. The views are
the exported ones: a view older than the data shows the old reading.

### The margins

`tools/print_margin.py`: eight of the books, of seven qāriʾs, carry a second rāwī in the outer margin (al-Bazzī: Qunbul; al-Sūsī:
al-Dūrī; Hishām: Ibn Dhakwān; Khalaf: Khallād; al-Layth, two books: al-Dūrī ʿan al-Kisāʾī; Ibn Wardān: Ibn Jammāz;
Ruways: Rawḥ). A word with a note carries a thin line under it, and the note stands at the height of the line with the
word written again, the changed letter blue (muṣḥaf p614-615). The tool reads the underlined words and the notes and
sets them against the engine's two views:

```bash
.venv/bin/python tools/print_margin.py check ibn_kathir 3-40 --sheets "engine differs, no note"   # build/print_margin/ibn_kathir/
.venv/bin/python tools/print_margin.py run abu_amr hamzah --pages 3-604 --jobs 2
.venv/bin/python tools/print_margin.py report                                                      # build/print_margin/report.md
```

An unlabelled note is the margin rāwī's. A note in a green frame has a label and can be the main rāwī's second wajh or
both ruwāt's, so it may stand where the engine's two ruwāt agree. A purple line with arrowheads is what both ruwāt have;
one with dots is what one alone has. The classes of a row of `findings.tsv`: `agree`; `note, engine same`; `engine
differs, no note`; `not placed` (never agreement); `underline, no note`; `note, not placed`; `arrow, engine differs`;
`dots, engine same`; `green lines` (not tested). A cause the book itself gives is counted apart (`KNOWN_CAUSES`:
Khallād's incomplete idghām is not noted, muṣḥaf p615). The report gives precision and recall over all pages and over
those not flagged `align?`.

**Limits.** Whether a note's colours and blue letter match the engine's mark (`written`) is a lead, not a verdict. The
label of a boxed note is not read, so a boxed note is never wrong by itself. A print can break a page elsewhere than
ours, and such a word is listed as if it had no note.
