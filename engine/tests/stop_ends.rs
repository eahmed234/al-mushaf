//! How the last letter of a stop is read, held to the word as it is written, for every word of the twenty and every form of its
//! stop. The rule is read here from the signs alone, without the engine's own reading of a madd letter: the three lengths are
//! of a madd or līn letter before the last (wafi 79-80, 82-83; budur 15). Needs the built sources: `../sources`, or
//! `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::slot::Slot;
use mushaf_engine::span::{Chosen, Ref};
use rayon::prelude::*;
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static M: LazyLock<Mushaf> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap()
});

const VOWELS: &str = "\u{64e}\u{64f}\u{650}\u{65c}"; // (the imālah's and the taqlīl's sign is a vowel's)
const KASR_DAMM_TANWIN: &str = "\u{64c}\u{64d}\u{656}\u{657}\u{65e}";
const RINGS: &str = "\u{652}\u{6df}"; // on a letter written and not read (the oval's alif is read at a stop)
const DOTS: &str = "\u{6ea}\u{6eb}\u{6ec}"; // an eased hamzah's
const HAMZAHS: &str = "ءأؤإئ\u{654}\u{655}";
const SHADDA: char = '\u{651}';
const DAGGER: char = '\u{670}';
const HIGH_YA: char = '\u{6e7}';
const MADDAH: char = '\u{653}';
const IQLAB: char = '\u{6e2}';

/// The letters with their signs, those written and not read left out.
fn letters(text: &str) -> Vec<String> {
    let mut out: Vec<String> = vec![];
    for c in text.chars() {
        let sign = matches!(c, '\u{610}'..='\u{61a}' | '\u{64b}'..='\u{65f}' | '\u{670}' | '\u{6d6}'..='\u{6e4}' | '\u{6e7}'..='\u{6ed}' | '\u{8d3}'..='\u{8ff}');
        match out.last_mut().filter(|_| sign) {
            Some(l) => l.push(c),
            None => out.push(c.to_string()),
        }
    }
    out.retain(|l| !l.contains(|c| RINGS.contains(c)));
    out
}

/// Whether a stop on the word written so has lengths before its last letter; `None` where it has no last letter to say it of (a
/// madd letter, a letter sākin in waṣl too, a tanwīn of fatḥ), or the signs do not tell (an eased hamzah before it).
fn has_lengths(text: &str) -> Option<bool> {
    let mut read = letters(text);
    // (the ṣilah of a pronoun's hāʾ or mīm is written, and not read at a stop)
    if let [.., pronoun, silah] = &read[..]
        && pronoun.starts_with(['ه', 'م'])
        && silah.starts_with(['\u{6e5}', '\u{6e6}'])
    {
        read.pop();
    }
    let [.., before, last] = &read[..] else { return None };
    let any = |l: &String, signs: &str| l.contains(|c| signs.contains(c));
    if !(any(last, VOWELS) || any(last, KASR_DAMM_TANWIN)) || last.contains(IQLAB) && last.contains('\u{64e}') {
        return None;
    }
    if last.contains(SHADDA) {
        return Some(false);
    }
    let first = before.chars().next().unwrap();
    if any(before, DOTS) {
        return None;
    }
    let hamzah = any(before, HAMZAHS);
    let still = !any(before, VOWELS) && !before.contains(SHADDA) && !hamzah;
    let weak = "اويى\u{6e5}\u{6e6}".contains(first) || before.contains(HIGH_YA);
    // (over a hamzah's line, the small alif or yāʾ is the letter after it; an alif is in the hamzah's own where it has the madd)
    let after_hamzah = hamzah && (before.contains(MADDAH) || before.contains(HIGH_YA));
    Some(before.contains(DAGGER) || (weak && still) || after_hamzah)
}

/// A stop form by its name; with it Khallād's sakt, which every form after the article goes with (wafi 106; no other word
/// has the key).
fn form_of(r: Rawi, form: &str) -> Chosen {
    let sakt = (r.name() == "khallad").then(|| ("sakt_al".to_owned(), "sakt".to_owned()));
    let form = (!form.is_empty()).then(|| ("waqf".to_owned(), form.to_owned()));
    form.into_iter().chain(sakt).collect()
}

/// The alif a naql leaves of the hamzah's seat is written as a madd letter is (`SEAT` in the engine).
const SEATS: [&str; 1] = ["4:23:9"];

#[test]
fn the_lengths_of_a_stop_are_of_the_letter_written_before_its_last() {
    let mut wrong: BTreeMap<String, BTreeSet<&str>> = BTreeMap::new();
    let mut seen = [0, 0];
    LazyLock::force(&M); // (it loads on every thread: not from one of them)
    for r in Rawi::all() {
        // a word written the same is stopped on the same, but for what goes before a hamzat waṣl
        let mut words: HashMap<(String, String), (Slot, Slot, bool)> = HashMap::new();
        let mut prev = None;
        let surah = |n: u32| M.read(r, Ref::parse(&n.to_string()).unwrap(), Some(false), &Chosen::new(), false).unwrap();
        for w in (1..=114).into_par_iter().flat_map_iter(surah).collect::<Vec<_>>() {
            let Some(text) = w.text else { continue };
            let joined = prev.filter(|p| w.slot.same_ayah(*p) && text.starts_with('ٱ'));
            let own = joined.map_or(String::new(), |_| w.slot.to_string());
            let hamzah = letters(&text).last().is_some_and(|l| l.contains(|c| HAMZAHS.contains(c)));
            words.entry((text, own)).or_insert((joined.unwrap_or(w.slot), w.slot, hamzah));
            prev = Some(w.slot);
        }
        let of = |(first, s, hamzah): &(Slot, Slot, bool)| -> Vec<(String, bool, bool)> {
            let c = M.e.choices(r, Ref::words(*first, *s), Some(true), &Chosen::new(), false).unwrap();
            let forms: Vec<String> = c.list().get("waqf").map_or(vec![String::new()], |f| f.keys().cloned().collect());
            let one = |f: String| {
                let chosen = form_of(r, &f);
                let text = c.read(&chosen, false).unwrap().pop()?.text?;
                let ways = c.ways(&c.resolve(&chosen, false).unwrap()).unwrap();
                let has = ways.as_ref().is_some_and(|w| w.ways.iter().any(|x| x.1.is_some()));
                // (a final hamzah: one length and so one way, the muttaṣil's; and the forms that name their own)
                if ways.is_none() && (*hamzah || ["_madd", "_tawassut", "_qasr"].iter().any(|l| f.ends_with(l))) {
                    return None;
                }
                Some((format!("{s} {text} {f}"), has_lengths(&text)?, has))
            };
            forms.into_iter().filter_map(one).collect()
        };
        for (at, want, has) in words.values().collect::<Vec<_>>().par_iter().flat_map_iter(|s| of(s)).collect::<Vec<_>>() {
            seen[want as usize] += 1;
            if want != has && !SEATS.iter().any(|s| at.starts_with(&format!("{s} "))) {
                wrong.entry(at).or_default().insert(r.name());
            }
        }
    }
    let shown: Vec<_> = wrong.iter().take(40).map(|(at, who)| format!("{at}: {who:?}")).collect();
    assert!(wrong.is_empty(), "{}:\n{}", wrong.len(), shown.join("\n"));
    assert!(seen.iter().all(|n| *n > 20_000), "{seen:?}");
}

/// What the stops had wrong until 2026-12-25 is told apart by the signs: the letter is there, or it is not.
#[test]
fn the_signs_tell_a_madd_or_lin_letter() {
    let of = |r: &str, s: &str, form: &str| {
        let s = Slot::parse(s).unwrap();
        let first = Slot::new(s.surah(), s.ayah(), 1);
        let r = Rawi::parse(r).unwrap();
        let chosen = form_of(r, form);
        let words = M.read(r, Ref::words(first, s), Some(true), &chosen, false).unwrap();
        has_lengths(words.last().unwrap().text.as_deref().unwrap())
    };
    for (r, s, form) in [
        ("hafs", "18:23:3", ""),           // a līn yāʾ after a silent alif
        ("warsh", "10:15:11", ""),         // a hamzah made a yāʾ after hamzat al-waṣl (budur 143)
        ("khallad", "26:10:6", "ibdal"),
        ("warsh", "38:17:9", ""),          // a līn yāʾ after the alif a naql left
        ("susi", "20:63:3", ""),           // a small līn yāʾ
        ("susi", "12:31:23", ""),          // the alif of waṣl gone (budur 163)
        ("duri_abuamr", "28:82:7", "on_kaf"), // (wafi 182)
        ("qalun", "33:50:33", ""),         // the hamzah of the stop alone (budur 257)
        ("khallad", "6:134:4", "tahqiq"),
    ] {
        assert_eq!(of(r, s, form), Some(true), "{r} {s} {form}");
    }
    for (r, s, form) in [("khallad", "12:59:6", "ibdal_ya"), ("khallad", "4:23:9", "tahqiq"), ("hafs", "10:75:9", ""), ("hafs", "46:33:15", "")] {
        assert_eq!(of(r, s, form), Some(false), "{r} {s} {form}");
    }
    assert_eq!((of("hafs", "33:10:16", ""), of("khallad", "6:134:4", "tashil")), (None, None));
}
