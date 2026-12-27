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

These are the pages of the Madinah print (the layout `madinah15`, 604 pages). The 13-line and the 16-line Indo-Pak prints each have the same
tree under its own prefix ("The other page layouts", below).

`hash16` is the first 16 hex digits of the file's sha256. A file whose bytes change gets a new name; a file whose bytes
do not change keeps its name from one deploy to the next, whatever else was rebuilt. Never build a file name yourself:
take it from the index.

The index (`PackIndex` in `web/src/pack.ts`):

```json
{"schema": 5, "layout": "madinah15", "build": {"commit": "0000000000", "date": "2026-01-01"},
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

- `build` (optional): the commit and the day (UTC) of the publish, and `"dirty": true` when the inputs had uncommitted
  edits (`web/scripts/site_files.ts buildStamp`). The site shows it in the View sheet, so a report can name the data
  the reader saw. A client that sorts or compares an index by its files leaves it out: it changes every day and says
  nothing about the files.
- `bundles`: one entry per rāwī and bundle, keyed `"{rawi}/pAAA-BBB"`. `pages` is the first and last page the file
  holds (every page between them is in it). `file` is relative to the index's folder.
- `options`: one catalogue per rāwī: the keys a reader can switch, their wujūh and labels, and the taḥrīr constraints
  over the whole muṣḥaf ([render.md §4](render.md#4-reading-packs-and-the-options-catalogue)). A catalogue also holds
  `relations`, the rows of the whole reading ([usul-model.md §5.5](usul-model.md#55-the-relation)); a client that
  knows the field judges a choice by it, one that does not keeps reading `binds`.
- `sha256` and `bytes` are those of the file exactly as served.

What a bundle and a catalogue hold is in [render.md §4](render.md#4-reading-packs-and-the-options-catalogue); the
app does not read them itself. It hands them to the web renderer: `resolve(pack, choice)` in `web/src/pack.ts` gives
the page view, `layoutPage` and `toSVG` / `toCanvas` draw it, `options.ts` checks a choice against the catalogue. The
font (`hb-madina.otf`) belongs to the renderer and ships with it; it is not part of the sync.

A rāwī has 76 bundles and one catalogue, about 1 MB compressed; all twenty are about 23 MB compressed (the site sends
brotli or gzip). The largest file is the index, under 100 KB compressed.

## Syncing

1. **Fetch `pack/v5/index.json`.** It is small and changes with every deploy that changes a file. The site serves it
   with `Cache-Control: max-age=0, must-revalidate` and an ETag, so revalidating it costs almost nothing when nothing
   changed. From inside a web view, let the web view's cache do that (`fetch(url, {cache: "no-cache"})`) or use the
   shell's native HTTP: a `fetch` that sets `If-None-Match` itself fails across origins (the site answers the
   preflight with 405), and the ETag header is not readable from a cross-origin `fetch`.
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
6. **A page's stops and signs belong to its build.** A client that shows them ("Stop data", "Madd data" below) fetches those
   of the changed pages before it switches, or the page has none until it is online again. They also change with no page of
   the packs changed (2026-12-27: every stop bundle, no pack), which the packs' index does not show: look at `stop/v1/index.json`
   and `madd/v1/index.json` too.

A first install is the same steps with an empty store. An app that bundles some packs for offline first use ships
them with the index they came from, and syncs from there.

## What the app stores

- The index it last finished syncing (the current one).
- For each key of that index it keeps: the file's bytes (or anything made from them) and its sha256.
- The reader's choices, per rāwī: `{key: wajh}`, as the web stores them. After a sync a stored choice can name a wajh
  the new catalogue no longer offers, or one that no longer stands beside another; the web keeps what can stand and says
  in one line what it left out (`settle.ts` `admit`). Keep the choices; do not reset them on a sync.

## The schema

The `5` in `pack/v5/` is the pack schema: `SCHEMA` in `engine/src/pack.rs` and `PACK_SCHEMA` in `web/src/pack.ts`, which
must be equal (the publish fails otherwise, and `web/test/pack_contract.test.ts` checks it). An app is built for one schema
and only ever reads that schema's folder: an app built for 5 asks for `pack/v5/index.json` whatever the site has
moved on to.

**Never changes within a schema:** the folder layout above, the index's fields and their meaning, the bundle key
form `"{rawi}/pAAA-BBB"`, and every field the resolver or the renderer reads in a bundle, a page view or a catalogue
(its name, type and meaning). Removing or renaming such a field, or changing what it means (as schema 5 changed what
`farsh` on a word means), is a new schema.

**Can change without a new schema:** the content (any reading, cite, constraint, label, any page's view), the number
of pages in a bundle and the bundle names (take them from the index), new ruwāt, new keys and wujūh, and new fields
that an older client can ignore.

A page's `before` and `after` are such fields (strings, `Pack` in `engine/src/pack.rs`): the text of the word read just
before the page's first and just after its last, as the default reads it, with its pause sign and no sajdah sign. Each is
there only where that word is of the same āyah in the rāwī's own numbering (the page begins or ends inside an āyah: a few
pages of the Madinah print, several hundred of the IndoPak print), so that a client can write the page's edges by rules
that look at the next word. Neither is in the view: the page does not show that word.

A rule of a word that is not on the page (`off_page`, with its own `slot`) is carried by a word that is (`packed`): one
of a word before the page by the page's first word, ahead of that word's own; one of a word after it, where the page
ends inside an āyah, by the page's last word, after that word's own. It is no rule of the word that carries it: a client
that numbers a word's rules (the madd data below) numbers its own alone.

The catalogue's `relations` is such a field. `binds` keep their meaning beside it. A client that does not know
`relations` refuses what some built page refuses, and so allows the few selections of Warsh that the whole reading
refuses through a row whose keys never meet on a page. A client that knows the field refuses those too.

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
above (the app fetches of them what it needs beside it: [render.md](render.md#the-app-entry)) and not part of the pack schema: a client that does not know them reads the packs as before.

```
stop/v1/index.json                                    {schema: 1, layout, pack: 5, bundles: {"rawi/pAAA-BBB": {file, sha256, bytes, pages}}}
stop/v1/madinah15/{rawi}/{bundle}.{hash16}.json        one file per pack bundle, named by content as the packs are
```

A bundle (`StopBundle` in `web/src/stops.ts`) holds `labels` (each stop label's Arabic and English names, from the
`hamz_waqf` table of data/labels.yaml; a label `a+b` joins its parts'), `rule_names` ("Rule names" below), `ends` (the card's words for each kind of word
end, with the pages they rest on), `items` (the changed word items, each a delta against the pack page's item: fields
replaced, `null` for a field taken out; equal items stored once a bundle), `starts` (the names of the ways to start on a
word, where a row has any), `keys` (`[key, wujūh]` the stop reads, such
as `madd_arid`) and `pages`. A page is `{base, stops: {slot: {f: [[label, cites, {slot: item index} | null]], d?, k?,
e?, w?, n?, r?}}, b?, m?}`, a row for every word of the page:

- `base`: the first 16 hex digits of the sha256 of the page pack's default view in canonical JSON. The client compares
  it with the pack page it shows; another value means the stop data was made for another build of the page, and no
  stop is drawn (`stale`). The publish compares it with the pack bundle published beside it and fails on a mismatch.
- `f`: the stop forms in the engine's order (`Mushaf.choices(..., stop=True)["waqf"]`), `null` where the engine refuses
  that form with the page's other wujūh; `d` the default (the form `Mushaf.read` gives with no label; 0 if absent);
  `k` the stop's own keys (indices into `keys`): their default wajh is the one the forms were read with.
- `e`: for a word with one unnamed form, how its end is read at a stop, the writing being the same (`End::of` in
  `engine/src/stops.rs`, from the engine's stopped word decoded into its segments): `taa` (the tāʾ marbūṭah read as a hāʾ with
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
  options' lengths are listed; by Warsh's badal, see `l`. These fields are optional in schema 1: a client that does not know them ignores them, and `stopWays` of a
  bundle without them is null.
- `l`: where the letter before the last is a badal with lengths to choose from (Warsh's), `[key, [[length, i], …]]`: the ways
  (an index into `ways`) by each length of that option, read in place of `w` by a client that knows the reader's choice
  (`waysAt` in `web/src/stops.ts`). With another length than the default the stop is not drawn (below), and the card says how the end
  is read all the same. Optional, as `w` is.

- `n`: only where the ways to start on the next word have names (`engine/src/starts.rs`): `[[label, cites, {slot: item
  index}]]`, the default first. `f` draws the default, so its map is empty; another's items go over the form's.
- `o`: only on a word with an option that a stop alone reads, so that no page has a key of it (al-Kisāʾī's letter before
  hāʾ al-taʾnīth; `DRAWN_AT_STOP` in `engine/src/stops.rs`): `[key, [[wajh, cites, {slot: item index}]]]`, the default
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

A client that does not know `n`, `o`, `r`, `b`, `m` and `j` draws the default start and value and one stop at a time: the schema stays 1.

**Many stops on a page.** Each word is redrawn by the last stop before it or by the next one, itself included, and by no other. Where one of
the two redraws it, that one's item is taken; where both do, the item of `m`; where neither, the page's own. `composed` in
`web/src/stops.ts` and `together` in `engine/src/stops.rs` put a page together by this same rule, and the build reads every page
of every rāwī so (below). With other forms than the default, `m` says nothing: the stop the reader asked for is drawn and
the one near it is left joined.

What it is read from (`engine/src/stops.rs`): the engine reads the words before the stopped word with the stop on it,
and the words from the next word on as a fresh start, two words each way (a shorter window misses changes two words
on; the build holds them against whole passages, below). The passage after a stop ends as the page does near a sūrah's
end: where the page goes on after the sūrah, its last word is read joined to the next, else stopped. A passage cut
inside an āyah is a word reference (`Ref::words` in `span.rs`). The words are put into the page as the pack reads it
(`page.rs`; `packed` in `pack.rs`), and the items that differ from the pack page are kept. On the stopped word the rules
the engine keeps there only as writing (`WRITING_AT_STOP`: the munfaṣil, the ṣilah of a hāʾ) are taken out with their
bars and marks (`writing_only`; docs/render.md, "Stop here"), and so is every rule that speaks of a hamzah the stop form
changes, as it is read in waṣl (`hamzah_rules`): the form's hamzahs in waṣl and at the stop are compared by their letters
(`changed_hamzahs`), and a rule goes where its site (`hamzah_site`: on the hamzah, on the letter before it, the word's
opening hamzah, a listed word's later hamzah) is a changed one; a hamzah the form keeps keeps its rules. A category the
engine reads only at a stop is listed under its family's key (`stop_family`: `imala_listed_stop` as `imala_listed`, one
line where both say the same). A word with one stop form that changes a hamzah carries the engine's name for it
(`Word.waqf`) and its pages (`waqf_pages` in `labels.rs`).

**Only for the default options.** The stop is read with the rāwī's default wujūh. Where an option of the reader's
changes one of the redrawn words (a key of the pack's `var` on that word), or a stop key is not at its default, the
card names the option and draws no stop (`stopBlockers`). The length of the madd before the stopped letter (`madd_arid`) is no
such key: the page does not draw it, so the client writes the reader's value in the word's rule, with the bar of a rule that
is not Ḥafṣ's (`said`, in the engine and the client). Where the reader chose a stop form for a sūrah's last word
(the pack's `waqf` key), the stop starts on that form where the word has it.

Built for all twenty ruwāt and every page of every layout (`./mushaf build`, the default; rāwī ids name fewer), one stop
bundle per pack bundle. A rāwī's page that is not built is offered no stop (`StopData.covers`); while the index cannot be fetched
the control stays, and a press says the download failed. Cloudflare Pages allows 20,000 files a site and 25 MiB a file
(its limits page, read 2026-12-22). The whole site is about 15,200 files, 1,020 MB before compression (2026-12-26): the
stop data is about 5,000 of them (1,520, 2,120 and 1,380 for the 15, 13 and 16 lines), 360 MB. A layout takes 4,200 to 6,400
files, so a fourth of that size does not fit under the limit as the files are bundled now.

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
the sign sits on is not in the pack, so it is a separate file beside the packs, fetched the first time a reader of that
rāwī wants the signs on a page of that bundle; the app carries its own copy and fetches what changed as for the stops ([render.md](render.md#the-app-entry)). Not part of the sync and not part of the pack schema: a client that does not
know it reads the packs as before.

```
madd/v1/index.json                                    {schema: 1, layout, pack: 5, bundles: {"rawi/pAAA-BBB": {file, sha256, bytes, pages}}}
madd/v1/madinah15/{rawi}/{bundle}.{hash16}.json        one file per pack bundle, named by content as the packs are
```

A bundle (`MaddBundle` in `web/src/madd_data.ts`) holds `alifs` (the lengths the decision gives a number for: qaṣr 1,
tawassuṭ 2, ṭūl 3, ishbāʿ 3; `ALIFS` in `engine/src/madd_place.rs`) and `pages`. A page is `{base, places}`:

```
{"base": "…16 hex…", "places": {"2:4:10": {"…": [{"i": 0, "cat": "badal", "wajh": "qasr", "cp": [3, 4]}]}}}
```

`places` is slot, then the word's text, then the word's madd rows (and rows with `i` null: a length no rule of the word names); the text is a key because a choice of the reader's
changes the word's text (every item of the page's `var` is placed too). A row is the index `i` of the rule among the word's
rules, its kind `cat` and reading `wajh`, and `cp`, the [start, end) code points of the letter the sign sits on in that
text (`null` where the rule has no letter: nothing is drawn). `{alifs, places}` of one page is the `MaddSide` that
`maddView` (`web/src/madd.ts`) reads, with no conversion. An item with no text has no row.

- `base`: the first 16 hex digits of the sha256 of the page pack's default view in canonical JSON, the stop data's
  (`base_hash` in `engine/src/stops.rs`, `baseHash` in `web/src/stops.ts`). A reader compares it with the pack page it shows; another
  value means the places were made for another build of the page, and no sign is drawn (`stale`). The publish compares it with
  the pack bundle published beside it, and also fails on a pack page with no madd page or the reverse.
- Which rules are placed and where (`engine/src/madd_place.rs`): the kinds `badal`, `munfasil`, `muttasil`,
  `muttasil_isqat`, `lin_hamz`, `madd_lazim_haraka`, `madd_lazim_lin`, `madd_arid` and `silah_mim_hamza`, each by one stated rule on the reading's own text; a
  `madd_arid` is placed, but the reader leaves it off the page (ruled 2026-12-04), and a `silah_mim_hamza` has no length (its
  reading name `silah` has no number in `alifs`): `maddView` reports it `unmapped`. Its length is a row of its own with `i` null,
  kind `munfasil`, where the rāwī has one length of the munfaṣil besides qaṣr; so has each lāzim, kind `madd_lazim` (the ibdāl of
  a second hamzah before a sākin with it, and a madd letter before a doubled letter of the next word). The check fails on a maddah of a text that no row gives a length. Two kinds are no madd: `taghliz_lam` and
  `tarqiq_ra`, whose `cp` is the lām or the rāʾ the reader draws a square under when the wajh is `taghliz` or `tarqiq`
  (decisions.md, "Squares for the lām and the rāʾ"). A reader that does not know them passes them over.

All twenty ruwāt are built and published. `MaddData.side(pack)` says `unbuilt` (`why:
"rawi"`) for a rāwī the index does not list, and the reader draws no sign.
`./mushaf build` writes it (`engine/src/madd_data.rs`): each bundle from the text of the pack bundle it has just made, into
the layout's `madd_data/` (`build/madd_data/`, `build/indopak13/madd_data/`, `build/indopak16/madd_data/`). A build of some ruwāt keeps the others' bundles and
index entries, as the stop data's does, where their packs are still there. The same run holds the files as written to the
packs beside them and prints `madd: 12080 pages placed again, 0 problems`; a problem fails the build. It checks the index
(schema, layout, the ruwāt listed, an entry for every pack bundle, no file besides), each file (bytes, sha256, pages, rāwī, name,
schemas, `alifs`), a page for every page of the pack bundle and none besides, each `base`, that no rule is without a letter
for its sign and no maddah without a length, and every page placed again from the pack and compared whole.
`./mushaf madd check [RAWI …] [--layout NAME]` does the same for a build already on disk, of all twenty by default. The publish
(`npm run assets`, `web/scripts/madd_contract.ts`) fails on a `base` that is not the published pack page's, a page missing
either way, or a published file that is not its index, and writes the files named by content with the pack's cache headers.

A rāwī's madd data is under 200 KB compressed in all.

## The other page layouts

The site serves three page layouts (`LAYOUTS` in `engine/src/layout.rs`, `web/scripts/site_files.ts` and
`render/madd_data.py`): `madinah15`, the Madinah print, whose files are at the root, `indopak13`, a 13-line Indo-Pak
print with pages numbered 2 to 848 (no page 1), whose files are the same ones under `/indopak13/`, and `indopak16`, Darussalam's
16-line one, pages 2 to 549, under `/indopak16/`:

```
indopak13/site.json
indopak13/pack/v5/index.json, pack/v5/indopak13/{rawi}/…, pack/v5/options/…
indopak13/stop/v1/…      indopak13/madd/v1/…      indopak13/ayat/…
indopak16/…              (the same)      indopak16/CREDIT.txt (whose data its line breaks began as, and the licence)
```

Their shapes are those above, each index naming its `layout`; a path an index gives is relative to that index's folder,
as for the first layout. A page view's `surah_header` line has `text`, the basmalah, where the print has it in the header (80 of
the 16 lines'; it then has no `basmalah` line). Bundles are still cut at every eighth page number, so the first holds pages 2 to 8. The options
catalogues and the index are its own: a bundle of one layout is never used with the catalogue or the index of another.
`shawahid/`, the icons, the manifest and `404.html` are at the root, once, as are the site's pages: the landing page at
`/` and the app at `/read/` ([deploy.md](deploy.md#the-two-pages)).

Every `site.json` lists the layouts (`layouts`) and names its own (`layout`):

```json
{"layouts": [{"id": "madinah15", "base": "", "first": 1, "last": 604, "rows": 15},
             {"id": "indopak13", "base": "/indopak13", "first": 2, "last": 848, "rows": 13},
             {"id": "indopak16", "base": "/indopak16", "first": 2, "last": 549, "rows": 16}],
 "layout": "indopak13"}
```

`first` and `last` are read from the pack index that was built, `rows` from `data/layout/{id}.json` (the most lines a page
has). `views.file` and `ayat[rawi].file` are relative to the layout's `base`; `shawahid` and `search` are relative to the root, the same
in all. `juz` starts at page 1 in each, `null` for a page the layout has not. The publish holds Ḥafṣ's āyah index to
KFGQPC's pages for the Madinah print alone (they are that print's pages), and the juzʾ per page for all.

The IndoPak script's font, which any layout can be read in, is `indopak.otf` at the root, with `indopak.otf.LICENSE.txt` (the licence is the one its own name table holds),
requested as `indopak.otf?v={hash}` (`__FONT_IP_V__`). The service worker caches it and the other layouts' files when
they are used; none of them is in the shell. The app ships every layout, under the same folders, with both fonts; it keeps a
store for each ("What the app stores" once per layout, another's under `packs/{layout}/v5/`) and syncs them all.

## The shawāhid file

`shawahid/v1/shawahid.{sha16}.json` holds the verses that give the rulings, one file for all twenty ruwāt (about 90 KB
compressed), named by its content and named in `site.json` (`shawahid`); it has no index of its own. Built by `python3
-m render.shawahid_data build` from `data/matn` and `data/shawahid` ([data.md](data.md#shawahid)); read by
`web/src/shawahid.ts`, which has the types (`Shawahid`):

- `schema`: 1. `poems`: `shatibiyyah` and `durrah`, each a list of `[first half, second half]`, verse 1 first.
- `farsh`: by slot, `[al-Shāṭibiyyah's verses, {imām: the Durrah's}]`.
- `usul`: by rule, `shatibiyyah` and `durrah` (entries `{verses, readers?, wujuh?, words?, but_wujuh?, but_words?}`, readers as
  ruwāt) and `silent` (the ruwāt the Durrah says nothing of, who take their aṣl's verse).

A rule is a key's category (`imala_ya`), or at a stop `form:X`, `start:X`, `ends:X`, `ways:X`, `stopopt:X`. `build` refuses
to write while a rule on any word of the packs or the stop data has neither a verse nor a reason for having none; the
publish refuses a file with a verse that is not in the poem. A site or app without the file shows the pages.

## Checking

- The publish (`npm run assets` in `web/`) fails if a published file is not what the index says
  (`web/scripts/pack_contract.ts` `packTreeProblems`), if the packs' schema is not the resolver's, or if a cite still
  holds book text.
- `./mushaf build` writes test cases (a choice and the page view it must give, or its sha256) for each rāwī; `web/test/pack.test.ts` runs the web resolver against all of them. A second resolver (a native one, later)
  must pass the same vectors.
