//! A word's place: `surah:ayah:word`, a word a farsh place adds (`9:100:17a`), or a word of the basmalah recited before a
//! sūrah (`B:2:1`). In the order of the muṣḥaf.
use std::fmt;

#[derive(Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct Slot(u32);

impl Slot {
    pub const fn new(surah: u32, ayah: u32, word: u32) -> Slot {
        Slot(surah << 22 | ayah << 13 | word << 5)
    }
    /// Word `n` of the basmalah before a sūrah.
    pub const fn basmalah(surah: u32, n: u32) -> Slot {
        Slot::new(surah, 0, n)
    }
    pub fn parse(s: &str) -> Option<Slot> {
        let mut p = s.split(':');
        let (a, b, c) = (p.next()?, p.next()?, p.next()?);
        if p.next().is_some() {
            return None;
        }
        if a == "B" {
            return Some(Slot::basmalah(b.parse().ok()?, c.parse().ok()?));
        }
        let digits = c.trim_end_matches(|c: char| c.is_ascii_lowercase());
        let sub = match &c[digits.len()..] {
            "" => 0,
            x if x.len() == 1 => (x.as_bytes()[0] - b'a' + 1) as u32,
            _ => return None,
        };
        let (a, b, c) = (a.parse().ok()?, b.parse().ok()?, digits.parse().ok()?);
        (a < 128 && 0 < b && b < 512 && c < 256).then(|| Slot(Slot::new(a, b, c).0 | sub))
    }
    pub fn surah(self) -> u32 {
        self.0 >> 22
    }
    /// 0 for a word of the basmalah.
    pub fn ayah(self) -> u32 {
        self.0 >> 13 & 511
    }
    pub fn word(self) -> u32 {
        self.0 >> 5 & 255
    }
    pub fn is_basmalah(self) -> bool {
        self.ayah() == 0
    }
    /// A word the spine does not have.
    pub fn is_added(self) -> bool {
        self.0 & 31 != 0
    }
    /// The spine's word: of an added one, the word it stands after.
    pub fn spine(self) -> Slot {
        Slot(self.0 & !31)
    }
    pub fn same_ayah(self, o: Slot) -> bool {
        self.0 >> 13 == o.0 >> 13
    }
}
impl fmt::Display for Slot {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        if self.is_basmalah() {
            return write!(f, "B:{}:{}", self.surah(), self.word());
        }
        write!(f, "{}:{}:{}", self.surah(), self.ayah(), self.word())?;
        match self.0 & 31 {
            0 => Ok(()),
            n => write!(f, "{}", (b'a' + n as u8 - 1) as char),
        }
    }
}
impl fmt::Debug for Slot {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        fmt::Display::fmt(self, f)
    }
}
impl<'de> serde::Deserialize<'de> for Slot {
    fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<Slot, D::Error> {
        let s = std::borrow::Cow::<str>::deserialize(d)?;
        Slot::parse(&s).ok_or_else(|| serde::de::Error::custom(format!("{s:?} is not a slot")))
    }
}
impl serde::Serialize for Slot {
    fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.collect_str(self)
    }
}
