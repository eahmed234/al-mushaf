//! The hamzahs of a word that a stop changes, each classified from the word's letters: its position, its own vowel or
//! sukūn, what is before it (the sākin's nine classes, muradi 79; the mutaḥarrik's after a mutaḥarrik, muradi 102) and its
//! seat in the rasm.
use super::derive::Letter;
use super::{Scope, Stop};
use crate::data::Res;
pub use crate::seg::Hamzah as Head;
use crate::seg::*;
use crate::sound::is;

named! {
    Position {
        Mid = "mid",
        Final = "final",
        /// The word's first letter, after the sākin that ends the word before, read joined to it ([`initial_spot`]).
        Initial = "initial",
    }
}

/// What is read before a hamzah.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub enum Before {
    Alif,
    /// A sākin letter.
    Sakin,
    /// The vowel of the letter before.
    Vowel(Vowel),
    None,
}
impl Before {
    pub fn name(self) -> &'static str {
        match self {
            Before::Alif => "alif",
            Before::Sakin => "sakin",
            Before::Vowel(v) => v.name(),
            Before::None => "none",
        }
    }
}

/// One hamzah the stop changes.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub struct Hamzah {
    /// Its cluster in the word.
    pub cl: usize,
    pub position: Position,
    /// Its own vowel. A fatḥ tanwīn at the end is a fatḥah, and the hamzah medial before the alif of the stop.
    pub vowel: Option<Vowel>,
    pub before: Before,
    /// None: on the line or a kashida.
    pub seat: Option<Letter>,
    /// Made medial by a zāʾid letter (و ف ب ل ك س as the table has them, the article, ها and يا: wafi 122-123), by ـئذ, or
    /// by the word before hamzat al-waṣl (wafi 123).
    pub zaid: bool,
    pub tanwin_fath: bool,
    /// The vowel read before it (of the letter a small alif is drawn on, too), none after a sākin.
    pub pv: Option<Vowel>,
    /// Made medial by the hamzah of istifhām (wafi 123).
    pub istifham: bool,
}

/// A letter as written: a segment and the small letters drawn on it.
pub type Cluster = Vec<Seg>;

pub fn clusters(w: &[Seg]) -> Vec<Cluster> {
    let mut out: Vec<Cluster> = vec![];
    for s in w {
        match out.last_mut() {
            Some(c) if s.attached() => c.push(*s),
            _ => out.push(vec![*s]),
        }
    }
    out
}

/// A hamzah not already eased.
pub fn is_hamzah(s: &Seg) -> bool {
    s.hamzah.is_some() && !s.tashil
}

/// The vowel the cluster is read with: ءَا written with a madd sign on its hamzah has a fatḥah.
pub fn vowel(c: &[Seg]) -> Option<Vowel> {
    let h = &c[0];
    if h.hamzah.is_some() && c.iter().any(|s| s.madd) && !matches!(h.vowel, Some(Vowel::U | Vowel::I)) {
        return Some(Vowel::A);
    }
    c.iter().find_map(|s| s.vowel)
}

fn dagger(c: &[Seg]) -> bool {
    c.iter().any(|s| s.small == Some(Small::Alif))
}

fn shadda(c: &[Seg]) -> bool {
    c.iter().any(|s| s.shadda)
}

fn sukun(c: &[Seg]) -> bool {
    c.iter().any(|s| s.sukun)
}

/// The cluster's base is the plain letter: no hamzah on it, not alif al-waṣl. A wāw or yāʾ with a hamzah below it is one.
pub fn plain(c: &[Seg], letter: char) -> bool {
    let h = &c[0];
    let bare = h.hamzah.is_none() || (h.hamzah == Some(Head::Below) && matches!(letter, 'و' | 'ي'));
    is(h, letter) && !h.wasl && h.small.is_none() && bare
}

fn silent(c: &[Seg]) -> bool {
    c.iter().any(|s| s.silent == Some(Silent::Always))
}

/// The last cluster that is read. Passed over are a final alif that is no letter read of the word (one silent always, or
/// the fatḥ tanwīn's), a small wāw or yāʾ, and the yāʾ that 6:34:21 writes after its hamzah and no one reads (budur 101). A
/// read alif is not: a hamzah before it is medial (budur 107, 150, 188, 232;
/// wafi 114, 116).
fn last_read(cls: &[Cluster]) -> usize {
    let mut k = cls.len().saturating_sub(1);
    while k > 0 {
        let c = &cls[k];
        let alif = plain(c, 'ا') && (silent(c) || cls[k - 1][0].tanwin.is_some());
        let small = matches!(c[0].small, Some(Small::Waw | Small::Ya));
        let image = plain(c, 'ي') && silent(c) && is_hamzah(&cls[k - 1][0]);
        if !(alif || small || image) || vowel(c).is_some() || c.iter().any(|s| s.madd) || shadda(c) {
            break;
        }
        k -= 1;
    }
    k
}

/// How many of the word's first clusters are letters that may be zāʾid (و ف ب ل ك س: wafi 122-123), each with a vowel, no
/// shadda after the first. Never the word's last.
fn prefix_letters(cls: &[Cluster]) -> usize {
    let may = |(i, c): &(usize, &Cluster)| {
        let h = &c[0];
        h.rasm.is_some_and(|r| "وفبلكس".contains(r)) && h.hamzah.is_none() && vowel(c).is_some() && (*i == 0 || !shadda(c))
    };
    cls.iter().enumerate().take(cls.len().saturating_sub(1)).take_while(may).count()
}

/// The same where a hamzah follows them, else 0. Whether they are zāʾid is the table's: a root letter is written the same
/// (wafi 122; muradi 74).
pub fn written_prefix(cls: &[Cluster]) -> usize {
    let n = prefix_letters(cls);
    if cls.get(n).is_some_and(|c| c[0].hamzah.is_some()) { n } else { 0 }
}

/// The word as `zaid_letters.yaml` lists it: its letters, each hamzah on its seat (ء on the line or a kashida), alif
/// al-waṣl as ٱ, no vowel, sign or small letter.
pub fn word_form(cls: &[Cluster]) -> String {
    let letter = |h: &Seg| match (h.hamzah, h.rasm) {
        (Some(Head::Above), Some('ا')) => 'أ',
        (Some(Head::Below), Some('ا')) => 'إ',
        (Some(Head::Above), Some('و')) => 'ؤ',
        (Some(Head::Above), Some('ي')) => 'ئ',
        (Some(_), _) => 'ء',
        (None, _) if h.wasl => 'ٱ',
        (None, r) => r.unwrap_or('ـ'),
    };
    cls.iter().map(|c| &c[0]).filter(|h| h.small.is_none()).map(letter).collect()
}

/// A wāw after a ḍammah or a yāʾ after a kasrah.
pub fn madd_pair(letter: Option<char>, before: Option<Vowel>) -> bool {
    matches!((letter, before), (Some('و'), Some(Vowel::U)) | (Some('ي'), Some(Vowel::I)))
}

/// The cluster before the hamzah `k` is a madd letter: a plain wāw after a ḍammah or yāʾ after a kasrah.
pub fn madd_before(cls: &[Cluster], k: usize) -> bool {
    if k < 2 {
        return false;
    }
    let p = &cls[k - 1];
    p[0].rasm.is_some_and(|r| plain(p, r)) && vowel(p).is_none() && !shadda(p) && madd_pair(p[0].rasm, vowel(&cls[k - 2]))
}

/// The vowel the word before ends in, read joined: its last vowel, or the vowel before its final madd letter, which drops
/// before a sākin. None where it ends in a sākin or a tanwīn.
fn end_vowel(prev: &[Seg]) -> Option<Vowel> {
    let mut cls = clusters(prev);
    cls.retain(|c| c[0].small.is_none() && !silent(c));
    let (c, before) = cls.split_last()?;
    if c[0].tanwin.is_some() {
        return None;
    }
    vowel(c).or_else(|| {
        let madd = !sukun(c) && !shadda(c) && ['ا', 'ى', 'و', 'ي'].iter().any(|r| plain(c, *r));
        before.last().filter(|_| madd).and_then(|b| vowel(b))
    })
}

/// The hamzah of ـئذ (wafi 122 n. 1).
pub fn idh(cls: &[Cluster], k: usize) -> bool {
    k + 2 == cls.len() && is(&cls[k][0], 'ي') && cls[k][0].hamzah == Some(Head::Above) && is(&cls[k + 1][0], 'ذ')
}

/// The second of two hamzahs at the word's start, the first with a fatḥah: the hamzah of istifhām is one of the zāʾid
/// letters that make a first hamzah medial (wafi 123; muradi 232).
fn istifham(cls: &[Cluster], k: usize) -> bool {
    // (not أئمة, whose first hamzah is the word's: tas-hīl alone, budur 134)
    k == 1 && word_form(cls) != "أئمة" && cls.len() > 2 && cls[0][0].hamzah.is_some() && vowel(&cls[0]) == Some(Vowel::A)
}

/// The word opens with hamzat al-waṣl and a sākin hamzah after it.
fn wasl_sakin(cls: &[Cluster]) -> bool {
    cls.len() > 2 && cls[0][0].wasl && cls[1][0].hamzah.is_some() && vowel(&cls[1]).is_none()
}

/// A hamzah that a naql moves opens the word: vowelled, on an alif, or on the line before an alif or a second hamzah (past
/// the alif an idkhāl put after it).
fn opens_with_hamzah(w: &[Seg]) -> bool {
    let Some(a) = w.first() else { return false };
    if a.vowel.is_none() || a.tanwin.is_some() || a.tashil {
        return false;
    }
    match a.hamzah {
        Some(Head::Above | Head::Below) => is(a, 'ا') && !a.tatweel && a.small.is_none(),
        Some(Head::Line) => {
            let past = w.len() > 2 && w[1].has(tag::IDKHAL);
            w.get(1 + past as usize).is_some_and(|b| {
                (is(b, 'ا') && !b.wasl && b.small.is_none()) || b.hamzah.is_some() || b.has(tag::FROM_HAMZAH)
            })
        }
        None => false,
    }
}

/// The word's last sākin consonant or tanwīn, onto which a naql moves the next word's vowel: a silent alif after it passed
/// over, ى after a tanwīn too; or the last letter of an opening letter's name, sākin by its name.
fn sakin_end(w: &[Seg]) -> Option<&Seg> {
    let (last, before) = w.split_last()?;
    let mut s = last;
    if let Some(b) = before.last() {
        let alif = is(last, 'ا') && last.tanwin.is_none() && !last.madd && last.hamzah.is_none();
        if last.vowel.is_none() && (alif || (is(last, 'ى') && b.tanwin.is_some())) {
            s = b;
        }
    }
    let sakin = (s.sukun || s.tanwin.is_some()) && !s.madd;
    (!s.attached() && (sakin || s.has(tag::MADD_HARFI))).then_some(s)
}

/// The word opens with a vowelled hamzah, and the word before it, read joined to it, ends in the sākin or tanwīn that takes
/// a naql: the stop on it has that naql, or the taḥqīq (wafi 105-107; budur 21; muradi 72-73: an initial hamzah is not eased
/// but by this naql). Not after the mīm al-jamʿ, onto which no vowel moves (wafi 105 n. 1).
pub fn initial_spot(w: &[Seg], prev: Option<&[Seg]>) -> bool {
    opens_with_hamzah(w) && prev.and_then(sakin_end).is_some_and(|s| !s.has(tag::MIM_JAM))
}

fn classify(cls: &[Cluster], k: usize, is_final: bool, zaid: bool) -> Hamzah {
    let (h, p) = (&cls[k], &cls[k - 1]);
    // the fatḥ tanwīn becomes an alif at the stop, and the hamzah is medial before it (muradi 204-205; budur 24, 282, 334),
    // whichever sign its next word gives it
    let tanwin_fath = is_final && h[0].tanwin.is_some() && h[0].vowel == Some(Vowel::A);
    let unread = silent(p) && plain(p, 'ا') && k >= 2; // a rasm alif not read (مِاْئَةٗ)
    let pv = if unread { vowel(&cls[k - 2]) } else { vowel(p) };
    let alif = !unread && ((plain(p, 'ا') && pv.is_none() && !sukun(p)) || dagger(p));
    let sakin = !unread && (sukun(p) || ((plain(p, 'و') || plain(p, 'ي')) && pv.is_none() && !shadda(p)));
    let on_alif = matches!(h[0].hamzah, Some(Head::Above | Head::Below)) && !h[0].tatweel;
    Hamzah {
        cl: k,
        position: if is_final && !tanwin_fath { Position::Final } else { Position::Mid },
        vowel: if tanwin_fath { Some(Vowel::A) } else { vowel(h) },
        before: match pv {
            _ if alif => Before::Alif,
            _ if sakin => Before::Sakin,
            Some(v) => Before::Vowel(v),
            None => Before::None,
        },
        seat: h[0].rasm.and_then(Letter::of).filter(|l| *l != Letter::Alif || on_alif),
        zaid,
        tanwin_fath,
        pv: if sakin { None } else { pv },
        istifham: false,
    }
}

impl Stop<'_> {
    /// The first cluster after the zāʾid letters (wafi 123), if the word has them: the ها of tanbīh, the يا of the vocative;
    /// letters of و ف ب ل ك س before a hamzah, where the table has every one zāʾid; the article, after them or first.
    fn prefix_end(&self, cls: &[Cluster]) -> Res<Option<usize>> {
        // the hamzah of istifhām with a fāʾ or a wāw after it, both zāʾid (wafi 123; budur 70, 217); and with the article
        // (ءَآلۡـَٰٔنَ: budur 146)
        let asks = cls[0][0].hamzah.is_some() && vowel(&cls[0]) == Some(Vowel::A);
        if asks && cls.len() > 3 {
            let link = (plain(&cls[1], 'ف') || plain(&cls[1], 'و')) && vowel(&cls[1]) == Some(Vowel::A) && !shadda(&cls[1]);
            if link && cls[2][0].hamzah.is_some() {
                return Ok(Some(2));
            }
            if cls[1][0].has(tag::WASL_ISTIFHAM) && is(&cls[2][0], 'ل') && cls[3][0].hamzah.is_some() {
                return Ok(Some(3));
            }
        }
        if cls.len() > 2 && (is(&cls[0][0], 'ه') || is(&cls[0][0], 'ي')) && dagger(&cls[0]) {
            return Ok(Some(1));
        }
        let n = written_prefix(cls);
        if n > 0 {
            return Ok((self.table.zaid_count(cls)? == n).then_some(n));
        }
        let i = prefix_letters(cls);
        let lam = |c: &Cluster| plain(c, 'ل') && c[0].sukun;
        let next = cls.get(i + 1);
        let end = if cls[i][0].wasl && next.is_some_and(lam) {
            i + 2
        } else if lam(&cls[i]) && (i > 0 || next.is_some_and(|c| is_hamzah(&c[0]))) {
            i + 1 // (first in the word: the article with no written hamzat al-waṣl)
        } else {
            i
        };
        Ok((end > 0).then_some(end))
    }

    /// Every hamzah of the word the stop changes: of `Scope::All` the medial and the final, and the first after the sākin
    /// of the word before ([`initial_spot`]); of `Scope::Final` the last alone.
    pub fn spots(&self, w: &[Seg]) -> Res<Vec<Hamzah>> {
        if self.scope == Scope::None || w.is_empty() {
            return Ok(vec![]);
        }
        let all = self.scope == Scope::All;
        let cls = clusters(w);
        let last = last_read(&cls);
        let prefix = self.prefix_end(&cls)?;
        let mut out = vec![];
        if all && initial_spot(w, self.prev) {
            out.push(Hamzah {
                cl: 0,
                position: Position::Initial,
                vowel: vowel(&cls[0]),
                before: Before::Sakin,
                seat: Some(Letter::Alif).filter(|_| is(&cls[0][0], 'ا')),
                zaid: false,
                tanwin_fath: false,
                pv: None,
                istifham: false,
            });
        }
        for k in (1..cls.len()).filter(|k| is_hamzah(&cls[*k][0])) {
            let is_final = k == last;
            if !all && !is_final {
                continue;
            }
            if k == 1
                && all
                && !is_final
                && wasl_sakin(&cls)
                && let Some(v) = self.prev.and_then(end_vowel)
            {
                // a sākin hamzah after hamzat al-waṣl, the word before ending in a vowel: made medial by that word as by a
                // zāʾid letter, after its vowel (wafi 123; muradi 159-160)
                let h = classify(&cls, k, false, true);
                out.push(Hamzah { vowel: None, before: Before::Vowel(v), tanwin_fath: false, pv: Some(v), ..h });
                continue;
            }
            let istifham = istifham(&cls, k);
            let mut h = classify(&cls, k, is_final, prefix == Some(k) || idh(&cls, k) || istifham);
            if is_final && self.wasl_after && h.vowel == Some(Vowel::I) && cls[k][0].has(tag::SAKIN_STEM) {
                h.vowel = None; // a kasrah that only joins the word to the next: the hamzah is sākin (wafi 177; budur 102)
            }
            // before the alif of a fatḥ tanwīn, written or not, it is medial (wafi 114; budur 24), not a final hamzah
            // (wafi 117)
            if all || !h.tanwin_fath {
                out.push(Hamzah { istifham, ..h });
            }
        }
        Ok(out)
    }
}
