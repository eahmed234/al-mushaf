//! What the engine reads, told: a word as the twenty read it ([`who`]), why a rāwī reads it so ([`explain`]), and his whole
//! reading ([`export`]). Each asks the engine as the record does, every sūrah read joined, and derives nothing of its own.
//! The shapes are in docs/api.md, "What a word is, told".
use crate::api::Mushaf;
use crate::choices::{Choices, NotRead, Resolved, is_part};
use crate::data::Res;
use crate::joins;
use crate::rawi::Rawi;
use crate::relations::{FarshRead, Implication, Offered, Refusal, Scope, Selection, farsh_key};
use crate::shahid::{Shahid, Shawahid};
use crate::shown::{bare, form_rules};
use crate::slot::Slot;
use crate::span::{Chosen, Farsh, Ref};
use crate::statements::ChoiceKey;
use crate::vocab::Val;
use crate::words::{FARSH_FEATURE, Mark, Word};
use crate::write;
use indexmap::{IndexMap, IndexSet};
use rayon::prelude::*;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write as _;
use std::path::{Component, Path};
use std::sync::Arc;

/// The category of the line that says which farsh text the word has.
pub const FARSH: &str = "farsh";
/// Its value for a word of Ḥafṣ's that the rāwī does not read.
pub const DROPPED: &str = "none";

const SURAHS: std::ops::RangeInclusive<u32> = 1..=114;

type Passage = Arc<Choices<'static>>;
/// A choice's values with their pages, the default first.
pub type Values = IndexMap<String, Vec<String>>;

/// A rule that made a word what it is.
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Line {
    pub category: String,
    /// The word the rule is on: this one, or a neighbour whose rule changes this one.
    pub on: Slot,
    /// The case as its statement words it, of a farsh word the reading as its book does; "" where there is none.
    pub case: String,
    pub value: String,
    pub cites: Vec<String>,
    /// Whether the text shows the value.
    pub written: bool,
    /// The letters of this word that the value decides, by cluster.
    pub at: Vec<usize>,
    /// What he has here, the default first, each with its pages.
    pub values: Values,
}

/// The reading of one place, as the record reads it: its sūrah joined throughout.
struct Joined {
    c: Passage,
    choice: Chosen,
    words: Vec<Word<'static>>,
}
impl Joined {
    fn read(m: &Mushaf, r: Rawi, surah: u32, choice: &Chosen) -> Result<Joined, NotRead> {
        let c = m.passage(r, Ref::sura(surah), Some(false), choice, true)?;
        let mut choice = choice.clone();
        c.unhide(&mut choice);
        let words = c.read(&choice, true)?;
        Ok(Joined { c, choice, words })
    }
    fn at(&self, s: Slot) -> Option<usize> {
        self.words.binary_search_by_key(&s, |w| w.slot).ok()
    }
    /// The lines of a word: its farsh, its own rules, and those of its neighbours that change it.
    fn lines(&self, i: usize) -> Vec<Line> {
        let s = self.words[i].slot;
        let near = (i.saturating_sub(1)..(i + 2).min(self.words.len())).filter(|j| *j != i);
        let own = std::iter::once(i).chain(near).flat_map(|j| self.words[j].rules.iter().map(move |r| (j, r)));
        let usul = own.filter_map(|(j, r)| {
            let marks: Vec<usize> = r.at.iter().filter(|m| m.slot == s).flat_map(|m: &Mark| m.clusters.clone()).collect();
            if j != i && marks.is_empty() {
                return None;
            }
            let farsh = r.cat == FARSH_FEATURE;
            let values: Values = if farsh { Values::new() } else { r.wujuh.iter().cloned().collect() };
            Some(Line {
                category: r.cat.to_owned(),
                on: self.words[j].slot,
                case: r.case.to_owned(),
                value: r.chosen.to_owned(),
                cites: values.get(r.chosen).cloned().unwrap_or_default(),
                written: r.text_visible,
                at: marks,
                values,
            })
        });
        self.farsh(i).into_iter().chain(usul).collect()
    }
    /// The text of a word, where he reads it.
    fn text(&self, s: Slot) -> Option<String> {
        self.at(s).and_then(|i| self.words[i].text.clone()).filter(|t| !t.is_empty())
    }
    /// The lines of a word, and of these the ones that make it other than Ḥafṣ's reading `hafs`. Where the text is not his and
    /// none of them says so, the farsh of the word beside it does (a letter it merges into, a vowel before its first letter), so
    /// that line is among both.
    fn told(&self, s: Slot, hafs: &Joined) -> (Vec<Line>, Vec<Line>) {
        let his = hafs.at(s).map_or(vec![], |i| hafs.lines(i));
        let Some(i) = self.at(s) else {
            let gone = self.dropped(s).filter(|_| hafs.at(s).is_some());
            let gone: Vec<Line> = gone.into_iter().collect();
            return (gone.clone(), gone);
        };
        let mut all = self.lines(i);
        let mut other = differing(all.clone(), &his);
        if self.text(s) != hafs.text(s) && !other.iter().any(|l| l.written) {
            let near = (i.saturating_sub(1)..(i + 2).min(self.words.len())).filter(|j| *j != i).filter_map(|j| self.farsh(j));
            let near: Vec<Line> = near.filter(|l| hafs.text(l.on) != self.text(l.on)).collect();
            all.extend(near.iter().cloned());
            other.extend(near);
        }
        (all, other)
    }
    fn dropped(&self, s: Slot) -> Option<Line> {
        let x = self.c.e.d.slots.empty.iter().find(|x| x.slot == s && x.readers.has(self.c.rawi))?;
        Some(farsh_line(s, DROPPED.to_owned(), x.cite.clone()))
    }
    /// The farsh text read, where it is not Ḥafṣ's or is one of several.
    fn farsh(&self, i: usize) -> Option<Line> {
        let (w, r) = (&self.words[i], self.c.rawi);
        if let Some(x) = self.c.e.d.slots.added.iter().find(|x| x.id == w.slot) {
            return Some(farsh_line(w.slot, x.text.value.clone(), x.cite.clone()));
        }
        let groups = self.c.e.read_at(r, w.slot, false);
        let g = match &self.c.span.farsh[i] {
            Farsh::Text(g) => *g,
            // (the muṣḥaf's own word, which at a khulf of Ḥafṣ's is not what he reads first)
            Farsh::Hafs => *groups.first()?,
            Farsh::Unwritten => return None,
        };
        let hafs = self.c.e.groups(Rawi::HAFS, w.slot).first().map(|h| h.key());
        if groups.len() < 2 && hafs == Some(g.key()) {
            return None;
        }
        // (a group lists the pages of all who read it: his own are those of the options that name him)
        let own = |g: &crate::data::Group| -> Vec<(String, String)> {
            let of = g.pages(r);
            let his: Vec<_> = w.farsh.iter().map(|o| (o.o.cite.clone(), o.o.reading.clone())).filter(|(c, x)| of.contains(&format!("{c}: {x}"))).collect();
            if !his.is_empty() {
                return his;
            }
            of.iter().map(|x| x.split_once(": ").map_or((x.clone(), String::new()), |(c, x)| (c.to_owned(), x.to_owned()))).collect()
        };
        let pages = |g: &crate::data::Group| own(g).into_iter().map(|x| x.0).collect::<Vec<_>>();
        Some(Line {
            category: FARSH.to_owned(),
            on: w.slot,
            case: own(g).into_iter().next().map(|x| x.1).unwrap_or_default(),
            value: g.key(),
            cites: pages(g),
            written: true,
            at: vec![],
            values: groups.iter().map(|g| (g.key(), pages(g))).collect(),
        })
    }
}

/// The line of a word the rāwī adds or drops.
fn farsh_line(on: Slot, value: String, cites: Vec<String>) -> Line {
    let values = Values::from([(value.clone(), cites.clone())]);
    Line { category: FARSH.to_owned(), on, case: String::new(), value, cites, written: true, at: vec![], values }
}

/// Where a reference of `who` or `explain` points: an āyah, or one word of it. (a whole sūrah: for the tests)
#[derive(Clone, Copy, PartialEq, Debug)]
pub struct Place {
    pub surah: u32,
    pub ayah: Option<u32>,
    pub word: Option<Slot>,
}
impl Place {
    /// `2:6` or `2:6:5`, and a word only some read, `9:100:17a`.
    pub fn parse(m: &Mushaf, s: &str) -> Res<Place> {
        let bad = |why: &str| format!("{s:?} {why}: give an āyah, such as 2:6, or a word, such as 2:6:5");
        let (surah, ayah, word) = match s.split(':').collect::<Vec<_>>()[..] {
            [a, b] => (a.parse().map_err(|_| bad("is not a place"))?, b.parse().map_err(|_| bad("is not a place"))?, None),
            [_, _, _] => match Slot::parse(s).filter(|w| !w.is_basmalah()) {
                Some(w) => (w.surah(), w.ayah(), Some(w)),
                None => return Err(bad("is not a place")),
            },
            _ => return Err(bad("is not a place")),
        };
        let here = |w: &Slot| (w.surah(), w.ayah()) == (surah, ayah) && word.is_none_or(|x| x == *w);
        if !Rawi::all().any(|r| m.e.reads[r.index()].iter().any(here)) {
            return Err(bad("is not in the muṣḥaf"));
        }
        Ok(Place { surah, ayah: Some(ayah), word })
    }
    fn has(&self, s: Slot) -> bool {
        s.surah() == self.surah && self.ayah.is_none_or(|a| a == s.ayah()) && self.word.is_none_or(|w| w == s)
    }
}

/// The choices on each word of a place.
#[derive(Default)]
struct On {
    keys: BTreeMap<Slot, IndexSet<String>>,
    /// One of them may follow another somewhere, and does not in what was read to find them.
    loose: bool,
}

/// Every choice of a rāwī over his whole reading, and what follows what: what the options of a pack are made from, asked of the
/// engine.
pub struct Reading {
    pub rawi: Rawi,
    /// The choices he may make, each with its values, the default first.
    pub keys: IndexMap<String, Values>,
    /// The keys that take another's value.
    tied: IndexMap<ChoiceKey, IndexSet<ChoiceKey>>,
    /// The keys and farsh words that rows of the relation name, at their defaults.
    named: Chosen,
}
impl Reading {
    /// Every sūrah is read joined, and every āyah with a stop at its end, which has keys of its own.
    pub fn of(m: &Mushaf, r: Rawi) -> Res<Reading> {
        let ayahs: IndexSet<(u32, u32)> = m.e.reads[r.index()].iter().map(|s| (s.surah(), s.ayah())).collect();
        let stopped = ayahs.into_iter().map(|(s, a)| (Ref::ayah(s, a), true));
        Reading::over(m, r, SURAHS.map(|s| (Ref::sura(s), false)).chain(stopped).collect())
    }
    /// The same of these passages alone, each with a stop at its end or none.
    fn over(m: &Mushaf, r: Rawi, all: Vec<(Ref, bool)>) -> Res<Reading> {
        let (e, none) = (m.e, Chosen::new());
        let found = all.par_iter().map(|(at, stop)| {
            let c = e.choices(r, *at, Some(*stop), &none, false)?;
            let mut list = c.list();
            list.shift_remove("waqf");
            let tied: Vec<_> = c.tied.iter().map(|(k, p)| (*k, *p)).filter(|(k, _)| c.avail.contains_key(k)).collect();
            let firsts: Vec<(ChoiceKey, Val)> = c.avail.iter().filter_map(|(k, w)| Some((*k, Val::parse(&w.first()?.0)?))).collect();
            Ok((list, tied, firsts))
        });
        let found: Vec<_> = found.collect::<Res<_>>()?;
        let (mut keys, mut tied, mut firsts) = (IndexMap::<String, Values>::new(), IndexMap::<_, IndexSet<_>>::new(), IndexMap::new());
        for (list, t, f) in found {
            for (k, vs) in list {
                let of = keys.entry(k).or_default();
                for (v, p) in vs {
                    of.entry(v).or_insert(p);
                }
            }
            for (k, p) in t {
                tied.entry(k).or_default().insert(p);
            }
            for (k, v) in f {
                firsts.entry(k).or_insert(v);
            }
        }
        for k in joins::KEYS {
            let ways = e.joins.ways(r, k).unwrap_or_default();
            keys.insert(k.to_owned(), ways.into_iter().map(|(w, p)| (w.to_owned(), p.to_vec())).collect());
        }
        keys.retain(|k, vs| vs.len() > 1 && ChoiceKey::parse(k).is_none_or(|k| !tied.contains_key(&k)));
        let mut named = Chosen::new();
        for row in e.relations.rows(r) {
            for k in row.reads() {
                if let Some(v) = firsts.get(&k) {
                    named.insert(k.to_string(), v.name().to_owned());
                }
            }
            for s in row.farsh() {
                if let Some(g) = e.groups(r, s).first() {
                    named.insert(farsh_key(s), g.key());
                }
            }
        }
        Ok(Reading { rawi: r, keys, tied, named })
    }

    /// An error for a choice he does not have, saying what he has.
    pub fn known(&self, choice: &Chosen) -> Res<()> {
        for (k, v) in choice {
            let Some(vs) = self.keys.get(k) else {
                let follows = ChoiceKey::parse(k).and_then(|k| self.tied.get(&k)).map_or(String::new(), |p| {
                    format!(" (it follows {})", p.iter().map(|p| p.to_string()).collect::<Vec<_>>().join(", "))
                });
                // (a word's own keys are many: they are named with the word, by `explain`)
                let has: Vec<&str> = self.keys.keys().map(|k| k.as_str()).filter(|k| !k.contains('@') && !k.starts_with("farsh:")).collect();
                return Err(format!(
                    "{} has no choice {k}{follows}; has {}, and those of one word, which `mushaf explain` names on it",
                    self.rawi.name(),
                    has.join(" ")
                ));
            };
            if !vs.contains_key(v) {
                return Err(format!("{} has no {k}={v}; has {}", self.rawi.name(), vs.keys().map(|v| v.as_str()).collect::<Vec<_>>().join(" ")));
            }
        }
        Ok(())
    }

    /// The choice made whole, as an app judges it: what is not set is the default, and a key that follows another takes its value.
    fn whole(&self, choice: &Chosen) -> Chosen {
        let mut out = self.named.clone();
        for (k, v) in out.iter_mut() {
            let parents = ChoiceKey::parse(k).and_then(|k| self.tied.get(&k));
            let set = choice.get(k).or_else(|| parents?.iter().find_map(|p| choice.get(&p.to_string())));
            if let Some(x) = set {
                v.clone_from(x);
            }
        }
        for (k, v) in choice {
            if !is_part(k) || k.starts_with("farsh:") {
                out.insert(k.clone(), v.clone());
            }
        }
        out
    }

    /// The rows that do not allow a choice made whole.
    pub fn refused(&self, m: &Mushaf, choice: &Chosen) -> Res<Vec<Refusal>> {
        m.refused_by(self.rawi, &self.whole(choice))
    }
    /// The rows on the stop that do not allow a form with a choice made whole.
    fn refused_stop(&self, m: &Mushaf, choice: &Chosen, form: &crate::choices::Stop) -> Vec<Refusal> {
        let whole = self.whole(choice);
        let sel: Selection = whole.iter().filter_map(|(k, v)| Some((ChoiceKey::parse(k)?, Val::parse(v)?))).collect();
        let farsh: FarshRead = whole.iter().filter_map(|(k, v)| Some((Slot::parse(k.strip_prefix("farsh:")?)?, v.clone()))).collect();
        let none = Offered::default();
        let mut out = m.e.relations.check(self.rawi, &sel, &farsh, Scope::Reading, &none, form.combo());
        let plain = m.e.relations.check(self.rawi, &sel, &farsh, Scope::Reading, &none, None);
        out.retain(|x| !plain.contains(x));
        out
    }

    /// The choices on each word of a place: those a rule asks of it, that of its farsh, and those of a word near it whose other
    /// value writes it otherwise.
    fn on(&self, m: &Mushaf, choice: &Chosen, from: Slot, to: Slot) -> Res<On> {
        /// How far a rule reaches, and how much is read before and after so that the edges of the passage do not tell.
        const NEAR: usize = 2;
        const ROUND: usize = 5;
        let mine = &m.e.reads[self.rawi.index()];
        let (a, b) = (mine.partition_point(|s| *s < from), mine.partition_point(|s| *s <= to));
        let mut out = On::default();
        if a == b {
            return Ok(out);
        }
        let in_surah = |s: &&Slot| s.surah() == from.surah();
        let first = *mine[a.saturating_sub(ROUND)..=a].iter().find(in_surah).ok_or("no word")?;
        let last = *mine[b - 1..(b + ROUND).min(mine.len())].iter().rev().find(in_surah).ok_or("no word")?;
        let c = m.e.choices(self.rawi, Ref::words(first, last), Some(false), choice, false)?;
        // (the key a reader sets for one that follows it)
        let set = |k: ChoiceKey| -> Vec<String> {
            let up = self.tied.get(&k).map_or(vec![k], |p| p.iter().copied().collect());
            up.iter().map(|k| k.to_string()).filter(|k| self.keys.contains_key(k)).collect()
        };
        let here = |s: Slot| (from..=to).contains(&s);
        let mut near: IndexMap<ChoiceKey, Vec<usize>> = IndexMap::new();
        for s in &c.sites {
            let q = &c.ran.asked[*s];
            let k = q.answer.key;
            if c.hidden().contains(&k) {
                continue;
            }
            if here(c.span.all[q.i]) {
                out.keys.entry(c.span.all[q.i]).or_default().extend(set(k));
            }
            near.entry(k).or_default().push(q.i);
        }
        for s in mine[a..b].iter().filter(|s| self.keys.contains_key(&farsh_key(**s))) {
            out.keys.entry(*s).or_default().insert(farsh_key(*s));
        }
        let text = |p: &crate::rules::Passage, i: usize| write::write(&p.words[i], &m.e.d.sign(c.span.all[i]));
        let was = (0..c.span.len()).map(|i| text(&c.ran.p, i)).collect::<Result<Vec<_>, _>>()?;
        for (k, at) in near {
            let reach = |i: usize| here(c.span.all[i]) && at.iter().any(|j| *j != i && j.abs_diff(i) <= NEAR);
            let ways = &c.avail[&k];
            if ways.len() > 1 && !self.tied.contains_key(&k) {
                out.loose |= m.e.relations.may_follow(self.rawi, k);
            }
            if ways.len() < 2 || set(k).is_empty() || !(0..was.len()).any(reach) {
                continue;
            }
            for v in ways[1..].iter().filter_map(|w| Val::parse(&w.0)) {
                let p = c.alone(k, v)?.p;
                for i in (0..was.len()).filter(|i| reach(*i)) {
                    if text(&p, i)? != was[i] {
                        out.keys.entry(c.span.all[i]).or_default().extend(set(k));
                    }
                }
            }
        }
        Ok(out)
    }
}

// ---- who

/// A rule line of a group, and who of the group has it.
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct WhoLine {
    pub category: String,
    pub on: Slot,
    pub value: String,
    pub cites: Vec<String>,
    pub written: bool,
    pub ruwat: Vec<Rawi>,
}
/// The ruwāt who read a word with one text.
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Group {
    /// None where they do not read the word.
    pub text: Option<String>,
    pub ruwat: Vec<Rawi>,
    /// What makes it other than Ḥafṣ's reading: in the text, or where not `written`, in the recitation alone.
    pub lines: Vec<WhoLine>,
    /// Who of them has another way on the word: the choice's key → its values, the default first.
    pub choices: IndexMap<&'static str, IndexMap<String, Vec<String>>>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct WhoWord {
    pub slot: Slot,
    /// The muṣḥaf's own word; "" for one Ḥafṣ does not read.
    pub hafs: String,
    /// Ḥafṣ's first, then in the order of the ruwāt.
    pub groups: Vec<Group>,
}
impl WhoWord {
    /// What is wrong with the groups: a rāwī of the twenty in none or in two, a text twice, or a text other than Ḥafṣ's with
    /// nothing said of why.
    pub fn problems(&self) -> Vec<String> {
        let mut out = vec![];
        for r in Rawi::twenty() {
            let n = self.groups.iter().flat_map(|g| &g.ruwat).filter(|x| **x == r).count();
            if n != 1 {
                out.push(format!("{}: {} is in {n} groups", self.slot, r.name()));
            }
        }
        let texts: BTreeSet<_> = self.groups.iter().map(|g| &g.text).collect();
        if texts.len() != self.groups.len() {
            out.push(format!("{}: two groups of one text", self.slot));
        }
        for g in self.groups.iter().filter(|g| !g.ruwat.contains(&Rawi::HAFS)) {
            for r in &g.ruwat {
                if !g.lines.iter().any(|l| l.written && l.ruwat.contains(r)) {
                    out.push(format!("{}: nothing says why {} reads {}", self.slot, r.name(), g.text.as_deref().unwrap_or("")));
                }
            }
        }
        out
    }
}

/// What of a word's lines makes the reading other than Ḥafṣ's.
fn differing(his: Vec<Line>, hafs: &[Line]) -> Vec<Line> {
    let differs = |l: &Line| {
        let mut same = hafs.iter().filter(|h| h.category == l.category && h.on == l.on).peekable();
        match (l.category.as_str(), same.peek()) {
            (_, Some(_)) => same.all(|h| h.value != l.value),
            (FARSH | FARSH_FEATURE, None) => true,
            (_, None) => !l.at.is_empty() || !l.written,
        }
    };
    his.into_iter().filter(differs).collect()
}

/// How each of the twenty reads the words of a place by default.
pub fn who(m: &Mushaf, at: Place) -> Res<Vec<WhoWord>> {
    struct One {
        r: Rawi,
        read: Joined,
        on: BTreeMap<Slot, IndexSet<String>>,
        keys: Reading,
    }
    let none = Chosen::new();
    let ruwat: Vec<Rawi> = Rawi::twenty().collect();
    let all = ruwat.par_iter().map(|r| {
        let read = Joined::read(m, *r, at.surah, &none)?;
        let mut here = read.words.iter().map(|w| w.slot).filter(|s| at.has(*s));
        let first = here.next();
        let ends = first.map(|a| (a, here.next_back().unwrap_or(a)));
        let on = |k: &Reading| ends.map_or(Ok(On::default()), |(a, b)| k.on(m, &none, a, b));
        // (its sūrah tells what may be chosen; the whole reading is asked only where a key may follow another elsewhere)
        let mut keys = Reading::over(m, *r, vec![(Ref::sura(at.surah), false)])?;
        let mut found = on(&keys)?;
        if found.loose {
            keys = Reading::over(m, *r, SURAHS.map(|s| (Ref::sura(s), false)).collect())?;
            found = on(&keys)?;
        }
        let on = found.keys;
        Ok(One { r: *r, read, on, keys })
    });
    let all: Vec<One> = all.collect::<Res<_>>()?;
    let slots: BTreeSet<Slot> = all.iter().flat_map(|o| o.read.words.iter().map(|w| w.slot)).filter(|s| at.has(*s)).collect();
    let (h, rest): (Vec<&One>, Vec<&One>) = all.iter().partition(|o| o.r == Rawi::HAFS);
    let word = |s: Slot| {
        let mut groups: Vec<Group> = vec![];
        for o in h.iter().chain(&rest) {
            let t = o.read.text(s);
            let g = match groups.iter().position(|g| g.text == t) {
                Some(i) => &mut groups[i],
                None => groups.push_mut(Group { text: t, ruwat: vec![], lines: vec![], choices: IndexMap::new() }),
            };
            g.ruwat.push(o.r);
            let lines = if o.r == Rawi::HAFS { vec![] } else { o.read.told(s, &h[0].read).1 };
            for l in lines {
                let same = |x: &&mut WhoLine| (&x.category, x.on, &x.value, &x.cites) == (&l.category, l.on, &l.value, &l.cites);
                match g.lines.iter_mut().find(same) {
                    Some(x) if x.ruwat.contains(&o.r) => {}
                    Some(x) => x.ruwat.push(o.r),
                    None => g.lines.push(WhoLine { category: l.category, on: l.on, value: l.value, cites: l.cites, written: l.written, ruwat: vec![o.r] }),
                }
            }
            if let Some(ks) = o.on.get(&s).filter(|k| !k.is_empty()) {
                let of = ks.iter().map(|k| (k.clone(), o.keys.keys[k].keys().cloned().collect())).collect();
                g.choices.insert(o.r.name(), of);
            }
        }
        for g in &mut groups {
            g.ruwat.sort();
            g.choices.sort_by_key(|n, _| Rawi::parse(n));
        }
        WhoWord { slot: s, hafs: h[0].read.at(s).map_or(String::new(), |i| h[0].read.words[i].hafs.to_owned()), groups }
    };
    let words: Vec<WhoWord> = slots.into_iter().map(word).collect();
    Ok(words)
}

// ---- explain

/// A row of the relation that does not allow some values together.
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Row {
    pub row: String,
    /// What the row read, and the value of each.
    pub keys: Vec<String>,
    pub values: Vec<String>,
    pub cites: Vec<String>,
    pub shahid: Option<Shahid>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Forbidden {
    pub key: String,
    pub value: String,
    pub rows: Vec<Row>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Told {
    #[serde(flatten)]
    pub line: Line,
    /// The verse that gives him the value.
    pub shahid: Option<Shahid>,
}
/// A way to stop on the word.
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Form {
    pub form: String,
    /// The word so stopped on; none where the values in force do not allow the form.
    pub text: Option<String>,
    /// The word before it, where the stop changes that one too.
    pub before: Option<String>,
    pub cites: Vec<String>,
    pub shahid: Option<Shahid>,
    /// The rows that do not allow it with the values in force.
    pub refused: Vec<Row>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Explained {
    pub slot: Slot,
    /// The word as Ḥafṣ reads it; none where he does not.
    pub hafs: Option<String>,
    pub text: Option<String>,
    pub rules: Vec<Told>,
    /// The choices on the word, the default first.
    pub choices: IndexMap<String, Values>,
    pub forbidden: Vec<Forbidden>,
    pub stops: Vec<Form>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Explanation {
    pub rawi: Rawi,
    pub choice: Chosen,
    /// The rows that do not allow the choice itself with the rest of the reading at its defaults.
    pub refused: Vec<Row>,
    pub words: Vec<Explained>,
}

struct Tell<'a> {
    m: &'a Mushaf,
    sh: &'a Shawahid,
    keys: Reading,
    read: Joined,
}
impl Tell<'_> {
    fn row(&self, x: Refusal) -> Row {
        let r = self.keys.rawi;
        let of = |i: &&Implication| i.id == x.row;
        let cites = self.m.e.relations.rows(r).find(of).map_or(vec![], |i| i.cite.clone());
        let shahid = self.sh.of(&format!("rel:{}", bare(&x.row)), r, None, None);
        Row { row: x.row, keys: x.keys, values: x.values, cites, shahid }
    }
    fn told(&self, line: Line) -> Told {
        let r = self.keys.rawi;
        let shahid = match line.category.as_str() {
            FARSH | FARSH_FEATURE => self.sh.farsh(line.on, r),
            c => self.sh.of(c, r, Some(&line.value), Some(line.on)),
        };
        Told { line, shahid }
    }
    /// What the values in force leave no other value of the word's choices.
    fn forbidden(&self, keys: &IndexMap<String, Values>) -> Res<Vec<Forbidden>> {
        let now = self.keys.refused(self.m, &self.read.choice)?;
        let whole = self.keys.whole(&self.read.choice);
        let mut out = vec![];
        for (k, vs) in keys {
            let read = self.read.choice.get(k).or_else(|| whole.get(k)).or_else(|| vs.keys().next());
            for v in vs.keys().filter(|v| Some(*v) != read) {
                let mut choice = self.read.choice.clone();
                choice.insert(k.clone(), v.clone());
                let rows = self.keys.refused(self.m, &choice)?;
                let rows: Vec<Row> = rows.into_iter().filter(|x| !now.contains(x)).map(|x| self.row(x)).collect();
                if !rows.is_empty() {
                    out.push(Forbidden { key: k.clone(), value: v.clone(), rows });
                }
            }
        }
        Ok(out)
    }
    /// The forms of a stop on a word, read as the record reads them: with the two words before it.
    fn stops(&self, i: usize) -> Res<Vec<Form>> {
        let (r, words) = (self.keys.rawi, &self.read.words);
        let (from, s) = (words[i.saturating_sub(2)].slot, words[i].slot);
        let c = self.m.e.choices(r, Ref::words(from, s), Some(true), &self.read.choice, false)?;
        // (a hamzah read only as it is, is no form of the stop)
        if c.forms.is_empty() || (c.forms.len() == 1 && c.forms[0].0 == "tahqiq") {
            return Ok(vec![]);
        }
        let rules = form_rules(&c.forms.iter().map(|f| Some(f.0.as_str())).collect::<Vec<_>>());
        let mut out = vec![];
        for ((form, stop), rules) in c.forms.iter().zip(rules) {
            let mut choice = self.read.choice.clone();
            c.unhide(&mut choice);
            choice.insert("waqf".into(), form.clone());
            let (mut text, mut before) = (None, None);
            match c.resolve(&choice, false) {
                Ok(read) => {
                    let read: Resolved = read;
                    let ws = c.words(&read, false)?;
                    let n = ws.len();
                    text = ws[n - 1].text.clone();
                    before = n.checked_sub(2).and_then(|j| ws[j].text.clone()).filter(|t| n > 2 && words[i - 1].text.as_ref() != Some(t));
                }
                Err(NotRead::Refused { .. }) => {}
                Err(e) => return Err(e.into()),
            }
            let refused: Vec<Row> = self.keys.refused_stop(self.m, &self.read.choice, stop).into_iter().map(|x| self.row(x)).collect();
            if !refused.is_empty() {
                (text, before) = (None, None);
            }
            out.push(Form { form: form.clone(), text, before, cites: stop.pages(), shahid: self.sh.together(&rules, r, s), refused });
        }
        Ok(out)
    }
}

/// Why a rāwī reads the words of a place as he does: of an āyah, those with a rule, a choice or a stop to tell of.
pub fn explain(m: &Mushaf, sh: &Shawahid, r: Rawi, at: Place, choice: &Chosen) -> Res<Explanation> {
    let keys = Reading::of(m, r)?;
    keys.known(choice)?;
    let t = Tell { m, sh, read: Joined::read(m, r, at.surah, choice)?, keys };
    let hafs = Joined::read(m, Rawi::HAFS, at.surah, &Chosen::new())?;
    let here: BTreeSet<Slot> = t.read.words.iter().chain(&hafs.words).map(|w| w.slot).filter(|s| at.has(*s)).collect();
    let (Some(a), Some(b)) = (here.first(), here.last()) else {
        return Err(format!("{} does not read that word, which is no word of Ḥafṣ's", r.name()));
    };
    let on = t.keys.on(m, choice, *a, *b)?.keys;
    let word = |s: &Slot| -> Res<Explained> {
        let keys = on.get(s).into_iter().flatten().map(|k| (k.clone(), t.keys.keys[k].clone())).collect();
        Ok(Explained {
            slot: *s,
            hafs: hafs.text(*s),
            text: t.read.text(*s),
            rules: t.read.told(*s, &hafs).0.into_iter().map(|l| t.told(l)).collect(),
            forbidden: t.forbidden(&keys)?,
            choices: keys,
            stops: t.read.at(*s).map_or(Ok(vec![]), |i| t.stops(i))?,
        })
    };
    let here: Vec<Slot> = here.into_iter().collect();
    let mut words: Vec<Explained> = here.par_iter().map(word).collect::<Res<_>>()?;
    if at.word.is_none() {
        words.retain(|w| !w.rules.is_empty() || !w.choices.is_empty() || !w.stops.is_empty());
    }
    let refused = t.keys.refused(m, choice)?.into_iter().map(|x| t.row(x)).collect();
    Ok(Explanation { rawi: r, choice: choice.clone(), refused, words })
}

// ---- export

#[derive(Serialize)]
struct Exported<'a> {
    slot: Slot,
    text: Option<&'a str>,
    rules: Vec<ExportedRule<'a>>,
}
#[derive(Serialize)]
struct ExportedRule<'a> {
    category: &'a str,
    value: &'a str,
}
/// A whole reading as JSON Lines: every word of the 114 sūrahs in order, its text and its rules. The same reading gives the same
/// bytes.
pub fn export(m: &Mushaf, r: Rawi, choice: &Chosen) -> Res<String> {
    if !choice.is_empty() {
        let keys = Reading::of(m, r)?;
        keys.known(choice)?;
        let refused = keys.refused(m, choice)?;
        if !refused.is_empty() {
            let one = |x: &Refusal| {
                let of: Vec<String> = x.keys.iter().zip(&x.values).map(|(k, v)| format!("{k}={v}")).collect();
                format!("  {}: {}", x.row, of.join(" "))
            };
            return Err(format!("{} does not read these together:\n{}", r.name(), refused.iter().map(one).collect::<Vec<_>>().join("\n")));
        }
    }
    let surah = |s: u32| -> Res<String> {
        let read = Joined::read(m, r, s, choice)?;
        let mut out = String::new();
        for (i, w) in read.words.iter().enumerate() {
            let farsh = read.farsh(i);
            let mut rules: Vec<ExportedRule> = farsh.iter().map(|l| ExportedRule { category: FARSH, value: &l.value }).collect();
            rules.extend(w.rules.iter().map(|r| ExportedRule { category: r.cat, value: r.chosen }));
            let line = Exported { slot: w.slot, text: w.text.as_deref(), rules };
            out += &serde_json::to_string(&line).map_err(|e| e.to_string())?;
            out.push('\n');
        }
        Ok(out)
    };
    let out = SURAHS.into_par_iter().map(surah).collect::<Res<Vec<_>>>()?.concat();
    let bad = export_problems(m, r, &out);
    if bad.is_empty() { Ok(out) } else { Err(bad.join("\n")) }
}
/// What is wrong with an exported reading: its words are not those the rāwī reads, each once and in order.
pub fn export_problems(m: &Mushaf, r: Rawi, text: &str) -> Vec<String> {
    let (mine, mut out) = (&m.e.reads[r.index()], vec![]);
    let lines: Vec<&str> = text.lines().collect();
    if lines.len() != mine.len() {
        out.push(format!("{}: {} lines for {} words", r.name(), lines.len(), mine.len()));
    }
    let slot = |l: &str| l.strip_prefix(r#"{"slot":""#).and_then(|l| Slot::parse(l.split('"').next()?));
    if let Some((i, s)) = mine.iter().enumerate().find(|(i, s)| lines.get(*i).and_then(|l| slot(l)) != Some(**s)) {
        out.push(format!("{}: line {} is not {s}", r.name(), i + 1));
    }
    out
}

/// The file of an exported reading: the rāwī's, and for a choice a few letters that tell it from another.
pub fn export_name(r: Rawi, choice: &Chosen) -> String {
    if choice.is_empty() {
        return format!("{}.jsonl", r.name());
    }
    let of: BTreeSet<String> = choice.iter().map(|(k, v)| format!("{k}={v}")).collect();
    let hash = Sha256::digest(of.into_iter().collect::<Vec<_>>().join(" ").as_bytes());
    format!("{}-{}.jsonl", r.name(), hash[..4].iter().map(|b| format!("{b:02x}")).collect::<String>())
}
/// An error for a file in the repository that is not under `build/`: a whole reading is built, never kept there.
pub fn may_write(root: &Path, out: &Path) -> Res<()> {
    let at = |p: &Path| p.canonicalize().map_err(|e| format!("{}: {e}", p.display()));
    let (root, full) = (at(root)?, std::path::absolute(out).map_err(|e| e.to_string())?);
    let real = full.ancestors().find(|p| p.exists()).ok_or("no folder")?;
    let rest = full.strip_prefix(real).map_err(|e| e.to_string())?;
    let real = at(real)?.join(rest);
    let bad = rest.components().any(|c| c == Component::ParentDir) || (real.starts_with(&root) && !real.starts_with(root.join("build")));
    if bad { Err(format!("{}: in the repository an export goes under build/", out.display())) } else { Ok(()) }
}

// ---- as text

fn pages(c: &[String]) -> String {
    if c.is_empty() { String::new() } else { format!("  ({})", c.join(", ")) }
}
fn names(rs: &[Rawi]) -> String {
    rs.iter().map(|r| r.name()).collect::<Vec<_>>().join(", ")
}
fn verse(s: &Option<Shahid>) -> String {
    let Some(s) = s else { return String::new() };
    let verses: Vec<String> = s.verses.iter().map(|v| v.to_string()).collect();
    let agrees = s.agrees.map_or(String::new(), |a| format!(", as {a}"));
    format!("  [{} {}{agrees}]", s.poem, verses.join(", "))
}
fn from(on: Slot, s: Slot) -> String {
    if on == s { String::new() } else { format!("  (the rule is on {on})") }
}
fn together(x: &Row) -> String {
    let of: Vec<String> = x.keys.iter().zip(&x.values).map(|(k, v)| format!("{k}={v}")).collect();
    format!("{} does not allow {}{}{}", x.row, of.join(" with "), pages(&x.cites), verse(&x.shahid))
}

pub fn who_text(words: &[WhoWord]) -> String {
    let mut o = String::new();
    for w in words {
        _ = writeln!(o, "{}  {}", w.slot, w.hafs);
        for g in &w.groups {
            let who = if g.ruwat.len() == 20 { "all twenty".to_owned() } else { names(&g.ruwat) };
            _ = writeln!(o, "  {}: {who}", g.text.as_deref().unwrap_or("(not read)"));
            for l in &g.lines {
                let some = if l.ruwat.len() == g.ruwat.len() { String::new() } else { format!("  {}", names(&l.ruwat)) };
                let unwritten = if l.written { "" } else { "  not written" };
                _ = writeln!(o, "      {} = {}{}{}{unwritten}{some}", l.category, l.value, pages(&l.cites), from(l.on, w.slot));
            }
            for (r, ks) in &g.choices {
                for (k, vs) in ks {
                    _ = writeln!(o, "      or, {r}: {k} = {}", vs.join(" | "));
                }
            }
        }
    }
    o
}

pub fn explain_text(x: &Explanation) -> String {
    let set: Vec<String> = x.choice.iter().map(|(k, v)| format!(" {k}={v}")).collect();
    let mut o = format!("{}{}\n", x.rawi.name(), set.concat());
    for r in &x.refused {
        _ = writeln!(o, "not one reading: {}", together(r));
    }
    for w in &x.words {
        let text = |t: &Option<String>| t.clone().unwrap_or_else(|| "(not read)".into());
        _ = writeln!(o, "\n{}  {}  hafs {}", w.slot, text(&w.text), text(&w.hafs));
        for t in &w.rules {
            let l = &t.line;
            let unwritten = if l.written { "" } else { "  not written" };
            _ = writeln!(o, "  {} = {}{}{}{}{unwritten}", l.category, l.value, pages(&l.cites), verse(&t.shahid), from(l.on, w.slot));
            if !l.case.is_empty() {
                _ = writeln!(o, "      case: {}", l.case);
            }
            for (i, (v, p)) in l.values.iter().enumerate().filter(|(_, v)| *v.0 != l.value) {
                _ = writeln!(o, "      {} {v}{}", if i == 0 { "the first:" } else { "or" }, pages(p));
            }
        }
        for (k, vs) in &w.choices {
            _ = writeln!(o, "  choice {k} = {}", vs.keys().map(|v| v.as_str()).collect::<Vec<_>>().join(" | "));
        }
        for f in &w.forbidden {
            for r in &f.rows {
                _ = writeln!(o, "  not {}={} now: {}", f.key, f.value, together(r));
            }
        }
        for s in &w.stops {
            let before = s.before.as_ref().map_or(String::new(), |b| format!(" {b}"));
            _ = writeln!(o, "  stop {}:{before} {}{}{}", s.form, s.text.as_deref().unwrap_or("(not now)"), pages(&s.cites), verse(&s.shahid));
            s.refused.iter().for_each(|r| _ = writeln!(o, "      {}", together(r)));
        }
    }
    o
}
