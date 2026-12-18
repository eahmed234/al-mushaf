# Documentation

Start with the [README](../README.md), then [architecture.md](architecture.md).

## Current reference

| Doc | Read it when you want to |
| --- | --- |
| [architecture.md](architecture.md) | see how the folders fit together and what the web render depends on |
| [api.md](api.md) | call the engine: `Mushaf.read()`, choices, rules, refs, rāwī ids |
| [data.md](data.md) | read or edit a file under `data/`: the schema of each |
| [render.md](render.md) | build or change the page render: page view, reading packs, the web client |
| [packs.md](packs.md) | build an app on the reading packs: what to download, how to sync, the schema |
| [../mobile/README.md](../mobile/README.md) | build and run the app's Capacitor shell (Android and iOS) |
| [extraction.md](extraction.md) | add data from the books: the farsh import and its hand corrections, changing the uṣūl, the pipeline modules |
| [deploy.md](deploy.md) | know how the site is built and published (CI, not a laptop), and what the maintainer sets up once |
| [checks.md](checks.md) | run the tests and checks, and know which to run for which change |
| [usul-model.md](usul-model.md) | read the design of the engine (`mushaf_model/`): the layers, the strata of rules, statements and relation, the waqf of Ḥamzah, what a change costs, what is left |
| [decisions.md](decisions.md) | know the standing decisions, by topic |
| [glossary.md](glossary.md) | look up a term |
| [../STATUS.md](../STATUS.md) | know where the work stands today and what is next |

## History

Kept as written at the time. Numbers and plans in them are superseded by the documents above.

| Doc | About |
| --- | --- |
| [history-2026-12.md](history-2026-12.md) | the log of December 2026: the old STATUS.md of 2026-12-04, whole, then a dated entry per milestone |
| [audit-2026-12-17.md](audit-2026-12-17.md) | the whole-project audit of 2026-12-17: the nets per rāwī, a print-colour check, shipping, readers and the law, large changes with a verdict each |
| [history.md](history.md) | the logs of 2026-11-24 to 2026-11-28: the spike, milestones 0-4, sūrahs 1-6 |
| [history-usul-model.md](history-usul-model.md) | the build log of the engine rewrite (the uṣūl model), 2026-12-07 to 2026-12-10: spikes, strata, the facade, the switch |
| [01-landscape-and-postmortem.md](01-landscape-and-postmortem.md) | other projects in the field; why the earlier attempt (mushaflab) stalled |
| [02-spike-reading-model.md](02-spike-reading-model.md) | the data-model spike's plan and day-by-day results |
| [03-usul-sources.md](03-usul-sources.md) | the uṣūl books and the checking sources, as first surveyed |
| [04-scope-decisions.md](04-scope-decisions.md) | early scope decisions: waqf marks, marking without colour, ḥadhf and ziyādah |
| [05-data-layer-plan.md](05-data-layer-plan.md) | the first plan for the data layer (the farsh route changed on 2026-12-01) |
| [06-api-spike.md](06-api-spike.md) | the first cut of the API and what it found |
| [../spike/REPORT.md](../spike/REPORT.md) | the spike's report |

The numbered files stay where they are because code comments cite them by path.

## Keeping this readable

- `STATUS.md` is replaced, not appended to. A finished milestone gets a dated entry in the
  current history file; a decision goes in `decisions.md`.
- A reference doc describes how things are. If a change makes one wrong, fix the doc in the same
  commit.
- No book text here either: cite the page.
- Commit messages: a short subject (72 characters at most), then the details in the body.
