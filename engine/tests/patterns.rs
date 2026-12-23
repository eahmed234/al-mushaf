//! What the patterns and the finders say of words no āyah has: a word of the muṣḥaf with a mark moved, or two that never
//! meet. Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::decode::decode;
use mushaf_engine::patterns::{Lexicon, lin_hamz};
use mushaf_engine::rules::{Ctx, Passage, RULES};
use mushaf_engine::seg::{Seg, Tags, tag};
use mushaf_engine::slot::Slot;
use mushaf_engine::text::{DAGGER, FATHA, IMALA, ZERO, letters};
use mushaf_engine::write::write;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static M: LazyLock<Mushaf> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap()
});

fn lexicon() -> &'static Lexicon {
    &M.e.d.lexicon
}
fn slot(s: &str) -> Slot {
    Slot::parse(s).unwrap()
}
fn hafs(s: &str) -> &'static str {
    M.e.d.text(slot(s)).unwrap()
}

/// The līn letter after a fatḥah and an alif never read (12:87, wafi 82).
#[test]
fn a_lin_letter_after_an_alif_never_read() {
    let w = letters(hafs("12:87:8"));
    assert_eq!(lin_hamz(&w), Some(2));
    let with = |k: usize, mark: char| {
        let mut w = w.clone();
        w[k] = letters(&w[k].chars().iter().filter(|c| **c != mark).collect::<String>())[0];
        lin_hamz(&w)
    };
    assert_eq!(with(0, FATHA), None); // no fatḥah before the alif
    assert_eq!(with(1, ZERO), None); // the alif read
}

/// Ḥamzah's three words (wafi 51); 76:21:1 is one of them only without its dagger alif (wafi 376).
#[test]
fn the_three_words_of_the_ha() {
    assert!(lexicon().ha_yaa(hafs("1:7:4")));
    let w = hafs("76:21:1");
    assert!(!lexicon().ha_yaa(w));
    assert!(lexicon().ha_yaa(&w.replace(DAGGER, "")));
}

/// The ʿāriḍ kasr of the listed word stands over a lāzim ḍamm (idah 206 fn 3, budur 44); the kasr of 58:11:16 is its own.
#[test]
fn a_kasr_of_its_own_is_no_damm() {
    let w = hafs("2:173:14");
    assert!(lexicon().wasl_damm(w) && lexicon().wasl_damm(&w.replacen("طُ", "طِ", 1)));
    assert!(!lexicon().wasl_damm("ٱنشِزُواْ"));
}

/// The five words never tilted, with the lām of emphasis before them (wafi 142-143); not a word that ends in a yāʾ (12:46).
#[test]
fn the_five_words_behind_a_lam() {
    let never = |s| lexicon().never_mumal(hafs(s), slot(s));
    for s in ["22:67:15", "34:24:12", "68:4:2", "3:158:5", "37:68:4"] {
        assert!(never(s), "{s}");
    }
    assert!(!never("12:46:17"));
}

/// Hāʾ al-taʾnīth after an alif has no imālah (wafi 160), and an open tāʾ has it only where the word is on the list of those
/// al-Kisāʾī stops on with hāʾ (wafi 158, 180).
#[test]
fn ha_al_tanith_after_an_alif_and_the_open_ta() {
    let class = |w: &[_], open| lexicon().ha_tanith(w, open);
    let w = letters(hafs("104:1:4"));
    let k = w.len() - 2;
    assert_eq!(class(&w, false), Some((tag::HA_TANITH, k)));
    let mut dagger = w.clone();
    dagger[k].push(DAGGER);
    assert_eq!(class(&dagger, false), None);
    // 7:66:10 has an alif, then a hāʾ, before the ة: without the hāʾ the alif is before it
    let mut w = letters(hafs("7:66:10"));
    assert_eq!(class(&w, false).unwrap().0, tag::HA_TANITH_ALL);
    w.remove(w.len() - 2);
    assert_eq!(class(&w, false), None);

    // the verb of 3:35:2 is off the list, the noun of 2:218:12 on it
    let (verb, noun) = (letters(hafs("3:35:2")), letters(hafs("2:218:12")));
    assert!(class(&verb, false).is_none() && class(&verb, true).is_some());
    assert!(class(&noun, false).is_none() && class(&noun, true).is_some());
    for s in ["2:207:7", "23:36:1", "53:19:2", "38:3:8", "27:60:13"] {
        assert_eq!(class(&letters(hafs(s)), true), None, "{s}: after an alif");
    }
}

/// The key the idghām ṣaghīr asks where the first word meets the second, both of them `listed` in a named pair or not.
fn met(a: &str, b: &str, listed: bool) -> Option<&'static str> {
    let word = |t: &str| {
        let mut w = decode(t).unwrap();
        w[0].tags |= if listed { tag::SAGHIR_PAIR } else { Tags::NONE };
        w
    };
    let mut p = Passage {
        words: vec![word(a), word(b)],
        stops: vec![],
        ras_ay: Tags::NONE,
        ha_tanith: false,
        rasm: vec![],
        form: String::new(),
        join: vec![],
    };
    let rule = RULES.iter().flat_map(|x| x.iter()).find(|r| r.name == "idgham_saghir").unwrap();
    (rule.find)(&Ctx { e: M.e, p: &mut p, i: 0 }).first().map(|s| s.key.name())
}

#[test]
fn the_pairs_of_the_idgham_saghir() {
    for (a, b, key) in [
        ("وَإِذۡ", "تَقُولُ", "idgham_idh_ta"),
        ("فَقَدۡ", "ضَلَّ", "idgham_qad_dad_za"),
        ("وَلَقَدۡ", "زَيَّنَّا", "idgham_qad_dhal_zay"),
        ("كَانَتۡ", "ظَالِمَةٗ", "idgham_taa_za"),
        ("فَهَلۡ", "تَرَىٰ", "idgham_hal_bal_ta"),
        ("وَٱصۡبِرۡ", "لِحُكۡمِ", "idgham_ra_lam"),
    ] {
        assert_eq!(met(a, b, false), Some(key), "{a} {b}");
    }
    for (a, b) in [
        ("فَيَمُتۡ", "سَيِّئَةٗ"), // a tāʾ after a ḍammah is not the feminine tāʾ
        ("قُدَّ", "مِن"),       // no sukūn
        ("قَد", "تَّبَيَّنَ"),      // the agreed idghām: already in the text
        ("إِذۡ", "حَضَرَ"),
        ("عَنۡ", "سَبِيلِ"), // a nūn is the ḍabṭ rule's
    ] {
        assert_eq!(met(a, b, false), None, "{a} {b}");
    }
}

/// A near pair the chapter names merges at its places alone (wafi 135-137; 69:28, wafi 135).
#[test]
fn a_named_pair_needs_its_place() {
    for (a, b) in [("يَفۡعَلۡ", "ذَٰلِكَ"), ("مَالِيَهۡۜ", "هَلَكَ")] {
        assert_eq!((met(a, b, false), met(a, b, true)), (None, Some("idgham_saghir")), "{a} {b}");
    }
}

/// The imālah sign written after a dagger alif, the fatḥah gone, is the letter's (KFGQPC writes it before the dagger); where
/// the letter keeps its fatḥah the sign is the small alif's.
#[test]
fn an_imala_sign_after_a_dagger_alif() {
    let w = M.e.d.spine.iter().map(|w| w.text.as_str()).find(|w| w.contains("\u{64e}\u{670}")).unwrap();
    let tilted = |s: &[Seg]| s.iter().find(|s| s.imala).unwrap().small.is_some();
    let old = w.replacen("\u{64e}\u{670}", &format!("{DAGGER}{IMALA}"), 1);
    let mut segs = decode(&old).unwrap();
    assert_eq!(write(&segs, &segs.end).unwrap(), old);
    assert!(!tilted(&segs));
    // only the order of the marks differs from the text the letter's own sign gives
    segs.iter_mut().for_each(|s| s.order = None);
    let new = write(&segs, &segs.end).unwrap();
    assert_eq!(new, w.replacen("\u{64e}\u{670}", &format!("{IMALA}{DAGGER}"), 1));

    let kept = decode(&w.replacen("\u{64e}\u{670}", &format!("{FATHA}{DAGGER}{IMALA}"), 1)).unwrap();
    assert!(tilted(&kept));
}
