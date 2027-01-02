# The published readings

For whoever builds a client of the readings: the apps, which wrap the web renderer (`web/src/`) and take newer data from
the site at runtime ([decisions.md](decisions.md), Rendering, "Mobile apps wrap the web renderer"), or another one. This
page says what is published, how a page is put together from it, how to tell what changed, and what a client must keep.
The files' types and the code that puts a page together are `web/src/readings.ts`; the app's own sync (`web/src/store.ts`,
entered through `web/src/app.ts`) is described in [render.md](render.md#the-app-entry).

The data is a set of static files on the site, taken from `https://al-mushaf.pages.dev` and not from the site's other address
([deploy.md](deploy.md)). There is no API and no login. A deploy of
the site is how a correction to the readings reaches the apps; the app is not rebuilt for it. The site's own reader reads
the same files.

## What is published

Everything sits under one folder per schema, today `data/v6/`:

```
data/v6/index.json                               every file there is: fetch it first
data/v6/text/NN.{hash16}.json                    the words of a part of the muṣḥaf, all twenty ruwāt
data/v6/stop/NN.{hash16}.json                    the stops on the words of the same part
data/v6/pages/{layout}/PPP.{hash16}.json         a layout's pages, 32 a file (PPP: the first)
data/v6/options/{layout}/{rawi}.{hash16}.json    the options catalogue of one rāwī in one layout
data/v6/more/shawahid.{hash16}.json              the verses that give the rulings
data/v6/more/search.{hash16}.json                the words to search
```

A layout is `madinah15` (the Madinah print, 604 pages), `indopak13`, `indopak16` or `indopak15` ("The other page layouts", below). A
part is the words of eight pages of the Madinah print: there are 76.

A word is read the same whatever page it is printed on, and most words are read the same by most of the twenty. So the
words are published once, for every layout and every rāwī together: each different way a word is read stands once, and
each rāwī has a number into them for every word. A layout adds only where its lines break and what its page edges
change. The files are cut by stretches of text, so more wujūh make files bigger, not more numerous.

The tree is 319 files, 51 MB, under 6 MB compressed (2026-12-28), and the index about 15 KB compressed. Cloudflare Pages
allows 20,000 files a site and 25 MiB a file (its limits page, read 2026-12-22).

`hash16` is the first 16 hex digits of the file's sha256. A file whose bytes change gets a new name; a file whose bytes
do not change keeps its name from one deploy to the next, whatever else was rebuilt. Never build a file name yourself:
take it from the index. The site sends every file but the index with `Cache-Control: public, max-age=31536000,
immutable`, so any cache may keep it for good; the index is revalidated on every request.

## The ids of readings

A reading's id is a rāwī's (`hafs`), or a rāwī's and a set of ṭuruq after a hyphen (`hafs-tayyibah`: Ḥafṣ by the ways of al-Ṭayyibah).
No rāwī's own id has a hyphen. The bare id is the reading by al-Shāṭibiyyah or the Durrah, and stays so.

A client that meets an id it does not have (in a link, a bookmark, a copy brought in, the place it was left at) takes what stands before
the hyphen: it opens that rāwī's own reading, leaves the link's choices out (they are another reading's), and keeps what is stored under
the id as it is, for the client that has it. `rawiOf` and `readingFor` in `web/src/ruwat.ts`.

`data/v6/` holds the twenty and no other reading. What is read by other ways is published apart from it, so that a client that
does not ask for it neither fetches nor stores it.

## The readings beside the twenty

`data/v6-ways/` is a tree of the same form, cut and checked by the same code: its own `index.json`, with only those readings
under `ruwat`, the same content-named files (`text/`, `stop/`, `pages/{layout}/`, `options/{layout}/{id}`, `more/shawahid`; no
search, which is the twenty's) and

```json
"readings": [{"id": "hafs-tayyibah", "of": "hafs", "experimental": true,
              "name": {"en": "al-Ṭayyibah", "ar": "…"}, "base": {"en": "al-Shāṭibiyyah", "ar": "…"}}]
```

`of`: the rāwī whose numbering, sajdahs, ḥizb quarters and seal it takes; `name`: the ways; `base`: what his own reading is
by. The list is `BESIDE` in `web/src/ruwat.ts`, held equal to the engine's (`engine/src/rawi.rs`); the publish fails on a
build that lacks one of them or has another. About 9 MB. The web app reads it only for a reader who turns
it on ([render.md](render.md#settings)); the mobile apps read it from the site and store nothing of it.

## The index

`data/v6/index.json` (`DataIndex` in `web/src/readings.ts`):

```json
{"schema": 6, "build": {"commit": "0000000000", "date": "2026-01-01", "version": "6.0.0"},
 "font": {"file": "hb-madina.otf", "sha256": "…", "map": {"U+0652": "U+06DF", "…": "…"}},
 "ruku": {"set": "indopak13", "file": "ruku_indopak13.json"},
 "alifs": {"qasr": 1, "tawassut": 2, "tul": 3, "ishba": 3},
 "ruwat": {"warsh": {"ayah_count": "madani2", "signs": {"file": "kfgqpc/official/warsh-3.0.zip", "own": true}}, "…": {}},
 "parts": [{"words": 1000,
            "text": {"file": "text/00.0123456789abcdef.json", "sha256": "…", "bytes": 100000},
            "stop": {"file": "stop/00.0123456789abcdef.json", "sha256": "…", "bytes": 100000}}, "…"],
 "layouts": {"madinah15": {
     "pages": [{"file": "pages/madinah15/001.0123456789abcdef.json", "sha256": "…", "bytes": 100000, "pages": [1, 32]}, "…"],
     "options": {"warsh": {"file": "options/madinah15/warsh.0123456789abcdef.json", "sha256": "…", "bytes": 100000}, "…": {}}},
   "…": {}},
 "more": {"shawahid": {"file": "more/shawahid.0123456789abcdef.json", "sha256": "…", "bytes": 100000}, "search": {"…": ""}}}
```

- `build` (optional): the commit and the day (UTC) of the publish, and `"dirty": true` when the inputs had uncommitted
  edits (`web/scripts/site_files.ts buildStamp`); and `version`, which only a published index has ("The version" below). The
  site shows it in the Settings tab, so a report can name the data
  the reader saw. A client that compares indexes leaves it out: it changes every day and says nothing about the files.
- `font`, `ruku`, `alifs` and `ruwat` are what every page view says, so no page file repeats them ([render.md
  §3](render.md#3-the-page-view-schema-5); `alifs` in "Madd data" below).
- `parts`: in the order of the muṣḥaf. `words` is how many words the part has.
- `layouts`: each layout's page files, each with its first and last page (every page between them is in it), and the
  options catalogue of each rāwī over that layout's pages.
- `more.search` is absent from a tree published without the search's source.
- `file` is relative to the index's folder. `sha256` and `bytes` are those of the file exactly as served.

One index names every file of every layout and rāwī, the stops, signs and verses with them, so no two of them can be of
different builds.

## The files

A **slot** is a word's id in Ḥafṣ's text (`sūrah:āyah:word`). A **word item** is that of a page view in pack form
([render.md §3 and §4](render.md#4-reading-packs-and-the-options-catalogue)).

### `text/NN`: the words of a part

`{schema, slots, rules, keys, madds, words, ruwat}`.

- `slots`: the part's words in order, as runs `[slot, n]`: that word and the `n` − 1 after it by word number in its āyah.
- `words`: each different way a word is read, once: `[item]`, `[item, vary]` or `[item, vary, madd]`. What is left off the
  end is not there; `vary` is 0 where `madd` follows and the word has no option.
  - `item` is the word item without its `slot`, and without `t` where `t` is `word`. Its `rules` are numbers into the
    file's `rules`. A rule named in `marks`, `bars` or `notes` is a number `k` (the word's own rule `k`, `slot#k` in a
    pack), `"N#k"` (the word `N` words on, or back where `N` is negative) or `"slot#k"` in full.
  - `vary` is `[keys, table]`: `keys` are numbers into the file's `keys`, the options the word depends on, in the order of
    their names; `table` is `{"i.j…": item}`, by the wajh of each of those options, each item in the same short form.
  - `madd` is `{text: [[rule, madd, from, to], …]}`, by the word's text ("Madd data"): `rule` the place of a rule among
    the word's own, or null; `madd` a number into `madds` (`[cat, wajh]`); `from`, `to` the code points of the letter the
    sign sits on, left off where there is none.
- `ruwat[rāwī]`: `w`, for each word of `slots` a number into `words`, -1 where he has no such word; `ends`, flat pairs
  `[word, number]`, the word of `slots` each of his āyāt ends after and its number; `hizb`, the words a ḥizb sign stands
  before.

### `stop/NN`: the stops on a part's words

`{schema, names, keys, ways, rules, items, rows, ruwat}`. What a row says is under "Stop data".

- `names`: `labels`, `rule_names`, `starts`, `by_names`, `ends`, `way_labels` and `why`, as a `StopBundle` has them.
- `items`: what a stop changes of a word item, in the short form above, with numbers into this file's `rules`.
- `rows`: a `StopRow`, with each `{slot: item}` map written as a flat list `[word, item, …]`: `word` is how many words the
  redrawn one is from the stopped one, or its slot where it is in another part, and `item` a number into `items`. `k`
  numbers into `keys`, `w` and `l` into `ways`.
- `ruwat[rāwī]`: for each word of the part's `slots` (in its text file) a number into `rows`, -1 for none.

### `pages/{layout}/PPP`: a layout's pages

`{schema, layout, keys, judged, pages}`.

- `keys`: `[[name, [wajh, …], kind], …]`, the options of the file's pages as a pack has them.
- `judged`: `[{tied, as_base, constraints}]`, a pack's three.
- `pages["19"]`: `{at, words, lines, ruku, ruwat}`.
  - `at`, `words`: the page's words are `words` words from word `at[1]` of part `at[0]`, going on into the next part.
  - `lines`: the page view's lines, but `items` on a text line is how many of the words it holds.
  - `ruku`: the page view's `ruku.marks`.
  - `ruwat[rāwī]`: `[keys, judged, own?]`: numbers into `keys` in the order of the pack's own, a number into `judged`, and
    what the parts do not say of this page.
- `own`: `{before?, after?, fix?, stops?}`.
  - `before`, `after`: the pack's, where they are not what the part gives; null for none.
  - `fix`: `{slot: [item, vary, madd]}`, the words a page reads otherwise than its part (at its edges): the whole item,
    `[option names, table of whole items]`, and the madd places by text; null for one as in the part, 0 for none.
  - `stops`: `{rows?: {slot: row | null}, b?: [slot, row] | null, m?}`, the page's stops that are not the part's. These
    rows hold the items themselves; their `k`, `w` and `l` number into the tables of the stop file of the page's first part.

### `options/{layout}/{rawi}` and `more/`

`options/` holds one catalogue per rāwī and layout: the keys a reader can switch, their wujūh and labels, and the taḥrīr
constraints over the whole muṣḥaf ([render.md §4](render.md#4-reading-packs-and-the-options-catalogue)). A catalogue also
holds `relations`, the rows of the whole reading ([usul-model.md §5.5](usul-model.md#55-the-relation)). `more/shawahid` is
described under "The shawāhid file"; `more/search` (`web/src/search.ts`) is every āyah's words in plain spelling, for
Go to's search.

## A page from the files

`Readings` (`web/src/readings.ts`) takes the index, a layout and a way to read a file by its name. `page(rawi, n)` gives
`{pack, side}`: the page's pack and where its madd signs sit (`MaddSide`). The steps:

1. Fetch the index, once.
2. Fetch the layout's page file whose range holds the page, and the rāwī's catalogue.
3. Fetch the text files of the parts the page's words are in (`at`, `words`, and each part's `words`): one or two.
4. Walk the page's words, each text line taking `items` of them. A word whose number in `w` is -1 gives nothing. Else:
   a ḥizb item `{t: "hizb", slot, text: U+06DE}` before it where `hizb` names it; the word item (`fix`'s, else the one of
   `words`, its `t` and `slot` put back and its rules in full), its entry of the pack's `var` and its madd places
   likewise; and after it, where `ends` names it, `{t: "ayah", n, slot, text}`, `text` being U+06DD and `n` in
   Arabic-Indic digits.
5. The pack's `keys` are the rāwī's `keys` of the page; a `var` entry names its options by their places among them, in
   ascending order, and its table's keys are reordered with them.
6. The view is `{schema: 5, rawi, layout, page, ref, ayah_count, font, signs, ruku, lines}`, `ref` the first and last
   slot of the page that is not `added`; the pack is `{page, rawi, keys, tied, as_base, constraints, view, var, before?,
   after?}`, and `side` is `{alifs, places}`.

From there the pack is resolved and drawn as `web/src/pack.ts` and the renderer do ([render.md
§4](render.md#4-reading-packs-and-the-options-catalogue)): `resolve(pack, choice)` gives the page view, `layoutPage` and
`toSVG` / `toCanvas` draw it, `options.ts` checks a choice against the catalogue. The font (`hb-madina.otf`) belongs to
the renderer and ships with it.

**The stops of a page** (`Readings.stops(pack)`) need the stop files of the same parts. A word's row is `own.stops.rows`'s
where it has one, else `rows[ruwat[rāwī][word]]`; its flat lists become `{slot: item}` maps, without the words that are
not on the page. On a page over two parts the second's `keys` and `ways` follow the first's, and the numbers of its rows
are moved on. `b` is `own.stops.b`, else the word before the page's first in its sūrah and part that the rāwī has, with
its row's `f` alone; `m` is `own.stops.m`. The result is a `StopBundle` of that page alone ("Stop data").

The web reader asks for a page's words along with the catalogue, asks for each file once, and forgets a failure, so that
asking again tries again. Once a page is drawn it fetches, when idle, the text files of the words after and before those
of the page (`web/src/prefetch.ts`), unless the reader asks to save data; the app fetches nothing ahead.

**What a page carries beside its view.** `before` and `after` (strings, `Pack` in `engine/src/pack.rs`) are the text of
the word read just before the page's first and just after its last, as the default reads it, with its pause sign and no
sajdah sign. Each is there only where that word is of the same āyah in the rāwī's own numbering (the page begins or ends
inside an āyah: a few pages of the Madinah print, several hundred of the IndoPak print), so that a client can write the
page's edges by rules that look at the next word. Neither is in the view: the page does not show that word. Where a page
file gives none of its own, it is the nearest word the rāwī has on that side in the same part and sūrah, unless one of
his āyāt ends between.

A rule of a word that is not on the page (`off_page`, with its own `slot`) is carried by a word that is (`packed`): one
of a word before the page by the page's first word, ahead of that word's own; one of a word after it, where the page
ends inside an āyah, by the page's last word, after that word's own. It is no rule of the word that carries it: a client
that numbers a word's rules (the madd data below) numbers its own alone.

A catalogue's `binds` keep their meaning beside its `relations`. A client that does not know `relations` refuses what
some built page refuses, and so allows the few selections of Warsh that the whole reading refuses through a row whose
keys never meet on a page. A client that knows the field refuses those too.

**The ways of a reading.** The catalogue of a reading that has ways (`hafs-tayyibah`) has them in `relations.ways`; the twenty's have no
such field.

```json
{"id": "ways:hafs-tayyibah",
 "over": [{"key": "munfasil"}, {"key": "sakt_al", "also": ["sakt_mafsul"]}, "…"],
 "ways": [{"id": "…", "name": "the book", "via": "the chain", "cite": ["rawd 155"], "gives": [["tawassut"], ["none"], "…"]}, "…"],
 "silent": [[3, 7]]}
```

`gives` is in the order of `over`. A key of `over` is a key of the catalogue, and one in `also` takes the option's values with it. A
choice, with the keys not chosen at their defaults, stands where one way has every value of it in its `gives`. `silent` holds
(place in `over`, place in `ways`) where no page says what the way gives: its `gives` has the default there. `validity.json` has cases for
a client's judge under the reading's `ways`: each choice with the keys that cannot stand together, none where it stands; `what` says how they
are chosen.

## Syncing

1. **Fetch `data/v6/index.json`.** The site serves it with `Cache-Control: max-age=0, must-revalidate` and an ETag, so
   revalidating it costs almost nothing when nothing changed. From inside a web view, let the web view's cache do that
   (`fetch(url, {cache: "no-cache"})`) or use the shell's native HTTP: a `fetch` that sets `If-None-Match` itself fails
   across origins (the site answers the preflight with 405), and the ETag header is not readable from a cross-origin
   `fetch`.
2. **Compare it, without `build`, with the index the client last finished syncing.** The same: nothing to do.
3. **Download every file of the new index that the client does not hold** (by name: names carry the hash) and check its
   byte count and sha256 against the entry. A file that fails is never stored.
4. **If a file is missing (404) or stays wrong**, the site was deployed after the index was fetched (a deploy replaces
   every file at once, and the old names are gone). Start again from step 1. Give up after two or three tries and keep
   what the client has.
5. **Switch only when everything is in.** Keep reading the old files until every file of the new index is downloaded and
   checked; then store the new index as current and delete the files it no longer lists. The switch is one for all
   layouts and rāwīs: a page file and a catalogue from two deploys must not be used together, the catalogue's constraints
   being worked out from all of that build's pages.

A first install is the same steps with an empty store; the whole tree is the most a sync can fetch. An app that carries a
copy of the files for offline use ships them with the index they came from, and syncs from there.

## What the app stores

- The index it last finished syncing (the current one).
- The files that index lists and the app does not carry, under the names the index gives them.
- The reader's choices, per rāwī: `{key: wajh}`, as the web stores them. After a sync a stored choice can name a wajh
  the new catalogue no longer offers, or one that no longer stands beside another; the web keeps what can stand and says
  in one line what it left out (`settle.ts` `admit`). Keep the choices; do not reset them on a sync.

## The schema

The `6` in `data/v6/` is `DATA_SCHEMA` in `web/src/readings.ts`; the index and the text, stop and page files carry it as
`schema`. An app is built for one schema and only ever reads that schema's folder: an app built for 6 asks for
`data/v6/index.json` whatever the site has moved on to.

The formats inside have their own numbers: a page view and a pack are schema 5 (`SCHEMA` in `engine/src/pack.rs`,
`PACK_SCHEMA` in `web/src/pack.ts`), which the catalogues carry; the engine's stop and madd data are 1. The publish fails
on a build of another (`BUILT` in `web/scripts/shelve.ts`; `web/test/data_tree.test.ts` holds it to the engine).

**Never changes within a schema:** the folder layout, the index's fields and their meaning, the form of the files, how a
page is put together from them, and every field the resolver or the renderer reads in a page view or a catalogue (its
name, type and meaning). Removing or renaming such a field, or changing what it means (as page view schema 5 changed what
`farsh` on a word means), is a new schema.

**Can change without a new schema:** the content (any reading, cite, constraint, label, any page's view), the number of
parts and page files and the pages each holds (take them from the index), new ruwāt, layouts, keys and wujūh, and new
fields that an older client can ignore.

**A new schema** (say 7) is published in its own folder, `data/v7/`, with its own index. A new build of the app reads
it; an app built for 6 keeps reading `data/v6/` for as long as the site publishes it. If `data/v6/index.json` answers
404, schema 6 has been retired: keep using what is stored and ask the reader to update the app.

Until the app is stable, an old schema is removed from the site when a new one is published (decisions.md, "An old schema is
removed"): `pack/v5/`, the one before this, answers 404.

## The version

The published readings have a version of their own, apart from the app's (`version` in `mobile/package.json`), as they reach an
installed app without a new build of it. It is MAJOR.MINOR.PATCH, in the index (`build.version`), in the Settings tab and in the
git tag `data-vMAJOR.MINOR.PATCH`:

- **MAJOR** is the schema. An app reads its own and no other, so a new one needs a new build of the app.
- **MINOR** goes up when a file of the words, the stops or the options changed: what is read, or what may be chosen, may be
  another. (A name or a page cited in those files raises it too: the files do not tell the two apart.)
- **PATCH** goes up when only the page layouts, the verses of the poems, the search or the index itself changed.

Nobody writes the number. The `deploy` job compares the index it is about to publish with the live one and takes the next
number after the highest that is tagged or live (`web/scripts/readings_version.ts`); the same files keep theirs, whatever commit
built them. A build that is not published has none, and Settings shows its schema and commit alone. The tree of the readings
beside the twenty has no version yet. A client does not compare versions to know whether there is an update: it compares the
files ("Syncing").

## Stop data

A reader can tap any word and stop on it (decisions.md, "Stops" and "Stops, the details"): the word is redrawn in its
stop form and the next word as a fresh start; where the rāwī has a choice at the stop, the choices are listed and only
the chosen one is drawn. A page pack holds the stop only on a sūrah's last word, so the stops are apart from the pages.
The engine writes them, `build/stop/{layout}/{rawi}/{bundle}.json` (schema 1, eight pages a bundle, as the packs); the
publish turns these into the `stop/` files and what the page files keep of their own; and `Readings.stops` gives back the
stops of one page as a `StopBundle`, which is what the reader works with.

A `StopBundle` (`web/src/stops.ts`) holds `labels` (each stop label's Arabic and English names, from the
`hamz_waqf` table of data/labels.yaml; a label `a+b` joins its parts'), `rule_names` ("Rule names" below), `ends` (the card's words for each kind of word
end, with the pages they rest on), `items` (the changed word items, each a delta against the pack page's item: fields
replaced, `null` for a field taken out), `starts` (the names of the ways to start on a
word, where a row has any), `keys` (`[key, wujūh]` the stop reads, such
as `madd_arid`) and `pages`. A page is `{stops: {slot: {f: [[label, cites, {slot: item index} | null]], d?, k?,
s?, e?, w?, n?, r?}}, b?, m?}`, a row for every word of the page:

- `base`, in the engine's file alone: the first 16 hex digits of the sha256 of the page pack's default view in canonical
  JSON. The publish compares it with the pack page of the same build and fails on a mismatch (`baseProblems` in
  `web/scripts/built.ts`). The published files have none: one index names them all, so a page and its stops are never of
  two builds.
- `f`: the stop forms in the engine's order (`Mushaf.choices(..., stop=True)["waqf"]`), `null` where the engine refuses
  that form with the page's other wujūh; `d` the default (the form `Mushaf.read` gives with no label; 0 if absent);
  `k` the stop's own keys (indices into `keys`): their default wajh is the one the forms were read with.
- `s`: keys, by name, that the pack has on a redrawn word and that move nothing the stop redraws (`Plan::still` in
  `engine/src/stops/plan.rs`): the stop was read at each value of the key, by every form and every start, and every redrawn word
  was the same. Khalaf's `sakt_mafsul` where the naql takes the sakt off the word before. A stop that `m` names has none: `m`
  is read by the defaults alone. Optional: without it no key is passed over.
- `e`: for a word with one unnamed form, how its end is read at a stop, the writing being the same (`End::of` in
  `engine/src/stops/reads.rs`, from the engine's stopped word decoded into its segments): `taa` (the tāʾ marbūṭah read as a hāʾ with
  sukūn; wafi 177), `tanwin_fath` (the tanwīn read as an alif; muradi 42-43), `tanwin` (a tanwīn of ḍamm or kasr
  dropped with its vowel; muradi 42-43, wafi 173-174), `vowel` (the last vowel dropped; wafi 173-174, 176), `sakin`
  (already sākin; wafi 176), `same` (a madd letter or a written small letter at the end: no page read settles more,
  and the card says only that the writing stays the same).
- `w`: per form of `f`, an index into the bundle's `ways` or `null`: how the last letter is read, said on the card and
  never drawn. A `ways` entry is `[ways, more, why, cites]` (`Ways` in `engine/src/ends.rs`, by `Mushaf.stop_ways`):
  `ways` the pairs `[end, length | null]` in the engine's order, the first the default (`end`: `sukun`, `ishmam`,
  `rawm`; `length`: `qasr`, `tawassut`, `ishba` of the madd or līn letter before it); `more` the pairs only the second
  madhhab of the pronoun's hāʾ allows; `why` a key of the bundle's `why` (the words of an exception: hāʾ al-taʾnīth,
  the mīm of the plural, a vowel not the word's own, yawmaʾidhin, the pronoun's hāʾ). `way_labels` names the ends and
  lengths (the tables `rawm_ishmam` and `madd_arid` of data/labels.yaml). `w` is absent where there is nothing to say:
  a last letter sākin or a madd letter in waṣl, a lone fatḥah, a stop the books write with other letters, a hamzah at
  whose stop Ḥamzah or Hishām has forms of his own. The ways are no choice key, so no pack tabulates them; the default
  options' lengths are listed; by Warsh's badal, see `l`. These fields are optional: a client that does not know them ignores them, and `stopWays` of a
  bundle without them is null.
- `l`: where the letter before the last is a badal with lengths to choose from (Warsh's), `[key, [[length, i], …]]`: the ways
  (an index into `ways`) by each length of that option, read in place of `w` by a client that knows the reader's choice
  (`waysAt` in `web/src/stops.ts`). With another length than the default the stop is not drawn (below), and the card says how the end
  is read all the same. Optional, as `w` is.

- `n`: only where the ways to start on the next word have names (`engine/src/starts.rs`): `[[label, cites, {slot: item
  index}]]`, the default first. `f` draws the default, so its map is empty; another's items go over the form's.
- `o`: only on a word with an option that a stop alone reads, so that no page has a key of it (al-Kisāʾī's letter before
  hāʾ al-taʾnīth; `drawn_at_stop` in `engine/src/keys.rs`): `[key, [[wajh, cites, {slot: item index}]]]`, the default
  first. `f` draws the default, so its map is empty; another's items go over the form's. One value means there is no choice
  on this word: `imala_ha_tanith`, which both madhhabs tilt, against `imala_ha_tanith_all`, on which they differ. The names
  are the bundle's `by_names` ({key: {wajh: {ar, en}}}). Such a key is not in `k`: the stop is drawn whatever its value.
- `j`: `true` only on a word with another reading that is read joined only (Warsh's ibdāl of أرأيت: `joined_only` in
  `data/statements/waqf_rasm.yaml`): where the reader chose that one, a client draws the stop with the page's default item
  of the word, which is how the forms were read.
- `r`: only where the reader starts again elsewhere than at the next word (`Mushaf.resumes`): by form, `null` or `[slot,
  text or null, cites]`, `text` the rest of the word where he starts inside it. That form redraws no next word.

- `b`, of the page: `[slot, row]`, the word before the page's first in its sūrah, and the stop on it as far as the page has it: the
  fresh start on the page's first word.
- `m`, of the page: `[[slot, slot, {slot: item index}]]`, two words near each other and how the words after the first, up to the second,
  are with a stop on both (111:4:1 for Khalaf, begun on and stopped on), where neither stop alone draws them so; by their default forms.

A client that does not know `n`, `o`, `r`, `b`, `m` and `j` draws the default start and value and one stop at a time.

**Many stops on a page.** Each word is redrawn by the last stop before it or by the next one, itself included, and by no other. Where one of
the two redraws it, that one's item is taken; where both do, the item of `m`; where neither, the page's own. `composed` in
`web/src/stops.ts` and `together` in `engine/src/stops/format.rs` put a page together by this same rule, and the build reads every page
of every rāwī so (below). With other forms than the default, `m` says nothing: the stop the reader asked for is drawn and
the one near it is left joined.

What it is read from (`engine/src/stops/`): the engine reads the words before the stopped word with the stop on it,
and the words from the next word on as a fresh start, two words each way (a shorter window misses changes two words
on; the build holds them against whole passages, below). The passage after a stop ends as the page does near a sūrah's
end: where the page goes on after the sūrah, its last word is read joined to the next, else stopped. A passage cut
inside an āyah is a word reference (`Ref::words` in `span.rs`). The words are put into the page as the pack reads it
(`page.rs`; `packed` in `pack.rs`), and the items that differ from the pack page are kept. On the stopped word the rules
the engine keeps there only as writing (`AtStop::Writing` in `keys.rs`: the munfaṣil, the ṣilah of a hāʾ) are taken out with their
bars and marks (`writing_only`; docs/render.md, "Stop here"), but for a munfaṣil whose hamzah is in the word and is left by the
form (`Unread::met`), and so is every rule that speaks of a hamzah the stop form
changes, as it is read in waṣl (`hamzah_rules`): the form's hamzahs in waṣl and at the stop are compared by their letters
and by whether each is eased (`changed_hamzahs`: one eased in both is kept), and a rule goes where its site
(`Site` in `keys.rs`) is a changed one: the hamzah itself, the one after the letter, the word's opening one, or the ones a rule
asked at the word's first letter speaks of (`Site::About`: the sakt on the article, a listed word). A hamzah the form
keeps keeps its rules. The sakt before the opening hamzah is a rule of the word before (`Site::Next`): where the form
changes that hamzah the word before loses the rule with its bar. Where the form moves that hamzah's vowel onto the word before, the
form has an item for that word, with its text so written (`before_stopped` in `words.rs`; usul-model.md, the class
`initial`), for Khallād, who has no sakt there, as for Khalaf, and without that word's own rule that says the letter sākin
(the hāʾ of 3:75:8, 3:75:16 and 27:28:4, `silah_ha_listed`): an option that changes that word then blocks the stop, as for
any redrawn word. A rule of another letter goes where the form writes that letter otherwise (`other_letter`). A category the
engine reads only at a stop is listed under its family's key (`stop_family`: `imala_listed_stop` as `imala_listed`, one line
where both say the same). A word with one stop form that changes a hamzah carries the engine's name for it (`Word.waqf`) and
its pages (`waqf_pages` in `labels.rs`).

**Only for the default options.** The stop is read with the rāwī's default wujūh. Where an option of the reader's
changes one of the redrawn words (a key of the pack's `var` on that word), or a stop key is not at its default, the
card names the option and draws no stop (`stopBlockers`). A key of the row's `s` is passed over: the redrawn words are the same
by each of its values. The length of the madd before the stopped letter (`madd_arid`) is no
such key: the page does not draw it, so the client writes the reader's value in the word's rule, with the bar of a rule that
is not Ḥafṣ's (`said`, in the engine and the client). Where the reader chose a stop form for a sūrah's last word
(the pack's `waqf` key), the stop starts on that form where the word has it.

Built for all twenty ruwāt and every page of every layout (`./mushaf build`, the default; rāwī ids name fewer); the
publish needs them all.

**Rule names.** A rule of the stop alone that a rāwī reads one way has no key in his options catalogue (two hamzahs in
one word at a stop, for most). Each bundle carries `rule_names` ({category: {wajh: {ar, en}}}, from `data/labels.yaml`
as the catalogue names a key), which the word card uses where there is no key; the build holds every rule on a stopped
word to a name in one of the two.

Every file is written again on each build; nothing is kept from an earlier one. The build checks the stop data it has
written (`engine/src/stops/checks.rs`). On every page it draws the stops of all the āyah ends together, then those of every word with
a pause sign of either print, and compares each word with whole passages read from stop to stop. On four pages a rāwī (`--stop-pages N`) it reads the stops again from whole
passages (the page's span read to the stopped word, stopped there, and from the next word to the span's end) and compares
every word of them, and lists the rules a stopped word carries only because a word follows it, each word read again with
nothing after it; there too each stop is read by every length of `madd_arid` and compared with what `said` writes. Over all the data it holds that no rule contradicts its form (a hamzah said to be pronounced that the
form changes, a muttaṣil beside a form that names its length, an ibdāl beside a taḥqīq form), and that every offered
form, way to start and rule on a stopped word has a name.

## Madd data

The page shows the length a madd is read with by its sign (decisions.md, "Marks, not bars" and "Madd lengths are three":
qaṣr none, tawassuṭ the ordinary maddah, ṭūl a second sign). The view says which rule a word has and its wajh; the letter
the sign sits on is not in the view, so it comes beside the pack: `Readings.page` gives `{pack, side}`, `side` being the
`MaddSide` (`web/src/madd.ts`) that `maddView` reads, `{alifs, places}`. `alifs` are the lengths the decision gives a
number for (qaṣr 1, tawassuṭ 2, ṭūl 3, ishbāʿ 3; `ALIFS` in `engine/src/madd_place.rs`), published once in the index; the
places are published with the words, in the `text/` files.

The engine writes them as `build/madd_data/{layout}/{rawi}/{bundle}.json` (schema 1, eight pages a bundle): `alifs` and
`pages`, a page `{base, places}`:

```
{"base": "…16 hex…", "places": {"2:4:10": {"…": [{"i": 0, "cat": "badal", "wajh": "qasr", "cp": [3, 4]}]}}}
```

`places` is slot, then the word's text, then the word's madd rows (and rows with `i` null: a length no rule of the word names); the text is a key because a choice of the reader's
changes the word's text (every item of the page's `var` is placed too), and so does a stop. A row is the index `i` of the rule among the word's
rules, its kind `cat` and reading `wajh`, and `cp`, the [start, end) code points of the letter the sign sits on in that
text (`null` where the rule has no letter: nothing is drawn). An item with no text has no row.

- The texts a stop writes otherwise than the page (`Rule::stop_side`): of every form, start and pair of near stops in the
  stop data of the page, for the stopped word and the words it redraws. A stopped word's rows are its rules' and, with `i`
  null, the other maddahs': the length the form's name gives (with an ibdāl the madd is ṭūl, wafi 114-115; before an eased
  hamzah it is the length read joined, wafi 114, budur 44-45), the lāzim's, and qaṣr at the end of a word that is a munfaṣil
  only when joined. A text the page has too keeps the page's rows. Where two forms write one text with two lengths
  (`ibdal_madd` and `ibdal_tawassut`), that letter has no row. No row of a `madd_arid`, nor of
  a square (`tarqiq_ra`, `taghliz_lam`): a word a stop writes otherwise has none.
- `base`: as the stop data's (`base_hash` in `engine/src/stops/format.rs`). The publish compares it with the pack page of the
  same build, and also fails on a pack page with no madd page or the reverse (`maddBaseProblems` in
  `web/scripts/built.ts`).
- Which rules are placed and where (`engine/src/madd_place.rs`): the kinds `badal`, `munfasil`, `muttasil`,
  `muttasil_isqat`, `lin_hamz`, `madd_lazim_haraka`, `madd_lazim_lin`, `madd_arid`, `silah_mim_hamza` and al-Sūsī's
  `kabir_madd`, `kabir_madd_kasr` and `kabir_madd_damm` (a name of two parts, `qasr+idgham_ishmam`, has the length of the part
  that `alifs` names; Ḥamzah's `idgham_ishba` has no row, its maddah being the text's own and the lāzim's), each by one stated rule on the reading's own text; a
  `madd_arid` is placed, but the reader leaves it off the page (ruled 2026-12-04), and a `silah_mim_hamza` has no length (its
  reading name `silah` has no number in `alifs`): `maddView` reports it `unmapped`. Its length is a row of its own with `i` null,
  kind `munfasil`, where the rāwī has one length of the munfaṣil besides qaṣr; so has each lāzim, kind `madd_lazim` (the ibdāl of
  a second hamzah before a sākin with it, and a madd letter before a doubled letter of the next word). The check fails on a maddah of a text that no row gives a length, and on a rule that says a length and is of a kind with no sign (`signless`). Two kinds are no madd: `taghliz_lam` and
  `tarqiq_ra`, whose `cp` is the lām or the rāʾ the reader draws a square under when the wajh is `taghliz` or `tarqiq`
  (decisions.md, "Squares for the lām and the rāʾ"). A reader that does not know them passes them over.

All twenty ruwāt are built and published.
`./mushaf build` writes it (`engine/src/madd_data.rs`): each bundle from the files of the pack bundle and the stop bundle it has just made, into
the layout's `madd_data/` (`build/madd_data/`, `build/indopak13/madd_data/` and so on). A build of some ruwāt keeps the others' bundles and
index entries, as the stop data's does, where their packs are still there. The same run holds the files as written to the
packs beside them and prints `madd: 12080 pages placed again, 0 problems`; a problem fails the build. It checks the index
(schema, layout, the ruwāt listed, an entry for every pack bundle, no file besides), each file (bytes, sha256, pages, rāwī, name,
schemas, `alifs`), a page for every page of the pack bundle and none besides, each `base`, that no rule is without a letter
for its sign and no maddah without a length, a stop's with them, and every page placed again from the pack and the stops and
compared whole. Stop data that is missing, or made against another view, is an error.
`./mushaf madd check [RAWI …] [--layout NAME]` does the same for a build already on disk, of all twenty by default.

## The other page layouts

The site serves four page layouts (`LAYOUTS` in `engine/src/layout.rs`, `web/scripts/site_files.ts` and
`render/madd_data.py`): `madinah15`, the Madinah print; `indopak13`, a 13-line Indo-Pak print with pages numbered 2 to
848 (no page 1); `indopak16`, Darussalam's 16-line one, pages 2 to 549; and `indopak15`, Qudratullah's 15-line one, pages 2 to
611. The words are published once for all four. A
layout has its own page files and options catalogues in the tree (`pages/{layout}/`, `options/{layout}/`), and its own
`site.json` and āyah indexes, the Madinah print's at the root and another's under its prefix:

```
data/v6/                                                   the readings of all four
site.json               ayat/                              madinah15
indopak13/site.json     indopak13/ayat/
indopak16/site.json     indopak16/ayat/     indopak16/CREDIT.txt (whose data its line breaks began as, and the licence)
indopak15/site.json     indopak15/ayat/
```

A page view's `surah_header` line has `text`, the basmalah, where the print has it in the header (80 of
the 16 lines'; it then has no `basmalah` line). Page files are cut at every 32nd page number, so an Indo-Pak layout's
first holds pages 2 to 32. A catalogue of one layout is never used with the pages of another. The fonts, the icons, the
manifest and `404.html` are at the root, once, as are the site's pages: the landing page at
`/` and the app at `/read/` ([deploy.md](deploy.md#the-pages)).

Every `site.json` lists the layouts (`layouts`) and names its own (`layout`):

```json
{"layouts": [{"id": "madinah15", "base": "", "first": 1, "last": 604, "rows": 15},
             {"id": "indopak13", "base": "/indopak13", "first": 2, "last": 848, "rows": 13},
             {"id": "indopak16", "base": "/indopak16", "first": 2, "last": 549, "rows": 16},
             {"id": "indopak15", "base": "/indopak15", "first": 2, "last": 611, "rows": 15}],
 "layout": "indopak13"}
```

`first` and `last` are read from the pack index that was built, `rows` from `data/layout/{id}.json` (the most lines a page
has). `ayat[rawi].file` is relative to the layout's `base`. `juz` and `pageSurah` (the sūrah of each page's first word) start at page 1 in each, `null` for a page the layout has not. The publish holds Ḥafṣ's āyah index to
KFGQPC's pages for the Madinah print alone (they are that print's pages), and the juzʾ per page for all.

The IndoPak script's font, which any layout can be read in, is `indopak.otf` at the root, with `indopak.otf.LICENSE.txt` (the licence is the one its own name table holds),
requested as `indopak.otf?v={hash}` (`__FONT_IP_V__`). The service worker caches it and the other layouts' `site.json`
and `ayat/` when they are used; none of them is in the shell. The app carries every layout, with both fonts, and keeps one
store for them all.

## The shawāhid file

`more/shawahid.{hash16}.json` holds the verses that give the rulings, one file for all twenty ruwāt and every layout
(about 90 KB compressed), named in the index. Built by `python3
-m render.shawahid_data build` from `data/matn` and `data/shawahid` ([data.md](data.md#shawahid)); read by
`web/src/shawahid.ts`, which has the types (`Shawahid`):

- `schema`: 1. `poems`: `shatibiyyah` and `durrah`, each a list of `[first half, second half]`, verse 1 first.
- `farsh`: by slot, `[al-Shāṭibiyyah's verses, {imām: the Durrah's}]`.
- `usul`: by rule, `shatibiyyah` and `durrah` (entries `{verses, readers?, wujuh?, words?, but_wujuh?, but_words?}`, readers as
  ruwāt) and `silent` (the ruwāt the Durrah says nothing of, who take their aṣl's verse).

A rule is a key's category (`imala_ya`), or at a stop `form:X`, `start:X`, `ends:X`, `ways:X`, `stopopt:X`. `build` refuses
to write while a rule on any word of the packs or the stop data has neither a verse nor a reason for having none; the
publish refuses a file with a verse that is not in the poem. Where the file cannot be had a card shows the pages.

## Checking

- The publish (`npm run assets` in `web/`) puts every page of every rāwī in every layout together from the files it wrote,
  by the client's own code, and fails where one is not the page the engine built: its pack, madd places and stops
  (`pageProblems` in `web/scripts/shelve.ts`). `web/test/shelve.test.ts` puts faults into a small publish and holds that
  each is caught.
- It then reads the folder against its index (`dataTreeProblems` in `web/scripts/data_tree.ts`): another schema, a gap in
  a layout's pages, a rāwī without a catalogue, a listed file that is missing or not its name, bytes or sha256, a file
  that is not listed.
- It fails too on a build of another schema, on stops or madd places made against another build of their page, and on a
  cite that still holds book text.
- `./mushaf build` writes test cases (a choice and the page view it must give, or its sha256) for each rāwī; `web/test/pack.test.ts` runs the web resolver against all of them. A second resolver (a native one, later)
  must pass the same vectors.
