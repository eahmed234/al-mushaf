# STATUS

Where things are, what is open, what comes next. Overview: [README.md](README.md); every doc: [docs/README.md](docs/README.md).

## State

**Data and engine**

| What | State | Command |
|---|---|---|
| Uṣūl | the whole Qurʾān, all twenty ruwāt: `data/statements`, `data/relations`. A change is shown by the record (2,280 rows: every rāwī, every sūrah) | `./mushaf check`; `./mushaf record check` |
| Farsh | all 114 sūrahs: `data/farsh_books` (what the books say), `data/farsh_text` (the word as each group reads it) | `python3 -m checks.farsh_written` |
| Page ledger | every ruling read off al-Īḍāḥ 38-395 and al-Wāfī 40-382 (3,320), tested against the engine: 2,517 hold, 198 differ with a reason, 7 not built, 598 not testable | `python3 -m checks.ledger` (`--unbuilt`) |
| KFGQPC | the eight riwāyāt it prints, word by word: 618,810 of 619,400 agree, the 590 others explained (`data/kfgqpc_explained.yaml`), none open; six against v3.0, Qunbul and al-Dūrī, which have none, against the 2021-22 texts | `python3 -m checks.api --surah $(seq 1 114)`; `python3 -m checks.usul_debt` |
| Other checks | al-Sūsī's idghām kabīr against al-Budūr's lists: 227 tied, 3 missed, none merged that shouldn't be; verse counts 0 problems; no book's words in a tracked file but the two poems | `python3 -m checks.mudgham`; `python3 -m checks.counts`; `python3 -m checks.book_quotes` |
| Tests | engine 159; Python 1,322 in 59 modules, 3 of them expected failures; web 568; none fails, none is skipped here | `cargo test --release` in `engine/`; `python3 tools/test.py`; `npm test` in `web/` |

**Pages, site and apps**

| What | State |
|---|---|
| Reading packs | all twenty ruwāt in three page layouts, the Madinah print's 604 pages (1,520 bundles), a 13-line Indo-Pak print's 847 (2,120) and Darussalam's 16-line one's 548 (1,380); each proof reads 80,000 to 100,000 readings back, 0 wrong ([docs/packs.md](docs/packs.md)) |
| Page, script and pause signs | 15, 13 or 16 lines, Madinah or IndoPak script, the Madinah or the 13-line Indo-Pak print's pause signs, each a setting of the reader (View). The script writes the marks by rule and keeps the rasm; Ḥafṣ against an Indo-Pak text: 75,566 words the same, 70 others each with a reason, 1,794 with other letters ([docs/render.md](docs/render.md), "The IndoPak script"). The apps carry all three layouts |
| Site | al-mushaf.pages.dev, published by CI from `main` once its jobs pass ([docs/deploy.md](docs/deploy.md)); `build.json` on the site names the commit |
| Web app | the reader ([docs/render.md](docs/render.md)): page turn, rāwī picker, Go to (sūrah, āyah, words of the text, juzʾ and quarters, bookmarks), Compare with the words that differ boxed, word card (rulings, stops, share, report a mistake), options panel with saved sets, stops (one on a tap; or all the āyah ends, or every sign that allows one, by a setting) with a sign under the words a stop changes, by pages or scrolling, free text with letters of any size (pinch) beside the printed layouts, English or Arabic, night and black-and-white pages, offline. Touch tried in a headless browser and by the maintainer on a phone; no screen reader yet. The notice wording is the maintainer's, not started |
| Signs | madd, lām and rāʾ for all twenty ruwāt, always drawn; the sīn of a sakt, the full diamond (tas-hīl) and the empty one (ishmām, ikhtilās) in every page colour ([docs/decisions.md](docs/decisions.md), "Marks, not bars", "Signs that need no colour"). Not done: a word stopped on keeps its text's ordinary maddah |
| Shawāhid | each ruling shows its verse of al-Shāṭibiyyah or the Durrah: 2,600 farsh words and 183 uṣūl rules; a rule no verse gives keeps its pages. The card lists the ways to stop by ruling, the verse under the one chosen |
| Apps | Capacitor shells in `mobile/`, checked in the emulator and the simulator; on one Android phone installed, read and audited, the Back check run there, and free text and scrolling tried by touch ([mobile/README.md](mobile/README.md)) |

Between an edit and a push: `python3 tools/ship.py` (`--site` for a change to the engine, `render/` or `web/`). To correct
the farsh: `.venv/bin/python tools/editor.py`.

## Open

- **The rule on `main`** that requires the checks before a merge is not set (the maintainer's, [docs/deploy.md](docs/deploy.md)).
- **Not built**, 7 rulings: the muttaṣil of three ḥarakāt (idah 81, an editor's note); a sakt for Ḥamzah at the four
  sūrahs (wafi 47, set aside by 48); al-Sūsī's rawm in the meetings of bāʾ and mīm (wafi 66); al-Kisāʾī's stop on the
  yāʾ alone at 27:25 (wafi 334-335).
- **Not shown everywhere:** Warsh's stop on the ibdāl of أرأيت is in the engine, not on the card; al-Kisāʾī's two ways of
  hāʾ al-taʾnīth are chosen on the card, not in the link or the options panel; the record holds the default way between
  two sūrahs only (`tests/` and the pack proof hold the others).
- **Left by the ledger:** the bare pronoun places cited to wafi 202 and idah 192-193
  (unpinning them reorders about 210 places).
- **Open in the engine:** 55:56:5 and 55:74:2, both ways at each for al-Kisāʾī's two, never the same at both
  (decisions.md, "The open readings"): a farsh word cannot be tied to another yet. 10:81:8 lists its two ways twice, as
  the farsh and as `hamzatayn_wasl`; with the farsh's tashīl chosen the second does nothing. The build's stop sample
  leaves out pages 164 and 368: `next_word_rules` (`engine/src/stops/checks.rs`) reads the word with nothing after it. Stops inside an āyah are not in
  the record or the packs; the unplaced آذانهم، آذاننا، البارى، هداى are not read; the rasm branches of رأى and نأى are
  not taken (muradi 109, 213-220).
- **Against the prints, left:** Khalaf: stop-on-hamzah differences at 9 places (about 88 before the stops of
  2026-12-25). Yaʿqūb: the ishmām dot on قيل, 7:28, 67:16-17, 72:20 by eye. al-Kisāʾī: the ishmām the print draws (10
  places); the page boundary at 533, 583, 593. Two hamzahs with kasrah across words: Warsh's print adds a small yāʾ to the
  ibdāl. The boxed notes of a stop are not read one by one ([docs/checks.md](docs/checks.md)).
- **Ruled, not yet applied:** 39:56:4 for Abū Jaʿfar's two (2026-12-10; idah 353): the added yāʾ is still typed as a
  small high one, which the engine reads bare; it changes page 464, and its words are to be shown before it is applied. **Not ruled:** Shuʿbah's ishmām at 18:2, and 57:24:10
  (decisions.md, "Five places of 18-114 against the prints").
- **Data:** four case statements leave a rāwī to `default:` (an expected failure of the tests); 34 `tied:` rows have no
  cite (no page speaks of them); the idghām ṣaghīr entries 37:2, 51:1, 100:3; 20 statements with `unread` values
  ([docs/data.md](docs/data.md)); the six `wanted` notes left in `data/farsh_text`
  (10:16:8, 14:37:17, 18:2:6, 18:76:12, 18:96:1, 57:24:10) each name something the engine does not read yet.

## Needs a ruling

What the pages settled is in decisions.md. These are the maintainer's; each with its pages and what the engine does now.
1. **Ways al-Wāfī puts outside al-Shāṭibī's ṭarīq, not offered:** Qālūn's yāʾ at 40:15:16 and 40:32:6 (wafi 196, budur
   278-279), Qunbul's at 12:12:4 (wafi 197), al-Sūsī's rāʾ of raʾā (wafi 260), al-Dūrī ʿan al-Kisāʾī's imālah at 5:31
   (wafi 154), Ibn Kathīr's idghām at 2:284 (wafi 137, budur 60). The rule of 2026-12-22 keeps a rejected way, last; al-Sūsī's open yāʾ at 39:17, of which
   wafi 197 says the same, is offered so. Offer these last, or leave them off?
2. **Khallād's sakt** on al- and shayʾ: wafi 105-107 names the reading without it first, budur 24 with it; neither prefers. al-Mutawallī
   (dabba 162 n. 1) has the sakt from Abū al-Ḥasan and the ishmām of 1:6:2 from Abū al-Fatḥ, so the two are not joined. Engine: the
   sakt first, and the ishmām first at 1:6:2, which is that pair. Without the sakt first, 1,587 words move, and the naql comes first at
   his stop after the article.
3. **Ibn Dhakwān's ten words** of wafi 154-155 (2:259:45, 3:33:9, 3:35:4, 3:37:14, 24:33:46, 38:21:7, 55:27:6, 55:78:6, 62:5:9, 66:12:3):
   the page names the fatḥ first and prefers neither. His print puts the imālah first at 2:259, 3:37, 38:21 and 62:5 and the fatḥ at the
   other six (pp. 43, 54, 354, 454, 532, 534, 553, 561), as rawd 341, 366 and 486-487 divide them. Engine: imālah first at all ten.
4. **69:28-29 for Warsh:** the iẓhār goes with no naql at 69:19-20, which is preferred, and the idghām with the naql (wafi 109-110, budur
   326-327, ghayth-1 291; his print, p. 567). Engine: no naql and the idghām, the pair the pages exclude, by the ruling of 2026-12-12 (as
   KFGQPC prints) and two tests; no relation ties the two.
5. **7:161:18 for Abū ʿAmr's two:** two teeth in every muṣḥaf (al-Tabyīn 579-580; al-Muqniʿ 24 reports the same), as the ruling of
   2026-12-17 decides; a test holds the one tooth of 2026-12-05.
6. **Counts:** 73:15:11 for the Makkī is counted (faraid 69, bayan 257) and the default leaves it out (a test; no
   page moves). The twelve ruwāt KFGQPC does not print take the numbering `kufi`; the books name the Dimashqī for Ibn
   ʿĀmir, the Baṣrī for Yaʿqūb, the Madanī for Abū Jaʿfar.
7. **The IndoPak script:** the 710 pairs of words that the Indo-Pak muṣḥafs write with other letters
   (`node web/scripts/indopak_text.ts` lists them): keep the rāwī's rasm at all, or follow those muṣḥafs for Ḥafṣ? Abū
   Jaʿfar's ikhfāʾ at خ and غ does not show in it (render.md): a sign for it, or none?
8. **The farsh options' `reading` phrases** (2,077 distinct, about 9,200 words): keep them in this public repo, or take them out?
9. **The Indo-Pak pause signs:** where the 13-line print differs from the 15-line one the print is followed (37 places, `differs` in
   `data/layout/pause_indopak13.json`); at 15 of them it has no sign where the other has one, and a gap in the line at some: a sign
   lost in printing, or none meant? Its word waqfah (22 places, 2:196 the first) is shown for all twenty, its saktah for Ḥafṣ alone.
   The 16-line pages have these signs too: that print's own were not taken, and differ at some places (2:286, page 46). Take them for its pages?
   And whose lines should the 16-line pages have: Darussalam's, as now, or the Taj Company's, the common setting, which differs at 88 line
   ends on 48 pages (decisions.md, "The 16-line pages")?
10. **Stops the books differ on** (decisions.md, "Every other stop held to the pages"); the engine offers what al-Budūr counts, or the
   ruling before it. Offer these too? (a) madd of the madd letter with the naql, 67 words: eight ways in muradi 198-199, six in budur
   224, 281. (b) The ḥadhf of the hamzah of ruʾyā: muradi 185-186, not in budur 160, 187. (c) The rasm's yāʾ at 18:58:19: muradi
   195-196, not in budur 194. (d) 18:88:7, 20:76:10, 39:34:7, whose hamzah some muṣḥafs write on a wāw: twelve ways beside the five
   (budur 196, 205, 276). (e) Qaṣr at 28:27:8 and 41:29:6 (budur 240, 283-284) beside the two lengths ruled (wafi 81). (f) 3:14:24
   with taqlīl: a qaṣr that budur 59 counts and budur 22 does not give. (g) The rāʾ of 9:122:10 with al-Kisāʾī's imālah of the hāʾ:
   both ways, by analogy and with no text (budur 141). (h) No stop by choice on the first part of 37:130:3 for who reads one word
   (budur 270), nor at 42:1:1 (budur 285): the app stops where the reader taps. (i) Rawm on the yāʾ of 3:146:1 and its like, for
   who stops on it (wafi 181; idah 43; budur 297): the pages name the letter alone.
11. **By eye** (`build/`): 53:19:2 al-lāt with hāʾ for al-Kisāʾī (wafi 180), drawn like the divine Name but for the small alif;
   the page's setting of 2026-12-22 (text width, pitch, spaces); the
   gold sūrah header and the darker mark colours of 2026-12-23; 43:58:2's typing (wafi 358); a sūrah's last word
   read on into the next is read unjoined (20:135:11, 47:38:29).
12. **Sajdahs.** Whose count is marked is the reader's choice (View, "Sajdahs"; [docs/decisions.md](docs/decisions.md), "Whose
   sajdahs are marked"). Left: the look of the empty sign (Ṣād, Shāfiʿī and Ḥanbalī counts); and the default, "As each muṣḥaf", keeps
   Warsh's eleven (`HELD`, `render/marks.py`): the text he is read against, KFGQPC's v3.0, has 84:21 and 96:19 too; v2.1 had
   those and 53:62, the text of 2021 none in the Mufaṣṣal.
   Qālūn's eleven likewise: his v2.1 and v3.0 add 53:62 and no other, held too.
13. **52:37:7 for Ḥafṣ:** our page has the small sīn above the ṣād, his default being the sīn, which wafi 364 and budur 306 name first (the
   provisional rule of 2026-12-07) and no page prefers. ʿĀṣim's coloured print (p. 525) has the ṣād with the sīn below it and numbers the
   sīn Ḥafṣ's second. The printed Madinah muṣḥaf (p. 525) and KFGQPC's v3.0 have it below, which that print's own note
   (its PDF at aljam3.com/ar/16593/36785, p. 609) explains as the ṣād being the better known; its texts of 2021 and v2.2, from which the spine comes, have it above. Keep the sīn, or
   take the ṣād with the sīn below?
14. **How stop forms are named.** The scheme of 2026-12-12 (a name made of the form's parts; decisions.md) was never built; packs, saved
   choices and the record now hold the hand-written names, and some ways are left unnamed with a reason. Drop the scheme?
15. **Code that copies Python's output** (`engine/src/pyrandom.rs`, `pyjson.rs`, `difflib.rs`, `engine/tests/pycompat.rs`; 819 lines): made to
   match the engine before this one. Take out what nothing else needs, and retake the record once no reading is shown to move?
16. **The hamzah after that of istifhām, Ḥamzah's stop** (2:6:6 and its like): wafi 123 names both ways, in either order; budur 20 the tas-hīl first;
   the key of his print (p. 615) each rāwī his own, as the engine has where a fāʾ or a wāw comes first (7:97:1). The ruling of 2026-12-12 had
   the taḥqīq first for both; the engine has the tas-hīl first for both since 2026-12-22, a provisional entry that should not have
   passed over it.
17. **12:84:4 for al-Dūrī ʿan Abī ʿAmr:** wafi 149 has the taqlīl alone; ghayth-1 153, quoted in budur 167, calls the fatḥ the sounder.
   Engine: taqlīl, then fatḥ.
18. **Warsh's līn beside āl-āna** (10:51:7, 10:91:1): with qaṣr of its lām, is the ṭūl of a līn allowed? No page names the pair: dabba 202's
   general rule has tawassuṭ with a short badal; budur 147 and dabba 177-183 let that lām be short beside a long badal. Engine: allowed.
19. **The triangle under a word a stop changes** is not under al-Kisāʾī's hāʾ al-taʾnīth where he has one way, the imālah (1,731 of
   1,770 words of the Madinah pages), nor under an imālah read only at a stop (20:4:6): the sign counts named forms and choices
   (`waysOf`, `web/src/stopmarks.ts`). Mark them too?

### Provisional readings

Decided on the pages named and built, but not yet looked over by the maintainer: keep or change each. The name is its entry in
[docs/decisions.md](docs/decisions.md), which has the rest.

**They decide what is read by default**

1. "Provisional rulings made on precedents": the yāʾ at 22:47:14 for Ibn Kathīr (wafi 325, budur 216); the khafḍ at 51:46:1 for Abū ʿAmr
   (wafi 363, budur 304); Khalaf al-ʿĀshir as Ḥamzah where the Durrah does not name him: 19:60, 40:40, 20:80 (idah 40, 195, 235-236);
   Ḥafṣ's first wajh as the base text at 30:54.
2. "the order of a rāwī's wujūh": the first is the one the book prefers, else the one it names first; a rejected one last. Applied
   at some twenty named words (wafi 50-51, 70, 149, 187, 194-195, 219, 240, 262, 276, 295-297, 303, 342-343, 357).
3. "al-Kisāʾī against the print": fatḥ for Khalaf al-ʿĀshir at 6:80:8, 19:30:5, 27:36:8 (idah 139-142; wafi 144-145); no imālah of the five
   words with a lām before them (wafi 142-143).
4. "the al-Īḍāḥ ledger": 53:50 in waṣl for Abū Jaʿfar and Yaʿqūb (idah 117 fn 2); the yāʾ at 36:23 for Abū Jaʿfar by idah 183, over idah
   156 fn 2; his ikhfāʾ at خ and غ written across an āyah's end too (idah 137-138).
5. "the al-Wāfī ledger": the yāʾ at 18:70:5 for the three's six (budur 194); imālah at 36:13:7 for Isḥāq and Idrīs (idah 141);
   Warsh's badal by the rule at more words than are named (wafi 76, 83); ishbāʿ in the ibdāl at 2:31 (wafi 93).
6. "the farsh ledger": 45:35:12 with the yāʾ for the three's six (budur 294); Qālūn's ikhtilās first at 4:154:13 (wafi 250); Abū Jaʿfar's ibdāl
   first at 10:81:8 (wafi 87, budur 150; idah 278 names the tashīl first); the alifs of 33:10:16, 76:4:4, 76:15:8, 76:16:1 (wafi 344, 375-376; idah 336, 381-383).
7. "the rasm letters": the alif at 7:141:2 for Ibn ʿĀmir's two (al-Muqniʿ 108, 115); two teeth at 71:25:2 for Abū ʿAmr's two (al-Muqniʿ 24); the
   letters kept at 10:22:3, 21:4:1, 81:24:5, 3:184:11.
8. Single places, each an entry of its own: 46:17:6 for Hishām (wafi 361); 23:101:6 for Ruways (idah 63); 12:11:6 and 18:76:12 (wafi 294, 313; idah
   65-66); the ḍammah of the nūn before the ṭāʾ for Abū Jaʿfar at 2:173:13, 5:3:51, 6:145:30, 16:115:13 (idah 206 fn 3); no līn at 7:98:1
   for Warsh (wafi 82, 273); the shaddah of an agreed merge at 21:4:2, 21:112:2, 83:14:3, 4:81:8, 19:2:1 (wafi 134, 137; idah 131).
9. "The rāʾ and the lām": the defaults where there are two ways: tafkhīm in dhikran and its sisters, ḥayrān and firq; taghlīẓ after an
   alif, at a stop and with the fatḥ; at a stop tafkhīm on miṣr, tarqīq on al-qiṭr (wafi 161-173; idah 146-147).
10. "A sūrah's last word read on into the next": read unjoined; it shows on page 710 of the 13 lines (47:38:29; wafi 46-47, 52, 155).

**Stops, starts and options**

11. "hāʾ al-taʾnīth at a stop": al-Kisāʾī's first madhhab by default, the second a choice (wafi 158-160; budur 25-26).
12. "the stops of farsh words": the first way named is the default: the yāʾ at 50:41:3 (wafi 363), no alif at 76:4:4 (wafi 375; budur 332 names the alif first).
13. "the stop on the rasm": Yaʿqūb as his aṣl where the Durrah is silent (idah 41, 43; budur 48, 223, 290, 297); the hāʾ al-sakt on every word
   of its kind, not the pages' examples alone (idah 147 fn).
14. "stop forms of Ḥamzah and Hishām": three forms offered second (wafi 117, 123, 204-205; budur 34, 201, 327, 349), the wāw of 2:67:13 and
   112:4:4 among them, which wafi names first; no change for Hishām before the
   alif of a fatḥ tanwīn (budur 24).
15. "a verse end with tanwīn": taqlīl alone at the stop for Warsh and Abū ʿAmr at 20:10:18, 20:58:14, 20:59:8, 20:129:9, 75:36:5 (wafi 148-149,
   155-157; budur 203, 206, 209, 333).
16. "The end of a stopped word" (wafi 174-179; idah 145; budur 15, 19); "The stop on اللائي" (wafi 342-343; idah 113); "Single words" (wafi 61, 85, 118; budur 335).
17. "al-Sūsī's merged letter": the pure idghām first, ishmām, rawm and the lengths as options (wafi 65-67, 80; budur 31); "Ḥamzah's merged tāʾ": the full
   madd, no rawm (wafi 79, 350).
18. "Between two sūrahs": the ways and their order (wafi 45-50; idah 50-52; budur 13-15); the four sūrahs as the others (wafi 48; idah 51; budur 14).
19. "Starts": the original form first at 53:50:4 (wafi 107-109; idah 117; budur 308).
20. "The madd before a changed hamzah": madd first where it is eased, qaṣr first where it is dropped (wafi 92, 94-95; idah 112-113); "The ʿayn of
   19:1 and 42:2", with 28:27:8 and 41:29:6: the full madd, then the tawassuṭ (wafi 81; idah 85).
21. "The open readings", (a)-(g): 39:7:13 Hishām (wafi 70; budur 274), 8:43:8 Warsh (wafi 148-149), 10:71:20 Ruways (idah 277), the stop on
   اللائي (wafi 342-343), 6:39:9 and 42:24:8 Abū Jaʿfar (idah 103), Khalaf's taḥqīq at a stop (wafi 122-123), Ḥamzah's madd before his merged
   tāʾ (wafi 79); and the orders left as they are: 7:58:10 Ibn Wardān (idah 259-260), al-Sūsī after a sākin ṣaḥīḥ (ghayth-1 53-54, wafi 67).
22. "Where a reading starts again after a stop" (wafi 181-183; idah 155, 157); "Warsh's badal, further words" (budur 46, 77, 132, 159, 174, 239,
   247-248, 272; at 53:18 and 53:11 by the rule of wafi 75).

**Not readings:** which pause signs count as stops ("The page with its stops drawn"); how a book's words are found in a file, and the page
ledgers as a net ("Public repo", "the page ledgers as a net").

## Next steps

1. The open items above; the questions of "Needs a ruling" first.
2. **Engine:** `who` and `explain`; an export of a rāwī's whole reading.
3. **Rendering and apps:** the render against the printed muṣḥafs; imālah that holds only at a stop is not shown (wafi
   156); the five checks on a real device; the iPhone app, left for later (the maintainer, 2026-12-24; its
   simulator checks pass with all three layouts inside, 2026-12-26); the real app id, release build and signing; the app's status bar at night; the visual design.
4. **The kubrā version** comes after the maintainer's class on the taḥrīrāt.

## Keeping this file

Replace lines, don't append; under about 100 lines beside the provisional readings, which go as they are ruled on. A decision goes to [docs/decisions.md](docs/decisions.md), an open
question under "Needs a ruling" with its pages. What is settled is deleted here.
