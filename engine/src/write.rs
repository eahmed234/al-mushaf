//! Segments → text, in the KFGQPC Madinah ḍabṭ the spine is written in (docs/usul-model.md §5.6).
//!
//! A cluster is one written base character and the marks on it: a segment with a base of its own, then the attached small
//! letters drawn inside it. Its marks go in one order; a segment whose `order` is set had them in another in its source.
use crate::seg::*;
use crate::text::{self as T, Cl};

/// A state no text has.
pub type Bad = String;

pub fn vowel_glyph(v: Vowel) -> char {
    match v {
        Vowel::A => T::FATHA,
        Vowel::U => T::DAMMA,
        Vowel::I => T::KASRA,
    }
}
fn closed(v: Vowel) -> char {
    ['\u{64b}', '\u{64c}', '\u{64d}'][v as usize]
}
fn open(v: Vowel) -> char {
    ['\u{657}', '\u{65e}', '\u{656}'][v as usize]
}
fn silent(s: Silent) -> char {
    match s {
        Silent::Always => T::ZERO,
        Silent::Wasl => '\u{6e0}',
    }
}
pub fn small_glyph(s: Small) -> char {
    ['\u{670}', '\u{6e5}', '\u{6e6}', '\u{6e7}', '\u{6e8}', '\u{8f3}'][s as usize]
}
pub fn pause_glyph(p: Pause) -> char {
    ['\u{6d6}', '\u{6d7}', '\u{6d8}', '\u{6da}', '\u{6db}'][p as usize]
}
pub const SMALL_SIN: char = '\u{6dc}';
/// The small sīn below a ṣād that is read as a ṣād.
pub const SMALL_SIN_LOW: char = '\u{6e3}';
pub const SAJDAH_LINE: char = '\u{6e4}';
pub const SAJDAH: char = '\u{6e9}';

/// (the glyph of the vowel slot, the open tanwīn written after the hamzah's head).
fn vowel(s: &Seg) -> (Option<char>, Option<char>) {
    let Some(v) = s.vowel else { return (None, None) };
    if s.tashil && is_seat(s.rasm) && s.hamzah != Some(Hamzah::Line) && !s.tatweel {
        return (None, None); // tas-hīl on a seat shows the dot only; on a kashida the vowel stays
    }
    match s.tanwin {
        Some(Tanwin::Open) => (None, Some(open(v))),
        Some(Tanwin::Closed) => (Some(closed(v)), None),
        // the imālah sign takes the fatḥah's place
        _ if s.imala && v == Vowel::A && s.small.is_none() => (Some(imala(s)), None),
        _ => (Some(vowel_glyph(v)), None),
    }
}
fn imala(s: &Seg) -> char {
    if s.alt & alt::IMALA_LOZENGE != 0 { T::LOZENGE } else { T::IMALA }
}

/// The marks after the letter and its attached small letter's own: imālah, the dot, sakt.
fn tail(s: &Seg, out: &mut Cl) {
    if s.imala && !(s.vowel == Some(Vowel::A) && s.small.is_none() && s.tanwin.is_none()) {
        out.push(imala(s));
    }
    if s.tashil && s.alt & alt::DOT_BELOW != 0 {
        out.push(T::IMALA);
    } else if s.tashil || s.ishmam {
        out.push(T::TASHIL);
    }
    if s.sakt || s.sin {
        out.push(if s.alt & alt::SIN_LOW != 0 { SMALL_SIN_LOW } else { SMALL_SIN });
    }
}

fn iqlab(s: &Seg) -> Option<char> {
    if !(s.iqlab || s.tanwin == Some(Tanwin::Iqlab)) {
        return None;
    }
    let low = (s.vowel == Some(Vowel::I)) != (s.alt & alt::IQLAB_LOW != 0);
    Some(T::IQLAB[low as usize])
}

/// (base character, combining head mark) of a letter segment.
fn head(s: &Seg) -> Result<(char, Option<char>), Bad> {
    if let Some(h) = s.hamzah
        && !(s.tashil && h != Hamzah::Line)
    {
        let seat = if s.tatweel { Some(T::TATWEEL) } else { s.rasm };
        return Ok(match (seat, h) {
            (Some('ا'), Hamzah::Above) => ('أ', None),
            (Some('ا'), Hamzah::Below) => ('إ', None),
            (Some('و'), Hamzah::Above) => ('ؤ', None),
            (Some('ي'), Hamzah::Above) => ('ئ', None),
            (Some(c @ ('ي' | 'و')), Hamzah::Below) => (c, Some(T::HAMZA_BELOW)),
            (Some(T::TATWEEL), Hamzah::Above) => (T::TATWEEL, Some(T::HAMZA_ABOVE)),
            (Some(T::TATWEEL), Hamzah::Below) => (T::TATWEEL, Some(T::HAMZA_BELOW)),
            (None, Hamzah::Line) => ('ء', None),
            _ => return Err(format!("no glyph for a hamzah {} on {seat:?}", h.name())),
        });
    }
    if s.tatweel {
        return Ok((T::TATWEEL, None));
    }
    if s.wasl {
        return Ok((T::WASL, None));
    }
    Ok((s.rasm.ok_or("a letter with no base")?, None))
}

fn put(out: &mut Cl, c: Option<char>) {
    if let Some(c) = c {
        out.push(c)
    }
}

/// shadda, vowel, sukūn, silent: what every kind of letter opens with.
fn body(s: &Seg, v: Option<char>, out: &mut Cl) {
    if s.shadda {
        out.push(T::SHADDA)
    }
    put(out, v);
    if s.sukun {
        out.push(T::SUKUN)
    }
    put(out, s.silent.map(silent));
}

/// A segment with a base of its own, its tail left out.
fn own(s: &Seg) -> Result<Cl, Bad> {
    let (v, op) = vowel(s);
    let Some(small) = s.small else {
        let (base, hd) = head(s)?;
        let mut out = Cl::new(base);
        body(s, v, &mut out);
        put(&mut out, hd);
        put(&mut out, op);
        put(&mut out, iqlab(s));
        put(&mut out, s.madd.then_some(T::MADDAH));
        return Ok(out);
    };
    if s.hamzah.is_some() && !s.tashil {
        return Err("a hamzah on a small letter is only written with tas-hīl".into());
    }
    let mut out;
    if matches!(small, Small::Waw | Small::Ya) {
        out = Cl::new(small_glyph(small));
        body(s, v, &mut out);
        put(&mut out, op);
    } else {
        debug_assert!(s.tatweel);
        out = Cl::new(T::TATWEEL);
        body(s, v, &mut out);
        put(&mut out, op);
        // (its madd sign before it, as an attached one's)
        put(&mut out, s.madd.then_some(T::MADDAH));
        out.push(small_glyph(small));
        put(&mut out, iqlab(s));
        return Ok(out);
    }
    put(&mut out, iqlab(s));
    put(&mut out, s.madd.then_some(T::MADDAH));
    Ok(out)
}

/// An attached small letter: its madd sign before it, as the spine writes لَٰٓ.
fn attached(s: &Seg, out: &mut Cl) -> Result<(), Bad> {
    if s.hamzah.is_some() && !s.tashil {
        return Err("a hamzah on a small letter is only written with tas-hīl".into());
    }
    let (v, op) = vowel(s);
    body(s, v, out);
    put(out, op);
    put(out, s.madd.then_some(T::MADDAH));
    put(out, s.small.map(small_glyph));
    put(out, iqlab(s));
    Ok(())
}

/// One cluster: a segment and the attached small letters after it. `canonical`: a kept `order` ignored.
pub fn cluster(group: &[Seg], canonical: bool) -> Result<Cl, Bad> {
    for s in group {
        if let Some(p) = s.problem() {
            return Err(format!("{p}: {s:?}"));
        }
    }
    let mut out = own(&group[0])?;
    tail(&group[0], &mut out);
    for s in &group[1..] {
        attached(s, &mut out)?;
        tail(s, &mut out);
    }
    if let (Some(o), false) = (group[0].order, canonical) {
        let (o, marks) = (o.to_vec(), out.marks().to_vec());
        // (a rule that added or took a mark after decode kept the source's order: that order was of other marks, so the
        // cluster is written in the writer's)
        if o.len() == marks.len() {
            let mut sorted = o.clone();
            sorted.sort_unstable();
            if sorted.iter().enumerate().any(|(i, k)| i != *k) {
                return Err(format!("order {o:?} does not fit {} marks", marks.len()));
            }
            let mut c = Cl::new(out.b());
            o.iter().for_each(|k| c.push(marks[*k]));
            return Ok(c);
        }
    }
    Ok(out)
}

/// The first segment of each written cluster.
pub fn starts(segs: &[Seg]) -> Vec<usize> {
    segs.iter().enumerate().filter(|(_, s)| !s.attached()).map(|(i, _)| i).collect()
}

/// Each written cluster of the word in turn.
fn each(segs: &[Seg], mut f: impl FnMut(Cl)) -> Result<(), Bad> {
    if segs.first().is_some_and(|s| s.attached()) {
        return Err("an attached small letter needs a letter before it".into());
    }
    let mut i = 0;
    while i < segs.len() {
        let mut j = i + 1;
        while j < segs.len() && segs[j].attached() {
            j += 1;
        }
        f(cluster(&segs[i..j], false)?);
        i = j;
    }
    Ok(())
}

/// The word's written clusters, with no boundary sign: `text::letters` of its text, without writing it.
pub fn clusters(segs: &[Seg]) -> Result<Vec<Cl>, Bad> {
    let mut out = Vec::with_capacity(segs.len());
    each(segs, |c| out.push(c))?;
    Ok(out)
}

/// The segments' text with no boundary sign.
pub fn bare(segs: &[Seg]) -> Result<String, Bad> {
    // (a letter and its marks are two or three characters of two bytes)
    let mut out = String::with_capacity(6 * segs.len() + 6);
    each(segs, |c| out.extend(c.chars()))?;
    Ok(out)
}

/// The word's text: its clusters, then the overline, the pause sign and the sajdah sign of `end`.
pub fn write(segs: &[Seg], end: &Boundary) -> Result<String, Bad> {
    let mut text = bare(segs)?;
    if end.is_none() {
        return Ok(text);
    }
    if end.pause_back.is_some_and(|b| b == 0 || end.pause.is_none()) || end.line_back.is_some_and(|b| b == 0 || !end.line) {
        return Err("a boundary sign written early that is not there".into());
    }
    for (glyph, back) in [(end.line.then_some(SAJDAH_LINE), end.line_back), (end.pause.map(pause_glyph), end.pause_back)] {
        let Some(g) = glyph else { continue };
        let back = back.unwrap_or(0) as usize;
        let n = text.chars().count();
        if back + 1 > n {
            return Err(format!("a boundary mark {back} code points before the end of a text of {n}"));
        }
        let at = text.char_indices().nth(n - back).map_or(text.len(), |x| x.0);
        text.insert(at, g);
    }
    if end.sajdah {
        text.push(SAJDAH);
    }
    Ok(text)
}
