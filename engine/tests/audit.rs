//! What `./mushaf audit` holds (`engine/src/audit.rs`): each invariant is handed a sound reading, which passes, and the same
//! one broken, which it names; and the register: a contradiction it lacks fails the run, so does one it has that is gone,
//! and a register that is not well formed is an error. Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::madd_place::Stopped;
use mushaf_engine::api::Mushaf;
use mushaf_engine::audit::{self, Asks, Did, Fault, Line, Offer, Proper, Register, Seen, Tie, Written};
use mushaf_engine::decode::decode;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::seg::{Id, Seg, Word};
use mushaf_engine::slot::Slot;
use mushaf_engine::span::{Chosen, Ref};
use mushaf_engine::vocab::{Key, Val};
use mushaf_engine::words;
use std::borrow::Cow;
use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::LazyLock;

fn sources() -> PathBuf {
    let s = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    std::path::absolute(s).unwrap()
}
fn load(root: &Path) -> Mushaf {
    Mushaf::load(root, &sources().join("spine/hafs.jsonl")).unwrap()
}
static M: LazyLock<Mushaf> = LazyLock::new(|| load(Path::new("..")));

fn rawi(r: &str) -> Rawi {
    Rawi::parse(r).unwrap()
}
fn slot(s: &str) -> Slot {
    Slot::parse(s).unwrap()
}
fn found(f: impl Fn(&mut Vec<Fault>)) -> Vec<Fault> {
    let mut out = vec![];
    f(&mut out);
    out
}

// --- a word's letters and its lines ----------------------------------------------------------------------------------

/// A word of the spine, its letters numbered from 1.
fn letters(s: &str) -> Vec<Seg> {
    let w = decode(M.e.d.text(slot(s)).unwrap()).unwrap();
    w.segs.into_iter().zip(1..).map(|(s, n)| Seg { id: Id(n), ..s }).collect()
}
fn hamzahs(w: &[Seg]) -> Vec<usize> {
    (0..w.len()).filter(|j| w[*j].hamzah.is_some()).collect()
}
fn line(key: &str, value: &str, letter: usize) -> Line {
    let (key, value) = (Key::parse(key).unwrap(), Val::parse(value).unwrap());
    Line { i: 0, word: 0, key, value, letter: Id(letter as u32 + 1), about: vec![], own: vec![], gone: false }
}
/// One word with one line. `before`: it is stopped on, and was so before its stop form.
fn seen(w: &[Seg], l: Line, before: Option<&[Seg]>, f: fn(&Seen, &mut Vec<Fault>)) -> Vec<Fault> {
    let slots = [slot("2:264:12")];
    let s = Seen {
        under: String::new(),
        slots: &slots,
        words: Cow::Owned(vec![Word::new(w.to_vec())]),
        first: &[1],
        lines: vec![l],
        unlisted: vec![],
        stop: before.map(|_| 0),
        before: before.map(<[Seg]>::to_vec),
    };
    found(|out| f(&s, out))
}

/// 2:264:12, with a hamzah inside and one at its end; a value of each family is broken by the state of its one letter.
#[test]
fn a_line_says_what_is_drawn() {
    let w = letters("2:264:12");
    let h = hamzahs(&w)[0];
    let says =
        |w: &[Seg], key: &str, value: &str, j: usize| seen(w, line(key, value, j), None, audit::line_says_drawn).len();
    let with = |j: usize, f: fn(&mut Seg)| {
        let mut x = w.clone();
        f(&mut x[j]);
        x
    };
    let (eased, gone) = (with(h, |s| s.tashil = true), with(h, |s| s.hamzah = None));
    // (hamzah: full, eased, none)
    for (value, right, wrong) in [("tahqiq", &w, &eased), ("tashil", &eased, &gone), ("ibdal", &gone, &w)] {
        assert_eq!((says(right, "hamzatayn", value, h), says(wrong, "hamzatayn", value, h)), (0, 1), "{value}");
    }
    // (a vowel letter: tilted or flat; its vowel; its madd; its sukūn)
    let tilted = with(0, |s| s.imala = true);
    assert_eq!((says(&tilted, "imala_nas", "imala", 0), says(&w, "imala_nas", "imala", 0)), (0, 1));
    assert_eq!((says(&w, "imala_nas", "fath", 0), says(&tilted, "imala_nas", "fath", 0)), (0, 1));
    let still = with(0, |s| (s.vowel, s.sukun) = (None, true));
    assert_eq!((says(&w, "idgham_kabir_mim", "izhar", 0), says(&still, "idgham_kabir_mim", "izhar", 0)), (0, 1));
    assert_eq!((says(&still, "idgham_ra_lam", "izhar", 0), says(&w, "idgham_ra_lam", "izhar", 0)), (0, 1));
    let (long, short) = (with(1, |s| s.madd = true), with(1, |s| s.madd = false));
    assert_eq!((says(&long, "munfasil", "tawassut", 1), says(&short, "munfasil", "tawassut", 1)), (0, 1));
    assert_eq!((says(&w, "silah_ha", "none", 0), says(&w, "silah_ha", "silah", 0)), (0, 1));
    let sakt = with(0, |s| s.sakt = true);
    assert_eq!((says(&sakt, "sakt_huruf", "sakt", 0), says(&w, "sakt_huruf", "sakt", 0)), (0, 1));
    // a listed word's line, asked at the first letter for a hamzah further in
    let listed = |w: &[Seg]| {
        let about = vec![Id(h as u32 + 1)];
        seen(w, Line { about, ..line("hamz_mufrad_listed", "tahqiq", 0) }, None, audit::line_says_drawn)
    };
    assert!(listed(&w).is_empty());
    assert!(
        matches!(&listed(&eased)[..], [f] if f.check == "line_says_drawn" && f.key == "hamz_mufrad_listed"),
        "{:?}",
        listed(&eased)
    );
    // a line the stopped word does not list says nothing
    assert!(seen(&eased, Line { gone: true, ..line("hamzatayn", "tahqiq", h) }, None, audit::line_says_drawn).is_empty());
}

/// The stop changes the last hamzah: it takes that one's line and leaves the other's.
#[test]
fn a_stop_takes_the_line_of_the_hamzah_it_changed_alone() {
    let w = letters("2:264:12");
    let [first, last] = hamzahs(&w)[..] else { panic!("two hamzahs") };
    let mut stopped = w.clone();
    stopped[last] = Seg { madd: true, ..Seg::small(mushaf_engine::seg::Small::Alif) };
    let lost = |j: usize, gone: bool| {
        let about = vec![Id(j as u32 + 1)];
        seen(&stopped, Line { about, gone, ..line("hamz_mufrad_listed", "tahqiq", 0) }, Some(&w), audit::lost_line)
    };
    assert!(lost(last, true).is_empty() && lost(first, false).is_empty());
    assert!(matches!(&lost(first, true)[..], [f] if f.check == "lost_line"), "{:?}", lost(first, true));
}

/// A munfaṣil whose hamzah is in the word is met at a stop: its line goes only where the form changes that hamzah. One at the
/// word's end goes with the next word.
#[test]
fn a_stop_keeps_the_munfasil_inside_the_word() {
    let w = letters("2:21:1");
    let h = hamzahs(&w)[0];
    let mut eased = w.clone();
    eased[h].tashil = true;
    let lost = |stopped: &[Seg], at: usize, gone: bool| {
        seen(stopped, Line { gone, ..line("munfasil", "tawassut", at) }, Some(&w), audit::lost_line).len()
    };
    assert_eq!((lost(&w, h - 1, true), lost(&w, h - 1, false)), (1, 0));
    assert_eq!((lost(&eased, h - 1, true), lost(&w, w.len() - 1, true)), (0, 0));
}

/// هُدٗى is stopped on with an alif, and has the line of it; without one, or with one the stop does not list, it is named. Not on a
/// passage read on, nor of a word of no imālah, nor of a yāʾ that is read as one.
#[test]
fn an_alif_read_at_a_stop_has_its_line() {
    use mushaf_engine::seg::tag;
    let named = |s: &str, l: Line, stop: bool, f: fn(&mut Vec<Seg>)| {
        let mut w = letters(s);
        f(&mut w);
        let of = |s: &Seen, out: &mut Vec<Fault>| out.extend(audit::stop_imala(s).map(|what| Fault { check: "stop_imala", slot: slot("2:2:6"), key: "".into(), under: "".into(), what }));
        seen(&w, l, stop.then_some(&w[..]), of).len()
    };
    let own = || line("imala_ya", "imala", 1);
    assert_eq!((named("2:2:6", own(), true, |_| {}), named("2:2:6", line("dabt", "izhar", 1), true, |_| {})), (0, 1));
    assert_eq!((named("2:2:6", Line { gone: true, ..own() }, true, |_| {}), named("2:2:6", line("dabt", "izhar", 1), false, |_| {})), (1, 0));
    let none = |w: &mut Vec<Seg>| w[1].tags = w[1].tags | tag::NEVER_MUMAL;
    assert_eq!(named("2:2:6", line("dabt", "izhar", 1), true, none), 0);
}

/// The word before a stop by naql: a sākin consonant, a līn letter and a mīm have the hamzah's vowel; a tanwīn and a letter's name are
/// as they were; the plural's mīm and a vowelled letter take none. Each written otherwise is named.
#[test]
fn the_word_before_a_stop_by_naql_has_the_vowel() {
    use mushaf_engine::seg::{tag, Vowel};
    let named = |was: &[Seg], now: &[Seg]| audit::stop_naql(was, now, Some(Vowel::A)).is_some();
    let with = |w: &[Seg], j: usize, f: fn(&mut Seg)| {
        let mut w = w.to_vec();
        f(&mut w[j]);
        w
    };
    let took: fn(&mut Seg) = |s| (s.sukun, s.vowel, s.sakt) = (false, Some(Vowel::A), false);
    let other: fn(&mut Seg) = |s| (s.sukun, s.vowel) = (false, Some(Vowel::I));
    let sakt: fn(&mut Seg) = |s| s.sakt = true;
    // (أَوۡ, whose wāw is a līn letter; خَلَوۡاْ, its silent alif after it; مَنۡ; أَلَمۡ)
    for (s, back) in [("2:74:9", 1), ("2:14:8", 2), ("2:62:8", 1), ("2:33:9", 1)] {
        let w = letters(s);
        let j = w.len() - back;
        let right = with(&w, j, took);
        assert!(!named(&w, &right) && !named(&with(&w, j, sakt), &right), "{s}");
        assert!(named(&w, &w) && named(&w, &with(&w, j, other)) && named(&w, &with(&right, j, sakt)), "{s}");
        assert!(named(&w, &with(&right, 0, |s| s.shadda = true)), "{s}: another letter changed");
    }
    let plural = with(&letters("2:33:9"), 2, |s| s.tags |= tag::MIM_JAM);
    assert!(named(&plural, &plural) && named(&plural, &with(&plural, 2, took)));
    let vowelled = with(&letters("2:62:8"), 1, took);
    assert!(named(&vowelled, &vowelled));
    // عَذَابٌ, and the mīm of الٓمٓ
    let tanwin = letters("2:10:8");
    assert!(!named(&tanwin, &tanwin) && named(&tanwin, &with(&tanwin, tanwin.len() - 1, |s| s.tanwin = None)));
    let c = M.e.choices(rawi("khalaf_an_hamzah"), Ref::words(slot("29:1:1"), slot("29:2:1")), Some(true), &Chosen::new(), false).unwrap();
    let name = c.ran.p.words[0].to_vec();
    assert!(!named(&name, &name) && named(&name, &with(&name, name.len() - 1, took)));
}

/// Each maddah of a stopped word has a length: its rule's, its form's name's, the lāzim's, or none that the stop reaches.
#[test]
fn a_maddah_at_a_stop_has_a_length() {
    let left = |text: &str, lines: &[(&str, &str)], form: Option<&str>, parted: bool, length: Option<&str>| {
        audit::stop_length(text, lines, &Stopped { form, parted, length }, false).is_some()
    };
    let (long, munfasil) = (Some("ishba"), [("munfasil", "ishba")]);
    // يَٰٓأَيُّهَا with its rule and without it
    let inner = "يَٰٓأَيُّهَا";
    assert!(!left(inner, &munfasil, None, false, None) && left(inner, &[], None, false, None));
    // the eased hamzah of أُوْلَٰٓئِكَ: by the form's name, and by one that says nothing of a madd
    let eased = "أُوْلَٰٓي۬كَ";
    assert!(!left(eased, &[], Some("tashil_madd"), false, long) && left(eased, &[], Some("tashil"), false, None));
    // two of them, and a name for one alone
    let two = "هَٰٓو۬لَآ";
    assert!(!left(two, &[], Some("tashil_madd+ibdal_madd"), false, long) && left(two, &[], Some("ibdal_madd"), false, long));
    // the end of a munfaṣil when joined, and a maddah there that nothing explains
    let end = "تَاتِينَآ";
    assert!(!left(end, &[], Some("ibdal"), true, None) && left(end, &[], Some("ibdal"), false, None));
}

/// The sakt before the hamzah that opens the stopped word is the word before's line: it goes where the stop changes that
/// hamzah, and only there.
#[test]
fn a_stop_takes_the_sakt_of_the_word_before() {
    let (w, x) = (letters("2:104:11"), letters("2:104:12"));
    assert_eq!(hamzahs(&x)[..1], [0]);
    let n = w.len() as u32;
    let x: Vec<Seg> = x.into_iter().map(|s| Seg { id: Id(s.id.0 + n), ..s }).collect();
    let mut eased = x.clone();
    eased[0].tashil = true;
    let slots = [slot("2:104:11"), slot("2:104:12")];
    let of = |stopped: &[Seg], gone: bool, f: fn(&Seen, &mut Vec<Fault>)| {
        let s = Seen {
            under: String::new(),
            slots: &slots,
            words: Cow::Owned(vec![Word::new(w.clone()), Word::new(stopped.to_vec())]),
            first: &[1, n + 1],
            lines: vec![Line { gone, ..line("sakt_mafsul", "sakt", w.len() - 1) }],
            unlisted: vec![],
            stop: Some(1),
            before: Some(x.clone()),
        };
        found(|out| f(&s, out)).len()
    };
    assert_eq!((of(&x, true, audit::lost_line), of(&eased, true, audit::lost_line)), (1, 0));
}

/// A rule that changed a letter that comes through, and has no line.
#[test]
fn a_changed_letter_has_a_line() {
    let w = letters("2:264:12");
    let slots = [slot("2:264:12")];
    let of = |id: u32| {
        let words = Cow::Owned(vec![Word::new(w.clone())]);
        let unlisted = vec![(0, Key::Badal, vec![Id(id)])];
        let s = Seen {
            under: String::new(),
            slots: &slots,
            words,
            first: &[1],
            lines: vec![],
            unlisted,
            stop: None,
            before: None,
        };
        found(|out| audit::lost_line(&s, out)).len()
    };
    assert_eq!((of(1), of(99)), (1, 0)); // (99: a letter a later rule took away)
}

// --- the choices ------------------------------------------------------------------------------------------------------

/// Two words, the first with a hamzah of two ways and a farsh of two texts.
fn offer() -> Offer {
    let (a, b) = (slot("10:81:8"), slot("10:81:9"));
    let two = |x: &str, y: &str| vec![x.to_owned(), y.to_owned()];
    let did = |choice: &str, value: &str, text: &str| Did {
        choice: choice.into(),
        value: value.into(),
        texts: [(a, Some(text.to_owned()))].into(),
        feature: String::new(),
        any: true,
    };
    let ways = two("tahqiq", "tashil");
    Offer {
        under: String::new(),
        order: vec![a, b],
        list: [("hamzatayn".into(), ways.clone()), (format!("farsh:{a}"), two("x", "y"))].into(),
        apart: Default::default(),
        lines: vec![Asks { slot: a, key: Some(Key::Hamzatayn), choice: "hamzatayn".into(), ways, chosen: "tahqiq".into() }],
        reads: vec![did("hamzatayn", "tashil", "eased"), did(&format!("farsh:{a}"), "y", "y")],
        unseen: vec![Did { texts: Default::default(), any: false, ..did("badal", "tul", "") }],
    }
}

#[test]
fn a_choice_changes_what_is_read() {
    let dead = |o: &Offer| found(|out| audit::dead_choice(o, out)).iter().map(|f| f.what.clone()).collect::<Vec<_>>();
    assert!(dead(&offer()).is_empty());
    let mut o = offer();
    o.reads[0] = Did { texts: Default::default(), any: false, ..o.reads[0].clone() };
    assert_eq!(dead(&o), ["tashil changes nothing", "tahqiq and tashil are written the same"]);
    // (its line changes, and its word does not)
    o.reads[0].any = true;
    assert_eq!(dead(&o), ["tahqiq and tashil are written the same"]);
    // two texts of a farsh that are one, unless the voice tells them apart
    let mut o = offer();
    o.reads[1].texts.clear();
    assert_eq!(dead(&o), ["x and y are one reading"]);
    o.reads[1].feature = "ishmam".into();
    assert!(dead(&o).is_empty());
}

#[test]
fn a_reading_is_offered_once() {
    let twice = |o: &Offer| found(|out| audit::twice_offered(o, out));
    assert!(twice(&offer()).is_empty());
    let mut o = offer();
    o.reads[1].texts = o.reads[0].texts.clone();
    assert!(matches!(&twice(&o)[..], [f] if f.check == "twice_offered" && f.slot == slot("10:81:8")), "{:?}", twice(&o));
}

/// A length of the badal that writes a word.
#[test]
fn what_the_text_does_not_show_writes_nothing() {
    let written = |o: &Offer| found(|out| audit::unseen_written(o, out));
    assert!(written(&offer()).is_empty());
    let mut o = offer();
    o.unseen[0].texts.insert(slot("10:81:9"), Some("long".into()));
    assert!(
        matches!(&written(&o)[..], [f] if f.check == "unseen_written" && f.key == "badal" && f.slot == slot("10:81:9")),
        "{:?}",
        written(&o)
    );
}

/// Warsh's 2:8:5 and 2:8:8, a hamzah kept and one a naql moved: each is written the same at every length, with no letter of
/// the badal's, and its line says the text does not show it.
#[test]
fn the_badal_is_written_one_way() {
    let read = |v: &str| {
        let c = Chosen::from([("badal".into(), v.into()), ("imala_ya".into(), "taqlil".into())]);
        let ws = M.read(rawi("warsh"), Ref::parse("2:8").unwrap(), None, &c, true).unwrap();
        [5, 8].map(|n| {
            let l = ws[n - 1].rules.iter().find(|l| l.cat == "badal").unwrap();
            assert_eq!((l.chosen, l.text_visible, l.at.len()), (v, false, 0), "2:8:{n}");
            ws[n - 1].text.clone()
        })
    };
    assert_eq!(read("qasr"), read("tawassut"));
    assert_eq!(read("qasr"), read("tul"));
}

#[test]
fn the_choices_are_the_lines() {
    let exact = |o: &Offer| found(|out| audit::choice_exact(o, out)).len();
    assert_eq!(exact(&offer()), 0);
    let mut o = offer();
    o.lines[0].ways.push("ibdal".into());
    assert_eq!(exact(&o), 1, "offered with other values than its line's");
    let mut o = offer();
    o.list.remove("hamzatayn");
    assert_eq!(exact(&o), 1, "a line of two values that is not offered");
    o.apart.insert("hamzatayn".into());
    assert_eq!(exact(&o), 0, "hidden, or tied to another key");
    // what a line says under a choice
    let said = |chosen: &str, v: &str| {
        let lines = [Asks { chosen: chosen.into(), ..offer().lines[0].clone() }];
        found(|out| audit::choice_said(&lines, &Chosen::from([("hamzatayn".into(), v.into())]), "", out)).len()
    };
    assert_eq!((said("tashil", "tashil"), said("tahqiq", "tashil"), said("ibdal", "ibdal")), (0, 1, 1));
}

/// Two words read each otherwise than the other. The broken inputs: a default pair that is not allowed, a way that stands with
/// nothing, a pair read that the row does not allow (in the whole reading, as where the words are on two pages; in one passage),
/// and one refused that it does.
#[test]
fn a_tie_of_farsh_words_is_held() {
    let pair = |a: &str, b: &str| vec![a.to_owned(), b.to_owned()];
    let both = vec![pair("u", "i"), pair("i", "u")];
    let ways = |a: &str, b: &str| pair(a, b);
    let tie = Tie {
        row: "row".into(),
        words: vec![(slot("55:56:5"), ways("u", "i")), (slot("55:74:2"), ways("i", "u"))],
        allowed: both.clone(),
        whole: both.clone(),
        passage: both,
    };
    let held = |t: &Tie| found(|out| audit::farsh_tie(t, out)).into_iter().map(|f| f.what).collect::<Vec<_>>();
    assert!(held(&tie).is_empty());
    let broken = |f: fn(&mut Tie)| {
        let mut t = tie.clone();
        f(&mut t);
        held(&t).join("; ")
    };
    assert!(broken(|t| t.words[1].1.reverse()).contains("the defaults"));
    assert!(broken(|t| t.words[0].1.push("a".into())).contains("stands with nothing"));
    assert!(broken(|t| t.whole.push(vec!["u".into(), "u".into()])).contains("not allowed, and read in the whole reading"));
    assert!(broken(|t| t.passage.push(vec!["i".into(), "i".into()])).contains("not allowed, and read in one passage"));
    assert!(broken(|t| drop(t.passage.pop())).contains("refused in one passage"));
}

// --- the text and the context -----------------------------------------------------------------------------------------

#[test]
fn a_text_is_its_letters() {
    let (text, w) = (M.e.d.text(slot("2:264:12")).unwrap(), letters("2:264:12"));
    assert_eq!(audit::round_trip(text, &w), None);
    let mut other = w.clone();
    other[0].vowel = None;
    assert!(audit::round_trip(text, &other).unwrap().contains("other letters"));
    let mut other = w.clone();
    other.iter_mut().for_each(|s| s.madd = false);
    assert!(audit::round_trip(text, &other).unwrap().contains("maddahs"));
    assert!(audit::round_trip("\u{64e}", &w).unwrap().contains("does not decode"));
}

/// A sākin letter that is read: without its sukūn it is named, and an alif, a madd letter and one merged are not.
#[test]
fn a_read_letter_is_not_bare() {
    let bare = |w: &[Seg]| {
        let (slots, words) = ([slot("2:7:1")], Cow::Owned(vec![Word::new(w.to_vec())]));
        let (under, first) = (String::new(), &[1][..]);
        let s = Seen { under, slots: &slots, words, first, lines: vec![], unlisted: vec![], stop: None, before: None };
        audit::bare_letter(&s, 0)
    };
    for sound in ["1:2:1", "1:4:1", "1:6:2", "2:3:2", "2:264:12"] {
        assert_eq!(bare(&letters(sound)), None, "{sound}");
    }
    let mut w = letters("1:2:1");
    let j = w.iter().position(|s| s.sukun).unwrap();
    w[j].sukun = false;
    assert!(bare(&w).is_some());
}

// --- a word's writing against every other's ---------------------------------------------------------------------------

fn written(r: &str, s: &str, under: &str, text: &str) -> Written {
    Written { rawi: rawi(r), slot: slot(s), under: under.into(), text: text.into() }
}
fn keys(f: &[(Rawi, Fault)]) -> Vec<String> {
    f.iter().map(|(r, f)| format!("{} {} {}", r.name(), f.slot, f.key)).collect()
}

/// Of two orders the one fewer words have is named, however many readings have it.
#[test]
fn two_marks_have_one_order() {
    let (one, other) = ("ب\u{651}\u{64E}", "ب\u{64E}\u{651}");
    let mut rows = vec![
        vec![written("hafs", "2:1:1", "", one), written("hafs", "2:2:1", "", one)],
        vec![written("rawh", "2:1:1", "", one), written("rawh", "2:3:1", "", one)],
    ];
    assert_eq!(keys(&audit::mark_order(&rows)), [""; 0]);
    rows[1].push(written("rawh", "2:4:1", "stop", other));
    rows.push(vec![written("ruways", "2:4:1", "", other), written("shuba", "2:4:1", "", other), written("warsh", "2:4:1", "", other)]);
    let named = ["rawh", "ruways", "shuba", "warsh"].map(|r| format!("{r} 2:4:1 U+064E U+0651"));
    assert_eq!(keys(&audit::mark_order(&rows)), named);
    // as many of each: neither is the order
    let two = [vec![written("hafs", "2:1:1", "", one), written("hafs", "2:2:1", "", other)]];
    assert_eq!(audit::mark_order(&two).len(), 2);
}

#[test]
fn a_letter_has_signs_that_are_known() {
    let of = |who: &str, s: &str, under: &str| {
        let sound = vec![written("hafs", "2:1:1", "", "ب\u{650}ي\u{64E}")];
        vec![sound, vec![written(who, s, under, "ت\u{650}ي\u{64E}"), written(who, s, under, "ى\u{64E}")]]
    };
    let row = |more, stop| Proper { signs: &["U+0649 U+064E end"], who: "yaqub", at: &["2:2:1"], more, stop, why: "planted" };
    let rawh = "rawh 2:2:1 U+0649 U+064E end";
    assert_eq!(keys(&audit::signs_known(&of("rawh", "2:2:1", ""), &[])), [rawh]);
    // a held reading's own stop is no witness, for its signs or another's
    let stops = [vec![written("hafs", "2:1:2", "stop", "ى\u{64E}")], vec![written("rawh", "2:2:1", "", "ى\u{64E}")]];
    assert_eq!(audit::signs_known(&stops, &[]).len(), 2);
    let both = |s: &str, under: &str| [of("rawh", s, under), of("ruways", s, under)].concat();
    assert_eq!(keys(&audit::signs_known(&both("2:2:1", ""), &[row(false, false)])), [""; 0]);
    // proper to the word, to the reading, to a stop
    assert_eq!(audit::signs_known(&both("2:3:1", ""), &[row(true, false)]).len(), 0);
    assert!(keys(&audit::signs_known(&both("2:3:1", ""), &[row(false, false)])).contains(&rawh.replace("2:2", "2:3")));
    assert!(keys(&audit::signs_known(&of("ishaq", "2:2:1", ""), &[row(true, false)])).contains(&rawh.replace("rawh", "ishaq")));
    assert_eq!(audit::signs_known(&both("2:2:1", "stop"), &[row(true, true)]).len(), 0);
    assert!(keys(&audit::signs_known(&both("2:2:1", ""), &[row(true, true)])).contains(&rawh.into()));
    // a row one of its readings no longer needs
    let v = audit::signs_known(&of("rawh", "2:2:1", ""), &[row(false, false)]);
    assert_eq!(keys(&v), ["ruways 2:2:1 U+0649 U+064E end"]);
    assert!(v[0].1.what.contains("PROPER"));
}

fn read(at: Ref) -> Vec<words::Word<'static>> {
    M.read(rawi("warsh"), at, Some(false), &Chosen::new(), true).unwrap()
}

#[test]
fn a_mark_is_on_a_letter_the_word_has() {
    let mut words = read(Ref::sura(97));
    let off = |w: &[words::Word]| {
        let mut out = vec![];
        audit::marks_off(w, &mut out);
        out.len()
    };
    assert_eq!(off(&words), 0);
    let mark = words.iter_mut().flat_map(|w| &mut w.rules).flat_map(|r| &mut r.at).next().unwrap();
    mark.clusters.push(40);
    assert_eq!(off(&words), 1);
}

#[test]
fn a_word_is_read_with_its_neighbours_alone() {
    let whole = read(Ref::sura(97));
    let i = (1..whole.len()).find(|i| !whole[*i].rules.is_empty()).unwrap();
    let mut near = read(Ref::words(whole[i - 1].slot, whole[i + 1].slot)).remove(1);
    assert_eq!(audit::neighbours_only(&whole[i], &near), None);
    let text = near.text.replace("x".into());
    assert!(audit::neighbours_only(&whole[i], &near).unwrap().contains("another text"));
    near.text = text;
    near.rules.pop().unwrap();
    assert!(audit::neighbours_only(&whole[i], &near).unwrap().contains("lines"));
}

// --- a run and the register ------------------------------------------------------------------------------------------

/// A folder of the test's own with a copy of the data, gone at the end.
struct Root(PathBuf);
impl Root {
    fn new(name: &str) -> Root {
        let d = std::env::temp_dir().join(format!("mushaf-audit-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        copy(Path::new("../data"), &d.join("data"));
        Root(d)
    }
    fn register(&self, text: &str) {
        std::fs::write(self.0.join("data/audit_open.yaml"), text).unwrap();
    }
    /// 104:8:3, whose hamzah Warsh turns into a wāw by the general rule, named also as a word whose hamzah is dropped or
    /// kept: that line gives him taḥqīq.
    fn plant(&self) {
        let file = self.0.join("data/statements/tags.yaml");
        let text = std::fs::read_to_string(&file).unwrap();
        let planted = text.replacen("hadhf_listed: [", "hadhf_listed: ['104:8:3', ", 1);
        assert_ne!(text, planted);
        std::fs::write(&file, planted).unwrap();
    }
    fn audit(&self) -> Output {
        self.run(&["audit"])
    }
    /// A command, of Warsh's sūrah 104.
    fn run(&self, command: &[&str]) -> Output {
        let mut c = Command::new(env!("CARGO_BIN_EXE_mushaf"));
        let c = c.args(command).args(["warsh", "--surah", "104", "--root"]).arg(&self.0).arg("--sources").arg(sources());
        c.output().unwrap()
    }
}
impl Drop for Root {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}
fn copy(from: &Path, to: &Path) {
    std::fs::create_dir_all(to).unwrap();
    for f in std::fs::read_dir(from).unwrap().map(|f| f.unwrap()) {
        if f.path().is_dir() {
            copy(&f.path(), &to.join(f.file_name()));
        } else {
            std::fs::copy(f.path(), to.join(f.file_name())).unwrap();
        }
    }
}
fn said(o: &Output) -> (Option<i32>, String) {
    (o.status.code(), String::from_utf8_lossy(&[&o.stdout[..], &o.stderr].concat()).into_owned())
}

const KNOWN: &str = "- check: line_says_drawn\n  key: hadhf_damm\n  why: planted\n  under: [default, stop]\n  places: {warsh: ['104:8:3']}\n";

/// A planted statement is found where the engine reads it, and no other rāwī's; the register that has it takes it.
#[test]
fn a_planted_statement_is_found() {
    let root = Root::new("plant");
    root.plant();
    let e = load(&root.0).e;
    let rows = [(rawi("warsh"), 104), (rawi("hafs"), 104)];
    let found = audit::find(e, &rows).unwrap();
    root.register("[]");
    let v = Register::load(&root.0.join("data/audit_open.yaml"), e).unwrap().verdict(&rows, &found);
    assert!(v.new.iter().all(|l| l.starts_with("line_says_drawn warsh 104:8:3 hadhf_damm [")), "{v:?}");
    assert!(!v.new.is_empty() && v.stale.is_empty());
    root.register(KNOWN);
    let v = Register::load(&root.0.join("data/audit_open.yaml"), e).unwrap().verdict(&rows, &found);
    assert!(v.new.is_empty() && v.stale.is_empty() && v.known > 0, "{v:?}");
}

/// The command: right with nothing found and nothing known; wrong with an entry that is no longer found.
#[test]
fn a_stale_entry_fails_the_run() {
    let root = Root::new("stale");
    root.register("[]");
    let (code, out) = said(&root.audit());
    assert_eq!(code, Some(0), "{out}");
    root.register(KNOWN);
    let (code, out) = said(&root.audit());
    assert!(code == Some(1) && out.contains("no longer so: line_says_drawn hadhf_damm warsh 104:8:3"), "{out}");
}

/// And wrong with one the register lacks.
#[test]
fn a_contradiction_not_known_fails_the_run() {
    let root = Root::new("new");
    root.register("[]");
    root.plant();
    let (code, out) = said(&root.audit());
    assert!(
        code == Some(1) && out.contains("line_says_drawn warsh 104:8:3 hadhf_damm [default]: listed as tahqiq"),
        "{out}"
    );
}

/// The record's check and the audit of one reading: each is caught by itself and beside the other, in the words of its own
/// command, and the exit status says which it was. (A moved reading and a sound audit: `record.rs`.)
#[test]
fn the_audit_with_the_record_check_is_the_audit() {
    let root = Root::new("both");
    let both = || said(&root.run(&["record", "check", "--audit"]));
    // the lines of the audit, without its count and time
    let alone = || {
        let (code, out) = said(&root.audit());
        (code, out.lines().filter(|l| !l.contains(" rows audited: ")).map(str::to_owned).collect::<Vec<_>>())
    };
    root.register("[]");
    std::fs::create_dir_all(root.0.join("tests/recorded")).unwrap();
    assert_eq!(said(&root.run(&["record", "take"])).0, Some(0));
    let (code, out) = both();
    assert!(code == Some(0) && out.contains("1 rows read, 0 not as recorded"), "{out}");
    assert!(out.contains("1 rows audited: 0 contradictions not known, 0 known no longer found"), "{out}");
    // a stale entry, and the record as it was
    root.register(KNOWN);
    let ((code, out), (was, lines)) = (both(), alone());
    assert!(code == Some(3) && was == Some(1) && out.contains("0 not as recorded"), "{out}");
    assert!(!lines.is_empty() && lines.iter().all(|l| out.contains(l)), "{lines:?}\n{out}");
    // a register that cannot be read leaves the record its verdict
    root.register("- nothing\n");
    let (code, out) = both();
    assert!(code == Some(3) && out.contains("0 not as recorded") && out.contains("not audited: "), "{out}");
    // a planted statement: the row moves, and contradicts itself
    root.register("[]");
    root.plant();
    let ((code, out), (was, lines)) = (both(), alone());
    assert!(code == Some(4) && was == Some(1) && out.contains("1 rows read, 1 not as recorded"), "{out}");
    assert!(lines.iter().any(|l| l.starts_with("line_says_drawn warsh 104:8:3 hadhf_damm")), "{lines:?}");
    assert!(lines.iter().all(|l| out.contains(l)), "{lines:?}\n{out}");
}

#[test]
fn a_count_and_an_under_are_held_where_the_whole_quran_is_read() {
    let root = Root::new("count");
    let path = root.0.join("data/audit_open.yaml");
    let fault = |s: &str, under: &str| {
        let (key, what) = ("naql".into(), String::new());
        (rawi("warsh"), Fault { check: "lost_line", slot: slot(s), key, under: under.into(), what })
    };
    let all: Vec<(Rawi, u32)> = (1..=114).map(|s| (rawi("warsh"), s)).collect();
    root.register("- {check: lost_line, key: naql, why: x, under: ['stop naql*'], counts: {warsh: 2}}\n");
    let reg = Register::load(&path, M.e).unwrap();
    let two = [fault("2:4:10", "stop naql"), fault("2:5:1", "stop naql+tashil"), fault("2:5:1", "stop naql")];
    let v = reg.verdict(&all, &two);
    assert_eq!((v.new.len(), v.stale.len(), v.known), (0, 0, 3), "{v:?}");
    let v = reg.verdict(&all, &two[..1]);
    assert_eq!(v.stale, ["lost_line naql warsh: 1 places, 2 in the register"]);
    assert!(reg.verdict(&all[..50], &two[..1]).stale.is_empty(), "part of the rāwī's sūrahs");
    let v = reg.verdict(&all, &[&two[..], &[fault("2:6:1", "stop tashil")]].concat());
    assert_eq!((v.new.len(), v.stale.len()), (1, 0), "under another form");
    // an `under` nothing is found under
    root.register("- {check: lost_line, key: naql, why: x, under: [stop naql, stop rawm], places: {warsh: ['2:4:10']}}\n");
    let v = Register::load(&path, M.e).unwrap().verdict(&all, &two[..1]);
    assert_eq!(v.stale, ["lost_line naql under stop rawm"]);
}

#[test]
fn a_register_that_is_not_well_formed_is_an_error() {
    let root = Root::new("shape");
    let path = root.0.join("data/audit_open.yaml");
    let bad = |text: &str| {
        root.register(text);
        Register::load(&path, M.e).err().unwrap_or_default()
    };
    assert_eq!(bad(KNOWN), "");
    for (was, is, says) in [
        ("line_says_drawn", "line_says", "no invariant"),
        ("hadhf_damm", "hadhf_dam", "no key"),
        ("{warsh:", "{wash:", "no rāwī"),
        ("{warsh:", "{hafs-tayyibah:", "no rāwī"),
        ("104:8:3", "104:8:30", "no word of the text"),
        ("104:8:3", "104:8", "not a slot"),
        ("['104:8:3']", "['104:8:3', '104:8:3']", "twice"),
        ("why: planted", "why: ''", "needs a why"),
        ("why: planted", "wy: planted", "wy"),
        ("  places: {warsh: ['104:8:3']}\n", "", "places or counts"),
    ] {
        assert!(bad(&KNOWN.replacen(was, is, 1)).contains(says), "{says}: {}", bad(&KNOWN.replacen(was, is, 1)));
    }
    // of the signs of a letter, the key is the signs
    let signs = KNOWN.replacen("line_says_drawn", "signs_known", 1);
    assert_eq!(bad(&signs.replacen("hadhf_damm", "letter U+0651 U+065E end", 1)), "");
    assert!(bad(&signs).contains("no signs"), "{}", bad(&signs));
    // and the run stops there
    root.register("- nothing\n");
    assert_eq!(said(&root.audit()).0, Some(2));
}

/// What is held across every reading is not missed where part of them was read.
#[test]
fn an_entry_of_the_writing_waits_for_the_whole_run() {
    let root = Root::new("across");
    root.register("- {check: mark_order, key: U+0670 U+065C, why: x, places: {warsh: ['2:4:10']}}\n");
    let reg = Register::load(&root.0.join("data/audit_open.yaml"), M.e).unwrap();
    let all: Vec<(Rawi, u32)> = Rawi::twenty().flat_map(|r| (1..=114).map(move |s| (r, s))).collect();
    assert!(audit::every(&all) && !audit::every(&all[1..]));
    assert!(reg.verdict(&all[1..], &[]).stale.is_empty());
    assert_eq!(reg.verdict(&all, &[]).stale.len(), 2);
}

/// The register of the repository is well formed.
#[test]
fn the_register_loads() {
    Register::load(Path::new("../data/audit_open.yaml"), M.e).unwrap();
}
