//! The words of a reading with the rules that made them: what the page draws from.
//!
//! A word has one record for each choice key a rule asked on it, in the order the choices are listed, and one for the
//! feature of a farsh text. A record's marks (`at`) are the letters its value decides: those that differ between the word
//! with the value read and the word with Ḥafṣ's value at the same site (or with no rule, where his reading has no such
//! site), as far as the text shows a change from the word before the uṣūl. A site read with Ḥafṣ's value marks nothing.
//! A mark is followed by the letter's id, so a letter written or dropped later does not move it; at the stop it is moved to
//! the stop form by the word's letters.
use crate::choices::{Asked, Choices, HafsRun, NotRead, Ran, Resolved, Ways, is_part};
use crate::data::{Feature, Res};
use crate::diff;
use crate::rawi::Rawi;
use crate::rules::{Ctx, Passage, Reader, Rule as RuleFn, Site, Stratum, Touched, hamz, rasm, run_stratum};
use crate::seg::{Id, Word as Segs};
use crate::slot::Slot;
use crate::span::{Chosen, Farsh};
use crate::statements::{ChoiceKey, OnlyWhere, Record};
use crate::text::{self, Cl};
use crate::vocab::{Key, Val};
use crate::write;
use foldhash::HashMap;
use serde::ser::{SerializeMap, SerializeStruct, Serializer};
use serde::Serialize;
use std::sync::Arc;

/// The category of a farsh text's feature.
pub const FARSH_FEATURE: &str = "farsh_feature";

/// The words before a stop by naql that are left as they are in waṣl, his measure having none there: Warsh reads the two words
/// otherwise and has no naql, or has one of another vowel (9:109:1, 9:109:11, 34:23:6); or has it as the second of two ways, on the
/// hāʾ of the sakt (69:19:9: wafi 109-110; budur 326). Open: docs/decisions.md, "The word before a stop by naql is written with the
/// vowel". `tests/stops.rs` holds the list to his text.
pub const NAQL_UNMEASURED: [Slot; 14] = [
    Slot::new(2, 259, 61),
    Slot::new(3, 75, 8),
    Slot::new(3, 75, 16),
    Slot::new(9, 109, 1),
    Slot::new(9, 109, 11),
    Slot::new(20, 77, 5),
    Slot::new(23, 114, 1),
    Slot::new(26, 52, 4),
    Slot::new(27, 28, 4),
    Slot::new(34, 23, 6),
    Slot::new(36, 35, 5),
    Slot::new(40, 26, 13),
    Slot::new(69, 19, 9),
    Slot::new(72, 20, 1),
];

/// Letters of a word, by cluster.
#[derive(Clone, PartialEq, Eq, Debug, Serialize)]
pub struct Mark {
    pub slot: Slot,
    pub clusters: Vec<usize>,
}

#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Rule<'e> {
    /// The key read, or [`FARSH_FEATURE`].
    pub cat: &'e str,
    /// The table and the name of its case (a farsh feature has no case).
    pub table: &'e str,
    pub case: &'e str,
    /// The values the passage offers, with their pages.
    #[serde(serialize_with = "as_map")]
    pub wujuh: Arc<Ways>,
    pub chosen: &'e str,
    pub text_visible: bool,
    pub at: Vec<Mark>,
    pub feature: Option<&'e Feature>,
}

fn as_map<S: Serializer>(w: &Arc<Ways>, s: S) -> Result<S::Ok, S::Error> {
    let mut m = s.serialize_map(Some(w.len()))?;
    for (k, v) in w.iter() {
        m.serialize_entry(k, v)?;
    }
    m.end()
}

/// One of the rāwī's options at a farsh word.
#[derive(Clone, PartialEq, Debug)]
pub struct FarshOption<'e> {
    pub o: &'e crate::data::Opt,
    pub khulf: bool,
    pub entry: &'e str,
}
impl Serialize for FarshOption<'_> {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        let mut m = s.serialize_struct("Option", 5)?;
        m.serialize_field("reading", &self.o.reading)?;
        m.serialize_field("cite", &self.o.cite)?;
        m.serialize_field("base", &self.o.base)?;
        m.serialize_field("khulf", &self.khulf)?;
        m.serialize_field("entry", self.entry)?;
        m.end()
    }
}

#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Word<'e> {
    pub slot: Slot,
    /// The muṣḥaf's own word, or an added word's text.
    pub hafs: &'e str,
    /// The word as read, at the stop its stop form; none for a farsh word with no written text.
    pub text: Option<String>,
    pub farsh: Vec<FarshOption<'e>>,
    pub rules: Vec<Rule<'e>>,
    pub stop: bool,
    /// The stop form's label.
    pub waqf: Option<String>,
    /// `hafs`, `farsh_text` or `none`.
    pub source: &'static str,
    pub wanted: Option<&'e serde_json::Value>,
}

/// A rule's act on a site, and the letters whose reading its value decides (none for a key whose record has no marks).
pub(crate) fn act(
    ctx: &mut Ctx,
    rule: &RuleFn,
    site: Site,
    v: Val,
    all: &[Slot],
    hafs: &HafsRun,
    ids: &mut u32,
) -> (Option<Touched>, Vec<(usize, Option<Id>)>) {
    let e = ctx.e;
    if !e.st.info(site.key).and_then(|k| k.record.as_ref()).is_some_and(|r| r.marks) {
        return ((rule.act)(ctx, site, v), vec![]);
    }
    let i = ctx.i + site.ask;
    let cat = e.st.category(site.key);
    // (none: Ḥafṣ's reading has no such site there; a key whose line is only where the rāwī's way is not Ḥafṣ's is held to
    // his way for the place wherever the rāwī's word has a site, or a letter of a farsh would be marked with no line to say why)
    let everywhere = e.st.info(site.key).is_some_and(|k| k.only_where == Some(OnlyWhere::Differs));
    let his = (everywhere || hafs.sites.contains(&(all[i], cat))).then(|| {
        let tags = ctx.p.words[i].tags();
        e.st.resolve(Rawi::HAFS, cat, all[i], tags).map(|a| a.values[0])
    });
    let his = his.and_then(|x| x.ok());
    if his == Some(v) {
        return ((rule.act)(ctx, site, v), vec![]);
    }
    let (lo, hi) = (ctx.i.saturating_sub(1), ctx.p.words.len().min(ctx.i + 3));
    let mut copy = part(ctx.p, lo, hi);
    copy.rasm.clear();
    copy.form.clear();
    let with_his = his.and_then(|h| (rule.act)(&mut Ctx { e, i: ctx.i - lo, p: &mut copy }, site, h)).unwrap_or_default();
    let Some(touched) = (rule.act)(ctx, site, v) else { return (None, vec![]) };

    let mut at: Vec<usize> = touched.iter().map(|t| t.0).chain(with_his.iter().map(|t| t.0 + lo)).collect();
    at.sort_unstable();
    at.dedup();
    let mut marks = vec![];
    for wi in at.into_iter().filter(|wi| (lo..hi).contains(wi)) {
        let w = &mut ctx.p.words[wi];
        let mut js = diff::changed(&copy.words[wi - lo].segs, &w.segs);
        if w.is_empty() && !copy.words[wi - lo].is_empty() {
            js = vec![0];
        }
        for j in js {
            let id = w.get_mut(j).map(|x| {
                if x.id.is_none() {
                    *ids += 1;
                    x.id = Id(*ids);
                }
                x.id
            });
            if !marks.iter().any(|m: &(usize, Option<Id>)| m.0 == wi && m.1.map(|x| x.0) == id.map(|x| x.0)) {
                marks.push((wi, id));
            }
        }
    }
    (Some(touched), marks)
}

/// Some words of a passage as a passage.
fn part(p: &Passage, lo: usize, hi: usize) -> Passage {
    Passage {
        words: p.words[lo..hi].to_vec(),
        stops: p.stops.iter().filter(|x| (lo..hi).contains(x)).map(|x| x - lo).collect(),
        ras_ay: p.ras_ay,
        ha_tanith: p.ha_tanith,
        rasm: p.rasm.clone(),
        form: p.form.clone(),
        join: p.join.iter().filter(|x| (lo..hi).contains(&x.0)).map(|x| (x.0 - lo, x.1)).collect(),
    }
}

/// Whether the text shows a value of a key. (Of the ways of a merged letter one is drawn, the sign of Ḥamzah's full madd before
/// it; of the līn letter's, the qaṣr, which has no maddah.)
fn visible(r: &Record, key: Key, v: Val) -> bool {
    r.drawn || v == Val::IdghamIshba || (key == Key::MaddLazimLin && v == Val::Qasr)
}

/// The clusters of a text with each one's marks in one order: a farsh text typed in another order than the writer's is the
/// same letters.
fn sorted(t: &str) -> Vec<Vec<char>> {
    text::clusters(t)
        .iter()
        .map(|c| {
            let mut v = c.chars().to_vec();
            v[1..].sort_unstable();
            v
        })
        .collect()
}

/// The cluster of one text that is cluster `i` of another, by the letters.
pub fn map_cluster(before: &[Cl], after: &[Cl], i: usize) -> usize {
    let b = |cs: &[Cl]| cs.iter().map(|c| c.chars()[0]).collect::<Vec<_>>();
    diff::carried(&b(before), &b(after), i)
}

/// The stop's own rules, which ask only for the values that are one thing for the rāwī, and the form.
struct AtStop<'a> {
    c: &'a Choices<'a>,
    first: usize,
}
impl Reader for AtStop<'_> {
    fn value(&mut self, p: &Passage, s: &Site, i: usize) -> Res<Val> {
        if s.key == Key::Waqf {
            return Ok(Val::None);
        }
        let slot = self.c.span.all[i + self.first];
        Ok(self.c.e.st.resolve(self.c.rawi, s.key, slot, p.words[i].tags())?.values[0])
    }
}

impl<'e> Choices<'e> {
    /// The reading of a choice, word by word. `marks`: with the letters each rule changed; without them only a farsh
    /// feature has its letter, in the word before its stop form.
    pub fn read(&self, choice: &Chosen, marks: bool) -> Result<Vec<Word<'e>>, NotRead> {
        let r = self.resolve(choice, marks)?;
        Ok(self.words(&r, marks)?)
    }

    /// The same for any choice: one with a farsh, a start or a join of its own is another passage.
    pub fn read_any(&self, choice: &Chosen) -> Res<Vec<Word<'e>>> {
        self.read_any_seen(choice, |_, _, _| ())
    }
    /// The same, `see` shown the passage it is a reading of, the reading and its words.
    pub fn read_any_seen(&self, choice: &Chosen, see: impl FnOnce(&Choices<'e>, &Resolved, &[Word<'e>])) -> Res<Vec<Word<'e>>> {
        let mut choice = choice.clone();
        let own;
        let c = if choice.keys().any(|k| is_part(k)) {
            own = self.e.choices(self.rawi, self.at, self.stop, &choice, false)?;
            &own
        } else {
            self
        };
        c.unhide(&mut choice);
        let r = c.resolve(&choice, false)?;
        let words = c.words(&r, false)?;
        see(c, &r, &words);
        Ok(words)
    }
    /// A choice without the keys that are hidden in the passage.
    pub fn unhide(&self, choice: &mut Chosen) {
        let hidden = self.hidden();
        choice.retain(|k, _| ChoiceKey::parse(k).is_none_or(|k| !hidden.contains(&k)));
    }

    /// The word stopped on, as its stop form leaves it.
    pub(crate) fn stopped(&self, r: &Resolved) -> Res<Segs> {
        let k = self.span.len() - 1;
        let lo = k.saturating_sub(1);
        let mut p = part(&r.ran.p, lo, r.ran.p.words.len());
        p.form = r.waqf.as_ref().map(|w| w.0.clone()).unwrap_or_default();
        run_stratum(self.e, &mut p, Stratum::F, &mut AtStop { c: self, first: lo })?;
        Ok(p.words.swap_remove(k - lo))
    }

    /// The word before the one stopped on, where the stop's form moves that one's opening hamzah onto it: written as the text of Warsh
    /// writes his naql (docs/decisions.md, "The word before a stop by naql is written with the vowel"; the reading: wafi 104-105,
    /// budur 21). None where the naql writes nothing on it: a tanwīn, and the letters' names of 29:1:1, which his text
    /// writes the same with the naql (budur 244).
    pub(crate) fn before_stopped(&self, r: &Resolved) -> Option<Segs> {
        let i = (self.span.len() - 1).checked_sub(1)?;
        let vowel = r.opening_naql().filter(|_| !NAQL_UNMEASURED.contains(&self.span.all[i]))?;
        let mut w = r.ran.p.words[i].clone();
        let j = hamz::sakin_end(&w)?;
        // (the sakt of his waṣl is on the sākin the naql leaves none of)
        w[j].sakt &= !hamz::take_vowel(&mut w[j], vowel);
        (*w != *r.ran.p.words[i]).then_some(w)
    }

    pub fn words(&self, r: &Resolved, marks: bool) -> Res<Vec<Word<'e>>> {
        let (sp, ran) = (&self.span, &*r.ran);
        let n = sp.len();
        let before = &ran.p.words;
        let text = |i: usize| {
            write::write(&before[i], &self.e.d.sign(sp.all[i])).map_err(|e| format!("{} {}: {e}", self.rawi.name(), sp.all[i]))
        };
        let mut rules: Vec<Vec<Rule>> = vec![vec![]; n];
        let mut marker = Marker { c: self, ran, words: HashMap::default() };
        for k in self.recorded(r) {
            let a = &ran.asked[k];
            let at = if marks { marker.marks(a, &text)? } else { vec![] };
            rules[a.i].push(self.rule(a, r, at));
        }
        let onto = if sp.stop { self.before_stopped(r) } else { None };
        let mut out: Vec<Word> = Vec::with_capacity(n);
        for (i, mut rules) in rules.into_iter().enumerate() {
            let slot = sp.all[i];
            let before = text(i)?;
            let group = match &sp.farsh[i] {
                Farsh::Text(g) => Some(*g),
                _ => None,
            };
            if let Some((g, f)) = group.and_then(|g| Some((g, g.feature.as_ref()?)))
                && !before.is_empty()
            {
                let k = map_cluster(&text::clusters(&g.text), &text::clusters(&before), f.at);
                let ways = self.e.groups(self.rawi, slot).iter().map(|g| (g.key(), g.pages(self.rawi))).collect();
                rules.push(Rule {
                    cat: FARSH_FEATURE,
                    table: "farsh_text",
                    case: "",
                    wujuh: Arc::new(ways),
                    chosen: &f.name,
                    text_visible: false,
                    at: vec![Mark { slot, clusters: vec![k] }],
                    feature: Some(f),
                });
            }
            let source = match sp.farsh[i] {
                Farsh::Hafs => "hafs",
                Farsh::Text(_) => "farsh_text",
                Farsh::Unwritten => "none",
            };
            let mut w = Word {
                slot,
                hafs: self.e.d.hafs_text(slot),
                text: None,
                farsh: self.e.farsh_options(sp.reader(slot), slot).collect(),
                rules,
                stop: sp.stop && i + 1 == n,
                waqf: None,
                source,
                wanted: group.and_then(|g| g.wanted.as_ref()),
            };
            if let (Some(form), true) = (&r.waqf, w.stop) {
                let sign = self.e.d.sign(slot);
                let after = write::write(&self.stopped(r)?, &sign).map_err(|e| format!("{} {slot}: {e}", self.rawi.name()))?;
                w.waqf = Some(form.0.clone());
                if marks && after != before {
                    let (a, b) = (text::clusters(&before), text::clusters(&after));
                    let near = out.last_mut().into_iter().chain([&mut w]);
                    for m in near.flat_map(|w| &mut w.rules).flat_map(|r| &mut r.at).filter(|m| m.slot == slot) {
                        m.clusters.iter_mut().for_each(|c| *c = map_cluster(&a, &b, *c));
                        m.clusters.sort_unstable();
                        m.clusters.dedup();
                    }
                }
                w.text = Some(after);
            } else if source != "none" {
                w.text = Some(before);
            }
            if let Some(naql) = onto.as_ref().filter(|_| i + 2 == n) {
                w.text = Some(write::write(naql, &self.e.d.sign(slot)).map_err(|e| format!("{} {slot}: {e}", self.rawi.name()))?);
            }
            out.push(w);
        }
        Ok(out)
    }

    /// The words whose text a value writes otherwise than the default reading does, of every value the text is said not to show
    /// (`Rule::text_visible`). Each is read alone, whatever it may be read with: the audit's.
    pub(crate) fn unseen_written(&self) -> Res<Vec<(ChoiceKey, Val, Vec<(Slot, String)>)>> {
        let n = self.span.len();
        let write = |p: &Passage, i: usize| write::write(&p.words[i], &self.e.d.sign(self.span.all[i]));
        let was = (0..n).map(|i| write(&self.ran.p, i)).collect::<Result<Vec<_>, _>>()?;
        let mut out = vec![];
        for (k, ways) in &self.avail {
            let Some(r) = self.e.st.info(k.key).and_then(|i| i.record.as_ref()) else { continue };
            let ways: Vec<Val> = ways.iter().filter_map(|w| Val::parse(&w.0)).collect();
            if ways.first().is_none_or(|v| visible(r, k.key, *v)) {
                continue;
            }
            for v in ways[1..].iter().filter(|v| !visible(r, k.key, **v)) {
                let p = self.alone(*k, *v)?.p;
                let mut texts = vec![];
                for (i, was) in was.iter().enumerate() {
                    let now = write(&p, i)?;
                    if now != *was {
                        texts.push((self.span.all[i], now));
                    }
                }
                out.push((*k, *v, texts));
            }
        }
        Ok(out)
    }

    /// The questions of a reading its words have records of, a word's in the order of its rules.
    pub(crate) fn recorded(&self, r: &Resolved) -> Vec<usize> {
        self.kept(&r.ran, |a| a.i < self.span.len() && !self.no_arid(a, r))
    }

    /// The madd of the stop, where the stop chosen leaves it no place.
    fn no_arid(&self, a: &Asked, r: &Resolved) -> bool {
        if a.key != Key::MaddArid || self.span.rasm.is_empty() || !self.at_stop(a) {
            return false;
        }
        let f = rasm::Form::chosen(&self.span.rasm, r.waqf.as_ref().map_or("", |w| &w.0));
        f.is_some_and(|f| !f.arid(&r.ran.p.words[a.i]))
    }

    fn rule(&self, a: &Asked, r: &Resolved, at: Vec<Mark>) -> Rule<'e> {
        let (st, k) = (&self.e.st, a.answer.key);
        let cat = a.answer.base;
        // (a key that is a choice of its own inside a category has its own record)
        let own = if k.at.is_none() && k.key != cat { k.key } else { cat };
        let record: Option<&Record> = st.info(own).and_then(|i| i.record.as_ref());
        let table = record.map_or("", |r| &r.table);
        let mut case = "";
        if let Some(r) = record.filter(|r| !r.table.is_empty()) {
            let n = if a.near && a.key == Key::IdghamKabir { r.cases.get("mutaqāribayn").copied().or(r.case) } else { r.case };
            case = n.and_then(|n| self.e.cases.get(table)?.get(&n)).map_or("", |c| c);
        }
        let (wujuh, chosen) = if self.started(a) {
            (Arc::new(vec![(a.value.name().to_owned(), vec![])]), a.value)
        } else {
            let ways = self.avail.get(&k).cloned().unwrap_or_else(|| Arc::new(self.e.ways(self.rawi, &a.answer)));
            (ways, r.selection.get(&k).copied().unwrap_or(a.value))
        };
        let text_visible = record.is_none_or(|r| visible(r, own, chosen));
        Rule { cat: cat.name(), table, case, wujuh, chosen: chosen.name(), text_visible, at, feature: None }
    }
}

/// A word before the stop form, for the marks on it.
struct Marked {
    /// Per segment: its cluster in the text.
    cluster: Vec<usize>,
    /// The clusters that differ from the word before the uṣūl.
    changed: Vec<usize>,
}
struct Marker<'a, 'e> {
    c: &'a Choices<'e>,
    ran: &'a Ran,
    words: HashMap<usize, Marked>,
}
impl Marker<'_, '_> {
    fn marks(&mut self, a: &Asked, text: &impl Fn(usize) -> Res<String>) -> Res<Vec<Mark>> {
        let mut out: Vec<(usize, Vec<usize>)> = vec![];
        for (wi, id) in &a.marks {
            let Some(w) = self.ran.p.words.get(*wi).filter(|w| wi.abs_diff(a.i) <= 1 && !w.is_empty()) else { continue };
            let j = match id {
                None => Some(w.len() - 1),
                Some(id) => w.iter().position(|x| x.id.0 == id.0),
            };
            let Some(j) = j else { continue };
            if !self.words.contains_key(wi) {
                let starts = write::starts(w);
                let cluster = (0..w.len()).map(|j| starts.partition_point(|s| *s <= j) - 1).collect();
                let changed = diff::changed(&sorted(self.c.span.text(*wi)), &sorted(&text(*wi)?));
                self.words.insert(*wi, Marked { cluster, changed });
            }
            let m = &self.words[wi];
            let c = m.cluster[j];
            if m.changed.contains(&c) {
                match out.iter_mut().find(|x| x.0 == *wi) {
                    Some(x) if x.1.contains(&c) => {}
                    Some(x) => x.1.push(c),
                    None => out.push((*wi, vec![c])),
                }
            }
        }
        out.sort_unstable();
        out.iter_mut().for_each(|x| x.1.sort_unstable());
        Ok(out.into_iter().map(|(i, clusters)| Mark { slot: self.c.span.all[i], clusters }).collect())
    }
}
