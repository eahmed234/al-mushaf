/** What the first opening shows in the margin (src/tour.ts has its states, demo.ts moves it). A button's `data-tour` is
 *  what it does. */
import { isArabic, LANG_NAMES, num, t } from "./i18n.ts";
import { stepNumber, type Says, type Step, type Tour, type TourKey } from "./tour.ts";

const cap = (s: string) => s.charAt(0).toLocaleUpperCase() + s.slice(1);
const heading = (text: string, cls = "") => `<h2 tabindex="-1"${cls ? ` class="${cls}"` : ""}>${text}</h2>`;
const next = (label: string, hidden = false) => `<div class="tfoot"><button class="tbtn" data-tour="next"${hidden ? ` style="visibility:hidden"` : ""}>${label}</button></div>`;

/** "{n} of 4", its four marks, and Skip. */
function bar(at: Step): string {
  const n = stepNumber(at);
  return `<div class="st"><span class="sn">${t("{0} of 4", num(n))}</span><span class="pips" aria-hidden="true">` +
    Array.from({ length: 4 }, (_, i) => `<i${i < n ? ` class="on"` : ""}></i>`).join("") +
    `</span><button class="link" data-tour="skip">${t("Skip")}</button></div>`;
}
const step = (at: Step, body: string, foot: string) => `${bar(at)}<div class="tbody">${body}</div>${foot}`;

/** The interface's two languages, each by its own name: the first thing of the first step, so that it is found by whoever
 *  cannot read the rest. */
const languages = () => `<div class="pick" role="group" aria-label="${t("Language")}">` + (["en", "ar"] as const).map((l) =>
  `<button data-lang="${l}" lang="${l}" aria-pressed="${isArabic() === (l === "ar")}">${LANG_NAMES[l]}</button>`).join("") + "</div>";
/** Step 1: `table`, the reader tab's own, and the one he has chosen. */
export const readerStep = (table: string, name: string, first: string): string =>
  step("reader", `${languages()}${heading(t("Whose reading do you read?"))}<p class="sub2">${t("Not sure? Start with {0}.", first)}</p><div class="ttable">${table}</div>`,
    next(t("Read with {0}", name)));

/** Step 2: the word ringed on the page. The second button is for the keyboard and a screen reader. */
export const wordStep = (who: string, mono: boolean): string =>
  step("word", `${heading(t("Tap the marked word."))}` +
    `<p>${mono ? t("A line under a letter shows where one of the reader’s rules applies. Any word can be tapped, marked or not.")
      : t("Colour shows a letter where one of the reader’s rules applies. Any word can be tapped, coloured or not.")}</p>` +
    `<p class="m">${t("These steps use {0}, who has choices on this page. Your own reader opens at the end.", who)}</p>` +
    `<button class="sr-only keyonly" data-tour="word">${t("Open the marked word")}</button>`, "");

/** Step 2, the word tapped: the card's own head (`words`) and rulings (`rules`). */
export const answerStep = (words: string, rules: string[]): string =>
  step("answer", `${heading(t("The word answers."), "sr-only")}<div class="cw">${words}</div><ul>${rules.join("")}</ul>` +
    `<p class="tnote">${t("The word in this reading, in Ḥafṣ, and the verse that rules it. The page stays where it is.")}</p>`, next(t("Next")));

/** What step 3 says of the last press (`name`: a way, as the interface's language has it; `ways`: of the second of its
 *  two, whose first way is what step 3 asks for). */
export function saysText(s: Says, name: (key: TourKey, w: string) => string, who: string, ask: string): { h: string; p: string } {
  if (s.kind === "start") return { h: t("Now press {0}.", ask), p: t("{0} reads this alif two ways, so the choice is yours.", who) };
  const w = name(s.key, s.w);
  if (s.kind === "followed") {
    const from = name(s.other, s.from), to = name(s.other, s.to);
    return s.other === "badal"
      ? { h: t("The badal followed."), p: t("{0} is not read with {1}, so the badal moved to {2}, and the page was set again.", cap(from), w, to) }
      : { h: t("The alif followed."), p: t("{0} is not read with {1}, so the alif moved to {2}, and the page was set again.", cap(w), from, to) };
  }
  if (s.kind === "both" && s.key === "badal")
    return { h: t("{0} goes with both.", cap(w)), p: t("With {0} the alif is read either way, so nothing else had to move.", w) };
  return { h: t("Nothing else had to move."), p: s.kind === "kept" ? t("{0} is read with {1}, so it stayed.", cap(w), name(s.other, s.to)) : "" };
}

/** Step 3: what it says, and the panel's own two rows. */
export const choiceStep = (says: { h: string; p: string }, rows: string, tour: Tour): string =>
  step("choice", `${heading(says.h)}<p class="says">${says.p}</p><div class="trows">${rows}</div>`, next(t("Next"), !tour.pressed));

/** Step 4: `differ`, the words the two read differently on this page; `seals`, the two readers', in order. */
export const twoStep = (names: [string, string], seals: [string, string], differ: number | null, other: boolean): string =>
  step("two", `${heading(t("Press {0}, then {1} again.", names[1], names[0]))}` +
    `<p>${differ === null ? "" : `${t("{0} words differ on this page", num(differ))}. `}${t("The lines do not move, so your eye finds them.")}</p>` +
    `<div class="tswitch" role="radiogroup" aria-label="${t("Which reading to show")}">` +
    names.map((n, i) => `<button role="radio" aria-checked="${(i === 1) === other}" tabindex="${(i === 1) === other ? 0 : -1}" data-tour="${i ? "other" : "mine"}">${seals[i]}<span>${n}</span></button>`).join("") +
    `</div>`, next(t("Next")));

const icon = (d: string) => `<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
/** The last screen. `column`: the margin is beside the page (a computer), so the words are a computer's. */
export function doneStep(column: boolean): string {
  const rows: [string, string, string][] = [
    ['<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="8.5" stroke-dasharray="2 3"/>', t("Tap a word"), t("its reading, its rules and their verse")],
    column ? ['<path d="M20 12H4M9 7l-5 5 5 5"/>', t("Press an arrow key"), t("turn the page")]
      : ['<path d="M20 12H4M9 7l-5 5 5 5"/>', t("Swipe the page"), t("or tap its edge, to turn it")],
    column ? ['<path d="M4 5h16v14H4zM15 5v14"/>', t("Use the tabs beside the page"), t("reader, choices, go to, page")]
      : ['<path d="M4 5h16v14H4zM4 15h16"/>', t("Tap the line at the foot"), t("reader, choices, go to, page")],
    ['<path d="M12 5v14M5 12h14"/>', t("Compare with another reader"), t("under the readers’ names, in the reader tab")],
  ];
  return `<div class="tbanner"><svg viewBox="6 11 73 77" aria-hidden="true"><path fill-rule="evenodd" d="M35 33A22 22 0 0 1 79 33C79 64 57 84 12 88L6 72C34 71 53 65 61.5 54.8A22 22 0 0 1 35 33ZM57 23.5L47.5 33L57 42.5L66.5 33Z"/></svg></div>` +
    `<div class="tbody">${heading(t("That is all of it."))}<ul class="tips">` +
    rows.map(([d, h, p]) => `<li>${icon(d)}<span><b>${h}</b><span>${p}</span></span></li>`).join("") +
    `</ul></div><div class="tfoot"><button class="tbtn" data-tour="finish">${t("Open the muṣḥaf")}</button></div>`;
}
