//! Between two sūrahs, and the basmalah where a reading starts: what each rāwī has (`bayn_suratayn.yaml`).
//!
//! A way is of the whole passage, not a rule's site. Two of them change the writing: `wasl`, where every rule across two
//! words holds, and `basmalah_wasl`, where the last word meets the basmalah's bāʾ. The others are a stop, or the sakt, on
//! the sūrah's last word, and leave no sign on the page. The fourth way of the basmalah, its end joined to the sūrah before
//! and a stop on it, is barred (wafi 50, idah 52, budur 14): no value names it.
use crate::data::{Res, yaml};
use crate::rawi::Rawi;
use crate::rules::Join;
use crate::seg::{Seg, Tanwin, alt, tag};
use crate::slot::Slot;
use indexmap::IndexMap;
use serde::Deserialize;
use std::path::Path;

pub const KEY: &str = "bayn_suratayn";
pub const TAWBAH: &str = "bayn_anfal_tawbah";
/// The keys of the file.
pub const ALL_KEYS: [&str; 7] = [
    KEY, TAWBAH, "bayn_suratayn_back", "bayn_tawbah_back", "basmalah_start", "basmalah_start_tawbah", "basmalah_inside",
];
/// The choices of a passage; the file's other keys only answer a question.
pub const KEYS: [&str; 2] = [KEY, TAWBAH];

#[derive(Deserialize)]
struct Row {
    values: IndexMap<String, Vec<String>>,
    cite: Cites,
}
#[derive(Deserialize)]
#[serde(untagged)]
enum Cites {
    All(Vec<String>),
    By(IndexMap<String, Vec<String>>),
}

pub struct Joins(IndexMap<String, Row>);

/// A way, and the pages that give it.
pub type Way<'a> = (&'a str, &'a [String]);

impl Joins {
    pub fn load(dir: &Path) -> Res<Joins> {
        yaml(&dir.join("bayn_suratayn.yaml")).map(Joins)
    }
    /// The rāwī's ways of a key, the reading shown first.
    pub fn ways(&self, r: Rawi, key: &str) -> Res<Vec<Way<'_>>> {
        let none = || format!("{key}: no way for {r:?}");
        let row = self.0.get(key).ok_or_else(none)?;
        let own = |x: Rawi| row.values.get(x.name());
        let vs = own(r).or_else(|| own(r.parent()?)).or_else(|| row.values.get("default")).filter(|v| !v.is_empty()).ok_or_else(none)?;
        let cite: &[String] = match &row.cite {
            Cites::All(c) => c,
            Cites::By(c) => c.get(r.name()).or_else(|| c.get(r.parent()?.name())).ok_or_else(none)?,
        };
        // (`none` has no page: it is the reading shown, by a ruling)
        Ok(vs.iter().map(|v| (v.as_str(), if v == "none" { &[][..] } else { cite })).collect())
    }
    /// The way read at a boundary: the reader's, else the first.
    pub fn boundary<'a>(&'a self, r: Rawi, key: &str, chosen: Option<&'a str>) -> Res<&'a str> {
        match chosen {
            Some(v) => Ok(v),
            None => Ok(self.ways(r, key)?[0].0),
        }
    }
    /// The ways from the end of a sūrah to the start of any other (after 114, al-Fātiḥah). To a sūrah after it the rāwī's
    /// own; to al-Tawbah no basmalah; back to a sūrah before it, or to itself, the basmalah alone.
    pub fn between(&self, r: Rawi, sura: u32, next: Option<u32>) -> Res<Vec<Way<'_>>> {
        let next = next.unwrap_or(sura % 114 + 1);
        if !(1..=114).contains(&sura) || !(1..=114).contains(&next) {
            return Err(format!("no sūrah {sura} or {next}"));
        }
        let key = match (next == 9, sura < next) {
            (true, true) => TAWBAH,
            (true, false) => "bayn_tawbah_back",
            (false, true) => KEY,
            (false, false) => "bayn_suratayn_back",
        };
        self.ways(r, key)
    }
    /// Whether a reading that starts at the slot opens with the basmalah: one way where it must or must not, two where the
    /// reader chooses.
    pub fn basmalah(&self, r: Rawi, s: Slot) -> Res<Vec<Way<'_>>> {
        let key = match (s.ayah() == 1 && s.word() == 1, s.surah() == 9) {
            (false, _) => "basmalah_inside",
            (true, true) => "basmalah_start_tawbah",
            (true, false) => "basmalah_start",
        };
        self.ways(r, key)
    }
}

/// The choice key of the boundary after a sūrah's last word.
pub fn key_after(sura: u32) -> Option<&'static str> {
    match sura {
        114 => None,
        8 => Some(TAWBAH),
        _ => Some(KEY),
    }
}

pub fn join(way: &str) -> Option<Join> {
    match way {
        "wasl" => Some(Join::Wasl),
        "basmalah_wasl" => Some(Join::Basmalah),
        _ => None,
    }
}

/// The last letter of a sūrah's last word, read on into the next sūrah: the spine writes a sākin letter bare where the
/// basmalah's bāʾ takes it (47:38:29, 94:8:3, 96:19:5), and the sukūn it has before any other letter comes back. A tanwīn a
/// farsh text writes as the bāʾ makes it (Warsh's 85:22:3) goes back to its plain form.
pub fn unmerged(mut x: Seg) -> Seg {
    if x.tanwin == Some(Tanwin::Iqlab) {
        x.tanwin = Some(Tanwin::Closed);
        x.alt &= !alt::IQLAB_LOW;
        return x;
    }
    let sakin = x.rasm.is_some_and(|c| !"اوىي".contains(c))
        && x.vowel.is_none()
        && x.hamzah.is_none()
        && !(x.sukun || x.tanwin.is_some() || x.shadda || x.small.is_some() || x.silent.is_some() || x.has(tag::FAWATIH));
    x.sukun |= sakin;
    x
}
