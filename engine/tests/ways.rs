//! The ways of a reading (`data/relations/sources.yaml`): what al-Rawḍ states outright of Ḥafṣ's stands or falls so, and the
//! judge gives what trying every way and every set of options gives. Needs the built sources: `../sources`, or
//! `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::span::Chosen;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::validity::ways_cases;
use mushaf_engine::ways::{self, Over, Way, Ways};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;
use std::time::Instant;

static M: LazyLock<Mushaf> = LazyLock::new(|| {
    let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
    Mushaf::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap()
});
fn hafs() -> Rawi {
    Rawi::parse("hafs-tayyibah").unwrap()
}

/// (page of `rawd`, options with their values, whether one way gives them). Values with a bar between are any one of them:
/// what stands does with one, what falls does with each. Lengths are in ḥarakāt.
const STATED: &[(u16, &str, bool)] = &[
    (205, "sakt:khass|amm munfasil:2", false),
    (205, "sakt:khass munfasil:4 muttasil:4", true),
    (205, "sakt:amm munfasil:4 muttasil:6", true),
    (190, "ghunna:yes munfasil:2", false),
    (190, "ghunna:yes sakt:khass|amm", false),
    (190, "ghunna:yes munfasil:4 sakt:none", true),
    (190, "ghunna:yes munfasil:5 sakt:none", true),
    (336, "sakt:khass|amm yabsut:sad", false),
    (336, "sakt:khass|amm bastah:sad", false),
    (336, "munfasil:2 yabsut:sad bastah:sad", true),
    (336, "munfasil:2 yabsut:sin bastah:sin", true),
    (336, "munfasil:3|4|5 yabsut:sin bastah:sin", true),
    (336, "munfasil:3|4|5 yabsut:sad bastah:sad", true),
    (405, "wasl:tashil munfasil:2", false),
    (405, "wasl:tashil sakt:khass|amm", false),
    (410, "yalhath:izhar munfasil:2", false),
    (428, "irkab:izhar sakt:khass|amm", false),
    (428, "irkab:idgham munfasil:2 sakt:none", true),
    (428, "irkab:idgham munfasil:3|4|5 sakt:none", true),
    (428, "irkab:idgham munfasil:3|4|5 sakt:khass", true),
    (428, "irkab:idgham munfasil:3|4|5 sakt:amm", true),
    (428, "irkab:izhar munfasil:2 sakt:none", true),
    (428, "irkab:izhar munfasil:3|4|5 sakt:none", true),
    (432, "tamanna:rawm munfasil:2", false),
    (454, "sakt:khass|amm marqadina:sakt", false),
    (454, "sakt:khass|amm iwaja:sakt", false),
    (454, "sakt:khass|amm man_raq:sakt", false),
    (454, "sakt:khass|amm bal_ran:sakt", false),
    (464, "ayn:6 munfasil:2", false),
    (544, "ayn:2 munfasil:2 sakt:none", true),
    (544, "ayn:4 munfasil:2 sakt:none", true),
    (544, "ayn:2 munfasil:3|4|5 sakt:none", true),
    (544, "ayn:4 munfasil:3|4|5 sakt:none", true),
    (544, "ayn:6 munfasil:3|4|5 sakt:none", true),
    (544, "ayn:2 munfasil:3|4|5 sakt:khass", true),
    (544, "ayn:4 munfasil:3|4|5 sakt:amm", true),
    (539, "sakt:amm ayn:2|6", false),
    (489, "firq:tarqiq munfasil:2", false),
    (489, "firq:tafkhim munfasil:2 sakt:none", true),
    (489, "firq:tafkhim munfasil:3|4|5 sakt:none", true),
    (489, "firq:tafkhim munfasil:3|4|5 sakt:amm", true),
    (489, "firq:tarqiq munfasil:3|4|5 sakt:none", true),
    (489, "firq:tarqiq munfasil:3|4|5 sakt:khass", true),
    (503, "daf:damm sakt:khass|amm", false),
    (503, "daf:fath munfasil:2 sakt:none", true),
    (503, "daf:damm munfasil:2 sakt:none", true),
    (503, "daf:fath munfasil:3|4|5 sakt:none", true),
    (503, "daf:damm munfasil:3|4|5 sakt:none", true),
    (503, "daf:fath munfasil:3|4|5 sakt:khass", true),
    (503, "daf:fath munfasil:3|4|5 sakt:amm", true),
    (514, "yasin:idgham sakt:khass|amm", false),
    (514, "yasin:izhar munfasil:2 sakt:none", true),
    (514, "yasin:izhar munfasil:3|4|5 sakt:none", true),
    (514, "yasin:izhar munfasil:3|4|5 sakt:khass", true),
    (514, "yasin:izhar munfasil:3|4|5 sakt:amm", true),
    (514, "yasin:idgham munfasil:2 sakt:none", true),
    (514, "yasin:idgham munfasil:3|4|5 sakt:none", true),
    (557, "musaytirun:sad sakt:khass|amm", false),
    (557, "bimusaytir:sin sakt:khass|amm", false),
    (558, "musaytirun:sin munfasil:2 sakt:none", true),
    (558, "musaytirun:sad munfasil:2 sakt:none", true),
    (558, "musaytirun:sin munfasil:3|4|5 sakt:none", true),
    (558, "musaytirun:sad munfasil:3|4|5 sakt:none", true),
    (558, "musaytirun:sin munfasil:3|4|5 sakt:khass|amm", true),
];

/// The keys and values of one word of [`STATED`]. Farsh texts are taken from the data by their place, the default first.
fn setting(option: &str, value: &str) -> Vec<(String, String)> {
    let one = |k: &str, v: &str| vec![(k.to_owned(), v.to_owned())];
    let length = || ["", "", "qasr", "fuwayq_qasr", "tawassut", "fuwayq_tawassut", "ishba"][value.parse::<usize>().unwrap()];
    let farsh = |slot: &str, values: [&str; 2]| {
        let k = format!("farsh:{slot}");
        let v = M.e.offers(hafs(), &k).unwrap();
        (k, v[values.iter().position(|x| *x == value).unwrap()].clone())
    };
    match option {
        "munfasil" | "muttasil" => one(option, length()),
        "ayn" => one("madd_lazim_lin", length()),
        "sakt" => {
            let (narrow, wide) = (if value == "none" { "none" } else { "sakt" }, if value == "amm" { "sakt" } else { "none" });
            [one("sakt_al", narrow), one("sakt_mafsul", narrow), one("sakt_mawsul", wide)].concat()
        }
        "ghunna" => one("ghunna_lam_ra", if value == "yes" { "ghunna" } else { "none" }),
        "wasl" => one("hamzatayn_wasl", if value == "tashil" { "wasl_tashil" } else { "wasl_ibdal_alif" }),
        "yalhath" => one("idgham_saghir@7:176:20", value),
        "irkab" => one("idgham_saghir@11:42:14", value),
        "yasin" => [one("idgham_saghir_word@36:1:1", value), one("idgham_saghir_word@68:1:1", value)].concat(),
        "firq" => one("tarqiq_ra@26:63:11", value),
        "yabsut" => vec![farsh("2:245:14", ["sin", "sad"])],
        "bastah" => vec![farsh("7:69:22", ["sin", "sad"])],
        "musaytirun" => vec![farsh("52:37:7", ["sad", "sin"])],
        "bimusaytir" => vec![farsh("88:22:3", ["sad", "sin"])],
        "iwaja" => vec![farsh("18:1:11", ["sakt", "idraj"])],
        "marqadina" => vec![farsh("36:52:6", ["sakt", "idraj"])],
        "man_raq" => vec![farsh("75:27:2", ["sakt", "idraj"])],
        "bal_ran" => vec![farsh("83:14:2", ["sakt", "idraj"])],
        "tamanna" => vec![farsh("12:11:6", ["ishmam", "rawm"])],
        "daf" => ["30:54:5", "30:54:10", "30:54:17"].map(|s| farsh(s, ["fath", "damm"])).to_vec(),
        _ => panic!("{option}"),
    }
}
/// Every choice a row of [`STATED`] stands for.
fn choices(with: &str) -> Vec<Chosen> {
    with.split(' ').fold(vec![Chosen::new()], |out, w| {
        let (option, values) = w.split_once(':').unwrap();
        let more = |c: &Chosen| values.split('|').map(|v| c.clone().into_iter().chain(setting(option, v)).collect()).collect::<Vec<_>>();
        out.iter().flat_map(more).collect()
    })
}
fn stands(with: &str) -> bool {
    choices(with).iter().any(|c| M.refused_by(hafs(), c).unwrap().is_empty())
}
fn wrong(stated: &[(u16, &str, bool)]) -> Vec<String> {
    stated.iter().filter(|(_, w, s)| stands(w) != *s).map(|(p, w, s)| format!("rawd {p}: {w}: {s}")).collect()
}

#[test]
fn what_al_rawd_states_holds() {
    assert_eq!(wrong(STATED), [""; 0]);
    // broken input: a ruling turned round
    assert_eq!(wrong(&[(190, "ghunna:yes munfasil:2", true)]).len(), 1);
}

/// al-Rawḍ reports it of al-Tidhkār from al-Bustān (rawd 515), whose sakt is left out (rawd 205).
#[test]
fn what_rests_on_a_fact_left_out_falls() {
    assert!(!stands("yasin:idgham sakt:amm munfasil:3|4|5"));
}

#[test]
fn a_refusal_names_the_ways_and_the_options() {
    let of = |with: &str| M.refused_by(hafs(), &choices(with)[0]).unwrap();
    let got = of("munfasil:2 ayn:4 yabsut:sin ghunna:yes muttasil:4");
    assert_eq!(got.len(), 1);
    assert_eq!((got[0].row.as_str(), got[0].kind), ("ways:hafs-tayyibah", "ways"));
    assert_eq!(got[0].keys, ["munfasil", "ghunna_lam_ra"]);
    assert_eq!(got[0].values, ["qasr", "ghunna"]);
    // his own reading, and what is not set, are held to nothing
    assert!(of("munfasil:4 yabsut:sin ghunna:no").is_empty());
    let own = Chosen::from([("munfasil".to_owned(), "tawassut".to_owned())]);
    assert!(M.refused_by(Rawi::HAFS, &own).unwrap().is_empty());
    assert!(M.refused_by(hafs(), &Chosen::from([("munfasil".into(), "no such".into())])).is_err());
}

struct Random(u64);
impl Random {
    fn below(&mut self, n: usize) -> usize {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 33) as usize % n
    }
}
/// Made-up ways: each option has two values or three, a way gives one of them or more, and is silent now and then.
fn made_up(rng: &mut Random, options: usize, ways: usize) -> Ways {
    let over: Vec<Over> = (0..options).map(|i| Over { key: format!("k{i}"), also: vec![], values: (0..2 + i % 2).map(|v| v.to_string()).collect() }).collect();
    let mut gives = |o: &Over| match rng.below(8) {
        0 => (vec!["0".to_owned()], vec![]),
        1 => (o.values.clone(), vec!["rawd 1".to_owned()]),
        _ => (vec![o.values[rng.below(o.values.len())].clone()], vec!["rawd 1".to_owned()]),
    };
    let way = |n: usize| Way { id: format!("w{n}"), name: String::new(), via: String::new(), cite: vec![], gives: over.iter().map(&mut gives).collect() };
    let ways = (0..ways).map(way).collect();
    Ways { reading: hafs(), over, ways }
}
/// A choice by option; None: not set.
fn choice(rng: &mut Random, w: &Ways) -> Vec<Option<String>> {
    w.over.iter().map(|o| (rng.below(4) > 0).then(|| o.values[rng.below(o.values.len())].clone())).collect()
}
fn ask(w: &Ways, c: &[Option<String>]) -> Option<Vec<usize>> {
    w.conflict(|k| c[w.over.iter().position(|o| o.key == k)?].as_deref())
}
/// The same by trying each set of options, the smallest first, with each way.
fn tried(w: &Ways, c: &[Option<String>]) -> Option<Vec<usize>> {
    let n = c.len();
    let given = |set: usize| w.ways.iter().any(|x| (0..n).filter(|i| set >> i & 1 == 1).all(|i| c[i].as_ref().is_none_or(|v| x.gives[i].0.contains(v))));
    if given((1 << n) - 1) {
        return None;
    }
    let is = |i: usize, moved: bool| c[i].as_ref().is_some_and(|v| (*v != w.over[i].values[0]) == moved);
    let rank: Vec<usize> = (0..n).filter(|i| is(*i, true)).chain((0..n).filter(|i| is(*i, false))).collect();
    let moved = (0..n).filter(|i| is(*i, true)).count();
    let least = |of: &[usize]| {
        let set = |m: usize| (0..of.len()).filter(|b| m >> b & 1 == 1).collect::<Vec<_>>();
        let sets = (0..1usize << of.len()).map(set).filter(|s| !given(s.iter().map(|b| 1 << of[*b]).sum()));
        sets.min_by_key(|s| (s.len(), s.clone())).map(|s| s.into_iter().map(|b| of[b]).collect::<Vec<_>>())
    };
    let mut out = least(&rank[..moved]).or_else(|| least(&rank)).unwrap();
    out.sort_unstable();
    Some(out)
}

#[test]
fn the_judge_gives_what_trying_every_way_gives() {
    let mut rng = Random(7);
    let (mut stand, mut fall) = (0, [0; 6]);
    for _ in 0..60 {
        let (options, ways) = (3 + rng.below(6), 1 + rng.below(9));
        let w = made_up(&mut rng, options, ways);
        for _ in 0..12 {
            let c = choice(&mut rng, &w);
            let got = ask(&w, &c);
            assert_eq!(got, tried(&w, &c), "{w:?} {c:?}");
            match got {
                None => stand += 1,
                Some(x) => fall[x.len().min(5)] += 1,
            }
        }
    }
    assert!(stand > 100 && fall[1] > 20 && fall[2] > 50 && fall[3] > 10, "{stand} {fall:?}");
    // broken input: a way more, that gives everything
    let mut w = made_up(&mut rng, 6, 5);
    let c = loop {
        let c = choice(&mut rng, &w);
        if tried(&w, &c).is_some() {
            break c;
        }
    };
    w.ways.push(Way { gives: w.over.iter().map(|o| (o.values.clone(), vec![])).collect(), ..w.ways[0].clone() });
    assert_eq!(ask(&w, &c), None);
}

#[test]
fn sixty_ways_of_twenty_five_options_are_judged_in_under_five_milliseconds() {
    let mut rng = Random(11);
    let w = made_up(&mut rng, 25, 60);
    let choices: Vec<_> = (0..40).map(|_| choice(&mut rng, &w)).collect();
    let once = |c: &Vec<Option<String>>| {
        let at = Instant::now();
        std::hint::black_box(ask(&w, c));
        at.elapsed()
    };
    // (the best of five: the other tests run beside it)
    let took = choices.iter().map(|c| (0..5).map(|_| once(c)).min().unwrap()).max().unwrap();
    println!("the slowest of 40: {took:?}");
    assert!(took.as_micros() < 5000, "{took:?}");
}

/// What the file can have wrong, each said by its name.
#[test]
fn a_fault_in_the_file_is_named() {
    let dir = std::env::temp_dir().join(format!("mushaf-ways-{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let faults = |text: &str| {
        std::fs::write(dir.join("sources.yaml"), text).unwrap();
        ways::read(&dir).map(|w| M.e.ways_of(&w[0]).map_or_else(|bad| bad, |w| w.idle()).join("\n"))
    };
    let good = "- reading: hafs-tayyibah
  over:
    sakt_al: {values: [none, sakt], also: [sakt_mafsul]}
    madd_lazim_lin: [ishba, tawassut, qasr]
  ways:
  - {id: a, name: A, via: x, cite: [rawd 1], gives: {sakt_al: silent, madd_lazim_lin: {values: [ishba], cite: [rawd 1]}}}
  - {id: b, name: B, via: x, cite: [rawd 1], gives: {sakt_al: {values: [sakt], cite: [rawd 1]}, madd_lazim_lin: {values: [tawassut, qasr], cite: [rawd 1]}}}
";
    assert_eq!(faults(good).unwrap(), "");
    for (from, to, said) in [
        ("madd_lazim_lin", "no_such", "no_such: unknown option"),
        ("also: [sakt_mafsul]", "also: ['farsh:1:1:1']", "farsh:1:1:1: unknown option"),
        ("[ishba, tawassut, qasr]", "[ishba, tawassut]", "madd_lazim_lin: the values are"),
        ("values: [ishba]", "values: [naql]", "way a: madd_lazim_lin: \"naql\" is not among its values"),
        ("cite: [rawd 1], gives: {sakt_al: silent", "gives: {sakt_al: silent", "way a: no page"),
        ("{values: [sakt], cite: [rawd 1]}", "{values: [sakt], cite: []}", "way b: sakt_al: no page"),
        ("sakt_al: silent, ", "", "way a: sakt_al: nothing said of it"),
        ("[tawassut, qasr], cite", "[tawassut], cite", "madd_lazim_lin: no way gives \"qasr\""),
        ("{values: [sakt], cite: [rawd 1]}", "{values: [none], cite: [rawd 1]}", "sakt_al: no two ways differ on it"),
        ("values: [ishba], cite: [rawd 1]}}}", "values: [tawassut], cite: [rawd 1]}}}", "its own default does not stand"),
        ("id: b", "id: a", "way a: listed twice"),
    ] {
        assert!(good.contains(from), "{from}");
        let got = faults(&good.replace(from, to)).unwrap();
        let want = said.replace("its own default", "the reading's own default");
        assert!(got.contains(&want), "{from} -> {to}: {got}");
    }
    assert!(faults(&good.replace("hafs-tayyibah", "hafs-nowhere")).is_err());
    std::fs::remove_dir_all(&dir).unwrap();
}

/// A client's judge is held to both verdicts: each is a quarter of the cases at least.
#[test]
fn the_ways_cases_have_both_verdicts() {
    let ways = &M.e.ways[0];
    let cases = ways_cases(ways).cases;
    let share = |cases: &[(Chosen, Vec<String>)]| cases.iter().filter(|c| c.1.is_empty()).count() * 100 / cases.len();
    assert!((25..=75).contains(&share(&cases)), "{} in 100 stand", share(&cases));
    assert_eq!(cases, ways_cases(ways).cases, "not the same twice");
    // broken input: a way that gives everything leaves no choice refused
    let mut free = ways.clone();
    free.ways[0].gives = free.over.iter().map(|o| (o.values.clone(), vec!["rawd 1".to_owned()])).collect();
    assert_eq!(share(&ways_cases(&free).cases), 100);
}
