//! A value that a word cannot take is refused by its rule, not read as if it were not there. Needs the built sources:
//! `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::rules::{Ctx, Passage, RULES};
use mushaf_engine::seg::{Tags, Word};
use mushaf_engine::slot::Slot;
use mushaf_engine::vocab::Val;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static M: LazyLock<Mushaf> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap()
});

/// Whether the rule gives the word the value, at the first letter it asks of. `from`: the word's first segments left out.
fn takes(rule: &str, slot: &str, v: Val, from: usize) -> bool {
    let w = &M.e.base[M.e.d.at(Slot::parse(slot).unwrap()).unwrap()];
    let words = vec![Word::new(w[from..].to_vec())];
    let mut p = Passage {
        words,
        stops: vec![],
        ras_ay: Tags::NONE,
        ha_tanith: false,
        rasm: vec![],
        form: String::new(),
        join: vec![],
    };
    let rule = RULES.iter().flat_map(|x| x.iter()).find(|r| r.name == rule).unwrap();
    let ctx = &mut Ctx { e: M.e, p: &mut p, i: 0 };
    let site = (rule.find)(ctx).swap_remove(0);
    (rule.act)(ctx, site, v).is_some()
}

/// 7:123 takes no alif between its hamzahs (idah 89); 46:20 does (wafi 85).
#[test]
fn an_alif_where_none_can_be() {
    for v in [Val::TashilIdkhal, Val::TahqiqIdkhal] {
        assert!(!takes("hamzatayn_listed", "7:123:3", v, 0));
        assert!(takes("hamzatayn_listed", "46:20:7", v, 0));
    }
    assert!(takes("hamzatayn_listed", "7:123:3", Val::Tashil, 0));
}

/// The imālah of both letters needs a letter with a fatḥah before the hamzah (17:83, wafi 147): not the word cut at it.
#[test]
fn both_letters_tilted_where_there_is_one() {
    assert!(takes("imala", "17:83:6", Val::ImalaBoth, 0));
    assert!(!takes("imala", "17:83:6", Val::ImalaBoth, 2));
    assert!(takes("imala", "17:83:6", Val::Imala, 2));
}
