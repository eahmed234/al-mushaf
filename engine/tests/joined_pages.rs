//! A page where two sūrahs meet, read and packed under the reader's way between them (docs/decisions.md: the reading
//! shown joins nothing). Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::joins::KEY;
use mushaf_engine::layout::{LAYOUTS, Layout};
use mushaf_engine::pack;
use mushaf_engine::page::Render;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::span::{Chosen, Ref};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static X: LazyLock<Render> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    let m = Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap();
    let l = Layout::load(Path::new(".."), &sources, m.e, LAYOUTS[0]).unwrap();
    Render { m, l }
});
fn rawi(r: &str) -> Rawi {
    Rawi::parse(r).unwrap()
}
fn choice(of: &[(&str, &str)]) -> Chosen {
    of.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect()
}

/// Page 50 opens with 3:1, and 2:286 ends page 49.
#[test]
fn a_page_that_opens_a_surah_reads_the_word_before_it_only_where_they_are_joined() {
    let read = |page, way: &[(&str, &str)]| {
        let got = X.read_of(rawi("warsh"), X.l.page(page).unwrap(), &choice(way)).unwrap();
        (got.at, got.stop)
    };
    let end = X.l.page(50).map(|rows| mushaf_engine::page::words_of(rows).last().unwrap().last().unwrap()).unwrap();
    let from = |s: u32, a: u32| Ref::between((s, a), (end.surah(), end.ayah()));
    assert_eq!(read(50, &[]), (from(3, 1), Some(false)));
    assert_eq!(read(50, &[(KEY, "sakt")]), (from(3, 1), Some(false)));
    assert_eq!(read(50, &[(KEY, "wasl")]), (from(2, 286), Some(false)));
    // the page that ends the sūrah stops there, unless it is joined
    assert_eq!(read(49, &[]).1, None);
    assert_eq!(read(49, &[(KEY, "wasl")]).1, Some(false));
}

fn ways(r: &str, page: u32) -> Option<Vec<String>> {
    let (p, _) = pack::build(&X, rawi(r), page).unwrap();
    p.keys.into_iter().find(|k| k.0 == KEY).map(|k| k.1)
}

#[test]
fn a_pack_offers_the_ways_where_a_surah_ends_on_its_page() {
    assert_eq!(ways("khalaf_an_hamzah", 596).unwrap(), ["none", "wasl"]);
    assert_eq!(ways("khalaf_an_hamzah", 300), None); // (no sūrah's end on it)
    assert!(ways("warsh", 598).is_some()); // (his naql at 96:19:5, whose last letter stands before the sajdah sign)
}

/// Warsh's page that ends its sūrah: joined, it has no stop, so that the longer badal, which the stop's qaṣr would
/// refuse, is read; a pack without the words that change with the way is another page.
#[test]
fn a_joined_page_of_a_pack_is_the_engines() {
    let warsh = rawi("warsh");
    let ends = |p: &u32| X.read_of(warsh, X.l.page(*p).unwrap(), &Chosen::new()).unwrap().stop.is_none();
    let page = (596..604).find(ends).unwrap();
    let (mut p, _) = pack::build(&X, warsh, page).unwrap();
    let same = |p: &pack::Pack, c: &Chosen| p.resolve(c).unwrap() == X.page(warsh, page, c).unwrap();
    let wasl = choice(&[(KEY, "wasl")]);
    assert!(same(&p, &wasl) && same(&p, &choice(&[(KEY, "wasl"), ("badal", "tul")])));
    let k = p.keys.iter().position(|k| k.0 == KEY).unwrap();
    p.var.retain(|_, v| !v.0.contains(&k));
    assert!(!same(&p, &wasl));
}
