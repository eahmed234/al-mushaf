//! The ways of a letter merged by the idghām kabīr: what is left of its vowel, and the length of the madd or līn letter
//! before it (wafi 65-67, 80; budur 27, 31; ghayth-1 40). Nothing is written: the text is the same under every way of his.
//! Ḥamzah's merged tāʾ has one way, a full madd as before any lāzim sākin (wafi 79, 350), and its sign is drawn.
//!
//! The merge tags its letter with the vowel it lost, and one key is asked for it, by what its ways depend on:
//!
//! - the vowel: a ḍammah has the pure idghām, the idghām with ishmām, and rawm; a kasrah the pure idghām and rawm; a
//!   fatḥah the pure idghām alone (wafi 66). Four meetings of the lips have neither ishmām nor rawm (`lips`: wafi 65-66,
//!   by al-Shāṭibī; rawm there is others' and is not offered);
//! - the letter before it: after a madd or a līn letter, three lengths with the pure idghām and with ishmām, and with rawm
//!   qaṣr alone (wafi 66-67, 80). After a sākin that is neither, a second madhhab hides the letter with part of its vowel
//!   (ikhfāʾ), whatever the vowel and the meeting (wafi 67); it takes the place of rawm.
//!
//! A fatḥah, or one of the four, with a vowelled letter before it has one way, and no site. The mīm that only loses its
//! vowel before a bāʾ is one of the four, always after a vowelled letter (wafi 64), and is not tagged.
use super::*;
use crate::sound::{among, madd_letter, unread};

pub(super) const RULE: Rule = Rule { name: "kabir_ends", stratum: Stratum::C, find, act };

/// The sign of a madd mushbaʿ on the madd letter before the merged one, and where it was put.
pub(super) fn full_madd(ctx: &mut Ctx, j: usize) -> Touched {
    let (i, w) = (ctx.i, ctx.word_mut());
    if j == 0 || !madd_letter(w, j - 1) {
        return vec![];
    }
    w[j - 1].madd = true;
    vec![(i, j - 1)]
}

fn act(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    Some(if v == Val::IdghamIshba { full_madd(ctx, site.seg) } else { vec![] })
}

/// The tag that keeps the vowel a merged letter lost.
pub(super) fn lost(v: Option<Vowel>) -> Tags {
    match v {
        Some(Vowel::A) => tag::KABIR_A,
        Some(Vowel::U) => tag::KABIR_U,
        Some(Vowel::I) => tag::KABIR_I,
        None => Tags::NONE,
    }
}

/// A sākin wāw or yāʾ after a fatḥah, a letter written and not read between them passed over (18:23:3; the alif a naql left at
/// 38:17:9); a small yāʾ with its sukūn too (20:63:3).
pub fn lin_letter(w: &[Seg], j: usize) -> bool {
    let s = &w[j];
    (among(s, "وي") || (s.small == Some(Small::Ya) && s.sukun))
        && s.vowel.is_none()
        && s.hamzah.is_none()
        && !s.shadda
        && s.silent.is_none()
        && w[..j].iter().rev().find(|x| !unread(x)).is_some_and(|x| x.vowel == Some(Vowel::A))
}

/// What stands before the merged letter.
enum Before {
    /// A madd or a līn letter.
    Madd,
    /// A sākin that is neither.
    Sakin,
    Vowel,
}

fn before(w: &[Seg], j: usize) -> Before {
    match w[..j].iter().rposition(|s| s.silent.is_none()) {
        None => Before::Vowel,
        Some(k) if madd_letter(w, k) || lin_letter(w, k) => Before::Madd,
        Some(k) if w[k].vowel.is_some() => Before::Vowel,
        Some(_) => Before::Sakin,
    }
}

fn lips(a: &Seg, b: &Seg) -> bool {
    among(a, "بم") && among(b, "بم")
}

fn find(ctx: &Ctx) -> Vec<Site> {
    one(|| {
        let w = ctx.word();
        let j = w.iter().position(|s| s.has(tag::KABIR_A | tag::KABIR_U | tag::KABIR_I))?;
        let x = &w[j];
        let into = w[j + 1..].iter().find(|s| s.rasm.is_some() && s.silent.is_none()).or(ctx.nxt());
        let bare = x.has(tag::KABIR_A) || into.is_some_and(|n| lips(x, n));
        let damm = x.has(tag::KABIR_U);
        let key = match before(w, j) {
            Before::Madd if bare => Key::KabirMadd,
            Before::Madd if damm => Key::KabirMaddDamm,
            Before::Madd => Key::KabirMaddKasr,
            Before::Sakin if damm && !bare => Key::KabirSakinDamm,
            Before::Sakin => Key::KabirSakin,
            Before::Vowel if bare => return None,
            Before::Vowel if damm => Key::KabirDamm,
            Before::Vowel => Key::KabirKasr,
        };
        Some(Site::new(key, j))
    })
}
