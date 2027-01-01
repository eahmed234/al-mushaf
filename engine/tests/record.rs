//! The record of the readings (`tests/recorded/model.json`) and what holds it: a planted edit of the data moves the rows
//! of the rāwī it is about and names his words, a row the record lacks or another format is not accepted, and `take`
//! writes a moved row only when told to. Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::recorded::{Record, Row, differences};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};
use std::process::Command;

fn sources() -> PathBuf {
    let s = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    std::path::absolute(s).unwrap()
}

/// A folder of the test's own, empty at the start and gone at the end.
struct Root(PathBuf);
impl Root {
    fn new(name: &str) -> Root {
        let d = std::env::temp_dir().join(format!("mushaf-record-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(d.join("tests/recorded")).unwrap();
        Root(d)
    }
    /// With a copy of the repository's data.
    fn with_data(name: &str) -> Root {
        let r = Root::new(name);
        copy(Path::new("../data"), &r.0.join("data"));
        r
    }
    fn record(&self) -> PathBuf {
        self.0.join("tests/recorded/model.json")
    }
    fn open(&self) -> Record {
        Record::load(self.record(), self.0.join("build/recorded")).unwrap()
    }
}
impl Drop for Root {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn copy(from: &Path, to: &Path) {
    std::fs::create_dir_all(to).unwrap();
    for f in std::fs::read_dir(from).unwrap() {
        let f = f.unwrap();
        if f.path().is_dir() {
            copy(&f.path(), &to.join(f.file_name()));
        } else {
            std::fs::copy(f.path(), to.join(f.file_name())).unwrap();
        }
    }
}

fn row(rawi: &str, surah: u32) -> Row {
    (Rawi::parse(rawi).unwrap(), surah)
}

fn load(root: &Path) -> Mushaf {
    Mushaf::load(root, &sources().join("spine/hafs.jsonl")).unwrap()
}

#[test]
fn the_record_has_every_row_one_a_line() {
    let text = std::fs::read_to_string("../tests/recorded/model.json").unwrap();
    let file: Value = serde_json::from_str(&text).unwrap();
    assert_eq!(file["format"], 2);
    let rows = file["rows"].as_object().unwrap();
    assert_eq!(rows.len(), 20 * 114);
    assert!(Rawi::twenty().all(|r| (1..=114).all(|s| rows.contains_key(&format!("{}:{s}", r.name())))));
    let hash = |h: &Value| {
        h.as_str()
            .is_some_and(|h| h.len() == 16 && h.bytes().all(|b| b.is_ascii_hexdigit()))
    };
    assert!(
        rows.values()
            .all(|v| v.as_array().is_some_and(|a| a.len() == 3 && a.iter().all(hash)))
    );
    assert_eq!(
        text.lines()
            .filter(|l| l.starts_with('"') && l.contains("\": [\""))
            .count(),
        rows.len()
    );
}

/// The broken input: qalun's two values of the detached madd in the other order, so that his default is the other one.
#[test]
fn a_planted_edit_moves_the_rows_of_its_reader_and_names_the_words() {
    let root = Root::with_data("edit");
    let rows = [row("qalun", 108), row("bazzi", 108)];
    let m = load(&root.0);
    let mut record = root.open();
    let as_it_is = record.read(m.e, &rows, true).unwrap();
    record.take(&as_it_is).unwrap();
    assert!(
        root.open()
            .read(m.e, &rows, false)
            .unwrap()
            .iter()
            .all(|n| n.as_recorded())
    );

    let file = root.0.join("data/statements/munfasil.yaml");
    let text = std::fs::read_to_string(&file).unwrap();
    let planted = text.replacen("qalun: [qasr, tawassut]", "qalun: [tawassut, qasr]", 1);
    assert_ne!(text, planted);
    std::fs::write(&file, planted).unwrap();
    let now = root.open().read(load(&root.0).e, &rows, false).unwrap();
    let of = |r: &str| now.iter().find(|n| n.row == row(r, 108)).unwrap();
    assert!(of("bazzi").as_recorded());
    assert!(
        of("qalun").moved.as_ref().unwrap().contains(&"default"),
        "{:?}",
        of("qalun").moved
    );
    let words = of("qalun").words.as_ref().unwrap();
    assert!(words.iter().any(|w| w.starts_with("read 108:1:1 ")), "{words:?}");
}

/// The broken input: the other of two ways first at a stop on the one word of the sūrah that has both (112:4:4, inside its
/// āyah). Nothing read on moves, and no āyah's end.
#[test]
fn a_stop_inside_an_ayah_moves_its_row_and_names_the_word() {
    let root = Root::with_data("inside");
    let rows = [row("khallad", 112), row("hafs", 112)];
    let mut record = root.open();
    let as_it_is = record.read(load(&root.0).e, &rows, true).unwrap();
    record.take(&as_it_is).unwrap();

    let file = root.0.join("data/statements/fixed.yaml");
    let text = std::fs::read_to_string(&file).unwrap();
    let planted = text.replacen("default: [qiyas_first]", "default: [rasm_first]", 1);
    assert_ne!(text, planted);
    std::fs::write(&file, planted).unwrap();
    let now = root.open().read(load(&root.0).e, &rows, false).unwrap();
    let of = |r: &str| now.iter().find(|n| n.row == row(r, 112)).unwrap();
    assert!(of("hafs").as_recorded());
    assert_eq!(of("khallad").moved.as_deref(), Some(&["stops"][..]));
    let words = of("khallad").words.as_ref().unwrap();
    assert!(words.iter().all(|w| w.starts_with("stop 112:4:4 ")), "{words:?}");
    assert!(words.iter().any(|w| w.starts_with("stop 112:4:4 112:4:4 text: ")), "{words:?}");
}

#[test]
fn a_row_the_record_lacks_is_not_as_recorded() {
    let root = Root::with_data("lacks");
    let now = root.open().read(load(&root.0).e, &[row("hafs", 108)], false).unwrap();
    assert!(now[0].moved.is_none() && !now[0].as_recorded());
}

#[test]
fn a_record_of_another_format_is_refused() {
    let root = Root::new("format");
    std::fs::write(root.record(), r#"{"format": 1, "rows": {}}"#).unwrap();
    let refused = Record::load(root.record(), root.0.join("kept")).err().unwrap();
    assert!(refused.contains("format 1"), "{refused}");
}

#[test]
fn take_writes_a_moved_row_only_when_it_is_accepted() {
    let root = Root::with_data("take");
    let wrong = "0000000000000000";
    let text = format!(
        "{{\"format\": 2, \"about\": \"\", \"rows\": {{\n\"hafs:108\": [\"{wrong}\", \"{wrong}\", \"{wrong}\"]\n}}}}\n"
    );
    std::fs::write(root.record(), &text).unwrap();
    let run = |args: &[&str]| {
        let out = Command::new(env!("CARGO_BIN_EXE_mushaf"))
            .args(args)
            .args(["hafs", "--surah", "108"])
            .arg("--root")
            .arg(&root.0)
            .arg("--sources")
            .arg(sources())
            .output()
            .unwrap();
        (out.status.code(), String::from_utf8(out.stdout).unwrap())
    };
    let (code, said) = run(&["record", "check"]);
    assert_eq!(code, Some(1), "{said}");
    assert!(said.contains("hafs 108: default, options, stops moved"), "{said}");

    // with the audit of the same reading, which is sound: the status is the record's
    let (code, said) = run(&["record", "check", "--audit"]);
    assert_eq!(code, Some(1), "{said}");
    assert!(said.contains("hafs 108: default, options, stops moved") && said.contains("1 rows audited: 0 contradictions"), "{said}");

    let (code, said) = run(&["record", "take"]);
    assert_eq!(code, Some(1), "{said}");
    assert!(said.contains("nothing written"), "{said}");
    assert_eq!(std::fs::read_to_string(root.record()).unwrap(), text);

    let (code, said) = run(&["record", "take", "--accept"]);
    assert_eq!(code, Some(0), "{said}");
    assert!(!std::fs::read_to_string(root.record()).unwrap().contains(wrong));
    assert_eq!(run(&["record", "check"]).0, Some(0));
}

#[test]
fn the_words_that_moved_are_named_by_the_stop_and_its_label() {
    let capture = |at_stop: &str, at_waqf: &str| {
        let word = |t: &str| json!([{"slot": "1:1:1", "text": t}]);
        json!({"marked": [], "at_end": [], "plain_sha": "", "choices": {}, "switches": [], "candidates": {},
               "stops": [{"ayah": 1, "words": word(at_stop), "waqf": {"rawm": word(at_waqf)}}]})
    };
    assert_eq!(
        differences(&capture("a", "c"), &capture("a", "c")),
        Vec::<String>::new()
    );
    assert_eq!(
        differences(&capture("a", "c"), &capture("b", "d")),
        ["stop 1 1:1:1 text: a → b", "stop 1 waqf rawm 1:1:1 text: c → d"]
    );
}

/// A word is kept of a stop only where the stop redraws it: one that joins or leaves is held against what it is without.
#[test]
fn the_words_a_stop_redraws_are_named_by_the_word_stopped_on() {
    let word = |t: &str, rules: &[&str]| json!({"text": t, "rules": rules});
    let read = |s: &str, t: &str| json!({"slot": s, "text": t, "rules": ["x"], "stop": false, "waqf": null});
    let capture = |within: Value| {
        json!({"marked": [read("1:1:1", "a"), read("1:1:2", "b"), read("1:1:3", "c")], "at_end": [], "plain_sha": "",
               "choices": {}, "switches": [], "candidates": {}, "stops": [], "within": [within]})
    };
    let was = capture(json!({"at": "1:1:2", "words": {"1:1:2": word("b", &["x", "y"])}, "waqf": {"naql": {}, "sakt": {}}}));
    let now = capture(json!({"at": "1:1:2", "words": {"1:1:2": word("b", &["x", "z"])},
        "waqf": {"naql": {"1:1:1": word("aa", &["x"])}, "sakt": {"error": "refused"}},
        "next": {"1:1:3": word("cc", &["x"])}, "starts": {"ibdal": {"1:1:3": word("d", &["x"])}}}));
    assert_eq!(differences(&was, &was), Vec::<String>::new());
    assert_eq!(
        differences(&was, &now),
        [
            "stop 1:1:2 1:1:2 rules: [\"y\"] → [\"z\"]",
            "stop 1:1:2 waqf naql 1:1:1 text: a → aa",
            "stop 1:1:2 waqf sakt: read → refused",
            "stop 1:1:2 then 1:1:3 text: c → cc",
            "stop 1:1:2 then by ibdal: only after",
        ]
    );
}
