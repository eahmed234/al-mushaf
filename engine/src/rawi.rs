//! The readings: the twenty ruwāt, in the order of the qurrāʾ, the readings beside them, and sets of both.
//!
//! A reading beside the twenty is a rāwī's by other ways than those of the Shāṭibiyyah and the Durrah. Its id is the
//! rāwī's and the ways' with a hyphen between. Wherever the data does not name it, it reads as that rāwī.
use std::fmt;

/// The twenty.
pub const NAMES: [&str; 20] = [
    "qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi", "hisham", "ibn_dhakwan", "shuba", "hafs",
    "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ibn_wardan", "ibn_jammaz", "ruways", "rawh", "ishaq",
    "idris",
];

pub struct Beside {
    pub id: &'static str,
    /// It is built and proved as the others are, and is not in the record of readings (`mushaf record`).
    pub experimental: bool,
}
/// The readings beside the twenty, in the order they are listed after them. A new one is a row here and its data.
pub const BESIDE: &[Beside] = &[Beside { id: "hafs-tayyibah", experimental: true }];

/// How many readings there are; [`Ruwat`] holds 32.
pub const COUNT: usize = NAMES.len() + BESIDE.len();
const _: () = assert!(COUNT <= 32);

/// What is wrong in a list of readings beside the twenty.
pub fn problems(beside: &[Beside]) -> Vec<String> {
    let mut out = vec![];
    for (i, b) in beside.iter().enumerate() {
        match b.id.split_once('-') {
            Some((r, ways)) if NAMES.contains(&r) && !ways.is_empty() => {}
            Some((r, _)) => out.push(format!("reading {}: {r:?} is none of the twenty, so it has no parent", b.id)),
            None => out.push(format!("reading {}: no rāwī and ways with a hyphen between", b.id)),
        }
        if beside[..i].iter().any(|x| x.id == b.id) {
            out.push(format!("reading {}: listed twice", b.id));
        }
    }
    out
}

/// The ten qurrāʾ; the two ruwāt of each stand together in [`NAMES`].
pub const QURRA: [&str; 10] =
    ["nafi", "ibn_kathir", "abu_amr", "ibn_amir", "asim", "hamzah", "kisai", "abu_jafar", "yaqub", "khalaf_ashir"];

#[derive(Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct Rawi(u8);

impl Rawi {
    pub const HAFS: Rawi = Rawi(9);
    /// Every reading: the twenty, then those beside them.
    pub fn all() -> impl Iterator<Item = Rawi> {
        (0..COUNT as u8).map(Rawi)
    }
    pub fn twenty() -> impl Iterator<Item = Rawi> {
        (0..NAMES.len() as u8).map(Rawi)
    }
    pub fn parse(s: &str) -> Option<Rawi> {
        Rawi::all().find(|r| r.name() == s)
    }
    pub fn name(self) -> &'static str {
        let i = self.0 as usize;
        NAMES.get(i).copied().unwrap_or_else(|| BESIDE[i - NAMES.len()].id)
    }
    fn beside(self) -> Option<&'static Beside> {
        BESIDE.get((self.0 as usize).checked_sub(NAMES.len())?)
    }
    /// The rāwī a reading beside the twenty is written over; none for one of the twenty.
    pub fn parent(self) -> Option<Rawi> {
        let (rawi, _) = self.beside()?.id.split_once('-')?;
        NAMES.iter().position(|n| *n == rawi).map(|i| Rawi(i as u8))
    }
    /// See [`Beside::experimental`].
    pub fn experimental(self) -> bool {
        self.beside().is_some_and(|b| b.experimental)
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
    /// With each reading beside the twenty whose parent is here.
    pub fn heirs(self) -> Ruwat {
        self.iter().chain(inherited(Ruwat::default()).filter(|(_, p)| self.has(*p)).map(|(c, _)| c)).collect()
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
/// The readings beside the twenty that a place does not name, each with its parent: there it is wherever its parent is.
/// `named`: every reading the place names.
pub fn inherited(named: Ruwat) -> impl Iterator<Item = (Rawi, Rawi)> {
    Rawi::all().filter(move |r| !named.has(*r)).filter_map(|r| Some((r, r.parent()?)))
}
/// The same for a place that is groups of readers.
pub fn inherit<'a>(groups: impl IntoIterator<Item = &'a mut Ruwat>) {
    let mut groups: Vec<&mut Ruwat> = groups.into_iter().collect();
    for (c, p) in inherited(groups.iter().flat_map(|g| g.iter()).collect()) {
        groups.iter_mut().filter(|g| g.has(p)).for_each(|g| g.insert(c));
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
