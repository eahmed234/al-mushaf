//! The passage a rāwī reads: for a reference and a choice, the slots they read, the word after them that the rules read,
//! whether the passage stops, and the farsh text read at each farsh word.
use crate::data::{Group, Opt, Res};
use crate::decode::decode;
use crate::engine::Engine;
use crate::joins;
use crate::rawi::Rawi;
use crate::records::FarshOption;
use crate::rules::{Join, Passage, rasm};
use crate::seg::*;
use crate::slot::Slot;
use crate::variants::Variant;

/// `2`, `2:255`, `2:1-20` or `1:1-2:20`; `2:5:3` or `2:5:3-2:6:1`, a word or a run of them; `2:255@2:255:7`, an āyah from
/// one of its words on.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub struct Ref {
    from: (u32, u32),
    /// 511, past any āyah: the sūrah's end.
    to: (u32, u32),
    cut: Cut,
    alone: bool,
}

/// What of its āyahs a passage is.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
enum Cut {
    Whole,
    /// From this word on, which the rāwī reads.
    From(Slot),
    /// What he reads from one place to another, both in it.
    Between(Slot, Slot),
}

impl Ref {
    pub fn sura(s: u32) -> Ref {
        Ref::between((s, 1), (s, 511))
    }
    pub fn ayah(s: u32, a: u32) -> Ref {
        Ref::between((s, a), (s, a))
    }
    /// From an āyah to another, both (sūrah, āyah).
    pub fn between(from: (u32, u32), to: (u32, u32)) -> Ref {
        Ref { from, to, cut: Cut::Whole, alone: false }
    }
    /// The word's āyah from the word on.
    pub fn from_word(s: Slot) -> Ref {
        Ref { cut: Cut::From(s), ..Ref::ayah(s.surah(), s.ayah()) }
    }
    /// From a word to another, which may be in the middle of their āyahs.
    pub fn words(first: Slot, last: Slot) -> Ref {
        let ayah = |s: Slot| (s.surah(), s.ayah());
        Ref { cut: Cut::Between(first, last), ..Ref::between(ayah(first), ayah(last)) }
    }
    /// The same passage as if no word came after it, as at the end of the muṣḥaf.
    pub fn alone(self) -> Ref {
        Ref { alone: true, ..self }
    }
    pub fn parse(s: &str) -> Res<Ref> {
        let of = |s: &str| -> Option<Ref> {
            if let Some((s, f)) = s.split_once('@') {
                let whole = Ref::parse(s).ok()?;
                return Some(Ref { cut: Cut::From(Slot::parse(f)?), ..whole });
            }
            if s.split('-').all(|x| x.matches(':').count() == 2) {
                let (a, b) = s.split_once('-').unwrap_or((s, s));
                return Some(Ref::words(Slot::parse(a)?, Slot::parse(b)?));
            }
            let (a, b) = s.split_once('-').map_or((s, None), |(a, b)| (a, Some(b)));
            let pair = |x: &str| -> Option<(u32, Option<u32>)> {
                match x.split_once(':') {
                    None => Some((x.parse().ok()?, None)),
                    Some((s, a)) => Some((s.parse().ok()?, Some(a.parse().ok()?))),
                }
            };
            let (s1, a1) = pair(a)?;
            let to = match b {
                None => (s1, a1.unwrap_or(511)),
                Some(b) => match pair(b)? {
                    (s2, Some(a2)) => (s2, a2),
                    (a2, None) => (s1, a2),
                },
            };
            Some(Ref::between((s1, a1.unwrap_or(1)), to))
        };
        of(s).ok_or_else(|| format!("{s:?} is not a reference"))
    }
}

/// The farsh read at a word.
#[derive(Clone, Copy)]
pub enum Farsh<'a> {
    /// The muṣḥaf's own word.
    Hafs,
    /// One of the place's groups.
    Text(&'a Group),
    /// The books give another reading, and `data/farsh_text` writes none of the rāwī's.
    Unwritten,
}

pub struct Span<'a> {
    pub e: &'a Engine,
    pub rawi: Rawi,
    /// The slots read, in order, and after them the rāwī's next word.
    pub all: Vec<Slot>,
    pub context: bool,
    /// The passage stops on its last slot.
    pub stop: bool,
    /// Of all of these: the word after the passage as he reads it by default, since a choice there is none of the
    /// passage's options.
    pub farsh: Vec<Farsh<'a>>,
    pub rasm: Vec<rasm::Form>,
    pub join: Vec<(usize, Join)>,
    /// The text a start on a word writes for it, and the rāwī it is read as.
    start_text: Vec<(Slot, String)>,
    start_as: Vec<(Slot, Rawi)>,
}

/// A choice as the reader makes it: key → value.
pub type Chosen = indexmap::IndexMap<String, String>;

impl Engine {
    /// The rāwī's options at a slot, each with its place in `Data::books`.
    pub fn options(&self, r: Rawi, s: Slot) -> impl Iterator<Item = (usize, &Opt)> {
        let at = self.d.booked.get(&s).into_iter().flatten().map(|i| *i as usize);
        at.flat_map(move |i| self.d.books[i].options.iter().filter(move |o| o.readers.has(r)).map(move |o| (i, o)))
    }
    /// The same, as a word's record gives them.
    pub fn farsh_options(&self, r: Rawi, s: Slot) -> impl Iterator<Item = FarshOption<'_>> {
        self.options(r, s).map(move |(i, o)| FarshOption { o, khulf: o.khulf.has(r), entry: &self.d.books[i].name })
    }
    /// The rāwī reads the muṣḥaf's own word there: no option, or only the base one.
    pub fn is_hafs(&self, r: Rawi, s: Slot) -> bool {
        self.options(r, s).all(|(_, o)| o.base)
    }
    /// The rāwī's written groups at the slot, the default first; two or more for a khulf.
    pub fn groups(&self, r: Rawi, s: Slot) -> Vec<&Group> {
        let mut gs: Vec<&Group> = self.file_groups(r, s).collect();
        if let Some(i) = gs.iter().position(|g| g.first.contains(&r)) {
            gs[..=i].rotate_right(1);
        }
        gs
    }
    /// Those of them he reads there: joined, all; stopped on, not one the books bar at a stop (`joined_only` of
    /// `waqf_rasm.yaml`).
    pub fn read_at(&self, r: Rawi, s: Slot, stopped: bool) -> Vec<&Group> {
        let mut gs = self.groups(r, s);
        gs.retain(|g| !(stopped && self.rasm.joined_only(r, &g.text)));
        gs
    }
    /// The rāwī's written groups in the file's order.
    pub fn file_groups(&self, r: Rawi, s: Slot) -> impl Iterator<Item = &Group> {
        let all = self.d.farsh.get(&s).into_iter().flat_map(|f| &f.groups);
        all.filter(move |g| g.readers.contains(&r) && !g.text.is_empty())
    }
    /// The group a `farsh:<slot>` value names: its key, or a bare text (a choice saved before two groups of the same
    /// letters were told apart).
    pub fn pick(&self, r: Rawi, s: Slot, v: &str) -> Option<&Group> {
        let gs = self.groups(r, s);
        gs.iter().find(|g| g.key() == v).or_else(|| gs.iter().find(|g| g.text == v)).copied()
    }
    pub fn variant(&self, s: Slot, g: &Group) -> Option<&Variant> {
        let k = g.key();
        self.variants.get(&s)?.iter().find(|v| v.key == k)
    }

    /// `stop`: on the last slot, not at all, or (`None`) where the reference ends an āyah. A value the rāwī does not have is
    /// an error.
    pub fn span(&self, r: Rawi, at: Ref, stop: Option<bool>, choice: &Chosen) -> Res<Span<'_>> {
        for (k, v) in choice {
            if let Some(s) = k.strip_prefix("farsh:") {
                let slot = Slot::parse(s).ok_or_else(|| format!("{s:?} is not a slot"))?;
                if self.pick(r, slot, v).is_none() {
                    let has: Vec<_> = self.groups(r, slot).iter().map(|g| g.key()).collect();
                    return Err(format!("{} has no text {v:?} at {s}; has {has:?}", r.name()));
                }
            }
            if joins::KEYS.contains(&k.as_str()) {
                let has: Vec<_> = self.joins.ways(r, k)?.iter().map(|w| w.0).collect();
                if !has.contains(&v.as_str()) {
                    return Err(format!("{} has no way {v:?} for {k}; has {has:?}", r.name()));
                }
            }
        }
        let mine = &self.reads[r.index()];
        let key = |s: &Slot| (s.surah(), s.ayah());
        let (a, b) = (mine.partition_point(|s| key(s) < at.from), mine.partition_point(|s| key(s) <= at.to));
        let mut slots = mine[a..b.max(a)].to_vec();
        match at.cut {
            Cut::Whole => {}
            Cut::From(f) => {
                let i = slots.iter().position(|s| *s == f).ok_or_else(|| format!("{f} is not in the passage"))?;
                slots.drain(..i);
            }
            Cut::Between(first, last) => slots.retain(|s| (first..=last).contains(s)),
        }
        let next = slots.last().and_then(|last| mine.get(mine.partition_point(|s| s <= last))).copied();
        let stop = !slots.is_empty() && stop.unwrap_or_else(|| next.is_none_or(|n| !n.same_ayah(*slots.last().unwrap())));
        let next = next.filter(|_| !at.alone);

        let mut start_text = vec![];
        let mut as_ = vec![];
        for (k, v) in choice {
            let Some((what, s)) = k.strip_prefix("start:").and_then(|k| k.split_once('@')) else { continue };
            let slot = Slot::parse(s).ok_or_else(|| format!("{s:?} is not a slot"))?;
            match what {
                "text" => start_text.push((slot, v.clone())),
                "as" => as_.push((slot, Rawi::parse(v).ok_or_else(|| format!("unknown rāwī {v}"))?)),
                _ => {}
            }
        }
        let mut farsh = Vec::with_capacity(slots.len() + 1);
        for (i, s) in slots.iter().chain(&next).enumerate() {
            // (a start read as another rāwī reads the word)
            let who = as_.iter().find(|x| x.0 == *s).map_or(r, |x| x.1);
            if self.is_hafs(who, *s) {
                farsh.push(Farsh::Hafs);
                continue;
            }
            // (a way chosen that he does not stop with: his first of the others)
            let gs = self.read_at(who, *s, stop && i + 1 == slots.len());
            let chosen = if choice.is_empty() || i == slots.len() { None } else { choice.get(&format!("farsh:{s}")) };
            let k = chosen.and_then(|v| self.pick(r, *s, v)).filter(|g| gs.iter().any(|x| x.key() == g.key()));
            farsh.push(k.or(gs.first().copied()).map_or(Farsh::Unwritten, Farsh::Text));
        }
        let mut join = vec![];
        if joins::KEYS.iter().any(|k| choice.contains_key(*k)) {
            for (i, s) in slots.iter().enumerate() {
                let end = self.d.at(*s).is_some_and(|n| self.d.spine.get(n + 1).is_none_or(|w| w.slot.surah() != s.surah()));
                if let (true, Some(k)) = (end && !(stop && i + 1 == slots.len()), joins::key_after(s.surah()))
                    && let Some(j) = joins::join(self.joins.boundary(r, k, choice.get(k).map(|v| v.as_str()))?)
                {
                    join.push((i, j));
                }
            }
        }
        let mut all = slots;
        all.extend(next);
        let mut sp = Span { e: self, rawi: r, all, context: next.is_some(), stop, farsh, rasm: vec![], join, start_text, start_as: as_ };
        if stop {
            let i = sp.len() - 1;
            sp.rasm = self.rasm.forms(&self.d, r, sp.all[i], sp.text(i))?;
        }
        Ok(sp)
    }
}

impl<'a> Span<'a> {
    pub fn len(&self) -> usize {
        self.all.len() - self.context as usize
    }
    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }
    /// Whose reading of the word it is: the rāwī's, but for a start that is another's.
    pub fn reader(&self, s: Slot) -> Rawi {
        self.start_as.iter().find(|x| x.0 == s).map_or(self.rawi, |x| x.1)
    }
    pub fn slots(&self) -> &[Slot] {
        &self.all[..self.len()]
    }
    /// The word before the uṣūl: the farsh text read, else Ḥafṣ's word.
    pub fn text(&self, i: usize) -> &str {
        match self.farsh.get(i) {
            Some(Farsh::Text(g)) => &g.text,
            _ => self.e.d.hafs_text(self.all[i]),
        }
    }
    /// The slot stopped on where the rāwī chooses a stop form.
    pub fn stop_word(&self) -> Option<Slot> {
        let i = self.stop.then(|| self.len().checked_sub(1)).flatten()?;
        let chooses = self.e.waqf_hamz.has(self.rawi) || !self.rasm.is_empty();
        (chooses && !matches!(self.farsh[i], Farsh::Unwritten)).then(|| self.all[i])
    }
    /// The group read at a word whose text no variant could be made of, so that only its edges are known.
    pub fn nodata(&self, i: usize) -> bool {
        matches!(self.farsh.get(i), Some(Farsh::Text(g)) if self.e.variant(self.all[i], g).is_none())
    }

    pub(crate) fn word(&self, i: usize) -> Res<Vec<Seg>> {
        let s = self.all[i];
        if let Some((_, t)) = self.start_text.iter().find(|x| x.0 == s) {
            return Ok(decode(t)?.segs);
        }
        if let Some(Farsh::Text(g)) = self.farsh.get(i) {
            return Ok(match self.e.variant(s, g) {
                Some(v) => v.word.clone(),
                None => decode(&g.text)?.segs,
            });
        }
        Ok(match self.e.d.at(s) {
            Some(n) => self.e.base[n].segs.clone(),
            None => decode(self.e.d.hafs_text(s))?.segs,
        })
    }

    /// The passage the rules run on.
    pub fn passage(&self) -> Res<Passage> {
        let stop = self.stop.then(|| self.len() - 1);
        let mut words = Vec::with_capacity(self.all.len());
        for i in 0..self.all.len() {
            let mut w = self.word(i)?;
            if let Some(x) = w.last_mut() {
                if Some(i) != stop {
                    x.tags = x.tags.without(tag::LAM_STOP); // (the stop's own tag, the last lām's: wafi 172)
                }
                if self.join.contains(&(i, Join::Wasl)) {
                    *x = joins::unmerged(*x);
                }
            }
            words.push(Word::new(w));
        }
        Ok(Passage {
            words,
            stops: stop.into_iter().collect(),
            ras_ay: self.e.ras_ay[self.rawi.index()],
            ha_tanith: self.e.ha_tanith.has(self.rawi),
            rasm: self.rasm.clone(),
            form: String::new(),
            join: self.join.clone(),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_passage_cut_inside_its_ayahs() {
        let slot = |s| Slot::parse(s).unwrap();
        let at = Ref::words(slot("2:5:3"), slot("2:6:1"));
        assert_eq!(Ref::parse("2:5:3-2:6:1"), Ok(at));
        assert_eq!(Ref::parse("2:5:3"), Ok(Ref::words(slot("2:5:3"), slot("2:5:3"))));
        assert_ne!(at, at.alone());
        assert!(Ref::parse("2:5:3-2:6").is_err() && Ref::parse("2:5:3-2:5:4-2:5:5").is_err());
        assert_eq!(Ref::parse("2:5@2:5:3"), Ok(Ref::from_word(slot("2:5:3"))));
    }
}
