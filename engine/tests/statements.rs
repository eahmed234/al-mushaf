//! Which statement gives a rāwī his values, and which values may be read together (docs/usul-model.md §5.4, §5.5): on
//! small files of our own for the ranks, and on the repository's. Needs the built sources: `../sources`, or
//! `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::relations::{FarshRead, Offered, Relations, Scope, Selection};
use mushaf_engine::seg::{Tags, tag};
use mushaf_engine::slot::Slot;
use mushaf_engine::statements::{ChoiceKey, Edition, NOWHERE, Statements};
use mushaf_engine::vocab::{Key, Val};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;
use std::sync::atomic::{AtomicUsize, Ordering};

static M: LazyLock<Mushaf> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap()
});
fn rawi(r: &str) -> Rawi {
    Rawi::parse(r).unwrap()
}

/// These rows alone, of the key `badal`.
fn load(rows: &[Value], edition: Edition) -> Statements {
    static N: AtomicUsize = AtomicUsize::new(0);
    let root = std::env::temp_dir().join(format!(
        "mushaf-statements-{}-{}",
        std::process::id(),
        N.fetch_add(1, Ordering::Relaxed)
    ));
    let dir = root.join("data/statements");
    std::fs::create_dir_all(&dir).unwrap();
    let keys = json!({"badal": {"listed": "t", "values": ["qasr", "tawassut", "ishba", "tul", "fath", "taqlil"]}});
    for (name, doc) in [("keys", keys), ("lemmas", json!({"w": ["1:1:1", "1:1:2"]})), ("rows", json!(rows))] {
        std::fs::write(dir.join(format!("{name}.yaml")), doc.to_string()).unwrap();
    }
    let s = Statements::load(&root, edition).unwrap();
    std::fs::remove_dir_all(&root).unwrap();
    s
}
/// What Warsh, or a rāwī no row names, has at a word.
fn value(s: &Statements, r: &str, slot: &str, tags: Tags) -> Result<&'static str, String> {
    s.resolve(rawi(r), Key::Badal, Slot::parse(slot).unwrap(), tags).map(|a| a.values[0].name())
}

/// A place beats a lemma, a lemma a tag, a tag the statement of every site; at one selector the key's own statement
/// beats its table's, and that of the edition read one without.
#[test]
fn the_most_specific_statement_wins() {
    let row = |rule: &str, at: Value, v: &str| {
        json!({"id": "{key}@{place}", "rule": rule, "kind": "listed", "where": at, "values": {"warsh": [v]}})
    };
    let mut rows = vec![
        json!({"id": "badal", "rule": "badal", "kind": "case", "values": {"warsh": ["qasr"], "default": ["qasr"]}}),
        row("badal", json!({"tag": ["pronoun_ha"]}), "tawassut"),
        row("badal", json!({"lemma": ["w"]}), "ishba"),
        row("table:t", json!({"place": ["1:1:1"]}), "tul"),
    ];
    let s = load(&rows, Edition::Sughra);
    let is = |r, slot, tags, want| assert_eq!(value(&s, r, slot, tags), Ok(want), "{r} {slot} {tags:?}");
    is("warsh", "1:1:1", tag::PRONOUN_HA, "tul");
    is("warsh", "1:1:2", tag::PRONOUN_HA, "ishba");
    is("warsh", "1:1:3", tag::PRONOUN_HA, "tawassut");
    is("warsh", "1:1:3", Tags::NONE, "qasr");
    is("hafs", "1:1:1", Tags::NONE, "qasr"); // (no statement names him: the default)

    // a value the key does not take is none of its: the statement does not count
    let odd = [rows[0].clone(), row("table:t", json!({"place": ["1:1:1"]}), "imala")];
    assert_eq!(value(&load(&odd, Edition::Sughra), "warsh", "1:1:1", Tags::NONE), Ok("qasr"));

    rows.push(row("badal", json!({"place": ["1:1:1"]}), "fath"));
    assert_eq!(value(&load(&rows, Edition::Sughra), "warsh", "1:1:1", Tags::NONE), Ok("fath"));

    let mut kubra = row("badal", json!({}), "taqlil");
    kubra["when"] = json!({"edition": "kubra"});
    rows.push(kubra);
    for (edition, want) in [(Edition::Sughra, "qasr"), (Edition::Kubra, "taqlil")] {
        assert_eq!(value(&load(&rows, edition), "warsh", "1:1:3", Tags::NONE), Ok(want), "{edition:?}");
    }

    // two of one rank that name one rāwī: an error at the site, and nowhere else
    rows.push(row("badal", json!({"place": ["1:1:1"]}), "qasr"));
    let two = load(&rows, Edition::Sughra);
    assert!(value(&two, "warsh", "1:1:1", Tags::NONE).unwrap_err().contains("one rank"));
    assert_eq!(value(&two, "warsh", "1:1:2", Tags::NONE), Ok("ishba"));
}

/// No two statements of the repository are of one rank for a rāwī at a place or a lemma's word, and every key has a
/// value for every rāwī.
#[test]
fn every_site_has_one_answer() {
    let kubra = Statements::load(Path::new(".."), Edition::Kubra).unwrap();
    let st = &M.e.st;
    let tags = |s: Slot| M.e.d.at(s).map_or(Tags::NONE, |i| M.e.base[i].tags());
    let sites: Vec<_> =
        st.sites().map(|(k, s)| (k, s, tags(s))).chain(st.keys.keys().map(|k| (*k, NOWHERE, Tags::NONE))).collect();
    assert!(sites.len() > 1000);
    for (k, s, t) in sites {
        for r in Rawi::all() {
            for st in [st, &kubra] {
                if let Err(e) = st.resolve(r, k, s, t) {
                    panic!("{s}: {e}");
                }
            }
        }
    }
}

// --- the relations ---------------------------------------------------------------------------------------------------

fn key(k: &str) -> ChoiceKey {
    ChoiceKey::parse(k).unwrap()
}
fn selection(vs: &[(&str, &str)]) -> Selection {
    vs.iter().map(|(k, v)| (key(k), Val::parse(v).unwrap())).collect()
}
/// A passage's keys: each with its values and the tags of the one word that has it.
fn offered(ks: &[(&str, &[&str], Tags)]) -> Offered {
    let vals = |vs: &[&str]| vs.iter().map(|v| Val::parse(v).unwrap()).collect();
    Offered(ks.iter().map(|(k, vs, t)| (key(k), (vals(vs), vec![*t]))).collect())
}
fn relations() -> &'static Relations {
    &M.e.relations
}
fn refused(r: &str, sel: &[(&str, &str)], scope: Scope, at: &Offered) -> Vec<(String, &'static str)> {
    relations().check(rawi(r), &selection(sel), &FarshRead::default(), scope, at, None).into_iter().map(|x| (x.row, x.kind)).collect()
}
const BOTH: &[&str] = &["fath", "taqlil"];

/// In a passage a row binds only where the passage has its keys; over a whole reading, wherever they are chosen.
#[test]
fn a_row_binds_the_passage_or_the_whole_reading() {
    let row = [("warsh_badal_dhawat_ya".to_owned(), "implication")];
    let sel = [("badal", "tawassut"), ("imala_ya", "fath")];
    let badal = ("badal", &["qasr", "tawassut", "tul"][..], Tags::NONE);
    assert_eq!(refused("warsh", &sel, Scope::Reading, &offered(&[badal])), row);
    assert_eq!(refused("warsh", &sel, Scope::Span, &offered(&[badal])), []);
    assert_eq!(refused("warsh", &sel, Scope::Span, &offered(&[badal, ("imala_ya", BOTH, Tags::NONE)])), row);
    assert_eq!(refused("warsh", &[sel[0], ("imala_ya", "taqlil")], Scope::Reading, &Offered::default()), []);

    // a finer case stands for its category where the passage does not have that; in a whole reading each of them is
    // read
    let finer = ("imala_alif_tanith", BOTH, Tags::NONE);
    let sel = [("badal", "tawassut"), ("imala_ya", "taqlil"), ("imala_alif_tanith", "fath")];
    let all = [badal, ("imala_ya", &["taqlil"][..], Tags::NONE), finer];
    assert_eq!(refused("warsh", &sel, Scope::Span, &offered(&all)), []);
    assert_eq!(refused("warsh", &sel, Scope::Reading, &offered(&all)), row);
    assert_eq!(refused("warsh", &[sel[0], sel[2]], Scope::Span, &offered(&[badal, finer])), row);
}

/// A finer case moves with its category where the passage offers both the same values; the waṣl before a sākin, by the
/// class of its word. The two read apart are refused.
#[test]
fn a_finer_case_moves_with_its_category() {
    let tied = |r: &str, at: &Offered| -> Vec<(String, String)> {
        relations().tied(rawi(r), at).iter().map(|(a, b)| (a.to_string(), b.to_string())).collect()
    };
    let to = |a: &str, b: &str| vec![(a.to_owned(), b.to_owned())];
    let fem = ("imala_alif_tanith", BOTH, Tags::NONE);
    let same = offered(&[fem, ("imala_ya", BOTH, Tags::NONE)]);
    assert_eq!(tied("warsh", &same), to("imala_alif_tanith", "imala_ya"));
    assert_eq!(tied("warsh", &offered(&[fem, ("imala_ya", &["fath"], Tags::NONE)])), []);
    let apart = [("imala_alif_tanith", "taqlil"), ("imala_ya", "fath")];
    assert_eq!(
        refused("hafs", &apart, Scope::Span, &same),
        [("tied:imala_alif_tanith=imala_ya".to_owned(), "equality")]
    );

    let fath: &[&str] = &["fath"];
    let wasl = |t| {
        offered(&[("imala_wasl_sakin", fath, t), ("imala_ya", fath, Tags::NONE), ("imala_listed", fath, Tags::NONE)])
    };
    assert_eq!(tied("hafs", &wasl(tag::IM_YA | tag::IM_LISTED)), to("imala_wasl_sakin", "imala_ya"));
    assert_eq!(tied("hafs", &wasl(tag::IM_LISTED)), to("imala_wasl_sakin", "imala_listed"));
}

/// Khalaf's sakt before the word stopped on (wafi 106-107; budur 21) is stated and does not bind: that sakt is the site
/// of `sakt_mafsul` itself.
#[test]
fn a_row_that_is_not_enforced_binds_no_one() {
    let id = |x: &mushaf_engine::relations::Implication| x.id == "khalaf_sakt_mafsul_waqf";
    let khalaf = rawi("khalaf_an_hamzah");
    assert!(relations().named(khalaf).any(id) && !relations().rows(khalaf).any(id));
}
