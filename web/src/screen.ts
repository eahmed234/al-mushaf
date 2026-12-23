/** Which layout a screen gets. A phone: the page alone, the bars summoned by a tap, sheets from the bottom; upright by its
 *  width, on its side by its height and its touch screen (a low window with a mouse is not one, nor a tablet whose
 *  keyboard is up: hence the width there too). Anything else has the bar, and from 961 px the panel beside the page.
 *  index.html's media queries are these two, word for word (test/screen.test.ts). */
export const PHONE = "(max-width: 719.98px), (max-width: 960px) and (max-height: 479.98px) and (pointer: coarse)";
export const WIDE = "(min-width: 960.02px), (min-width: 720px) and (min-height: 480px), (min-width: 720px) and (pointer: fine), (min-width: 720px) and (pointer: none)";
