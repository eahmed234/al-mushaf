//! The readings beside the twenty: each reads as its rāwī wherever the data does not name it. And the two rules only they
//! have. Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::madd_place::{Of, Rule};
use mushaf_engine::rawi::{BESIDE, Beside, Rawi, Ruwat, inherit, problems};
use mushaf_engine::slot::Slot;
use mushaf_engine::span::{Chosen, Ref};
use rayon::prelude::*;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static M: LazyLock<Mushaf> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap()
});
fn hafs() -> Rawi {
    Rawi::parse("hafs-tayyibah").unwrap()
}
fn slot(s: &str) -> Slot {
    Slot::parse(s).unwrap()
}
fn chosen(all: &[(&str, &str)]) -> Chosen {
    all.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect()
}
type Read = Vec<(Slot, Option<String>)>;
fn read(r: Rawi, surah: u32, c: &Chosen) -> Read {
    M.read(r, Ref::sura(surah), None, c, false).unwrap().into_iter().map(|w| (w.slot, w.text)).collect()
}

/// With nothing chosen each reads as its rāwī, word for word, the whole Qurʾān.
#[test]
fn the_default_is_the_rawis_own() {
    LazyLock::force(&M); // (it loads on every thread: not from one of them)
    for r in Rawi::all().filter(|r| r.parent().is_some()) {
        let own = |s: u32| read(r, s, &Chosen::new()) == read(r.parent().unwrap(), s, &Chosen::new());
        let not: Vec<u32> = (1..=114).into_par_iter().filter(|s| !own(*s)).collect();
        assert_eq!(not, [0u32; 0], "{}", r.name());
    }
    // broken input: one value that is not his
    assert_ne!(read(hafs(), 97, &chosen(&[("munfasil", "qasr")])), read(Rawi::HAFS, 97, &Chosen::new()));
}

/// What the data does not name it for is the rāwī's, with his pages; what it names it for is its own.
#[test]
fn a_word_a_statement_and_a_page_are_inherited() {
    let (own, his) = (hafs(), Rawi::HAFS);
    // 1:4:1, a farsh word: the text, and the pages it is read from
    let texts = |r: Rawi, s: &str| M.farsh_texts(r, slot(s));
    assert_eq!(texts(own, "1:4:1"), texts(his, "1:4:1"));
    assert!(texts(own, "1:4:1").values().flatten().any(|p| p.starts_with("wafi ")));
    // a statement: its values and their pages
    let choices = |r: Rawi, s: &str| M.choices(r, Ref::parse(s).unwrap(), None).unwrap();
    for (at, key) in [("30:54", "farsh:30:54:5"), ("6:143", "hamzatayn_wasl"), ("2:4", "madd_arid")] {
        assert_eq!(choices(own, at).get(key), choices(his, at).get(key), "{key}");
    }
    assert!(choices(own, "6:143").contains_key("hamzatayn_wasl"));
    // its own pages at a word are its alone: the twenty's are as they were
    let pages = |r: Rawi| texts(r, "2:245:14").into_values().flatten().collect::<Vec<_>>();
    assert!(pages(own).iter().all(|p| p.starts_with("rawd 336")), "{:?}", pages(own));
    assert!(!pages(Rawi::parse("khallad").unwrap()).iter().any(|p| p.starts_with("rawd")));
    // broken input: a place and a statement that name it are not the rāwī's
    assert_ne!(texts(own, "2:245:14"), texts(his, "2:245:14"));
    assert_ne!(choices(own, "2:4")["munfasil"], choices(his, "2:4")["munfasil"]);
}

#[test]
fn a_place_that_names_the_reading_is_left_as_it_is() {
    let set = |all: &[Rawi]| all.iter().copied().collect::<Ruwat>();
    let mut groups = [set(&[Rawi::HAFS]), Ruwat::default()];
    inherit(&mut groups);
    assert!(groups[0].has(hafs()) && !groups[1].has(hafs()));
    let mut groups = [set(&[Rawi::HAFS]), set(&[hafs()])];
    inherit(&mut groups);
    assert!(!groups[0].has(hafs()));
}

#[test]
fn a_reading_with_no_parent_is_named() {
    assert_eq!(problems(BESIDE), [""; 0]);
    let of = |id| problems(&[Beside { id, experimental: false }]).join(" ");
    assert!(of("asim-tayyibah").contains("so it has no parent"));
    assert!(of("hafs_tayyibah").contains("no rāwī and ways"));
    assert!(of("hafs-").contains("no parent"));
}

/// The sakt inside a word is before a hamzah of the word's own (rawd 205), and not where the word is stopped on at that
/// hamzah (rawd 206). Ḥafṣ of the twenty is not asked of it.
#[test]
fn the_sakt_inside_a_word() {
    let of = |r: Rawi, at: &str, stop: Option<bool>| {
        let c = M.choices(r, Ref::parse(at).unwrap(), stop).unwrap();
        c.get("sakt_mawsul").map(|v| v.keys().cloned().collect::<Vec<_>>())
    };
    for at in ["17:9", "17:36", "24:39"] {
        assert_eq!(of(hafs(), at, None), Some(vec!["none".into(), "sakt".into()]), "{at}");
        assert_eq!(of(Rawi::HAFS, at, None), None, "{at}");
    }
    // a madd letter before the hamzah is none (110:1), nor is al- (rawd 205: the narrow sakt)
    assert_eq!(of(hafs(), "110:1", None), None);
    assert_eq!(of(hafs(), "103:2", None), None);
}

/// The ghunnah is read before lām and rāʾ of the next word, whose shaddah goes with it; 2:5:4-5.
#[test]
fn the_ghunnah_before_lam_and_ra() {
    let text = |c: &Chosen, s: &str| read(hafs(), 2, c).into_iter().find(|w| w.0 == slot(s)).unwrap().1.unwrap();
    let ghunna = chosen(&[("ghunna_lam_ra", "ghunna")]);
    for s in ["2:2:7", "2:5:5"] {
        let (own, with) = (text(&Chosen::new(), s), text(&ghunna, s));
        assert_eq!(own.replacen('\u{651}', "", 1), with, "{s}");
        assert_ne!(own, with, "{s}");
    }
    assert!(M.read(Rawi::HAFS, Ref::sura(2), None, &ghunna, false).is_err() || read(Rawi::HAFS, 2, &ghunna) == read(Rawi::HAFS, 2, &Chosen::new()));
}

/// The ʿayn of the openings read with qaṣr has no maddah, and the letter whose length is chosen is still the ʿayn.
#[test]
fn the_ayn_read_with_qasr_has_its_letter() {
    let r = Rule::default();
    let at = |w: &str| r.place(w, "madd_lazim_lin", Of { nxt: None, listed: false, isqat: false }, 0, 1);
    let ayn = |w: &str| at(w).map(|c| w.chars().skip(c.0).take(c.1 - c.0).next());
    for w in ["\u{643}\u{653}\u{647}\u{64a}\u{639}\u{635}\u{653}", "\u{643}\u{653}\u{647}\u{64a}\u{639}\u{653}\u{635}\u{653}"] {
        assert_eq!(ayn(w), Ok(Some('\u{639}')), "{w}");
    }
    // broken input: an ʿayn with a vowel is no opening letter
    assert!(at("\u{643}\u{653}\u{647}\u{64a}\u{639}\u{64e}\u{635}\u{653}").is_err());
}
