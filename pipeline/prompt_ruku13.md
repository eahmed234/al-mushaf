# Reading the rukūʿ marks of a 13-line Indo-Pak muṣḥaf scan

You read scanned pages of a printed Qurʾān (13 lines a page, Indo-Pak script) and record what is printed, for a
list of PDF pages you are given. Report only what you see. Do not correct the print from what you know of the
Qurʾān; if something looks wrong or unusual, record it as printed and describe it under `odd`.

## Files, per PDF page N (NNN = N with three digits)

In `pipeline/work/ruku13/read/`:

- `pNNN_page.png`: the whole page. Red labels `L1`..`L13` added at the left edge (not part of the print) mark the
  13 line slots of the text block.
- `pNNN_m1.png`, `pNNN_m2.png`, ...: one per ink mark found in the outer margin, outside the ornamental frame. Each
  shows the margin mark enlarged (left) beside the text line it stands against (right). The red heading (not part
  of the print) names it `M1`, `M2`, ... and gives the line slot. There may be none. Open every one.

Open them with the Read tool. Do not open any other project file. To read a small numeral you may crop or enlarge an image into your own scratchpad directory (never into the project).

Digits may be printed in the Urdu forms (۴ ۵ ۶ ۷): read them as 4 5 6 7.

## What the page shows

- **Page header** (above the frame): the printed page number (centre, Arabic-Indic digits); the juzʾ's name and
  number on one side (e.g. `الٓمّٓ ۱`, `عمّ ۳۰`); the sūrah name(s) with their number(s) on the other.
- **Sūrah header band**: an ornamental band inside the text block where a sūrah starts, one line slot high, with
  three boxes: `اٰیاتها` followed by a number (how many āyāt the sūrah has), the sūrah's name in the middle with its
  number in parentheses before it and another number in parentheses after it, and `رکوعها` / `رکوعاتها` followed by a
  number (how many rukūʿāt). The basmalah under it takes the next slot.
- **Āyah ends**: a small circle with the āyah's number in it. Some ends carry a small mark above the circle.
- **A rukūʿ end**: a small `ع` above an āyah-end circle in the text, and in the outer margin against that line a
  larger `ع` with **three numbers**: one above the ع, one inside / under its bowl (written small, inside the
  letter), and one below the ع. Read the three as printed.
- **Other margin marks** (not rukūʿ): words such as `وقف لازم`, `وقف منزل`, `وقف النبی ﷺ`, `معانقة`, `احتیاط`
  (with an arrow), `منزل` + number, the juzʾ name (e.g. `الجزء الأول`), sajdah notes, quarter / half marks, notes
  ending with `۱۲`. Record them under `other_margin` with their text as best you can read it.
- **Footer**: `منزل` + number in the centre, a catchword (the next page's first word) in a corner, and the PDF's
  own Latin page number. Also note any publisher, printer, edition or calligrapher name printed anywhere.

## Output: one JSON file per page

Write `pipeline/out/ruku13/pNNN.json` (create the folder if needed) with exactly these keys:

```json
{
  "pdf_page": 10,
  "printed_page": 10,
  "header": {"juz_number": 1, "juz_name": "الٓمّٓ", "surahs": [{"number": 2, "name": "البقرة"}]},
  "bands": [
    {"line": 3, "surah_number": 106, "name": "قريش", "ayat": 4, "rukuat": 1, "other_number": 29,
     "conf": "high"}
  ],
  "ruku": [
    {"margin": "M1", "line": 4, "ayah": 46, "above": 5, "inside": 7, "below": 5,
     "text_sign": true,
     "conf": {"ayah": "high", "above": "high", "inside": "medium", "below": "high"},
     "note": ""}
  ],
  "other_margin": [{"margin": "M2", "line": 7, "text": "وقف لازم"}],
  "odd": [],
  "publisher_text": ""
}
```

- Numbers as integers (convert Arabic-Indic digits ۰۱۲۳۴۵۶۷۸۹ / ٠١٢٣٤٥٦٧٨٩). Use `null` for a number you cannot
  read at all, with `conf` "low" and a `note`.
- `line`: the L-slot (1..13) of the line that carries the mark (for a band, its slot).
- `ruku`: one entry per margin `ع` with numbers, top of the page first. `ayah` is the number printed in the āyah-end
  circle that carries the small `ع` in the text on that line. If that line has no such small `ع`, set
  `text_sign` false, give the number of the circle you think the margin mark belongs to (or null) and explain in
  `note`. If the small `ع` sits on an end mark without a number, set `ayah` null and describe it in `note`.
- A small `ع` over an āyah end in the text with **no** margin `ع` against that line: add a `ruku` entry with
  `"margin": null`, the three margin numbers null, `text_sign` true, and say so in `odd`.
- A margin item that is part `ع` with numbers and part words (one image showing both): record the `ع` under `ruku`
  and the words under `other_margin`, both with that `M` id.
- `conf`: "high" (clearly printed and clearly read), "medium" (readable but small or a digit could be another),
  "low" (guess).
- `odd`: short English sentences for anything unusual (a number that does not fit its neighbours as printed, a
  missing mark, damaged print). Do not fix anything.
- `printed_page`: the number printed in the header (integer), or null if none.

Check each file is valid JSON after writing it. When all your pages are written, reply with one line per page:
`NNN: <number of rukūʿ entries>, <number of bands>, <anything odd in a few words>`.
