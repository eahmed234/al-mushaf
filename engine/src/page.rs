//! The page view: one page of one reading as plain JSON, for a renderer that knows no qirāʾāt (docs/render.md has the
//! schema, field by field). This module reshapes the engine's words and knows no rule.
//!
//! A page is read as whole āyahs, begun one before it, and joined to the word after it: a page's end is no stop, but where it
//! ends a sūrah. The words before the page and after it are context and are not in the view. Ḥafṣ's reading, which the
//! view compares with, is read over the same span with the same stop.
use crate::api::Mushaf;
use crate::data::Res;
use crate::diff::{self, Tag};
use crate::joins;
use crate::layout::{Font, Layout, Row, RowKind, Ruku, Source};
use crate::rawi::Rawi;
use crate::records::Word;
use crate::rules::Join;
use crate::slot::Slot;
use crate::span::{Chosen, Ref};
use crate::text;
use crate::vocab::Key;
use foldhash::{HashMap, HashSet};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use std::borrow::{Borrow, Cow};
use std::collections::BTreeMap;

pub const SCHEMA: u32 = 5;
const HIZB: &str = "\u{6de}";
pub(crate) const SAJDAH: char = '\u{6e9}';

/// A text of the engine's, or one read from a file.
pub type Str = Cow<'static, str>;
/// Code points of a text, the end not in it.
pub type Range = [usize; 2];

fn no(b: &bool) -> bool {
    !*b
}
fn some<'de, D: serde::Deserializer<'de>, T: Deserialize<'de>>(d: D) -> Result<Option<T>, D::Error> {
    T::deserialize(d).map(Some)
}

/// A page of a reading. `R` is how it names a rule: its number, or in a pack its word and its place there (`pack.rs`),
/// where the rules and the notes are with their words and there is no choice.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct View<R> {
    pub schema: u32,
    pub rawi: Rawi,
    pub layout: Str,
    pub page: Option<u32>,
    /// The page's first and last words of the muṣḥaf.
    #[serde(rename = "ref")]
    pub at: String,
    pub ayah_count: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub choice: Option<BTreeMap<String, String>>,
    pub font: Font,
    pub signs: Source,
    pub ruku: Marks,
    pub lines: Vec<Line<Item<R>>>,
    #[serde(default = "none", skip_serializing_if = "Option::is_none")]
    pub rules: Option<Vec<Rule<R>>>,
    #[serde(default = "none", skip_serializing_if = "Option::is_none")]
    pub notes: Option<Vec<Note<R>>>,
}
fn none<T>() -> Option<T> {
    None
}

/// The rukūʿ marks of the 13-line Indo-Pak print, the same for every rāwī.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Marks {
    pub set: Str,
    pub file: Str,
    pub marks: IndexMap<Slot, Ruku>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Line<I> {
    pub n: usize,
    #[serde(rename = "type")]
    pub kind: Str,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub surah: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub name: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub text: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub width: Option<f64>,
    #[serde(default = "none", skip_serializing_if = "Option::is_none")]
    pub items: Option<Vec<I>>,
}

/// What stands on a line, in reading order. `R` is how a rule is named: its number in a view.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "t", rename_all = "lowercase")]
pub enum Item<R> {
    Word(WordItem<R>),
    /// A word of the muṣḥaf's the rāwī does not read.
    Empty { slot: Slot, hafs: Option<String> },
    /// The sign before a word.
    Hizb { slot: Slot, text: Str },
    /// A verse end after a word.
    Ayah { n: u32, slot: Slot, text: String },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct WordItem<R> {
    pub slot: Slot,
    /// The word as read, without its pause sign and its sajdah sign; none for a farsh word with no written text.
    pub text: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub pause: Option<Pause>,
    #[serde(default, skip_serializing_if = "no")]
    pub added: bool,
    /// Ḥafṣ's text, where it is another.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub hafs: Option<String>,
    #[serde(default = "Vec::new", skip_serializing_if = "Vec::is_empty")]
    pub marks: Vec<Mark<R>>,
    #[serde(default = "Vec::new", skip_serializing_if = "Vec::is_empty")]
    pub bars: Vec<R>,
    /// The letter of an eased hamzah that is a dot alone.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub dot: Vec<Range>,
    #[serde(default, skip_serializing_if = "no")]
    pub overline: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub sajdah: Option<usize>,
    #[serde(default, skip_serializing_if = "no")]
    pub farsh: bool,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub diff: Vec<Range>,
    /// In a pack: the word's rules, and what of them could not be put on the page.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub rules: Vec<Own>,
    #[serde(default = "Vec::new", skip_serializing_if = "Vec::is_empty")]
    pub notes: Vec<Note<R>>,
}

/// A rule as a pack's word has it. `slot`: of a word before the page, whose letters are on it.
#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Own {
    pub cat: Str,
    pub wajh: Str,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub slot: Option<Slot>,
    pub differs: bool,
    pub text_visible: bool,
    pub placed: bool,
    #[serde(default, skip_serializing_if = "no")]
    pub off_page: bool,
}

/// The pause sign over a word's end, and where in the bare text it stands.
#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Pause {
    pub mark: char,
    pub at: usize,
}
/// The letters of a word a rule colours.
#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Mark<R> {
    pub rule: R,
    pub cp: Vec<Range>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Rule<R> {
    pub id: R,
    pub cat: Str,
    pub wajh: Str,
    pub slot: Slot,
    pub differs: bool,
    pub text_visible: bool,
    pub placed: bool,
    #[serde(default, skip_serializing_if = "no")]
    pub off_page: bool,
}

/// What could not be put on the page.
#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Note<R> {
    pub kind: Str,
    pub rule: R,
    pub slot: Slot,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "some")]
    pub clusters: Option<Vec<usize>>,
}

/// Rules of a letter's sound alone, on thousands of a rāwī's words: a word's card lists them and the view marks nothing
/// (the reader's squares are placed by the madd data, `madd_place.rs` `SOUND`).
const NO_BAR: [&str; 2] = ["tarqiq_ra", "taghliz_lam"];
/// The letter before hāʾ al-taʾnīth at a stop, which al-Kisāʾī alone may tilt.
const HA_TANITH: [&str; 2] = ["imala_ha_tanith", "imala_ha_tanith_all"];
/// Rules that only readings beside the twenty have a choice in.
const OTHER_WAYS: [&str; 2] = ["ghunna_lam_ra", "sakt_mawsul"];
/// Rules the card says and the page never signs (decisions.md, Rendering, "Stops"): the ways of al-Sūsī's merged letter,
/// whose merge has its own mark, and Abū Jaʿfar's ikhfāʾ before غ and خ, which the text writes (idah 138).
const SAID_ONLY: [&str; 8] =
    ["dabt", "kabir_damm", "kabir_kasr", "kabir_sakin", "kabir_sakin_damm", "kabir_madd", "kabir_madd_kasr", "kabir_madd_damm"];

/// Two rules of one word, each with its value, are one reading of it. The fatḥ is one sound whatever class of imālah a word
/// is looked up by: 39:56:4 ends in its alif for Ḥafṣ (`imala_ya`) and in an added yāʾ for Abū Jaʿfar's two, where the
/// listed entry of the word is what is left (`imala_listed`), and all of them read the fatḥ.
fn same_sound(a: (&str, &str), b: (&str, &str)) -> bool {
    let fath = |(cat, wajh): (&str, &str)| cat.starts_with("imala_") && wajh == "fath";
    a == b || (fath(a) && fath(b))
}

/// A text without its pause sign, and the sign. A word has at most one.
pub fn split_pause(t: &str) -> Res<(Cow<'_, str>, Option<Pause>)> {
    let mut at = t.chars().enumerate().filter(|(_, c)| ('\u{6d6}'..='\u{6db}').contains(c));
    match (at.next(), at.next()) {
        (None, _) => Ok((t.into(), None)),
        (Some((at, mark)), None) => Ok((t.chars().filter(|c| *c != mark).collect(), Some(Pause { mark, at }))),
        _ => Err(format!("two pause signs in {t:?}")),
    }
}

/// A text without its sajdah sign, and where that stood.
fn split_sajdah(t: Cow<str>) -> (Cow<str>, Option<usize>) {
    match t.chars().position(|c| c == SAJDAH) {
        None => (t, None),
        at => (t.chars().filter(|c| *c != SAJDAH).collect(), at),
    }
}

/// A text without either sign.
pub fn bare(t: &str) -> Res<String> {
    Ok(split_sajdah(split_pause(t)?.0).0.into_owned())
}

/// Ranges into a text → into the text without its code point `q`. No range starts or ends at a sign, which is a mark of the
/// letter before it; `alone`: the sajdah sign, no letter's mark, may stand where one ends.
fn without(rs: &mut [Range], q: usize, slot: Slot, alone: bool) -> Res<()> {
    for r in rs {
        if r[0] == q || (r[1] == q && !alone) {
            return Err(format!("{slot}: range {r:?} starts or ends at the sign {q}"));
        }
        *r = r.map(|x| x - (x > q) as usize);
    }
    Ok(())
}

fn push(out: &mut Vec<Range>, r: Range) {
    match out.last_mut() {
        Some(l) if l[1] == r[0] => l[1] = r[1],
        _ => out.push(r),
    }
}

/// Where each cluster of a text starts, and its end.
fn offsets(cs: &[text::Cl]) -> Vec<usize> {
    let mut at = vec![0];
    for c in cs {
        at.push(at[at.len() - 1] + c.chars().len());
    }
    at
}

/// Clusters as ranges of code points, and those the text does not have.
fn ranges(t: &str, ks: &[usize]) -> (Vec<Range>, Vec<usize>) {
    let at = offsets(&text::clusters(t));
    let mut ks = ks.to_vec();
    ks.sort_unstable();
    ks.dedup();
    let (mut out, mut bad) = (vec![], vec![]);
    for k in ks {
        if k + 1 < at.len() { push(&mut out, [at[k], at[k + 1]]) } else { bad.push(k) }
    }
    (out, bad)
}

/// The letters of an eased hamzah that are a dot alone: a kashida whose marks have the dot.
fn dots(t: &str) -> Vec<Range> {
    if !t.contains(text::TASHIL) {
        return vec![];
    }
    let cs: Vec<char> = t.chars().collect();
    let mark = |c: &char| matches!(c, '\u{64b}'..='\u{65f}' | '\u{670}' | '\u{6d6}'..='\u{6ed}');
    let mut out = vec![];
    let mut i = 0;
    while i < cs.len() {
        let n = if cs[i] == text::TATWEEL { cs[i + 1..].iter().take_while(|c| mark(c)).count() } else { 0 };
        if cs[i + 1..i + 1 + n].contains(&text::TASHIL) {
            out.push([i, i + 1 + n]);
        }
        i += 1 + n;
    }
    out
}

/// The ranges of a text that differ from Ḥafṣ's, letter by letter with its marks. A letter Ḥafṣ has and the text lacks
/// colours the one before the gap (the first where the gap opens the word). The whole word where fewer than half of the
/// longer word's letters match.
fn differing(t: &str, hafs: &str) -> Vec<Range> {
    let (a, b) = (text::clusters(t), text::clusters(hafs));
    let at = offsets(&a);
    let ops = diff::opcodes(&a, &b);
    let same: usize = ops.iter().filter(|o| o.tag == Tag::Equal).map(|o| o.a2 - o.a1).sum();
    let mut out = vec![];
    if a.is_empty() {
        return out;
    }
    if 2 * same < a.len().max(b.len()) {
        return vec![[0, at[a.len()]]];
    }
    let mut ks: Vec<usize> = vec![];
    for o in ops {
        match o.tag {
            Tag::Equal => {}
            Tag::Insert => ks.push(o.a1.saturating_sub(1)),
            _ => ks.extend(o.a1..o.a2),
        }
    }
    ks.sort_unstable();
    ks.dedup();
    ks.into_iter().for_each(|k| push(&mut out, [at[k], at[k + 1]]));
    out
}

fn arabic(n: u32) -> String {
    n.to_string().chars().map(|c| char::from_u32(c as u32 - '0' as u32 + 0x660).unwrap()).collect()
}

/// How a page is read: what of the muṣḥaf, and whether it stops.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub struct Read {
    pub at: Ref,
    pub stop: Option<bool>,
}

/// The pages of the muṣḥaf over an engine.
pub struct Render {
    pub m: Mushaf,
    pub l: Layout,
}

/// The words of the muṣḥaf on some lines, line by line.
pub fn words_of(rows: &[Row]) -> impl Iterator<Item = &[Slot]> {
    rows.iter().filter_map(|r| match &r.kind {
        RowKind::Text(ws) => Some(&ws[..]),
        _ => None,
    })
}

impl Render {
    /// The rāwī joins the sūrah that ends with this word of the spine to the next one.
    fn joined(&self, r: Rawi, i: usize, choice: &Chosen) -> Res<bool> {
        let spine = &self.m.e.d.spine;
        let s = spine[i].slot;
        let Some(k) = joins::key_after(s.surah()).filter(|_| spine.get(i + 1).is_none_or(|n| n.slot.surah() != s.surah())) else {
            return Ok(false);
        };
        let way = self.m.e.joins.boundary(r, k, choice.get(k).map(|v| v.as_str()))?;
        Ok(joins::join(way) == Some(Join::Wasl))
    }

    /// The page's first word is not its sūrah's first: begun one āyah earlier. Its last āyah does not end its sūrah: no stop,
    /// the last word read into the next page's first. Where the reader joins two sūrahs and the page begins or ends between
    /// them, the span runs over the boundary as it does inside a sūrah.
    pub fn read_of(&self, r: Rawi, rows: &[Row], choice: &Chosen) -> Res<Read> {
        let d = &self.m.e.d;
        let spine = &d.spine;
        let mut lines = words_of(rows);
        let first = *lines.next().and_then(|l| l.first()).ok_or("a page with no word")?;
        let last = *lines.last().and_then(|l| l.last()).unwrap_or(words_of(rows).next().unwrap().last().unwrap());
        let at = |s: Slot| d.at(s).ok_or_else(|| format!("{s} is no word"));
        let start = |mut k: usize| {
            while k > 0 && spine[k - 1].slot.same_ayah(spine[k].slot) {
                k -= 1;
            }
            k
        };
        let mut i = start(at(first)?);
        if i > 0 && at(first)? == i && (spine[i - 1].slot.surah() == spine[i].slot.surah() || self.joined(r, i - 1, choice)?) {
            i = start(i - 1);
        }
        let mut e = at(last)?;
        while spine.get(e + 1).is_some_and(|w| w.slot.same_ayah(last)) {
            e += 1;
        }
        let on = spine.get(e + 1).is_some_and(|w| w.slot.surah() == last.surah()) || self.joined(r, e, choice)?;
        let s = spine[i].slot;
        Ok(Read { at: Ref::between((s.surah(), s.ayah()), (last.surah(), last.ayah())), stop: on.then_some(false) })
    }

    /// Ḥafṣ's words as a page read so has them.
    pub fn hafs(&self, read: Read) -> Res<Vec<Word<'static>>> {
        self.m.read(Rawi::HAFS, read.at, read.stop, &Chosen::new(), false)
    }

    pub fn page(&self, r: Rawi, page: u32, choice: &Chosen) -> Res<View<u32>> {
        let rows = self.l.page(page)?;
        let read = self.read_of(r, rows, choice)?;
        let words = self.m.read(r, read.at, read.stop, choice, true)?;
        self.view(r, Some(page), rows, choice, &words, &self.hafs(read)?)
    }

    /// The view of some lines, from the words of their span (`read_of`): the rāwī's with their marks, and Ḥafṣ's.
    pub fn view(
        &self,
        r: Rawi,
        page: Option<u32>,
        rows: &[Row],
        choice: &Chosen,
        words: &[impl Borrow<Word<'static>>],
        hafs: &[impl Borrow<Word<'static>>],
    ) -> Res<View<u32>> {
        let e = self.m.e;
        let words = || words.iter().map(|w| w.borrow());
        let on: Vec<Slot> = words_of(rows).flatten().copied().collect();
        let on_page: HashSet<Slot> = on.iter().copied().collect();
        let his: HashMap<Slot, &Word> = hafs.iter().map(|w| w.borrow()).map(|w| (w.slot, w)).collect();
        let mut read: HashMap<Slot, Vec<&Word>> = HashMap::default();
        let mut here: HashMap<Slot, &Word> = HashMap::default();
        for w in words() {
            read.entry(w.slot.spine()).or_default().push(w);
            if on_page.contains(&w.slot.spine()) {
                here.insert(w.slot, w);
            }
        }

        // every rule of a word of the page, and one of a word before it whose letters land on it
        let (mut rules, mut notes): (Vec<Rule<u32>>, Vec<Note<u32>>) = (vec![], vec![]);
        let mut marks: HashMap<Slot, Vec<Mark<u32>>> = HashMap::default();
        for w in words() {
            let own = here.contains_key(&w.slot);
            let h = his.get(&w.slot);
            for x in &w.rules {
                let at = || x.at.iter().filter(|a| !a.clusters.is_empty());
                if !own && !at().any(|a| here.contains_key(&a.slot)) {
                    continue;
                }
                let id = rules.len() as u32 + 1;
                let mut placed = false;
                let mut note = |kind: &'static str, slot, clusters| notes.push(Note { kind: kind.into(), rule: id, slot, clusters });
                for a in at() {
                    let Some(to) = here.get(&a.slot) else {
                        note("mark_off_page", a.slot, None);
                        continue;
                    };
                    let Some(t) = &to.text else {
                        note("mark_on_word_without_text", a.slot, None);
                        continue;
                    };
                    let (cp, bad) = ranges(t, &a.clusters);
                    if !bad.is_empty() {
                        note("mark_cluster_out_of_range", a.slot, Some(bad));
                    }
                    if !cp.is_empty() {
                        marks.entry(a.slot).or_default().push(Mark { rule: id, cp });
                        placed = true;
                    }
                }
                let his = h.is_some_and(|h| h.rules.iter().any(|y| same_sound((y.cat, y.chosen), (x.cat, x.chosen))));
                rules.push(Rule {
                    id,
                    cat: x.cat.into(),
                    wajh: x.chosen.into(),
                    slot: w.slot,
                    differs: !his && !self.as_hafs(x.cat, x.chosen, w.slot)?,
                    text_visible: x.text_visible,
                    placed,
                    off_page: !own,
                });
            }
        }
        let mut bars: HashMap<Slot, Vec<u32>> = HashMap::default();
        for x in &rules {
            let said = NO_BAR.contains(&&*x.cat) || SAID_ONLY.contains(&&*x.cat);
            if x.differs && !x.placed && !x.off_page && !said {
                bars.entry(x.slot).or_default().push(x.id);
            }
        }

        let (count, signs) = (self.l.count(r), self.l.signs(r));
        let mut word = |w: &Word| -> Res<WordItem<u32>> {
            let mut it = WordItem {
                slot: w.slot,
                text: None,
                pause: None,
                added: false,
                hafs: None,
                marks: marks.remove(&w.slot).unwrap_or_default(),
                bars: bars.remove(&w.slot).unwrap_or_default(),
                dot: w.text.as_deref().map_or_else(Vec::new, dots),
                overline: signs.overline.contains(&w.slot),
                sajdah: None,
                farsh: false,
                diff: vec![],
                rules: vec![],
                notes: vec![],
            };
            let own = w.text.as_deref().map(split_pause).transpose()?;
            let h = his.get(&w.slot).map(|h| h.text.as_deref().map(split_pause).transpose()).transpose()?.map(|h| h.unzip());
            let (mut text, mut hafs) = (None, None);
            if let Some((t, p)) = own {
                if let Some(p) = &p {
                    it.marks.iter_mut().try_for_each(|m| without(&mut m.cp, p.at, w.slot, false))?;
                    without(&mut it.dot, p.at, w.slot, false)?;
                }
                (text, it.pause) = (Some(t), p);
            }
            match h {
                None => it.added = true,
                Some((t, p)) => {
                    if text.is_none() {
                        it.pause = p.flatten();
                    }
                    if t != text {
                        hafs = t;
                    }
                }
            }

            // the sajdah's sign too, given where the rāwī's print has one
            let mut at = None;
            if let Some(t) = text {
                let (t, q) = split_sajdah(t);
                if let Some(q) = q {
                    it.marks.iter_mut().try_for_each(|m| without(&mut m.cp, q, w.slot, true))?;
                    without(&mut it.dot, q, w.slot, true)?;
                }
                (it.text, at) = (Some(t.into_owned()), q);
            }
            if let Some(t) = hafs {
                let (t, q) = split_sajdah(t);
                it.hafs = Some(t.into_owned());
                if it.text.is_none() {
                    at = q;
                }
            }
            if let (Some(q), Some(p)) = (at, &mut it.pause)
                && p.at > q
            {
                p.at -= 1;
            }
            let drawn = it.text.as_ref().or(it.hafs.as_ref());
            if let (true, Some(t)) = (signs.sajdah.contains(&w.slot), drawn) {
                it.sajdah = Some(at.unwrap_or(t.chars().count()));
            }
            // (or Ḥafṣ's own reading there is not the muṣḥaf's base word: 52:37:7, his ṣād against Qunbul's and Hishām's sīn)
            let his_own = his.get(&w.slot).is_some_and(|h| h.source != "hafs");
            if w.source != "hafs" || w.farsh.iter().any(|o| !o.o.base) || his_own {
                let differs = |id: u32| rules[id as usize - 1].differs;
                mark_farsh(&mut it, e.groups(r, w.slot).len() > 1, differs);
            }
            Ok(it)
        };

        let mut lines = Vec::with_capacity(rows.len());
        for (i, row) in rows.iter().enumerate() {
            let mut l = Line { n: i + 1, kind: "text".into(), surah: None, name: None, text: None, width: row.width, items: None };
            match &row.kind {
                RowKind::SurahHeader { surah, basmalah } => {
                    (l.kind, l.surah, l.name) = ("surah_header".into(), Some(*surah), self.l.surahs.get(surah).cloned());
                    l.text = basmalah.then(|| self.l.basmalah.clone());
                }
                RowKind::Basmalah(s) => {
                    (l.kind, l.surah, l.text) = ("basmalah".into(), Some(*s), Some(self.l.basmalah.clone()))
                }
                RowKind::Text(ws) => {
                    let mut items = Vec::with_capacity(ws.len() + 4);
                    for b in ws {
                        if signs.hizb.contains(b) {
                            items.push(Item::Hizb { slot: *b, text: HIZB.into() });
                        }
                        let read = read.get(b).map_or(&[][..], |v| v);
                        if !read.iter().any(|w| w.slot == *b) {
                            let hafs = his.get(b).and_then(|h| h.text.as_deref()).map(bare).transpose()?;
                            items.push(Item::Empty { slot: *b, hafs });
                        }
                        for w in read {
                            items.push(Item::Word(word(w)?));
                        }
                        if let Some(n) = count.ends.get(b) {
                            items.push(Item::Ayah { n: *n, slot: *b, text: format!("\u{6dd}{}", arabic(*n)) });
                        }
                    }
                    l.items = Some(items);
                }
            }
            lines.push(l);
        }
        let marks = on.iter().filter_map(|s| Some((*s, self.l.ruku.get(s)?.clone()))).collect();
        Ok(View {
            schema: SCHEMA,
            rawi: r,
            layout: self.l.name.into(),
            page,
            at: format!("{}-{}", on[0], on[on.len() - 1]),
            ayah_count: count.name.clone(),
            choice: Some(choice.iter().map(|(k, v)| (k.clone(), v.clone())).collect()),
            font: self.l.font.clone(),
            signs: self.l.source(r).clone(),
            ruku: Marks { set: "indopak13".into(), file: "ruku_indopak13.json".into(), marks },
            lines,
            rules: Some(rules),
            notes: Some(notes),
        })
    }

    /// Whether it is Ḥafṣ's own sound of a rāʾ, a lām or the letter before hāʾ al-taʾnīth at a stop, or what he reads where
    /// only other ways than the twenty's have a choice: his reading records none of these, so the statements say it.
    fn as_hafs(&self, cat: &str, wajh: &str, s: Slot) -> Res<bool> {
        if ![&NO_BAR, &HA_TANITH, &OTHER_WAYS].iter().any(|l| l.contains(&cat)) {
            return Ok(false);
        }
        let key = Key::parse(cat).ok_or_else(|| format!("{cat} is no key"))?;
        let a = self.m.e.st.resolve(Rawi::HAFS, key, s.spine(), Default::default())?;
        Ok(a.values[0].name() == wajh)
    }
}

/// On the word of a farsh place: what is marked is its difference from Ḥafṣ, not the books' entry. The ranges that differ,
/// less the letters a differing rule already colours; and the flag, where there are any, where the word is one Ḥafṣ does
/// not read or has no text, or where the rāwī has a khulf in it.
fn mark_farsh(it: &mut WordItem<u32>, khulf: bool, differs: impl Fn(u32) -> bool) {
    if let Some(t) = &it.text {
        let n = t.chars().count();
        let rs = match &it.hafs {
            _ if it.added && n > 0 => vec![[0, n]],
            Some(h) if !it.added => differing(t, h),
            _ => vec![],
        };
        let covered = |k: usize| it.marks.iter().any(|m| differs(m.rule) && m.cp.iter().any(|r| (r[0]..r[1]).contains(&k)));
        let mut out = vec![];
        rs.iter().flat_map(|r| r[0]..r[1]).filter(|k| !covered(*k)).for_each(|k| push(&mut out, [k, k + 1]));
        it.diff = out;
    }
    it.farsh = !it.diff.is_empty() || it.text.is_none() || it.added || khulf;
}

impl<R> View<R> {
    /// The page with other lines and rules.
    pub fn with<S>(
        &self,
        choice: Option<BTreeMap<String, String>>,
        lines: Vec<Line<Item<S>>>,
        rules: Option<Vec<Rule<S>>>,
        notes: Option<Vec<Note<S>>>,
    ) -> View<S> {
        View {
            schema: self.schema,
            rawi: self.rawi,
            layout: self.layout.clone(),
            page: self.page,
            at: self.at.clone(),
            ayah_count: self.ayah_count.clone(),
            choice,
            font: self.font.clone(),
            signs: self.signs.clone(),
            ruku: self.ruku.clone(),
            lines,
            rules,
            notes,
        }
    }
    pub fn words(&self) -> impl Iterator<Item = &WordItem<R>> {
        self.lines.iter().flat_map(|l| l.items.iter().flatten()).filter_map(|x| if let Item::Word(w) = x { Some(w) } else { None })
    }
}

impl<I> Line<I> {
    /// The line with other items.
    pub fn with<J>(&self, items: Option<Vec<J>>) -> Line<J> {
        Line {
            n: self.n,
            kind: self.kind.clone(),
            surah: self.surah,
            name: self.name.clone(),
            text: self.text.clone(),
            width: self.width,
            items,
        }
    }
}

impl<R: Copy> Note<R> {
    /// With its rule named otherwise.
    pub fn named<S>(&self, id: impl Fn(R) -> S) -> Note<S> {
        Note { kind: self.kind.clone(), rule: id(self.rule), slot: self.slot, clusters: self.clusters.clone() }
    }
}
impl<R: Copy> WordItem<R> {
    /// With its rules named otherwise, and these as its own.
    pub fn named<S>(&self, id: impl Fn(R) -> S, rules: Vec<Own>, notes: Vec<Note<S>>) -> WordItem<S> {
        WordItem {
            slot: self.slot,
            text: self.text.clone(),
            pause: self.pause.clone(),
            added: self.added,
            hafs: self.hafs.clone(),
            marks: self.marks.iter().map(|m| Mark { rule: id(m.rule), cp: m.cp.clone() }).collect(),
            bars: self.bars.iter().map(|b| id(*b)).collect(),
            dot: self.dot.clone(),
            overline: self.overline,
            sajdah: self.sajdah,
            farsh: self.farsh,
            diff: self.diff.clone(),
            rules,
            notes,
        }
    }
}

impl<R> WordItem<R> {
    /// The text a renderer shapes: the word's own, else Ḥafṣ's, with the pause and the sajdah signs back in it.
    pub fn drawn(&self) -> Option<String> {
        let mut t: Vec<char> = self.text.as_ref().or(self.hafs.as_ref())?.chars().collect();
        let mut signs: Vec<(usize, char)> = self.pause.iter().map(|p| (p.at, p.mark)).collect();
        signs.extend(self.sajdah.map(|k| (k, SAJDAH)));
        signs.sort_by_key(|s| s.0);
        for (n, (k, c)) in signs.into_iter().enumerate() {
            t.insert(k + n, c);
        }
        Some(t.into_iter().collect())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const THEIRS: &str = "تَرۡجِعُونَ";
    const HIS: &str = "تُرۡجَعُونَ";

    /// The tāʾ and the jīm differ by a vowel; a letter Ḥafṣ has and the text lacks is the letter before the gap; the whole word
    /// where fewer than half the letters match.
    #[test]
    fn the_letters_that_differ() {
        assert_eq!(differing(THEIRS, HIS), [[0, 2], [4, 6]]);
        assert_eq!(differing("وَهُوَ", "وَهُوَ"), <[Range; 0]>::default());
        assert_eq!(differing("مَلِكِ", "مَٰلِكِ"), [[0, 2]]);
        assert_eq!(differing("قُلۡ", "قَالُوا"), [[0, 4]]);
    }

    #[test]
    fn a_farsh_place_is_marked_where_it_differs() {
        let mark = |text: Option<&str>, hafs: Option<&str>, khulf, on: Option<(Range, bool)>| {
            let marks: Vec<_> = on.iter().map(|(r, _)| serde_json::json!({"rule": 7, "cp": [r]})).collect();
            let it = serde_json::json!({"slot": "2:29:16", "text": text, "hafs": hafs, "marks": marks});
            let mut it: WordItem<u32> = serde_json::from_value(it).unwrap();
            mark_farsh(&mut it, khulf, |_| on.is_some_and(|(_, differs)| differs));
            (it.farsh, it.diff)
        };
        let (theirs, his) = (Some(THEIRS), Some(HIS));
        assert_eq!(mark(Some("وَهُوَ"), None, false, None), (false, vec![]));
        assert_eq!(mark(Some("وَهُوَ"), None, true, None), (true, vec![]));
        assert_eq!(mark(None, Some("وَهُوَ"), false, None), (true, vec![]));
        assert_eq!(mark(theirs, his, false, None), (true, vec![[0, 2], [4, 6]]));
        // the letters a differing rule colours are the rule's; all of them so: no farsh mark
        assert_eq!(mark(theirs, his, false, Some(([0, 2], true))), (true, vec![[4, 6]]));
        assert_eq!(mark(theirs, his, false, Some(([0, 6], true))), (false, vec![]));
        assert_eq!(mark(theirs, his, false, Some(([0, 6], false))), (true, vec![[0, 2], [4, 6]]));
    }
}
