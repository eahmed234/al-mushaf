//! The model's own readings as hashes, one row for each rāwī and sūrah (`tests/recorded/model.json`).
//!
//! A row reads the sūrah through with its marks and its choices, every other reading a single switch gives (and the pairs
//! of switches that meet on a word, and those a refused switch needs), and each āyah stopped on with every stop form. Any
//! change to what the engine reads, or to what it says of it, moves a hash.
use crate::choices::{Choices, Stop};
use crate::data::Res;
use crate::engine::Engine;
use crate::pyjson::{self, COMPACT, Style};
use crate::rawi::Rawi;
use crate::records::Word;
use crate::rules::waqf::Position;
use crate::slot::Slot;
use crate::span::{Chosen, Ref};
use crate::statements::Pages;
use foldhash::HashMap;
use indexmap::IndexMap;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};

/// Everything a row reads.
#[derive(Serialize)]
pub struct Capture<'e> {
    pub marked: Vec<Word<'e>>,
    pub plain_sha: String,
    pub at_end: Vec<Word<'e>>,
    pub choices: IndexMap<String, IndexMap<String, Pages>>,
    /// Every text a slot may have.
    pub candidates: BTreeMap<Slot, BTreeSet<String>>,
    pub switches: Vec<Switch<'e>>,
    pub stops: Vec<AyahStop<'e>>,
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

const PYTHON: Style = Style { compact: false, ..COMPACT };

fn canon(x: &impl Serialize) -> String {
    pyjson::dumps(x, COMPACT.sorted()).expect("a record is JSON")
}

pub fn digest(x: &impl Serialize) -> String {
    let h = Sha256::digest(canon(x).as_bytes());
    h.iter().take(8).map(|b| format!("{b:02x}")).collect()
}

/// The readings one switch gives, those of a refused switch with one of another key, and those of two switches whose rules
/// meet on a word.
fn switches<'e>(c: &Choices<'e>, list: &IndexMap<String, IndexMap<String, Pages>>, plain: &[Word<'e>]) -> Vec<Switch<'e>> {
    let default = by_slot(plain);
    let mut done: HashMap<Vec<(String, String)>, Read> = HashMap::default();
    let mut out = vec![];
    let mut read = |pairs: &[(&String, &String)]| -> bool {
        let choice: Chosen = pairs.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect();
        let mut key: Vec<_> = choice.iter().map(|(k, v)| (k.clone(), v.clone())).collect();
        key.sort();
        let read = done.entry(key).or_insert_with(|| Read::of(c.read_any(&choice), &default)).clone();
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
    out.sort_by_cached_key(|s| pyjson::dumps(&s.choice, PYTHON.sorted()).expect("a choice is JSON"));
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
    let (whole, none) = (Ref::sura(sura), Chosen::new());
    let c = e.choices(r, whole, Some(false), &none, true)?;
    let marked = c.read(&none, true)?;
    let plain = c.read(&none, false)?;
    let at_end = e.choices(r, whole, None, &none, false)?.read(&none, false)?;
    let choices = c.list();
    let switches = switches(&c, &choices, &plain);
    let mut candidates: BTreeMap<Slot, BTreeSet<String>> =
        plain.iter().map(|w| (w.slot, w.text.iter().cloned().collect())).collect();
    for s in &switches {
        if let Read::Words(ws) = &s.read {
            for (slot, w) in ws {
                candidates.entry(*slot).or_default().extend(w.text.clone());
            }
        }
    }
    let mut ayat: Vec<u32> = marked.iter().map(|w| w.slot.ayah()).collect();
    ayat.dedup();
    let mut stops = vec![];
    for ayah in ayat {
        let c = e.choices(r, Ref::ayah(sura, ayah), None, &none, true)?;
        let words = c.read(&none, true)?;
        let default = by_slot(&words);
        let mut waqf = BTreeMap::new();
        if c.forms.len() > 1 {
            for (l, _) in &c.forms {
                let read = Read::of(c.read(&[("waqf".into(), l.clone())].into_iter().collect(), true), &default);
                waqf.insert(l.clone(), match read {
                    Read::Words(w) => StopForm::Words(w),
                    Read::Error(error) => StopForm::Error { error },
                });
            }
        }
        let keys = stop_keys(&c);
        stops.push(AyahStop { ayah, words, waqf, keys });
    }
    let plain_sha = sha1(pyjson::dumps(&plain, PYTHON.sorted()).expect("a word is JSON").as_bytes());
    Ok(Capture { marked, plain_sha, at_end, choices, candidates, switches, stops })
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

/// SHA-1, for the hash of the plain reading that a row holds.
fn sha1(data: &[u8]) -> String {
    let mut h: [u32; 5] = [0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476, 0xc3d2e1f0];
    let mut msg = data.to_vec();
    msg.push(0x80);
    msg.resize((msg.len() + 8).next_multiple_of(64), 0);
    let n = msg.len();
    msg[n - 8..].copy_from_slice(&(data.len() as u64 * 8).to_be_bytes());
    for block in msg.chunks_exact(64) {
        let mut w = [0u32; 80];
        for i in 0..16 {
            w[i] = u32::from_be_bytes(block[i * 4..i * 4 + 4].try_into().unwrap());
        }
        for i in 16..80 {
            w[i] = (w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16]).rotate_left(1);
        }
        let [mut a, mut b, mut c, mut d, mut e] = h;
        for (i, x) in w.iter().enumerate() {
            let (f, k) = match i / 20 {
                0 => (b & c | !b & d, 0x5a827999),
                1 => (b ^ c ^ d, 0x6ed9eba1),
                2 => (b & c | b & d | c & d, 0x8f1bbcdc),
                _ => (b ^ c ^ d, 0xca62c1d6u32),
            };
            let t = a.rotate_left(5).wrapping_add(f).wrapping_add(e).wrapping_add(k).wrapping_add(*x);
            (e, d, c, b, a) = (d, c, b.rotate_left(30), a, t);
        }
        for (x, y) in h.iter_mut().zip([a, b, c, d, e]) {
            *x = x.wrapping_add(y);
        }
    }
    h.iter().map(|x| format!("{x:08x}")).collect()
}

#[cfg(test)]
mod tests {
    #[test]
    fn sha1_is_the_known_one() {
        assert_eq!(super::sha1(b"abc"), "a9993e364706816aba3e25717850c26c9cd0d89d");
        assert_eq!(super::sha1(&[b'a'; 56]), "c2db330f6083854c99d4b5bfb6e8f29f201be699");
        assert_eq!(super::sha1(&[b'a'; 64]), "0098ba824b5c16427bd7a1122a5a442a25ec644d");
    }
}
