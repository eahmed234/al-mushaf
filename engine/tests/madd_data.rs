//! The madd data of a build held to its packs by `mushaf madd check`, on packs of made-up words: every layout and every rāwī is
//! asked of, and a fault in any layout fails the command. What a bundle holds, and each fault the check knows, is held on
//! real pages by tests/test_madd_data.py. Needs no built source.
use mushaf_engine::layout::LAYOUTS;
use mushaf_engine::madd_data::MaddData;
use mushaf_engine::rawi::Rawi;
use serde_json::json;
use std::path::{Path, PathBuf};
use std::process::Command;

/// A folder of a test's own.
fn folder(name: &str) -> PathBuf {
    let d = Path::new(env!("CARGO_TARGET_TMPDIR")).join(format!("madd_{name}"));
    let _ = std::fs::remove_dir_all(&d);
    d
}
fn dir(out: &Path, layout: &str) -> PathBuf {
    if layout == LAYOUTS[0] { out.into() } else { out.join(layout) }
}
fn data(out: &Path, layout: &str) -> MaddData {
    let d = dir(out, layout);
    MaddData::new(Path::new(".."), &d.join("pack"), &d.join("madd_data"), layout).unwrap()
}
/// A pack of one page for each rāwī: a letter with fatḥah, an alif with a maddah and a hamzah, and its rule.
fn packs(out: &Path, layout: &str, ruwat: &[Rawi]) {
    let packs = dir(out, layout).join("pack").join(layout);
    let mut bundles = serde_json::Map::new();
    for r in ruwat {
        let rule = json!({"cat": "muttasil", "wajh": "ishba"});
        let word = json!({"t": "word", "slot": "1:1:1", "text": "\u{628}\u{64e}\u{627}\u{653}\u{621}", "rules": [rule]});
        let page = json!({"view": {"lines": [{"items": [word]}]}, "var": {}, "keys": []});
        let f = packs.join(r.name()).join("p001-008.json");
        std::fs::create_dir_all(f.parent().unwrap()).unwrap();
        std::fs::write(f, json!({"layout": layout, "pages": {"1": page}}).to_string()).unwrap();
        bundles.insert(format!("{}/p001-008", r.name()), json!({}));
    }
    std::fs::write(packs.join("index.json"), json!({"schema": 5, "bundles": bundles}).to_string()).unwrap();
}
/// The command's exit code and what it printed.
fn check(out: &Path, more: &[&str]) -> (i32, String) {
    let run = Command::new(env!("CARGO_BIN_EXE_mushaf")).args(["madd", "check", "--root", "..", "--out"]).arg(out).args(more).output().unwrap();
    (run.status.code().unwrap(), String::from_utf8([run.stdout, run.stderr].concat()).unwrap())
}

#[test]
fn every_layout_and_every_rawi_is_asked_of() {
    let (out, all) = (folder("all"), Rawi::all().collect::<Vec<_>>());
    for l in LAYOUTS {
        packs(&out, l, &all);
        data(&out, l).build(&all).unwrap();
    }
    let line = |l: &str, n: usize| format!("{l}: madd: {n} pages placed again, 0 problems\n");
    assert_eq!(check(&out, &[]), (0, LAYOUTS.map(|l| line(l, all.len())).concat()));
    assert_eq!(check(&out, &["--layout", LAYOUTS[1]]), (0, line(LAYOUTS[1], all.len())));
    assert_eq!(check(&out, &["warsh"]), (0, LAYOUTS.map(|l| line(l, 1)).concat()));
    assert_eq!(check(&out, &["--layout", "madinah16"]).0, 2);
    // a fault of any layout: the command fails, and says each
    for l in LAYOUTS {
        let f = dir(&out, l).join("madd_data").join(l).join("idris/p001-008.json");
        let right = std::fs::read_to_string(&f).unwrap();
        assert!(right.contains("\"cp\":[2,4]"), "{right}");
        std::fs::write(&f, right.replace("[2,4]", "[0,2]")).unwrap();
        let (code, said) = check(&out, &[]);
        assert_eq!(code, 1, "{said}");
        assert!(LAYOUTS.iter().all(|l| said.contains(&format!("{l}: madd: {} pages", all.len()))), "{said}");
        assert!(said.contains("idris/p001-008 page 1: the places are not those the pack page gives"), "{said}");
        std::fs::write(&f, right).unwrap();
    }
}

#[test]
fn a_build_of_some_ruwat_keeps_the_others() {
    let (out, l) = (folder("some"), LAYOUTS[0]);
    let [warsh, hafs] = ["warsh", "hafs"].map(|r| Rawi::parse(r).unwrap());
    packs(&out, l, &[warsh, hafs]);
    let d = data(&out, l);
    d.build(&[warsh, hafs]).unwrap();
    d.build(&[warsh]).unwrap();
    assert_eq!(d.problems(&[warsh, hafs], &[warsh, hafs]).unwrap(), (vec![], 2));
    assert_eq!(check(&out, &["--layout", l, "warsh"]).0, 0);
    // not the twenty: the whole check says so
    let (code, said) = check(&out, &["--layout", l]);
    assert!(code == 2 && said.contains("no pack bundles of qalun"), "{said}");
    // a rāwī the packs no longer have is taken out
    packs(&out, l, &[warsh]);
    d.build(&[warsh]).unwrap();
    assert_eq!(d.problems(&[warsh], &[warsh]).unwrap(), (vec![], 1));
    assert!(!out.join("madd_data").join(l).join("hafs/p001-008.json").exists());
}
