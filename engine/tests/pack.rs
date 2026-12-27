//! Page packs: a client with no engine resolves any choice on a page to the engine's own view of it; the rows a page
//! and the whole reading are judged by; and the catalogue of a rāwī's options. `mushaf build` samples every page
//! (`proof.rs` is the proof's own test). Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::{self, Mushaf};
use mushaf_engine::catalogue::{Catalogue, Entry, Sort, Wajh, catalogue};
use mushaf_engine::labels::Labels;
use mushaf_engine::layout::{LAYOUTS, Layout};
use mushaf_engine::pack::{self, Constraint, Facts, Kind, Pack, PageKey, Refused, packed};
use mushaf_engine::page::{Render, words_of};
use mushaf_engine::prove::{self, Case, REFUSED};
use mushaf_engine::random::Random;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::relations::{FarshRead, Offered, Scope, Selection};
use mushaf_engine::slot::Slot;
use mushaf_engine::span::Chosen;
use mushaf_engine::statements::{ByKey, ChoiceKey};
use mushaf_engine::validity;
use mushaf_engine::vocab::{Val, Vals};
use rayon::prelude::*;
use std::collections::{BTreeMap, BTreeSet, HashSet};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static X: LazyLock<Render> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    let m = Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap();
    let l = Layout::load(Path::new(".."), &sources, m.e, LAYOUTS[0]).unwrap();
    Render { m, l }
});

/// Warsh's badal and what it is read with (3, 19); a farsh khulf (Khallād 1: 1:6:2); stop forms, on a page that ends a
/// sūrah (Khallād 261); Qālūn 213, where the munfaṣil changes a word only with the ṣilah before a hamzah; al-Sūsī 355,
/// whose first word has a letter of the last rule of page 354; and pages with little to choose.
const SAMPLE: [(&str, u32); 9] = [
    ("warsh", 3), ("warsh", 19), ("khallad", 1), ("khallad", 261), ("hisham", 258), ("qalun", 213), ("susi", 19), ("hafs", 3),
    ("susi", 355),
];
static PACKS: LazyLock<Vec<(Pack, Facts)>> = LazyLock::new(|| {
    LazyLock::force(&X); // (it loads on every thread: not from one of them)
    SAMPLE.par_iter().map(|(r, n)| build(r, *n)).collect()
});

fn rawi(r: &str) -> Rawi {
    Rawi::parse(r).unwrap()
}
fn build(r: &str, n: u32) -> (Pack, Facts) {
    pack::build(&X, rawi(r), n).unwrap()
}
fn sample(r: &str, n: u32) -> &'static Pack {
    &PACKS[SAMPLE.iter().position(|s| *s == (r, n)).unwrap()].0
}
fn choice(c: &[(&str, &str)]) -> Chosen {
    c.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect()
}
/// The pack's page is the engine's.
fn same(p: &Pack, c: &[(&str, &str)]) {
    let c = choice(c);
    assert_eq!(p.resolve(&c).unwrap(), X.page(p.rawi, p.page, &c).unwrap(), "{} {} {c:?}", p.rawi.name(), p.page);
}
/// Both refuse the choice; the rows the pack names.
fn refused(p: &Pack, c: &[(&str, &str)]) -> Vec<String> {
    let c = choice(c);
    assert!(X.page(p.rawi, p.page, &c).unwrap_err().contains(REFUSED), "{c:?}");
    let Err(Refused::Disallowed(ids)) = p.resolve(&c) else { panic!("the pack reads {c:?}") };
    ids
}
/// The catalogue of the sample's pages of a rāwī, or of these.
fn cat_of(r: &str, packs: &[(Pack, Facts)]) -> Result<Catalogue, String> {
    let root = Path::new("..");
    catalogue(&X, rawi(r), packs, &Labels::load(root).unwrap(), &api::places(root).unwrap())
}
fn of_rawi(r: &str) -> Vec<(Pack, Facts)> {
    PACKS.iter().filter(|p| p.0.rawi == rawi(r)).cloned().collect()
}

#[test]
fn the_default_is_the_page_view() {
    for (p, _) in PACKS.iter() {
        same(p, &[]);
        assert_eq!(packed(&X.page(p.rawi, p.page, &Chosen::new()).unwrap()).unwrap(), p.view);
    }
}

/// Every switch of one option, and random choices of several.
#[test]
fn a_choice_is_what_the_engine_reads() {
    let mut rng = Random::new("pack");
    for (p, _) in PACKS.iter() {
        let at = (p.rawi.name(), p.page);
        let judge = p.judge();
        let mut read = 0;
        for PageKey(k, ways, _) in p.keys.iter().filter(|k| !p.tied.contains_key(&k.0)) {
            for w in ways.iter().skip(1) {
                match prove::case(&X, p, &judge, &choice(&[(k, w)])).unwrap() {
                    Case::Same => read += 1,
                    Case::Refused => {}
                    Case::Failed(why) => panic!("{at:?} {k}={w}: {why}"),
                }
            }
        }
        let some = [("warsh", 3), ("warsh", 19), ("khallad", 1), ("khallad", 261), ("qalun", 213)].contains(&at);
        assert!(!some || read > 0, "{at:?}");
        let proof = prove::page(&X, p, 8, &mut rng).unwrap();
        assert!(proof.cases == 8 && proof.failures.is_empty(), "{at:?} {:?}", proof.failures);
    }
    // a switch that changes a word only with another
    same(sample("qalun", 213), &[("munfasil", "tawassut"), ("silah_mim_hamza", "silah")]);
}

/// Two options that may only change together (`warsh_maliyah`, wafi 110, budur 327: the naql of 69:20:1 and the idghām of
/// 69:28:4): both refuse the one alone, and with both the pack has the engine's words, whatever else is switched. The
/// proof finds a pack that does not have them.
#[test]
fn two_options_that_change_together() {
    let mut p = build("warsh", 567).0;
    let (naql, idgham) = (("naql_word@69:20:1", "naql"), ("idgham_saghir@69:28:4", "idgham"));
    for one in [naql, idgham] {
        assert_eq!(refused(&p, &[one]), ["warsh_maliyah"]);
    }
    same(&p, &[]);
    same(&p, &[naql, idgham]);
    same(&p, &[naql, idgham, ("badal", "tul"), ("imala_ya", "taqlil")]);
    let both = choice(&[naql, idgham]);
    let words = |c: &Chosen| X.page(p.rawi, p.page, c).unwrap().words().map(|w| w.text.clone()).collect::<Vec<_>>();
    assert_ne!(words(&both), words(&Chosen::new()));
    let is = |p: &Pack| matches!(prove::case(&X, p, &p.judge(), &both).unwrap(), Case::Same);
    assert!(is(&p));
    // the broken input: the words as if no comparison had reached the two
    let on: Vec<usize> = [naql, idgham].iter().map(|k| p.keys.iter().position(|x| x.0 == k.0).unwrap()).collect();
    let n = p.var.len();
    p.var.retain(|_, v| !on.iter().any(|i| v.0.contains(i)));
    assert!(p.var.len() < n && !is(&p));
}

/// A stop form the word does not have is refused by the engine; the client reads the default, the first his choices allow.
#[test]
fn the_stop_forms() {
    let p = sample("khallad", 261);
    let k = p.keys.iter().find(|k| k.2 == Kind::Waqf).unwrap();
    assert_eq!(k.1, ["tahqiq", "naql"]);
    k.1.iter().for_each(|w| same(p, &[("sakt_al", "sakt"), ("waqf", w)]));
    let none = choice(&[("waqf", "no_such_form")]);
    assert!(X.page(p.rawi, p.page, &none).is_err());
    let first = X.page(p.rawi, p.page, &choice(&[("waqf", "naql")])).unwrap(); // (no sakt on al- first: 2026-12-26)
    assert_eq!(prove::canonical(&p.resolve(&none).unwrap()), prove::canonical(&first));
}

/// Khallād without the sakt on al- in waṣl stops on such a word with naql only (wafi 106, budur 25). With no stop form
/// chosen the pack takes naql by itself, as the engine does (ruled 2026-12-05); taḥqīq chosen with it is refused by
/// both.
#[test]
fn khallads_sakt_binds_at_the_stop() {
    let p = sample("khallad", 261);
    assert_eq!(refused(p, &[("sakt_al", "none"), ("waqf", "tahqiq")]), ["khallad_sakt_al_waqf"]);
    let w = p.keys.iter().position(|k| k.2 == Kind::Waqf).unwrap();
    let form = |c: &[(&str, &str)]| p.keys[w].1[p.indices(&choice(c), &p.judge()).unwrap()[w]].clone();
    assert_eq!((form(&[]), form(&[("sakt_al", "sakt")])), ("naql".into(), "tahqiq".into())); // (no sakt first: 2026-12-26)
    same(p, &[("sakt_al", "sakt")]);
    same(p, &[("sakt_al", "none")]);
    same(p, &[("sakt_al", "none"), ("waqf", "naql")]);
}

/// A tawassuṭ of the badal is not read with fatḥ of the dhawāt al-yāʾ, Warsh's default (`warsh_badal_dhawat_ya`). Page
/// 62 is read from 3:91, whose imala_ya is not on the page: the row binds there all the same, so the pack has that
/// option. One of the context that no row ties to an option of the page is not the page's.
#[test]
fn what_may_not_be_read_is_refused_as_the_engine_does() {
    let p = sample("warsh", 19);
    assert!(refused(p, &[("badal", "tawassut")]).contains(&"warsh_badal_dhawat_ya".into()));
    same(p, &[("badal", "tawassut"), ("imala_ya", "taqlil"), ("madd_arid", "tawassut")]);
    assert!(matches!(p.resolve(&choice(&[("badal", "no_such_wajh")])), Err(Refused::NoWajh(_))));
    same(p, &[("no_such_key", "x")]);

    let p = build("warsh", 62).0;
    let rows = X.l.page(62).unwrap();
    let on: HashSet<Slot> = words_of(rows).flatten().copied().collect();
    let read = X.read_of(p.rawi, rows, &Chosen::new()).unwrap();
    let sites = X.m.sites(p.rawi, read.at, read.stop).unwrap();
    assert!(sites.iter().any(|s| s.1 == "imala_ya") && !sites.iter().any(|s| s.1 == "imala_ya" && on.contains(&s.0.spine())));
    let has = |k: &str| p.keys.iter().any(|x| x.0 == k);
    assert!(has("imala_ya"));
    assert!(refused(&p, &[("badal", "tawassut")]).contains(&"warsh_badal_dhawat_ya".into()));
    let span = X.m.choices(p.rawi, read.at, read.stop).unwrap();
    for k in ["naql", "naql_listed"] {
        assert!(span.contains_key(k) && !has(k), "{k}");
    }
}

/// Every option the passage lists, with its values in the same order; one the pack leaves out has no site on the page.
#[test]
fn the_options_are_the_engines() {
    for (p, _) in PACKS.iter() {
        let rows = X.l.page(p.page).unwrap();
        let on: HashSet<Slot> = words_of(rows).flatten().copied().collect();
        let read = X.read_of(p.rawi, rows, &Chosen::new()).unwrap();
        let sites = X.m.sites(p.rawi, read.at, read.stop).unwrap();
        for (k, ways) in X.m.choices(p.rawi, read.at, read.stop).unwrap() {
            match p.keys.iter().find(|x| x.0 == k) {
                Some(x) => assert!(x.1.iter().eq(ways.keys()), "{} {} {k}", p.rawi.name(), p.page),
                None => assert!(!sites.iter().any(|s| s.1 == k && on.contains(&s.0.spine())), "{} {} {k}", p.rawi.name(), p.page),
            }
        }
    }
}

// --- the rows ---------------------------------------------------------------------------------------------------------

/// The options that stand for a category in the rows written for it, in the order of the page's options.
#[test]
fn the_finer_keys_of_a_row() {
    let pairs = |m: ByKey<ChoiceKey>| m.iter().map(|(a, b)| (a.to_string(), b.to_string())).collect::<BTreeMap<_, _>>();
    let want = [
        ("hamzatayn_maksurah", "hamzatayn"), ("hamzatayn_madmumah", "hamzatayn"), ("ibdal_sakin_ayn", "ibdal_sakin"),
        ("ibdal_sakin_lam", "ibdal_sakin"), ("imala_alif_tanith", "imala_ya"),
    ];
    let want = want.map(|(a, b)| (a.to_string(), b.to_string())).into();
    assert_eq!(pairs(X.m.e.relations.as_bases()), want);
    assert_eq!(pairs(X.m.e.relations.as_base(rawi("warsh"))), want);
    let on: Vec<_> = build("abul_harith", 35).0.as_base.into_iter().collect();
    assert_eq!(on, [("imala_alif_tanith", "imala_ya"), ("ibdal_sakin_lam", "ibdal_sakin")].map(|(a, b)| (a.into(), b.into())));
}

/// The rows of a page and the options they bind: the badal with the madd of the stop at the end of a sūrah (349), a
/// finer key without its category (8), 10:51:7's own (214), the row on the stop form (Khallād 261). They say what the
/// relations say, on every combination of the page's options; a row or a tuple another is found.
#[test]
fn the_rows_of_a_page() {
    let rows = |p: &Pack| p.constraints.iter().map(|c| (c.id.clone(), c.cats.join(" "))).collect::<Vec<_>>();
    let mut rng = Random::new("rows");
    let mut failures = |p: &Pack| {
        let proof = prove::rows(&X, p, 4096, 2000, &mut rng).unwrap();
        assert!(proof.cases > 0);
        proof.failures.len()
    };
    for (r, n, want) in [
        ("warsh", 349, &[("warsh_badal_dhawat_ya", "badal imala_ya"), ("warsh_badal_arid", "badal madd_arid")][..]),
        ("warsh", 8, &[("warsh_badal_lin", "badal lin_hamz"), ("warsh_badal_dhawat_ya", "badal imala_ya")]),
        ("warsh", 214, &[
            ("warsh_badal_lin", "badal lin_hamz"),
            ("warsh_badal_dhawat_ya", "badal imala_ya"),
            ("warsh_alan_10_51_7", "hamzatayn_wasl@10:51:7 badal@10:51:7"),
            ("warsh_alan_badal_10_51_7", "badal hamzatayn_wasl@10:51:7 badal@10:51:7"),
            ("warsh_alan_lin_10_51_7", "badal@10:51:7 lin_hamz"),
        ]),
        ("khallad", 261, &[("khallad_sakt_al_waqf", "sakt_al waqf")]),
    ] {
        let mut p = build(r, n).0;
        assert_eq!(rows(&p), want.iter().map(|(a, b)| (a.to_string(), b.to_string())).collect::<Vec<_>>(), "{r} {n}");
        let base = (n == 8).then(|| ("imala_alif_tanith".to_string(), "imala_ya".to_string()));
        assert_eq!(p.as_base.clone().into_iter().next(), base, "{r} {n}");
        assert_eq!(failures(&p), 0, "{r} {n}");
        // the broken inputs: a tuple taken out, or on the stop form one put in; a row dropped
        let whole = p.clone();
        match r {
            "khallad" => p.constraints[0].allowed.push(vec!["none".into(), "tahqiq".into()]),
            _ => drop(p.constraints[0].allowed.remove(0)),
        }
        assert!(failures(&p) > 0, "{r} {n}");
        p = whole;
        p.constraints.remove(0);   // (the last row of page 214 says on that page only what the others do)
        assert!(failures(&p) > 0, "{r} {n}");
    }
}

/// The rows of the whole reading: Warsh's over options, 17 of them the badal's with a rāʾ (dabba 257), one its with the
/// lām of 2:233:36 (budur 50), one its with
/// the stop on 26:61:2 (budur 232), whose key no page has; Khallād's over the farsh word 1:6:2 (dabba 162). The row on the stop form stays with its pages. An option they
/// name has one list of values on every page, or there is no default to judge by.
#[test]
fn the_rows_of_the_whole_reading() {
    for (r, n) in [("warsh", 36), ("hafs", 0), ("khallad", 1)] {
        let c = cat_of(r, &of_rawi(r)).unwrap();
        assert_eq!((c.relations.scope, c.relations.rows.len()), ("reading", n), "{r}");
        let ra = |k: &str| k.starts_with("tarqiq_ra@");
        assert_eq!(c.relations.rows.iter().filter(|x| x.over.iter().any(|o| ra(&o.key))).count(), if r == "warsh" { 17 } else { 0 });
    }
    let mut packs = of_rawi("warsh");
    let k = packs[1].0.keys.iter_mut().find(|k| k.0 == "badal").unwrap();
    k.1.pop();
    assert!(cat_of("warsh", &packs).unwrap_err().contains("differ by page"));
}

/// Līn ṭūl with the tawassuṭ of the badal of 10:91:1 is refused, whatever is on the page: `warsh_alan_lin_10_91_1` binds
/// the whole reading and no page alone.
#[test]
fn a_row_of_the_whole_reading_binds_on_no_page() {
    let refusing = |c: &[(&str, &str)], scope, on: &[&str]| {
        let key = |k: &str| ChoiceKey::parse(k).unwrap();
        let sel: Selection = c.iter().map(|(k, v)| (key(k), Val::parse(v).unwrap())).collect();
        let at = Offered(on.iter().map(|k| (key(k), (Vals::NONE, vec![]))).collect());
        let rows = X.m.e.relations.rows(rawi("warsh")).filter(|r| r.refuses(&sel, &FarshRead::default(), scope, &at, None).is_some());
        rows.map(|r| r.id.clone()).collect::<Vec<_>>()
    };
    let mut c = vec![
        ("imala_ya", "fath"), ("imala_alif_tanith", "fath"), ("hamzatayn_wasl@10:51:7", "wasl_ibdal_alif"),
        ("hamzatayn_wasl@10:91:1", "wasl_ibdal_alif"), ("badal", "tul"), ("badal@10:51:7", "tul"), ("lin_hamz", "tul"),
        ("madd_arid", "ishba"), ("badal@10:91:1", "tawassut"),
    ];
    assert_eq!(refusing(&c, Scope::Reading, &[]), ["warsh_alan_badal_10_91_1", "warsh_alan_lin_10_91_1"]);
    assert!(refusing(&c, Scope::Span, &["badal", "lin_hamz", "madd_arid"]).is_empty());
    c.last_mut().unwrap().1 = "tul";
    assert!(refusing(&c, Scope::Reading, &[]).is_empty());
}

// --- the catalogue ----------------------------------------------------------------------------------------------------

/// Every option of a page is in the catalogue, with its page and its values; one that changes a word can be switched,
/// one that follows another cannot. Each has a name for what it governs and for each value (data/labels.yaml), and a
/// stop form the pages of the books.
#[test]
fn the_catalogue_has_every_option() {
    for r in SAMPLE.iter().map(|s| s.0).collect::<BTreeSet<_>>() {
        let packs = of_rawi(r);
        let c = cat_of(r, &packs).unwrap();
        let entry = |k: &str| c.keys.iter().find(|e| e.key == k).unwrap_or_else(|| panic!("{r} {k}"));
        for (p, _) in &packs {
            for PageKey(k, ways, _) in &p.keys {
                let e = entry(k);
                assert!(e.pages.contains(&p.page), "{r} {k}");
                assert!(!e.wujuh_vary.is_empty() || e.wujuh.iter().map(|w| &w.wajh).eq(ways), "{r} {k}");
            }
            for (on, table) in p.var.values() {
                for d in on {
                    let e = entry(&p.keys[*d].0);
                    assert!(e.switchable && e.visible_on.contains(&p.page), "{r} {}", e.key);
                }
                assert!(table.keys().all(|k| k.split('.').count() == on.len() && k.split('.').any(|x| x != "0")));
            }
            assert!(p.tied.keys().all(|k| !entry(k).switchable));
        }
        for e in c.keys.iter().filter(|e| e.kind != Sort::Farsh) {
            assert!(matches!(&e.what, Some(Some(w)) if !w.is_empty()), "{r} {}", e.key);
            let labels = e.labels.as_ref().unwrap();
            let ways = e.wujuh.iter().map(|w| &w.wajh).chain(e.wujuh_vary.iter().flat_map(|v| &v.wujuh));
            assert!(ways.into_iter().all(|w| labels.contains_key(w)), "{r} {}", e.key);
            if e.kind == Sort::Waqf {
                assert_eq!(e.table, Some(Some("hamz_waqf".into())));
                assert!(e.wujuh.iter().all(|w| !w.cites.is_empty()), "{r}");
            }
        }
    }
}

/// How a row binds on some pages, as the catalogue says it, refuses a choice exactly when each of them does.
#[test]
fn the_catalogue_binds_as_the_pages_do() {
    let packs = of_rawi("warsh");
    let c = cat_of("warsh", &packs).unwrap();
    let id = "warsh_badal_dhawat_ya";
    let row = c.constraints.enforced.iter().find(|e| e.id == id).unwrap();
    let refuses = |p: &Pack, c: &Chosen| {
        let judge = p.judge();
        let ix = p.indices(c, &judge).unwrap();
        judge.violated(&ix).any(|c| c.id == id)
    };
    assert!(!row.binds.is_empty());
    for b in &row.binds {
        for n in &b.pages {
            let page = &packs.iter().find(|p| p.0.page == *n).unwrap().0;
            let alone = Pack {
                keys: b.keys.iter().map(|(k, w)| PageKey(k.clone(), w.clone(), Kind::Usul)).collect(),
                tied: b.tied.clone(),
                as_base: b.as_base.clone(),
                constraints: vec![Constraint { id: id.into(), cats: row.cats.clone(), allowed: row.allowed.clone(), cite: None }],
                ..page.clone()
            };
            let mut seen = BTreeSet::new();
            for badal in ["qasr", "tawassut", "tul"] {
                for ya in ["fath", "taqlil"] {
                    let c = choice(&[("badal", badal), ("imala_ya", ya)]);
                    assert_eq!(refuses(&alone, &c), refuses(page, &c), "{n} {c:?}");
                    seen.insert(refuses(page, &c));
                }
            }
            assert_eq!(seen.len(), 2, "{n}");
        }
    }
}

// --- the cases of the whole reading -----------------------------------------------------------------------------------

/// Warsh's catalogue with these options alone, each with its values, the default first.
fn cat_with(keys: &[(&str, &[&str])]) -> Catalogue {
    let mut c = cat_of("warsh", &of_rawi("warsh")).unwrap();
    let like = c.keys.iter().find(|e| e.key == "badal").unwrap().clone();
    let wajh = |w: &&str| Wajh { wajh: w.to_string(), cites: vec![] };
    let entry = |(k, w): &(&str, &[&str])| Entry { key: k.to_string(), wujuh: w.iter().map(wajh).collect(), ..like.clone() };
    c.keys = keys.iter().map(entry).collect();
    c.tied.clear();
    c
}
fn vectors(c: &Catalogue) -> validity::Validity {
    validity::vectors(&X, rawi("warsh"), c).unwrap().unwrap()
}

const BADAL: &[&str] = &["qasr", "tawassut", "tul"];
const FATH: &[&str] = &["fath", "taqlil"];
const RA: &[&str] = &["tafkhim", "tarqiq"];
const WASL: &[&str] = &["wasl_ibdal_alif", "wasl_ibdal_qasr", "wasl_tashil"];
const LIN: &[&str] = &["qasr", "tawassut"];
const BASE: [(&str, &[&str]); 4] =
    [("badal", BADAL), ("madd_arid", &["ishba", "tawassut", "qasr"]), ("imala_ya", FATH), ("lin_hamz", &["tawassut", "tul"])];

/// The rāʾs that a row of Warsh's ties to the badal.
fn ras() -> Vec<String> {
    let keys = X.m.e.relations.rows(rawi("warsh")).flat_map(|r| r.keys().map(|k| k.to_string()).collect::<Vec<_>>());
    keys.filter(|k| k.starts_with("tarqiq_ra@")).collect()
}

/// An option left unset takes the value of the one it follows: with taqlīl of the dhawāt al-yāʾ a tawassuṭ of the badal
/// is read, though the finer key that follows it has fatḥ for its default. Not followed, it refuses.
#[test]
fn an_option_not_set_follows_its_own() {
    let mut c = cat_with(&[("badal", BADAL), ("imala_ya", FATH), ("imala_alif_tanith", FATH)]);
    let e = c.keys.last_mut().unwrap();
    (e.switchable, e.tied_to) = (false, vec!["imala_ya".into()]);
    c.tied.insert("imala_alif_tanith".into(), BTreeSet::from(["imala_ya".into()]));
    let v = vectors(&c);
    let at = |v: &validity::Validity| {
        assert_eq!(v.keys.iter().map(|k| &*k.0).collect::<Vec<_>>(), ["badal", "imala_ya"]);
        v.refused.chars().nth(3).unwrap() // (tawassuṭ, taqlīl)
    };
    assert_eq!(at(&v), '0');
    c.tied.clear();
    assert_eq!(at(&vectors(&c)), '1');
}

/// The cases stay few whatever number of options the rows name, and each row is still tried on every selection of its
/// own: a row of an option left out refuses its cases, and no other row does.
#[test]
fn the_selections_are_capped() {
    let ras = ras();
    let mut keys = BASE.to_vec();
    keys.extend(ras.iter().map(|k| (k.as_str(), RA)));
    let few = vectors(&cat_with(&keys));
    let left = &few.left[0].0;
    let row = X.m.e.relations.rows(rawi("warsh")).find(|r| r.keys().any(|k| k.to_string() == *left)).unwrap();
    let mine: Vec<_> = few.partial[2000..].iter().filter(|p| p.0.contains_key(left)).collect();
    let tried: BTreeSet<_> = mine.iter().map(|(c, _)| (c["badal"].as_str(), c[left].as_str())).collect();
    assert_eq!(tried, BADAL.iter().flat_map(|b| RA.iter().map(|v| (*b, *v))).collect());
    for (c, ids) in mine {
        let ok = row.allowed.contains(&vec![c["badal"].clone(), c[left].clone()]);
        assert_eq!(ids, &if ok { vec![] } else { vec![row.id.clone()] }, "{c:?}");
    }

    let places = ["lin_hamz@7:20:10", "lin_hamz@7:22:8", "lin_hamz@7:26:8", "lin_hamz@7:27:15", "lin_hamz@20:121:5"];
    keys.extend(places.iter().map(|k| (*k, LIN)));
    keys.extend([("badal@10:51:7", BADAL), ("badal@10:91:1", BADAL)]);
    keys.extend([("hamzatayn_wasl@10:51:7", WASL), ("hamzatayn_wasl@10:91:1", WASL)]);
    let v = vectors(&cat_with(&keys));
    let mut all: Vec<_> = v.keys.iter().chain(&v.left).map(|k| k.0.as_str()).collect();
    all.sort();
    let mut want: Vec<_> = keys.iter().map(|k| k.0).collect();
    want.sort();
    assert_eq!((all.len(), all), (30, want));
    assert!(v.count <= 100_000 && v.count == v.keys.iter().map(|k| k.1.len()).product::<usize>() && v.count == v.refused.len());
    assert_eq!(v.left.iter().filter(|k| k.0.starts_with("tarqiq_ra@")).count(), 17);
    assert_eq!(v.left.len(), 17);
    // nothing is left out where all of it fits
    assert!(vectors(&cat_with(&BASE)).left.is_empty());
}
