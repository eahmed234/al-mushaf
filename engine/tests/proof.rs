//! The proof of the packs finds a pack that is wrong. Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::layout::{LAYOUTS, Layout};
use mushaf_engine::pack::{self, Pack};
use mushaf_engine::page::Render;
use mushaf_engine::prove::{self, Proof};
use mushaf_engine::pyrandom::Random;
use mushaf_engine::rawi::Rawi;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static RENDER: LazyLock<Render> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    let m = Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap();
    let l = Layout::load(Path::new(".."), &sources, m.e, LAYOUTS[0]).unwrap();
    Render { m, l }
});

fn pack(r: &str, page: u32) -> Pack {
    pack::build(&RENDER, Rawi::parse(r).unwrap(), page).unwrap().0
}
/// The readings and the rows of a page, compared.
fn proof(p: &Pack) -> (Proof, Proof) {
    let mut rng = Random::from_text("proof");
    (prove::page(&RENDER, p, 40, &mut rng).unwrap(), prove::rows(&RENDER, p, 4096, 2000, &mut rng).unwrap())
}

#[test]
fn a_right_pack_passes() {
    for (r, page) in [("warsh", 19), ("warsh", 151), ("qalun", 3), ("khallad", 5), ("hafs", 604)] {
        let (views, rows) = proof(&pack(r, page));
        assert!(views.failures.is_empty() && rows.failures.is_empty(), "{r} {page}: {:?} {:?}", views.failures, rows.failures);
        assert_eq!(views.cases, 40);
    }
}

#[test]
fn a_dropped_row_is_found() {
    let mut p = pack("warsh", 19);
    assert!(!p.constraints.is_empty());
    p.constraints.clear();
    let (views, rows) = proof(&p);
    assert!(!views.failures.is_empty() && !rows.failures.is_empty());
}

#[test]
fn a_row_of_no_relation_is_found() {
    let mut p = pack("qalun", 3);
    let k = p.keys.iter().find(|k| k.1.len() > 1 && !k.0.starts_with("farsh:")).unwrap().clone();
    let allowed = vec![vec![k.1[0].clone()]];
    p.constraints.push(pack::Constraint { id: "planted".into(), cats: vec![k.0], allowed, cite: None });
    let (views, rows) = proof(&p);
    assert!(!views.failures.is_empty() && !rows.failures.is_empty());
}

#[test]
fn a_word_that_does_not_change_is_found() {
    let mut p = pack("warsh", 19);
    let w = p.var.keys().next().copied().unwrap();
    p.var.shift_remove(&w);
    let (views, _) = proof(&p);
    assert!(views.failures.iter().any(|f| f.why.contains(&w.to_string())), "{:?}", views.failures);
}
