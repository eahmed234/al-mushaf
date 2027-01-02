//! The files the engine reads: the spine (Ḥafṣ's words), `data/statements/tags.yaml` and `lexicon.yaml`, the verse counts,
//! the farsh texts and the added and empty slots.
use crate::patterns::Lexicon;
use crate::rawi::{Ruwat, inherit, inherited};
use crate::seg::{Boundary, Tags, Word, tag};
use crate::slot::Slot;
use crate::text;
use foldhash::{HashMap, HashSet};
use indexmap::{IndexMap, IndexSet};
use rayon::prelude::*;
use serde::de::DeserializeOwned;
use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};

pub type Res<T> = Result<T, String>;

/// The verse ends of a count as a tag: with the count's name after it.
pub const RAS_AY: &str = "ras_ay:";

fn read<T: DeserializeOwned>(path: &Path, opt: serde_saphyr::Options) -> Res<T> {
    let text = fs::read_to_string(path).map_err(|e| format!("{}: {e}", path.display()))?;
    serde_saphyr::from_str_with_options(&text, opt).map_err(|e| format!("{}: {e}", path.display()))
}

/// A YAML file as a type.
pub fn yaml<T: DeserializeOwned>(path: &Path) -> Res<T> {
    // (the reader's guard against a file of aliases that swells: these files are ours, and imala.yaml repeats many cites)
    read(path, serde_saphyr::options! { budget: None })
}

/// A YAML file as it is, whatever it says: of a key written twice the last, and `y` or `no` a text.
pub fn yaml_loose(path: &Path) -> Res<serde_json::Value> {
    let duplicate_keys = serde_saphyr::DuplicateKeyPolicy::LastWins;
    read(path, serde_saphyr::options! { budget: None, duplicate_keys: duplicate_keys, strict_booleans: true })
}

/// A file written whole, its folder made where there is none.
pub fn write(f: &Path, text: impl AsRef<[u8]>) -> Res<()> {
    let at = |e: std::io::Error| format!("{}: {e}", f.display());
    fs::create_dir_all(f.parent().expect("a file is in a folder")).map_err(at)?;
    fs::write(f, text).map_err(at)
}

/// Every `.yaml` file of a directory, in the order of the names, read at the same time.
pub fn yaml_dir<T: DeserializeOwned + Send>(dir: &Path) -> Res<Vec<(PathBuf, T)>> {
    yaml_files(dir)?.into_par_iter().map(|p| yaml(&p).map(|v| (p, v))).collect()
}

/// The `.yaml` files of a directory, in the order of the names.
pub fn yaml_files(dir: &Path) -> Res<Vec<PathBuf>> {
    let mut files: Vec<PathBuf> = fs::read_dir(dir)
        .map_err(|e| format!("{}: {e}", dir.display()))?
        .filter_map(|e| e.ok().map(|e| e.path()))
        .filter(|p| p.extension().is_some_and(|x| x == "yaml"))
        .collect();
    files.sort();
    Ok(files)
}

/// A word of the spine: its place and Ḥafṣ's text of it.
#[derive(Clone, Debug)]
pub struct SpineWord {
    pub slot: Slot,
    pub text: String,
}

/// The sound a reading gives a letter that its letters cannot show (an ishmām, an ikhtilās).
#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Feature {
    pub name: String,
    pub at: usize,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub of: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub into: Option<String>,
}

/// One reading of a farsh place: its text, and who reads it.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Group {
    pub text: String,
    #[serde(default)]
    pub readers: Vec<crate::rawi::Rawi>,
    #[serde(default)]
    pub khulf: Vec<crate::rawi::Rawi>,
    /// The group that holds Ḥafṣ.
    #[serde(default)]
    pub base: bool,
    /// The options of `data/farsh_books` the text realises.
    #[serde(default)]
    pub from: Option<Vec<String>>,
    /// The pages of the readings beside the twenty that the books' options name here, which are theirs alone.
    #[serde(skip)]
    beside: Vec<(crate::rawi::Rawi, Vec<String>)>,
    pub feature: Option<Feature>,
    pub wanted: Option<serde_json::Value>,
    /// The readers whose default it is, where it is not the file's first of theirs.
    #[serde(default)]
    pub first: Vec<crate::rawi::Rawi>,
}

impl Group {
    /// What tells one group's reading from another's, the key of the farsh choice: the text, and the feature where there
    /// is one.
    pub fn key(&self) -> String {
        match &self.feature {
            None => self.text.clone(),
            Some(f) => format!("{} +{}@{}", self.text, f.name, f.at),
        }
    }
    /// Its options as a reader has them.
    pub fn pages(&self, r: crate::rawi::Rawi) -> Vec<String> {
        let own = self.beside.iter().find(|x| x.0 == r).map(|x| &x.1);
        own.or(self.from.as_ref()).cloned().unwrap_or_default()
    }
    /// Sets apart the options that name none of the twenty.
    fn part(&mut self, options: &[&Opt]) {
        let Some(from) = &mut self.from else { return };
        let apart: Vec<(String, Ruwat)> = options
            .iter()
            .filter(|o| !o.readers.is_empty() && o.readers.iter().all(|r| r.parent().is_some()))
            .map(|o| (format!("{}: {}", o.cite, o.reading), o.readers))
            .filter(|(x, _)| from.contains(x))
            .collect();
        for r in apart.iter().flat_map(|x| x.1.iter()).collect::<IndexSet<_>>() {
            let of = apart.iter().filter(|x| x.1.has(r)).map(|x| x.0.clone()).collect();
            self.beside.push((r, of));
        }
        let shared = |x: &String| options.iter().any(|o| o.readers.iter().any(|r| r.parent().is_none()) && *x == format!("{}: {}", o.cite, o.reading));
        from.retain(|x| shared(x) || !apart.iter().any(|a| a.0 == *x));
    }
}

/// A farsh place (`data/farsh_text`).
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Farsh {
    pub hafs: String,
    /// Why the word is written so, with its pages: for the reader of the file.
    pub note: Option<String>,
    pub groups: Vec<Group>,
    /// The place's own stops, where its readers do not stop on the word as they read it.
    pub stops: Option<Vec<FarshStop>>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FarshStop {
    pub form: String,
    /// None: the word as read.
    pub text: Option<String>,
    pub readers: Ruwat,
    #[serde(default)]
    pub khulf: Ruwat,
    pub reading: String,
    pub cite: String,
}

/// A farsh place as the books state it (`data/farsh_books`).
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Entry {
    /// The file and the first words of the place.
    #[serde(skip)]
    pub name: String,
    pub place: Vec<Slot>,
    pub words: String,
    pub options: Vec<Opt>,
    /// The readers whose reading of the place is an uṣūl rule's, and the rule.
    pub usul: Option<serde_json::Value>,
}
#[derive(Clone, PartialEq, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Opt {
    pub readers: Ruwat,
    pub khulf: Ruwat,
    pub reading: String,
    pub cite: String,
    /// It is the muṣḥaf's own word.
    #[serde(default)]
    pub base: bool,
}

/// A word a farsh place adds after a spine word, for its readers.
#[derive(Clone, Debug, Deserialize)]
pub struct Added {
    pub id: Slot,
    pub after: Slot,
    pub readers: Ruwat,
    pub text: AddedText,
    pub cite: Vec<String>,
}
#[derive(Clone, Debug, Deserialize)]
pub struct AddedText {
    pub value: String,
}
/// A spine word a farsh place drops for its readers.
#[derive(Clone, Debug, Deserialize)]
pub struct Empty {
    pub slot: Slot,
    pub readers: Ruwat,
    pub cite: Vec<String>,
}
#[derive(Clone, Debug, Default, Deserialize)]
pub struct Slots {
    #[serde(default)]
    pub added: Vec<Added>,
    #[serde(default)]
    pub empty: Vec<Empty>,
}

/// The named pairs of the idghām ṣaghīr across two words (`saghir_letters.yaml`).
#[derive(Clone, Debug, Deserialize)]
pub struct SaghirNamed {
    pub key: String,
    pub pairs: Vec<(char, char)>,
}
#[derive(Clone, Debug, Deserialize)]
struct SaghirFile {
    named: SaghirNamed,
}

/// Where the seven counts end a verse (`data/counts.yaml`): the spine's own ends, but at the places the counts differ on.
pub struct Counts {
    /// The spine's ends: the Kūfī's.
    kufi: HashSet<Slot>,
    places: Vec<CountPlace>,
    ras_ay: HashSet<u32>,
}
#[derive(Deserialize)]
struct CountPlace {
    slot: Slot,
    ends: Vec<String>,
    /// The counts a book reports a khulf in, and the side of it that is counted.
    #[serde(default)]
    khulf: Vec<String>,
    #[serde(default = "yes")]
    khulf_default: bool,
}
fn yes() -> bool {
    true
}
impl Counts {
    fn load(path: &Path) -> Res<Counts> {
        #[derive(Deserialize)]
        struct Surah {
            #[serde(default)]
            places: Option<Vec<CountPlace>>,
        }
        #[derive(Deserialize)]
        struct RasAy {
            surahs: HashSet<u32>,
        }
        #[derive(Deserialize)]
        struct File {
            ras_ay: RasAy,
            surahs: IndexMap<u32, Surah>,
        }
        let f: File = yaml(path)?;
        let places = f.surahs.into_values().flat_map(|s| s.places.unwrap_or_default()).collect();
        Ok(Counts { kufi: HashSet::default(), places, ras_ay: f.ras_ay.surahs })
    }
    fn on(self, spine: &[SpineWord]) -> Counts {
        let last = spine.iter().enumerate().filter(|(i, w)| spine.get(i + 1).is_none_or(|x| !x.slot.same_ayah(w.slot)));
        Counts { kufi: last.map(|(_, w)| w.slot).collect(), ..self }
    }
    /// Every word after which the count ends a verse.
    pub fn ends(&self, count: &str) -> HashSet<Slot> {
        let mut at = self.kufi.clone();
        for p in &self.places {
            let has = |l: &[String]| l.iter().any(|c| c == count);
            let ends = if has(&p.khulf) { p.khulf_default } else { has(&p.ends) };
            if ends { at.insert(p.slot) } else { at.remove(&p.slot) };
        }
        at
    }
    /// The verse ends whose alifs are read by the imālah of the ruʾūs al-āy: those of the count in the sūrahs that have it.
    pub fn ras_ay(&self, count: &str) -> impl Iterator<Item = Slot> {
        self.ends(count).into_iter().filter(|s| self.ras_ay.contains(&s.surah()))
    }
}

pub struct Data {
    pub root: PathBuf,
    /// Ḥafṣ's words, the whole Qurʾān, in order.
    pub spine: Vec<SpineWord>,
    index: HashMap<Slot, u32>,
    /// `tags.yaml`.
    pub tags: IndexMap<String, Vec<Slot>>,
    pub counts: Counts,
    /// The place tags of a slot: `tags.yaml`'s, those its place in the sūrah gives, and `ras_ay:<count>` where the count ends
    /// a verse ([`Counts::ras_ay`]).
    placed: HashMap<Slot, Tags>,
    pub lexicon: Lexicon,
    /// The words of the spine that end in a sākin or bare letter, with that letter's marks off: a word ending in a kasrah
    /// is a first sākin only if the same word is written elsewhere without a vowel on its last letter (قُلِ ← قُلۡ).
    pub sakin_stems: HashSet<String>,
    /// Pairs the spine writes merged: the words whose last letter takes its sukūn in the base word, and those whose first
    /// letter's shaddah comes off.
    pub saghir_first: HashSet<Slot>,
    pub saghir_second: HashSet<Slot>,
    /// The spine's words as segments.
    pub decoded: Vec<Word>,
    pub farsh: IndexMap<Slot, Farsh>,
    pub slots: Slots,
    pub books: Vec<Entry>,
    /// The entries of `books` at a slot.
    pub booked: HashMap<Slot, Vec<u32>>,
}

/// The words of `sources/spine/hafs.jsonl`.
pub fn spine(path: &Path) -> Res<Vec<SpineWord>> {
    #[derive(Deserialize)]
    struct Item<'a> {
        id: &'a str,
        kind: &'a str,
        #[serde(default, borrow)]
        clusters: Vec<Cluster<'a>>,
    }
    #[derive(Deserialize)]
    struct Cluster<'a> {
        cps: &'a str,
    }
    let raw = fs::read_to_string(path)
        .map_err(|e| format!("{}: {e} (run tools/fetch_sources.py and tools/build_spine.py)", path.display()))?;
    let lines: Vec<&str> = raw.lines().collect();
    let words: Res<Vec<Option<SpineWord>>> = lines
        .par_iter()
        .map(|l| {
            let it: Item = serde_json::from_str(l).map_err(|e| format!("{}: {e}: {l}", path.display()))?;
            if it.kind != "word" {
                return Ok(None);
            }
            let text: Option<String> = it
                .clusters
                .iter()
                .flat_map(|c| c.cps.split_whitespace())
                .map(|c| u32::from_str_radix(&c[2..], 16).ok().and_then(char::from_u32))
                .collect();
            let bad = || format!("{}: {}", path.display(), it.id);
            Ok(Some(SpineWord { slot: Slot::parse(it.id).ok_or_else(bad)?, text: text::normalize(&text.ok_or_else(bad)?) }))
        })
        .collect();
    Ok(words?.into_iter().flatten().collect())
}

/// The slots a farsh place adds and empties (`data/spine/slots.yaml`).
pub fn slots(root: &Path) -> Res<Slots> {
    let mut s: Slots = yaml(&root.join("data/spine/slots.yaml"))?;
    s.added.iter_mut().for_each(|a| a.readers = a.readers.heirs());
    s.empty.iter_mut().for_each(|a| a.readers = a.readers.heirs());
    Ok(s)
}

/// Every farsh place, in the order of the files.
pub fn farsh(root: &Path) -> Res<IndexMap<Slot, Farsh>> {
    let files = yaml_dir::<Option<IndexMap<Slot, Farsh>>>(&root.join("data/farsh_text"))?;
    let mut all: IndexMap<Slot, Farsh> = files.into_iter().flat_map(|(_, f)| f.unwrap_or_default()).collect();
    for f in all.values_mut() {
        let named: Ruwat = f.groups.iter().flat_map(|g| g.readers.iter().chain(&g.khulf)).copied().collect();
        for (c, p) in inherited(named) {
            for g in &mut f.groups {
                [&mut g.readers, &mut g.khulf, &mut g.first].into_iter().filter(|l| l.contains(&p)).for_each(|l| l.push(c));
            }
        }
        inherit(f.stops.iter_mut().flatten().flat_map(|s| [&mut s.readers, &mut s.khulf]));
    }
    Ok(all)
}

/// See [`Data::sakin_stems`].
pub fn sakin_stems(spine: &[SpineWord]) -> HashSet<String> {
    spine
        .par_iter()
        .filter_map(|w| {
            let mut cl = text::letters(&w.text);
            let last = cl.pop()?;
            if last.vowel() || last.marks().contains(&text::SHADDA) || last.is("اى") {
                return None;
            }
            // (a final hamzah is written below its alif where the word is joined with a kasrah: يَشَإِ)
            let seat = if last.b() == 'أ' { 'إ' } else { last.b() };
            let of = |b| text::join(&[&cl[..], &[text::Cl::new(b)]].concat());
            Some([of(last.b()), of(seat)])
        })
        .flatten_iter()
        .collect()
}

impl Data {
    /// `root`: the repository; `spine_file`: `sources/spine/hafs.jsonl`, which is not in it.
    pub fn load(root: &Path, spine_file: &Path) -> Res<Data> {
        let st = root.join("data/statements");
        let (spine, ((tags, counts), (lexicon, (saghir, (farsh, slots))))) = rayon::join(
            || spine(spine_file),
            || {
                rayon::join(
                    || {
                        let tags = || yaml::<IndexMap<String, Vec<Slot>>>(&st.join("tags.yaml"));
                        rayon::join(tags, || Counts::load(&root.join("data/counts.yaml")))
                    },
                    || {
                        rayon::join(
                            || Lexicon::load(&st.join("lexicon.yaml")),
                            || {
                                rayon::join(
                                    || yaml::<SaghirFile>(&st.join("saghir_letters.yaml")),
                                    || rayon::join(|| farsh(root), || slots(root)),
                                )
                            },
                        )
                    },
                )
            },
        );
        let (spine, saghir) = (spine?, saghir?.named);
        let index: HashMap<Slot, u32> = spine.iter().enumerate().map(|(i, w)| (w.slot, i as u32)).collect();

        let mut placed: HashMap<Slot, Tags> = HashMap::default();
        let tags = tags?;
        for (name, slots) in &tags {
            let t = Tags::named(name).ok_or_else(|| format!("tags.yaml: {name} is not a tag"))?;
            slots.iter().for_each(|s| *placed.entry(*s).or_default() |= t);
        }
        let counts = counts?.on(&spine);
        for name in Tags::prefixed(RAS_AY).names() {
            let t = Tags::named(name).unwrap_or_default();
            counts.ras_ay(&name[RAS_AY.len()..]).for_each(|s| *placed.entry(s).or_default() |= t);
        }
        for (i, w) in spine.iter().enumerate() {
            let (s, next) = (w.slot, spine.get(i + 1));
            if next.is_none_or(|n| n.slot.surah() != s.surah()) {
                let t = placed.entry(s).or_default();
                *t |= tag::SURA_END;
                if s.surah() <= 113 && s.surah() != 8 {
                    *t |= tag::BEFORE_BASMALAH;
                }
            }
        }

        let sakin_stems = sakin_stems(&spine);

        let (mut saghir_first, mut saghir_second) = (HashSet::default(), HashSet::default());
        for p in spine.windows(2) {
            let (a, b) = (&p[0], &p[1]);
            let pair = |s: Slot| placed.get(&s).is_some_and(|t| t.has(tag::SAGHIR_PAIR));
            if !(pair(a.slot) && pair(b.slot)) || a.slot.surah() != b.slot.surah() {
                continue;
            }
            let (la, lb) = (text::letters(&a.text), text::letters(&b.text));
            if let (Some(x), Some(y)) = (la.last(), lb.first())
                && x.marks().is_empty()
                && y.has(text::SHADDA)
                && saghir.pairs.contains(&(x.b(), y.b()))
            {
                saghir_first.insert(a.slot);
                saghir_second.insert(b.slot);
            }
        }
        let decoded = spine
            .par_iter()
            .map(|w| crate::decode::decode(&w.text).map_err(|e| format!("{}: {e}", w.slot)))
            .collect::<Res<Vec<Word>>>()?;
        let mut books = Vec::new();
        for (p, es) in yaml_dir::<Option<Vec<Entry>>>(&root.join("data/farsh_books"))? {
            let file = p.file_name().and_then(|n| n.to_str()).unwrap_or_default().to_owned();
            books.extend(es.unwrap_or_default().into_iter().map(|e| {
                let place: Vec<_> = e.place.iter().take(3).map(|s| s.to_string()).collect();
                Entry { name: format!("{file}:{}", place.join(" ")), ..e }
            }));
        }
        books.iter_mut().for_each(|e| inherit(e.options.iter_mut().flat_map(|o| [&mut o.readers, &mut o.khulf])));
        let mut booked: HashMap<Slot, Vec<u32>> = HashMap::default();
        for (i, e) in books.iter().enumerate() {
            for s in e.place.iter().collect::<IndexSet<_>>() {
                booked.entry(*s).or_default().push(i as u32);
            }
        }
        let mut farsh = farsh?;
        for (s, f) in &mut farsh {
            let options: Vec<&Opt> = booked.get(s).into_iter().flatten().flat_map(|i| &books[*i as usize].options).collect();
            f.groups.iter_mut().for_each(|g| g.part(&options));
        }
        Ok(Data {
            root: root.to_owned(),
            spine,
            index,
            tags,
            counts,
            placed,
            lexicon: lexicon?,
            sakin_stems,
            saghir_first,
            saghir_second,
            decoded,
            farsh,
            slots: slots?,
            books,
            booked,
        })
    }

    /// The position of a spine word.
    pub fn at(&self, s: Slot) -> Option<usize> {
        self.index.get(&s).map(|i| *i as usize)
    }
    pub fn text(&self, s: Slot) -> Option<&str> {
        self.at(s).map(|i| self.spine[i].text.as_str())
    }
    /// Ḥafṣ's word at a spine slot, or an added slot's own text.
    pub fn hafs_text(&self, s: Slot) -> &str {
        self.text(s).or_else(|| self.slots.added.iter().find(|a| a.id == s).map(|a| a.text.value.as_str())).unwrap_or("")
    }
    /// What the muṣḥaf writes at the boundary after a slot.
    pub fn sign(&self, s: Slot) -> Boundary {
        self.at(s).map_or_else(Boundary::default, |i| Boundary { pause_back: None, line_back: None, ..self.decoded[i].end })
    }
    /// The tags a slot's place gives its word.
    pub fn placed(&self, s: Slot) -> Tags {
        self.placed.get(&s).copied().unwrap_or_default()
    }
    /// The slots that carry a place tag.
    pub fn places(&self, t: Tags) -> impl Iterator<Item = Slot> {
        self.placed.iter().filter(move |(_, x)| x.has(t)).map(|(s, _)| *s)
    }
}
