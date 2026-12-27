//! What the rules of a madd's second ways say of words no āyah has, or of a wajh of waṣl at a stop. Needs the built
//! sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::decode::decode;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::rules::{Ctx, Passage, RULES, Rule, Site};
use mushaf_engine::seg::{Tags, tag};
use mushaf_engine::slot::Slot;
use mushaf_engine::span::{Chosen, Ref};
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

/// Warsh reads the ibdāl of araʾayta and afaraʾayta joined alone (budur 194, 227, 345): a passage that stops on the word is
/// the same with it chosen as without, and offers him one way. Where no three sākins meet he has both at the stop too, and
/// in a passage that goes on.
#[test]
fn warsh_does_not_stop_with_the_ibdal_of_araayta() {
    let r = Rawi::parse("warsh").unwrap();
    // (whether the ibdāl is offered on the word, and whether the word it reads is another)
    let read = |s: &str, stop: bool| {
        let at = Ref::parse(s).unwrap();
        let slot = Slot::parse(s).unwrap();
        let key = format!("farsh:{s}");
        let ways = M.e.groups(r, slot);
        assert_eq!(ways.len(), 2, "{s}");
        let ibdal = Chosen::from([(key.clone(), ways[1].key())]);
        let none = Chosen::new();
        let c = M.e.choices(r, at, Some(stop), &none, false).unwrap();
        let word = |c: &Chosen| {
            let x = M.e.choices(r, at, Some(stop), c, false).unwrap();
            let w = x.read_any(c).unwrap().swap_remove(0);
            (w.text, w.waqf, x.ways(&x.resolve(c, false).unwrap()).unwrap().map(|w| w.ways))
        };
        (c.list().contains_key(&key), word(&none) != word(&ibdal))
    };
    let barred = ["18:63:2", "19:77:1", "25:43:1", "26:205:1", "45:23:1", "53:33:1", "96:9:1", "96:11:1", "96:13:1", "107:1:1"];
    for s in barred {
        assert_eq!((read(s, true), read(s, false)), ((false, false), (true, true)), "{s}");
    }
    // the plural's mīm, and the kāf: he stops with either
    for s in ["6:46:2", "17:62:2"] {
        assert_eq!((read(s, true), read(s, false)), ((true, true), (true, true)), "{s}");
    }
    // every such word is one of these
    let all = M.e.reads[r.index()].iter().filter(|s| M.e.groups(r, **s).len() != M.e.read_at(r, **s, true).len());
    assert_eq!(all.map(|s| s.to_string()).collect::<Vec<_>>(), barred);
}
