//! The segment (docs/usul-model.md §5.1): one written letter of a word, with the rasm letter it stands on, the sound it
//! carries, the ḍabṭ a reading has applied to it, and its tags (facts about the letter that rules read).
//!
//! `write::write` decides the glyphs. Nothing but `decode` and `write` knows which code point draws which state.
use std::fmt;

macro_rules! names {
    ($(#[$m:meta])* $t:ident { $($v:ident = $s:literal),+ $(,)? }) => {
        $(#[$m])*
        #[derive(Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord, Debug)]
        #[repr(u8)]
        pub enum $t { $($v),+ }
        impl $t {
            pub const ALL: &'static [$t] = &[$($t::$v),+];
            pub fn name(self) -> &'static str { match self { $($t::$v => $s),+ } }
            pub fn parse(s: &str) -> Option<$t> { match s { $($s => Some($t::$v),)+ _ => None } }
        }
    };
}

names! { Vowel { A = "a", U = "u", I = "i" } }
names! {
    /// `Closed`: iẓhār; `Open`: the staggered sign of idghām and ikhfāʾ; `Iqlab`: the vowel and a small mīm.
    Tanwin { Closed = "closed", Open = "open", Iqlab = "iqlab" }
}
names! {
    /// `Always`: the round zero on a letter never read; `Wasl`: the oblong zero, read at a stop only.
    Silent { Always = "always", Wasl = "wasl" }
}
names! { Hamzah { Above = "above", Below = "below", Line = "line" } }
names! {
    /// A letter that is not in the rasm. `Waw` and `Ya` have a base character of their own; the others are drawn inside
    /// the cluster before them, or on a kashida.
    Small { Alif = "alif", Waw = "waw", Ya = "ya", HighYa = "high_ya", HighNun = "high_nun", HighWaw = "high_waw" }
}
names! { Pause { Sala = "sala", Qala = "qala", Lazim = "lazim", Jaiz = "jaiz", Muanaqah = "muanaqah" } }

/// The rasm letters: the base characters that are a letter of the skeleton.
pub const LETTERS: &str = "ابتثجحخدذرزسشصضطظعغفقكلمنهويةى";
/// The same as bits from U+0600 on: the writer asks it of every segment it writes.
const LETTER_BITS: u128 = {
    let (s, mut bits, mut i) = (LETTERS.as_bytes(), 0, 0);
    while i < s.len() {
        // (two bytes each in UTF-8)
        bits |= 1 << ((s[i] as u32 & 31) << 6 | s[i + 1] as u32 & 63) - 0x600;
        i += 2;
    }
    bits
};
fn is_rasm_letter(c: char) -> bool {
    (c as u32).checked_sub(0x600).is_some_and(|i| i < 128 && LETTER_BITS >> i & 1 == 1)
}

/// A rasm letter a hamzah stands on.
pub fn is_seat(c: Option<char>) -> bool {
    matches!(c, Some('ا' | 'و' | 'ي' | 'ى'))
}

/// Glyph variants: where one state has two glyphs in the texts, the less common one.
pub mod alt {
    pub const IMALA_LOZENGE: u8 = 1;
    /// The small mīm of iqlāb on the other side of its letter than its vowel asks.
    pub const IQLAB_LOW: u8 = 2;
    /// The tas-hīl dot of a kasr hamzah on an alif seat, drawn below (stop forms only).
    pub const DOT_BELOW: u8 = 4;
    /// The small sīn below its ṣād: the ṣād is read, and the sīn is his other way.
    pub const SIN_LOW: u8 = 8;
    pub const NAMES: [(u8, &str); 4] =
        [(DOT_BELOW, "dot_below"), (IMALA_LOZENGE, "imala_lozenge"), (IQLAB_LOW, "iqlab_low"), (SIN_LOW, "sin_low")];
}

macro_rules! tags {
    ($($c:ident = $s:literal),+ $(,)?) => {
        #[allow(non_camel_case_types, clippy::upper_case_acronyms)]
        #[derive(Clone, Copy)]
        #[repr(u8)]
        enum TagIx { $($c),+ }
        /// Every tag a letter can carry (what each means and where it comes from: docs/usul-model.md).
        pub mod tag {
            use super::{TagIx, Tags};
            $(pub const $c: Tags = Tags(1u128 << (TagIx::$c as u8));)+
        }
        const TAG_NAMES: &[&str] = &[$($s),+];
    };
}

tags! {
    PRONOUN_HA = "pronoun_ha", SILAH_LISTED = "silah_listed", MIM_JAM = "mim_jam", YA_IDAFA = "ya_idafa",
    YA_ABSENT = "ya_absent", INNER_MUNFASIL = "inner_munfasil", IDKHAL = "idkhal", ARTICLE = "article",
    BADAL_LISTED = "badal_listed", MADD_HARFI = "madd_harfi", FAWATIH = "fawatih", HAMZ_AYN = "hamz_ayn",
    HAMZ_LAM = "hamz_lam", FA_DAMM = "fa_damm", WASL_ISTIFHAM = "wasl_istifham",
    HAMZ_MUFRAD_LISTED = "hamz_mufrad_listed", HAMZATAYN_LISTED = "hamzatayn_listed",
    HAMZATAYN_STOP = "hamzatayn_stop", WAQF_ALIF = "waqf_alif", NAQL_LISTED = "naql_listed",
    HADHF_LISTED = "hadhf_listed",
    IMALA_AT_STOP = "imala_at_stop", BEFORE_BASMALAH = "before_basmalah", KABIR_LISTED = "kabir_listed",
    SAGHIR_LISTED = "saghir_listed", SAGHIR_PAIR = "saghir_pair", MERGED_BEFORE = "merged_before",
    WASL_DAMM = "wasl_damm", SAKIN_STEM = "sakin_stem", ILTIQA_AW = "iltiqa_aw", ILTIQA_QUL = "iltiqa_qul",
    HA_YAA = "ha_yaa", HA_DROPPED = "ha_dropped", YA_ZAIDA = "ya_zaida", YA_ZAIDA_HAFS = "ya_zaida_hafs",
    IMALA_HAMZA = "imala_hamza", HA_TANITH_OPEN = "ha_tanith_open", NEVER_MUMAL = "never_mumal", FAALA = "faala",
    VERB_YAHYA = "verb_yahya", HA_END = "ha_end", STEM_RA = "stem_ra", ALIF_END = "alif_end", SURA_END = "sura_end",
    TARAA = "taraa", ARID = "arid", RA_LISTED = "ra_listed", LAM_STOP = "lam_stop", LIN = "lin",
    RAS_AY_BASRI = "ras_ay:basri", RAS_AY_DIMASHQI = "ras_ay:dimashqi", RAS_AY_HIMSI = "ras_ay:himsi",
    RAS_AY_KUFI = "ras_ay:kufi", RAS_AY_MADANI1 = "ras_ay:madani1", RAS_AY_MADANI2 = "ras_ay:madani2",
    RAS_AY_MAKKI = "ras_ay:makki",
    HA_TANITH = "ha_tanith:imala_ha_tanith", HA_TANITH_ALL = "ha_tanith:imala_ha_tanith_all",
    IM_YA = "imala:imala_ya", IM_YA_AT = "imala:imala_ya:at", IM_YA_RA = "imala:imala_ya_ra",
    IM_YA_RA_AT = "imala:imala_ya_ra:at", IM_RA = "imala:imala_ra", IM_NAS = "imala:imala_nas",
    IM_KAFIRIN = "imala:imala_kafirin", IM_ADRA = "imala:imala_adra", IM_JAA_SHAA = "imala:imala_jaa_shaa",
    IM_ZAD = "imala:imala_zad", IM_FIIL = "imala:imala_fiil", IM_DURI_KISAI = "imala:imala_duri_kisai",
    IM_TAWRAH = "imala:imala_tawrah", IM_LISTED = "imala:imala_listed", IM_LISTED_VOID = "imala:imala_listed:void",
    IM_RAA_YA = "imala:raa_ya", IM_RAA_VERB = "imala:raa_verb", IM_RAA_VERB_PRONOUN = "imala:raa_verb_pronoun",
    IM_FAWATIH_RA = "imala:imala_fawatih_ra", IM_FAWATIH_TA = "imala:imala_fawatih_ta:at",
    IM_FAWATIH_HA_MARYAM = "imala:imala_fawatih_ha_maryam:at", IM_FAWATIH_YA_MARYAM = "imala:imala_fawatih_ya_maryam:at",
    IM_FAWATIH_HA_TAHA = "imala:imala_fawatih_ha_taha:at", IM_FAWATIH_YA_YASIN = "imala:imala_fawatih_ya_yasin:at",
    IM_FAWATIH_HA_MIM = "imala:imala_fawatih_ha_mim:at",
    // what a rule leaves on a letter for the rules after it
    SEAT = "seat", FROM_HAMZAH = "from_hamzah", NAQL_AFTER = "naql_after", SILAH = "silah", MERGED = "merged",
    NAQL_VOWEL = "naql_vowel", NAQL_MADD = "naql_madd", EASED_MADD = "eased_madd", SECOND_CHANGED = "second_changed", IBDAL_KAL = "ibdal_kal",
    SHORT = "short", BEFORE_ISQAT = "before_isqat", ISQAT_MADD = "isqat_madd", YA_ZAIDA_LETTER = "ya_zaida_letter",
    // the vowel an idghām kabīr took from the letter
    KABIR_A = "kabir:a", KABIR_U = "kabir:u", KABIR_I = "kabir:i",
    // the stop rules' own: which hamzahs of the word stopped on they change, and which form comes first
    WAQF_NONE = "waqf:none", WAQF_FINAL = "waqf:final", WAQF_ALL = "waqf:all",
    WAQF_TAKHFIF_FIRST = "waqf_order:takhfif_first", WAQF_TAHQIQ_FIRST = "waqf_order:tahqiq_first",
    WAQF_QIYAS_FIRST = "waqf_order:qiyas_first", WAQF_RASM_FIRST = "waqf_order:rasm_first",
    // a place's only, never on a letter
    IMALA_LISTED = "imala_listed",
    IS_YA = "imala_stop:imala_ya", IS_YA_RA = "imala_stop:imala_ya_ra", IS_LISTED = "imala_stop:imala_listed_stop",
}

/// A set of tags.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Default, PartialOrd, Ord)]
pub struct Tags(pub u128);

impl Tags {
    pub const NONE: Tags = Tags(0);
    /// Those no letter of a base word has: the ones a rule leaves, and the one of a place alone.
    pub const NOT_OF_BASE: Tags = Tags((tag::IMALA_LISTED.0 << 1) - tag::SEAT.0);
    /// The tag of that name.
    pub fn named(s: &str) -> Option<Tags> {
        TAG_NAMES.iter().position(|n| *n == s).map(|i| Tags(1u128 << i))
    }
    /// The tags whose names begin with `s`.
    pub fn prefixed(s: &str) -> Tags {
        TAG_NAMES.iter().enumerate().filter(|(_, n)| n.starts_with(s)).fold(Tags::NONE, |a, (i, _)| a | Tags(1u128 << i))
    }
    #[inline]
    pub fn has(self, t: Tags) -> bool {
        self.0 & t.0 != 0
    }
    #[inline]
    pub fn is_empty(self) -> bool {
        self.0 == 0
    }
    #[inline]
    pub fn without(self, t: Tags) -> Tags {
        Tags(self.0 & !t.0)
    }
    /// The names, sorted.
    pub fn names(self) -> Vec<&'static str> {
        let mut v: Vec<_> = TAG_NAMES.iter().enumerate().filter(|(i, _)| self.0 >> i & 1 == 1).map(|(_, n)| *n).collect();
        v.sort_unstable();
        v
    }
}
impl std::ops::BitOr for Tags {
    type Output = Tags;
    #[inline]
    fn bitor(self, o: Tags) -> Tags {
        Tags(self.0 | o.0)
    }
}
impl std::ops::BitOrAssign for Tags {
    #[inline]
    fn bitor_assign(&mut self, o: Tags) {
        self.0 |= o.0
    }
}
impl fmt::Debug for Tags {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.debug_set().entries(self.names()).finish()
    }
}

/// The written order of a cluster's marks where it is not the writer's: an index permutation, four bits an index.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub struct Order {
    len: u8,
    ix: u64,
}

impl Order {
    pub fn new(ix: &[usize]) -> Order {
        assert!(ix.len() <= 16 && ix.iter().all(|i| *i < 16), "a cluster of more than 16 marks");
        Order { len: ix.len() as u8, ix: ix.iter().enumerate().fold(0, |a, (k, i)| a | (*i as u64) << (4 * k)) }
    }
    pub fn to_vec(self) -> Vec<usize> {
        (0..self.len as usize).map(|k| (self.ix >> (4 * k) & 15) as usize).collect()
    }
}

/// Which letter of a passage a segment is, for the marks (`records`): given before the rules run, 0 where a rule wrote it.
/// It is no part of what the letter is: two segments are equal whatever theirs are.
#[derive(Clone, Copy, Default, Debug)]
pub struct Id(pub u32);
impl Id {
    pub const NONE: Id = Id(0);
    pub fn is_none(self) -> bool {
        self.0 == 0
    }
}
impl PartialEq for Id {
    fn eq(&self, _: &Id) -> bool {
        true
    }
}
impl Eq for Id {}
impl std::hash::Hash for Id {
    fn hash<H: std::hash::Hasher>(&self, _: &mut H) {}
}

/// One written letter. `Default` is the empty segment: a letter is made with struct update syntax.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Default)]
pub struct Seg {
    /// The rasm letter (the seat of a hamzah included); none for ء, a kashida or a small letter.
    pub rasm: Option<char>,
    /// The hamzah this segment is, and where its head goes. A hamzah with tas-hīl is still one.
    pub hamzah: Option<Hamzah>,
    pub small: Option<Small>,
    pub vowel: Option<Vowel>,
    /// With `vowel`.
    pub tanwin: Option<Tanwin>,
    pub silent: Option<Silent>,
    /// Alif al-waṣl.
    pub wasl: bool,
    /// Drawn on a kashida of its own.
    pub tatweel: bool,
    pub shadda: bool,
    /// The written sukūn; a sākin with no sign (a madd letter, idghām, ikhfāʾ) has none.
    pub sukun: bool,
    /// A nūn sākinah turned to mīm.
    pub iqlab: bool,
    pub madd: bool,
    pub imala: bool,
    pub tashil: bool,
    pub ishmam: bool,
    /// A sakt after this letter.
    pub sakt: bool,
    /// A ṣād that may be read as sīn.
    pub sin: bool,
    /// Of [`alt`].
    pub alt: u8,
    pub order: Option<Order>,
    pub tags: Tags,
    pub id: Id,
}

impl Seg {
    /// Drawn inside the cluster before it.
    #[inline]
    pub fn attached(&self) -> bool {
        !self.tatweel && matches!(self.small, Some(Small::Alif | Small::HighYa | Small::HighNun | Small::HighWaw))
    }
    #[inline]
    pub fn has(&self, t: Tags) -> bool {
        self.tags.has(t)
    }
    /// The segment without its tags: what the writer reads.
    pub fn untagged(mut self) -> Seg {
        self.tags = Tags::NONE;
        self
    }
    /// Why no text could have this segment, if none could (the writer's precondition).
    pub fn problem(&self) -> Option<&'static str> {
        let on_seat = matches!(self.hamzah, Some(Hamzah::Above | Hamzah::Below));
        if self.tanwin.is_some() && self.vowel.is_none() {
            return Some("a tanwīn needs a vowel");
        }
        if self.small.is_some() && self.rasm.is_some() {
            return Some("a small letter has no rasm letter");
        }
        if self.small.is_some() && self.hamzah.is_some() && !(self.small == Some(Small::Alif) && self.tashil) {
            return Some("the only small letter that is a hamzah is a small alif with tas-hīl");
        }
        if self.rasm.is_some_and(|c| !is_rasm_letter(c)) {
            return Some("not a rasm letter");
        }
        if on_seat && !(is_seat(self.rasm) || self.tatweel || self.small == Some(Small::Alif)) {
            return Some("a hamzah above or below needs a seat");
        }
        if self.hamzah == Some(Hamzah::Line) && (self.rasm.is_some() || self.tatweel) {
            return Some("a hamzah on the line has no seat");
        }
        if self.small.is_none() && self.rasm.is_none() && self.hamzah.is_none() && !self.tatweel {
            return Some("a letter segment needs a rasm letter, a hamzah or a kashida");
        }
        if self.wasl && self.rasm != Some('ا') {
            return Some("waṣl is an alif's");
        }
        if self.alt & alt::DOT_BELOW != 0
            && !(self.tashil && self.rasm == Some('ا') && self.hamzah == Some(Hamzah::Below) && !self.tatweel)
        {
            return Some("the dot below is a kasr hamzah's tas-hīl on an alif seat");
        }
        if self.iqlab && self.vowel.is_some() {
            return Some("iqlāb of a vowelled letter is a tanwīn's");
        }
        None
    }
    /// A letter of the rasm.
    pub fn letter(c: char) -> Seg {
        Seg { rasm: Some(c), ..Seg::default() }
    }
    pub fn small(s: Small) -> Seg {
        Seg { small: Some(s), ..Seg::default() }
    }
}

/// What stands at the boundary after a word. It belongs to no letter: the writer puts it after the last segment, in the
/// order overline, pause sign, sajdah sign.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Default)]
pub struct Boundary {
    /// The overline of a sajdah word.
    pub line: bool,
    pub pause: Option<Pause>,
    pub sajdah: bool,
    /// The text wrote the pause sign this many code points before the end.
    pub pause_back: Option<u8>,
    pub line_back: Option<u8>,
}

impl Boundary {
    pub fn is_none(&self) -> bool {
        *self == Boundary::default()
    }
}

/// A word: its segments and the boundary after it.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default)]
pub struct Word {
    pub segs: Vec<Seg>,
    pub end: Boundary,
}

impl Word {
    pub fn new(segs: Vec<Seg>) -> Word {
        Word { segs, end: Boundary::default() }
    }
    /// The union of the letters' tags.
    pub fn tags(&self) -> Tags {
        self.segs.iter().fold(Tags::NONE, |a, s| a | s.tags)
    }
}
impl std::ops::Deref for Word {
    type Target = Vec<Seg>;
    #[inline]
    fn deref(&self) -> &Vec<Seg> {
        &self.segs
    }
}
impl std::ops::DerefMut for Word {
    #[inline]
    fn deref_mut(&mut self) -> &mut Vec<Seg> {
        &mut self.segs
    }
}

const _: () = assert!(TAG_NAMES.len() <= 128);

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_letters_as_bits() {
        let wrong = (0..=char::MAX as u32).filter_map(char::from_u32).find(|c| is_rasm_letter(*c) != LETTERS.contains(*c));
        assert_eq!(wrong, None);
    }
}
