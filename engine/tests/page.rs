//! The page view (docs/render.md, schema 5): a reshaping of the reading that a renderer with no qirāʾāt draws. Most
//! tests build a page's lines from the spine (any run of words, cut anywhere, even inside an āyah); the real pages take
//! theirs from data/layout/madinah15.json. Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::layout::{LAYOUTS, Layout, Row, RowKind};
use mushaf_engine::page::{Item, Line, Read, Render, Rule, View, WordItem, split_pause, words_of};
use mushaf_engine::rawi::Rawi;
use mushaf_engine::records::Word;
use mushaf_engine::slot::Slot;
use mushaf_engine::span::{Chosen, Ref};
use mushaf_engine::text::clusters;
use rayon::prelude::*;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static SOURCES: LazyLock<PathBuf> =
    LazyLock::new(|| std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from));
static X: LazyLock<Render> = LazyLock::new(|| {
    let m = Mushaf::load(Path::new(".."), &SOURCES.join("spine/hafs.jsonl")).unwrap();
    let l = Layout::load(Path::new(".."), &SOURCES, m.e, LAYOUTS[0]).unwrap();
    Render { m, l }
});

const KHALAF: &str = "khalaf_an_hamzah";
/// From inside an āyah to inside another: 2:17-20 are read, the page keeps its words.
const MID: (&str, &str) = ("2:17:5", "2:20:6");
/// Rules of a stop alone.
const AT_A_STOP: [&str; 2] = ["madd_arid", "hamz_waqf_final"];

fn rawi(r: &str) -> Rawi {
    Rawi::parse(r).unwrap()
}
fn slot(s: &str) -> Slot {
    Slot::parse(s).unwrap()
}
fn choice(c: &[(&str, &str)]) -> Chosen {
    c.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect()
}
/// The spine's words from one to another, nine to a line.
fn lines(first: &str, last: &str) -> Vec<Row> {
    let at = |s| X.m.e.d.at(slot(s)).unwrap();
    let on: Vec<Slot> = X.m.e.d.spine[at(first)..=at(last)].iter().map(|w| w.slot).collect();
    on.chunks(9).map(|l| Row { width: None, kind: RowKind::Text(l.to_vec()) }).collect()
}
fn rows(page: u32) -> &'static [Row] {
    X.l.page(page).unwrap()
}
fn read(r: &str, rows: &[Row], c: &Chosen) -> Vec<Word<'static>> {
    let at = X.read_of(rawi(r), rows, c).unwrap();
    X.m.read(rawi(r), at.at, at.stop, c, true).unwrap()
}
fn view_of(r: &str, rows: &[Row], words: &[Word<'static>]) -> View<u32> {
    let c = Chosen::new();
    X.view(rawi(r), None, rows, &c, words, &X.hafs(X.read_of(rawi(r), rows, &c).unwrap()).unwrap()).unwrap()
}
fn view(r: &str, rows: &[Row]) -> View<u32> {
    view_of(r, rows, &read(r, rows, &Chosen::new()))
}
fn page(r: &str, n: u32) -> View<u32> {
    X.page(rawi(r), n, &Chosen::new()).unwrap()
}
fn items(v: &View<u32>) -> impl Iterator<Item = &Item<u32>> {
    v.lines.iter().flat_map(|l| l.items.iter().flatten())
}
fn item<'a>(v: &'a View<u32>, s: &str) -> &'a WordItem<u32> {
    v.words().find(|w| w.slot == slot(s)).unwrap_or_else(|| panic!("{s} is not on the page"))
}
/// The verse ends of the page: word → number.
fn ends(v: &View<u32>) -> Vec<(String, u32)> {
    items(v).filter_map(|x| if let Item::Ayah { n, slot, .. } = x { Some((slot.to_string(), *n)) } else { None }).collect()
}
fn end(v: &View<u32>, s: &str) -> Option<u32> {
    ends(v).into_iter().find(|e| e.0 == s).map(|e| e.1)
}
fn rules(v: &View<u32>) -> &[Rule<u32>] {
    v.rules.as_ref().unwrap()
}
fn arabic(n: u32) -> String {
    n.to_string().chars().map(|c| char::from_u32('٠' as u32 + c as u32 - '0' as u32).unwrap()).collect()
}
/// The word of a whole āyah or a run of them, as it is written without its pause sign.
fn text(r: &str, at: &str, s: &str) -> String {
    let ws = X.m.read(rawi(r), Ref::parse(at).unwrap(), None, &Chosen::new(), false).unwrap();
    split_pause(ws.iter().find(|w| w.slot == slot(s)).unwrap().text.as_ref().unwrap()).unwrap().0.into_owned()
}

/// Every range of the view covers exactly the letters the reading's rules name there, and the rules are the reading's.
fn marks_differ(v: &View<u32>, words: &[Word]) -> Option<String> {
    let on: BTreeSet<Slot> = v.words().map(|w| w.slot).collect();
    let mut want = BTreeMap::new();
    let mut listed = vec![];
    for (w, r) in words.iter().flat_map(|w| w.rules.iter().map(move |r| (w, r))) {
        let at: Vec<_> = r.at.iter().filter(|a| on.contains(&a.slot) && !a.clusters.is_empty()).collect();
        if on.contains(&w.slot) || !at.is_empty() {
            listed.push((w.slot, r.cat.to_string(), r.chosen.to_string(), !at.is_empty()));
            want.extend(at.iter().map(|a| ((listed.len() as u32, a.slot), a.clusters.iter().copied().collect::<BTreeSet<_>>())));
        }
    }
    let got_rules: Vec<_> = rules(v).iter().map(|r| (r.slot, r.cat.to_string(), r.wajh.to_string(), r.placed)).collect();
    let mut got = BTreeMap::new();
    for it in v.words().filter(|w| !w.marks.is_empty()) {
        // (a sign taken out of the text is a mark of the letter before it, so the letters count alike)
        let mut starts = HashMap::from([(0, 0)]);
        let mut at = 0;
        for (i, c) in clusters(it.text.as_ref().unwrap()).iter().enumerate() {
            at += c.chars().len();
            starts.insert(at, i + 1);
        }
        for m in &it.marks {
            got.insert((m.rule, it.slot), m.cp.iter().flat_map(|r| starts[&r[0]]..starts[&r[1]]).collect());
        }
    }
    (listed != got_rules || want != got).then(|| format!("{listed:?}\n{got_rules:?}\n{want:?}\n{got:?}"))
}
fn check_marks(r: &str, rows: &[Row], v: &View<u32>) {
    assert_eq!(marks_differ(v, &read(r, rows, &Chosen::new())), None, "{r} {}", v.at);
}

/// On runs of words cut anywhere (one with a word Warsh does not read) and on pages, one of them with a ṣilah letter.
#[test]
fn the_marks_are_the_letters_the_rules_name() {
    let mid = lines(MID.0, MID.1);
    for r in ["hafs", "warsh", "susi", "khallad"] {
        check_marks(r, &mid, &view(r, &mid));
    }
    let empty = lines("40:26:8", "40:26:18");
    check_marks("warsh", &empty, &view("warsh", &empty));
    for (r, n) in [("hafs", 3), ("warsh", 3), ("susi", 3), ("hafs", 19), ("warsh", 19), ("susi", 19), ("bazzi", 2)] {
        check_marks(r, rows(n), &page(r, n));
    }
    // the broken input: one rule's letters moved by one
    let mut words = read("warsh", &mid, &Chosen::new());
    let v = view("warsh", &mid);
    let on = |s: &Slot| v.words().any(|w| w.slot == *s);
    let at = words.iter_mut().flat_map(|w| &mut w.rules).flat_map(|r| &mut r.at).find(|a| on(&a.slot) && !a.clusters.is_empty());
    at.unwrap().clusters[0] += 1;
    assert!(marks_differ(&v, &words).is_some());
}

/// The page's words are the engine's own for the āyahs read, cut to the page, in order. Ḥafṣ's 17, 18 and 19 end on it,
/// 20 does not; they are numbered in the rāwī's count (Warsh's and al-Sūsī's do not count 2:1:1: one less).
#[test]
fn a_page_cut_inside_an_ayah_keeps_only_its_words() {
    let on = lines(MID.0, MID.1);
    let of: BTreeSet<Slot> = words_of(&on).flatten().copied().collect();
    for (r, shift) in [("hafs", 0), ("khallad", 0), ("warsh", 1), ("susi", 1)] {
        let v = view(r, &on);
        assert_eq!(v.at, format!("{}-{}", MID.0, MID.1));
        let ws = X.m.read(rawi(r), Ref::parse("2:17-2:20").unwrap(), None, &Chosen::new(), false).unwrap();
        let want: Vec<_> = ws.iter().filter(|w| of.contains(&w.slot.spine())).map(|w| (w.slot, w.text.clone())).collect();
        assert_eq!(v.words().map(|w| (w.slot, w.drawn())).collect::<Vec<_>>(), want, "{r}");
        assert_eq!((want[0].0, want[want.len() - 1].0), (slot(MID.0), slot(MID.1)));
        let got: Vec<_> = items(&v).filter(|x| matches!(x, Item::Ayah { .. })).cloned().collect();
        let last = |a: u32| X.m.e.d.spine.iter().rfind(|w| (w.slot.surah(), w.slot.ayah()) == (2, a)).unwrap().slot;
        let want = [17, 18, 19].into_iter().map(|a| {
            let n = a - shift;
            Item::Ayah { n, slot: last(a), text: format!("\u{6dd}{}", arabic(n)) }
        });
        assert_eq!(got, want.collect::<Vec<_>>(), "{r}");
    }
}

/// Ḥafṣ differs nowhere; his text is given where the word's is another and nowhere else.
#[test]
fn hafs_is_given_only_where_the_text_differs() {
    let on = lines(MID.0, MID.1);
    let (h, w) = (view("hafs", &on), view("warsh", &on));
    assert!(!rules(&h).iter().any(|r| r.differs) && h.words().all(|w| w.hafs.is_none()));
    assert!(rules(&w).iter().any(|r| r.differs) && w.words().any(|w| w.hafs.is_some()));
    for it in w.words() {
        let his = &item(&h, &it.slot.to_string()).text;
        assert_eq!(it.hafs.as_ref(), Some(his).filter(|h| **h != it.text).and_then(|h| h.as_ref()), "{}", it.slot);
    }
}

/// A bar is a rule that differs and placed no letter, but of the letters' sound alone (`page_keys.rs` has the list).
#[test]
fn bars_are_the_rules_that_differ_and_placed_no_letter() {
    let on = lines(MID.0, MID.1);
    for (r, some) in [("hafs", false), ("warsh", true), ("susi", false), ("khallad", false)] {
        let v = view(r, &on);
        let said = |c: &str| c == "tarqiq_ra" || c == "taghliz_lam" || c.starts_with("kabir_");
        for it in v.words() {
            let of = |x: &&Rule<u32>| x.slot == it.slot && x.differs && !x.placed && !x.off_page && !said(&x.cat);
            assert_eq!(it.bars, rules(&v).iter().filter(of).map(|x| x.id).collect::<Vec<_>>(), "{r} {}", it.slot);
        }
        assert!(!some || v.words().any(|w| !w.bars.is_empty()));
    }
}

/// Nothing is drawn for the rāʾ and the lām; a record at Ḥafṣ's own wajh (18:70:12 with tafkhīm) does not say it
/// differs from him.
#[test]
fn the_ra_and_the_lam_have_no_bar() {
    let v = page("warsh", 301);
    let ids: BTreeSet<u32> =
        rules(&v).iter().filter(|r| r.differs && (r.cat == "tarqiq_ra" || r.cat == "taghliz_lam")).map(|r| r.id).collect();
    let barred: BTreeSet<u32> = v.words().flat_map(|w| w.bars.iter().copied()).collect();
    assert!(!ids.is_empty() && ids.is_disjoint(&barred));
    let differs = |s| rules(&v).iter().find(|r| r.cat == "tarqiq_ra" && r.slot == slot(s)).unwrap().differs;
    assert!(!differs("18:70:12") && differs("18:68:2"));
}

/// The fatḥ of a word is Ḥafṣ's whatever class of imālah it is looked up by: at 39:56:4 his word ends in its alif and that of
/// Abū Jaʿfar's two in an added yāʾ (idah 353), the difference the farsh marks. Warsh's taqlīl there does differ.
#[test]
fn a_fath_of_another_class_is_no_difference() {
    let on = lines("39:56:1", "39:56:9");
    let at = |v: &View<u32>| -> Vec<(String, String, bool)> {
        let of = |x: &&Rule<u32>| x.slot == slot("39:56:4") && x.cat.starts_with("imala_");
        rules(v).iter().filter(of).map(|x| (x.cat.to_string(), x.wajh.to_string(), x.differs)).collect()
    };
    let is = |cat: &str, wajh: &str, differs| vec![(cat.to_string(), wajh.to_string(), differs)];
    assert_eq!(at(&view("hafs", &on)), is("imala_ya", "fath", false));
    for r in ["ibn_wardan", "ibn_jammaz"] {
        let v = view(r, &on);
        assert_eq!(at(&v), is("imala_listed", "fath", false), "{r}");
        let w = item(&v, "39:56:4");
        assert!(w.bars.is_empty() && w.farsh && !w.diff.is_empty(), "{r}");
    }
    let c = choice(&[("imala_ya", "taqlil")]);
    let read = X.read_of(rawi("warsh"), &on, &c).unwrap();
    let ws = X.m.read(rawi("warsh"), read.at, read.stop, &c, true).unwrap();
    let v = X.view(rawi("warsh"), None, &on, &c, &ws, &X.hafs(read).unwrap()).unwrap();
    assert_eq!(at(&v), is("imala_ya", "taqlil", true));
}

#[test]
fn the_fields_and_the_font() {
    let v = view("warsh", &lines(MID.0, MID.1));
    let t = serde_json::to_string(&v).unwrap();
    assert_eq!(serde_json::from_str::<View<u32>>(&t).unwrap(), v);
    let j: Value = serde_json::from_str(&t).unwrap();
    let names: Vec<_> = j.as_object().unwrap().keys().collect();
    let want = ["schema", "rawi", "layout", "page", "ref", "ayah_count", "choice", "font", "signs", "ruku", "lines", "rules", "notes"];
    assert_eq!(names, want);
    assert_eq!(j["schema"], 5);
    let font = std::fs::read(SOURCES.join("digitalkhatt/digitalkhatt-js/hb-madina.otf")).unwrap();
    let sha: String = Sha256::digest(&font).iter().map(|b| format!("{b:02x}")).collect();
    let map = json!({"U+0652": "U+06DF", "U+0656": "U+08F2", "U+0657": "U+08F0", "U+065E": "U+08F1", "U+06E4": "U+034F", "U+06EA": "U+065C"});
    assert_eq!(j["font"], json!({"file": "hb-madina.otf", "sha256": sha, "map": map}));
}

/// A page cut between two words one rule marks: Warsh's naql (of the second word, a letter in the first) and al-Sūsī's
/// idghām kabīr (of the first, a letter in the second). The page starts on the second word: the letter of the first is
/// dropped with a note, and a rule of the first comes in as `off_page`.
#[test]
fn a_mark_that_falls_off_the_page() {
    for (r, cat) in [("warsh", "naql_word"), ("susi", "idgham_kabir")] {
        let ws = X.m.read(rawi(r), Ref::parse("2:1-2:60").unwrap(), None, &Chosen::new(), true).unwrap();
        let of = |w: &Word| w.rules.iter().filter(|x| x.cat == cat).flat_map(|x| &x.at).map(|a| a.slot).find(|s| *s != w.slot);
        let (own, other) = ws.iter().filter(|w| w.slot != slot("2:1:1")).find_map(|w| Some((w.slot, of(w)?))).unwrap();
        let (a, b) = (own.min(other), own.max(other));
        let to = X.m.e.d.spine[X.m.e.d.at(b).unwrap() + 20].slot;
        let on = lines(&b.to_string(), &to.to_string());
        let v = view(r, &on);
        check_marks(r, &on, &v);
        let x = rules(&v).iter().find(|x| x.cat == cat && x.slot == own).unwrap();
        assert!(x.off_page == (own == a) && x.placed, "{r}");
        assert!(v.notes.iter().flatten().any(|n| n.kind == "mark_off_page" && n.rule == x.id && n.slot == a), "{r}");
    }
}

/// Ibn Kathīr's word at 9:100:17a, which the spine does not have, stands after 9:100:17; Warsh's page has at 40:26:13,
/// which he does not read, Ḥafṣ's text and no word.
#[test]
fn a_word_added_and_a_word_not_read() {
    let on = lines("9:100:10", "9:100:24");
    let v = view("bazzi", &on);
    let ws: Vec<_> = v.words().collect();
    let k = ws.iter().position(|w| w.slot == slot("9:100:17a")).unwrap();
    assert!(ws[k - 1].slot == slot("9:100:17") && ws[k].added && ws[k].hafs.is_none());
    assert_eq!(ws[k].text, Some(text("bazzi", "9:100", "9:100:17a")));
    assert!(!view("hafs", &on).words().any(|w| w.slot.is_added()));

    let v = view("warsh", &lines("40:26:8", "40:26:18"));
    let e: Vec<_> = items(&v).filter(|x| matches!(x, Item::Empty { .. })).cloned().collect();
    assert_eq!(e, [Item::Empty { slot: slot("40:26:13"), hafs: Some(text("hafs", "40:26", "40:26:13")) }]);
    assert!(!v.words().any(|w| w.slot == slot("40:26:13")));
}

#[test]
fn a_choice_is_recorded() {
    let on = |c: &Chosen| X.page(rawi("warsh"), 3, c);
    let c = choice(&[("badal", "tul")]);
    assert_eq!(on(&c).unwrap().choice.unwrap(), BTreeMap::from([("badal".to_string(), "tul".to_string())]));
    assert_eq!(on(&Chosen::new()).unwrap().choice.unwrap(), BTreeMap::new());
    assert!(on(&choice(&[("badal", "no_such_wajh")])).is_err());
}

#[test]
fn real_pages() {
    for (n, at) in [(3, "2:6:1-2:16:11"), (19, "2:120:1-2:126:30")] {
        for r in ["hafs", "warsh", "susi"] {
            let v = page(r, n);
            assert_eq!((v.page, &*v.at, v.lines.len()), (Some(n), at, 15));
            assert!(v.notes.iter().flatten().next().is_none(), "{r} {n}");
            assert!(r != "hafs" || !rules(&v).iter().any(|x| x.differs));
        }
    }
}

/// Page 106: al-Nisāʾ ends on line 5, al-Māʾidah's header and basmalah are lines 6 and 7. The centred lines are pages 1
/// and 604's.
#[test]
fn headers_basmalahs_and_centred_lines() {
    let v = page("warsh", 106);
    assert_eq!(v.lines[4..8].iter().map(|l| &*l.kind).collect::<Vec<_>>(), ["text", "surah_header", "basmalah", "text"]);
    let bare = Line { n: 0, kind: "".into(), surah: Some(5), name: None, text: None, width: None, items: None };
    let first = |k| X.m.e.d.text(slot(&format!("1:1:{k}"))).unwrap();
    let text = (1..5).map(first).collect::<Vec<_>>().join(" ");
    let name = X.l.surahs[&5].clone();
    assert_eq!(v.lines[5], Line { n: 6, kind: "surah_header".into(), name: Some(name), ..bare.clone() });
    assert_eq!(v.lines[6], Line { n: 7, kind: "basmalah".into(), text: Some(text), ..bare });
    assert!(matches!(&v.lines[7].items.as_ref().unwrap()[0], Item::Word(w) if w.slot == slot("5:1:1")));

    let v = page("hafs", 1);
    assert_eq!((v.lines.len(), &*v.lines[0].kind), (8, "surah_header"));
    let widths: Vec<_> = v.lines[1..].iter().map(|l| l.width.unwrap()).collect();
    assert_eq!(widths, [0.475, 0.665, 0.855, 0.95, 0.855, 0.665, 0.38]);
    assert_eq!(page("hafs", 604).lines.last().unwrap().width, Some(0.5));
}

/// Ibn Wardān's 2:122:2: the eased hamzah's letter, a kashida with a dot.
#[test]
fn the_dot_letter() {
    let v = page("ibn_wardan", 19);
    let its: Vec<_> = v.words().filter(|w| !w.dot.is_empty()).collect();
    assert_eq!(its.iter().map(|w| w.slot).collect::<Vec<_>>(), [slot("2:122:2")]);
    let t: Vec<char> = its[0].text.as_ref().unwrap().chars().collect();
    for r in &its[0].dot {
        assert!(t[r[0]] == '\u{640}' && t[r[0]..r[1]].contains(&'\u{6ec}'));
    }
    assert!(page("hafs", 19).words().all(|w| w.dot.is_empty()));
}

/// The ḥizb signs stand before the print's words, the sajdah sign is out of the text and at the print's places only,
/// the line over the print's words; drawn back, Ḥafṣ's words are the reading's (sajdah page 176, 7:206:11; ḥizb page
/// 5).
#[test]
fn the_signs_of_the_prints() {
    for (r, n) in [("hafs", 176), ("hafs", 5), ("warsh", 176), ("warsh", 5), ("qalun", 341), ("hafs", 341)] {
        let (v, signs) = (page(r, n), X.l.signs(rawi(r)));
        assert_eq!(&v.signs, X.l.source(rawi(r)));
        let texts: HashMap<_, _> = read(r, rows(n), &Chosen::new()).into_iter().map(|w| (w.slot, w.text)).collect();
        let on: BTreeSet<Slot> = words_of(rows(n)).flatten().copied().collect();
        let its: Vec<_> = items(&v).collect();
        let mut hizb = BTreeSet::new();
        for (k, it) in its.iter().enumerate() {
            match it {
                Item::Hizb { slot, text } => {
                    hizb.insert(*slot);
                    assert!(text == "\u{6de}" && matches!(its[k + 1], Item::Word(w) if w.slot.spine() == *slot));
                }
                Item::Word(w) => {
                    assert!([&w.text, &w.hafs].iter().all(|t| !t.as_ref().is_some_and(|t| t.contains('\u{6e9}'))), "{r} {}", w.slot);
                    assert_eq!(w.sajdah.is_some(), signs.sajdah.contains(&w.slot), "{r} {}", w.slot);
                    assert_eq!(w.overline, signs.overline.contains(&w.slot), "{r} {}", w.slot);
                    assert!(r != "hafs" || w.drawn() == texts[&w.slot], "{}", w.slot);
                }
                _ => {}
            }
        }
        assert_eq!(hizb, on.into_iter().filter(|s| signs.hizb.contains(s)).collect(), "{r} {n}");
    }
    // Warsh has no sajdah at Ḥafṣ's 22:77:11, and his own at 41:37:19, where Ḥafṣ has none
    let sajdah = |r, s| X.l.signs(rawi(r)).sajdah.contains(&slot(s));
    assert!(sajdah("hafs", "22:77:11") && !sajdah("warsh", "22:77:11"));
    assert!(sajdah("warsh", "41:37:19") && !sajdah("hafs", "41:37:19"));
    let (k, h) = (X.l.source(rawi("khallad")), X.l.source(rawi("hafs")));
    assert!(k.file == h.file && !k.own);
}

/// No pause sign in a word's text or in Ḥafṣ's: it stands last, after a ṣilah's letter too (2:2:5 for al-Bazzī), and
/// drawn back the text is the reading's.
#[test]
fn the_pause_sign_is_out_of_the_text() {
    let mut seen = 0;
    for (r, n) in [("hafs", 3), ("warsh", 19), ("bazzi", 2), ("khallad", 32)] {
        let texts: HashMap<_, _> = read(r, rows(n), &Chosen::new()).into_iter().map(|w| (w.slot, w.text)).collect();
        let sign = |c: char| ('\u{6d6}'..='\u{6db}').contains(&c);
        for w in page(r, n).words() {
            assert!(!w.text.iter().chain(&w.hafs).any(|t| t.contains(sign)), "{r} {}", w.slot);
            assert_eq!(w.text.as_ref().and_then(|_| w.drawn()), texts[&w.slot], "{r} {}", w.slot);
            if let Some(p) = &w.pause {
                seen += 1;
                let t = w.text.as_ref().or(w.hafs.as_ref()).unwrap();
                assert!(sign(p.mark) && p.at == t.chars().count() && p.at > 0, "{r} {}", w.slot);
            }
        }
    }
    assert!(seen > 10);
    let v = page("bazzi", 2);
    let w = item(&v, "2:2:5");
    assert!(w.pause.is_some() && w.text.as_ref().unwrap().ends_with(['\u{6e5}', '\u{6e6}']));
}

/// The verse ends of the page are the rāwī's own. 1:1:4 is one in the Kūfī and the Makkī only, 1:7:4 in the others.
#[test]
fn the_verse_ends_are_the_rawis() {
    for r in ["hafs", "bazzi"] {
        let v = page(r, 1);
        let e = ends(&v);
        assert_eq!((&e[0], e.last().unwrap(), end(&v, "1:7:4")), (&("1:1:4".into(), 1), &("1:7:9".into(), 7), None));
    }
    for r in ["warsh", "susi"] {
        let v = page(r, 1);
        let e = ends(&v);
        assert_eq!((&e[0], e.last().unwrap()), (&("1:2:4".into(), 1), &("1:7:9".into(), 7)));
        assert_eq!((end(&v, "1:1:4"), end(&v, "1:7:4")), (None, Some(6)));
        // the basmalah's words are drawn, with no end after them
        let first: Vec<_> = v.lines[1].items.iter().flatten().take(4).collect();
        for (k, it) in first.iter().enumerate() {
            assert!(matches!(it, Item::Word(w) if w.slot == slot(&format!("1:1:{}", k + 1))));
        }
    }
    // an end Ḥafṣ lacks: 2:255:7 in the Madanī, the numbers after it one more; 2:219:17 for al-Sūsī
    let (w, h) = (page("warsh", 42), page("hafs", 42));
    let e = ends(&w);
    let k = e.iter().position(|e| e.0 == "2:255:7").unwrap();
    assert_eq!((end(&h, "2:255:7"), &e[k + 1]), (None, &("2:255:50".into(), e[k].1 + 1)));
    let (s, h) = (page("susi", 34), page("hafs", 34));
    assert!(end(&s, "2:219:17").is_some() && end(&h, "2:219:17").is_none());
    // an end the rāwī lacks: 2:1:1 is a verse in the Kūfī only, 2:200:24 is none of Warsh's; al-Sūsī's verse goes on
    // over page 34
    assert_eq!(ends(&h).last().unwrap().0, "2:219:26");
    assert_eq!(end(&s, "2:219:26"), None);
    let (w, h) = (ends(&page("warsh", 2)), ends(&page("hafs", 2)));
    assert_eq!(h[..2], [("2:1:1".into(), 1), ("2:2:7".into(), 2)]);
    assert_eq!(w[0], ("2:2:7".into(), 1));
    assert_eq!(w.iter().map(|e| e.1 + 1).collect::<Vec<_>>(), h[1..].iter().map(|e| e.1).collect::<Vec<_>>());
    assert!(end(&page("hafs", 31), "2:200:24").is_some() && end(&page("warsh", 31), "2:200:24").is_none());
}

/// The verse a word is in, in the rāwī's own numbering (`verse` of the catalogue): the number of the next end of the
/// sūrah, as `verseOf` of web/src/layout.ts reads it off the page.
#[test]
fn the_verse_of_a_word() {
    let verse = |r: &str, s: Slot| X.l.verse(X.m.e, rawi(r), s);
    for (r, n) in [("warsh", 2), ("warsh", 42), ("susi", 34), ("susi", 35), ("bazzi", 1), ("hafs", 34)] {
        let v = page(r, n);
        let its: Vec<_> = items(&v).collect();
        for (k, it) in its.iter().enumerate() {
            let Item::Word(w) = it else { continue };
            let next = its[k..].iter().find_map(|x| match x {
                Item::Ayah { n, slot, .. } if slot.surah() == w.slot.surah() => Some(*n),
                _ => None,
            });
            assert!(next.is_none() || verse(r, w.slot) == next, "{r} {}", w.slot);
        }
    }
    // the contrast: Ḥafṣ's verse is not the rāwī's
    assert_eq!((verse("warsh", slot("2:2:1")), verse("hafs", slot("2:2:1"))), (Some(1), Some(2)));
    assert_eq!(verse("susi", slot("2:219:26")), verse("susi", slot("2:219:17")).map(|n| n + 1));
    assert!(X.m.e.d.spine.iter().all(|w| verse("warsh", w.slot).is_some()));
}

/// A farsh place is marked only where the reading differs from Ḥafṣ's (ruled 2026-12-04; Yaʿqūb's 2:29:16 is Ḥafṣ's
/// text), and `diff` holds the letters that differ. The marked words of each page, by the reason: a page whose count
/// moves is a change to read, not a floor passed.
#[test]
fn the_farsh_marks_of_real_pages() {
    for (r, n, diff, khulf) in
        [("ruways", 5, 1, 0), ("rawh", 5, 1, 0), ("warsh", 3, 2, 0), ("ibn_wardan", 235, 3, 0), ("khallad", 1, 1, 1), ("hafs", 5, 0, 0)]
    {
        let v = page(r, n);
        let words: HashMap<_, _> = read(r, rows(n), &Chosen::new()).into_iter().map(|w| (w.slot, w)).collect();
        let (mut letters, mut alone) = (0, 0);
        for it in v.words() {
            if !it.farsh {
                assert!(it.diff.is_empty(), "{r} {}", it.slot);
                continue;
            }
            assert!(it.text.is_some() && !it.added, "{r} {}", it.slot);
            let w = &words[&it.slot];
            assert!(w.source != "hafs" || w.farsh.iter().any(|o| !o.o.base), "{r} {}", it.slot);
            let len = it.text.as_ref().unwrap().chars().count();
            assert!(it.diff.iter().all(|d| d[0] < d[1] && d[1] <= len), "{r} {}", it.slot);
            let choice = X.m.farsh_texts(rawi(r), it.slot).len() > 1;
            assert!(choice || !it.diff.is_empty(), "{r} {}", it.slot);
            // (a word with both would be counted in neither)
            letters += (!choice) as u32;
            alone += (it.diff.is_empty()) as u32;
        }
        assert_eq!((letters, alone), (diff, khulf), "{r} {n}");
    }
    let v = page("ruways", 5);
    assert!(!item(&v, "2:29:16").farsh);
    assert_eq!(item(&v, "2:28:13").diff, [[0, 2], [4, 6]]);
}

/// Ḥafṣ's first reading of 52:37:7 is the ṣād (2026-12-26), so the sīn of Qunbul and Hishām differs from it though it is the base
/// word's text (wafi 364), and is marked; the word before it, which all read alike, is not.
#[test]
fn a_base_word_is_marked_where_hafs_reads_another() {
    for r in ["qunbul", "hisham", "shuba"] {
        let v = page(r, 525);
        assert!(item(&v, "52:37:7").farsh && !item(&v, "52:37:7").diff.is_empty(), "{r}");
        assert!(!item(&v, "52:37:6").farsh, "{r}");
    }
    assert!(item(&page("hafs", 525), "52:37:7").diff.is_empty());
}

/// How each page is read, the same for every rāwī whatever his count: from the āyah before its first, in the same
/// sūrah, and on into the next page's first word unless it ends its sūrah (ruled 2026-12-12).
#[test]
fn the_span_of_every_page() {
    let none = Chosen::new();
    let spine = &X.m.e.d.spine;
    let stops: usize = (1..=604u32)
        .into_par_iter()
        .map(|n| {
            let on: Vec<Slot> = words_of(rows(n)).flatten().copied().collect();
            let (a, b) = (on[0], on[on.len() - 1]);
            let from = a.ayah() - (a.word() > 1 || a.ayah() > 1) as u32;
            let next = spine.get(X.m.e.d.at(b).unwrap() + 1);
            let ends = next.is_none_or(|w| w.slot.surah() != b.surah());
            let at = Ref::between((a.surah(), from), (b.surah(), b.ayah()));
            let want = Read { at, stop: (!ends).then_some(false) };
            for r in Rawi::all() {
                assert_eq!(X.read_of(r, rows(n), &none).unwrap(), want, "{} {n}", r.name());
            }
            ends as usize
        })
        .sum();
    assert_eq!(stops, 50);
    let opens = (2..=604).filter(|n| {
        let a = words_of(rows(*n)).next().unwrap()[0];
        (a.ayah(), a.word()) == (1, 1)
    });
    assert_eq!(opens.count(), 49);
    // the pages whose last word ends no verse of his: none in the Kūfī and the Dimashqī, 4 each for Warsh, Qālūn, al-Bazzī and
    // Qunbul, 5 in the first Madanī (al-Dūrī, al-Sūsī, Abū Jaʿfar's two), 3 in the Baṣrī (Yaʿqūb's two)
    let over = |r: Rawi| {
        let goes_on = |n: &u32| {
            let b = *words_of(rows(*n)).flatten().last().unwrap();
            let next = spine.get(X.m.e.d.at(b).unwrap() + 1).filter(|w| w.slot.surah() == b.surah());
            next.is_some_and(|w| X.l.verse(X.m.e, r, w.slot) == X.l.verse(X.m.e, r, b))
        };
        (1..=604).filter(goes_on).count()
    };
    for r in Rawi::all() {
        let want = match r.name() {
            "warsh" | "qalun" | "bazzi" | "qunbul" => 4,
            "duri_abuamr" | "susi" | "ibn_wardan" | "ibn_jammaz" => 5,
            "ruways" | "rawh" => 3,
            _ => 0,
        };
        assert_eq!(over(r), want, "{}", r.name());
    }
}

/// A verse that runs over the page (the counts other than the Kūfī) is read whole. al-Sūsī's page 354 ends on 24:36:14,
/// no end of his: his idghām kabīr goes into 24:37:1, whose first letter page 355 draws as merged into.
#[test]
fn a_verse_over_the_page() {
    let (whole, alone) = ("24:36-24:37", |s: &str| text("susi", s.rsplit_once(':').unwrap().0, s));
    let (a, b) = ("24:36:14", "24:37:1");
    let (v4, v5) = (page("susi", 354), page("susi", 355));
    for (s, v) in [(a, &v4), (b, &v5)] {
        let t = text("susi", whole, s);
        assert_ne!(t, alone(s)); // (a stop on the one, a start on the other)
        assert_eq!(item(v, s).text, Some(t));
    }
    assert!(!v5.words().any(|w| w.slot == slot(a)));
    let of: Vec<_> = rules(&v5).iter().filter(|x| x.cat == "idgham_kabir" && x.slot == slot(a)).collect();
    assert!(matches!(of[..], [x] if x.off_page && x.placed && item(&v5, b).marks.iter().any(|m| m.rule == x.id)));

    // no rule of a stop alone on the last word; read alike, Ḥafṣ's iẓhār is no difference
    for (r, n, last) in
        [("susi", 34, "2:219:26"), ("bazzi", 34, "2:219:26"), ("warsh", 85, "4:44:14"), ("susi", 258, "14:24:15"), ("warsh", 354, a)]
    {
        let v = page(r, n);
        for x in rules(&v).iter().filter(|x| x.slot == slot(last)) {
            assert!(!AT_A_STOP.contains(&&*x.cat) && !(x.cat == "idgham_kabir" && x.differs), "{r} {n} {}", x.cat);
        }
    }
}

/// A page's end is read as a verse's end inside it is (ruled 2026-12-12): the two words at each turn are those of
/// running text. Khalaf's idghām of a tanwīn, al-Sūsī's idghām kabīr and Warsh's naql.
#[test]
fn the_words_on_either_side_of_a_page_turn() {
    for (r, n, last, first) in [
        (KHALAF, 562, "67:12:9", "67:13:1"),
        (KHALAF, 202, "9:99:27", "9:100:1"),
        (KHALAF, 362, "25:32:15", "25:33:1"),
        ("susi", 16, "2:105:25", "2:106:1"),
        ("warsh", 65, "3:121:11", "3:122:1"),
    ] {
        let (v, next) = (page(r, n), page(r, n + 1));
        assert_eq!(words_of(rows(n)).last().unwrap().last(), Some(&slot(last)));
        assert_eq!(words_of(rows(n + 1)).next().unwrap()[0], slot(first));
        let ayah = |s: &str| s.rsplit_once(':').unwrap().0.to_string();
        let both = format!("{}-{}", ayah(last), ayah(first));
        assert_ne!(text(r, &ayah(first), first), text(r, &both, first), "{first}: the join gives it something");
        assert_eq!(item(&next, first).text, Some(text(r, &both, first)));
        assert_eq!(item(&v, last).text, Some(text(r, &both, last)));
        let ws = X.m.read(rawi(r), Ref::parse(&both).unwrap(), None, &Chosen::new(), true).unwrap();
        let want: BTreeSet<&str> = ws.iter().find(|w| w.slot == slot(last)).unwrap().rules.iter().map(|x| x.cat).collect();
        let got: BTreeSet<&str> = rules(&v).iter().filter(|x| x.slot == slot(last)).map(|x| &*x.cat).collect();
        assert_eq!(got, want, "{r} {last}");
        assert!(AT_A_STOP.iter().all(|c| !got.contains(c)));
        assert!(v.notes.iter().flatten().all(|x| x.kind == "mark_off_page"), "{r} {n}");
    }
}

/// Page 563 has the idghām of 67:12:9's tanwīn as a rule of the word before, its letter marked on 67:13:1, and 562 the
/// same rule on its last word; al-Sūsī's of pages 16 and 17 is on both too.
#[test]
fn the_rule_of_a_page_turn_is_on_both_pages() {
    for (r, n, last, first, cat, wajh) in [
        (KHALAF, 562, "67:12:9", "67:13:1", "idgham_ghunna", Some("bila_ghunna")),
        ("susi", 16, "2:105:25", "2:106:1", "idgham_kabir", None),
    ] {
        let (v, next) = (page(r, n), page(r, n + 1));
        let off: Vec<_> = rules(&next).iter().filter(|x| x.off_page).collect();
        assert!(matches!(off[..], [x] if x.cat == cat && x.slot == slot(last) && x.placed), "{r} {off:?}");
        assert!(wajh.is_none_or(|w| off[0].wajh == w));
        assert!(rules(&v).iter().any(|x| x.slot == slot(last) && x.cat == cat && x.wajh == off[0].wajh), "{r}");
        assert!(!next.words().any(|w| w.slot == slot(last)));
        let on: Vec<_> = item(&next, first).marks.iter().map(|m| m.rule).collect();
        assert!(if r == KHALAF { on == [off[0].id] } else { on.contains(&off[0].id) }, "{r} {on:?}");
    }
}

/// No page joins two sūrahs: one that ends a sūrah reads its last word at its stop, one that opens a sūrah reads its
/// first word as the verse alone. A rule's letters fit the stop form (321: 20:135:11, 584: 79:46:9).
#[test]
fn a_page_that_ends_a_surah_and_one_that_opens_it() {
    let v = page(KHALAF, 49);
    let last = *words_of(rows(49)).last().unwrap().last().unwrap();
    assert!(rules(&v).iter().any(|x| x.slot == last && x.cat == "madd_arid"));
    let first = words_of(rows(50)).next().unwrap()[0];
    assert_eq!(first, slot("3:1:1"));
    assert_eq!(item(&page(KHALAF, 50), "3:1:1").text, Some(text(KHALAF, "3:1", "3:1:1")));
    for (n, s) in [(321, "20:135:11"), (584, "79:46:9")] {
        let v = page(KHALAF, n);
        assert!(v.notes.iter().flatten().next().is_none(), "{n}");
        let w = item(&v, s);
        let len = w.text.as_ref().unwrap().chars().count();
        assert!(w.marks.iter().flat_map(|m| &m.cp).all(|c| c[0] < c[1] && c[1] <= len), "{n}");
    }
    // the broken input: a letter past the stop form is reported
    let mut ws = read(KHALAF, rows(321), &Chosen::new());
    let w = ws.iter().find(|w| w.slot == slot("20:135:11")).unwrap();
    assert!(w.waqf.is_some());
    let (s, past) = (w.slot, clusters(w.text.as_ref().unwrap()).len());
    let at = ws.iter_mut().flat_map(|w| &mut w.rules).flat_map(|r| &mut r.at).find(|a| a.slot == s && !a.clusters.is_empty());
    at.unwrap().clusters = vec![past];
    let v = view_of(KHALAF, rows(321), &ws);
    assert_eq!(v.notes.iter().flatten().map(|n| &*n.kind).collect::<Vec<_>>(), ["mark_cluster_out_of_range"]);
}

/// Ḥafṣ by other ways, with nothing chosen, is Ḥafṣ: no rule differs and no word has a bar. A ghunnah or a sakt chosen differs,
/// and on its letter. Pages 2 and 16.
#[test]
fn a_reading_beside_the_twenty_differs_only_where_it_is_chosen() {
    let of = |n: u32, c: &[(&str, &str)]| {
        let c: Chosen = c.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect();
        let v = X.page(rawi("hafs-tayyibah"), n, &c).unwrap();
        let differ: Vec<_> = v.rules.iter().flatten().filter(|r| r.differs).map(|r| (r.cat.to_string(), r.placed)).collect();
        let bars = v.lines.iter().flat_map(|l| l.items.iter().flatten()).filter(|i| matches!(i, Item::Word(w) if !w.bars.is_empty())).count();
        (differ, bars)
    };
    for n in [2, 16] {
        assert_eq!(of(n, &[]), (vec![], 0), "{n}");
        let (differ, bars) = of(n, &[("ghunna_lam_ra", "ghunna")]);
        assert_eq!((differ, bars), (vec![("ghunna_lam_ra".into(), true); 2], 0), "{n}");
    }
    assert!(!of(16, &[("sakt_mawsul", "sakt")]).0.is_empty());
}
