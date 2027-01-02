//! What the engine says of a word against itself: the text it writes, the rule lines it lists with the value of each, and
//! the choices it offers. Where two of them contradict each other one is wrong, and no book is needed to see it, so it is
//! looked for everywhere the record reads (`record.rs`): every sūrah through, every switch, every āyah stopped on in every
//! form; and every word that has a hamzah or a stop of its own, stopped on by itself in each of its forms. (Of such a stop
//! on any other word nothing is held here.)
//!
//! [`CHECKS`] names what is held. Each is a function of its own over what was read, with no engine in it, so that a test
//! hands it a broken reading. What is found and known is in `data/audit_open.yaml` ([`Register`]); the run fails on what is
//! not there, and on what is there and no longer found.
//!
//! The last three are of the writing alone, and hold most for the twelve readings no outside text covers. `mark_order` and
//! `signs_known` ([`ACROSS`]) hold a word against every other word of every reading, so they are asked only where all is
//! read. What a reading writes that no other does is a row of [`PROPER`] with its reason, or a contradiction.
//!
//! `line_says_drawn` rests on [`claims`]: for a rule's value, the states of letters the rule's `act` leaves. A letter is
//! followed by its id ([`Id`]). It says nothing of these, whose values name no state of one letter:
//!
//! - lengths no sign tells apart: `badal`, `lin_hamz`, `madd_arid`, `madd_lazim*` and the `kabir_*` ways (of these last, that
//!   the letter is merged); of the other madds only qaṣr (no maddah) against the rest;
//! - what the text never shows: `tarqiq_ra`, `taghliz_lam`, `iltiqa_sakinayn_tanwin`, a sakt that is not of the opening
//!   letters (of it, that the hamzah after it is read), and that there is none;
//! - `dabt`, whose value is a whole rule of writing; `idgham_saghir_word`, whose site is the word; `mim_jam_sakin` where the
//!   mīm follows the hāʾ, and `muttasil_isqat` where it follows the munfaṣil, each a line of its own; taqlīl against imālah,
//!   one sign; which hamzah a stop form's own name changes (`stops::checks::contradictions` reads those names);
//! - a letter tilted that a stop form took away: that some letter of the word is.
use crate::choices::{Asked, Choices, Resolved, Stop};
use crate::data::{Res, yaml};
use crate::decode::decode;
use crate::engine::Engine;
use crate::keys::{self, Family};
use crate::madd_place::{self, Item, Stopped, unread_maddahs};
use crate::pack::product;
use crate::rawi::{Rawi, Ruwat};
use crate::record::{Capture, Under, Watch, audited_stop, capture_seen};
use crate::relations::{FarshRead, Offered, Scope, Selection, farsh_key};
use crate::rules::hamz::article_lam;
use crate::rules::{Ctx, Passage, RULES, Site, waqf};
use crate::seg::{self, *};
use crate::slot::Slot;
use crate::sound::{self, among, is, last_sounding, madd_letter, merged, unread};
use crate::span::{Chosen, Ref};
use crate::statements::ChoiceKey;
use crate::stops::{Unread, hamzah_rules};
use crate::text::Cl;
use crate::vocab::{Key, Val};
use crate::words::{FARSH_FEATURE, Word};
use crate::{diff, text, write};
use foldhash::{HashMap, HashSet};
use rayon::prelude::*;
use serde::Deserialize;
use std::borrow::Cow;
use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;

mod proper;
pub use proper::{PROPER, Proper};

/// What is held, by name.
pub const CHECKS: [(&str, &str); 15] = [
    ("dead_choice", "a value offered changes what is read, and no two values of a key are one reading"),
    ("twice_offered", "no two keys offer one reading"),
    ("unseen_written", "a value the text is said not to show changes no word's text"),
    ("lost_line", "a letter a rule decided, and left as it was, has the rule's line"),
    ("line_says_drawn", "the value a line gives is the state of its letter in the word"),
    ("choice_exact", "the choices offered are the lines' values, and a line of two values is offered"),
    ("round_trip", "a word's text is its letters, and a mark is on a letter it has"),
    ("neighbours_only", "a word is read the same with only the words beside it"),
    ("farsh_tie", "what a relation says of farsh words is what may be read of them, and leaves every way offered"),
    ("stop_length", "a maddah of a word stopped on has a length, by a line it lists or by its form's name"),
    ("stop_imala", "the alif written as a yāʾ that a word is stopped on has a line of imālah, but of the five words with none"),
    ("stop_naql", "the word before a stop by naql has the hamzah's vowel on its last sākin letter, and nothing else of it is changed"),
    ("bare_letter", "a sākin letter that is read has a mark, but where the writing leaves one bare"),
    (MARK_ORDER, "of two marks on a letter, one order is written"),
    (SIGNS_KNOWN, "a letter has signs that a reading held to an outside text writes, or that are proper to its own"),
];
const MARK_ORDER: &str = "mark_order";
const SIGNS_KNOWN: &str = "signs_known";
/// Those that hold a word against every other word of every reading: a run over part of them says nothing of these.
const ACROSS: [&str; 2] = [MARK_ORDER, SIGNS_KNOWN];

// --- what was read ---------------------------------------------------------------------------------------------------

/// Something that contradicts something.
#[derive(Clone, PartialEq, Eq, Debug)]
pub struct Fault {
    pub check: &'static str,
    pub slot: Slot,
    /// The rule or the choice, without its place; of [`ACROSS`], the signs by their code points.
    pub key: String,
    /// The choice or the stop form it was read under; empty for the default.
    pub under: String,
    pub what: String,
}

/// A rule line of a word.
#[derive(Clone, Debug)]
pub struct Line {
    /// The word it is of, and the word the rule was on, by their places in the reading.
    pub i: usize,
    pub word: usize,
    pub key: Key,
    pub value: Val,
    /// The letter the rule was asked at.
    pub letter: Id,
    /// Of a rule asked at its word's first letter for a hamzah inside it: the hamzahs that some value of it at the place
    /// changes, and the letters this value does (all of the first where it changes no hamzah).
    pub about: Vec<Id>,
    pub own: Vec<Id>,
    /// A stop does not list it: of the stopped word, or of the word before it.
    pub gone: bool,
}

/// Some words of a reading with their letters.
pub struct Seen<'a> {
    pub under: String,
    pub slots: &'a [Slot],
    /// As drawn, the word stopped on in its form.
    pub words: Cow<'a, [seg::Word]>,
    /// By word: the id of its first letter before the rules.
    pub first: &'a [u32],
    pub lines: Vec<Line>,
    /// The rules that changed a letter of a word and have no line on it.
    pub unlisted: Vec<(usize, Key, Vec<Id>)>,
    /// The word stopped on.
    pub stop: Option<usize>,
    /// It before its stop form.
    pub before: Option<Vec<Seg>>,
}

impl Seen<'_> {
    fn fault(&self, check: &'static str, i: usize, key: Key, what: String) -> Fault {
        Fault { check, slot: self.slots[i], key: key.name().into(), under: self.under.clone(), what }
    }
    fn at(&self, i: usize, id: Id) -> Option<usize> {
        place(self.words.get(i)?, id)
    }
    /// The id is of a letter the word had before the rules.
    fn of_word(&self, i: usize, id: u32) -> Option<Id> {
        let end = self.first.get(i + 1).copied().unwrap_or(u32::MAX);
        (self.first[i]..end).contains(&id).then_some(Id(id))
    }
}
fn place(w: &[Seg], id: Id) -> Option<usize> {
    w.iter().position(|s| s.id.0 == id.0 && !id.is_none())
}

// --- a value and the letters it leaves -------------------------------------------------------------------------------

/// The state of a letter.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Look {
    /// A hamzah read as it is; eased; none, the letter gone or another.
    Full,
    Eased,
    NoHamzah,
    /// An alif put before it, or none.
    Idkhal,
    NoIdkhal,
    Gone,
    Has(Vowel),
    Vowelled,
    NoVowel,
    Sukun,
    NoSukun,
    Doubled,
    Single,
    Tilted,
    Flat,
    /// The small letter of a ṣilah after it, or none.
    Silah,
    NoSilah,
    Madd,
    NoMadd,
    Sakt,
    NoSakt,
    Ya,
    NoYa,
}

/// Which letter a claim is of.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum At {
    /// The one the rule was asked at, the one after it, the one before.
    Letter,
    After,
    Before,
    /// The first of the word after the rule's: the letter that stood there before the rules, and the one that does now.
    NextWas,
    Next,
    /// The hamzah whose vowel moves to the letter: the first of the next word, or the one after it in its own.
    Moved,
    /// The last of the line's word.
    End,
    /// `Line::about` and `Line::own`.
    About,
    Own,
    /// The hamzah of the verb رءا.
    RaaHamzah,
}

/// What a rule's value says of letters, of a word read on or stopped on; empty where it names no state of one (the head of
/// this file).
pub fn claims(key: Key, v: Val, stop: bool) -> Vec<(At, Look)> {
    use At::*;
    use Look::*;
    let is = |yes: bool, a: Look, b: Look| if yes { a } else { b };
    match key {
        Key::IbdalSakin | Key::IbdalSakinAyn | Key::IbdalSakinLam | Key::HamzMufradFaDamm => {
            vec![(Letter, is(v == Val::Tahqiq, Full, NoHamzah))]
        }
        Key::Hamzatayn | Key::HamzataynMaksurah | Key::HamzataynMadmumah | Key::HamzataynWaqf => {
            let between = matches!(v, Val::TashilIdkhal | Val::TahqiqIdkhal);
            let mut out = vec![(
                Letter,
                match v {
                    Val::Tahqiq | Val::TahqiqIdkhal => Full,
                    Val::Ibdal => NoHamzah,
                    _ => Eased,
                },
            )];
            if v == Val::IbdalUlaWaw {
                out.push((Before, NoHamzah));
            }
            out.push((Letter, is(between, Idkhal, NoIdkhal)));
            out
        }
        Key::HamzataynWasl => match v {
            Val::WaslTashil => vec![(Letter, Eased)],
            Val::WaslIbdalQasr => vec![(Letter, NoHamzah), (Letter, NoMadd)],
            _ => vec![(Letter, NoHamzah), (Letter, Madd)],
        },
        Key::HamzMufradListed | Key::NaqlListed | Key::HadhfDamm => match v {
            Val::Tahqiq | Val::None => vec![(About, Full)],
            Val::TashilThaniya | Val::TashilHadhfYa => vec![(Own, Eased)],
            Val::TahqiqHadhfYa | Val::HamzSakinaForWaw => vec![(Own, Full)],
            _ => vec![(Own, NoHamzah)],
        },
        Key::NaqlWord => vec![(Moved, is(v == Val::Naql, NoHamzah, Full))],
        Key::Naql => vec![(After, is(v == Val::Naql, NoHamzah, Full))],
        Key::HamzataynKalFath
        | Key::HamzataynKalKasr
        | Key::HamzataynKalD1
        | Key::HamzataynKalD2
        | Key::HamzataynKalD3
        | Key::HamzataynKalD4
        | Key::HamzataynKalD5 => {
            let (a, b) = match v {
                Val::Tahqiq => (Full, Full),
                Val::IsqatUla | Val::IbdalUlaWawIdgham => (NoHamzah, Full),
                Val::TashilUla => (Eased, Full),
                Val::TashilThaniya | Val::TashilYa | Val::TashilWaw => (Full, Eased),
                _ => (Full, NoHamzah),
            };
            vec![(Letter, a), (NextWas, b)]
        }
        // (the sakt is before a hamzah that is read)
        Key::SaktMafsul if v == Val::Sakt => vec![(NextWas, Full)],
        Key::SaktAl if v == Val::Sakt => vec![(About, Full)],
        Key::SaktMawsul if v == Val::Sakt => vec![(After, Full)],
        Key::SaktHuruf => vec![(Letter, is(v == Val::Sakt, Sakt, NoSakt))],
        Key::ImalaRaa | Key::ImalaRaaPronoun | Key::ImalaRaaSakin => {
            let both = matches!(v, Val::ImalaBoth | Val::TaqlilBoth);
            vec![
                (Letter, is(both || v == Val::ImalaRah, Tilted, Flat)),
                (RaaHamzah, is(both || v == Val::ImalaHamza, Tilted, Flat)),
            ]
        }
        k if k.stated().family == Family::Imala => match v {
            Val::Fath => vec![(Letter, Flat)],
            Val::ImalaBoth => vec![(Letter, Tilted), (Before, Tilted)],
            _ => vec![(Letter, Tilted)],
        },
        Key::IdghamKabir | Key::IdghamKabirMim | Key::IdghamKabirWord => match (v, key) {
            (Val::Izhar, _) => vec![(Letter, Vowelled)],
            (_, Key::IdghamKabirMim) => vec![(Letter, NoVowel)],
            (_, Key::IdghamKabir) => vec![(Letter, NoVowel), (Next, Doubled)],
            _ => vec![(Letter, NoVowel), (After, Doubled)],
        },
        k if k.stated().family == Family::KabirWay => vec![(Letter, NoVowel)],
        Key::IdghamGhunna => vec![(Next, is(v == Val::BilaGhunna, Doubled, Single))],
        Key::GhunnaLamRa => vec![(Next, is(v == Val::Ghunna, Single, Doubled))],
        Key::IdghamSaghirWord => vec![],
        k if k.stated().family == Family::Saghir => match v {
            Val::Idgham => vec![(Letter, NoSukun), (Next, Doubled)],
            _ => vec![(Letter, Sukun)],
        },
        Key::SilahMim | Key::SilahMimHamza | Key::SilahHa | Key::SilahHaMutaharrik => {
            vec![(Letter, is(v == Val::Silah, Silah, NoSilah))]
        }
        Key::SilahHaListed => match v {
            Val::Silah | Val::HamzDammSilah | Val::NohamzKasrSilah | Val::NohamzSilah => vec![(Letter, Silah)],
            Val::Sukun | Val::NohamzSukun => vec![(Letter, NoVowel), (Letter, NoSilah)],
            _ => vec![(Letter, Vowelled), (Letter, NoSilah)],
        },
        Key::YaIdafaFath | Key::YaIdafaKasr | Key::YaIdafaDamm | Key::YaIdafaLam | Key::YaIdafaWasl | Key::YaIdafaOther => {
            match v {
                Val::Opened => vec![(Letter, Has(Vowel::A))],
                Val::Sukun => vec![(Letter, NoVowel)],
                _ => vec![(Letter, Gone)],
            }
        }
        Key::YaZaidaListed => {
            let kept =
                matches!(v, Val::KeptBoth | Val::KeptBothFath) || v == if stop { Val::KeptWaqf } else { Val::KeptWasl };
            let mut out = vec![(End, is(kept, Ya, NoYa))];
            if v == Val::KeptBothFath {
                out.push((End, is(stop, NoVowel, Has(Vowel::A))));
            }
            out
        }
        Key::HaJamYaa | Key::HaJamYaqub | Key::HaJamDropped | Key::HaJamSakinYaa | Key::HaJamSakinKasra => {
            vec![(Letter, Has(if v == Val::DammHa { Vowel::U } else { Vowel::I }))]
        }
        Key::MimJamSakin if v != Val::Itbaa => {
            vec![(Letter, Has(if v == Val::DammMim { Vowel::U } else { Vowel::I }))]
        }
        Key::IltiqaSakinayn | Key::IltiqaSakinaynAw | Key::IltiqaSakinaynQul | Key::IltiqaSakinaynKasr => {
            vec![(Letter, Has(if v == Val::Damm { Vowel::U } else { Vowel::I }))]
        }
        Key::Munfasil | Key::Muttasil | Key::MuttasilTashil | Key::MuttasilIsqat if v != Val::AsMunfasil => {
            let mut out = vec![(Letter, is(v == Val::Qasr, NoMadd, Madd))];
            match key {
                Key::Muttasil => out.push((After, Full)),
                Key::MuttasilTashil => out.push((After, Eased)),
                _ => {}
            }
            out
        }
        _ => vec![],
    }
}

/// The hamzahs a word opens with, by whether each is eased, the alif between two and an alif under one passed over.
fn opening(w: &[Seg]) -> Vec<bool> {
    let alif = |s: &&Seg| {
        s.hamzah.is_some() || matches!((s.rasm, s.small), (Some('ا'), _) | (None, Some(Small::Alif | Small::Waw)))
    };
    w.iter().take_while(alif).filter(|s| s.hamzah.is_some()).map(|s| s.tashil).collect()
}
/// How a listed word of two hamzahs opens with a value.
fn opens(v: Val) -> &'static [bool] {
    match v {
        Val::Tahqiq | Val::TahqiqIdkhal => &[false, false],
        Val::Tashil | Val::TashilIdkhal => &[false, true],
        Val::IbdalUlaWaw => &[true],
        _ => &[false],
    }
}

fn holds(look: Look, w: &[Seg], j: Option<usize>) -> bool {
    let s = j.map(|j| &w[j]);
    let is = |f: &dyn Fn(&Seg) -> bool| s.is_some_and(f);
    let silah = || j.and_then(|j| w.get(j + 1)).is_some_and(|x| matches!(x.small, Some(Small::Waw | Small::Ya)));
    match look {
        Look::Full => is(&|s| s.hamzah.is_some() && !s.tashil),
        // (written on a yāʾ at a stop, it has the dot and no hamzah of its own)
        Look::Eased => is(&|s| s.tashil),
        Look::NoHamzah => !is(&|s| s.hamzah.is_some() || s.tashil),
        Look::Idkhal | Look::NoIdkhal => {
            let put = j.and_then(|j| w.get(j.checked_sub(1)?)).is_some_and(|x| x.has(tag::IDKHAL));
            put == (look == Look::Idkhal)
        }
        Look::Gone => s.is_none(),
        Look::Has(v) => is(&|s| s.vowel == Some(v)),
        Look::Vowelled => is(&|s| s.vowel.is_some()),
        Look::NoVowel => !is(&|s| s.vowel.is_some()),
        Look::Sukun => is(&|s| s.sukun),
        Look::NoSukun => !is(&|s| s.sukun),
        Look::Doubled => is(&|s| s.shadda),
        Look::Single => !is(&|s| s.shadda),
        Look::Tilted => s.map_or_else(|| w.iter().any(|s| s.imala), |s| s.imala),
        Look::Flat => !is(&|s| s.imala),
        Look::Silah => silah(),
        Look::NoSilah => !silah(),
        Look::Madd => is(&|s| s.madd),
        Look::NoMadd => !is(&|s| s.madd),
        Look::Sakt => is(&|s| s.sakt),
        Look::NoSakt => !is(&|s| s.sakt),
        Look::Ya | Look::NoYa => is(&|s| s.small == Some(Small::Ya) || s.rasm == Some('ي')) == (look == Look::Ya),
    }
}

/// The value a line gives is the state of its letter in the word.
pub fn line_says_drawn(s: &Seen, out: &mut Vec<Fault>) {
    for l in s.lines.iter().filter(|l| !l.gone) {
        let mut bad = |what: String| {
            out.push(s.fault("line_says_drawn", l.i, l.key, format!("listed as {}, and {what}", l.value.name())))
        };
        if l.key == Key::HamzataynListed {
            let mut want = opens(l.value);
            // (a naql took the first to the word before)
            if s.at(l.i, Id(s.first[l.i])).is_none_or(|j| s.words[l.i][j].hamzah.is_none()) && want.first() == Some(&false) {
                want = &want[1..];
            }
            let have = opening(&s.words[l.i]);
            if have != want {
                bad(format!("the word opens with hamzahs {have:?} (eased or not), not {want:?}"));
            }
            continue;
        }
        for (at, look) in claims(l.key, l.value, s.stop == Some(l.i)) {
            let one = |i: usize, id: Option<Id>| id.map(|id| (i, s.at(i, id)));
            let letters: Vec<(usize, Option<usize>)> = match at {
                At::Letter => vec![(l.word, s.at(l.word, l.letter))],
                At::After => one(l.word, s.of_word(l.word, l.letter.0 + 1)).into_iter().collect(),
                At::Before => one(l.word, s.of_word(l.word, l.letter.0 - 1)).into_iter().collect(),
                At::Moved if l.i == l.word => one(l.word, s.of_word(l.word, l.letter.0 + 1)).into_iter().collect(),
                At::NextWas | At::Moved => {
                    s.first.get(l.word + 1).map(|id| (l.word + 1, s.at(l.word + 1, Id(*id)))).into_iter().collect()
                }
                At::Next => {
                    s.words.get(l.word + 1).filter(|w| !w.is_empty()).map(|_| (l.word + 1, Some(0))).into_iter().collect()
                }
                At::End => vec![(l.i, s.words[l.i].len().checked_sub(1))],
                At::About => l.about.iter().map(|id| (l.i, s.at(l.i, *id))).collect(),
                At::Own => l.own.iter().map(|id| (l.i, s.at(l.i, *id))).collect(),
                At::RaaHamzah => {
                    let j = s.words[l.word].iter().position(|x| x.has(tag::IMALA_HAMZA));
                    j.map(|j| (l.word, Some(j))).into_iter().collect()
                }
            };
            if letters.is_empty() && (at, l.value) == (At::About, Val::Tahqiq) {
                if !s.words[l.i].iter().any(|x| x.hamzah.is_some() && !x.tashil) {
                    bad("no hamzah of the word is read as it is".into());
                }
            }
            for (i, j) in letters {
                // (a class that marks no letter)
                let void = j.is_some_and(|j| s.words[i][j].has(tag::IM_LISTED_VOID));
                if !holds(look, &s.words[i], j) && !(void && matches!(look, Look::Tilted | Look::Flat)) {
                    bad(match j {
                        Some(j) => format!("letter {} of {} is not {look:?}", j + 1, s.slots[i]),
                        None => format!("the letter is not in {}: not {look:?}", s.slots[i]),
                    });
                }
            }
        }
    }
}

/// The hamzahs a line speaks of, by the letter it was asked at.
fn hamzahs(s: &Seen, l: &Line) -> Vec<Id> {
    match l.key.stated().hamzah {
        Some(keys::Site::After) if l.about.is_empty() => s.of_word(l.word, l.letter.0 + 1).into_iter().collect(),
        Some(keys::Site::Opening) if l.i != l.word => vec![Id(s.first[l.i])],
        Some(keys::Site::Opening) => s.of_word(l.word, l.letter.0 + 1).into_iter().collect(),
        Some(keys::Site::Next) => s.first.get(l.word + 1).map(|id| Id(*id)).into_iter().collect(),
        Some(keys::Site::At) if l.about.is_empty() => vec![l.letter],
        // (none of the word's where the hamzah opens the next one)
        None if l.key == Key::Munfasil => s.of_word(l.word, l.letter.0 + 1).into_iter().collect(),
        _ => l.about.clone(),
    }
}

/// A maddah of a stopped word's text that no line it lists gives a length, nor its form's name, nor its letters (a lāzim, or the
/// end of a word that is a munfaṣil only when it is joined): the page would show the ordinary maddah for a length nobody read.
/// By the rows the page has of it (`madd_place::Rule::stop_places`). `lines`: those it lists.
pub fn stop_length(text: &str, lines: &[(&str, &str)], of: &Stopped, listed: bool) -> Option<String> {
    let it = Item::drawn(String::new(), text, lines.iter().copied());
    let rows = madd_place::RULE.stop_places(&it, of, listed);
    let left = unread_maddahs(text, &rows).len();
    (left > 0).then(|| format!("{left} maddah of its text with no length"))
}

/// The alif a word is stopped on, written as a yāʾ, has a line of imālah or fatḥ: it is a kind each rāwī has a ruling for, but in
/// the five words of no imālah (wafi 142-143). Most of all where waṣl drops the alif, at a tanwīn or before a sākin: it is read at the
/// stop alone, by the rāwī's rule for it (wafi 155-157).
pub fn stop_imala(s: &Seen) -> Option<String> {
    let i = s.stop?;
    let w = &s.words[i];
    let alif = w.len().checked_sub(1).filter(|j| is(&w[*j], 'ى') && w[*j].hamzah.is_none() && w[*j].vowel.is_none())?;
    let ruled = s.lines.iter().any(|l| l.i == i && !l.gone && l.key.stated().family == Family::Imala);
    let of_none = w.iter().any(|x| x.has(tag::NEVER_MUMAL));
    // (not the yāʾ of تُرِى, 37:102:15, which Ḥamzah, al-Kisāʾī and Khalaf read: wafi 351, budur 270)
    let read = sound::before(w, alif).is_some_and(|x| x.vowel == Some(Vowel::A) || x.imala);
    (read && !ruled && !of_none).then(|| "it is stopped on with an alif written as a yāʾ, and has no line of imālah".into())
}

/// The word before a stop whose form moves the opening hamzah's `vowel` onto it: a sākin consonant, a līn letter, or a mīm that is
/// not the plural's has that vowel and no sukūn; a tanwīn is written as it was, and so is a letter's name (29:1:1, whose mīm has no
/// place for it). No naql goes onto the plural's mīm, nor onto a letter of madd (wafi 104-105; budur 67; docs/decisions.md, "The word
/// before a stop by naql is written with the vowel"). `was`, `now`: the word in waṣl, and as it is drawn before the stop.
pub fn stop_naql(was: &[Seg], now: &[Seg], vowel: Option<Vowel>) -> Option<String> {
    // (the silent alif at the word's end, and the one of a fatḥ tanwīn)
    let bare = |x: &Seg| matches!(x.rasm, Some('ا' | 'ى')) && x.vowel.is_none() && x.tanwin.is_none() && x.hamzah.is_none() && !x.madd;
    let mut j = was.len().checked_sub(1)?;
    if j > 0 && bare(&was[j]) && (was[j - 1].sukun || was[j - 1].tanwin.is_some()) {
        j -= 1;
    }
    let x = &was[j];
    let mut due: Vec<Seg> = was.iter().map(|x| x.untagged()).collect();
    let kind = match x.rasm {
        _ if x.tanwin.is_some() => "tanwīn",
        _ if x.has(tag::MADD_HARFI) => "letter's name",
        Some('م') if x.has(tag::MIM_JAM) => return Some("a naql onto the plural's mīm".into()),
        _ if x.vowel.is_some() || !x.sukun => return Some("a naql onto a letter that is not a sākin consonant".into()),
        Some('م') => "mīm",
        Some('و' | 'ي' | 'ى') => "līn letter",
        _ => "sākin consonant",
    };
    if x.sukun && x.tanwin.is_none() && !x.has(tag::MADD_HARFI) {
        (due[j].sukun, due[j].vowel, due[j].sakt) = (false, vowel, false);
    }
    let same = now.len() == due.len() && now.iter().zip(&due).all(|(a, b)| a.untagged() == *b);
    (!same).then(|| format!("the word before the naql, ending in a {kind}, is not written as the naql has it"))
}

/// A letter a rule decided and left has the rule's line: a stop takes no line of a hamzah it leaves as it was, and in waṣl a
/// letter read otherwise than Ḥafṣ reads it is named by the rule that changed it.
pub fn lost_line(s: &Seen, out: &mut Vec<Fault>) {
    if let (Some(before), Some(last)) = (&s.before, s.stop) {
        let after = &s.words[last];
        let kept = |id: &Id| {
            let (a, b) = (place(before, *id).map(|j| before[j]), place(after, *id).map(|j| after[j]));
            a.is_some_and(|a| a.hamzah.is_some() && b.is_some_and(|b| a.untagged() == b.untagged()))
        };
        for l in s.lines.iter().filter(|l| l.gone) {
            let whole = if l.key == Key::HamzataynListed {
                opening(before) == opening(after)
            } else {
                let of = hamzahs(s, l);
                !of.is_empty() && of.iter().all(kept)
            };
            if whole {
                out.push(s.fault(
                    "lost_line",
                    l.i,
                    l.key,
                    format!("its line ({}) is not listed at the stop, which leaves its hamzah as it was", l.value.name()),
                ));
            }
        }
    }
    for (i, key, ids) in &s.unlisted {
        if ids.iter().any(|id| s.at(*i, *id).is_some()) {
            out.push(s.fault("lost_line", *i, *key, "it changed a letter of the word, and has no line".into()));
        }
    }
}

// --- the choices of a passage ----------------------------------------------------------------------------------------

/// A line as far as a choice goes: its word, the choice it is of, and its values with the one read.
#[derive(Clone, Debug)]
pub struct Asks {
    pub slot: Slot,
    /// None: a farsh feature.
    pub key: Option<Key>,
    pub choice: String,
    pub ways: Vec<String>,
    pub chosen: String,
}
/// The words whose text a choice changes.
pub type Texts = BTreeMap<Slot, Option<String>>;
/// What a passage offers, and what each choice of one value does.
#[derive(Clone, Debug, Default)]
pub struct Offer {
    /// What is chosen before: empty for the passage by default.
    pub under: String,
    pub order: Vec<Slot>,
    pub list: BTreeMap<String, Vec<String>>,
    /// The choices that are not offered: tied to another, or hidden.
    pub apart: BTreeSet<String>,
    pub lines: Vec<Asks>,
    pub reads: Vec<Did>,
    /// What each value does that the text is said not to show, a length of the badal or a sakt, read alone whether the relations allow it or not.
    pub unseen: Vec<Did>,
}
/// What a value of a choice does, chosen alone.
#[derive(Clone, Debug, Default)]
pub struct Did {
    pub choice: String,
    pub value: String,
    pub texts: Texts,
    /// Of a farsh: the value of its word's farsh line, for a way of the voice alone.
    pub feature: String,
    /// Something of some word is changed, if only a line.
    pub any: bool,
}
fn bare(choice: &str) -> &str {
    choice.split(['@', ':']).next().unwrap_or(choice)
}
impl Offer {
    fn fault(&self, check: &'static str, slot: Option<Slot>, choice: &str, what: String) -> Fault {
        let at = choice.split_once(['@', ':']).and_then(|c| Slot::parse(c.1));
        let slot = slot.or(at).or(self.lines.iter().find(|l| l.choice == choice).map(|l| l.slot)).unwrap_or(self.order[0]);
        Fault { check, slot, key: bare(choice).into(), under: self.under.clone(), what }
    }
    /// The texts a value changes near a word: of it and of the words beside it.
    fn near<'t>(&self, texts: &'t Texts, slot: Slot) -> Vec<Option<&'t Option<String>>> {
        let i = self.order.iter().position(|s| *s == slot).unwrap_or(0);
        self.order[i.saturating_sub(1)..self.order.len().min(i + 2)].iter().map(|s| texts.get(s)).collect()
    }
}

/// A value offered changes something; two texts of a farsh word are two readings; and at each word of a rule two values whose
/// letters differ ([`claims`]) are not written the same.
pub fn dead_choice(o: &Offer, out: &mut Vec<Fault>) {
    for (choice, ways) in &o.list {
        let farsh = o.lines.iter().find(|l| l.choice == *choice && l.key.is_none());
        let feature = farsh.map_or(String::new(), |l| l.chosen.clone());
        let default = Did { choice: choice.clone(), value: ways[0].clone(), feature, any: true, ..Did::default() };
        let all: Vec<&Did> = std::iter::once(&default).chain(o.reads.iter().filter(|d| d.choice == *choice)).collect();
        for d in all.iter().filter(|d| !d.any) {
            out.push(o.fault("dead_choice", None, choice, format!("{} changes nothing", d.value)));
        }
        for (n, a) in all.iter().enumerate() {
            for b in &all[n + 1..] {
                let one = |x: &str| format!("{} and {} are {x}", a.value, b.value);
                if choice.starts_with("farsh:") {
                    if (&a.texts, &a.feature) == (&b.texts, &b.feature) {
                        out.push(o.fault("dead_choice", None, choice, one("one reading")));
                    }
                    continue;
                }
                for l in o.lines.iter().filter(|l| l.choice == *choice) {
                    let look = |v: &str| {
                        l.key.zip(Val::parse(v)).map_or_else(Vec::new, |(k, v)| match k {
                            Key::HamzataynListed => {
                                vec![(At::Letter, if opens(v).len() > 1 { Look::Full } else { Look::NoHamzah })]
                            }
                            _ => claims(k, v, false),
                        })
                    };
                    let (x, y) = (look(&a.value), look(&b.value));
                    if !x.is_empty() && !y.is_empty() && x != y && o.near(&a.texts, l.slot) == o.near(&b.texts, l.slot) {
                        out.push(o.fault("dead_choice", Some(l.slot), choice, one("written the same")));
                    }
                }
            }
        }
    }
}

/// A value the lines say the text cannot show writes every word as the default does: a length with no sign in the text has none
/// at any of its places, and its sign is the page's to draw.
pub fn unseen_written(o: &Offer, out: &mut Vec<Fault>) {
    for d in &o.unseen {
        for slot in d.texts.keys() {
            let what = format!("{} writes the word otherwise, and the text is said not to show it", d.value);
            out.push(o.fault("unseen_written", Some(*slot), &d.choice, what));
        }
    }
}

/// No two keys offer one reading of a word: a value of each writes it, otherwise than by default, the same. A key that has
/// the other's length for a value of its own (`as_munfasil`) is no second key.
pub fn twice_offered(o: &Offer, out: &mut Vec<Fault>) {
    for slot in &o.order {
        let farsh = format!("farsh:{slot}");
        let lines: Vec<&Asks> = o.lines.iter().filter(|l| l.slot == *slot).collect();
        let of = |c: &str| c == farsh || lines.iter().any(|l| l.choice == c);
        let follows = |a: &str, b: &str| {
            let v = format!("as_{}", bare(b));
            lines.iter().any(|l| l.choice == a && l.ways.contains(&v))
        };
        let here: Vec<&Did> = o.reads.iter().filter(|d| d.texts.contains_key(slot) && of(&d.choice)).collect();
        for (n, x) in here.iter().enumerate() {
            for y in
                here[n + 1..].iter().filter(|y| y.choice != x.choice && o.near(&y.texts, *slot) == o.near(&x.texts, *slot))
            {
                if !follows(&x.choice, &y.choice) && !follows(&y.choice, &x.choice) {
                    let what = format!("{}={} is the reading of {}={}", y.choice, y.value, x.choice, x.value);
                    out.push(o.fault("twice_offered", Some(*slot), &y.choice, what));
                }
            }
        }
    }
}

/// A key offered has a line with its values; a line of two values or more is offered, but for
/// those tied to another key and those `hidden` of `keys.yaml` names.
pub fn choice_exact(o: &Offer, out: &mut Vec<Fault>) {
    for (choice, ways) in o.list.iter().filter(|(k, _)| !k.starts_with("farsh:") && *k != "waqf") {
        if !o.lines.iter().any(|l| l.choice == *choice && l.ways == *ways) {
            out.push(o.fault(
                "choice_exact",
                None,
                choice,
                format!("{choice} is offered with {ways:?}, and no line has them"),
            ));
        }
    }
    for l in &o.lines {
        if l.ways.len() > 1 && !o.list.contains_key(&l.choice) && !o.apart.contains(&l.choice) {
            out.push(o.fault(
                "choice_exact",
                Some(l.slot),
                &l.choice,
                format!("the line has {:?}, and {} is not offered", l.ways, l.choice),
            ));
        }
    }
}

/// The farsh words a row of `data/relations` ties to one another.
#[derive(Clone, Debug)]
pub struct Tie {
    pub row: String,
    /// The words, and the ways the rāwī is offered at each, the default first.
    pub words: Vec<(Slot, Vec<String>)>,
    /// The ways of them the row allows together.
    pub allowed: Vec<Vec<String>>,
    /// Those the engine reads: over the whole reading, which is what holds where they are on two pages; and in one passage.
    pub whole: Vec<Vec<String>>,
    pub passage: Vec<Vec<String>>,
}

/// The defaults of tied words stand together, every way offered at one stands with some way of the others, and of all their
/// combinations those the row allows are read and no other.
pub fn farsh_tie(t: &Tie, out: &mut Vec<Fault>) {
    let mut say = |slot, what| {
        out.push(Fault { check: "farsh_tie", slot, key: "farsh".into(), under: String::new(), what: format!("{}: {what}", t.row) })
    };
    let first: Vec<String> = t.words.iter().filter_map(|w| w.1.first().cloned()).collect();
    if !t.allowed.contains(&first) {
        say(t.words[0].0, format!("the defaults {} may not be read together", first.join(" + ")));
    }
    for (i, (slot, ways)) in t.words.iter().enumerate() {
        for w in ways.iter().filter(|w| !t.allowed.iter().any(|a| a.get(i) == Some(w))) {
            say(*slot, format!("{w} is offered and stands with nothing"));
        }
    }
    for ix in product(&t.words.iter().map(|w| w.1.len()).collect::<Vec<_>>()) {
        let now: Vec<String> = t.words.iter().zip(&ix).map(|(w, i)| w.1[*i].clone()).collect();
        for (read, over) in [(&t.whole, "the whole reading"), (&t.passage, "one passage")] {
            match (t.allowed.contains(&now), read.contains(&now)) {
                (true, false) => say(t.words[0].0, format!("{} is allowed, and refused in {over}", now.join(" + "))),
                (false, true) => say(t.words[0].0, format!("{} is not allowed, and read in {over}", now.join(" + "))),
                _ => {}
            }
        }
    }
}

// --- a word's text ---------------------------------------------------------------------------------------------------

/// Why a text is not the letters it was written from, if it is not. The letters' tags and the order of a cluster's marks are
/// not in it.
pub fn round_trip(text: &str, letters: &[Seg]) -> Option<String> {
    let w = match decode(text) {
        Ok(w) => w,
        Err(e) => return Some(format!("its text does not decode: {e:?}")),
    };
    if write::write(&w.segs, &w.end).as_deref() != Ok(text) {
        return Some("its text is written back otherwise".into());
    }
    // (an eased hamzah is drawn as a dot on its seat: of its own vowel and of where it stood no sign is left; and the sign
    // of a tilted letter stands where its fatḥah would)
    let bare = |s: &Seg| {
        let s = Seg { order: None, madd: false, ..s.untagged() };
        let s = if s.imala { Seg { vowel: None, ..s } } else { s };
        if s.tashil { Seg { vowel: None, hamzah: s.hamzah.map(|_| Hamzah::Above), ..s } } else { s }
    };
    let bare = |w: &[Seg]| w.iter().map(bare).collect::<Vec<_>>();
    let (a, b) = (bare(letters), bare(&w.segs));
    // (the maddah over a small letter that stands on a seat is one sign over both)
    let madd = |w: &[Seg]| w.iter().filter(|s| s.madd).count();
    if madd(letters) != madd(&w.segs) {
        return Some("its text has not the maddahs of its letters".into());
    }
    let n = a.iter().zip(&b).take_while(|(x, y)| x == y).count();
    (a != b).then(|| format!("its text is read as other letters than it was written from, from letter {}", n + 1))
}

/// The letters of a nūn's iẓhār that Abū Jaʿfar's value leaves as they are (`rules::idgham::next_class`).
const THROAT: &str = "هعح";
/// A letter left bare before another. The first two are merged with something of the letter left, so that the second has no
/// shaddah; the ḍād is the rasm's, under the ẓāʾ that is read (81:24:5, as KFGQPC's Bazzī, Qunbul and al-Dūrī write it).
const LEFT_BARE: [(char, char); 3] = [('ط', 'ت'), ('ق', 'ك'), ('ض', 'ظ')];

/// A letter that is read as a sākin of its own has a mark. What is no such letter, by the model's own words (`sound.rs`): a
/// madd letter, one merged into a doubled letter, one written and not read, an alif, a name of the opening letters. And a
/// sākin has none where the ḍabṭ says so by leaving it bare: a nūn hidden or merged, a mīm before bāʾ, [`LEFT_BARE`], and the
/// letter that has become a stopped word's last because the stop took its hamzah.
pub fn bare_letter(s: &Seen, i: usize) -> Option<String> {
    let w = &s.words[i][..];
    let last = last_sounding(w);
    // (the last of a sūrah is written for the basmalah after it, which is no word here)
    let next = s.words.get(i + 1).filter(|_| s.slots.get(i + 1).is_some_and(|x| x.surah() == s.slots[i].surah()));
    let hides_ghayn = s.lines.iter().any(|l| l.i == i && l.key == Key::Dabt && l.value == Val::IkhfaGhaynKha);
    let bare = |j: usize| {
        let x = &w[j];
        let marked = x.vowel.is_some() || x.sukun || x.shadda || x.silent.is_some() || x.madd || x.iqlab || x.sakt;
        let small = x.small.is_some() || w.get(j + 1).is_some_and(Seg::attached);
        let other = small || x.tatweel || x.wasl || x.tashil || x.imala || x.has(tag::FAWATIH);
        let alif = x.hamzah.is_none() && matches!(x.rasm, Some('ا' | 'ى'));
        !(marked || other || alif || unread(x) || merged(w, j) || long(w, j))
    };
    let j = (0..w.len()).filter(|j| bare(*j)).find(|j| {
        let at_end = last == Some(*j);
        let after = if at_end { next.and_then(|w| w.first()) } else { sound::after(w, *j).next() };
        let Some(n) = after else { return !at_end || next.is_some() };
        let throat = n.hamzah.is_some() || n.wasl || among(n, THROAT) || (among(n, "غخ") && !hides_ghayn);
        let hidden = match w[*j].rasm {
            Some('ن') => !throat,
            Some('م') => is(n, 'ب'),
            Some(c) => LEFT_BARE.iter().any(|p| *p == (c, n.rasm.unwrap_or_default())),
            None => false,
        };
        // (of a stop form: the letter that is the last now stood before the hamzah, or is its seat)
        let took = at_end
            && s.stop == Some(i)
            && s.before.as_ref().is_some_and(|b| last_sounding(b).is_some_and(|k| b[k].hamzah.is_some()));
        !(hidden || took || (at_end && n.shadda))
    })?;
    Some(format!("letter {} of {} is a sākin with no mark", j + 1, write::bare(w).unwrap_or_default()))
}
/// A madd letter, also one whose vowel is on a letter `sound::madd_letter` does not look back to: the seat of a hamzah that
/// went, hamzat al-waṣl, an eased hamzah, which is written with no vowel.
fn long(w: &[Seg], j: usize) -> bool {
    let of = |v: Option<Vowel>| matches!((w[j].rasm, v), (Some('و'), Some(Vowel::U)) | (Some('ي'), Some(Vowel::I)));
    madd_letter(w, j)
        || (matches!(w[j].rasm, Some('و' | 'ي')) && w[j].hamzah.is_none())
            && w[..j].iter().rev().find(|s| !unread(s) && !(s.attached() && s.vowel.is_none())).is_some_and(|p| {
                p.wasl || p.tashil || of(p.vowel)
            })
}

/// The marks that are on no letter of the words read.
pub fn marks_off(words: &[Word], out: &mut Vec<(Slot, String, String)>) {
    let mut len: HashMap<Slot, usize> = HashMap::default();
    for w in words {
        for r in &w.rules {
            for m in &r.at {
                let of = |w: &Word| w.text.as_deref().map_or(0, |t| text::clusters(t).len());
                let n = *len.entry(m.slot).or_insert_with(|| words.iter().find(|x| x.slot == m.slot).map_or(0, of));
                if let Some(c) = m.clusters.iter().find(|c| **c >= n) {
                    out.push((w.slot, r.cat.to_owned(), format!("a mark on letter {} of {}, which has {n}", c + 1, m.slot)));
                }
            }
        }
    }
}

/// Where a word differs with only the words beside it: its text, or its lines with their values.
pub fn neighbours_only(whole: &Word, near: &Word) -> Option<String> {
    let lines = |w: &Word| w.rules.iter().map(|r| format!("{}={}", r.cat, r.chosen)).collect::<Vec<_>>();
    if whole.text != near.text {
        return Some("another text with only the words beside it".into());
    }
    let (a, b) = (lines(whole), lines(near));
    (a != b).then(|| format!("lines {a:?}, and with only the words beside it {b:?}"))
}

// --- a word's writing against every other's ----------------------------------------------------------------------------

/// A text a word has in a reading, and under what it was first read so.
#[derive(Clone)]
pub struct Written {
    pub rawi: Rawi,
    pub slot: Slot,
    pub under: String,
    pub text: String,
}

/// The readings `checks/kfgqpc.py` holds to KFGQPC's texts (`FILES`), read on: of a stop they print nothing.
const HELD: &str = "hafs shuba warsh qalun bazzi qunbul duri_abuamr susi";

/// What stands for a letter that has no writing of its own.
const ANY: char = 'x';
/// The letters that are more than one consonant: seats, hamzahs, vowel letters, the kashida, tāʾ marbūṭah.
const OWN: &str = "اوىيأإؤئءةـٱۥۦ";

/// A letter's signs: the letter if it is of [`OWN`], its marks by code point ([`mark_order`] holds their order), and whether it
/// ends its word.
type Signs = (Cl, bool);
fn signs(text: &str) -> impl Iterator<Item = Signs> {
    let cls = text::letters(text);
    let n = cls.len();
    cls.into_iter().enumerate().map(move |(i, c)| {
        let b = if OWN.contains(c.b()) { c.b() } else { ANY };
        let mut marks = c.marks().to_vec();
        marks.sort_unstable();
        (marks.iter().fold(Cl::new(b), |k, m| k.with(*m)), i + 1 == n)
    })
}
fn point(c: char) -> String {
    format!("U+{:04X}", c as u32)
}
/// `U+0649 U+064E end`; `letter U+0651 U+065E`.
fn said_signs((c, end): &Signs) -> String {
    let base = if c.b() == ANY { "letter".into() } else { point(c.b()) };
    let end = end.then(|| "end".into());
    std::iter::once(base).chain(c.marks().iter().map(|m| point(*m))).chain(end).collect::<Vec<_>>().join(" ")
}
/// It is a key [`said_signs`] or [`mark_order`] writes.
fn is_signs(key: &str) -> bool {
    let hex = |w: &str| w.strip_prefix("U+").is_some_and(|h| h.len() == 4 && u32::from_str_radix(h, 16).is_ok());
    let words: Vec<&str> = key.split(' ').collect();
    !key.is_empty() && words.iter().enumerate().all(|(i, w)| hex(w) || (i == 0 && *w == "letter") || (i > 0 && *w == "end"))
}

/// Each two marks of a letter as they follow one another. Not the dot over a small alif that is itself the eased hamzah, on
/// the letter before it (KFGQPC's Qālūn writes 6:40:2 so): that dot is the small letter's, and has no order with it.
fn pairs(text: &str) -> Vec<(char, char)> {
    let mut out = vec![];
    for c in text::letters(text) {
        for (i, a) in c.marks().iter().enumerate() {
            let own = |b: &char| !OWN.contains(c.b()) && (*a, *b) == (text::DAGGER, text::TASHIL);
            out.extend(c.marks()[i + 1..].iter().filter(|b| !own(b)).map(|b| (*a, *b)));
        }
    }
    out
}

fn union<T: Eq + std::hash::Hash>(a: HashSet<T>, b: HashSet<T>) -> HashSet<T> {
    let (mut a, b) = if a.len() < b.len() { (b, a) } else { (a, b) };
    a.extend(b);
    a
}

/// Of two marks on a letter, one order is written: of two, the one fewer words have is the fault (both, where as many do).
pub fn mark_order(rows: &[Vec<Written>]) -> Vec<(Rawi, Fault)> {
    type At = HashSet<(Slot, (char, char))>;
    let of = |row: &Vec<Written>| -> At { row.iter().flat_map(|x| pairs(&x.text).into_iter().map(|p| (x.slot, p))).collect() };
    let at = rows.par_iter().map(of).reduce(HashSet::default, union);
    let mut n: HashMap<(char, char), usize> = HashMap::default();
    at.iter().for_each(|x| *n.entry(x.1).or_default() += 1);
    let bad = |p: &(char, char)| n.get(&(p.1, p.0)).is_some_and(|other| n[p] <= *other && p.0 != p.1);
    faults(rows, MARK_ORDER, |x| {
        let of: BTreeSet<(char, char)> = pairs(&x.text).into_iter().filter(|p| bad(p)).collect();
        of.into_iter()
            .map(|p| (format!("{} {}", point(p.0), point(p.1)), format!("in {} words the other way", n[&(p.1, p.0)])))
            .collect()
    })
}

/// The faults of one of [`ACROSS`]: `of` says a text's keys and what is wrong.
fn faults(
    rows: &[Vec<Written>],
    check: &'static str,
    of: impl Fn(&Written) -> Vec<(String, String)> + Sync,
) -> Vec<(Rawi, Fault)> {
    let one = |x: &Written| {
        let f = |(key, what)| (x.rawi, Fault { check, slot: x.slot, key, under: x.under.clone(), what });
        of(x).into_iter().map(f).collect::<Vec<_>>()
    };
    rows.par_iter().flat_map_iter(|row| row.iter().flat_map(one)).collect()
}

/// A letter's signs are some that a reading of [`HELD`] writes, or of `proper`; and each of those readings writes each of
/// these.
pub fn signs_known(rows: &[Vec<Written>], proper: &[Proper]) -> Vec<(Rawi, Fault)> {
    let held = Ruwat::named(HELD).expect("readings");
    let stopped = |under: &str| under == "end" || under.starts_with("stop");
    let read_on = |x: &&Written| held.has(x.rawi) && !stopped(&x.under);
    let of = |row: &Vec<Written>| row.iter().filter(read_on).flat_map(|x| signs(&x.text)).collect::<HashSet<Signs>>();
    let known: HashSet<Signs> = rows.par_iter().map(of).reduce(HashSet::default, union);
    let slots = |p: &Proper| p.at.iter().map(|s| Slot::parse(s).expect("a slot")).collect::<Vec<_>>();
    let proper: Vec<(&Proper, Ruwat, Vec<Slot>)> =
        proper.iter().map(|p| (p, Ruwat::named(p.who).expect("readings"), slots(p))).collect();
    let mut out = faults(rows, SIGNS_KNOWN, |x| {
        let new: BTreeSet<String> = signs(&x.text).filter(|s| !known.contains(s)).map(|s| said_signs(&s)).collect();
        new.into_iter().map(|k| (k, format!("{} has a letter with signs no held reading writes", x.text))).collect()
    });
    let mut used: HashSet<(Rawi, usize, String)> = HashSet::default();
    out.retain(|(r, f)| {
        let of = |(p, who, at): &&(&Proper, Ruwat, Vec<Slot>)| {
            p.signs.contains(&&*f.key) && who.has(*r) && (p.more || at.contains(&f.slot)) && (!p.stop || stopped(&f.under))
        };
        let Some(n) = proper.iter().position(|p| of(&p)) else { return true };
        used.insert((*r, n, f.key.clone()));
        false
    });
    for (n, (p, who, at)) in proper.iter().enumerate() {
        for (r, k) in who.iter().filter(|r| r.parent().is_none()).flat_map(|r| p.signs.iter().map(move |k| (r, k))) {
            if !used.contains(&(r, n, k.to_string())) {
                let what = "proper to the reading (`PROPER`), and it does not write them".into();
                out.push((r, Fault { check: SIGNS_KNOWN, slot: at[0], key: k.to_string(), under: String::new(), what }));
            }
        }
    }
    out
}

// --- a row read ------------------------------------------------------------------------------------------------------

/// One rāwī's sūrah, looked at as it is read.
struct Row<'e> {
    e: &'e Engine,
    rawi: Rawi,
    out: Vec<Fault>,
    /// By word: its text and its lines, by default; of a word read so again nothing new is said.
    default: HashMap<Slot, (Option<String>, Vec<(&'e str, &'e str)>)>,
    offer: Offer,
    texts: HashSet<(Slot, String)>,
    written: Vec<Written>,
    /// What [`Line::about`] and the values' own are, by the word before the rules: the places of letters.
    about: HashMap<(Key, Slot, Vec<Seg>), About>,
}
type About = (Vec<usize>, Vec<(Val, Vec<usize>)>);

fn read_as<'e>(w: &Word<'e>) -> Vec<(&'e str, &'e str)> {
    w.rules.iter().map(|r| (r.cat, r.chosen)).collect()
}
fn said(c: &Chosen) -> String {
    c.iter().map(|(k, v)| format!("{k}={v}")).collect::<Vec<_>>().join(" ")
}

/// What a line says under a choice: one of its own values, and of the choice's own key the value chosen.
pub fn choice_said(lines: &[Asks], choice: &Chosen, under: &str, out: &mut Vec<Fault>) {
    let mut bad = |l: &Asks, what| {
        out.push(Fault { check: "choice_exact", slot: l.slot, key: bare(&l.choice).into(), under: under.into(), what })
    };
    for l in lines.iter().filter(|l| l.key.is_some()) {
        if !l.ways.contains(&l.chosen) {
            bad(l, format!("the line says {}, none of its {:?}", l.chosen, l.ways));
        }
        if let Some(v) = choice.get(&l.choice).filter(|v| **v != l.chosen) {
            bad(l, format!("the line says {}, and {v} is chosen", l.chosen));
        }
    }
}

impl<'e> Row<'e> {
    /// The hamzahs of a listed word that the values of the twenty at its place change, and the letters each value does.
    fn about(&mut self, c: &Choices, a: &Asked) -> Res<About> {
        let (slot, word) = (c.span.all[a.i], c.span.word(a.i)?);
        let key = (a.key, slot, word);
        if let Some(x) = self.about.get(&key) {
            return Ok(x.clone());
        }
        let word = &key.2;
        let rule = RULES.iter().flat_map(|r| r.iter()).find(|r| r.name == a.rule).ok_or("a rule of no name")?;
        let values = self.e.st.of_twenty(a.key, slot, a.tags)?;
        let numbered: Vec<Seg> = word.iter().zip(1..).map(|(s, n)| Seg { id: Id(n), ..*s }).collect();
        let mut by = vec![];
        for v in values {
            let words = vec![seg::Word::new(numbered.clone())];
            let mut p = Passage {
                words,
                stops: vec![],
                ras_ay: Tags::NONE,
                ha_tanith: false,
                rasm: vec![],
                form: String::new(),
                join: vec![],
            };
            (rule.act)(&mut Ctx { e: self.e, p: &mut p, i: 0 }, Site::new(a.key, 0), v);
            let same = |s: &Seg| place(&p.words[0], s.id).is_some_and(|j| p.words[0][j].untagged() == s.untagged());
            by.push((v, (0..numbered.len()).filter(|j| !same(&numbered[*j])).collect::<Vec<_>>()));
        }
        let all: BTreeSet<usize> =
            by.iter().flat_map(|x| x.1.iter().copied()).filter(|j| word[*j].hamzah.is_some()).collect();
        let found = (all.into_iter().collect(), by);
        self.about.insert(key, found.clone());
        Ok(found)
    }

    /// The lines of some words (`of`, by place), as the reading's words have them. `gone`: those a stop on the last does not
    /// list.
    fn lines(
        &mut self,
        c: &Choices,
        r: &Resolved,
        words: &[Word],
        of: &dyn Fn(usize) -> bool,
        gone: &Unread,
    ) -> Res<Vec<Line>> {
        let mut out = vec![];
        let mut n = vec![0; words.len()];
        for k in c.recorded(r) {
            let a = &r.ran.asked[k];
            let at = n[a.i];
            n[a.i] += 1;
            if !of(a.i) {
                continue;
            }
            let Some(value) = Val::parse(words[a.i].rules[at].chosen) else { continue };
            let last = words[a.i].stop;
            let before = words.get(a.i + 1).is_some_and(|w| w.stop);
            let mut l = Line {
                i: a.i,
                word: a.word,
                key: a.key,
                value,
                letter: a.letter,
                about: vec![],
                own: vec![],
                gone: (last && gone.takes(at, words[a.i].rules[at].cat))
                    || (before && gone.before.contains(&at)),
            };
            if matches!(a.key, Key::HamzMufradListed | Key::NaqlListed | Key::HadhfDamm) {
                let first = r.ran.first[a.i];
                let (all, by) = self.about(c, a)?;
                let id = |j: &usize| Id(first + *j as u32);
                l.about = all.iter().map(id).collect();
                let own = by.iter().find(|x| x.0 == value).map_or(&[][..], |x| &x.1);
                let word = c.span.word(a.i)?;
                let is = |j: &&usize| value == Val::HamzSakinaForWaw || word[**j].hamzah.is_some();
                l.own = own.iter().filter(is).map(id).collect();
                if l.own.is_empty() {
                    l.own = l.about.clone();
                }
            } else if a.key == Key::SaktAl {
                let lam = article_lam(&c.span.word(a.i)?).map_or(a.letter.0, |j| r.ran.first[a.i] + j as u32);
                l.about = vec![Id(lam + 1)];
            }
            out.push(l);
        }
        Ok(out)
    }

    fn look(&mut self, c: &Choices<'e>, under: Under, r: &Resolved, words: &[Word<'e>]) -> Res<()> {
        let name = match under {
            Under::Read => String::new(),
            Under::End => "end".into(),
            Under::Switch(x) => said(x),
            Under::Stop(None) => "stop".into(),
            Under::Stop(Some(l)) => format!("stop {l}"),
        };
        let first = matches!(under, Under::Read);
        if first {
            self.default = words.iter().map(|w| (w.slot, (w.text.clone(), read_as(w)))).collect();
        }
        if let Under::Switch(x) = under {
            let keys: Vec<ChoiceKey> = x.keys().filter_map(|k| ChoiceKey::parse(k)).collect();
            choice_said(&asks(c, words, r, &|a| keys.contains(&a.answer.key)), x, &name, &mut self.out);
        }
        let n = words.len();
        let stopped = words.last().is_some_and(|w| w.stop);
        // (a word read as by default has the letters it had)
        let new = |i: usize| {
            first
                || words[i].stop
                || self.default.get(&words[i].slot).is_none_or(|d| d.0 != words[i].text || d.1 != read_as(&words[i]))
        };
        // (and the stop form may take its first hamzah from the word before)
        let before = |i: usize| stopped && i + 2 == n;
        let new: Vec<bool> = (0..n).map(|i| new(i) || before(i)).collect();
        if n == 0 || !new.contains(&true) {
            return Ok(());
        }
        let gone = if stopped { hamzah_rules(c, r)? } else { Unread::default() };
        let lines = self.lines(c, r, words, &|i| new[i], &gone)?;
        let mut drawn = Cow::Borrowed(&r.ran.p.words[..]);
        let mut before = None;
        if stopped {
            let last = &mut drawn.to_mut()[n - 1];
            let was = std::mem::replace(last, c.stopped(r)?).segs;
            if matches!(r.waqf, Some((_, Stop::Rasm(_)))) {
                known_again(&was, last);
            }
            before = Some(was);
            if let Some(w) = c.before_stopped(r) {
                drawn.to_mut()[n - 2] = w;
            }
        }
        let mut unlisted = vec![];
        if first {
            let listed: HashSet<usize> = c.recorded(r).into_iter().collect();
            // (a letter another line of the word marks is spoken of)
            let marked = |a: &Asked| {
                a.marks.iter().filter(|m| m.0 == a.i).filter_map(|m| m.1.map(|id| (a.i, id.0))).collect::<Vec<_>>()
            };
            let spoken: HashSet<(usize, u32)> = listed.iter().flat_map(|k| marked(&r.ran.asked[*k])).collect();
            for (_, a) in r.ran.asked.iter().enumerate().filter(|(k, a)| !listed.contains(k) && a.i < n) {
                let ids: Vec<Id> = a
                    .marks
                    .iter()
                    .filter(|m| m.0 == a.i)
                    .filter_map(|m| m.1)
                    .filter(|id| !spoken.contains(&(a.i, id.0)))
                    .collect();
                if !ids.is_empty() {
                    unlisted.push((a.i, a.key, ids));
                }
            }
        }
        let seen = Seen {
            under: name.clone(),
            slots: &c.span.all,
            words: drawn,
            first: &r.ran.first,
            lines,
            unlisted,
            stop: words.iter().position(|w| w.stop),
            before,
        };
        if let (Some(i), Some(before)) = (seen.stop, &seen.before) {
            self.length(&seen, i, before, &words[i], r.waqf.as_ref().map(|w| &*w.0))?;
        }
        if let (Some(i), Some(what)) = (seen.stop, stop_imala(&seen)) {
            self.out.push(Fault { check: "stop_imala", slot: words[i].slot, key: String::new(), under: name.clone(), what });
        }
        if let (Some(i), Some(vowel)) = (seen.stop.filter(|i| *i > 0), r.opening_naql()) {
            if let Some(what) = stop_naql(&r.ran.p.words[i - 1], &seen.words[i - 1], vowel) {
                self.out.push(Fault { check: "stop_naql", slot: words[i - 1].slot, key: String::new(), under: name.clone(), what });
            }
        }
        line_says_drawn(&seen, &mut self.out);
        lost_line(&seen, &mut self.out);
        choice_said(&asks(c, words, r, &|a| new[a.i]), &Chosen::new(), &name, &mut self.out);
        for (i, w) in words.iter().enumerate().filter(|(i, _)| new[*i]) {
            let Some(t) = &w.text else { continue };
            if !self.texts.insert((w.slot, t.clone())) {
                continue;
            }
            for (check, what) in [("round_trip", round_trip(t, &seen.words[i])), ("bare_letter", bare_letter(&seen, i))] {
                if let Some(what) = what {
                    self.out.push(Fault { check, slot: w.slot, key: String::new(), under: name.clone(), what });
                }
            }
            self.written.push(Written { rawi: self.rawi, slot: w.slot, under: name.clone(), text: t.clone() });
        }
        let mut off = vec![];
        marks_off(words, &mut off);
        self.out.extend(off.into_iter().map(|(slot, key, what)| Fault {
            check: "round_trip",
            slot,
            key,
            under: name.clone(),
            what,
        }));
        Ok(())
    }

    /// [`stop_length`] of the word stopped on, the `i`th, `before` its form.
    fn length(&mut self, s: &Seen, i: usize, before: &[Seg], w: &Word, form: Option<&str>) -> Res<()> {
        let Some(text) = &w.text else { return Ok(()) };
        let own: Vec<&Line> = s.lines.iter().filter(|l| l.i == i).collect();
        let listed: Vec<(&str, &str)> =
            own.iter().zip(&w.rules).filter(|(l, _)| !l.gone).map(|(_, r)| (r.cat, r.chosen)).collect();
        let inner = |l: &&&Line| hamzahs(s, l).iter().any(|id| place(before, *id).is_some_and(|j| before[j].hamzah.is_some()));
        let joined = |k: Key| own.iter().find(|l| l.key == k).map(|l| l.value);
        let length = match joined(Key::Muttasil).or(own.iter().filter(inner).find(|l| l.key == Key::Munfasil).map(|l| l.value)) {
            Some(v) => v,
            None => self.e.st.first(self.rawi, Key::Muttasil)?,
        };
        let parted = own.iter().any(|l| l.key == Key::Munfasil && !inner(&l));
        let of = Stopped { form, parted, length: Some(length.name()) };
        if let Some(what) = stop_length(text, &listed, &of, before.iter().any(|x| x.has(tag::BADAL_LISTED))) {
            let (check, under) = ("stop_length", s.under.clone());
            self.out.push(Fault { check, slot: w.slot, key: Key::Waqf.name().into(), under, what });
        }
        Ok(())
    }

    /// What a passage offers with the lines of its default reading, and no choice read yet.
    fn offer(c: &Choices<'e>, words: &[Word<'e>], r: &Resolved, under: String) -> Res<Offer> {
        let mut list: BTreeMap<String, Vec<String>> =
            c.list().into_iter().map(|(k, v)| (k, v.into_keys().collect())).collect();
        // (read on into, the first word of the next passage has its choices listed too: they are held there)
        let here: HashSet<ChoiceKey> =
            c.sites.iter().map(|s| &c.ran.asked[*s]).filter(|a| a.i < words.len()).map(|a| a.answer.key).collect();
        for k in c.offered.0.keys().filter(|k| !here.contains(*k)) {
            list.remove(&k.to_string());
        }
        let mut apart: BTreeSet<String> = c.hidden().iter().map(ChoiceKey::to_string).collect();
        apart.extend(c.tied.keys().map(ChoiceKey::to_string));
        let mut lines = asks(c, words, r, &|_| true);
        for w in words {
            for l in w.rules.iter().filter(|l| l.cat == FARSH_FEATURE) {
                let ways = l.wujuh.iter().map(|w| w.0.clone()).collect();
                lines.push(Asks {
                    slot: w.slot,
                    key: None,
                    choice: format!("farsh:{}", w.slot),
                    ways,
                    chosen: l.chosen.into(),
                });
            }
        }
        let did = |(k, v, texts): (ChoiceKey, Val, Vec<(Slot, String)>)| Did {
            choice: k.to_string(),
            value: v.name().into(),
            any: !texts.is_empty(),
            texts: texts.into_iter().map(|(s, t)| (s, Some(t))).collect(),
            feature: String::new(),
        };
        let unseen = c.unseen_written()?.into_iter().map(did).collect();
        Ok(Offer { under, order: words.iter().map(|w| w.slot).collect(), list, apart, lines, reads: vec![], unseen })
    }

    fn offered(&mut self, o: &Offer) {
        dead_choice(o, &mut self.out);
        twice_offered(o, &mut self.out);
        unseen_written(o, &mut self.out);
        choice_exact(o, &mut self.out);
    }

    /// The choices left at a farsh word once its other text is chosen.
    fn within(&mut self, slot: Slot, text: &str) -> Res<()> {
        let part = Chosen::from([(format!("farsh:{slot}"), text.to_owned())]);
        let c = self.e.choices(self.rawi, Ref::ayah(slot.surah(), slot.ayah()), Some(false), &part, false)?;
        let mut asked: Vec<String> = c
            .sites
            .iter()
            .map(|s| &c.ran.asked[*s])
            .filter(|a| c.span.all[a.i] == slot)
            .map(|a| a.answer.key.to_string())
            .collect();
        asked.dedup();
        let Ok(r) = c.resolve(&part, false) else { return Ok(()) };
        let words = c.words(&r, false)?;
        let mut o = Row::offer(&c, &words, &r, said(&part))?;
        o.list.retain(|k, v| asked.contains(k) && v.len() > 1);
        o.lines.retain(|l| l.slot == slot && l.key.is_some());
        o.unseen.iter_mut().for_each(|d| d.texts.retain(|s, _| *s == slot));
        for (k, ways) in &o.list {
            for v in &ways[1..] {
                let mut with = part.clone();
                with.insert(k.clone(), v.clone());
                let Ok(ws) = c.read(&with, false) else { continue };
                let texts = changed(&words, &ws);
                o.reads.push(Did { choice: k.clone(), value: v.clone(), texts, feature: String::new(), any: ws != words });
            }
        }
        self.offered(&o);
        Ok(())
    }

    /// No two names of a stop's forms are one reading: the same letters, stop mode and length.
    fn names(&mut self, c: &Choices) -> Res<()> {
        let Some(w) = c.ran.p.words.get(c.span.len() - 1).filter(|_| c.forms.len() > 1) else { return Ok(()) };
        let mut by: Vec<(Vec<Seg>, Vec<(Option<waqf::Mode>, Option<waqf::Length>)>, &str)> = vec![];
        for (l, f) in &c.forms {
            let Stop::Hamzah(combo) = f else { continue };
            let segs: Vec<Seg> = waqf::apply(w, combo).iter().map(|s| s.untagged()).collect();
            let how: Vec<_> = combo.iter().map(|(_, d)| (d.mode, d.length)).collect();
            if let Some(o) = by.iter().find(|o| o.0 == segs && o.1 == how) {
                let what = format!("the stops {} and {l} are one reading", o.2);
                let slot = c.span.all[c.span.len() - 1];
                self.out.push(Fault { check: "dead_choice", slot, key: "waqf".into(), under: "stop".into(), what });
            }
            by.push((segs, how, l));
        }
        Ok(())
    }

    /// The rows over farsh words alone whose first word is of the sūrah, enforced or not. (A row with a key too, Khallād's of
    /// 1:6:2, is held by the packs' proof and the tests.)
    fn ties(&mut self, sura: u32) -> Res<()> {
        let rel = &self.e.relations;
        for row in rel.named(self.rawi).filter(|x| x.over.iter().all(|p| p.farsh.is_some())) {
            let slots: Vec<Slot> = row.farsh().collect();
            if slots.first().is_none_or(|s| s.surah() != sura) {
                continue;
            }
            let ways = |s: &Slot| self.e.groups(self.rawi, *s).iter().map(|g| g.key()).collect::<Vec<_>>();
            let words: Vec<(Slot, Vec<String>)> = slots.iter().map(|s| (*s, ways(s))).collect();
            let (a, b) = (slots.iter().min().unwrap(), slots.iter().max().unwrap());
            let (mut whole, mut passage) = (vec![], vec![]);
            for ix in product(&words.iter().map(|w| w.1.len()).collect::<Vec<_>>()) {
                let now: Vec<String> = words.iter().zip(&ix).map(|(w, i)| w.1[*i].clone()).collect();
                let read: FarshRead = slots.iter().copied().zip(now.iter().cloned()).collect();
                let refused = rel.check(self.rawi, &Selection::default(), &read, Scope::Reading, &Offered::default(), None);
                if refused.iter().all(|x| x.row != row.id) {
                    whole.push(now.clone());
                }
                let choice: Chosen = slots.iter().map(|s| farsh_key(*s)).zip(now.iter().cloned()).collect();
                match self.e.choices(self.rawi, Ref::words(*a, *b), Some(false), &choice, false)?.read(&choice, false) {
                    Ok(_) => passage.push(now),
                    Err(e) if e.is_refusal() => {}
                    Err(e) => return Err(e.into()),
                }
            }
            farsh_tie(&Tie { row: row.id.clone(), words, allowed: row.allowed.clone(), whole, passage }, &mut self.out);
        }
        Ok(())
    }

    /// Every word read with the one before it and the one after.
    fn context(&mut self, whole: &[Word<'e>]) -> Res<()> {
        for i in 1..whole.len().saturating_sub(1) {
            let at = Ref::words(whole[i - 1].slot, whole[i + 1].slot);
            let near = self.e.choices(self.rawi, at, Some(false), &Chosen::new(), false)?.read(&Chosen::new(), false)?;
            if let Some(what) = near.get(1).and_then(|w| neighbours_only(&whole[i], w)) {
                self.out.push(Fault {
                    check: "neighbours_only",
                    slot: whole[i].slot,
                    key: String::new(),
                    under: String::new(),
                    what,
                });
            }
        }
        Ok(())
    }
}

/// The words of a reading whose text is not the first's.
fn changed(a: &[Word], b: &[Word]) -> Texts {
    let was: HashMap<Slot, &Option<String>> = a.iter().map(|w| (w.slot, &w.text)).collect();
    b.iter().filter(|w| was.get(&w.slot) != Some(&&w.text)).map(|w| (w.slot, w.text.clone())).collect()
}

/// A stop the books state for the word is written of new letters: each that stands where one of the word stood is that one.
fn known_again(was: &[Seg], now: &mut [Seg]) {
    let of = |w: &[Seg]| {
        w.iter().map(|s| if s.hamzah.is_some() || s.tashil { None } else { Some((s.rasm, s.small)) }).collect::<Vec<_>>()
    };
    for o in diff::opcodes(&of(was), &of(now)).iter().filter(|o| o.tag == diff::Tag::Equal) {
        for (a, b) in (o.a1..o.a2).zip(o.b1..) {
            now[b].id = was[a].id;
        }
    }
}

/// The lines of some words as a choice has them.
fn asks(c: &Choices, words: &[Word], r: &Resolved, of: &dyn Fn(&Asked) -> bool) -> Vec<Asks> {
    let ways = |r: &crate::words::Rule| r.wujuh.iter().map(|w| w.0.clone()).collect::<Vec<_>>();
    let mut n = vec![0; words.len()];
    let mut lines = vec![];
    for k in c.recorded(r) {
        let a = &r.ran.asked[k];
        let at = n[a.i];
        n[a.i] += 1;
        if of(a) {
            let l = &words[a.i].rules[at];
            let choice = a.answer.key.to_string();
            lines.push(Asks { slot: words[a.i].slot, key: Some(a.key), choice, ways: ways(l), chosen: l.chosen.into() });
        }
    }
    lines
}

struct Looking<'e> {
    row: Row<'e>,
    failed: Option<String>,
}
impl<'e> Watch<'e> for Looking<'e> {
    fn see(&mut self, c: &Choices<'e>, under: Under, r: &Resolved, words: &[Word<'e>]) {
        if matches!(under, Under::Read) {
            match Row::offer(c, words, r, String::new()) {
                Ok(o) => self.row.offer = o,
                Err(e) => drop(self.failed.get_or_insert(e)),
            }
        }
        if let Err(e) = self.row.look(c, under, r, words) {
            self.failed.get_or_insert(e);
        }
    }
    fn looks_at(&mut self, c: &Choices<'e>) -> Res<bool> {
        let is = audited_stop(&c.span)?;
        if is {
            self.row.names(c)?;
        }
        Ok(is)
    }
}

/// What is found in a rāwī's sūrah, and every text its words have.
pub type Found = (Vec<Fault>, Vec<Written>);

pub fn row(e: &Engine, rawi: Rawi, sura: u32) -> Res<Found> {
    read(e, rawi, sura, true)?.1
}

/// The sūrah as the record has it, and what is found in it: an error of the audit's own leaves the capture.
pub fn capture(e: &Engine, rawi: Rawi, sura: u32) -> Res<(Capture<'_>, Res<Found>)> {
    let ((c, plain), found) = read(e, rawi, sura, false)?;
    Ok((c.whole(&plain), found))
}

type Read<'e> = (Capture<'e>, Vec<Word<'e>>);

/// `alone`: for the audit and no record.
fn read(e: &Engine, rawi: Rawi, sura: u32, alone: bool) -> Res<(Read<'_>, Res<Found>)> {
    let (default, texts, about, offer) = Default::default();
    let row = Row { e, rawi, out: vec![], default, offer, texts, written: vec![], about };
    let mut l = Looking { row, failed: None };
    let (c, plain) = capture_seen(e, rawi, sura, alone, &mut l)?;
    let found = match l.failed {
        Some(e) => Err(format!("{} {sura}: {e}", rawi.name())),
        None => rest(l.row, sura, &c, &plain),
    };
    Ok(((c, plain), found))
}

/// What is found once the sūrah was read.
fn rest<'e>(mut row: Row<'e>, sura: u32, c: &Capture<'e>, plain: &[Word<'e>]) -> Res<Found> {
    let mut o = std::mem::take(&mut row.offer);
    for s in c.switches.iter().filter(|s| s.choice.len() == 1) {
        let (k, v) = s.choice.first().expect("a switch is of a key");
        let crate::record::Read::Words(ws) = &s.read else { continue };
        let was = |w: &&Word| row.default.get(&w.slot).map(|d| &d.0) != Some(&w.text);
        let texts = ws.values().filter(was).map(|w| (w.slot, w.text.clone())).collect();
        let slot = k.strip_prefix("farsh:").and_then(Slot::parse);
        let line = |w: &Word| w.rules.iter().find(|l| l.cat == FARSH_FEATURE).map(|l| l.chosen.to_string());
        let feature = slot.and_then(|s| ws.get(&s)).and_then(line).unwrap_or_default();
        o.reads.push(Did { choice: k.clone(), value: v.clone(), texts, feature, any: !ws.is_empty() });
        if let Some(slot) = slot {
            row.within(slot, v)?;
        }
    }
    row.offered(&o);
    row.ties(sura)?;
    row.context(plain)?;
    Ok((row.out, row.written))
}

/// The faults of rāwī and sūrah, by rāwī, in the order of the rows.
pub fn find(e: &Engine, rows: &[(Rawi, u32)]) -> Res<Vec<(Rawi, Fault)>> {
    let len = |s: u32| e.d.spine.iter().filter(|w| w.slot.surah() == s).count();
    let mut order: Vec<usize> = (0..rows.len()).collect();
    order.sort_by_cached_key(|i| std::cmp::Reverse(len(rows[*i].1)));
    let mut all: Vec<(usize, Found)> =
        order.into_par_iter().with_max_len(1).map(|i| row(e, rows[i].0, rows[i].1).map(|f| (i, f))).collect::<Res<_>>()?;
    all.sort_by_key(|x| x.0);
    Ok(together(rows, all.into_iter().map(|x| x.1)))
}

/// The faults of the rows, each read, with those that are held across every reading.
pub fn together(rows: &[(Rawi, u32)], all: impl Iterator<Item = Found>) -> Vec<(Rawi, Fault)> {
    let (mut out, mut written) = (vec![], vec![]);
    for (row, (found, texts)) in rows.iter().zip(all) {
        out.extend(found.into_iter().map(|f| (row.0, f)));
        written.push(texts);
    }
    if every(rows) {
        out.extend(mark_order(&written));
        out.extend(signs_known(&written, PROPER));
    }
    out
}

/// Every sūrah of the twenty is there.
pub fn every(rows: &[(Rawi, u32)]) -> bool {
    let rows: HashSet<(Rawi, u32)> = rows.iter().copied().collect();
    Rawi::twenty().all(|r| (1..=114).all(|s| rows.contains(&(r, s))))
}

// --- what is known ----------------------------------------------------------------------------------------------------

/// `data/audit_open.yaml`: the faults that are found and not yet mended, in groups of one cause.
#[derive(Clone, Debug, Deserialize)]
#[serde(transparent)]
pub struct Register(Vec<Known>);

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Known {
    check: String,
    /// The rule or choice of the faults, or their signs; none for `round_trip`'s, `neighbours_only`'s and `bare_letter`'s.
    #[serde(default)]
    key: String,
    /// What is wrong, in a line.
    why: String,
    /// Under what they are found ([`Fault::said_under`]), each found at some place; a last `*` is any ending.
    #[serde(default = "by_default")]
    under: Vec<String>,
    /// By rāwī, each found.
    #[serde(default)]
    places: BTreeMap<String, Vec<Slot>>,
    /// By rāwī, of a fault of every word of a kind: how many places it is found at.
    #[serde(default)]
    counts: BTreeMap<String, usize>,
}
fn by_default() -> Vec<String> {
    vec!["default".into()]
}

impl Fault {
    /// The stop form, or the keys chosen without their places and values.
    pub fn said_under(&self) -> String {
        if self.under.is_empty() {
            return "default".into();
        }
        if self.under == "end" || self.under.starts_with("stop") {
            return self.under.clone();
        }
        self.under.split(' ').filter_map(|c| c.split_once('=')).map(|c| bare(c.0)).collect::<Vec<_>>().join(" ")
    }
    pub fn line(&self, r: Rawi) -> String {
        let key = if self.key.is_empty() { String::new() } else { format!(" {}", self.key) };
        let under = if self.under.is_empty() { "default" } else { &self.under };
        format!("{} {} {}{key} [{under}]: {}", self.check, r.name(), self.slot, self.what)
    }
}

/// What a run found beside what is known.
#[derive(Debug, Default)]
pub struct Verdict {
    pub new: Vec<String>,
    /// The entries, or places of one, that are found no longer.
    pub stale: Vec<String>,
    pub known: usize,
}

impl Known {
    fn takes(pattern: &str, under: &str) -> bool {
        pattern.strip_suffix('*').map_or(pattern == under, |p| under.starts_with(p))
    }
    fn has(&self, r: Rawi, f: &Fault) -> bool {
        let under = f.said_under();
        let here = self.places.get(r.name()).is_some_and(|s| s.contains(&f.slot)) || self.counts.contains_key(r.name());
        self.check == f.check && self.key == f.key && here && self.under.iter().any(|p| Known::takes(p, &under))
    }
    fn name(&self) -> String {
        [&*self.check, &*self.key].join(" ").trim_end().to_owned()
    }
}

impl Register {
    pub fn load(path: &Path, e: &Engine) -> Res<Register> {
        let reg: Register = yaml(path)?;
        let word = |s: &Slot| e.d.at(*s).is_some() || e.d.farsh.iter().any(|f| *f.0 == *s);
        for (n, k) in reg.0.iter().enumerate() {
            let bad = |what: String| Err(format!("{}: entry {} ({}): {what}", path.display(), n + 1, k.name()));
            if !CHECKS.iter().any(|c| c.0 == k.check) {
                return bad(format!("no invariant {:?}", k.check));
            }
            if ACROSS.contains(&&*k.check) {
                if !is_signs(&k.key) {
                    return bad(format!("no signs {:?}", k.key));
                }
            } else if !k.key.is_empty() && k.key != "farsh" && k.key != "waqf" && Key::parse(&k.key).is_none() {
                return bad(format!("no key {:?}", k.key));
            }
            if k.why.trim().is_empty() || k.under.is_empty() || (k.places.is_empty() && k.counts.is_empty()) {
                return bad("it needs a why, an under and places or counts".into());
            }
            let twenty = |r: &&String| Rawi::parse(r).is_some_and(|r| Rawi::twenty().any(|t| t == r));
            if let Some(r) = k.places.keys().chain(k.counts.keys()).find(|r| !twenty(r)) {
                return bad(format!("no rāwī {r:?} of the twenty"));
            }
            if let Some(r) = k.places.keys().find(|r| k.counts.contains_key(*r)) {
                return bad(format!("both places and a count for {r}"));
            }
            for (r, slots) in &k.places {
                let mut seen = HashSet::default();
                if let Some(s) = slots.iter().find(|s| !word(s) || !seen.insert(**s)) {
                    return bad(format!("{r}: {s} is no word of the text, or is there twice"));
                }
                if slots.is_empty() {
                    return bad(format!("{r}: no places"));
                }
            }
        }
        Ok(reg)
    }

    /// The faults of some rows held to the register: of the entries, the places in those rows; a count and an `under` only
    /// where every sūrah of the rāwī was read, and an entry of [`ACROSS`] where every reading was.
    pub fn verdict(&self, rows: &[(Rawi, u32)], found: &[(Rawi, Fault)]) -> Verdict {
        let mut out = Verdict::default();
        let mut hit: Vec<Vec<&(Rawi, Fault)>> = vec![vec![]; self.0.len()];
        for x in found {
            let mut any = false;
            for (_, hit) in self.0.iter().zip(&mut hit).filter(|(k, _)| k.has(x.0, &x.1)) {
                hit.push(x);
                any = true;
            }
            if any { out.known += 1 } else { out.new.push(x.1.line(x.0)) }
        }
        let every = every(rows);
        let rows: HashSet<(&str, u32)> = rows.iter().map(|r| (r.0.name(), r.1)).collect();
        let whole = |r: &str| (1..=114).all(|s| rows.contains(&(r, s)));
        for (k, hit) in self.0.iter().zip(&hit).filter(|(k, _)| every || !ACROSS.contains(&&*k.check)) {
            let at: HashSet<(&str, Slot)> = hit.iter().map(|x| (x.0.name(), x.1.slot)).collect();
            for (r, slots) in &k.places {
                for s in slots.iter().filter(|s| rows.contains(&(r.as_str(), s.surah())) && !at.contains(&(r.as_str(), **s)))
                {
                    out.stale.push(format!("{} {r} {s}", k.name()));
                }
            }
            for (r, n) in k.counts.iter().filter(|c| whole(c.0)) {
                let now = at.iter().filter(|x| x.0 == r).count();
                if now != *n {
                    out.stale.push(format!("{} {r}: {now} places, {n} in the register", k.name()));
                }
            }
            if k.places.keys().chain(k.counts.keys()).all(|r| whole(r)) {
                for p in k.under.iter().filter(|p| !hit.iter().any(|x| Known::takes(p, &x.1.said_under()))) {
                    out.stale.push(format!("{} under {p}", k.name()));
                }
            }
        }
        out
    }
}
