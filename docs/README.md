# Documentation

Start with the [README](../README.md), then [architecture.md](architecture.md).

| Doc | Read it when you want to |
| --- | --- |
| [architecture.md](architecture.md) | see how the folders fit together and what the web render depends on |
| [api.md](api.md) | call the engine: `Mushaf.read()`, choices, rules, refs, rāwī ids; `./mushaf who`, `explain`, `export` |
| [data.md](data.md) | read or edit a file under `data/`: the schema of each |
| [sources.md](sources.md) | know which book governs what, and get the books and KFGQPC's files |
| [../DESIGN.md](../DESIGN.md) | change how the site or the app looks: the rules, the colours and type, the components |
| [design.md](design.md) | know what each surface of the site and the app holds, and the name and mark |
| [render.md](render.md) | build or change the page render: page view, reading packs, the web client |
| [packs.md](packs.md) | write a client of the published readings: the files, how to sync, the schema |
| [../mobile/README.md](../mobile/README.md) | build and run the app's Capacitor shell (Android and iOS) |
| [deploy.md](deploy.md) | know how the site is built and published (CI, not a laptop), and what the maintainer sets up once |
| [checks.md](checks.md) | run the tests and checks, and know which to run for which change |
| [usul-model.md](usul-model.md) | read the design of the engine (`engine/`): the layers, the strata of rules, statements and relation, the waqf of Ḥamzah, what a change costs, what is left |
| [decisions.md](decisions.md) | know the standing decisions, by topic |
| [glossary.md](glossary.md) | look up a term |
| [../STATUS.md](../STATUS.md) | know where the work stands today and what is next |

## Keeping this readable

- `STATUS.md` is replaced, not appended to. A decision goes in `decisions.md`.
- A reference doc describes how things are. If a change makes one wrong, fix the doc in the same
  commit.
- No book text here either: cite the page.
- Commit messages: a short subject (72 characters at most), then the details in the body.
