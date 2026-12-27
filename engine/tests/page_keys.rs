//! What a page's view and the catalogue of options say of a key beside its values. Needs the built sources: `../sources`, or
//! `MUSHAF_SOURCES`.
use mushaf_engine::api::{self, Mushaf};
use mushaf_engine::catalogue::catalogue;
use mushaf_engine::labels::Labels;
use mushaf_engine::layout::{LAYOUTS, Layout};
use mushaf_engine::pack;
use mushaf_engine::page::{Render, View, words_of};
use mushaf_engine::rawi::Rawi;
use mushaf_engine::slot::Slot;
use mushaf_engine::span::Chosen;
use std::collections::BTreeSet;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static RENDER: LazyLock<Render> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    let m = Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap();
    let l = Layout::load(Path::new(".."), &sources, m.e, LAYOUTS[0]).unwrap();
    Render { m, l }
});

/// The keys whose rules the web app's checks expect no bar of (`NO_BAR` of web/test/view_checks.ts).
fn no_bar() -> BTreeSet<String> {
    let ts = std::fs::read_to_string("../web/test/view_checks.ts").unwrap();
    let list = ts.split_once("NO_BAR = new Set([").unwrap().1.split_once("])").unwrap().0;
    list.split('"').skip(1).step_by(2).map(str::to_owned).collect()
}
/// The rules of the page that differ and placed no letter, by whether a bar is drawn for them.
fn unplaced(v: &View<u32>, bar: bool) -> BTreeSet<String> {
    let drawn: BTreeSet<u32> = v.words().flat_map(|w| w.bars.iter().copied()).collect();
    let rules = v.rules.iter().flatten().filter(|r| r.differs && !r.placed && !r.off_page && drawn.contains(&r.id) == bar);
    rules.map(|r| r.cat.to_string()).collect()
}

/// The ways of al-Sūsī's merged letter, and Abū Jaʿfar's ikhfāʾ before غ and خ (p. 17: 2:110:8), are said on the word's card and
/// drawn with no sign, not even a bar (decisions.md, Rendering, "Stops"; idah 138); the web app's list is the engine's.
#[test]
fn the_rules_that_are_only_said_have_no_bar() {
    let (mut said, mut barred) = (BTreeSet::new(), BTreeSet::new());
    for (r, page) in [("susi", 3), ("susi", 6), ("susi", 8), ("susi", 9), ("susi", 14), ("susi", 19), ("susi", 42), ("warsh", 19), ("ibn_wardan", 17)] {
        let v = RENDER.page(Rawi::parse(r).unwrap(), page, &Chosen::new()).unwrap();
        said.extend(unplaced(&v, false));
        barred.extend(unplaced(&v, true));
    }
    assert_eq!(said, no_bar());
    // the contrast: other rules the page places on no letter have their bar
    assert!(!barred.is_empty() && barred.is_disjoint(&said), "{barred:?}");
}

/// The catalogue gives a link's order of the values, the file's, where the default is put before it, and none elsewhere.
#[test]
fn the_catalogue_names_the_links_order() {
    let root = Path::new("..");
    let (labels, places) = (Labels::load(root).unwrap(), api::places(root).unwrap());
    for (r, s, moved) in [("bazzi", "12:80:2", true), ("duri_abuamr", "12:19:8", false)] {
        let (r, s) = (Rawi::parse(r).unwrap(), Slot::parse(s).unwrap());
        let page = (1..=604).find(|p| words_of(RENDER.l.page(*p).unwrap()).any(|x| x.contains(&s))).unwrap();
        let c = catalogue(&RENDER, r, &[pack::build(&RENDER, r, page).unwrap()], &labels, &places).unwrap();
        let k = c.keys.iter().find(|k| k.slot == Some(s)).unwrap();
        let file: Vec<String> = RENDER.m.e.file_groups(r, s).map(|g| g.key()).collect();
        let read: Vec<String> = k.wujuh.iter().map(|w| w.wajh.clone()).collect();
        assert_eq!(read != file, moved, "{s}");
        assert_eq!(k.link, moved.then_some(file), "{s}");
    }
}
