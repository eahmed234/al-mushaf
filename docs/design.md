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

A first look at the trademark registers was made on 2026-12-28; those of the Gulf were not searched. It is no lawyer's
clearance.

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
| opening | #7d1128 | #7d1128 | #000 | the front page's opening: a ground, so it stays deep at night |

- **Type**: Commissioner (flared for titles, plain for the app), Noto Sans Arabic (Regular and Bold) for the interface's Arabic, Marhey
  for the readers' Arabic names and the letters, Amiri for the poems, the sūrahs' names and the page's head and number, the muṣḥaf's
  own face for the muṣḥaf. All are bundled in the app, so ʿ ʾ ḥ ṭ and the interface's Arabic look the same on every device; their
  licences (SIL OFL) go in `web/licenses/`.
- **Sizes**: 15 px in the app, 12.5 px at the least; titles 23 on a phone, 44 to 88 on the site. In the Arabic interface nothing is
  under 14.5 px, at a line height of 1.6: Arabic at the Latin's size reads smaller. The Arabic of the interface is set in Noto Sans
  Arabic, fetched only by a page that has Arabic to set in it. The one Arabic of an English page's interface on the site, the other
  language's name in the bar, is left to the device's face, so that none is fetched for it. Marhey is for the letters and for a
  reader's Arabic name beside his Latin one.
- **Corners** 12; a button inside a framed group takes the corner less the group's inset (9 inside 3, 8 inside 4); a page of paper
  takes 4. Press targets 44 or more, lines of 1 and 1.5 px. No shadows.
- **A press** is answered by the app (a button gives a little, the word in hand is framed): the web view's own flash over what
  is touched is off.
- **Motion**: one moment. After a press, the words it changed are framed for 1.2 s and let go: on the front page, and in the app after
  a choice. Where the device asks for less motion they show and leave without a fade. In the app the black-and-white page is still
  in the same way, asked or not: it is for screens without colour, which redraw slowly, and one need not report either. Less
  motion keeps the colour fades of controls; black and white has none.
- **A madd length** is drawn as one, two or three alifs.

## The app

- One line at the foot: the reader's letter, the choices of this page, go to.
- Nothing lies over the page.
- A tap opens any word's card. The outer edges turn the page.
- One margin with four tabs: reader, choices, go to, settings. The settings are the key, then four groups: Page, Marks, Stops, On this device.
- On the site, "On this device" has a row that installs it, after Language, only where the browser can: a press asks the browser,
  or on iPhone and iPad shows the steps. The app has none of it.
- A word's card sets the verse that rules it at 21 px, larger than anything but the word itself. "Key" is in every card and at the foot
  of the choices, and opens what the marks mean.
- Comparing, the list of differences has each reader's seal and name over his column, and a row for each pair with its āyah.
- While the muṣḥaf opens, a bar under the mark fills as its parts come in.
- On a screen that says it has no colour, "As the device" is the black-and-white page.
- The fonts are bundled.

The margin on a computer is a column of 400 px and is always open. How it works is in [render.md](render.md).

## The landing page

What the muṣḥaf does, in plain words, each part shown by the app's own pages. The one place of colour is the opening.

1. **Read the Qurʾān in any of the twenty riwāyāt.** Twenty letters set al-Fātiḥah again, and the words that now read otherwise are
   framed for a moment. The reader pressed is the one the muṣḥaf's first step proposes. Under 900 px the page stays at the top of the
   screen while the letters are pressed (in a window at least 600 px high), so that what a press changes is in sight.
2. **Tap a word to see why it is read that way.** Three marked words of 2:8 and 2:9 in Warsh's reading, to press, each with its card:
   al-Shāṭibiyyah 226, 214 and 445.
3. **See which wujūh go together.** What is valid with the wajh chosen, and what is not: Warsh's badal and imālah on page 3, to try.
   A pair that is not read is hatched, as in the app, and a way chosen frames the words it changed.
4. **Keep the page you memorised from.** 15, 13 or 16 lines, to switch, each as its print has it: the Madinah print's 15 in the
   Madinah script, the Indo-Pak prints' 15, 13 and 16 in the IndoPak one.
5. A last line and the way in, the install button beside it, and under them "Apps for iPhone and Android are coming soon."
   The store links take that line's place once there are any.

The way in stands once in the opening, under its heading, with what it costs said beneath it, and once at the foot; the opening's bar
holds the other language and About. Beside the way in, in both places, is a second button, "Install", which puts the site on the
device: outlined, so that the way in stays the one filled control, and shown only where the browser can do it (on iPhone and iPad it
shows one line of steps under the row). It changes the opening's height nowhere while the steps are not shown. The other language's
name, a short word, is 44 px to press. Every part begins at the same distance from the one before it, its text and its figure level
at their tops.
These pages take the page colour chosen in the app (night, black and white, or as the device): at night the pictures are turned so that
their ink is light, and the opening keeps its deep madder.

From 1,240 px of width the page opens up: a column of up to 1,360 px, larger titles, more room around each part, and `/about/` with each
heading beside its text. The opening is fitted to the window's height as well: al-Fātiḥah gives way, so that the letters that change it are in
sight with it from 700 px of height; under that the page stays in view, as below. In Arabic the opening's heading is a little smaller
from this width, for its wider face. Narrower than that, nothing of it applies.

A window at least 901 px wide that is too short to hold the opening (under 860 px high; from 1,240 px wide, under 700; and at least
500 high) keeps the page in view at the side, while the caption and the letters come into the words' column and scroll past it, the
imams in as many columns as that column holds.

The books, the licences and who made it are on `/about/`, not here, and neither page counts rulings or words that agree (the
maintainer, 2026-12-27; a test holds both: the only figures on `/about/` are the layouts' pages and the years of the books). A heading says what the reader can do and takes no full stop.

`/about/` is for a reader who wants to know what to trust: the books as a bibliography, grouped by what each is read for (title, author, editor, edition,
publisher and year from its title page, and a link to the copy that was read: `WORKS` in `web/src/books.ts`), how the readings are
checked, how to report a mistake, then the credits, each once with its licence. It opens with a link to each of its parts, in the headings' own words. No page of the site links to a working file of the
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

Steps 2 to 4 use Warsh on page 3, where all three can be shown. The word a step speaks of is framed. The first step proposes the
reader pressed on the front page, else Ḥafṣ. Skip goes straight to the reader's page, which also opens at the end. It can be
opened again from the Settings tab.

**The guide** on the site is not written yet. It has seven chapters, and each needs its text written from the pages before it is published:

| Chapter | What moves on the page | Sources |
|---|---|---|
| 1. Whose reading is it? | the letters | al-Wāfī p. 23, al-Īḍāḥ pp. 7, 40; the readers' lives still to be found |
| 2. What the signs say | one word in Ḥafṣ and Warsh | the key of the app, the introductions of the prints |
| 3. Why one place has two ways | one choice | to be read |
| 4. Which ways go together | badal and imālah | al-Shāṭibiyyah 171–172, 314, and the pages cited in `data/relations/` |
| 5. Stopping and starting | Stop here | the uṣūl chapters on waqf |
| 6. Two readers side by side | Compare | none needed |
| 7. Where it comes from | a verse and its page | `docs/sources.md`, `STATUS.md` |

## Why it looks unlike other Qurʾān apps

Green, gold and cream are the colours of most Qurʾān apps, and an open book or lettering in a ring is the usual icon.
That is why this design uses neither.
