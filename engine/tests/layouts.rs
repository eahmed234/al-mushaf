//! The layouts: a word is read alike whichever page it stands on, and a pack has the words beside its page's edges. Needs the
//! built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::layout::{LAYOUTS, Layout};
use mushaf_engine::pack::{self, At, Pack, packed};
use mushaf_engine::page::{Item, Own, Render, View, WordItem, words_of};
use mushaf_engine::prove::{self, REFUSED};
use mushaf_engine::random::Random;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::slot::Slot;
use mushaf_engine::span::Chosen;
use rayon::prelude::*;
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static X: LazyLock<[Render; 4]> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    let e = Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap().e;
    LAYOUTS.map(|name| Render { m: Mushaf::new(e), l: Layout::load(Path::new(".."), &sources, e, name).unwrap() })
});
const RUWAT: [&str; 6] = ["hafs", "warsh", "khalaf_an_hamzah", "susi", "ruways", "ibn_wardan"];

fn rawi(r: &str) -> Rawi {
    Rawi::parse(r).unwrap()
}
fn slot(s: &str) -> Slot {
    Slot::parse(s).unwrap()
}
fn page(x: &Render, r: Rawi, n: u32) -> View<u32> {
    x.page(r, n, &Chosen::new()).unwrap()
}

#[test]
fn the_pages_there_are() {
    for (x, (name, a, b)) in X.iter().zip([("madinah15", 1, 604), ("indopak13", 2, 848), ("indopak16", 2, 549), ("indopak15", 2, 611)]) {
        assert_eq!((x.l.name, x.l.numbers()), (name, a..=b));
        assert_eq!([a - 1, b + 1].map(|n| x.l.page(n).unwrap_err()), [a - 1, b + 1].map(|n| format!("{name}: page {n} not in {a}-{b}")));
    }
    let a = &X[0].l;
    assert_eq!(["7:111:2", "26:36:2"].map(|s| a.page_of(slot(s))), [Some(164), Some(368)]);
    assert!(Layout::load(Path::new(".."), Path::new("../sources"), X[0].m.e, "madinah16").is_err());
}

/// A header the print has the basmalah in carries it as its text, and no other does: al-Baqarah's has it on the line below
/// in every layout, Āl ʿImrān's in all but the 16 lines (that print's page 46, row 4).
#[test]
fn a_basmalah_in_the_header() {
    LazyLock::force(&X); // (it loads on every thread: not from one of them)
    let heads = |k: usize, n: u32| -> Vec<_> {
        let of = page(&X[k], rawi("hafs"), n).lines.into_iter().filter(|l| l.kind == "surah_header" || l.kind == "basmalah");
        of.map(|l| (l.kind.to_string(), l.surah, l.text.is_some())).collect()
    };
    let (head, line) = (|s, t| ("surah_header".to_owned(), Some(s), t), |s| ("basmalah".to_owned(), Some(s), true));
    assert_eq!(heads(2, 46), [head(3, true)]);
    assert_eq!([heads(0, 50), heads(1, 68), heads(3, 51)], [(); 3].map(|_| [head(3, false), line(3)]));
    assert_eq!(heads(2, 3), [head(2, false), line(2)]);
    assert_eq!(heads(2, 169), [head(9, false)]);
    let all = |k: usize| X[k].l.numbers().into_par_iter().flat_map_iter(|n| heads(k, n)).filter(|h| h.2).count();
    assert_eq!([0, 1, 2, 3].map(all), [112; 4]);
}

/// al-Kisāʾī's two at 55:56:5 and 55:74:2: a ḍammah at one and a kasrah at the other (wafi 365-366, budur 311). On the 16-line
/// layout's page 481, which has both words, the pack refuses the like pairs as the engine does; on the Madinah print's 533 and
/// 534 each page has one word and reads both its ways, and the pair is the whole reading's to refuse.
#[test]
fn two_farsh_words_tied_on_one_page_and_on_two() {
    let words = ["farsh:55:56:5", "farsh:55:74:2"];
    for r in ["abul_harith", "duri_kisai"] {
        let of = |x: &Render, n: u32| pack::build(x, rawi(r), n).unwrap().0;
        let mut p = of(&X[2], 481);
        let ways: Vec<Vec<String>> = words.iter().map(|w| p.keys.iter().find(|k| k.0 == *w).unwrap().1.clone()).collect();
        assert_ne!(ways[0][0], ways[1][0], "{r}: the defaults");
        let pairs = || (0..4).map(|n| [ways[0][n / 2].clone(), ways[1][n % 2].clone()]);
        let choice = |w: &[String; 2]| -> Chosen { words.iter().map(|k| k.to_string()).zip(w.iter().cloned()).collect() };
        for w in pairs() {
            let (engine, pack, c) = (X[2].page(rawi(r), 481, &choice(&w)), p.resolve(&choice(&w)), choice(&w));
            if w[0] == w[1] {
                assert!(engine.unwrap_err().contains(REFUSED) && pack.is_err(), "{r} {w:?}");
                assert_eq!(X[2].m.refused_by(rawi(r), &c).unwrap().len(), 1, "{r} {w:?}: over the whole reading");
            } else {
                assert_eq!(pack.unwrap(), engine.unwrap(), "{r} {w:?}");
                assert!(X[2].m.refused_by(rawi(r), &c).unwrap().is_empty(), "{r} {w:?}");
            }
        }
        let wrong = |p: &Pack| prove::rows(&X[2], p, 4096, 2000, &mut Random::new("tie")).unwrap().failures.len();
        assert_eq!(wrong(&p), 0);
        // broken input: the row gone from the page, the like pairs are read, and the proof says so
        p.constraints.clear();
        assert!(pairs().all(|w| p.resolve(&choice(&w)).is_ok()) && wrong(&p) > 0, "{r}");
        for (n, w, ways) in [(533, words[0], &ways[0]), (534, words[1], &ways[1])] {
            let p = of(&X[0], n);
            assert!(p.constraints.is_empty(), "{r} {n}");
            for v in ways {
                let c = Chosen::from([(w.to_string(), v.clone())]);
                assert_eq!(p.resolve(&c).unwrap(), X[0].page(rawi(r), n, &c).unwrap(), "{r} {n}");
            }
        }
    }
}

/// The word items of a page, their rules by content. A rule between two words that a page's edge parts is on both pages: on
/// the far one as `off_page`, and on its own with a note of the letter that is not there. Where that is its only letter it
/// has placed none, and a bar stands for it. These follow the page and not the reading, and are left out.
type Said = WordItem<Own>;
fn said(x: &Render, r: Rawi, n: u32) -> Vec<Said> {
    let v = packed(&page(x, r, n)).unwrap();
    let cut: HashSet<At> = v.words().flat_map(|w| &w.notes).filter(|n| n.kind == "mark_off_page").map(|n| n.rule).collect();
    let rules: HashMap<At, Own> = v.words().flat_map(|w| w.rules.iter().zip(0..).map(|(o, k)| {
        let at = At(w.slot, k);
        (at, Own { slot: Some(o.slot.unwrap_or(w.slot)), off_page: false, placed: o.placed || cut.contains(&at), ..o.clone() })
    })).collect();
    let name = |a| rules[&a].clone();
    let one = |w: &WordItem<At>| {
        let own = w.rules.iter().zip(0..).filter(|(o, _)| !o.off_page).map(|(_, k)| name(At(w.slot, k))).collect();
        let notes = w.notes.iter().filter(|n| n.kind != "mark_off_page").map(|n| n.named(name)).collect();
        let bars = w.bars.iter().copied().filter(|b| !cut.contains(b)).collect();
        WordItem { bars, ..w.clone() }.named(name, own, notes)
    };
    v.words().map(one).collect()
}
fn words(x: &Render, r: Rawi) -> HashMap<Slot, Said> {
    x.l.numbers().into_par_iter().flat_map_iter(|n| said(x, r, n)).map(|w| (w.slot, w)).collect()
}
fn differing(a: &HashMap<Slot, Said>, b: &HashMap<Slot, Said>) -> HashSet<Slot> {
    a.keys().chain(b.keys()).copied().filter(|s| a.get(s) != b.get(s)).collect()
}
/// The words that end a sūrah and a page.
fn ends(x: &Render) -> HashSet<Slot> {
    let last = x.l.numbers().map(|n| *words_of(x.l.page(n).unwrap()).flatten().last().unwrap());
    let spine = &x.m.e.d.spine;
    last.filter(|s| spine.get(x.m.e.d.at(*s).unwrap() + 1).is_none_or(|n| n.slot.surah() != s.surah())).collect()
}

/// But a sūrah's last word: it is read at its stop where it ends a page, and on into the next word inside one
/// (docs/decisions.md, "A page end on a verse end is read joined"). So it differs where it ends a page of one layout alone.
#[test]
fn a_word_is_read_alike_in_every_layout() {
    LazyLock::force(&X);
    let ends = X.each_ref().map(ends);
    for r in RUWAT.map(rawi) {
        let a = words(&X[0], r);
        for k in 1..X.len() {
            let edge: HashSet<Slot> = ends[0].symmetric_difference(&ends[k]).copied().collect();
            let mut b = words(&X[k], r);
            let of = differing(&a, &b);
            assert!(a.len() > 77_000 && !of.is_empty());
            let mut other: Vec<_> = of.difference(&edge).collect();
            other.sort();
            assert!(other.is_empty(), "{} {}: {other:?}", X[k].l.name, r.name());
            // the broken input: a rule of another reading, on a word inside a page
            let s = *a.keys().find(|s| !edge.contains(s) && !a[s].rules.is_empty()).unwrap();
            b.get_mut(&s).unwrap().rules[0].wajh = "another".into();
            assert!(differing(&a, &b).contains(&s));
        }
    }
}

/// Warsh's page 178 of the 13 lines ends on 6:8:6, and the naql of the next word has a letter of it: in a pack that rule is
/// the last of the page's last word.
#[test]
fn a_rule_of_the_word_after_the_page() {
    let (x, r) = (&X[1], rawi("warsh"));
    let mut v = page(x, r, 178);
    let p = pack::build(x, r, 178).unwrap().0;
    let last = p.view.words().last().unwrap();
    let of = last.rules.last().unwrap();
    assert_eq!((last.slot, of.slot, of.off_page), (slot("6:8:6"), Some(slot("6:8:7")), true));
    assert_eq!(p.resolve(&Chosen::new()).unwrap(), v);
    v.rules.as_mut().unwrap().rotate_right(1);
    assert!(packed(&v).unwrap_err().contains("out of the page's order"));
}

/// A word item's text with its pause sign.
fn text(w: &WordItem<u32>) -> Option<String> {
    WordItem { hafs: None, sajdah: None, ..w.clone() }.drawn()
}
/// `before` and `after` of a pack that are not what the pages beside it show: the last word of the one before and the first
/// of the one after, where no verse end and no sūrah's stands between.
fn wrong(x: &Render, p: &Pack) -> Vec<&'static str> {
    let across = |a: u32, b: u32| {
        let of = |n: u32| x.l.numbers().contains(&n).then(|| page(x, p.rawi, n));
        let (a, b) = (of(a)?, of(b)?);
        let items: Vec<_> = a.lines.iter().flat_map(|l| l.items.iter().flatten()).collect();
        let k = items.iter().rposition(|i| matches!(i, Item::Word(_)))?;
        let end = items[k..].iter().any(|i| matches!(i, Item::Ayah { .. }));
        let (w, y) = (a.words().last()?, b.words().next()?);
        (!end && w.slot.surah() == y.slot.surah()).then(|| (text(w), text(y)))
    };
    let before = across(p.page - 1, p.page).and_then(|t| t.0);
    let after = across(p.page, p.page + 1).and_then(|t| t.1);
    [("before", before != p.before), ("after", after != p.after)].into_iter().filter(|w| w.1).map(|w| w.0).collect()
}

/// al-Sūsī's 24:36:14 ends page 354 of the 15 lines and no verse of his. The word before Khalaf's page 23 of the 13 lines
/// opens its āyah, and is read on from the āyah before.
#[test]
fn the_words_beside_a_page() {
    LazyLock::force(&X);
    let every = [1, 2, 3].into_iter().flat_map(|l| RUWAT.iter().flat_map(move |r| X[l].l.numbers().step_by(29).map(move |n| (l, *r, n))));
    let some = every.chain([(1, "khalaf_an_hamzah", 23), (0, "susi", 354), (0, "susi", 355)]);
    let some: Vec<(&Render, Rawi, u32)> = some.map(|(l, r, n)| (&X[l], rawi(r), n)).collect();
    let packs: Vec<Pack> = some.par_iter().map(|(x, r, n)| pack::build(x, *r, *n).unwrap().0).collect();
    for ((x, r, n), p) in some.iter().zip(&packs) {
        assert_eq!(wrong(x, p), <[&str; 0]>::default(), "{} {} {n}", x.l.name, r.name());
    }
    let [.., a, b] = &packs[..] else { unreachable!() };
    assert!(a.after.is_some() && b.before.is_some());
    assert!(packs.iter().filter(|p| p.before.is_some()).count() > 20);

    // the broken inputs: a word across a verse's end, and one left out
    let k = packs.iter().position(|p| p.before.is_none() && p.page > 2).unwrap();
    let p = Pack { before: a.after.clone(), ..packs[k].clone() };
    assert_eq!(wrong(some[k].0, &p), ["before"]);
    assert_eq!(wrong(&X[0], &Pack { after: None, ..a.clone() }), ["after"]);
    // a pack with neither has no such field
    let none = Pack { before: None, after: None, ..a.clone() };
    let json = serde_json::to_value(&none).unwrap();
    assert!(json.get("before").is_none() && json.get("after").is_none());
}
