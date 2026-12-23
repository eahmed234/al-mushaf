//! `pyrandom` and `pyjson` against the Python on the machine (`PYTHON`, default `python3`): each case is worked out by
//! both and compared as text. Every comparison is also given a broken input, which it must catch.

use std::io::Write;
use std::process::{Command, Stdio};

use mushaf_engine::pyjson::{self, COMPACT, INDENTED, PLAIN, Style};
use mushaf_engine::pyrandom::Random;
use serde_json::{Value, json};

/// What the Python script prints, given `input` on stdin.
fn python(script: &str, input: &str) -> String {
    let exe = std::env::var("PYTHON").unwrap_or_else(|_| "python3".into());
    let mut child = Command::new(&exe)
        .args(["-X", "utf8", "-c", script])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .unwrap_or_else(|e| panic!("{exe}: {e}"));
    let mut stdin = child.stdin.take().unwrap();
    let input = input.to_owned();
    let feed = std::thread::spawn(move || stdin.write_all(input.as_bytes()));
    let out = child.wait_with_output().unwrap();
    feed.join().unwrap().unwrap();
    assert!(out.status.success(), "the Python script failed");
    String::from_utf8(out.stdout).unwrap()
}

/// The first line where the two differ.
fn differs(a: &str, b: &str) -> Option<String> {
    if a == b {
        return None;
    }
    let (mut x, mut y) = (a.lines(), b.lines());
    for n in 1.. {
        match (x.next(), y.next()) {
            (Some(p), Some(q)) if p == q => {}
            (None, None) => return Some("the line ends".into()),
            (p, q) => return Some(format!("line {n}: {p:?} not {q:?}")),
        }
    }
    unreachable!()
}

// --- random ----------------------------------------------------------------------------------------------------------

/// The seeds in the forms `render/` makes them, with integers and texts at the edges (0, one word, two words, long).
const TEXTS: [&str; 8] = [
    "7:warsh:1",
    "7:warsh",
    "warsh",
    "validity:khalaf_an_hamzah",
    "",
    "a",
    "ورش",
    "\u{1}x",
];
const INTS: [i64; 8] = [0, 1, 3, 5, 7, -7, 4_294_967_296, i64::MAX];
const SIZES: [usize; 12] = [1, 2, 3, 20, 21, 22, 64, 85, 86, 277, 604, 5000];

const DRAWS: &str = r#"
import json, random, sys
texts, ints, sizes = json.load(sys.stdin)
for seed in texts + ints:
    r = random.Random(seed)
    print(repr(seed) if isinstance(seed, int) else json.dumps(seed), [r.random().hex() for _ in range(700)][-3:])
    for n in sizes:
        p = list(range(n))
        print(n, r.randrange(n), r.choice(p), [r.randrange(n) for _ in range(5)])
        for k in sorted({0, 1, min(n, 3), min(n, 5), min(n, 6), min(n, 21), min(n, 60), n}):
            print(k, r.sample(p, k))
        r.shuffle(p)
        print(p)
    print([r.randrange(2 ** 32 + 5) for _ in range(40)], [r.randrange(2 ** 63 - 1) for _ in range(9)])
"#;

/// Python's `float.hex` for a number in [0, 1).
fn hex(x: f64) -> String {
    if x == 0.0 {
        return "0x0.0p+0".into();
    }
    let bits = x.to_bits();
    format!(
        "0x1.{:013x}p{:+}",
        bits & ((1 << 52) - 1),
        (bits >> 52) as i64 - 1023
    )
}

fn draws(skip: usize) -> String {
    let mut out = String::new();
    let seeds = TEXTS
        .iter()
        .map(|s| (pyjson::dumps(s, PLAIN).unwrap(), Random::from_text(s)));
    for (name, mut r) in seeds.chain(INTS.iter().map(|&n| (n.to_string(), Random::from_int(n)))) {
        for _ in 0..skip {
            r.random();
        }
        let xs: Vec<String> = (0..700).map(|_| format!("'{}'", hex(r.random()))).collect();
        out += &format!("{name} [{}]\n", xs[697..].join(", "));
        for n in SIZES {
            let mut p: Vec<usize> = (0..n).collect();
            let (a, b) = (r.randrange(n), *r.choice(&p));
            out += &format!(
                "{n} {a} {b} {:?}\n",
                (0..5).map(|_| r.randrange(n)).collect::<Vec<_>>()
            );
            let mut ks = vec![0, 1, n.min(3), n.min(5), n.min(6), n.min(21), n.min(60), n];
            ks.sort_unstable();
            ks.dedup();
            for k in ks {
                out += &format!("{k} {:?}\n", r.sample(&p, k));
            }
            r.shuffle(&mut p);
            out += &format!("{p:?}\n");
        }
        let a: Vec<usize> = (0..40).map(|_| r.randrange((1 << 32) + 5)).collect();
        let b: Vec<usize> = (0..9).map(|_| r.randrange((1 << 63) - 1)).collect();
        out += &format!("{a:?} {b:?}\n");
    }
    out
}

#[test]
fn random_draws_what_python_draws() {
    let want = python(DRAWS, &json!([TEXTS, INTS, SIZES]).to_string());
    assert!(want.lines().count() > 1000, "too little was compared");
    assert_eq!(differs(&draws(0), &want), None);
    assert!(
        differs(&draws(1), &want).is_some(),
        "one number drawn too many is not caught"
    );
}

// --- json ------------------------------------------------------------------------------------------------------------

fn styles() -> Vec<Style> {
    let mut out = vec![];
    for s in [
        COMPACT,
        INDENTED,
        PLAIN,
        Style {
            indent: Some(2),
            ..PLAIN
        },
        Style {
            ensure_ascii: false,
            ..PLAIN
        },
    ] {
        out.extend([s, s.sorted(), s.ascii(), s.sorted().ascii()]);
    }
    out
}

const DUMPS: &str = r#"
import json, sys
cases, styles = json.load(sys.stdin)
for x in cases:
    for ascii, sort, indent, compact in styles:
        print(json.dumps(x, ensure_ascii=ascii, sort_keys=sort, indent=indent,
                         separators=(",", ":") if compact and indent is None else None))
"#;

fn cases() -> Vec<Value> {
    let all: String = (0u32..0x180)
        .chain([
            0x0671, 0x06e1, 0x200f, 0x2028, 0xfdfa, 0xffff, 0x10000, 0x1f4d6, 0x10ffff,
        ])
        .filter_map(char::from_u32)
        .collect();
    vec![
        json!(null),
        json!([]),
        json!({}),
        json!([[], {}, [[]], {"a": {}}]),
        json!(""),
        json!(all),
        json!({"b": [1, -2, {"z": null, "a": true}], "a": {"ي": 1, "ا": 2, "Z": 3, "a": 4, "\u{1f4d6}": 5, "\u{ffff}": 6}, "": []}),
        json!([
            0,
            -1,
            i64::MIN,
            u64::MAX,
            1.0,
            -0.0,
            0.1,
            1.5,
            100.0,
            123456.789
        ]),
        json!({"slot": "53:18:2", "cp": [4, 6], "wajh": "tul", "sub": [[1, 2], []], "none": null}),
    ]
}

fn dumped(cases: &[Value]) -> String {
    let mut out = String::new();
    for x in cases {
        for s in styles() {
            out += &pyjson::dumps(x, s).unwrap();
            out += "\n";
        }
    }
    out
}

#[test]
fn json_is_what_python_writes() {
    let args: Vec<Value> = styles()
        .iter()
        .map(|s| json!([s.ensure_ascii, s.sort_keys, s.indent, s.compact]))
        .collect();
    let want = python(DUMPS, &json!([cases(), args]).to_string());
    assert_eq!(differs(&dumped(&cases()), &want), None);
    let mut broken = cases();
    broken[8]["cp"][1] = json!(7);
    assert!(
        differs(&dumped(&broken), &want).is_some(),
        "a changed number is not caught"
    );
}

#[test]
fn a_float_is_pythons_repr() {
    // every power of ten and its neighbours, and floats from random bits
    let mut xs = vec![
        0.0,
        -0.0,
        5e-324,
        f64::MAX,
        f64::MIN_POSITIVE,
        0.1 + 0.2,
        1.0 / 3.0,
        9_007_199_254_740_993.0,
        1_343_658_323_823_581.25,
    ];
    for e in -320..=308 {
        let x: f64 = format!("1e{e}").parse().unwrap();
        xs.extend([x, -x, f64::from_bits(x.to_bits() + 1), x * 1.5]);
    }
    let mut r = Random::from_text("floats");
    while xs.len() < 400_000 {
        let x = f64::from_bits((r.randrange(1 << 32) as u64) << 32 | r.randrange(1 << 32) as u64);
        // (and one of a size the files hold: seconds, ratios, positions)
        xs.extend([x, r.random() * 10f64.powi(r.randrange(20) as i32 - 3)]);
    }
    xs.retain(|x| x.is_finite());
    let input: String = xs
        .iter()
        .map(|x| format!("{:016x}\n", x.to_bits()))
        .collect();
    let want = python(
        "import struct, sys\nfor l in sys.stdin: print(repr(struct.unpack('>d', bytes.fromhex(l.strip()))[0]))",
        &input,
    );
    let got = |f: fn(f64) -> String| xs.iter().map(|&x| f(x) + "\n").collect::<String>();
    assert_eq!(differs(&got(pyjson::repr), &want), None);
    assert!(
        differs(&got(|x| format!("{x:?}")), &want).is_some(),
        "Rust's own form is not caught"
    );
}
