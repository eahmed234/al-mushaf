/**
 * A page of the pack made into what is drawn, in the one order: the choice resolved, the stops put in, the madd signs, the
 * sajdahs counted, the pause signs shown, the IndoPak spelling, and the options the layout takes with it (docs/render.md
 * "From a page's pack to the view drawn"). The reader (reader.ts), the scripts that draw pages and the checks of the pages all
 * come through here, so that what is checked is what is read (test/dress.test.ts holds them to it). No DOM.
 */
import type { Script } from "./edition.ts";
import { indopakView } from "./indopak.ts";
import { marginWords, withoutHizb, type JuzQuarters } from "./juzquarters.ts";
import type { LayoutOptions, PageView } from "./layout.ts";
import type { MaddSide } from "./madd.ts";
import { maddShown, type MaddShown } from "./madd_reader.ts";
import { wholeChoice, type Catalogue } from "./options.ts";
import { pageChoice, type Choice, type Pack } from "./pack.ts";
import { signsShown, type PauseTable, type PrintSigns, type SignsShown } from "./pausesigns.ts";
import { DEFAULT_SAJDAHS, withSajdahs, type SajdahCount } from "./sajdahs.ts";
import { composed, type StopBundle, type StopOn, type StopPage, type StopRow } from "./stops.ts";
import { stopsOf, stopWords, type StopSet } from "./stopset.ts";

/** The settings a page is drawn by (src/edition.ts), with the tables they ask for. */
export interface Dressing {
  layout: string;
  script: Script;
  /** The Indo-Pak pause signs' table where they are the ones shown; null: the app's own. */
  pauses: PauseTable | null;
  /** The 16-line print's signs, where they are in: its pages have them with the app's own (src/pausesigns.ts `usesPrint`). */
  print: PrintSigns | null;
  /** Free text, which is no print's page. */
  free?: boolean;
  sajdahs?: SajdahCount;
  /** The quarters of the juzʾ where they are the divisions shown; absent or null: the Madinah print's. */
  quarters?: JuzQuarters | null;
}

// --- the choice -------------------------------------------------------------------------------------------------------------

/** A choice as this page takes it (src/options.ts `wholeChoice`, src/pack.ts `pageChoice`): what `resolve` is given. */
export const choiceOn = (pack: Pack, cat: Pick<Catalogue, "keys">, choice: Choice) => pageChoice(pack, wholeChoice(cat as Catalogue, choice));

// --- the stops --------------------------------------------------------------------------------------------------------------

/** The signs a page has in place of the text's own; null: the text's (src/pausesigns.ts `signsShown`). */
export const signsOf = (d: Pick<Dressing, "layout" | "pauses" | "print" | "free">): SignsShown | null => signsShown(d.layout, d.pauses, d.print, d.free ?? false);

/** The words of a view the setting puts a stop on, by the signs shown. */
export const stopPlaces = (view: PageView, signs: SignsShown | null, set: StopSet): string[] => stopWords(signs?.put(view) ?? view, set);

/** The stops a page is to have: the setting's, by the page's stop data, and the one the reader asked for. */
export interface StopsAsked {
  set: StopSet;
  bundle: StopBundle;
  page: StopPage;
  asked?: StopOn | null;
  /** The setting's stops the reader has read on over. */
  over?: ReadonlySet<string> | null;
  /** How a stop of the setting's is first drawn on a word; default: by its default form. */
  as?: (slot: string, row: StopRow | null) => StopOn;
}
export interface StopsDrawn {
  view: PageView;
  /** The stops drawn, by their word (the word before the page is not one of them). */
  on: ReadonlyMap<string, StopOn>;
  /** The words they redrew. */
  slots: ReadonlySet<string>;
  /** Each stopped word's text as it is read joined. */
  joined: ReadonlyMap<string, string | undefined>;
  /** A stop is drawn on the word before the page. */
  begun: boolean;
  /** Of the stops wanted, those an option of the reader's changes, by word: they are not drawn. */
  left: ReadonlyMap<string, string[]>;
}

/** `view`, a page resolved with `choice`, with the stops drawn in it. */
export function withStops(pack: Pack, choice: Choice, view: PageView, signs: SignsShown | null, { set, bundle, page, asked, over, as }: StopsAsked): StopsDrawn {
  const signed = signs ? signs.put(view) : view;
  const wanted = stopsOf(pack, signed, page, set, signs?.before(signed), as)
    .filter((x) => !over?.has(x.slot) && x.slot !== asked?.slot);
  if (asked) wanted.push(asked);
  const done = composed(pack, choice, bundle, page, wanted, asked?.slot);
  const on = done.on.filter((x) => x.slot !== page.b?.[0]);
  const text = new Map(view.lines.flatMap((l) => (l.type === "text" ? l.items : [])).flatMap((i) => (i.t === "word" ? [[i.slot, i.text ?? undefined] as const] : [])));
  return {
    view: done.view, left: done.left, begun: on.length < done.on.length,
    on: new Map(on.map((x) => [x.slot, x])),
    slots: new Set([...done.slots, ...on.map((x) => x.slot)]),
    joined: new Map(on.map((x) => [x.slot, text.get(x.slot)])),
  };
}

// --- the signs, the script, the options of the layout -------------------------------------------------------------------------

/** The madd signs put in `view` where `side` says, the words with a stop drawn read as stopped on. */
export const withMadd = (view: PageView, side: MaddSide, stops?: Pick<StopsDrawn, "on"> | null): MaddShown => maddShown(view, side, new Set(stops?.on.keys()));

/** The page's words with the sajdahs of the count chosen, and nothing else done to them: what the text layer says. */
export const counted = (view: PageView, d: Pick<Dressing, "sajdahs">): PageView => withSajdahs(view, d.sajdahs ?? DEFAULT_SAJDAHS);

/** What a page is dressed from: the words beside it (its pack's `before` and `after`), the stops drawn on it, and the page
 *  with its madd signs (`withMadd`), or, for a check that draws none, the view alone. */
export type Undressed = { pack: Pick<Pack, "before" | "after">; stops?: Pick<StopsDrawn, "joined" | "begun"> | null } &
  ({ madd: MaddShown; view?: undefined } | { madd?: undefined; view: PageView });

/** The view the layout is given: the sajdahs counted, the pause signs shown, and in the IndoPak script its spelling, which
 *  goes by both and by the words beside the page. */
export function dress({ pack, stops, madd, view }: Undressed, d: Dressing): PageView {
  const marked = counted(madd ? madd.view : view, d), own = d.quarters ? withoutHizb(marked) : marked;
  const signs = signsOf(d), v = signs ? signs.put(own) : own;
  if (d.script !== "indopak") return v;
  const { before, after } = pack;
  return indopakView(v, { before, after, beforeSigns: signs?.before(v), stops: stops?.joined, begun: stops?.begun, lengths: !!madd });
}

/** The options the layout takes with the dressed view: the margin's words and the madd signs'. */
export const layoutOptions = (madd: MaddShown | null, d: Pick<Dressing, "quarters">): Partial<LayoutOptions> =>
  ({ ...(d.quarters ? { quarterWords: marginWords(d.quarters) } : {}), ...madd?.layout });
