# STATUS

Where things are, what is open, what comes next. Overview: [README.md](README.md); every doc: [docs/README.md](docs/README.md).

## State

Licences since 2026-12-27: the code MIT, the data and the published readings CC BY 4.0 ([data/LICENSE.md](data/LICENSE.md)).

**Data and engine**

| What | State | Command |
|---|---|---|
| Uṣūl | the whole Qurʾān, all twenty ruwāt: `data/statements`, `data/relations`. A change is shown by the record (2,280 rows: every rāwī, every sūrah) | `./mushaf check`; `./mushaf record check` |
| Farsh | all 114 sūrahs: `data/farsh_books` (what the books say), `data/farsh_text` (the word as each group reads it) | `python3 -m checks.farsh_written` |
| Page ledger | every ruling read off al-Īḍāḥ 38-395 and al-Wāfī 40-382 (3,320), tested against the engine: 2,526 hold, 188 differ with a reason, 7 not built, 599 not testable | `python3 -m checks.ledger` (`--unbuilt`) |
| KFGQPC | the eight riwāyāt it prints, word by word: 618,810 of 619,400 agree, the 590 others explained (`data/kfgqpc_explained.yaml`), none open; six against v3.0, Qunbul and al-Dūrī, which have none, against the 2021-22 texts | `python3 -m checks.api --surah $(seq 1 114)`; `python3 -m checks.usul_debt` |
| Other checks | al-Sūsī's idghām kabīr against al-Budūr's lists: 227 tied, 3 missed, none merged that shouldn't be; verse counts 0 problems; no book's words in a tracked file but the two poems | `python3 -m checks.mudgham`; `python3 -m checks.counts`; `python3 -m checks.book_quotes` |
| Tests | engine 184; Python 1,371 in 60 modules, 3 of them expected failures; web 702; none fails, none is skipped here | `cargo test --release` in `engine/`; `python3 tools/test.py`; `npm test` in `web/` |

**Pages, site and apps**

| What | State |
|---|---|
| Reading packs | all twenty ruwāt in three page layouts, the Madinah print's 604 pages (1,520 bundles), a 13-line Indo-Pak print's 847 (2,120) and Darussalam's 16-line one's 548 (1,380); each proof reads 80,000 to 100,000 readings back, 0 wrong. Published as one tree, `data/v6/`: the text once for all the ruwāt and layouts, 279 files, 47 MB; every page put together again from it is the build's ([docs/packs.md](docs/packs.md)) |
| Page, script and pause signs | 15, 13 or 16 lines, Madinah or IndoPak script, the Madinah or the 13-line Indo-Pak print's pause signs, each a setting of the reader (Settings). The script writes the marks by rule and keeps the rasm; Ḥafṣ against an Indo-Pak text: 75,566 words the same, 70 others each with a reason, 1,794 with other letters ([docs/render.md](docs/render.md), "The IndoPak script"). The apps carry all three layouts |
| Site | al-mushaf.pages.dev: the landing page at `/`, the app at `/read/`, about it at `/about/`, those two in Arabic under `/ar/`, old links sent on, and unlisted at `/decisions/` where the books differ and what is read (`data/reconciled.yaml`, 86 entries) ([docs/deploy.md](docs/deploy.md), "The pages"); published by CI from `main` once its jobs pass ([docs/deploy.md](docs/deploy.md)); `build.json` on the site names the commit. 378 files, 58 MB, and 221 files, 9 MB of the reading beside the twenty (Cloudflare takes 20,000 files a site) |
| Web app | named Wujūh since 2026-12-27, drawn by [docs/design.md](docs/design.md); the reader's shell in [docs/render.md](docs/render.md): page turn; one margin with every control (a foot line that opens under the page on a phone, a column on a computer): the readers by their letters, the choices of the page or of the rāwī with saved sets, Go to (sūrah, āyah by the rāwī's number and by Ḥafṣ's, words of the text, juzʾ and quarters, bookmarks), the page's settings, everything kept offline, a copy of the bookmarks and saved sets to save and bring in, the credits; a tap on any word opens its card (rulings, stops, share, report a mistake with or without a GitHub account); Compare with the words that differ boxed and listed; stops (one on a tap; or all the āyah ends, or every sign that allows one, by a setting) with a sign under the words a stop changes; by pages or scrolling, free text with letters of any size (pinch) beside the printed layouts, English or Arabic, night and black-and-white pages, offline; an introduction at the first opening. The new controls were tried in a headless browser only: no phone, no screen reader yet. The notice wording is the maintainer's, not started |
| Beside the twenty | Ḥafṣ by al-Ṭayyibah, `hafs-tayyibah`, experimental: 46 ways, 23 options (`data/relations/sources.yaml`), a choice judged by the ways; a tree of its own, `data/v6-ways/` (9 MB), read from the site and never kept; not in the record, not checked by a teacher |
| Signs | madd, lām and rāʾ for all twenty ruwāt, always drawn; the sīn of a sakt, the full diamond (tas-hīl) and the empty one (ishmām, ikhtilās) in every page colour ([docs/decisions.md](docs/decisions.md), "Marks, not bars", "Signs that need no colour"). Not done: a word stopped on keeps its text's ordinary maddah |
| Shawāhid | each ruling shows its verse of al-Shāṭibiyyah or the Durrah: 2,600 farsh words and 183 uṣūl rules; a rule no verse gives keeps its pages. The card lists the ways to stop by ruling, the verse under the one chosen |
| Apps | Capacitor shells in `mobile/`; corrected readings, stops, signs and verses come from the site with no new install (an app that asks for `pack/v5/`, every one built before the site went over to `data/v6/`, needs one new build); the debug build is 15 MB (the last one released, `app-2026-12-27.2`, has the old id); version 1.0.0 under the id `io.github.eahmed234.wujuh` checked in the emulator, the share sheet and a copy of the bookmarks saved and brought in with it (2026-12-27); on one Android phone installed, read and audited, the Back check run there, and free text and scrolling tried by touch, all under the old id. Not run yet: the signed release build (`npm run release`) ([mobile/README.md](mobile/README.md)) |

Between an edit and a push: `python3 tools/ship.py` (`--site` for a change to the engine, `render/` or `web/`). To correct
the farsh: `.venv/bin/python tools/editor.py`.

## Open

- **The rule on `main`** that requires the checks before a merge is not set (the maintainer's, [docs/deploy.md](docs/deploy.md)).
- **Not built**, 7 rulings: the muttaṣil of three ḥarakāt (idah 81, an editor's note); a sakt for Ḥamzah at the four
  sūrahs (wafi 47, set aside by 48); al-Sūsī's rawm in the meetings of bāʾ and mīm (wafi 66); al-Kisāʾī's stop on the
  yāʾ alone at 27:25 (wafi 334-335).
- **Not shown everywhere:** al-Kisāʾī's two ways of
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
- **A sign at the page's edge:** in the 16-line layout, the sīn of Khalaf ʿan Ḥamzah's sakt at 16:71:19 and 22:63:11 (2 of his 4,743), each the last
  word of its line under a pause sign: it stands past the sign, at the edge of the page. The tests draw a fifth of those pages and miss both.
- **Not ruled:** Shuʿbah's ishmām at 18:2, and 57:24:10
  (decisions.md, "Five places of 18-114 against the prints").
- **Data:** four case statements leave a rāwī to `default:` (an expected failure of the tests); 34 `tied:` rows have no
  cite (no page speaks of them); the idghām ṣaghīr entries 37:2, 51:1, 100:3; 20 statements with `unread` values
  ([docs/data.md](docs/data.md)); the six `wanted` notes left in `data/farsh_text`
  (10:16:8, 14:37:17, 18:2:6, 18:76:12, 18:96:1, 57:24:10) each name something the engine does not read yet.

## Needs a ruling

Four readings of the twenty, each read today as said here (the pages: `/decisions/`):

1. The naql after a zāʾid yāʾ or wāw (9:37 النسيء, بريء, قروء) for Ḥamzah and Hishām, second today: only muradi 100 reports it, as weak;
   wafi 115, 125 and budur 50, 101, 105, 145 have the idghām alone.
2. The taḥqīq of a sākin hamzah after a zāʾid (2:23:9 فأتوا; 18:96:16), second today: wafi 123, muradi 155, 159-160 give both; budur 24
   the ibdāl alone; the editor of dabba 232 calls the taḥqīq shādhdh.
3. 16:96:8, Ibn Dhakwān: the nūn first today (budur 182, his print), the yāʾ first in wafi 306.
4. 9:19, Ibn Wardān: his own way first today (idah 269, budur 134), the common one first in his print (p. 189).

And the two under "Not ruled" above. By eye, left for the design pass: the page's setting of 2026-12-22 (text width, pitch, spaces); the
gold sūrah header and the darker mark colours of 2026-12-23.

**Not readings:** which pause signs count as stops ("The page with its stops drawn"); how a book's words are found in a file, and the page
ledgers as a net ("Public repo", "the page ledgers as a net").

## Unruled in Ḥafṣ by al-Ṭayyibah

Not asked of the maintainer, who rules nothing on the kubrā (decisions.md, Scope): for a teacher of it. Each is read for now as said in
the head of `data/relations/sources.yaml`, with its pages, and the app says that no teacher has checked it.

- The qaṣr of al-Kāmil by al-Ḥammāmī and al-Fīl, the sakt of al-Tidhkār, the takbīr of al-Miṣbāḥ by Zarʿān: al-Rawḍ is followed, and has
  none of the three (rawd 190, 205, 455), against ahsan, ithaf and other pages of its own.
- The qaṣr of three ways of Zarʿān; the idghām of 11:42 by ʿAmr's; the sīn or ṣād of 2:245 and 7:69 in two ways of Zarʿān; 12:11 in the
  Taysīr; 68:1 with 36:1.
- How the ghunnah before lām and rāʾ is written: no shaddah on the letter, as before wāw and yāʾ. No print of it was seen.

## Next steps

1. The open items above; the questions of "Needs a ruling" first.
2. **Engine:** `who` and `explain`; an export of a rāwī's whole reading.
3. **Rendering and apps:** the render against the printed muṣḥafs; imālah that holds only at a stop is not shown (wafi
   156); the five checks on a real device; the iPhone app: each run on GitHub's Mac tries it in the simulator and keeps an unsigned build for a real iPhone
   ([mobile/README.md](mobile/README.md), "On an iPhone"); not on a phone yet, and how it is signed is the maintainer's to choose; the signing key (the maintainer's, [mobile/README.md](mobile/README.md), "A release build"). For the landing page: links to the stores, a guide; a search for the name Wujūh among trademarks.
4. **The kubrā**, in this app as readings beside the twenty (decisions.md, Scope): Ḥafṣ by al-Ṭayyibah is there as an experiment, off until
   Settings turns it on. Next for him: the takbīr, the madd of taʿẓīm, 77:20, the stops of 27:36 and 76:4, a sign for the lengths of 3 and
   5. Then Warsh, whose second way needs a book and a check first ([docs/usul-model.md](docs/usul-model.md) §9, "The readings to come").

## Keeping this file

Replace lines, don't append; under about 100 lines. A decision goes to [docs/decisions.md](docs/decisions.md), an open
question under "Needs a ruling" with its pages. What is settled is deleted here.
