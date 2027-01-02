//! `mushaf who`, `explain` and `export` say what the engine reads, and all of it: each is held to the engine's own words, and each
//! check is shown to catch what is left out or said twice. Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use crate::M;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::shahid::{Shahid, Shawahid};
use mushaf_engine::shown::form_rules;
use mushaf_engine::slot::Slot;
use mushaf_engine::span::{Chosen, Ref};
use mushaf_engine::tell::{self, Explanation, Place, Reading, WhoWord};
use serde_json::Value;
use std::path::Path;
use std::sync::LazyLock;

static SHAWAHID: LazyLock<Shawahid> = LazyLock::new(|| Shawahid::load(Path::new("../data/shawahid")).unwrap());

fn rawi(s: &str) -> Rawi {
    Rawi::parse(s).unwrap()
}
fn place(s: &str) -> Place {
    Place::parse(&M, s).unwrap()
}
fn of(ks: &[(&str, &str)]) -> Chosen {
    ks.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect()
}

/// What of the groups is not the engine's own reading, or is left out of it.
fn untrue(words: &[WhoWord]) -> Vec<String> {
    let mut out: Vec<String> = words.iter().flat_map(|w| w.problems()).collect();
    for r in Rawi::twenty() {
        let read = M.read(r, Ref::sura(words[0].slot.surah()), Some(false), &Chosen::new(), false).unwrap();
        for w in words {
            let his = read.iter().find(|x| x.slot == w.slot).and_then(|x| x.text.clone());
            if !w.groups.iter().any(|g| g.ruwat.contains(&r) && g.text == his) {
                out.push(format!("{}: {} reads {his:?}", w.slot, r.name()));
            }
        }
    }
    out
}

#[test]
fn who_has_each_of_the_twenty_once() {
    // (a word some add, one some drop, and one whose first letter the farsh of the word before it doubles)
    for at in ["9:100:17a", "57:24:10", "83:14:3"] {
        assert_eq!(untrue(&tell::who(&M, place(at)).unwrap()), [""; 0]);
    }
    let good = tell::who(&M, place("83:14:3")).unwrap();
    let broken = |f: &dyn Fn(&mut WhoWord)| {
        let mut w = good.clone();
        f(&mut w[0]);
        untrue(&w).len()
    };
    // broken input: a rāwī in no group, in two, in the group of another text, and a group with no line to say why
    assert!(good[0].groups.len() > 1);
    assert!(broken(&|w| {
        w.groups[0].ruwat.remove(0);
    }) > 0);
    assert!(broken(&|w| {
        let r = w.groups[0].ruwat[0];
        w.groups[1].ruwat.push(r)
    }) > 0);
    assert!(broken(&|w| {
        let r = w.groups[0].ruwat.remove(0);
        w.groups[1].ruwat.push(r)
    }) > 0);
    assert!(broken(&|w| w.groups[1].lines.clear()) > 0);
}

/// What the engine has on the words and the explanation does not: a rule, a mark of a neighbour's rule, a choice of the passage.
fn left_out(x: &Explanation, at: Ref, slots: &[&str]) -> Vec<String> {
    let mut out = vec![];
    let slots: Vec<Slot> = slots.iter().map(|s| Slot::parse(s).unwrap()).collect();
    let read = M.read(x.rawi, Ref::sura(slots[0].surah()), Some(false), &x.choice, true).unwrap();
    for w in &read {
        for r in &w.rules {
            let marked = r.at.iter().map(|m| m.slot);
            for s in slots.iter().filter(|s| **s == w.slot || marked.clone().any(|m| m == **s)) {
                let same = |l: &tell::Told| (l.line.on, l.line.category.as_str(), l.line.value.as_str()) == (w.slot, r.cat, r.chosen);
                if !x.words.iter().any(|e| e.slot == *s && e.rules.iter().any(same)) {
                    out.push(format!("{s}: {} = {} on {}", r.cat, r.chosen, w.slot));
                }
            }
        }
    }
    for (s, k) in M.sites(x.rawi, at, Some(false)).unwrap() {
        let choices = M.choices(x.rawi, at, Some(false)).unwrap();
        let several = choices.get(&k).is_some_and(|v| v.len() > 1);
        if several && slots.contains(&s) && !x.words.iter().any(|e| e.slot == s && e.choices.contains_key(&k)) {
            out.push(format!("{s}: the choice {k}"));
        }
    }
    out
}

#[test]
fn explain_leaves_no_rule_out() {
    let words = ["2:14:4", "2:14:6", "2:14:8", "2:14:9", "2:14:13"];
    let good = tell::explain(&M, &SHAWAHID, rawi("warsh"), place("2:14"), &Chosen::new()).unwrap();
    let at = Ref::parse("2:14").unwrap();
    assert_eq!(left_out(&good, at, &words), [""; 0]);
    // broken input: each rule line in turn, and each choice
    for i in (0..good.words.len()).filter(|i| words.contains(&good.words[*i].slot.to_string().as_str())) {
        for k in 0..good.words[i].rules.len() {
            let mut x = good.clone();
            x.words[i].rules.remove(k);
            assert_eq!(left_out(&x, at, &words).len(), 1, "{:?}", good.words[i].rules[k]);
        }
        if !good.words[i].choices.is_empty() {
            let mut x = good.clone();
            x.words[i].choices.clear();
            assert!(!left_out(&x, at, &words).is_empty());
        }
    }
}

/// A value is forbidden exactly where choosing it makes a reading some row refuses.
#[test]
fn what_is_forbidden_is_what_the_reading_refuses() {
    let r = rawi("warsh");
    let (now, keys) = (of(&[("badal", "tul")]), Reading::of(&M, r).unwrap());
    let x = tell::explain(&M, &SHAWAHID, r, place("2:14:4"), &now).unwrap();
    let said = |v: &str| x.words[0].forbidden.iter().any(|f| f.key == "badal" && f.value == v);
    let found: Vec<(bool, bool)> = x.words[0].choices["badal"].keys().filter(|v| *v != "tul").map(|v| {
        (said(v), !keys.refused(&M, &of(&[("badal", v)])).unwrap().is_empty())
    }).collect();
    assert!(found.iter().all(|(a, b)| a == b), "{found:?}");
    assert!(found.contains(&(true, true)) && found.contains(&(false, false)), "{found:?}");
}

#[test]
fn export_has_every_word_once() {
    let r = rawi("bazzi");
    let text = tell::export(&M, r, &Chosen::new()).unwrap();
    assert_eq!(tell::export_problems(&M, r, &text), [""; 0]);
    assert!(text == tell::export(&M, r, &Chosen::new()).unwrap(), "not the same bytes");
    let first: Value = serde_json::from_str(text.lines().nth(9).unwrap()).unwrap();
    assert_eq!(first.as_object().unwrap().keys().collect::<Vec<_>>(), ["slot", "text", "rules"]);
    // broken input: a word left out, one twice, two in the wrong order
    let lines: Vec<&str> = text.lines().collect();
    let n = |l: &[&str]| tell::export_problems(&M, r, &l.join("\n")).len();
    let (a, b) = (&lines[..500], &lines[501..]);
    assert_eq!(n(&[a, b].concat()), 2);
    assert_eq!(n(&[a, &[lines[500]], &lines[500..]].concat()), 2);
    assert_eq!(n(&[a, &[lines[501], lines[500]], &lines[502..]].concat()), 1);
}

#[test]
fn an_export_is_written_under_build() {
    let write = |p: &str| tell::may_write(Path::new(".."), Path::new(p)).is_ok();
    assert!(write("../build/export/x.jsonl") && write("../build/none/yet/x.jsonl") && write("/tmp/x.jsonl"));
    // broken input: a tracked folder, the root, and a way out of build/
    assert!(!write("../data/x.jsonl") && !write("../x.jsonl") && !write("../build/../data/x.jsonl") && !write("../build/none/../../data/x"));
    let (none, one) = (Chosen::new(), of(&[("badal", "tul")]));
    assert_eq!(tell::export_name(rawi("warsh"), &none), "warsh.jsonl");
    assert_ne!(tell::export_name(rawi("warsh"), &one), tell::export_name(rawi("warsh"), &of(&[("badal", "tawassut")])));
}

/// What is not there is refused with what is.
#[test]
fn errors_say_what_is_accepted() {
    let r = rawi("warsh");
    let keys = Reading::of(&M, r).unwrap();
    let no = |ks: &[(&str, &str)]| keys.known(&of(ks)).unwrap_err();
    assert!(no(&[("badl", "tul")]).contains("badal"));
    assert!(no(&[("badal", "long")]).ends_with("has qasr tawassut tul"));
    assert!(keys.known(&of(&[("badal", "tul")])).is_ok());
    for s in ["2", "2:999", "x:1", "2:6:99", "B:2:1", "2:6:5:1", "0:1"] {
        assert!(Place::parse(&M, s).unwrap_err().contains("such as 2:6"), "{s}");
    }
}

/// The cases the web app and render/shawahid_data.py are held to.
#[test]
fn the_verse_is_the_apps() {
    let d: Value = serde_json::from_str(&std::fs::read_to_string("../tests/fixtures/shawahid_cases.json").unwrap()).unwrap();
    let dir = Path::new(env!("CARGO_TARGET_TMPDIR")).join("tell_shawahid");
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::write(dir.join("usul.yaml"), d["usul"].to_string()).unwrap();
    std::fs::write(dir.join("farsh.yaml"), r#"[{"places": ["2:1:1"], "shatibiyyah": [5], "durrah": {"yaqub": [7]}}]"#).unwrap();
    let sh = Shawahid::load(&dir).unwrap();
    let plain = |s: Option<Shahid>| s.map_or(Value::Null, |s| serde_json::json!([s.poem, s.verses, s.agrees.is_some()]));
    for c in d["cases"].as_array().unwrap() {
        let got = sh.of(c["rule"].as_str().unwrap(), rawi(c["rawi"].as_str().unwrap()), c["wajh"].as_str(), c["slot"].as_str().and_then(Slot::parse));
        assert_eq!(plain(got), c["want"], "{c}");
    }
    let farsh = |r: &str, s: &str| plain(sh.farsh(Slot::parse(s).unwrap(), rawi(r))).to_string();
    assert_eq!(farsh("ruways", "2:1:1"), r#"["durrah",[7],false]"#);
    assert_eq!(farsh("ishaq", "2:1:1"), r#"["shatibiyyah",[5],true]"#);
    assert_eq!((farsh("hafs", "2:1:2"), farsh("hafs-tayyibah", "2:1:1")), ("null".into(), "null".into()));
    // two rules of one form: one that has no verse leaves the form with none
    let form = |l: &str| sh.together(&form_rules(&[Some(l)])[0], rawi("hafs"), Slot::parse("2:1:1").unwrap());
    assert_eq!(form("none"), None);
    assert!(sh.together(&["plain".into(), "by_word".into()], rawi("hafs"), Slot::parse("2:1:1").unwrap()).is_some_and(|s| s.verses == [5, 31]));
    assert_eq!(sh.together(&["plain".into(), "absent".into()], rawi("hafs"), Slot::parse("2:1:1").unwrap()), None);
}
/// The forms of a stop are those the engine offers there, and the one it refuses says by which row.
#[test]
fn the_forms_of_a_stop_are_all_told() {
    let (r, at) = (rawi("khallad"), Ref::parse("2:4:8-2:4:10").unwrap());
    let x = tell::explain(&M, &SHAWAHID, r, place("2:4:10"), &Chosen::new()).unwrap();
    let has: Vec<String> = M.choices(r, at, Some(true)).unwrap()["waqf"].keys().cloned().collect();
    let wrong = |x: &Explanation| {
        let told: Vec<&String> = x.words[0].stops.iter().map(|f| &f.form).collect();
        let read = |f: &tell::Form| M.read(r, at, Some(true), &of(&[("waqf", &f.form)]), false).ok().and_then(|w| w.last()?.text.clone());
        told != has.iter().collect::<Vec<_>>() || x.words[0].stops.iter().any(|f| read(f) != f.text || f.text.is_none() == f.refused.is_empty())
    };
    assert!(!wrong(&x) && x.words[0].stops.iter().any(|f| !f.refused.is_empty()));
    // broken input: a form left out, and one refused with nothing to say why
    let (mut a, mut b) = (x.clone(), x);
    a.words[0].stops.pop();
    b.words[0].stops.iter_mut().for_each(|f| f.refused.clear());
    assert!(wrong(&a) && wrong(&b));
}
