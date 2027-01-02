//! The madd data of a build held to its packs by `mushaf madd check`, on packs of made-up words: every layout and every rāwī is
//! asked of, and a fault in any layout fails the command. What a bundle holds, and each fault the check knows, is held on
//! real pages by tests/test_madd_data.py. Needs no built source.
use mushaf_engine::layout::LAYOUTS;
use mushaf_engine::madd_data::MaddData;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::stops::view_hash;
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
    MaddData::new(Path::new(".."), &d.join("pack"), Some(&d.join("stop")), &d.join("madd_data"), layout).unwrap()
}
/// A letter with fatḥah and an alif with a maddah: the word of the packs with its hamzah read as the alif.
const IBDAL: &str = "\u{628}\u{64e}\u{627}\u{653}";
/// A pack of one page for each rāwī: a letter with fatḥah, an alif with a maddah and a hamzah, and its rule. Its stop data: these
/// forms of the stop on the word, each a name and the text, with no rules.
fn packs(out: &Path, layout: &str, ruwat: &[Rawi], forms: &[(&str, &str)]) {
    packs_of(out, layout, ruwat, ("muttasil", "ishba"), forms);
}
/// The same, with this rule (its kind and its reading) in place of the muttaṣil.
fn packs_of(out: &Path, layout: &str, ruwat: &[Rawi], (cat, wajh): (&str, &str), forms: &[(&str, &str)]) {
    let packs = dir(out, layout).join("pack").join(layout);
    let mut bundles = serde_json::Map::new();
    for r in ruwat {
        let rule = json!({"cat": cat, "wajh": wajh});
        let word = json!({"t": "word", "slot": "1:1:1", "text": "\u{628}\u{64e}\u{627}\u{653}\u{621}", "rules": [rule]});
        let page = json!({"view": {"lines": [{"items": [word]}]}, "var": {}, "keys": []});
        let f = packs.join(r.name()).join("p001-008.json");
        std::fs::create_dir_all(f.parent().unwrap()).unwrap();
        std::fs::write(f, json!({"layout": layout, "pages": {"1": &page}}).to_string()).unwrap();
        // (an item is listed once)
        let drawn = |f: &(&str, &str)| json!([f.0, [], {"1:1:1": forms.iter().position(|g| g.1 == f.1)}]);
        let stop = json!({"f": forms.iter().map(drawn).collect::<Vec<_>>()});
        let stops = if forms.is_empty() { json!({}) } else { json!({"1:1:1": stop}) };
        let items: Vec<_> = forms.iter().map(|f| json!({"text": f.1, "rules": null})).collect();
        let stop = json!({
            "schema": 1, "rawi": r.name(), "layout": layout, "bundle": "p001-008", "pack": 5, "labels": {}, "rule_names": {},
            "ends": {}, "ways": [], "way_labels": {"ends": {}, "lengths": {}}, "why": {}, "items": items, "keys": [],
            "pages": {"1": {"base": view_hash(&page["view"]).unwrap(), "stops": stops}},
        });
        let f = dir(out, layout).join("stop").join(layout).join(r.name()).join("p001-008.json");
        std::fs::create_dir_all(f.parent().unwrap()).unwrap();
        std::fs::write(f, stop.to_string()).unwrap();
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
        packs(&out, l, &all, &[]);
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
    packs(&out, l, &[warsh, hafs], &[]);
    let d = data(&out, l);
    d.build(&[warsh, hafs]).unwrap();
    d.build(&[warsh]).unwrap();
    assert_eq!(d.problems(&[warsh, hafs], &[warsh, hafs]).unwrap(), (vec![], 2));
    assert_eq!(check(&out, &["--layout", l, "warsh"]).0, 0);
    // not the twenty: the whole check says so
    let (code, said) = check(&out, &["--layout", l]);
    assert!(code == 2 && said.contains("no pack bundles of qalun"), "{said}");
    // a rāwī the packs no longer have is taken out
    packs(&out, l, &[warsh], &[]);
    d.build(&[warsh]).unwrap();
    assert_eq!(d.problems(&[warsh], &[warsh]).unwrap(), (vec![], 1));
    assert!(!out.join("madd_data").join(l).join("hafs/p001-008.json").exists());
}

/// The texts a stop writes have rows of their own: a length the form's name says, unless another form writes the same text with
/// another length. One nothing gives a length is a fault, and so is stop data that is missing or of another page.
#[test]
fn a_stop_has_its_own_rows() {
    let (out, l) = (folder("stops"), LAYOUTS[0]);
    let khallad = Rawi::parse("khallad").unwrap();
    let rows = |forms: &[(&str, &str)]| {
        packs(&out, l, &[khallad], forms);
        let d = data(&out, l);
        d.build(&[khallad]).unwrap();
        let f = std::fs::read_to_string(out.join("madd_data").join(l).join("khallad/p001-008.json")).unwrap();
        let f: serde_json::Value = serde_json::from_str(&f).unwrap();
        (f["pages"]["1"]["places"]["1:1:1"][IBDAL].clone(), d.problems(&[khallad], &[khallad]).unwrap().0)
    };
    let row = json!([{"i": null, "cat": "muttasil", "wajh": "ishba", "cp": [2, 4]}]);
    assert_eq!(rows(&[("ibdal_madd", IBDAL)]), (row, vec![]));
    assert_eq!(rows(&[("ibdal_madd", IBDAL), ("ibdal_tawassut", IBDAL)]), (json!([]), vec![]));
    assert!(matches!(&rows(&[("ibdal", IBDAL)]).1[..], [f] if f.contains("stopped on (ibdal): a maddah with no length")));
    let f = out.join("stop").join(l).join("khallad/p001-008.json");
    let right = std::fs::read_to_string(&f).unwrap();
    std::fs::write(&f, right.replace("\"base\":\"", "\"base\":\"0")).unwrap();
    assert!(data(&out, l).build(&[khallad]).is_err_and(|e| e.contains("another view")));
    std::fs::remove_file(&f).unwrap();
    assert!(data(&out, l).build(&[khallad]).is_err());
}

/// A rule that says a length is of a kind with a sign, or the reader chooses a length and sees nothing of it: one of another
/// kind is a fault of the page. The length before a merged letter is of one with a sign.
#[test]
fn a_length_of_a_kind_with_no_sign_is_a_fault() {
    let (out, l) = (folder("signless"), LAYOUTS[0]);
    let susi = Rawi::parse("susi").unwrap();
    let said = |cat: &str, wajh: &str| {
        packs_of(&out, l, &[susi], (cat, wajh), &[]);
        let d = data(&out, l);
        d.build(&[susi]).unwrap();
        d.problems(&[susi], &[susi]).unwrap().0.join("\n")
    };
    assert!(said("kabir_damm", "qasr+idgham_ishmam").contains("1:1:1 kabir_damm qasr+idgham_ishmam: a length of a kind with no sign"));
    assert!(!said("kabir_damm", "idgham_ishmam").contains("no sign"));
    assert_eq!(said("kabir_madd", "ishba"), "");
}
