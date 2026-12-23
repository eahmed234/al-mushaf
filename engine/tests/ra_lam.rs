//! What makes a rāʾ or a lām one of Warsh's, over every word of the muṣḥaf (wafi 161-173). No Arabic word is typed
//! here: words come from the spine by slot. Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::rules::ra_lam::{cause, name_lam};
use mushaf_engine::seg::{Seg, Vowel, tag};
use mushaf_engine::slot::Slot;
use mushaf_engine::sound::heavy_lam;
use mushaf_engine::span::{Chosen, Ref};
use mushaf_engine::vocab::Key;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static M: LazyLock<Mushaf> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap()
});

const SIX: [&str; 17] = [
    "2:200:10", "18:70:12", "18:71:15", "18:83:9", "18:90:15", "20:99:13", "20:100:8", "20:113:14", "21:48:7", "25:22:9", "25:53:14",
    "25:54:9", "33:41:6", "37:3:2", "37:168:4", "65:10:16", "77:5:2",
];

fn slot(s: &str) -> Slot {
    Slot::parse(s).unwrap()
}
fn base(s: &str) -> Vec<Seg> {
    M.e.base[M.e.d.at(slot(s)).unwrap()].to_vec()
}
fn spine() -> impl Iterator<Item = (Slot, &'static [Seg])> {
    M.e.d.spine.iter().zip(&M.e.base).map(|(w, b)| (w.slot, &b[..]))
}
fn caused(w: &[Seg]) -> bool {
    (0..w.len()).any(|j| cause(w, j))
}

/// wafi 163-164: tafkhīm alone in the names, wherever the spine has them.
#[test]
fn the_names_have_tafkhim_alone() {
    let skeleton = |w: &[Seg]| w.iter().filter_map(|s| s.rasm).collect::<String>();
    let named = ["2:124:3", "3:33:7", "2:40:2", "3:33:9"].map(|s| skeleton(&base(s)));
    let warsh = Rawi::parse("warsh").unwrap();
    let mut seen = 0;
    for (s, _) in spine().filter(|(_, w)| caused(w) && named.iter().any(|n| skeleton(w).ends_with(n))) {
        seen += 1;
        let a = M.e.st.resolve(warsh, Key::TarqiqRa, s, Default::default()).unwrap();
        assert_eq!(a.values.iter().map(|v| v.name()).collect::<Vec<_>>(), ["tafkhim"], "{s}");
    }
    assert_eq!(seen, 115);
}

/// A rāʾ with the tanwīn of fatḥ after a word's first letter with kasrah and a sākin written with its sukūn (wafi
/// 164-165): the seventeen places.
#[test]
fn the_six_words_are_all_there_are() {
    let of = |w: &[Seg]| {
        let ra = |s: &Seg| s.rasm == Some('ر') && s.vowel == Some(Vowel::A) && s.tanwin.is_some();
        w.iter().position(ra).filter(|j| *j >= 2 && cause(w, *j)).is_some_and(|j| {
            w[j - 1].sukun && w[j - 2].vowel == Some(Vowel::I) && w[..j - 2].iter().all(|s| s.rasm == Some('و'))
        })
    };
    let got: Vec<Slot> = spine().filter(|(_, w)| of(w)).map(|(s, _)| s).collect();
    assert_eq!(got, SIX.map(slot));
}

/// wafi 173.
#[test]
fn the_name_is_found_at_its_places() {
    assert_eq!(spine().filter(|(_, w)| name_lam(w).is_some()).count(), 2704);
}

/// The contrasts, each a word with one letter another: the bāʾ of jarr a letter of the word (11:97:10, wafi 162), and
/// the letter of istiʿlāʾ after the rāʾ (1:6:2, wafi 166) or before it (2:61:32, wafi 163) or before the lām (97:5:4,
/// wafi 170) none.
#[test]
fn one_letter_decides() {
    let with = |s: &str, from: char, to: char| {
        let mut w = base(s);
        w.iter_mut().find(|x| x.rasm == Some(from)).unwrap().rasm = Some(to);
        w
    };
    for (s, from, to) in [("11:97:10", 'ب', 'س'), ("1:6:2", 'ط', 'ت'), ("2:61:32", 'ص', 'س')] {
        assert!(!caused(&base(s)), "{s}");
        assert!(caused(&with(s, from, to)), "{s}");
    }
    let heavy = |w: &[Seg]| (0..w.len()).any(|j| heavy_lam(w, j));
    assert!(heavy(&base("97:5:4")) && !heavy(&with("97:5:4", 'ط', 'ت')));
}

/// The two wujūh of the last lām are the stopped word's alone (wafi 172).
#[test]
fn the_stop_tag_is_on_the_stopped_word() {
    let tagged = |at, stop| {
        let c = M.e.choices(Rawi::parse("warsh").unwrap(), at, stop, &Chosen::new(), false).unwrap();
        c.ran.p.words.iter().filter(|w| w.iter().any(|s| s.has(tag::LAM_STOP))).count()
    };
    assert_eq!(tagged(Ref::ayah(2, 27), None), 0);
    assert_eq!(tagged(Ref::words(slot("2:27:14"), slot("2:27:14")), Some(true)), 1);
}
