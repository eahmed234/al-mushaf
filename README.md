# Wujūh

Wujūh is a muṣḥaf (a copy of the Qurʾān, page by page) that you can read in any of the twenty riwāyāt (transmissions) of the ten
qurrāʾ (readers), by the way of al-Shāṭibiyyah and al-Durrah.
Pick a reader and the page changes to his reading. Where he has more than one way to read a rule, you choose which.

**[Open the muṣḥaf](https://wujuh.app/read/)** · [Its books and how it is checked](https://wujuh.app/about/)

The Android app is coming to Google Play. The repository is named al-mushaf; the app is Wujūh.

![Warsh's reading of page 3, with one word tapped and its ruling beside the page](.github/reader.png)

It is made by Eisa and Yusuf. Claude wrote its code, and read most of the rulings from the books' pages into its data; what is read
where the books differ is the maintainers' decision ([docs/decisions.md](docs/decisions.md)). The readings are taken from printed
books, each ruling with its page number, and the eight riwāyāt that the King Fahd Complex prints are compared with its texts word by
word.

## A mistake in a reading

Tap the word in the muṣḥaf and choose Report, or [open an issue](https://github.com/eahmed234/al-mushaf/issues/new/choose).

## Use the readings

The site publishes every page of every rāwī as JSON. [docs/packs.md](docs/packs.md) has the files and how to keep them up to date.

From Python, the engine gives the text of a passage word by word, with the rules behind each word. After the steps under
"Run it", start `.venv/bin/python` in the repository's root folder:

```python
from mushaf_model.api import Mushaf

m = Mushaf()
for w in m.read("warsh", "2:9"):
    print(w.slot, w.text, [(r.cat, r.chosen) for r in w.rules])
```

```text
2:9:4 ءَامَنُواْ [('badal', 'qasr')]
2:9:5 وَمَا []
2:9:6 يُخَٰدِعُونَ []
2:9:7 إِلَّآ [('munfasil', 'ishba')]
```

(Four of its ten lines.) `m.choices("warsh", "2:9")` lists the ways he has there, each with its book and page.
[docs/api.md](docs/api.md) has the rest.

## Run it

You need Python 3.12 or later, a stable [Rust](https://rustup.rs) toolchain, and Node 22.18 or later for the web app
(building the phone apps needs Node 24).

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[render]"
.venv/bin/python -I tools/fetch_sources.py    # the King Fahd Complex's texts and the fonts, checked by sha256
.venv/bin/python tools/build_spine.py         # the words of Ḥafṣ, which everything is keyed by
./mushaf read warsh 1:1-3                     # prints JSON; the first run builds the engine, a minute or two
./mushaf who 2:9:6                            # how each of the twenty reads a word
./mushaf explain warsh 2:9                    # why one of them does: rules, pages, verses, choices
```

[docs/render.md](docs/render.md) says how to build the pages and open the web app.

## What is where

| Folder | Holds |
| --- | --- |
| [`data/`](docs/data.md) | what each rāwī reads and which ways go together, every row with its page |
| [`engine/`](docs/usul-model.md) | the Rust program that turns the data into a reading |
| [`render/`, `web/`](docs/render.md) | the page layout and the web app |
| [`mobile/`](mobile/README.md) | the Android and iOS apps, built around the web app |
| [`checks/`, `tests/`](docs/checks.md) | the comparisons with the books and the printed texts |

To change something, start with [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

The code is under the [MIT licence](LICENSE). The data and the published readings are under [CC BY 4.0](data/LICENSE.md): use them
with credit. Fonts and other people's code keep their own terms, in [`web/licenses/`](web/licenses/) and
[`tools/sources.tsv`](tools/sources.tsv).

The name Wujūh and its logo are under neither licence. If you publish your own version, give it another name and logo. You may name
Wujūh to credit it.
