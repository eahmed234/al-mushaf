//! Text → segments, the inverse of `write`: `write(decode(w)) == w` for every word of the spine and of every reading.
//!
//! A cluster is read mark by mark into the current segment. A small alif, high yāʾ, nūn or wāw starts a segment attached to
//! the cluster; the marks after it are its own, and a madd sign just before a small alif is the small alif's. Then the
//! cluster is written back: marks the source wrote in another order are kept as a permutation (`Seg::order`), and
//! anything else that does not come back the same is an error, as is a code point no text uses.
use crate::seg::*;
use crate::text::{self as T, Cl};
use crate::write as W;

/// A word the segment model cannot hold.
pub type Undecodable = String;

fn small_of(c: char) -> Option<Small> {
    Small::ALL.iter().copied().find(|s| W::small_glyph(*s) == c)
}

fn is_base(c: char) -> bool {
    LETTERS.contains(c) || matches!(c, T::WASL | T::TATWEEL | T::SMALL_WAW | T::SMALL_YA | 'أ' | 'إ' | 'ؤ' | 'ئ' | 'ء')
}

fn is_known_mark(c: char) -> bool {
    matches!(c, '\u{64b}'..='\u{657}' | '\u{65c}' | '\u{65e}' | '\u{670}' | '\u{6dc}' | '\u{6e0}'..='\u{6e3}'
        | '\u{6e7}' | '\u{6e8}' | '\u{6ea}' | '\u{6ec}' | '\u{6ed}' | '\u{8f3}')
}

fn base(c: char) -> Seg {
    let ham = |seat, h| Seg { rasm: seat, hamzah: Some(h), ..Seg::default() };
    match c {
        'أ' => ham(Some('ا'), Hamzah::Above),
        'إ' => ham(Some('ا'), Hamzah::Below),
        'ؤ' => ham(Some('و'), Hamzah::Above),
        'ئ' => ham(Some('ي'), Hamzah::Above),
        'ء' => ham(None, Hamzah::Line),
        T::WASL => Seg { rasm: Some('ا'), wasl: true, ..Seg::default() },
        T::TATWEEL => Seg { tatweel: true, ..Seg::default() },
        T::SMALL_WAW => Seg::small(Small::Waw),
        T::SMALL_YA => Seg::small(Small::Ya),
        c => Seg::letter(c),
    }
}

/// Sets a flag; an error where it is set already.
fn once(f: &mut bool, what: &str) -> Result<(), Undecodable> {
    if std::mem::replace(f, true) { Err(format!("{what} written twice")) } else { Ok(()) }
}
fn once_of<X: PartialEq>(f: &mut Option<X>, v: X, what: &str) -> Result<(), Undecodable> {
    if f.is_some() {
        return Err(format!("{what} written twice"));
    }
    *f = Some(v);
    Ok(())
}

fn mark(s: &mut Seg, m: char) -> Result<(), Undecodable> {
    let i = |v: Option<Vowel>| v == Some(Vowel::I);
    match m {
        T::FATHA | T::DAMMA | T::KASRA => {
            once_of(&mut s.vowel, [Vowel::A, Vowel::U, Vowel::I][m as usize - 0x64e], "a vowel")?;
            if s.iqlab {
                // the small mīm was written before the vowel: a tanwīn of iqlāb after all
                let low = s.alt & alt::IQLAB_LOW != 0;
                s.alt = s.alt & !alt::IQLAB_LOW | if low != i(s.vowel) { alt::IQLAB_LOW } else { 0 };
                s.iqlab = false;
                s.tanwin = Some(Tanwin::Iqlab);
            }
        }
        '\u{64b}'..='\u{64d}' | '\u{656}' | '\u{657}' | '\u{65e}' => {
            let (v, t) = match m {
                '\u{64b}' => (Vowel::A, Tanwin::Closed),
                '\u{64c}' => (Vowel::U, Tanwin::Closed),
                '\u{64d}' => (Vowel::I, Tanwin::Closed),
                '\u{657}' => (Vowel::A, Tanwin::Open),
                '\u{65e}' => (Vowel::U, Tanwin::Open),
                _ => (Vowel::I, Tanwin::Open),
            };
            once_of(&mut s.vowel, v, "a vowel")?;
            once_of(&mut s.tanwin, t, "a tanwīn")?;
        }
        '\u{6e2}' | '\u{6ed}' => {
            if (m == T::IQLAB[1]) != i(s.vowel) {
                s.alt |= alt::IQLAB_LOW;
            }
            if s.vowel.is_some() {
                once_of(&mut s.tanwin, Tanwin::Iqlab, "iqlāb on a tanwīn")?;
            } else {
                once(&mut s.iqlab, "iqlāb")?;
            }
        }
        T::SHADDA => once(&mut s.shadda, "a shaddah")?,
        T::SUKUN => once(&mut s.sukun, "a sukūn")?,
        T::ZERO => once_of(&mut s.silent, Silent::Always, "a zero")?,
        '\u{6e0}' => once_of(&mut s.silent, Silent::Wasl, "a zero")?,
        T::MADDAH => once(&mut s.madd, "a madd sign")?,
        T::HAMZA_ABOVE | T::HAMZA_BELOW => {
            if !s.tatweel && !matches!(s.rasm, Some('ي' | 'و')) {
                return Err(format!("a hamzah mark on {s:?}"));
            }
            once_of(&mut s.hamzah, if m == T::HAMZA_ABOVE { Hamzah::Above } else { Hamzah::Below }, "a hamzah")?;
        }
        T::IMALA | T::LOZENGE => {
            if m == T::IMALA
                && s.rasm == Some('ا')
                && !(s.wasl || s.hamzah.is_some() || s.small.is_some() || s.tatweel || s.vowel.is_some() || s.imala || s.shadda || s.madd)
            {
                // the low dot on a bare alif: a kasr hamzah's tas-hīl on its seat (stop forms; no text has an imālah on one)
                once(&mut s.tashil, "tas-hīl")?;
                s.hamzah = Some(Hamzah::Below);
                s.alt |= alt::DOT_BELOW;
                return Ok(());
            }
            once(&mut s.imala, "an imālah")?;
            if m == T::LOZENGE {
                s.alt |= alt::IMALA_LOZENGE;
            }
            if s.small.is_none() && s.vowel.is_none() {
                s.vowel = Some(Vowel::A); // the sign stands in the fatḥah's place
            }
        }
        T::TASHIL if s.alt & alt::DOT_BELOW != 0 => {
            // (with the dot above, the low one is the imālah of an eased hamzah, which has no vowel sign: رٜاٜ۬ىٰ, 53:18:2
            // stopped on)
            s.alt &= !alt::DOT_BELOW;
            (s.imala, s.hamzah) = (true, Some(Hamzah::Above));
        }
        T::TASHIL => {
            if s.hamzah.is_some() || is_seat(s.rasm) || s.tatweel || s.small == Some(Small::Alif) {
                once(&mut s.tashil, "tas-hīl")?;
                s.hamzah = s.hamzah.or(Some(if i(s.vowel) { Hamzah::Below } else { Hamzah::Above }));
            } else {
                once(&mut s.ishmam, "ishmām")?;
            }
        }
        W::SMALL_SIN => {
            if s.rasm == Some('ص') && !s.madd {
                once(&mut s.sin, "a small sīn")?
            } else {
                once(&mut s.sakt, "a sakt")?
            }
        }
        W::SMALL_SIN_LOW if s.rasm == Some('ص') => {
            once(&mut s.sin, "a small sīn")?;
            s.alt |= alt::SIN_LOW;
        }
        _ => return Err(format!("U+{:04X} is no mark of a letter", m as u32)),
    }
    Ok(())
}

fn cluster(cl: &Cl, segs: &mut Vec<Seg>) -> Result<(), Undecodable> {
    let at = segs.len();
    segs.push(base(cl.b()));
    let mut prev = '\0';
    for &m in cl.marks() {
        let k = segs.len() - 1;
        let cur = segs[k];
        if let Some(name) = small_of(m) {
            if cur.tatweel && cur.small.is_none() && cur.hamzah.is_none() && !cur.tashil && k == at {
                segs[k].small = Some(name); // the kashida is the small letter's own seat
            } else {
                let mut new = Seg::small(name);
                if name == Small::Alif && prev == T::MADDAH && cur.madd {
                    segs[k].madd = false;
                    new.madd = true;
                }
                segs.push(new);
            }
        } else if matches!(m, T::IMALA | T::LOZENGE)
            && cur.small == Some(Small::Alif)
            && !cur.tatweel
            && k > at
            && segs[k - 1].small.is_none()
            && segs[k - 1].vowel.is_none()
            && !segs[k - 1].imala
        {
            // the sign after a dagger alif whose letter has no vowel is in that letter's fatḥah's place; the order is kept
            mark(&mut segs[k - 1], m)?;
        } else {
            mark(&mut segs[k], m)?;
        }
        prev = m;
    }
    let first = segs[at];
    if cl.b() == T::TATWEEL && first.small.is_none() && first.hamzah.is_none() && !first.tashil && !cl.marks().is_empty() {
        return Err("a kashida with marks but no hamzah or small letter".into());
    }
    let canon = W::cluster(&segs[at..], true)?;
    if canon != *cl {
        let (a, b) = (canon.marks(), cl.marks());
        let sorted = |m: &[char]| {
            let mut v = m.to_vec();
            v.sort_unstable();
            v
        };
        if canon.b() != cl.b() || sorted(a) != sorted(b) {
            return Err(format!("cluster {cl:?} comes back as {canon:?}"));
        }
        let mut used = vec![false; a.len()];
        let order: Vec<usize> = b
            .iter()
            .map(|c| {
                let k = (0..a.len()).find(|k| a[*k] == *c && !used[*k]).unwrap();
                used[k] = true;
                k
            })
            .collect();
        segs[at].order = Some(Order::new(&order));
    }
    Ok(())
}

/// The word's segments and its boundary: the overline, the pause sign and the sajdah sign, which end the word (the sajdah
/// sign must; one of the others written before something else is kept as `line_back` / `pause_back`).
pub fn decode(word: &str) -> Result<Word, Undecodable> {
    let fail = |e: String| format!("{word:?}: {e}");
    let mut cs: Vec<char> = word.chars().collect();
    let mut end = Boundary::default();
    if cs.last() == Some(&W::SAJDAH) {
        cs.pop();
        end.sajdah = true;
        if cs.is_empty() {
            return Err(fail("the sajdah sign must follow a letter".into()));
        }
    }
    if cs.contains(&W::SAJDAH) {
        return Err(fail("the sajdah sign must end the word".into()));
    }
    let pause = |c: char| Pause::ALL.iter().copied().find(|p| W::pause_glyph(*p) == c);
    let mut take = |test: &dyn Fn(char) -> bool| -> Result<Option<(char, Option<u8>)>, Undecodable> {
        let mut at = cs.iter().enumerate().filter(|(_, c)| test(**c)).map(|(k, _)| k);
        let Some(k) = at.next() else { return Ok(None) };
        if at.next().is_some() {
            return Err(fail("two boundary marks of one kind".into()));
        }
        if k == 0 {
            return Err(fail("a mark with no letter before it".into()));
        }
        let back = (cs.len() - k - 1) as u8;
        Ok(Some((cs.remove(k), (back > 0).then_some(back))))
    };
    if let Some((c, back)) = take(&|c| pause(c).is_some())? {
        (end.pause, end.pause_back) = (pause(c), back);
    }
    if let Some((_, back)) = take(&|c| c == W::SAJDAH_LINE)? {
        (end.line, end.line_back) = (true, back);
    }
    let mut cls: Vec<Cl> = Vec::with_capacity(cs.len());
    for (k, &c) in cs.iter().enumerate() {
        if is_known_mark(c) {
            cls.last_mut().ok_or_else(|| fail("a mark with no letter before it".into()))?.push(c);
        } else if is_base(c) {
            cls.push(Cl::new(c));
        } else {
            return Err(fail(format!("U+{:04X} at {k} is not in the segment inventory", c as u32)));
        }
    }
    let mut segs = Vec::with_capacity(cls.len() + 2);
    for cl in &cls {
        cluster(cl, &mut segs).map_err(fail)?;
    }
    Ok(Word { segs, end })
}
