//! The catalogue of a rāwī's options over the pages of his packs: each option with its names, its values and their pages,
//! where it is met and where it is seen; and the rows that bind options together (docs/packs.md has the format).
use crate::api::Place;
use crate::data::Res;
use crate::labels::{self, Label, Labels};
use crate::pack::{Constraint, Facts, Kind, Pack, SCHEMA, place};
use crate::page::Render;
use crate::rawi::Rawi;
use crate::slot::Slot;
use crate::statements::ChoiceKey;
use crate::ways::{Way, Ways};
use indexmap::{IndexMap, IndexSet};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Sort {
    Usul,
    Farsh,
    Waqf,
}
/// Where an option holds: at a stop, at one word, over the whole reading.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Scope {
    Stop,
    Place,
    Rawi,
}

/// A field that is there with no value, or not there.
type Maybe<T> = Option<Option<T>>;

#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Entry {
    pub key: String,
    pub kind: Sort,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub category: Option<String>,
    /// The table the option's rules are of, and the case of it most of them name. No table: no rule of the option in the
    /// default reading of its pages.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub table: Maybe<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub case: Maybe<String>,
    /// What the table governs.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub what: Maybe<String>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub tables_seen: Vec<TableSeen>,
    /// The category this option stands for in a row written for it.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub as_base: Option<String>,
    /// The words where what the rāwī has is not what he has elsewhere.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub place_fixed: Vec<Fixed>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub labels: Option<IndexMap<String, Label>>,
    /// The table a name was taken from, where that is not the option's.
    #[serde(skip_serializing_if = "IndexMap::is_empty")]
    pub labels_from: IndexMap<String, String>,
    pub scope: Scope,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub slot: Option<Slot>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub word: Maybe<String>,
    /// The word's verse in the rāwī's own numbering.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub verse: Option<u32>,
    pub wujuh: Vec<Wajh>,
    /// The lists of values the pages have, where they are not all one.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub wujuh_vary: Vec<Vary>,
    /// The order a link counts the values in, where that is not `wujuh`'s: the file's own, so that a link made before a
    /// rāwī's default was put first keeps its reading.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub link: Option<Vec<String>>,
    pub switchable: bool,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub tied_to: Vec<String>,
    pub pages: Vec<u32>,
    pub visible_on: Vec<u32>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub stops: Vec<StopAt>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct TableSeen {
    pub table: String,
    pub case: String,
    pub pages: Vec<u32>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Fixed {
    pub slot: String,
    pub wujuh: Vec<String>,
    pub cite: Option<String>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Wajh {
    pub wajh: String,
    pub cites: Vec<String>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Vary {
    pub wujuh: Vec<String>,
    pub pages: Vec<u32>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct StopAt {
    pub page: u32,
    pub slot: Option<Slot>,
    pub text: Option<String>,
    pub labels: Vec<String>,
}

#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Catalogue {
    pub schema: u32,
    pub rawi: Rawi,
    pub layout: &'static str,
    /// The first page and the last.
    pub pages: (u32, u32),
    pub keys: Vec<Entry>,
    pub tied: BTreeMap<String, BTreeSet<String>>,
    pub constraints: Rows,
    pub relations: Reading,
    pub sources: Sources,
}

/// The rows a page is judged by, and how each binds on the pages.
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Rows {
    pub rule: &'static str,
    pub whole: &'static str,
    pub enforced: Vec<Enforced>,
    pub as_base: IndexMap<String, String>,
    pub not_evaluated: Vec<Unjudged>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Enforced {
    pub id: String,
    pub cats: Vec<String>,
    pub allowed: Vec<Vec<String>>,
    pub cite: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub cond: Option<Cond>,
    pub binds: Vec<Bind>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Cond {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub not_keys: Option<Vec<String>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub cond_places: Option<Vec<String>>,
}
/// One way a row binds: as a small pack, the options that supply its categories, with the pages.
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Bind {
    pub keys: Vec<(String, Vec<String>)>,
    pub tied: IndexMap<String, String>,
    pub as_base: IndexMap<String, String>,
    /// A row on the stop form is written on the page's own values, so it goes with the page.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub at_stop: Option<AtStop>,
    pub pages: Vec<u32>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct AtStop {
    pub cats: Vec<String>,
    pub allowed: Vec<Vec<String>>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Unjudged {
    pub id: String,
    pub why: &'static str,
}

/// The rows the whole reading is judged by.
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Reading {
    pub scope: &'static str,
    pub rule: &'static str,
    pub rows: Vec<ReadingRow>,
    /// The ways of a reading that has them: a choice made whole must be all of it among what one way gives.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub ways: Option<WaysOf>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct WaysOf {
    pub id: String,
    pub over: Vec<Over>,
    pub ways: Vec<WayOf>,
    /// (place in `over`, place in `ways`) where the way is silent on the option: its `gives` has the default there.
    pub silent: Vec<(usize, usize)>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct WayOf {
    pub id: String,
    pub name: String,
    pub via: String,
    pub cite: Vec<String>,
    /// The values, in the order of `over`.
    pub gives: Vec<Vec<String>>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct ReadingRow {
    pub id: String,
    pub over: Vec<Over>,
    pub allowed: Vec<Vec<String>>,
    pub cite: Vec<String>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Over {
    pub key: String,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub also: Vec<String>,
}

#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Sources {
    pub what: &'static str,
    pub labels: &'static str,
    pub waqf: &'static str,
    pub cites: &'static str,
    pub place_fixed: &'static str,
}
const SOURCES: Sources = Sources {
    what: "data/labels.yaml `what` of the key's table",
    labels: "data/labels.yaml {table}.wujuh (ar, en); else the same wajh id in another table of data/labels.yaml \
             (`labels_from`), else engine/src/labels.rs",
    waqf: "table hamz_waqf of data/labels.yaml; cites per form: `waqf_pages` of engine/src/labels.rs",
    cites: "data/statements `cite` (uṣūl), data/farsh_text `from` (farsh)",
    place_fixed: "data/statements/place_wujuh.yaml (Mushaf.places)",
};
const RULE: &str = "a constraint binds on a page when every key or category in `cats` is present there (a key also counts \
    as its `as_base` category where the page lacks that category; the first such key in the page's key order wins); the \
    reading's wujūh for `cats`, in order, must be one of `allowed`";
const WHOLE: &str = "a choice for the whole muṣḥaf (one choice per rāwī, as the site keeps it) is refused when a \
    constraint is broken on some page: `binds` lists, per constraint, every distinct way it binds on a built page (the \
    page's keys that supply its `cats`, with their wujūh there, default first, and their `tied` and `as_base`), with the \
    pages; a client resolves each as a page (`indices` and `violated` of engine/src/pack.rs, a wajh the page's key lacks read at its \
    default), after the choice is made whole: every key of `tied` not set by the user takes its parent's wajh";
const READING: &str = "the whole reading (scope reading, docs/usul-model.md §10.1): the choice made whole (a key not set \
    takes the wajh of the key the catalogue ties it to where that one is set, else its first wajh) must satisfy every \
    row: each position reads its `key` and each of its `also` keys the catalogue has; a tuple of those wujūh, in `over` \
    order, must be one of `allowed`. Rows over the stop form are not here: they bind on their pages \
    (`constraints.enforced[].binds` with `at_stop`)";
const NOT_ENFORCED: &str = "enforced: false";
const KEPT_AT_STOP: &str = "an equality over the stop form's derivations: the stop forms offered keep it \
    (engine/src/choices.rs)";

fn what_joins(key: &str) -> Option<&'static str> {
    match key {
        "bayn_suratayn" => Some("between two sūrahs"),
        "bayn_anfal_tawbah" => Some("between al-Anfāl and al-Tawbah"),
        _ => None,
    }
}

/// An option as the pages have it.
#[derive(Default)]
struct Seen {
    wujuh: IndexMap<Vec<String>, Vec<u32>>,
    tables: IndexMap<(String, String, String), Vec<u32>>,
    cites: IndexMap<String, IndexSet<String>>,
    word: Option<(Slot, Option<String>)>,
    stops: Vec<StopAt>,
    pages: Vec<u32>,
    visible_on: Vec<u32>,
    tied: BTreeSet<String>,
}

/// The entries with the most pages first, those with as many in the order met.
fn most<T: Clone>(m: &IndexMap<T, Vec<u32>>) -> Vec<(T, Vec<u32>)> {
    let mut out: Vec<_> = m.iter().map(|(k, v)| (k.clone(), v.clone())).collect();
    out.sort_by_key(|x| std::cmp::Reverse(x.1.len()));
    out
}

/// `packs`: the rāwī's, by page. `places`: `api::places`.
pub fn catalogue(x: &Render, r: Rawi, packs: &[(Pack, Facts)], names: &Labels, places: &[Place]) -> Res<Catalogue> {
    let e = x.m.e;
    let bases = e.relations.as_bases();
    let mut keys: IndexMap<&str, (Kind, Seen)> = IndexMap::new();
    for (p, f) in packs {
        for k in &p.keys {
            let (_, s) = keys.entry(&k.0).or_insert_with(|| (k.2, Seen::default()));
            s.pages.push(p.page);
            s.wujuh.entry(k.1.clone()).or_default().push(p.page);
            if f.visible.contains(&k.0) {
                s.visible_on.push(p.page);
            }
            s.tied.extend(p.tied.get(&k.0).cloned());
            if let Some(u) = f.rules.get(&k.0) {
                s.tables.entry((u.table.clone(), u.case.clone(), u.cat.clone())).or_default().push(p.page);
            }
            let cites = f.cites.get(&k.0);
            for w in &k.1 {
                s.cites.entry(w.clone()).or_default().extend(cites.and_then(|c| c.get(w)).into_iter().flatten().cloned());
            }
            if let (None, Some(at)) = (&s.word, place(&k.0)) {
                s.word = Some((at, f.texts.get(&at).cloned().flatten()));
            }
            if k.2 == Kind::Waqf {
                s.stops.push(StopAt { page: p.page, slot: f.stop, text: f.stop_text.clone(), labels: k.1.clone() });
            }
        }
    }

    let mut out: Vec<Entry> = vec![];
    for (name, (kind, mut s)) in keys {
        let seen = most(&s.wujuh);
        let every: IndexSet<&String> = seen.iter().flat_map(|w| &w.0).collect();
        let wujuh = &seen[0].0;
        let sort = match kind {
            Kind::Usul => Sort::Usul,
            Kind::Farsh => Sort::Farsh,
            Kind::Waqf => Sort::Waqf,
        };
        let mut o = Entry {
            key: name.to_owned(),
            kind: sort,
            category: None,
            table: None,
            case: None,
            what: None,
            tables_seen: vec![],
            as_base: None,
            place_fixed: vec![],
            labels: None,
            labels_from: IndexMap::new(),
            scope: match sort {
                Sort::Waqf => Scope::Stop,
                _ if s.word.is_some() => Scope::Place,
                _ => Scope::Rawi,
            },
            slot: s.word.as_ref().map(|w| w.0),
            word: s.word.as_ref().map(|w| w.1.clone()),
            verse: s.word.as_ref().and_then(|w| x.l.verse(e, r, w.0)),
            wujuh: vec![],
            wujuh_vary: vec![],
            link: None,
            switchable: wujuh.len() > 1 && s.tied.is_empty(),
            tied_to: s.tied.iter().cloned().collect(),
            pages: std::mem::take(&mut s.pages),
            visible_on: std::mem::take(&mut s.visible_on),
            stops: std::mem::take(&mut s.stops),
        };
        let what = |t: &str| names.table(t).map(|t| t.what.clone());
        match sort {
            Sort::Usul => {
                let key = ChoiceKey::parse(name);
                let category = key.map_or(name, |k| e.st.category(k.key).name());
                let tables = most(&s.tables);
                if let Some(((t, case, _), _)) = tables.first() {
                    // (a category read at listed words alone: its rules name no table)
                    let t = Some(t.as_str()).filter(|t| !t.is_empty()).or_else(|| labels::listed_only(category));
                    o.table = Some(t.map(str::to_owned));
                    o.case = Some(Some(case.clone()).filter(|c| !c.is_empty()));
                    o.what = Some(t.and_then(what));
                    if tables.len() > 1 {
                        let seen = |((t, c, _), p): &((String, String, String), Vec<u32>)| TableSeen {
                            table: t.clone(),
                            case: c.clone(),
                            pages: p[..p.len().min(5)].to_vec(),
                        };
                        o.tables_seen = tables.iter().map(seen).collect();
                    }
                } else if let Some(w) = what_joins(category) {
                    (o.table, o.case, o.what) = (Some(Some(labels::JOIN.into())), Some(None), Some(Some(w.into())));
                } else {
                    o.table = Some(None);
                }
                o.as_base = key.and_then(|k| bases.get(&k)).map(|k| k.to_string());
                let of = places.iter().filter(|p| p.rawi == r.name() && p.category == category);
                let fixed = |p: &Place| Fixed { slot: p.word.clone(), wujuh: p.wujuh.clone(), cite: p.cite.clone() };
                o.place_fixed = of.map(fixed).collect();
                o.category = Some(category.to_owned());
            }
            Sort::Waqf => {
                (o.table, o.what) = (Some(Some(labels::WAQF.into())), Some(what(labels::WAQF)));
                for w in &every {
                    s.cites.insert(w.to_string(), labels::waqf_pages(w).into_iter().map(str::to_owned).collect());
                }
            }
            Sort::Farsh => {
                let file: Vec<String> = e.file_groups(r, o.slot.ok_or("a farsh option of no word")?).map(|g| g.key()).collect();
                let same = file.len() == wujuh.len() && file.iter().all(|k| wujuh.contains(k));
                o.link = Some(file).filter(|f| same && f != wujuh);
            }
        }
        if sort != Sort::Farsh {
            let table = o.table.as_ref().and_then(|t| t.as_deref());
            let mut of = IndexMap::new();
            for w in &every {
                if let Some((l, from)) = names.of(w, table) {
                    of.insert(w.to_string(), l);
                    if Some(from.as_str()) != table {
                        o.labels_from.insert(w.to_string(), from);
                    }
                }
            }
            o.labels = Some(of);
        }
        let cites = |w: &String| s.cites.get(w).map(|c| c.iter().cloned().collect()).unwrap_or_default();
        o.wujuh = wujuh.iter().map(|w| Wajh { wajh: w.clone(), cites: cites(w) }).collect();
        if seen.len() > 1 {
            o.wujuh_vary = seen.iter().map(|(w, p)| Vary { wujuh: w.clone(), pages: p.clone() }).collect();
        }
        out.push(o);
    }
    out.sort_by(|a, b| (a.kind, &a.key).cmp(&(b.kind, &b.key)));

    let pages = packs.iter().map(|p| p.0.page);
    let tied = out.iter().filter(|o| !o.tied_to.is_empty());
    Ok(Catalogue {
        schema: SCHEMA,
        rawi: r,
        layout: x.l.name,
        pages: (pages.clone().min().ok_or("a rāwī with no page")?, pages.max().unwrap()),
        tied: tied.map(|o| (o.key.clone(), o.tied_to.iter().cloned().collect())).collect(),
        constraints: rows(x, r, packs)?,
        relations: reading(x, r, &out)?,
        keys: out,
        sources: SOURCES,
    })
}

/// Every distinct way a constraint binds on the pages.
fn binds(packs: &[(Pack, Facts)]) -> Res<IndexMap<&str, Vec<Bind>>> {
    let mut out: IndexMap<&str, Vec<Bind>> = IndexMap::new();
    for (p, _) in packs {
        let judged: Vec<_> = p.keys.iter().filter(|k| k.2 != Kind::Farsh).collect();
        for c in &p.constraints {
            let mut need: BTreeSet<&String> = BTreeSet::new();
            for cat in &c.cats {
                let own = judged.iter().find(|k| k.0 == *cat);
                let k = own.or_else(|| judged.iter().find(|k| p.as_base.get(&k.0) == Some(cat)));
                let none = || format!("{} p{}: {} binds but no option supplies {cat}", p.rawi.name(), p.page, c.id);
                let k = &k.ok_or_else(none)?.0;
                need.insert(k);
                need.extend(p.tied.get(k));
            }
            let mut tied: Vec<_> = p.tied.iter().filter(|(k, _)| need.contains(k)).map(|(k, v)| (k.clone(), v.clone())).collect();
            tied.sort();
            let base = |k: &&String| Some((k.to_string(), p.as_base.get(*k)?.clone()));
            let keys = need.iter().map(|k| (k.to_string(), judged.iter().find(|x| x.0 == **k).map(|x| x.1.clone()).unwrap_or_default()));
            let b = Bind {
                keys: keys.collect(),
                tied: tied.into_iter().collect(),
                as_base: need.iter().filter_map(base).collect(),
                at_stop: at_stop(c),
                pages: vec![],
            };
            let all = out.entry(&c.id).or_default();
            let same = |x: &Bind| x.keys == b.keys && x.tied == b.tied && x.as_base == b.as_base && x.at_stop == b.at_stop;
            match all.iter_mut().find(|x| same(x)) {
                Some(x) => x.pages.push(p.page),
                None => all.push(Bind { pages: vec![p.page], ..b }),
            }
        }
    }
    Ok(out)
}
fn at_stop(c: &Constraint) -> Option<AtStop> {
    c.cats.iter().any(|c| c == "waqf").then(|| AtStop { cats: c.cats.clone(), allowed: c.allowed.clone() })
}

fn rows(x: &Render, r: Rawi, packs: &[(Pack, Facts)]) -> Res<Rows> {
    let rel = &x.m.e.relations;
    let mut binds = binds(packs)?;
    let enforced = rel.rows(r).map(|row| Enforced {
        id: row.id.clone(),
        cats: row.over.iter().map(|p| p.label()).collect(),
        allowed: row.allowed.clone(),
        cite: Some(row.cite.join("; ")).filter(|c| !c.is_empty()),
        cond: row.not_keys.is_some().then(|| Cond { not_keys: row.not_keys.clone(), cond_places: row.cond_places.clone() }),
        binds: binds.swap_remove(row.id.as_str()).unwrap_or_default(),
    });
    let enforced = enforced.collect();
    let not = rel.named(r).filter(|row| !row.enforced).map(|row| Unjudged { id: row.id.clone(), why: NOT_ENFORCED });
    let kept = rel.stop_equalities(r).map(|id| Unjudged { id: id.to_owned(), why: KEPT_AT_STOP });
    Ok(Rows {
        rule: RULE,
        whole: WHOLE,
        enforced,
        as_base: rel.as_bases().into_iter().map(|(a, b)| (a.to_string(), b.to_string())).collect(),
        not_evaluated: not.chain(kept).collect(),
    })
}

/// The rows over options alone. An option a row names has one list of values on every page: its default is the reading's.
fn reading(x: &Render, r: Rawi, keys: &[Entry]) -> Res<Reading> {
    let mut rows = vec![];
    for row in x.m.e.relations.rows(r).filter(|row| !row.on_stop()) {
        let mut over = vec![];
        for p in &row.over {
            let key = p.label();
            let also: Vec<String> = p.also.iter().map(|k| k.to_string()).collect();
            let varies = |k: &&String| keys.iter().any(|e| e.key == **k && !e.wujuh_vary.is_empty());
            if let Some(k) = [&key].into_iter().chain(&also).find(varies) {
                return Err(format!("{}: {} names {k}, whose values differ by page: no one default", r.name(), row.id));
            }
            over.push(Over { key, also });
        }
        rows.push(ReadingRow { id: row.id.clone(), over, allowed: row.allowed.clone(), cite: row.cite.clone() });
    }
    let ways = x.m.e.ways_for(r).map(|w| ways(w, keys)).transpose()?;
    Ok(Reading { scope: "reading", rule: READING, rows, ways })
}

/// The ways, where every option of theirs is one of the catalogue's, with the same default on every page.
fn ways(w: &Ways, keys: &[Entry]) -> Res<WaysOf> {
    for (o, k) in w.over.iter().flat_map(|o| o.keys().map(move |k| (o, k))) {
        let e = keys.iter().find(|e| e.key == k).ok_or_else(|| format!("{} names {k}, which no page has", w.id()))?;
        let has: BTreeSet<_> = e.wujuh.iter().map(|x| &x.wajh).collect();
        if !e.wujuh_vary.is_empty() || e.wujuh[0].wajh != o.default() || has != o.values.iter().collect() {
            return Err(format!("{} names {k} with {:?}; the pages have {:?} and vary {:?}", w.id(), o.values, e.wujuh, e.wujuh_vary));
        }
    }
    let way = |x: &Way| WayOf {
        id: x.id.clone(),
        name: x.name.clone(),
        via: x.via.clone(),
        cite: x.cite.clone(),
        gives: x.gives.iter().map(|g| g.0.clone()).collect(),
    };
    Ok(WaysOf {
        id: w.id(),
        over: w.over.iter().map(|o| Over { key: o.key.clone(), also: o.also.clone() }).collect(),
        ways: w.ways.iter().map(way).collect(),
        silent: w.silent().collect(),
    })
}
