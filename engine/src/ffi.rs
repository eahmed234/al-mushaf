//! The engine for another language: one function that takes a question as JSON and gives its answer as JSON
//! (`mushaf_model/api.py` is the Python side).
//!
//! `{"root": …, "spine": …, "call": "read", "rawi": "warsh", "ref": "2:5", …}` gives `{"ok": …}`, or `{"error": …}` where the
//! question has no answer. The engine of a root is loaded once.
use crate::api::{self, Mushaf};
use crate::data::Res;
use crate::layout;
use crate::madd_data;
use crate::madd_place;
use crate::rawi::Rawi;
use crate::shown;
use crate::slot::Slot;
use crate::span::{Chosen, Ref};
use crate::validate;
use foldhash::HashMap;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::BTreeSet;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex, OnceLock};

#[derive(Deserialize)]
struct Question {
    root: PathBuf,
    spine: PathBuf,
    call: String,
    #[serde(default)]
    rawi: Option<Rawi>,
    #[serde(default, rename = "ref")]
    at: Option<String>,
    #[serde(default)]
    slot: Option<Slot>,
    #[serde(default)]
    text: Option<String>,
    #[serde(default)]
    key: Option<String>,
    #[serde(default)]
    choice: Option<Chosen>,
    #[serde(default)]
    choices: Vec<Chosen>,
    #[serde(default)]
    stop: Option<bool>,
    #[serde(default)]
    marks: bool,
    #[serde(default)]
    rawm: bool,
    #[serde(default)]
    waqf: Option<String>,
    #[serde(default)]
    sura: Option<u32>,
    #[serde(default)]
    next: Option<u32>,
    #[serde(default)]
    check: Option<validate::Question>,
    #[serde(default)]
    madd: Option<madd_data::Question>,
    #[serde(default)]
    shown: Option<shown::Question>,
}

type Loaded<T> = Mutex<HashMap<(PathBuf, PathBuf), Arc<T>>>;

/// What `load` makes of a root, made once.
fn once<T>(loaded: &Loaded<T>, root: &Path, spine: &Path, load: fn(&Path, &Path) -> Res<T>) -> Res<Arc<T>> {
    let mut all = loaded.lock().unwrap_or_else(|e| e.into_inner());
    let key = (root.to_owned(), spine.to_owned());
    if let Some(m) = all.get(&key) {
        return Ok(m.clone());
    }
    let m = Arc::new(load(root, spine)?);
    all.insert(key, m.clone());
    Ok(m)
}
fn mushaf(root: &Path, spine: &Path) -> Res<Arc<Mushaf>> {
    static LOADED: OnceLock<Loaded<Mushaf>> = OnceLock::new();
    once(LOADED.get_or_init(Default::default), root, spine, Mushaf::load)
}
fn words(root: &Path, spine: &Path) -> Res<Arc<validate::Words>> {
    static LOADED: OnceLock<Loaded<validate::Words>> = OnceLock::new();
    once(LOADED.get_or_init(Default::default), root, spine, validate::Words::load)
}
fn places(root: &Path, spine: &Path) -> Res<Arc<Vec<api::Place>>> {
    static LOADED: OnceLock<Loaded<Vec<api::Place>>> = OnceLock::new();
    once(LOADED.get_or_init(Default::default), root, spine, |r, _| api::places(r))
}
fn badal_listed(root: &Path, spine: &Path) -> Res<Arc<BTreeSet<String>>> {
    static LOADED: OnceLock<Loaded<BTreeSet<String>>> = OnceLock::new();
    once(LOADED.get_or_init(Default::default), root, spine, |r, _| madd_place::badal_listed(r))
}
fn counts(root: &Path, spine: &Path) -> Res<Arc<Vec<layout::Count>>> {
    static LOADED: OnceLock<Loaded<Vec<layout::Count>>> = OnceLock::new();
    once(LOADED.get_or_init(Default::default), root, spine, |r, s| layout::counts(r, mushaf(r, s)?.e))
}

fn value(x: impl Serialize) -> Res<Value> {
    serde_json::to_value(x).map_err(|e| e.to_string())
}

fn answer(q: &str) -> Res<Value> {
    let q: Question = serde_json::from_str(q).map_err(|e| format!("not a question: {e}"))?;
    if q.call == "places" {
        return value(&*places(&q.root, &q.spine)?);
    }
    if q.call == "check" {
        let what = q.check.ok_or("check needs what is checked")?;
        return what.answer(words(&q.root, &q.spine).as_deref(), &q.root, &q.spine);
    }
    if q.call == "madd" {
        return q.madd.ok_or("madd needs what is asked")?.answer(&q.root, || badal_listed(&q.root, &q.spine));
    }
    if q.call == "shown" {
        return q.shown.ok_or("shown needs what is asked")?.answer(&q.root);
    }
    let m = mushaf(&q.root, &q.spine)?;
    let need = |what: &str| format!("{} needs {what}", q.call);
    let rawi = || q.rawi.ok_or_else(|| need("a rāwī"));
    let slot = || q.slot.ok_or_else(|| need("a slot"));
    let at = || Ref::parse(q.at.as_deref().ok_or_else(|| need("a reference"))?);
    let ways = |w: Vec<crate::joins::Way>| value(w.into_iter().collect::<indexmap::IndexMap<_, _>>());
    let none = Chosen::new();
    let choice = q.choice.as_ref().unwrap_or(&none);
    match q.call.as_str() {
        "read" => value(m.read(rawi()?, at()?, q.stop, choice, q.marks)?),
        "choices" => value(m.choices(rawi()?, at()?, q.stop)?),
        "span" => value(m.e.span(rawi()?, at()?, Some(false), &none)?.slots()),
        "switches" => {
            let got = m.switches(rawi()?, at()?, q.stop, &q.choices)?;
            let one = |x: Res<api::Texts>| match x {
                Ok(t) => value([("ok", t)].into_iter().collect::<HashMap<_, _>>()),
                Err(e) => value([("error", e)].into_iter().collect::<HashMap<_, _>>()),
            };
            Ok(Value::Array(got.into_iter().map(one).collect::<Res<_>>()?))
        }
        "candidates" => value(m.candidates(rawi()?, at()?, q.stop)?),
        "stop_word" => value(m.stop_word(rawi()?, at()?, q.stop)?),
        "stop_ways" => value(m.stop_ways(rawi()?, at()?, choice)?),
        "stop_results" => value(m.stop_results(rawi()?, at()?)?),
        "farsh_texts" => value(m.farsh_texts(rawi()?, slot()?)),
        "letters" => value(m.letters(rawi()?, at()?, q.stop, choice, q.rawm)?),
        "sites" => value(m.sites(rawi()?, at()?, q.stop)?),
        "unreadable" => value(crate::variants::unreadable(q.text.as_deref().ok_or_else(|| need("a text"))?)),
        "hafs_text" => value(m.e.d.hafs_text(slot()?)),
        "answer" => value(m.answer(rawi()?, q.key.as_deref().ok_or_else(|| need("a key"))?, q.slot)?),
        "refused_by" => value(m.refused_by(rawi()?, choice)?),
        "starts" => value(m.e.starts(rawi()?, slot()?)?),
        "resumes" => value(m.e.resumes(rawi()?, slot()?, q.waqf.as_deref())?),
        "numbering" => value(&counts(&q.root, &q.spine)?[rawi()?.index()]),
        "between" => ways(m.e.joins.between(rawi()?, q.sura.ok_or_else(|| need("a sūrah"))?, q.next)?),
        "basmalah" => {
            m.e.place(rawi()?, slot()?)?;
            ways(m.e.joins.basmalah(rawi()?, slot()?)?)
        }
        c => Err(format!("no call {c:?}")),
    }
}

/// The answer to a question, as JSON. It never panics: a fault of the engine is an answer too.
pub fn ask(q: &str) -> String {
    let got = std::panic::catch_unwind(|| answer(q)).unwrap_or_else(|p| {
        let what = p.downcast_ref::<String>().cloned().or_else(|| p.downcast_ref::<&str>().map(|s| s.to_string()));
        Err(format!("the engine failed: {}", what.unwrap_or_default()))
    });
    let (k, v) = match got {
        Ok(v) => ("ok", v),
        Err(e) => ("error", Value::String(e)),
    };
    serde_json::json!({ k: v }).to_string()
}

/// `question` is `len` bytes of UTF-8. The answer ends in a zero byte; give it back to `mushaf_free`.
///
/// # Safety
/// `question` must point to `len` bytes that nothing writes to during the call.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn mushaf_ask(question: *const u8, len: usize) -> *mut std::ffi::c_char {
    // SAFETY: the caller's promise, above.
    let q = unsafe { std::slice::from_raw_parts(question, len) };
    let a = std::str::from_utf8(q).map_or_else(|e| format!("{{\"error\":\"{e}\"}}"), ask);
    std::ffi::CString::new(a).expect("JSON has no zero byte").into_raw()
}

/// # Safety
/// `answer` must come from `mushaf_ask`, and be given back once.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn mushaf_free(answer: *mut std::ffi::c_char) {
    // SAFETY: the caller's promise, above.
    drop(unsafe { std::ffi::CString::from_raw(answer) });
}
