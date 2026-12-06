# al-Mushaf: rules for a session

Read [`STATUS.md`](../STATUS.md) (short: state, open questions, next steps) and the one doc under
[`docs/`](../docs/README.md) that covers your task. Do not read the history files unless you need the
reasons behind a decision.

## Rules

- **Every fact cites a page**, read from the page (`python3 tools/book.py SLUG PAGE`). Never write
  Qurʾānic text or a qirāʾāt fact from memory.
- **This repo is public: never commit book text.** Quotes stay in `pipeline/out/` and
  `pipeline/work/` (gitignored).
- **Uṣūl are frozen.** Do not change a file in `pipeline/usul_freeze.py`'s `FROZEN` (most of
  `mushaf_data/`, `data/usul/`, `data/constraints.yaml`, …) without an approved thaw. Rendering
  needs go in new modules on top of `Mushaf.read()`. See `docs/extraction.md`.
- **Check the data before calling something taḥrīr, khulf or an omission.** Put to Eisa only what
  the pages cannot answer, neutrally, with the page numbers.
- **Anything judged by eye is shown as an image**: the print beside the output.
- **Every check needs a broken input it catches.**
- Decisions are Eisa's (for Eisa and Yusuf). Record one in `docs/decisions.md`.

## Before finishing

- `python3 tools/test.py` (under a minute; `--changed` between edits).
- An engine or data change: `python3 -m checks.api --quick` between edits, the wider run in
  `docs/checks.md` before finishing.
- A `web/` change: `npm test` and `npm run typecheck` in `web/`.
- Update `STATUS.md` by replacing lines, not appending. Fix any doc your change made wrong.
- Leave commits to the orchestrating session unless told otherwise.
- **Commit messages**: a subject of at most 72 characters saying what changed ("Farsh of sūrahs 18-19"), a blank
  line, then the details (pages, counts, proofs) in the body. `git log --oneline` must stay readable.
