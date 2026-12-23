//! What a letter is read as, from the segments of its word: madd letters, letters written and not read, sākin letters,
//! and what stands before and after a rāʾ or a lām.
use crate::seg::*;

#[inline]
pub fn is(s: &Seg, c: char) -> bool {
    s.rasm == Some(c)
}
#[inline]
pub fn among(s: &Seg, letters: &str) -> bool {
    s.rasm.is_some_and(|c| letters.contains(c))
}

/// A madd letter: a small alif, wāw, yāʾ or high yāʾ with no vowel; an alif after a fatḥah, a wāw after a ḍammah, a yāʾ
/// after a kasrah, with no vowel, sukūn, shadda or hamzah; ى read as alif after a fatḥah (no small alif on it).
pub fn madd_letter(w: &[Seg], j: usize) -> bool {
    let s = &w[j];
    if s.vowel.is_some() || s.shadda || s.sukun || s.silent.is_some() || s.hamzah.is_some() || s.wasl || s.has(tag::SEAT) {
        return false;
    }
    let next = w.get(j + 1);
    if is(s, 'ا') && next.is_some_and(|n| n.attached() && n.hamzah.is_some()) {
        return false; // the seat of an eased hamzah drawn on it (a small alif with the dot)
    }
    if s.attached() && s.has(tag::FROM_HAMZAH) {
        return false; // the small letter over a hamzah's kept seat: the seat reads it, with its vowel
    }
    if matches!(s.small, Some(Small::Alif | Small::Waw | Small::Ya | Small::HighYa)) {
        return true;
    }
    if s.small.is_some() || s.tatweel {
        return false;
    }
    let Some(p) = before(w, j) else {
        return is(s, 'ا') && s.has(tag::NAQL_AFTER); // its vowel moved into the word before by naql
    };
    if p.tanwin.is_some() {
        return false;
    }
    match s.rasm {
        Some('ا') => p.vowel == Some(Vowel::A),
        Some('و') => p.vowel == Some(Vowel::U),
        Some('ي') => p.vowel == Some(Vowel::I),
        Some('ى') => {
            let small = next.is_some_and(|n| n.small == Some(Small::Alif) && n.attached());
            p.vowel == Some(Vowel::I) || (p.vowel == Some(Vowel::A) && !small)
        }
        _ => false,
    }
}

/// The segment read before segment j, silent letters skipped (the alif of وَجِاْيٓءَ, the yāʾ of وَمَلَإِيْهِۦ).
pub fn before(w: &[Seg], j: usize) -> Option<&Seg> {
    w[..j].iter().rev().find(|s| s.silent.is_none())
}

/// The last segment that is read: trailing silent letters (the alif after a plural wāw) skipped.
pub fn last_sounding(w: &[Seg]) -> Option<usize> {
    w.iter().rposition(|s| s.silent.is_none())
}

pub const ISTILA: &str = "خصضغطقظ";
const BEFORE_LAM: &str = "صطظ";

/// A letter written and not read: silent, a dropped hamzah's seat (the alif left by a naql).
pub fn unread(s: &Seg) -> bool {
    s.silent.is_some() || (s.has(tag::SEAT) && s.hamzah.is_none() && s.vowel.is_none())
}

/// A letter with no sign, read as the doubled letter after it (the article's lām before a sun letter).
pub fn merged(w: &[Seg], k: usize) -> bool {
    let s = &w[k];
    s.rasm.is_some()
        && s.small.is_none()
        && s.vowel.is_none()
        && !(s.sukun || s.shadda || s.wasl)
        && s.hamzah.is_none()
        && w.get(k + 1).is_some_and(|n| n.shadda)
        && !madd_letter(w, k)
}

/// The segment read before segment j in the word, `None` where the word has none: a merged letter ends the search (the
/// article's, so what is before it is another word's), as does hamzat al-waṣl.
pub fn back(w: &[Seg], j: usize) -> Option<usize> {
    let k = w[..j].iter().rposition(|s| !unread(s))?;
    (!w[k].wasl && !merged(w, k)).then_some(k)
}

/// The letters read after segment j.
pub fn after(w: &[Seg], j: usize) -> impl Iterator<Item = &Seg> {
    w[j + 1..].iter().filter(|s| !unread(s))
}

pub fn is_alif(s: &Seg) -> bool {
    s.small == Some(Small::Alif) || (is(s, 'ا') && s.hamzah.is_none() && !s.wasl && s.vowel.is_none())
}

/// A sākin that is a letter of its own (not a madd letter).
pub fn still(w: &[Seg], k: usize) -> bool {
    let s = &w[k];
    s.rasm.is_some() && s.small.is_none() && s.vowel.is_none() && !s.shadda && !s.wasl && (s.sukun || !madd_letter(w, k))
}

/// A lām with fatḥ after a ṣād, ṭāʾ or ẓāʾ with fatḥ or sākin, or over an alif after one with fatḥ; not tilted.
pub fn heavy_lam(w: &[Seg], j: usize) -> bool {
    let s = &w[j];
    if !is(s, 'ل') || s.vowel != Some(Vowel::A) || s.imala {
        return false;
    }
    let Some(k) = back(w, j) else { return false };
    let fath = |k: usize| among(&w[k], BEFORE_LAM) && w[k].vowel == Some(Vowel::A);
    if is_alif(&w[k]) {
        return back(w, k).is_some_and(fath);
    }
    fath(k) || (among(&w[k], BEFORE_LAM) && still(w, k))
}

/// The word's last letter where it is a lām of `heavy_lam`: at a stop its fatḥah goes (wafi 172).
pub fn last_lam(w: &[Seg]) -> Option<usize> {
    last_sounding(w).filter(|j| heavy_lam(w, *j) && w[*j].tanwin.is_none())
}

/// The index of a word's last read letter if it is a tanwīn or a nūn with no vowel (the alif or yāʾ after a fatḥ tanwīn
/// and silent letters skipped). Not the nūn of an opening letter's name.
pub fn final_nun(w: &[Seg]) -> Option<usize> {
    let j = (0..w.len()).rev().find(|&j| {
        let s = &w[j];
        let seat = among(s, "اى") && s.vowel.is_none() && s.small.is_none() && j > 0 && w[j - 1].tanwin.is_some();
        !(s.silent.is_some() || seat)
    })?;
    let x = &w[j];
    let nun = is(x, 'ن') && x.vowel.is_none() && !x.shadda && x.small.is_none() && !x.has(tag::FAWATIH);
    (x.tanwin.is_some() || nun).then_some(j)
}

/// The base form of a final nūn sākinah or tanwīn: the sukūn, the closed tanwīn.
pub fn neutral_nun(mut x: Seg) -> Seg {
    if x.tanwin.is_some() {
        x.tanwin = Some(Tanwin::Closed);
    } else {
        x.sukun = true;
        x.iqlab = false;
    }
    x
}

/// The letters written doubled in the idghām of a nūn sākinah or tanwīn.
pub const FULL: &str = "رلمن";
