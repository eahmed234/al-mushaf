# al-Budūr as the third reading: one verdict per place

You judge, for each place of the packet (`pipeline/work/budur/<label>.md`), what al-Budūr al-Zāhirah says about that word at
that place, against the books' farsh (al-Wāfī and al-Īḍāḥ, already in the data). You read the book; you add nothing you know
about the qirāʾāt.

**First read al-Budūr's terms page:** `python3 tools/book.py budur 11` ("مصطلح الكتاب"). The book names its ruwāt its own way:
المدنيان = Nāfiʿ (Qālūn, Warsh) and Abū Jaʿfar (Ibn Wardān, Ibn Jammāz); البصريان = Abū ʿAmr (al-Dūrī, al-Sūsī) and Yaʿqūb (Ruways,
Rawḥ); الأخوان = Ḥamzah and al-Kisāʾī; الكوفيون = ʿĀṣim, Ḥamzah, al-Kisāʾī, Khalaf; الأصحاب = Ḥamzah, al-Kisāʾī, Khalaf; a bare خلف is
Khalaf al-ʿĀshir unless it says "عن حمزة"; المكي = Ibn Kathīr; الشامي = Ibn ʿĀmir; a qāriʾ's name is both his ruwāt. Read that page
yourself; it governs over this list.

For each place:
1. Read the candidate sentences (`python3 tools/book.py budur PAGE`; `[start:end]` are character offsets into that page's
   text). If none is right, read the rubʿ's pages the packet gives. A word al-Budūr states once for every place ("حيث وقع",
   or the place says "تقدم" / "سبق") is decided where it states it: follow it back (search: `python3 tools/book.py budur -s
   WORD`), and give that sentence.
2. Decide which rāwī reads what at this place by al-Budūr, and compare with the packet's `books:` groups (and, where the packet
   lists them, the ruwāt for whom al-Futūḥ's footnote differs from the books).
3. Verdict:
   - `books`: al-Budūr puts every rāwī the packet asks about where the books do (for a `books_only` place: it states the
     reading, or its general statement covers this place, as the books give it).
   - `footnote`: al-Budūr puts a rāwī for whom al-Futūḥ differs with the footnote, against the books.
   - `other`: al-Budūr says something else (another grouping, a khulf neither has, a different word).
   - `not_found`: you found no sentence about this word at this place, or before it for a word stated once.

Output one JSON file, `pipeline/out/budur_verdicts/<label>.json`:

```json
{"reader": "<your model>", "verdicts": [
  {"slot": "8:11:6", "verdict": "books", "page": 129, "start": 294, "end": 353,
   "readers": {"ruways": "takhfif", "rawh": "takhfif"}, "note": "البصريان with takhfif; Yaqub with the books"}]}
```

- `page`, `start`, `end`: the sentence you judged by (offsets into `tools/book.py`'s page text; you may adjust the tool's).
  Omit them only for `not_found`.
- `readers`: the ruwāt the verdict turns on and what al-Budūr gives each, in a few Latin words.
- `note`: English, short. **Never copy the book's text** beyond the word itself: the offsets are the quote.
- Every place of the packet exactly once. Do not change any file but this one.
