//! What the rules of a madd's second ways say of words no āyah has, or of a wajh of waṣl at a stop. Needs the built
//! sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::decode::decode;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::rules::{Ctx, Passage, RULES, Rule, Site};
use mushaf_engine::seg::{Tags, tag};
use mushaf_engine::slot::Slot;
use mushaf_engine::vocab::{Key, Val};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static M: LazyLock<Mushaf> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap()
});

fn rule(name: &str) -> &'static Rule {
    RULES.iter().flat_map(|x| x.iter()).find(|r| r.name == name).unwrap()
}
fn passage(words: &[&str]) -> Passage {
    Passage {
        words: words.iter().map(|t| decode(t).unwrap()).collect(),
        stops: vec![],
        ras_ay: Tags::NONE,
        ha_tanith: false,
        rasm: vec![],
        form: String::new(),
        join: vec![],
    }
}

/// The madd letter before a dropped hamzah, given the madd, is no munfaṣil's (wafi 95). The planted fault: with its tag
/// taken off the munfaṣil's rule takes the letter back, and would write the qaṣr. It has no ishbāʿ.
#[test]
fn a_letter_given_the_madd_is_no_munfasils() {
    let mut p = passage(&["جَا", "أَمۡرُنَا"]);
    let last = p.words[0].len() - 1;
    p.words[0][last].tags |= tag::BEFORE_ISQAT;
    let mut ctx = Ctx { e: M.e, p: &mut p, i: 0 };
    let site = (rule("isqat").find)(&ctx)[0];
    assert!((rule("isqat").act)(&mut ctx, site, Val::Tawassut).is_some());
    assert!((rule("munfasil").find)(&ctx).is_empty());
    ctx.p.words[0][last].tags = tag::BEFORE_ISQAT;
    assert_eq!((rule("munfasil").find)(&ctx).iter().map(|s| s.key.name()).collect::<Vec<_>>(), ["munfasil"]);
    assert!((rule("isqat").act)(&mut ctx, site, Val::Ishba).is_none());
}

/// `naqis` keeps the qāf's istiʿlāʾ before a kāf (wafi 61): a word with no such pair does not have it.
#[test]
fn naqis_is_a_qafs_before_a_kaf() {
    let act = |t| {
        let mut ctx = Ctx { e: M.e, p: &mut passage(&[t]), i: 0 };
        (rule("idgham_saghir_word").act)(&mut ctx, Site::new(Key::IdghamSaghirWord, 0), Val::Naqis)
    };
    assert!(act(M.e.d.text(Slot::parse("77:20:2").unwrap()).unwrap()).is_some());
    assert!(act("لَبِثۡتَ").is_none());
}

/// Warsh's stop on the ibdāl of araʾayta, his second wajh in waṣl (wafi 85): with the tashīl it is the ordinary stop,
/// and so is that of the word with no three sākins at its end.
#[test]
fn warshs_stop_on_the_ibdal_of_araayta() {
    let forms = |r, s, t| {
        let fs = M.e.rasm.forms(&M.e.d, Rawi::parse(r).unwrap(), Slot::parse(s).unwrap(), t).unwrap();
        fs.into_iter().map(|f| f.label).collect::<Vec<_>>()
    };
    assert_eq!(forms("warsh", "25:43:1", "أَرَٰٓيۡتَ"), ["ya_tawassut"]);
    assert_eq!(forms("warsh", "26:205:1", "أَفَرَٰٓيۡتَ"), ["ya_tawassut"]);
    for (r, s, t) in [("warsh", "25:43:1", "أَرَٰ۬يۡتَ"), ("warsh", "6:46:2", "أَرَٰٓيۡتُمۡ"), ("qalun", "25:43:1", "أَرَٰ۬يۡتَ")] {
        assert!(forms(r, s, t).is_empty(), "{r} {s} {t}");
    }
}
