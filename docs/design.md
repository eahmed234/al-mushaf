# The design

The look of the website and the apps, and the reasons for it (accepted by the maintainer, 2026-12-27).

## The idea

The app is a muṣḥaf in which the reading can be chosen. So the page is the product, the readers' own letters are the
brand, and every control sits in the margin.

1. **The text is never decoration.** No tilt, fade, pattern or overlay. A page is shown whole or cut between lines.
2. **The page is never covered.** All controls share one margin: under the page on a phone, beside it on a computer.
3. **Ink acts, madder names.** A black thing can be pressed. A red thing says whose reading it is.
4. **What cannot be read stays in its place.** It is hatched and dim, with the reason beside it. Nothing turns red.
5. **Nothing by colour alone.** Filled, outlined, hatched, underlined: each survives a black-and-white screen.
6. **The verse before the explanation.** A ruling shows its line of the Shāṭibiyyah or the Durrah first.

## Name and mark

**Wujūh** (وجوه): the ways a place may be read ([decisions.md](decisions.md), 2026-12-27). On that day no App Store
listing was found by the name. The site is at wujuh.app since 2026-12-28. The repository and the storage keys
keep `al-mushaf`.

A first look at the trademark registers (2026-12-28; the USPTO's search, and TMview, which holds the registers of the EU, the
UK, Canada, India, Egypt, Jordan and others) found no mark spelled wujuh or wujooh. **Wojooh, written وجوه in Arabic, is a
registered mark** of the Chalhoub Group, for its beauty shops: classes 3, 21, 35, 42 and 44, in Egypt, Jordan, Morocco, Tunisia,
Türkiye, India and others; none in class 9 (apps) or 41 (teaching), and class 42 is research into cosmetics in the two entries
opened (Jordan 133105, Tunisia TN/E/2013/1893). TMview does not hold the registers of Saudi Arabia, the
Emirates, Kuwait, Qatar, Bahrain or Oman, which were not searched. This is no lawyer's clearance.

**The mark** (`web/src/mark.ts`) is one wāw with a square eye, as a pen writes it: an oval nib held at one angle follows a line, FontForge works out
the outline, and the eye is held at the nib's angle (`web/scripts/mark_pen.py`; chosen by the maintainer, 2026-12-28, over the one drawn with a compass before it). It opens the name, and in the Shāṭibiyyah it stands for
no reader: it parts one ruling from the next (al-Shāṭibiyyah 46; al-Wāfī p. 23).

**The readers' letters** are the poems' own: al-Shāṭibiyyah 45 (al-Wāfī p. 23) for the seven and their ruwāt; al-Durrah 8
(al-Īḍāḥ pp. 7, 40) for the three. The seven are square, the three round. Filled is the reader you are on; outlined is
the second one.

## Tokens

In `web/src/tokens.css`. The colours of the rules on the page are not among them: those are `web/src/style.ts`'s.

| Token | Day | Night | Black and white | Use |
|---|---|---|---|---|
| ink | #141211 | #e9e6df | #000 | text, everything pressed |
| mute | #5b5854 | #aaa59d | #333 | second lines |
| dim | #73706c | #857f78 | #6b6b6b | a way that cannot be read, on hatching |
| line | #dcdad6 | #35322e | #8a8a8a | rules between rows |
| page | #fff | #171614 | #fff | the page and the margin |
| table | #edecea | #0e0d0c | #fff | behind the page |
| madder | #7d1128 | #a82e47 | #000 | the reader you are on, the brand |
| blush | #f4e6e8 | #3a1a22 | #e2e2e2 | the word in hand, words that differ |
| on | #fff | #171614 | #fff | text on ink |
| on-madder | #fff | #fff | #fff | text on madder |

- **Type**: Commissioner (flared for titles, plain for the app), Marhey for the readers' Arabic names and the letters, Amiri for the
  poems, the sūrahs' names and the page's head and number, the muṣḥaf's own face for the muṣḥaf. All are bundled in the app, so ʿ ʾ ḥ ṭ look the same everywhere; their
  licences (SIL OFL) go in `web/licenses/`.
- **Sizes**: 15 px in the app, 12.5 px at the least; titles 23 on a phone, 44 to 88 on the site.
- **Corners** 12, press targets 44 or more, lines of 1 and 1.5 px. No shadows.
- **A madd length** is drawn as one, two or three alifs.

## The app

| Before | Now |
|---|---|
| seven outlined buttons of equal weight above and below the page | one line at the foot: the reader's letter, the choices of this page, go to |
| bars lie over the first and last lines | nothing lies over the page |
| a tap opens the card of a marked word only; any other word needs a long press, and nothing says so | a tap opens any word's card; the outer edges still turn the page |
| five kinds of sheet | one margin with four tabs: reader, choices, go to, settings |
| the device's own font | bundled fonts |

The margin on a computer is a column of 400 px and is always open. How it works is in [render.md](render.md).

## The landing page

What the muṣḥaf does, in plain words, each part shown by the app's own pages. The one place of colour is the opening.

1. **Read the Qurʾān in any of the twenty riwāyāt.** Twenty letters set al-Fātiḥah again.
2. **Tap a word to see why it is read that way.** Warsh's word of 2:9 pressed, with its card: al-Shāṭibiyyah 445.
3. **See which wujūh go together.** What is valid with the wajh chosen, and what is not: Warsh's badal and imālah on page 3, to try.
4. **Keep the page you memorised from.** 15, 13 or 16 lines, to switch, each as its print has it: the Madinah print's 15 in the
   Madinah script, the Indo-Pak prints' 15, 13 and 16 in the IndoPak one.
5. A last line and the way in; the store links, once there are any.

From 1,240 px of width the page opens up: a column of up to 1,360 px, larger titles, more room around each part, and `/about/` with each
heading beside its text. The opening is fitted to the window's height as well: al-Fātiḥah gives way, so that the letters that change it are in
sight with it from 740 px of height. Narrower than that, nothing of it applies.

The books, the licences and who made it are on `/about/`, not here, and neither page counts rulings or words that agree (the
maintainer, 2026-12-27; a test holds both: the only figures on `/about/` are the layouts' pages and the years of the books). A heading says what the reader can do and takes no full stop.

`/about/` is for a reader who wants to know what to trust: the books as a bibliography, grouped by what each is read for (title, author, editor, edition,
publisher and year from its title page, and a link to the copy that was read: `WORKS` in `web/src/books.ts`), how the readings are
checked, how to report a mistake, then the credits, each once with its licence. No page of the site links to a working file of the
repository (STATUS.md, `docs/`), and none names the readings beside the twenty ([decisions.md](decisions.md), Scope); tests hold both.

It is at `/`, and the app at `/read/`. A reader who has been here before goes from `/` straight to the page last read. The
app's Settings tab leads to `/about/`, and the app has a way back to the front page: on a wide screen its mark at the margin's head, on a
phone a line at the foot of Go to. Both go to `/?home`, since `/` opens the app for a reader who has been here. The link to the guide is left out until it is written.

Both pages are in Arabic too, at `/ar/` and `/ar/about/`: the same pages from the same source, turned to run from the right, with Arabic
digits and the readers' names as the data has them. The other language stands by its own name at the head of each. `/` goes to `/ar/` for whoever
has chosen Arabic, or whose device has it before English; a language pressed on either page is kept, so the muṣḥaf opens in it.

## Where the books differ

The page `/decisions/`, unlisted: a document to open beside a teacher or to print, so it reads whole with JavaScript off.
An entry shows the reader's names (madder), the places, the word in the muṣḥaf's letters with each way numbered (First in
a 1.5 px frame, never told by colour alone), the question, a line per source with its book and page, what is read in a
box, the reason and the date. The script adds only finding (reader, sūrah, words) and copying an entry's address. On paper
it is the document alone, set close, an entry unbroken where it fits.

## The tutorial

**First opening**: four steps in the margin over a real page, each done by doing it, with Skip on every one.

1. Whose reading do you read?
2. Tap the marked word.
3. Press taqlīl, and the badal follows.
4. Press Ḥafṣ, then Warsh again.

Steps 2 to 4 use Warsh on page 3, where all three can be shown. The reader's own page opens at the end. It can be
opened again from the Settings tab.

**The guide** on the site is not written yet. It has seven chapters, and each needs its text written from the pages before it is published:

| Chapter | What moves on the page | Sources |
|---|---|---|
| 1. Whose reading is it? | the letters | al-Wāfī p. 23, al-Īḍāḥ pp. 7, 40; the readers' lives still to be found |
| 2. What the signs say | one word in Ḥafṣ and Warsh | the key of the app, the introductions of the prints |
| 3. Why one place has two ways | one choice | to be read |
| 4. Which ways go together | badal and imālah | al-Shāṭibiyyah 171–172, 314, and the books' statements in `data/tahrir/` |
| 5. Stopping and starting | Stop here | the uṣūl chapters on waqf |
| 6. Two readers side by side | Compare | none needed |
| 7. Where it comes from | a verse and its page | `docs/sources.md`, `STATUS.md` |

## What was looked at

| App or site | What it does | What we take, or avoid |
|---|---|---|
| [Quran.com](https://quran.com) | blue and white; Study Mode has held qirāʾāt material since January 2026 ([changelog](https://feedback.quran.com/changelog)) | avoid: a donation notice over the reading page |
| [Nuqayah](https://nuqayah.com), [tafsir.app](https://tafsir.app) | a dense list of works with no boxes | take: type and rows in place of cards |
| [Ayah](https://ayahapp.com) | almost nothing but the page | take: a page left alone |
| [Tarteel](https://tarteel.ai) | black, white, one green; argues that a fixed layout serves memory ([blog](https://tarteel.ai/blog/from-page-to-screen-rethinking-quran-rendering-for-the-digital-age/)) | take: lines never move |
| [nquran.com](https://www.nquran.com) | five menus for each āyah | avoid: many menus where one would do |
| al-Jāmiʿ lil-Qirāʾāt al-ʿAshr, Taḥbīr al-Qirāʾāt, Aswaat, Maṣāḥif al-Qirāʾāt (App Store) | page images or a Ḥafṣ text with notes | none was seen to show the readers' letters or to keep choices to valid ones |
| [awesome-design-md](https://github.com/voltagent/awesome-design-md): Apple, Sanity, Mercury | the product on a bare ground; one type family for all; one solid button in a group | take all three |

Green, gold and cream are the colours of most of these apps, and an open book or lettering in a ring is the usual icon.
That is why this design uses neither.
