# STATUS

Where things are, what is open, what comes next. Overview: [README.md](README.md); every doc: [docs/README.md](docs/README.md).

## State

**Data and engine**

| What | State | Command |
|---|---|---|
| Uṣūl | the whole Qurʾān, all twenty ruwāt: `data/statements`, `data/relations`. A change is shown by the record (2,280 rows: every rāwī, every sūrah) | `./mushaf check`; `./mushaf record check` |
| Farsh | all 114 sūrahs: `data/farsh_books` (what the books say), `data/farsh_text` (the word as each group reads it) | `python3 -m checks.farsh_written` |
| Page ledger | every ruling read off al-Īḍāḥ 38-395 and al-Wāfī 40-382 (3,320), tested against the engine: 2,525 hold, 189 differ with a reason, 7 not built, 599 not testable | `python3 -m checks.ledger` (`--unbuilt`) |
| KFGQPC | the eight riwāyāt it prints, word by word: 618,810 of 619,400 agree, the 590 others explained (`data/kfgqpc_explained.yaml`), none open; six against v3.0, Qunbul and al-Dūrī, which have none, against the 2021-22 texts | `python3 -m checks.api --surah $(seq 1 114)`; `python3 -m checks.usul_debt` |
| Other checks | al-Sūsī's idghām kabīr against al-Budūr's lists: 227 tied, 3 missed, none merged that shouldn't be; verse counts 0 problems; no book's words in a tracked file but the two poems | `python3 -m checks.mudgham`; `python3 -m checks.counts`; `python3 -m checks.book_quotes` |
| Tests | engine 162; Python 1,348 in 59 modules, 3 of them expected failures; web 636; none fails, none is skipped here | `cargo test --release` in `engine/`; `python3 tools/test.py`; `npm test` in `web/` |

**Pages, site and apps**

| What | State |
|---|---|
| Reading packs | all twenty ruwāt in three page layouts, the Madinah print's 604 pages (1,520 bundles), a 13-line Indo-Pak print's 847 (2,120) and Darussalam's 16-line one's 548 (1,380); each proof reads 80,000 to 100,000 readings back, 0 wrong ([docs/packs.md](docs/packs.md)) |
| Page, script and pause signs | 15, 13 or 16 lines, Madinah or IndoPak script, the Madinah or the 13-line Indo-Pak print's pause signs, each a setting of the reader (View). The script writes the marks by rule and keeps the rasm; Ḥafṣ against an Indo-Pak text: 75,566 words the same, 70 others each with a reason, 1,794 with other letters ([docs/render.md](docs/render.md), "The IndoPak script"). The apps carry all three layouts |
| Site | al-mushaf.pages.dev: the landing page at `/`, the app at `/read/`, old links sent on ([docs/deploy.md](docs/deploy.md), "The two pages"); published by CI from `main` once its jobs pass ([docs/deploy.md](docs/deploy.md)); `build.json` on the site names the commit |
| Web app | named Wujūh since 2026-12-27, drawn by [docs/design.md](docs/design.md); the reader's shell in [docs/render.md](docs/render.md): page turn; one margin with every control (a foot line that opens under the page on a phone, a column on a computer): the readers by their letters, the choices of the page or of the rāwī with saved sets, Go to (sūrah, āyah, words of the text, juzʾ and quarters, bookmarks), the page's settings; a tap on any word opens its card (rulings, stops, share, report a mistake); Compare with the words that differ boxed and listed; stops (one on a tap; or all the āyah ends, or every sign that allows one, by a setting) with a sign under the words a stop changes; by pages or scrolling, free text with letters of any size (pinch) beside the printed layouts, English or Arabic, night and black-and-white pages, offline; an introduction at the first opening. The new controls were tried in a headless browser only: no phone, no screen reader yet. The notice wording is the maintainer's, not started |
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
- **Not ruled:** Shuʿbah's ishmām at 18:2, and 57:24:10
  (decisions.md, "Five places of 18-114 against the prints").
- **Data:** four case statements leave a rāwī to `default:` (an expected failure of the tests); 34 `tied:` rows have no
  cite (no page speaks of them); the idghām ṣaghīr entries 37:2, 51:1, 100:3; 20 statements with `unread` values
  ([docs/data.md](docs/data.md)); the six `wanted` notes left in `data/farsh_text`
  (10:16:8, 14:37:17, 18:2:6, 18:76:12, 18:96:1, 57:24:10) each name something the engine does not read yet.

## Needs a ruling

What the pages settled is in decisions.md. These are the maintainer's; each with its pages and what the engine does now.
1. **By eye** (`build/`), left for the design pass: the page's setting of 2026-12-22 (text width, pitch, spaces); the
   gold sūrah header and the darker mark colours of 2026-12-23; a sūrah's last word
   read on into the next is read unjoined (20:135:11, 47:38:29); in the IndoPak script the small mīm of iqlāb stands left of the nūn at a
   line's end, where the print has it over the nūn (2:64:3, page 10 of the 16 lines).
2. **Code that copies Python's output** (`engine/src/pyrandom.rs`, `pyjson.rs`, `difflib.rs`, `engine/tests/pycompat.rs`; 819 lines): made to
   match the engine before this one. Take out what nothing else needs, and retake the record once no reading is shown to move?
3. **Four places where a page refuses what is offered** (put to the maintainer 2026-12-27, left for later; nothing changed). Second ways: (a) Ibn
   Dhakwān's idghām at 22:36:16: iẓhār alone in wafi 132, budur 215, ghayth-1 192, ghayth-2 28, dabba 232, and his print has no second way (p. 336).
   (b) Warsh's stop with ibdāl on أرأيت: tas-hīl alone at a stop in budur 194, 227, 345, ghayth-2 20, dabba 207; wafi 85 reports that bar and
   al-Dānī's leave. Combinations, where a tie would move the default: (c) Qālūn's التوراة with a munfaṣil and the mīm of the plural in one āyah (3:93,
   5:46, 5:66, 5:68, 5:110, 7:157, 48:29, 61:6): five of the eight in budur 63, 68, 93-95 and ghayth-2 41, which bar the default (fatḥ, qaṣr, sukūn);
   ghayth-1 70 lists all eight, and KFGQPC prints the default at 3:93. Tied, the taqlīl is the default there. (d) Warsh at 2:233: budur 50 bars
   the taghlīẓ of the lām with the qaṣr of the badal, the default; wafi 172 has both ways of the lām and does not name the badal. Tied, the tarqīq
   is the default. The search went by the words of refusal (wafi, budur, idah): one worded otherwise can be missed.
4. **The three lengths at a stop on a wāw before a silent alif:** taken off the plural wāw by the maintainer (قالوا 2:14:5 and its like, every rāwī;
   2026-12-27), not yet applied: the engine still looks at the silent alif as the last letter. Open, with the same fault: a verb's own wāw
   (يرجوا 18:110:14, about 40 places) and الربوا (2:275:3 and six more), where the last letter read is a madd letter too (wafi 79-80).

### Provisional readings

Decided on the pages named and built; the maintainer kept the others on 2026-12-26. Five wait for
an answer. The name is its entry in [docs/decisions.md](docs/decisions.md), which has the rest.

1. "the rasm letters": the alif at 7:141:2 for Ibn ʿĀmir's two (al-Muqniʿ 108, 115); two teeth at 71:25:2 for Abū ʿAmr's two (al-Muqniʿ 24); the
   letters kept at 10:22:3, 21:4:1, 81:24:5, 3:184:11. Read again on 2026-12-26, and every page found bears them out; left is to say yes to the exception
   it makes: where a reading cannot stand on its own city's letters (10:22, 21:4), those of another ʿUthmānic muṣḥaf are taken.
2. "A sūrah's last word read on into the next": read unjoined; it shows on page 710 of the 13 lines (47:38:29; wafi 46-47, 52, 155).
3. "the stops of farsh words": the first way named is the default: the yāʾ at 50:41:3 (wafi 363), no alif at 76:4:4 (wafi 375; budur 332 names the alif first).
4. "stop forms of Ḥamzah and Hishām": three forms offered second (wafi 117, 123, 204-205; budur 34, 201, 327, 349), the wāw of 2:67:13 and
   112:4:4 among them, which wafi names first; no change for Hishām before the
   alif of a fatḥ tanwīn (budur 24).
5. "The open readings", (b)-(g): 8:43:8 Warsh (wafi 148-149), the stop on
   اللائي (wafi 342-343), 6:39:9 and 42:24:8 Abū Jaʿfar (idah 103), Khalaf's taḥqīq at a stop (wafi 122-123), Ḥamzah's madd before his merged
   tāʾ (wafi 79); and the orders left as they are: 7:58:10 Ibn Wardān (idah 259-260), al-Sūsī after a sākin ṣaḥīḥ (ghayth-1 53-54, wafi 67).

**Not readings:** which pause signs count as stops ("The page with its stops drawn"); how a book's words are found in a file, and the page
ledgers as a net ("Public repo", "the page ledgers as a net").

## Next steps

1. The open items above; the questions of "Needs a ruling" first.
2. **Engine:** `who` and `explain`; an export of a rāwī's whole reading.
3. **Rendering and apps:** the render against the printed muṣḥafs; imālah that holds only at a stop is not shown (wafi
   156); the five checks on a real device; the iPhone app, left for later (the maintainer, 2026-12-24; its
   simulator checks pass with all three layouts inside, 2026-12-26); the real app id, release build and signing; the app's status bar at night. For the landing page: links to the stores, a guide, an Arabic version; a search for the name Wujūh among trademarks.
4. **The kubrā version** comes after the maintainer's class on the taḥrīrāt.

## Keeping this file

Replace lines, don't append; under about 100 lines beside the provisional readings, which go as they are ruled on. A decision goes to [docs/decisions.md](docs/decisions.md), an open
question under "Needs a ruling" with its pages. What is settled is deleted here.
