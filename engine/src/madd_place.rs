//! Where a madd's sign goes: for a word of a reading and one of its madd rules, the letter the maddah sits on.
//!
//! A rendering aid on top of the page view (docs/decisions.md, "Marks, not bars": the page shows the length a madd is read
//! with by its sign). It reads nothing the engine decides: the rule's category and wajh come from the pack; this module only
//! says which letter of the reading's text carries the sign. Each kind has one stated rule, on the reading's own text (the
//! item's `text`, else `hafs`), split into letters by [`split`].
//!
//! A **madd letter** ([`Rule::madd_letter`]; "after" skips an alif written and not read, U+0652 / U+06DF): an alif with no mark
//! but a maddah after a letter with fatḥah or the imālah sign (U+065C); a wāw with no vowel or sukūn after ḍammah; a yāʾ or alif
//! maqṣūrah with no vowel or sukūn after kasrah; a letter carrying a dagger alif (the sign sits on that letter); a small wāw or
//! yāʾ (the ṣilah's). A hamzah carrying its alif in one letter (آ, أٓ) counts as hamzah and madd letter at once.
//!
//! - **muttaṣil**: the first madd letter of the word immediately followed by a hamzah (ء أ إ ؤ ئ آ, a hamzah on a tatweel, or
//!   one eased, its seat carrying the tas-hīl dot; also a tatweel, a yāʾ or an alif maqṣūrah carrying the hamzah mark itself,
//!   above U+0654 or below U+0655: `after_madd`), not the vocative's or tanbīh's alif (munfaṣil, `vocative`). None where the
//!   reading has no hamzah left in the word.
//! - **the madd before a changed hamzah** (wafi 94-95): before one eased, the muttaṣil's rule (its length has a key of its own,
//!   `muttasil_tashil`); the madd letter left before one dropped at the word's end (`muttasil_isqat`), the munfaṣil's. Its
//!   `as_munfasil` has no length here: the munfaṣil's rule of the word gives it.
//! - **munfaṣil**, at the word's end: the last letter if it is a madd letter; else, if the last letter is an alif with no mark but
//!   one saying it is not read (U+0652 or U+06DF: the alif after the plural's wāw), the letter before it. Inside a word: the
//!   letter `inner_munfasil` names (the vocative yāʾ, the hāʾ of tanbīh) once a maddah is put on it to ask (`vocative`: a qaṣr
//!   reading has none). A word with two munfaṣil rules has the end one first (the detector's order); a word's end counts only
//!   before a word opening with a hamzah. Where the word's own hamzah is dropped and its madd keeps the muttaṣil's length
//!   (`muttasil_isqat`: هَٰٓؤُلَآ إِن 2:31:12, Abū ʿAmr), the end is that rule's.
//! - **ṣilat al-mīm before a hamzah** (`silah_mim_hamza`): the small wāw or yāʾ after the plural mīm, the word's last letter (none
//!   when the reading has sukūn: no madd).
//! - **lāzim, moved by a ḥarakah** (`madd_lazim_haraka`: the opening letters' mīm before the name Allāh or a naql): the word's
//!   last letter (the mīm).
//! - **the ʿayn of the openings, and the līn before a doubled nūn** (`madd_lazim_lin`): the ʿayn with its maddah (with
//!   no sign at all where it is read with qaṣr, which a reading beside the twenty has: rawd 464), else the wāw or
//!   yāʾ after a fatḥah, with sukūn or the maddah, before the shaddah (Ibn Kathīr's 28:27:8 and 41:29:6, written with the maddah).
//! - **badal** ([`Rule::badal`]): the madd letter after a hamzah, kept or changed (by naql, tas-hīl or ibdāl; wafi 75), one per
//!   word, as the engine's own `find_badal` finds its site: the first such alif, else the first such wāw or yāʾ. A letter is
//!   after a hamzah where the letter before is a hamzah (`after_madd`; not the eased hamzah's own seat), a small wāw or yāʾ
//!   carrying a vowel (the hamzah made a letter), or the alif a naql left without its hamzah (`seat`); or, after the article's
//!   lām carrying the naql's fatḥah, the alif itself (ٱلَاخِرَةِ). A letter carrying hamzah and madd at once is its own place: آ، أٓ، a
//!   hamzah carrying a dagger alif or the small yāʾ (ـِٔۧ), the naql's alif or lām carrying a dagger alif (اٰمَنَ، ٱلَٰنَ). Not a
//!   madd letter before a sākin or a doubled letter (the lāzim's), nor one ending its word before a hamzah (the munfaṣil's). The
//!   listed words (`badal_listed`, data/statements/tags.yaml: الآن، آلآن) take the letter after their first hamzah as it stands,
//!   as the engine tags it; آلآن (10:51, 10:91) its second alif, the lām's, the first being no badal but the istifhām's madd
//!   (wafi 77). Held to the engine's own sites by tests/test_madd_place.py.
//! - **ʿāriḍ** (`madd_arid`, at a stop): the letter before the last if it is a madd letter (the detector's condition).
//! - **līn before a hamzah** (`lin_hamz`): the first wāw or yāʾ with sukūn after fatḥah, before a hamzah letter; an alif written
//!   and not read between the fatḥah and the letter is passed over (لِشَاْيۡءٍ 18:23, يَاْيۡـَٔسُ 12:87). No row where the reading has no
//!   hamzah left and the rule says qaṣr (Abū Jaʿfar's كَهَيَّةِ, 3:49:16 and 5:110:31).
//!
//! Two lengths no rule of the word names ([`Rule::text_places`]), read off the maddah the text carries; their rows have no rule
//! (`i` null):
//!
//! - **lāzim** (`madd_lazim`, ishbāʿ for all: wafi 73, 80): a madd letter with a maddah before a sākin or a doubled letter of its
//!   word; the letters of the openings (a maddah on a letter that is no madd letter; the ʿayn has its own rule). So too the
//!   second hamzah made a madd letter, in one word (wafi 84), after the article's hamzah (wafi 87) or across two words (wafi
//!   93-94), and there also before a letter vowelled for a cause that is not its own (آلآن with ishbāʿ, 24:33:33, 33:32:7,
//!   33:50:34, 15:61:3, 54:41:3). And a maddah that ends its word before a letter that is no hamzah: the next word begins with a
//!   doubled or a sākin letter, al-Bazzī's tāʾ (وَلَآ تَّيَمَّمُواْ, wafi 226), Abū Jaʿfar's at 37:25 (idah 348) and his ʿayn at 9:36
//!   (budur 135).
//! - **munfaṣil**, the rāwī's own length of it that has a maddah ([`munfasil_of`]): the ṣilah of the plural mīm (budur 20), whose
//!   value `silah` names no length, and a ṣilah or a yāʾ ending its word before a hamzah where the reading carries no munfaṣil
//!   rule (27:28:4, 17:62:8). Where he may read it with qaṣr too (Qālūn), the text then has no maddah there, and no row is made.
//!
//! A word stopped on ([`Rule::stop_places`]) has the rows of the rules its form keeps, and for the other maddahs of its text:
//! the length the form's name says, the lāzim's, and, at the end of a word that is a munfaṣil only when it is joined, qaṣr.
//!
//! [`unread_maddahs`] names a maddah of a text that none of these reads: the check that a sign never stands for a length nobody
//! gave.
//!
//! Two rules of a letter's sound ([`Sign::Square`]), which are no madd, take a sign under their letter (the reader's squares):
//!
//! - **rāʾ** (`tarqiq_ra`): the word's last rāʾ with a fatḥah or a ḍammah, tanwīn or not; the word's only rāʾ where none has
//!   (firq 26:63, a stop). A rāʾ with a kasrah is read thin by all (wafi 164) and has no rule.
//! - **lām** (`taghliz_lam`): the first lām with a fatḥah, tanwīn or not, after a ṣād, a ṭāʾ or a ẓāʾ, an alif between them passed
//!   over. The lām of the Name has no square, heavy or light, as nowhere on the page: al-Sūsī's three (2:55:9, 9:94:18, 9:105:4)
//!   have no row. Both are held to the engine's own letters by tests/test_madd_place.py.
use crate::data::{Res, yaml};
use crate::keys::Sign;
use crate::page;
use crate::slot::Slot;
use crate::stops::{Delta, Drawn, Form, Near, PageStops};
use crate::text::{self, Cl, DAGGER, DAMMA, FATHA, HAMZA_ABOVE, HAMZA_BELOW, IMALA, KASRA, MADDAH, SHADDA, SMALL_WAW, SMALL_YA, SUKUN,
    TASHIL, TATWEEL, WASL, ZERO, is_pause, is_vowel};
use foldhash::HashMap;
use indexmap::{IndexMap, IndexSet};
use serde::de::IgnoredAny;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use crate::vocab::Key;
use std::borrow::Cow;
use std::collections::BTreeSet;
use std::path::Path;

/// The lengths in alifs (docs/decisions.md, "Madd lengths are three", 2026-11-25; "Ishbāʿ is ṭūl", ruled 2026-12-04). No other
/// name is mapped (the ṣilah's own `silah`): those places are left as the text has them.
pub const ALIFS: [(&str, u8); 4] = [("qasr", 1), ("tawassut", 2), ("tul", 3), ("ishba", 3)];
/// The lengths a reading beside the twenty may have between those: each has the sign of the tawassuṭ, for no print of such a
/// reading is read yet. Its own files list them and the twenty's do not.
pub const BETWEEN: [(&str, u8); 2] = [("fuwayq_qasr", 2), ("fuwayq_tawassut", 2)];
/// Every kind placed, in the order of a word's rows. (`madd_lazim` is no rule's: [`Rule::text_places`] alone names it. One that
/// came would have no letter, which the check finds.)
const KINDS: [Key; 15] = [
    Key::Badal,
    Key::Munfasil,
    Key::Muttasil,
    Key::MuttasilIsqat,
    Key::MaddArid,
    Key::LinHamz,
    Key::MaddLazimHaraka,
    Key::MaddLazimLin,
    Key::MaddLazim,
    Key::KabirMadd,
    Key::KabirMaddKasr,
    Key::KabirMaddDamm,
    Key::SilahMimHamza,
    Key::TarqiqRa,
    Key::TaghlizLam,
];
/// (they are the keys that say they have a sign, and no other)
const _: () = {
    let mut i = 0;
    while i < Key::ALL.len() {
        let (mut listed, mut k) = (false, 0);
        while k < KINDS.len() {
            listed |= KINDS[k] as u8 == Key::ALL[i] as u8;
            k += 1;
        }
        assert!(listed == Key::ALL[i].sign().is_some(), "KINDS is not the keys with a sign");
        i += 1;
    }
};
/// The kinds with this sign.
pub fn signed(sign: Sign) -> impl Iterator<Item = &'static str> {
    KINDS.into_iter().filter(move |k| k.sign() == Some(sign)).map(Key::name)
}
/// Whether the sign of a category's rules shows a length.
fn graded(cat: &str) -> bool {
    signed(Sign::Length).any(|k| k == cat)
}
const LAZIM: &str = Key::MaddLazim.name();
const MUNFASIL: &str = Key::Munfasil.name();

/// Small high rounded zero: a letter written, not read.
const SILENT: char = '\u{6df}';
/// The small high yāʾ: the madd letter written over a tatweel or a hamzah's seat.
const HIGH_YA: char = '\u{6e7}';
const ALIF: char = '\u{627}';
const ALIF_MADDAH: char = '\u{622}';
const ALIF_HAMZAH: char = '\u{623}';
const LAM: char = '\u{644}';
const YA: [char; 2] = ['\u{64a}', '\u{649}'];
const SUKUNS: [char; 2] = [SUKUN, ZERO];
/// Fatḥah and fatḥatān.
const FATHAS: [char; 4] = [FATHA, '\u{64b}', '\u{657}', '\u{8f0}'];
/// Ḍammah and ḍammatān.
const DAMMAS: [char; 4] = [DAMMA, '\u{64c}', '\u{65e}', '\u{8f1}'];

/// The [start, end) code points of a letter in its text.
pub type Range = (usize, usize);
/// The letters a rule may take, or why it has none.
type Found = Result<Vec<usize>, &'static str>;

/// The letters of a text with no pause signs, each with its place in the text; a letter that is a pause sign alone is left out.
pub fn split(w: &str) -> Vec<(Cl, Range)> {
    let (mut out, mut at) = (vec![], 0);
    for c in text::clusters(w) {
        let n = c.chars().len();
        let mut kept = c.chars().iter().copied().filter(|c| !is_pause(*c));
        if let Some(b) = kept.next() {
            out.push((kept.fold(Cl::new(b), Cl::with), (at, at + n)));
        }
        at += n;
    }
    out
}
pub fn letters(w: &str) -> Vec<Cl> {
    split(w).into_iter().map(|x| x.0).collect()
}
pub fn ranges(w: &str) -> Vec<Range> {
    split(w).into_iter().map(|x| x.1).collect()
}

/// A hamzah letter: on the line, on a seat or a tatweel, or eased (the tas-hīl dot U+06EC on its seat).
pub fn hamzah(c: &Cl) -> bool {
    c.is("ءأإؤئآ") || (c.b() == TATWEEL && c.has(HAMZA_ABOVE)) || c.has(TASHIL)
}
/// A hamzah letter that carries its alif: آ, أٓ.
pub fn carries_alif(c: &Cl) -> bool {
    c.b() == ALIF_MADDAH || (c.b() == ALIF_HAMZAH && c.has(MADDAH))
}
fn maddah(c: &Cl) -> bool {
    c.has(MADDAH) || c.b() == ALIF_MADDAH
}
/// An alif written, not read.
fn unread(c: &Cl) -> bool {
    c.b() == ALIF && c.any(&[ZERO, SILENT])
}
/// An alif a naql left without its hamzah: a bare alif (no hamzah, maddah, dagger or other mark but a vowel).
fn seat(c: &Cl) -> bool {
    c.b() == ALIF && c.marks().iter().all(|m| is_vowel(*m))
}
/// The first letter from `k` on that is not an alif written and not read.
fn past_unread(cls: &[Cl], k: usize) -> usize {
    (k..cls.len()).find(|q| !unread(&cls[*q])).unwrap_or(cls.len())
}
/// The letter before `k`, over the alifs written and not read (the word's first letter as it stands).
fn before(cls: &[Cl], k: usize) -> Option<&Cl> {
    let mut j = k.checked_sub(1)?;
    while j > 0 && unread(&cls[j]) {
        j -= 1;
    }
    Some(&cls[j])
}

/// The index of a yāʾ of the vocative or a hāʾ of tanbīh at a word's start (after a wāw, a fāʾ or the interrogative hamzah),
/// its dagger alif with a maddah, before a hamzah (يَٰٓأَيُّهَا، يَٰٓـَٔادَمُ، هَٰٓؤُلَآءِ، هَٰٓأَنتُمۡ). `given`: a letter taken to have the maddah.
fn inner_munfasil(cls: &[Cl], given: usize) -> Option<usize> {
    let k = usize::from(cls.len() > 2 && cls[0].is("وفأ") && cls[0].chars().len() == 2);
    let (c, n) = (cls.get(k)?, cls.get(k + 1)?);
    // (the hamzah eased in a farsh text: هَٰٓا۬نتُمۡ, Qālūn and Abū ʿAmr; wafi 94 / 236: a madd before a changed hamzah)
    let before = n.is("ءأإؤئ") || (n.b() == TATWEEL && n.has(HAMZA_ABOVE)) || (n.b() == ALIF && n.has(TASHIL));
    (c.is("يه") && c.has(FATHA) && c.has(DAGGER) && (c.has(MADDAH) || given == k) && before).then_some(k)
}
/// Letter k is the vocative yāʾ's or tanbīh's alif (munfaṣil, not muttaṣil): [`inner_munfasil`] names it once the letter carries
/// a maddah (it may have none in a qaṣr reading).
fn vocative(cls: &[Cl], k: usize) -> bool {
    inner_munfasil(cls, k) == Some(k)
}

pub fn madd_letter(cls: &[Cl], k: usize) -> bool {
    let c = &cls[k];
    let after = |ms: &[char]| before(cls, k).is_some_and(|p| ms.iter().any(|m| p.has(*m)));
    if matches!(c.b(), SMALL_WAW | SMALL_YA) || c.has(DAGGER) {
        return true;
    }
    if c.any(&[SILENT, SUKUN, ZERO]) || c.vowel() {
        return false;
    }
    match c.b() {
        ALIF => c.marks().iter().all(|m| *m == MADDAH) && after(&[FATHA, IMALA]),
        'و' => after(&[DAMMA]),
        b if YA.contains(&b) => after(&[KASRA]),
        _ => false,
    }
}

fn end_munfasil(cls: &[Cl]) -> Option<usize> {
    let n = cls.len().checked_sub(1)?;
    if madd_letter(cls, n) {
        return Some(n);
    }
    let silent = cls[n].b() == ALIF && cls[n].marks().iter().all(|m| [ZERO, SILENT].contains(m));
    (n > 0 && silent && madd_letter(cls, n - 1)).then(|| n - 1)
}

/// The word is the Name, alone or after a letter or two of its own word (وَٱللَّهُ، بِٱللَّهِ، لِلَّهِ، فَلِلَّهِ).
pub fn the_name(w: &str) -> bool {
    let bare: String = letters(w).iter().map(Cl::b).collect();
    ["ٱلله", "الله", "لله"].contains(&bare.trim_start_matches(['و', 'ف', 'ب', 'ت', 'أ']))
}

/// The word opens with one of these, or nothing says how it opens.
fn opens(nxt: Option<&str>, with: &str) -> bool {
    nxt.and_then(|n| n.chars().next()).is_none_or(|c| with.contains(c))
}

/// The word a rule is of, beside its text.
#[derive(Clone, Copy, Default)]
pub struct Of<'a> {
    /// The text of the word after it.
    pub nxt: Option<&'a str>,
    /// One of the badal's listed words.
    pub listed: bool,
    /// The madd at its end has a length of its own (`muttasil_isqat`), which is not the munfaṣil's.
    pub isqat: bool,
}

/// The rule of the places. Its parts are all there; a test takes one out to show that what holds the places finds the fault.
#[derive(Clone, Copy, Deserialize)]
#[serde(default)]
pub struct Rule {
    /// A hamzah written as a mark on a yāʾ or a tatweel counts as one after a madd letter.
    pub marked_hamzah: bool,
    /// The badal's letter may be an alif maqṣūrah carrying a dagger alif.
    pub dagger_ya: bool,
    /// The maddahs no rule of the word names are given their length.
    pub text_places: bool,
}
impl Default for Rule {
    fn default() -> Rule {
        RULE
    }
}
pub const RULE: Rule = Rule { marked_hamzah: true, dagger_ya: true, text_places: true };

impl Rule {
    /// A hamzah letter as the muttaṣil sees it after its madd letter: [`hamzah`]'s, or a tatweel, a yāʾ or an alif maqṣūrah
    /// carrying the hamzah mark itself, above or below: the print's hamzah on the yāʾ seat (Warsh's 10:15:24 and six more places,
    /// and every rāwī's 6 or 7 of them). The naql test keeps [`hamzah`].
    fn after_madd(&self, c: &Cl) -> bool {
        hamzah(c) || (self.marked_hamzah && (c.b() == TATWEEL || YA.contains(&c.b())) && (c.has(HAMZA_ABOVE) || c.has(HAMZA_BELOW)))
    }

    /// A letter that is a madd letter where it follows a hamzah: an alif, wāw, yāʾ or alif maqṣūrah with no mark but a maddah or
    /// the imālah sign; an alif maqṣūrah carrying a dagger alif (رَأَىٰ 53:18); a small wāw or yāʾ with no vowel or sukūn; a tatweel
    /// carrying the small yāʾ (U+06E7).
    fn after_hamzah(&self, c: &Cl) -> bool {
        if matches!(c.b(), SMALL_WAW | SMALL_YA) || (c.b() == TATWEEL && c.any(&[HIGH_YA])) {
            return !c.vowel() && !c.any(&SUKUNS);
        }
        let dagger = self.dagger_ya && c.b() == '\u{649}';
        c.is("اويى") && c.marks().iter().all(|m| [MADDAH, IMALA].contains(m) || (dagger && *m == DAGGER))
    }

    fn badal(&self, cls: &[Cl], nxt: Option<&str>, listed: bool) -> Found {
        if let Some(h) = cls.iter().position(hamzah).filter(|_| listed) {
            let second = (h + 2..cls.len()).find(|k| cls[*k].has(DAGGER));
            return match second {
                Some(k) if h == 0 && cls[1].b() == ALIF => Ok(vec![k]), // (آلآن: the first alif is the istifhām's)
                _ if carries_alif(&cls[h]) || cls[h].has(DAGGER) => Ok(vec![h]),
                _ if h + 1 < cls.len() => Ok(vec![h + 1]),
                _ => Err("no letter after the hamzah"),
            };
        }
        let (mut alif, mut other) = (None, None);
        for (k, c) in cls.iter().enumerate() {
            let p = k.checked_sub(1).map(|p| &cls[p]);
            let naql = c.has(DAGGER) && [ALIF, WASL, LAM].contains(&c.b()) && !hamzah(c) && !c.has(SHADDA) && p.is_none_or(|p| p.b() == WASL || unread(p));
            let own = carries_alif(c) || (hamzah(c) && c.has(DAGGER)) || (self.after_madd(c) && c.has(HIGH_YA)) || naql;
            let article = |p: &Cl| {
                c.b() == ALIF && p.b() == LAM && p.has(FATHA) && k >= 2 && ([WASL, LAM].contains(&cls[k - 2].b()) || unread(&cls[k - 2]))
                    && !p.any(&[SUKUN, ZERO, SHADDA])
            };
            let after = p.is_some_and(|p| {
                self.after_hamzah(c)
                    && ((self.after_madd(p) && !c.has(TASHIL))
                        || (matches!(p.b(), SMALL_WAW | SMALL_YA) && p.vowel())
                        || seat(p)
                        || article(p))
            });
            if !own && !after {
                continue;
            }
            if !own {
                let next = cls.get(past_unread(cls, k + 1));
                if next.is_some_and(|n| (n.has(SHADDA) || n.any(&SUKUNS)) && !hamzah(n)) {
                    continue; // before a sākin or a doubled letter: the lāzim's
                }
                if next.is_none() && nxt.is_some_and(|n| !n.is_empty()) && opens(nxt, "أإءآ") {
                    continue; // ending its word before a hamzah: the munfaṣil's
                }
            }
            let to = if [ALIF, ALIF_HAMZAH, ALIF_MADDAH].contains(&c.b()) || c.has(DAGGER) { &mut alif } else { &mut other };
            to.get_or_insert(k);
        }
        alif.or(other).map(|k| vec![k]).ok_or("no madd letter after a hamzah")
    }

    /// The letters the sign of a rule may sit on, in the detector's order.
    pub fn candidates(&self, cls: &[Cl], cat: &str, of: Of) -> Found {
        let n = cls.len();
        let some = |ks: Vec<usize>, why| if ks.is_empty() { Err(why) } else { Ok(ks) };
        let one = |k: Option<usize>, why| k.map(|k| vec![k]).ok_or(why);
        match cat {
            "muttasil_isqat" => one(end_munfasil(cls), "no madd letter at the end"),
            "muttasil" => {
                if !cls.iter().any(|c| self.after_madd(c)) {
                    return Err("no hamzah left in the reading");
                }
                let is = |k: &usize| self.after_madd(&cls[k + 1]) && madd_letter(cls, *k) && !vocative(cls, *k);
                one((0..n - 1).find(is), "no madd letter before a hamzah")
            }
            MUNFASIL => {
                let end = end_munfasil(cls).filter(|_| !of.isqat && opens(of.nxt, "أإءآ"));
                let inner = (0..n.min(2)).filter(|k| vocative(cls, *k));
                some(end.into_iter().chain(inner).collect(), "no madd letter at the end, none inside (a yāʾ al-iḍāfah read with fatḥ has none)")
            }
            "silah_mim_hamza" => {
                one(n.checked_sub(1).filter(|k| matches!(cls[*k].b(), SMALL_WAW | SMALL_YA)), "no ṣilah letter (sukūn read)")
            }
            "madd_lazim_haraka" => one(n.checked_sub(1), "empty"),
            "madd_lazim_lin" => {
                let ayn = (0..n).filter(|k| cls[*k].b() == 'ع' && (cls[*k].has(MADDAH) || cls[*k].bare('ع'))).collect::<Vec<_>>();
                if !ayn.is_empty() {
                    return Ok(ayn);
                }
                let lin = |k: &usize| {
                    cls[*k].is("وي") && cls[*k].any(&[SUKUN, ZERO, MADDAH]) && cls[k - 1].has(FATHA) && cls[k + 1].has(SHADDA)
                };
                some((1..n.saturating_sub(1)).filter(lin).collect(), "no ʿayn with a maddah, no līn before a shaddah")
            }
            "badal" => self.badal(cls, of.nxt, of.listed),
            "madd_arid" => one((n >= 3 && madd_letter(cls, n - 2)).then(|| n - 2), "no madd letter before the last"),
            "lin_hamz" => {
                let lin = |k: &usize| {
                    cls[*k].is("وي") && cls[*k].any(&SUKUNS) && before(cls, *k).is_some_and(|p| p.has(FATHA)) && hamzah(&cls[k + 1])
                };
                one((1..n.saturating_sub(1)).find(lin), "no līn letter before a hamzah")
            }
            // (the merged letter is the word's last, and has no vowel)
            "kabir_madd" | "kabir_madd_kasr" | "kabir_madd_damm" => {
                let read = |k: &usize| !unread(&cls[*k]) && !cls[*k].has(SILENT);
                let lin = |k: usize| cls[k].is("وي") && cls[k].any(&SUKUNS) && before(cls, k).is_some_and(|p| p.has(FATHA));
                let small = |k: usize| cls[k].b() == TATWEEL && cls[k].has(HIGH_YA);
                let k = n.checked_sub(1).filter(|k| !cls[*k].vowel()).and_then(|m| (0..m).rfind(read));
                one(k.filter(|k| madd_letter(cls, *k) || lin(*k) || small(*k)), "no madd or līn letter before the merged one")
            }
            "tarqiq_ra" => {
                let ras: Vec<usize> = (0..n).filter(|k| cls[*k].b() == 'ر').collect();
                let vowelled = ras.iter().rfind(|k| cls[**k].any(&FATHAS) || cls[**k].any(&DAMMAS));
                one(vowelled.or(ras.first().filter(|_| ras.len() == 1)).copied(), "no rāʾ with a fatḥah or a ḍammah")
            }
            "taghliz_lam" => {
                let heavy = |k: &usize| {
                    let p = if *k > 1 && cls[k - 1].bare(ALIF) { k - 2 } else { k - 1 };
                    cls[*k].b() == LAM && cls[*k].any(&FATHAS) && cls[p].is("صطظ")
                };
                one((1..n).find(heavy), "no lām with a fatḥah after a ṣād, a ṭāʾ or a ẓāʾ")
            }
            _ => Err("no such rule"),
        }
    }

    /// The letter the `nth` of the word's `many` rules of `cat` puts its sign on, or why it has none.
    pub fn place(&self, w: &str, cat: &str, of: Of, nth: usize, many: usize) -> Result<Range, String> {
        let (cls, at): (Vec<Cl>, Vec<Range>) = split(w).into_iter().unzip();
        self.placed(&cls, &at, cat, of, nth, many)
    }
    fn placed(&self, cls: &[Cl], at: &[Range], cat: &str, of: Of, nth: usize, many: usize) -> Result<Range, String> {
        let ks = self.candidates(cls, cat, of)?;
        if ks.len() != many {
            return Err(format!("{} candidates for {many} rule(s)", ks.len()));
        }
        ks.get(nth).map(|k| at[*k]).ok_or_else(|| format!("no rule {nth} of {many}"))
    }

    /// The letters whose maddah no rule of the word reads, by the length they take (module docs): the lāzim's and the munfaṣil's.
    /// `taken`: the letters the word's rules have.
    pub fn text_places(&self, cls: &[Cl], nxt: Option<&str>, taken: &[usize]) -> [Vec<usize>; 2] {
        let [mut lazim, mut munfasil] = [vec![], vec![]];
        if !self.text_places {
            return [lazim, munfasil];
        }
        for (k, c) in cls.iter().enumerate().filter(|(k, c)| maddah(c) && !taken.contains(k)) {
            if !(c.is("اآويى") || matches!(c.b(), SMALL_WAW | SMALL_YA) || c.has(DAGGER)) {
                lazim.push(k); // an opening's letter
                continue;
            }
            match cls.get(past_unread(cls, k + 1)) {
                // (an alif: a hamzah eased or moved)
                None if opens(nxt, "أإءآا") => munfasil.push(k),
                None => {
                    let sakin = |c: &Cl| c.has(SHADDA) || SUKUNS.iter().any(|s| c.has(*s));
                    if nxt.and_then(|n| text::clusters(n).first().copied()).is_some_and(|n| sakin(&n)) {
                        lazim.push(k);
                    }
                }
                Some(after) if self.after_madd(after) => {} // the muttaṣil's: its rule places it
                Some(after) => {
                    let still = !after.vowel() && !after.any(&[DAGGER]);
                    if after.has(SHADDA) || still || k == 0 || (k == 1 && hamzah(&cls[0])) {
                        lazim.push(k);
                    }
                }
            }
        }
        [lazim, munfasil]
    }
}

/// The length of a kind's wajh in alifs; none for a reading name the decision gives no length for (left as the text has it). A
/// wajh of two parts (`qasr+idgham_ishmam`) has the length of the one that is a length.
pub fn alifs(cat: &str, wajh: Option<&str>) -> Option<u8> {
    wajh.filter(|_| graded(cat)).and_then(length)
}
/// The length a reading name says, whatever it is of.
pub fn length(wajh: &str) -> Option<u8> {
    wajh.split('+').find_map(|w| ALIFS.iter().chain(&BETWEEN).find(|a| a.0 == w)).map(|a| a.1)
}
/// (word, rule, wajh) of every rule of a page, by any choice, that says a length and is of a kind with no sign: the reader would
/// choose a length and see nothing of it.
pub fn signless<'a>(p: &'a Page) -> BTreeSet<(&'a str, &'a str, &'a str)> {
    let all = p.words.iter().chain(&p.others).flat_map(|w| w.rules.iter().filter(|r| !r.off_page).map(move |r| (&*w.slot, &*r.cat, &*r.wajh)));
    all.filter(|(_, cat, wajh)| length(wajh).is_some() && !KINDS.iter().any(|k| k.name() == *cat)).collect()
}

// --- over the pages of a pack ----------------------------------------------------------------------------------------

/// A pack's page, what is read of it here (docs/packs.md).
#[derive(Deserialize)]
#[serde(try_from = "Written")]
pub struct Page<'a> {
    /// The default view.
    pub view: Value,
    /// Its words.
    words: Vec<Item<'a>>,
    /// The words under other choices.
    others: Vec<Item<'a>>,
    keys: Vec<PageKey<'a>>,
    /// The text of the word after the page's last, where the page ends inside an āyah.
    after: Option<Cow<'a, str>>,
}
#[derive(Default, Deserialize)]
#[serde(default)]
struct Written {
    view: Value,
    var: IndexMap<String, (IgnoredAny, IndexMap<String, Item<'static>>)>,
    keys: Vec<PageKey<'static>>,
    after: Option<String>,
}
impl TryFrom<Written> for Page<'_> {
    type Error = serde_json::Error;
    fn try_from(p: Written) -> Result<Self, serde_json::Error> {
        let lines = p.view["lines"].as_array().into_iter().flatten();
        let items = lines.filter_map(|l| l["items"].as_array()).flatten().filter(|i| i["t"] == "word");
        let words = items.map(Item::deserialize).collect::<Result<_, _>>()?;
        let others = p.var.into_values().flat_map(|v| v.1.into_values()).filter(|i| i.t == "word").collect();
        Ok(Page { view: p.view, words, others, keys: p.keys, after: p.after.map(Cow::from) })
    }
}
#[derive(Deserialize)]
struct PageKey<'a>(Cow<'a, str>, Cow<'a, [String]>, #[serde(default)] IgnoredAny);
/// What is read here of an item: a file or a question may have no more of it than this.
#[derive(Clone, Deserialize)]
pub struct Item<'a> {
    t: Cow<'a, str>,
    #[serde(default)]
    pub slot: String,
    #[serde(default)]
    text: Option<Cow<'a, str>>,
    #[serde(default)]
    hafs: Option<Cow<'a, str>>,
    #[serde(default)]
    rules: Vec<Own<'a>>,
}
#[derive(Clone, PartialEq, Deserialize)]
struct Own<'a> {
    cat: Cow<'a, str>,
    wajh: Cow<'a, str>,
    #[serde(default)]
    off_page: bool,
}
impl<'a> Item<'a> {
    /// A word with this text and these rules, each a category and its reading.
    pub fn drawn(slot: String, text: &'a str, rules: impl Iterator<Item = (&'a str, &'a str)>) -> Item<'a> {
        let own = |(cat, wajh): (&'a str, &'a str)| Own { cat: cat.into(), wajh: wajh.into(), off_page: false };
        Item { t: "word".into(), slot, text: Some(text.into()), hafs: None, rules: rules.map(own).collect() }
    }
    /// It as a stop draws it.
    fn on(&self, d: &Delta) -> Item<'a> {
        let (text, rules) = d.read();
        let own = |r: &page::Own| Own { cat: r.cat.to_string().into(), wajh: r.wajh.to_string().into(), off_page: r.off_page };
        Item {
            text: text.map_or_else(|| self.text.clone(), |t| t.map(|t| t.to_owned().into())),
            rules: rules.map_or_else(|| self.rules.clone(), |r| r.iter().map(own).collect()),
            ..self.clone()
        }
    }
    /// The reading of its first rule of these kinds, the first that has one.
    fn wajh_of(&self, kinds: &[&str]) -> Option<&str> {
        kinds.iter().find_map(|k| self.rules.iter().find(|r| r.cat == *k && !r.off_page)).map(|r| &*r.wajh)
    }
}

/// What is known of a word stopped on beside the item its form draws.
#[derive(Clone, Copy, Default)]
pub struct Stopped<'a> {
    /// The form's name.
    pub form: Option<&'a str>,
    /// Joined, the word ends in a munfaṣil, whose hamzah the stop does not reach: its maddah is the joined writing alone.
    pub parted: bool,
    /// The length of the word's madd before its own hamzah as it is read joined, or else of the rāwī's muttaṣil: that of an
    /// eased one with madd (wafi 114).
    pub length: Option<&'a str>,
}
/// The text of a word after one that is stopped on: no hamzah and no sākin, so that nothing rests on it.
const NOTHING_AFTER: &str = "\u{628}\u{64e}";

/// The lengths a stop form's name gives the madd letters it writes with a maddah, in the order of the word: with an ibdāl the
/// madd is the full one of two alifs, or the tawassuṭ (wafi 114-115); before an eased hamzah it is the joined one (wafi 114;
/// budur 44-45: Ḥamzah three alifs, Hishām two). A name with qaṣr writes no maddah.
fn named<'a>(of: &Stopped<'a>) -> Vec<Option<&'a str>> {
    let part = |p: &'a str| match p {
        _ if p.ends_with("_tawassut") => Some(Some("tawassut")),
        _ if p.ends_with("_madd") => Some(if p.starts_with("tashil") { of.length } else { Some("ishba") }),
        _ => None,
    };
    of.form.iter().flat_map(|f| f.split('+')).filter_map(part).collect()
}

/// A madd of a word: its rule's index among the word's own (none: a length no rule names), its kind and reading, and its
/// sign's letter.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Row {
    pub i: Option<usize>,
    pub cat: String,
    #[serde(default)]
    pub wajh: Option<String>,
    pub cp: Option<Range>,
}
/// The places of a page as the reader's side data holds them: by word, then by the word's text.
pub type Places = IndexMap<String, IndexMap<String, Vec<Row>>>;

/// The badal's listed words (data/statements/tags.yaml `badal_listed`, the list the engine tags them from).
pub fn badal_listed(root: &Path) -> Res<BTreeSet<String>> {
    #[derive(Deserialize)]
    struct Tags {
        badal_listed: BTreeSet<String>,
    }
    Ok(yaml::<Tags>(&root.join("data/statements/tags.yaml"))?.badal_listed)
}

/// The length of the munfaṣil a rāwī has on these pages where it is written with a maddah: the one he has besides qaṣr, for
/// which the texts have none; of several with one sign, the first. None where he has qaṣr alone, or two with a sign each (no
/// text could tell which).
pub fn munfasil_of<'a>(pages: impl Iterator<Item = &'a Page<'a>>) -> Option<&'a str> {
    let keys = pages.flat_map(|p| &p.keys).filter(|k| k.0 == MUNFASIL);
    let got: IndexSet<&str> = keys.flat_map(|k| &*k.1).map(|w| w.as_str()).filter(|w| *w != "qasr").collect();
    let signs: BTreeSet<_> = got.iter().map(|w| alifs(MUNFASIL, Some(w))).collect();
    got.first().copied().filter(|_| signs.len() == 1)
}

/// Every word item of a page (the default view's words, then each variant of `var`) with the text of the word after it: the
/// next on the page, and for the page's last word the pack's `after`.
pub fn page_items<'a>(p: &'a Page) -> Vec<(&'a Item<'a>, Option<&'a str>)> {
    let ws = &p.words;
    let mut nxt: HashMap<&str, Option<&str>> = HashMap::default();
    for (k, w) in ws.iter().enumerate() {
        let next = match ws.get(k + 1) {
            Some(n) => n.text.as_deref().filter(|t| !t.is_empty()).or(n.hafs.as_deref()),
            None => p.after.as_deref(),
        };
        nxt.insert(&w.slot, next);
    }
    let all = ws.iter().chain(&p.others);
    all.map(|w| (w, nxt.get(w.slot.as_str()).copied().flatten())).collect()
}

impl Rule {
    /// Every madd rule of a word. A rule of a word off the page that the item carries (`off_page`, `packed` in pack.rs) is not
    /// the word's: it has no letter here, and the reader does not count it (web/src/madd.ts).
    pub fn word_places(&self, it: &Item, nxt: Option<&str>, listed: &BTreeSet<String>) -> Vec<Row> {
        self.rule_places(it, nxt, listed.contains(&it.slot))
    }
    /// The same; `listed`: it is one of the badal's listed words.
    fn rule_places(&self, it: &Item, nxt: Option<&str>, listed: bool) -> Vec<Row> {
        let Some(w) = it.text.as_deref().or(it.hafs.as_deref()).filter(|w| !w.is_empty()) else { return vec![] };
        let rules: Vec<&Own> = it.rules.iter().filter(|r| !r.off_page).collect();
        if rules.is_empty() {
            return vec![];
        }
        let isqat = rules.iter().any(|r| r.cat == "muttasil_isqat" && r.wajh != "as_munfasil");
        let of = Of { nxt, listed, isqat };
        let (cls, at): (Vec<Cl>, Vec<Range>) = split(w).into_iter().unzip();
        let mut out = vec![];
        for cat in KINDS.map(Key::name) {
            let own: Vec<(usize, &str)> = rules.iter().enumerate().filter(|(_, r)| r.cat == cat).map(|(i, r)| (i, &*r.wajh)).collect();
            if own.is_empty() || (cat == "taghliz_lam" && the_name(w)) {
                continue;
            }
            for (n, (i, wajh)) in own.iter().enumerate() {
                if cat == "lin_hamz" && *wajh == "qasr" && !cls.iter().any(|c| self.after_madd(c)) {
                    continue;
                }
                // (Ḥamzah's merged tāʾ has one length, whose maddah the text has: its row is the lāzim's, as `unnamed` gives it)
                if *wajh == "idgham_ishba" {
                    continue;
                }
                let cp = self.placed(&cls, &at, cat, of, n, own.len()).ok();
                out.push(Row { i: Some(*i), cat: cat.into(), wajh: Some((*wajh).into()), cp });
            }
        }
        out
    }

    /// The rows of a word's lengths that no rule names ([`Rule::text_places`]), put to `rows`, the word's own. Its letters.
    fn unnamed(&self, w: &str, nxt: Option<&str>, munfasil: Option<&str>, rows: &mut Vec<Row>) -> Vec<Cl> {
        let (cls, at): (Vec<Cl>, Vec<Range>) = split(w).into_iter().unzip();
        let graded = rows.iter().filter(|r| graded(&r.cat)).filter_map(|r| r.cp);
        let taken: Vec<usize> = graded.filter_map(|cp| at.iter().position(|a| *a == cp)).collect();
        let [lazim, own] = self.text_places(&cls, nxt, &taken);
        for (cat, wajh, ks) in [(LAZIM, Some("ishba"), lazim), (MUNFASIL, munfasil, own)] {
            let Some(wajh) = wajh else { continue };
            for k in ks {
                let r = Row { i: None, cat: cat.into(), wajh: Some(wajh.into()), cp: Some(at[k]) };
                if !rows.contains(&r) {
                    rows.push(r);
                }
            }
        }
        cls
    }

    /// The rows of a word stopped on: its rules', and for a maddah no rule names the length the form's name gives it, or the
    /// lāzim's; the maddah of a munfaṣil the stop does not reach is read short. A maddah left over has no length
    /// ([`unread_maddahs`]).
    pub fn stop_places(&self, it: &Item, of: &Stopped, listed: bool) -> Vec<Row> {
        let Some(w) = it.text.as_deref() else { return vec![] };
        let mut rows = self.rule_places(it, Some(NOTHING_AFTER), listed);
        let row = |cat: &str, wajh: &str, cp: Range| Row { i: None, cat: cat.into(), wajh: Some(wajh.into()), cp: Some(cp) };
        let silent = |c: &Cl| unread(c) || (c.b() == ALIF && c.has(SUKUN));
        if let Some(k) = letters(w).iter().rposition(|c| !silent(c)).filter(|_| of.parted) {
            let end = ranges(w)[k];
            if unread_maddahs(w, &rows).contains(&end) {
                rows.push(row(MUNFASIL, "qasr", end));
            }
        }
        let names = named(of);
        let of_form = |rows: &mut Vec<Row>| {
            let left = unread_maddahs(w, rows);
            if left.len() == names.len() {
                rows.extend(left.into_iter().zip(&names).filter_map(|(cp, n)| n.map(|n| row("muttasil", n, cp))));
            }
        };
        of_form(&mut rows);
        self.unnamed(w, Some(NOTHING_AFTER), None, &mut rows);
        of_form(&mut rows);
        // (a hamzah read at the stop alone, which no rule of the joined word has: Qālūn's 33:50:33 and 33:53:7, budur 257)
        if let (true, Some(length)) = (names.is_empty(), of.length) {
            let cls = letters(w);
            let own = |cp: &Range| ranges(w).iter().position(|a| a == cp).and_then(|k| cls.get(k + 1)).is_some_and(|c| self.after_madd(c));
            rows.extend(unread_maddahs(w, &rows).into_iter().filter(own).map(|cp| row("muttasil", length, cp)));
        }
        rows
    }

    /// The places of the texts the stops of a page write that the page itself does not have, put to `side`, the page's; and the
    /// words a stop writes with a maddah of no length: the word, the form, the text.
    ///
    /// A text has one set of rows, whichever form wrote it. Where two forms write one text with two lengths (an ibdāl with madd
    /// and with tawassuṭ: docs/decisions.md, its name alone says the length), a letter's length that is no rule's has no row,
    /// and the sign is the text's own.
    pub fn stop_side(
        &self,
        side: &mut Places,
        p: &Page,
        stops: &PageStops,
        munfasil: Option<&str>,
        listed: &BTreeSet<String>,
    ) -> Vec<(String, String, String)> {
        let base: HashMap<&str, (usize, &Item)> = p.words.iter().enumerate().map(|(k, w)| (&*w.slot, (k, w))).collect();
        let muttasil = p.words.iter().find_map(|w| w.wajh_of(&["muttasil"]));
        let mut read: IndexMap<(String, String), Vec<Vec<Row>>> = IndexMap::new();
        let mut left = vec![];
        let mut add = |x: Option<&str>, form: Option<&str>, drawn: &Drawn<Delta>| {
            for (s, d) in drawn {
                let slot = s.to_string();
                let Some((k, own)) = base.get(&*slot).copied() else { continue };
                let it = own.on(d);
                let Some(w) = it.text.as_deref().filter(|w| !side.get(&slot).is_some_and(|t| t.contains_key(*w))) else { continue };
                let beside = |n: &Item| n.text.as_deref().or(n.hafs.as_deref()).map(str::to_owned);
                let next = match p.words.get(k + 1) {
                    Some(n) => Slot::parse(&n.slot).and_then(|s| drawn.get(&s)).map_or_else(|| beside(n), |d| beside(&n.on(d))),
                    None => p.after.as_deref().map(str::to_owned),
                };
                let rows = if x == Some(&*slot) {
                    let joined = own.text.as_deref().unwrap_or_default();
                    let end = end_munfasil(&letters(joined)).map(|k| ranges(joined)[k]);
                    let was = self.word_places(own, next.as_deref(), listed);
                    let parted = end.is_some() && was.iter().any(|r| r.cat == MUNFASIL && r.cp == end);
                    let of = Stopped { form, parted, length: own.wajh_of(&["muttasil", MUNFASIL]).or(muttasil) };
                    self.stop_places(&it, &of, listed.contains(&slot))
                } else {
                    let mut rows = self.word_places(&it, next.as_deref(), listed);
                    self.unnamed(w, next.as_deref(), munfasil, &mut rows);
                    rows
                };
                if !unread_maddahs(w, &rows).is_empty() {
                    left.push((slot.clone(), form.unwrap_or_default().to_owned(), w.to_owned()));
                }
                let all = read.entry((slot, w.to_owned())).or_default();
                if !all.contains(&rows) {
                    all.push(rows);
                }
            }
        };
        for (x, stop) in stops.stops.iter().chain(stops.before.iter().map(|b| (&b.0, &b.1))) {
            let x = x.to_string();
            for Form(form, _, drawn) in &stop.forms {
                drawn.iter().for_each(|d| add(Some(&x), form.as_deref(), d));
            }
            let default = stop.forms.get(stop.default).and_then(|f| f.0.as_deref());
            stop.by.iter().flat_map(|b| &b.1).for_each(|v| add(Some(&x), default, &v.2));
            stop.starts.iter().for_each(|f| add(None, None, &f.2));
        }
        for Near(_, x, drawn) in &stops.near {
            let default = stops.stops.get(x).and_then(|s| s.forms.get(s.default)).and_then(|f| f.0.as_deref());
            add(Some(&x.to_string()), default, drawn);
        }
        for ((slot, w), readings) in read {
            let length = |rows: &[Row], cp: Range| {
                let at = rows.iter().filter(|r| r.cp == Some(cp)).filter_map(|r| alifs(&r.cat, r.wajh.as_deref()));
                at.max()
            };
            let mut rows: Vec<Row> = vec![];
            // (the ʿāriḍ is never drawn: docs/decisions.md, "Marks, not bars"; the squares go by the page's own words alone)
            let left_out = [Key::MaddArid, Key::TarqiqRa, Key::TaghlizLam].map(Key::name);
            for r in readings.iter().flatten().filter(|r| !left_out.contains(&&*r.cat)) {
                let one = |cp: Range| readings.iter().all(|x| length(x, cp) == length(&readings[0], cp));
                if !rows.contains(r) && (r.i.is_some() || r.cp.is_some_and(one)) {
                    rows.push(r.clone());
                }
            }
            if !rows.is_empty() || letters(&w).iter().any(maddah) {
                side.entry(slot).or_default().insert(w, rows);
            }
        }
        left
    }

    /// A page's places. An item whose reading has no text is left out (the reader draws no madd on it). `munfasil`: the rāwī's one
    /// length of it ([`munfasil_of`]), for the rows of [`Rule::text_places`]; none: those of the munfaṣil are left out.
    pub fn page_side(&self, p: &Page, munfasil: Option<&str>, listed: &BTreeSet<String>) -> Places {
        let mut side = Places::new();
        let mut seen: HashMap<(&str, &str), Vec<&[Own]>> = HashMap::default();
        for (it, nxt) in page_items(p) {
            let Some(w) = it.text.as_deref() else { continue };
            let done = seen.entry((&it.slot, w)).or_default();
            if done.contains(&it.rules.as_slice()) {
                continue;
            }
            done.push(&it.rules);
            let mut rows = side.get(&it.slot).and_then(|t| t.get(w)).cloned().unwrap_or_default();
            for r in self.word_places(it, nxt, listed) {
                if !rows.contains(&r) {
                    rows.push(r);
                }
            }
            let cls = self.unnamed(w, nxt, munfasil, &mut rows);
            // (a word with a maddah is always listed: `unread` of madd_data.rs looks there)
            if !rows.is_empty() || cls.iter().any(maddah) {
                side.entry(it.slot.clone()).or_default().insert(w.to_owned(), rows);
            }
        }
        side
    }
}

/// The letters of a text with a maddah that no row of the word gives a length.
pub fn unread_maddahs(w: &str, rows: &[Row]) -> Vec<Range> {
    let read: Vec<Range> = rows.iter().filter(|r| alifs(&r.cat, r.wajh.as_deref()).is_some()).filter_map(|r| r.cp).collect();
    split(w).into_iter().filter(|(c, at)| maddah(c) && !read.contains(at)).map(|x| x.1).collect()
}
