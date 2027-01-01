//! The readings as they were accepted: `tests/recorded/model.json` has, for each rāwī and sūrah, a hash of the default reading,
//! one of every other reading and one of the stops, on each āyah and on each word. A row whose hash moved is a reading that moved.
//!
//! The hashes say where; to say which words, `take` keeps each row's capture beside the build (`build/recorded`, not
//! committed: it is text), and a row that moved is compared with that.
use crate::audit;
use crate::canonical;
use crate::data::{Res, write};
use crate::engine::Engine;
use crate::rawi::Rawi;
use crate::record::{Capture, capture, hashes};
use foldhash::HashMap;
use rayon::prelude::*;
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use std::collections::{BTreeMap, BTreeSet};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};

const FORMAT: u32 = 2;
const PARTS: [&str; 3] = ["default", "options", "stops"];
const ABOUT: &str = "mushaf record: per rawi:surah, sha256[:16] of [default, options, stops] of the readings (hashes only)";

pub type Row = (Rawi, u32);
pub type Hashes = [String; 3];

#[derive(Deserialize)]
struct File {
    format: u32,
    rows: HashMap<String, Hashes>,
}

fn name((r, s): Row) -> String {
    format!("{}:{s}", r.name())
}

pub struct Record {
    file: PathBuf,
    kept: PathBuf,
    rows: HashMap<String, Hashes>,
}

/// A row read again.
pub struct Now {
    pub row: Row,
    pub hashes: Hashes,
    /// The parts that are not as recorded; `None` for a row the record does not have.
    pub moved: Option<Vec<&'static str>>,
    /// The words that moved, where the recorded reading is kept.
    pub words: Option<Vec<String>>,
    /// The keys whose rules it has.
    pub keys: BTreeSet<String>,
}
impl Now {
    pub fn as_recorded(&self) -> bool {
        self.moved.as_ref().is_some_and(|m| m.is_empty())
    }
}

/// What is kept of a row: its hashes and its capture.
#[derive(Serialize, Deserialize)]
struct Kept<T> {
    hashes: Hashes,
    out: T,
}

impl Record {
    pub fn load(file: PathBuf, kept: PathBuf) -> Res<Record> {
        let rows = match std::fs::read(&file) {
            Err(_) => HashMap::default(),
            Ok(b) => {
                let f: File = serde_json::from_slice(&b).map_err(|e| format!("{}: {e}", file.display()))?;
                if f.format != FORMAT {
                    return Err(format!("{}: format {}, not {FORMAT}", file.display(), f.format));
                }
                f.rows
            }
        };
        Ok(Record { file, kept, rows })
    }

    /// The rows read again, the long sūrahs first; `keep`: their captures are written beside the recorded ones.
    pub fn read(&self, e: &Engine, rows: &[Row], keep: bool) -> Res<Vec<Now>> {
        let read = self.read_by(e, rows, keep, |(r, s)| Ok((capture(e, r, s)?, ())))?;
        Ok(read.into_iter().map(|n| n.0).collect())
    }

    /// The same, and the audit of each row, of one reading of it.
    pub fn read_audited(&self, e: &Engine, rows: &[Row]) -> Res<Vec<(Now, Res<audit::Found>)>> {
        self.read_by(e, rows, false, |(r, s)| audit::capture(e, r, s))
    }

    fn read_by<'e, T: Send>(
        &self,
        e: &'e Engine,
        rows: &[Row],
        keep: bool,
        capture: impl Fn(Row) -> Res<(Capture<'e>, T)> + Sync,
    ) -> Res<Vec<(Now, T)>> {
        let mut length: HashMap<u32, usize> = HashMap::default();
        e.d.spine.iter().for_each(|w| *length.entry(w.slot.surah()).or_default() += 1);
        let mut todo = rows.to_vec();
        todo.sort_by_key(|r| (std::cmp::Reverse(length.get(&r.1)), *r));
        let one = |r| capture(r).and_then(|(c, more)| Ok((self.one(e, r, &c, keep)?, more)));
        let mut out: Vec<(Now, T)> = todo.into_par_iter().with_max_len(1).map(one).collect::<Res<_>>()?;
        out.sort_by_key(|n| n.0.row);
        Ok(out)
    }

    fn one(&self, e: &Engine, row: Row, c: &Capture, keep: bool) -> Res<Now> {
        let now = hashes(c);
        let before = self.rows.get(&name(row));
        let moved = before.map(|b| (0..3).filter(|i| b[*i] != now[*i]).map(|i| PARTS[i]).collect::<Vec<_>>());
        let words = match before {
            Some(b) if *b != now => self.recorded(row).filter(|k| k.hashes == *b).map(|k| {
                let c = serde_json::to_value(c).expect("a capture is JSON");
                differences(&k.out, &c)
            }),
            _ => None,
        };
        if keep {
            self.keep(row, &Kept { hashes: now.clone(), out: c })?;
        }
        Ok(Now { row, hashes: now, moved, words, keys: keys(e, c) })
    }

    fn capture_file(&self, (r, s): Row) -> PathBuf {
        self.kept.join(r.name()).join(format!("{s}.json.gz"))
    }
    fn recorded(&self, row: Row) -> Option<Kept<Value>> {
        let mut text = vec![];
        flate2::read::GzDecoder::new(std::fs::File::open(self.capture_file(row)).ok()?).read_to_end(&mut text).ok()?;
        serde_json::from_slice(&text).ok()
    }
    fn keep(&self, row: Row, k: &Kept<&Capture>) -> Res<()> {
        let f = self.capture_file(row);
        let at = |e: std::io::Error| format!("{}: {e}", f.display());
        let mut z = flate2::write::GzEncoder::new(vec![], flate2::Compression::fast());
        z.write_all(&serde_json::to_vec(k).map_err(|e| e.to_string())?).map_err(at)?;
        write(&f, z.finish().map_err(at)?)
    }

    /// The rows written as they are now: one a line, so that a diff of the file shows which moved.
    pub fn take(&mut self, now: &[Now]) -> Res<usize> {
        self.rows.extend(now.iter().map(|n| (name(n.row), n.hashes.clone())));
        let mut rows: Vec<(&str, u32, &Hashes)> = vec![];
        for (k, h) in &self.rows {
            let (r, s) = k.split_once(':').ok_or_else(|| format!("a row named {k}"))?;
            rows.push((r, s.parse().map_err(|_| format!("a row named {k}"))?, h));
        }
        rows.sort();
        let line = |(r, s, h): &(&str, u32, &Hashes)| format!("\"{r}:{s}\": [\"{}\"]", h.join("\", \""));
        let lines: Vec<String> = rows.iter().map(line).collect();
        let text = format!("{{\n\"format\": {FORMAT},\n\"about\": \"{ABOUT}\",\n\"rows\": {{\n{}\n}}\n}}\n", lines.join(",\n"));
        std::fs::write(&self.file, text).map_err(|e| format!("{}: {e}", self.file.display()))?;
        Ok(rows.len())
    }
}

/// The keys of the rules a row has: of its words, of the forms of its stops, and the choices a category has inside it.
fn keys(e: &Engine, c: &Capture) -> BTreeSet<String> {
    let words = [&c.marked, &c.at_end].into_iter().chain(c.stops.iter().map(|a| &a.words)).flatten();
    let mut out: BTreeSet<String> = words.flat_map(|w| w.rules.iter().map(|r| r.cat.to_owned())).collect();
    out.extend(c.stops.iter().flat_map(|a| a.keys.iter().map(|k| k.to_string())));
    out.extend(e.st.own_choices().map(|k| k.name().to_owned()).filter(|k| c.choices.contains_key(k)));
    out
}

// --- the words that moved ----------------------------------------------------------------------------------------------

fn short(v: Option<&Value>) -> String {
    let t = match v {
        None => "nothing".to_owned(),
        Some(Value::String(s)) => s.clone(),
        Some(v) => canonical::json(v).unwrap_or_default(),
    };
    if t.chars().count() > 300 { t.chars().take(300).chain(['…']).collect() } else { t }
}

type Words<'a> = BTreeMap<String, &'a Map<String, Value>>;

/// The words of a list, or of a map by slot.
fn words(v: &Value) -> Words<'_> {
    let own = |w: &Value| w["slot"].as_str().unwrap_or_default().to_owned();
    match v {
        Value::Array(a) => a.iter().filter_map(|w| Some((own(w), w.as_object()?))).collect(),
        Value::Object(o) => o.iter().filter_map(|(s, w)| Some((s.clone(), w.as_object()?))).collect(),
        _ => Words::new(),
    }
}

/// Of two maps, what only one has and what both have otherwise.
fn both<'a, T>(a: &'a BTreeMap<String, T>, b: &'a BTreeMap<String, T>) -> impl Iterator<Item = (&'a String, Option<&'a T>, Option<&'a T>)> {
    a.keys().chain(b.keys()).collect::<BTreeSet<_>>().into_iter().map(|k| (k, a.get(k), b.get(k)))
}
fn only(k: &str, a: bool) -> String {
    format!("{k}: only {}", if a { "before" } else { "after" })
}

/// Of two lists, as of a word's rules, what each has that the other has not: the whole would hide it.
fn apart(x: Option<&Value>, y: Option<&Value>) -> (String, String) {
    if let (Some(Value::Array(a)), Some(Value::Array(b))) = (x, y) {
        let left = |a: &[Value], b: &[Value]| a.iter().filter(|v| !b.contains(v)).cloned().collect::<Vec<_>>();
        let (a, b) = (left(a, b), left(b, a));
        if !a.is_empty() || !b.is_empty() {
            return (short(Some(&a.into())), short(Some(&b.into())));
        }
    }
    (short(x), short(y))
}

fn moved_fields(tag: &str, x: &Map<String, Value>, y: &Map<String, Value>, out: &mut Vec<String>) {
    for f in x.keys().chain(y.keys()).collect::<BTreeSet<_>>() {
        if x.get(f) != y.get(f) {
            let (a, b) = apart(x.get(f), y.get(f));
            out.push(format!("{tag} {f}: {a} → {b}"));
        }
    }
}

fn moved_words(tag: &str, a: &Value, b: &Value, out: &mut Vec<String>) {
    for (s, x, y) in both(&words(a), &words(b)) {
        match (x, y) {
            (Some(x), Some(y)) => moved_fields(&format!("{tag} {s}"), x, y, out),
            _ => out.push(only(&format!("{tag} {s}"), x.is_some())),
        }
    }
}

/// The words of a capture a stop on a word is read against, by slot: the first list that has the slot has the word.
type Against<'a> = Vec<&'a Words<'a>>;

/// The same of the words that are kept only where they are otherwise than some others are (`was`, `now`): one that is not
/// there is as it is in those.
fn moved_from(tag: &str, (a, was): (&Value, Against), (b, now): (&Value, Against), out: &mut Vec<String>) {
    // (of a word read through, the fields a stop has)
    let as_in = |all: &Against, s: &String, like: &Map<String, Value>| -> Option<Map<String, Value>> {
        let w = all.iter().find_map(|ws| ws.get(s))?;
        Some(w.iter().filter(|(k, v)| like.contains_key(*k) || (*k == "waqf" && !v.is_null())).map(|(k, v)| (k.clone(), v.clone())).collect())
    };
    for (s, x, y) in both(&words(a), &words(b)) {
        let like = x.or(y).expect("a slot of one of the two");
        let (x, y) = (x.map(|x| (*x).clone()).or_else(|| as_in(&was, s, like)), y.map(|y| (*y).clone()).or_else(|| as_in(&now, s, like)));
        match (x, y) {
            (Some(x), Some(y)) => moved_fields(&format!("{tag} {s}"), &x, &y, out),
            (x, _) => out.push(only(&format!("{tag} {s}"), x.is_some())),
        }
    }
}

/// What moved of the stops on single words.
fn moved_within(a: &Value, b: &Value, out: &mut Vec<String>) {
    let of = |v: &Value| -> BTreeMap<String, Value> {
        let key = |s: &Value| s["at"].as_str().unwrap_or_default().split(':').map(|n| format!("{n:0>4}")).collect::<Vec<_>>().join(":");
        v["within"].as_array().into_iter().flatten().map(|s| (key(s), s.clone())).collect()
    };
    let (read_a, read_b) = (words(&a["marked"]), words(&b["marked"]));
    for (_, x, y) in both(&of(a), &of(b)) {
        let at = x.or(y).and_then(|v| v["at"].as_str()).unwrap_or_default();
        let tag = format!("stop {at}");
        let (Some(x), Some(y)) = (x, y) else {
            out.push(only(&tag, x.is_some()));
            continue;
        };
        moved_from(&tag, (&x["words"], vec![&read_a]), (&y["words"], vec![&read_b]), out);
        for (part, base, name) in [("waqf", "words", "waqf"), ("next", "", "then"), ("starts", "next", "then by")] {
            let (base_a, base_b) = (words(&x[base]), words(&y[base]));
            let (was, now) = (vec![&base_a, &read_a], vec![&base_b, &read_b]);
            if part == "next" {
                moved_from(&format!("{tag} {name}"), (&x[part], was), (&y[part], now), out);
                continue;
            }
            for (l, p, q) in both(&map(&x[part]), &map(&y[part])) {
                let tag = format!("{tag} {name} {l}");
                let error = |v: Option<&Value>| v.and_then(|v| v.get("error")).is_some();
                match (p, q) {
                    (Some(p), Some(q)) if error(Some(p)) || error(Some(q)) => moved_read(&tag, p, q, |v| v, out),
                    (Some(p), Some(q)) => moved_from(&tag, (p, was.clone()), (q, now.clone()), out),
                    _ => out.push(only(&tag, p.is_some())),
                }
            }
        }
    }
}

fn map(v: &Value) -> BTreeMap<String, Value> {
    v.as_object().map(|o| o.iter().map(|(k, v)| (k.clone(), v.clone())).collect()).unwrap_or_default()
}

fn moved_read(tag: &str, a: &Value, b: &Value, words: impl Fn(&Value) -> &Value, out: &mut Vec<String>) {
    if a.get("error").is_some() || b.get("error").is_some() {
        if a != b {
            let why = |v: &Value| v.get("error").map_or("read".into(), |e| short(Some(e)));
            out.push(format!("{tag}: {} → {}", why(a), why(b)));
        }
    } else {
        moved_words(tag, words(a), words(b), out);
    }
}

/// What moved between two captures of a row, word by word.
pub fn differences(a: &Value, b: &Value) -> Vec<String> {
    let mut out = vec![];
    moved_words("read", &a["marked"], &b["marked"], &mut out);
    moved_words("end", &a["at_end"], &b["at_end"], &mut out);
    if a["plain_sha"] != b["plain_sha"] && out.is_empty() {
        out.push("read without marks: moved where the read with marks did not".into());
    }
    for (k, x, y) in both(&map(&a["choices"]), &map(&b["choices"])).filter(|(_, x, y)| x != y) {
        out.push(format!("choices {k}: {} → {}", short(x), short(y)));
    }
    let list = |v: &Value, f: &dyn Fn(&Value) -> String| -> BTreeMap<String, Value> {
        v.as_array().into_iter().flatten().map(|c| (f(c), c.clone())).collect()
    };
    let choice = |c: &Value| short(Some(&c["choice"]));
    for (k, x, y) in both(&list(&a["switches"], &choice), &list(&b["switches"], &choice)) {
        let tag = format!("option {k}");
        match (x, y) {
            (Some(x), Some(y)) => moved_read(&tag, x, y, |v| &v["words"], &mut out),
            _ => out.push(only(&tag, x.is_some())),
        }
    }
    if out.is_empty() && a["candidates"] != b["candidates"] {
        out.push("the texts a word may have moved".into());
    }
    let ayah = |v: &Value| format!("{:03}", v["ayah"].as_u64().unwrap_or_default());
    for (n, x, y) in both(&list(&a["stops"], &ayah), &list(&b["stops"], &ayah)) {
        let tag = format!("stop {}", n.trim_start_matches('0'));
        let (Some(x), Some(y)) = (x, y) else {
            out.push(only(&tag, x.is_some()));
            continue;
        };
        moved_words(&tag, &x["words"], &y["words"], &mut out);
        for (l, x, y) in both(&map(&x["waqf"]), &map(&y["waqf"])) {
            let tag = format!("{tag} waqf {l}");
            match (x, y) {
                (Some(x), Some(y)) => moved_read(&tag, x, y, |v| v, &mut out),
                _ => out.push(only(&tag, x.is_some())),
            }
        }
    }
    // (the stop on an āyah's last word is among both: what its āyah's stop says of it is said once)
    let mut within = vec![];
    moved_within(a, b, &mut within);
    let plain = |l: &str| l.strip_prefix("stop ").and_then(|l| l.split_once(' ')).map(|l| l.1.to_owned());
    let said: BTreeSet<String> = out.iter().filter_map(|l| plain(l)).collect();
    out.extend(within.into_iter().filter(|l| plain(l).is_none_or(|l| !said.contains(&l))));
    out
}

/// The rows asked for: every rāwī where none is named, every sūrah where none is. A reading that is experimental has none:
/// the record is of readings that were accepted.
pub fn rows(ruwat: &[Rawi], surahs: &[u32]) -> Vec<Row> {
    let every: Vec<u32> = (1..=114).collect();
    let surahs = if surahs.is_empty() { &every } else { surahs };
    let ruwat: Vec<Rawi> = if ruwat.is_empty() { Rawi::all().collect() } else { ruwat.to_vec() };
    ruwat.iter().filter(|r| !r.experimental()).flat_map(|r| surahs.iter().map(move |s| (*r, *s))).collect()
}

pub fn files(root: &Path) -> (PathBuf, PathBuf) {
    (root.join("tests/recorded/model.json"), root.join("build/recorded"))
}
