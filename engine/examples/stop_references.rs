//! The words the tests of the drawn stop signs read (`web/test`): every stop form the rules of a hamzah write (muradi
//! 185-233; every combination, every option, both orders) of every word read with a hamzah, alone and after a word
//! ending in each vowel and in a sākin.
//!
//! - `seat_small_reference.json`: those with a small wāw or yāʾ over a kept seat, or the tas-hīl dot below an alif.
//! - `waw_dot_reference.json`: those with the tas-hīl dot on a wāw.
//! - `stop_signs_reference.json`: those with a sign the word did not have, and the code points of those signs.
//!
//! The words with an imālah class are taken also as Ḥamzah's ruwāt read them at a stop: an eased hamzah with its
//! imālah. Writes the three files; run from `engine/`, with the built sources (`../sources`, or `MUSHAF_SOURCES`):
//!
//!     cargo run --release --example stop_references
use mushaf_engine::api::Mushaf;
use mushaf_engine::decode::decode;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::rules::waqf::{MadhhabOrder, Options, Scope, Stop, ZaidOrder, apply};
use mushaf_engine::rules::{Passage, Reader, Site, Stratum, run_stratum};
use mushaf_engine::seg::{Boundary, Seg, Tags, tag};
use mushaf_engine::slot::Slot;
use mushaf_engine::text::is_mark;
use mushaf_engine::vocab::Val;
use mushaf_engine::write::write;
use rayon::prelude::*;
use regex::Regex;
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::path::{Path, PathBuf};

const FILES: [&str; 3] = ["seat_small_reference.json", "waw_dot_reference.json", "stop_signs_reference.json"];
const HAMZAHS: &str = "ءأإؤئ\u{655}\u{654}";
const SIGNS: &str = "\u{6ec}\u{65c}\u{8f3}\u{6e7}\u{670}\u{652}";
/// A word ending in each vowel and one in a sākin, read joined to the word stopped on.
const BEFORE: [&str; 4] = ["2:283:15", "10:79:2", "18:96:15", "2:140:13"];
const EVERY: Options = Options {
    mixed: true,
    extra_length: true,
    tahqiq_sakin: true,
    next_letter_image: true,
    hadhf_kasr: true,
    rasm_letter: true,
    akhfash_tashil: true,
};

/// Every site at a rāwī's first value.
struct First<'a>(&'a Mushaf, Rawi, Slot);
impl Reader for First<'_> {
    fn value(&mut self, p: &Passage, s: &Site, i: usize) -> Result<Val, String> {
        Ok(self.0.e.st.resolve(self.1, s.key, self.2, p.words[i].tags())?.values[0])
    }
}

/// The word as a rāwī reads it at a stop, before its stop form.
fn stopped(m: &Mushaf, r: Rawi, at: usize) -> String {
    let mut p = Passage {
        words: vec![m.e.base[at].clone()],
        stops: vec![0],
        ras_ay: tag::RAS_AY_KUFI,
        ha_tanith: false,
        rasm: vec![],
        form: String::new(),
        join: vec![],
    };
    for st in Stratum::ALL.into_iter().filter(|s| *s != Stratum::F) {
        run_stratum(m.e, &mut p, st, &mut First(m, r, m.e.d.spine[at].slot)).unwrap();
    }
    write(&p.words[0], &p.words[0].end).unwrap()
}

/// Each letter with its marks, and where it begins.
fn letters(t: &[char]) -> Vec<(usize, &[char])> {
    let starts: Vec<usize> = (0..t.len()).filter(|i| *i == 0 || !is_mark(t[*i])).collect();
    let ends = starts.iter().skip(1).copied().chain([t.len()]);
    starts.iter().zip(ends).map(|(a, b)| (*a, &t[*a..b])).collect()
}

/// The code points of `form` that are signs a letter of `word` did not have (a letter with its marks unchanged keeps
/// its own).
fn added(word: &str, form: &str) -> BTreeSet<usize> {
    let (word, form): (Vec<char>, Vec<char>) = (word.chars().collect(), form.chars().collect());
    let mut have: HashMap<&[char], usize> = HashMap::new();
    letters(&word).into_iter().for_each(|(_, l)| *have.entry(l).or_default() += 1);
    let mut out = BTreeSet::new();
    for (at, l) in letters(&form) {
        match have.get_mut(l) {
            Some(n) if *n > 0 => *n -= 1,
            _ => out.extend((at..at + l.len()).filter(|i| SIGNS.contains(form[*i]))),
        }
    }
    out
}

/// The text of each of [`FILES`].
pub fn references(m: &Mushaf) -> [String; 3] {
    let hamzah = |t: &str| t.contains(|c| HAMZAHS.contains(c));
    let mut texts: BTreeSet<String> = m.e.d.spine.iter().map(|w| w.text.clone()).collect();
    texts.extend(m.e.d.farsh.values().flat_map(|f| &f.groups).map(|g| g.text.clone()));
    texts.retain(|t| hamzah(t));
    let imala = Tags::prefixed("imala");
    let at = |i: &usize| hamzah(&m.e.d.spine[*i].text) && m.e.base[*i].tags().has(imala);
    for i in (0..m.e.base.len()).filter(at) {
        texts.extend(["khalaf_an_hamzah", "khallad"].map(|r| stopped(m, Rawi::parse(r).unwrap(), i)));
    }

    let word = |s: &str| decode(m.e.d.text(Slot::parse(s).unwrap()).unwrap()).unwrap().segs;
    let before = BEFORE.map(word);
    let before: Vec<Option<&[Seg]>> = [None].into_iter().chain(before.iter().map(|w| Some(&w[..]))).collect();
    // each form of each word, and its new signs
    let forms = texts.par_iter().filter_map(|t| Some((t, decode(t).ok()?.segs))).flat_map_iter(|(t, w)| {
        let mut out = BTreeMap::new();
        for scope in [Scope::Final, Scope::All] {
            for prev in &before {
                for order in [ZaidOrder::TakhfifFirst, ZaidOrder::TahqiqFirst] {
                    let stop = Stop { table: &m.e.waqf, scope, prev: *prev, wasl_after: false, order, madhhabs: MadhhabOrder::QiyasFirst };
                    for c in stop.combos(&w, EVERY).unwrap_or_default() {
                        let f = write(&apply(&w, &c), &Boundary::default()).unwrap();
                        out.entry(f).or_insert_with_key(|f| added(t, f));
                    }
                }
            }
        }
        out
    });
    let mut all: BTreeMap<String, BTreeSet<usize>> = BTreeMap::new();
    for (f, signs) in forms.collect::<Vec<_>>() {
        all.entry(f).or_default().extend(signs);
    }

    let string = |f: &String| serde_json::to_string(f).unwrap();
    let list = |rows: Vec<String>| format!("[\n{}\n]\n", rows.join(",\n"));
    let marks = "[\u{64b}-\u{652}\u{6e1}\u{653}]*";
    let having = |sign: String| {
        let sign = Regex::new(&sign).unwrap();
        list(all.keys().filter(|f| sign.is_match(f)).map(string).collect())
    };
    let signs = all.iter().filter(|(_, at)| !at.is_empty()).map(|(f, at)| {
        let at: Vec<String> = at.iter().map(|i| i.to_string()).collect();
        format!("[{}, [{}]]", string(f), at.join(", "))
    });
    [
        having(format!("[ىوا]{marks}[\u{8f3}\u{6e7}]|ا\u{65c}")),
        having(format!("و{marks}\u{6ec}")),
        list(signs.collect()),
    ]
}

/// The files, and the engine of the data beside this crate.
pub fn files() -> [PathBuf; 3] {
    FILES.map(|f| Path::new("../web/test").join(f))
}
pub fn engine() -> Mushaf {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap()
}

#[allow(dead_code)]
fn main() {
    for (file, text) in files().iter().zip(references(&engine())) {
        std::fs::write(file, &text).unwrap();
        println!("{} words in {}", text.lines().count() - 2, file.display());
    }
}
