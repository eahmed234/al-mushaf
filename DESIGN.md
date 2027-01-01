---
name: Wujūh
description: A muṣḥaf in which the reading can be chosen.
colors:
  ink: "#141211"
  mute: "#5b5854"
  dim: "#73706c"
  line: "#dcdad6"
  page: "#ffffff"
  table: "#edecea"
  madder: "#7d1128"
  blush: "#f4e6e8"
  on: "#ffffff"
  on-madder: "#ffffff"
  opening: "#7d1128"
typography:
  display:
    fontFamily: 'Commissioner, "Noto Sans Arabic", "Segoe UI", system-ui, -apple-system, Roboto, "Noto Sans", "Helvetica Neue", Arial, sans-serif'
    fontSize: "clamp(36px, 4.6vw, 60px)"
    fontWeight: 600
    lineHeight: 1.12
    letterSpacing: "-0.015em"
    fontVariation: '"FLAR" 100'
  headline:
    fontFamily: 'Commissioner, "Noto Sans Arabic", "Segoe UI", system-ui, -apple-system, Roboto, "Noto Sans", "Helvetica Neue", Arial, sans-serif'
    fontSize: "clamp(28px, 3vw, 40px)"
    fontWeight: 600
    lineHeight: 1.12
    letterSpacing: "-0.015em"
    fontVariation: '"FLAR" 100'
  title:
    fontFamily: 'Commissioner, "Noto Sans Arabic", "Segoe UI", system-ui, -apple-system, Roboto, "Noto Sans", "Helvetica Neue", Arial, sans-serif'
    fontSize: "23px"
    fontWeight: 600
    lineHeight: "28px"
    fontVariation: '"FLAR" 100'
  body:
    fontFamily: 'Commissioner, "Noto Sans Arabic", "Segoe UI", system-ui, -apple-system, Roboto, "Noto Sans", "Helvetica Neue", Arial, sans-serif'
    fontSize: "15px"
    fontWeight: 400
  body-site:
    fontFamily: 'Commissioner, "Noto Sans Arabic", "Segoe UI", system-ui, -apple-system, Roboto, "Noto Sans", "Helvetica Neue", Arial, sans-serif'
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: 'Commissioner, "Noto Sans Arabic", "Segoe UI", system-ui, -apple-system, Roboto, "Noto Sans", "Helvetica Neue", Arial, sans-serif'
    fontSize: "15px"
    fontWeight: 500
  second-line:
    fontFamily: 'Commissioner, "Noto Sans Arabic", "Segoe UI", system-ui, -apple-system, Roboto, "Noto Sans", "Helvetica Neue", Arial, sans-serif'
    fontSize: "12.5px"
    fontWeight: 400
    lineHeight: "16px"
  reader-name:
    fontFamily: 'Marhey, "Noto Naskh Arabic", "Geeza Pro", "Traditional Arabic", "Arabic Typesetting", serif'
    fontSize: "16px"
    lineHeight: "24px"
  verse:
    fontFamily: 'Amiri, "Noto Naskh Arabic", "Geeza Pro", "Traditional Arabic", serif'
    fontSize: "21px"
    fontWeight: 400
    lineHeight: 1.9
rounded:
  corner: "12px"
  in-3: "9px"
  in-4: "8px"
  paper: "4px"
  seal-square: "26%"
  seal-round: "50%"
components:
  button-filled:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on}"
    typography: "{typography.label}"
    rounded: "{rounded.corner}"
    height: "44px"
  button-outlined:
    backgroundColor: "{colors.page}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.corner}"
    padding: "0 12px"
    height: "44px"
  button-outlined-hover:
    backgroundColor: "{colors.table}"
  way-hatched:
    textColor: "{colors.dim}"
  group:
    backgroundColor: "{colors.page}"
    rounded: "{rounded.corner}"
    padding: "3px"
  group-chosen:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on}"
    rounded: "{rounded.in-3}"
    height: "44px"
  seal:
    textColor: "{colors.ink}"
    rounded: "{rounded.seal-square}"
    size: "38px"
  seal-on:
    backgroundColor: "{colors.madder}"
    textColor: "{colors.on-madder}"
  word-in-hand:
    backgroundColor: "{colors.blush}"
  field:
    backgroundColor: "{colors.page}"
    textColor: "{colors.ink}"
    rounded: "{rounded.corner}"
    padding: "0 12px"
    height: "44px"
  foot-line:
    backgroundColor: "{colors.page}"
    height: "58px"
  margin-column:
    backgroundColor: "{colors.page}"
    width: "400px"
  way-in:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.on}"
    rounded: "{rounded.corner}"
    padding: "8px 28px"
    height: "56px"
  way-in-opening:
    backgroundColor: "{colors.on-madder}"
    textColor: "{colors.opening}"
---

# Design System: Wujūh

The look of the website and the apps. The tokens above are the day values; `web/src/tokens.css` is where a colour or a face
is written, and `web/test/tokens.test.ts` holds this file to it. What each surface holds is in
[docs/design.md](docs/design.md).

## Overview

**Creative North Star: "The Muṣḥaf's Margin"**

The app is a muṣḥaf in which the reading can be chosen. So the page is the product, the readers' own letters are the brand,
and every control sits in the margin.

The look is ink on white with one red. Why it keeps clear of what most Qurʾān apps look like is in
[docs/design.md](docs/design.md).

**Key characteristics:**

- The page as large as fits, and one margin for every control.
- Ink for what is pressed, madder for whose reading it is.
- Three page colours under the same names: day, night, black and white.
- The readers shown by the letters the two poems give them.
- Flat: hairlines and frames, no shadows.

**The Text Is Never Decoration Rule.** No tilt, fade, pattern or overlay. A page is shown whole or cut between lines.

**The Page Is Never Covered Rule.** All controls share one margin: under the page on a phone, beside it on a computer.
Opened under the page, the margin is a sheet over its foot and the page keeps its size; a notice that must be said lies at
the head.

**The Verse Before the Explanation Rule.** A ruling shows its line of the Shāṭibiyyah or the Durrah first.

## Colors

Ink on white, one madder, and a blush for the word in hand.

| Token | Night | Black and white | Use |
|---|---|---|---|
| ink | #e9e6df | #000000 | text, everything pressed |
| mute | #aaa59d | #333333 | second lines |
| dim | #857f78 | #6b6b6b | what cannot be read or had, such as a way on hatching |
| line | #35322e | #8a8a8a | rules between rows |
| page | #171614 | #ffffff | the page and the margin |
| table | #0e0d0c | #ffffff | behind the page; under the pointer |
| madder | #a82e47 | #000000 | the reader you are on, the brand; the edge of the word in hand |
| blush | #3a1a22 | #e2e2e2 | the word in hand, words that differ |
| on | #171614 | #ffffff | text on ink |
| on-madder | #ffffff | #ffffff | text on madder |
| opening | #7d1128 | #000000 | the front page's opening, its one place of colour: a ground, so it stays deep at night |

Every text on its ground is at least 4.5:1 in all three (`web/test/theme.test.ts`). The page colour is chosen in Settings;
"As the device" is black and white on a screen that says it has no colour, else night or day as the device says.

The colours of the rules drawn on the muṣḥaf's page are not tokens: they are `web/src/style.ts`'s, with `web/src/night.ts`
and `web/src/mono.ts` for the other two page colours. The boxes drawn behind words repeat blush and madder
(`web/src/theme.ts`).

**The Ink Acts, Madder Names Rule.** A black thing can be pressed. A red thing says whose reading it is.

**The Nothing by Colour Alone Rule.** Filled, outlined, hatched, underlined: each survives a black-and-white screen.

## Typography

**Interface:** Commissioner, flared for titles and plain for the app, with Noto Sans Arabic (Regular and Bold) next for the
interface's Arabic, then the device's faces.
**Readers' Arabic names and letters:** Marhey.
**Poems, sūrahs' names, the page's head and number:** Amiri.
**The muṣḥaf:** its own face, drawn on the page and not named by a token.

All are bundled, so ʿ ʾ ḥ ṭ and the interface's Arabic look the same on every device; their licences (SIL OFL) go in
`web/licenses/`. Noto Sans Arabic is fetched only by a page that has Arabic to set in it. The one Arabic of an English page's
interface on the site, the other language's name in the bar, is left to the device's face, so that none is fetched for it.
Marhey is for the letters and for a reader's Arabic name beside his Latin one.

### Hierarchy

- **Display and headline:** the site's titles. Both grow from 1,240 px of width, to 80 and 56 px at the most.
- **Title:** the panes' headings on a phone and the first opening's steps. Wider, a pane's heading is 18 px.
- **Body:** 15 px in the app, 16 on the site. The site's longer text is 18 to 22 px.
- **Label:** buttons. What is chosen is set heavier (600).
- **Second line:** the smallest size of the interface, in mute. Nothing is set smaller.
- **Reader's name** and **verse:** as their faces above.

In the Arabic interface nothing is under 14.5 px, at a line height of 1.6 (1.7 on the site): Arabic at the Latin's size reads
smaller.

## Layout

The app is the page and one margin. The page is as large as fits both ways, on the table colour. Up to 960 px of width the
margin is under the page: a foot line at rest, and four tabs that open upward. A tab that chooses a reader or goes to a place
takes the whole height, and so does every tab on a screen under 480 px high. Wider, the margin is a column of 400 px beside
the page, always open. On a phone (under 720 px wide) the page is the whole screen, with no table behind it.

The panes keep 16 px at their sides and the column's head 20; rows are parted by hairlines and are 44 px high at the least.

The site is one centred column, 1,200 px at the most with 40 px at its sides (20 under 900 px, 16 under 360). From 1,240 px
it grows to 1,360 px of content. Its parts begin 96 px apart (64 under 900 px).

A press target is 44 px or more. A link inside a sentence on a computer, and the links in the credits, are lower.

## Elevation & Depth

No shadows. Depth is told by ground and line: the page on the table, hairlines of 1 px in line between rows, frames of 1.5 px
in ink around what can be pressed, and one 1 px ink edge where the margin lies over the page's foot. `box-shadow` draws only
rings and hairlines, never a blur.

## Shapes

Corners are 12 px. A button inside a framed group takes the corner less the group's inset: 9 inside 3, 8 inside 4. A page of
paper takes 4. Lines are 1 and 1.5 px; the keyboard's focus is a 2 px ink outline, and the chosen tab has a 3 px ink
underline.

A reader's seal is a rounded square for the ruwāt of the Shāṭibiyyah and a circle for those of the Durrah.

## Components

### Reader's seal

The reader's letter, outlined by an ink ring; filled madder for the reader you are on. Square or round as under Shapes. It is
38 px in a list, 60 at the head of the column and smaller in a tab or a switch. On a pressed ink segment the ring turns to the
text on ink. While comparing, the second reader's seal in the list has a second ring.

### Buttons

- **Filled:** ink with the text on ink. The one act of a step or a field, and whatever is chosen or switched on.
- **Outlined:** a 1.5 px ink frame on the page's ground, 44 px high. Table under a pointer; disabled, dim in a frame of line.
- **Hatched:** a way that cannot be read or had stays in its place, dim on lines of the line colour at 135 degrees, with the
  reason beside it; it can still be pressed to say why. In black and white a dashed ink edge inside takes the hatching's
  place.
- **Text:** underlined ink, with no frame.

**The What Cannot Be Read Stays in Its Place Rule.** It is hatched and dim, with the reason beside it. Nothing turns red.

### Framed group of choices

One 1.5 px ink frame around two or a few choices, the chosen one filled with ink. Either the segments are parted by 1.5 px
lines, or they sit 3 or 4 px inside the frame. Longer ones are rows with a dot: a 20 px ring, filled inward when chosen. A
madd length is drawn as one, two or three alifs.

### Word in hand

A blush box behind the word on the page, with a madder edge; the edge is dashed on a word to be tapped or stopped at. Words a
choice or a second reader reads differently have the blush alone.

### Field

44 px high, a 1.5 px ink frame, its label above it in mute. A wrong entry makes the frame dashed, and what is wrong is said in
ink in a box of its own.

### Foot line and margin

The foot line is one line under a hairline: the reader's seal, name and place, the choices of this page, and go to. The margin
is the same controls opened: under the page a sheet, beside it a column with a hairline edge.

### Word's card

The word at its head, the largest thing in the card, with Ḥafṣ's word smaller and in mute beside it; then what rules it,
parted by hairlines; then a foot of acts. The verse that rules it is set larger than any other text of the card.

### Front page's way in

A filled button 56 px high (44 in the bar). On the opening it is light, with the opening's colour for its words. A second
button beside it is outlined.

### Press and motion

A press is answered by the app: a button gives a little, the word in hand is framed. The web view's own flash over what is
touched is off.

Motion has one moment to be noticed. After a press, the words it changed are framed for 1.2 s and let go: on the front page,
and in the app after a choice. Besides it, a turned page slides in, a waiting line breathes, and controls change colour over
0.15 s. Where the device asks for less motion, the framed words show and leave without a fade and nothing slides; the colour
fades of controls stay. In the app the black-and-white page is still in the same way, asked or not, with no colour fades
either: it is for screens without colour, which redraw slowly, and one need not report either.

## Do's and Don'ts

### Do:

- **Do** put every control in the margin.
- **Do** write a colour of the interface in `web/src/tokens.css`, under the same name in day, night and black and white.
- **Do** say a state by fill, outline, hatching or underline as well as by colour.
- **Do** keep a way that cannot be read in its place, with the reason beside it.
- **Do** keep press targets at 44 px or more.

### Don't:

- **Don't** tilt, fade, pattern or overlay the text of a page, or cut it anywhere but between lines.
- **Don't** use madder for something that only acts, or turn anything red to refuse it.
- **Don't** add a shadow.
- **Don't** use green, gold or cream in the interface, or an open book or lettering in a ring as the mark.
