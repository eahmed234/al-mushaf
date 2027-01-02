//! The stops of Ḥamzah and Hishām on a hamzah, derived and counted on the word before its stop form (muradi 185-233), and
//! what a stop leaves of the reading. No Arabic word is typed here: words come from the spine by slot. Needs the built
//! sources: `../sources`, or `MUSHAF_SOURCES`.
use crate::M;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::rules::waqf::{Combo, Derivation, Form, Hamzah, Length, Madhhab, Mode, Options, Position, Scope, Stop, Takhfif};
use mushaf_engine::rules::waqf::{MadhhabOrder, ZaidOrder, apply, clusters, label};
use mushaf_engine::seg::{Seg, Small, Tags, Vowel, tag};
use mushaf_engine::slot::Slot;
use mushaf_engine::span::{Chosen, Ref};
use mushaf_engine::text;
use mushaf_engine::vocab::{Key, Val};
use mushaf_engine::write;
use rayon::prelude::*;
use std::collections::{BTreeSet, HashSet};

const KHALAF: &str = "khalaf_an_hamzah";

fn rawi(r: &str) -> Rawi {
    Rawi::parse(r).unwrap()
}
fn slot(s: &str) -> Slot {
    Slot::parse(s).unwrap()
}
/// The words of the passage as they are read, before a stop form.
fn words(r: Rawi, at: Ref, stop: bool) -> Vec<Vec<Seg>> {
    let c = M.e.choices(r, at, Some(stop), &Chosen::new(), false).unwrap();
    c.ran.p.words.iter().map(|w| w.to_vec()).collect()
}
/// The word stopped on, read alone.
fn stopped(r: &str, s: &str) -> Vec<Seg> {
    words(rawi(r), Ref::words(slot(s), slot(s)), true).swap_remove(0)
}
/// The rāwī's stop on a word with none before it.
fn stop(r: &str) -> Stop<'static> {
    let first = |k| M.e.st.first(rawi(r), k).unwrap();
    let (scope, order) = (Scope::of(first(Key::WaqfHamz)).unwrap(), ZaidOrder::of(first(Key::WaqfZaidOrder)).unwrap());
    Stop { table: &M.e.waqf, scope, prev: None, wasl_after: false, order, madhhabs: MadhhabOrder::QiyasFirst }
}
fn count(r: &str, s: &str, opts: Options) -> usize {
    stop(r).count(&stopped(r, s), opts).unwrap()
}

const NONE: Options = Options {
    mixed: false,
    extra_length: false,
    tahqiq_sakin: false,
    next_letter_image: false,
    hadhf_kasr: false,
    rasm_letter: false,
    akhfash_tashil: false,
};
const RASM: Options = Options { rasm_letter: true, ..NONE };
const EXTRA: Options = Options { extra_length: true, ..NONE };
const IMAGE: Options = Options { next_letter_image: true, ..NONE };

/// A final hamzah after an alif with no image in the rasm: its ḥadhf sounds as the ibdāl with madd or qaṣr and is merged
/// into those results (muradi 225); five results (muradi 221). Without merging there would be seven.
#[test]
fn forms_that_sound_alike_are_one() {
    let forms = stop(KHALAF).forms(&stopped(KHALAF, "2:13:12"), NONE).unwrap();
    assert_eq!(forms.len(), 5);
    let both = HashSet::from([Takhfif::Ibdal, Takhfif::Hadhf]);
    let kinds = |c: &[Combo]| c.iter().flatten().map(|x| x.1.takhfif).collect::<HashSet<_>>();
    assert_eq!(forms.iter().filter(|f| kinds(&f.combos) == both).count(), 2);
    assert_eq!(forms.iter().map(|f| f.combos.len()).sum::<usize>(), 7);
    assert_eq!(forms[0].labels(), ["ibdal_madd"]);
}

/// Two hamzahs of one word are read in one madhhab (muradi 225); the mixed product is an option, and has both (muradi 226).
#[test]
fn hamzahs_of_a_word_are_read_in_one_madhhab() {
    let w = stopped(KHALAF, "2:31:12");
    let mixes = |o| {
        let has = |c: &Combo, m| c.iter().any(|x| x.1.madhhab == m);
        let all = stop(KHALAF).combos(&w, o).unwrap();
        all.iter().any(|c| has(c, Madhhab::Qiyasi) && has(c, Madhhab::Rasmi))
    };
    assert!(!mixes(RASM));
    assert!(mixes(Options { mixed: true, ..RASM }));
}

/// The rawm takes the sukūn away, so there is no tawassuṭ with it (muradi 207-208, 222); with iskān there is.
#[test]
fn rawm_has_no_tawassut() {
    let all = stop(KHALAF).combos(&stopped(KHALAF, "5:29:12"), NONE).unwrap();
    let has = |m| all.iter().flatten().any(|(_, d)| d.mode == Some(m) && d.length == Some(Length::Tawassut));
    assert!(!has(Mode::Rawm) && has(Mode::Iskan));
}

/// The forms at one length of a sukūn or an ishmām after an alif (`IBDAL`, `RASM_LETTER`) that have not the other two beside
/// them, in the order madd, tawassuṭ, qaṣr.
fn short_of_three(labels: &[String]) -> Vec<&String> {
    let whole = |(i, l): (usize, &String)| {
        let last = l.rsplit('+').next().unwrap_or_default();
        let at = l.len() - last.len();
        let found = [IBDAL, RASM_LETTER[0], RASM_LETTER[1]].into_iter().find_map(|t| Some((t, t.iter().position(|x| *x == last)?)));
        let Some((three, k)) = found else { return true };
        let beside = i.checked_sub(k).and_then(|a| labels.get(a..a + 3));
        beside.is_some_and(|b| b.iter().zip(three).all(|(x, t)| x[..] == format!("{}{t}", &l[..at])))
    };
    labels.iter().enumerate().filter(|x| !whole(*x)).map(|x| x.1).collect()
}

/// A final hamzah after an alif is made an alif with three lengths, for Ḥamzah's two and Hishām (wafi 114-115, 117; muradi
/// 94, 221): at every word that has one, after a first hamzah's forms too, and the madd stays the first of them. The
/// tawassuṭ is written as the madd is; its name says the length.
#[test]
fn an_ibdal_after_an_alif_has_three_lengths() {
    let e = M.e;
    for r in [KHALAF, "khallad", "hisham"] {
        let slots = e.reads[rawi(r).index()].par_iter();
        let slots = slots.filter(|s| e.d.at(**s).is_some_and(|i| e.base[i].iter().any(|x| x.hamzah.is_some())));
        let found: Vec<(String, Vec<String>)> = slots
            .map(|s| {
                let s = s.to_string();
                let forms = stop(r).forms(&stopped(r, &s), NONE).unwrap();
                (s, forms.iter().filter_map(|f| f.labels().into_iter().next()).collect::<Vec<_>>())
            })
            .filter(|(_, l)| l.iter().any(|l| l.contains("ibdal_madd") || l.contains("ibdal_tawassut")))
            .collect();
        println!("{r}: {} words", found.len());
        assert!(found.len() > 200, "{r} {}", found.len());
        let bad: Vec<_> = found.iter().filter(|(_, l)| !short_of_three(l).is_empty()).collect();
        assert!(bad.is_empty(), "{r} {} {:?}", bad.len(), &bad[..bad.len().min(5)]);
        assert!(found.iter().all(|(_, l)| !l[0].contains("ibdal_tawassut")), "{r}: the tawassuṭ is the default");
    }
    let forms = stop("hisham").forms(&stopped("hisham", "3:40:17"), NONE).unwrap();
    let labels: Vec<String> = forms.iter().flat_map(|f| f.labels()).collect();
    assert_eq!(labels, ["ibdal_madd", "ibdal_tawassut", "ibdal_qasr", "tashil_rawm_madd", "tashil_rawm_qasr"]);
    assert!(forms[0].segs == forms[1].segs && forms[1].segs != forms[2].segs);
    // the four forms offered before 2026-12-25, and the three in another order, are found
    let of = |ls: &[&str]| ls.iter().map(|l| l.to_string()).collect::<Vec<_>>();
    assert_eq!(short_of_three(&of(&["ibdal_madd", "ibdal_qasr", "tashil_rawm_madd", "tashil_rawm_qasr"])).len(), 2);
    assert_eq!(short_of_three(&of(&["ibdal_madd", "ibdal_qasr", "ibdal_tawassut"])).len(), 3);
}

/// The words with a hamzah that a rāwī reads, each with the results of a stop on it.
fn all_forms(r: &str) -> Vec<(String, Vec<Form>)> {
    let e = M.e;
    let slots = e.reads[rawi(r).index()].par_iter();
    let slots = slots.filter(|s| e.d.at(**s).is_some_and(|i| e.base[i].iter().any(|x| x.hamzah.is_some())));
    slots.map(|s| s.to_string()).map(|s| (s.clone(), stop(r).forms(&stopped(r, &s), Options::ALL).unwrap())).collect()
}

/// The reasons of the results with no name, which no client offers: each result's shortest list of them.
fn left_out(forms: &[Form], named: impl Fn(&str) -> bool) -> Vec<String> {
    let why = |c: &Combo| {
        let of = |d: &Derivation| match d.old {
            Some(l) if named(l) => None,
            Some(l) => Some(format!("{l}: no name")),
            None => Some(d.new.map_or("no reason".into(), String::from)),
        };
        let mut all: Vec<_> = c.iter().filter_map(|(_, d)| of(d)).collect();
        all.sort();
        all.dedup();
        if all.is_empty() { "two madhhabs in one word".into() } else { all.join(" and ") }
    };
    let bare = forms.iter().filter(|f| f.combos.iter().all(|c| label(c).is_none_or(|l| !l.split('+').all(&named))));
    bare.map(|f| f.combos.iter().map(why).min_by_key(|w| w.len()).unwrap_or_default()).collect()
}

/// What the derivation gives and no reader is offered is this list, each with its page: a way that falls out of the names
/// shows here as a reason of its own, on whichever word of the muṣḥaf.
#[test]
fn a_way_left_out_is_left_out_for_a_reason() {
    let mut found = BTreeSet::new();
    for r in [KHALAF, "khallad", "hisham"] {
        let all = all_forms(r);
        assert!(all.len() > 5000, "{r} {}", all.len());
        found.extend(all.iter().flat_map(|(_, f)| left_out(f, |_| true)));
    }
    assert_eq!(found.iter().map(|x| &**x).collect::<Vec<_>>(), LEFT_OUT);
    // a name taken away is found
    let ruus = stop(KHALAF).forms(&stopped(KHALAF, "2:196:13"), Options::ALL).unwrap();
    assert!(left_out(&ruus, |l| l != "hadhf").contains(&"hadhf: no name".into()));
}
/// Al-Murādī's counts beyond the ways the other pages give, each an option of the derivation or put to the maintainer
/// (decisions.md, 2026-12-25).
const LEFT_OUT: [&str; 12] = [
    "madd of the madd letter with naql: muradi 198-199",
    "madd_sakin: muradi 222, 224 (option)",
    "rawm with madd: muradi 222",
    "tas-hīl toward the letter of the vowel before: wafi 120-121; muradi 230, 232 (option akhfash_tashil)",
    "tas-hīl toward the letter of the vowel before: wafi 120-121; muradi 230, 232 (option akhfash_tashil) and the rasm letter of a medial hamzah after a vowel: muradi 125, 232 (option rasm_letter)",
    "taḥqīq of a final hamzah sākin in the word: muradi 187 (option tahqiq_sakin)",
    "the rasm letter of a hamzah after a sākin: muradi 195-196, 202",
    "the rasm letter of a medial hamzah after a vowel: muradi 125, 232 (option rasm_letter)",
    "the rasm letter of a medial hamzah after an alif: muradi 206, 208, 225 (option rasm_letter)",
    "the wāw after the hamzah as its image: muradi 205, 231 (option next_letter_image)",
    "ḥadhf keeping the kasrah: wafi 121; muradi 231 (option hadhf_kasr)",
    "ḥadhf of a sākin hamzah with no image: muradi 185-186",
];

/// The ends of a final hamzah's letter that are offered without the others of its vowel: with a ḍammah sukūn, ishmām and
/// rawm, with a kasrah sukūn and rawm (wafi 125; budur 22, 58, 169). The rasm's sukūn may sound as the ibdāl's, which is then beside it.
fn short_of_ends(labels: &[String], vowel: Option<Vowel>) -> Vec<String> {
    let mut out = vec![];
    for l in labels {
        let (first, last) = l.rsplit_once('+').map_or(("", &**l), |(a, b)| (&l[..a.len() + 1], b));
        let base = last.trim_end_matches("_rawm").trim_end_matches("_ishmam");
        if !["naql", "idgham", "rasm"].contains(&base) {
            continue;
        }
        let has = |x: String| labels.contains(&format!("{first}{x}"));
        let ends: &[&str] = match vowel {
            Some(Vowel::U) => &["_rawm", "_ishmam"],
            Some(Vowel::I) => &["_rawm"],
            _ => &[],
        };
        if !(has(base.into()) || base == "rasm" && has("ibdal".into())) || !ends.iter().all(|e| has(format!("{base}{e}"))) {
            out.push(l.clone());
        }
    }
    out
}

/// A letter that a naql, an idghām or the rasm leaves in place of a final hamzah is stopped on as any letter of its vowel.
#[test]
fn a_final_letter_has_every_end_of_its_vowel() {
    for r in [KHALAF, "khallad", "hisham"] {
        let mut n = 0;
        for (s, forms) in all_forms(r) {
            let labels: Vec<String> = forms.iter().filter_map(|f| f.labels().into_iter().next()).collect();
            if !labels.iter().any(|l| l.ends_with("_rawm") || l.ends_with("_ishmam")) {
                continue;
            }
            let vowel = stopped(r, &s).iter().rev().find(|x| x.hamzah.is_some()).and_then(|x| x.vowel);
            let bad = short_of_ends(&labels, vowel);
            assert!(bad.is_empty(), "{r} {s} {vowel:?}: {bad:?} of {labels:?}");
            n += 1;
        }
        assert!(n > 150, "{r} {n}");
    }
    // what was offered before 2026-12-25
    let of = |ls: &[&str]| ls.iter().map(|l| l.to_string()).collect::<Vec<_>>();
    assert_eq!(short_of_ends(&of(&["idgham", "idgham_rawm", "naql", "naql_rawm"]), Some(Vowel::U)).len(), 4);
    assert_eq!(short_of_ends(&of(&["ibdal", "tashil_rawm", "rasm", "rasm_rawm"]), Some(Vowel::U)).len(), 2);
    assert_eq!(short_of_ends(&of(&["ibdal", "rasm_rawm"]), Some(Vowel::I)).len(), 0);
}

/// Whether a stop has lengths before its last letter in the form named, by the word as it is before its stop form: `None` where
/// that is for the word's other forms to say. A hamzah with its vowel there has none, eased, moved, or read as a letter with that
/// vowel, but for أٓ, whose alif is read in each; a sākin one has them where it is made a madd letter.
fn has_lengths(w: &[Seg], form: &str) -> Option<bool> {
    let read: Vec<&Seg> = w.iter().filter(|x| x.silent.is_none()).collect();
    let before = read.len().checked_sub(2).map(|k| read[k]).filter(|x| x.hamzah.is_some())?;
    Some(if before.sukun { !form.ends_with("tahqiq") } else { before.madd || form.ends_with("ibdal_alif") })
}

/// The three lengths of a stop are of the madd or līn letter before its last (wafi 79, 82; budur 15), and no way of reading a
/// hamzah gives or takes one but by making or leaving such a letter: at every word with a hamzah inside it, in every form.
#[test]
fn the_lengths_of_a_stop_are_of_a_letter_that_is_read() {
    let wrong = |w: &[Seg], forms: &[(String, bool)]| -> Vec<String> {
        let bad = |(f, has): &&(String, bool)| has_lengths(w, f).unwrap_or(forms[0].1) != *has;
        forms.iter().filter(bad).map(|(f, _)| f.clone()).collect()
    };
    for r in [KHALAF, "khallad"] {
        let words: Vec<_> = all_forms(r)
            .into_par_iter()
            .filter(|(_, forms)| forms.iter().all(|f| f.combos[0].iter().all(|(h, _)| h.position != Position::Final)))
            .filter_map(|(s, _)| {
                let at = Ref::words(slot(&s), slot(&s));
                let names: Vec<String> = M.choices(rawi(r), at, Some(true)).unwrap().get("waqf")?.keys().cloned().collect();
                let has = |f: &String| {
                    // (every form after the article goes with Khallād's sakt: wafi 106)
                    let choice = [("waqf", f.as_str()), ("sakt_al", "sakt")].map(|(k, v)| (k.to_owned(), v.to_owned()));
                    let choice = Chosen::from_iter(choice);
                    M.stop_ways(rawi(r), at, &choice).unwrap().is_some_and(|w| w.ways.iter().any(|x| x.1.is_some()))
                };
                let forms = names.iter().map(|f| (f.clone(), has(f))).collect::<Vec<_>>();
                Some((s, forms))
            })
            .collect();
        assert!(words.len() > 1000, "{r} {}", words.len());
        let bad: Vec<_> = words.iter().map(|(s, f)| (s, wrong(&stopped(r, s), f))).filter(|b| !b.1.is_empty()).collect();
        assert!(bad.is_empty(), "{r} {} {:?}", bad.len(), &bad[..bad.len().min(40)]);
    }
    // what was said before: lengths with the naql at 4:23:9, none with the tas-hīl at 6:134:4
    let of = |a: (&str, bool), b: (&str, bool)| [(a.0.to_owned(), a.1), (b.0.to_owned(), b.1)];
    assert_eq!(wrong(&stopped("khallad", "4:23:9"), &of(("tahqiq", false), ("naql", true))), ["naql"]);
    assert_eq!(wrong(&stopped("khallad", "6:134:4"), &of(("tashil", false), ("tahqiq", true))), ["tashil"]);
}

/// The ibdāl into an alif at its three lengths, and the rasm's letter with sukūn and with ishmām at theirs.
const IBDAL: [&str; 3] = ["ibdal_madd", "ibdal_tawassut", "ibdal_qasr"];
const RASM_LETTER: [[&str; 3]; 2] =
    [["rasm_madd", "rasm_tawassut", "rasm_qasr"], ["rasm_ishmam_madd", "rasm_ishmam_tawassut", "rasm_ishmam_qasr"]];

/// A final hamzah after an alif written on a wāw is read twelve ways, five of the qiyās and seven of the rasm (budur 91-92);
/// on a yāʾ nine, five and four (budur 182, 209). For Ḥamzah's two and Hishām.
#[test]
fn the_letter_of_the_rasm_after_an_alif_has_three_lengths() {
    let labels = |r: &str, s: &str| -> Vec<String> {
        stop(r).forms(&stopped(r, s), NONE).unwrap().iter().flat_map(|f| f.labels()).collect()
    };
    let qiyas = IBDAL.into_iter().chain(["tashil_rawm_madd", "tashil_rawm_qasr"]);
    let ya: Vec<&str> = qiyas.chain(RASM_LETTER[0]).chain(["rasm_rawm_qasr"]).collect();
    let waw: Vec<&str> = ya.iter().copied().chain(RASM_LETTER[1]).collect();
    assert_eq!((waw.len(), ya.len()), (12, 9));
    // (budur 91-92; 209 and 182: the word's first hamzah has ways of its own for Ḥamzah's two)
    for (s, want) in [("5:29:12", &waw), ("20:130:14", &ya), ("16:90:6", &ya)] {
        assert_eq!(labels("hisham", s), want[..], "{s}");
        let khalaf = labels(KHALAF, s);
        assert_eq!(khalaf.len() % want.len(), 0, "{s} {khalaf:?}");
        assert!(want.iter().all(|w| khalaf.iter().any(|l| l.rsplit('+').next() == Some(*w))), "{s} {khalaf:?}");
        assert!(short_of_three(&khalaf).is_empty(), "{s} {khalaf:?}");
    }
    // the ten offered before 2026-12-25 are found
    let ten: Vec<String> = waw.iter().filter(|l| !l.starts_with("rasm") || !l.ends_with("tawassut")).map(|l| l.to_string()).collect();
    assert_eq!((ten.len(), short_of_three(&ten).len()), (10, 4));
}

/// A medial hamzah for Hishām, who changes the final one alone: one result, the word itself.
#[test]
fn nothing_to_change() {
    let w = stopped("hisham", "2:14:16");
    let forms = stop("hisham").forms(&w, NONE).unwrap();
    assert_eq!((forms.len(), forms[0].labels()), (1, vec!["tahqiq".to_owned()]));
    assert!(forms[0].combos.iter().all(|c| c.is_empty()) && forms[0].segs == w);
}

/// al-Murādī's masāʾil: (number, page, word, rāwī, the options the page's count takes, the book's count, the count with no
/// option, the count with them). An option is a derivation the book gives with a reservation. «× w»: the book's count also
/// multiplies the ways of an earlier hamzah in waṣl (sakt, naql: muradi 207, 224, 232), and is divided by them here. Where
/// the last two columns' second is not the book's, the note says what the page derives that is not read.
type Masalah = (u32, u32, &'static str, &'static str, Options, usize, usize, usize);
#[rustfmt::skip]
const MASAIL: [Masalah; 33] = [
    (5, 190, "4:92:30", KHALAF, NONE, 3, 3, 3),      // marfūʿ: ibdāl × iskān, rawm, ishmām on the nūn
    (5, 190, "9:10:4", KHALAF, NONE, 2, 2, 2),       // majrūr: ibdāl × iskān, rawm
    (9, 193, "6:10:2", KHALAF, NONE, 1, 1, 1),       // one sound by three routes
    (10, 194, "6:67:2", KHALAF, NONE, 2, 2, 2),      // ibdāl alif; tas-hīl with rawm
    (11, 194, "16:5:5", KHALAF, NONE, 3, 3, 3),      // naql × three modes; ḥadhf merges (forms listed, no number)
    (17, 203, "9:98:13", KHALAF, NONE, 4, 4, 4),     // majrūr: naql and idghām × iskān, rawm
    (18, 203, "2:178:20", KHALAF, NONE, 6, 6, 6),    // marfūʿ: naql and idghām × three modes
    (18, 204, "2:20:24", KHALAF, NONE, 4, 4, 4),     // majrūr
    (19, 204, "2:22:11", KHALAF, NONE, 2, 2, 2),     // tas-hīl with madd or qaṣr (forms listed)
    // tas-hīl or the rasm yāʾ × two lengths × three modes; the rasm yāʾ an option since 2026-12-08 (wafi 119)
    (21, 206, "4:23:37", KHALAF, RASM, 12, 6, 12),
    (23, 209, "5:18:7", KHALAF, RASM, 24, 12, 24),   // 2 × 4 × three modes on the hāʾ; the second's rasm wāw (wafi 119)
    (26, 223, "5:29:12", KHALAF, NONE, 13, 13, 13),  // his poem: three lengths (muradi 223-224)
    (26, 222, "5:29:12", KHALAF, EXTRA, 15, 13, 15), // four lengths, with the madd for the sākin
    (27, 224, "10:15:24", KHALAF, NONE, 10, 10, 10),
    (27, 224, "10:15:24", KHALAF, EXTRA, 11, 10, 11),
    (27, 224, "20:130:14", KHALAF, NONE, 10, 10, 10), // 30 × w 3 (naql, sakt, neither on the first hamzah)
    // within one madhhab: 15 + 4, the 4 on the rasm wāw of the first hamzah (an option: wafi 119)
    (28, 225, "2:31:12", KHALAF, RASM, 19, 15, 19),
    (28, 226, "2:31:12", KHALAF, Options { mixed: true, ..RASM }, 25, 15, 25), // the mixed product: 5 × 5
    (28, 225, "2:31:12", "hisham", NONE, 5, 5, 5),   // ḥadhf merges
    (1, 185, "19:74:9", KHALAF, NONE, 3, 3, 3),      // ibdāl; idghām after it; the rasm's ḥadhf: all from the qaṣīd
    // the same; the idghām of the wāw into the yāʾ by wafi 117 (muradi 186: outside the qaṣīd)
    (2, 186, "17:60:10", KHALAF, NONE, 3, 3, 3),
    (3, 187, "18:10:12", KHALAF, Options { tahqiq_sakin: true, ..NONE }, 2, 1, 2), // taḥqīq: outside the qaṣīd
    (12, 195, "2:67:13", KHALAF, NONE, 2, 2, 2),     // naql; the rasm wāw (the nāẓim's choice); his own farsh word
    (13, 199, "3:174:8", KHALAF, NONE, 8, 8, 8),     // naql × modes, madd or qaṣr with iskān and ishmām; idghām × modes
    (14, 199, "24:35:28", KHALAF, NONE, 8, 8, 8),    // the same, of the yāʾ
    // tas-hīl, or the wāw as the hamzah's image, × the alif's two lengths × the three of the stop
    (20, 205, "4:142:13", KHALAF, IMAGE, 12, 6, 12),
    // 60 × w 3; the rasm wāw an option (wafi 119); the view that the hamzah has no image (ḥadhf, three lengths with iskān
    // and ishmām, two with rawm: 8) is not derived: muradi 209 refuses it in 5:18's word, the same class, so it is the
    // word's rasm, not the class's
    (22, 208, "8:34:15", KHALAF, RASM, 20, 6, 12),
    // tas-hīl with madd or qaṣr (the alif read: the hamzah medial); the alif's three lengths on the rasm are not read
    // (budur 232: tas-hīl with madd and qaṣr)
    (24, 218, "26:61:2", KHALAF, NONE, 5, 2, 2),
    // taḥqīq (medial); the rasm's ibdāl is not read (budur 232 gives Hishām nothing; the Ibn ʿĀmir print has no stop note)
    (24, 217, "26:61:2", "hisham", NONE, 4, 1, 1),
    // tas-hīl (the alif read); the rasm's alif with three lengths is not read (budur 188: tas-hīl only)
    (25, 220, "17:83:6", KHALAF, NONE, 4, 1, 1),
    // 5 on the qiyās and 8 on the rasm agree; the second rasm hypothesis (the wāw the first hamzah's image, the alif the
    // second's: 3) needs both hamzahs read together
    (29, 227, "60:4:14", KHALAF, NONE, 16, 13, 13),
    // tas-hīl, tas-hīl kal-yāʾ, ibdāl yāʾ; ḥadhf with ḍamm or kasr, the wāw as image; × 3, kasr × 1
    (30, 231, "2:14:16", KHALAF, Options { hadhf_kasr: true, akhfash_tashil: true, ..IMAGE }, 16, 9, 16),
    // 27 × w 3: taḥqīq, tas-hīl, the rasm wāw × tas-hīl kal-wāw, kal-yāʾ, ibdāl yāʾ
    (32, 232, "3:15:2", KHALAF, Options { akhfash_tashil: true, ..RASM }, 9, 4, 9),
];

#[test]
fn the_masail_are_counted_as_the_book_does() {
    let mut differ = BTreeSet::new();
    for (n, page, s, r, opts, book, default, with) in MASAIL {
        assert_eq!((count(r, s, NONE), count(r, s, opts)), (default, with), "masʾalah {n}, muradi {page}: {r} {s}");
        if with != book {
            differ.insert((s, r));
        }
    }
    let of_khalaf = ["8:34:15", "17:83:6", "60:4:14", "26:61:2"].map(|s| (s, KHALAF));
    assert_eq!(differ, of_khalaf.into_iter().chain([("26:61:2", "hisham")]).collect());
    assert_eq!(MASAIL.iter().filter(|m| m.5 == m.7).count(), 28);
    assert_eq!(MASAIL.iter().filter(|m| m.5 == m.6).count(), 18); // (with no option)
}

/// The classes of derivation the masāʾil name, each on a word of its own: read with no option, or behind the one named, which
/// adds to the count of the others.
#[test]
fn a_derivation_with_a_reservation_is_an_option() {
    let every = Options { mixed: false, ..Options::ALL };
    let has = |s: &str, name: &str, o| {
        let all = stop(KHALAF).combos(&stopped(KHALAF, s), o).unwrap();
        all.iter().flatten().any(|(_, d)| d.new.is_some_and(|n| n.starts_with(name)))
    };
    let hadhf = "ḥadhf of a sākin hamzah with no image";
    let madd = "madd of the madd letter with naql";
    assert!(has("19:74:9", hadhf, NONE) && has("3:174:8", madd, NONE));
    assert!(!has("3:174:8", hadhf, every) && !has("19:74:9", madd, every));
    let image = "the wāw after the hamzah as its image";
    let after_alif = "the rasm letter of a medial hamzah after an alif";
    let sakin = Options { tahqiq_sakin: true, ..NONE };
    let kasr = Options { hadhf_kasr: true, ..NONE };
    let akhfash = Options { akhfash_tashil: true, ..NONE };
    for (name, s, only, without) in [
        ("taḥqīq of a final hamzah sākin", "18:10:12", sakin, Options { tahqiq_sakin: false, ..every }),
        (image, "4:142:13", IMAGE, Options { next_letter_image: false, ..every }),
        (image, "2:14:16", IMAGE, Options { next_letter_image: false, ..every }),
        ("ḥadhf keeping the kasrah", "2:14:16", kasr, Options { hadhf_kasr: false, ..every }),
        ("tas-hīl toward the letter of the vowel before", "2:14:16", akhfash, Options { akhfash_tashil: false, ..every }),
        ("the rasm letter of a medial hamzah after a vowel", "3:15:2", RASM, Options { rasm_letter: false, ..every }),
        (after_alif, "4:23:37", RASM, Options { rasm_letter: false, ..every }),
        (after_alif, "5:18:7", RASM, Options { rasm_letter: false, ..every }),
    ] {
        assert!(!has(s, name, NONE) && has(s, name, only) && !has(s, name, without), "{name}: {s}");
        assert!(count(KHALAF, s, without) < count(KHALAF, s, every), "{name}: {s}");
    }
    assert_eq!(Options::default(), NONE);
}

/// A fatḥ tanwīn's alif (2:229, 4:110) and a silent alif (5:29) are passed over: the hamzah is the last letter read. An alif
/// that is read is not (budur 232), and the hamzah before it is medial.
#[test]
fn an_unread_alif_leaves_the_hamzah_last() {
    let last = |s: &str| -> Hamzah { *stop(KHALAF).spots(&stopped("hisham", s)).unwrap().last().unwrap() };
    assert!(last("2:229:15").tanwin_fath && last("4:110:3").tanwin_fath);
    assert_eq!(last("5:29:12").position, Position::Final);
    assert!(last("26:61:2").position == Position::Mid && !last("26:61:2").tanwin_fath);
}

/// The word's letters without its marks, its small letters and its kashida; a yāʾ with or without its dots one letter.
fn rasm(w: &[Seg]) -> String {
    let letters = w.iter().filter(|s| s.small.is_none()).filter_map(|s| s.rasm);
    letters.map(|c| if c == 'ى' { 'ي' } else { c }).collect()
}
/// The form has the word's letters, but for the alif of a fatḥ tanwīn read at the stop after a hamzah that has none
/// (muradi 204-205).
fn keeps(w: &[Seg], form: &[Seg], tanwin_fath: bool) -> bool {
    let (want, got) = (rasm(w), rasm(form));
    got == want || (tanwin_fath && got == want + "ا")
}

/// No stop form adds, drops or replaces a letter of the rasm (docs/decisions.md, "Stop forms keep the rasm"; print pp. 49,
/// 72, 111-112, 218, 300, 303): every word with a hamzah, the spine's and the farsh texts', the final hamzah alone and all,
/// read alone and after a word ending in each vowel and in a sākin, in both orders, with every option.
#[test]
fn every_stop_form_keeps_the_rasm() {
    let e = M.e;
    let mut all: Vec<Vec<Seg>> = e.base.iter().map(|w| w.to_vec()).collect();
    all.extend(e.variants.values().flatten().map(|v| v.word.clone()));
    all.retain(|w| w.iter().any(|s| s.hamzah.is_some()));
    let mut seen = HashSet::new();
    all.retain(|w| seen.insert(w.iter().map(|s| s.untagged()).collect::<Vec<_>>()));
    assert!(all.len() > 4500, "{}", all.len());
    let before = ["2:283:15", "10:79:2", "18:96:15", "2:140:13"].map(|s| e.base[e.d.at(slot(s)).unwrap()].to_vec());
    let prevs: Vec<Option<&[Seg]>> = [None].into_iter().chain(before.iter().map(|w| Some(w.as_slice()))).collect();
    let bad: Vec<String> = all
        .par_iter()
        .flat_map_iter(|w| {
            let mut bad = vec![];
            for prev in &prevs {
                for (scope, order) in [
                    (Scope::Final, ZaidOrder::TakhfifFirst),
                    (Scope::All, ZaidOrder::TakhfifFirst),
                    (Scope::All, ZaidOrder::TahqiqFirst),
                ] {
                    let st = Stop { table: &e.waqf, scope, prev: *prev, wasl_after: false, order, madhhabs: MadhhabOrder::QiyasFirst };
                    let tanwin = st.spots(w).unwrap().iter().any(|h| h.tanwin_fath);
                    for c in st.combos(w, Options::ALL).unwrap() {
                        if !keeps(w, &apply(w, &c), tanwin) {
                            bad.push(format!("{} {:?}", rasm(w), label(&c)));
                        }
                    }
                }
            }
            bad
        })
        .collect();
    assert!(bad.is_empty(), "{bad:?}");
    // a form with the seat of its hamzah dropped, or another letter in its place, does not keep it
    let w = stopped(KHALAF, "3:167:20");
    let form = stop(KHALAF).forms(&w, NONE).unwrap().swap_remove(0).segs;
    assert!(keeps(&w, &form, false));
    let seat = form.iter().position(|s| s.tashil && s.rasm == Some('ي')).unwrap();
    let mut other = form.clone();
    other[seat].rasm = Some('ا');
    let mut dropped = form;
    dropped.remove(seat);
    assert!(!keeps(&w, &other, false) && !keeps(&w, &dropped, false));
}

/// The clusters with the imālah's sign.
fn tilted(w: &[Seg]) -> BTreeSet<usize> {
    clusters(w).iter().enumerate().filter(|(_, c)| c.iter().any(|s| s.imala)).map(|(k, _)| k).collect()
}
/// What is wrong with the imālah of a word at a stop, against waṣl. One is gained only by a class of the stop (`may_gain`).
fn lost(wasl: &[Seg], stop: &[Seg], may_gain: bool) -> bool {
    let (a, b) = (tilted(wasl), tilted(stop));
    !a.is_subset(&b) || (a != b && !may_gain)
}
/// Where the imālah of the word stopped on is in a form of it: on its letter, on the eased hamzah, or on the letter before
/// where naql or idghām gives it the hamzah's fatḥah (budur 107, 189, 232, 247). None: a hamzah is gone or merged, and the
/// letters are not in their places.
fn moved(w: &[Seg], form: &[Seg], c: &Combo) -> Option<bool> {
    if clusters(form).len() != clusters(w).len() {
        return None;
    }
    let to = |k: usize| {
        let gives = |x: &&(Hamzah, _)| x.0.cl == k;
        let d = c.iter().find(gives).map(|x| x.1.takhfif);
        if matches!(d, Some(Takhfif::Naql | Takhfif::Idgham)) { k - 1 } else { k }
    };
    Some(tilted(form) == tilted(w).into_iter().map(to).collect())
}

/// The stop keeps the imālah, of every rāwī, at every word of a class of it. One is gained only by a class of the stop (hāʾ
/// al-taʾnīth's too, which 88:5:4 has), or where waṣl joins the word to a sākin (an alif, or the hamzah of the verb with a
/// rāʾ: wafi 155-156, budur 107); and every stop form of Ḥamzah and Hishām keeps it.
#[test]
fn a_stop_keeps_the_imala() {
    let e = M.e;
    let any = Tags::prefixed("imala:") | Tags::prefixed("imala_stop:");
    let at_stop = Tags::prefixed("imala_stop:") | Tags::prefixed("ha_tanith:");
    let bad: Vec<String> = Rawi::all()
        .flat_map(|r| e.reads[r.index()].iter().map(move |s| (r, *s)))
        .collect::<Vec<_>>()
        .into_par_iter()
        .filter(|(_, s)| e.d.at(*s).is_some_and(|i| e.base[i].tags().has(any)))
        .flat_map_iter(|(r, s)| {
            let at = Ref::words(s, s);
            let (a, b) = (words(r, at, false), words(r, at, true));
            let mut bad = vec![];
            let to_sakin = a.get(1).and_then(|n| n.first()).is_some_and(|x| x.wasl);
            let gains = to_sakin || b[0].iter().any(|x| x.has(at_stop));
            if lost(&a[0], &b[0], gains) {
                bad.push(format!("{} {s}", r.name()));
            }
            let st = stop(r.name());
            for c in st.combos(&b[0], Options::ALL).unwrap().iter().filter(|c| label(c).is_some()) {
                if moved(&b[0], &apply(&b[0], c), c) == Some(false) {
                    bad.push(format!("{} {s} {:?}", r.name(), label(c)));
                }
            }
            bad
        })
        .collect();
    assert!(bad.is_empty(), "{} {:?}", bad.len(), &bad[..bad.len().min(20)]);

    // the verb with a rāʾ read at the stop with no imālah, and a form that drops the eased hamzah's, are found
    let (tilt, flat) = (stopped(KHALAF, "6:76:5"), stopped("hafs", "6:76:5"));
    assert!(!lost(&tilt, &tilt, false) && lost(&tilt, &flat, true));
    let w = stopped("khallad", "17:83:6");
    let c = stop("khallad").combos(&w, NONE).unwrap().swap_remove(0);
    let mut form = apply(&w, &c);
    assert_eq!(moved(&w, &form, &c), Some(true));
    form.iter_mut().filter(|s| s.tashil).for_each(|s| s.imala = false);
    assert_eq!(moved(&w, &form, &c), Some(false));
}

/// A stop inside a passage: the word after it is still there, and the word stopped on is asked what it is asked with none
/// after it. Left out are the keys that are written at a stop as in waṣl, by the muṣḥaf's writing of an āyah's end: the ḍabṭ
/// of a tanwīn or nūn, the munfaṣil's sign, the ṣilah of a hāʾ.
#[test]
fn a_stop_does_not_read_the_next_word() {
    let written = ["dabt", "munfasil", "silah_ha_mutaharrik", "silah_ha_listed", "madd_arid"];
    let keys = |r: &str, at: Ref, stop: bool| -> BTreeSet<String> {
        let c = M.e.choices(rawi(r), at, Some(stop), &Chosen::new(), false).unwrap();
        let of_word = c.ran.asked.iter().filter(|a| a.i == 0).map(|a| a.key.name().to_owned());
        of_word.filter(|k| !written.contains(&k.as_str())).collect()
    };
    for (r, s, key) in [
        ("hafs", "2:7:9", "idgham_ghunna"),
        (KHALAF, "2:7:9", "idgham_ghunna"),
        ("hafs", "2:7:12", "idgham_ghunna"),
        ("hafs", "3:4:14", "idgham_ghunna"),
        (KHALAF, "2:142:8", "ha_jam_sakin_kasra"),
        (KHALAF, "2:61:38", "ha_jam_sakin_yaa"),
        ("duri_abuamr", "2:61:38", "mim_jam_sakin"),
        ("duri_kisai", "2:167:14", "ha_jam_sakin_yaa"),
        ("hafs", "2:30:24", "ya_idafa_fath"),
        ("hafs", "2:249:19", "ya_idafa_kasr"),
        ("hafs", "2:40:9", "ya_idafa_damm"),
    ] {
        let at = Ref::words(slot(s), slot(s));
        assert!(keys(r, at, false).contains(key), "{r} {s} {key}: in waṣl");
        assert_eq!(keys(r, at, true), keys(r, at.alone(), true), "{r} {s}");
        assert!(!keys(r, at, true).contains(key), "{r} {s} {key}: at a stop");
    }
}

/// The small letter of an ibdāl keeps to the hamzah's seat: the standing alif is on a kashida only where the hamzah was.
#[test]
fn a_small_alif_takes_the_kashida_of_its_hamzah() {
    let on_kashida = |s: &str, before: &str| {
        let ws = words(rawi(KHALAF), Ref::words(slot(before), slot(s)), true);
        let st = Stop { prev: Some(&ws[0]), ..stop(KHALAF) };
        let form = st.forms(&ws[1], NONE).unwrap().swap_remove(0).segs;
        form.iter().find(|x| x.small == Some(Small::Alif)).unwrap().tatweel
    };
    assert!(!on_kashida("18:96:16", "18:96:15") && on_kashida("9:44:2", "9:44:1"));
}

/// The words before a stop by naql at which the text of Warsh is no measure, and why. He reads the two words with no naql where
/// nothing is said of it: another word or another way of the same one.
const NO_TWIN: [(Slot, &str); 14] = [
    (Slot::new(2, 259, 61), "budur 54"),
    (Slot::new(3, 75, 8), "budur 66"),
    (Slot::new(3, 75, 16), "budur 66"),
    (Slot::new(9, 109, 1), "his naql has another vowel: budur 140"),
    (Slot::new(9, 109, 11), "his naql has another vowel: budur 140"),
    (Slot::new(20, 77, 5), "budur 205"),
    (Slot::new(23, 114, 1), "budur 220"),
    (Slot::new(26, 52, 4), "budur 231"),
    (Slot::new(27, 28, 4), "budur 235"),
    (Slot::new(34, 23, 6), "his naql has another vowel: budur 260"),
    (Slot::new(36, 35, 5), "budur 266"),
    (Slot::new(40, 26, 13), "budur 279"),
    (Slot::new(69, 19, 9), "the naql is the second of his two ways: wafi 109-110; budur 326"),
    (Slot::new(72, 20, 1), "budur 330"),
];

/// The word with the vowel that `next` opens with in place of its last sukūn sign.
fn with_vowel(word: &str, next: &str) -> String {
    let vowel = next.chars().find(|c| ('\u{64e}'..='\u{650}').contains(c)).expect("a vowel");
    let (before, after) = word.rsplit_once('\u{6e1}').expect("a sukūn sign");
    format!("{before}{vowel}{after}")
}

/// Where Khalaf or Khallād stop by the naql of an opening hamzah, the word before ends as the text of Warsh, whose naql is the measure
/// (docs/decisions.md, "The word before a stop by naql is written with the vowel"), writes it: at every such place but the ones where
/// his text has no such naql (`NO_TWIN`, exactly), which are held to the rule itself: the vowel of Ḥamzah's own hamzah for the sukūn,
/// and no line left that says the letter sākin. A tanwīn is as in waṣl (his own may be on another
/// letter: نَبِيٓءٍ). None is offered after the plural's mīm (wafi 105 n. 1; budur 67).
#[test]
fn the_word_before_a_stop_by_naql_is_written_as_warsh_writes_it() {
    let (e, none, warsh) = (M.e, Chosen::new(), rawi("warsh"));
    let opens = |s: Slot| e.d.hafs_text(s).starts_with(['أ', 'إ', 'ء']);
    for r in [KHALAF, "khallad"] {
        let r = rawi(r);
        let pairs = e.reads[r.index()].par_windows(2).filter(|p| p[0].surah() == p[1].surah() && opens(p[1]));
        // (the place; whether a vowel is due; whether it is written; whether Warsh has it so; whether the mīm is the plural's)
        let found: Vec<(Slot, bool, bool, bool, bool)> = pairs
            .filter_map(|p| {
                let at = Ref::words(p[0], p[1]);
                let c = e.choices(r, at, Some(true), &none, false).unwrap();
                let i = c.span.len() - 2;
                let was = &c.ran.p.words[i];
                let naql = |f: &&(String, mushaf_engine::choices::Stop)| {
                    f.1.combo().is_some_and(|c| c.iter().any(|(_, d)| d.initial && d.takhfif == Takhfif::Naql))
                };
                let Some(form) = c.forms.iter().find(naql) else {
                    return was.last().filter(|s| s.has(tag::MIM_JAM)).map(|_| (p[0], false, false, false, true));
                };
                assert!(!was.iter().any(|s| s.has(tag::MIM_JAM) && s.sukun), "{} {}: a naql onto the plural's mīm", r.name(), p[0]);
                let words = c.read(&Chosen::from([("waqf".into(), form.0.clone())]), false).unwrap();
                let now = words[i].text.clone().unwrap();
                let due = !was.iter().any(|s| s.tanwin.is_some() || s.has(tag::MADD_HARFI));
                let wasl = write::write(was, &e.d.sign(p[0])).unwrap();
                let w = e.choices(warsh, at, Some(false), &none, false).unwrap();
                let took = w.ran.asked.iter().any(|a| a.key == Key::NaqlWord && a.value == Val::Naql);
                let his = w.read(&none, false).unwrap().into_iter().find(|w| w.slot == p[0]).and_then(|w| w.text).unwrap_or_default();
                // (past a silent alif)
                let end = |t: &str| text::letters(t.trim_end_matches("اْ")).pop();
                Some((p[0], due, now != wasl, took && (due && end(&his) == end(&now) || !due), false))
            })
            .collect();
        let of = |f: fn(&(Slot, bool, bool, bool, bool)) -> bool| found.iter().filter(|x| f(x)).map(|x| x.0).collect::<Vec<_>>();
        assert_eq!(of(|x| x.1 && !x.2), [], "{}: a word left as in waṣl", r.name());
        assert_eq!(of(|x| x.1 && !x.3), NO_TWIN.map(|x| x.0), "{}: the words Warsh does not write so", r.name());
        assert_eq!(of(|x| !x.1 && (x.2 || !x.3) && !x.4), [], "{}: a tanwīn changed, or with no naql of his", r.name());
        let n = (of(|x| x.1 && x.2).len(), of(|x| !x.1 && !x.4).len(), of(|x| x.4).len());
        assert_eq!(n, (1129, 1080, 888), "{}: written, as in waṣl, the plural's mīm before a hamzah", r.name());
        for (s, why) in NO_TWIN {
            let next = e.reads[r.index()][e.place(r, s).unwrap() + 1];
            let wasl = e.choices(r, Ref::words(s, next), Some(false), &none, false).unwrap().read(&none, false).unwrap();
            let c = e.choices(r, Ref::words(s, next), Some(true), &none, false).unwrap();
            let form = c.forms.iter().find(|f| f.0.starts_with("naql")).unwrap().0.clone();
            let words = c.read(&Chosen::from([("waqf".into(), form)]), false).unwrap();
            let [was, own] = [0, 1].map(|i| wasl[i].text.as_deref().unwrap());
            assert_eq!(words[0].text, Some(with_vowel(was, own)), "{} {s} ({why})", r.name());
        }
    }
}

/// A word whose hāʾ is sākin by a rule of its own (wafi 69; budur 66, 235) has that line wherever it is written so, and not before a
/// stop by naql, which gives the hāʾ a vowel.
#[test]
fn a_ha_that_takes_the_vowel_of_a_naql_has_no_line_that_says_it_sakin() {
    for (r, surah, at) in [(KHALAF, 27, vec!["27:28:4"]), ("khallad", 3, vec!["3:75:8", "3:75:16"])] {
        // (as JSON, for the words a form leaves out are as by the default, and those that leaves out as in waṣl)
        let got = serde_json::to_value(mushaf_engine::record::capture(M.e, rawi(r), surah).unwrap()).unwrap();
        for x in at {
            let marked = got["marked"].as_array().unwrap().iter().position(|w| w["slot"] == x).unwrap();
            let stop = &got["within"][marked + 1];
            let mut naql = 0;
            for (form, words) in stop["waqf"].as_object().unwrap() {
                let word = [&words[x], &stop["words"][x], &got["marked"][marked]].into_iter().find(|w| !w.is_null()).unwrap();
                let says = word["rules"].as_array().unwrap().iter().any(|l| l["cat"] == "silah_ha_listed");
                assert_eq!(says, !form.starts_with("naql"), "{r} {x} {form}: {}", word["text"]);
                naql += form.starts_with("naql") as usize;
            }
            assert!(naql > 0 && naql < stop["waqf"].as_object().unwrap().len(), "{r} {x}: {}", stop["waqf"]);
        }
    }
}
