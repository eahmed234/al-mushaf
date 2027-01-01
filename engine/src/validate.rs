//! What is wrong in the data edited by hand: `data/statements/` and `data/relations/`.
//!
//! The files are read as they are, so that a row the engine refuses is named with its fault and not refused at the first.
//! Of the engine's own reading this asks only what loads without them: the spine, the slots and the farsh texts.
use crate::data::{self, Res, SpineWord, yaml_files, yaml_loose};
use crate::decode::decode;
use crate::engine::Engine;
use crate::labels::{JOIN, Labels};
use crate::rawi::{self, NAMES, QURRA, Rawi};
use crate::rules::rasm::plain;
use crate::rules::waqf;
use crate::seg::Tags;
use crate::slot::Slot;
use crate::starts::When;
use crate::statements::{LEMMA, META, PLACE, Weight, top};
use crate::{base, ends, joins, text};
use foldhash::{HashMap, HashSet};
use indexmap::{IndexMap, IndexSet};
use rayon::prelude::*;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::cell::OnceCell;
use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use std::rc::Rc;

const KINDS: [&str; 7] = ["case", "listed", "fixed", "refile", "place", "elsewhere", "count"];
/// The kinds that state no book's value: Ḥafṣ's, and a key read as another.
const NO_CITE: [&str; 2] = ["fixed", "refile"];

fn refused(e: impl std::fmt::Display) -> String {
    format!("the engine does not load the data: {e}")
}

// A value of a file, whatever it is.

/// It says something: not null, false, zero or empty.
fn some(v: &Value) -> bool {
    match v {
        Value::Null => false,
        Value::Bool(b) => *b,
        Value::Number(n) => n.as_f64() != Some(0.0),
        Value::String(s) => !s.is_empty(),
        Value::Array(a) => !a.is_empty(),
        Value::Object(o) => !o.is_empty(),
    }
}
/// What it holds: a list's values, a mapping's keys, a text's letters, else itself.
fn items(v: &Value) -> Vec<Value> {
    match v {
        Value::Array(a) => a.clone(),
        Value::Object(o) => o.keys().map(|k| k.as_str().into()).collect(),
        Value::String(s) => s.chars().map(|c| c.to_string().into()).collect(),
        v if some(v) => vec![v.clone()],
        _ => vec![],
    }
}
fn texts(v: &Value) -> Vec<String> {
    items(v).iter().map(show).collect()
}
fn rows(v: &Value) -> impl Iterator<Item = (&String, &Value)> {
    v.as_object().into_iter().flatten()
}
fn has(v: &Value, key: &str) -> bool {
    v.get(key).is_some()
}
fn one_of(v: &Value, of: &[&str]) -> bool {
    v.as_str().is_some_and(|s| of.contains(&s))
}
fn is_rawi(s: &str) -> bool {
    Rawi::parse(s).is_some()
}
fn unknown<'a>(v: &'a Value, fields: &'a [&str]) -> impl Iterator<Item = &'a String> {
    rows(v).map(|(k, _)| k).filter(|k| !fields.contains(&k.as_str()))
}

/// As a message has it.
fn show(v: &Value) -> String {
    v.as_str().map_or_else(|| quoted(v), str::to_owned)
}
/// The same with a text in quotes.
fn quoted(v: &Value) -> String {
    let list = |i: &mut dyn Iterator<Item = String>| i.collect::<Vec<_>>().join(", ");
    match v {
        Value::Null => "None".into(),
        Value::Bool(true) => "True".into(),
        Value::Bool(false) => "False".into(),
        Value::Number(n) => n.to_string(),
        Value::String(s) => quote(s),
        Value::Array(a) => format!("[{}]", list(&mut a.iter().map(quoted))),
        Value::Object(o) => format!("{{{}}}", list(&mut o.iter().map(|(k, v)| format!("{}: {}", quote(k), quoted(v))))),
    }
}
fn quote(s: &str) -> String {
    let q = if s.contains('\'') && !s.contains('"') { '"' } else { '\'' };
    let mut out = String::from(q);
    for c in s.chars() {
        match c {
            '\n' => out += "\\n",
            '\r' => out += "\\r",
            '\t' => out += "\\t",
            '\\' => out += "\\\\",
            c if c == q => out.extend(['\\', c]),
            '\0'..='\x1f' | '\x7f'..='\u{a0}' | '\u{ad}' => out += &format!("\\x{:02x}", c as u32),
            '\u{600}'..='\u{605}' | '\u{61c}' | '\u{6dd}' | '\u{2000}'..='\u{200f}' | '\u{2028}'..='\u{202f}'
            | '\u{205f}'..='\u{206f}' | '\u{3000}' | '\u{feff}' => out += &format!("\\u{:04x}", c as u32),
            c => out.push(c),
        }
    }
    out.push(q);
    out
}

/// The words the engine reads, which no file checked here has a part in.
pub struct Words {
    spine: Vec<SpineWord>,
    /// Its slots, as they are written, and those the farsh places add.
    slots: HashSet<String>,
    added: HashSet<String>,
    /// The written readings of each farsh place.
    farsh: Res<Vec<(Slot, Vec<String>)>>,
    /// The keys of each farsh place's groups, with their readers.
    groups: HashMap<String, Vec<(String, Vec<Rawi>)>>,
}

/// Forms of `zaid_letters.yaml`.
#[derive(Default, Deserialize, Serialize)]
pub struct Forms {
    /// A word's form: how many letters that may be zāʾid stand before its hamzah.
    prefix: BTreeMap<String, i64>,
    /// Those with a madd letter before a hamzah.
    madd: BTreeSet<String>,
}

impl Words {
    pub fn load(root: &Path, spine: &Path) -> Res<Words> {
        let spine = data::spine(spine)?;
        let slots = spine.iter().map(|w| w.slot.to_string()).collect();
        let added = data::slots(root)?.added.iter().map(|a| a.id.to_string()).collect();
        let written = |f: data::Farsh| f.groups.into_iter().map(|g| g.text).filter(|t| !t.is_empty()).collect();
        let farsh = data::farsh(root);
        let of = |f: &data::Farsh| f.groups.iter().map(|g| (g.key(), g.readers.clone())).collect();
        let groups = farsh.iter().flatten().map(|(s, f)| (s.to_string(), of(f))).collect();
        let farsh = farsh.map(|all| all.into_iter().map(|(s, f)| (s, written(f))).collect());
        Ok(Words { spine, slots, added, farsh, groups })
    }

    /// The forms of every word the engine reads. (A text it does not decode is a fault of the farsh, not of this table.)
    pub fn forms(&self) -> Res<Forms> {
        let farsh = self.farsh.as_ref().map_err(refused)?.iter().flat_map(|f| &f.1);
        let all: HashSet<&String> = self.spine.iter().map(|w| &w.text).chain(farsh).collect();
        let of = |t: &&String| {
            let cls = waqf::clusters(&decode(t).ok()?.segs);
            let madd = (0..cls.len()).any(|k| cls[k][0].hamzah.is_some() && waqf::madd_before(&cls, k));
            Some((waqf::word_form(&cls), waqf::written_prefix(&cls) as i64, madd))
        };
        let mut out = Forms::default();
        for (form, n, madd) in all.into_par_iter().filter_map(|t| of(&t)).collect::<Vec<_>>() {
            if madd {
                out.madd.insert(form.clone());
            }
            if n > 0 {
                out.prefix.insert(form, n);
            }
        }
        Ok(out)
    }

    fn off_spine(&self, places: &Value) -> impl Iterator<Item = String> {
        texts(places).into_iter().filter(|s| !self.slots.contains(s))
    }
    /// The same where an added slot is a place too.
    fn nowhere(&self, places: &Value) -> impl Iterator<Item = String> {
        self.off_spine(places).filter(|s| !self.added.contains(s))
    }
}

/// The statements as they are written, by what they answer. Keys, places and values are texts here: the engine's own
/// ([`crate::statements::Statements`]) has no name for one it does not know.
pub struct Written<'a> {
    keys: &'a Value,
    /// By rule and place: the statements that name the place, those of a lemma that has it, and its refile.
    placed: HashMap<(String, String), Vec<&'a Value>>,
    lemmas: HashMap<(String, String), Vec<&'a Value>>,
    refile: HashMap<(String, String), &'a Value>,
    /// By rule: the statements of every site.
    any: HashMap<String, Vec<&'a Value>>,
}

type Cand<'a> = (Weight, &'a Value);

impl<'a> Written<'a> {
    pub fn new(statements: &'a Value, keys: &'a Value, lemmas: &Value) -> Written<'a> {
        let mut w = Written {
            keys,
            placed: HashMap::default(),
            lemmas: HashMap::default(),
            refile: HashMap::default(),
            any: HashMap::default(),
        };
        for s in statements.as_array().into_iter().flatten() {
            let (rule, at) = (show(&s["rule"]), &s["where"]);
            if s["kind"] == "refile" {
                w.refile.extend(texts(&at["place"]).into_iter().map(|p| ((rule.clone(), p), s)));
            } else if has(at, "place") {
                texts(&at["place"]).into_iter().for_each(|p| w.placed.entry((rule.clone(), p)).or_default().push(s));
            } else if has(at, "lemma") {
                for l in texts(&at["lemma"]) {
                    let slots: IndexSet<String> = texts(&lemmas[&l]).into_iter().collect();
                    slots.into_iter().for_each(|p| w.lemmas.entry((rule.clone(), p)).or_default().push(s));
                }
            } else if !has(at, "tag") {
                // (a statement of a tag is of no site known here)
                w.any.entry(rule).or_default().push(s);
            }
        }
        w
    }

    /// The rules that answer a key, and whether each is the key's own.
    fn rules(&self, key: &str) -> Vec<(String, u8)> {
        let listed = &self.keys[key]["listed"];
        let table = some(listed).then(|| (format!("table:{}", show(listed)), 0));
        [(key.to_owned(), 1)].into_iter().chain(table).collect()
    }
    /// The key read at a place: the one asked, or the first the place's table keeps.
    fn read_as(&self, key: &str, place: &str) -> String {
        let row = self.rules(key).into_iter().find_map(|(r, _)| self.refile.get(&(r, place.to_owned())));
        let kept = row.map(|r| texts(&r["as"])).unwrap_or_default();
        if kept.iter().any(|k| k == key) { key.to_owned() } else { kept.into_iter().next().unwrap_or(key.to_owned()) }
    }
    fn candidates(&self, key: &str, place: &str) -> Vec<Cand<'a>> {
        let mut out = vec![];
        for (rule, own) in self.rules(key) {
            let any = self.any.get(&rule);
            let at = (rule, place.to_owned());
            for (sel, of) in [(PLACE, self.placed.get(&at)), (LEMMA, self.lemmas.get(&at)), (0, any)] {
                out.extend(of.into_iter().flatten().map(|s| ((sel, own), *s)));
            }
        }
        out
    }
    /// The values a statement gives a rāwī that the key takes; none where it does not name him.
    fn values(&self, s: &Value, rawi: &str, key: &str) -> Option<Vec<Value>> {
        let takes = &self.keys[key]["values"];
        let own = &s["values"][rawi];
        let mut vs = items(if some(own) { own } else { &s["values"][parent(rawi)] });
        vs.retain(|v| takes.as_array().is_none_or(|t| t.contains(v)));
        Some(vs).filter(|v| !v.is_empty())
    }
    /// Why a rāwī has no answer from the candidates.
    fn fault(&self, rawi: &str, key: &str, cands: &[Cand]) -> Option<String> {
        let best = |below: u8| {
            let of = |c: &Cand| self.values(c.1, rawi, key);
            let win = top(cands.iter().copied().filter(|c| c.0.0 < below), |c| c.0, of);
            let Some((c, _, n @ 2..)) = win else { return Ok(win) };
            let who: Vec<String> = cands.iter().filter(|x| x.0 == c.0 && of(x).is_some()).map(|x| name(x.1)).collect();
            Err(format!("{rawi} {key}: {n} statements of rank {:?} ({})", c.0, who.join(", ")))
        };
        let default = || {
            let is = |c: &Cand| !some(&c.1["where"]) && has(&c.1["values"], "default");
            let none = || format!("{rawi} {key}: no statement names the rāwī and none has a default");
            (!cands.iter().any(is)).then(none)
        };
        match best(PLACE + 1) {
            Err(e) => Some(e),
            Ok(None) => default(),
            // what he has there without it, which says whether the place is a choice of its own
            Ok(Some((c, vs, _))) => {
                let own = some(&c.1["own_key"]) && vs.len() > 1;
                if own || c.0.0 == 0 || !show(&c.1["id"]).contains("{place}") {
                    return None;
                }
                best(c.0.0).map_or_else(Some, |low| if low.is_none() { default() } else { None })
            }
        }
    }
    /// Every key and place a statement of a place or a lemma names, sorted.
    fn sites(&self) -> BTreeSet<(&'a str, &str)> {
        let mut of: HashMap<String, Vec<&str>> = HashMap::default();
        for (k, _) in rows(self.keys) {
            self.rules(k).into_iter().for_each(|(r, _)| of.entry(r).or_default().push(k));
        }
        let named = self.placed.keys().chain(self.lemmas.keys()).chain(self.refile.keys());
        named.flat_map(|(r, p)| of.get(r).into_iter().flatten().map(move |k| (*k, p.as_str()))).collect()
    }
    /// The place of every site, with a verdict on the key read there and its candidates. It is the same wherever they are,
    /// and most places share theirs: each is judged once.
    fn judged<T: Clone>(&self, judge: impl Fn(&str, &[Cand]) -> T) -> Vec<(&str, T)> {
        let mut seen: HashMap<(String, Vec<(Weight, *const Value)>), T> = HashMap::default();
        let mut at = |k: &str, p: &str| {
            let key = self.read_as(k, p);
            let cands = self.candidates(&key, p);
            let same = (key.clone(), cands.iter().map(|c| (c.0, c.1 as *const Value)).collect());
            seen.entry(same).or_insert_with(|| judge(&key, &cands)).clone()
        };
        self.sites().into_iter().map(|(k, p)| (p, at(k, p))).collect()
    }

    /// Every site at which two statements of one rank name a rāwī, and every key a rāwī has no value for.
    pub fn conflicts(&self, ruwat: &[String]) -> Vec<String> {
        let faults = |k: &str, c: &[Cand]| Rc::new(ruwat.iter().map(|r| self.fault(r, k, c)).collect::<Vec<_>>());
        let mut out = vec![];
        for (p, of) in self.judged(faults) {
            out.extend(of.iter().flatten().map(|e| format!("{p} {e}")));
        }
        for (k, _) in rows(self.keys) {
            let all = faults(k, &self.candidates(k, ""));
            out.extend(all.iter().flatten().map(|e| format!("(every site) {e}")));
        }
        out
    }

    /// Every value a statement of a place or a lemma gives a rāwī that is never read: another of the same selector, of
    /// the key where this one is of its table, wins there and does not offer it.
    pub fn shadowed(&self, ruwat: &[String]) -> Vec<String> {
        let lost = |key: &str, cands: &[Cand]| {
            let mut out = vec![];
            let cands: Vec<Cand> = cands.iter().copied().filter(|c| c.0.0 > 0).collect();
            for r in ruwat.iter().filter(|_| cands.len() > 1) {
                let of = |c: &Cand| self.values(c.1, r, key);
                let Some((win, read, _)) = top(cands.iter().copied(), |c| c.0, of) else { continue };
                for c in cands.iter().filter(|c| c.0 != win.0 && c.0.0 == win.0.0) {
                    let lost: Vec<String> = of(c).into_iter().flatten().filter(|v| !read.contains(v)).map(|v| show(&v)).collect();
                    if !lost.is_empty() {
                        let (s, by) = (name(c.1), name(win.1));
                        out.push(format!("{r} {key}: {s} states {}, never read ({by} wins)", lost.join(", ")));
                    }
                }
            }
            Rc::new(out)
        };
        let all = self.judged(lost);
        let named = all.iter().flat_map(|(p, of)| of.iter().map(move |m| format!("{p} {m}")));
        named.collect::<BTreeSet<_>>().into_iter().collect()
    }
}

/// A statement as a message names it: its rule and kind, and its first place, lemma or tag.
fn name(s: &Value) -> String {
    let at = ["place", "lemma", "tag"].map(|k| &s["where"][k]).into_iter().find(|v| some(v));
    let first = at.and_then(|v| texts(v).into_iter().next()).filter(|x| !x.is_empty());
    let of = format!("{} {}", show(&s["rule"]), show(&s["kind"]));
    first.map_or(of.clone(), |x| format!("{of} {x}"))
}

/// A tag of a base word (one of a family by the family's name alone), or a list of `tags.yaml`.
fn is_tag(t: &str, listed: &Value) -> bool {
    let family = t.find(':').map_or(Tags::NONE, |i| Tags::prefixed(&t[..=i]));
    let named = Tags::named(t).unwrap_or_default() | family;
    has(listed, t) || !named.without(Tags::NOT_OF_BASE).is_empty()
}

fn statement(s: &Value, keys: &Value, lemmas: &Value, tags: &Value, w: &Words, out: &mut Vec<String>) {
    let name = name(s);
    let mut say = |m: String| out.push(format!("{name}: {m}"));
    let rule = s.get("rule").map(show).unwrap_or_default();
    // the values the rule takes, where it says
    let mut takes: Option<BTreeSet<String>> = None;
    if let Some(t) = rule.strip_prefix("table:") {
        let of: Vec<&Value> = rows(keys).map(|k| k.1).filter(|k| some(&k["listed"]) && show(&k["listed"]) == t).collect();
        match of.is_empty() {
            true => say(format!("rule {rule} is no key's `listed` table (keys.yaml)")),
            false => takes = Some(of.iter().flat_map(|k| texts(&k["values"])).collect()),
        }
    } else if !has(keys, &rule) {
        say(format!("unknown key {} (keys.yaml)", quote(&rule)));
    } else {
        takes = Some(texts(&keys[&rule]["values"]).into_iter().collect()).filter(|t: &BTreeSet<_>| !t.is_empty());
    }
    if !one_of(&s["kind"], &KINDS) {
        say(format!("kind {} is not one of {}", quoted(&s["kind"]), KINDS.join(", ")));
    }
    for (r, vs) in rows(&s["values"]) {
        if r != "default" && !is_rawi(r) {
            say(format!("unknown rāwī {}", quote(r)));
        }
        if !some(vs) {
            say(format!("{r} has no value"));
        } else if let Some(t) = &takes {
            let all = t.iter().map(|s| s.as_str()).collect::<Vec<_>>().join(", ");
            for v in items(vs).iter().filter(|v| !v.as_str().is_some_and(|v| t.contains(v))) {
                say(format!("{r}: {} is not a value of {rule} ({all})", quoted(v)));
            }
        }
    }
    texts(&s["unread"]).iter().filter(|r| !is_rawi(r)).for_each(|r| say(format!("`unread` names an unknown rāwī {}", quote(r))));
    let cite = &s["cite"];
    let by = rows(cite).map(|(r, _)| r).filter(|r| *r != "default" && !is_rawi(r));
    by.for_each(|r| say(format!("cite names an unknown rāwī {}", quote(r))));
    let cited = if cite.is_object() { rows(cite).any(|(_, c)| some(c)) } else { some(cite) };
    if !cited && !some(&s["source"]) && !one_of(&s["kind"], &NO_CITE) {
        say("no cite".into());
    }
    let at = &s["where"];
    unknown(at, &["place", "lemma", "tag"]).for_each(|k| say(format!("selector {} is not place, lemma or tag", quote(k))));
    w.nowhere(&at["place"]).for_each(|p| say(format!("place {p} is not on the spine")));
    let nothing = |v: &Value, is: &dyn Fn(&str) -> bool| {
        items(v).iter().filter(|x| !is(&show(x))).map(quoted).collect::<Vec<_>>()
    };
    nothing(&at["lemma"], &|x| has(lemmas, x)).iter().for_each(|x| say(format!("lemma {x} is not in lemmas.yaml")));
    nothing(&at["tag"], &|x| is_tag(x, tags)).iter().for_each(|x| say(format!("tag {x} names no tag")));
    if some(&s["when"]) {
        say("`when` is no field of a statement".into());
    }
}

fn relation(r: &Value, keys: &Value, tags: &Value, w: &Words, out: &mut Vec<String>) {
    let mut say = |m: String| out.push(format!("relations {}: {m}", show(&r["id"])));
    // (a key may name its place)
    let base = |k: &Value| show(k).split('@').next().unwrap_or_default().to_owned();
    let of = |p: &Value| p.get("key").cloned().into_iter().chain(items(&p["also"])).collect::<Vec<_>>();
    let known = |ks: Vec<Value>, out: &mut dyn FnMut(String)| {
        ks.iter().filter(|k| !has(keys, &base(k))).for_each(|k| out(format!("unknown key {}", quoted(k))))
    };
    items(&r["ruwat"]).iter().filter(|x| !is_rawi(&show(x))).for_each(|x| say(format!("unknown rāwī {}", quoted(x))));
    let over = items(&r["over"]);
    over.iter().for_each(|p| known(of(p), &mut say));
    // (a farsh word's values are the keys of its groups that every rāwī of the row reads)
    let ruwat: Vec<String> = texts(&r["ruwat"]);
    let reads = |p: &Value, v: &str| {
        let group = w.groups.get(&show(&p["farsh"])).and_then(|gs| gs.iter().find(|g| g.0 == v));
        group.is_some_and(|g| ruwat.iter().all(|r| g.1.iter().any(|x| x.name() == r)))
    };
    for p in over.iter().filter(|p| has(p, "farsh") && !w.groups.contains_key(&show(&p["farsh"]))) {
        say(format!("{} is no farsh word", show(&p["farsh"])));
    }
    for (i, row) in items(&r["allowed"]).iter().enumerate() {
        let row = items(row);
        if row.len() != over.len() {
            say(format!("allowed row {i} has {} values for {} positions", row.len(), over.len()));
            continue;
        }
        for (v, p) in row.iter().zip(&over).filter(|(_, p)| has(p, "key")) {
            let takes: Vec<Value> = of(p).iter().flat_map(|k| items(&keys[&base(k)]["values"])).collect();
            if !takes.is_empty() && !takes.contains(v) {
                say(format!("{} is not a value of {}", quoted(v), show(&p["key"])));
            }
        }
        for (v, p) in row.iter().zip(&over).filter(|(v, p)| has(p, "farsh") && !reads(p, &show(v))) {
            say(format!("{} is no reading of theirs at {}", quoted(v), show(&p["farsh"])));
        }
    }
    known([items(&r["keys"]), items(&r["not_keys"])].concat(), &mut say);
    let named = [items(&r["where"]["tag"]), items(&r["where"]["not_tag"])].concat();
    named.iter().filter(|x| !is_tag(&show(x), tags)).for_each(|x| say(format!("tag {} names no tag", quoted(x))));
}

/// The tables of the statements' directory that have a check of their own, in the order of the checks, and what reads each.
const TABLES: [(&str, &str); 5] = [
    ("waqf_rasm", "rules/rasm.rs"),
    ("stop_ends", "ends.rs"),
    ("starts", "starts.rs"),
    ("bayn_suratayn", "joins.rs"),
    ("zaid_letters", "rules/waqf.rs"),
];

/// The reading that one is written over; its own name where it is written over none.
fn parent(r: &str) -> &str {
    Rawi::parse(r).and_then(Rawi::parent).map_or(r, |p| p.name())
}

/// `labels.yaml` under a root, read when a table is first held to it.
struct Names<'a> {
    root: &'a Path,
    read: OnceCell<Res<Labels>>,
}
impl Names<'_> {
    fn new(root: &Path) -> Names<'_> {
        Names { root, read: OnceCell::new() }
    }
}

/// The ids of a table of `labels.yaml`.
fn wujuh(names: &Names, table: &str) -> Res<Vec<String>> {
    let l = names.read.get_or_init(|| Labels::load(names.root).map_err(refused)).as_ref().map_err(Clone::clone)?;
    let t = l.table(table).ok_or_else(|| refused(format!("labels.yaml has no {table}")))?;
    Ok(t.wujuh.iter().map(|w| w.id.clone()).collect())
}

/// The ruwāt a group's `readers` names, a qāriʾ standing for both of his; a name that is neither stays as it is.
fn readers(g: &Value) -> Vec<String> {
    let names = g.get("readers").map(show).unwrap_or_default();
    let both = |n: &str| match QURRA.iter().position(|q| *q == n) {
        Some(i) => NAMES[2 * i..2 * i + 2].iter().map(|r| r.to_string()).collect(),
        None => vec![n.to_owned()],
    };
    names.split_whitespace().flat_map(both).collect()
}

fn twice(v: &[Value]) -> bool {
    v.iter().enumerate().any(|(i, x)| v[..i].contains(x))
}

/// `waqf_rasm.yaml`. `tags`: the `tags.yaml` beside it.
fn rasm(w: &Words, names: &Names, table: &Value, tags: &Value) -> Res<Vec<String>> {
    let labels = wujuh(names, "waqf_rasm")?;
    let write = &table["write"];
    let mut out = vec![];
    for (f, o) in rows(write) {
        let mut say = |m: String| out.push(format!("waqf_rasm.yaml write {f}: {m}"));
        unknown(o, &["label", "cut", "keep", "add", "madd", "lengths"]).for_each(|k| say(format!("unknown field {}", quote(k))));
        let label = o.get("label").cloned().unwrap_or(f.as_str().into());
        if !labels.contains(&show(&label)) {
            say(format!("{} is no wajh of waqf_rasm in labels.yaml", quoted(&label)));
        }
    }
    // (a farsh word is named as it is read)
    let mut words: HashMap<String, IndexSet<String>> = HashMap::default();
    let farsh = w.farsh.as_ref().map_err(refused)?.iter().flat_map(|(s, ts)| ts.iter().map(move |t| (s, t)));
    for (s, t) in w.spine.iter().map(|x| (&x.slot, &x.text)).chain(farsh) {
        words.entry(plain(t)).or_default().insert(s.to_string());
    }
    let mut named: HashMap<(String, String), String> = HashMap::default();
    for r in table["rows"].as_array().into_iter().flatten() {
        let mut say = |m: String| out.push(format!("waqf_rasm.yaml {}: {m}", show(&r["id"])));
        unknown(r, &["id", "what", "place", "tag", "words", "ends", "after_fath", "who"])
            .for_each(|k| say(format!("unknown field {}", quote(k))));
        w.off_spine(&r["place"]).for_each(|s| say(format!("place {s} is not on the spine")));
        let mut slots: IndexSet<String> = texts(&r["place"]).into_iter().collect();
        if some(&r["tag"]) {
            if !has(tags, &show(&r["tag"])) {
                say(format!("tag {} names no list of tags.yaml", quoted(&r["tag"])));
            }
            slots.extend(texts(&tags[&show(&r["tag"])]));
        }
        for x in texts(&r["words"]) {
            match words.get(&plain(&x)) {
                Some(at) => slots.extend(at.iter().cloned()),
                None => say(format!("no word of the spine is {x}, nor any farsh text")),
            }
        }
        for x in texts(&r["ends"]) {
            let mut at = words.iter().filter(|(t, _)| t.ends_with(&plain(&x))).map(|t| t.1).peekable();
            if at.peek().is_none() {
                say(format!("no word of the spine ends in {x}"));
            }
            slots.extend(at.flatten().cloned());
        }
        for g in items(&r["who"]) {
            let who = readers(&g);
            who.iter().filter(|x| !is_rawi(x)).for_each(|x| say(format!("unknown reader {}", quote(x))));
            let forms = items(&g["forms"]);
            forms.iter().filter(|f| !has(write, &show(f))).for_each(|f| say(format!("no `write` for {}", quoted(f))));
            if forms.is_empty() || twice(&forms) {
                say("a group has no form, or one twice".into());
            }
            if !some(&g["cite"]) {
                say("no cite".into());
            }
            for (s, x) in slots.iter().flat_map(|s| who.iter().map(move |x| (s, x))) {
                if let Some(by) = named.insert((s.clone(), x.clone()), show(&r["id"])) {
                    say(format!("{x} at {s} is named already by {by}"));
                }
            }
        }
    }
    for r in table["joined_only"].as_array().into_iter().flatten() {
        let mut say = |m: String| out.push(format!("waqf_rasm.yaml {}: {m}", show(&r["id"])));
        unknown(r, &["id", "what", "words", "readers", "cite"]).for_each(|k| say(format!("unknown field {}", quote(k))));
        let listed = texts(&r["words"]);
        listed.iter().filter(|x| !words.contains_key(&plain(x))).for_each(|x| say(format!("no farsh text is {x}")));
        let who = readers(r);
        who.iter().filter(|x| !is_rawi(x)).for_each(|x| say(format!("unknown reader {}", quote(x))));
        if listed.is_empty() || who.is_empty() || !some(&r["cite"]) {
            say("no words, readers or cite".into());
        }
    }
    Ok(out)
}

/// `stop_ends.yaml`.
fn stop_ends(w: &Words, table: &Value) -> Res<Vec<String>> {
    let cites = &table["cites"];
    let named: BTreeSet<&str> = rows(cites).map(|c| c.0.as_str()).collect();
    let rules = BTreeSet::from(ends::RULES);
    let mut out: Vec<String> = named.difference(&rules).map(|r| format!("stop_ends.yaml cites: {r} is no rule of ends.rs")).collect();
    out.extend(rules.difference(&named).map(|r| format!("stop_ends.yaml cites: {r} has no pages")));
    for (r, c) in rows(cites) {
        let mut say = |m: String| out.push(format!("stop_ends.yaml cites {r}: {m}"));
        if c.is_object() {
            let who = rows(c).map(|x| x.0).filter(|x| *x != "default" && !is_rawi(x));
            who.for_each(|x| say(format!("unknown rāwī {}", quote(x))));
            if !some(&c["default"]) || !rows(c).all(|x| some(x.1)) {
                say("a rāwī has no page".into());
            }
        } else if !some(c) {
            say("no page".into());
        }
    }
    // a word: the spine's words where it is read, and whether a hamzat waṣl comes next
    let mut at: HashMap<String, Vec<(&SpineWord, bool)>> = HashMap::default();
    let farsh: HashMap<Slot, &Vec<String>> = w.farsh.as_ref().map_err(refused)?.iter().map(|(s, t)| (*s, t)).collect();
    for p in w.spine.windows(2) {
        for t in [&p[0].text].into_iter().chain(farsh.get(&p[0].slot).into_iter().copied().flatten()) {
            at.entry(plain(t)).or_default().push((&p[0], p[1].text.starts_with(text::WASL)));
        }
    }
    let words: Vec<String> = texts(&table["arid"]["words"]).iter().map(|x| plain(x)).collect();
    let mut say = |m: String| out.push(format!("stop_ends.yaml {m}"));
    let again: BTreeSet<&String> = words.iter().enumerate().filter(|(i, x)| words[..*i].contains(x)).map(|x| x.1).collect();
    again.into_iter().for_each(|x| say(format!("arid: {x} is listed twice")));
    let sakin = data::sakin_stems(&w.spine);
    for x in words.iter().collect::<IndexSet<_>>() {
        let mut here = at.get(x).into_iter().flatten().filter(|a| a.1).map(|a| a.0).peekable();
        if here.peek().is_none() {
            say(format!("arid: {x} is no word before a hamzat waṣl"));
        } else if !x.replace(text::SHADDA, "").ends_with(text::KASRA) {
            say(format!("arid: {x} does not end in a kasrah"));
        } else if here.any(|a| plain(&a.text) == *x && sakin.contains(&base::stem(&text::letters(&a.text)).1)) {
            say(format!("arid: {x} is written sākin elsewhere in the spine (found without the list)"));
        }
    }
    texts(&table["left"]["words"]).iter().filter(|x| !at.contains_key(&plain(x))).for_each(|x| say(format!("left: {x} is no word read")));
    Ok(out)
}

/// `starts.yaml`.
fn starts(w: &Words, labels: &Names, table: &Value) -> Res<Vec<String>> {
    let (names, stops) = (wujuh(labels, "start")?, wujuh(labels, "waqf_rasm")?);
    let keys = yaml_loose(&labels.root.join("data/statements/keys.yaml")).map_err(refused)?;
    let forms = &table["forms"];
    let mut out = vec![];
    for (f, o) in rows(forms) {
        let mut say = |m: String| out.push(format!("starts.yaml form {f}: {m}"));
        unknown(o, &["label", "set", "as", "text", "drop_wasl"]).for_each(|k| say(format!("unknown field {}", quote(k))));
        if let Some(l) = o.get("label").filter(|l| !names.contains(&show(l))) {
            say(format!("{} is no wajh of start in labels.yaml", quoted(l)));
        }
        if let Some(r) = o.get("as").filter(|r| !is_rawi(&show(r))) {
            say(format!("unknown rāwī {}", quoted(r)));
        }
        for (k, v) in rows(&o["set"]).filter(|(k, v)| !items(&keys[k.as_str()]["values"]).contains(v)) {
            say(format!("{} is not a value of {k}", quoted(v)));
        }
    }
    let mut named: HashMap<(String, String, String), String> = HashMap::default();
    for (part, fields) in [
        ("rows", &["id", "what", "place", "when", "who"][..]),
        ("resume", &["id", "what", "place", "from", "form", "keep", "who"]),
    ] {
        named.clear();
        for r in table[part].as_array().into_iter().flatten() {
            let mut say = |m: String| out.push(format!("starts.yaml {part} {}: {m}", show(&r["id"])));
            unknown(r, fields).for_each(|k| say(format!("unknown field {}", quote(k))));
            let mut places = items(&r["place"]);
            places.extend(r.get("from").filter(|f| *f != "self").cloned());
            w.off_spine(&Value::Array(places)).for_each(|s| say(format!("place {s} is not on the spine")));
            let (place, when) = (texts(&r["place"]), &r["when"]);
            if part == "rows" && place.is_empty() != some(when) || some(when) && When::deserialize(when).is_err() {
                say("one of `place` and a known `when`".into());
            }
            if part == "resume" && (!has(r, "from") || r.get("form").is_some_and(|f| !stops.contains(&show(f)))) {
                say("no `from`, or a `form` no stop has".into());
            }
            for g in items(&r["who"]) {
                let who = readers(&g);
                who.iter().filter(|x| !is_rawi(x)).for_each(|x| say(format!("unknown reader {}", quote(x))));
                if !some(&g["cite"]) {
                    say("no cite".into());
                }
                if part == "rows" {
                    let fs = items(&g["forms"]);
                    fs.iter().filter(|f| !has(forms, &show(f))).for_each(|f| say(format!("no form {}", quoted(f))));
                    if fs.is_empty() || twice(&fs) {
                        say("a group has no form, or one twice".into());
                    }
                    if fs.len() > 1 && fs.iter().any(|f| forms.get(show(f)).is_some_and(|f| !has(f, "label"))) {
                        say("several forms, one with no label".into());
                    }
                }
                for (s, x) in place.iter().flat_map(|s| who.iter().map(move |x| (s, x))) {
                    if let Some(by) = named.insert((s.clone(), x.clone(), show(&r["form"])), show(&r["id"])) {
                        say(format!("{x} at {s} is named already by {by}"));
                    }
                }
            }
        }
    }
    Ok(out)
}

/// `bayn_suratayn.yaml`.
fn bayn_suratayn(labels: &Names, table: &Value) -> Res<Vec<String>> {
    let names = wujuh(labels, JOIN)?;
    let has: BTreeSet<&str> = rows(table).map(|r| r.0.as_str()).collect();
    let odd = has.symmetric_difference(&BTreeSet::from(joins::ALL_KEYS)).copied().collect::<Vec<_>>();
    let mut out: Vec<String> = odd.iter().map(|k| format!("bayn_suratayn.yaml: {k}: missing, or no key of joins.rs")).collect();
    for (key, e) in rows(table) {
        let mut say = |m: String| out.push(format!("bayn_suratayn.yaml {key}: {m}"));
        unknown(e, &["values", "cite"]).for_each(|k| say(format!("unknown field {}", quote(k))));
        let (vs, cite) = (&e["values"], &e["cite"]);
        let who: IndexSet<&String> = rows(vs).chain(rows(cite)).map(|x| x.0).filter(|r| *r != "default" && !is_rawi(r)).collect();
        who.into_iter().for_each(|r| say(format!("unknown rāwī {}", quote(r))));
        for r in Rawi::all().map(Rawi::name) {
            let ways = items(vs.get(r).or_else(|| vs.get(parent(r))).unwrap_or(&vs["default"]));
            if ways.is_empty() || twice(&ways) {
                say(format!("{r} has no way, or one twice"));
            }
            let no = ways.iter().filter(|v| !names.contains(&show(v)));
            no.for_each(|v| say(format!("{r}: {} is no wajh of basmalah in labels.yaml", quoted(v))));
            if !some(if cite.is_object() { cite.get(r).unwrap_or(&cite[parent(r)]) } else { cite }) {
                say(format!("{r} has no cite"));
            }
        }
    }
    Ok(out)
}

/// `zaid_letters.yaml` against the words' forms.
fn zaid_letters(table: &Value, forms: &Forms) -> Vec<String> {
    let (p, m) = (&table["prefix"], &table["madd"]);
    let (zaid, root) = (&p["zaid"], &p["root"]);
    let sorted = |v| rows(v).collect::<BTreeMap<_, _>>();
    let mut out = vec![];
    let mut say = |m: String| out.push(format!("zaid_letters.yaml {m}"));
    rows(zaid).filter(|(f, _)| has(root, f)).for_each(|(f, _)| say(format!("prefix: {f} is in both zaid and root")));
    for (f, n) in forms.prefix.iter().filter(|(f, _)| !has(zaid, f) && !has(root, f)) {
        say(format!("prefix: {f} ({n} letters before a hamzah) is not listed"));
    }
    for (f, n) in sorted(zaid) {
        match forms.prefix.get(f) {
            None => say(format!("prefix: {f} is no word's form")),
            Some(w) if n.as_i64() == Some(*w) => {}
            Some(w) => say(format!("prefix: {f}: zaid {}, but {w} letters are written (fewer: `root`)", show(n))),
        }
    }
    for (f, e) in sorted(root) {
        match forms.prefix.get(f) {
            None => say(format!("prefix: {f} is no word's form")),
            Some(w) if e["zaid"].as_i64().is_some_and(|n| (0..*w).contains(&n)) => {}
            Some(w) => say(format!("prefix root: {f}: zaid {}, not fewer than the {w} written", quoted(&e["zaid"]))),
        }
        if !some(&e["cite"]) {
            say(format!("prefix root: {f}: no cite"));
        }
    }
    let [mz, ma] = [&m["zaid"], &m["asli"]].map(|v| texts(v).into_iter().collect::<BTreeSet<_>>());
    let listed = &mz | &ma;
    (&mz & &ma).iter().for_each(|f| say(format!("madd: {f} is in both zaid and asli")));
    (&forms.madd - &listed).iter().for_each(|f| say(format!("madd: {f} (a madd letter before a hamzah) is not listed")));
    (&listed - &forms.madd).iter().for_each(|f| say(format!("madd: {f} is no word's form")));
    if !some(&p["cite"]) || !some(&m["cite"]) {
        out.push("zaid_letters.yaml: prefix or madd has no cite".into());
    }
    out
}

/// What is wrong in one of the tables, or why it cannot be checked. `tags`: the `tags.yaml` beside it;
/// `forms`: other forms than the words'.
fn table(w: &Words, names: &Names, name: &str, table: &Value, tags: &Value, forms: Option<&Forms>) -> Res<Vec<String>> {
    let (_, by) = TABLES.iter().find(|t| t.0 == name).ok_or_else(|| format!("no table {name}"))?;
    let missing = if name == "zaid_letters" { table.is_null() } else { !some(table) };
    if missing {
        return Ok(vec![format!("{name}.yaml: missing (read by engine/src/{by})")]);
    }
    match name {
        "waqf_rasm" => rasm(w, names, table, tags),
        "stop_ends" => stop_ends(w, table),
        "starts" => starts(w, names, table),
        "bayn_suratayn" => bayn_suratayn(names, table),
        _ => match forms {
            Some(f) => Ok(zaid_letters(table, f)),
            None => w.forms().map(|f| zaid_letters(table, &f)),
        },
    }
}

/// Which files are checked.
#[derive(Default)]
pub struct Dirs {
    /// None: the repository's, which must have every table and be what the engine loads.
    pub statements: Option<PathBuf>,
    pub relations: Option<PathBuf>,
    /// Without the statements that meet at one site.
    pub no_conflicts: bool,
}

/// What is wrong in the statements and the relations; nothing where nothing is.
pub fn problems(w: Result<&Words, &String>, root: &Path, spine: &Path, dirs: &Dirs) -> Vec<String> {
    let mut out = w.map_err(Clone::clone).and_then(|w| check(w, root, dirs)).unwrap_or_else(|e| vec![refused(e)]);
    if let Some(d) = &dirs.relations {
        out.extend(other_ways(d, root, spine).unwrap_or_else(|e| vec![refused(e)]));
    }
    if out.is_empty() && dirs.statements.is_none() && dirs.relations.is_none() {
        match Engine::load(root, spine) {
            Ok(e) => out.extend(e.ways.iter().flat_map(|w| w.idle())),
            Err(e) => out.extend(e.lines().map(|l| refused(l.to_owned()))),
        }
    }
    out
}

/// What is wrong in the ways of another directory, held to what the repository's data reads.
fn other_ways(dir: &Path, root: &Path, spine: &Path) -> Res<Vec<String>> {
    let ways = crate::ways::read(dir)?;
    if ways.is_empty() {
        return Ok(vec![]);
    }
    let e = Engine::load(root, spine)?;
    Ok(ways.iter().flat_map(|w| e.ways_of(w).map_or_else(|bad| bad, |w| w.idle())).collect())
}

fn check(w: &Words, root: &Path, dirs: &Dirs) -> Res<Vec<String>> {
    let dir = dirs.statements.clone().unwrap_or_else(|| root.join("data/statements"));
    let stem = |p: &Path| p.file_stem().unwrap_or_default().to_string_lossy().into_owned();
    let read = |p: PathBuf| yaml_loose(&p).map(|v| (stem(&p), v));
    let files: IndexMap<String, Value> = yaml_files(&dir)?.into_par_iter().map(read).collect::<Res<Vec<_>>>()?.into_iter().collect();
    let file = |n: &str| files.get(n).ok_or_else(|| format!("{}: no such file", dir.join(n).with_extension("yaml").display()));
    let (keys, lemmas, tags) = (file("keys")?, file("lemmas")?, file("tags")?);
    let statements = files.iter().filter(|(n, _)| !META.contains(&n.as_str())).flat_map(|(_, v)| items(v)).collect();
    let statements = Value::Array(statements);

    let mut out = rawi::problems(rawi::BESIDE);
    for (name, lists) in [("lemmas", lemmas), ("tags", tags)] {
        for (x, slots) in rows(lists) {
            out.extend(w.nowhere(slots).map(|s| format!("{name}.yaml {x}: slot {s} is not on the spine")));
        }
    }
    items(&statements).iter().for_each(|s| statement(s, keys, lemmas, tags, w, &mut out));
    let relations = dirs.relations.clone().unwrap_or_else(|| root.join("data/relations"));
    for n in ["implications", "equalities"] {
        let rs = yaml_loose(&relations.join(n).with_extension("yaml"))?;
        items(&rs).iter().for_each(|r| relation(r, keys, tags, w, &mut out));
    }
    if !dirs.no_conflicts {
        let (s, ruwat) = (Written::new(&statements, keys, lemmas), Rawi::all().map(|r| r.name().to_owned()).collect::<Vec<_>>());
        out.extend(s.conflicts(&ruwat));
        out.extend(s.shadowed(&ruwat));
    }
    let names = Names::new(root);
    for (name, _) in TABLES {
        let t = files.get(name);
        if t.is_some() || dirs.statements.is_none() {
            match table(w, &names, name, t.unwrap_or(&Value::Null), tags, None) {
                Ok(bad) => out.extend(bad),
                Err(e) if out.contains(&e) => {} // (as the table before it)
                Err(e) => out.push(e),
            }
        }
    }
    Ok(out)
}

/// A question of another language about the data.
#[derive(Deserialize)]
#[serde(tag = "of", rename_all = "snake_case")]
pub enum Question {
    Problems {
        statements: Option<PathBuf>,
        relations: Option<PathBuf>,
        conflicts: bool,
    },
    Table {
        name: String,
        table: Value,
        /// The directory of its `tags.yaml`, where that is not the repository's.
        statements: Option<PathBuf>,
        forms: Option<Forms>,
    },
    Forms,
    Conflicts(Rows),
    Shadowed(Rows),
}
/// Statements as they are written.
#[derive(Deserialize)]
pub struct Rows {
    statements: Value,
    keys: Value,
    lemmas: Value,
    ruwat: Vec<String>,
}
impl Rows {
    fn written(&self) -> Written<'_> {
        Written::new(&self.statements, &self.keys, &self.lemmas)
    }
}

impl Question {
    pub fn answer(self, w: Result<&Words, &String>, root: &Path, spine: &Path) -> Res<Value> {
        let problems = match self {
            Question::Problems { statements, relations, conflicts } => {
                problems(w, root, spine, &Dirs { statements, relations, no_conflicts: !conflicts })
            }
            Question::Table { name, table: t, statements, forms } => {
                let dir = statements.unwrap_or_else(|| root.join("data/statements"));
                let tags = if name == "waqf_rasm" { yaml_loose(&dir.join("tags.yaml"))? } else { Value::Null };
                w.map_err(refused).and_then(|w| table(w, &Names::new(root), &name, &t, &tags, forms.as_ref())).unwrap_or_else(|e| vec![e])
            }
            Question::Forms => return serde_json::to_value(w.map_err(Clone::clone)?.forms()?).map_err(|e| e.to_string()),
            Question::Conflicts(r) => r.written().conflicts(&r.ruwat),
            Question::Shadowed(r) => r.written().shadowed(&r.ruwat),
        };
        Ok(problems.into())
    }
}
