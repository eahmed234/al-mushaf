//! The letters that merge: `kabir_letters.yaml` and `saghir_letters.yaml`, turned into what the rules ask of two letters
//! that meet. A letter a hamzah can stand on is refused: every other letter is written as its rasm letter, so the rules
//! compare rasm letters.
use crate::data::{Res, yaml};
use crate::seg::{LETTERS, Seg, is_seat};
use crate::vocab::Key;
use indexmap::IndexMap;
use serde::Deserialize;
use std::path::Path;

/// The Arabic letters, ء to ي.
const N: usize = 42;
const NO: u8 = u8::MAX;

/// What is known of a pair of letters, by the first and the second.
pub struct Pairs<T> {
    at: Vec<u8>,
    rows: Vec<T>,
}

impl<T> Pairs<T> {
    fn new() -> Pairs<T> {
        Pairs { at: vec![NO; N * N], rows: vec![] }
    }
    fn ix(a: char, b: char) -> Option<usize> {
        let of = |c: char| (c as usize).checked_sub(0x621).filter(|i| *i < N);
        Some(of(a)? * N + of(b)?)
    }
    fn insert(&mut self, a: char, b: char, row: T) -> Res<()> {
        plain_letter(a)?;
        plain_letter(b)?;
        let i = Self::ix(a, b).ok_or_else(|| format!("{a}, {b}: not letters"))?;
        if self.at[i] != NO || self.rows.len() == NO as usize {
            return Err(format!("{a} into {b}: named twice, or too many pairs"));
        }
        self.at[i] = self.rows.len() as u8;
        self.rows.push(row);
        Ok(())
    }
    #[inline]
    pub fn get(&self, a: char, b: char) -> Option<&T> {
        // (`NO` is past the last row)
        self.rows.get(self.at[Self::ix(a, b)?] as usize)
    }
}

fn plain_letter(c: char) -> Res<()> {
    if LETTERS.contains(c) && !is_seat(Some(c)) { Ok(()) } else { Err(format!("{c}: not a letter the tables can name")) }
}

/// The words a row is of: each one's letters, a prefix و or ف aside.
pub struct Words(Vec<String>);

impl Words {
    pub fn has(&self, w: &[Seg]) -> bool {
        if self.0.is_empty() {
            return false;
        }
        let mut cs = w.iter().filter(|s| !s.tatweel && s.small.is_none()).filter_map(letter).peekable();
        cs.next_if(|c| matches!(c, 'و' | 'ف'));
        self.0.iter().any(|x| x.chars().eq(cs.clone()))
    }
}

/// The letter as `text::plain` has it: a hamzah on an alif as the alif, ى as ي.
fn letter(s: &Seg) -> Option<char> {
    use crate::seg::Hamzah::*;
    let hamzah = s.hamzah.filter(|_| !s.tashil);
    match (s.rasm, hamzah) {
        (None, _) => s.hamzah.map(|_| 'ء'),
        (Some('و'), Some(Above)) => Some('ؤ'),
        (Some('ي'), Some(Above)) => Some('ئ'),
        (Some('ى'), _) => Some('ي'),
        (c, _) => c,
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Need {
    /// The letter before is vowelled.
    PrevVowelled,
    /// Not a fatḥah after a sākin.
    NotFathaAfterSakin,
}

/// What stops the idghām kabīr of a letter.
#[derive(Clone, Copy, Default)]
pub struct Stops {
    pub tanwin: bool,
    pub shadda: bool,
    /// The tāʾ of the speaker or of the one spoken to.
    pub taa: bool,
}

/// Two near letters across two words.
pub struct Near {
    pub key: Key,
    /// At the listed places only.
    pub listed: bool,
    pub needs: Vec<Need>,
    /// The words that merge without the needs.
    pub free: Words,
}

/// Two letters inside one word.
pub struct InWord {
    pub first: char,
    pub into: Vec<char>,
    pub listed: bool,
    /// The word's first two letters.
    pub at_first: bool,
    /// The plural pronoun's mīm follows and ends the word.
    pub before_mim: bool,
    pub prev_vowelled: bool,
}

/// What the word of the first of two letters must be.
pub struct Ends {
    pub words: Option<Words>,
    /// The letter before the last has a fatḥah.
    pub after_fath: bool,
}

/// A sākin letter and the letter it meets.
pub struct Meet {
    pub key: Key,
    pub ends: Ends,
    /// At the listed pairs only.
    pub listed: bool,
}

/// The tables the rules read.
pub struct Table {
    pub near: Pairs<Near>,
    pub near_stops: Stops,
    pub like_stops: Stops,
    pub in_word: Vec<InWord>,
    pub saghir: Pairs<Meet>,
    pub agreed: Pairs<Ends>,
    /// The last letter of an opening's name, and the next word's first.
    pub openings: Pairs<()>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct KabirFile {
    mutaqaribayn: MutaqaribaynFile,
    mithlayn: MithlaynFile,
    #[serde(rename = "silah")]
    _silah: Ruled<SilahRule>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct MutaqaribaynFile {
    stops: Vec<StopFile>,
    letters: Vec<NearFile>,
    in_word: Vec<InWordFile>,
    #[serde(rename = "cite")]
    _cite: Vec<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct MithlaynFile {
    stops: Vec<StopFile>,
    #[serde(rename = "taa_marbutah")]
    _taa_marbutah: Ruled<TaaRule>,
    #[serde(rename = "hamzah")]
    _hamzah: Ruled<HamzahRule>,
    #[serde(rename = "cite")]
    _cite: Vec<String>,
}

/// A rule with the one value the engine has for it.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Ruled<R> {
    #[serde(rename = "rule")]
    _rule: R,
    #[serde(default, rename = "cite")]
    _cite: Vec<String>,
}
#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum SilahRule {
    Dropped,
}
#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum TaaRule {
    LikeLetters,
}
#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum HamzahRule {
    Excluded,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct StopFile {
    id: StopId,
    #[serde(rename = "cite")]
    _cite: Vec<String>,
}
#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum StopId {
    Tanwin,
    Shadda,
    TaaMukhbir,
    TaaMukhatab,
    /// A letter with no vowel left: the rules ask for a vowel.
    Jazm,
}

fn stops(f: &[StopFile]) -> Stops {
    let mut s = Stops::default();
    for x in f {
        match x.id {
            StopId::Tanwin => s.tanwin = true,
            StopId::Shadda => s.shadda = true,
            StopId::TaaMukhbir | StopId::TaaMukhatab => s.taa = true,
            StopId::Jazm => {}
        }
    }
    s
}

#[derive(Clone, Copy, PartialEq, Deserialize)]
#[serde(rename_all = "snake_case")]
enum Scope {
    All,
    Places,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct NearFile {
    first: char,
    into: Vec<char>,
    scope: Scope,
    #[serde(default)]
    needs: Vec<Need>,
    #[serde(default)]
    except: Vec<ExceptFile>,
    kind: Option<Kind>,
    #[serde(rename = "cite")]
    _cite: Vec<String>,
}
#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum Kind {
    IkhfaMim,
}
/// Where the needs are not asked: before these letters, in this word.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ExceptFile {
    into: Option<Vec<char>>,
    word: Option<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct InWordFile {
    first: char,
    into: Vec<char>,
    scope: Scope,
    at: Option<At>,
    follows: Option<Follows>,
    #[serde(default)]
    needs: Vec<Need>,
    #[serde(rename = "cite")]
    _cite: Vec<String>,
}
#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum At {
    First,
}
#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum Follows {
    MimJam,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SaghirFile {
    classes: Vec<ClassFile>,
    named: NamedFile,
    agreed: Vec<AgreedFile>,
    openings: Vec<OpeningFile>,
}
#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "snake_case")]
enum After {
    Fatha,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ClassFile {
    #[serde(rename = "id")]
    _id: String,
    last: char,
    words: Option<Vec<String>>,
    after: Option<After>,
    keys: IndexMap<Key, Vec<char>>,
    #[serde(rename = "cite")]
    _cite: Vec<String>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct NamedFile {
    key: Key,
    pairs: Vec<(char, char)>,
    #[serde(rename = "cite")]
    _cite: Vec<String>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct AgreedFile {
    #[serde(rename = "id")]
    _id: String,
    last: char,
    words: Option<Vec<String>>,
    after: Option<After>,
    into: Vec<char>,
    #[serde(rename = "cite")]
    _cite: Vec<String>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct OpeningFile {
    letter: char,
    into: Vec<char>,
    #[serde(rename = "cite")]
    _cite: Vec<String>,
}

fn ends(words: &Option<Vec<String>>, after: Option<After>) -> Ends {
    Ends { words: words.clone().map(Words), after_fath: after.is_some() }
}

impl Table {
    /// `dir`: `data/statements`.
    pub fn load(dir: &Path) -> Res<Table> {
        let k: KabirFile = yaml(&dir.join("kabir_letters.yaml"))?;
        let s: SaghirFile = yaml(&dir.join("saghir_letters.yaml"))?;
        let in_word = in_word(k.mutaqaribayn.in_word).map_err(|e| format!("kabir_letters.yaml: in_word: {e}"))?;
        let mut t = Table {
            near: Pairs::new(),
            near_stops: stops(&k.mutaqaribayn.stops),
            like_stops: stops(&k.mithlayn.stops),
            in_word,
            saghir: Pairs::new(),
            agreed: Pairs::new(),
            openings: Pairs::new(),
        };
        t.kabir(&k.mutaqaribayn.letters).map_err(|e| format!("kabir_letters.yaml: {e}"))?;
        t.saghir(&s).map_err(|e| format!("saghir_letters.yaml: {e}"))?;
        Ok(t)
    }

    fn kabir(&mut self, rows: &[NearFile]) -> Res<()> {
        for r in rows {
            for &b in &r.into {
                let here = || r.except.iter().filter(|x| x.into.as_ref().is_none_or(|i| i.contains(&b)));
                let near = Near {
                    key: if r.kind.is_some() { Key::IdghamKabirMim } else { Key::IdghamKabir },
                    listed: r.scope == Scope::Places,
                    needs: if here().any(|x| x.word.is_none()) { vec![] } else { r.needs.clone() },
                    free: Words(here().filter_map(|x| x.word.clone()).collect()),
                };
                self.near.insert(r.first, b, near)?;
            }
        }
        Ok(())
    }

    fn saghir(&mut self, f: &SaghirFile) -> Res<()> {
        for c in &f.classes {
            for (key, into) in &c.keys {
                for b in into {
                    self.saghir.insert(c.last, *b, Meet { key: *key, ends: ends(&c.words, c.after), listed: false })?;
                }
            }
        }
        for (a, b) in &f.named.pairs {
            self.saghir.insert(*a, *b, Meet { key: f.named.key, ends: ends(&None, None), listed: true })?;
        }
        for c in &f.agreed {
            for b in &c.into {
                self.agreed.insert(c.last, *b, ends(&c.words, c.after))?;
            }
        }
        for o in &f.openings {
            for b in &o.into {
                self.openings.insert(o.letter, *b, ())?;
            }
        }
        Ok(())
    }
}

fn in_word(rows: Vec<InWordFile>) -> Res<Vec<InWord>> {
    let row = |r: InWordFile| {
        r.into.iter().chain([&r.first]).try_for_each(|c| plain_letter(*c))?;
        if r.needs.contains(&Need::NotFathaAfterSakin) || (r.at.is_some() && !r.needs.is_empty()) {
            return Err(format!("{}: a need that is not read here", r.first));
        }
        Ok(InWord {
            first: r.first,
            into: r.into,
            listed: r.scope == Scope::Places,
            at_first: r.at.is_some(),
            before_mim: r.follows.is_some(),
            prev_vowelled: !r.needs.is_empty(),
        })
    };
    rows.into_iter().map(row).collect()
}
