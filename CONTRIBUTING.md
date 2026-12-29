# Contributing

## A reading that looks wrong

[Open an issue](https://github.com/eahmed234/al-mushaf/issues/new/choose) with the reader, the place and, if you have one, a book and
page. You do not need to know the code. Eisa and Yusuf decide on readings, and each decision is kept with its pages in
[docs/decisions.md](docs/decisions.md).

## Rules for the data

- Every fact cites a book and page, and is read from that page. Nothing is written from memory.
- No text of the books goes in the repository, only page numbers. The exceptions are the two poems, in `data/matn/`, and the
  few words in which a book names a reading, kept with the page in the farsh files ([docs/decisions.md](docs/decisions.md)).
- al-Wāfī decides for the seven readers, al-Īḍāḥ for the three. The King Fahd Complex's texts are what the result is checked against,
  not where it comes from. [docs/sources.md](docs/sources.md) lists every book and what it is used for.

## Set up

Follow "Run it" in the [README](README.md). To read the pages that the data cites, fetch the books too (they go in `books/`, which
git ignores; about 100 MB):

```bash
.venv/bin/python -I tools/fetch_books.py
.venv/bin/python tools/book.py wafi 74
```

## Correct a word

```bash
.venv/bin/python tools/editor.py     # opens http://127.0.0.1:8765
```

Pick a place. The editor shows the word in its āyah, what al-Wāfī and al-Īḍāḥ say of it, how each group of readers reads it, and the
page of the book. It checks a correction as you type and saves it to `data/farsh_books/` and `data/farsh_text/`.

The general rules, in `data/statements/` and `data/relations/`, are edited by hand
([how](docs/data.md#how-to-add-a-wajh-by-hand)).

## Check a change

```bash
.venv/bin/python tools/check.py      # the files you changed, and what moved in every reader's reading
.venv/bin/python tools/ship.py       # everything, before a push; add --site for engine/, render/ or web/
```

A change that moves a reading lists the words that moved. Put that list in the pull request.
[docs/checks.md](docs/checks.md) says what each check does.

## Find your way

[docs/](docs/README.md) has a page for each part of the code, and [docs/glossary.md](docs/glossary.md) has the terms.
[STATUS.md](STATUS.md) is our working list of what is open.
