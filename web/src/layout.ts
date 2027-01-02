/**
 * Layer 2: layout. Page view (schema 5, engine/src/page.rs) + geometry + style → a draw list of plain data in page
 * coordinates (px, y down). No DOM, no HarfBuzz types: it calls the shaper and returns numbers, so it can run
 * wherever the shaper does.
 *
 * - Lines are right to left: the first item starts at the right margin. `fitLine` sets each line: by default
 *   justify.ts `fitMadina` (DigitalKhatt's justification with the tightened spaces and ṣilah pad of DEFAULT_JUSTIFY; `fitDigitalKhatt` is the port exactly: text lines, including `width` lines, filled to their
 *   width; basmalah lines natural); `fitNatural` sets the font's space between runs, right-aligned. A line with
 *   `width` (pages 1-2, short last lines) gets that fraction of the line and is centred. A fit may scale its line
 *   horizontally (`xScale`): glyphs then carry `sx`.
 * - Āyah ends are drawn from the item's `text` (U+06DD and the number), shaped as one run.
 * - A word's pause sign (`pause`) is drawn in the gap after the word, not on its last letter: its own glyph at the
 *   font's size, its foot `PAUSE_SIGN.foot` units up (about the alif's top: where the font and the print raise it),
 *   centred in the gap, `clear` units from any ink at its height on either side; the gap gets a floor that makes that
 *   room (`Run.gapMin`, kept by every fit). At a line's end it follows the word the same way, at the same height,
 *   `clear` from its ink and from a sakt's sīn, the line kept shorter by that much (`tailRoom`; `LINE_END_PAUSE`). On a
 *   word the rāwī's āyah ends on there is none (`withoutEndSigns`). `PauseMode` "word" (DigitalKhatt's fit) keeps the
 *   old way: the sign put back into the text (`drawnItem`) and shaped with the word, where the font sets it.
 * - The Indo-Pak muṣḥafs' pause signs (`Pause.set`, put in by src/pausesigns.ts; `INDOPAK_PAUSE`) are set as their print sets
 *   them: low in the gap after the word, several in a column, the line kept shorter for one after its last word; and over
 *   an āyah's circle, several in a row, beside the small ع where a rukūʿ ends there and is drawn. The app's own sign stands
 *   over a circle only on the 16-line pages (the print's mīm: `withPrintSigns`), where those do.
 * - The sajdah sign (`sajdah`) is put back into its text and shaped with it as one run (`drawnItem`): a mark on the
 *   letter before it, so the word is the same glyphs as when the sign was in `text`.
 * - A "hizb" item (the ḥizb sign ۞) is its own run, before its word, with an ordinary space after it (KFGQPC's
 *   prints set it apart with a space; DigitalKhatt's text writes it glued to the word).
 * - The sajdah line: one rule over each run of consecutive `overline` words of a line, from the first word's right edge
 *   to the last one's left, `style.overline.y` font units above the baseline (DigitalKhatt's page_view.ts: 1200 up,
 *   60 thick). Drawn whatever `marks` is: it is the print's, not a reading's.
 * - `surah_header` lines: a drawn frame (the font has no header glyphs and DigitalKhatt's data no frame: its viewer
 *   draws the header with CSS): a double rule, a light ground, a cartouche, a star at each side, the sūrah's name
 *   (the view's `name`, KFGQPC's `sora_name_ar`) shaped in the page's font and centred (`style.header`);
 *   `basmalah` lines are their words, centred. A header with the basmalah in it (`text`) has that in the cartouche, and the
 *   name in one of its own at the right, as the 16-line print does.
 * - `empty` items draw nothing and take no space.
 * - Marks: a glyph whose cluster lies in a mark's `cp` range takes the rule's colour, for rules with
 *   `differs: true` only. The word's `bars` (rules that differ but placed no letter) are bars under it. No text is
 *   written under a word (the prints key their colours on their own pages, after 604): the colour carries the rule, the legend and the word card name it (the bar's
 *   `name`, from the published catalogue via `LayoutOptions.label`, src/labels.ts, is a tooltip only; no key or wajh
 *   id is ever drawn). A bar stops `style.bar.inset` px short of each end of its word, so neighbouring words' bars
 *   stand apart; a further bar on the same word is `step` px lower; a word whose ink reaches below the bars' level
 *   has them under that ink. The legend is measured cells that wrap in rows (`legendCells`; `legend: false` leaves
 *   it undrawn, still listed in `DrawList.legend`, for a page that writes it as HTML). A `farsh` word's
 *   `diff` letters (schema 5: where its text differs from Ḥafṣ's and no differing rule colours them) take the farsh
 *   colour, as the printed muṣḥafs colour the letters that differ; a `farsh` word with no `diff` (a khulf whose text
 *   here equals Ḥafṣ's, or no written text) gets a dashed bar instead. A word with `text: null` is drawn from `hafs` in
 *   the style's grey.
 * - Rukūʿ marks (`LayoutOptions.ruku`, off by default; the view's `ruku`, since schema 4, an edition mark set the same for
 *   every rāwī): after the word a mark names, a small ع over the āyah-end run that follows it (over the word's end
 *   where the rāwī's count has no end there), and in the page's outer margin (`Geometry.outer`, px; `marginSide`; with
 *   quarter words in it, `quarterCol`, the stacks keep next to the text, and one with a word beside it is smaller, `QUARTER`)
 *   a stack level with that line: the rukūʿ's number in its
 *   sūrah, a larger ع with its āyāt count in the ع's head, its number in the juzʾ (nothing where null). Marks on one
 *   line stand side by side; each stack stays inside its own line box, so marks on neighbouring lines never meet.
 *   The ع and the digits are the page font's (U+0639, U+0660-0669; it has no small high ʿayn U+08D6): scaled. Their
 *   glyphs come after all the text's (`DrawGlyph.mark: "ruku"`), and the margin lies outside the text block (the
 *   draw list's `x0` is minus what is on the left): with the marks on or off, the text's glyphs, lines, words and
 *   decorations are the same.
 * - A coloured letter takes its entry stroke too: the stroke into a letter is the previous glyph's left connector
 *   (DigitalKhatt's glyphs carry their exit stroke, kashida included), so where a letter's colour differs from the
 *   letter it joins before it, that glyph's connector (`exitEnd`, measured on its outline) is drawn again in the
 *   letter's colour (`DrawGlyph.join`, clipped), as the printed muṣḥafs colour a letter with its join: not into an
 *   alif, and a final yāʾ with its whole head (`yaHeadEnd`); the dots of the letter before keep its colour.
 * - The standalone tas-hīl dot letter (the word's `dot` ranges: tatweel + U+06EC) is
 *   shaped between ZWNJs, the tatweel not drawn, the dot scaled and centred between its neighbours' ink.
 *
 * The modules are in layout/ (types, chars, glyphs, signs, seats, sakt, word, marks, maddah, over, lines,
 * margin_marks, page); this one gives the rest of the app what it imports from them. What checks a drawn word or page
 * is the tests' (web/test/faults.ts, pause_hits.ts, madd_check.ts, marks_check.ts).
 */
export { SCHEMA, drawnItem, SAJDAH_SIGN, verseOf, drawnText, lineTop, outerSide, quarterSide, marginSide, sliceGeometry } from "./layout/types.ts";
export type { Mark, Item, Pause, PauseMode, ViewLine, FontBlock, ViewRule, PageView, RukuMark, RukuSet, DrawGlyph, Decoration, DrawLine, LegendEntry, WordBox, QuarterDrawn, RukuDrawn, DrawList, Geometry, Piece, P } from "./layout/types.ts";
export { NO_JOIN, joinColours, letterIndex } from "./layout/chars.ts";
export { exitEnd, yaHeadEnd, verticalCut, stemHead, wawHead, inkMeets } from "./layout/glyphs.ts";
export { thanksSign, SIGN_FORMS, signForms, signValues, taqlilOf, MIXED, SAKT_RULES, saktLetter, tanwinAt, overFont, overSigns, withSignForms } from "./layout/signs.ts";
export { SEAT, seatLetters, WAW_DOT, ALIF_DOT, SEAT_ZERO, YA_DOT, wawDots, HAMZAH_UNDER, SMALL_ON_SEAT, DOT_BELOW, DAGGER_IMALA, DAGGER_SHADDAH, IMALA_CLEAR, JOINED_DOT, joinedDots, KASHIDA_DRAWN, seatSmalls, HAMZAH_PLACE, fullHamzah, signsAt } from "./layout/seats.ts";
export type { SignAt } from "./layout/seats.ts";
export { SAKT, saktHit } from "./layout/sakt.ts";
export { DOT, STAND_DOT, pieces } from "./layout/word.ts";
export { BOWL_IQLAB, DOT_STACK, MARK_CLEAR, MADDAH_OWN } from "./layout/marks.ts";
export { tulShape, MADD_OVER_SUKUN, MADD_CLEARED, SMALL_CENTRED, LINE_CLEARED } from "./layout/maddah.ts";
export { SOUND_SIGN, placeSquare, OVER_SIGN, placeOver, pastPause, TANWIN_DAMM, placeDamma, LETTER_LINE, letterSpans } from "./layout/over.ts";
export { fitNatural, END_SIGNS, beforeAyahEnd, withoutEndSigns, lineRuns, naturalWidth, PAUSE_SIGN, INDOPAK_PAUSE, pauseGlyph, pauseFloor, INK_FLOOR, inkGap, LINE_END_PAUSE, sinLeft, tailRoom, placePause, widestLine } from "./layout/lines.ts";
export type { Run, Fit, FitContext, FitLine } from "./layout/lines.ts";
export { QUARTER, RUKU_COL, RUKU_BESIDE, quarterColumnFor } from "./layout/margin_marks.ts";
export { layoutPage, LEGEND, TEXT_W, legendText, legendCells, hitTest } from "./layout/page.ts";
export type { LayoutOptions } from "./layout/page.ts";
export { SHARED_LINE } from "./layout/shared.ts";
export { outlinePolys, type Pt } from "./outline.ts";
