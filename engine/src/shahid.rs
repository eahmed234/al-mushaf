//! Which verse of al-Shāṭibiyyah or the Durrah gives a ruling to a reader, from `data/shawahid`. The same rule as
//! `web/src/shawahid.ts` and `render/shawahid_data.py`, and held to the same cases (`tests/fixtures/shawahid_cases.json`).
//!
//! Al-Shāṭibiyyah's verse for the seven. For Abū Jaʿfar, Yaʿqūb and Khalaf the Durrah's; where it is silent of him, his aṣl's in
//! al-Shāṭibiyyah (idah 43).
use crate::data::{Res, yaml};
use crate::rawi::{Rawi, Ruwat};
use crate::slot::Slot;
use foldhash::HashMap;
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
use std::path::Path;

const SHATIBIYYAH: &str = "shatibiyyah";
const DURRAH: &str = "durrah";

/// The Durrah's imāms: his two ruwāt, whose verse stands for him where it is silent, and whom he is then said to agree with.
/// Khalaf is held to his own narration from Ḥamzah, not to Khallād's (idah 43).
const THREE: [(&str, [&str; 2], &[&str], &str); 3] = [
    ("abu_jafar", ["ibn_wardan", "ibn_jammaz"], &["qalun", "warsh"], "nafi"),
    ("yaqub", ["ruways", "rawh"], &["duri_abuamr", "susi"], "abu_amr"),
    ("khalaf_ashir", ["ishaq", "idris"], &["khalaf_an_hamzah"], "khalaf_an_hamzah"),
];

/// The verses of one ruling; `agrees`: whom the reader agrees with, where they are his aṣl's.
#[derive(Clone, PartialEq, Eq, Debug, Serialize)]
pub struct Shahid {
    pub poem: &'static str,
    pub verses: Vec<u32>,
    pub agrees: Option<&'static str>,
}

/// Verses, and what narrows them to some readers, ways or words.
#[derive(Deserialize)]
struct Entry {
    verses: Vec<u32>,
    readers: Option<Vec<String>>,
    wujuh: Option<Vec<String>>,
    words: Option<Vec<Slot>>,
    #[serde(default)]
    but_wujuh: Vec<String>,
    #[serde(default)]
    but_words: Vec<Slot>,
}
#[derive(Deserialize)]
struct Rule {
    #[serde(default)]
    shatibiyyah: Vec<Entry>,
    #[serde(default)]
    durrah: Vec<Entry>,
    #[serde(default)]
    silent: Vec<String>,
}
#[derive(Deserialize)]
struct Farsh {
    places: Vec<Slot>,
    #[serde(default)]
    shatibiyyah: Vec<u32>,
    #[serde(default)]
    durrah: IndexMap<String, Vec<u32>>,
}

pub struct Shawahid {
    usul: HashMap<String, Rule>,
    farsh: Vec<Farsh>,
}

fn names(who: &[String], r: Rawi) -> bool {
    Ruwat::named(&who.join(" ")).is_some_and(|w| w.has(r))
}
fn found(poem: &'static str, verses: BTreeSet<u32>, agrees: Option<&'static str>) -> Option<Shahid> {
    (!verses.is_empty()).then(|| Shahid { poem, verses: verses.into_iter().collect(), agrees })
}

impl Entry {
    /// It speaks of this reader, way and word. With no way asked for, of every way.
    fn fits(&self, r: Rawi, wajh: Option<&str>, slot: Option<Slot>) -> bool {
        let has = |xs: &[String], w: &str| xs.iter().any(|x| x == w);
        self.readers.as_ref().is_none_or(|x| names(x, r))
            && wajh.is_none_or(|w| self.wujuh.as_ref().is_none_or(|x| has(x, w)) && !has(&self.but_wujuh, w))
            && self.words.as_ref().is_none_or(|x| slot.is_some_and(|s| x.contains(&s)))
            && !slot.is_some_and(|s| self.but_words.contains(&s))
    }
}

impl Shawahid {
    /// `dir`: `data/shawahid`.
    pub fn load(dir: &Path) -> Res<Shawahid> {
        Ok(Shawahid { usul: yaml(&dir.join("usul.yaml"))?, farsh: yaml(&dir.join("farsh.yaml"))? })
    }
    /// The verse of an uṣūl rule, by its category or the name a stop or a row of the relation has in `usul.yaml`. None where no
    /// verse gives it, and for a reading beside the twenty.
    pub fn of(&self, rule: &str, r: Rawi, wajh: Option<&str>, slot: Option<Slot>) -> Option<Shahid> {
        let row = self.usul.get(rule).filter(|_| r.parent().is_none())?;
        let of = |poem: &[Entry], r: Rawi| -> BTreeSet<u32> {
            poem.iter().filter(|e| e.fits(r, wajh, slot)).flat_map(|e| e.verses.iter().copied()).collect()
        };
        let Some((.., held, asl)) = THREE.iter().find(|t| t.1.contains(&r.name())) else {
            return found(SHATIBIYYAH, of(&row.shatibiyyah, r), None);
        };
        found(DURRAH, of(&row.durrah, r), None).or_else(|| {
            let mut held = held.iter().filter(|_| names(&row.silent, r)).filter_map(|h| Rawi::parse(h));
            held.find_map(|h| found(SHATIBIYYAH, of(&row.shatibiyyah, h), Some(asl)))
        })
    }
    /// The verse of a farsh word.
    pub fn farsh(&self, slot: Slot, r: Rawi) -> Option<Shahid> {
        let rows = || self.farsh.iter().filter(|f| r.parent().is_none() && f.places.contains(&slot));
        let shatibiyyah = || rows().flat_map(|f| f.shatibiyyah.iter().copied()).collect();
        let Some((imam, .., asl)) = THREE.iter().find(|t| t.1.contains(&r.name())) else {
            return found(SHATIBIYYAH, shatibiyyah(), None);
        };
        let own = rows().flat_map(|f| f.durrah.get(*imam).into_iter().flatten().copied()).collect();
        found(DURRAH, own, None).or_else(|| found(SHATIBIYYAH, shatibiyyah(), Some(asl)))
    }
    /// The verses of several rulings that are one (a stop's form that joins two rules): none unless each has one in the same poem.
    pub fn together(&self, rules: &[String], r: Rawi, slot: Slot) -> Option<Shahid> {
        let all = rules.iter().map(|x| self.of(x, r, None, Some(slot))).collect::<Option<Vec<_>>>()?;
        let one = all.first()?;
        if all.iter().any(|x| (x.poem, x.agrees) != (one.poem, one.agrees)) {
            return None;
        }
        found(one.poem, all.iter().flat_map(|x| x.verses.iter().copied()).collect(), one.agrees)
    }
}
