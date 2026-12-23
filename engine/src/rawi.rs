//! The twenty ruwāt, in the order of the qurrāʾ, and sets of them.
use std::fmt;

pub const NAMES: [&str; 20] = [
    "qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi", "hisham", "ibn_dhakwan", "shuba", "hafs",
    "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ibn_wardan", "ibn_jammaz", "ruways", "rawh", "ishaq",
    "idris",
];

/// The ten qurrāʾ; the two ruwāt of each stand together in [`NAMES`].
pub const QURRA: [&str; 10] =
    ["nafi", "ibn_kathir", "abu_amr", "ibn_amir", "asim", "hamzah", "kisai", "abu_jafar", "yaqub", "khalaf_ashir"];

#[derive(Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct Rawi(u8);

impl Rawi {
    pub const HAFS: Rawi = Rawi(9);
    pub fn all() -> impl Iterator<Item = Rawi> {
        (0..20).map(Rawi)
    }
    pub fn parse(s: &str) -> Option<Rawi> {
        NAMES.iter().position(|n| *n == s).map(|i| Rawi(i as u8))
    }
    pub fn name(self) -> &'static str {
        NAMES[self.0 as usize]
    }
    pub fn index(self) -> usize {
        self.0 as usize
    }
}
impl fmt::Debug for Rawi {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str(self.name())
    }
}
impl<'de> serde::Deserialize<'de> for Rawi {
    fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<Rawi, D::Error> {
        let s = std::borrow::Cow::<str>::deserialize(d)?;
        Rawi::parse(&s).ok_or_else(|| serde::de::Error::custom(format!("{s:?} is not a rāwī")))
    }
}
impl serde::Serialize for Rawi {
    fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.serialize_str(self.name())
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Default)]
pub struct Ruwat(u32);

impl Ruwat {
    pub fn has(self, r: Rawi) -> bool {
        self.0 >> r.0 & 1 == 1
    }
    pub fn insert(&mut self, r: Rawi) {
        self.0 |= 1 << r.0
    }
    pub fn within(self, o: Ruwat) -> bool {
        self.0 & !o.0 == 0
    }
    pub fn iter(self) -> impl Iterator<Item = Rawi> {
        Rawi::all().filter(move |r| self.has(*r))
    }
    pub fn is_empty(self) -> bool {
        self.0 == 0
    }
}
impl Ruwat {
    /// Names with spaces between them, a qāriʾ standing for both his ruwāt.
    pub fn named(names: &str) -> Option<Ruwat> {
        let mut out = Ruwat::default();
        for n in names.split_whitespace() {
            match QURRA.iter().position(|q| *q == n) {
                Some(i) => out.0 |= 3 << (2 * i),
                None => out.insert(Rawi::parse(n)?),
            }
        }
        Some(out)
    }
}
impl FromIterator<Rawi> for Ruwat {
    fn from_iter<I: IntoIterator<Item = Rawi>>(i: I) -> Ruwat {
        let mut s = Ruwat::default();
        i.into_iter().for_each(|r| s.insert(r));
        s
    }
}
impl fmt::Debug for Ruwat {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.debug_set().entries(self.iter()).finish()
    }
}
impl<'de> serde::Deserialize<'de> for Ruwat {
    fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<Ruwat, D::Error> {
        Ok(Vec::<Rawi>::deserialize(d)?.into_iter().collect())
    }
}
