//! What a passage lets the reader choose, and what a choice reads (docs/usul-model.md §5.5).
//!
//! A key of `data/statements/keys.yaml` is a choice of the passage where a rule asks it there, with the rāwī's values, the
//! first the default; a farsh word with two readings of his is `farsh:<slot>`; the stop form of the word stopped on is
//! `waqf`. A key that moves with another (`data/relations/equalities.yaml`) is not listed: it takes the other's value.
use crate::data::Res;
use crate::engine::Engine;
use crate::rawi::Rawi;
use crate::relations::{FarshRead, Offered, Scope, Selection};
use crate::rules::waqf::Combo;
use crate::rules::{Ctx, Hit, Join, Passage, Reader, Rule, Site, Stratum, Touched, hamz, idgham, rasm, run_stratum, waqf};
use crate::seg::*;
use crate::slot::Slot;
use crate::span::{Chosen, Farsh, Ref, Span};
use crate::statements::{Answer, ByKey, Choice, ChoiceKey, Hidden, KeyInfo, OnlyWhere, OrderIf, Pages, Rank};
use crate::vocab::{Key, Val, Vals};
use crate::write;
use crate::{joins, words};
use foldhash::HashSet;
use indexmap::IndexMap;
use std::borrow::Cow;
use std::collections::VecDeque;
use std::fmt;
use std::sync::{Arc, OnceLock};

/// The strata of a reading before the stop form.
const BEFORE_STOP: [Stratum; 6] = [Stratum::A, Stratum::B, Stratum::B2, Stratum::C, Stratum::D, Stratum::E];
/// Of Ḥafṣ's own readings, the most kept: every stop of the muṣḥaf is a passage of its own.
const HAFS_KEPT: usize = 1 << 16;

/// A value a rule asked for, and what it did with it.
#[derive(Clone, Debug)]
pub struct Asked {
    /// The word whose value it is, and the word the rule was on.
    pub i: usize,
    pub word: usize,
    pub rule: &'static str,
    pub key: Key,
    pub answer: Answer,
    pub value: Val,
    pub seg: usize,
    /// The letter it was asked at, wherever the later rules leave it in its word.
    pub letter: Id,
    /// The tags of the letter, and of the word asked for, when it was asked.
    pub seg_tags: Tags,
    pub tags: Tags,
    /// The tags of listed places without which the rule would not ask it.
    pub alone: Tags,
    pub touched: Touched,
    /// An idghām of two near letters; a nūn sākinah or tanwīn before غ or خ, read joined.
    pub near: bool,
    /// The hamzahs it is about, where it was asked at the word's first letter for one further in.
    pub about: Vec<Id>,
    /// Its letter is read otherwise by an earlier rule or the word's farsh, and the value leaves it so: no line says it.
    pub void: bool,
    /// The letters whose reading the value decides: (word, the letter's id; none: past the word's end).
    pub marks: Vec<(usize, Option<Id>)>,
}

/// What Ḥafṣ's reading of a passage asks.
#[derive(Debug, Default)]
pub struct HafsRun {
    /// The words with a munfaṣil.
    pub munfasil: HashSet<Slot>,
    pub sites: HashSet<(Slot, Key)>,
}

/// The rules' reader: the statements' values under a choice, each question kept.
struct Asking<'a> {
    e: &'a Engine,
    rawi: Rawi,
    all: &'a [Slot],
    choice: &'a Choice,
    /// Per site the rule found and has not asked for: its letter and the letter's tags, those it stands on alone, `near`.
    found: VecDeque<(Id, Tags, Tags, bool)>,
    asked: Vec<Asked>,
    /// The ids given.
    ids: u32,
    /// With marks: what Ḥafṣ asks.
    marks: Option<&'a HafsRun>,
}

impl Reader for Asking<'_> {
    fn found(&mut self, ctx: &mut Ctx, rule: &Rule, sites: &[Site]) {
        let w = ctx.word();
        let here = w.tags();
        let mut alone = vec![Tags::NONE; sites.len()];
        for t in &self.e.listed_only {
            if !here.has(*t) {
                continue;
            }
            let w = ctx.word().clone();
            ctx.word_mut().iter_mut().for_each(|s| s.tags = s.tags.without(*t));
            let without = (rule.find)(ctx);
            *ctx.word_mut() = w;
            for (s, a) in sites.iter().zip(&mut alone) {
                if !without.iter().any(|x| x.key == s.key) {
                    *a |= *t;
                }
            }
        }
        let near = match rule.name {
            "idgham_kabir" => idgham::kabir_near(ctx),
            "dabt" => idgham::before_ghayn_kha(ctx),
            "dabt_word" => true,
            _ => false,
        };
        let w = ctx.word_mut();
        for (s, a) in sites.iter().zip(alone) {
            // (a letter an earlier rule wrote has no id yet)
            if let Some(x) = w.get_mut(s.seg).filter(|x| x.id.is_none()) {
                self.ids += 1;
                x.id = Id(self.ids);
            }
            let (id, tags) = w.get(s.seg).map_or_else(Default::default, |x| (x.id, x.tags));
            self.found.push_back((id, tags, a, near));
        }
    }

    fn value(&mut self, p: &Passage, s: &Site, i: usize) -> Res<Val> {
        let tags = p.words.get(i).map_or(Tags::NONE, |w| w.tags());
        let answer = self.e.st.resolve(self.rawi, s.key, self.all[i], tags)?;
        let value = self.choice.value(&answer, self.all[i]);
        let w = p.words.get(i).map_or(&[][..], |w| &w.segs);
        let ways = match s.key {
            Key::HamzMufradListed => self.e.st.of_twenty(s.key, self.all[i], tags)?,
            _ => vec![],
        };
        let about = hamz::about(w, *s, &ways);
        let void = hamz::void(w, *s, value, &about);
        let about = about.into_iter().map(|j| w[j].id).collect();
        let (letter, seg_tags, alone, near) = self.found.pop_front().unwrap_or_default();
        self.asked.push(Asked {
            i,
            word: i - s.ask,
            rule: "",
            key: s.key,
            answer,
            value,
            seg: s.seg,
            letter,
            seg_tags,
            tags,
            alone,
            touched: vec![],
            near,
            about,
            void,
            marks: vec![],
        });
        Ok(value)
    }

    fn act(&mut self, ctx: &mut Ctx, rule: &Rule, site: Site, v: Val) -> Option<Touched> {
        let Some(hafs) = self.marks else { return (rule.act)(ctx, site, v) };
        let (touched, marks) = words::act(ctx, rule, site, v, self.all, hafs, &mut self.ids);
        self.asked.last_mut().unwrap().marks = marks;
        touched
    }

    fn hit(&mut self, h: Hit) {
        let a = self.asked.last_mut().unwrap();
        a.rule = h.rule;
        a.touched = h.touched.unwrap_or_default();
    }
}

/// A passage as the strata before the stop form leave it, and what they asked.
#[derive(Clone)]
pub struct Ran {
    pub p: Passage,
    pub asked: Vec<Asked>,
    /// Each question has its marks.
    pub marked: bool,
    /// By word: the id of the first letter it had before the rules, the others' following it.
    pub first: Vec<u32>,
}

/// A hamzah with a kasrah on a kashida that has the small yāʾ too is drawn below: the yāʾ has the place above (Nāfiʿ's النبيئين,
/// the Qālūn and Warsh prints p. 9). A way of writing, put on a word once the rules have read it. An eased hamzah is a dot,
/// and has no place.
fn hamzah_under_small_ya(w: &mut [Seg]) {
    for k in 1..w.len() {
        let s = w[k - 1];
        let on_kashida = s.tatweel && !s.tashil && s.hamzah == Some(Hamzah::Above) && s.vowel == Some(Vowel::I);
        if on_kashida && w[k].attached() && w[k].small == Some(Small::HighYa) {
            w[k - 1].hamzah = Some(Hamzah::Below);
        }
    }
}

impl Engine {
    fn run(&self, sp: &Span, choice: &Choice, marks: Option<&HafsRun>) -> Res<Ran> {
        let mut p = sp.passage()?;
        let mut ids = 0;
        let mut first = Vec::with_capacity(p.words.len());
        for w in &mut p.words {
            first.push(ids + 1);
            for x in w.iter_mut() {
                ids += 1;
                x.id = Id(ids);
            }
        }
        let mut r = Asking {
            e: self,
            rawi: sp.rawi,
            all: &sp.all,
            choice,
            found: VecDeque::new(),
            asked: Vec::new(),
            ids,
            marks,
        };
        for st in BEFORE_STOP {
            run_stratum(self, &mut p, st, &mut r)?;
        }
        p.words.iter_mut().for_each(|w| hamzah_under_small_ya(w));
        Ok(Ran { p, asked: r.asked, marked: marks.is_some(), first })
    }

    /// Ḥafṣ's own reading of the passage, read on where the rāwī's `sp` reads on into the next sūrah.
    fn hafs_run(&self, at: Ref, stop: Option<bool>, sp: &Span) -> Res<Arc<HafsRun>> {
        let on: Vec<Slot> = sp.join.iter().filter(|(_, j)| *j == Join::Wasl).map(|(i, _)| sp.all[*i]).collect();
        let key = (at, stop, on);
        if let Some(h) = self.hafs.lock().unwrap().get(&key) {
            return Ok(h.clone());
        }
        let mut h = self.span(Rawi::HAFS, at, stop, &Chosen::new())?;
        if !key.2.is_empty() {
            h.join = (0..h.all.len()).filter(|i| key.2.contains(&h.all[*i])).map(|i| (i, Join::Wasl)).collect();
        }
        let ran = self.run(&h, &Choice::default(), None)?;
        let slot = |a: &Asked| h.all[a.i];
        let run = Arc::new(HafsRun {
            munfasil: ran.asked.iter().filter(|a| a.key == Key::Munfasil).map(slot).collect(),
            sites: ran.asked.iter().map(|a| (slot(a), a.key)).collect(),
        });
        let mut kept = self.hafs.lock().unwrap();
        if kept.len() >= HAFS_KEPT {
            kept.clear();
        }
        kept.insert(key, run.clone());
        Ok(run)
    }

    /// The passage's choices, read with the farsh, the start and the joins of `choice` and every other value the default.
    /// `marks`: the reading keeps what its words' marks are made from.
    pub fn choices(&self, r: Rawi, at: Ref, stop: Option<bool>, choice: &Chosen, marks: bool) -> Res<Choices<'_>> {
        let part: Chosen = choice.iter().filter(|(k, _)| is_part(k)).map(|(k, v)| (k.clone(), v.clone())).collect();
        let sp = self.span(r, at, stop, &part)?;
        let hafs = self.hafs_run(at, stop, &sp)?;
        let start = Choice::new(part.iter().map(|(k, v)| (k.as_str(), v.as_str())));
        let ran = self.run(&sp, &start, marks.then_some(&hafs))?;
        let mut c = Choices {
            e: self,
            rawi: r,
            at,
            stop,
            span: sp,
            start,
            hafs,
            ran,
            sites: vec![],
            offered: Offered::default(),
            avail: ByKey::default(),
            tied: ByKey::default(),
            forms: vec![],
            hides: OnceLock::new(),
        };
        c.sites = c.kept(&c.ran, |a| a.i < c.span.all.len());
        for s in &c.sites {
            let a = &c.ran.asked[*s];
            let k = a.answer.key;
            c.offered.0.entry(k).or_insert_with(|| (a.answer.values, vec![])).1.push(a.tags);
            c.avail.entry(k).or_insert_with(|| Arc::new(self.ways(r, &a.answer)));
        }
        c.tied = self.relations.tied(r, &c.offered);
        c.forms = c.stop_forms(&c.ran)?;
        Ok(c)
    }

    /// A key's values with their pages.
    pub fn ways(&self, r: Rawi, a: &Answer) -> Ways {
        let st = &self.st.list[a.statement as usize];
        a.values.iter().map(|v| (v.name().to_owned(), st.pages(r, *v))).collect()
    }
}

/// Values with their pages, the default first.
pub type Ways = Vec<(String, Pages)>;

/// A key the passage itself reads, for all of it, and no rule at a site.
pub fn is_part(k: &str) -> bool {
    k.starts_with("farsh:") || k.starts_with("start:") || joins::KEYS.contains(&k)
}

/// An error that names what is no key at all in a choice: not a rule's, not a passage's own ([`is_part`]), not the stop form's.
fn known_keys(choice: &Chosen) -> Res<()> {
    let known = |k: &str| k == "waqf" || is_part(k) || ChoiceKey::parse(k).is_some();
    let bad: Vec<String> = choice.keys().filter(|k| !known(k)).map(|k| format!("{k:?}")).collect();
    match bad.len() {
        0 => Ok(()),
        1 => Err(format!("{} is not a key", bad[0])),
        _ => Err(format!("{} are not keys", bad.join(", "))),
    }
}

/// One way to stop on the word.
#[derive(Clone, Debug)]
pub enum Stop {
    /// How each of its hamzahs is read.
    Hamzah(Combo),
    /// A stop the books state for the word itself.
    Rasm(rasm::Form),
}
impl Stop {
    pub fn combo(&self) -> Option<&Combo> {
        match self {
            Stop::Hamzah(c) => Some(c),
            Stop::Rasm(_) => None,
        }
    }
    pub fn pages(&self) -> Pages {
        let mut out = Pages::new();
        let mut add = |cite: &str| {
            for c in cite.split("; ").filter(|c| !c.is_empty()) {
                if !out.iter().any(|x| x == c) {
                    out.push(c.to_owned())
                }
            }
        };
        match self {
            Stop::Hamzah(c) => c.iter().for_each(|(_, d)| add(&d.cite)),
            Stop::Rasm(f) => add(&f.cite),
        }
        out
    }
}

/// What a stop on a word gives: its distinct results, and how many readings they are with the ways of the stop itself.
#[derive(Clone, Debug, serde::Serialize)]
pub struct Results {
    pub results: Vec<OneResult>,
    pub count: usize,
}
#[derive(Clone, Debug, serde::Serialize)]
pub struct OneResult {
    pub text: String,
    /// The names of the forms that give it; none where the books' derivations have no name for it.
    pub labels: Vec<String>,
}

pub struct Choices<'e> {
    pub e: &'e Engine,
    pub rawi: Rawi,
    pub(crate) at: Ref,
    pub(crate) stop: Option<bool>,
    pub span: Span<'e>,
    /// The start's own values, from that part.
    start: Choice,
    pub(crate) hafs: Arc<HafsRun>,
    /// The default reading.
    pub ran: Ran,
    /// The questions that are a reader's choice, by their place in `ran.asked`, in the order they are listed.
    pub sites: Vec<usize>,
    pub offered: Offered,
    pub avail: ByKey<Arc<Ways>>,
    /// The keys that take another's value.
    pub tied: ByKey<ChoiceKey>,
    /// The stop forms of the word stopped on, by label.
    pub forms: Vec<(String, Stop)>,
    /// [`Choices::hidden`], once it is asked for.
    hides: OnceLock<Vec<ChoiceKey>>,
}

/// A choice as it is read.
pub struct Resolved<'a> {
    pub selection: Selection,
    pub ran: Cow<'a, Ran>,
    /// The stop form, where the word stopped on has any.
    pub waqf: Option<(String, Stop)>,
}

impl Resolved<'_> {
    /// The vowel that the stop moves from the word's opening hamzah onto the word before it, where its form has that naql.
    pub(crate) fn opening_naql(&self) -> Option<Option<Vowel>> {
        let combo = self.waqf.as_ref()?.1.combo()?;
        let (h, _) = combo.iter().find(|(_, d)| d.initial && d.takhfif == waqf::Takhfif::Naql)?;
        Some(h.vowel)
    }
}

/// The hāʾ of a ṣilah that is read with none: merged into the hāʾ after it, which the later idghām does.
fn merged_silah(ran: &Ran, a: &Asked) -> bool {
    if a.value != Val::Silah || !matches!(a.key, Key::SilahHa | Key::SilahHaMutaharrik) {
        return false;
    }
    let w = &ran.p.words[a.word];
    let after = w.iter().position(|s| s.id.0 == a.letter.0).and_then(|j| w.get(j + 1));
    !after.is_some_and(|s| matches!(s.small, Some(Small::Waw | Small::Ya)))
}

/// A name in quotes, for a message: single ones, or double where it has a single one in it.
fn repr(s: &str) -> String {
    let q = if s.contains('\'') && !s.contains('"') { '"' } else { '\'' };
    let mut out = String::from(q);
    for c in s.chars() {
        if c == q || c == '\\' {
            out.push('\\');
        }
        out.push(c);
    }
    out.push(q);
    out
}
fn list(xs: impl IntoIterator<Item = String>) -> String {
    format!("[{}]", xs.into_iter().collect::<Vec<_>>().join(", "))
}

/// Why a choice is not read. It is its text (`From`) for who only passes it on.
#[derive(Clone, PartialEq, Debug)]
pub enum NotRead {
    /// The relations do not allow these values together.
    Refused { rawi: Rawi, selection: Selection },
    /// Anything else: a value the passage does not offer, or a fault.
    Other(String),
}
impl NotRead {
    pub fn is_refusal(&self) -> bool {
        matches!(self, NotRead::Refused { .. })
    }
}
impl fmt::Display for NotRead {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        match self {
            NotRead::Refused { rawi, selection } => {
                let sel: Vec<_> = selection.iter().map(|(k, v)| format!("{}: {}", repr(&k.to_string()), repr(v.name()))).collect();
                write!(f, "taḥrīr: {{{}}} is not an allowed combination for {}", sel.join(", "), rawi.name())
            }
            NotRead::Other(e) => f.write_str(e),
        }
    }
}
impl From<String> for NotRead {
    fn from(e: String) -> NotRead {
        NotRead::Other(e)
    }
}
impl From<NotRead> for String {
    fn from(e: NotRead) -> String {
        e.to_string()
    }
}

impl<'e> Choices<'e> {
    fn info(&self, a: &Asked) -> Option<&'e KeyInfo> {
        let own = self.e.st.info(a.key);
        if own.is_some_and(|k| k.cat.is_some()) { own } else { self.e.st.info(a.answer.base).or(own) }
    }
    pub fn at_stop(&self, a: &Asked) -> bool {
        self.span.stop && a.i + 1 == self.span.len()
    }

    /// The group and rank of a question in the list of choices.
    fn order(&self, a: &Asked, k: &KeyInfo) -> (u32, f64) {
        let holds = |c: &OrderIf| match c {
            OrderIf::Seg(n) => a.seg == *n,
            OrderIf::ListedOnly(t) => a.alone.has(t.0),
            OrderIf::StopTag(t) => self.at_stop(a) && a.seg_tags.has(t.0),
        };
        let at = k.order_at.iter().find(|(c, _)| holds(c)).map(|x| x.1).or(k.order);
        let (g, rank) = at.unwrap_or((0, Rank::At(99.0)));
        let Rank::Class(_) = rank else {
            let Rank::At(x) = rank else { unreachable!() };
            return (g, x);
        };
        // (a letter with a class and a listed place: the class, as the rule reads it)
        let mut of: Vec<&str> = a.seg_tags.names().into_iter().filter_map(|t| t.strip_prefix("imala:")).collect();
        of.iter_mut().for_each(|t| *t = t.split(':').next().unwrap_or(t));
        let class = of.into_iter().min_by_key(|c| (*c == "imala_listed", *c));
        match class.and_then(Key::parse).and_then(|c| self.e.st.info(c)).and_then(|k| k.order) {
            Some((g, Rank::At(x))) => (g, x),
            Some((g, _)) => (g, 99.0),
            None => (g, 99.0),
        }
    }

    /// Whether a question is a reader's choice and not a parameter of the rules.
    fn keeps(&self, a: &Asked) -> bool {
        let (sp, after) = (&self.span, a.i >= self.span.len());
        let Some(k) = self.info(a).filter(|k| k.order.is_some()) else { return false };
        if after && sp.stop {
            return false;
        }
        if a.void {
            return false;
        }
        if k.absent.is_some_and(|x| *a.answer.values == [x]) {
            return false;
        }
        if k.only_where == Some(OnlyWhere::Differs) {
            let hafs = || self.e.st.resolve(Rawi::HAFS, a.key, sp.all[a.i], a.tags);
            if after || (a.answer.values.len() == 1 && hafs().is_ok_and(|h| h.values == a.answer.values)) {
                return false;
            }
        }
        if k.waqf_form && self.e.waqf_hamz.has(self.rawi) {
            return false;
        }
        if after && (k.waqf_form || self.order(a, k).0 == 1) {
            return false; // (the rules read the passage's last word as stopped on: these are no choice of its)
        }
        // (every nūn sākinah and tanwīn asks for its ḍabṭ: the rule named is the ikhfāʾ before غ and خ, idah 138)
        if a.key == Key::Dabt && !a.near {
            return false;
        }
        // (the ṣilah of the plural mīm before a hamzah has a key of its own, `silah_mim_hamza`; the madd of every other letter
        // the rāwī reads where Ḥafṣ does not is named: wafi 74, idah 83)
        let mim = a.seg_tags.has(tag::SILAH) && a.tags.has(tag::MIM_JAM);
        a.key != Key::Munfasil || !mim || self.hafs.munfasil.contains(&sp.all[a.i])
    }

    /// The questions of a run that are choices, in the order they are listed: by group, then word, then rank.
    pub(crate) fn kept(&self, ran: &Ran, also: impl Fn(&Asked) -> bool) -> Vec<usize> {
        let mut out: Vec<(u32, usize, f64, usize, usize)> = vec![];
        for (n, a) in ran.asked.iter().enumerate() {
            if also(a) && self.keeps(a) && !merged_silah(ran, a) {
                let (g, r) = self.order(a, self.info(a).unwrap());
                out.push((g, a.i, r, a.seg, n));
            }
        }
        out.sort_by(|a, b| (a.0, a.1).cmp(&(b.0, b.1)).then(a.2.total_cmp(&b.2)).then((a.3, a.4).cmp(&(b.3, b.4))));
        out.into_iter().map(|x| x.4).collect()
    }

    /// The stop on the passage's last word as a run leaves it, and the word's place; none where the rāwī chooses no form
    /// there.
    fn hamzah_stop<'a>(&'a self, ran: &'a Ran) -> Res<Option<(usize, waqf::Stop<'a>)>> {
        let sp = &self.span;
        let Some(slot) = sp.stop_word() else { return Ok(None) };
        let k = sp.len() - 1;
        let first = |key| self.e.st.resolve(self.rawi, key, slot, ran.p.words[k].tags()).map(|a| a.values[0]);
        let stop = waqf::Stop {
            table: &self.e.waqf,
            scope: waqf::Scope::of(first(Key::WaqfHamz)?).ok_or("a waqf_hamz the stop does not know")?,
            prev: k.checked_sub(1).map(|j| ran.p.words[j].as_slice()),
            wasl_after: ran.p.words.get(k + 1).and_then(|w| w.first()).is_some_and(|n| n.wasl),
            order: waqf::ZaidOrder::of(first(Key::WaqfZaidOrder)?).unwrap_or_default(),
            madhhabs: waqf::MadhhabOrder::of(first(Key::WaqfMadhhabOrder)?).unwrap_or_default(),
        };
        Ok(Some((k, stop)))
    }

    /// Every distinct result of the stop on a hamzah, those with a label and those without; none where the stop changes
    /// no hamzah of the word.
    pub fn stop_results(&self) -> Res<Option<Results>> {
        let Some((k, stop)) = self.hamzah_stop(&self.ran)? else { return Ok(None) };
        let w = &self.ran.p.words[k];
        if stop.scope == waqf::Scope::None || stop.spots(w)?.is_empty() {
            return Ok(None);
        }
        let sign = self.e.d.sign(self.span.all[k]);
        let one = |f: &waqf::Form| Ok(OneResult { text: write::write(&f.segs, &sign)?, labels: f.labels() });
        let results = stop.forms(w, waqf::Options::ALL)?.iter().map(one).collect::<Res<_>>()?;
        Ok(Some(Results { results, count: stop.count(w, waqf::Options::default())? }))
    }

    /// The stop forms of the word stopped on as a run leaves it.
    fn stop_forms(&self, ran: &Ran) -> Res<Vec<(String, Stop)>> {
        let sp = &self.span;
        let Some((k, stop)) = self.hamzah_stop(ran)? else { return Ok(vec![]) };
        let (w, slot) = (&ran.p.words[k], sp.all[k]);
        let forms = self.hamzah_forms(w, stop)?;
        if sp.rasm.is_empty() {
            return Ok(forms.into_iter().map(|(l, c)| (l, Stop::Hamzah(c))).collect());
        }
        if forms.iter().any(|(_, c)| !c.is_empty()) {
            return Err(format!(
                "{} {slot}: stops of the rasm ({}) on a word with stop forms of the hamzah ({})",
                self.rawi.name(),
                list(sp.rasm.iter().map(|f| repr(&f.label))),
                list(forms.iter().map(|f| repr(&f.0)))
            ));
        }
        Ok(sp.rasm.iter().map(|f| (f.label.clone(), Stop::Rasm(f.clone()))).collect())
    }

    /// Each label once, in the order of the combinations; none for a rāwī who changes no hamzah at a stop, and `tahqiq`
    /// alone for a word with no hamzah that a stop changes.
    fn hamzah_forms(&self, w: &[Seg], stop: waqf::Stop) -> Res<Vec<(String, Combo)>> {
        if w.is_empty() || stop.scope == waqf::Scope::None {
            return Ok(vec![]);
        }
        let mut out: Vec<(String, Combo)> = vec![];
        for c in stop.combos(w, waqf::Options::ALL)? {
            if let Some(l) = waqf::label(&c)
                && !out.iter().any(|x| x.0 == l)
                && self.e.relations.stop_form(self.rawi, &c)
            {
                out.push((l, c));
            }
        }
        Ok(out)
    }

    /// The reading a choice asks for: every key at the value chosen or its first, a tied key at the other's, and the first
    /// stop form the relations allow with them where none is chosen. A key the passage does not have is ignored. An error for
    /// what is no key at all, for a value the passage does not offer and for a selection the relations refuse.
    pub fn resolve(&self, choice: &Chosen, marks: bool) -> Result<Resolved<'_>, NotRead> {
        known_keys(choice)?;
        let r = self.rawi;
        let mut sel: Selection = self.offered.0.iter().map(|(k, (vs, _))| (*k, vs[0])).collect();
        let mut bad = vec![];
        for (k, v) in choice {
            let Some((key, (vs, _))) = ChoiceKey::parse(k).and_then(|k| self.offered.0.get_key_value(&k)) else { continue };
            match Val::parse(v).filter(|v| vs.contains(v)) {
                Some(v) => drop(sel.insert(*key, v)),
                None => bad.push((k, v, vs)),
            }
        }
        for (k, p) in &self.tied {
            if let (true, Some(v)) = (sel.contains_key(k), sel.get(p).copied()) {
                sel.insert(*k, v);
            }
        }
        if !bad.is_empty() {
            let asked = bad.iter().map(|(k, v, _)| format!("({}, {})", repr(k), repr(v)));
            let has = |vs: &Vals| list(vs.iter().map(|v| repr(v.name())));
            let has = bad.iter().map(|(k, _, vs)| format!("({}, {})", repr(k), has(vs)));
            return Err(format!("{} has no {} here; has {}", r.name(), list(asked), list(has)).into());
        }

        let mut c = self.start.clone();
        for (k, v) in choice {
            if let (Some(k), Some(v)) = (ChoiceKey::parse(k), Val::parse(v)) {
                c.set(k, v);
            }
        }
        sel.iter().for_each(|(k, v)| c.set(*k, *v));
        let same = self.ran.asked.iter().all(|a| c.value(&a.answer, self.span.all[a.i]) == a.value);
        let ran = if same && (self.ran.marked || !marks) {
            Cow::Borrowed(&self.ran)
        } else {
            Cow::Owned(self.e.run(&self.span, &c, marks.then_some(&*self.hafs))?)
        };

        let forms = self.stop_forms(&ran)?;
        let farsh = self.farsh_read();
        let check = |f: Option<&Stop>| {
            self.e.relations.check(r, &sel, &farsh, Scope::Span, &self.offered, f.and_then(|f| f.combo()))
        };
        let mut waqf = None;
        if !forms.is_empty() {
            let asked = choice.get("waqf");
            let pick = asked.and_then(|l| forms.iter().find(|f| f.0 == *l));
            if let (Some(l), None) = (asked, pick) {
                let slot = self.span.all[self.span.len() - 1];
                let has = list(forms.iter().map(|f| repr(&f.0)));
                return Err(format!("{} has no waqf {} at {slot}; has {has}", r.name(), repr(l)).into());
            }
            let pick = pick.or_else(|| forms.iter().find(|f| check(Some(&f.1)).is_empty())).unwrap_or(&forms[0]);
            waqf = Some(pick.clone());
        }
        if !check(waqf.as_ref().map(|w| &w.1)).is_empty() {
            return Err(NotRead::Refused { rawi: r, selection: sel });
        }
        Ok(Resolved { selection: sel, ran, waqf })
    }

    /// The farsh the passage reads at the words the rāwī's rows name.
    fn farsh_read(&self) -> FarshRead {
        let named = self.e.relations.rows(self.rawi).flat_map(|x| x.farsh());
        let read = |s: Slot| match self.span.farsh.get(self.span.slots().iter().position(|x| *x == s)?)? {
            Farsh::Text(g) => Some((s, g.key())),
            _ => None,
        };
        named.filter_map(read).collect()
    }

    /// Whether the start of the reading sets the value of this question.
    pub(crate) fn started(&self, a: &Asked) -> bool {
        !self.start.start.is_empty() && self.start.start.contains_key(&(a.answer.base, self.span.all[a.i]))
    }

    /// The keys with two values or more that are no choice after all: every site of theirs is one `hidden` of `keys.yaml`
    /// names.
    pub fn hidden(&self) -> &[ChoiceKey] {
        self.hides.get_or_init(|| self.find_hidden())
    }
    fn find_hidden(&self) -> Vec<ChoiceKey> {
        let mut out: ByKey<bool> = ByKey::default();
        for s in &self.sites {
            let a = &self.ran.asked[*s];
            let k = a.answer.key;
            let Some(info) = self.e.st.info(a.answer.base).filter(|i| !i.hidden.is_empty()) else { continue };
            let is = info.hidden.iter().any(|h| match h {
                Hidden::Stop => self.at_stop(a),
                Hidden::HamzataynKal => {
                    self.ran.asked.iter().any(|x| x.rule == "hamzatayn_kal" && x.touched.contains(&(a.i, a.seg)))
                }
            });
            *out.entry(k).or_insert(true) &= is;
        }
        out.retain(|k, is| *is && self.offered.0[k].0.len() > 1 && !self.tied.contains_key(k));
        out.into_keys().collect()
    }

    /// The passage with one value of a key and all else as by default; whether the relations allow it is not asked.
    pub(crate) fn alone(&self, k: ChoiceKey, v: Val) -> Res<Ran> {
        let mut c = self.start.clone();
        c.set(k, v);
        self.e.run(&self.span, &c, None)
    }

    /// What the reader may choose: key → value → pages, the default first.
    pub fn list(&self) -> IndexMap<String, IndexMap<String, Pages>> {
        let hidden = self.hidden();
        let mut out = IndexMap::new();
        for (k, w) in &self.avail {
            if !self.tied.contains_key(k) && !hidden.contains(k) {
                out.insert(k.to_string(), w.iter().cloned().collect());
            }
        }
        let slots = self.span.slots();
        for (i, s) in slots.iter().enumerate() {
            let gs = self.e.read_at(self.rawi, *s, self.span.stop && i + 1 == slots.len());
            if gs.len() > 1 {
                out.insert(format!("farsh:{s}"), gs.iter().map(|g| (g.key(), g.pages(self.rawi))).collect());
            }
        }
        if self.forms.len() > 1 {
            out.insert("waqf".into(), self.forms.iter().map(|(l, f)| (l.clone(), f.pages())).collect());
        }
        out
    }
}
