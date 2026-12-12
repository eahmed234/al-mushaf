# Glossary

Terms as this repo uses them. The qirāʾāt terms are given only as far as the code needs them; the
books are the reference for what they mean in the science itself.

## Qirāʾāt terms

| Term | Meaning here |
| --- | --- |
| qāriʾ / qurrāʾ | one of the ten readers |
| rāwī / ruwāt, riwāyah | a transmitter of a qāriʾ's reading / that transmission. The twenty ruwāt are the unit of the app; their ids are in [`mushaf_data/ruwat.py`](../mushaf_data/ruwat.py) |
| farsh | readings tied to particular words (a different word, vowel or letter at one place) |
| uṣūl | rule categories that apply wherever their conditions hold (madd, imālah, hamz, …). Their statements are in `data/statements/` |
| wajh / wujūh | one of the allowed ways to read a place |
| khulf | a rāwī has more than one wajh at a place or for a rule |
| ikhtilāf | disagreement between the ṭuruq of one rāwī; shown in the app as an option, the book's preferred wajh first |
| taḥrīr | which wujūh of different rules may be read together; stored as constraints |
| ṭarīq / ṭuruq | the chain a riwāyah comes through. The Shāṭibiyyah and the Durrah fix theirs ("ṣughrā"); a later "kubrā" version would add the Ṭayyibah's |
| waqf / waṣl | stopping on a word / joining it to the next |
| ruʾūs al-āy | verse ends; they differ between the counts (Kūfī, Madanī, Baṣrī, …), and some rules depend on them |
| rukūʿ | a section mark of the Indo-Pak prints, shown as an optional mark on the page |

## Project terms

| Term | Meaning |
| --- | --- |
| spine | the Ḥafṣ text word by word, built from KFGQPC's official text. Every other fact is keyed to it |
| slot | one word of the spine: `"surah:ayah:word"`, for example `2:9:6` |
| ref | a passage: `"2:1-5"`, `"1"`, `"2:255"`; see [api.md](api.md) |
| rule | one application of an uṣūl category (or a farsh feature) to a word in a reading, with the wajh chosen and its cite |
| choice | the wujūh picked for a reading: a dict of choice key → wajh |
| cite | a book slug and page, `"wafi 94"`. Slugs are in [`tools/books.tsv`](../tools/books.tsv) |
| the books | al-Wāfī and al-Īḍāḥ (the record for uṣūl and farsh), al-Budūr, al-Ḍabbāʿ and the others; see [extraction.md](extraction.md) |
| al-Futūḥ | *al-Futūḥ al-Bāhira*, a jamʿ book extracted in the sibling repo `../mushaf`. A test here, never a source |
| KFGQPC | the King Fahd Complex's published texts of eight riwāyāt. The Ḥafṣ one is the spine; all eight are a word-by-word test |
| explained / open | a difference from a test source is *explained* when a register entry accounts for it (a print convention, say), otherwise *open* |
| lower half / upper half | the data and engine (`data/`, `mushaf_model/`, `pipeline/`, `checks/`; `mushaf_data/` is the frozen old engine) / the rendering (`render/`, `web/`) |
| page view | the JSON `render.page` makes for one rāwī and one page: lines, words, marks. See [render.md](render.md) |
| reading pack | static tables from which the browser computes any choice's page view with no engine. See [render.md](render.md) |
| batch | one run of the farsh extraction over a few sūrahs. See [extraction.md](extraction.md) |
| uṣūl freeze, thaw | the files that decide an uṣūl reading may not change during a batch; a thaw is a reviewed exception. See [extraction.md](extraction.md) |
| guard | a check a batch runs to prove the frozen sūrahs' readings did not change |
| sheet | an HTML page that puts a print beside the output, for review by eye |
