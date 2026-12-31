//! A written word as segments: read from text and written back, the word before the uṣūl, and the farsh texts loaded as
//! words (docs/usul-model.md §5.1, §5.2, §5.6). Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
//!
//! An Arabic word here comes from the spine, from `data/farsh_text` or from a reading; a broken one is made of it by
//! moving or adding a mark.
use mushaf_engine::api::Mushaf;
use mushaf_engine::base;
use mushaf_engine::data::{Data, Farsh, Group};
use mushaf_engine::decode::decode;
use mushaf_engine::engine::Engine;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::records::map_cluster;
use mushaf_engine::rules::{Ctx, Passage, RULES, Rule};
use mushaf_engine::seg::*;
use mushaf_engine::slot::Slot;
use mushaf_engine::sound::madd_letter;
use mushaf_engine::span::{Chosen, Ref};
use mushaf_engine::text::{self as T, is_pause};
use mushaf_engine::variants::{self, Kind, Variant};
use mushaf_engine::vocab::Val;
use mushaf_engine::write::{self, SAJDAH, SAJDAH_LINE, SMALL_SIN, pause_glyph, write};
use rayon::prelude::*;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

fn spine_file() -> PathBuf {
    std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from).join("spine/hafs.jsonl")
}
static M: LazyLock<Mushaf> = LazyLock::new(|| Mushaf::load(Path::new(".."), &spine_file()).unwrap());

fn slot(s: &str) -> Slot {
    Slot::parse(s).unwrap()
}
fn rawi(r: &str) -> Rawi {
    Rawi::parse(r).unwrap()
}
fn hafs(s: &str) -> &'static str {
    M.e.d.text(slot(s)).unwrap()
}
/// The first word of the spine that has the text.
fn with(part: &str) -> (Slot, &'static str) {
    M.e.d.spine.iter().find(|w| w.text.contains(part)).map(|w| (w.slot, w.text.as_str())).unwrap()
}
fn again(text: &str) -> String {
    let w = decode(text).unwrap();
    write(&w, &w.end).unwrap()
}
/// A rāwī's word, joined to what follows.
fn read(r: &str, s: &str) -> String {
    let at = slot(s);
    let ws = M.read(rawi(r), Ref::ayah(at.surah(), at.ayah()), Some(false), &Chosen::new(), false).unwrap();
    ws.into_iter().find(|w| w.slot == at).unwrap().text.unwrap()
}

// --- text and segments -----------------------------------------------------------------------------------------------

#[test]
fn every_word_comes_back() {
    let mut lozenge = vec![];
    for w in &M.e.d.spine {
        assert_eq!(again(&w.text), w.text, "{}", w.slot);
        for s in &decode(&w.text).unwrap().segs {
            assert_eq!(s.order, None, "{}: the writer's order of the marks is the spine's own", w.slot);
            if s.alt != 0 {
                lozenge.push((w.slot, s.alt));
            }
        }
    }
    // the one other form of a sign in the spine: the imālah of 11:41 drawn as the lozenge
    assert_eq!(lozenge, [(slot("11:41:6"), alt::IMALA_LOZENGE)]);

    let undecodable: Vec<_> =
        M.e.problems.iter().filter(|p| p.kind == Kind::Undecodable).map(|p| (p.slot, &p.text)).collect();
    for (s, f) in &M.e.d.farsh {
        let stops = f.stops.iter().flatten().filter_map(|x| x.text.as_ref());
        for t in
            f.groups.iter().map(|g| &g.text).chain(stops).filter(|t| !t.is_empty() && !undecodable.contains(&(*s, t)))
        {
            assert_eq!(again(t), *t, "{s}");
        }
    }
}

/// Every word of every rāwī's default reading, each sūrah read whole.
#[test]
fn every_word_that_is_read_comes_back() {
    let m = &*M; // (loaded before the threads ask for it)
    let all: Vec<_> = Rawi::all().flat_map(|r| (1..=114).map(move |s| (r, s))).collect();
    let n: usize = all.into_par_iter()
        .map(|(r, s)| {
            let words = m.read(r, Ref::sura(s), None, &Chosen::new(), false).unwrap();
            words.into_iter().filter_map(|w| Some((w.slot, w.text?))).map(|(s, t)| assert_eq!(again(&t), t, "{} {s}", r.name())).count()
        })
        .sum();
    assert!(n > 1_500_000, "{n}");
}

#[test]
fn a_text_that_is_no_word_is_refused() {
    let (w, hamd) = (hafs("1:1:1"), hafs("1:2:1"));
    let sala = pause_glyph(Pause::Sala);
    let bad = [
        ("another open tanwīn (U+08F0), which no text uses", "ب\u{8f0}".into()),
        ("a Latin letter", format!("ب{}x", T::FATHA)),
        ("a mark with no letter", format!("{}ب", T::FATHA)),
        ("a second vowel on one letter", hamd.replacen(T::FATHA, "\u{64e}\u{650}", 1)),
        ("a hamzah's head on a letter that is no seat", w.replacen('ب', "ب\u{654}", 1)),
        ("two pause signs", format!("ب{sala}ب{}", pause_glyph(Pause::Qala))),
    ];
    for (what, text) in bad {
        assert!(decode(&text).is_err(), "{what}: {text}");
    }
}

/// The eased hamzah of a tilted alif, 53:18:2 as Khalaf stops on it: the low dot is the imālah and the high one the
/// tas-hīl; the low dot alone is the tas-hīl of a kasr hamzah. The broken inputs: the two the other way round, and either twice.
#[test]
fn a_tilted_eased_hamzah_is_read_back() {
    let x = Slot::parse("53:18:2").unwrap();
    let words = M.read(Rawi::parse("khalaf_an_hamzah").unwrap(), Ref::words(x, x), Some(true), &Chosen::new(), true).unwrap();
    let text = words[0].text.as_deref().unwrap();
    let (low, high) = (T::IMALA, T::TASHIL);
    let both: String = [low, high].iter().collect();
    assert_eq!(text.matches(&both).count(), 1, "{text}");
    let w = decode(text).unwrap();
    let s = w.segs.iter().find(|s| s.hamzah.is_some()).unwrap();
    assert!(s.imala && s.tashil && s.hamzah == Some(Hamzah::Above) && s.alt & alt::DOT_BELOW == 0, "{s:?}");
    assert_eq!(write(&w.segs, &w.end).unwrap(), text);
    let one = decode(&text.replace(&both, &low.to_string())).unwrap();
    let s = one.segs.iter().find(|s| s.hamzah.is_some()).unwrap();
    assert!(!s.imala && s.tashil && s.hamzah == Some(Hamzah::Below), "{s:?}");
    for wrong in [[high, low].to_vec(), [low, high, high].to_vec(), [low, low, high].to_vec()] {
        let wrong: String = wrong.iter().collect();
        assert!(decode(&text.replace(&both, &wrong)).is_err(), "{}", wrong.escape_unicode());
    }
}

/// Whatever the decoder takes it writes back: a letter and a mark of any code point of the Arabic blocks.
#[test]
fn a_code_point_that_is_read_can_be_written() {
    let mut taken = 0;
    for c in (0x600..0x700).chain(0x8a0..0x900).filter_map(char::from_u32) {
        for t in ["", "ب", "ا", "و", "ص", "\u{671}", "ب\u{64e}", "ـ"].map(|b| format!("{b}{c}")) {
            if let Ok(w) = decode(&t) {
                assert_eq!(write(&w, &w.end).as_ref(), Ok(&t), "U+{:04X}", c as u32);
                taken += 1;
            }
        }
    }
    assert!(taken > 0);
}

/// A word whose small sīn is typed before the ṣād's kasrah, not after it as it is written, comes back so.
#[test]
fn an_order_of_marks_the_writer_does_not_use_is_kept() {
    let w = read("qunbul", "1:6:2");
    let typed = w.replace(&format!("{}{SMALL_SIN}", T::KASRA), &format!("{SMALL_SIN}{}", T::KASRA));
    assert_ne!(typed, w);
    let mut d = decode(&typed).unwrap();
    assert!(d.iter().any(|s| s.order.is_some()));
    assert_eq!(again(&typed), typed);
    d.iter_mut().for_each(|s| s.order = None);
    assert_eq!(write(&d, &d.end).unwrap(), w);
}

/// An order that is not of the cluster's marks is an error; one of another number of marks (a rule has added or taken
/// one: Ibn Wardān's madd lāzim at 39:56:4, idah 353) gives way to the writer's.
#[test]
fn an_order_that_does_not_fit() {
    let w = decode(hafs("39:56:4")).unwrap();
    let s = *w.iter().find(|s| s.vowel.is_some() || s.sukun || s.shadda).unwrap();
    let plain = write::cluster(&[s], true).unwrap();
    let n = plain.marks().len();
    let ordered = |o: Vec<usize>| write::cluster(&[Seg { order: Some(Order::new(&o)), ..s }], false);
    assert_eq!(ordered((0..=n).collect()), Ok(plain));
    assert!(ordered(if n > 1 { vec![0; n] } else { vec![1] }).is_err());
}

/// بِمَآ 2:4:3 field by field, then al-Bazzī's qaṣr of the munfaṣil: the madd sign off.
#[test]
fn a_word_built_by_hand() {
    let letter = |c, vowel| Seg { vowel, ..Seg::letter(c) };
    let mut w = vec![letter('ب', Some(Vowel::I)), letter('م', Some(Vowel::A)), Seg { madd: true, ..letter('ا', None) }];
    assert_eq!(decode(hafs("2:4:3")).unwrap().segs, w);
    assert_eq!(write::bare(&w).unwrap(), hafs("2:4:3"));
    w[2].madd = false;
    assert_eq!(write::bare(&w).unwrap(), read("bazzi", "2:4:3"));
}

/// A segment holds what is read and not its text: one field of Ḥafṣ's word changed is written as the rāwī's word.
#[test]
fn one_change_of_a_segment_is_the_other_reading() {
    type Is = fn(&Seg) -> bool;
    type Change = fn(&mut Seg);
    let cases: [(&str, &str, usize, Is, Change); 7] = [
        // the imālah's sign takes the fatḥah's place
        ("abul_harith", "2:16:5", 4, |s| s.vowel == Some(Vowel::A) && !s.imala, |s| s.imala = true),
        // tas-hīl drops the hamzah's head and its vowel
        ("qalun", "2:133:4", 0, |s| s.hamzah == Some(Hamzah::Below) && s.vowel == Some(Vowel::I), |s| s.tashil = true),
        // the small sīn on a ṣād with a madd sign is the sakt, not the sīn
        ("ibn_jammaz", "38:1:1", 0, |s| s.madd && !s.sakt, |s| s.sakt = true),
        ("abul_harith", "2:245:14", 3, |s| s.sin, |s| s.sin = false),
        (
            "hisham",
            "29:25:8",
            3,
            |s| s.vowel == Some(Vowel::A) && s.tanwin.is_none(),
            |s| s.tanwin = Some(Tanwin::Iqlab),
        ),
        ("hisham", "18:38:1", 4, |s| s.silent == Some(Silent::Wasl), |s| s.silent = None),
        // the hamzah off its wāw: a long vowel, written without the sukūn of Ḥafṣ's
        (
            "abul_harith",
            "90:20:3",
            1,
            |s| s.hamzah == Some(Hamzah::Above) && s.sukun,
            |s| (s.hamzah, s.sukun) = (None, false),
        ),
    ];
    for (r, s, i, is, change) in cases {
        let mut w = decode(hafs(s)).unwrap();
        assert!(is(&w[i]), "{s}: {:?}", w[i]);
        change(&mut w[i]);
        let t = write(&w, &w.end).unwrap();
        assert_ne!(t, hafs(s));
        assert_eq!(t, read(r, s), "{r} {s}");
    }
    assert!(decode(&read("ibn_jammaz", "38:1:1")).unwrap()[0].sakt);
    let mut w = decode(hafs("39:7:13")).unwrap();
    w.push(Seg::small(Small::Waw)); // the ṣilah's letter
    assert_eq!(write(&w, &w.end).unwrap(), read("abul_harith", "39:7:13"));
}

#[test]
fn a_segment_no_letter_has_is_refused() {
    let b = Seg::letter('ب');
    for bad in [
        Seg { rasm: Some('ب'), ..Seg::small(Small::Alif) },
        Seg { vowel: Some(Vowel::A), ..Seg::default() },
        Seg { tanwin: Some(Tanwin::Open), ..b },
        Seg { hamzah: Some(Hamzah::Above), ..b },
        Seg { wasl: true, ..b },
    ] {
        assert!(bad.problem().is_some() && write::bare(&[bad]).is_err(), "{bad:?}");
    }
    assert_eq!(b.problem(), None);
}

/// The letter of a farsh text's feature, found again in the word after the uṣūl, which may add a letter before it.
#[test]
fn a_letter_is_found_in_the_word_as_read() {
    let cases: [(&[&str], &[&str], usize, usize); 3] = [
        (&["قِ", "ي", "لَ"], &["قِ", "ي", "لَ"], 0, 0),
        (&["يَ", "أۡ", "مُ", "رُ", "كُ", "مۡ"], &["يَ", "ا", "مُ", "رُ", "كُ", "مُ", "ۥ"], 3, 3),
        (&["أَ", "رِ", "نِ"], &["ءَ", "ا", "رِ", "نِ"], 1, 2),
    ];
    for (before, after, i, want) in cases {
        let cls = |w: &[&str]| T::clusters(&w.concat());
        assert_eq!((cls(before).len(), cls(after).len()), (before.len(), after.len()));
        assert_eq!(map_cluster(&cls(before), &cls(after), i), want, "{after:?}");
    }
}

// --- the signs at a word's end ---------------------------------------------------------------------------------------

/// The pause sign and the sajdah's are the word's and no letter's: written after the last segment, whatever letters a
/// rule adds.
#[test]
fn the_signs_of_a_boundary_end_the_word() {
    let mut w = decode(hafs("2:2:4")).unwrap();
    let pause = pause_glyph(w.end.pause.unwrap());
    w.push(Seg::small(Small::Ya));
    assert!(write(&w, &w.end).unwrap().ends_with(&format!("{}{pause}", T::SMALL_YA)));
    assert!(M.e.d.spine.iter().filter(|w| w.text.ends_with(SAJDAH)).all(|w| decode(&w.text).unwrap().end.sajdah));

    // a farsh text may write one before the tanwīn: it comes back where it was
    let early = format!("ب{}ب{}\u{656}", T::FATHA, pause_glyph(Pause::Sala));
    assert_eq!(decode(&early).unwrap().end.pause_back, Some(1));
    assert_eq!(again(&early), early);
    assert!(decode(&format!("{early}{}", pause_glyph(Pause::Qala))).is_err());
    let two = [Seg::letter('ب'), Seg::letter('ب')];
    for (pause, pause_back) in [(None, Some(1)), (Some(Pause::Sala), Some(0)), (Some(Pause::Sala), Some(2))] {
        assert!(
            write(&two, &Boundary { pause, pause_back, ..Boundary::default() }).is_err(),
            "{pause:?} {pause_back:?}"
        );
    }
}

/// The word before the uṣūl has no boundary sign; the muṣḥaf's own sign put back on Ḥafṣ's word gives the spine, and
/// without it only the signs are gone.
#[test]
fn the_signs_of_the_mushaf_are_apart_from_its_words() {
    let sign = |c: char| is_pause(c) || c == SAJDAH_LINE;
    let ends: Vec<_> = M.e.d.spine.iter().map(|w| M.e.d.sign(w.slot)).collect();
    assert!(ends.iter().any(|e| e.pause.is_some()) && ends.iter().any(|e| e.sajdah) && ends.iter().any(|e| e.line));
    for (i, (w, end)) in M.e.d.spine.iter().zip(&ends).enumerate() {
        assert!(M.e.base[i].end.is_none(), "{}", w.slot);
        let segs = &M.e.d.decoded[i].segs;
        assert_eq!(write(segs, end).unwrap(), w.text, "{}", w.slot);
        assert_eq!(write::bare(segs).unwrap(), w.text.replace(sign, ""), "{}", w.slot);
    }
}

// --- the word before the uṣūl ----------------------------------------------------------------------------------------

/// No mark that a rule writes is left: no madd sign but on a hamzah (أٓ), no ṣilah after a final hāʾ, and a yāʾ
/// al-iḍāfah with no vowel.
fn bare(w: &[Seg]) -> bool {
    let silah = matches!(w, [.., h, s] if h.rasm == Some('ه') && matches!(s.small, Some(Small::Waw | Small::Ya)));
    let idafa = |s: &Seg| !s.has(tag::YA_IDAFA) || (s.vowel.is_none() && !s.sukun && !s.madd);
    !silah && w.iter().all(|s| (!s.madd || s.hamzah.is_some()) && idafa(s))
}

#[test]
fn the_base_words_are_bare_and_tagged() {
    assert!(!bare(&decode(hafs("2:4:3")).unwrap()));
    let mut tags = Tags::NONE;
    for (w, x) in M.e.d.spine.iter().zip(&M.e.base) {
        assert!(bare(x), "{}: {x:?}", w.slot);
        tags |= x.tags();
    }
    for s in M.e.d.places(tag::YA_IDAFA) {
        let w = &M.e.base[M.e.d.at(s).unwrap()];
        let doubled = w.iter().any(|x| x.shadda && x.rasm == Some('ي'));
        assert!(doubled || w.tags().has(tag::YA_IDAFA), "{s}");
    }
    // what no word has before the uṣūl: a farsh text's alif, a place's own, what a rule leaves for the rules after it,
    // and the stop rules' own
    assert_eq!(
        Tags(u128::MAX).without(tags).names().join(" "),
        "before_isqat eased_madd from_hamzah ibdal_kal idkhal imala:imala_listed:void imala_at_stop imala_listed isqat_madd kabir:a \
         kabir:i kabir:u merged naql_after naql_madd naql_vowel seat second_changed short silah waqf:all waqf:final waqf:none \
         waqf_order:qiyas_first waqf_order:rasm_first waqf_order:tahqiq_first waqf_order:takhfif_first ya_zaida_letter"
    );
    assert!(M.e.variants.values().flatten().any(|v| v.word.iter().any(|s| s.has(tag::IDKHAL))));
}

/// Ḥafṣ's values on the base words give the spine; without the tag of the pronoun's hāʾ no ṣilah is written.
#[test]
fn hafs_reads_the_spine() {
    let bad = |m: &Mushaf| {
        let mut bad = vec![];
        for at in ["1", "2:1-30", "36:1-20", "114"] {
            for w in m.read(Rawi::HAFS, Ref::parse(at).unwrap(), None, &Chosen::new(), false).unwrap() {
                if w.text.as_deref() != m.e.d.text(w.slot) {
                    bad.push(w.slot);
                }
            }
        }
        bad
    };
    assert_eq!(bad(&M), []);
    let mut e = Engine::load(Path::new(".."), &spine_file()).unwrap();
    e.base.iter_mut().flat_map(|w| w.iter_mut()).for_each(|s| s.tags = s.tags.without(tag::PRONOUN_HA));
    assert!(!bad(&Mushaf::new(Box::leak(Box::new(e)))).is_empty());
}

fn rule(name: &str) -> &'static Rule {
    RULES.iter().flat_map(|x| x.iter()).find(|r| r.name == name).unwrap()
}
fn passage(w: Vec<Seg>) -> Passage {
    Passage {
        words: vec![Word::new(w)],
        stops: vec![],
        ras_ay: Tags::NONE,
        ha_tanith: false,
        rasm: vec![],
        form: String::new(),
        join: vec![],
    }
}

/// A value the rule does not model is said to be none, and the word is left as it was.
#[test]
fn a_value_a_rule_does_not_model() {
    let w = vec![Seg { vowel: Some(Vowel::I), ..Seg::letter('ب') }, Seg { tags: tag::YA_IDAFA, ..Seg::letter('ي') }];
    assert!(madd_letter(&w, 1));
    let mut p = passage(w.clone());
    let (r, mut ctx) = (rule("ya_idafa"), Ctx { e: M.e, p: &mut p, i: 0 });
    let site = (r.find)(&ctx)[0];
    assert_eq!((r.act)(&mut ctx, site, Val::Ishba), None);
    assert_eq!(p.words[0].segs, w);
}

// --- the farsh texts -------------------------------------------------------------------------------------------------

/// Every text is a bare word or a problem named; Ḥafṣ's group is his base word.
#[test]
fn every_farsh_text_is_a_word_or_a_problem() {
    let mut n = 0;
    for v in M.e.variants.values().flatten() {
        n += 1;
        assert!(v.word.iter().all(|s| s.order.is_none() && s.problem().is_none()), "{}", v.slot);
        if !v.lexical {
            // (a madd sign on a līn letter stays: no rule would write it back)
            let drawn =
                (0..v.word.len()).any(|j| v.word[j].madd && v.word[j].hamzah.is_none() && madd_letter(&v.word, j));
            let mut w = v.word.clone();
            w.iter_mut().for_each(|s| s.madd &= s.hamzah.is_some());
            assert!(!drawn && bare(&w), "{}: {}", v.slot, v.text);
        }
        if v.base && v.text == M.e.d.hafs_text(v.slot) {
            assert_eq!(v.word, M.e.base[M.e.d.at(v.slot).unwrap()].segs, "{}", v.slot);
        }
    }
    assert!(n > 5000, "{n}");
    for p in &M.e.problems {
        assert!(!p.readers.is_empty() && !p.detail.is_empty(), "{}", p.slot);
        assert!(M.e.variants[&p.slot].iter().all(|v| v.text != p.text), "{}", p.slot);
    }
    // 43:58:2 is typed with the dot on the alif, the hamzah's seat (wafi 358; 2026-12-26), and its tas-hīl is read; the marks
    // in the other order are the ones the loader will not guess at
    let s = slot("43:58:2");
    assert!(!M.e.problems.iter().any(|p| p.slot == s));
    let eased = M.e.variants[&s].iter().find(|v| !v.base).unwrap();
    assert!(eased.word.iter().any(|x| x.tashil && x.hamzah.is_some() && x.rasm == Some('ا')), "{}", eased.text);
    let (dot, alif) = ("\u{6ec}", "\u{670}");
    let other = eased.text.replace(&format!("{dot}{alif}"), &format!("{alif}{dot}"));
    assert_ne!(other, eased.text);
    assert!(placed(s, &[&other]).1.iter().any(|p| p.kind == Kind::TashilAfterAlif));
}

/// A place with these texts alone, loaded.
fn placed(s: Slot, texts: &[&str]) -> (Vec<Variant>, Vec<variants::Problem>) {
    static D: LazyLock<std::sync::Mutex<Data>> =
        LazyLock::new(|| Data::load(Path::new(".."), &spine_file()).unwrap().into());
    let group =
        |t: &&str| serde_json::from_value::<Group>(serde_json::json!({"text": t, "readers": ["hafs"]})).unwrap();
    let mut d = D.lock().unwrap();
    let f = Farsh {
        hafs: String::new(),
        note: None,
        groups: texts.iter().map(group).collect(),
        stops: None,
    };
    d.farsh.insert(s, f);
    variants::of_slot(&d, s)
}

#[test]
fn a_broken_farsh_text_is_a_problem_of_its_kind() {
    let (a, (small, w)) = ("\u{64e}", with("\u{64e}\u{670}"));
    let (dotted, d) = with("ا\u{6ec}");
    let bad = [
        (Kind::Undecodable, small, format!("{w}x")),
        (Kind::Undecodable, small, format!("{a}{w}")),
        (Kind::Undecodable, small, w.replacen(a, "\u{64e}\u{64e}", 1)),
        // a fatḥah typed after the small alif
        (Kind::SmallVowel, small, w.replacen("\u{64e}\u{670}", "\u{670}\u{64e}", 1)),
        // the dot on a small alif after a bare alif: which of them is the hamzah's is not for the loader to say
        (Kind::TashilAfterAlif, dotted, d.replacen("ا\u{6ec}", "ا\u{670}\u{6ec}", 1)),
    ];
    for (kind, s, text) in bad {
        let (vs, ps) = placed(s, &[&text]);
        assert!(vs.is_empty() && ps.len() == 1 && ps[0].kind == kind, "{text}: {ps:?}");
    }
    assert!(serde_json::from_value::<Group>(serde_json::json!({"text": w, "readers": ["hafs", "nobody"]})).is_err());

    // the marks of a letter in another order are the same word
    let (s, w) = with("\u{651}\u{64e}");
    let (vs, _) = placed(s, &[&w.replacen("\u{651}\u{64e}", "\u{64e}\u{651}", 1)]);
    assert!(vs[0].normalised);
    assert_eq!(vs[0].word, M.e.base[M.e.d.at(s).unwrap()].segs);
}

/// Where two texts of a place differ only in a mark that a rule writes (6:90:6 with and without the ṣilah, 9:36:6 with
/// and without the madd), taking it off would make them one: they keep it, and no rule is given the letter.
#[test]
fn two_texts_a_rule_would_make_one_stay_apart() {
    let off = tag::PRONOUN_HA | tag::SILAH_LISTED | tag::MIM_JAM | tag::YA_IDAFA | tag::YA_ABSENT | tag::MADD_HARFI;
    for s in ["6:90:6", "9:36:6"].map(slot) {
        let vs: Vec<_> = M.e.variants[&s].iter().filter(|v| v.lexical).collect();
        assert_eq!(vs.len(), 2, "{s}");
        assert_ne!(vs[0].word, vs[1].word);
        assert!(vs.iter().all(|v| v.word.iter().all(|x| !x.has(off))), "{s}");
        let made = |v: &Variant| base::make(&M.e.d, s, &v.text).unwrap();
        assert_eq!(made(vs[0]), made(vs[1]), "{s}");
    }
}

fn variant(s: &str, r: &str) -> &'static Variant {
    M.e.variants[&slot(s)].iter().find(|v| v.readers.has(rawi(r))).unwrap()
}

/// A text that writes the ṣilah of the mīm (16:66:6, Abū Jaʿfar's) loads without it, its mīm left to the rule; a madd
/// sign on a līn letter (28:27:8, Ibn Kathīr's) stays, since no rule would write it back.
#[test]
fn the_silah_of_the_mim_and_the_madd_of_a_lin() {
    let last = variant("16:66:6", "ibn_wardan").word.last().unwrap();
    assert!(last.has(tag::MIM_JAM) && last.small != Some(Small::Waw));
    assert!(variant("28:27:8", "bazzi").word.iter().any(|s| s.madd));
}

/// Each text that is a problem is read as it is typed, by every rāwī who has one there and under each of his choices of
/// it. The data has none, so one is planted: the yāʾ of 19:19:6 with its fatḥah typed after the small yāʾ.
#[test]
fn a_text_that_is_a_problem_is_read() {
    let mut e = Engine::load(Path::new(".."), &spine_file()).unwrap();
    let s = slot("19:19:6");
    let ya = e.d.farsh.get_mut(&s).unwrap().groups.iter_mut().find(|g| g.text.contains('\u{6e7}')).unwrap();
    let typed = ya.text.replace("\u{64e}\u{6e7}", "\u{6e7}\u{64e}");
    assert_ne!(typed, ya.text);
    ya.text = typed;
    let (vs, problems) = variants::of_slot(&e.d, s);
    assert!(problems.iter().any(|p| p.kind == Kind::SmallVowel));
    e.variants.insert(s, vs);
    e.problems.extend(problems);
    let m = Mushaf::new(Box::leak(Box::new(e)));
    let mut n = 0;
    for s in m.e.problems.iter().map(|p| p.slot) {
        for r in Rawi::all() {
            for k in m.farsh_texts(r, s).into_keys() {
                let choice = Chosen::from_iter([(format!("farsh:{s}"), k)]);
                m.read(r, Ref::ayah(s.surah(), s.ayah()), None, &choice, true)
                    .unwrap_or_else(|e| panic!("{r:?} {s}: {e}"));
                n += 1;
            }
        }
    }
    assert!(n > 0);
}

/// The alif a farsh text writes between two hamzahs (Qālūn's khulf at 43:19:8, wafi 357) is the idkhāl's (wafi 84,
/// 89-90): no muttaṣil is read on it. Without its tag one is.
#[test]
fn the_alif_between_two_hamzahs_is_no_muttasil() {
    let first = M.farsh_texts(rawi("qalun"), slot("43:19:8")).into_keys().next().unwrap();
    let w = &M.e.variants[&slot("43:19:8")].iter().find(|v| v.key == first).unwrap().word;
    assert!(w[1].has(tag::IDKHAL));
    let sites = |w: Vec<Seg>| -> Vec<usize> {
        (rule("muttasil").find)(&Ctx { e: M.e, p: &mut passage(w), i: 0 }).iter().map(|s| s.seg).collect()
    };
    assert!(sites(w.clone()).is_empty());
    let without = w.iter().map(|s| Seg { tags: s.tags.without(tag::IDKHAL), ..*s }).collect();
    assert_eq!(sites(without), [1]);
    let choice = Chosen::from_iter([("farsh:43:19:8".to_owned(), first)]);
    let ws = M.read(rawi("qalun"), Ref::ayah(43, 19), None, &choice, true).unwrap();
    let read = ws.iter().find(|w| w.slot == slot("43:19:8")).unwrap();
    assert!(read.rules.iter().all(|r| r.cat != "muttasil"));
}
