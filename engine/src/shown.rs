//! What a build shows a reader a verse for: every ruling of the options and of the stops, and every rule on every word, by who
//! reads it. render/shawahid_data.py holds data/shawahid to it, and has the names' meanings.
//!
//! A ruling's name is its key's category; `form:X`, `start:X`, `ends:X`, `ways:X`, `resume:` and `stopopt:X` are the stop
//! panel's, `rel:X` a row of the relation, one name for the rows that differ only in their place (the names web/src/demo.ts
//! asks with). The farsh is not here.
use crate::data::{Res, yaml_files, yaml_loose};
use crate::layout::LAYOUTS;
use crate::rawi::Rawi;
use crate::slot::Slot;
use foldhash::{HashMap, HashSet};
use indexmap::{IndexMap, IndexSet};
use rayon::prelude::*;
use serde::de::{DeserializeOwned, IgnoredAny, MapAccess, Visitor};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::borrow::Cow;
use std::collections::{BTreeMap, BTreeSet};
use std::marker::PhantomData;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

/// A rule, its value ("" where it has none) and the word it is on.
type Seen = (String, String, Option<Slot>);
/// The same of a bundle's words, each once.
type OnWords<'a> = HashSet<(Cow<'a, str>, &'a str, Slot)>;

/// A rule and its value, the words it is on (one that is none, for a ruling of no word) and the readers who read it on each.
type Row = (String, String, Vec<Option<Slot>>, Vec<Rawi>);

/// What a build shows.
#[derive(Serialize)]
pub struct Shown {
    /// The rulings with a cite, with a word where the key is of one word. No reader: the build has the rule and no page for it.
    rulings: Vec<Row>,
    /// Every rule a reader can meet on a word's card, in any choice and at a stop.
    words: Vec<Row>,
}

/// The values of an object, in order.
struct Values<T>(Vec<T>);
impl<'de, T: Deserialize<'de>> Deserialize<'de> for Values<T> {
    fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        struct All<T>(PhantomData<T>);
        impl<'de, T: Deserialize<'de>> Visitor<'de> for All<T> {
            type Value = Values<T>;
            fn expecting(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
                f.write_str("an object")
            }
            fn visit_map<A: MapAccess<'de>>(self, mut m: A) -> Result<Values<T>, A::Error> {
                let mut out = vec![];
                while let Some((_, x)) = m.next_entry::<IgnoredAny, T>()? {
                    out.push(x);
                }
                Ok(Values(out))
            }
        }
        d.deserialize_map(All(PhantomData))
    }
}

// What is read of the files (docs/packs.md).
#[derive(Deserialize)]
struct Options {
    keys: Vec<Key>,
    relations: Option<Relations>,
}
#[derive(Deserialize)]
struct Key {
    kind: String,
    key: String,
    wujuh: Vec<Wajh>,
}
#[derive(Deserialize)]
struct Wajh {
    wajh: String,
    cites: Vec<String>,
}
#[derive(Deserialize)]
struct Relations {
    rows: Vec<Relation>,
}
#[derive(Deserialize)]
struct Relation {
    id: String,
    cite: Vec<String>,
}
#[derive(Deserialize)]
struct Pack<'a> {
    #[serde(borrow)]
    pages: Values<Page<'a>>,
}
#[derive(Deserialize)]
struct Page<'a> {
    #[serde(borrow)]
    view: View<'a>,
    #[serde(borrow)]
    var: Values<(IgnoredAny, Values<Item<'a>>)>,
}
#[derive(Deserialize)]
struct View<'a> {
    #[serde(borrow)]
    lines: Vec<Line<'a>>,
}
#[derive(Deserialize)]
struct Line<'a> {
    #[serde(borrow, default)]
    items: Vec<Item<'a>>,
}
#[derive(Deserialize)]
struct Item<'a> {
    slot: Slot,
    #[serde(borrow, default)]
    rules: Vec<Own<'a>>,
}
#[derive(PartialEq, Deserialize)]
struct Own<'a> {
    cat: &'a str,
    wajh: &'a str,
}
#[derive(Deserialize)]
struct Stops {
    ends: IndexMap<String, End>,
    ways: Vec<(IgnoredAny, IgnoredAny, Option<String>, Vec<String>)>,
    pages: IndexMap<String, StopPage>,
}
#[derive(Deserialize)]
struct End {
    cites: Vec<String>,
}
#[derive(Deserialize)]
struct StopPage {
    stops: IndexMap<Slot, Stop>,
}
/// A form's name, or an option's value, and its pages.
type Form<T> = (T, Vec<String>, IgnoredAny);
#[derive(Deserialize)]
struct Stop {
    f: Vec<Form<Option<String>>>,
    #[serde(default)]
    n: Vec<(String, Vec<String>, IndexMap<Slot, IgnoredAny>)>,
    #[serde(default)]
    r: Vec<Option<(IgnoredAny, IgnoredAny, Vec<String>)>>,
    o: Option<(String, Vec<Form<String>>)>,
    e: Option<String>,
    #[serde(default)]
    w: Vec<Option<usize>>,
}

/// The rules behind each of a stop's forms (its label is their names, joined by "+"). Naql and taḥqīq offered against each other
/// are of the hamzah that begins a word after a sākin (al-Shāṭibiyyah 227), not of the one inside it (237): rules of their own
/// names. (web/src/shawahid.ts `formRules`)
pub fn form_rules(labels: &[Option<&str>]) -> Vec<Vec<String>> {
    let parts: Vec<Vec<&str>> = labels.iter().map(|l| l.filter(|l| !l.is_empty()).map_or(vec![], |l| l.split('+').collect())).collect();
    let any = |x| parts.iter().any(|p| p.contains(&x));
    let joined = any("tahqiq") && any("naql") && !parts.iter().all(|p| p.contains(&"naql"));
    let name = |p: &str| match p {
        "naql" if joined => "form:naql_tahqiq".to_owned(),
        "tahqiq" if joined => "form:tahqiq_naql".to_owned(),
        p => format!("form:{p}"),
    };
    parts.iter().map(|ps| ps.iter().map(|p| name(p)).collect()).collect()
}
/// The name of a row of the relation without its numbers: `badal_tul_2_1` is `badal_tul`.
fn bare(id: &str) -> &str {
    let cut = id.trim_end_matches(|c: char| c.is_ascii_digit());
    match cut.strip_suffix('_') {
        Some(x) if cut.len() < id.len() => bare(x),
        _ => id,
    }
}
fn category(key: &str) -> &str {
    key.split('@').next().unwrap_or(key)
}
fn ways(why: &Option<String>) -> String {
    format!("ways:{}", why.as_deref().filter(|w| !w.is_empty()).unwrap_or("plain"))
}

fn bytes(f: &Path) -> Res<Vec<u8>> {
    std::fs::read(f).map_err(|e| format!("{}: {e}", f.display()))
}
fn parse<'a, T: Deserialize<'a>>(b: &'a [u8], f: &Path) -> Res<T> {
    serde_json::from_slice(b).map_err(|e| format!("{}: {e}", f.display()))
}
fn read<T: DeserializeOwned>(f: &Path) -> Res<T> {
    parse(&bytes(f)?, f)
}
/// The bundles of a folder, in order; none where there is no folder.
fn bundles(dir: &Path) -> Vec<PathBuf> {
    let files = std::fs::read_dir(dir).into_iter().flatten().flatten().map(|f| f.path());
    files.filter(|f| f.extension().is_some_and(|x| x == "json")).collect::<BTreeSet<_>>().into_iter().collect()
}

/// The rulings and the words' rules of a bundle of stops.
fn stops(b: &Stops) -> (IndexSet<(Seen, bool)>, OnWords<'_>) {
    let (mut rulings, mut words) = (IndexSet::new(), OnWords::default());
    let mut ruling = |rule: String, wajh: &str, cites: &[String]| {
        rulings.insert(((rule, wajh.to_owned(), None), !cites.is_empty()));
    };
    for (slot, s) in b.pages.values().flat_map(|p| &p.stops) {
        let mut on = |rule: String, wajh, slot: &Slot| words.insert((rule.into(), wajh, *slot));
        let labels: Vec<Option<&str>> = s.f.iter().map(|f| f.0.as_deref()).collect();
        for (f, rules) in s.f.iter().zip(form_rules(&labels)).filter(|(f, _)| !f.1.is_empty()) {
            if let [rule] = &rules[..] {
                ruling(rule.clone(), "", &f.1);
            }
            for rule in rules {
                on(rule, "", slot);
            }
        }
        for (label, cites, items) in &s.n {
            ruling(format!("start:{label}"), "", cites);
            // (a way to start is of the next word: the one it redraws)
            on(format!("start:{label}"), "", items.keys().find(|t| *t != slot).unwrap_or(slot));
        }
        for (_, _, cites) in s.r.iter().flatten() {
            ruling("resume:".into(), "", cites);
        }
        for (key, (wajh, cites, _)) in s.o.iter().flat_map(|o| o.1.iter().map(|v| (&o.0, v))) {
            let rule = format!("stopopt:{}", category(key));
            ruling(rule.clone(), wajh, cites);
            on(rule, wajh, slot);
        }
        if let Some(e) = &s.e {
            on(format!("ends:{e}"), "", slot);
        }
        for w in s.w.iter().flatten().filter_map(|w| b.ways.get(*w)) {
            on(ways(&w.2), "", slot);
        }
    }
    b.ways.iter().for_each(|w| ruling(ways(&w.2), "", &w.3));
    b.ends.iter().for_each(|(k, e)| ruling(format!("ends:{k}"), "", &e.cites));
    (rulings, words)
}

/// The words' rules of a bundle of the packs.
fn rules<'a>(p: &Pack<'a>) -> OnWords<'a> {
    let items = p.pages.0.iter().flat_map(|p| p.view.lines.iter().flat_map(|l| &l.items).chain(p.var.0.iter().flat_map(|v| &v.1.0)));
    // (a word has an item for each combination of its options, most with the same rules)
    let mut by: HashMap<Slot, Vec<&Own<'a>>> = HashMap::default();
    for i in items {
        let seen = by.entry(i.slot).or_default();
        for r in &i.rules {
            if !seen.contains(&r) {
                seen.push(r);
            }
        }
    }
    by.into_iter().flat_map(|(slot, rs)| rs.into_iter().map(move |r| (r.cat.into(), r.wajh, slot))).collect()
}

/// The rules and values met, each with a number.
#[derive(Default)]
struct Names(Mutex<IndexSet<(String, String)>>);
impl Names {
    fn numbered(&self, words: OnWords) -> Vec<(usize, Slot)> {
        let mut by: HashMap<(Cow<str>, &str), Vec<Slot>> = HashMap::default();
        for (rule, wajh, slot) in words {
            by.entry((rule, wajh)).or_default().push(slot);
        }
        let mut all = self.0.lock().unwrap_or_else(|e| e.into_inner());
        let number = |((rule, wajh), slots): ((Cow<str>, &str), Vec<Slot>)| {
            let n = all.insert_full((rule.into_owned(), wajh.to_owned())).0;
            slots.into_iter().map(move |s| (n, s))
        };
        by.into_iter().flat_map(number).collect()
    }
}

/// What the first page layout of a build shows of the twenty, whom the two poems speak of; the rulings are empty where nothing
/// is built.
pub fn shown(build: &Path) -> Res<Shown> {
    let mut ruwat: Vec<Rawi> = Rawi::twenty().collect();
    ruwat.sort_by_key(|r| r.name());
    let names = Names::default();
    let of = |r: &Rawi| {
        let f = build.join("pack/options").join(format!("{}.json", r.name()));
        let options = f.exists().then(|| read::<Options>(&f)).transpose()?;
        let dir = |x: &str| bundles(&build.join(x).join(LAYOUTS[0]).join(r.name()));
        let packs = dir("pack").into_par_iter().map(|f| Ok(names.numbered(rules(&parse(&bytes(&f)?, &f)?))));
        let packs = packs.collect::<Res<Vec<_>>>()?;
        let stops = dir("stop").into_par_iter().map(|f| {
            let b = read(&f)?;
            let (rulings, words) = stops(&b);
            Ok((rulings, names.numbered(words)))
        });
        let (rulings, words): (Vec<_>, Vec<_>) = stops.collect::<Res<Vec<_>>>()?.into_iter().unzip();
        let words: HashSet<(usize, Slot)> = packs.into_iter().chain(words).flatten().collect();
        Ok((*r, options, rulings, words))
    };
    let all = ruwat.par_iter().map(of).collect::<Res<Vec<_>>>()?;
    let mut rulings: IndexMap<Seen, IndexSet<Rawi>> = IndexMap::new();
    let mut words: HashMap<(usize, Slot), Vec<Rawi>> = HashMap::default();
    let mut ruling = |r: Rawi, seen: Seen, cited: bool| {
        rulings.entry(seen).or_default().extend(cited.then_some(r));
    };
    for (r, options, ..) in &all {
        let Some(o) = options else { continue };
        for k in o.keys.iter().filter(|k| k.kind != "farsh") {
            let slot = k.key.split_once('@').and_then(|k| Slot::parse(k.1));
            k.wujuh.iter().for_each(|w| ruling(*r, (category(&k.key).into(), w.wajh.clone(), slot), !w.cites.is_empty()));
        }
        for x in o.relations.iter().flat_map(|x| &x.rows) {
            ruling(*r, (format!("rel:{}", bare(&x.id)), String::new(), None), !x.cite.is_empty());
        }
    }
    for (r, _, stops, on) in all {
        stops.into_iter().flatten().for_each(|(seen, cited)| ruling(r, seen, cited));
        on.into_iter().for_each(|seen| words.entry(seen).or_default().push(r));
    }
    // (the words with the same readers together: two hundred thousand rows are some two thousand)
    let mut by: BTreeMap<(usize, Vec<Rawi>), Vec<Option<Slot>>> = BTreeMap::new();
    for ((n, slot), who) in words {
        by.entry((n, who)).or_default().push(Some(slot));
    }
    let names = names.0.into_inner().unwrap_or_else(|e| e.into_inner());
    let row = |((n, who), mut slots): ((usize, Vec<Rawi>), Vec<Option<Slot>>)| {
        slots.sort();
        (names[n].0.clone(), names[n].1.clone(), slots, who)
    };
    let mut words: Vec<Row> = by.into_iter().map(row).collect();
    words.sort();
    let rulings = rulings.into_iter().map(|((rule, wajh, slot), who)| (rule, wajh, vec![slot], who.into_iter().collect())).collect();
    Ok(Shown { rulings, words })
}

/// A question of another language.
#[derive(Deserialize)]
#[serde(tag = "of", rename_all = "snake_case")]
pub enum Question {
    Shown { build: PathBuf },
    FormRules { labels: Vec<Option<String>> },
    /// The farsh as it is written: the files of data/farsh_books and of data/farsh_text, by sūrah.
    Farsh,
}
impl Question {
    pub fn answer(self, root: &Path) -> Res<Value> {
        let farsh = |dir: &str| -> Res<IndexMap<String, Value>> {
            let files = yaml_files(&root.join("data").join(dir))?;
            files.par_iter().map(|f| Ok((f.file_stem().unwrap_or_default().to_string_lossy().into_owned(), yaml_loose(f)?))).collect()
        };
        let v = match self {
            Question::Shown { build } => serde_json::to_value(shown(&build)?),
            Question::FormRules { labels } => serde_json::to_value(form_rules(&labels.iter().map(|l| l.as_deref()).collect::<Vec<_>>())),
            Question::Farsh => serde_json::to_value([farsh("farsh_books")?, farsh("farsh_text")?]),
        };
        v.map_err(|e| e.to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_row_is_named_without_its_numbers() {
        let names = ["badal_tul_2_1", "badal_tul", "a_12", "a12", "a_1b", "_3"];
        assert_eq!(names.map(bare), ["badal_tul", "badal_tul", "a", "a12", "a_1b", ""]);
    }
}
