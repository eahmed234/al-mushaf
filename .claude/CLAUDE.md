# al-Mushaf: rules for a session

Read [`STATUS.md`](../STATUS.md) (short: state, open questions, next steps) and the one doc under
[`docs/`](../docs/README.md) that covers your task.

## Rules

- **Every fact cites a page**, read from the page (`python3 tools/book.py SLUG PAGE`). Never write
  Qurʾānic text or a qirāʾāt fact from memory.
- **This repo is public: never commit book text**, only the page. The exceptions are the text of the two poems, in
  `data/matn/` and nowhere else, and the few words in which a book names a farsh reading, in the farsh files
  (`docs/decisions.md`, "The two poems", "No book text in the public repo").
- **A change to the engine or the uṣūl data is shown by the record.** `./mushaf record check` names the rāwī
  and sūrah whose reading moved and the words; a moved reading is accepted by the maintainer before the record is retaken
  (`record take --accept`). The engine is the Rust crate `engine/`; `mushaf_model.api` asks it from Python.
- **Check the data before calling something taḥrīr, khulf or an omission.** Ask the maintainer only what
  the pages cannot answer, neutrally, with the page numbers.
- **Anything judged by eye is shown as an image**: the print beside the output.
- **Every check needs a broken input it catches.**
- **An engine fault found by eye is first an invariant of `./mushaf audit`** (new or widened), which shows every place of
  its kind; then it is mended, and its entry leaves `data/audit_open.yaml`, which only shrinks
  ([`docs/checks.md`](../docs/checks.md#the-engine-against-itself-mushaf-audit)).
- **A drawing fault found by eye is first a check of the page pass** (new or widened: `forms`, `ink`, or a section of
  `web/test/view_checks.ts`), which shows every place of its kind; then it is mended, and its entry leaves
  `web/test/forms_open.json` or `web/test/ink_open.json`, which only shrink
  ([`docs/checks.md`](../docs/checks.md#the-drawn-page-against-itself-forms-and-ink)).
- **A new test takes under a second**; what must cover every page or rāwī goes in Rust or in the pass over the pages that is
  there ([`docs/checks.md`](../docs/checks.md#what-a-new-test-may-cost)). The runs fail one over five.
- **A test that states a reading is never edited to make a change pass.** Where it fails the change is wrong, or the
  maintainer changes the ruling.
- Decisions on readings are the maintainer's. Record one in `docs/decisions.md`, with its date and pages.

## Temporary files

- `/tmp`, the session scratchpad included, is a RAM disk of 7.8 GB that every session shares; when it fills, commands
  in all of them fail. Anything that may pass 200 MB in total (page images of a whole book, a second build or pack to
  compare, a copy of `engine/target`) goes in `build/scratch/<task>/`, which is on disk and ignored by git.
- Delete your own `build/scratch/<task>/` when the work that needed it is done, and never another session's.

## Before finishing

- **One command: `python3 tools/ship.py`** (record, report, page ledgers, KFGQPC, the engine's and the Python tests); with
  `--site` the packs, their proof and the web checks too (many uncached pages are left to CI), for a change to `engine/`, `render/` or `web/`. Where a reading
  moved it stops and shows the words; on the maintainer's word, `python3 tools/ship.py --accept`. Do not run its steps
  again by hand, before or after it.
  GitHub runs most of it again on the push (the tests that need the books run only here), builds
  the packs and the site from the commit and proves them. **Nobody deploys by
  hand**: on a push to `main` with every job green, CI publishes that build ([`docs/deploy.md`](../docs/deploy.md)).
  Settings and secrets of the repository and of Cloudflare are the maintainer's.
- Between edits: `./mushaf record check` (what moved), the test modules of what you changed (`python3 tools/test.py NAME`) and,
  after an engine edit, `cargo test --release` in `engine/` and `./mushaf audit`. Nothing else.
- Docs only: no checks.
- Update `STATUS.md` by replacing lines, not appending. Fix any doc your change made wrong.
- A delegated agent leaves commits to whoever briefed it.
- **Commit messages**: a subject of at most 72 characters saying what changed ("Farsh of sūrahs 18-19"), a blank
  line, then the details (pages, counts, proofs) in the body. `git log --oneline` must stay readable.

## Delegating

Size the worker to the work, and say so on every call: a subagent or session always gets a `model` and an
`effort`, never the caller's own by default.

| Work | Model, effort |
|---|---|
| Mechanical, with a rule and a check that proves it (renames, repointing cites, running a listed command) | Haiku, medium |
| Docs, tests, tools, ordinary render / web code | Sonnet, medium or high |
| Engine or data-model changes; reading book pages for a qirāʾāt question | Opus, medium (high only when stuck) |
| Auditing a diff, deciding what a page settles, the brief itself | the orchestrating session |

- A brief names the files, what done looks like, and the checks to run. It gives no rule from memory: the
  worker reads the page.
- Workers run the test modules of what they changed; the full suite runs once, by whoever commits.
- Two workers never edit the same files at once.
