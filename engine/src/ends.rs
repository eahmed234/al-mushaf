//! How the last letter of a stopped word is read: sukūn, ishmām or rawm, each with the length of the madd or līn letter
//! before it (`stop_ends.yaml`, with the pages of each rule). No rule of the reading reads it and it changes no text: it is
//! what a client may say about a stop.
//!
//! - Ḍamm: sukūn, ishmām, rawm; kasr: sukūn, rawm; fatḥ: sukūn alone (wafi 176). For every rāwī (wafi 174; idah 145).
//! - Sukūn alone for hāʾ al-taʾnīth stopped as a hāʾ, the mīm of the plural, and a vowel that is not the word's own, with the
//!   two words whose dhāl has a tanwīn in place of a sentence (wafi 177). An open tāʾ stopped as a tāʾ is a letter like any
//!   other.
//! - The pronoun's hāʾ after a ḍammah, a wāw, a kasrah or a yāʾ: sukūn alone, and by the second madhhab the others too; after
//!   a fatḥah, an alif or a sākin ṣaḥīḥ: as any letter (wafi 178-179; the first madhhab is the default: decisions.md).
//! - A madd letter before the last: the three lengths of the stop's madd, in the statement's order (wafi 79-80, idah 85),
//!   also a madd letter made of a hamzah (wafi 80); rawm with qaṣr (budur 15). A līn letter: ṭūl, tawassuṭ, qaṣr, rawm with
//!   qaṣr (wafi 82-83; ghayth-1 40). A līn before a hamzah for Warsh: his lengths of waṣl, with rawm too (wafi 82,
//!   budur 24). A madd before a hamzah: its length in waṣl, and three alifs beside two; rawm at the length of waṣl alone
//!   (budur 19). None before a doubled letter: its madd is lāzim, and the pages read state no ʿāriḍ length for it.
use crate::choices::{Asked, Choices, Resolved, Stop};
use crate::data::{Res, yaml};
use crate::rawi::Rawi;
use crate::rules::idgham::ends::lin_letter;
use crate::rules::rasm::{Form, plain};
use crate::seg::*;
use crate::sound::{among, is, madd_letter};
use crate::vocab::{Key, Val};
use foldhash::{HashMap, HashSet};
use serde::{Deserialize, Serialize};
use std::path::Path;

/// An end and the length before it; no length where no madd or līn letter stands there.
pub type Way = (&'static str, Option<&'static str>);

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Ways {
    /// The default first.
    pub ways: Vec<Way>,
    /// Those of the second madhhab alone.
    pub more: Vec<Way>,
    /// For a vowel that is not read in any way at the stop: which exception it is; `ha` for a hāʾ with `more`.
    pub why: Option<&'static str>,
    pub cites: Vec<String>,
}

#[derive(Deserialize)]
#[serde(untagged)]
enum Cites {
    All(Vec<String>),
    By(HashMap<String, Vec<String>>),
}

/// The ways by each length of the badal before the last letter, and the badal's key.
pub type ByLength = (String, Vec<(&'static str, Ways)>);

/// The rules, each with its pages in `stop_ends.yaml`.
pub const RULES: [&str; 12] =
    ["ends", "taa", "mim_jam", "arid", "idhin", "ayyuh", "iqtadih", "ha", "madd_arid", "lin", "lin_hamz", "muttasil"];

/// The question of the badal whose madd letter is `k` of the word `i`: it is asked on the hamzah, or on the madd letter
/// itself where a naql moved the hamzah away (`rules/madd.rs`).
fn is_badal(a: &Asked, i: usize, w: &[Seg], k: usize) -> bool {
    a.answer.base == Key::Badal && a.i == i && (a.seg == k || Some(a.seg) == sounding(w, k))
}

/// `stop_ends.yaml`.
pub struct Table {
    cites: HashMap<String, Cites>,
    /// Words whose last kasrah, before a hamzat waṣl, is not their own.
    arid: HashSet<String>,
    /// How the two words whose dhāl is sākin by origin end.
    idhin: Vec<String>,
    /// Words whose hāʾ has a vowel in waṣl only, by the rule that names them.
    ha_sakin: Vec<(&'static str, HashSet<String>)>,
    /// Words no page read settles.
    left: HashSet<String>,
}

impl Table {
    pub fn load(dir: &Path) -> Res<Table> {
        #[derive(Deserialize)]
        struct Words {
            words: Vec<String>,
        }
        #[derive(Deserialize)]
        struct Ends {
            ends: Vec<String>,
        }
        #[derive(Deserialize)]
        struct File {
            cites: HashMap<String, Cites>,
            arid: Words,
            idhin: Ends,
            ayyuh: Words,
            iqtadih: Words,
            left: Words,
        }
        let f: File = yaml(&dir.join("stop_ends.yaml"))?;
        let set = |w: Words| w.words.iter().map(|w| plain(w)).collect();
        Ok(Table { cites: f.cites, arid: set(f.arid), idhin: f.idhin.ends, ha_sakin: vec![("ayyuh", set(f.ayyuh)), ("iqtadih", set(f.iqtadih))], left: set(f.left) })
    }
    fn pages(&self, rule: &str, r: Rawi) -> &[String] {
        match self.cites.get(rule) {
            Some(Cites::All(c)) => c,
            Some(Cites::By(c)) => c.get(r.name()).or_else(|| c.get(r.parent()?.name())).or_else(|| c.get("default")).map_or(&[], |c| c),
            None => &[],
        }
    }
}

/// The word's last letter that is read, an alif read at a stop only among them (budur 254, 332-333). The ṣilah the muṣḥaf writes
/// after a pronoun's hāʾ or mīm is not read at a stop.
fn last_read(w: &[Seg]) -> Option<usize> {
    let mut j = w.len().checked_sub(1)?;
    loop {
        let x = &w[j];
        let silah = matches!(x.small, Some(Small::Waw | Small::Ya | Small::HighYa))
            && x.vowel.is_none()
            && j > 0
            && (w[j - 1].has(tag::PRONOUN_HA | tag::MIM_JAM) || is(&w[j - 1], 'ه'));
        if x.silent != Some(Silent::Always) && !silah {
            return Some(j);
        }
        j = j.checked_sub(1)?;
    }
}

/// The letter before `j` that is read, else the first.
fn sounding(w: &[Seg], j: usize) -> Option<usize> {
    w[..j].iter().rposition(|x| x.silent.is_none())
}

fn wasl(next: Option<&Word>) -> bool {
    next.and_then(|n| n.first()).is_some_and(|x| x.wasl)
}

/// The mīm of the plural pronoun: tagged where it is sākin or has a ṣilah; with a vowel before a hamzat waṣl, the mīm after
/// the kāf, tāʾ or hāʾ of the pronoun (no other word of the muṣḥaf ends so there).
fn mim_jam(w: &[Seg], j: usize, next: Option<&Word>) -> bool {
    if w[j].has(tag::MIM_JAM) {
        return true;
    }
    if !is(&w[j], 'م') || w[j].shadda || j == 0 || !wasl(next) {
        return false;
    }
    let p = &w[j - 1];
    (among(p, "كت") && p.vowel == Some(Vowel::U)) || (is(p, 'ه') && matches!(p.vowel, Some(Vowel::U | Vowel::I)))
}

/// A vowel that is not the word's own (wafi 177): brought by naql, or before a hamzat waṣl so that two sākins do not meet: the
/// wāw of the plural, a letter that ends the word sākin elsewhere, or a word of the table.
fn arid(t: &Table, w: &[Seg], j: usize, text: &str, next: Option<&Word>) -> bool {
    let x = &w[j];
    if x.has(tag::NAQL_VOWEL) {
        return true;
    }
    if x.tanwin.is_some() || !wasl(next) {
        return false;
    }
    if is(x, 'و') && x.hamzah.is_none() && x.vowel == Some(Vowel::U) && w[j + 1..].iter().any(|s| s.silent.is_some()) {
        return true;
    }
    x.vowel == Some(Vowel::I) && (x.has(tag::SAKIN_STEM) || t.arid.contains(&plain(text)))
}

/// A madd or līn letter after an eased hamzah, which has no vowel written.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Eased {
    Madd,
    Lin,
}

/// What the letter `k` is after an eased hamzah: the alif and the wāw madd, the yāʾ madd after a kasrah (the dot below) and
/// else līn (أرأيت: wafi 82-83).
fn after_eased(w: &[Seg], k: usize) -> Option<Eased> {
    let s = &w[k];
    let p = &w[sounding(w, k)?];
    if !(p.tashil && p.vowel.is_none()) || s.vowel.is_some() || s.shadda || s.hamzah.is_some() || s.small.is_some() {
        return None;
    }
    match s.rasm {
        Some('ا' | 'و') => Some(Eased::Madd),
        Some('ي') if p.hamzah == Some(Hamzah::Below) => Some(Eased::Madd),
        Some('ي') => Some(Eased::Lin),
        _ => None,
    }
}

/// The madd letter a sākin hamzah was made after hamzat al-waṣl, whose vowel is the word's before (10:15:11, 26:10:6: budur 143).
fn after_wasl(w: &[Seg], k: usize) -> bool {
    let s = &w[k];
    let bare = s.vowel.is_none() && !s.sukun && !s.shadda && s.hamzah.is_none() && s.silent.is_none();
    k > 0 && w[k - 1].wasl && bare && among(s, "اوي")
}

type Length = Option<&'static str>;

fn pairs(ends: &[&'static str], long: &[Length], rawm: &[Length]) -> Vec<Way> {
    ends.iter().flat_map(|e| (if *e == "rawm" { rawm } else { long }).iter().map(move |v| (*e, *v))).collect()
}

impl Choices<'_> {
    fn muttasil(&self, i: usize) -> Res<Val> {
        Ok(self.e.st.resolve(self.rawi, Key::Muttasil, self.span.all[i], Tags::NONE)?.values[0])
    }

    /// The lengths with sukūn and ishmām of the letter before the last, those with rawm, and the rule cited.
    fn lengths(&self, r: &Resolved, w: &[Seg], j: usize, badal: Option<Val>) -> Res<(Vec<Length>, Vec<Length>, Option<&'static str>)> {
        let none = (vec![None], vec![None], None);
        let Some(k) = sounding(w, j).filter(|_| !w[j].shadda) else { return Ok(none) };
        let (i, at_hamzah) = (self.span.len() - 1, w[j].hamzah.is_some());
        let eased = after_eased(w, k);
        let of = |key| -> Res<Vec<Length>> {
            let a = self.e.st.resolve(self.rawi, key, self.span.all[i], Tags::NONE)?;
            Ok(a.values.iter().map(|v| Some(v.name())).collect())
        };
        let qasr = Some(Val::Qasr.name());
        // a hamzah and its alif, written as one (72:9:9), eased too (6:134:4)
        let one_letter = (w[k].hamzah.is_some() && w[k].madd) || w[k].has(tag::EASED_MADD);
        Ok(if madd_letter(w, k) || one_letter || after_wasl(w, k) || eased == Some(Eased::Madd) {
            if !at_hamzah {
                match badal.or_else(|| r.ran.asked.iter().find(|a| is_badal(a, i, w, k)).map(|a| a.value)) {
                    // Warsh's badal before the last letter: no length of the stop is under its own, and rawm keeps it (budur
                    // 21-22, 59)
                    Some(own @ (Val::Tawassut | Val::Tul)) => {
                        let ishba = Some(Val::Ishba.name());
                        let own = if own == Val::Tul { ishba } else { Some(own.name()) };
                        let long = of(Key::MaddArid)?.into_iter().filter(|v| *v == own || *v == ishba).collect();
                        (long, vec![own], Some("madd_arid"))
                    }
                    _ => (of(Key::MaddArid)?, vec![qasr], Some("madd_arid")),
                }
            } else {
                let madd = r.ran.asked.iter().find(|a| a.answer.base == Key::Muttasil && a.i == i && a.seg == k);
                // (a hamzah the stop alone reads is asked nothing in waṣl: Qālūn's 33:50:33, budur 257)
                match madd.map_or_else(|| self.muttasil(i), |a| Ok(a.answer.values[0]))? {
                    own @ (Val::Tawassut | Val::FuwayqTawassut) => {
                        let v = Some(own.name());
                        (vec![v, Some(Val::Ishba.name())], vec![v], Some("muttasil"))
                    }
                    v => (vec![Some(v.name())], vec![Some(v.name())], Some("muttasil")),
                }
            }
        } else if lin_letter(w, k) || eased == Some(Eased::Lin) {
            let own = if at_hamzah { of(Key::LinHamz)? } else { vec![qasr] };
            if own != [qasr] {
                let tul = Some(Val::Tul.name());
                let own: Vec<_> = own.into_iter().map(|v| if v == tul { Some(Val::Ishba.name()) } else { v }).collect();
                (own.clone(), own, Some("lin_hamz"))
            } else {
                (vec![Some(Val::Ishba.name()), Some(Val::Tawassut.name()), qasr], vec![qasr], Some("lin"))
            }
        } else {
            none
        })
    }

    /// The ways of the stop's last letter; none where it has no such ways: a madd letter, a letter sākin in waṣl too, a stop
    /// the books state with other letters, a hamzah at whose stop the rāwī has rules of his own.
    pub fn ways(&self, r: &Resolved) -> Res<Option<Ways>> {
        self.ways_at(r, None)
    }
    /// Where the letter before the last is a badal with lengths to choose from (Warsh's): its key, and the ways of the end
    /// by each of them, one way or more. No length of the stop is under the badal's own, and rawm keeps it (budur 21-22, 59).
    pub fn ways_by_badal(&self, r: &Resolved) -> Res<Option<ByLength>> {
        let i = self.span.len() - 1;
        let w = &r.ran.p.words[i];
        let Some(k) = last_read(w).and_then(|j| sounding(w, j)).filter(|_| self.span.stop) else { return Ok(None) };
        let badal = r.ran.asked.iter().find(|a| is_badal(a, i, w, k) && a.answer.values.len() > 1);
        let Some(badal) = badal else { return Ok(None) };
        let mut out = vec![];
        for v in badal.answer.values.iter() {
            match self.ways_at(r, Some(*v))? {
                Some(ways) => out.push((v.name(), ways)),
                None => return Ok(None),
            }
        }
        Ok(Some((badal.answer.key.to_string(), out)))
    }
    /// `badal`: the length of the badal before the last letter, where it is not the reading's.
    fn ways_at(&self, r: &Resolved, badal: Option<Val>) -> Res<Option<Ways>> {
        if !self.span.stop {
            return Ok(None);
        }
        let (t, i) = (&self.e.ends, self.span.len() - 1);
        let (joined, next) = (&r.ran.p.words[i], r.ran.p.words.get(i + 1));
        let text = self.span.text(i);
        let form = Form::chosen(&self.span.rasm, r.waqf.as_ref().map_or("", |f| &f.0));
        let word = form.filter(|f| f.changes() && f.is_a_word()).map(|f| f.write(joined));
        let w: &[Seg] = word.as_deref().unwrap_or(joined);
        let Some(j) = last_read(w).filter(|j| !w[*j].has(tag::FAWATIH) && !t.left.contains(&plain(text))) else { return Ok(None) };
        let x = &w[j];

        let changes = form.filter(|f| f.changes() && word.is_none());
        // (of the forms the books write, only the open tāʾ stopped as a hāʾ is a last letter read one way)
        if changes.is_some_and(|f| !is(x, 'ت') || !f.last_for_another()) {
            return Ok(None);
        }
        let (mut why, vowel) = if changes.is_some() || is(x, 'ة') {
            (Some("taa"), Vowel::A)
        } else {
            let Some(vowel) = x.vowel.filter(|_| x.small.is_none() && !madd_letter(w, j)) else { return Ok(None) };
            let own_rules = x.hamzah.is_some() && {
                let a = self.e.st.resolve(self.rawi, Key::WaqfHamz, self.span.all[i], Tags::NONE)?;
                a.values[0] != Val::None
            };
            // (the tanwīn of a fatḥah is read as an alif)
            if own_rules || (x.tanwin.is_some() && vowel == Vowel::A) {
                return Ok(None);
            }
            let letters = || text.chars().filter(|c| ('ء'..='ي').contains(c) && *c != 'ـ').collect::<String>();
            let ha = || t.ha_sakin.iter().find(|(_, words)| words.contains(&plain(text))).map(|(rule, _)| *rule);
            let why = if vowel == Vowel::A {
                None
            } else if let Some(rule) = ha() {
                Some(rule)
            } else if mim_jam(w, j, next) {
                Some("mim_jam")
            } else if x.tanwin.is_some() && t.idhin.iter().any(|e| letters().ends_with(e.as_str())) {
                Some("idhin")
            } else {
                arid(t, w, j, text, next).then_some("arid")
            };
            (why, vowel)
        };
        let mut ends = match vowel {
            _ if why.is_some() => vec!["sukun"],
            Vowel::A => vec!["sukun"],
            Vowel::U => vec!["sukun", "ishmam", "rawm"],
            Vowel::I => vec!["sukun", "rawm"],
        };
        let mut more = vec![];
        let mut rules = vec![why.unwrap_or("ends")];
        if is(x, 'ه') && ends.len() > 1 && x.has(tag::PRONOUN_HA) {
            rules.push("ha");
            let p = sounding(w, j).or(if j > 0 { Some(0) } else { None }).map(|k| &w[k]).unwrap_or(&w[w.len() - 1]);
            if matches!(p.vowel, Some(Vowel::U | Vowel::I))
                || among(p, "وي")
                || matches!(p.small, Some(Small::Waw | Small::Ya | Small::HighYa))
            {
                why = Some("ha");
                more = ends.split_off(1);
            }
        }
        // (the stop of Ḥamzah may have made a madd letter of a hamzah inside the word: wafi 80)
        let after = match &r.waqf {
            Some((_, Stop::Hamzah(_))) if form.is_none() => Some(self.stopped(r)?),
            _ => None,
        };
        let there = after.as_ref().and_then(|a| Some((a, last_read(a)?))).filter(|(a, k)| a[*k].rasm == x.rasm);
        // (where the stop changed the hamzah before that letter, the letter is the same madd or līn it was: budur 59)
        let same = |a: &[Seg], k: usize| {
            let (a, b) = (sounding(a, k).map(|x| a[x].rasm), sounding(w, j).map(|x| w[x]));
            b.is_some_and(|b| b.hamzah.is_none() && a == Some(b.rasm))
        };
        let (long, short, rule) = match there {
            Some((a, k)) => {
                let of = self.lengths(r, a, k, badal)?;
                let eased = sounding(a, k).and_then(|x| after_eased(a, x)).is_some();
                if (of.2.is_none() || eased) && same(a, k) { self.lengths(r, w, j, badal)? } else { of }
            }
            None => self.lengths(r, w, j, badal)?,
        };
        rules.extend(rule);
        if ends.len() == 1 && more.is_empty() && long.len() == 1 && why.is_none() && badal.is_none() {
            return Ok(None); // (a fatḥah: the ordinary sukūn, one way)
        }
        let mut cites: Vec<String> = vec![];
        for c in rules.iter().flat_map(|x| t.pages(x, self.rawi)) {
            if !cites.contains(c) {
                cites.push(c.clone())
            }
        }
        Ok(Some(Ways { ways: pairs(&ends, &long, &short), more: pairs(&more, &long, &short), why, cites }))
    }
}
