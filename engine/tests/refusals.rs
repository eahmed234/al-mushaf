//! A value that a word cannot take is refused by its rule, and what is no key by the reading, not read as if it were not
//! there. Needs the built sources:
//! `../sources`, or `MUSHAF_SOURCES`.
use crate::{M, X};
use mushaf_engine::rawi::Rawi;
use mushaf_engine::rules::{Ctx, Passage, RULES};
use mushaf_engine::seg::{Tags, Word};
use mushaf_engine::slot::Slot;
use mushaf_engine::span::{Chosen, Ref};
use mushaf_engine::vocab::Val;

/// Whether the rule gives the word the value, at the first letter it asks of. `from`: the word's first segments left out.
fn takes(rule: &str, slot: &str, v: Val, from: usize) -> bool {
    let w = &M.e.base[M.e.d.at(Slot::parse(slot).unwrap()).unwrap()];
    let words = vec![Word::new(w[from..].to_vec())];
    let mut p = Passage {
        words,
        stops: vec![],
        ras_ay: Tags::NONE,
        ha_tanith: false,
        rasm: vec![],
        form: String::new(),
        join: vec![],
    };
    let rule = RULES.iter().flat_map(|x| x.iter()).find(|r| r.name == rule).unwrap();
    let ctx = &mut Ctx { e: M.e, p: &mut p, i: 0 };
    let site = (rule.find)(ctx).swap_remove(0);
    (rule.act)(ctx, site, v).is_some()
}

/// 7:123 takes no alif between its hamzahs (idah 89); 46:20 does (wafi 85).
#[test]
fn an_alif_where_none_can_be() {
    for v in [Val::TashilIdkhal, Val::TahqiqIdkhal] {
        assert!(!takes("hamzatayn_listed", "7:123:3", v, 0));
        assert!(takes("hamzatayn_listed", "46:20:7", v, 0));
    }
    assert!(takes("hamzatayn_listed", "7:123:3", Val::Tashil, 0));
}

/// The imālah of both letters needs a letter with a fatḥah before the hamzah (17:83, wafi 147): not the word cut at it.
#[test]
fn both_letters_tilted_where_there_is_one() {
    assert!(takes("imala", "17:83:6", Val::ImalaBoth, 0));
    assert!(!takes("imala", "17:83:6", Val::ImalaBoth, 2));
    assert!(takes("imala", "17:83:6", Val::Imala, 2));
}

/// What is no key at all is refused by name, whatever asks; a key 2:8 has no site of is ignored.
#[test]
fn what_is_no_key() {
    let (r, at) = (Rawi::parse("warsh").unwrap(), Ref::parse("2:8").unwrap());
    let of = |ks: &[(&str, &str)]| -> Chosen { ks.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect() };
    let read = |ks: &[(&str, &str)]| M.read(r, at, None, &of(ks), false).map_err(|e| e.to_string());
    let plain = read(&[]).unwrap();

    // broken input: keys misspelt
    let bad = of(&[("badl", "tul")]);
    let no = r#""badl" is not a key"#;
    assert_eq!(read(&[("badl", "tul")]).unwrap_err(), no);
    assert_eq!(M.switches(r, at, None, std::slice::from_ref(&bad)).unwrap()[0].as_ref().unwrap_err(), no);
    assert_eq!(M.letters(r, at, None, &bad, false).unwrap_err(), no);
    assert_eq!(M.stop_ways(r, at, &bad).unwrap_err(), no);
    assert_eq!(X.page(r, 3, &bad).unwrap_err().to_string(), no);
    let two = [("badl", "tul"), ("badal", "tawassut"), ("imala_ya@2", "fath")];
    assert_eq!(read(&two).unwrap_err(), r#""badl", "imala_ya@2" are not keys"#);

    let offered = M.choices(r, at, None).unwrap();
    for lacks in [("imala_ya", "fath"), ("imala_zad@2:10:4", "fath"), ("bayn_suratayn", "sakt")] {
        assert!(!offered.contains_key(lacks.0), "{lacks:?}");
        assert_eq!(read(&[lacks]).unwrap(), plain, "{lacks:?}");
    }
}
