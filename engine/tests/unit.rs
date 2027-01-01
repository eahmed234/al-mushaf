//! Parts of the engine each by itself, on made input: the tests of `src/x.rs` are in the module `x`.

mod canonical {
    use mushaf_engine::canonical::{json, of_value};
    use serde_json::json;

    #[test]
    fn the_keys_are_sorted_at_every_depth() {
        let v = json!({"b": [1, {"z": null, "a": true}], "a": {"ي": 1, "ا": 2, "Z": 3, "\u{1f4d6}": 4, "\u{ffff}": 5}, "": []});
        let want = "{\"\":[],\"a\":{\"Z\":3,\"ا\":2,\"ي\":1,\"\u{ffff}\":5,\"\u{1f4d6}\":4},\"b\":[1,{\"a\":true,\"z\":null}]}";
        assert_eq!(json(&v).unwrap(), want);
        assert_eq!(json(&json!({"y": 1, "x": 2})), json(&json!({"x": 2, "y": 1})));
        assert_ne!(json(&json!({"y": 1, "x": 2})), json(&json!({"x": 1, "y": 2})));
    }

    /// A value is written straight as its JSON is, whatever it is made of.
    #[test]
    fn a_value_and_its_json_are_written_the_same() {
        #[derive(serde::Serialize)]
        struct Unit;
        #[derive(serde::Serialize)]
        struct Newtype(Option<f32>);
        #[derive(serde::Serialize)]
        enum One {
            Plain,
            Of(Vec<u8>),
            Two(i64, char),
            Named { z: bool, a: Unit },
        }
        #[derive(serde::Serialize)]
        struct All {
            z: (Newtype, Newtype),
            list: Vec<One>,
            #[serde(flatten)]
            flat: std::collections::BTreeMap<String, Vec<Vec<u8>>>,
            by: std::collections::BTreeMap<u32, &'static str>,
            a: f64,
        }
        let all = All {
            z: (Newtype(Some(0.1)), Newtype(None)),
            list: vec![One::Plain, One::Of(vec![]), One::Two(-1, 'ي'), One::Named { z: true, a: Unit }],
            flat: [("m\"".into(), vec![vec![], vec![1, 2]]), ("b".into(), vec![])].into(),
            by: [(2, "["), (10, "{")].into(),
            a: 1.0,
        };
        assert_eq!(json(&all).unwrap(), of_value(&serde_json::to_value(&all).unwrap()).unwrap());
    }

    #[test]
    fn only_what_must_be_is_escaped() {
        assert_eq!(json("ءَ\u{200f}/\"\\\n\u{1}").unwrap(), "\"ءَ\u{200f}/\\\"\\\\\\n\\u0001\"");
    }
}

mod diff {
    use mushaf_engine::diff::{Op, Tag, carried, changed, opcodes};

    fn ops(a: &str, b: &str) -> String {
        let letter = |o: &Op| match o.tag {
            Tag::Equal => '=',
            Tag::Replace => '~',
            Tag::Delete => '-',
            Tag::Insert => '+',
        };
        let one = |o: &Op| format!("{}{}{}", &a[o.a1..o.a2], letter(o), &b[o.b1..o.b2]);
        opcodes(a.as_bytes(), b.as_bytes()).iter().map(one).collect::<Vec<_>>().join(" ")
    }

    #[test]
    fn what_changed() {
        assert_eq!(ops("abxcd", "abcd"), "ab=ab x- cd=cd");
        assert_eq!(ops("qabxcd", "abycdf"), "q- ab=ab x~y cd=cd +f");
        assert_eq!(ops("abc", "xyz"), "abc~xyz");
        assert_eq!(ops("abc", "abc"), "abc=abc");
        assert_eq!([ops("", "ab"), ops("ab", ""), ops("", "")], ["+ab", "ab-", ""]);
    }

    /// The longest run first, though a shorter one comes before it; of two as long the earliest, in the first sequence and
    /// then in the second.
    #[test]
    fn which_run_is_kept() {
        assert_eq!(ops("axbcd", "bcda"), "ax- bcd=bcd +a");
        assert_eq!(ops("abcab", "ab"), "ab=ab cab-");
        assert_eq!(ops("ab", "abcab"), "ab=ab +cab");
        assert_eq!(ops("abab", "baba"), "+b aba=aba b-");
    }

    /// Of every two words of three letters up to five long: the steps cover both in order, a run kept is the same in both,
    /// a step that is not kept has something, and no two of a kind meet.
    #[test]
    fn the_steps_make_the_one_into_the_other() {
        let mut words = vec![vec![]];
        for n in 0..5 {
            let longer: Vec<Vec<u8>> = words.iter().filter(|w: &&Vec<u8>| w.len() == n)
                .flat_map(|w| b"abc".map(|c| [&w[..], &[c]].concat())).collect();
            words.extend(longer);
        }
        for a in &words {
            for b in &words {
                let (mut i, mut j, mut before) = (0, 0, None);
                for o in opcodes(a, b) {
                    assert_eq!((o.a1, o.b1), (i, j), "{a:?} {b:?}");
                    let (x, y) = (&a[o.a1..o.a2], &b[o.b1..o.b2]);
                    assert!(match o.tag {
                        Tag::Equal => x == y && !x.is_empty(),
                        Tag::Replace => !x.is_empty() && !y.is_empty(),
                        Tag::Delete => !x.is_empty() && y.is_empty(),
                        Tag::Insert => x.is_empty() && !y.is_empty(),
                    });
                    assert_ne!(before.replace(o.tag == Tag::Equal), Some(o.tag == Tag::Equal), "{a:?} {b:?}");
                    (i, j) = (o.a2, o.b2);
                }
                assert_eq!((i, j), (a.len(), b.len()));
            }
        }
    }

    #[test]
    fn the_places_that_changed() {
        let of = |a: &str, b: &str| changed(a.as_bytes(), b.as_bytes());
        assert_eq!(of("abc", "abc"), [0usize; 0]);
        assert_eq!(of("abc", "axc"), [1]);
        assert_eq!(of("ac", "abbc"), [1, 2]);
        // (what is left out is at the next letter, or at the last)
        assert_eq!(of("abc", "ac"), [1]);
        assert_eq!(of("abc", "ab"), [1]);
        assert_eq!(of("a", ""), [0usize; 0]);
    }

    #[test]
    fn where_a_place_went() {
        let of = |a: &str, b: &str| (0..=a.len()).map(|i| carried(a.as_bytes(), b.as_bytes(), i)).collect::<Vec<_>>();
        assert_eq!(of("abc", "xabc"), [1, 2, 3, 3]);
        assert_eq!(of("abc", "ac"), [0, 1, 1, 1]);
        assert_eq!(of("abcd", "axd"), [0, 1, 1, 2, 2]);
    }
}

mod labels {
    use mushaf_engine::labels::{Labels, WAQF, waqf_pages};
    use std::path::Path;

    #[test]
    fn names() {
        let l = Labels::load(Path::new("..")).unwrap();
        let (own, from) = l.of("tashil", Some("hamzatayn")).unwrap();
        assert_eq!((from.as_str(), own.en.is_some()), ("hamzatayn", true));
        assert_eq!(l.of("tashil", None).unwrap().1, *l.0.iter().find(|t| t.1.wujuh.iter().any(|w| w.id == "tashil")).unwrap().0);
        let two = l.of("tashil+naql", Some(WAQF)).unwrap();
        assert_eq!(two.0.en.unwrap().split(" + ").count(), 2);
        assert!(l.of("no such value", Some(WAQF)).is_none() && l.of("tashil+no such value", Some(WAQF)).is_none());
        assert_eq!(waqf_pages("tashil+tashil"), ["wafi 116"]);
    }
}

mod layout {
    use mushaf_engine::layout::first_page;

    #[test]
    fn the_pages_of_a_file() {
        assert_eq!(first_page("a", "a", &[2, 3, 4]), Ok(2));
        for (layout, numbers) in [("b", &[1, 2][..]), ("a", &[1, 3]), ("a", &[1, 1]), ("a", &[2, 1]), ("a", &[0, 1]), ("a", &[])] {
            assert!(first_page("a", layout, numbers).is_err(), "{layout} {numbers:?}");
        }
    }
}

mod page {
    use mushaf_engine::page::{Range, WordItem, differing, mark_farsh};

    const THEIRS: &str = "تَرۡجِعُونَ";
    const HIS: &str = "تُرۡجَعُونَ";

    /// The tāʾ and the jīm differ by a vowel; a letter Ḥafṣ has and the text lacks is the letter before the gap; the whole word
    /// where fewer than half the letters match.
    #[test]
    fn the_letters_that_differ() {
        assert_eq!(differing(THEIRS, HIS), [[0, 2], [4, 6]]);
        assert_eq!(differing("وَهُوَ", "وَهُوَ"), <[Range; 0]>::default());
        assert_eq!(differing("مَلِكِ", "مَٰلِكِ"), [[0, 2]]);
        assert_eq!(differing("قُلۡ", "قَالُوا"), [[0, 4]]);
    }

    #[test]
    fn a_farsh_place_is_marked_where_it_differs() {
        let mark = |text: Option<&str>, hafs: Option<&str>, khulf, on: Option<(Range, bool)>| {
            let marks: Vec<_> = on.iter().map(|(r, _)| serde_json::json!({"rule": 7, "cp": [r]})).collect();
            let it = serde_json::json!({"slot": "2:29:16", "text": text, "hafs": hafs, "marks": marks});
            let mut it: WordItem<u32> = serde_json::from_value(it).unwrap();
            mark_farsh(&mut it, khulf, |_| on.is_some_and(|(_, differs)| differs));
            (it.farsh, it.diff)
        };
        let (theirs, his) = (Some(THEIRS), Some(HIS));
        assert_eq!(mark(Some("وَهُوَ"), None, false, None), (false, vec![]));
        assert_eq!(mark(Some("وَهُوَ"), None, true, None), (true, vec![]));
        assert_eq!(mark(None, Some("وَهُوَ"), false, None), (true, vec![]));
        assert_eq!(mark(theirs, his, false, None), (true, vec![[0, 2], [4, 6]]));
        // the letters a differing rule colours are the rule's; all of them so: no farsh mark
        assert_eq!(mark(theirs, his, false, Some(([0, 2], true))), (true, vec![[4, 6]]));
        assert_eq!(mark(theirs, his, false, Some(([0, 6], true))), (false, vec![]));
        assert_eq!(mark(theirs, his, false, Some(([0, 6], false))), (true, vec![[0, 2], [4, 6]]));
    }
}

mod random {
    use mushaf_engine::random::Random;

    #[test]
    fn a_seed_draws_the_same_and_another_does_not() {
        let draw = |seed: &str| {
            let mut r = Random::new(seed);
            (0..20).map(|_| r.below(1000)).collect::<Vec<_>>()
        };
        assert_eq!(draw("7:warsh"), draw("7:warsh"));
        assert_ne!(draw("7:warsh"), draw("7:qalun"));
        assert_ne!(draw(""), draw("a"));
    }

    #[test]
    fn every_number_is_drawn_about_as_often() {
        let (mut r, mut n) = (Random::new("even"), [0; 7]);
        (0..70_000).for_each(|_| n[r.below(7)] += 1);
        assert!(n.iter().all(|n| (9_500..10_500).contains(n)), "{n:?}");
        for (p, of) in [(0.0, 0..=0), (0.6, 5_800..=6_200), (1.0, 10_000..=10_000)] {
            let n = (0..10_000).filter(|_| r.chance(p)).count();
            assert!(of.contains(&n), "{p}: {n}");
        }
    }

    #[test]
    fn a_sample_has_no_item_twice_and_a_shuffle_keeps_them_all() {
        let (mut r, all) = (Random::new("sample"), (0..50).collect::<Vec<_>>());
        for n in [0, 1, 4, 50, 60] {
            let mut got = r.sample(&all, n);
            got.sort_unstable();
            got.dedup();
            assert_eq!(got.len(), n.min(50));
        }
        let mut x = all.clone();
        r.shuffle(&mut x);
        assert_ne!(x, all);
        x.sort_unstable();
        assert_eq!(x, all);
    }
}

mod seg {
    use mushaf_engine::seg::{LETTERS, is_rasm_letter};

    #[test]
    fn the_letters_as_bits() {
        let wrong = (0..=char::MAX as u32).filter_map(char::from_u32).find(|c| is_rasm_letter(*c) != LETTERS.contains(*c));
        assert_eq!(wrong, None);
    }
}

mod shown {
    use mushaf_engine::shown::bare;

    #[test]
    fn a_row_is_named_without_its_numbers() {
        let names = ["badal_tul_2_1", "badal_tul", "a_12", "a12", "a_1b", "_3"];
        assert_eq!(names.map(bare), ["badal_tul", "badal_tul", "a", "a12", "a_1b", ""]);
    }
}

mod span {
    use mushaf_engine::slot::Slot;
    use mushaf_engine::span::Ref;

    #[test]
    fn a_passage_cut_inside_its_ayahs() {
        let slot = |s| Slot::parse(s).unwrap();
        let at = Ref::words(slot("2:5:3"), slot("2:6:1"));
        assert_eq!(Ref::parse("2:5:3-2:6:1"), Ok(at));
        assert_eq!(Ref::parse("2:5:3"), Ok(Ref::words(slot("2:5:3"), slot("2:5:3"))));
        assert_ne!(at, at.alone());
        assert!(Ref::parse("2:5:3-2:6").is_err() && Ref::parse("2:5:3-2:5:4-2:5:5").is_err());
        assert_eq!(Ref::parse("2:5@2:5:3"), Ok(Ref::from_word(slot("2:5:3"))));
    }
}

mod statements {
    use mushaf_engine::data::Res;
    use mushaf_engine::rawi::Rawi;
    use mushaf_engine::seg::Tags;
    use mushaf_engine::slot::Slot;
    use mushaf_engine::statements::{Choice, Statements};
    use mushaf_engine::vocab::{Key, Val};

    fn st(rows: &str) -> Statements {
        let keys = r#"{"badal": {"table": "badal", "case": null, "listed": "badal", "values": ["qasr", "tawassut", "ishba"]},
                       "munfasil": {"table": "munfasil", "case": null, "listed": null, "values": ["qasr", "tawassut"]}}"#;
        let lemmas = r#"{"w": ["2:1:2", "2:1:3"]}"#;
        let j = |s: &str| serde_json::from_str::<serde_json::Value>(s).unwrap();
        Statements::new(
            serde_json::from_value(j(rows)).unwrap(),
            serde_json::from_value(j(keys)).unwrap(),
            serde_json::from_value(j(lemmas)).unwrap(),
        )
        .unwrap()
    }
    const ANY: &str = r#"{"id": "badal", "rule": "badal", "kind": "case", "values": {"warsh": ["qasr", "ishba"], "default": ["qasr"]}}"#;

    fn ask(s: &Statements, slot: &str) -> Res<(Vec<Val>, String)> {
        let a = s.resolve(Rawi::parse("warsh").unwrap(), Key::Badal, Slot::parse(slot).unwrap(), Tags::default())?;
        Ok((a.values.to_vec(), a.key.to_string()))
    }

    #[test]
    fn the_most_specific_wins() {
        let s = st(&format!(
            r#"[{ANY},
            {{"id": "{{key}}@{{place}}", "rule": "table:badal", "kind": "listed", "where": {{"lemma": ["w"]}}, "values": {{"warsh": ["qasr"]}}}},
            {{"id": "{{key}}@{{place}}", "rule": "table:badal", "kind": "listed", "where": {{"place": ["2:1:3"]}}, "values": {{"warsh": ["ishba", "qasr"]}}}}]"#
        ));
        assert_eq!(ask(&s, "2:1:1").unwrap(), (vec![Val::Qasr, Val::Ishba], "badal".into()));
        assert_eq!(ask(&s, "2:1:2").unwrap(), (vec![Val::Qasr], "badal@2:1:2".into()));
        // (the place's values are the lemma's no longer: its own choice)
        assert_eq!(ask(&s, "2:1:3").unwrap(), (vec![Val::Ishba, Val::Qasr], "badal@2:1:3".into()));
    }

    #[test]
    fn two_statements_of_one_rank_and_no_statement_are_refused() {
        let two = r#"{"id": "b", "rule": "badal", "kind": "case", "values": {"warsh": ["ishba"]}}"#;
        assert!(ask(&st(&format!("[{ANY}, {two}]")), "2:1:1").unwrap_err().contains("one rank"));
        assert!(ask(&st("[]"), "2:1:1").unwrap_err().contains("none has a default"));
    }

    #[test]
    fn a_choice_reaches_its_place_before_its_key_and_only_with_a_value_he_has() {
        let s = st(&format!("[{ANY}]"));
        let slot = Slot::parse("2:1:1").unwrap();
        let a = s.resolve(Rawi::parse("warsh").unwrap(), Key::Badal, slot, Tags::default()).unwrap();
        let v = |c: &[(&str, &str)]| Choice::new(c.iter().copied()).value(&a, slot);
        assert_eq!(v(&[]), Val::Qasr);
        assert_eq!(v(&[("badal", "ishba")]), Val::Ishba);
        assert_eq!(v(&[("badal", "tawassut")]), Val::Qasr);
        assert_eq!(v(&[("badal", "ishba"), ("badal@2:1:1", "qasr")]), Val::Qasr);
        assert_eq!(v(&[("start:badal@2:1:1", "tawassut"), ("badal", "ishba")]), Val::Tawassut);
    }
}

mod stops {
    use foldhash::HashSet;
    use mushaf_engine::decode::decode;
    use mushaf_engine::pack::{At, bundle_name};
    use mushaf_engine::page::{Mark, Own, WordItem};
    use mushaf_engine::slot::Slot;
    use mushaf_engine::stops::{Delta, End, Unread, changed_hamzahs, writing_only};

    const X: Slot = Slot::new(2, 2, 2);

    pub fn rule(cat: &'static str, wajh: &'static str) -> Own {
        let (cat, wajh) = (cat.into(), wajh.into());
        Own { cat, wajh, slot: None, differs: true, text_visible: true, placed: true, off_page: false }
    }
    pub fn word(slot: Slot, text: &str, rules: Vec<Own>) -> WordItem<At> {
        WordItem {
            slot,
            text: Some(text.into()),
            pause: None,
            added: false,
            hafs: None,
            marks: vec![],
            bars: vec![],
            dot: vec![],
            overline: false,
            sajdah: None,
            farsh: false,
            diff: vec![],
            rules,
            notes: vec![],
        }
    }

    #[test]
    fn a_delta_gives_the_item_back() {
        let base = WordItem { farsh: true, bars: vec![At(X, 0)], ..word(X, "ب", vec![rule("badal", "qasr")]) };
        let item = WordItem { sajdah: Some(0), ..word(X, "ت", vec![]) };
        let d = Delta::of(&base, &item);
        assert_eq!(d.on(&base), item);
        let json = serde_json::to_string(&d).unwrap();
        assert_eq!(json, r#"{"text":"ت","sajdah":0,"bars":null,"farsh":null,"rules":null}"#);
        assert_eq!(serde_json::from_str::<Delta>(&json).unwrap(), d);
        assert_eq!(Delta::of(&base, &base), Delta::default());
        assert!(serde_json::from_str::<Delta>(r#"{"other":1}"#).is_err());
    }

    #[test]
    fn a_stopped_word_lists_what_the_stop_reads() {
        let y = Slot::new(2, 2, 3);
        let rules = ["munfasil", "imala_listed", "badal", "imala_listed_stop", "madd_arid"];
        let rules = rules.map(|c| rule(c, "w")).to_vec();
        let bars = vec![At(X, 3), At(X, 1), At(X, 0), At(y, 0)];
        let near = WordItem { bars, ..word(y, "ب", vec![rule("munfasil", "w")]) };
        let marks = [2, 4].map(|k| Mark { rule: At(X, k), cp: vec![[0, 1]] }).to_vec();
        let mut its = [WordItem { marks, ..word(X, "ب", rules) }, near];
        writing_only(&mut its, X, &Unread { own: HashSet::from_iter([2]), ..Unread::default() });
        let left: Vec<&str> = its[0].rules.iter().map(|r| &*r.cat).collect();
        assert_eq!(left, ["imala_listed", "madd_arid"]);
        assert_eq!(its[0].marks, [Mark { rule: At(X, 1), cp: vec![[0, 1]] }]);
        // (the listed imālah of the stop is the word's own: one line)
        assert_eq!(its[1].bars, [At(X, 0), At(y, 0)]);
        assert_eq!(its[1].rules.len(), 1);
        // a munfaṣil the stop meets is listed, and another is not
        let two = || [word(X, "ب", vec![rule("munfasil", "ishba"), rule("munfasil", "w")])];
        let left = |met: &[usize]| {
            let mut its = two();
            writing_only(&mut its, X, &Unread { met: met.iter().copied().collect(), ..Unread::default() });
            its[0].rules.iter().map(|r| r.wajh.to_string()).collect::<Vec<_>>()
        };
        assert_eq!((left(&[0]), left(&[])), (vec!["ishba".to_owned()], vec![]));
    }

    #[test]
    fn hamzahs_changed_at_the_stop() {
        let of = |t: &str| decode(t).unwrap().segs;
        assert_eq!(changed_hamzahs(&of("ءبء"), &of("ءبا")), HashSet::from_iter([2]));
        assert_eq!(changed_hamzahs(&of("ءبء"), &of("ءبء")), HashSet::default());
        let mut eased = of("ءبء");
        eased[0].tashil = true;
        assert_eq!(changed_hamzahs(&of("ءبء"), &eased), HashSet::from_iter([0]));
        // (eased in waṣl: kept by a stop that leaves it so, whatever is done to the other, and changed by one that does not)
        assert_eq!(changed_hamzahs(&eased, &eased), HashSet::default());
        let mut both = eased.clone();
        both[2].tashil = true;
        assert_eq!(changed_hamzahs(&eased, &both), HashSet::from_iter([2]));
        assert_eq!(changed_hamzahs(&eased, &of("ءبء")), HashSet::from_iter([0]));
    }

    #[test]
    fn ends() {
        let of = |t| End::of(Some(t));
        assert_eq!([of("بَة"), of("بٌ"), of("بُ")], [End::Taa, End::Tanwin, End::Vowel]);
        assert_eq!([of("بً"), of("بًا")], [End::TanwinFath; 2]);
        assert_eq!([of("ب"), of("بُو"), End::of(None)], [End::Sakin, End::Same, End::Same]);
    }

    #[test]
    fn names_of_bundles() {
        assert_eq!([1, 8, 9, 604].map(bundle_name), ["p001-008", "p001-008", "p009-016", "p601-608"]);
    }
}

mod stops_checks {
    use super::stops::{rule, word};
    use indexmap::{IndexMap, IndexSet};
    use mushaf_engine::labels::Labels;
    use mushaf_engine::pack::{self, At, bundle_name};
    use mushaf_engine::page::{Own, WordItem};
    use mushaf_engine::rawi::Rawi;
    use mushaf_engine::slot::Slot;
    use mushaf_engine::stops::checks::{Against, Base, Catalogue, contradictions, unlabelled, unlabelled_rules};
    use mushaf_engine::stops::{Bundle, Delta, Drawn, Form, PageRow, SCHEMA, StopRow, WayLabels};
    use std::collections::BTreeMap;
    use std::path::Path;
    use std::rc::Rc;

    const X: Slot = Slot::new(2, 2, 2);

    /// A bundle of one page with one stop, of this form, that leaves the word with this text and these rules.
    fn bundle(label: &str, base: &WordItem<At>, text: &str, rules: Vec<Own>) -> Bundle {
        let drawn = Drawn::from([(X, 0)]);
        let forms = vec![Form(Some(label.into()), vec![], Some(drawn))];
        let row = StopRow { forms, default: 0, keys: vec![], still: vec![], end: None, ways: vec![], lengths: None, again: vec![], starts: vec![], by: None, joined: false };
        Bundle {
            schema: SCHEMA,
            rawi: Rawi::HAFS,
            layout: "madinah15".into(),
            bundle: bundle_name(1),
            pack: pack::SCHEMA,
            labels: BTreeMap::new(),
            rule_names: BTreeMap::new(),
            starts: BTreeMap::new(),
            by_names: BTreeMap::new(),
            ends: BTreeMap::new(),
            ways: IndexSet::new(),
            way_labels: WayLabels::default(),
            why: BTreeMap::new(),
            items: IndexSet::from([Delta::of(base, &word(X, text, rules))]),
            keys: IndexSet::new(),
            pages: IndexMap::from([(1, PageRow { base: String::new(), stops: IndexMap::from([(X, row)]), before: None, near: vec![] })]),
        }
    }

    #[test]
    fn a_form_that_contradicts_a_rule() {
        let wasl = word(X, "بء", vec![]);
        let found = |label, text, rules| {
            let base = Rc::new(Base::from_iter([(X, wasl.clone())]));
            let got = contradictions(&bundle(label, &wasl, text, rules), |_| Ok(base.clone())).unwrap();
            got.into_iter().map(|c| c.against).collect::<Vec<_>>()
        };
        assert_eq!(found("ibdal", "با", vec![rule("hamzatayn", "tahqiq")]), [Against::Pronounced]);
        assert_eq!(found("ibdal_madd", "با", vec![rule("muttasil", "ishba")]), [Against::Length]);
        assert_eq!(found("ibdal_tawassut", "با", vec![rule("muttasil", "ishba")]), [Against::Length]);
        assert_eq!(found("naql+tahqiq", "بء", vec![rule("ibdal_sakin", "ibdal")]), [Against::Tahqiq]);
        assert_eq!(found("ibdal", "با", vec![rule("muttasil", "ishba"), rule("badal", "qasr")]), []);
        assert_eq!(found("tahqiq", "بء", vec![rule("hamzatayn", "tahqiq")]), []);
    }

    #[test]
    fn a_name_that_is_missing() {
        let l = Labels::load(Path::new("..")).unwrap();
        let wasl = word(X, "ب", vec![]);
        let of = |label| unlabelled(&bundle(label, &wasl, "ب", vec![]), &l).into_iter().collect::<Vec<_>>();
        assert_eq!(of("no_such_form"), ["no_such_form"]);
        assert_eq!(of("tahqiq"), <[&str; 0]>::default());

        let c = r#"{"keys": [{"key": "badal@9:9:9", "category": "badal", "labels": {"qasr": {"en": "x"}}}]}"#;
        let c: Catalogue = serde_json::from_str(c).unwrap();
        let of = |wajh| bundle("tahqiq", &wasl, "ب", vec![rule("badal", wajh)]);
        let rules = |wajh| unlabelled_rules(&of(wajh), &c).unwrap().len();
        assert_eq!((rules("no_such_wajh"), rules("qasr")), (1, 0));
    }
}

mod no_test_left_out {
    //! The crate is built with `test = false` and `autotests = false` (Cargo.toml), so a test written under `src/`, or in a file
    //! of `tests/` that is neither a module of `main.rs` nor a `[[test]]`, would never run.
    use std::path::Path;

    /// The lines of a source text that make a test of it.
    fn test_lines(text: &str) -> Vec<usize> {
        let marks = ["#[test]", "#[cfg(test)]", "#[cfg(all(test", "#[cfg(any(test"];
        text.lines().enumerate().filter(|(_, l)| marks.iter().any(|m| l.trim_start().starts_with(m))).map(|(i, _)| i + 1).collect()
    }

    fn found(dir: &Path, out: &mut Vec<String>) {
        for e in std::fs::read_dir(dir).unwrap() {
            let p = e.unwrap().path();
            if p.is_dir() {
                found(&p, out);
            } else if p.extension().is_some_and(|x| x == "rs") {
                out.extend(test_lines(&std::fs::read_to_string(&p).unwrap()).iter().map(|n| format!("{}:{n}", p.display())));
            }
        }
    }

    #[test]
    fn every_test_is_under_tests() {
        let mut out = Vec::new();
        found(&Path::new(env!("CARGO_MANIFEST_DIR")).join("src"), &mut out);
        assert!(out.is_empty(), "a test under src/ does not run (Cargo.toml, test = false): move it to tests/\n{}", out.join("\n"));
    }

    /// The files of `tests/` that no program has.
    fn left_out(files: &[String], main: &str, cargo: &str) -> Vec<String> {
        let has = |text: &str, line: String| text.lines().any(|l| l == line);
        files.iter().filter(|f| !has(main, format!("mod {f};")) && !has(cargo, format!("name = \"{f}\""))).cloned().collect()
    }

    #[test]
    fn every_file_of_tests_is_run() {
        let read = |f: &str| std::fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join(f)).unwrap();
        let dir = std::fs::read_dir(Path::new(env!("CARGO_MANIFEST_DIR")).join("tests")).unwrap().map(|e| e.unwrap().path());
        let files: Vec<String> = dir.map(|p| p.file_stem().unwrap().to_str().unwrap().to_owned()).collect();
        let (main, cargo) = (read("tests/main.rs"), read("Cargo.toml"));
        assert_eq!(left_out(&files, &main, &cargo), Vec::<String>::new(), "name it in tests/main.rs");
        // broken input: a file nobody names, and a module taken out
        assert_eq!(left_out(&["not_named".into()], &main, &cargo), ["not_named"]);
        assert_eq!(left_out(&files, &main.replace("mod stops;\n", ""), &cargo), ["stops"]);
    }

    #[test]
    fn a_planted_test_is_found() {
        assert_eq!(test_lines("fn a() {}\n    #[test]\nfn b() {}\n#[cfg(test)]\nmod t {}\n// #[test] in a comment\n"), vec![2, 4]);
    }
}
