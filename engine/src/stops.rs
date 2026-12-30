//! The stop data: how every word of a page is drawn when the reader stops on it, for a client with no engine (the word
//! card's "Stop here"; docs/packs.md, "Stop data", has the format). It is beside the packs, in files of its own.
//!
//! No rule is here: every form, name, page and key is the engine's, and every word's item the page view's.
//!
//! A stop on a word X is two passages. One runs from two words before X (from the sūrah's first where that is nearer)
//! to X and stops there: X's stop form, and the word before it, read joined as the page reads it; where X has more than
//! one form, each is read. The other runs from the word after X to the second after that (or the sūrah's last): a fresh
//! start, and the word after it, joined. The page is drawn with those words in place of its own, Ḥafṣ's stop on X
//! beside them, and the words whose items are then not the page's own are what the stop changes. A stop changes nothing
//! else of a page: `checks::Whole` reads whole āyāt and compares.
//!
//! A reader may stop at every āyah's end, or at every sign that allows it (web/src/stops.ts `composed`): the stops of a page
//! are then drawn together, each word by the one stop that redraws it. Two things no stop of the page says alone: how the
//! page's first word starts after a stop on the word before the page (`PageStops::before`), and the words that two stops
//! near each other both redraw (`PageStops::near`), as in an āyah of two words.
//!
//! The forms are read with every option at its default. A client whose choice gives another value to an option a stop
//! lists does not draw the stop: it says so.
use crate::canonical;
use crate::choices::{Asked, Choices, Resolved};
use crate::data::Res;
use crate::decode::decode;
use crate::diff::{self, Tag};
use crate::ends;
use crate::engine::Engine;
use crate::labels::{self, Label, Labels, WAQF, waqf_pages};
use crate::pack::{self, At, packed};
use crate::page::{Item, Mark, Note, Own, Pause, Range, Read, Render, Str, View, WordItem};
use crate::rawi::Rawi;
use crate::records::{FARSH_FEATURE, Word};
use crate::seg::{Seg, Silent, Small, Vowel};
use crate::slot::Slot;
use crate::span::{Chosen, Ref};
use crate::starts::{Begun, Resume};
use crate::statements::{ByKey, ChoiceKey};
use crate::vocab::{Key, Val};
use foldhash::{HashMap, HashSet};
use indexmap::{IndexMap, IndexSet};
use serde::de::{self, DeserializeOwned, MapAccess, Visitor};
use serde::ser::SerializeMap;
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use sha2::{Digest, Sha256};
use std::cell::RefCell;
use std::collections::{BTreeMap, BTreeSet};
use std::fmt;
use std::hash::Hash;
use std::rc::Rc;

pub mod checks;

pub const SCHEMA: u32 = 1;
/// The words read before the stop, and after the fresh start.
const BEFORE: usize = 2;
const AFTER: usize = 2;
/// The stops drawn on one view are so many words apart: the words of two of them never meet.
const STRIDE: usize = 7;
/// Two stops more words apart than this redraw no word both: the first redraws up to the second word after it, the other
/// from the word before it.
const NEAR: usize = AFTER + 1;
/// The table of the ways to start on a word.
const START: &str = "start";
/// The options of a stop alone that change how its word is drawn: the two madhhabs of the letter before hāʾ al-taʾnīth
/// (wafi 160; budur 25-26). They are on no page, which is read joined, so the stop itself has the word by each value.
const DRAWN_AT_STOP: [Key; 2] = [Key::ImalaHaTanith, Key::ImalaHaTanithAll];

/// The option a stop only names, in the rule of the stopped word: the length of the madd before its last letter. A client
/// draws the stop whatever its value is, with that value written in ([`said`]; `web/src/stops.ts` has the same).
pub const SAID: &str = "madd_arid";
/// The item with another value of [`SAID`] than the default, which is Ḥafṣ's for every rāwī: the rule named by it, now
/// another than his, with its bar in the order of the rules.
fn said(it: &mut WordItem<At>, value: &str) {
    let Some(j) = it.rules.iter().position(|r| r.cat == SAID && r.slot.is_none()) else { return };
    it.rules[j].wajh = value.to_owned().into();
    it.rules[j].differs = true;
    let bar = At(it.slot, j as u32);
    let i = it.bars.iter().position(|b| *b == bar || (b.0 == it.slot && b.1 > bar.1)).unwrap_or(it.bars.len());
    if it.bars.get(i) != Some(&bar) {
        it.bars.insert(i, bar);
    }
}

// --- what a stopped word lists ---------------------------------------------------------------------------------------

/// Rules a stopped word has as writing only: the muṣḥaf writes the form of waṣl at a stop (the madd sign of the
/// munfaṣil, the ṣilah of a hāʾ), but the reader who stops reads neither, both resting on the word after it. The
/// stopped word lists none of them, with no bar or colour of theirs; its letters and signs stay as written (decided for
/// the card, 2026-12-17).
pub(crate) const WRITING_AT_STOP: [&str; 3] = ["munfasil", "silah_ha_mutaharrik", "silah_ha_listed"];

/// Where the hamzah a rule speaks of stands from the letter the rule is asked at.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(crate) enum Site {
    /// The hamzah itself.
    At,
    /// The letter before it: a madd, a līn, a sakt, or a naql onto it.
    After,
    /// The hamzah that opens the word: its naql into the word before, asked at that word's last letter.
    Opening,
    /// The hamzah that opens the word after the rule's own: the sakt before it.
    Next,
    /// Further in, in a rule asked at the word's first letter: the hamzahs the question names (`Asked::about`; any after the
    /// first letter where it names none).
    About,
    /// Any hamzah after the word's first letter.
    Later,
}

/// The rules that speak of a hamzah as it is read in waṣl. Where the stop form changes that hamzah, the rule says what
/// the stop does not read, so the stopped word lists no such rule, nor the word before it, with no bar or colour of its
/// (decided for the card, 2026-12-17): the form's own name says what the hamzah becomes and, after a madd letter, its length.
pub(crate) fn hamzah_site(category: &str) -> Option<Site> {
    Some(match category {
        "badal" | "ibdal_sakin" | "ibdal_sakin_ayn" | "ibdal_sakin_lam" => Site::At,
        "hamz_mufrad_fa_damm" | "hamzatayn" | "hamzatayn_kal_fath" | "hamzatayn_kal_kasr" => Site::At,
        "hamzatayn_maksurah" | "hamzatayn_madmumah" => Site::At,
        "muttasil" | "lin_hamz" | "sakt_mawsul" | "naql" => Site::After,
        "naql_word" => Site::Opening,
        "sakt_mafsul" => Site::Next,
        "sakt_al" | "naql_listed" | "hadhf_damm" | "hamz_mufrad_listed" => Site::About,
        "hamzatayn_listed" => Site::Later,
        _ => return None,
    })
}

/// A category read at a stop only, listed under the key of its family, which the catalogue of options has: the imālah
/// of a listed word's alif at the stop is that word's listed imālah. The two are one line where they say the same.
fn stop_family(category: &str) -> Option<&'static str> {
    (category == "imala_listed_stop").then_some("imala_listed")
}

/// The hamzahs of a word in waṣl that its stop form does not keep as they are there: gone, turned into a letter, or eased
/// where waṣl has them full. One eased in both is kept, and so are its rules. The two are aligned on their letters.
fn changed_hamzahs(before: &[Seg], after: &[Seg]) -> HashSet<usize> {
    let letter = |g: &Seg| if g.hamzah.is_some() { None } else { Some((g.rasm, g.small, g.tatweel)) };
    let of = |w: &[Seg]| w.iter().map(letter).collect::<Vec<_>>();
    let mut out: HashSet<usize> = (0..before.len()).filter(|j| before[*j].hamzah.is_some()).collect();
    for o in diff::opcodes(&of(before), &of(after)).iter().filter(|o| o.tag == Tag::Equal) {
        out.retain(|j| !(o.a1..o.a2).contains(j) || after[o.b1 + j - o.a1].tashil != before[*j].tashil);
    }
    out
}

/// The rules a stop form does not read, by their place among their word's own: the stopped word's, and those of the word
/// before it.
#[derive(Clone, PartialEq, Eq, Debug, Default)]
pub(crate) struct Unread {
    pub own: HashSet<usize>,
    pub before: HashSet<usize>,
}

/// Whether the form writes otherwise a letter that is no hamzah and that the rule speaks of: the alif of the article after
/// the istifhām, shortened with the naql after it (the form's name says so), or the listed yāʾ at the word's end, which a
/// form of the word's own writes or drops.
fn other_letter(a: &Asked, before: &[Seg], after: &[Seg]) -> bool {
    match a.answer.base {
        Key::HamzataynWasl => {
            let madd = |w: &[Seg]| w.iter().any(|s| s.id.0 == a.letter.0 && s.madd);
            madd(before) && !madd(after)
        }
        Key::YaZaidaListed => {
            let ya = |w: &[Seg]| w.last().is_some_and(|s| s.small == Some(Small::Ya) || s.rasm == Some('ي'));
            ya(before) != ya(after)
        }
        _ => false,
    }
}

/// The rules that speak of a letter the stop form changed. A hamzah the form keeps keeps its rules.
pub(crate) fn hamzah_rules(c: &Choices, r: &Resolved) -> Res<Unread> {
    let i = c.span.len() - 1;
    let (before, after) = (&r.ran.p.words[i], c.stopped(r)?);
    let mut out = Unread::default();
    if before.len() == after.len() && before.iter().zip(after.iter()).all(|(a, b)| a.untagged() == b.untagged()) {
        return Ok(out);
    }
    let changed = changed_hamzahs(before, &after);
    let opening = changed.contains(&0);
    let further = || changed.iter().any(|h| *h > 0);
    let speaks = |a: &Asked| {
        let j = a.seg;
        match hamzah_site(a.answer.base.name()) {
            // (a naql inside the word)
            Some(Site::Opening) if a.i == a.word => changed.contains(&(j + 1)),
            Some(Site::Opening) => opening,
            Some(Site::After) => changed.contains(&(j + 1)),
            Some(Site::At) if j > 0 || before.first().is_none_or(|x| x.hamzah.is_some()) => changed.contains(&j),
            Some(Site::About) if !a.about.is_empty() => {
                changed.iter().any(|h| a.about.iter().any(|id| id.0 == before[*h].id.0))
            }
            Some(Site::About) if j > 0 => changed.contains(&j),
            // (a rule of the hamzah itself asked at a first letter that is none: a listed word's)
            Some(Site::At | Site::About | Site::Later) => further(),
            Some(Site::Next) | None => other_letter(a, before, &after),
        }
    };
    let (mut own, mut prev) = (0.., 0..);
    for a in c.recorded(r).into_iter().map(|k| &r.ran.asked[k]) {
        if a.i == i {
            let n = own.next().expect("no end");
            if speaks(a) {
                out.own.insert(n);
            }
        } else if a.i + 1 == i {
            let n = prev.next().expect("no end");
            // (one who has no sakt there keeps the line that says none: the word is left as the page has it)
            let sakt = a.answer.values.contains(&Val::Sakt);
            if opening && sakt && hamzah_site(a.answer.base.name()) == Some(Site::Next) {
                out.before.insert(n);
            }
        }
    }
    Ok(out)
}

/// The items of a stop on `x` with the rules taken out that the stop does not read: of x's, the ones of writing only and
/// `gone`'s; and of the word before it, `gone`'s; and every mark and bar that names a rule of the two given its new place.
fn writing_only(items: &mut [WordItem<At>], x: Slot, gone: &Unread) {
    let Some(i) = items.iter().position(|i| i.slot == x) else { return };
    without_rules(items, x, i, |n, cat| gone.own.contains(&n) || WRITING_AT_STOP.contains(&cat), stop_family);
    if let Some(i) = i.checked_sub(1).filter(|_| !gone.before.is_empty()) {
        without_rules(items, items[i].slot, i, |n, _| gone.before.contains(&n), |_| None);
    }
}

/// The items with those of the rules of `x`, the `i`th of them, taken out that are `unread` (its place among x's own, its
/// category), and one named by its `family` where it has one, or gone into the one of that family that says the same.
fn without_rules(
    items: &mut [WordItem<At>],
    x: Slot,
    i: usize,
    unread: impl Fn(usize, &str) -> bool,
    family: impl Fn(&str) -> Option<&'static str>,
) {
    let it = &mut items[i];
    let own: Vec<usize> = (0..it.rules.len()).filter(|j| it.rules[*j].slot.is_none_or(|s| s == x)).collect();
    let mut out: HashSet<usize> =
        own.iter().enumerate().filter(|(n, j)| unread(*n, &it.rules[**j].cat)).map(|(_, j)| *j).collect();
    let mut into: HashMap<usize, usize> = HashMap::default();
    let mut renamed = vec![];
    for j in &own {
        let Some(family) = family(&it.rules[*j].cat).filter(|_| !out.contains(j)) else { continue };
        let says = |q: &&usize| {
            let (a, b) = (&it.rules[**q], &it.rules[*j]);
            !out.contains(*q) && *q != j && a.cat == family && a.wajh == b.wajh
        };
        match own.iter().find(says) {
            Some(q) => {
                into.insert(*j, *q);
                out.insert(*j);
            }
            None => renamed.push((*j, family)),
        }
    }
    if out.is_empty() && renamed.is_empty() {
        return;
    }
    renamed.into_iter().for_each(|(j, family)| it.rules[j].cat = family.into());
    let place: HashMap<usize, u32> = (0..it.rules.len()).filter(|j| !out.contains(j)).zip(0..).collect();
    let mut j = 0..;
    it.rules.retain(|_| j.next().is_some_and(|j| !out.contains(&j)));
    let named = |a: At| {
        let j = a.1 as usize;
        if a.0 == x { place.get(into.get(&j).unwrap_or(&j)).map(|k| At(x, *k)) } else { Some(a) }
    };
    for it in items {
        let bars: IndexSet<At> = it.bars.iter().filter_map(|b| named(*b)).collect();
        it.bars = bars.into_iter().collect();
        it.marks.retain_mut(|m| named(m.rule).map(|a| m.rule = a).is_some());
    }
}

/// How the end of a word with one stop form is read, the writing being the same.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Debug, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum End {
    // (in the order of their names)
    Sakin,
    /// The writing stays; no page read settles the rest.
    Same,
    Taa,
    Tanwin,
    TanwinFath,
    Vowel,
}

/// What the card says, and the pages it rests on.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Said {
    pub en: Str,
    pub cites: Vec<Str>,
}

impl End {
    fn said(self) -> Said {
        let (en, cites): (&'static str, &[&'static str]) = match self {
            End::Taa => ("Written the same. At a stop the tāʾ marbūṭah is read as a hāʾ with sukūn.", &["wafi 177"]),
            End::TanwinFath => ("Written the same. At a stop the tanwīn is read as an alif.", &["muradi 42-43"]),
            End::Tanwin => (
                "Written the same. At a stop the tanwīn and the vowel are dropped: the last letter is read with sukūn.",
                &["muradi 42-43", "wafi 173-174"],
            ),
            End::Vowel => (
                "Written the same. At a stop the last vowel is dropped: the last letter is read with sukūn.",
                &["wafi 173-174", "wafi 176"],
            ),
            End::Sakin => (
                "Written the same. Its last letter is already sākin, and is read so at a stop.",
                &["wafi 176"],
            ),
            End::Same => ("Written the same at a stop.", &[]),
        };
        Said { en: en.into(), cites: cites.iter().map(|c| (*c).into()).collect() }
    }

    /// The kind of a stopped word's end: its last letter that is read (one under the round zero is not; a small letter,
    /// as of a ṣilah, leaves the kind `Same`), with its vowel, tanwīn or sukūn. A tanwīn of fatḥ is on the letter
    /// before its alif or alif maqṣūrah.
    pub fn of(text: Option<&str>) -> End {
        let Some(Ok(w)) = text.map(decode) else { return End::Same };
        let n = w.segs.iter().rposition(|x| x.silent != Some(Silent::Always)).map_or(0, |j| j + 1);
        let Some((last, rest)) = w.segs[..n].split_last().filter(|x| x.0.small.is_none()) else { return End::Same };
        let fath = |x: &Seg| x.tanwin.is_some() && x.vowel == Some(Vowel::A);
        let seat = matches!(last.rasm, Some('ا' | 'ى')) && last.vowel.is_none();
        if last.rasm == Some('ة') {
            End::Taa
        } else if fath(last) || (seat && rest.last().is_some_and(fath)) {
            End::TanwinFath
        } else if last.tanwin.is_some() {
            End::Tanwin
        } else if last.vowel.is_some() {
            End::Vowel
        } else if last.sukun || last.rasm.is_some_and(|c| !"اويى".contains(c)) {
            End::Sakin // (a sākin with no sign too: before the next word's idghām or ikhfāʾ)
        } else {
            End::Same // (a madd letter, or a letter the engine does not mark)
        }
    }
}

/// Why a last letter with a ḍammah or a kasrah is read with sukūn alone (`ends::Ways::why`), in the card's words; the
/// pages are beside the ways themselves.
fn why(id: &str) -> Option<&'static str> {
    Some(match id {
        "taa" => "It is read as a hāʾ, so neither ishmām nor rawm is allowed.",
        "mim_jam" => "It is the mīm of the plural, so neither ishmām nor rawm is allowed.",
        "arid" | "ayyuh" | "iqtadih" => "Its last vowel only joins it to the next word, so neither ishmām nor rawm is allowed.",
        "idhin" => "Its dhāl is sākin by origin, so rawm is not allowed.",
        "ha" => {
            "It ends in the hāʾ of a pronoun after a ḍammah, a kasrah, a wāw or a yāʾ: some allow the ways marked so, \
             others do not."
        }
        _ => return None,
    })
}

/// An end and the length before it.
pub type Way = (Str, Option<Str>);
/// The ways a stop's last letter is read, those of the second madhhab alone, why there are no more, and the pages.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct WaysRow(pub Vec<Way>, pub Vec<Way>, pub Option<Str>, pub Vec<String>);

impl From<ends::Ways> for WaysRow {
    fn from(w: ends::Ways) -> WaysRow {
        let of = |ws: Vec<ends::Way>| ws.into_iter().map(|(e, v)| (e.into(), v.map(Str::from))).collect();
        WaysRow(of(w.ways), of(w.more), w.why.map(Str::from), w.cites)
    }
}

/// The ways of a stop by each length of the badal before the last letter, and the badal's key: his own choice of it says
/// which the stop has.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Lengths<T>(pub String, pub Vec<(String, T)>);

fn lengths(c: &Choices, read: &Resolved) -> Res<Option<Lengths<WaysRow>>> {
    let of = |(key, by): ends::ByLength| Lengths(key, by.into_iter().map(|(v, w)| (v.into(), w.into())).collect());
    Ok(c.ways_by_badal(read)?.map(of))
}

// --- the stop and the start read -------------------------------------------------------------------------------------

type Words = Vec<Word<'static>>;
/// The options with a choice of values, and the words they are on.
struct Options {
    keys: Vec<(ChoiceKey, Vec<String>)>,
    sites: HashMap<ChoiceKey, HashSet<Slot>>,
}

impl Options {
    /// Of a passage; `set`: a question the reading itself answers.
    fn of(c: &Choices, set: impl Fn(Slot, Key) -> bool) -> Options {
        let hidden = c.hidden();
        let keys = c.avail.iter().filter(|(k, w)| !hidden.contains(k) && w.len() > 1);
        let keys = keys.map(|(k, w)| (*k, w.iter().map(|w| w.0.clone()).collect())).collect();
        let mut out = Options { keys, sites: HashMap::default() };
        for a in c.sites.iter().map(|s| &c.ran.asked[*s]) {
            let slot = c.span.all[a.i];
            if !set(slot, a.answer.base) {
                out.sites.entry(a.answer.key).or_default().insert(slot);
            }
        }
        out
    }
}

/// By option, the words that are otherwise by another value of it, the rules the stop does not read apart. Every word of the
/// passage where a value is refused with the form, or the ways of the stop's end move.
type Moved = HashMap<ChoiceKey, HashSet<Slot>>;

/// The options whose rule a form of the stop does not read (`gone`).
fn unread_keys(c: &Choices, read: &Resolved, gone: &Unread) -> Vec<ChoiceKey> {
    let last = c.span.len() - 1;
    let (mut own, mut prev) = (0.., 0..);
    let mut keys = vec![];
    for a in c.recorded(read).into_iter().map(|k| &read.ran.asked[k]) {
        let taken = if a.i == last {
            own.next().is_some_and(|n| gone.own.contains(&n))
        } else {
            a.i + 1 == last && prev.next().is_some_and(|n| gone.before.contains(&n))
        };
        if taken && !keys.contains(&a.answer.key) {
            keys.push(a.answer.key);
        }
    }
    keys
}

/// The words of a form of the stop that each of these options moves, read by every value of it.
fn moved(c: &Choices<'static>, form: &Chosen, keys: &[ChoiceKey]) -> Res<Moved> {
    let mut out = Moved::default();
    if keys.is_empty() {
        return Ok(out);
    }
    let read = c.resolve(form, true)?;
    let words = c.words(&read, true)?;
    let left = |words: &Words, gone: &Unread| -> Words {
        let mut words = words.clone();
        let n = words.len();
        for (back, gone) in [(1, &gone.own), (2, &gone.before)] {
            if let Some(w) = n.checked_sub(back).map(|i| &mut words[i]) {
                let mut j = 0..;
                w.rules.retain(|_| j.next().is_some_and(|j| !gone.contains(&j)));
            }
        }
        words
    };
    let ends = |r: &Resolved| Ok::<_, String>((c.ways(r)?.map(WaysRow::from), lengths(c, r)?));
    let was = (left(&words, &hamzah_rules(c, &read)?), ends(&read)?);
    for key in keys {
        let Some(ways) = c.avail.get(key).filter(|w| w.len() > 1) else { continue };
        let at = out.entry(*key).or_default();
        for (value, _) in ways.iter() {
            let mut chosen = form.clone();
            chosen.insert(key.to_string(), value.clone());
            let other = match c.resolve(&chosen, true) {
                Ok(r) if ends(&r)? == was.1 => left(&c.words(&r, true)?, &hamzah_rules(c, &r)?),
                _ => {
                    at.extend(words.iter().map(|w| w.slot));
                    break;
                }
            };
            at.extend(was.0.iter().zip(&other).filter(|(a, b)| a != b).map(|(a, _)| a.slot));
        }
    }
    Ok(out)
}

/// One form of a stop, read.
struct Formed {
    label: Option<String>,
    cites: Vec<String>,
    /// None: the engine refuses the form with the other options at their default.
    words: Option<Words>,
    /// The rules of the word that the form does not read.
    gone: Unread,
    moved: Moved,
    ways: Option<WaysRow>,
    lengths: Option<Lengths<WaysRow>>,
    again: Option<Resume>,
}
struct StopRead {
    first: Slot,
    forms: Vec<Formed>,
    default: usize,
    options: Options,
    by: Option<ByValue>,
    /// See [`Stop::joined`].
    joined: bool,
}
/// The word stopped on by each value of an option of [`DRAWN_AT_STOP`]: the value, its pages, and the words. The first is
/// the default, whose words are the form's.
struct ByValue {
    key: ChoiceKey,
    values: Vec<(String, Vec<String>, Option<Words>)>,
}
struct StartRead {
    /// The word and the one after it, by each way he starts on it: the way's name, its pages, the words.
    forms: Vec<(Option<String>, Vec<String>, Words)>,
    options: Options,
}

type Kept<K, V> = RefCell<HashMap<K, Rc<V>>>;

/// One rāwī's stops and starts, each read once. None of them depends on a layout.
pub struct Reads {
    e: &'static Engine,
    rawi: Rawi,
    order: &'static [Slot],
    stops: Kept<Slot, StopRead>,
    starts: Kept<(Slot, bool), StartRead>,
    /// Whole passages, for the pages and the checks.
    pages: Kept<Read, Words>,
    begun: Kept<Read, Words>,
}

/// A choice of the stop's form.
fn waqf(label: &str) -> Chosen {
    Chosen::from([("waqf".into(), label.into())])
}

/// What is kept under a key, made where it is not yet.
fn once<K: Copy + Eq + Hash, V>(kept: &Kept<K, V>, k: K, make: impl FnOnce() -> Res<V>) -> Res<Rc<V>> {
    if let Some(v) = kept.borrow().get(&k) {
        return Ok(v.clone());
    }
    let v = Rc::new(make()?);
    kept.borrow_mut().insert(k, v.clone());
    Ok(v)
}

impl Reads {
    pub fn new(e: &'static Engine, rawi: Rawi) -> Reads {
        let (stops, starts, pages, begun) = Default::default();
        Reads { e, rawi, order: &e.reads[rawi.index()], stops, starts, pages, begun }
    }
    fn at(&self, s: Slot) -> Option<usize> {
        self.order.binary_search(&s).ok()
    }
    fn has(&self, s: Slot) -> bool {
        self.at(s).is_some()
    }
    /// The word before it in its sūrah.
    fn before(&self, s: Slot) -> Option<Slot> {
        let i = self.at(s)?.checked_sub(1)?;
        Some(self.order[i]).filter(|b| b.surah() == s.surah())
    }
    /// The word after it in its sūrah.
    fn next(&self, s: Slot) -> Option<Slot> {
        self.order.get(self.at(s)? + 1).copied().filter(|n| n.surah() == s.surah())
    }
    /// It is its sūrah's first word.
    fn opens(&self, s: Slot) -> bool {
        self.at(s).is_none_or(|i| i == 0 || self.order[i - 1].surah() != s.surah())
    }
    /// The first word of the passage that stops on `x`.
    fn from(&self, x: Slot) -> Res<Slot> {
        let i = self.e.place(self.rawi, x)?;
        let near = self.order[i.saturating_sub(BEFORE)..=i].iter().rev().take_while(|s| s.surah() == x.surah());
        Ok(*near.last().unwrap_or(&x))
    }

    /// A passage's words with their marks.
    fn read(&self, at: Read) -> Res<Rc<Words>> {
        let none = Chosen::new();
        once(&self.pages, at, || self.e.choices(self.rawi, at.at, at.stop, &none, true)?.read(&none, true))
    }
    /// The same of one that begins with a fresh start, by his default way.
    fn read_begun(&self, at: Read) -> Res<Rc<Words>> {
        once(&self.begun, at, || Ok(self.e.begun(self.rawi, at.at, at.stop)?.swap_remove(0).words))
    }

    /// The words from `y` to a stop on `x`, by the default forms, `y` a fresh start (`begun`) or the first of a longer
    /// passage; and the rules of `x` the stop does not read.
    fn passage(&self, y: Slot, x: Slot, begun: bool) -> Res<(Words, Unread)> {
        let (e, at) = (self.e, Ref::words(y, x));
        if begun {
            let b = e.begun(self.rawi, at, Some(true))?.swap_remove(0);
            let gone = hamzah_rules(&b.passage, &b.passage.resolve(&b.form.choice(y), true)?)?;
            return Ok((b.words, gone));
        }
        let c = e.choices(self.rawi, at, Some(true), &Chosen::new(), true)?;
        let read = c.resolve(&Chosen::new(), true)?;
        Ok((c.words(&read, true)?, hamzah_rules(&c, &read)?))
    }

    fn stop(&self, x: Slot) -> Res<Rc<StopRead>> {
        once(&self.stops, x, || self.read_stop(x))
    }
    fn read_stop(&self, x: Slot) -> Res<StopRead> {
        let (e, r) = (self.e, self.rawi);
        let first = self.from(x)?;
        let c = e.choices(r, Ref::words(first, x), Some(true), &Chosen::new(), true)?;
        let default = c.resolve(&Chosen::new(), true)?;
        let words = c.words(&default, true)?;
        let own = words.last().filter(|w| w.slot == x);
        let own = own.ok_or_else(|| format!("{} {x}: the passage does not end on it", r.name()))?.waqf.clone();
        let mut forms = vec![];
        let mut unread = vec![];
        let mut at = 0;
        if c.forms.len() > 1 {
            for (label, form) in &c.forms {
                let mut f = Formed {
                    label: Some(label.clone()),
                    cites: form.pages(),
                    words: None,
                    gone: Unread::default(),
                    moved: Moved::default(),
                    ways: None,
                    lengths: None,
                    again: e.resumes(r, x, Some(label))?,
                };
                // (refused: a row over the stop with the other options at their default)
                if let Ok(read) = c.resolve(&waqf(label), true) {
                    let words = c.words(&read, true)?;
                    f.gone = hamzah_rules(&c, &read)?;
                    unread.extend(unread_keys(&c, &read, &f.gone));
                    f.words = Some(words);
                    f.ways = c.ways(&read)?.map(WaysRow::from);
                    f.lengths = lengths(&c, &read)?;
                }
                if own.as_ref() == Some(label) {
                    at = forms.len();
                }
                forms.push(f);
            }
        } else {
            // the one form has a name where the books state it for the word or it changes a hamzah; the engine names
            // the stop on a word it leaves as it is too, which is no form to name
            let rasm = &c.span.rasm;
            let named = !rasm.is_empty() || c.forms.iter().any(|(_, f)| f.combo().is_some_and(|c| !c.is_empty()));
            let label = own.filter(|_| named);
            let mut cites: Vec<String> = rasm.iter().flat_map(|f| f.cite.split("; ")).map(String::from).collect();
            if cites.is_empty() {
                cites = waqf_pages(label.as_deref().unwrap_or("")).into_iter().map(String::from).collect();
            }
            let again = e.resumes(r, x, label.as_deref())?;
            let (gone, ways) = (hamzah_rules(&c, &default)?, c.ways(&default)?.map(WaysRow::from));
            let lengths = lengths(&c, &default)?;
            unread = unread_keys(&c, &default, &gone);
            forms.push(Formed { label, cites, words: Some(words), gone, moved: Moved::default(), ways, lengths, again });
        }
        drop(default);
        // (an option one form does not read is held to the words of every form)
        let one = forms.len() == 1;
        for f in forms.iter_mut().filter(|f| f.words.is_some()) {
            let form = f.label.as_deref().filter(|_| !one).map(waqf).unwrap_or_default();
            f.moved = moved(&c, &form, &unread)?;
        }
        let by = Self::by_value(&c, x)?;
        if by.is_some() && forms.len() > 1 {
            return Err(format!("{} {x}: an option drawn at the stop, and more than one stop form", r.name()));
        }
        let joined = e.read_at(r, x, true).len() < e.read_at(r, x, false).len();
        Ok(StopRead { first, forms, default: at, options: Options::of(&c, |_, _| false), by, joined })
    }
    /// The word by each value of its option that only a stop draws, if it has one.
    fn by_value(c: &Choices<'static>, x: Slot) -> Res<Option<ByValue>> {
        let asked = c.sites.iter().map(|s| &c.ran.asked[*s]);
        let mut own = asked.filter(|a| c.span.all[a.i] == x && DRAWN_AT_STOP.contains(&a.answer.base));
        let Some(key) = own.next().map(|a| a.answer.key) else { return Ok(None) };
        let ways = c.avail.get(&key).ok_or_else(|| format!("{x}: {key} is asked and not offered"))?;
        let mut values = vec![];
        for (n, (value, pages)) in ways.iter().enumerate() {
            let words = |v: &str| c.words(&c.resolve(&Chosen::from([(key.to_string(), v.into())]), true)?, true);
            values.push((value.clone(), pages.clone(), (n > 0).then(|| words(value)).transpose()?));
        }
        Ok(Some(ByValue { key, values }))
    }

    /// The words of a start on `y` that an option moves, by any of the ways to start, read by every value of it (`start`).
    fn start_moved(&self, y: Slot, on: bool, key: ChoiceKey) -> Res<HashSet<Slot>> {
        let i = self.e.place(self.rawi, y)?;
        let near = self.order[i..self.order.len().min(i + AFTER + 1)].iter().take_while(|s| s.surah() == y.surah());
        let forms = self.e.begun(self.rawi, Ref::words(y, *near.last().unwrap_or(&y)), Some(!on))?;
        let mut out = HashSet::default();
        for f in &forms {
            let c = &f.passage;
            let Some(ways) = c.avail.get(&key).filter(|w| w.len() > 1) else { continue };
            let form = f.form.choice(y);
            let was = c.words(&c.resolve(&form, true)?, true)?;
            for (value, _) in ways.iter() {
                let mut chosen = form.clone();
                chosen.insert(key.to_string(), value.clone());
                match c.resolve(&chosen, true) {
                    Ok(r) => out.extend(was.iter().zip(&c.words(&r, true)?).filter(|(a, b)| a != b).map(|(a, _)| a.slot)),
                    Err(_) => out.extend(was.iter().map(|w| w.slot)),
                }
            }
        }
        Ok(out)
    }

    /// `on`: the page goes on after the sūrah, whose last word is then read joined to the next, as the page has it.
    fn start(&self, y: Slot, on: bool) -> Res<Rc<StartRead>> {
        once(&self.starts, (y, on), || self.read_start(y, on))
    }
    fn read_start(&self, y: Slot, on: bool) -> Res<StartRead> {
        let i = self.e.place(self.rawi, y)?;
        let near = self.order[i..self.order.len().min(i + AFTER + 1)].iter().take_while(|s| s.surah() == y.surah());
        let forms = self.e.begun(self.rawi, Ref::words(y, *near.last().unwrap_or(&y)), Some(!on))?;
        // (what every way of his to start on the word sets is no option at it)
        let set = |s: Slot, k: Key| s == y && forms.iter().all(|f| f.form.sets(k.name()));
        let options = Options::of(&forms[0].passage, set);
        let two = |f: Begun<'static>| {
            let mut words = f.words;
            // (the passage's last word only where it ends the sūrah)
            if words.len() > 2 {
                words.truncate(2);
            }
            (f.form.label, f.cites, words)
        };
        Ok(StartRead { forms: forms.into_iter().map(two).collect(), options })
    }
}

// --- one page --------------------------------------------------------------------------------------------------------

/// What a field of a word's item becomes.
#[derive(Clone, PartialEq, Eq, Hash, Debug)]
enum Change<T> {
    To(T),
    /// The item has no such field.
    Gone,
}

/// Whether an item has the field.
trait Given {
    fn given(&self) -> bool;
}
impl Given for bool {
    fn given(&self) -> bool {
        *self
    }
}
impl<T> Given for Option<T> {
    fn given(&self) -> bool {
        self.is_some()
    }
}
impl<T> Given for Vec<T> {
    fn given(&self) -> bool {
        !self.is_empty()
    }
}

macro_rules! delta {
    ($(#[$m:meta])* $always:ident: $a:ty, $($f:ident: $t:ty),+ $(,)?) => {
        $(#[$m])*
        #[derive(Clone, PartialEq, Eq, Hash, Debug, Default)]
        pub struct Delta {
            /// Every item has it, if none is written.
            $always: Option<$a>,
            $($f: Option<Change<$t>>),+
        }
        impl Delta {
            pub fn of(base: &WordItem<At>, item: &WordItem<At>) -> Delta {
                Delta {
                    $always: (base.$always != item.$always).then(|| item.$always.clone()),
                    $($f: (base.$f != item.$f).then(|| {
                        if item.$f.given() { Change::To(item.$f.clone()) } else { Change::Gone }
                    })),+
                }
            }
            /// The item, from the page's own.
            pub fn on(&self, base: &WordItem<At>) -> WordItem<At> {
                let mut out = base.clone();
                if let Some(v) = &self.$always {
                    out.$always = v.clone();
                }
                $(match &self.$f {
                    None => {}
                    Some(Change::To(v)) => out.$f = v.clone(),
                    Some(Change::Gone) => out.$f = <$t>::default(),
                })+
                out
            }
        }
        /// The fields that change, then those the item lacks, null.
        impl Serialize for Delta {
            fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
                let mut m = s.serialize_map(None)?;
                if let Some(v) = &self.$always {
                    m.serialize_entry(stringify!($always), v)?;
                }
                $(if let Some(Change::To(v)) = &self.$f {
                    m.serialize_entry(stringify!($f), v)?;
                })+
                $(if let Some(Change::Gone) = &self.$f {
                    m.serialize_entry(stringify!($f), &())?;
                })+
                m.end()
            }
        }
        impl Delta {
            fn field<'de, M: MapAccess<'de>>(&mut self, name: &str, m: &mut M) -> Result<(), M::Error> {
                match name {
                    stringify!($always) => self.$always = Some(m.next_value()?),
                    $(stringify!($f) => self.$f = Some(change(m)?),)+
                    _ => return Err(de::Error::custom(format!("{name:?} is no field a stop changes"))),
                }
                Ok(())
            }
        }
    };
}
fn change<'de, M: MapAccess<'de>, T: DeserializeOwned>(m: &mut M) -> Result<Change<T>, M::Error> {
    Ok(m.next_value::<Option<T>>()?.map_or(Change::Gone, Change::To))
}

delta! {
    /// A word's item at a stop as the fields in which it differs from the page's own item of the word.
    text: Option<String>,
    pause: Option<Pause>,
    added: bool,
    hafs: Option<String>,
    marks: Vec<Mark<At>>,
    bars: Vec<At>,
    dot: Vec<Range>,
    overline: bool,
    sajdah: Option<usize>,
    farsh: bool,
    diff: Vec<Range>,
    rules: Vec<Own>,
    notes: Vec<Note<At>>,
}

impl<'de> Deserialize<'de> for Delta {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Delta, D::Error> {
        struct Fields;
        impl<'de> Visitor<'de> for Fields {
            type Value = Delta;
            fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str("the changed fields of a word's item")
            }
            fn visit_map<M: MapAccess<'de>>(self, mut m: M) -> Result<Delta, M::Error> {
                let mut out = Delta::default();
                while let Some(k) = m.next_key::<String>()? {
                    out.field(&k, &mut m)?;
                }
                Ok(out)
            }
        }
        d.deserialize_map(Fields)
    }
}

/// The words a stop redraws, each with its change `D`.
pub type Drawn<D> = IndexMap<Slot, D>;
/// A way to stop on a word, or to start on the next: its name, its pages, and the words it redraws.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Form<T>(pub Option<String>, pub Vec<String>, pub T);
/// Where he starts again after a stop: the word, the rest of it where he starts inside it, and the pages.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Again(pub Slot, pub Option<String>, pub Vec<String>);
/// An option on a word the stop redraws, with its values, the default first.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct StopKey(pub String, pub Vec<String>);

/// The stop on a word.
#[derive(Clone, PartialEq, Debug)]
pub struct Stop {
    /// In the engine's order. None: the engine refuses the form with the other options at their default.
    pub forms: Vec<Form<Option<Drawn<Delta>>>>,
    pub default: usize,
    pub keys: Vec<StopKey>,
    /// The options on a word it redraws that move nothing of what it redraws, shown by reading it at each value: the stop is
    /// drawn whatever they are, though the pack has them on that word.
    pub still: Vec<String>,
    /// Of a word with one form.
    pub end: Option<End>,
    /// By form; empty where no form has any.
    pub ways: Vec<Option<WaysRow>>,
    /// Of a word with one form.
    pub lengths: Option<Lengths<WaysRow>>,
    /// By form; empty where he starts again at the next word after each.
    pub again: Vec<Option<Again>>,
    /// The ways to start on the next word, where they have names: the first is the one the forms draw, with no words.
    pub starts: Vec<Form<Drawn<Delta>>>,
    /// The word by each value of its option that only a stop draws ([`DRAWN_AT_STOP`]).
    pub by: Option<By<Drawn<Delta>>>,
    /// He has another reading of the word that is read joined only (`joined_only` of `waqf_rasm.yaml`): where the reader
    /// chose it, the stop still has the word as the forms draw it, by the first.
    pub joined: bool,
}
/// An option of the stop's word, and its values: each with its pages and the words it draws otherwise than the first,
/// which the form draws.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct By<T>(pub String, pub Vec<(String, Vec<String>, T)>);

/// The stops of a page.
#[derive(Clone, PartialEq, Debug)]
pub struct PageStops {
    /// Of the page view they are made against ([`base_hash`]): a client draws them on no other.
    pub base: String,
    pub stops: IndexMap<Slot, Stop>,
    /// The word before the page's first in its sūrah, and the stop on it as far as the page has it: the fresh start on the
    /// first word. Its one form is the default.
    pub before: Option<(Slot, Stop)>,
    /// Of the words a reader may have a stop drawn on unasked, every two so near that the stops on them are not each its
    /// own words.
    pub near: Vec<Near<Delta>>,
}

/// The stops on two words, the first before the second, by their default forms: the words after the first, up to the second,
/// that are then not as the one stop or the other alone has them.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Near<D>(pub Slot, pub Slot, pub Drawn<D>);

impl Stop {
    /// What its default form draws.
    fn drawn(&self) -> Option<&Drawn<Delta>> {
        self.forms.get(self.default)?.2.as_ref()
    }
}

impl PageStops {
    /// The page's items with a stop on each of these words by its default form, put together from the stops of one word each
    /// as a client does it (`web/src/stops.ts` `composed`). A word is the last stop's before it to redraw, as a start, and
    /// the next one's, as a stop or the word before one: no other's. In the order of the muṣḥaf; the word before the page may
    /// be the first.
    pub fn together(&self, base: &[WordItem<At>], on: &[Slot]) -> Res<Vec<WordItem<At>>> {
        let drawn = |x: &Slot| {
            let before = self.before.as_ref().filter(|b| b.0 == *x).map(|b| &b.1);
            let stop = before.or(self.stops.get(x)).ok_or_else(|| format!("no stop on {x}"))?;
            stop.drawn().ok_or_else(|| format!("{x}: the default form is refused"))
        };
        let item = |w: &WordItem<At>| {
            let i = on.partition_point(|x| *x < w.slot);
            let (last, next) = (i.checked_sub(1).map(|i| &on[i]), on.get(i));
            let both = self.near.iter().find(|n| Some(&n.0) == last && Some(&n.1) == next);
            let of = |x: Option<&Slot>| Ok::<_, String>(x.map(drawn).transpose()?.and_then(|d| d.get(&w.slot)));
            Ok(match (both.and_then(|n| n.2.get(&w.slot)), of(last)?, of(next)?) {
                (Some(d), ..) | (None, Some(d), None) | (None, None, Some(d)) => d.on(w),
                (None, None, None) => w.clone(),
                _ => return Err(format!("{} is redrawn by two stops, and nothing says how it is with both", w.slot)),
            })
        };
        base.iter().map(item).collect()
    }
}

/// The first 16 hex digits of the sha256 of a view's canonical JSON.
pub fn base_hash(v: &View<At>) -> Res<String> {
    view_hash(&serde_json::to_value(v).map_err(|e| e.to_string())?)
}
/// The same of a view as a file has it.
pub fn view_hash(v: &serde_json::Value) -> Res<String> {
    let json = canonical::json(v)?;
    Ok(Sha256::digest(json.as_bytes())[..8].iter().map(|b| format!("{b:02x}")).collect())
}

/// The items of the words of a view, in order.
fn items(v: View<At>) -> Vec<WordItem<At>> {
    let all = v.lines.into_iter().flat_map(|l| l.items.unwrap_or_default());
    all.filter_map(|i| if let Item::Word(w) = i { Some(w) } else { None }).collect()
}

/// A page of a rāwī's as he reads it, to put the words of other readings in.
struct Canvas<'a> {
    x: &'a Render,
    page: u32,
    rawi: Rawi,
    read: Read,
    words: Rc<Words>,
    hafs: Rc<Words>,
    view: View<At>,
    /// The page's own items, and the place of a word among them.
    base: Vec<WordItem<At>>,
    place: HashMap<Slot, usize>,
}
type Put<'w> = HashMap<Slot, &'w Word<'static>>;

impl<'a> Canvas<'a> {
    fn new(x: &'a Render, own: &Reads, hafs: &Reads, page: u32) -> Res<Canvas<'a>> {
        let read = x.read_of(own.rawi, x.l.page(page)?, &Chosen::new())?;
        let (words, his) = (own.read(read)?, hafs.read(read)?);
        let view = packed(&x.view(own.rawi, Some(page), x.l.page(page)?, &Chosen::new(), &words, &his)?)?;
        let base = items(view.clone());
        let place = base.iter().enumerate().map(|(i, w)| (w.slot, i)).collect();
        Ok(Canvas { x, page, rawi: own.rawi, read, words, hafs: his, view, base, place })
    }
    /// The page's items with these words, the rāwī's and Ḥafṣ's, in place of its own.
    fn with<'w>(&'w self, mine: &Put<'w>, his: &Put<'w>) -> Res<Vec<WordItem<At>>> {
        let words: Vec<&Word> = self.words.iter().map(|w| put(mine, w)).collect();
        let hafs: Vec<&Word> = self.hafs.iter().map(|w| put(his, w)).collect();
        let rows = self.x.l.page(self.page)?;
        Ok(items(packed(&self.x.view(self.rawi, Some(self.page), rows, &Chosen::new(), &words, &hafs)?)?))
    }
}
fn put<'w>(with: &Put<'w>, w: &'w Word<'static>) -> &'w Word<'static> {
    with.get(&w.slot).copied().unwrap_or(w)
}

/// A stop on a word of the page, with Ḥafṣ's own on it where he reads it.
struct Plan {
    x: Slot,
    stop: Rc<StopRead>,
    start: Option<Rc<StartRead>>,
    his: Option<Rc<StopRead>>,
    his_start: Option<Rc<StartRead>>,
}

impl Plan {
    fn new(own: &Reads, hafs: &Reads, page: &Canvas, x: Slot) -> Res<Plan> {
        let on = page.base.last().is_some_and(|w| w.slot.surah() != x.surah());
        let start = |r: &Reads| r.next(x).map(|y| r.start(y, on)).transpose();
        let his = hafs.has(x).then(|| hafs.stop(x)).transpose()?;
        Ok(Plan { x, stop: own.stop(x)?, start: start(own)?, his, his_start: start(hafs)? })
    }
    /// Puts the words of a form of the stop in, and Ḥafṣ's beside them; false where the engine refuses the form.
    fn put<'w>(&'w self, k: usize, (own, hafs): (&Reads, &Reads), mine: &mut Put<'w>, his: &mut Put<'w>) -> bool {
        let Some(form) = self.stop.forms.get(k) else { return false };
        let Some(words) = &form.words else { return false };
        // (a passage's first word is read as a start: not the page's word, but where it opens the sūrah)
        let joined = |r: &Reads, first: Slot, s: Slot| s != first || s == self.x || r.opens(s);
        let words = words.iter().filter(|w| joined(own, self.stop.first, w.slot));
        let mut here: Put = words.map(|w| (w.slot, w)).collect();
        if let Some(start) = self.start.as_ref().filter(|_| form.again.is_none()) {
            here.extend(start.forms[0].2.iter().map(|w| (w.slot, w)));
        }
        if let Some(h) = &self.his {
            let words = h.forms[h.default].words.iter().flatten().filter(|w| joined(hafs, h.first, w.slot));
            let words = words.filter(|w| here.contains_key(&w.slot) || w.slot == self.x);
            his.extend(words.map(|w| (w.slot, w)));
        }
        if let Some(h) = &self.his_start {
            his.extend(h.forms[0].2.iter().filter(|w| here.contains_key(&w.slot)).map(|w| (w.slot, w)));
        }
        mine.extend(here);
        true
    }
    /// The page's items with the stops on two words near each other, `self` before `b`, by their default forms: up to the
    /// first and from the second on as each alone has them, and between them one short passage, begun and stopped. None where
    /// he does not go on from the first at the word after it.
    fn with(&self, b: &Plan, page: &Canvas, reads: (&Reads, &Reads)) -> Res<Option<Vec<WordItem<At>>>> {
        let (first, k) = (&self.stop.forms[self.stop.default], b.stop.default);
        if first.again.is_some() {
            return Ok(None);
        }
        let (own, hafs) = reads;
        let between = |r: &Reads| -> Res<(Words, Unread)> {
            let y = r.next(self.x).filter(|y| r.has(b.x) && *y <= b.x);
            Ok(y.map(|y| r.passage(y, b.x, true)).transpose()?.unwrap_or_default())
        };
        let ((mid, gone), (his_mid, _)) = (between(own)?, between(hafs)?);
        let [(mut mine, mut his), (from, his_from)] = <[(Put, Put); 2]>::default();
        let (mut mine2, mut his2) = (from, his_from);
        if !self.put(self.stop.default, reads, &mut mine, &mut his) || !b.put(k, reads, &mut mine2, &mut his2) {
            return Ok(None);
        }
        for (put, mid, after) in [(&mut mine, &mid, mine2), (&mut his, &his_mid, his2)] {
            put.retain(|s, _| *s <= self.x);
            put.extend(mid.iter().map(|w| (w.slot, w)));
            put.extend(after.into_iter().filter(|(s, _)| *s > b.x));
        }
        let mut items = page.with(&mine, &his)?;
        writing_only(&mut items, self.x, &first.gone);
        writing_only(&mut items, b.x, &gone);
        Ok(Some(items))
    }
    /// The options on a word the stop redraws, in its reading; `drawn`: by form (its place), the words it redraws. One whose
    /// rule the form does not read is named only where another value of it moves a word the form redraws.
    fn keys(&self, drawn: &[(usize, HashSet<Slot>)]) -> Vec<StopKey> {
        let mut out: ByKey<&Vec<String>> = ByKey::default();
        let on = |o: &Options, k: &ChoiceKey, d: &HashSet<Slot>| o.sites.get(k).is_some_and(|s| !s.is_disjoint(d));
        let read = |k: &ChoiceKey| {
            drawn.iter().any(|(n, d)| match self.stop.forms[*n].moved.get(k) {
                Some(moved) => !moved.is_disjoint(d),
                None => on(&self.stop.options, k, d),
            })
        };
        out.extend(self.stop.options.keys.iter().filter(|(k, _)| read(k)).map(|(k, w)| (*k, w)));
        for o in self.start.iter().map(|s| &s.options) {
            for (k, wujuh) in o.keys.iter().filter(|(k, _)| drawn.iter().any(|(_, d)| on(o, k, d))) {
                out.entry(*k).or_insert(wujuh);
            }
        }
        // (one the stop itself draws by each value is no option it is read at the default of)
        let by = self.stop.by.as_ref().map(|b| b.key);
        out.into_iter().filter(|(k, _)| Some(*k) != by).map(|(k, w)| StopKey(k.to_string(), w.clone())).collect()
    }
    /// Of the options on a word the stop redraws, those shown to move nothing it redraws, whatever the form, the start and the
    /// value: read by each value ([`Moved`]), and not named by [`Plan::keys`].
    fn still(&self, own: &Reads, page: &Canvas, drawn: &[(usize, HashSet<Slot>)], starts: &[Form<Drawn<Delta>>]) -> Res<Vec<String>> {
        // (a word drawn by its own option, or by its first reading: not read here by those)
        if self.stop.by.is_some() || self.stop.joined {
            return Ok(vec![]);
        }
        let all: HashSet<Slot> =
            drawn.iter().flat_map(|(_, d)| d).copied().chain(starts.iter().flat_map(|f| f.2.keys().copied())).collect();
        let named = self.keys(drawn);
        let on = page.base.last().is_some_and(|w| w.slot.surah() != self.x.surah());
        let mut out = vec![];
        for (k, _) in &self.stop.options.keys {
            let shown = |(n, d): &(usize, HashSet<Slot>)| self.stop.forms[*n].moved.get(k).is_some_and(|m| m.is_disjoint(d));
            let name = k.to_string();
            let here = self.stop.options.sites.get(k).is_some_and(|s| !s.is_disjoint(&all));
            let read = |(n, _): &&(usize, HashSet<Slot>)| self.stop.forms[*n].words.is_some();
            if !here || named.iter().any(|x| x.0 == name) || !drawn.iter().filter(read).all(shown) {
                continue;
            }
            let start = own.next(self.x).filter(|_| self.start.is_some());
            if start.map(|y| own.start_moved(y, on, *k)).transpose()?.is_none_or(|m| m.is_disjoint(&all)) {
                out.push(name);
            }
        }
        Ok(out)
    }
    /// The word by each value of its option that only a stop draws. `form`: the words the form draws.
    fn by(&self, page: &Canvas, reads: (&Reads, &Reads), form: &Drawn<Delta>) -> Res<Option<By<Drawn<Delta>>>> {
        let Some(by) = &self.stop.by else { return Ok(None) };
        let i = *page.place.get(&self.x).ok_or_else(|| format!("{} is not on the page", self.x))?;
        let base = &page.base[i];
        let first = form.get(&self.x).map_or_else(|| base.clone(), |d| d.on(base));
        let mut out = vec![];
        for (value, pages, words) in &by.values {
            let mut drawn = Drawn::new();
            if let Some(w) = words.iter().flatten().find(|w| w.slot == self.x) {
                let (mut mine, mut his) = (Put::default(), Put::default());
                self.put(0, reads, &mut mine, &mut his);
                mine.insert(self.x, w);
                let mut its = page.with(&mine, &his)?;
                writing_only(&mut its, self.x, &self.stop.forms[0].gone);
                if its[i] != first {
                    drawn.insert(self.x, Delta::of(base, &its[i]));
                }
            }
            out.push((value.clone(), pages.clone(), drawn));
        }
        Ok(Some(By(by.key.to_string(), out)))
    }
    /// The stop on a word of the page, from what its forms draw.
    fn stop(&self, page: &Canvas, reads: (&Reads, &Reads), drawn: Vec<Option<Drawn<Delta>>>) -> Res<Stop> {
        let of_form = |d: &Option<Drawn<Delta>>| d.iter().flat_map(|d| d.keys().copied()).chain([self.x]).collect();
        let redrawn: Vec<_> = drawn.iter().map(of_form).enumerate().collect();
        let of = &self.stop.forms;
        let end = match &of[..] {
            [one] => one.words.iter().flatten().find(|w| w.slot == self.x).map(|w| End::of(w.text.as_deref())),
            _ => None,
        };
        let ways: Vec<_> = of.iter().map(|f| f.ways.clone()).collect();
        let lengths = match &of[..] {
            [one] => one.lengths.clone(),
            _ => None,
        };
        let again: Vec<_> = of.iter().map(|f| f.again.clone().map(|a| Again(a.slot, a.text, a.cites))).collect();
        let by = match drawn.first() {
            Some(Some(form)) => self.by(page, reads, form)?,
            _ => None,
        };
        let starts = self.starts(page)?;
        Ok(Stop {
            still: self.still(reads.0, page, &redrawn, &starts)?,
            forms: of.iter().zip(drawn).map(|(f, d)| Form(f.label.clone(), f.cites.clone(), d)).collect(),
            default: self.stop.default,
            keys: self.keys(&redrawn),
            end,
            ways: if ways.iter().any(|w| w.is_some()) { ways } else { vec![] },
            lengths,
            again: if again.iter().any(|a| a.is_some()) { again } else { vec![] },
            starts,
            by,
            joined: self.stop.joined,
        })
    }
    /// The stop on the word before the page, by its default form, as far as the page has it.
    fn before(&self, page: &Canvas, reads: (&Reads, &Reads)) -> Res<Stop> {
        let (mut mine, mut his) = (Put::default(), Put::default());
        let drawn: Drawn<Delta> = if self.put(self.stop.default, reads, &mut mine, &mut his) {
            let items = page.with(&mine, &his)?;
            let changed = page.base.iter().zip(&items).filter(|(a, b)| a != b);
            changed.map(|(a, b)| (a.slot, Delta::of(a, b))).collect()
        } else {
            Drawn::new()
        };
        let redrawn = [(self.stop.default, drawn.keys().copied().collect())];
        let starts = self.starts(page)?;
        Ok(Stop {
            keys: self.keys(&redrawn),
            still: self.still(reads.0, page, &redrawn, &starts)?,
            forms: vec![Form(None, vec![], Some(drawn))],
            default: 0,
            end: None,
            ways: vec![],
            lengths: None,
            again: vec![],
            starts,
            by: None,
            joined: false,
        })
    }
    /// The ways he starts on the word after the stop, where they have names, each with the words it draws otherwise
    /// than the first does.
    fn starts(&self, page: &Canvas) -> Res<Vec<Form<Drawn<Delta>>>> {
        let Some(start) = self.start.as_ref().filter(|s| s.forms[0].0.is_some()) else { return Ok(vec![]) };
        let of = |words: &Words| -> Res<Vec<WordItem<At>>> {
            let his = self.his_start.iter().flat_map(|h| &h.forms[0].2).map(|w| (w.slot, w)).collect();
            page.with(&words.iter().map(|w| (w.slot, w)).collect(), &his)
        };
        let first = if start.forms.len() > 1 { of(&start.forms[0].2)? } else { vec![] };
        let mut out = vec![];
        for (n, (label, cites, words)) in start.forms.iter().enumerate() {
            let mut drawn = Drawn::new();
            if n > 0 {
                let items = of(words)?;
                let on_page = words.iter().filter_map(|w| page.place.get(&w.slot).copied());
                for i in on_page.filter(|i| items[*i] != first[*i]) {
                    drawn.insert(items[i].slot, Delta::of(&page.base[i], &items[i]));
                }
            }
            out.push(Form(label.clone(), cites.clone(), drawn));
        }
        Ok(out)
    }
}

/// The stop on every word of a rāwī's page. `hafs`: Ḥafṣ's, the same for every rāwī of the page.
pub fn page_stops(x: &Render, own: &Reads, hafs: &Reads, page: u32) -> Res<PageStops> {
    let canvas = Canvas::new(x, own, hafs, page)?;
    let plans = canvas.base.iter().map(|w| Plan::new(own, hafs, &canvas, w.slot)).collect::<Res<Vec<_>>>()?;
    let mut drawn: Vec<Vec<Option<Drawn<Delta>>>> = plans.iter().map(|p| vec![None; p.stop.forms.len()]).collect();
    for phase in 0..STRIDE {
        let group = || (phase..plans.len()).step_by(STRIDE);
        for k in 0..group().map(|i| plans[i].stop.forms.len()).max().unwrap_or(0) {
            let (mut mine, mut his) = (Put::default(), Put::default());
            let who: Vec<usize> = group().filter(|i| plans[*i].put(k, (own, hafs), &mut mine, &mut his)).collect();
            if who.is_empty() {
                continue;
            }
            let items = canvas.with(&mine, &his)?;
            for i in who {
                let near = i.saturating_sub(BEFORE)..items.len().min(i + AFTER + 2);
                let base = &canvas.base[near.clone()];
                let mut its = items[near].to_vec();
                writing_only(&mut its, plans[i].x, &plans[i].stop.forms[k].gone);
                let changed = base.iter().zip(&its).filter(|(a, b)| a != b);
                drawn[i][k] = Some(changed.map(|(a, b)| (a.slot, Delta::of(a, b))).collect());
            }
        }
    }
    let mut stops = IndexMap::new();
    for (p, drawn) in plans.iter().zip(drawn) {
        stops.insert(p.x, p.stop(&canvas, (own, hafs), drawn)?);
    }
    let first = canvas.base.first().and_then(|w| own.before(w.slot));
    let first = first.map(|x| Plan::new(own, hafs, &canvas, x)).transpose()?;
    let mut before = first.as_ref().map(|p| Ok::<_, String>((p.x, p.before(&canvas, (own, hafs))?))).transpose()?;
    let near = near(x, &canvas, (own, hafs), first.iter().chain(&plans), before.as_ref(), &stops)?;
    // (what two stops together draw was read by the default options alone)
    for x in near.iter().flat_map(|n| [n.0, n.1]) {
        let stop = before.iter_mut().filter(|b| b.0 == x).map(|b| &mut b.1).next();
        if let Some(s) = stop.or_else(|| stops.get_mut(&x)) {
            s.still.clear();
        }
    }
    Ok(PageStops { base: base_hash(&canvas.view)?, stops, before, near })
}

/// The words of a page that a stop may be drawn on unasked: an āyah's last by the rāwī's count, and one with a pause sign,
/// the page's own or the Indo-Pak print's, whatever the sign says.
pub fn signed(x: &Render, v: &View<At>) -> HashSet<Slot> {
    let mut out: HashSet<Slot> = HashSet::default();
    let mut last = None;
    for i in v.lines.iter().filter_map(|l| l.items.as_ref()).flatten() {
        match i {
            Item::Word(w) => {
                if w.pause.is_some() || x.l.other_pauses.contains(&w.slot.spine()) {
                    out.insert(w.slot);
                }
                last = Some(w.slot);
            }
            Item::Ayah { .. } => out.extend(last),
            _ => {}
        }
    }
    out
}

/// Every two of those words whose stops together are not what each alone draws. The word before the page counts as one.
fn near<'p>(
    x: &Render,
    page: &Canvas,
    reads: (&Reads, &Reads),
    plans: impl Iterator<Item = &'p Plan>,
    before: Option<&(Slot, Stop)>,
    stops: &IndexMap<Slot, Stop>,
) -> Res<Vec<Near<Delta>>> {
    let signed = signed(x, &page.view);
    let of = |p: &'p Plan| {
        let stop = before.filter(|b| b.0 == p.x).map(|b| &b.1).or_else(|| stops.get(&p.x).filter(|_| signed.contains(&p.x)));
        Some((reads.0.at(p.x)?, p, stop?.drawn()?))
    };
    let on: Vec<_> = plans.filter_map(of).collect();
    let mut out = vec![];
    for (n, (i, a, by_a)) in on.iter().enumerate() {
        for (_, b, by_b) in on[n + 1..].iter().take_while(|(j, b, _)| j - i <= NEAR && b.x.surah() == a.x.surah()) {
            let Some(items) = a.with(b, page, reads)? else { continue };
            let mut drawn = Drawn::new();
            let between = |w: &&WordItem<At>| w.slot > a.x && w.slot <= b.x;
            for (base, it) in page.base.iter().zip(&items).filter(|(w, _)| between(w)) {
                let alone = match (by_a.get(&base.slot), by_b.get(&base.slot)) {
                    (Some(_), Some(_)) => None,
                    (Some(d), None) | (None, Some(d)) => Some(d.on(base)),
                    (None, None) => Some(base.clone()),
                };
                if alone.as_ref() != Some(it) {
                    drawn.insert(base.slot, Delta::of(base, it));
                }
            }
            if !drawn.is_empty() {
                out.push(Near(a.x, b.x, drawn));
            }
        }
    }
    Ok(out)
}

// --- the bundle: a rāwī's pages, as the packs' -----------------------------------------------------------------------

/// The names of the ends and of the lengths before them.
#[derive(Clone, PartialEq, Debug, Default, Serialize, Deserialize)]
pub struct WayLabels {
    pub ends: IndexMap<String, Label>,
    pub lengths: IndexMap<String, Label>,
}

/// Names of rules, by category and value.
pub type RuleNames = BTreeMap<String, BTreeMap<String, Label>>;

/// The stops of some pages of a rāwī, each distinct item, option and row of ways once, in the order first met.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Bundle {
    pub schema: u32,
    pub rawi: Rawi,
    pub layout: Str,
    pub bundle: String,
    /// The schema of the packs whose pages these are drawn on.
    pub pack: u32,
    /// The names of the stop forms.
    pub labels: BTreeMap<String, Label>,
    /// Of the rules of the items, by category and value.
    pub rule_names: RuleNames,
    /// Of the ways to start on the next word.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub starts: BTreeMap<String, Label>,
    /// Of the values of the options that only a stop draws, by option.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub by_names: RuleNames,
    pub ends: BTreeMap<End, Said>,
    pub ways: IndexSet<WaysRow>,
    pub way_labels: WayLabels,
    pub why: BTreeMap<String, Str>,
    pub items: IndexSet<Delta>,
    pub keys: IndexSet<StopKey>,
    pub pages: IndexMap<u32, PageRow>,
}
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct PageRow {
    pub base: String,
    pub stops: IndexMap<Slot, StopRow>,
    #[serde(rename = "b", default, skip_serializing_if = "Option::is_none")]
    pub before: Option<(Slot, StopRow)>,
    #[serde(rename = "m", default, skip_serializing_if = "Vec::is_empty")]
    pub near: Vec<Near<usize>>,
}
/// A [`Stop`] with its items, options and ways by their place in the bundle, what is empty or 0 left out.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct StopRow {
    #[serde(rename = "f")]
    pub forms: Vec<Form<Option<Drawn<usize>>>>,
    #[serde(rename = "d", default, skip_serializing_if = "is_first")]
    pub default: usize,
    #[serde(rename = "k", default, skip_serializing_if = "Vec::is_empty")]
    pub keys: Vec<usize>,
    #[serde(rename = "s", default, skip_serializing_if = "Vec::is_empty")]
    /// (by name, not by place in the bundle: it goes through the publishing as it is)
    pub still: Vec<String>,
    #[serde(rename = "e", default, skip_serializing_if = "Option::is_none")]
    pub end: Option<End>,
    #[serde(rename = "w", default, skip_serializing_if = "Vec::is_empty")]
    pub ways: Vec<Option<usize>>,
    #[serde(rename = "l", default, skip_serializing_if = "Option::is_none")]
    pub lengths: Option<Lengths<usize>>,
    #[serde(rename = "r", default, skip_serializing_if = "Vec::is_empty")]
    pub again: Vec<Option<Again>>,
    #[serde(rename = "n", default, skip_serializing_if = "Vec::is_empty")]
    pub starts: Vec<Form<Drawn<usize>>>,
    #[serde(rename = "o", default, skip_serializing_if = "Option::is_none")]
    pub by: Option<By<Drawn<usize>>>,
    #[serde(rename = "j", default, skip_serializing_if = "std::ops::Not::not")]
    pub joined: bool,
}
fn is_first(n: &usize) -> bool {
    *n == 0
}

/// The table that names a category's values: for one of [`DRAWN_AT_STOP`] its own, since the two madhhabs share a table
/// of statements and say different things.
fn table_of<'a>(x: &'a Render, category: &'a str) -> Option<&'a str> {
    if Key::parse(category).is_some_and(|k| DRAWN_AT_STOP.contains(&k)) {
        return Some(category);
    }
    let own = Key::parse(category).and_then(|k| x.m.e.st.info(k)).and_then(|k| k.table.as_deref());
    own.or_else(|| labels::listed_only(category))
}

/// The names of the rules the items carry. The card's own on a stopped word where the rāwī's catalogue of options has
/// no key of the category: a rule of the stop alone that he reads one way.
fn rule_names<'a>(x: &'a Render, l: &Labels, items: impl Iterator<Item = &'a Delta>) -> RuleNames {
    let rules = items.flat_map(|i| if let Some(Change::To(r)) = &i.rules { &r[..] } else { &[] });
    let said: BTreeSet<(&'a str, &'a str)> = rules.filter(|r| r.cat != FARSH_FEATURE).map(|r| (&*r.cat, &*r.wajh)).collect();
    let mut out = RuleNames::new();
    for (cat, wajh) in said {
        if let Some((label, _)) = l.of(wajh, table_of(x, cat)) {
            out.entry(cat.into()).or_default().insert(wajh.into(), label);
        }
    }
    out
}

fn way_labels<'a>(l: &Labels, ways: impl Iterator<Item = &'a WaysRow>) -> WayLabels {
    let (mut ends, mut lengths) = (HashSet::default(), HashSet::default());
    for (e, v) in ways.flat_map(|w| w.0.iter().chain(&w.1)) {
        ends.insert(&**e);
        lengths.extend(v.as_deref());
    }
    let of = |table, ids: HashSet<&str>| {
        let all = l.table(table).map_or(&[][..], |t| &t.wujuh);
        all.iter().filter(|w| ids.contains(&*w.id)).map(|w| (w.id.clone(), w.label.clone())).collect()
    };
    WayLabels { ends: of("rawm_ishmam", ends), lengths: of("madd_arid", lengths) }
}

/// The name of the file that has a page.
pub fn bundle_name(page: u32) -> String {
    let first = (page - 1) / pack::BUNDLE * pack::BUNDLE + 1;
    format!("p{first:03}-{:03}", first + pack::BUNDLE - 1)
}

impl Bundle {
    /// Of a rāwī's pages, in order.
    pub fn new(x: &Render, l: &Labels, rawi: Rawi, name: String, pages: Vec<(u32, PageStops)>) -> Bundle {
        let (mut items, mut keys, mut ways) = (IndexSet::new(), IndexSet::new(), IndexSet::new());
        let (mut labels, mut starts, mut ends) = (BTreeSet::new(), BTreeSet::new(), BTreeMap::new());
        let mut by_names = RuleNames::new();
        let mut out = IndexMap::new();
        for (n, p) in pages {
            let mut number = |d: Drawn<Delta>| -> Drawn<usize> {
                d.into_iter().map(|(s, i)| (s, items.insert_full(i).0)).collect()
            };
            let mut row = |s: Stop| -> StopRow {
                labels.extend(s.forms.iter().filter_map(|f| f.0.clone()));
                starts.extend(s.starts.iter().filter_map(|f| f.0.clone()));
                ends.extend(s.end.map(|e| (e, e.said())));
                for (key, value) in s.by.iter().flat_map(|b| b.1.iter().map(|v| (&b.0, &v.0))) {
                    let category = key.split_once('@').map_or(&**key, |k| k.0);
                    if let Some((label, _)) = l.of(value, Some(category)) {
                        by_names.entry(key.clone()).or_default().insert(value.clone(), label);
                    }
                }
                StopRow {
                    forms: s.forms.into_iter().map(|f| Form(f.0, f.1, f.2.map(&mut number))).collect(),
                    default: s.default,
                    keys: s.keys.into_iter().map(|k| keys.insert_full(k).0).collect(),
                    still: s.still,
                    end: s.end,
                    ways: s.ways.into_iter().map(|w| w.map(|w| ways.insert_full(w).0)).collect(),
                    lengths: s.lengths.map(|l| Lengths(l.0, l.1.into_iter().map(|(v, w)| (v, ways.insert_full(w).0)).collect())),
                    again: s.again,
                    starts: s.starts.into_iter().map(|f| Form(f.0, f.1, number(f.2))).collect(),
                    by: s.by.map(|b| By(b.0, b.1.into_iter().map(|(v, p, d)| (v, p, number(d))).collect())),
                    joined: s.joined,
                }
            };
            let stops = p.stops.into_iter().map(|(x, s)| (x, row(s))).collect();
            let before = p.before.map(|(x, s)| (x, row(s)));
            let near = p.near.into_iter().map(|Near(a, b, d)| Near(a, b, number(d))).collect();
            out.insert(n, PageRow { base: p.base, stops, before, near });
        }
        let names = |of: BTreeSet<String>, table| l.names(of.iter().map(|s| &**s), Some(table)).into_iter().collect();
        let whys = ways.iter().filter_map(|w: &WaysRow| w.2.as_deref());
        let whys = whys.filter_map(|w| Some((w.to_owned(), why(w)?.into())));
        Bundle {
            schema: SCHEMA,
            rawi,
            layout: x.l.name.into(),
            bundle: name,
            pack: pack::SCHEMA,
            labels: names(labels, WAQF),
            rule_names: rule_names(x, l, items.iter()),
            starts: names(starts, START),
            by_names,
            ends,
            way_labels: way_labels(l, ways.iter()),
            why: whys.collect(),
            ways,
            items,
            keys,
            pages: out,
        }
    }

    /// A page of it as [`page_stops`] gives it.
    pub fn page(&self, page: u32) -> Res<Option<PageStops>> {
        let Some(p) = self.pages.get(&page) else { return Ok(None) };
        fn at<T: Clone + Eq + Hash>(all: &IndexSet<T>, i: usize) -> Res<T> {
            all.get_index(i).cloned().ok_or_else(|| format!("the bundle has no row {i}"))
        }
        let items = |d: &Drawn<usize>| -> Res<Drawn<Delta>> {
            d.iter().map(|(s, i)| Ok((*s, at(&self.items, *i)?))).collect()
        };
        let stop = |s: &StopRow| -> Res<Stop> {
            let form = |f: &Form<Option<Drawn<usize>>>| {
                Ok(Form(f.0.clone(), f.1.clone(), f.2.as_ref().map(items).transpose()?))
            };
            let by = |b: &By<Drawn<usize>>| {
                let values = b.1.iter().map(|(v, p, d)| Ok((v.clone(), p.clone(), items(d)?)));
                Ok::<_, String>(By(b.0.clone(), values.collect::<Res<_>>()?))
            };
            let by_length = |l: &Lengths<usize>| {
                let of = l.1.iter().map(|(v, w)| Ok((v.clone(), at(&self.ways, *w)?)));
                Ok::<_, String>(Lengths(l.0.clone(), of.collect::<Res<_>>()?))
            };
            Ok(Stop {
                forms: s.forms.iter().map(form).collect::<Res<_>>()?,
                default: s.default,
                keys: s.keys.iter().map(|k| at(&self.keys, *k)).collect::<Res<_>>()?,
                still: s.still.clone(),
                end: s.end,
                ways: s.ways.iter().map(|w| w.map(|w| at(&self.ways, w)).transpose()).collect::<Res<_>>()?,
                lengths: s.lengths.as_ref().map(by_length).transpose()?,
                again: s.again.clone(),
                starts: s.starts.iter().map(|f| Ok(Form(f.0.clone(), f.1.clone(), items(&f.2)?))).collect::<Res<_>>()?,
                by: s.by.as_ref().map(by).transpose()?,
                joined: s.joined,
            })
        };
        let stops = p.stops.iter().map(|(x, s)| Ok((*x, stop(s)?))).collect::<Res<_>>()?;
        let before = p.before.as_ref().map(|(x, s)| Ok::<_, String>((*x, stop(s)?))).transpose()?;
        let near = p.near.iter().map(|Near(a, b, d)| Ok(Near(*a, *b, items(d)?))).collect::<Res<_>>()?;
        Ok(Some(PageStops { base: p.base.clone(), stops, before, near }))
    }

    /// The text of its file.
    pub fn json(&self) -> Res<String> {
        Ok(serde_json::to_string(self).map_err(|e| e.to_string())? + "\n")
    }
}

/// A rāwī's bundles of these pages, each a layout's; pages of the same words in two layouts are made together, so that a
/// stop is read once for both. `hafs`: Ḥafṣ's own reads, the same for every rāwī.
pub fn bundles(l: &Labels, own: &Reads, hafs: &Reads, of: &[(&Render, &[u32])]) -> Res<Vec<Bundle>> {
    let made = of.iter().map(|(x, pages)| {
        let stops = pages.iter().map(|p| {
            let s = page_stops(x, own, hafs, *p).map_err(|e| format!("{} {} p{p}: {e}", own.rawi.name(), x.l.name))?;
            Ok((*p, s))
        });
        Ok(Bundle::new(x, l, own.rawi, bundle_name(pages[0]), stops.collect::<Res<_>>()?))
    });
    made.collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    const X: Slot = Slot::new(2, 2, 2);

    pub fn rule(cat: &'static str, wajh: &'static str) -> Own {
        let (cat, wajh) = (cat.into(), wajh.into());
        Own { cat, wajh, slot: None, differs: true, text_visible: true, placed: true, off_page: false }
    }
    pub fn word(slot: Slot, text: &str, rules: Vec<Own>) -> WordItem<At> {
        WordItem {
            slot,
            text: Some(text.into()),
            pause: None,
            added: false,
            hafs: None,
            marks: vec![],
            bars: vec![],
            dot: vec![],
            overline: false,
            sajdah: None,
            farsh: false,
            diff: vec![],
            rules,
            notes: vec![],
        }
    }

    #[test]
    fn a_delta_gives_the_item_back() {
        let base = WordItem { farsh: true, bars: vec![At(X, 0)], ..word(X, "ب", vec![rule("badal", "qasr")]) };
        let item = WordItem { sajdah: Some(0), ..word(X, "ت", vec![]) };
        let d = Delta::of(&base, &item);
        assert_eq!(d.on(&base), item);
        let json = serde_json::to_string(&d).unwrap();
        assert_eq!(json, r#"{"text":"ت","sajdah":0,"bars":null,"farsh":null,"rules":null}"#);
        assert_eq!(serde_json::from_str::<Delta>(&json).unwrap(), d);
        assert_eq!(Delta::of(&base, &base), Delta::default());
        assert!(serde_json::from_str::<Delta>(r#"{"other":1}"#).is_err());
    }

    #[test]
    fn a_stopped_word_lists_what_the_stop_reads() {
        let y = Slot::new(2, 2, 3);
        let rules = ["munfasil", "imala_listed", "badal", "imala_listed_stop", "madd_arid"];
        let rules = rules.map(|c| rule(c, "w")).to_vec();
        let bars = vec![At(X, 3), At(X, 1), At(X, 0), At(y, 0)];
        let near = WordItem { bars, ..word(y, "ب", vec![rule("munfasil", "w")]) };
        let marks = [2, 4].map(|k| Mark { rule: At(X, k), cp: vec![[0, 1]] }).to_vec();
        let mut its = [WordItem { marks, ..word(X, "ب", rules) }, near];
        writing_only(&mut its, X, &Unread { own: HashSet::from_iter([2]), ..Unread::default() });
        let left: Vec<&str> = its[0].rules.iter().map(|r| &*r.cat).collect();
        assert_eq!(left, ["imala_listed", "madd_arid"]);
        assert_eq!(its[0].marks, [Mark { rule: At(X, 1), cp: vec![[0, 1]] }]);
        // (the listed imālah of the stop is the word's own: one line)
        assert_eq!(its[1].bars, [At(X, 0), At(y, 0)]);
        assert_eq!(its[1].rules.len(), 1);
    }

    #[test]
    fn hamzahs_changed_at_the_stop() {
        let of = |t: &str| decode(t).unwrap().segs;
        assert_eq!(changed_hamzahs(&of("ءبء"), &of("ءبا")), HashSet::from_iter([2]));
        assert_eq!(changed_hamzahs(&of("ءبء"), &of("ءبء")), HashSet::default());
        let mut eased = of("ءبء");
        eased[0].tashil = true;
        assert_eq!(changed_hamzahs(&of("ءبء"), &eased), HashSet::from_iter([0]));
        // (eased in waṣl: kept by a stop that leaves it so, whatever is done to the other, and changed by one that does not)
        assert_eq!(changed_hamzahs(&eased, &eased), HashSet::default());
        let mut both = eased.clone();
        both[2].tashil = true;
        assert_eq!(changed_hamzahs(&eased, &both), HashSet::from_iter([2]));
        assert_eq!(changed_hamzahs(&eased, &of("ءبء")), HashSet::from_iter([0]));
    }

    #[test]
    fn ends() {
        let of = |t| End::of(Some(t));
        assert_eq!([of("بَة"), of("بٌ"), of("بُ")], [End::Taa, End::Tanwin, End::Vowel]);
        assert_eq!([of("بً"), of("بًا")], [End::TanwinFath; 2]);
        assert_eq!([of("ب"), of("بُو"), End::of(None)], [End::Sakin, End::Same, End::Same]);
    }

    #[test]
    fn names_of_bundles() {
        assert_eq!([1, 8, 9, 604].map(bundle_name), ["p001-008", "p001-008", "p009-016", "p601-608"]);
    }
}
