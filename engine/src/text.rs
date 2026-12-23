//! A written word as the patterns read it: clusters, letters, skeletons, and the marks' code points.

pub const FATHA: char = '\u{64e}';
pub const DAMMA: char = '\u{64f}';
pub const KASRA: char = '\u{650}';
pub const SHADDA: char = '\u{651}';
/// The round zero on a letter never read.
pub const ZERO: char = '\u{652}';
pub const MADDAH: char = '\u{653}';
pub const HAMZA_ABOVE: char = '\u{654}';
pub const HAMZA_BELOW: char = '\u{655}';
pub const SUKUN: char = '\u{6e1}';
pub const DAGGER: char = '\u{670}';
pub const IMALA: char = '\u{65c}';
pub const LOZENGE: char = '\u{6ea}';
pub const TASHIL: char = '\u{6ec}';
pub const WASL: char = '\u{671}';
pub const SMALL_WAW: char = '\u{6e5}';
pub const SMALL_YA: char = '\u{6e6}';
pub const TATWEEL: char = '\u{640}';
/// The two marks of iqlāb: the small mīm above and below.
pub const IQLAB: [char; 2] = ['\u{6e2}', '\u{6ed}'];
/// Every tanwīn sign, KFGQPC's open ones included.
pub const TANWIN: [char; 9] =
    ['\u{64b}', '\u{64c}', '\u{64d}', '\u{8f0}', '\u{8f1}', '\u{8f2}', '\u{656}', '\u{657}', '\u{65e}'];
pub const SHORT: [char; 3] = [FATHA, DAMMA, KASRA];
/// The kasrah and its tanwīn.
pub const KASR: [char; 4] = [KASRA, '\u{64d}', '\u{656}', '\u{8f2}'];

#[inline]
pub fn is_vowel(c: char) -> bool {
    SHORT.contains(&c) || TANWIN.contains(&c)
}

/// The signs of a boundary (not U+06DC, the sign of sakt).
#[inline]
pub fn is_pause(c: char) -> bool {
    matches!(c, '\u{6d6}'..='\u{6db}' | '\u{6de}' | '\u{6e9}')
}

/// A combining mark (Unicode category Mn) of the Arabic blocks.
#[inline]
pub fn is_mark(c: char) -> bool {
    matches!(c, '\u{610}'..='\u{61a}' | '\u{64b}'..='\u{65f}' | '\u{670}' | '\u{6d6}'..='\u{6dc}' | '\u{6df}'..='\u{6e4}'
        | '\u{6e7}' | '\u{6e8}' | '\u{6ea}'..='\u{6ed}' | '\u{897}'..='\u{89f}' | '\u{8ca}'..='\u{8e1}' | '\u{8e3}'..='\u{8ff}')
}

/// The marks `plain` takes out: `[ً-ٰٟۖ-ۭـ]`.
#[inline]
fn is_plain_mark(c: char) -> bool {
    matches!(c, '\u{64b}'..='\u{65f}' | '\u{670}' | '\u{6d6}'..='\u{6ed}' | '\u{640}')
}

/// A letter of the range ء-ي.
#[inline]
pub fn is_letter(c: char) -> bool {
    matches!(c, '\u{621}'..='\u{64a}')
}

const MAX: usize = 9;

/// A cluster: one base character and the marks on it.
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
pub struct Cl {
    n: u8,
    c: [char; MAX],
}

impl Cl {
    pub fn new(base: char) -> Cl {
        let mut c = ['\0'; MAX];
        c[0] = base;
        Cl { n: 1, c }
    }
    #[inline]
    pub fn push(&mut self, m: char) {
        self.c[self.n as usize] = m;
        self.n += 1;
    }
    pub fn with(mut self, m: char) -> Cl {
        self.push(m);
        self
    }
    /// The base character.
    #[inline]
    pub fn b(&self) -> char {
        self.c[0]
    }
    #[inline]
    pub fn chars(&self) -> &[char] {
        &self.c[..self.n as usize]
    }
    #[inline]
    pub fn marks(&self) -> &[char] {
        &self.c[1..self.n as usize]
    }
    /// The mark is on the letter.
    #[inline]
    pub fn has(&self, m: char) -> bool {
        self.chars().contains(&m)
    }
    /// One of these marks is on the letter.
    #[inline]
    pub fn any(&self, ms: &[char]) -> bool {
        self.marks().iter().any(|m| ms.contains(m))
    }
    #[inline]
    pub fn tanwin(&self) -> bool {
        self.any(&TANWIN)
    }
    /// A vowel or a tanwīn is on it.
    #[inline]
    pub fn vowel(&self) -> bool {
        self.marks().iter().any(|m| is_vowel(*m))
    }
    /// The letter is one of these.
    #[inline]
    pub fn is(&self, letters: &str) -> bool {
        letters.contains(self.b())
    }
    /// The base character with no mark.
    #[inline]
    pub fn bare(&self, c: char) -> bool {
        self.n == 1 && self.c[0] == c
    }
}
impl std::fmt::Debug for Cl {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        write!(f, "{:?}", self.chars().iter().collect::<String>())
    }
}

/// The word's letters: a base character plus the marks after it. The small wāw and yāʾ count as bases: they are written
/// letters of ṣilah. A leading mark with no base is a cluster of its own.
pub fn clusters(w: &str) -> Vec<Cl> {
    let mut out: Vec<Cl> = Vec::with_capacity(w.len() / 3 + 1);
    for c in w.chars() {
        match out.last_mut() {
            Some(l) if is_mark(c) => l.push(c),
            _ => out.push(Cl::new(c)),
        }
    }
    out
}

/// The clusters as the patterns read them: pause signs out, empty clusters dropped.
pub fn letters(w: &str) -> Vec<Cl> {
    let mut out: Vec<Cl> = Vec::with_capacity(w.len() / 3 + 1);
    let mut fresh = true; // (a cluster whose base was a pause sign: its next mark, if any, opens it)
    for c in w.chars() {
        let mark = is_mark(c) && !(out.is_empty() && fresh);
        if !mark {
            fresh = true;
        }
        if is_pause(c) {
            continue;
        }
        if fresh || out.is_empty() {
            out.push(Cl::new(c));
            fresh = false;
        } else {
            out.last_mut().unwrap().push(c);
        }
    }
    out
}

pub fn join(cls: &[Cl]) -> String {
    cls.iter().flat_map(|c| c.chars()).collect()
}

fn rank(c: char) -> u8 {
    match c {
        SHADDA => 0,
        '\u{64b}' | '\u{8f0}' | '\u{64c}' | '\u{8f1}' | '\u{64d}' | '\u{8f2}' | FATHA | DAMMA | KASRA | ZERO | SUKUN => 1,
        MADDAH => 2,
        _ => 3,
    }
}

/// The internal encoding of one word: a precomposed alif with maddah as alif + maddah; a tatweel used as a stretch
/// dropped (one that carries a mark kept); the marks of a letter in one order (shadda, vowel / sukūn / tanwīn, maddah,
/// the rest), the source's order kept within a rank.
pub fn normalize(w: &str) -> String {
    let w: Vec<char> = w.replace('\u{622}', "\u{627}\u{653}").chars().collect();
    let kept: String = w
        .iter()
        .enumerate()
        .filter(|(i, c)| **c != TATWEEL || w.get(i + 1).is_some_and(|n| is_mark(*n)))
        .map(|(_, c)| *c)
        .collect();
    let mut out = String::with_capacity(kept.len());
    for cl in clusters(&kept) {
        let mut m = cl.marks().to_vec();
        if !is_mark(cl.b()) {
            m.sort_by_key(|c| rank(*c));
        }
        out.push(cl.b());
        out.extend(m);
    }
    out
}

/// The word's letters only: hamzah on alif, آ and ٱ as ا, ى as ي; marks out.
pub fn plain(w: &str) -> String {
    w.chars().filter(|c| !is_plain_mark(*c)).map(|c| match c {
        'أ' | 'إ' | 'آ' | WASL => 'ا',
        'ى' => 'ي',
        c => c,
    }).collect()
}

/// `plain` with the letters as written.
pub fn unmarked(w: &str) -> String {
    w.chars().filter(|c| !is_plain_mark(*c)).collect()
}

/// The letters of the range ء-ي (the marks, ٱ and the small letters out).
pub fn only_letters(w: &str) -> String {
    w.chars().filter(|c| is_letter(*c)).collect()
}

/// Marks and tatweel out, أ إ آ ٱ as ا and ى as ي.
pub fn fold(w: &str) -> String {
    w.chars()
        .filter(|c| !matches!(c, '\u{610}'..='\u{61a}' | '\u{64b}'..='\u{65f}' | '\u{670}' | '\u{6d6}'..='\u{6ed}' | '\u{640}'))
        .map(|c| match c {
            'أ' | 'إ' | 'آ' | WASL => 'ا',
            'ى' => 'ي',
            c => c,
        })
        .collect()
}

/// Letters for matching a book word with a Ḥafṣ word: no marks, alifs or tatweel; ؤ and ئ as ء.
pub fn skel(w: &str) -> String {
    fold(w)
        .chars()
        .map(|c| if matches!(c, 'أ' | 'إ' | 'ؤ' | 'ئ' | 'آ') { 'ء' } else { c })
        .filter(|c| is_letter(*c) && !matches!(*c, 'ا' | TATWEEL))
        .collect()
}
