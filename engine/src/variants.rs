//! The farsh as segments (docs/usul-model.md §5.2): each reading of a farsh place decoded once into the segments a base word
//! has, with the same tags and the same ḍabṭ un-applied. The rules then run on it unchanged.
//!
//! A text that cannot be loaded without a guess is a [`Problem`], never guessed.
use crate::base;
use crate::data::{Data, Group};
use crate::decode::decode;
use crate::rawi::{Rawi, Ruwat};
use crate::seg::*;
use crate::slot::Slot;
use crate::sound::{among, is, madd_letter};
use crate::write;

#[derive(Clone, Debug)]
pub struct Variant {
    pub slot: Slot,
    pub key: String,
    pub readers: Ruwat,
    pub khulf: Ruwat,
    /// The group that holds Ḥafṣ.
    pub base: bool,
    /// As `data/farsh_text` stores it.
    pub text: String,
    pub word: Vec<Seg>,
    /// The text's marks were in another order than the writer's.
    pub normalised: bool,
    /// The group differs from another of its place only in a mark the un-applied families own: the text keeps that mark
    /// as typed, and the rules are not given it (`LEXICAL_OFF`).
    pub lexical: bool,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Kind {
    Undecodable,
    SmallVowel,
    TashilAfterAlif,
    OrderChangesReading,
}

#[derive(Clone, Debug)]
pub struct Problem {
    pub slot: Slot,
    pub readers: Ruwat,
    pub text: String,
    pub kind: Kind,
    pub detail: String,
}

type Try<T> = Result<T, (Kind, String)>;

fn untagged(w: &[Seg]) -> Vec<Seg> {
    w.iter().map(|s| s.untagged()).collect()
}

/// Why the engine cannot read a farsh text; none where it can.
pub fn unreadable(text: &str) -> Option<String> {
    normalise(text).err().map(|(_, why)| why)
}

/// The text's segments, bare and in the writer's mark order, and whether an order was dropped. A problem where that would
/// change what the decoder reads.
fn normalise(text: &str) -> Try<(Vec<Seg>, bool)> {
    let mut w = decode(text).map_err(|e| (Kind::Undecodable, e))?.segs;
    if let Some(j) = w.iter().position(|s| s.attached() && (s.vowel.is_some() || s.shadda || s.sukun)) {
        return Err((Kind::SmallVowel, format!("a vowel or shadda on the attached small letter at segment {j}")));
    }
    for j in 1..w.len() {
        let p = &w[j - 1];
        if w[j].small == Some(Small::Alif) && w[j].tashil && is(p, 'ا') && p.vowel.is_none() && p.hamzah.is_none() && !p.wasl {
            return Err((
                Kind::TashilAfterAlif,
                format!("the tas-hīl dot is on the small alif after a bare alif (segment {j}): whether the alif is the hamzah's seat is not the loader's to guess"),
            ));
        }
    }
    let ordered = w.iter().any(|s| s.order.is_some_and(|o| !o.to_vec().is_empty()));
    w.iter_mut().for_each(|s| s.order = None);
    let again = write::bare(&w).and_then(|t| decode(&t)).map_err(|e| (Kind::Undecodable, e))?.segs;
    if again != w {
        return Err((Kind::OrderChangesReading, "in the writer's order the text decodes to other segments".into()));
    }
    Ok((w, ordered))
}

/// Tags that hand a letter to a rule of the un-applied families: a lexical variant's letters do not carry them.
fn lexical_off() -> Tags {
    tag::PRONOUN_HA | tag::SILAH_LISTED | tag::MIM_JAM | tag::YA_IDAFA | tag::YA_ABSENT | tag::MADD_HARFI
}

/// A ṣilah of the mīm al-jamʿ the text writes (تَسۡقِيكُمُۥ: the spine never has one, Ḥafṣ reads none) taken off, as a
/// hāʾ's is: the mīm is left with no vowel, which is what the rule reads, and with the sukūn Ḥafṣ's word (`hafs`) has on its
/// own (none before a bāʾ or a mīm).
fn without_silah_mim(w: &[Seg], hafs: &[Seg]) -> Vec<Seg> {
    let mut w = w.to_vec();
    if let [.., p, m, s] = &mut w[..]
        && s.small == Some(Small::Waw)
        && !s.tatweel
        && s.vowel.is_none()
        && is(m, 'م')
        && m.vowel == Some(Vowel::U)
        && m.tanwin.is_none()
        && !m.shadda
        && ((among(p, "كت") && p.vowel == Some(Vowel::U)) || (is(p, 'ه') && matches!(p.vowel, Some(Vowel::U | Vowel::I))))
    {
        m.vowel = None;
        m.sukun = hafs.last().is_some_and(|x| is(x, 'م') && x.sukun);
        w.pop();
    }
    w
}

fn rebuilt(d: &Data, slot: Slot, w: &[Seg]) -> Try<Vec<Seg>> {
    write::bare(w).and_then(|t| base::make(d, slot, &t)).map_err(|e| (Kind::Undecodable, e))
}

/// The variant's segments for a text at a slot. A madd sign on a letter no madd rule finds (a līn letter before a doubled
/// letter: هَٰتَيٓنِّ) is not un-applied, since no rule would write it back.
fn make(d: &Data, slot: Slot, text: &str) -> Try<(Vec<Seg>, bool)> {
    let (w, ordered) = normalise(text)?;
    let hafs = d.at(slot).map_or(&[][..], |i| &d.decoded[i].segs);
    let mut made = rebuilt(d, slot, &without_silah_mim(&w, hafs))?;
    for j in 0..w.len().min(made.len()) {
        let m = &made[j];
        if w[j].madd
            && !m.madd
            && m.hamzah.is_none()
            && !m.has(tag::MADD_HARFI)
            && !madd_letter(&made, j)
            && m.rasm == w[j].rasm
            && m.small == w[j].small
        {
            made[j].madd = true;
        }
    }
    Ok((made, ordered))
}

/// The text as typed, with a base word's tags but those of `lexical_off`: for a group that differs from another of its
/// place only in what the un-applied families own (اقتده 6:90 with and without the ṣilah; اثنا 9:36 with and without the
/// madd), where un-applying would merge the two readings.
fn lexical(d: &Data, slot: Slot, text: &str) -> Try<Vec<Seg>> {
    let (mut w, _) = normalise(text)?;
    let made = rebuilt(d, slot, &w)?;
    for (j, s) in w.iter_mut().enumerate() {
        let same = made.get(j).filter(|m| m.rasm == s.rasm && m.small == s.small);
        s.tags = same.map_or(Tags::NONE, |m| m.tags.without(lexical_off()));
    }
    Ok(w)
}

fn variant(d: &Data, slot: Slot, g: &Group) -> Try<Variant> {
    let (word, normalised) = make(d, slot, &g.text)?;
    Ok(Variant {
        slot,
        key: g.key(),
        readers: g.readers.iter().copied().collect(),
        khulf: g.khulf.iter().copied().collect(),
        base: g.base,
        text: g.text.clone(),
        word,
        normalised,
        lexical: false,
    })
}

/// One farsh place's variants, in the file's order, and the texts that are problems.
pub fn of_slot(d: &Data, slot: Slot) -> (Vec<Variant>, Vec<Problem>) {
    let (mut vs, mut problems) = (vec![], vec![]);
    let Some(e) = d.farsh.get(&slot) else { return (vs, problems) };
    let mut problem = |readers, text: &str, (kind, detail)| {
        problems.push(Problem { slot, readers, text: text.to_owned(), kind, detail });
    };
    for g in &e.groups {
        match variant(d, slot, g) {
            Ok(v) => vs.push(v),
            Err(x) => problem(g.readers.iter().copied().collect(), &g.text, x),
        }
    }
    // groups whose un-applied segments coincide although their texts differ
    let bare: Vec<Vec<Seg>> = vs.iter().map(|v| untagged(&v.word)).collect();
    let clash: Vec<usize> = (0..vs.len())
        .filter(|i| (0..vs.len()).any(|j| vs[*i].key != vs[j].key && vs[*i].text != vs[j].text && bare[*i] == bare[j]))
        .collect();
    for i in clash {
        match lexical(d, slot, &vs[i].text) {
            Ok(w) => (vs[i].word, vs[i].lexical) = (w, true),
            Err(x) => problem(vs[i].readers, &vs[i].text.clone(), x),
        }
    }
    (vs, problems)
}

/// The rāwī's variants among a place's, the base group included where they are in it alongside another (khulf); none where
/// they read Ḥafṣ's word.
pub fn for_rawi(vs: &[Variant], r: Rawi) -> Vec<&Variant> {
    let mine: Vec<&Variant> = vs.iter().filter(|v| v.readers.has(r)).collect();
    if mine.iter().all(|v| v.base) { vec![] } else { mine }
}
