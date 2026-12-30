//! The stop data (docs/packs.md, "Stop data"): the stop on any word as the engine reads it, for a client with no
//! engine. The stops of a few pages, against whole passages read up to the word, stopped there, and on from the next;
//! what a stopped word lists; the ways of its end; and how he goes on. `mushaf build` checks whole pages. Needs the
//! built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::labels::{Labels, waqf_pages};
use mushaf_engine::layout::{LAYOUTS, Layout};
use mushaf_engine::page::{Own, Render, View, WordItem, words_of};
use mushaf_engine::pack::{At, packed};
use mushaf_engine::rawi::Rawi;
use mushaf_engine::slot::Slot;
use mushaf_engine::span::{Chosen, Ref};
use mushaf_engine::stops::checks::{Catalogue, Fault, Whole, base_of, contradictions, next_word_rules, unlabelled, unlabelled_rules};
use mushaf_engine::stops::{Again, Bundle, By, Delta, End, PageStops, Reads, SAID, Stop, bundle_name, page_stops};
use rayon::prelude::*;
use std::collections::BTreeSet;
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::sync::LazyLock;

static X: LazyLock<Render> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    let m = Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap();
    let l = Layout::load(Path::new(".."), &sources, m.e, LAYOUTS[0]).unwrap();
    Render { m, l }
});
static LABELS: LazyLock<Labels> = LazyLock::new(|| Labels::load(Path::new("..")).unwrap());

const KHALAF: &str = "khalaf_an_hamzah";
/// Khalaf's page 3: 2:6:4 has four stop forms (a last hamzah after an alif), 2:11:1 a default that is not the first
/// form, 2:7:12 is an āyah's end; Ḥafṣ's page 50 has a madd ʿāriḍ and the next word's start; al-Sūsī's 24:37:1 has a
/// letter of a rule of the page before.
const WORDS: [(&str, u32, &[&str]); 4] = [
    (KHALAF, 3, &["2:6:4", "2:11:1", "2:7:12"]), ("hisham", 300, &["18:54:3"]), ("hafs", 50, &["3:2:3", "3:3:5"]),
    ("susi", 355, &["24:37:1", "24:37:2"]),
];
static STOPS: LazyLock<Vec<PageStops>> = LazyLock::new(|| {
    LazyLock::force(&X); // (it loads on every thread: not from one of them)
    WORDS.par_iter().map(|(r, n, _)| stops(r, *n)).collect()
});

fn rawi(r: &str) -> Rawi {
    Rawi::parse(r).unwrap()
}
fn slot(s: &str) -> Slot {
    Slot::parse(s).unwrap()
}
fn stops(r: &str, page: u32) -> PageStops {
    page_stops(&X, &Reads::new(X.m.e, rawi(r)), &Reads::new(X.m.e, Rawi::HAFS), page).unwrap()
}
fn view(r: &str, page: u32) -> View<At> {
    packed(&X.page(rawi(r), page, &Chosen::new()).unwrap()).unwrap()
}
fn bundle(r: &str, page: u32, p: &PageStops) -> Bundle {
    Bundle::new(&X, &LABELS, rawi(r), bundle_name(page), vec![(page, p.clone())])
}
/// The faults of these words' stops against whole passages.
fn faults(r: &str, page: u32, words: &[&str], got: &PageStops) -> Vec<Fault> {
    let (own, hafs) = (Reads::new(X.m.e, rawi(r)), Reads::new(X.m.e, Rawi::HAFS));
    let words: Vec<Slot> = words.iter().map(|s| slot(s)).collect();
    Whole::new(&X, &own, &hafs, page).unwrap().check(got, &view(r, page), Some(&words)).unwrap()
}
/// The rules of stopped words that rest on the next word.
fn resting(r: &str, page: u32, got: &PageStops) -> Vec<String> {
    let found = next_word_rules(&Reads::new(X.m.e, rawi(r)), got, &base_of(&view(r, page))).unwrap();
    found.iter().map(|x| x.to_string()).collect()
}
fn labels(s: &Stop) -> Vec<Option<&str>> {
    s.forms.iter().map(|f| f.0.as_deref()).collect()
}
fn listed(cat: &str, wajh: &str) -> Own {
    let (cat, wajh) = (cat.to_string().into(), wajh.to_string().into());
    Own { cat, wajh, slot: None, differs: false, text_visible: true, placed: false, off_page: false }
}
/// The word as a form of its stop draws it.
fn drawn(v: &View<At>, s: &Stop, form: usize, x: Slot) -> WordItem<At> {
    let base = v.words().find(|w| w.slot == x).unwrap();
    s.forms[form].2.as_ref().unwrap().get(&x).map_or_else(|| base.clone(), |d| d.on(base))
}

/// Each stop is what whole passages read, lists no rule that rests on the word after it (the munfaṣil's sign and a
/// hāʾ's ṣilah are writing) and none its form contradicts, and has a name for each form.
#[test]
fn the_stops_are_the_whole_passages() {
    for ((r, n, words), got) in WORDS.iter().zip(&*STOPS) {
        assert_eq!(faults(r, *n, words, got), [], "{r} {n}");
        assert_eq!(resting(r, *n, got), <[&str; 0]>::default(), "{r} {n}");
        let b = bundle(r, *n, got);
        let base = Rc::new(base_of(&view(r, *n)));
        assert_eq!(contradictions(&b, |_| Ok(base.clone())).unwrap(), [], "{r} {n}");
        assert!(unlabelled(&b, &LABELS).is_empty());
    }
}

/// The broken inputs: a letter off a drawn word, a stop left out (read as no change), stops made against another view.
#[test]
fn a_stop_that_is_not_the_engines_is_found() {
    let (x, v) = (slot("2:6:4"), view(KHALAF, 3));
    let mut got = STOPS[0].clone();
    let base = v.words().find(|w| w.slot == x).unwrap();
    let mut it = drawn(&v, &got.stops[&x], 0, x);
    it.text.as_mut().unwrap().pop();
    got.stops[&x].forms[0].2.as_mut().unwrap().insert(x, Delta::of(base, &it));
    assert_eq!(faults(KHALAF, 3, &["2:6:4"], &got).len(), 1);
    got.stops.shift_remove(&x);
    assert!(!faults(KHALAF, 3, &["2:6:4"], &got).is_empty());
    let got = PageStops { base: "0".repeat(16), ..STOPS[1].clone() };
    assert!(matches!(faults("hisham", 300, &["18:54:3"], &got)[..], [Fault::Base { .. }]));
}

/// The broken inputs: an idghām written on a stopped word, and the munfaṣil of 2:7:7 left on it.
#[test]
fn a_rule_that_rests_on_the_next_word_is_found() {
    let v = view("hisham", 300);
    let mut got = STOPS[1].clone();
    let x = *got.stops.iter().find(|(x, s)| s.forms[0].2.as_ref().is_some_and(|d| d.contains_key(*x))).unwrap().0;
    let mut it = drawn(&v, &got.stops[&x], 0, x);
    it.rules.push(listed("idgham_ghunna", "ghunna"));
    let d = Delta::of(v.words().find(|w| w.slot == x).unwrap(), &it);
    got.stops[&x].forms[0].2.as_mut().unwrap().insert(x, d);
    assert!(matches!(&resting("hisham", 300, &got)[..], [f] if f.starts_with(&x.to_string()) && f.ends_with("idgham_ghunna")));

    let mut got = STOPS[0].clone();
    let x = slot("2:7:7");
    assert!(view(KHALAF, 3).words().any(|w| w.slot == x && w.rules.iter().any(|r| r.cat == "munfasil")));
    got.stops[&x].forms[0].2.as_mut().unwrap().shift_remove(&x);
    assert_eq!(resting(KHALAF, 3, &got), ["2:7:7 stop: munfasil"]);
}

/// The sākin hamzah the hāʾ's listed rule writes in 7:111:2 and 26:36:2 (wafi 71) rests on no next word, though the word with
/// nothing after it has not got it. The broken inputs, on the same word: an idghām, and the hamzah's rule where the word has
/// lost its hamzah.
#[test]
fn a_hamzah_the_listed_ha_writes_rests_on_no_next_word() {
    for (r, page, x) in [("qunbul", 164, "7:111:2"), ("ruways", 368, "26:36:2")] {
        let (v, got, x) = (view(r, page), stops(r, page), slot(x));
        let word = drawn(&v, &got.stops[&x], 0, x);
        assert!(word.rules.iter().any(|r| r.cat == "ibdal_sakin"));
        assert_eq!(resting(r, page, &got), <[&str; 0]>::default());
        let with = |it: WordItem<At>| {
            let mut got = got.clone();
            let d = Delta::of(v.words().find(|w| w.slot == x).unwrap(), &it);
            got.stops[&x].forms[0].2.as_mut().unwrap().insert(x, d);
            resting(r, page, &got)
        };
        let mut it = word.clone();
        it.rules.push(listed("idgham_ghunna", "ghunna"));
        assert_eq!(with(it), [format!("{x} stop: idgham_ghunna")]);
        let mut it = word.clone();
        it.text.as_mut().unwrap().retain(|c| !matches!(c, '\u{626}' | '\u{654}'));
        assert_ne!(it.text, word.text);
        assert_eq!(with(it), [format!("{x} stop: ibdal_sakin")]);
    }
}

/// The forms are in the engine's order, and the default is the one it reads with no form chosen: Khalaf's taḥqīq at 2:11:1
/// (the Ḥamzah print, p. 615), Khallād's takhfīf.
#[test]
fn the_forms_and_the_default() {
    let of = |s: &str| &STOPS[0].stops[&slot(s)];
    let at = |s| Ref::words(slot(s), slot(s));
    let c = X.m.choices(rawi(KHALAF), at("2:6:4"), Some(true)).unwrap();
    assert!(of("2:6:4").forms.len() > 1);
    assert_eq!(labels(of("2:6:4")), c["waqf"].keys().map(|k| Some(k.as_str())).collect::<Vec<_>>());
    let read = |r| X.m.read(rawi(r), at("2:11:1"), Some(true), &Chosen::new(), false).unwrap()[0].waqf.clone();
    let s = of("2:11:1");
    assert_eq!((labels(s)[s.default], read(KHALAF).as_deref()), (Some("tahqiq"), Some("tahqiq")));
    assert_ne!(read("khallad"), read(KHALAF));
    // (the first of the forms offered, on every word of the page)
    assert!(STOPS[0].stops.values().all(|s| s.default == 0));
}

/// A hamzah the form changes keeps no rule of its waṣl. 26:61:2: eased, its madd named by the form, so no muttaṣil and
/// no badal after it; its imālahs stay, the stop's own under the word's. 14:10:30: the second hamzah eased, the first
/// kept: the first's badal stays, the muttaṣil before the second goes.
#[test]
fn a_changed_hamzah_keeps_no_rule_of_its_wasl() {
    for (s, gone, kept) in [
        ("26:61:2", &["muttasil", "badal"][..], &["imala_listed"][..]),
        ("14:10:30", &["muttasil"], &["badal"]),
        ("70:13:3", &["ibdal_sakin"], &["madd_arid"]),
    ] {
        let x = slot(s);
        let page = (1..=604).find(|n| words_of(X.l.page(*n).unwrap()).any(|l| l.contains(&x))).unwrap();
        let (got, v) = (stops(KHALAF, page), view(KHALAF, page));
        for (k, label) in labels(&got.stops[&x]).iter().enumerate() {
            let form = Chosen::from([("waqf".to_string(), label.unwrap().to_string())]);
            let read = X.m.read(rawi(KHALAF), Ref::words(x, x), Some(true), &form, false).unwrap();
            let read: BTreeSet<&str> = read[0].rules.iter().map(|r| r.cat).collect();
            let it = drawn(&v, &got.stops[&x], k, x);
            let listed: BTreeSet<&str> = it.rules.iter().map(|r| &*r.cat).collect();
            assert!(gone.iter().all(|c| read.contains(c) && !listed.contains(c)), "{s} {label:?} {read:?} {listed:?}");
            assert!(kept.iter().all(|c| listed.contains(c)), "{s} {label:?} {listed:?}");
            assert!(!listed.contains("imala_listed_stop"));
        }
    }
    // one form, named by the engine, with its pages
    let got = stops(KHALAF, 495);
    let form = &got.stops[&slot("43:78:2")].forms[..];
    assert!(matches!(form, [f] if f.0.as_deref() == Some("ibdal") && !f.1.is_empty() && f.1 == waqf_pages("ibdal")), "{form:?}");
}

/// A hamzah eased in waṣl and left so at the stop keeps its rule: Warsh's second hamzah of 2:6:6. The broken input is the
/// same word stopped on by Khalaf with tas-hīl, which waṣl has not: that one loses it.
#[test]
fn a_hamzah_eased_in_wasl_too_keeps_its_rule() {
    let x = slot("2:6:6");
    let has = |r: &str, label: Option<&str>| {
        let (got, v) = (stops(r, 3), view(r, 3));
        let k = labels(&got.stops[&x]).iter().position(|l| *l == label).unwrap();
        drawn(&v, &got.stops[&x], k, x).rules.iter().any(|r| r.cat == "hamzatayn")
    };
    assert!(has("warsh", None));
    assert!(has(KHALAF, Some("tahqiq")) && !has(KHALAF, Some("tashil")));
}

/// A rule asked at a word's first letter, or at the end of the word before, goes with the hamzah it speaks of and no other's.
/// 2:104:12 with naql into the word before: that word's sakt goes, and stays under taḥqīq. 2:11:7: the article's sakt goes with
/// the naql onto its lām. 2:264:12 for Hishām: the listed hamzah is the first, the stop changes the last. 50:41:3 for
/// al-Bazzī: the yāʾ the line drops is written at the stop.
#[test]
fn a_rule_goes_with_the_hamzah_it_speaks_of() {
    let lines = |r: &str, stopped: &str, form: Option<&str>, x: &str, cat: &str| {
        let (y, x) = (slot(stopped), slot(x));
        let page = (1..=604).find(|n| words_of(X.l.page(*n).unwrap()).any(|l| l.contains(&y))).unwrap();
        let (got, v) = (stops(r, page), view(r, page));
        let k = labels(&got.stops[&y]).iter().position(|l| *l == form);
        let k = k.unwrap_or_else(|| panic!("{stopped}: {:?}", labels(&got.stops[&y])));
        let was = v.words().find(|w| w.slot == x).unwrap().rules.iter().any(|r| r.cat == cat);
        (was, drawn(&v, &got.stops[&y], k, x).rules.iter().any(|r| r.cat == cat))
    };
    assert_eq!(lines(KHALAF, "2:104:12", Some("naql+tahqiq"), "2:104:11", "sakt_mafsul"), (true, false));
    assert_eq!(lines(KHALAF, "2:104:12", Some("tahqiq"), "2:104:11", "sakt_mafsul"), (true, true));
    assert_eq!(lines(KHALAF, "2:11:7", Some("naql"), "2:11:7", "sakt_al"), (true, false));
    assert_eq!(lines(KHALAF, "2:11:7", Some("tahqiq"), "2:11:7", "sakt_al"), (true, true));
    assert_eq!(lines("hisham", "2:264:12", Some("ibdal_qasr"), "2:264:12", "hamz_mufrad_listed"), (true, true));
    assert_eq!(lines("bazzi", "50:41:3", Some("ya_ithbat"), "50:41:3", "ya_zaida_listed"), (true, false));
}

/// An option whose rule the stop does not read is named only where another value of it moves a word the stop redraws. 2:104:12
/// for Khalaf: with naql the word before loses its sakt line, and is the same by either value. 54:49:3 for Khallad: no form
/// reads the article's sakt. The broken input is 2:11:7 for him, whose taḥqīq form reads it: the option is still named.
#[test]
fn a_stop_names_an_option_that_moves_what_it_redraws() {
    let of = |r: &str, x: &str| {
        let x = slot(x);
        let page = (1..=604).find(|n| words_of(X.l.page(*n).unwrap()).any(|l| l.contains(&x))).unwrap();
        stops(r, page).stops[&x].clone()
    };
    let named = |r: &str, x: &str, key: &str| of(r, x).keys.iter().any(|k| k.0 == key);
    let khalaf = of(KHALAF, "2:104:12");
    assert!(khalaf.forms.iter().any(|f| f.2.as_ref().unwrap().contains_key(&slot("2:104:11"))), "the word before is redrawn");
    assert!(!named(KHALAF, "2:104:12", "sakt_mafsul"));
    // and says so; one that moves a redrawn word is not said to move nothing
    let still = |r: &str, x: &str, key: &str| of(r, x).still.iter().any(|k| k == key);
    assert!(still(KHALAF, "2:104:12", "sakt_mafsul"));
    assert!(!still("khallad", "2:11:7", "sakt_al"));
    assert!(!still(KHALAF, "2:104:11", "sakt_mafsul"), "stopped on itself: no word it redraws has lost the sakt");
    // (by whole words: the one line is all that the value moves)
    let by = |v: &str| {
        let chosen = Chosen::from([("waqf", "naql+tahqiq"), ("sakt_mafsul", v)].map(|(k, v)| (k.to_string(), v.to_string())));
        let mut w = X.m.read(rawi(KHALAF), Ref::words(slot("2:104:9"), slot("2:104:12")), Some(true), &chosen, true).unwrap();
        w[2].rules.retain(|r| r.cat != "sakt_mafsul");
        w
    };
    assert!(by("sakt") == by("none"));
    assert!(!named("khallad", "54:49:3", "sakt_al"));
    assert!(named("khallad", "2:11:7", "sakt_al"));
}

/// One word of each kind of end. A word with named forms has none: they say it themselves. The broken inputs: the last
/// vowel taken off, and the tāʾ marbūṭah another letter.
#[test]
fn the_end_of_a_word_at_a_stop() {
    let text = |s| {
        let ws = X.m.read(rawi(KHALAF), Ref::words(slot(s), slot(s)), Some(true), &Chosen::new(), false).unwrap();
        ws[0].text.clone().unwrap()
    };
    for (s, end) in [
        ("2:7:9", End::Taa), ("2:7:12", End::Tanwin), ("2:2:6", End::TanwinFath), ("2:6:2", End::Vowel), ("2:6:7", End::Sakin),
        ("2:8:3", End::Sakin), ("2:8:9", End::Same),
    ] {
        assert_eq!(End::of(Some(&text(s))), end, "{s}");
    }
    let mut t = text("2:6:2");
    t.pop();
    assert_eq!(End::of(Some(&t)), End::Sakin);
    assert_ne!(End::of(Some(&text("2:7:9").replace('ة', "ت"))), End::Taa);
    let of = |s: &str| STOPS[0].stops[&slot(s)].end;
    assert_eq!((of("2:7:12"), of("2:6:4")), (Some(End::Tanwin), None));
    let b = bundle(KHALAF, 3, &STOPS[0]);
    assert!(b.ends.len() > 3 && b.ends.values().all(|e| e.en.starts_with("Written the same")));
}

/// The ways of the end (sukūn, ishmām, rawm, the length before them), each row once, with its pages and a name for each
/// part.
#[test]
fn the_ways_of_the_end() {
    let got = stops("hafs", 604);
    let b = bundle("hafs", 604, &got);
    assert_eq!(b.page(604).unwrap().unwrap(), got);
    assert!(!b.ways.is_empty());
    for w in &b.ways {
        assert!(!w.3.is_empty());
        for (end, length) in w.0.iter().chain(&w.1) {
            assert!(b.way_labels.ends.contains_key(&**end), "{end}");
            assert!(length.as_ref().is_none_or(|v| b.way_labels.lengths.contains_key(&**v)), "{length:?}");
        }
        assert!(w.2.as_ref().is_none_or(|y| !b.why[&**y].is_empty()));
    }
}

/// How he starts on the next word: the first way is the one the forms draw. The bundle gives the page back, and a name
/// for each.
#[test]
fn the_ways_to_start_on_the_next_word() {
    let got = stops("qalun", 528);
    let n = &got.stops[&slot("53:50:3")].starts;
    let names = ["asl", "hamzat_wasl", "lam"];
    assert_eq!(n.iter().map(|f| f.0.as_deref().unwrap()).collect::<Vec<_>>(), names);
    assert!(n[0].2.is_empty());
    let next = slot("53:50:4");
    let v = view("qalun", 528);
    let base = v.words().find(|w| w.slot == next).unwrap();
    let begun = X.m.e.begun(rawi("qalun"), Ref::words(next, next), Some(true)).unwrap();
    for k in [1, 2] {
        let text = begun[k].words[0].text.clone();
        assert_eq!(n[k].2[&next].on(base).text, text);
    }
    let mut b = bundle("qalun", 528, &got);
    assert_eq!(b.page(528).unwrap().unwrap(), got);
    assert_eq!(b.starts.keys().collect::<Vec<_>>(), names);
    assert!(unlabelled(&b, &LABELS).is_empty());
    b.pages[&528].stops[&slot("53:50:3")].starts[0].0 = Some("no_such_start".into());
    assert_eq!(unlabelled(&b, &LABELS), BTreeSet::from(["no_such_start".to_string()]));
}

/// After a stop he does not go on from, the next word is not drawn as a start: al-Sūsī's on the kāf of 28:82:7 (wafi
/// 182), all at 17:110:7-8.
#[test]
fn where_he_starts_again() {
    let got = stops("susi", 395);
    let again = &got.stops[&slot("28:82:7")].again;
    assert!(matches!(&again[..], [None, Some(Again(s, Some(t), p))] if *s == slot("28:82:7") && t.starts_with('أ') && p == &["wafi 182"]), "{again:?}");
    let got = stops("hafs", 293);
    for s in ["17:110:7", "17:110:8"] {
        assert_eq!(got.stops[&slot(s)].again[0].as_ref().unwrap().0, slot("17:110:7"));
    }
    assert!(!got.stops[&slot("17:110:8")].forms[0].2.as_ref().unwrap().contains_key(&slot("17:110:9")));
    assert!(got.stops[&slot("17:110:9")].again.is_empty());
}

/// Every rule of a stopped word has a name: his option's at the word, another's of its category (as web/src/labels.ts
/// `catalogueLabeller`), or, for a rule of the stop alone that he reads one way, which has no option, the bundle's own.
/// A farsh feature is named by the card.
#[test]
fn a_rule_of_a_stopped_word_has_a_name() {
    let x = slot("2:6:4");
    let of = |cat: &str, wajh: &str| {
        let v = view(KHALAF, 3);
        let mut got = PageStops { stops: [(x, STOPS[0].stops[&x].clone())].into(), ..STOPS[0].clone() };
        let mut it = drawn(&v, &got.stops[&x], 0, x);
        it.rules = vec![listed(cat, wajh)];
        let d = Delta::of(v.words().find(|w| w.slot == x).unwrap(), &it);
        got.stops[&x].forms.truncate(1);
        got.stops[&x].forms[0].2.as_mut().unwrap().insert(x, d);
        bundle(KHALAF, 3, &got)
    };
    let catalogue = r#"{"keys": [
        {"key": "imala_listed@2:6:4", "category": null, "labels": {"imala": {"en": "x"}}},
        {"key": "imala_alif_tanith", "category": "imala_alif_tanith", "labels": {"imala": {"en": "x"}}},
        {"key": "imala_alif_tanith@2:2:2", "category": "imala_alif_tanith", "labels": {"fath": {"en": "x"}}}]}"#;
    let catalogue: Catalogue = serde_json::from_str(catalogue).unwrap();
    // (the bundle's own names out, but for the rule with no option)
    let missing = |cat: &str, wajh: &str, own: bool| {
        let mut b = of(cat, wajh);
        if !own {
            b.rule_names.clear();
        }
        !unlabelled_rules(&b, &catalogue).unwrap().is_empty()
    };
    assert!(!missing("imala_listed", "imala", false) && !missing("farsh_feature", "ishmam", false));
    assert!(missing("imala_listed_stop", "imala", false) && missing("imala_listed", "taqlil", false));
    assert!(!missing("imala_alif_tanith", "fath", false) && missing("imala_alif_tanith", "taqlil", false));
    assert!(!missing("hamzatayn_waqf", "tahqiq", true) && missing("hamzatayn_waqf", "tahqiq", false));
    assert!(of("hamzatayn_waqf", "no_such_wajh").rule_names.is_empty());
}

/// The two madhhabs of the letter before hāʾ al-taʾnīth (wafi 158-160; budur 25-26): on a letter they differ on, the word
/// by each, as the engine reads it with that choice; on one both tilt, one value; none for another reader. No option of
/// the stop is left at its default for it. The broken inputs: the second madhhab's drawing left out, a value without a
/// name.
#[test]
fn the_word_by_each_madhhab() {
    let r = "abul_harith";
    let (got, v) = (stops(r, 600), view(r, 600));
    let key = "imala_ha_tanith_all";
    for s in ["101:1:1", "101:2:2", "101:3:4"] {
        let x = slot(s);
        let stop = &got.stops[&x];
        let By(k, values) = stop.by.as_ref().unwrap();
        assert_eq!((&**k, values.iter().map(|v| &*v.0).collect::<Vec<_>>()), (key, vec!["fath", "imala"]), "{s}");
        assert!(values.iter().all(|v| !v.1.is_empty()) && values[0].2.is_empty(), "{s}");
        assert!(stop.keys.iter().all(|k| k.0 != key), "{s}");
        let first = drawn(&v, stop, 0, x);
        assert!(first.rules.iter().all(|r| !r.differs) && first.bars.is_empty(), "{s}: a fatḥ is Ḥafṣ's too");
        let second = values[1].2[&x].on(v.words().find(|w| w.slot == x).unwrap());
        for (it, value) in [(&first, "fath"), (&second, "imala")] {
            let read = X.m.read(rawi(r), Ref::words(x, x), Some(true), &Chosen::from([(key.into(), value.into())]), false).unwrap();
            assert_eq!(it.text, read[0].text, "{s} {value}");
        }
        assert!(first.text != second.text && !second.marks.is_empty(), "{s}");
    }
    for s in ["101:7:4", "101:9:2", "101:11:2"] {
        let By(k, values) = got.stops[&slot(s)].by.as_ref().unwrap();
        assert!(k == "imala_ha_tanith" && matches!(&values[..], [(v, p, d)] if v == "imala" && !p.is_empty() && d.is_empty()), "{s}");
    }
    assert!(stops("hafs", 600).stops.values().all(|s| s.by.is_none()));

    let words = ["101:1:1", "101:7:4"];
    assert_eq!(faults(r, 600, &words, &got), []);
    let mut b = bundle(r, 600, &got);
    assert_eq!(b.page(600).unwrap().unwrap(), got);
    assert!(unlabelled(&b, &LABELS).is_empty());
    let mut bad = got.clone();
    bad.stops[&slot("101:1:1")].by.as_mut().unwrap().1[1].2.clear();
    assert_eq!(faults(r, 600, &words, &bad).len(), 1);
    b.by_names.get_mut(key).unwrap().remove("imala");
    assert_eq!(unlabelled(&b, &LABELS), BTreeSet::from([format!("{key} imala")]));
}

/// Warsh's araʾayta, whose ibdāl is read joined only (budur 194, 227, 345): the row says so, and the page's own item, the
/// stop's, is the tas-hīl. Of 107:1:1, and of no other word of its page; nor of hāʾantum (3:66:1), both of whose readings a stop has.
#[test]
fn a_reading_that_is_read_joined_only() {
    let (got, v) = (stops("warsh", 602), view("warsh", 602));
    let said: Vec<Slot> = got.stops.iter().filter(|s| s.1.joined).map(|s| *s.0).collect();
    let x = slot("107:1:1");
    assert_eq!(said, [x]);
    let second = X.m.e.groups(rawi("warsh"), x)[1].key();
    let read = |c: &Chosen| X.m.read(rawi("warsh"), Ref::words(x, x), Some(true), c, false).unwrap()[0].text.clone();
    assert_eq!(drawn(&v, &got.stops[&x], 0, x).text, read(&Chosen::new()));
    let barred = X.m.e.choices(rawi("warsh"), Ref::words(x, x), Some(true), &Chosen::new(), false).unwrap().list();
    assert!(!barred.contains_key(&format!("farsh:{x}")), "{second} is offered at the stop");
    let b = bundle("warsh", 602, &got);
    assert_eq!(b.page(602).unwrap().unwrap(), got);
    assert_eq!(b.json().unwrap().matches("\"j\":true").count(), 1);
    let other = slot("3:66:1");
    let page = (55..62).find(|p| view("warsh", *p).words().any(|w| w.slot == other)).unwrap();
    assert!(X.m.e.groups(rawi("warsh"), other).len() > 1 && !stops("warsh", page).stops[&other].joined);
}

/// 30:30:5, where the sākin between is a letter of istiʿlāʾ (wafi 159; budur 248): a khulf of its own, under its place.
#[test]
fn the_place_with_a_khulf_of_its_own() {
    let got = stops("duri_kisai", 407);
    let By(k, values) = got.stops[&slot("30:30:5")].by.as_ref().unwrap();
    assert_eq!((&**k, values.iter().map(|v| &*v.0).collect::<Vec<_>>()), ("imala_ha_tanith@30:30:5", vec!["imala", "fath"]));
    assert!(unlabelled(&bundle("duri_kisai", 407, &got), &LABELS).is_empty());
}

/// The stops of a page drawn together, on every āyah's end and on every sign, are the passages between them, also after a
/// stop on the word before the page: Khalaf's page 6 is begun without the idghām of the page before, and at 77:26:2 the two
/// stops of a short āyah both redraw its words. The broken inputs: what is said of two stops left out, or a letter off it,
/// and the page's beginning left as it is read joined.
#[test]
fn the_stops_of_a_page_together() {
    let faults = |page: u32, got: &PageStops| {
        let (own, hafs) = (Reads::new(X.m.e, rawi(KHALAF)), Reads::new(X.m.e, Rawi::HAFS));
        Whole::new(&X, &own, &hafs, page).unwrap().check_together(got).unwrap()
    };
    let (six, last) = (stops(KHALAF, 6), stops(KHALAF, X.l.page_of(slot("77:26:2")).unwrap()));
    let page = X.l.page_of(slot("77:26:2")).unwrap();
    assert_eq!((faults(6, &six), faults(page, &last)), (vec![], vec![]));

    let (x, before) = six.before.clone().unwrap();
    let y = *before.forms[0].2.as_ref().unwrap().keys().next().unwrap();
    assert_eq!((x, y), (slot("2:29:19"), slot("2:30:1")));
    let mut got = six.clone();
    got.before.as_mut().unwrap().1.forms[0].2 = Some([].into());
    assert!(faults(6, &got).iter().all(|f| matches!(f, Fault::Together { at, .. } if at[0] == y)) && !faults(6, &got).is_empty());

    let near = |p: &PageStops| p.near.iter().position(|n| n.2.contains_key(&slot("77:26:2"))).unwrap();
    let mut got = last.clone();
    got.near.remove(near(&last));
    assert!(matches!(&faults(page, &got)[..], [Fault::Unsaid(_), Fault::Unsaid(_)]));
    let mut got = last.clone();
    let k = near(&last);
    let base = view(KHALAF, page).words().find(|w| w.slot == slot("77:26:2")).unwrap().clone();
    let mut it = got.near[k].2[&base.slot].on(&base);
    it.text.as_mut().unwrap().pop();
    got.near[k].2.insert(base.slot, Delta::of(&base, &it));
    assert!(matches!(&faults(page, &got)[..], [Fault::Together { at, .. }, Fault::Together { .. }] if *at == [base.slot]));

    // (and all of it comes back from the bundle)
    let b = bundle(KHALAF, page, &last);
    assert_eq!(b.page(page).unwrap().unwrap(), last);
}

/// The length of the madd before the stopped letter is said and not drawn: with each value of it the stop is the default's
/// but for the rule and its bar, so that a client draws the stop whatever the reader chose. The broken input: the
/// default named as another value.
#[test]
fn the_length_before_the_stop_is_only_said() {
    let has = |s: &&Stop| s.keys.iter().any(|k| k.0 == SAID);
    let x = *STOPS[2].stops.iter().find(|(x, s)| has(&s) && x.ayah() == 3).unwrap().0;
    let said = |got: &PageStops| {
        let found = faults("hafs", 50, &[&x.to_string()], got);
        found.iter().filter(|f| f.to_string().contains("madd_arid=")).count()
    };
    let mut got = STOPS[2].clone();
    assert_eq!(said(&got), 0);
    let key = got.stops[&x].keys.iter_mut().find(|k| k.0 == SAID).unwrap();
    assert_eq!(key.1, ["ishba", "tawassut", "qasr"]);
    key.1 = vec!["ishba".into(), "ishba".into()];
    assert_eq!(said(&got), 1);
}
