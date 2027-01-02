//! Every rāʾ and lām of a passage as it is read, thin or heavy (wafi 156-173): the rule all readers share, and at the
//! sites of `rules::ra_lam` a reader's own.
use crate::api::Mushaf;
use crate::data::Res;
use crate::rawi::Rawi;
use crate::rules::ra_lam::{Before, before, cause, firq, istila_after, name_lam};
use crate::seg::{Seg, Vowel};
use crate::slot::Slot;
use crate::sound::{is, last_sounding, merged, unread};
use crate::span::{Chosen, Ref};
use crate::vocab::{Key, Val};
use foldhash::HashMap;
use serde::Serialize;

/// A letter's values, the one read first, and their pages.
type Said = (Vec<Val>, Vec<String>);

#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Letter {
    pub slot: Slot,
    pub letter: char,
    #[serde(serialize_with = "names")]
    pub values: Vec<Val>,
    pub cite: Vec<String>,
    /// A reader's own statement, not the rule of all.
    pub own: bool,
}
fn names<S: serde::Serializer>(vs: &[Val], s: S) -> Result<S::Ok, S::Error> {
    s.collect_seq(vs.iter().map(|v| v.name()))
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Stopped {
    Sukun,
    Rawm,
}

fn said(vs: &[Val], pages: &[&str]) -> Said {
    (vs.to_vec(), pages.iter().map(|p| p.to_string()).collect())
}

/// The rāʾ at j; `stop`: it is the last letter of a word stopped on.
fn ra(w: &[Seg], j: usize, stop: Option<Stopped>) -> Said {
    use Val::{Tafkhim, Tarqiq};
    let s = &w[j];
    if s.imala {
        return said(&[Tarqiq], &["wafi 156", "wafi 157"]);
    }
    if stop == Some(Stopped::Sukun) && !(s.tanwin.is_some() && s.vowel == Some(Vowel::A)) {
        return match before(w, j) {
            Some(Before::KasrahIstila) => said(&[Tafkhim, Tarqiq], &["wafi 169"]),
            Some(_) => said(&[Tarqiq], &["wafi 169"]),
            None => said(&[Tafkhim], &["wafi 168"]),
        };
    }
    match s.vowel {
        Some(Vowel::I) => said(&[Tarqiq], if stop.is_some() { &["wafi 170"] } else { &["wafi 168"] }),
        Some(_) => said(&[Tafkhim], if stop.is_some() { &["wafi 169", "wafi 170"] } else { &["wafi 161"] }),
        None if !matches!(before(w, j), Some(Before::Kasrah | Before::KasrahIstila)) => said(&[Tafkhim], &["wafi 165"]),
        None if firq(w, j) => said(&[Tafkhim, Tarqiq], &["wafi 166"]),
        None if istila_after(w, j, false) => said(&[Tafkhim], &["wafi 165", "wafi 166"]),
        None => said(&[Tarqiq], &["wafi 165"]),
    }
}

/// Whether the vowel before the Name's lām is a kasrah, in its word or in the word before it: a tanwīn or a sākin takes one
/// before hamzat al-waṣl. A word that opens the reading has hamzat al-waṣl's fatḥah.
fn after_kasrah(w: &[Seg], j: usize, prv: Option<&[Seg]>) -> bool {
    if let Some(v) = w[..j].iter().rev().find_map(|s| s.vowel) {
        return v == Vowel::I;
    }
    let Some(p) = prv else { return false };
    let Some(end) = last_sounding(p) else { return false };
    for s in p[..=end].iter().rev() {
        if s.tanwin.is_some() || (s.sukun && s.hamzah.is_none()) {
            return true;
        }
        if let Some(v) = s.vowel {
            return v == Vowel::I;
        }
    }
    false
}

fn lam(w: &[Seg], j: usize, prv: Option<&[Seg]>) -> Said {
    match name_lam(w) {
        Some(n) if n == j => said(&[if after_kasrah(w, j, prv) { Val::Tarqiq } else { Val::Taghliz }], &["wafi 173"]),
        _ => said(&[Val::Tarqiq], &["wafi 171"]),
    }
}

impl Mushaf {
    /// `rawm`: a stop is made with rawm where the last letter has a kasrah or a ḍammah, and is then as in waṣl (wafi
    /// 169-170); else with sukūn.
    pub fn letters(&self, r: Rawi, at: Ref, stop: Option<bool>, choice: &Chosen, rawm: bool) -> Res<Vec<Letter>> {
        let c = self.passage(r, at, stop, choice, false)?;
        let mut choice = choice.clone();
        c.unhide(&mut choice);
        let got = c.resolve(&choice, false)?;
        let mut words = got.ran.p.words.clone();
        words.truncate(c.span.len() + 1);   // (and the first word of what follows, in waṣl)
        let end = c.span.len() - 1;
        let stops = c.span.stop;
        if stops {
            words[end] = c.stopped(&got)?;
            if let Some(w) = c.before_stopped(&got) {
                words[end - 1] = w;
            }
        }
        let ways = |a: &crate::statements::Answer, v: Val| -> Said {
            let pages = self.e.ways(r, a).into_iter().find(|w| w.0 == v.name()).map(|w| w.1);
            let rest = a.values.iter().copied().filter(|x| *x != v);
            (std::iter::once(v).chain(rest).collect(), pages.unwrap_or_default().iter().map(|p| p.to_string()).collect())
        };
        let mut own: HashMap<(usize, usize), Said> = HashMap::default();
        for a in got.ran.asked.iter().filter(|a| matches!(a.key, Key::TarqiqRa | Key::TaghlizLam)) {
            own.insert((a.word, a.seg), ways(&a.answer, a.value));
        }

        let mut out = vec![];
        for (i, slot) in c.span.slots().iter().enumerate() {
            let w = &words[i];
            let last = last_sounding(w);
            let stop = (stops && i == end).then(|| {
                let moved = last.is_some_and(|j| matches!(w[j].vowel, Some(Vowel::I | Vowel::U)));
                if rawm && moved { Stopped::Rawm } else { Stopped::Sukun }
            });
            if let (Some(Stopped::Rawm), Some(j)) = (stop, last.filter(|j| is(&w[*j], 'ر'))) {
                own.remove(&(i, j));
                if cause(w, j) {
                    let a = self.e.st.resolve(r, Key::TarqiqRa, *slot, w.tags())?;
                    own.insert((i, j), ways(&a, a.values[0]));
                }
            }
            let prv = i.checked_sub(1).map(|k| &words[k][..]);
            let next = words.get(i + 1).filter(|_| stop.is_none()).and_then(|w| w.first());
            for (j, s) in w.iter().enumerate() {
                let Some(letter) = s.rasm.filter(|x| matches!(x, 'ر' | 'ل')) else { continue };
                if s.hamzah.is_some() || unread(s) || merged(w, j) {
                    continue;
                }
                // (merged into the next word's first letter)
                if Some(j) == last && s.vowel.is_none() && !s.sukun && next.is_some_and(|n| n.shadda) {
                    continue;
                }
                let site = own.remove(&(i, j));
                let mine = site.is_some();
                let of_all = || if letter == 'ر' { ra(w, j, stop.filter(|_| Some(j) == last)) } else { lam(w, j, prv) };
                let (values, cite) = site.unwrap_or_else(of_all);
                out.push(Letter { slot: *slot, letter, values, cite, own: mine });
            }
        }
        Ok(out)
    }
}
