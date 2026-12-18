# al-Mushaf: rules for a session

Read [`STATUS.md`](../STATUS.md) (short: state, open questions, next steps) and the one doc under
[`docs/`](../docs/README.md) that covers your task. Do not read the history files unless you need the
reasons behind a decision.

## Rules

- **Every fact cites a page**, read from the page (`python3 tools/book.py SLUG PAGE`). Never write
  Qurʾānic text or a qirāʾāt fact from memory.
- **This repo is public: never commit book text.** Quotes stay in `pipeline/out/` and
  `pipeline/work/` (gitignored).
- **A change to the engine or the uṣūl data is shown by the record.** `python3 tools/recorded.py check` names the rāwī
  and sūrah whose reading moved and the words; a moved reading is accepted by the maintainer before the record is retaken
  (`take --accept`). The old engine is under the tag `old-engine-final`.
- **Check the data before calling something taḥrīr, khulf or an omission.** Ask the maintainer only what
  the pages cannot answer, neutrally, with the page numbers.
- **Anything judged by eye is shown as an image**: the print beside the output.
- **Every check needs a broken input it catches.**
- **Frozen tests (`tests/frozen.lock`) are never edited to make a change pass.** A failing frozen test means the change
  is wrong, or the maintainer thaws it in a terminal (`tools/frozen.py thaw`); `freeze` adds protection any time. See
  [`docs/checks.md`](../docs/checks.md) section 7.
- Decisions on readings are the maintainer's. Record one in `docs/decisions.md`, with its date and pages.

## Before finishing

- **One command: `python3 tools/ship.py`** (record, report, KFGQPC, packs, proof, tests, web). It reads again only what the edit
  reaches, so most fixes take a minute or two. Where a reading moved it stops and shows the words; on the maintainer's word,
  `python3 tools/ship.py --accept`. Do not run its steps again by hand, before or after it.
  GitHub runs the whole test suite and the whole record on the push, builds the packs and the site from the commit and
  proves them. **Nobody deploys by hand**: on a push to `main` with every job green, CI publishes that build
  ([`docs/deploy.md`](../docs/deploy.md)). `npm run deploy` is retired. Settings and secrets of the repository and of
  Cloudflare are the maintainer's.
- Between edits: `python3 tools/recorded.py check` (what moved) and `python3 tools/test.py --changed`. Nothing else.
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
| Docs, tests, tools, ordinary render / web / pipeline code | Sonnet, medium or high |
| Engine or data-model changes; reading book pages for a qirāʾāt question | Opus, medium (high only when stuck) |
| Auditing a diff, deciding what a page settles, the brief itself | the orchestrating session |

- A brief names the files, what done looks like, and the checks to run. It gives no rule from memory: the
  worker reads the page.
- Workers run `tools/test.py --changed`; the full suite runs once, by whoever commits.
- Two workers never edit the same files at once.
