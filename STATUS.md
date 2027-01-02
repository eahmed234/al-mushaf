# STATUS

Where things are, what is open, what comes next. Overview: [README.md](README.md); every doc: [docs/README.md](docs/README.md).

## State

Licences since 2026-12-27: the code MIT, the data and the published readings CC BY 4.0 ([data/LICENSE.md](data/LICENSE.md)).

**Data and engine**

| What | State | Command |
|---|---|---|
| Uṣūl | the whole Qurʾān, all twenty ruwāt: `data/statements`, `data/relations`. A change is shown by the record (2,280 rows: every rāwī, every sūrah) | `./mushaf check`; `./mushaf record check` |
| Farsh | all 114 sūrahs: `data/farsh_books` (what the books say), `data/farsh_text` (the word as each group reads it) | `.venv/bin/python -m checks.farsh_written` |
| Page ledger | every ruling read off al-Īḍāḥ 38-395 and al-Wāfī 40-382 (3,320), tested against the engine: 2,865 hold, 153 differ with a reason, 5 not built, 297 not testable. 83 entries say something of the engine in words no question is made of (35 rulings have nothing else), 2,260 are asked in part: counted, and only fewer | `.venv/bin/python -m checks.ledger` (`--unbuilt`, `--unasked`) |
| KFGQPC | the eight riwāyāt it prints, word by word: 618,764 of 619,400 agree, the 636 others explained (`data/kfgqpc_explained.yaml`), none open, 18 more not compared where KFGQPC divides the words otherwise (`UNALIGNED` in `checks/api.py`); six against v3.0, Qunbul and al-Dūrī, which have none, against the 2021-22 texts | `.venv/bin/python -m checks.api --all`; `.venv/bin/python -m checks.usul_debt` |
| Audit | what the engine says of a word against itself (text, rule lines, choices, and how it is written: the order of a letter's marks, the marks a letter may carry, no read letter bare), fifteen invariants; the contradictions not yet mended go in `data/audit_open.yaml`, which is empty; run by ship and CI ([docs/checks.md](docs/checks.md#the-engine-against-itself-mushaf-audit)) | `./mushaf audit` |
| Drawn page | all ink against itself, for every rāwī: `forms`, every form of every word (default, options, stops: 2,545,770 items), marks against marks and letters; `ink`, every page of every layout and script, no two runs touching. The renderer keeps both: a word's marks are moved clear (`MARK_CLEAR`), neighbouring words keep an ink floor (`INK_FLOOR`). Nothing is known and open: `web/test/forms_open.json` and `web/test/ink_open.json` are empty ([docs/checks.md](docs/checks.md#the-drawn-page-against-itself-forms-and-ink)) | `npm test` in `web/`; `node scripts/registers.ts` |
| Other checks | al-Sūsī's idghām kabīr against al-Budūr's lists: 227 tied, 3 missed, none merged that shouldn't be; verse counts 0 problems; no book's words in a tracked file but the two poems and the words a farsh cite names a reading by | `.venv/bin/python -m checks.mudgham`; `.venv/bin/python -m checks.counts`; `.venv/bin/python -m checks.book_quotes` |
| Tests | the engine's, the Python ones (some are expected failures, each an open item) and the web's; none fails | `cargo test --release` in `engine/`; `.venv/bin/python tools/test.py`; `npm test` in `web/` |

**Pages, site and apps**

| What | State |
|---|---|
| Reading packs | all twenty ruwāt in four page layouts, the Madinah print's 604 pages (1,520 bundles), a 13-line Indo-Pak print's 847 (2,120), Darussalam's 16-line one's 548 (1,380) and Qudratullah's 15-line one's 610 (1,540); each proof reads 80,000 to 100,000 readings back, 0 wrong. Published as one tree, `data/v6/`: the text once for all the ruwāt and layouts, 319 files, 51 MB; every page put together again from it is the build's ([docs/packs.md](docs/packs.md)) |
| Page, script, pause signs and juzʾ divisions | 15 lines (the Madinah print's or an Indo-Pak one's), 13 or 16, Madinah or IndoPak script, the Madinah or the 13-line Indo-Pak print's pause signs, and the juzʾ divided as the Madinah print (ḥizb) or an Indo-Pak one (four quarters, its word in the margin), each a setting of the reader (Settings); a new page brings its print's script, signs and divisions. The script writes the marks by rule and keeps the rasm; Ḥafṣ against an Indo-Pak text: 75,566 words the same, 70 others each with a reason, 1,794 with other letters ([docs/render.md](docs/render.md), "The IndoPak script"). The apps carry all four layouts |
| Site | wujuh.app since 2026-12-28, and al-mushaf.pages.dev, from which the apps take their readings: the landing page at `/`, the app at `/read/`, about it at `/about/`, privacy at `/privacy/`, all but the app in Arabic under `/ar/`, old links sent on, and unlisted at `/decisions/` where the books differ and what is read (`data/reconciled.yaml`, 87 entries) ([docs/deploy.md](docs/deploy.md), "The pages"); published by CI from `main` once its jobs pass ([docs/deploy.md](docs/deploy.md)); `build.json` on the site names the commit. The address to write to is support@wujuh.app. The build writes `sitemap.xml`, `robots.txt` and the security headers; the pages.dev copy answers `noindex` |
| Web app | named Wujūh since 2026-12-27, drawn by [DESIGN.md](DESIGN.md) (what each surface holds: [docs/design.md](docs/design.md)); the reader's shell in [docs/render.md](docs/render.md): page turn; one margin with every control (a foot line that opens under the page on a phone, a column on a computer): the readers by their letters, the choices of the page or of the rāwī with saved sets, Go to (sūrah, āyah by the rāwī's number and by Ḥafṣ's, words of the text, juzʾ and quarters, bookmarks), the page's settings, everything kept offline, a copy of the bookmarks and saved sets to save and bring in, the credits; a tap on any word opens its card (rulings, stops, share, report a mistake with or without a GitHub account); Compare with the words that differ boxed and listed; stops (one on a tap; or all the āyah ends, or every sign that allows one, by a setting) with a sign under the words a stop changes; by pages or scrolling, free text with letters of any size (pinch) beside the printed layouts, English or Arabic, night and black-and-white pages; offline, the site's pages, the licence texts and what was read open again; a rāwī or layout that cannot be loaded leaves the reader where he was; an introduction at the first opening; the site installs from its own page where the browser can (a button on the front page and in Settings; the steps on iPhone). Tried on an Android phone on 2027-01-01 (457 px wide, black and white: every pane, the card, the introduction); the install button in a headless browser only; no iPhone, no screen reader yet. The notice wording is the maintainer's, not started |
| Beside the twenty | Ḥafṣ by al-Ṭayyibah, `hafs-tayyibah`, experimental: 46 ways, 23 options (`data/relations/sources.yaml`), a choice judged by the ways; a tree of its own, `data/v6-ways/` (9 MB), read from the site and never kept; not in the record, not checked by a teacher; named nowhere public, and its row in Settings hidden (`/read/?dev` shows it) |
| Signs | madd, lām and rāʾ for all twenty ruwāt, always drawn; the sīn of a sakt, the full diamond (tashīl) and the empty one (ishmām, ikhtilās) in every page colour ([docs/decisions.md](docs/decisions.md), "Marks, not bars", "Signs that need no colour"). A word stopped on takes its signs from the page's rows where it is written as the page writes it ([docs/render.md](docs/render.md), "Madd signs and the squares") |
| Shawāhid | each ruling shows its verse of al-Shāṭibiyyah or the Durrah: the farsh words and the uṣūl rules; a rule no verse gives keeps its pages. The card lists the ways to stop by ruling, the verse under the one chosen. Each verse is held to the commentary pages its ruling cites (`python3 -m checks.shawahid_pages`), to a page and not to a word |
| Apps | Capacitor shells in `mobile/`; corrected readings, stops, signs and verses come from the site with no new install, tried on a phone on 2026-12-28 (45 files), and have a version of their own ([docs/packs.md](docs/packs.md), "The version") (an app that asks for `pack/v5/`, every one built before the site went over to `data/v6/`, needs one new build); the id is `app.wujuh` since 2026-12-28, and nothing is built under it yet; the debug build is 15 MB (the last one released, `app-2026-12-27.2`, is a test build under an older id that no store app will update); version 1.0.0 checked in the emulator, the share sheet and a copy of the bookmarks saved and brought in with it (2026-12-27), and on one Android phone installed, read and audited, the Back check run there, and free text and scrolling tried by touch, all under older ids. Written and not run on a device: the backup rules, the page for an old WebView, the themed icon, the dark launch screen, the per-app language, what `npm run release` refuses, the iOS privacy manifest and build number; Capacitor 9.2.1 not run at all. Not run yet: the signed release build (`npm run release`) ([mobile/README.md](mobile/README.md)) |

Between an edit and a push: `.venv/bin/python tools/ship.py` (`--site` for a change to the engine, `render/` or `web/`). To correct
the farsh: `.venv/bin/python tools/editor.py`.

## Open

- **With a screen reader:** a first pass with TalkBack on an Android 14 phone (Chrome, the site, 2027-01-01) found 19 faults,
  mended since and proved by the accessibility tree in a desktop browser, not yet heard again on the phone; left from it:
  Next and Previous page cannot be found by touch (they are drawn for a screen reader alone), and a two-finger swipe turns the
  page unannounced. Not tried: VoiceOver, NVDA, the installed app, the sound itself ([docs/render.md](docs/render.md), "By
  keyboard").
- **Not yet tried on a device:** the debug build of 2026-12-29 (`app.wujuh`) was opened and read on an Android 14
  phone, and Back tried there (a sheet closes, then the app goes to the background); not the share sheet, the launch screen at night, the themed icon, the system's preview of Back, Back before Android 12, a
  release build, or anything on iOS.
- **The rule on `main`** that requires the checks before a merge is not set (the maintainer's, [docs/deploy.md](docs/deploy.md)).
- **Not built**, 5 rulings, each waiting on a ruling ("Needs a ruling"): al-Sūsī's rawm in the meetings of bāʾ and mīm
  (wafi 66, three rows); al-Kisāʾī's stop on the yāʾ alone at 27:25 (wafi 334-335, two rows).
- **Not shown everywhere:** al-Kisāʾī's two ways of
  hāʾ al-taʾnīth are chosen on the card, not in the link or the options panel; the record holds the default way between
  two sūrahs only (`tests/` and the pack proof hold the others).
- **Left by the ledger:** the bare pronoun places cited to wafi 202 and idah 192-193
  (unpinning them reorders about 210 places); 83 entries no question is made of (`checks.ledger --unasked`): cross-references, sweeps of the whole muṣḥaf,
  "has a record" with no value, refusals at a stop, and lists of yāʾāt al-iḍāfah whose pages name no readers. One is unclear on
  its page: Abū Jaʿfar at 61:10:8, where the text says he follows his aṣl outside 6:64 and footnote 3 says tashdīd "in all of
  them" (idah 247); the engine gives takhfīf.
- **Open in the engine:** the unplaced آذانهم، آذاننا، البارى، هداى
  are not read; the rasm branches of رأى and نأى are not taken (muradi 109, 213-220). A ledger entry `allows` / `refuses`
  over a farsh word is not asked, and says nothing (`checks/ledger.py`). Seen when each key's properties were put in one place (`engine/src/keys.rs`), kept as they were, no effect found: the two
  `hamzatayn_kal_fath` / `_kasr` have a hamzah site and `hamzatayn_kal_d1` to `d5` and `muttasil_tashil` have none; `dabt` is not among
  the keys whose Ḥafṣ value is asked of the statements.
- **Not drawn by the page pass**, though the reader draws them (`web/src/dress.ts` is the one way to a drawn page since
  2026-12-31): the 16-line print's pause signs on Madinah-script pages, the sajdah counts and the juzʾ quarters; the IndoPak
  script check reads the spelling without the madd signs (with them 272 pages differ, the maddah being written short by design).
- **Drawing, for the maintainer's eye:** the marks moved clear inside a word (1,170 words) and the two looks ruled on 2026-12-31
  (the iqlāb under a final jīm or ḥāʾ, in both scripts; the small alif over the diamond at 60:4:14) were judged from examples, not every word.
- **Against the prints, left:** the page boundary at 533, 583, 593 (al-Kisāʾī's print begins or ends them an āyah or two
  away; the line data is kept). Two hamzahs with kasrah across words: Warsh's print adds a small yāʾ to the ibdāl. The boxed
  notes of a stop are not read one by one ([docs/checks.md](docs/checks.md)).
- **Madd signs on a stopped word:** an ibdāl, or the rasm's letter, with madd shows the ordinary maddah, its text being the
  tawassuṭ's too and its name saying the length (decisions.md, 2026-12-25): Hishām 889 words, Khalaf and Khallād 882 each, on the
  default form. The squares under a rāʾ or a lām are not drawn on a word a stop writes otherwise.
- **IndoPak script, Warsh's badal in a lām-alif:** at his 69 words that the Madinah print writes with the hamzah inside the
  lām-alif, the IndoPak page has a small alif and no sign at tawassuṭ or ṭūl (the 13-line print, p. 446, is Ḥafṣ's and has
  none). No print of that script for Warsh to go by; the maintainer's to say.
- **Data:** 13 case statements leave a rāwī to `default:`, 184 places, held by a register that only shrinks (`CASE_OPEN`
  in `tests/test_data.py`): the four of the hamzah stopped on, and nine that give every rāwī or all but al-Sūsī the default
  (`ghunna_lam_ra`, `sakt_mawsul`, the seven `kabir_*`), which may be meant so; 34 `tied:` rows have no
  cite (no page speaks of them); the idghām ṣaghīr entries 37:2, 51:1, 100:3; 20 statements with `unread` values
  ([docs/data.md](docs/data.md)); the six `wanted` notes left in `data/farsh_text`
  (10:16:8, 14:37:17, 18:2:6, 18:76:12, 18:96:1, 57:24:10) each name something the engine does not read yet.

## Needs a ruling

No reading of the twenty (the last five were ruled on 2026-12-28: decisions.md, "The stop on a hamzah" 1 and 4, "Three places left as they
are"). By eye, left for the design pass: the page's setting of 2026-12-22 (text width, pitch, spaces); the look of the sūrah header; the
madd bars, several of them close blues.

**Two rows that follow al-Budūr beside a page of al-Wāfī** (the others that cite it alone: decisions.md, "Sources"; the pages were read
on 2027-01-01): the rāʾ of 11:81:9, 15:65:1, 44:23:1, 20:77:6 and 26:52:5 stopped on (`tarqiq_ra.yaml`, budur 157, 206, 231; wafi 168
to be held beside it); which of Ḥamzah's two ways at the stop on huzuwan and kufuwan is first (`waqf_madhhab_order`, budur 34, 349;
wafi 204-205 names the other first). To rule: each stays as al-Budūr has it, or follows al-Wāfī's page.

**al-Sūsī's four meetings of bāʾ and mīm** (read on 2027-01-02). As built, by the decision of 2026-12-22 kept on 2026-12-26: neither
ishmām nor rawm there. The pages: the verse excepts the four and rawm there is given as others' view, not al-Shāṭibī's (wafi 65-66);
wafi 67 then counts seven ways at 12:56:10, one of the four, ishmām and rawm among them; budur 27 says the scholars barred both
there and that some muḥaqqiqūn allowed rawm. To rule: it stays as it is, or rawm (or both) is offered at the four.

**A stop on the yāʾ alone at 27:25:2** (read on 2027-01-02). wafi 334-335 allows al-Kisāʾī a test stop there, beside the two that are
built (on alā, on the whole word); budur 234-235 gives the same to Abū Jaʿfar and Ruways; idah 326 gives those two the reading and
says nothing of stops; both books bar it as a chosen stop. The test stops of 2026-12-05 name other words. To rule: it is offered on a
tap or not, and for al-Kisāʾī alone or for the three.

**Not readings:** which pause signs count as stops ("The page with its stops drawn"); how a book's words are found in a file, and the page
ledgers as a net ("Public repo", "the page ledgers as a net").

**Indo-Pak quarters of the juzʾ** (`data/layout/juz_quarters_indopak13.json`), used as recorded: five places where the line of the print
has two āyah ends or none. Juzʾ 2 half, 2:202 or 2:203 (scan p. 42); juzʾ 7 three quarters, 6:74 or 6:73 (p. 190); juzʾ 19 half, 26:118
(p. 518); juzʾ 23 three quarters, 38:53 or 38:54 (p. 633); juzʾ 25 three quarters, 44:23 or 44:24 (p. 688).

## Unruled in Ḥafṣ by al-Ṭayyibah

Not asked of the maintainer, who rules nothing on the kubrā (decisions.md, Scope): for a teacher of it. Each is read for now as the
head of `data/relations/sources.yaml` says, with its pages, and the app says that no teacher has checked it: where al-Rawḍ is followed
against the modern books and its own other pages (the qaṣr of al-Kāmil, the sakt of al-Tidhkār, the takbīr of al-Miṣbāḥ, the places of
single ways). Not there: how the ghunnah before lām and rāʾ is written, with no shaddah on the letter, as before wāw and yāʾ; no print
of it was seen.

## Next steps

1. The open items above.
2. **Rendering and apps:** the render against the printed muṣḥafs; the five checks on a real device; the iPhone app: each run on GitHub's Mac tries it in the simulator and keeps an unsigned build for a real iPhone
   ([mobile/README.md](mobile/README.md), "On an iPhone"); not on a phone yet, and how it is signed is the maintainer's to choose; the signing key (the maintainer's, [mobile/README.md](mobile/README.md), "A release build"). For the landing page: links to the stores (a line says the apps are coming, until there are any), a guide. The name: a first search of the trademark registers is done ([docs/design.md](docs/design.md), "Name and mark"); those of the Gulf are not searched.
3. **The kubrā**, in this app as readings beside the twenty (decisions.md, Scope): Ḥafṣ by al-Ṭayyibah is there as an experiment, off and
   not announced. Next for him: the takbīr, the madd of taʿẓīm, 77:20, the stops of 27:36 and 76:4, a sign for the lengths of 3 and
   5. Then Warsh, whose second way needs a book and a check first ([docs/usul-model.md](docs/usul-model.md) §9, "The readings to come").

## Keeping this file

Replace lines, don't append; under about 100 lines. A decision goes to [docs/decisions.md](docs/decisions.md), an open
question under "Needs a ruling" with its pages. What is settled is deleted here.
