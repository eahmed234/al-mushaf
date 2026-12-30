//! Which values a rāwī has for a rule's key at a site, from `data/statements/` alone.
//!
//! The most specific statement wins: a place beats a lemma, a lemma beats a tag, a tag beats the empty selector; at the
//! same selector a statement of the key itself beats one of the key's table. A statement counts for a rāwī only if it
//! names him with a value the key takes. No statement naming him: the `default` of the key's statement of every site.
use crate::data::{Res, yaml, yaml_dir};
use crate::rawi::{COUNT, Rawi, Ruwat, inherited};
use crate::seg::Tags;
use crate::slot::Slot;
use crate::vocab::{Key, Val, ValSet, Vals};
use foldhash::HashMap;
use indexmap::IndexMap;
use serde::Deserialize;
use std::cmp::Ordering;
use std::fmt;
use std::path::Path;

/// The files of the directory that hold no statements.
pub const META: [&str; 12] = [
    "keys", "lemmas", "tags", "lexicon", "cases", "kabir_letters", "saghir_letters", "zaid_letters", "waqf_rasm", "stop_ends",
    "starts", "bayn_suratayn",
];

/// A key's row in `keys.yaml`.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct KeyInfo {
    pub table: Option<String>,
    #[allow(dead_code)]
    case: Option<serde_json::Value>,
    /// The table of the key's listed places: a statement of `table:<it>` answers the key too.
    pub listed: Option<String>,
    pub values: Option<Vec<Val>>,
    /// The category of a key that is a choice of its own inside one.
    pub cat: Option<Key>,
    /// Where a list of choices has it: its group and its rank. A key with none is no choice of a reader's.
    pub order: Option<(u32, Rank)>,
    /// Another place in the list, for a site of the condition; the first that holds.
    #[serde(default)]
    pub order_at: Vec<(OrderIf, (u32, Rank))>,
    /// How a word's record names it.
    pub record: Option<Record>,
    /// The sites at which it is no choice after all.
    #[serde(default)]
    pub hidden: Vec<Hidden>,
    /// A key of the stop's hamzah: no choice for a rāwī who has stop forms.
    #[serde(default)]
    pub waqf_form: bool,
    /// The value that says the rāwī has none of the key's ways.
    pub absent: Option<Val>,
    pub only_where: Option<OnlyWhere>,
}
#[derive(Clone, Copy, PartialEq, Debug, Deserialize)]
#[serde(untagged)]
pub enum Rank {
    At(f64),
    Class(OfClass),
}
/// An imālah's finer case: listed as the class of the letter it is on.
#[derive(Clone, Copy, PartialEq, Debug, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum OfClass {
    Class,
}
#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum OrderIf {
    /// The site is on this segment.
    Seg(usize),
    /// The word is a site of the key by this tag of a listed place alone.
    ListedOnly(TagName),
    /// The stop, on a letter with a tag that begins so.
    StopTag(TagName),
}
/// The tags of a name, or of a name's beginning that ends in a colon.
#[derive(Clone, Copy, Debug)]
pub struct TagName(pub Tags);
impl<'de> Deserialize<'de> for TagName {
    fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<TagName, D::Error> {
        let s = String::deserialize(d)?;
        let t = if s.ends_with(':') { Tags::prefixed(&s) } else { Tags::named(&s).unwrap_or_default() };
        if t.is_empty() { Err(serde::de::Error::custom(format!("{s:?} is not a tag"))) } else { Ok(TagName(t)) }
    }
}
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Record {
    pub table: String,
    pub case: Option<u32>,
    /// The case of a site the rule itself tells apart.
    #[serde(default)]
    pub cases: IndexMap<String, u32>,
    /// The text shows it.
    #[serde(default = "yes")]
    pub drawn: bool,
    /// The letters it changes are marked as its own; without, the record names the rule and places it on no letter.
    #[serde(default = "yes")]
    pub marks: bool,
}
fn yes() -> bool {
    true
}
#[derive(Clone, Copy, PartialEq, Debug, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Hidden {
    /// A munfaṣil on the word stopped on: the madd before the next āyah's hamzah.
    Stop,
    /// A munfaṣil the second hamzah of two across words leaves, where a muttaṣil is offered.
    HamzataynKal,
}
#[derive(Clone, Copy, PartialEq, Debug, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum OnlyWhere {
    /// Where what the rāwī reads is not Ḥafṣ's one way.
    Differs,
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(deny_unknown_fields)]
struct Where {
    place: Option<Vec<Slot>>,
    lemma: Option<Vec<String>>,
    tag: Option<Vec<String>>,
}

/// A row of a statements file, as it is written.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    id: String,
    rule: String,
    kind: String,
    #[serde(default, rename = "where")]
    at: Where,
    #[serde(default)]
    values: IndexMap<String, Vec<Val>>,
    #[serde(rename = "as")]
    read_as: Option<Vec<Key>>,
    #[serde(default)]
    own_key: bool,
    case: Option<serde_json::Value>,
    cite: Option<Cite>,
    #[serde(default)]
    cites: Option<IndexMap<String, IndexMap<Val, Pages>>>,
    #[allow(dead_code)]
    source: Option<serde_json::Value>,
    #[allow(dead_code)]
    unread: Option<serde_json::Value>,
    #[allow(dead_code)]
    words: Option<serde_json::Value>,
}

/// Pages, each as the book and its page.
pub type Pages = Vec<String>;

/// A statement's pages: one list, or a list for each rāwī.
#[derive(Clone, Debug, Deserialize)]
#[serde(untagged)]
enum Cite {
    All(Pages),
    By(IndexMap<String, Pages>),
}

/// What the resolver and the records read of a statement.
#[derive(Clone, Debug)]
pub struct Statement {
    pub rule: String,
    pub kind: String,
    /// A place of it may be a choice of its own (`{key}@{place}`).
    templated: bool,
    own_key: bool,
    named: [Vals; COUNT],
    /// The readings beside the twenty that it does not name: they have their parents' values and pages.
    heirs: Ruwat,
    default: Option<Vals>,
    pub case: Option<serde_json::Value>,
    cite: Option<Cite>,
    cites: Option<IndexMap<String, IndexMap<Val, Pages>>>,
}

impl Statement {
    /// The pages of a rāwī's value.
    pub fn pages(&self, r: Rawi, v: Val) -> Pages {
        let r = r.parent().filter(|_| self.heirs.has(r)).unwrap_or(r);
        let label = |s: &str| vec![s.to_owned()];
        if matches!(self.kind.as_str(), "case" | "fixed") && !self.named[r.index()].contains(&v) {
            return label("as_hafs"); // (the default: the value of a rāwī with none of his own)
        }
        let own = self.cites.as_ref().and_then(|c| c.get(r.name()).filter(|x| !x.is_empty()).or_else(|| c.get("default")));
        if let Some(p) = own.and_then(|c| c.get(&v)) {
            return p.clone();
        }
        let of = match &self.cite {
            Some(Cite::All(p)) => Some(p),
            Some(Cite::By(m)) => m.get(r.name()),
            None => None,
        };
        match (of, self.kind.as_str()) {
            (Some(p), _) if !p.is_empty() => p.clone(),
            (_, "listed") => vec![format!("usul/{} listed", self.rule.strip_prefix("table:").unwrap_or(&self.rule))],
            (_, "fixed") => label("as_hafs"),
            (_, "place" | "elsewhere") => label("place_wujuh"),
            _ => vec![],
        }
    }
}

/// The key of a reader's choice: a rule's key, or one place of it.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub struct ChoiceKey {
    pub key: Key,
    pub at: Option<Slot>,
}
impl ChoiceKey {
    pub fn parse(s: &str) -> Option<ChoiceKey> {
        Some(match s.split_once('@') {
            None => ChoiceKey { key: Key::parse(s)?, at: None },
            Some((k, p)) => ChoiceKey { key: Key::parse(k)?, at: Some(Slot::parse(p)?) },
        })
    }
}
impl From<Key> for ChoiceKey {
    fn from(key: Key) -> ChoiceKey {
        ChoiceKey { key, at: None }
    }
}
impl<'de> Deserialize<'de> for ChoiceKey {
    fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<ChoiceKey, D::Error> {
        let s = String::deserialize(d)?;
        ChoiceKey::parse(&s).ok_or_else(|| serde::de::Error::custom(format!("{s:?} is not a key")))
    }
}
impl fmt::Display for ChoiceKey {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        match self.at {
            None => f.write_str(self.key.name()),
            Some(s) => write!(f, "{}@{s}", self.key.name()),
        }
    }
}

/// Something of each of a passage's keys, in their order.
pub type ByKey<V> = IndexMap<ChoiceKey, V, foldhash::fast::RandomState>;

/// What a rāwī reads for a key at a site.
#[derive(Clone, Copy, Debug)]
pub struct Answer {
    /// The first is the default.
    pub values: Vals,
    pub key: ChoiceKey,
    /// The key read: the one asked, or the table's own case at a refiled place; its category where it has one.
    pub base: Key,
    pub statement: u32,
}

/// (place 3, lemma 2, tag 1, every site 0; the key's own rule 1, its table's 0).
pub type Weight = (u8, u8);
pub const PLACE: u8 = 3;
pub const LEMMA: u8 = 2;

/// Of the candidates that have values, the first of the highest rank, and how many have that rank.
pub fn top<C, V>(
    cands: impl IntoIterator<Item = C>,
    rank: impl Fn(&C) -> Weight,
    values: impl Fn(&C) -> Option<V>,
) -> Option<(C, V, usize)> {
    let mut win: Option<(C, V, usize)> = None;
    for c in cands {
        let than = win.as_ref().map(|w| rank(&c).cmp(&rank(&w.0)));
        if than == Some(Ordering::Less) {
            continue;
        }
        let Some(v) = values(&c) else { continue };
        match &mut win {
            Some(w) if than == Some(Ordering::Equal) => w.2 += 1,
            _ => win = Some((c, v, 1)),
        }
    }
    win
}

#[derive(Clone, Copy)]
struct Cand {
    rank: Weight,
    /// The tags one of which the word must carry (rank 1).
    tags: Tags,
    st: u32,
}

pub struct Statements {
    pub list: Vec<Statement>,
    pub keys: IndexMap<Key, KeyInfo, foldhash::fast::RandomState>,
    takes: Vec<Option<ValSet>>,
    cat: Vec<Key>,
    /// By key: the statements of every site, and those of a tag.
    any: Vec<Vec<Cand>>,
    /// The statements that name a place, or a lemma that has it.
    placed: HashMap<(Key, Slot), Vec<Cand>>,
    /// A place whose table reads it as another key: the keys that stay as they are, the first being that key.
    refile: HashMap<(Key, Slot), Vec<Key>>,
}

impl Statements {
    pub fn load(root: &Path) -> Res<Statements> {
        let dir = root.join("data/statements");
        let mut rows = Vec::new();
        for (p, v) in yaml_dir::<serde_json::Value>(&dir)? {
            if p.file_stem().and_then(|s| s.to_str()).is_some_and(|s| META.contains(&s)) || v.is_null() {
                continue;
            }
            rows.extend(serde_json::from_value::<Vec<Row>>(v).map_err(|e| format!("{}: {e}", p.display()))?);
        }
        Statements::new(rows, yaml(&dir.join("keys.yaml"))?, yaml(&dir.join("lemmas.yaml"))?)
    }

    /// The keys that are a choice of their own inside a category: a word's rule names the category.
    pub fn own_choices(&self) -> impl Iterator<Item = Key> {
        self.keys.iter().filter(|(_, i)| i.cat.is_some()).map(|(k, _)| *k)
    }

    fn new(rows: Vec<Row>, keys: IndexMap<Key, KeyInfo, foldhash::fast::RandomState>, lemmas: IndexMap<String, Vec<Slot>>) -> Res<Statements> {
        let n = Key::ALL.len();
        let mut s = Statements {
            list: Vec::new(),
            takes: Key::ALL.iter().map(|k| Some(keys.get(k)?.values.as_ref()?.iter().copied().collect())).collect(),
            cat: Key::ALL.iter().map(|k| keys.get(k).and_then(|i| i.cat).unwrap_or(*k)).collect(),
            any: vec![Vec::new(); n],
            placed: HashMap::default(),
            refile: HashMap::default(),
            keys,
        };
        for r in rows {
            // the keys the statement answers, and whether it is the key's own
            let of: Vec<(Key, u8)> = match r.rule.strip_prefix("table:") {
                None => vec![(Key::parse(&r.rule).ok_or_else(|| format!("{}: {} is no key", r.id, r.rule))?, 1)],
                Some(t) => s.keys.iter().filter(|(_, i)| i.listed.as_deref() == Some(t)).map(|(k, _)| (*k, 0)).collect(),
            };
            if r.kind == "refile" {
                let as_ = r.read_as.ok_or_else(|| format!("{}: a refile without `as`", r.id))?;
                for p in r.at.place.iter().flatten() {
                    for (k, _) in &of {
                        s.refile.insert((*k, *p), as_.clone());
                    }
                }
                continue;
            }
            let st = s.list.len() as u32;
            let mut named = [Vals::NONE; COUNT];
            let mut default = None;
            for (who, vs) in &r.values {
                let vs: Vals = vs.iter().copied().collect();
                match Rawi::parse(who) {
                    Some(w) => named[w.index()] = vs,
                    None if who == "default" => default = Some(vs),
                    None => return Err(format!("{} {}: {who} is not a rāwī", r.rule, r.kind)),
                }
            }
            let written: Ruwat = Rawi::all().filter(|r| !named[r.index()].is_empty()).collect();
            let mut heirs = Ruwat::default();
            for (c, p) in inherited(written) {
                named[c.index()] = named[p.index()];
                heirs.insert(c);
            }
            for (k, own) in of {
                let mut place = |p: Slot, sel: u8| {
                    let c = Cand { rank: (sel, own), tags: Tags::default(), st };
                    s.placed.entry((k, p)).or_default().push(c)
                };
                if let Some(ps) = &r.at.place {
                    ps.iter().for_each(|p| place(*p, PLACE));
                } else if let Some(ls) = &r.at.lemma {
                    ls.iter().filter_map(|l| lemmas.get(l)).flatten().for_each(|p| place(*p, LEMMA));
                } else {
                    let mut tags = Tags::default();
                    for t in r.at.tag.iter().flatten() {
                        tags |= Tags::named(t).ok_or_else(|| format!("{} {}: {t} is not a tag", r.rule, r.kind))?;
                    }
                    let sel = r.at.tag.is_some() as u8;
                    s.any[k as usize].push(Cand { rank: (sel, own), tags, st });
                }
            }
            s.list.push(Statement {
                templated: r.id.contains("{place}"),
                own_key: r.own_key,
                named,
                heirs,
                default,
                rule: r.rule,
                kind: r.kind,
                case: r.case,
                cite: r.cite,
                cites: r.cites,
            });
        }
        Ok(s)
    }

    pub fn info(&self, k: Key) -> Option<&KeyInfo> {
        self.keys.get(&k)
    }
    /// The category of a key's choice: the key, or the `cat` of `keys.yaml`.
    pub fn category(&self, k: Key) -> Key {
        self.cat[k as usize]
    }

    fn values(&self, c: &Cand, r: Rawi, key: Key) -> Vals {
        let vs = &self.list[c.st as usize].named[r.index()];
        match self.takes[key as usize] {
            None => *vs,
            Some(t) => vs.iter().copied().filter(|v| t.has(*v)).collect(),
        }
    }

    /// The statement that names the rāwī at the highest rank whose selector is below `sel`.
    fn best(&self, r: Rawi, key: Key, cands: &[Cand], sel: u8) -> Res<Option<(Cand, Vals)>> {
        let below = cands.iter().filter(|c| c.rank.0 < sel);
        match top(below, |c| c.rank, |c| Some(self.values(c, r, key)).filter(|v| !v.is_empty())) {
            Some((c, _, 2..)) => Err(format!("{r:?} {key:?}: statements of one rank {:?} name the rāwī", c.rank)),
            win => Ok(win.map(|(c, v, _)| (*c, v))),
        }
    }

    fn default(&self, r: Rawi, key: Key, cands: &[Cand], sel: u8) -> Res<(Vals, u32)> {
        cands
            .iter()
            .filter(|c| c.rank.0 == 0 && c.rank.0 < sel)
            .filter_map(|c| Some((c.rank, self.list[c.st as usize].default?, c.st)))
            .reduce(|a, b| if b.0 > a.0 { b } else { a })
            .map(|(_, v, st)| (v, st))
            .ok_or_else(|| format!("{r:?} {key:?}: no statement names the rāwī and none has a default"))
    }

    /// `tags`: those of the word, for a statement of a tag.
    pub fn resolve(&self, r: Rawi, key: Key, slot: Slot, tags: Tags) -> Res<Answer> {
        let key = match self.refile.get(&(key, slot)) {
            Some(as_) if !as_.contains(&key) => as_[0],
            _ => key,
        };
        let base = self.category(key);
        let any = &self.any[key as usize];
        let at = self.placed.get(&(key, slot));
        // most sites have statements of every site alone
        if at.is_none() && any.iter().all(|c| c.rank.0 == 0) {
            let (values, statement) = self.of_all(r, key, any, 4)?;
            return Ok(Answer { values, key: key.into(), base, statement });
        }
        let cands: Vec<Cand> =
            at.into_iter().flatten().chain(any.iter().filter(|c| c.rank.0 == 0 || tags.has(c.tags))).copied().collect();
        let Some((c, values)) = self.best(r, key, &cands, 4)? else {
            let (values, statement) = self.default(r, key, &cands, 4)?;
            return Ok(Answer { values, key: key.into(), base, statement });
        };
        let st = &self.list[c.st as usize];
        let mut at = None;
        if st.templated && c.rank.0 > 0 {
            let own = st.own_key && values.len() > 1;
            if own || !values.same_set(&self.of_all(r, key, &cands, c.rank.0)?.0) {
                at = Some(slot);
            }
        }
        Ok(Answer { values, key: ChoiceKey { key, at }, base, statement: c.st })
    }

    /// Every value a rāwī of the twenty has for a key at a place, each once.
    pub fn of_twenty(&self, key: Key, slot: Slot, tags: Tags) -> Res<Vec<Val>> {
        let mut out = vec![];
        for r in Rawi::twenty() {
            for v in self.resolve(r, key, slot, tags)?.values.iter() {
                if !out.contains(v) {
                    out.push(*v);
                }
            }
        }
        Ok(out)
    }

    fn of_all(&self, r: Rawi, key: Key, cands: &[Cand], sel: u8) -> Res<(Vals, u32)> {
        match self.best(r, key, cands, sel)? {
            Some((c, v)) => Ok((v, c.st)),
            None => self.default(r, key, cands, sel),
        }
    }

    /// The first value of a key that is one thing for a rāwī's whole reading.
    pub fn first(&self, r: Rawi, key: Key) -> Res<Val> {
        Ok(self.resolve(r, key, NOWHERE, Tags::default())?.values[0])
    }

    /// Every key and place a statement of a place or a lemma names.
    pub fn sites(&self) -> impl Iterator<Item = (Key, Slot)> {
        self.placed.keys().chain(self.refile.keys()).copied()
    }
}

/// A slot no statement names.
pub const NOWHERE: Slot = Slot::new(0, 0, 0);

/// What the reader chose, as the rules ask it.
#[derive(Clone, Debug)]
pub struct Choice {
    any: [Option<Val>; Key::ALL.len()],
    at: HashMap<(Key, Slot), Val>,
    /// The values of the word a reading starts on.
    pub start: HashMap<(Key, Slot), Val>,
}
impl Default for Choice {
    fn default() -> Choice {
        Choice { any: [None; Key::ALL.len()], at: HashMap::default(), start: HashMap::default() }
    }
}

impl Choice {
    /// A key or a value no rule knows chooses nothing.
    pub fn new<'a>(i: impl IntoIterator<Item = (&'a str, &'a str)>) -> Choice {
        let mut c = Choice::default();
        for (k, v) in i {
            let start = k.strip_prefix("start:");
            let (Some(k), Some(v)) = (ChoiceKey::parse(start.unwrap_or(k)), Val::parse(v)) else { continue };
            match (start, k.at) {
                (Some(_), Some(s)) => drop(c.start.insert((k.key, s), v)),
                (Some(_), None) => {}
                (None, _) => c.set(k, v),
            }
        }
        c
    }
    pub fn set(&mut self, k: ChoiceKey, v: Val) {
        match k.at {
            None => self.any[k.key as usize] = Some(v),
            Some(s) => drop(self.at.insert((k.key, s), v)),
        }
    }
    pub fn get(&self, k: ChoiceKey) -> Option<Val> {
        match k.at {
            None => self.any[k.key as usize],
            Some(_) if self.at.is_empty() => None,
            Some(s) => self.at.get(&(k.key, s)).copied(),
        }
    }

    /// The value read at a site: the choice of the place, then of the key, where it is one of the answer's values; else
    /// the first. At a word the reading starts on, the start's own value comes before them, whether or not the rāwī reads
    /// it joined.
    pub fn value(&self, a: &Answer, slot: Slot) -> Val {
        if !self.start.is_empty()
            && let Some(v) = self.start.get(&(a.base, slot))
        {
            return *v;
        }
        if a.values.len() < 2 {
            return a.values[0];
        }
        let own = |k| self.get(k).filter(|v| a.values.contains(v));
        let v = if a.key.key == a.base {
            own(ChoiceKey { key: a.base, at: Some(slot) }).or_else(|| own(a.base.into()))
        } else {
            own(a.key)
        };
        v.unwrap_or(a.values[0])
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn st(rows: &str) -> Statements {
        let keys = r#"{"badal": {"table": "badal", "case": null, "listed": "badal", "values": ["qasr", "tawassut", "ishba"]},
                       "munfasil": {"table": "munfasil", "case": null, "listed": null, "values": ["qasr", "tawassut"]}}"#;
        let lemmas = r#"{"w": ["2:1:2", "2:1:3"]}"#;
        let j = |s: &str| serde_json::from_str::<serde_json::Value>(s).unwrap();
        Statements::new(
            serde_json::from_value(j(rows)).unwrap(),
            serde_json::from_value(j(keys)).unwrap(),
            serde_json::from_value(j(lemmas)).unwrap(),
        )
        .unwrap()
    }
    const ANY: &str = r#"{"id": "badal", "rule": "badal", "kind": "case", "values": {"warsh": ["qasr", "ishba"], "default": ["qasr"]}}"#;

    fn ask(s: &Statements, slot: &str) -> Res<(Vec<Val>, String)> {
        let a = s.resolve(Rawi::parse("warsh").unwrap(), Key::Badal, Slot::parse(slot).unwrap(), Tags::default())?;
        Ok((a.values.to_vec(), a.key.to_string()))
    }

    #[test]
    fn the_most_specific_wins() {
        let s = st(&format!(
            r#"[{ANY},
            {{"id": "{{key}}@{{place}}", "rule": "table:badal", "kind": "listed", "where": {{"lemma": ["w"]}}, "values": {{"warsh": ["qasr"]}}}},
            {{"id": "{{key}}@{{place}}", "rule": "table:badal", "kind": "listed", "where": {{"place": ["2:1:3"]}}, "values": {{"warsh": ["ishba", "qasr"]}}}}]"#
        ));
        assert_eq!(ask(&s, "2:1:1").unwrap(), (vec![Val::Qasr, Val::Ishba], "badal".into()));
        assert_eq!(ask(&s, "2:1:2").unwrap(), (vec![Val::Qasr], "badal@2:1:2".into()));
        // (the place's values are the lemma's no longer: its own choice)
        assert_eq!(ask(&s, "2:1:3").unwrap(), (vec![Val::Ishba, Val::Qasr], "badal@2:1:3".into()));
    }

    #[test]
    fn two_statements_of_one_rank_and_no_statement_are_refused() {
        let two = r#"{"id": "b", "rule": "badal", "kind": "case", "values": {"warsh": ["ishba"]}}"#;
        assert!(ask(&st(&format!("[{ANY}, {two}]")), "2:1:1").unwrap_err().contains("one rank"));
        assert!(ask(&st("[]"), "2:1:1").unwrap_err().contains("none has a default"));
    }

    #[test]
    fn a_choice_reaches_its_place_before_its_key_and_only_with_a_value_he_has() {
        let s = st(&format!("[{ANY}]"));
        let slot = Slot::parse("2:1:1").unwrap();
        let a = s.resolve(Rawi::parse("warsh").unwrap(), Key::Badal, slot, Tags::default()).unwrap();
        let v = |c: &[(&str, &str)]| Choice::new(c.iter().copied()).value(&a, slot);
        assert_eq!(v(&[]), Val::Qasr);
        assert_eq!(v(&[("badal", "ishba")]), Val::Ishba);
        assert_eq!(v(&[("badal", "tawassut")]), Val::Qasr);
        assert_eq!(v(&[("badal", "ishba"), ("badal@2:1:1", "qasr")]), Val::Qasr);
        assert_eq!(v(&[("start:badal@2:1:1", "tawassut"), ("badal", "ishba")]), Val::Tawassut);
    }
}
