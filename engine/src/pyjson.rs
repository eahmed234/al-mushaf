//! Python's `json.dumps`, byte for byte, for any `Serialize`: the files under `build/` are compared whole, and hashed.
//!
//! What differs from serde_json's own writers: the default separators have a space, `ensure_ascii` escapes, an empty list
//! or object stays on its line under `indent`, and a float is Python's `repr` (`1e-05`, `1e+16`, `1.0`).
//! `sort_keys` is by code point, at every depth, so it goes through a `Value` (`Style::sorted`).
//! `tests/pycompat.rs` holds all of it to the Python on the machine.

use std::io::{self, Write};

use serde::Serialize;
use serde_json::Value;
use serde_json::ser::{CharEscape, Formatter, Serializer};

/// The arguments of a `json.dumps` call.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Style {
    pub ensure_ascii: bool,
    pub sort_keys: bool,
    /// `indent=n`. It takes the separators `(",", ": ")`, whatever `compact` says.
    pub indent: Option<usize>,
    /// `separators=(",", ":")`; else Python's own, `(", ", ": ")`.
    pub compact: bool,
}

/// `json.dumps(x, ensure_ascii=False, separators=(",", ":"))`
pub const COMPACT: Style = Style {
    ensure_ascii: false,
    sort_keys: false,
    indent: None,
    compact: true,
};
/// `json.dumps(x, ensure_ascii=False, indent=1)`
pub const INDENTED: Style = Style {
    ensure_ascii: false,
    sort_keys: false,
    indent: Some(1),
    compact: false,
};
/// `json.dumps(x)`
pub const PLAIN: Style = Style {
    ensure_ascii: true,
    sort_keys: false,
    indent: None,
    compact: false,
};

impl Style {
    pub const fn sorted(self) -> Self {
        Self {
            sort_keys: true,
            ..self
        }
    }

    pub const fn ascii(self) -> Self {
        Self {
            ensure_ascii: true,
            ..self
        }
    }
}

/// `json.dumps(x, ...)`.
pub fn dumps<T: Serialize + ?Sized>(x: &T, style: Style) -> serde_json::Result<String> {
    let mut out = Vec::with_capacity(256);
    write(&mut out, x, style)?;
    Ok(String::from_utf8(out).expect("JSON is UTF-8"))
}

/// The same text into a writer, with no copy of the whole held (but under `sort_keys`, the value).
pub fn write<W: Write, T: Serialize + ?Sized>(
    out: W,
    x: &T,
    style: Style,
) -> serde_json::Result<()> {
    let format = Python {
        style,
        depth: 0,
        filled: false,
    };
    let mut ser = Serializer::with_formatter(out, format);
    if style.sort_keys {
        Sorted(&serde_json::to_value(x)?).serialize(&mut ser)
    } else {
        x.serialize(&mut ser)
    }
}

/// `json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))`
pub fn canonical(v: &Value) -> serde_json::Result<String> {
    dumps(&Sorted(v), COMPACT)
}

/// The value with every object's keys in code point order (which is the order of their UTF-8 bytes).
struct Sorted<'a>(&'a Value);
impl Serialize for Sorted<'_> {
    fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        match self.0 {
            Value::Array(xs) => s.collect_seq(xs.iter().map(Sorted)),
            Value::Object(m) => {
                let mut rows: Vec<(&String, &Value)> = m.iter().collect();
                rows.sort_unstable_by_key(|x| x.0);
                s.collect_map(rows.into_iter().map(|(k, x)| (k, Sorted(x))))
            }
            x => x.serialize(s),
        }
    }
}

struct Python {
    style: Style,
    depth: usize,
    /// The list or object just closed or open holds something: its end goes on a line of its own.
    filled: bool,
}

impl Python {
    fn line<W: ?Sized + Write>(&self, w: &mut W) -> io::Result<()> {
        if let Some(n) = self.style.indent {
            w.write_all(b"\n")?;
            for _ in 0..n * self.depth {
                w.write_all(b" ")?;
            }
        }
        Ok(())
    }

    fn open<W: ?Sized + Write>(&mut self, w: &mut W, c: &[u8]) -> io::Result<()> {
        self.depth += 1;
        self.filled = false;
        w.write_all(c)
    }

    fn close<W: ?Sized + Write>(&mut self, w: &mut W, c: &[u8]) -> io::Result<()> {
        self.depth -= 1;
        if self.filled {
            self.line(w)?;
        }
        self.filled = true;
        w.write_all(c)
    }

    fn next<W: ?Sized + Write>(&mut self, w: &mut W, first: bool) -> io::Result<()> {
        if !first {
            w.write_all(if self.style.indent.is_some() || self.style.compact {
                b","
            } else {
                b", "
            })?;
        }
        self.filled = true;
        self.line(w)
    }
}

impl Formatter for Python {
    fn begin_array<W: ?Sized + Write>(&mut self, w: &mut W) -> io::Result<()> {
        self.open(w, b"[")
    }

    fn end_array<W: ?Sized + Write>(&mut self, w: &mut W) -> io::Result<()> {
        self.close(w, b"]")
    }

    fn begin_array_value<W: ?Sized + Write>(&mut self, w: &mut W, first: bool) -> io::Result<()> {
        self.next(w, first)
    }

    fn end_array_value<W: ?Sized + Write>(&mut self, _: &mut W) -> io::Result<()> {
        self.filled = true;
        Ok(())
    }

    fn begin_object<W: ?Sized + Write>(&mut self, w: &mut W) -> io::Result<()> {
        self.open(w, b"{")
    }

    fn end_object<W: ?Sized + Write>(&mut self, w: &mut W) -> io::Result<()> {
        self.close(w, b"}")
    }

    fn begin_object_key<W: ?Sized + Write>(&mut self, w: &mut W, first: bool) -> io::Result<()> {
        self.next(w, first)
    }

    fn begin_object_value<W: ?Sized + Write>(&mut self, w: &mut W) -> io::Result<()> {
        w.write_all(if self.style.indent.is_none() && self.style.compact {
            b":"
        } else {
            b": "
        })
    }

    fn end_object_value<W: ?Sized + Write>(&mut self, _: &mut W) -> io::Result<()> {
        self.filled = true;
        Ok(())
    }

    fn write_f64<W: ?Sized + Write>(&mut self, w: &mut W, x: f64) -> io::Result<()> {
        w.write_all(repr(x).as_bytes())
    }

    fn write_string_fragment<W: ?Sized + Write>(&mut self, w: &mut W, s: &str) -> io::Result<()> {
        if !self.style.ensure_ascii || s.bytes().all(|b| (b' '..=b'~').contains(&b)) {
            return w.write_all(s.as_bytes());
        }
        let mut units = [0u16; 2];
        for c in s.chars() {
            if (' '..='~').contains(&c) {
                w.write_all(&[c as u8])?;
            } else {
                for u in c.encode_utf16(&mut units) {
                    write!(w, "\\u{u:04x}")?;
                }
            }
        }
        Ok(())
    }

    fn write_char_escape<W: ?Sized + Write>(&mut self, w: &mut W, c: CharEscape) -> io::Result<()> {
        match c {
            CharEscape::Quote => w.write_all(b"\\\""),
            CharEscape::ReverseSolidus => w.write_all(b"\\\\"),
            CharEscape::Solidus => w.write_all(b"/"),
            CharEscape::Backspace => w.write_all(b"\\b"),
            CharEscape::FormFeed => w.write_all(b"\\f"),
            CharEscape::LineFeed => w.write_all(b"\\n"),
            CharEscape::CarriageReturn => w.write_all(b"\\r"),
            CharEscape::Tab => w.write_all(b"\\t"),
            CharEscape::AsciiControl(b) => write!(w, "\\u{b:04x}"),
        }
    }
}

/// `repr(x)` of a finite float: the fewest digits that read back as it, with an exponent below 1e-4 and from 1e16.
/// (serde_json writes a NaN or an infinity as null before it asks: no file here holds one.)
///
/// The digits are serde_json's own, not `format!`'s: where two shortest forms are equally near, Python takes the even one
/// (1343658323823581.25 is `...581.2`) and the standard library the higher.
pub fn repr(x: f64) -> String {
    let text = serde_json::to_string(&x).expect("a float is written");
    let (sign, text) = text
        .strip_prefix('-')
        .map_or(("", text.as_str()), |t| ("-", t));
    let (number, exp) = text.split_once('e').unwrap_or((text, "0"));
    let (whole, part) = number.split_once('.').unwrap_or((number, ""));
    let digits = format!("{whole}{part}");
    let zeros = digits.len() - digits.trim_start_matches('0').len();
    let digits = digits.trim_matches('0');
    if digits.is_empty() {
        return format!("{sign}0.0");
    }
    // the power of ten of the first digit
    let exp = exp.parse::<i32>().expect("a whole exponent") + whole.len() as i32 - zeros as i32 - 1;
    let n = digits.len() as i32;
    let plain = if !(-4..16).contains(&exp) {
        let (first, rest) = digits.split_at(1);
        let point = if rest.is_empty() { "" } else { "." };
        format!(
            "{first}{point}{rest}e{}{:02}",
            if exp < 0 { '-' } else { '+' },
            exp.abs()
        )
    } else if exp < 0 {
        format!("0.{}{digits}", "0".repeat((-exp - 1) as usize))
    } else if n <= exp + 1 {
        format!("{digits}{}.0", "0".repeat((exp + 1 - n) as usize))
    } else {
        let (a, b) = digits.split_at((exp + 1) as usize);
        format!("{a}.{b}")
    };
    format!("{sign}{plain}")
}
