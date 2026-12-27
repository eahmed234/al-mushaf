//! Qālūn's ṣilah of the mīm before a hamzah and before another letter is one choice (wafi 51; docs/decisions.md,
//! 2026-12-09): a selection that reads them apart is refused by its row. Warsh has no such row (wafi 52).
use mushaf_engine::rawi::Rawi;
use mushaf_engine::relations::{FarshRead, Offered, Relations, Scope, Selection};
use mushaf_engine::seg::Tags;
use mushaf_engine::statements::ChoiceKey;
use mushaf_engine::vocab::Val;
use std::path::Path;

const KEYS: [&str; 2] = ["silah_mim_hamza", "silah_mim"];

fn refused(rel: &Relations, r: &str, values: [&str; 2]) -> Vec<String> {
    let key = |k: &str| ChoiceKey::parse(k).unwrap();
    let val = |v: &str| Val::parse(v).unwrap();
    let both = || ["sukun", "silah"].into_iter().map(val).collect();
    let offered = Offered(KEYS.iter().map(|k| (key(k), (both(), vec![Tags::NONE]))).collect());
    let choice: Selection = KEYS.iter().zip(values).map(|(k, v)| (key(k), val(v))).collect();
    rel.check(Rawi::parse(r).unwrap(), &choice, &FarshRead::default(), Scope::Span, &offered, None).into_iter().map(|x| x.row).collect()
}

#[test]
fn the_two_read_apart_are_refused() {
    let rel = Relations::load(Path::new("../data/relations")).unwrap();
    assert_eq!(refused(&rel, "qalun", ["sukun", "silah"]), ["tie:qalun_silah_mim"]);
    assert_eq!(refused(&rel, "qalun", ["silah", "silah"]), [""; 0]);
    assert_eq!(refused(&rel, "warsh", ["sukun", "silah"]), [""; 0]);
}
