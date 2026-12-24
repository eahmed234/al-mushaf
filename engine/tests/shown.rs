//! What a build shows a reader a verse for (`shown.rs`), read from a build of one made-up word: each kind of ruling and rule is
//! found, a rule that only another choice shows among them, and one that is taken out of the build is not. Needs no built source.
use mushaf_engine::shown::shown;
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

fn build(name: &str, options: &Value, page: &Value, stop: &Value) -> PathBuf {
    let d = Path::new(env!("CARGO_TARGET_TMPDIR")).join(format!("shown_{name}"));
    let _ = std::fs::remove_dir_all(&d);
    let write = |f: &str, v: Value| {
        let f = d.join(f);
        std::fs::create_dir_all(f.parent().unwrap()).unwrap();
        std::fs::write(f, v.to_string()).unwrap();
    };
    write("pack/options/warsh.json", options.clone());
    write("pack/madinah15/warsh/p001-008.json", json!({"pages": {"1": page}}));
    let said = json!({"cites": ["wafi 1"]});
    let ways = json!([[[], [], null, ["wafi 2"]], [[], [], "why", ["wafi 3"]]]);
    write("stop/madinah15/warsh/p001-008.json", json!({"ends": {"sakin": said}, "ways": ways, "pages": {"1": {"stops": {"1:1:1": stop}}}}));
    d
}
/// `rule wajh words`, a line each, of the rulings and of the words' rules.
fn lines(build: &Path) -> [Vec<String>; 2] {
    let v = serde_json::to_value(shown(build).unwrap()).unwrap();
    ["rulings", "words"].map(|k| {
        let rows = v[k].as_array().unwrap().iter();
        rows.map(|r| format!("{} {} {}", r[0].as_str().unwrap(), r[1].as_str().unwrap(), r[2])).collect()
    })
}

#[test]
fn every_kind_is_found() {
    let wajh = |w: &str| json!({"wajh": w, "cites": ["wafi 1"]});
    let key = |kind: &str, key: &str| json!({"kind": kind, "key": key, "wujuh": [wajh("a")]});
    let options = json!({"keys": [key("u", "madd"), key("u", "own@1:1:2"), key("farsh", "farsh:1:1:1")],
        "relations": {"rows": [{"id": "row_1_2", "cite": ["wafi 1"]}]}});
    let word = |wajh: &str| json!({"t": "word", "slot": "1:1:1", "rules": [{"cat": "madd", "wajh": wajh}]});
    let page = json!({"view": {"lines": [{"n": 1}, {"items": [word("a")]}]}, "var": {"1:1:1": [[0], {"1": word("b")}]}});
    let stop = json!({"f": [["naql", ["wafi 1"], null], ["tahqiq", ["wafi 1"], null], ["x+y", ["wafi 1"], null], ["bare", [], null]],
        "n": [["way", ["wafi 1"], {"1:1:1": 0, "1:1:2": 1}]], "r": [null, ["1:1:1", null, ["wafi 1"]]],
        "o": ["opt@1:1:1", [["a", ["wafi 1"], {}]]], "e": "sakin", "w": [1, null]});
    let d = build("all", &options, &page, &stop);
    let [rulings, words] = lines(&d);
    // (naql against taḥqīq, but not in every form; a form of two rules names neither; one with no page is not shown)
    assert_eq!(rulings, ["madd a [null]", "own a [\"1:1:2\"]", "rel:row  [null]", "form:naql_tahqiq  [null]", "form:tahqiq_naql  [null]",
        "start:way  [null]", "resume:  [null]", "stopopt:opt a [null]", "ways:plain  [null]", "ways:why  [null]", "ends:sakin  [null]"]);
    assert_eq!(words, ["ends:sakin  [\"1:1:1\"]", "form:naql_tahqiq  [\"1:1:1\"]", "form:tahqiq_naql  [\"1:1:1\"]", "form:x  [\"1:1:1\"]",
        "form:y  [\"1:1:1\"]", "madd a [\"1:1:1\"]", "madd b [\"1:1:1\"]", "start:way  [\"1:1:2\"]", "stopopt:opt a [\"1:1:1\"]", "ways:why  [\"1:1:1\"]"]);

    // a rule taken out of the build is not said to be in it
    let page = json!({"view": {"lines": [{"items": [word("a")]}]}, "var": {}});
    let [_, words] = lines(&build("less", &options, &page, &json!({"f": []})));
    assert_eq!(words, ["madd a [\"1:1:1\"]"]);
}

#[test]
fn nothing_built_shows_nothing() {
    assert_eq!(lines(Path::new("no such folder")), [vec![], vec![] as Vec<String>]);
}
