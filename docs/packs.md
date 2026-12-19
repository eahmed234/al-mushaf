# Reading packs for the apps

For whoever builds the iOS or Android app. The apps wrap the web renderer (`web/src/`) and download the reading data
from the site at runtime ([decisions.md](decisions.md), Rendering, "Mobile apps wrap the web renderer"). This page says
what to download, how to tell what changed, and what the app must keep. It does not choose the shell technology. The
app's own implementation of this page (`web/src/store.ts`, entered through `web/src/app.ts`) is described in
[render.md](render.md#the-app-entry).

The data is a set of static files on the site (`https://al-mushaf.pages.dev`). There is no API and no login. A rebuild
of the packs and a deploy of the site is how a correction to the readings reaches the apps; the app is not rebuilt for
it.

## What is published

Everything for the apps sits under one folder per pack schema, today `pack/v5/`:

```
pack/v5/index.json                                     the index: fetch it first
pack/v5/madinah15/{rawi}/{bundle}.{hash16}.json         reading packs, 8 pages a file (pAAA-BBB)
pack/v5/options/{rawi}.{hash16}.json                    the options catalogue of one rāwī
```

`hash16` is the first 16 hex digits of the file's sha256. A file whose bytes change gets a new name; a file whose bytes
do not change keeps its name from one deploy to the next, whatever else was rebuilt. Never build a file name yourself:
take it from the index.

The index (`PackIndex` in `web/src/pack.ts`):

```json
{"schema": 5, "layout": "madinah15", "build": {"commit": "3b9d29f0aa", "date": "2026-12-17"},
 "bundles": {
   "hafs/p001-008": {"file": "madinah15/hafs/p001-008.88ac9f45052edb79.json",
                     "sha256": "88ac9f45052edb79638dfbf505bcf6fa416244a7b91ec96e689e6e33590af6e6",
                     "bytes": 103839, "pages": [1, 8]},
   "…": {}},
 "options": {
   "hafs": {"file": "options/hafs.babd41d3789e76c2.json",
            "sha256": "babd41d3789e76c2dfd2e3221fb806d398afea013b3e54b7303f51d33108bc2b", "bytes": 57062},
   "…": {}}}
```

- `build` (from 2026-12-17; optional, absent in an older index): the commit and the day (UTC) of the publish, and
  `"dirty": true` when the inputs had uncommitted edits (`web/scripts/site_files.ts buildStamp`). The site shows it in
  the View sheet, so a report can name the data the reader saw. A client that sorts or compares an index by its
  files leaves it out: it changes every day and says nothing about the files.
- `bundles`: one entry per rāwī and bundle, keyed `"{rawi}/pAAA-BBB"`. `pages` is the first and last page the file
  holds (every page between them is in it). `file` is relative to the index's folder.
- `options`: one catalogue per rāwī: the keys a reader can switch, their wujūh and labels, and the taḥrīr constraints
  over the whole muṣḥaf ([render.md §4](render.md#4-reading-packs-and-the-options-catalogue)). A catalogue built from
  the model (the default build since 2026-12-10) also holds `relations`, the rows of the whole reading (docs/usul-model.md §5.5); a client that knows
  the field judges a choice by it, one that does not keeps reading `binds`.
- `sha256` and `bytes` are those of the file exactly as served.

What a bundle and a catalogue hold is in [render.md §4](render.md#4-reading-packs-and-the-options-catalogue); the
app does not read them itself. It hands them to the web renderer: `resolve(pack, choice)` in `web/src/pack.ts` gives
the page view, `layoutPage` and `toSVG` / `toCanvas` draw it, `options.ts` checks a choice against the catalogue. The
font (`hb-madina.otf`) belongs to the renderer and ships with it; it is not part of the sync.

Sizes on 2026-12-07 (twenty ruwāt, pages 1-604): 1,520 bundles (76 a rāwī) and 20 catalogues, 1,541 files with the
index; 195.7 MB as served uncompressed, 22.6 MB gzip-compressed (the site sends brotli or gzip). One rāwī: 9.1-12.3 MB,
about 1.0-1.3 MB compressed, plus a catalogue of 57-185 KB. The largest file is the index, 289 KB (91 KB compressed);
the largest bundle 194 KB.

## Syncing

1. **Fetch `pack/v5/index.json`.** It is small and changes with every deploy that changes a file. The site serves it
   with `Cache-Control: max-age=0, must-revalidate` and an ETag, so revalidating it costs almost nothing when
   nothing changed. From inside a web view, let the web view's cache do that (`fetch(url, {cache: "no-cache"})`) or
   use the shell's native HTTP: a `fetch` that sets `If-None-Match` itself fails across origins (the site answers the
   preflight with 405), and the ETag header is not readable from a cross-origin `fetch` (found by the mobile spike,
   2026-12-07).
2. **Work out what changed.** Compare the new index with the one the app last finished syncing, key by key: an
   entry whose `sha256` differs, or a key that is new, must be downloaded; a key that is gone is deleted. Only for the
   ruwāt the app keeps (one, several or all twenty: the app's choice).
3. **Download each changed file** from `pack/v5/` + `file`. Check its byte count and sha256 against the entry. These
   files never change once published, so any cache may keep them for good (the site sends `Cache-Control: public,
   max-age=31536000, immutable`).
4. **If a file is missing (404) or its sha256 is wrong**, the site was deployed after the index was fetched (a deploy
   replaces every file at once, and the old names are gone). Start again from step 1. Give up after two or three
   tries and keep what the app has.
5. **Switch only when everything is in.** Keep reading the old files until every file of the new index (for the
   ruwāt kept) is downloaded and checked; then store the new index as current and delete the files it no longer
   lists. A bundle and a catalogue from two different deploys must not be used together: the catalogue's constraints
   are worked out from all of that build's pages.

A first install is the same steps with an empty store. An app that bundles some packs for offline first use ships
them with the index they came from, and syncs from there.

## What the app stores

- The index it last finished syncing (the current one).
- For each key of that index it keeps: the file's bytes (or anything made from them) and its sha256.
- The reader's choices, per rāwī: `{key: wajh}`, as the web stores them. After a sync a stored choice can name a wajh
  the new catalogue no longer offers; the web drops it and shows the refusal (`options.ts` `wholeChoice`,
  `globalConflicts`). Keep the choices; do not reset them on a sync.

## The schema

The `5` in `pack/v5/` is the pack schema: `PACK_SCHEMA` in `render/pack.py` and in `web/src/pack.ts`, which must be
equal (the publish fails otherwise, and `web/test/pack_contract.test.ts` checks it). An app is built for one schema
and only ever reads that schema's folder: an app built for 5 asks for `pack/v5/index.json` whatever the site has
moved on to.

**Never changes within a schema:** the folder layout above, the index's fields and their meaning, the bundle key
form `"{rawi}/pAAA-BBB"`, and every field the resolver or the renderer reads in a bundle, a page view or a catalogue
(its name, type and meaning). Removing or renaming such a field, or changing what it means (as schema 5 changed what
`farsh` on a word means), is a new schema.

**Can change without a new schema:** the content (any reading, cite, constraint, label, any page's view), the number
of pages in a bundle and the bundle names (take them from the index), new ruwāt, new keys and wujūh, and new fields
that an older client can ignore.

The catalogue's `relations` (built from the model since 2026-12-10) is such a field. `binds` keep their meaning beside it, so
an app built before the field reads a model build as it reads an old one: it refuses what some built page refuses,
which allows the selections the whole reading refuses through a row whose keys never meet on a page (12 of Warsh's
93,312 selections of the keys the rows name, row `warsh_alan_lin_10_91_1`). A client that knows the field refuses
those too.

**A new schema** (say 6) is published in its own folder, `pack/v6/`, with its own index. A new build of the app reads
it; an app built for 5 keeps reading `pack/v5/` for as long as the site publishes it. If `pack/v5/index.json` answers
404, schema 5 has been retired: keep using what is stored and ask the reader to update the app.

An old schema stays published, frozen (decided 2026-12-07; decisions.md): the last build of `pack/v5/` is kept as it
is, so an app built for 5 keeps working and gets no further corrections. Where that last build lives once the packs
are built in the new schema is to be made at the first bump (`build/` is not kept; a deploy publishes only
`web/public/`).

## Stop data

A reader can tap any word and stop on it (decisions.md, "Stops" and "Stops, the details"): the word is redrawn in its
stop form and the next word as a fresh start; where the rāwī has a choice at the stop, the choices are listed and only
the chosen one is drawn. A page pack holds the stop only on a sūrah's last word, so the stops are separate files beside
the packs, fetched the first time a reader presses "Stop here" on a page of that bundle. They are not part of the sync
and not part of the pack schema: a client that does not know them reads the packs as before.

```
stop/v1/index.json                                    {schema: 1, layout, pack: 5, bundles: {"rawi/pAAA-BBB": {file, sha256, bytes, pages}}}
stop/v1/madinah15/{rawi}/{bundle}.{hash16}.json        one file per pack bundle, named by content as the packs are
```

A bundle (`StopBundle` in `web/src/stops.ts`) holds `labels` (each stop label's Arabic and English names, from the
`hamz_waqf` table of data/labels.yaml; a label `a+b` joins its parts'), `ends` (the card's words for each kind of word
end, with the pages they rest on), `items` (the changed word items, each a delta against the pack page's item: fields
replaced, `null` for a field taken out; equal items stored once a bundle), `keys` (`[key, wujūh]` the stop reads, such
as `madd_arid`) and `pages`. A page is `{base, stops: {slot: {f: [[label, cites, {slot: item index} | null]], d?, k?,
e?}}}`, a row for every word of the page:

- `base`: the first 16 hex digits of the sha256 of the page pack's default view in canonical JSON. The client compares
  it with the pack page it shows; another value means the stop data was made for another build of the page, and no
  stop is drawn (`stale`). The publish compares it with the pack bundle published beside it and fails on a mismatch.
- `f`: the stop forms in the engine's order (`Mushaf.choices(..., stop=True)["waqf"]`), `null` where the engine refuses
  that form with the page's other wujūh; `d` the default (the form `Mushaf.read` gives with no label; 0 if absent);
  `k` the stop's own keys (indices into `keys`): their default wajh is the one the forms were read with.
- `e`: for a word with one unnamed form, how its end is read at a stop, the writing being the same (`render/stops.py`
  `end_of`, from the engine's stopped word decoded into its segments): `taa` (the tāʾ marbūṭah read as a hāʾ with
  sukūn; wafi 177), `tanwin_fath` (the tanwīn read as an alif; muradi 42-43), `tanwin` (a tanwīn of ḍamm or kasr
  dropped with its vowel; muradi 42-43, wafi 173-174), `vowel` (the last vowel dropped; wafi 173-174, 176), `sakin`
  (already sākin; wafi 176), `same` (a madd letter or a written small letter at the end: no page read settles more,
  and the card says only that the writing stays the same). Rawm and ishmām are not described.

What it is read from (`render/stops.py`): the engine reads the words before the stopped word with `stop=True` on it,
and the words from the next word on as a fresh start, two words each way (a shorter window misses changes two words
on: `tests/test_stops.py`). The API reads whole āyāt; a stop inside an āyah is read through `word_spans`, which lets
`mushaf_model.span.span` take a word range (as `tools/print_audit.py` does). The words are put into the page as the
pack reads it (`render.page.view`, `render.pack.pack_form`), and the items that differ from the pack page are kept. On the
stopped word the rules the engine keeps there only as writing (`WRITING_AT_STOP`: the munfaṣil, the ṣilah of a hāʾ)
are taken out with their bars and marks (`writing_only`; docs/render.md, "Stop here"), and so is every rule that speaks
of a hamzah the stop form changes, as it is read in waṣl (`hamzah_rules`): the form's hamzahs in waṣl and at the stop
are compared by their letters (`changed_hamzahs`), and a rule goes where its site (`HAMZAH_SITE`: on the hamzah, on the
letter before it, the word's opening hamzah, a listed word's later hamzah) is a changed one; a hamzah the form keeps
keeps its rules. A category the engine reads only at a stop is listed under its family's key (`STOP_FAMILY`:
`imala_listed_stop` as `imala_listed`, one line where both say the same). A word with one stop form that changes a
hamzah carries the engine's name for it (`Word.waqf`) and its pages (render/pack.py `WAQF_CITES`). Two checks over the
built data: `render.stops forms` (no rule contradicts its form: a hamzah said to be pronounced that the form changes, a
muttaṣil beside a form that names its length, an ibdāl beside a taḥqīq form) and `render.stops labels` (every form and
every rule on a stopped word has a label in the rāwī's catalogue); both run in `tools/ship.py`'s `stops` step.

**Only for the default options.** The stop is read with the rāwī's default wujūh. Where an option of the reader's
changes one of the redrawn words (a key of the pack's `var` on that word), or a stop key is not at its default, the
card names the option and draws no stop (`stopBlockers`). Where the reader chose a stop form for a sūrah's last word
(the pack's `waqf` key), the stop starts on that form where the word has it.

Built for Khalaf ʿan Ḥamzah, Khallād and Hishām (`render.stops build`, the default; `--ruwat all` for twenty), 604
pages each. The other ruwāt are not built, and the card offers no stop for them (`StopData.covers`); while the index
cannot be fetched the control stays, and a press says the download failed. Measured on
2026-12-17 on the corrected engine (7 processes on cores 0-6, under `nice`), with a row for every word: the three ruwāt
from nothing 272 s wall, 1,831 s of worker time (about 1 s a page and rāwī, of it about nine tenths the engine's
reads); a build with nothing reached 1.4 s; a change of labels or end texts writes the bundles again from the kept
pages. The checks ship runs after it: `check --sample 1` 21 s, `nextword --sample 1` 10 s, `labels` and `forms`
under 10 s. Sizes: 20.5 MB in all, 2.5 MB
gzip for the three, 76 bundles each. For twenty ruwāt the sizes extrapolate to about 15 MB gzip (Warsh and Ḥafṣ
measured at about 1.1-1.5 KB gzip a page, 0.7-0.9 MB each), and the build to about 30 min on 7 cores from nothing
(over the 10 min set for it: the engine's `choices.find` is most of the time), then only the pages an edit reaches.

The build is incremental like the packs' (`mushaf_core/reach.py`): a unit per rāwī and page and one for Ḥafṣ's words
of the page; an edit rebuilds the pages whose words it reaches, a change to the code that makes the data rebuilds all.
`python -m render.stops check --sample N` reads N built pages a rāwī again from whole passages (the page's span read to
the stopped word, stopped there, and from the next word to the span's end) and compares every word of them.
`python -m render.stops labels` lists the offered forms with no label over the built data (the test fails on one).
`python -m render.stops nextword --sample N` lists the rules a stopped word carries only because a word follows it:
each word read again with nothing after it (`|alone`, span.read's `context` None) and the rule categories compared. It
finds none; `tools/ship.py`'s `stops` step runs it on one page a rāwī.

## Madd data

The page shows the length a madd is read with by its sign (decisions.md, "Marks, not bars" and "Madd lengths are three":
qaṣr none, tawassuṭ the ordinary maddah, ṭūl a second sign). The view says which rule a word has and its wajh; the letter
the sign sits on is not in the pack, so it is a separate file beside the packs, fetched the first time a reader of that
rāwī wants the signs on a page of that bundle. Not part of the sync and not part of the pack schema: a client that does not
know it reads the packs as before.

```
madd/v1/index.json                                    {schema: 1, layout, pack: 5, bundles: {"rawi/pAAA-BBB": {file, sha256, bytes, pages}}}
madd/v1/madinah15/{rawi}/{bundle}.{hash16}.json        one file per pack bundle, named by content as the packs are
```

A bundle (`MaddBundle` in `web/src/madd_data.ts`) holds `alifs` (the lengths the decision gives a number for: qaṣr 1,
tawassuṭ 2, ṭūl 3, ishbāʿ 3; `render/madd_place.py` `ALIFS`) and `pages`. A page is `{base, places}`:

```
{"base": "…16 hex…", "places": {"2:4:10": {"…": [{"i": 0, "cat": "badal", "wajh": "qasr", "cp": [3, 4]}]}}}
```

`places` is slot, then the word's text, then the word's madd rows; the text is a key because a choice of the reader's
changes the word's text (every item of the page's `var` is placed too). A row is the index `i` of the rule among the word's
rules, its kind `cat` and reading `wajh`, and `cp`, the [start, end) code points of the letter the sign sits on in that
text (`null` where the rule has no letter: nothing is drawn). `{alifs, places}` of one page is the `MaddSide` that
`maddView` (`web/src/madd.ts`) reads, with no conversion. An item with no text has no row.

- `base`: the first 16 hex digits of the sha256 of the page pack's default view in canonical JSON, the stop data's
  (`render.stops.base_hash`, `baseHash` in `web/src/stops.ts`). A reader compares it with the pack page it shows; another
  value means the places were made for another build of the page, and no sign is drawn (`stale`). The publish compares it with
  the pack bundle published beside it, and also fails on a pack page with no madd page or the reverse.
- Which rules are placed and where (`render/madd_place.py`): the kinds `badal`, `munfasil`, `muttasil`, `lin_hamz`,
  `madd_lazim_haraka`, `madd_arid` and `silah_mim_hamza`, each by one stated rule on the reading's own text; a
  `madd_arid` is placed, but the reader leaves it off the page (ruled 2026-12-04), and a `silah_mim_hamza` has no length (its
  reading name `silah` has no number in `alifs`): `maddView` reports it `unmapped`.

Which ruwāt are built and published is one list, `MADD_RUWAT` in `render/madd_data.py` (today `warsh`); adding a rāwī is
adding its name there. `MaddData.side(pack)` says `unbuilt` (`why: "rawi"`) for the others, and the reader draws no sign.
`render.madd_data build` reads the pack bundles beside it (`build/pack`) and writes `build/madd_data/`, bundle by bundle:
a bundle is made again only where its pack bundle or the code that places changed (or `--force`). `render.madd_data check`
holds the built files to the pack bundles: the index (schema, layout, the ruwāt listed are exactly the list, every pack bundle
has its entry, the file's bytes, sha256 and pages), each file (rāwī, name, schema, `alifs`), a page for every page of the pack
bundle and none besides, each `base`, and pages (`--sample N` a rāwī, 0 all) placed again from the pack and compared whole.
`tools/ship.py` runs both in its `madd` step, and CI builds and checks them in the `site` job (all pages). The publish
(`npm run assets`, `web/scripts/madd_contract.ts`) fails on a `base` that is not the published pack page's, a page missing
either way, or a published file that is not its index, and writes the files named by content with the pack's cache headers.

Measured on 2026-12-19 for Warsh (all 604 pages, 76 bundles): built from nothing in 1.6 s; 937 KB raw, 145 KB gzip in all
(about 12 KB raw, 1.9 KB gzip a bundle).

## Checking

- The publish (`npm run assets` in `web/`) fails if a published file is not what the index says
  (`web/scripts/pack_contract.ts` `packTreeProblems`), if the packs' schema is not the resolver's, or if a cite still
  holds book text.
- `python -m render.pack vectors` writes test cases (a choice and the page view it must give, or its sha256) for each
  rāwī; `web/test/pack.test.ts` runs the web resolver against all of them. A second resolver (a native one, later)
  must pass the same vectors.
