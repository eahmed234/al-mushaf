# The sources

Which book or file is read for what, and how to get them. A fact in the data cites a slug and a page (`wafi 74`). The data
files are in [data.md](data.md), the checks in [checks.md](checks.md).

## What each is for

| Source | Slug | Role |
| --- | --- | --- |
| al-Wāfī (al-Qāḍī), on the Shāṭibiyyah | `wafi` | **record** for the uṣūl of the seven and, with al-Īḍāḥ, for the farsh |
| al-Īḍāḥ (al-Qāḍī), on the Durrah | `idah` | **record** for the uṣūl and farsh of the three |
| al-Budūr al-Zāhirah (al-Qāḍī) | `budur` | a targeted third reading (since 2026-12-02): looked up where the farsh is in question, not extracted in full. No reading changes on it alone. Its per-rubʿ lists are tied to the spine by `checks/budur_lists.py` |
| al-Ḍabbāʿ, Sharḥ Itḥāf al-Bariyyah | `dabba` | taḥrīr of the Shāṭibiyyah (cited in `data/relations/`) |
| Ghayth al-Nafʿ (al-Ṣafāqusī) | `ghayth-1` | cited for single points; not extracted |
| al-Ḍabbāʿ, Mukhtaṣar Bulūgh al-Umniyyah, printed after the Ghayth in its volume (ghayth-2 pp. 1-3) | `ghayth-2` | the same work as `dabba`, in another printing; cited for single points |
| al-Shāṭibiyyah, the Durrah (ed. al-Zuʿbī) | `shatibiyyah`, `durrah` | the text of the two poems (`data/matn/`) and the verse of each ruling (`data/shawahid/`); never a source of a reading |
| al-Buḥūr al-Zākhirah | `buhur` | the verses behind al-Budūr; not used |
| al-Rawḍ al-Naḍīr (al-Mutawallī) | `rawd` | taḥrīr of the kubrā ([usul-model.md](usul-model.md)) |
| Aḥsan al-Bayān (Tawfīq Ibrāhīm Ḍamrah), Itḥāf al-Nufūs al-Ṭayyibah (ʿAlī Mubārak al-ʿĀzimī) | `ahsan`, `ithaf` | what each way of the Ṭayyibah gives Ḥafṣ (`data/relations/sources.yaml`), after al-Rawḍ; read on Aljam3 |
| Sharḥ of the chapter on Ḥamzah's and Hishām's stop on hamzah | `muradi` | cited for that stop |
| Nafāʾis al-Bayān (al-Qāḍī) | `faraid` | **record** for verse counts (`data/counts.yaml`) |
| al-Bayān (al-Dānī) | `bayan` | second witness for verse counts |
| Murshid al-Khillān | `murshid` | third check for verse counts |
| KFGQPC's eight riwāyāt | `sources/kfgqpc/` | **check only**, word by word; its Ḥafṣ text is the source of the spine |
| The printed muṣḥafs of the ten readers, twelve books: one for each qāriʾ, but two for Nāfiʿ (Qālūn, Warsh) and two for al-Kisāʾī. Each is the Madinah print's page with the letters that differ from Ḥafṣ coloured | `books/*-ED-6.pdf` ([`tools/print_books.json`](../tools/print_books.json)) | evidence for the rasm and for how a word is drawn, cited as a reader's print and its page ("Abū Jaʿfar's print p. 307"); what a render is held beside by eye ([checks.md §6](checks.md#6-the-by-eye-check-for-rendering-print-sheets)). No command fetches them |
| 13-line Indo-Pak scan | `sources/indopak13/` | record for rukūʿ marks, the 13-line pages and the Indo-Pak pause signs |
| Darussalam's 16-line Indo-Pak muṣḥaf (page images) | not kept here | record for the 16-line pages |
| Qudratullah's 15-line Indo-Pak muṣḥaf, by DigitalKhatt's per-line text | `sources/digitalkhatt/` | record for the 15-line Indo-Pak pages; a scan of the print is compared with it |
| QUL's layout of the Taj Company's 16 lines | not kept here | the first draft of the 16-line pages; where it differs from the images they are followed |

## Which governs whom

- **The seven:** al-Wāfī. Whether a difference is of the uṣūl or of the farsh comes from its uṣūl sections, not from
  al-Budūr's places. It wins a disagreement between the books unless ruled otherwise.
- **The three** (Abū Jaʿfar, Yaʿqūb, Khalaf al-ʿĀshir): the Durrah with al-Īḍāḥ is final (ruled 2026-12-17). A `wafi`
  cite does not stand against `idah` for their six ruwāt.
- The rulings, with their dates and pages, are in [decisions.md, "Sources and their roles"](decisions.md#sources-and-their-roles).

Each book names the ruwāt its own way: read its terms page before reading it (wafi 23, idah 40-43, budur 11,
faraid 25-27).

## Two rules

- **Every fact cites a page**, read from the page. Never write Qurʾānic text or a qirāʾāt fact from memory.
- **The repository is public: no book text is committed**, only the page. The exceptions are the two poems, in
  `data/matn/`, and the few words in which a book names a farsh reading, kept with the page in the farsh files
  ([decisions.md](decisions.md#process-rules), "No book text in the public repo"). `python3 -m checks.book_quotes` looks
  for quotes ([checks.md](checks.md#2-the-checks)).

## Getting the books

`tools/books.tsv` lists each book and where its copy comes from. The copies go to `books/`, which git does not track.

```bash
python3 -I tools/fetch_books.py               # every book; or name slugs
python3 tools/book.py wafi 74                 # the text of page 74; `wafi 74 76` for a range
python3 tools/book.py budur -s 'REGEX'        # search, ignoring vowel marks
.venv/bin/python tools/book.py wafi --pdf 74 page.png   # the page as an image (needs the render extras)
```

Page `n` of the text is page `n` of the PDF. Read the image where the text is in doubt.

## The KFGQPC files

`tools/sources.tsv` lists them, with a checksum each (and DigitalKhatt's: the files for the layout, the two fonts and the
Indo-Pak text that the script is tested on and the second set of pause signs was taken from).

```bash
python3 -I tools/fetch_sources.py      # into sources/; --from DIR copies them from a local folder
python3 tools/build_spine.py           # sources/spine/hafs.jsonl, the Ḥafṣ words everything is keyed by
```

Six are KFGQPC's v3.0, from its own site; Qunbul's and al-Dūrī's, which have none, are the 2021-22 texts of a mirror
(`docs/decisions.md`, "Six riwāyāt are read against KFGQPC's v3.0"). Ḥafṣ's of 2021 is fetched too, for its pages, lines, sūrah names
and plain text. `mushaf_core/kfgqpc.py` reads the mirror's JSON, a 2.x package and a v3.0 one, which is a Word file in new letters.
No copy of v3.0 is kept elsewhere that we know of (none at archive.org, 2026-12-26), and the site refuses a computer that asks it for
many files at once (403). If KFGQPC puts another file at an address the checksum fails, and the new file is compared before its
checksum is taken.

KFGQPC's own page is <https://qurancomplex.gov.sa/fonts>; a package is at `https://qurancomplex.gov.sa/files/fonts/NAME.zip`. On
2026-12-26 it had v3.0 of Ḥafṣ, Shuʿbah, Warsh, Qālūn, al-Bazzī and al-Sūsī, v2.0 of al-Dūrī, the 2.x of the others, and nothing
for Qunbul. Each v3.0 is a font and a Word file, with no page or line numbers. What comparing them showed: `docs/decisions.md`, the same entry.

The 13-line scan is not fetched: it is put by hand in `sources/indopak13/`.

Nor are the twelve printed muṣḥafs of the ten readers, which are put by hand in `books/` under the names
[`tools/print_books.json`](../tools/print_books.json) lists. Each file says what it is in its own details (`pdfinfo`): its
riwāyah in the title, and the series, السلسلة الفراتية لمصاحف القراءات القرآنية, in its sixth edition (the names end in
`-ED-6`); the same details say that the work is a waqf, for anyone to pass on. Where a copy is to be had is not written here.

Nor are the two sources of the 16-line pages, whose addresses and commits are the `source` of `data/layout/indopak16.json`. The
line data is QUL's (Quranic Universal Library, Tarteel), under CC BY 4.0: credit it wherever the 16 lines are credited, and say
they were changed. The repository with Darussalam's images names no licence. Nothing of the build needs either; to compare a page
with the print, take its image from there (file n is page n + 1). A scan of the Taj Company's print, which the file was also
compared with: `AlQuranAlKareem16LinesTajCompany` at archive.org (page n is page n + 1 of the PDF).

Two scans of Qudratullah's 15 lines are at archive.org: `AlQuran15LinesQudratullah`, in black and white, with the publisher's name on
page 611 (page n is image n - 1), on which the widths were measured, and the file in `QuranCollection_201602` whose name ends in "Qudrat
Ullah Company", with tajwīd colours (page n is image n + 7). The site's own reader shows both without a download. `quran-indo-pak-15-lines` there is not that print but the Islamic Academy's, whose lines differ.
