# Reader brief: the places the verse counts differ on, sūrah by sūrah

You read two books on ʿadd al-āy and write one JSON file of facts with page cites. You do not judge, guess,
or fill anything from memory: every value comes from a page you read in this session. Qurʾānic text is
never written from memory either: you take slots and words from the spine with the helper below.

## The books (local text, page n = PDF page n = Aljam3 page n)

    python3 tools/book.py faraid PAGE [PAGE2]      al-Qāḍī, «نفائس البيان شرح الفرائد الحسان» (main source)
    python3 tools/book.py bayan PAGE [PAGE2]       al-Dānī, «البيان في عد آي القرآن» (second witness)
    python3 tools/book.py SLUG -s REGEX            search a book (diacritics folded)
    python3 tools/book.py SLUG --pdf PAGE OUT.png  render a page when the OCR is doubtful (write OUT under your scratch folder)

**Terms. Read these pages first: faraid 25-27 and bayan 70 (and skim bayan 88-113).**
- Seven counts. Keys: `madani1` (المدني الأول), `madani2` (المدني الأخير / الآخر / الثاني), `makki`, `basri`,
  `dimashqi`, `himsi`, `kufi`.
- **al-Farāʾid (faraid 27):** «المدني» unqualified = both Madanīs; «الحجازي» = madani1 + madani2 + makki;
  «الشامي» = dimashqi + himsi; «العراقي» = basri + kufi. «فلان يعد موضع كذا» means the others do not count it;
  «فلان يسقط/يترك موضع كذا» means the others do. Each sūrah ends with a «تتمة/تتميم» giving how many places differ.
- **al-Bayān:** «الشامي» is the Dimashqī only (bayan 81); «المدنيان» both Madanīs; «الباقون» are the other
  counts of the six it covers. The Ḥimṣī is not in its sūrah sections: only its own lists (bayan 97-101). Each sūrah
  section gives the totals («وهي … آية في المدنيين …») and «اختلافها N آية» then each place, with a bracketed verse
  number like [٤٨] (the editor's, in the Kūfī numbering as far as you can tell: always confirm with the helper).
  Ignore «مما يشبه الفواصل وليس معدودا بإجماع» (agreed non-ends).

## The spine helper (Ḥafṣ's text, Kūfī numbering; slot = sūrah:āyah:word)

    python3 -m pipeline.counts ayah S:A [S:A2]   the verse(s) with each word's index
    python3 -m pipeline.counts find S REGEX      words of sūrah S matching REGEX (letters folded; `$` anchors the word end), «۝END» marks a Kūfī verse end
    python3 -m pipeline.counts check FILE        validate your file (run it before you finish; fix what it reports)

**Each place is one slot: the last word before the verse end in question.** If the Kūfī ends a verse there, it is
the last word of a spine verse; if the Kūfī does not, it is a word inside a spine verse (the word after which the
other counts end a verse). A fātiḥah counted by the Kūfī (الٓمٓ, طه, حمٓ …) is its own spine verse: slot S:1:1
(for حمٓ عٓسٓقٓ in al-Shūrā: 42:1:1 and 42:2:1).

## What to write

`pipeline/out/counts/<LABEL>.json` (LABEL given in your task):

```json
{"surahs": [
  {"surah": 2,
   "totals": {"madani1": 285, "madani2": 285, "makki": 285, "basri": 287, "dimashqi": 285, "kufi": 286},
   "totals_cite": "bayan 140",
   "faraid_n": 11, "faraid_n_cite": "faraid 31", "bayan_n": 11,
   "places": [
     {"slot": "2:1:1", "quote": "الم", "kufi_ayah": 1,
      "ends": {"madani1": false, "madani2": false, "makki": false, "basri": false, "dimashqi": false, "himsi": false, "kufi": true},
      "faraid": 28, "bayan": 140,
      "bayan_ends": null,
      "note": ""}
   ]}
]}
```

- `totals`: al-Bayān's totals per count for the sūrah, as numbers (a total given «في المدنيين» fills both Madanī
  keys). Read the number words carefully (e.g. «مئتا آية وثمانون وخمس» = 285; «وست في الكوفي» = 286).
  If the book gives a khulf in a total, put the first and say so in `note` of the sūrah (`"note"` key on the sūrah).
- `faraid_n` / `bayan_n`: the number of differing places each book states for the sūrah (null if it does not say).
- `places`: **every** place either book lists for the sūrah. `ends` (all seven keys, true / false / `"khulf"`) is
  what **al-Farāʾid** says (main source; Ḥimṣī from al-Farāʾid only). `"khulf"` only where the book itself reports a
  khulf within that count («بخلاف عنه», «على خلاف», «وقد قيل …»): explain in `note` with the words' gist and page.
- `bayan_ends`: null when al-Bayān agrees on the six counts it covers; otherwise its own `ends` for the six (omit
  `himsi`), and a `note` naming the difference. A place only one book lists: still write it; `bayan` or `faraid`
  null for the silent book, and say "only in faraid" / "only in bayan" in `note` (for a place only al-Bayān lists, fill
  `ends` from al-Bayān and set `himsi` to what al-Farāʾid implies, or the Dimashqī's value with a note if nothing).
- `quote`: the book's words for the place (a few words as printed, for audit; not used as text).
- `faraid` / `bayan`: the page number(s) where the statement is (int, or a list of ints if it spans pages).
- `kufi_ayah`: the spine verse holding the slot.

## Checks before you finish

1. `python3 -m pipeline.counts check pipeline/out/counts/<LABEL>.json` reports 0 problems. It checks: every slot is
   in the spine; Kūfī true ⇔ the slot ends a spine verse; each count's total = spine verses − Kūfī ends that count
   lacks + that count's ends the Kūfī lacks. **If a sūrah's arithmetic does not close, reread the pages: do not adjust
   a value to make it close.** If after rereading it still does not close, leave it and explain in the sūrah's `note`
   (with pages).
2. The number of places equals `faraid_n` / `bayan_n` where given, or the note says why not.
3. Do not edit any file outside `pipeline/out/counts/` and your scratch folder.

Your final message: the file path, places per sūrah, the check's result, and every disagreement or open note in a
few lines (keep it short: the file holds the detail).
