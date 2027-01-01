//! The readings at a stop: the forms of the word stopped on, how its last letter is read, the options that move it, and the
//! start on the word after it.
use super::unread::{Unread, hamzah_rules};
use super::{AFTER, BEFORE};
use crate::choices::{Choices, Resolved};
use crate::data::Res;
use crate::decode::decode;
use crate::ends;
use crate::engine::Engine;
use crate::labels::waqf_pages;
use crate::page::{Read, Str};
use crate::rawi::Rawi;
use crate::seg::{Seg, Silent, Vowel};
use crate::slot::Slot;
use crate::span::{Chosen, Ref};
use crate::starts::{Begun, Resume};
use crate::statements::ChoiceKey;
use crate::vocab::Key;
use crate::words::Word;
use foldhash::{HashMap, HashSet};
use serde::{Deserialize, Serialize};
use std::cell::RefCell;
use std::hash::Hash;
use std::rc::Rc;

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
    pub(super) fn said(self) -> Said {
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
pub(super) fn why(id: &str) -> Option<&'static str> {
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

pub(super) fn lengths(c: &Choices, read: &Resolved) -> Res<Option<Lengths<WaysRow>>> {
    let of = |(key, by): ends::ByLength| Lengths(key, by.into_iter().map(|(v, w)| (v.into(), w.into())).collect());
    Ok(c.ways_by_badal(read)?.map(of))
}

pub(super) type Words = Vec<Word<'static>>;
/// The options with a choice of values, and the words they are on.
pub(super) struct Options {
    pub(super) keys: Vec<(ChoiceKey, Vec<String>)>,
    pub(super) sites: HashMap<ChoiceKey, HashSet<Slot>>,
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
pub(super) type Moved = HashMap<ChoiceKey, HashSet<Slot>>;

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
pub(super) fn moved(c: &Choices<'static>, form: &Chosen, keys: &[ChoiceKey]) -> Res<Moved> {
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
pub(super) struct Formed {
    pub(super) label: Option<String>,
    pub(super) cites: Vec<String>,
    /// None: the engine refuses the form with the other options at their default.
    pub(super) words: Option<Words>,
    /// The rules of the word that the form does not read.
    pub(super) gone: Unread,
    pub(super) moved: Moved,
    pub(super) ways: Option<WaysRow>,
    pub(super) lengths: Option<Lengths<WaysRow>>,
    pub(super) again: Option<Resume>,
}
pub(super) struct StopRead {
    pub(super) first: Slot,
    pub(super) forms: Vec<Formed>,
    pub(super) default: usize,
    pub(super) options: Options,
    pub(super) by: Option<ByValue>,
    /// See [`Stop::joined`].
    pub(super) joined: bool,
}
/// The word stopped on by each value of an option that only a stop draws (`Stated::drawn_at_stop`): the value, its pages, and
/// the words. The first is the default, whose words are the form's.
pub(super) struct ByValue {
    pub(super) key: ChoiceKey,
    pub(super) values: Vec<(String, Vec<String>, Option<Words>)>,
}
pub(super) struct StartRead {
    /// The word and the one after it, by each way he starts on it: the way's name, its pages, the words.
    pub(super) forms: Vec<(Option<String>, Vec<String>, Words)>,
    pub(super) options: Options,
}

type Kept<K, V> = RefCell<HashMap<K, Rc<V>>>;

/// One rāwī's stops and starts, each read once. None of them depends on a layout.
pub struct Reads {
    pub(super) e: &'static Engine,
    pub(super) rawi: Rawi,
    pub(super) order: &'static [Slot],
    stops: Kept<Slot, StopRead>,
    starts: Kept<(Slot, bool), StartRead>,
    start_moved: Kept<(Slot, bool, ChoiceKey), HashSet<Slot>>,
    /// Whole passages, for the pages and the checks.
    pages: Kept<Read, Words>,
    begun: Kept<Read, Words>,
    passages: Kept<(Slot, Slot, bool), Passage>,
}
/// The words of a passage that stops, and the rules of the word stopped on that the stop does not read.
pub(super) type Passage = (Words, Unread);

/// A choice of the stop's form.
pub(super) fn waqf(label: &str) -> Chosen {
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
        let (stops, starts, start_moved, pages, begun, passages) = Default::default();
        Reads { e, rawi, order: &e.reads[rawi.index()], stops, starts, start_moved, pages, begun, passages }
    }
    pub(super) fn at(&self, s: Slot) -> Option<usize> {
        self.order.binary_search(&s).ok()
    }
    pub(super) fn has(&self, s: Slot) -> bool {
        self.at(s).is_some()
    }
    /// The word before it in its sūrah.
    pub(super) fn before(&self, s: Slot) -> Option<Slot> {
        let i = self.at(s)?.checked_sub(1)?;
        Some(self.order[i]).filter(|b| b.surah() == s.surah())
    }
    /// The word after it in its sūrah.
    pub(super) fn next(&self, s: Slot) -> Option<Slot> {
        self.order.get(self.at(s)? + 1).copied().filter(|n| n.surah() == s.surah())
    }
    /// It is its sūrah's first word.
    pub(super) fn opens(&self, s: Slot) -> bool {
        self.at(s).is_none_or(|i| i == 0 || self.order[i - 1].surah() != s.surah())
    }
    /// The first word of the passage that stops on `x`.
    pub(super) fn from(&self, x: Slot) -> Res<Slot> {
        let i = self.e.place(self.rawi, x)?;
        let near = self.order[i.saturating_sub(BEFORE)..=i].iter().rev().take_while(|s| s.surah() == x.surah());
        Ok(*near.last().unwrap_or(&x))
    }

    /// A passage's words with their marks.
    pub(super) fn read(&self, at: Read) -> Res<Rc<Words>> {
        let none = Chosen::new();
        once(&self.pages, at, || Ok(self.e.choices(self.rawi, at.at, at.stop, &none, true)?.read(&none, true)?))
    }
    /// The same of one that begins with a fresh start, by his default way.
    pub(super) fn read_begun(&self, at: Read) -> Res<Rc<Words>> {
        once(&self.begun, at, || Ok(self.e.begun_first(self.rawi, at.at, at.stop)?.words))
    }

    /// The words from `y` to a stop on `x`, by the default forms, `y` a fresh start (`begun`) or the first of a longer
    /// passage; and the rules of `x` the stop does not read.
    pub(super) fn passage(&self, y: Slot, x: Slot, begun: bool) -> Res<Rc<Passage>> {
        once(&self.passages, (y, x, begun), || self.read_passage(y, x, begun))
    }
    fn read_passage(&self, y: Slot, x: Slot, begun: bool) -> Res<Passage> {
        let (e, at) = (self.e, Ref::words(y, x));
        if begun {
            let b = e.begun_first(self.rawi, at, Some(true))?;
            let gone = hamzah_rules(&b.passage, &b.passage.resolve(&b.form.choice(y), true)?)?;
            return Ok((b.words, gone));
        }
        let c = e.choices(self.rawi, at, Some(true), &Chosen::new(), true)?;
        let read = c.resolve(&Chosen::new(), true)?;
        Ok((c.words(&read, true)?, hamzah_rules(&c, &read)?))
    }

    pub(super) fn stop(&self, x: Slot) -> Res<Rc<StopRead>> {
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
        let mut own = asked.filter(|a| c.span.all[a.i] == x && a.answer.base.stated().drawn_at_stop);
        let Some(key) = own.next().map(|a| a.answer.key) else { return Ok(None) };
        let ways = c.avail.get(&key).ok_or_else(|| format!("{x}: {key} is asked and not offered"))?;
        let mut values = vec![];
        for (n, (value, pages)) in ways.iter().enumerate() {
            let words = |v: &str| c.words(&c.resolve(&Chosen::from([(key.to_string(), v.into())]), true)?, true);
            values.push((value.clone(), pages.clone(), (n > 0).then(|| words(value)).transpose()?));
        }
        Ok(Some(ByValue { key, values }))
    }

    /// `y` and the words after it that a start on it may move, read by every way to start; `on` as in [`Reads::start`].
    fn begun(&self, y: Slot, on: bool) -> Res<Vec<Begun<'static>>> {
        let i = self.e.place(self.rawi, y)?;
        let near = self.order[i..self.order.len().min(i + AFTER + 1)].iter().take_while(|s| s.surah() == y.surah());
        self.e.begun(self.rawi, Ref::words(y, *near.last().unwrap_or(&y)), Some(!on))
    }
    /// The words of a start on `y` that an option moves, by any of the ways to start, read by every value of it (`start`).
    pub(super) fn start_moved(&self, y: Slot, on: bool, key: ChoiceKey) -> Res<Rc<HashSet<Slot>>> {
        once(&self.start_moved, (y, on, key), || self.read_start_moved(y, on, key))
    }
    fn read_start_moved(&self, y: Slot, on: bool, key: ChoiceKey) -> Res<HashSet<Slot>> {
        let forms = self.begun(y, on)?;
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
    pub(super) fn start(&self, y: Slot, on: bool) -> Res<Rc<StartRead>> {
        once(&self.starts, (y, on), || self.read_start(y, on))
    }
    fn read_start(&self, y: Slot, on: bool) -> Res<StartRead> {
        let forms = self.begun(y, on)?;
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
