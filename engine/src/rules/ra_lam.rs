//! The rāʾ thinned and the lām thickened (wafi 161-173), at the end of stratum `E`: every letter, vowel and tilt as it is
//! read. Nothing is written, the text is the same whichever wajh is read. A site is only where the readers part or a wajh
//! may be chosen; the rule every reader shares makes none.
use super::*;
use crate::sound::{ISTILA, after, among, back, heavy_lam, is, is_alif, last_sounding, madd_letter, still};

pub static RULES: &[Rule] = &[
    Rule { name: "tarqiq_ra", stratum: Stratum::E, find: find_ra, act: act_ra },
    Rule { name: "taghliz_lam", stratum: Stratum::E, find: find_lam, act: act_lam },
];

/// What a rāʾ stands after in its word.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Before {
    /// A yāʾ sākinah.
    Ya,
    /// Its word's own kasrah, next to it or over a sākin.
    Kasrah,
    /// That kasrah over a sākin letter of istiʿlāʾ other than the khāʾ.
    KasrahIstila,
    /// A tilted alif or letter.
    Imala,
}

/// The kasrah at k is a prefixed bāʾ's or lām's of jarr, another word's (wafi 162): the word's first letter, or after an
/// ʿaṭf's or an istifhām's alone. No word begins with a sākin, so a bāʾ with a sākin of the word after it is the word's own
/// (2:68:17); no other root bāʾ or lām stands before such a rāʾ. A shaddah on the word's first letter is the merge of the
/// tanwīn before it (39:29:10).
fn prefix(w: &[Seg], k: usize) -> bool {
    among(&w[k], "بل")
        && (k == 0 || !w[k].shadda)
        && !(k + 1 < w.len() && still(w, k + 1))
        && w[..k].iter().all(|s| s.vowel == Some(Vowel::A) && (among(s, "وف") || s.hamzah.is_some()))
}

fn own_kasrah(w: &[Seg], k: usize) -> bool {
    w[k].vowel == Some(Vowel::I) && !prefix(w, k)
}

fn ya_sakinah(w: &[Seg], k: usize) -> bool {
    let s = &w[k];
    let maqsurah = || is(s, 'ى') && madd_letter(w, k) && k > 0 && w[k - 1].vowel == Some(Vowel::A);
    s.vowel.is_none()
        && !s.shadda
        && s.hamzah.is_none()
        && (matches!(s.small, Some(Small::Ya | Small::HighYa)) || (among(s, "يى") && (s.sukun || !maqsurah())))
}

/// `None`: anything else, a kasrah of another word included.
pub fn before(w: &[Seg], j: usize) -> Option<Before> {
    let k = back(w, j)?;
    let s = &w[k];
    if ya_sakinah(w, k) {
        return Some(Before::Ya);
    }
    if s.vowel == Some(Vowel::I) {
        return own_kasrah(w, k).then_some(Before::Kasrah);
    }
    if s.imala || (s.vowel.is_none() && k > 0 && w[k - 1].imala && madd_letter(w, k)) {
        return Some(Before::Imala);
    }
    if !still(w, k) || !own_kasrah(w, back(w, k)?) {
        return None;
    }
    Some(if among(s, ISTILA) && !is(s, 'خ') { Before::KasrahIstila } else { Before::Kasrah })
}

/// A letter of istiʿlāʾ after the letter at j, or, with `over_alif`, after its alif (wafi 166).
pub fn istila_after(w: &[Seg], j: usize, over_alif: bool) -> bool {
    let mut n = after(w, j);
    let Some(a) = n.next() else { return false };
    among(a, ISTILA) || (over_alif && is_alif(a) && n.next().is_some_and(|b| among(b, ISTILA)))
}

/// The cause of Warsh's tarqīq, the words named by the page aside: a rāʾ with a fatḥah or a ḍammah, tanwīn or not, not
/// tilted, after a yāʾ sākinah (wafi 161) or a kasrah of its own word (wafi 162-163), with no istiʿlāʾ after it.
pub fn cause(w: &[Seg], j: usize) -> bool {
    let s = &w[j];
    is(s, 'ر')
        && matches!(s.vowel, Some(Vowel::A | Vowel::U))
        && !s.imala
        && matches!(before(w, j), Some(Before::Ya | Before::Kasrah))
        && !istila_after(w, j, true)
}

/// A sākin rāʾ after a kasrah and before a letter of istiʿlāʾ with a kasrah (firq: wafi 166).
pub fn firq(w: &[Seg], j: usize) -> bool {
    still(w, j)
        && after(w, j).next().is_some_and(|n| among(n, ISTILA) && n.vowel == Some(Vowel::I))
        && before(w, j) == Some(Before::Kasrah)
}

/// A rāʾ with the cause of Warsh's tarqīq, and for every reader: the rāʾ of `firq`; the last at a stop after a kasrah over
/// a sākin of istiʿlāʾ (miṣr, al-qiṭr: wafi 169); a listed one (the first of bi-shararin, read by the kasrah after it, and
/// at a stop its second: wafi 164). A word's last rāʾ at a stop is otherwise read by the letter before it, by all (wafi
/// 168-169).
fn find_ra(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    if !w.iter().any(|s| is(s, 'ر')) {
        return vec![];
    }
    let last = if ctx.stop() { last_sounding(w) } else { None };
    let here = |j: usize| {
        let s = &w[j];
        let ends = last == Some(j);
        if s.has(tag::RA_LISTED) {
            ends || matches!(s.vowel, Some(Vowel::A | Vowel::U))
        } else if ends && !(s.tanwin.is_some() && s.vowel == Some(Vowel::A)) {
            before(w, j) == Some(Before::KasrahIstila)
        } else {
            cause(w, j) || firq(w, j)
        }
    };
    (0..w.len()).filter(|j| is(&w[*j], 'ر') && here(*j)).map(|j| Site::new(Key::TarqiqRa, j)).collect()
}

/// The lām of the Name in the word: a doubled lām with a fatḥah after a lām, then a hāʾ, the word's last letter or before
/// the doubled mīm.
pub fn name_lam(w: &[Seg]) -> Option<usize> {
    (1..w.len()).find(|&j| {
        let s = &w[j];
        if !(is(s, 'ل') && s.shadda && s.vowel == Some(Vowel::A) && is(&w[j - 1], 'ل')) {
            return false;
        }
        let mut n = w[j + 1..].iter().filter(|x| x.small.is_none());
        let ends = n.next().is_some_and(|h| is(h, 'ه'))
            && n.next().is_none_or(|m| is(m, 'م') && m.shadda)
            && n.next().is_none();
        let lead = || w[..j - 1].iter().filter(|x| !x.wasl && !is_alif(x));
        ends && lead().count() <= 2 && lead().all(|x| x.hamzah.is_some() || among(x, "وفبتل"))
    })
}

/// The word before ends in a rāʾ whose alif the waṣl drops (نرى الله): the rāʾ is tilted, or has its fatḥ (wafi 156).
fn dropped_ra(ctx: &Ctx) -> bool {
    ctx.prv().is_some_and(|w| w.iter().any(|s| is(s, 'ر') && s.has(tag::ALIF_END) && s.has(imala::CLASS)))
}

/// A lām with a fatḥah after a ṣād, a ṭāʾ or a ẓāʾ that has a fatḥah or is sākin (wafi 170-171), or with an alif between
/// them (wafi 172), not tilted: with taqlīl it has tarqīq, with fatḥ taghlīẓ (wafi 172), so the imālah's choice carries it.
/// And the Name's lām after a word that ends in a rāʾ whose alif the waṣl drops (wafi 156, 173).
fn find_lam(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let mut out: Vec<Site> = (0..w.len()).filter(|j| heavy_lam(w, *j)).map(|j| Site::new(Key::TaghlizLam, j)).collect();
    if out.is_empty()
        && w.first().is_some_and(|s| s.wasl)
        && let Some(j) = name_lam(w)
        && dropped_ra(ctx)
    {
        out.push(Site::new(Key::TaghlizLam, j));
    }
    out
}

fn act_ra(_: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    matches!(v, Val::Tafkhim | Val::Tarqiq).then(Vec::new)
}

fn act_lam(_: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    matches!(v, Val::Tarqiq | Val::Taghliz).then(Vec::new)
}
