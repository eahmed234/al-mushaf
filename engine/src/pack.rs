//! A page pack: a page's default reading, and every other form its options give each of its words, so that a client with no
//! engine shows any choice (docs/packs.md has the format). `resolve` is that client.
//!
//! The engine reads the page at the default and with each option switched, alone and beside each other switched option, and
//! sees which words change; each such word then has a table of its item under every allowed combination of the options it
//! depends on. An option's index is its place in `keys`; a value's, its place in the option's list, 0 the default.
use crate::choices::{Choices, is_part};
use crate::data::Res;
use crate::joins::{self, KEYS};
use crate::layout::{Row, RowKind};
use crate::page::{Item, Own, Read, Render, Rule, SAJDAH, View, WordItem, words_of};
use crate::rawi::Rawi;
use crate::records::{FARSH_FEATURE, Word};
use crate::relations::{FarshRead, Implication, Offered, Scope, Selection, farsh_key};
use crate::rules::waqf::Combo;
use crate::slot::Slot;
use crate::span::Chosen;
use crate::statements::{ByKey, ChoiceKey};
use crate::vocab::{Val, Vals};
use foldhash::{HashMap, HashSet};
use indexmap::{IndexMap, IndexSet};
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use std::cell::RefCell;
use std::collections::BTreeSet;
use std::fmt;
use std::sync::Arc;

pub const SCHEMA: u32 = 5;
/// Pages in a file.
pub const BUNDLE: u32 = 8;
/// The combinations a word's table is made from, at most.
const PRODUCT: usize = 4096;
/// The combinations of the other options tried for an allowed reading, at most.
const TRIED: usize = 256;

/// A rule of a page: its word, and its place among that word's.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub struct At(pub Slot, pub u32);
impl fmt::Display for At {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "{}#{}", self.0, self.1)
    }
}
impl Serialize for At {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.collect_str(self)
    }
}
impl<'de> Deserialize<'de> for At {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<At, D::Error> {
        let s = String::deserialize(d)?;
        let at = s.split_once('#').and_then(|(a, b)| Some(At(Slot::parse(a)?, b.parse().ok()?)));
        at.ok_or_else(|| serde::de::Error::custom(format!("{s:?} is no rule of a word")))
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug, Serialize, Deserialize)]
pub enum Kind {
    #[serde(rename = "u")]
    Usul,
    #[serde(rename = "f")]
    Farsh,
    #[serde(rename = "w")]
    Waqf,
}
/// An option of a page: its name, its values with the default first, and what it is.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct PageKey(pub String, pub Vec<String>, pub Kind);

/// Values that are read together: of the options `cats` names, the tuples in `allowed`.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Constraint {
    pub id: String,
    pub cats: Vec<String>,
    pub allowed: Vec<Vec<String>>,
    pub cite: Option<String>,
}

/// The options a word depends on, and its item by their values ("1.0.2"), where that is not the default's.
pub type Var = (Vec<usize>, IndexMap<String, Item<At>>);

#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Pack {
    pub page: u32,
    pub rawi: Rawi,
    pub keys: Vec<PageKey>,
    /// An option that takes another's value.
    pub tied: IndexMap<String, String>,
    /// An option that stands for a category in the constraints written for it.
    pub as_base: IndexMap<String, String>,
    pub constraints: Vec<Constraint>,
    pub view: View<At>,
    pub var: IndexMap<Slot, Var>,
    /// The word read just before the page's first one, and the one just after its last, as the default reads it: its text with
    /// its pause sign and no sajdah sign. Only where it is of the same verse in the rāwī's own numbering, so that a client can
    /// write the page's edges by rules that look at the next word. Not in the view: the page does not show it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub before: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub after: Option<String>,
}

/// What the catalogue of a rāwī's options needs of a page.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Facts {
    pub rules: IndexMap<String, RuleFact>,
    pub cites: IndexMap<String, IndexMap<String, Vec<String>>>,
    /// The words the options of one place are on.
    pub texts: IndexMap<Slot, Option<String>>,
    pub stop: Option<Slot>,
    pub stop_text: Option<String>,
    /// The options that change a word of the page.
    pub visible: Vec<String>,
    /// The values no allowed reading reached.
    pub unread: Vec<Unread>,
    /// The readings made, and the most options a word depends on.
    pub reads: usize,
    pub largest: usize,
}
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct RuleFact {
    pub cat: String,
    pub table: String,
    pub case: String,
    pub slots: Vec<Slot>,
}
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Unread {
    pub key: String,
    pub wajh: String,
}

/// The file a page is in: `p001-008`.
pub fn bundle(page: u32) -> String {
    let a = (page - 1) / BUNDLE * BUNDLE + 1;
    format!("p{a:03}-{:03}", a + BUNDLE - 1)
}

/// The word an option of one place is on.
pub fn place(key: &str) -> Option<Slot> {
    key.strip_prefix("farsh:").or_else(|| key.split_once('@').map(|x| x.1)).and_then(Slot::parse)
}

// --- the client: no engine -------------------------------------------------------------------------------------------

/// The constraints of a page over the places of its options.
pub struct Judge<'a> {
    keys: &'a [PageKey],
    rows: Vec<(&'a Constraint, Vec<usize>)>,
}
impl<'a> Judge<'a> {
    /// A constraint binds where the page has an option for each of its `cats`: the one of that name, else the first that
    /// stands for it.
    pub fn new(keys: &'a [PageKey], as_base: &IndexMap<String, String>, rows: impl IntoIterator<Item = &'a Constraint>) -> Self {
        let of = |cat: &String| {
            let judged = || keys.iter().enumerate().filter(|(_, k)| k.2 != Kind::Farsh);
            let own = judged().find(|(_, k)| k.0 == *cat);
            own.or_else(|| judged().find(|(_, k)| as_base.get(&k.0) == Some(cat))).map(|x| x.0)
        };
        let rows = rows.into_iter().filter_map(|c| Some((c, c.cats.iter().map(of).collect::<Option<_>>()?))).collect();
        Judge { keys, rows }
    }
    /// The constraints the values break.
    pub fn violated(&self, ix: &[usize]) -> impl Iterator<Item = &'a Constraint> {
        let read = |i: &usize| &self.keys[*i].1[ix[*i]];
        self.rows.iter().filter(move |(c, at)| !c.allowed.iter().any(|a| a.iter().eq(at.iter().map(read)))).map(|x| x.0)
    }
    pub fn allows(&self, ix: &[usize]) -> bool {
        self.violated(ix).next().is_none()
    }
}

/// Why a page is not read as asked.
#[derive(Clone, PartialEq, Debug)]
pub enum Refused {
    /// The constraints broken.
    Disallowed(Vec<String>),
    /// The page's option has no such value.
    NoWajh(String),
}

/// The place of a value in its option's list. A farsh value saved before two texts of the same letters were told apart by a
/// feature ("text +taqlil@3") names the first with that text.
pub fn wajh_index(k: &PageKey, wajh: &str) -> Option<usize> {
    let bare = || (k.2 == Kind::Farsh).then(|| k.1.iter().position(|w| w.split(" +").next() == Some(wajh))).flatten();
    k.1.iter().position(|w| w == wajh).or_else(bare)
}

impl Pack {
    pub fn judge(&self) -> Judge<'_> {
        Judge::new(&self.keys, &self.as_base, &self.constraints)
    }
    fn index(&self, name: &str) -> usize {
        self.keys.iter().position(|k| k.0 == name).expect("a tied option of the page")
    }
    /// The value of every option under a choice. The stop form, where the choice names none the page has, is the first the
    /// constraints allow with the rest.
    pub fn indices(&self, choice: &Chosen, judge: &Judge) -> Result<Vec<usize>, Refused> {
        let mut free = None;
        let mut out = Vec::with_capacity(self.keys.len());
        for (i, k) in self.keys.iter().enumerate() {
            let v = choice.get(&k.0);
            out.push(if k.2 == Kind::Waqf {
                let at = v.and_then(|v| k.1.iter().position(|w| w == v));
                if at.is_none() {
                    free = Some(i);
                }
                at.unwrap_or(0)
            } else if let Some(v) = v {
                let no = || Refused::NoWajh(format!("{} has no {}={v} on page {}; has {:?}", self.rawi.name(), k.0, self.page, k.1));
                wajh_index(k, v).ok_or_else(no)?
            } else {
                0
            });
        }
        for (k, p) in &self.tied {
            out[self.index(k)] = out[self.index(p)];
        }
        if let Some(w) = free {
            let first = (0..self.keys[w].1.len()).find(|j| {
                out[w] = *j;
                judge.allows(&out)
            });
            out[w] = first.unwrap_or(0);
        }
        Ok(out)
    }

    /// The page under a choice: the engine's own view of it.
    pub fn resolve(&self, choice: &Chosen) -> Result<View<u32>, Refused> {
        self.resolve_with(choice, &self.judge())
    }
    pub fn resolve_with(&self, choice: &Chosen, judge: &Judge) -> Result<View<u32>, Refused> {
        let ix = self.indices(choice, judge)?;
        let bad: Vec<String> = judge.violated(&ix).map(|c| c.id.clone()).collect();
        if !bad.is_empty() {
            return Err(Refused::Disallowed(bad));
        }
        let of = |w: &WordItem<At>| -> Option<&Item<At>> {
            let (on, table) = self.var.get(&w.slot)?;
            table.get(&combination(on.iter().map(|d| ix[*d])))
        };
        let v = &self.view;
        let read: Vec<Option<&WordItem<At>>> = v.lines.iter().flat_map(|l| l.items.iter().flatten()).map(|x| match x {
            Item::Word(w) => match of(w) {
                Some(Item::Word(x)) => Some(x),
                _ => Some(w),
            },
            _ => None,
        }).collect();
        let (mut ids, mut rules) = (HashMap::default(), vec![]);
        for w in read.iter().flatten() {
            for (k, x) in w.rules.iter().enumerate() {
                let id = rules.len() as u32 + 1;
                ids.insert(At(w.slot, k as u32), id);
                rules.push(Rule {
                    id,
                    cat: x.cat.clone(),
                    wajh: x.wajh.clone(),
                    slot: x.slot.unwrap_or(w.slot),
                    differs: x.differs,
                    text_visible: x.text_visible,
                    placed: x.placed,
                    off_page: x.off_page,
                });
            }
        }
        let id = |a: At| ids[&a];
        let notes = read.iter().flatten().flat_map(|w| w.notes.iter().map(|n| n.named(id))).collect();
        let mut read = read.iter();
        let mut item = |x: &Item<At>| {
            let w = read.next().unwrap();
            match x {
                Item::Word(_) => Item::Word(w.unwrap().named(id, vec![], vec![])),
                Item::Empty { slot, hafs } => Item::Empty { slot: *slot, hafs: hafs.clone() },
                Item::Hizb { slot, text } => Item::Hizb { slot: *slot, text: text.clone() },
                Item::Ayah { n, slot, text } => Item::Ayah { n: *n, slot: *slot, text: text.clone() },
            }
        };
        let lines = v.lines.iter().map(|l| l.with(l.items.as_ref().map(|i| i.iter().map(&mut item).collect()))).collect();
        let choice = choice.iter().map(|(k, v)| (k.clone(), v.clone())).collect();
        Ok(v.with(Some(choice), lines, Some(rules), Some(notes)))
    }
}

/// Values as a table names them.
fn combination(ix: impl Iterator<Item = usize>) -> String {
    ix.map(|i| i.to_string()).collect::<Vec<_>>().join(".")
}

/// A view in a pack's form: each rule with the word that has it, named by its place there. One of a word before the page
/// goes with the page's first word, ahead of that word's own; one of a word after it, where the page ends inside an āyah, with
/// the page's last word, after that word's own.
pub fn packed(v: &View<u32>) -> Res<View<At>> {
    let (first, last) = (v.words().next().map(|w| w.slot), v.words().last().map(|w| w.slot));
    let mut own: HashMap<Slot, Vec<Own>> = HashMap::default();
    let mut at: Vec<At> = vec![];
    // (before the page, on it, after it)
    let mut part = 0;
    for x in v.rules.as_deref().unwrap_or_default() {
        let (first, last) = first.zip(last).ok_or("a page with no word")?;
        let (to, of) = match x.off_page {
            false => (x.slot, 1),
            true if x.slot < first => (first, 0),
            true => (last, 2),
        };
        if of < part {
            return Err(format!("page {:?}: rule {} of {} is out of the page's order", v.page, x.id, x.slot));
        }
        part = of;
        let xs = own.entry(to).or_default();
        at.push(At(to, xs.len() as u32));
        xs.push(Own {
            cat: x.cat.clone(),
            wajh: x.wajh.clone(),
            slot: x.off_page.then_some(x.slot),
            differs: x.differs,
            text_visible: x.text_visible,
            placed: x.placed,
            off_page: x.off_page,
        });
    }
    let id = |n: u32| at[n as usize - 1];
    let mut notes: HashMap<Slot, Vec<_>> = HashMap::default();
    for n in v.notes.as_deref().unwrap_or_default() {
        notes.entry(id(n.rule).0).or_default().push(n.named(id));
    }
    let mut item = |x: &Item<u32>| match x {
        Item::Word(w) => {
            let (rules, notes) = (own.remove(&w.slot), notes.remove(&w.slot));
            Item::Word(w.named(id, rules.unwrap_or_default(), notes.unwrap_or_default()))
        }
        Item::Empty { slot, hafs } => Item::Empty { slot: *slot, hafs: hafs.clone() },
        Item::Hizb { slot, text } => Item::Hizb { slot: *slot, text: text.clone() },
        Item::Ayah { n, slot, text } => Item::Ayah { n: *n, slot: *slot, text: text.clone() },
    };
    let lines = v.lines.iter().map(|l| l.with(l.items.as_ref().map(|i| i.iter().map(&mut item).collect()))).collect();
    if let Some(s) = own.keys().next() {
        return Err(format!("page {:?}: rules of a word not on the page: {s}", v.page));
    }
    Ok(v.with(None, lines, None, None))
}

// --- building: the engine --------------------------------------------------------------------------------------------

/// A page's words in a pack's form.
type Items = Arc<Vec<WordItem<At>>>;
/// Values by option, those at the default left out.
type Assign = Vec<(usize, usize)>;

/// One rāwī's page read by the engine under any choice.
struct Reader<'a> {
    x: &'a Render,
    r: Rawi,
    page: u32,
    rows: &'a [Row],
    keys: Vec<PageKey>,
    cites: IndexMap<String, IndexMap<String, Vec<String>>>,
    tied: IndexMap<String, String>,
    as_base: IndexMap<String, String>,
    constraints: Vec<Constraint>,
    stop: Option<Slot>,
    /// The rules' options, with no way between two sūrahs.
    asked: usize,
    words: Vec<Word<'static>>,
    /// The default reading's view, as the engine gives it and in the pack's form.
    plain: View<u32>,
    default: View<At>,
    /// The ways between two sūrahs that read the page as the default does.
    same: HashSet<(usize, usize)>,
    passages: RefCell<HashMap<(Read, Vec<(String, String)>), Arc<Choices<'static>>>>,
    hafs: RefCell<HashMap<Read, Arc<Vec<Word<'static>>>>>,
    read: RefCell<HashMap<Assign, Option<Items>>>,
}

/// The options of a passage that have a place on the page or beside it, in the order the passage lists them; the ones it hides
/// left out.
pub(crate) struct Avail {
    pub keys: ByKey<Vec<(String, Vec<String>)>>,
    on: HashSet<ChoiceKey>,
}

pub(crate) fn avail(c: &Choices, page: &HashSet<Slot>) -> Avail {
    let hidden = c.hidden();
    let mut on = HashSet::default();
    let has = |i: usize| c.span.all.get(i).is_some_and(|s| page.contains(&s.spine()));
    for s in &c.sites {
        let a = &c.ran.asked[*s];
        if has(a.i) || has(a.i + 1) {
            on.insert(a.answer.key);
        }
    }
    let keys = c.avail.iter().filter(|(k, _)| !hidden.contains(k)).map(|(k, w)| (*k, w.to_vec())).collect();
    Avail { keys, on }
}

/// The page's options: its own, and those of the context that a row over one of them names. The engine judges a passage,
/// which runs over the page's edges: a row over an option of the page and one that only the context has binds there.
fn on_page(x: &Render, r: Rawi, a: &Avail) -> HashSet<ChoiceKey> {
    let as_base = x.m.e.relations.as_base(r);
    let is = |k: &ChoiceKey, n: &ChoiceKey| k == n || as_base.get(k) == Some(n);
    let bind = |row: &&Implication| row.farsh().next().is_none() && row.keys().next().is_some() && row.keys().all(|n| a.keys.keys().any(|k| is(k, &n)));
    let rows: Vec<Vec<ChoiceKey>> = x.m.e.relations.rows(r).filter(bind).map(|row| row.keys().collect()).collect();
    let mut keep: HashSet<ChoiceKey> = a.keys.keys().filter(|k| a.on.contains(k)).copied().collect();
    loop {
        let before = keep.len();
        for row in &rows {
            if row.iter().any(|n| keep.iter().any(|k| is(k, n))) {
                keep.extend(a.keys.keys().filter(|k| row.iter().any(|n| is(k, n))));
            }
        }
        if keep.len() == before {
            return keep;
        }
    }
}

impl<'a> Reader<'a> {
    fn new(x: &'a Render, r: Rawi, page: u32) -> Res<Reader<'a>> {
        let e = x.m.e;
        let rows = x.l.page(page)?;
        let read = x.read_of(r, rows, &Chosen::new())?;
        let on: Vec<Slot> = words_of(rows).flatten().copied().collect();
        let here: HashSet<Slot> = on.iter().copied().collect();
        let c = Arc::new(e.choices(r, read.at, read.stop, &Chosen::new(), true)?);
        let a = avail(&c, &here);
        let keep = on_page(x, r, &a);
        let mut keys: Vec<PageKey> = vec![];
        let mut cites = IndexMap::new();
        let mut put = |keys: &mut Vec<PageKey>, name: String, ways: Vec<(String, Vec<String>)>, kind| {
            keys.push(PageKey(name.clone(), ways.iter().map(|w| w.0.clone()).collect(), kind));
            cites.insert(name, ways.into_iter().collect());
        };
        let own: ByKey<_> = a.keys.into_iter().filter(|(k, _)| keep.contains(k)).collect();
        for (k, w) in &own {
            put(&mut keys, k.to_string(), w.clone(), Kind::Usul);
        }
        let mut last = vec![];
        for s in c.span.slots().iter().filter(|s| here.contains(&s.spine())) {
            let gs = e.groups(r, *s);
            if gs.len() > 1 {
                let ways = gs.iter().map(|g| (g.key(), g.from.clone().unwrap_or_default())).collect();
                put(&mut last, format!("farsh:{s}"), ways, Kind::Farsh);
            }
        }

        // the way between two sūrahs that the page ends or opens, and the options it has only where they are joined
        let spine = &e.d.spine;
        let before = e.d.at(on[0]).and_then(|i| i.checked_sub(1)).map(|i| spine[i].slot);
        let ends = |s: &Slot| e.d.at(*s).is_some_and(|i| spine.get(i + 1).is_none_or(|n| n.slot.surah() != s.surah()));
        let joins: IndexSet<&str> =
            before.iter().chain(&on).filter(|s| ends(s)).filter_map(|s| joins::key_after(s.surah())).collect();
        let ways: Vec<_> = joins.iter().map(|k| Ok((*k, e.joins.ways(r, k)?))).collect::<Res<_>>()?;
        let wasl: Chosen = ways.iter().filter(|(_, w)| w.iter().any(|w| w.0 == "wasl")).map(|(k, _)| (k.to_string(), "wasl".into())).collect();
        if !wasl.is_empty() {
            let read = x.read_of(r, rows, &wasl)?;
            let a = avail(&e.choices(r, read.at, read.stop, &wasl, false)?, &here);
            for (k, w) in a.keys.into_iter().filter(|(k, _)| a.on.contains(k) && !own.contains_key(k)) {
                put(&mut keys, k.to_string(), w, Kind::Usul);
            }
        }
        let asked = keys.len();
        for (k, w) in &ways {
            put(&mut keys, k.to_string(), w.iter().map(|w| (w.0.to_owned(), w.1.to_vec())).collect(), Kind::Usul);
        }
        keys.extend(last);
        if c.forms.len() > 1 {
            keys.push(PageKey("waqf".into(), c.forms.iter().map(|f| f.0.clone()).collect(), Kind::Waqf));
        }
        let hidden = c.hidden();
        let shown = |k: &ChoiceKey| own.contains_key(k) && !hidden.contains(k);
        let tied = c.tied.iter().filter(|(k, p)| shown(k) && shown(p)).map(|(k, p)| (k.to_string(), p.to_string())).collect();
        let (as_base, constraints) = rows_of(x, r, &keys, &c)?;
        let words = c.read(&Chosen::new(), true)?;
        let hafs = Arc::new(x.hafs(read)?);
        let plain = x.view(r, Some(page), rows, &Chosen::new(), &words, &hafs)?;
        let default = packed(&plain)?;
        let mut out = Reader {
            x,
            r,
            page,
            rows,
            keys,
            cites,
            tied,
            as_base,
            constraints,
            stop: c.span.stop.then(|| c.span.all[c.span.len() - 1]),
            asked,
            words,
            plain,
            default,
            same: HashSet::default(),
            passages: RefCell::new(HashMap::from_iter([((read, vec![]), c)])),
            hafs: RefCell::new(HashMap::from_iter([(read, hafs)])),
            read: RefCell::default(),
        };
        let mut same = HashSet::default();
        for (i, k) in out.keys.iter().enumerate().filter(|(_, k)| KEYS.contains(&k.0.as_str())) {
            for (j, w) in k.1.iter().enumerate() {
                // (a stop and a sakt leave no sign on the page)
                let as_default = joins::join(w).is_none() || {
                    let v = out.view(&Chosen::from([(k.0.clone(), w.clone())]))?;
                    v.words().eq(out.default.words())
                };
                if as_default {
                    same.insert((i, j));
                }
            }
        }
        out.same = same;
        Ok(out)
    }

    fn view(&self, choice: &Chosen) -> Res<View<At>> {
        let read = self.x.read_of(self.r, self.rows, choice)?;
        let mut part: Vec<_> = choice.iter().filter(|(k, _)| is_part(k)).map(|(k, v)| (k.clone(), v.clone())).collect();
        part.sort();
        let key = (read, part);
        let c = self.passages.borrow().get(&key).cloned();
        let c = match c {
            Some(c) => c,
            None => {
                let c = Arc::new(self.x.m.e.choices(self.r, read.at, read.stop, choice, true)?);
                self.passages.borrow_mut().insert(key, c.clone());
                c
            }
        };
        let hafs = self.hafs.borrow().get(&read).cloned();
        let hafs = match hafs {
            Some(h) => h,
            None => {
                let h = Arc::new(self.x.hafs(read)?);
                self.hafs.borrow_mut().insert(read, h.clone());
                h
            }
        };
        let mut all = choice.clone();
        c.unhide(&mut all);
        packed(&self.x.view(self.r, Some(self.page), self.rows, choice, &c.read(&all, true)?, &hafs)?)
    }

    /// The reading's words; none where the engine refuses it.
    fn items(&self, ix: &[usize]) -> Res<Option<Items>> {
        let to: Assign = ix.iter().enumerate().filter(|(i, j)| **j > 0 && !self.same.contains(&(*i, **j))).map(|(i, j)| (i, *j)).collect();
        if let Some(x) = self.read.borrow().get(&to) {
            return Ok(x.clone());
        }
        let choice: Chosen = to.iter().map(|(i, j)| (self.keys[*i].0.clone(), self.keys[*i].1[*j].clone())).collect();
        let items = match self.view(&choice) {
            Err(e) if e.contains("taḥrīr") => None,
            Err(e) => return Err(e),
            Ok(v) if !self.framed(&v) => {
                return Err(format!("{} p{} {choice:?}: a choice changed more than words", self.r.name(), self.page));
            }
            Ok(v) => Some(Arc::new(v.words().cloned().collect())),
        };
        self.read.borrow_mut().insert(to, items.clone());
        Ok(items)
    }
    /// Everything of the page but its words is the default's.
    fn framed(&self, v: &View<At>) -> bool {
        let d = &self.default;
        let item = |(a, b): (&Item<At>, &Item<At>)| match (a, b) {
            (Item::Word(a), Item::Word(b)) => a.slot == b.slot,
            _ => a == b,
        };
        let line = |(a, b): (&crate::page::Line<Item<At>>, &crate::page::Line<Item<At>>)| {
            let (x, y) = (a.items.as_deref().unwrap_or_default(), b.items.as_deref().unwrap_or_default());
            x.len() == y.len() && x.iter().zip(y).all(item) && a.with::<()>(None) == b.with::<()>(None)
        };
        d.lines.len() == v.lines.len() && d.lines.iter().zip(&v.lines).all(line) && d.at == v.at && d.ruku == v.ruku
    }

    fn is_tied(&self, i: usize) -> bool {
        self.tied.contains_key(&self.keys[i].0)
    }
    /// The options a reader can switch.
    fn switchable(&self) -> Vec<usize> {
        (0..self.keys.len()).filter(|i| self.keys[*i].1.len() > 1 && !self.is_tied(*i)).collect()
    }
    /// The values of an option that are read: not the default, nor one known to read as it.
    fn switches(&self, i: usize) -> Vec<usize> {
        (1..self.keys[i].1.len()).filter(|j| !self.same.contains(&(i, *j))).collect()
    }
    /// The options a constraint names.
    fn partners(&self) -> Vec<usize> {
        let named = |k: &String| self.constraints.iter().any(|c| c.cats.contains(k));
        let is = |k: &PageKey| k.2 != Kind::Farsh && (named(&k.0) || self.as_base.get(&k.0).is_some_and(named));
        self.switchable().into_iter().filter(|i| is(&self.keys[*i])).collect()
    }
    /// A tied option at the value of the one it follows.
    fn tie(&self, ix: &mut [usize]) {
        let at = |n: &String| self.keys.iter().position(|k| k.0 == *n).unwrap();
        for (k, p) in &self.tied {
            ix[at(k)] = ix[at(p)];
        }
    }
}

/// Every combination of so many values each, the last fastest.
pub fn product(sizes: &[usize]) -> impl Iterator<Item = Vec<usize>> {
    let n = if sizes.contains(&0) { 0 } else { sizes.iter().product() };
    (0..n).map(|mut k: usize| {
        let mut out = vec![0; sizes.len()];
        for i in (0..sizes.len()).rev() {
            out[i] = k % sizes[i];
            k /= sizes[i];
        }
        out
    })
}

/// The page's options that stand for a category, and the rows that bind on it: over its options; and a row with a position
/// on the stop form, written out on its options and the stop's labels. A row over a farsh word is the whole reading's alone
/// (`reading` in `catalogue.rs`): no page has the word and the row's other options, and one that had would be refused here.
fn rows_of(x: &Render, r: Rawi, keys: &[PageKey], c: &Choices) -> Res<(IndexMap<String, String>, Vec<Constraint>)> {
    let rel = &x.m.e.relations;
    let bases = rel.as_base(r);
    let usul: ByKey<&Vec<String>> = keys.iter().filter(|k| k.2 == Kind::Usul).filter_map(|k| Some((ChoiceKey::parse(&k.0)?, &k.1))).collect();
    let as_base: ByKey<ChoiceKey> = usul.keys().filter_map(|k| Some((*k, *bases.get(k)?))).collect();
    let has = |k: &ChoiceKey| usul.contains_key(k) || as_base.values().any(|b| b == k);
    let cite = |row: &Implication| Some(row.cite.join("; ")).filter(|c| !c.is_empty());
    let mut out = vec![];
    for row in rel.rows(r).filter(|row| !row.on_stop() && row.keys().all(|k| has(&k))) {
        if row.farsh().next().is_some() {
            if row.farsh().all(|s| keys.iter().any(|k| k.0 == farsh_key(s))) {
                return Err(format!("{}: {} binds on a page, where no row over a farsh word is judged", r.name(), row.id));
            }
            continue;
        }
        let cats = row.keys().map(|k| k.to_string()).collect();
        out.push(Constraint { id: row.id.clone(), cats, allowed: row.allowed.clone(), cite: cite(row) });
    }
    let labels: Vec<&String> = keys.iter().filter(|k| k.2 == Kind::Waqf).flat_map(|k| &k.1).collect();
    let form = |l: &String| -> Option<&Combo> { c.forms.iter().find(|f| f.0 == *l).and_then(|f| f.1.combo()) };
    for row in rel.rows(r).filter(|row| row.on_stop() && !labels.is_empty()) {
        let own: Vec<ChoiceKey> = row.keys().collect();
        let stops = || row.over.iter().filter(|p| p.key.is_none());
        if !own.iter().all(|k| usul.contains_key(k)) || !stops().all(|p| labels.iter().any(|l| form(l).is_some_and(|c| p.at_stop(c)))) {
            continue;
        }
        let span = Offered(own.iter().map(|k| (*k, (Vals::NONE, vec![]))).collect());
        let mut allowed = vec![];
        for ix in product(&own.iter().map(|k| usul[k].len()).collect::<Vec<_>>()) {
            let values: Vec<&String> = own.iter().zip(&ix).map(|(k, i)| &usul[k][*i]).collect();
            let sel: Selection = own.iter().zip(&values).filter_map(|(k, v)| Some((*k, Val::parse(v)?))).collect();
            for l in &labels {
                if row.refuses(&sel, &FarshRead::default(), Scope::Span, &span, form(l)).is_none() {
                    allowed.push(values.iter().chain([l]).map(|v| v.to_string()).collect());
                }
            }
        }
        let cats = own.iter().map(|k| k.to_string()).chain(["waqf".into()]).collect();
        out.push(Constraint { id: row.id.clone(), cats, allowed, cite: cite(row) });
    }
    Ok((as_base.into_iter().map(|(a, b)| (a.to_string(), b.to_string())).collect(), out))
}

/// For each word the options whose switch changes it, and the values no comparison reached. An option's values are compared
/// two at a time (one against the default, else against another, until each is joined to the default), from the default
/// reading and from every single switch of another option: a word may change with one only where the other is switched
/// (Qālūn's munfaṣil on a ṣilah before a hamzah). Each comparison is of the first readings of the constraints' other
/// options under which both are allowed. A value that no such comparison joins to the default is read only where another
/// option changes with it (Warsh's naql of 69:20:1 and the idghām of 69:28:4: `together`), from every start.
fn dependencies(r: &Reader, judge: &Judge) -> Res<(IndexMap<usize, BTreeSet<usize>>, Vec<Unread>)> {
    let mut deps: IndexMap<usize, BTreeSet<usize>> = IndexMap::new();
    let mut unread = vec![];
    let sw = r.switchable();
    let partners = r.partners();
    let mut apart: Vec<(usize, usize)> = vec![];
    let mut starts: Vec<Option<(usize, usize)>> = vec![None];
    starts.extend(sw.iter().flat_map(|k| r.switches(*k).into_iter().map(|j| Some((*k, j)))));
    for start in starts {
        for i in sw.iter().copied().filter(|i| start.is_none_or(|s| s.0 != *i)) {
            let n = r.keys[i].1.len();
            let read = r.switches(i);
            // (the values joined so far; one that reads as the default is joined to it)
            let mut of: Vec<usize> = (0..n).map(|j| if j == 0 || read.contains(&j) { j } else { 0 }).collect();
            let vs: Vec<usize> = std::iter::once(0).chain(read).collect();
            let free: Vec<usize> = partners.iter().copied().filter(|p| *p != i && start.is_none_or(|s| s.0 != *p)).collect();
            for (a, j0) in vs.iter().enumerate() {
                for j in &vs[a + 1..] {
                    if of[*j0] == of[*j] {
                        continue;
                    }
                    let mut found = None;
                    for b in bases(r, &free) {
                        let at = |v: usize| {
                            let mut ix = b.clone();
                            start.iter().for_each(|s| ix[s.0] = s.1);
                            ix[i] = v;
                            ix
                        };
                        let (x, y) = (at(*j0), at(*j));
                        if allows(r, judge, &x) && allows(r, judge, &y) {
                            let (x, y) = (r.items(&x)?, r.items(&y)?);
                            if let (Some(x), Some(y)) = (x, y) {
                                found = Some((x, y));
                                break;
                            }
                        }
                    }
                    let Some((x, y)) = found else { continue };
                    let (from, to) = (of[*j], of[*j0]);
                    of.iter_mut().filter(|o| **o == from).for_each(|o| *o = to);
                    for w in (0..x.len()).filter(|w| x[*w] != y[*w]) {
                        deps.entry(w).or_default().insert(i);
                    }
                }
            }
            if start.is_none() {
                apart.extend((1..n).filter(|j| of[*j] != of[0]).map(|j| (i, j)));
            }
            for j in apart.iter().filter(|a| a.0 == i).map(|a| a.1) {
                if let Some((with, words)) = together(r, judge, start, i, j, &free)? {
                    for w in words {
                        deps.entry(w).or_default().extend(with.iter().copied());
                    }
                } else if start.is_none() {
                    let k = &r.keys[i];
                    unread.push(Unread { key: k.0.clone(), wajh: k.1[j].clone() });
                }
            }
        }
    }
    Ok((deps, unread))
}

/// The constraints allow the values, the tied options following theirs.
fn allows(r: &Reader, judge: &Judge, ix: &[usize]) -> bool {
    let mut ix = ix.to_vec();
    r.tie(&mut ix);
    judge.allows(&ix)
}

/// The value `j` of an option against its default where no reading of the others allows both: the first reading with the
/// default, and of those with `j` the one that differs from it in the fewest options. The options that change, `i` among
/// them, and the words that do: nothing tells which of the options a word follows, so it is on them all.
fn together(
    r: &Reader,
    judge: &Judge,
    start: Option<(usize, usize)>,
    i: usize,
    j: usize,
    free: &[usize],
) -> Res<Option<(Vec<usize>, Vec<usize>)>> {
    let read = |v: usize| {
        bases(r, free).map(move |mut ix| {
            start.iter().for_each(|s| ix[s.0] = s.1);
            ix[i] = v;
            ix
        }).filter(|ix| allows(r, judge, ix))
    };
    let changed = |x: &[usize], y: &[usize]| (0..x.len()).filter(|k| x[*k] != y[*k]).collect::<Vec<_>>();
    for x in read(0) {
        let Some(a) = r.items(&x)? else { continue };
        let mut near: Vec<_> = read(j).map(|y| (changed(&x, &y), y)).collect();
        near.sort_by_key(|y| y.0.len());
        for (with, y) in near {
            if let Some(b) = r.items(&y)? {
                return Ok(Some((with, (0..a.len()).filter(|w| a[*w] != b[*w]).collect())));
            }
        }
        return Ok(None);
    }
    Ok(None)
}

/// The values of the constraints' options `free`, the default first.
fn bases(r: &Reader, free: &[usize]) -> impl Iterator<Item = Vec<usize>> {
    let sizes: Vec<usize> = free.iter().map(|i| r.keys[*i].1.len()).collect();
    let n = r.keys.len();
    let combos: Vec<Vec<usize>> = product(&sizes).take(TRIED).collect();
    combos.into_iter().map(move |c| {
        let mut ix = vec![0; n];
        free.iter().zip(c).for_each(|(i, j)| ix[*i] = j);
        ix
    }).collect::<Vec<_>>().into_iter()
}

/// Each word's table: every allowed combination of its options whose item is not the default's.
fn tables(r: &Reader, judge: &Judge, deps: &IndexMap<usize, BTreeSet<usize>>) -> Res<IndexMap<Slot, Var>> {
    let base: Vec<&WordItem<At>> = r.default.words().collect();
    let partners = r.partners();
    let mut out = IndexMap::new();
    for (w, on) in deps {
        let on: Vec<usize> = on.iter().copied().collect();
        let sizes: Vec<usize> = on.iter().map(|i| r.keys[*i].1.len()).collect();
        let n: usize = sizes.iter().product();
        if n > PRODUCT {
            let names: Vec<_> = on.iter().map(|i| &r.keys[*i].0).collect();
            return Err(format!("{} p{} {}: {n} combinations over {names:?}", r.r.name(), r.page, base[*w].slot));
        }
        let free: Vec<usize> = partners.iter().copied().filter(|p| !on.contains(p)).collect();
        let mut table = IndexMap::new();
        for c in product(&sizes).skip(1) {
            for mut ix in bases(r, &free) {
                on.iter().zip(&c).for_each(|(i, j)| ix[*i] = *j);
                let mut tied = ix.clone();
                r.tie(&mut tied);
                if !judge.allows(&tied) {
                    continue;
                }
                if let Some(items) = r.items(&ix)? {
                    if items[*w] != *base[*w] {
                        table.insert(combination(c.iter().copied()), Item::Word(items[*w].clone()));
                    }
                    break;
                }
            }
        }
        if !table.is_empty() {
            out.insert(base[*w].slot, (on, table));
        }
    }
    Ok(out)
}

/// The pack of a page, and what the catalogue needs of it.
pub fn build(x: &Render, r: Rawi, page: u32) -> Res<(Pack, Facts)> {
    build_viewed(x, r, page).map(|(p, _)| p)
}
/// The same, and the default reading's view (`Render::page`) it was made from.
pub fn build_viewed(x: &Render, r: Rawi, page: u32) -> Res<((Pack, Facts), View<u32>)> {
    let p = Reader::new(x, r, page)?;
    let judge = Judge::new(&p.keys, &p.as_base, &p.constraints);
    let (deps, unread) = dependencies(&p, &judge)?;
    let var = tables(&p, &judge, &deps)?;
    let facts = facts(&p, &deps, unread);
    let (before, after) = beside(&p)?;
    drop(judge);
    let Reader { keys, tied, as_base, constraints, plain, default: view, .. } = p;
    Ok(((Pack { page, rawi: r, keys, tied, as_base, constraints, view, var, before, after }, facts), plain))
}

/// `before` and `after` of a page's pack.
fn beside(p: &Reader) -> Res<(Option<String>, Option<String>)> {
    let (x, r) = (p.x, p.r);
    let on: HashSet<Slot> = words_of(p.rows).flatten().copied().collect();
    let here = |w: &Word| on.contains(&w.slot.spine());
    let (Some(i), Some(j)) = (p.words.iter().position(here), p.words.iter().rposition(here)) else { return Ok((None, None)) };
    let verse = |s: Slot| (s.surah(), x.l.verse(x.m.e, r, s.spine()));
    let text = |w: &Word, edge: Slot| {
        let t = w.text.as_ref().filter(|_| verse(w.slot) == verse(edge))?;
        Some(t.chars().filter(|c| *c != SAJDAH).collect())
    };
    // (two words read as a page of their own: with the āyah before them and the word after)
    let read = |a: Slot, b: Slot| {
        let row = Row { width: None, kind: RowKind::Text(vec![a.spine(), b.spine()]) };
        let read = x.read_of(r, &[row], &Chosen::new())?;
        x.m.read(r, read.at, read.stop, &Chosen::new(), true)
    };
    let (first, last) = (p.words[i].slot, p.words[j].slot);
    let before = match i {
        0 => None,
        // (the span's first word is read as a start)
        1 => read(p.words[0].slot, first)?.iter().find(|w| w.slot == p.words[0].slot).and_then(|w| text(w, first)),
        _ => text(&p.words[i - 1], first),
    };
    if let Some(w) = p.words.get(j + 1) {
        return Ok((before, text(w, last)));
    }
    // (the span ends with the page's last āyah, and his verse may go on into the next)
    let spine = &x.m.e.d.spine;
    let next = x.m.e.d.at(last.spine()).and_then(|k| spine.get(k + 1)).map(|w| w.slot);
    let Some(next) = next.filter(|n| verse(*n) == verse(last)) else { return Ok((before, None)) };
    let words = read(last, next)?;
    let k = words.iter().position(|w| w.slot == last).ok_or_else(|| format!("{last} is not read"))?;
    Ok((before, words.get(k + 1).and_then(|w| text(w, last))))
}

fn facts(p: &Reader, deps: &IndexMap<usize, BTreeSet<usize>>, unread: Vec<Unread>) -> Facts {
    let st = &p.x.m.e.st;
    let asked: IndexMap<&str, &Vec<String>> = p.keys[..p.asked].iter().map(|k| (k.0.as_str(), &k.1)).collect();
    let category = |k: &str| ChoiceKey::parse(k).map_or(k, |c| st.category(c.key).name()).to_owned();
    // (an option with a category of another name)
    let named: HashMap<String, &str> =
        asked.keys().filter(|k| k.split('@').next() != Some(&category(k))).map(|k| (category(k), *k)).collect();
    let mut rules: IndexMap<String, RuleFact> = IndexMap::new();
    for w in &p.words {
        for x in w.rules.iter().filter(|x| x.cat != FARSH_FEATURE) {
            let at = format!("{}@{}", x.cat, w.slot);
            let mut k = if asked.contains_key(at.as_str()) { at } else { x.cat.to_owned() };
            if let Some(o) = named.get(x.cat)
                && x.wujuh.iter().map(|w| &w.0).eq(asked[o].iter())
            {
                k = o.to_string();
            }
            let new = || RuleFact { cat: x.cat.into(), table: x.table.into(), case: x.case.into(), slots: vec![] };
            rules.entry(k).or_insert_with(new).slots.push(w.slot);
        }
    }
    let text = |s: Slot| p.words.iter().find(|w| w.slot == s).and_then(|w| w.text.clone());
    let visible: BTreeSet<&String> = deps.values().flatten().map(|i| &p.keys[*i].0).collect();
    Facts {
        rules,
        cites: p.cites.clone(),
        texts: p.keys.iter().filter_map(|k| place(&k.0)).map(|s| (s, text(s))).collect(),
        stop: p.stop,
        stop_text: p.stop.and_then(text),
        visible: visible.into_iter().cloned().collect(),
        unread,
        reads: p.read.borrow().len(),
        largest: deps.values().map(|d| d.len()).max().unwrap_or(0),
    }
}
