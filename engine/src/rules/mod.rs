//! The rules over a passage of words (docs/usul-model.md §5.3).
//!
//! A rule has two halves: `find` says where it applies in one word (its sites, each with the key it needs), and `act`
//! applies one value there. A rule never sees a rāwī or a place: `run` asks a [`Reader`] for each site's value. It reads
//! its own word, the word after it and the one before; the only neighbour it writes is the next word. A rule that joins a
//! word to the next reads [`Ctx::joined`].
//!
//! The strata, in order: `A` the madd keys that change no text (on the word as given), the yāʾ al-iḍāfah, the ṣilah, the
//! plural pronoun, the yāʾ zāʾidah, the madd ʿāriḍ; `B` the hamzah inside a word, `B2` across two; `C` idghām, once the hamzah has settled
//! both letters; `D` imālah; `E` madd, from the letters the others left, then the rāʾ and the lām; `F` the stop of Ḥamzah
//! and Hishām. Where a rule depends on another's choice, it reads the letters the earlier stratum left.
pub mod hamz;
pub mod idgham;
pub mod imala;
pub mod madd;
pub mod pronouns;
pub mod ra_lam;
pub mod rasm;
pub mod waqf;

use crate::data::Res;
use crate::engine::Engine;
use crate::seg::*;
use crate::text::Cl;
use crate::vocab::{Key, Val};
use crate::write;
use std::sync::LazyLock;

/// How a sūrah's last word is read on.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Join {
    /// Into the next sūrah's first word.
    Wasl,
    /// Into the basmalah.
    Basmalah,
}

/// Words in reading order. The word after a stop is still the next word: the muṣḥaf writes some waṣl forms at a stop, and
/// a rule of waṣl alone reads `Ctx::stop`.
#[derive(Clone, Debug)]
pub struct Passage {
    pub words: Vec<Word>,
    /// The words with a stop after them.
    pub stops: Vec<usize>,
    /// The verse count the reading follows: the tag of its verse ends.
    pub ras_ay: Tags,
    /// The reading tilts the letter before hāʾ al-taʾnīth at a stop.
    pub ha_tanith: bool,
    /// The stops the books state for the word stopped on beside the ordinary one.
    pub rasm: Vec<rasm::Form>,
    /// The stop form the reader chose for the word stopped on, by its label; empty for the first.
    pub form: String,
    /// A sūrah's last words that are read on.
    pub join: Vec<(usize, Join)>,
}

/// One word as a rule sees it.
pub struct Ctx<'a> {
    pub e: &'a Engine,
    pub p: &'a mut Passage,
    pub i: usize,
}

impl Ctx<'_> {
    #[inline]
    pub fn word(&self) -> &Word {
        &self.p.words[self.i]
    }
    #[inline]
    pub fn word_mut(&mut self) -> &mut Word {
        &mut self.p.words[self.i]
    }
    fn join(&self) -> Option<Join> {
        self.p.join.iter().find(|(i, _)| *i == self.i).map(|(_, j)| *j)
    }
    /// The next word.
    #[inline]
    pub fn next_word(&self) -> Option<&Word> {
        if self.to_basmalah() {
            return Some(&self.e.base[0]);
        }
        self.p.words.get(self.i + 1)
    }
    /// The next word's first segment.
    #[inline]
    pub fn nxt(&self) -> Option<&Seg> {
        self.next_word()?.first()
    }
    /// The next word to write to: none where it is the basmalah's, which is drawn on its own line, the same for every
    /// reading.
    pub fn next_mut(&mut self) -> Option<&mut Word> {
        if self.to_basmalah() { None } else { self.p.words.get_mut(self.i + 1) }
    }
    pub fn set_next(&mut self, s: Seg) {
        if let Some(w) = self.next_mut() {
            w[0] = s
        }
    }
    /// The word before, none at the passage's start or after a stop.
    pub fn prv(&self) -> Option<&Word> {
        let k = self.i.checked_sub(1)?;
        (!self.p.stops.contains(&k)).then(|| &self.p.words[k])
    }
    #[inline]
    pub fn stop(&self) -> bool {
        self.i + 1 >= self.p.words.len() || self.p.stops.contains(&self.i)
    }
    /// The word ends its sūrah and the passage reads on into the next with no stop. Unless the reader chose to join the
    /// two, neither word is joined to the other (wafi 45-47).
    #[inline]
    pub fn sura_end(&self) -> bool {
        self.listed(tag::SURA_END) && !self.stop() && !self.sura_wasl()
    }
    #[inline]
    pub fn sura_wasl(&self) -> bool {
        self.join() == Some(Join::Wasl)
    }
    #[inline]
    pub fn to_basmalah(&self) -> bool {
        self.join() == Some(Join::Basmalah)
    }
    /// The word is read joined to the next. A ṣilah does not read this: its letter stays before the mutaḥarrik that opens
    /// the basmalah and the next sūrah.
    #[inline]
    pub fn joined(&self) -> bool {
        !self.stop() && (!self.sura_end() || self.to_basmalah())
    }
    /// A letter of the word carries the tag.
    #[inline]
    pub fn listed(&self, t: Tags) -> bool {
        listed(self.word(), t)
    }
}

/// A letter of the word carries one of the tags.
#[inline]
pub fn listed(w: &[Seg], t: Tags) -> bool {
    w.iter().any(|s| s.has(t))
}

/// The word's written clusters and the first segment of each.
pub fn clusters(w: &[Seg]) -> (Vec<Cl>, Vec<usize>) {
    match write::clusters(w) {
        Ok(c) => (c, write::starts(w)),
        Err(_) => (vec![], vec![]),
    }
}

/// Where a rule applies.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Site {
    /// What it asks.
    pub key: Key,
    /// The segment it is on.
    pub seg: usize,
    /// The word whose value it is, from this one: 1 where a hamzah opening the next word is what the key is of.
    pub ask: usize,
}
impl Site {
    pub fn new(key: Key, seg: usize) -> Site {
        Site { key, seg, ask: 0 }
    }
}

/// The letters a rule touched: (word, segment).
pub type Touched = Vec<(usize, usize)>;

pub struct Rule {
    pub name: &'static str,
    pub stratum: Stratum,
    pub find: fn(&Ctx) -> Vec<Site>,
    /// `None`: a value the rule does not model.
    pub act: fn(&mut Ctx, Site, Val) -> Option<Touched>,
}

/// A value that writes nothing.
pub fn act_none(_: &mut Ctx, _: Site, _: Val) -> Option<Touched> {
    Some(vec![])
}

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
pub enum Stratum {
    A,
    B,
    B2,
    C,
    D,
    E,
    F,
}
impl Stratum {
    pub const ALL: [Stratum; 7] = [Stratum::A, Stratum::B, Stratum::B2, Stratum::C, Stratum::D, Stratum::E, Stratum::F];
}

/// In the order they run, a stratum's together.
pub static RULES: &[&[Rule]] = &[
    madd::KEYS,
    pronouns::RULES,
    madd::ARID, // (after the yāʾ al-iḍāfah's vowel, and the yāʾ zāʾidah kept or dropped)
    hamz::RULES,
    idgham::RULES,
    imala::RULES,
    madd::RULES,
    ra_lam::RULES, // (last of the stratum: every letter, vowel and tilt as it is read)
    waqf::RULES,
    rasm::RULES,
];

/// A site and what was done there.
#[derive(Clone, Debug)]
pub struct Hit {
    pub word: usize,
    pub rule: &'static str,
    pub site: Site,
    /// `None`: the rule does not model the value, and the word is as it was.
    pub touched: Option<Touched>,
    pub value: Val,
}

/// Who reads the passage: gives each site its value, and may watch a rule act on it.
pub trait Reader {
    /// `i`: the word whose value it is (`Site::ask` counted).
    fn value(&mut self, p: &Passage, site: &Site, i: usize) -> Res<Val>;
    /// The sites a rule found on a word, before it acts on any.
    fn found(&mut self, _ctx: &mut Ctx, _rule: &Rule, _sites: &[Site]) {}
    fn act(&mut self, ctx: &mut Ctx, rule: &Rule, site: Site, v: Val) -> Option<Touched> {
        (rule.act)(ctx, site, v)
    }
    /// What was done at the site whose value was given last.
    fn hit(&mut self, _hit: Hit) {}
}

/// The rules of each stratum, in their order.
static BY_STRATUM: LazyLock<[Vec<&Rule>; 7]> = LazyLock::new(|| {
    Stratum::ALL.map(|st| RULES.iter().flat_map(|x| x.iter()).filter(|x| x.stratum == st).collect())
});

/// One stratum over the passage, word by word.
pub fn run_stratum(e: &Engine, p: &mut Passage, st: Stratum, r: &mut impl Reader) -> Res<()> {
    for i in 0..p.words.len() {
        for rule in &BY_STRATUM[st as usize] {
            let ctx = &mut Ctx { e, p, i };
            let sites = (rule.find)(ctx);
            if !sites.is_empty() {
                r.found(ctx, rule, &sites);
            }
            for site in sites {
                let value = r.value(ctx.p, &site, i + site.ask)?;
                let touched = r.act(ctx, rule, site, value);
                r.hit(Hit { word: i, rule: rule.name, site, touched, value });
            }
        }
    }
    Ok(())
}
