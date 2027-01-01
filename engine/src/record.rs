//! The model's own readings as hashes, one row for each rāwī and sūrah (`tests/recorded/model.json`).
//!
//! A row reads the sūrah through with its marks and its choices, every other reading a single switch gives (and the pairs
//! of switches that meet on a word, and those a refused switch needs), and each āyah stopped on with every stop form. Any
//! change to what the engine reads, or to what it says of it, moves a hash.
use crate::canonical;
use crate::choices::{Choices, Resolved, Stop};
use crate::data::Res;
use crate::engine::Engine;
use crate::rawi::Rawi;
use crate::rules::waqf::Position;
use crate::slot::Slot;
use crate::span::{Chosen, Ref};
use crate::statements::Pages;
use crate::words::Word;
use foldhash::HashMap;
use indexmap::IndexMap;
use serde::Serialize;
use std::collections::{BTreeMap, BTreeSet};

/// Under what a word of a capture is read.
#[derive(Clone, Copy)]
pub enum Under<'a> {
    /// The sūrah read through.
    Read,
    /// The same with its end stopped on.
    End,
    Switch(&'a Chosen),
    /// The āyah stopped on, by its default form or by the one of the name.
    Stop(Option<&'a str>),
}
/// Who looks on at a capture: shown each reading with the letters its words are written from ([`crate::audit`]).
pub trait Watch<'e> {
    fn see(&mut self, c: &Choices<'e>, under: Under, r: &Resolved, words: &[Word<'e>]);
}
/// Nobody.
impl<'e> Watch<'e> for () {
    fn see(&mut self, _: &Choices<'e>, _: Under, _: &Resolved, _: &[Word<'e>]) {}
}

/// The texts a word may have, by its slot; none for a word with no written text.
pub type Candidates = BTreeMap<Slot, BTreeSet<String>>;

/// Everything a row reads.
#[derive(Serialize)]
pub struct Capture<'e> {
    pub marked: Vec<Word<'e>>,
    pub plain_sha: String,
    pub at_end: Vec<Word<'e>>,
    pub choices: IndexMap<String, IndexMap<String, Pages>>,
    /// Every text a slot may have.
    pub candidates: Candidates,
    pub switches: Vec<Switch<'e>>,
    pub stops: Vec<AyahStop<'e>>,
}

impl<'e> Capture<'e> {
    /// With the hash of the sūrah read without marks, which [`capture_seen`] leaves out.
    pub fn whole(self, plain: &[Word<'e>]) -> Capture<'e> {
        Capture { plain_sha: digest(plain), ..self }
    }
}

/// A choice and the words it changes, or why it may not be read.
#[derive(Clone, Serialize)]
pub struct Switch<'e> {
    pub choice: Chosen,
    #[serde(flatten)]
    pub read: Read<'e>,
}
#[derive(Clone, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Read<'e> {
    Words(BTreeMap<Slot, Word<'e>>),
    Error(String),
}
impl<'e> Read<'e> {
    /// A reading as its differences from the default's words.
    fn of(r: Res<Vec<Word<'e>>>, default: &HashMap<Slot, &Word<'e>>) -> Read<'e> {
        match r {
            Err(e) => Read::Error(e),
            Ok(ws) => Read::Words(ws.into_iter().filter(|w| default.get(&w.slot) != Some(&w)).map(|w| (w.slot, w)).collect()),
        }
    }
}

#[derive(Serialize)]
pub struct AyahStop<'e> {
    pub ayah: u32,
    pub words: Vec<Word<'e>>,
    pub waqf: BTreeMap<String, StopForm<'e>>,
    /// The keys whose forms the stop has.
    pub keys: BTreeSet<&'static str>,
}
#[derive(Serialize)]
#[serde(untagged)]
pub enum StopForm<'e> {
    Words(BTreeMap<Slot, Word<'e>>),
    Error { error: String },
}

fn by_slot<'a, 'e>(ws: &'a [Word<'e>]) -> HashMap<Slot, &'a Word<'e>> {
    ws.iter().map(|w| (w.slot, w)).collect()
}

pub fn digest(x: &(impl Serialize + ?Sized)) -> String {
    canonical::sha256(canonical::json(x).expect("a record is JSON"))[..16].to_owned()
}

/// The readings one switch gives, those of a refused switch with one of another key, and those of two switches whose rules
/// meet on a word.
pub fn switches<'e>(
    c: &Choices<'e>,
    list: &IndexMap<String, IndexMap<String, Pages>>,
    plain: &[Word<'e>],
    watch: &mut impl Watch<'e>,
) -> Vec<Switch<'e>> {
    let default = by_slot(plain);
    let mut done: HashMap<Vec<(String, String)>, Read> = HashMap::default();
    let mut out = vec![];
    let mut read = |pairs: &[(&String, &String)]| -> bool {
        let choice: Chosen = pairs.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect();
        let mut key: Vec<_> = choice.iter().map(|(k, v)| (k.clone(), v.clone())).collect();
        key.sort();
        let mut one = || c.read_any_seen(&choice, |c, r, words| watch.see(c, Under::Switch(&choice), r, words));
        let read = done.entry(key).or_insert_with(|| Read::of(one(), &default)).clone();
        let ok = matches!(read, Read::Words(_));
        out.push(Switch { choice, read });
        ok
    };
    let others = |k: &str| list[k].keys().skip(1);
    for k in list.keys() {
        for v in others(k) {
            if !read(&[(k, v)]) {
                for k2 in list.keys().filter(|x| *x != k) {
                    for v2 in others(k2) {
                        read(&[(k, v), (k2, v2)]);
                    }
                }
            }
        }
    }
    let mut pairs = BTreeSet::new();
    for w in plain {
        let cat = |c: &str| w.rules.iter().any(|r| r.cat == c);
        let here: BTreeSet<&String> = list
            .iter()
            .filter(|(k, vs)| {
                let at = k.split_once('@');
                vs.len() > 1 && (cat(k) || at.is_some_and(|(c, s)| cat(c) && s == w.slot.to_string()))
            })
            .map(|(k, _)| k)
            .collect();
        for (i, a) in here.iter().enumerate() {
            pairs.extend(here.iter().skip(i + 1).map(|b| (*a, *b)));
        }
    }
    for (a, b) in pairs {
        for va in others(a) {
            for vb in others(b) {
                read(&[(a, va), (b, vb)]);
            }
        }
    }
    out.sort_by_cached_key(|s| canonical::json(&s.choice).expect("a choice is JSON"));
    out
}

/// Every text of the words of a passage: the default reading's, and those of its [`switches`].
pub fn candidates(plain: &[Word], switches: &[Switch]) -> Candidates {
    let mut out: Candidates = plain.iter().map(|w| (w.slot, w.text.iter().cloned().collect())).collect();
    for s in switches {
        if let Read::Words(ws) = &s.read {
            for (slot, w) in ws {
                out.entry(*slot).or_default().extend(w.text.clone());
            }
        }
    }
    out
}

/// The keys of a stop's forms: by the hamzahs they change.
fn stop_keys(c: &Choices) -> BTreeSet<&'static str> {
    let mut out = BTreeSet::new();
    for (_, f) in &c.forms {
        let Stop::Hamzah(combo) = f else { continue };
        for (h, _) in combo {
            match h.position {
                Position::Final => drop(out.insert("hamz_waqf_final")),
                Position::Mid => drop(out.insert(if h.zaid { "hamz_waqf_zaid" } else { "hamz_waqf_mid" })),
                Position::Initial => {}
            }
            if h.zaid && h.vowel.is_some() {
                out.insert("waqf_zaid_order");
            }
        }
    }
    out
}

pub fn capture<'e>(e: &'e Engine, r: Rawi, sura: u32) -> Res<Capture<'e>> {
    let (c, plain) = capture_seen(e, r, sura, &mut ())?;
    Ok(c.whole(&plain))
}

/// A reading of the passage, shown to who looks on.
fn read<'e>(c: &Choices<'e>, choice: &Chosen, marks: bool, under: Under, watch: &mut impl Watch<'e>) -> Res<Vec<Word<'e>>> {
    let r = c.resolve(choice, marks)?;
    let words = c.words(&r, marks)?;
    watch.see(c, under, &r, &words);
    Ok(words)
}

/// The same with who looks on, and the sūrah read without marks: the words themselves in place of their hash, which is empty.
pub fn capture_seen<'e>(e: &'e Engine, r: Rawi, sura: u32, watch: &mut impl Watch<'e>) -> Res<(Capture<'e>, Vec<Word<'e>>)> {
    let (whole, none) = (Ref::sura(sura), Chosen::new());
    let c = e.choices(r, whole, Some(false), &none, true)?;
    let marked = read(&c, &none, true, Under::Read, watch)?;
    let plain = c.read(&none, false)?;
    let at_end = read(&e.choices(r, whole, None, &none, false)?, &none, false, Under::End, watch)?;
    let choices = c.list();
    let switches = switches(&c, &choices, &plain, watch);
    let candidates = candidates(&plain, &switches);
    let mut ayat: Vec<u32> = marked.iter().map(|w| w.slot.ayah()).collect();
    ayat.dedup();
    let mut stops = vec![];
    for ayah in ayat {
        let c = e.choices(r, Ref::ayah(sura, ayah), None, &none, true)?;
        let words = read(&c, &none, true, Under::Stop(None), watch)?;
        let default = by_slot(&words);
        let mut waqf = BTreeMap::new();
        if c.forms.len() > 1 {
            for (l, _) in &c.forms {
                let form = [("waqf".into(), l.clone())].into_iter().collect();
                let read = Read::of(read(&c, &form, true, Under::Stop(Some(l)), watch), &default);
                waqf.insert(l.clone(), match read {
                    Read::Words(w) => StopForm::Words(w),
                    Read::Error(error) => StopForm::Error { error },
                });
            }
        }
        let keys = stop_keys(&c);
        stops.push(AyahStop { ayah, words, waqf, keys });
    }
    Ok((Capture { marked, plain_sha: String::new(), at_end, choices, candidates, switches, stops }, plain))
}

/// The row: the default reading, every other reading, every stop.
pub fn hashes(c: &Capture) -> [String; 3] {
    #[derive(Serialize)]
    struct Default<'a, 'e> {
        marked: &'a [Word<'e>],
        plain_sha: &'a str,
        at_end: &'a [Word<'e>],
        choices: &'a IndexMap<String, IndexMap<String, Pages>>,
    }
    #[derive(Serialize)]
    struct Others<'a, 'e> {
        candidates: &'a BTreeMap<Slot, BTreeSet<String>>,
        switches: &'a [Switch<'e>],
    }
    [
        digest(&Default { marked: &c.marked, plain_sha: &c.plain_sha, at_end: &c.at_end, choices: &c.choices }),
        digest(&Others { candidates: &c.candidates, switches: &c.switches }),
        digest(&c.stops),
    ]
}
