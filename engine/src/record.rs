//! The model's own readings as hashes, one row for each rāwī and sūrah (`tests/recorded/model.json`).
//!
//! A row reads the sūrah through with its marks and its choices, every other reading a single switch gives (and the pairs
//! of switches that meet on a word, and those a refused switch needs), each āyah stopped on with every stop form, and each
//! word of it stopped on by itself ([`WordStop`]). Any change to what the engine reads, or to what it says of it, moves a
//! hash.
use crate::canonical;
use crate::choices::{Choices, Resolved, Stop};
use crate::data::Res;
use crate::engine::Engine;
use crate::rawi::Rawi;
use crate::rules::waqf::Position;
use crate::slot::Slot;
use crate::span::{Chosen, Ref, Span};
use crate::statements::Pages;
use crate::stops::hamzah_rules;
use crate::words::{Rule, Word};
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
    /// The āyah stopped on, or a word of it by itself, by its default form or by the one of the name.
    Stop(Option<&'a str>),
}
/// Who looks on at a capture: shown each reading with the letters its words are written from ([`crate::audit`]).
pub trait Watch<'e> {
    fn see(&mut self, c: &Choices<'e>, under: Under, r: &Resolved, words: &[Word<'e>]);
    /// A stop on a word by itself, before its forms are read: whether he looks on at them.
    fn looks_at(&mut self, c: &Choices<'e>) -> Res<bool>;
}
/// Nobody.
impl<'e> Watch<'e> for () {
    fn see(&mut self, _: &Choices<'e>, _: Under, _: &Resolved, _: &[Word<'e>]) {}
    fn looks_at(&mut self, _: &Choices<'e>) -> Res<bool> {
        Ok(false)
    }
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
    pub within: Vec<WordStop<'e>>,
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
    pub waqf: BTreeMap<String, StopForm<Word<'e>>>,
    /// The keys whose forms the stop has.
    pub keys: BTreeSet<&'static str>,
}
#[derive(Serialize)]
#[serde(untagged)]
pub enum StopForm<W> {
    Words(BTreeMap<Slot, W>),
    Error { error: String },
}

/// A stop on one word, as the stop data draws it ([`crate::stops`]).
#[derive(Serialize)]
pub struct WordStop<'e> {
    pub at: Slot,
    /// By the default form: the word, and the word before it where the stop changes it.
    pub words: BTreeMap<Slot, Drawn<'e>>,
    /// By each form, where it has more than one: the words that are otherwise than by the default.
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    pub waqf: BTreeMap<String, StopForm<Drawn<'e>>>,
    /// The start after it, by his default way: of the next word and the one after, those that are otherwise than read on.
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    pub next: BTreeMap<Slot, Drawn<'e>>,
    /// By each way to start, where he has more than one: the words that are otherwise than by the default.
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    pub starts: BTreeMap<String, BTreeMap<Slot, Drawn<'e>>>,
}
/// What a stop may change of a word, with the rules the stop leaves it.
#[derive(Serialize)]
pub struct Drawn<'e> {
    pub text: Option<String>,
    pub rules: Vec<Rule<'e>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub waqf: Option<String>,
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
    let (c, plain) = capture_seen(e, r, sura, false, &mut ())?;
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
/// `seen_alone`: of the stops on single words only those he looks at are read ([`own_stop`]), so the capture is no record's.
pub fn capture_seen<'e>(
    e: &'e Engine,
    r: Rawi,
    sura: u32,
    seen_alone: bool,
    watch: &mut impl Watch<'e>,
) -> Res<(Capture<'e>, Vec<Word<'e>>)> {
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
    let within = word_stops(e, r, &marked, seen_alone, watch)?;
    Ok((Capture { within, marked, plain_sha: String::new(), at_end, choices, candidates, switches, stops }, plain))
}

/// Whether the rules or the letters of a passage's last word are such as a stop may touch otherwise than waṣl has them: it has
/// a hamzah, or the books stop on its rasm in a way of its own.
pub fn own_stop(span: &Span) -> Res<bool> {
    Ok(!span.rasm.is_empty() || span.word(span.len() - 1)?.iter().any(|s| s.hamzah.is_some()))
}

/// The stops the audit looks at: [`own_stop`], and a word that ends in an alif written as a yāʾ, which a stop alone may read.
pub fn audited_stop(span: &Span) -> Res<bool> {
    Ok(own_stop(span)? || span.word(span.len() - 1)?.last().is_some_and(|s| s.rasm == Some('ى')))
}

/// Whether two readings of a word are one but for the pages: a key's ways have those of its first word in the passage read.
fn drawn_as(a: &Word, b: &Word) -> bool {
    let but_pages = |a: &Rule, b: &Rule| {
        let ways = a.wujuh.iter().map(|w| &w.0).eq(b.wujuh.iter().map(|w| &w.0));
        ways && *a == Rule { wujuh: a.wujuh.clone(), ..b.clone() }
    };
    let rules = a.rules.len() == b.rules.len() && a.rules.iter().zip(&b.rules).all(|(a, b)| but_pages(a, b));
    rules && a.text == b.text && a.waqf == b.waqf && a.stop == b.stop
}

/// The stop on each word of a sūrah by itself. `marked`: it read through.
fn word_stops<'e>(
    e: &'e Engine,
    r: Rawi,
    marked: &[Word<'e>],
    seen_alone: bool,
    watch: &mut impl Watch<'e>,
) -> Res<Vec<WordStop<'e>>> {
    let (none, marks) = (Chosen::new(), !seen_alone);
    let page = by_slot(marked);
    let other = |ws: Vec<Word<'e>>, than: &HashMap<Slot, &Word<'e>>| -> BTreeMap<Slot, Drawn<'e>> {
        let other = ws.into_iter().filter(|w| than.get(&w.slot).is_none_or(|t| !drawn_as(t, w)));
        other.map(|w| (w.slot, Drawn { text: w.text, rules: w.rules, waqf: w.waqf })).collect()
    };
    let mut out = vec![];
    for (i, w) in marked.iter().enumerate() {
        let x = w.slot;
        if seen_alone && !audited_stop(&e.span(r, Ref::words(x, x), Some(true), &none)?)? {
            continue;
        }
        let c = e.choices(r, Ref::words(marked[i.saturating_sub(2)].slot, x), Some(true), &none, marks)?;
        let looks = watch.looks_at(&c)?;
        // (the passage's first word is read as a start: the word before the stop is its second, or opens the sūrah)
        let mut read = |choice: &Chosen, form: Option<&str>| -> Res<Vec<Word<'e>>> {
            let read = c.resolve(choice, marks)?;
            let mut words = c.words(&read, marks)?;
            if looks {
                watch.see(&c, Under::Stop(form), &read, &words);
            }
            hamzah_rules(&c, &read)?.listed(&mut words);
            Ok(words.split_off(words.len().saturating_sub(2)))
        };
        let words = read(&none, None)?;
        let mut waqf = BTreeMap::new();
        if c.forms.len() > 1 {
            let default = by_slot(&words);
            for (l, _) in &c.forms {
                let form = match read(&Chosen::from([("waqf".into(), l.clone())]), Some(l)) {
                    Ok(ws) => StopForm::Words(other(ws, &default)),
                    Err(error) => StopForm::Error { error },
                };
                waqf.insert(l.clone(), form);
            }
        }
        let (mut next, mut starts) = Default::default();
        if let Some(y) = marked.get(i + 1).filter(|_| !seen_alone) {
            // (read on, the passage's last word is read before the word after it)
            let to = marked[(i + 2).min(marked.len() - 1)].slot;
            let mut ways = e.begun(r, Ref::words(y.slot, to), Some(false))?;
            if ways.len() > 1 {
                let default = by_slot(&ways[0].words);
                starts = ways.iter().map(|b| (b.form.label.clone().unwrap_or_default(), other(b.words.clone(), &default))).collect();
            }
            next = other(ways.swap_remove(0).words, &page);
        }
        out.push(WordStop { at: x, words: other(words, &page), waqf, next, starts });
    }
    Ok(out)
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
        digest(&(&c.stops, &c.within)),
    ]
}
