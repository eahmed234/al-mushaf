//! The madd data: for each page of a rāwī, the letter each of its madd rules puts its sign on, for the reader's madd signs
//! (docs/packs.md, "Madd data"). Beside the packs, not in them: its own files and index, as the stop data's are.
//!
//! It decides no reading. The places are [`madd_place`]'s, read from the pages of the pack bundles: a page's words, and every
//! variant of a word under another choice; and the words as the page's stops draw them, from the stop data. `madd_data/{layout}/` holds:
//!
//! - `{rawi}/{bundle}.json`: [`File`], per page the places and the `base` they were made against, the hash of the pack page's
//!   view: a reader draws no sign where its pack page's view has another;
//! - `index.json`: [`Index`], per bundle its pages, bytes and sha256.
use crate::canonical::sha256;
use crate::data::{Res, write};
use crate::keys::Sign;
use crate::madd_place::{self as place, ALIFS, BETWEEN, Item, Of, Page, Places, RULE, Row, Rule, badal_listed,
    munfasil_of, signless, unread_maddahs};
use crate::rawi::Rawi;
use crate::stops::{self, view_hash};
use indexmap::IndexMap;
use rayon::prelude::*;
use serde::de::{DeserializeOwned, IgnoredAny};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use std::sync::Arc;

pub const SCHEMA: u32 = 1;

/// A bundle's file.
#[derive(Serialize, Deserialize)]
struct File<P> {
    schema: u32,
    rawi: String,
    layout: String,
    bundle: String,
    /// The packs' schema.
    pack: u32,
    alifs: IndexMap<String, u8>,
    pages: IndexMap<u32, P>,
}
#[derive(Serialize, Deserialize)]
struct PagePlaces<P> {
    base: String,
    places: P,
}

/// The build's record of its bundles, by `rāwī/pNNN-NNN`.
#[derive(Serialize, Deserialize)]
struct Index {
    schema: u32,
    layout: String,
    ruwat: Vec<String>,
    bundles: IndexMap<String, Entry>,
}
#[derive(Clone, Serialize, Deserialize)]
pub struct Entry {
    pub pages: Vec<u32>,
    pub bytes: usize,
    pub sha256: String,
}

/// What is read of a bundle of the packs, and of their index.
#[derive(Deserialize)]
struct PackBundle {
    layout: String,
    pages: IndexMap<u32, Page<'static>>,
}
#[derive(Deserialize)]
struct PackIndex {
    schema: u32,
    bundles: BTreeMap<String, IgnoredAny>,
}
impl PackIndex {
    /// The bundles of a rāwī.
    fn of(&self, r: Rawi) -> impl Iterator<Item = &str> {
        self.bundles.keys().map(|k| k.as_str()).filter(move |k| k.split('/').next() == Some(r.name()))
    }
}

fn read<T: DeserializeOwned>(f: &Path) -> Res<T> {
    let b = std::fs::read(f).map_err(|e| format!("{}: {e}", f.display()))?;
    serde_json::from_slice(&b).map_err(|e| format!("{}: {e}", f.display()))
}
/// The hash of a pack page's default view.
fn base(p: &Page) -> Res<String> {
    view_hash(&p.view)
}
/// The lengths of a reading's files, by its id.
fn lengths(rawi: &str) -> IndexMap<String, u8> {
    let between = Rawi::parse(rawi).and_then(Rawi::parent).map_or(&[][..], |_| &BETWEEN[..]);
    ALIFS.iter().chain(between).map(|(w, n)| (w.to_string(), *n)).collect()
}

/// The madd data of one page layout, beside its packs.
pub struct MaddData {
    layout: String,
    packs: PathBuf,
    /// The folder of the stop data; none: the places are the pages' alone.
    stops: Option<PathBuf>,
    out: PathBuf,
    listed: BTreeSet<String>,
}
/// A page with its places, and the words a stop writes with a maddah of no length (the word, the form, the text).
struct Placed<'p> {
    n: u32,
    page: &'p Page<'p>,
    places: Places,
    left: Vec<(String, String, String)>,
}

impl MaddData {
    /// `packs`, `stops` and `out`: the folders of the packs (`pack/`), of the stop data (`stop/`) and of the madd data
    /// (`madd_data/`).
    pub fn new(root: &Path, packs: &Path, stops: Option<&Path>, out: &Path, layout: &str) -> Res<MaddData> {
        let stops = stops.map(|s| s.join(layout));
        Ok(MaddData { layout: layout.into(), packs: packs.join(layout), stops, out: out.join(layout), listed: badal_listed(root)? })
    }
    fn pack_index(&self) -> Res<PackIndex> {
        read(&self.packs.join("index.json"))
    }
    fn pack_file(&self, key: &str) -> PathBuf {
        self.packs.join(format!("{key}.json"))
    }
    fn file(&self, key: &str) -> PathBuf {
        self.out.join(format!("{key}.json"))
    }
    /// The keys of the bundles of these ruwāt in the pack index; an error for a rāwī with none.
    fn wanted<'a>(&self, packs: &'a PackIndex, ruwat: &[Rawi]) -> Res<Vec<&'a str>> {
        let mut out = vec![];
        for r in ruwat {
            let n = out.len();
            out.extend(packs.of(*r));
            if out.len() == n {
                return Err(format!("madd data: no pack bundles of {} in {}", r.name(), self.packs.join("index.json").display()));
            }
        }
        Ok(out)
    }

    /// The pages of a pack bundle in order, each with its places and its stops'.
    fn places<'p>(&self, key: &str, pack: &'p IndexMap<u32, Page<'p>>) -> Res<Vec<Placed<'p>>> {
        let mut pages: Vec<(u32, &Page)> = pack.iter().map(|(n, p)| (*n, p)).collect();
        pages.sort_by_key(|p| p.0);
        let munfasil = munfasil_of(pack.values());
        let stops: Option<stops::Bundle> = self.stops.as_ref().map(|d| read(&d.join(format!("{key}.json")))).transpose()?;
        let one = |(n, page): (u32, &'p Page<'p>)| {
            let mut places = RULE.page_side(page, munfasil, &self.listed);
            let mut left = vec![];
            if let Some(b) = &stops {
                let of = b.page(n)?.ok_or_else(|| format!("{key} page {n}: no stop data"))?;
                if of.base != base(page)? {
                    return Err(format!("{key} page {n}: the stop data is made against another view than the pack page's"));
                }
                left = RULE.stop_side(&mut places, page, &of, munfasil, &self.listed);
            }
            Ok(Placed { n, page, places, left })
        };
        pages.into_iter().map(one).collect()
    }

    /// A bundle made from the pages of the pack's, of pack schema `schema`, and written: its entry in the index.
    fn bundle(&self, key: &str, pack: &IndexMap<u32, Page>, schema: u32) -> Res<Entry> {
        let (rawi, bundle) = key.split_once('/').ok_or_else(|| format!("{key}: no bundle"))?;
        let page = |p: Placed| Ok((p.n, PagePlaces { base: base(p.page)?, places: p.places }));
        let pages: IndexMap<u32, PagePlaces<Places>> = self.places(key, pack)?.into_iter().map(page).collect::<Res<_>>()?;
        let numbers = pages.keys().copied().collect();
        let alifs = lengths(rawi);
        let (rawi, bundle, layout) = (rawi.to_owned(), bundle.to_owned(), self.layout.clone());
        let file = File { schema: SCHEMA, rawi, layout, bundle, pack: schema, alifs, pages };
        let text = serde_json::to_string(&file).map_err(|e| e.to_string())? + "\n";
        write(&self.file(key), &text)?;
        Ok(Entry { pages: numbers, bytes: text.len(), sha256: sha256(&text) })
    }

    /// The index of the bundles made and, of the other ruwāt, those an earlier build left whose packs are still there. Every
    /// other file is taken out.
    pub fn index(&self, made: Vec<(String, Entry)>) -> Res<()> {
        let packs = self.pack_index()?;
        let before = read::<Index>(&self.out.join("index.json")).ok().filter(|i| i.schema == SCHEMA && i.layout == self.layout);
        let mut before = before.map(|i| i.bundles).unwrap_or_default();
        let rawi = |k: &str| k.split('/').next().unwrap_or_default().to_owned();
        let built: BTreeSet<String> = made.iter().map(|m| rawi(&m.0)).collect();
        before.retain(|k, _| !built.contains(&rawi(k)));
        before.extend(made);
        let (mut ruwat, mut bundles) = (vec![], IndexMap::new());
        for r in Rawi::all() {
            let n = bundles.len();
            bundles.extend(packs.of(r).filter_map(|k| before.get(k).map(|e| (k.to_owned(), e.clone()))));
            if bundles.len() > n {
                ruwat.push(r.name().to_owned());
            }
        }
        for f in self.files()?.iter().filter(|f| !bundles.contains_key(f.trim_end_matches(".json"))) {
            std::fs::remove_file(self.out.join(f)).map_err(|e| format!("{f}: {e}"))?;
        }
        let index = Index { schema: SCHEMA, layout: self.layout.clone(), ruwat, bundles };
        write(&self.out.join("index.json"), &(serde_json::to_string(&index).map_err(|e| e.to_string())? + "\n"))
    }

    /// The bundles of these ruwāt and the index, from the packs on disk.
    pub fn build(&self, ruwat: &[Rawi]) -> Res<Vec<(String, Entry)>> {
        let packs = self.pack_index()?;
        let one = |key: &&str| {
            let f = self.pack_file(key);
            let text = std::fs::read_to_string(&f).map_err(|e| format!("{}: {e}", f.display()))?;
            let pack: PackBundle = serde_json::from_str(&text).map_err(|e| format!("{key}: {e}"))?;
            if pack.layout != self.layout {
                return Err(format!("madd data: {key} is a pack of {}, not of {}", pack.layout, self.layout));
            }
            Ok((key.to_string(), self.bundle(key, &pack.pages, packs.schema)?))
        };
        let made: Vec<(String, Entry)> = self.wanted(&packs, ruwat)?.par_iter().map(one).collect::<Res<_>>()?;
        self.index(made.clone())?;
        Ok(made)
    }

    /// The bundles' files there are, `rāwī/pNNN-NNN.json`, and any other `.json` beside the index.
    fn files(&self) -> Res<BTreeSet<String>> {
        let mut out = BTreeSet::new();
        let mut dirs = vec![self.out.clone()];
        while let Some(d) = dirs.pop() {
            for f in std::fs::read_dir(&d).map_err(|e| format!("{}: {e}", d.display()))? {
                let f = f.map_err(|e| e.to_string())?.path();
                if f.is_dir() {
                    dirs.push(f);
                } else if f.extension().is_some_and(|x| x == "json") {
                    out.insert(f.strip_prefix(&self.out).expect("under it").to_string_lossy().replace('\\', "/"));
                }
            }
        }
        out.remove("index.json");
        Ok(out)
    }

    /// The ruwāt the packs beside it have.
    pub fn packed(&self) -> Res<Vec<Rawi>> {
        let packs = self.pack_index()?;
        Ok(Rawi::all().filter(|r| packs.of(*r).next().is_some()).collect())
    }

    /// What is wrong between the files as written and the packs beside them, a line each, and how many pages were placed again.
    ///
    /// The index: its schema and layout; the ruwāt it lists, exactly `all`; an entry for every pack bundle of them and none
    /// besides; no file it does not list. Each file of `ruwat`: its bytes, sha256 and pages as its entry says; its rāwī, name,
    /// schemas and lengths; a page for every page of the pack bundle and none besides; each page's `base` the hash of the pack
    /// page's view; no rule without a letter for its sign ([`letterless`]); no maddah without a length ([`unread`]); and every
    /// page's places those the pack page and its stops give, placed again.
    pub fn problems(&self, ruwat: &[Rawi], all: &[Rawi]) -> Res<(Vec<String>, usize)> {
        let f = self.out.join("index.json");
        if !f.exists() {
            return Ok((vec![format!("{}: missing (build it: ./mushaf build)", f.display())], 0));
        }
        let idx: Index = read(&f)?;
        let mut bad = vec![];
        if idx.schema != SCHEMA {
            bad.push(format!("index: schema {}, this is {SCHEMA}", idx.schema));
        }
        if idx.layout != self.layout {
            bad.push(format!("index: layout {}", idx.layout));
        }
        let names = |rs: &[Rawi]| rs.iter().map(|r| r.name().to_owned()).collect::<Vec<_>>();
        let sorted = |mut x: Vec<String>| {
            x.sort();
            x
        };
        if sorted(idx.ruwat.clone()) != sorted(names(all)) {
            bad.push(format!("index: built for {:?}, wanted {:?}", idx.ruwat, names(all)));
        }
        let packs = self.pack_index()?;
        let want: BTreeSet<&str> = self.wanted(&packs, all)?.into_iter().collect();
        let listed: BTreeSet<&str> = idx.bundles.keys().map(|k| k.as_str()).collect();
        bad.extend(listed.difference(&want).map(|k| format!("{k}: in the index, no pack bundle of it")));
        bad.extend(want.difference(&listed).map(|k| format!("{k}: no entry in the index")));
        let files = self.files()?;
        bad.extend(files.iter().filter(|f| !listed.contains(f.trim_end_matches(".json"))).map(|f| format!("{f}: a file the index does not list")));
        let mut keys = self.wanted(&packs, ruwat)?;
        keys.sort();
        let held = keys.par_iter().filter_map(|k| idx.bundles.get(*k).map(|e| self.held(k, e, packs.schema)));
        let mut again = 0;
        for (faults, pages) in held.collect::<Res<Vec<_>>>()? {
            bad.extend(faults);
            again += pages;
        }
        Ok((bad, again))
    }

    /// One bundle's file held to its entry in the index and its pack bundle: the faults, and the pages placed again.
    fn held(&self, key: &str, e: &Entry, schema: u32) -> Res<(Vec<String>, usize)> {
        let Ok(raw) = std::fs::read(self.file(key)) else { return Ok((vec![format!("{key}: its file is missing")], 0)) };
        let mut bad = vec![];
        let mut say = |what: String| bad.push(format!("{key}{what}"));
        if raw.len() != e.bytes {
            say(format!(": {} bytes, the index says {}", raw.len(), e.bytes));
        }
        if sha256(&raw) != e.sha256 {
            say(": sha256 is not the index's".into());
        }
        let b: File<PagePlaces<Value>> = match serde_json::from_slice(&raw) {
            Ok(b) => b,
            Err(e) => {
                say(format!(": not madd data: {e}"));
                return Ok((bad, 0));
            }
        };
        if format!("{}/{}", b.rawi, b.bundle) != key || b.schema != SCHEMA || b.layout != self.layout {
            say(format!(": the file is {}/{} schema {} layout {}", b.rawi, b.bundle, b.schema, b.layout));
        }
        if b.pack != schema {
            say(format!(": made against pack schema {}, the packs are {schema}", b.pack));
        }
        if b.alifs != lengths(&b.rawi) {
            say(format!(": alifs {:?}, the lengths are {:?}", b.alifs, lengths(&b.rawi)));
        }
        let pack: PackBundle = read(&self.pack_file(key))?;
        if pack.layout != self.layout {
            say(format!(": the pack bundle is of {}, not of {}", pack.layout, self.layout));
        }
        let (ours, theirs): (BTreeSet<u32>, BTreeSet<u32>) = (b.pages.keys().copied().collect(), pack.pages.keys().copied().collect());
        for p in theirs.difference(&ours) {
            say(format!(" page {p}: in the pack bundle, not in the madd data"));
        }
        for p in ours.difference(&theirs) {
            say(format!(" page {p}: in the madd data, not in the pack bundle"));
        }
        let ours: Vec<u32> = ours.into_iter().collect();
        if e.pages != ours {
            say(format!(": the index lists pages {:?}, the file has {ours:?}", e.pages));
        }
        let mut again = 0;
        for Placed { n: p, page, places, left } in self.places(key, &pack.pages)? {
            let Some(got) = b.pages.get(&p) else { continue };
            let base = base(page)?;
            if got.base != base {
                say(format!(" page {p}: made against view {}, the pack page's is {base}", got.base));
            }
            for (slot, cat, wajh) in signless(page) {
                say(format!(" page {p}: {slot} {cat} {wajh}: a length of a kind with no sign"));
            }
            if let Ok(rows) = Places::deserialize(&got.places) {
                for (slot, cat, wajh) in letterless(&rows) {
                    say(format!(" page {p}: {slot} {cat} {wajh}: no letter for its sign"));
                }
                // (of a stop's text, `left` says it, by the form)
                let paged = RULE.page_side(page, None, &self.listed);
                for (slot, text) in unread(&rows).into_iter().filter(|(s, t)| paged.get(*s).is_some_and(|x| x.contains_key(*t))) {
                    say(format!(" page {p}: {slot} {text}: a maddah with no length"));
                }
                for (slot, form, text) in left {
                    say(format!(" page {p}: {slot} {text}, stopped on ({form}): a maddah with no length"));
                }
            }
            if got.places != serde_json::to_value(places).map_err(|e| e.to_string())? {
                say(format!(" page {p}: the places are not those the pack page gives"));
            }
            again += 1;
        }
        Ok((bad, again))
    }
}

/// (word, rule, wajh) of every rule of a page that has no letter for its sign: its length would be chosen and nothing drawn.
/// The plural mīm read with sukūn has no madd and no letter.
pub fn letterless(places: &Places) -> Vec<(&str, &str, &str)> {
    let rows = places.iter().flat_map(|(slot, texts)| texts.values().flatten().map(move |r| (slot, r)));
    let bare = rows.filter(|(_, r)| r.cp.is_none()).map(|(slot, r)| (slot.as_str(), r.cat.as_str(), r.wajh.as_deref().unwrap_or("")));
    bare.filter(|x| (x.1, x.2) != ("silah_mim_hamza", "sukun")).collect()
}

/// (word, text) of every word of a page with a maddah in its text that no row gives a length: the page would show the ordinary
/// maddah there, which says tawassuṭ, for a length nobody read.
pub fn unread(places: &Places) -> Vec<(&str, &str)> {
    let texts = places.iter().flat_map(|(slot, texts)| texts.iter().map(move |(t, rows)| (slot.as_str(), t.as_str(), rows)));
    texts.filter(|x| !unread_maddahs(x.1, x.2).is_empty()).map(|x| (x.0, x.1)).collect()
}

/// A question of another language about the places and the data. `rule`: the rule with a part of it taken out, for a test.
#[derive(Deserialize)]
#[serde(tag = "of", rename_all = "snake_case")]
pub enum Question {
    /// The lengths, and the kinds of the signs.
    Names,
    BadalListed,
    /// Each letter of a text: its place, and what it is to a madd.
    Letters { text: String },
    /// The letters of a word a rule may take, or why it has none.
    Candidates(Asked),
    /// The letter of the `nth` of the word's `many` rules, or why it has none.
    Place { nth: usize, many: usize, #[serde(flatten)] word: Asked },
    TextPlaces { text: String, nxt: Option<String>, taken: Vec<usize> },
    UnreadMaddahs { text: String, rows: Vec<Row> },
    Alifs { cat: String, wajh: Option<String> },
    MunfasilOf { pages: Vec<Page<'static>> },
    /// The word items of a page: each one's word, and the text of the word after it.
    PageItems { page: Page<'static> },
    WordPlaces { item: Item<'static>, nxt: Option<String> },
    PageSide { page: Page<'static>, munfasil: Option<String>, #[serde(default)] rule: Rule },
    BaseHash { view: Value },
    Letterless { places: Places },
    Build(Folders),
    Problems(Folders),
}
#[derive(Deserialize)]
pub struct Asked {
    text: String,
    cat: String,
    nxt: Option<String>,
    #[serde(default)]
    listed: bool,
    #[serde(default)]
    isqat: bool,
    #[serde(default)]
    rule: Rule,
}
impl Asked {
    fn of(&self) -> Of<'_> {
        Of { nxt: self.nxt.as_deref(), listed: self.listed, isqat: self.isqat }
    }
}
/// A layout's packs and madd data, and the ruwāt asked of. With no `stops`, the pages' words alone.
#[derive(Deserialize)]
pub struct Folders {
    packs: PathBuf,
    #[serde(default)]
    stops: Option<PathBuf>,
    out: PathBuf,
    layout: String,
    ruwat: Vec<Rawi>,
}
impl Folders {
    fn data(&self, root: &Path) -> Res<MaddData> {
        MaddData::new(root, &self.packs, self.stops.as_deref(), &self.out, &self.layout)
    }
}

impl Question {
    /// `listed`: the badal's listed words ([`badal_listed`]), where they are asked for.
    pub fn answer(self, root: &Path, listed: impl Fn() -> Res<Arc<BTreeSet<String>>>) -> Res<Value> {
        #[derive(Serialize)]
        struct Letter {
            at: place::Range,
            hamzah: bool,
            carries_alif: bool,
            madd_letter: bool,
        }
        let kinds = |s| place::signed(s).collect::<Vec<_>>();
        let value = |x: Result<Value, serde_json::Error>| x.map_err(|e| e.to_string());
        value(match self {
            Question::Names => serde_json::to_value((lengths(""), kinds(Sign::Length), kinds(Sign::Square))),
            Question::BadalListed => serde_json::to_value(&*listed()?),
            Question::Letters { text } => {
                let cls = place::letters(&text);
                let one = |(k, at): (usize, place::Range)| Letter {
                    at,
                    hamzah: place::hamzah(&cls[k]),
                    carries_alif: place::carries_alif(&cls[k]),
                    madd_letter: place::madd_letter(&cls, k),
                };
                serde_json::to_value(place::ranges(&text).into_iter().enumerate().map(one).collect::<Vec<_>>())
            }
            Question::Candidates(w) => serde_json::to_value(w.rule.candidates(&place::letters(&w.text), &w.cat, w.of())),
            Question::Place { nth, many, word: w } => serde_json::to_value(w.rule.place(&w.text, &w.cat, w.of(), nth, many)),
            Question::TextPlaces { text, nxt, taken } => {
                serde_json::to_value(RULE.text_places(&place::letters(&text), nxt.as_deref(), &taken))
            }
            Question::UnreadMaddahs { text, rows } => serde_json::to_value(unread_maddahs(&text, &rows)),
            Question::Alifs { cat, wajh } => serde_json::to_value(place::alifs(&cat, wajh.as_deref())),
            Question::MunfasilOf { pages } => serde_json::to_value(munfasil_of(pages.iter())),
            Question::PageItems { page } => serde_json::to_value(place::page_items(&page).iter().map(|(i, n)| (&i.slot, n)).collect::<Vec<_>>()),
            Question::WordPlaces { item, nxt } => serde_json::to_value(RULE.word_places(&item, nxt.as_deref(), &*listed()?)),
            Question::PageSide { page, munfasil, rule } => {
                serde_json::to_value(rule.page_side(&page, munfasil.as_deref(), &*listed()?))
            }
            Question::BaseHash { view } => serde_json::to_value(view_hash(&view)?),
            Question::Letterless { places } => serde_json::to_value(letterless(&places)),
            Question::Build(f) => serde_json::to_value(f.data(root)?.build(&f.ruwat)?),
            Question::Problems(f) => serde_json::to_value(f.data(root)?.problems(&f.ruwat, &f.ruwat)?),
        })
    }
}
