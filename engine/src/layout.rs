//! What the page has whatever is read on it: the lines, the verse ends each rāwī counts, and the signs of the prints.
use crate::data::{Res, yaml};
use crate::engine::Engine;
use crate::rawi::Rawi;
use crate::slot::Slot;
use foldhash::{HashMap, HashSet};
use indexmap::IndexMap;
use serde::de::DeserializeOwned;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::ops::RangeInclusive;
use std::path::Path;

/// The layouts there are (`data/layout/{name}.json`), the default first.
pub const LAYOUTS: [&str; 4] = ["madinah15", "indopak13", "indopak16", "indopak15"];

/// A line of a page.
#[derive(Clone, Debug, PartialEq)]
pub struct Row {
    /// The fraction of the full width it is set to and centred; none: justified to the full width.
    pub width: Option<f64>,
    pub kind: RowKind,
}
#[derive(Clone, Debug, PartialEq)]
pub enum RowKind {
    /// The words of the muṣḥaf on it.
    Text(Vec<Slot>),
    /// `basmalah`: the print has the basmalah in the header, not on a line of its own.
    SurahHeader { surah: u32, basmalah: bool },
    Basmalah(u32),
}

/// The font the texts are for, and the code points to change before shaping.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Font {
    file: String,
    sha256: String,
    map: BTreeMap<String, String>,
}

/// One code point to one, so an index into a text stays one: the spine's open tanwīn is KFGQPC's and the font has
/// Unicode's; KFGQPC's imālah sign U+06EA is the font's U+065C; its U+06E4 on the words under a sajdah's line draws nothing
/// here (the renderer draws the line); its round zero U+0652 is the font's sukūn, whose round zero is U+06DF.
pub const FONT_MAP: [(char, char); 6] = [
    ('\u{652}', '\u{6df}'),
    ('\u{656}', '\u{8f2}'),
    ('\u{657}', '\u{8f0}'),
    ('\u{65e}', '\u{8f1}'),
    ('\u{6e4}', '\u{34f}'),
    ('\u{6ea}', '\u{65c}'),
];

/// A print's signs.
#[derive(Debug, Deserialize)]
pub struct Signs {
    /// The words a ḥizb sign stands before.
    pub hizb: HashSet<Slot>,
    /// The words a sajdah sign follows.
    pub sajdah: HashSet<Slot>,
    /// The words under a sajdah's line.
    pub overline: HashSet<Slot>,
}
/// The print a rāwī's signs come from; `own`: it is of his riwāyah.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Source {
    pub file: String,
    pub own: bool,
}

/// A rukūʿ that ends after a word.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Ruku {
    pub in_surah: u32,
    pub ayat: u32,
    pub in_juz: Option<u32>,
}

/// A rāwī's numbering.
#[derive(Debug)]
pub struct Count {
    pub name: String,
    /// The verse that ends after a word.
    pub ends: HashMap<Slot, u32>,
}

pub struct Layout {
    pub name: &'static str,
    /// The print's number of the first page.
    first: u32,
    pages: Vec<Vec<Row>>,
    pub font: Font,
    /// The sūrahs' Arabic names, where the file that has them is there.
    pub surahs: HashMap<u32, String>,
    pub basmalah: String,
    prints: HashMap<String, Signs>,
    sources: Vec<Source>,
    pub ruku: HashMap<Slot, Ruku>,
    /// The words of the spine with a pause sign that a reader may see in place of the page's own: those of the 13-line Indo-Pak
    /// print, and on the 16-line pages those where Darussalam's own signs differ from the text's.
    pub other_pauses: HashSet<Slot>,
    pub counts: Vec<Count>,
}

fn json<T: DeserializeOwned>(path: &Path) -> Res<T> {
    let t = std::fs::read(path).map_err(|e| format!("{}: {e}", path.display()))?;
    serde_json::from_slice(&t).map_err(|e| format!("{}: {e}", path.display()))
}

impl Layout {
    /// `sources`: the private inputs (the font, KFGQPC's data). `name`: one of [`LAYOUTS`].
    pub fn load(root: &Path, sources: &Path, e: &Engine, name: &str) -> Res<Layout> {
        let known = LAYOUTS.into_iter().find(|l| *l == name);
        let name = known.ok_or_else(|| format!("no layout {name}: {}", LAYOUTS.join(" ")))?;
        let dir = root.join("data/layout");
        let font = sources.join("digitalkhatt/digitalkhatt-js/hb-madina.otf");
        let bytes = std::fs::read(&font).map_err(|e| format!("{}: {e}", font.display()))?;
        let u = |c: char| format!("U+{:04X}", c as u32);
        let (prints, by_rawi) = signs(json(&dir.join("signs.json"))?)?;
        let (first, pages) = pages(&dir.join(format!("{name}.json")), name, e)?;
        let mut other_pauses = pauses(&dir.join("pause_indopak13.json"))?;
        if name == "indopak16" {
            other_pauses.extend(pauses(&dir.join("pause_darussalam16.json"))?);
        }
        Ok(Layout {
            name,
            first,
            pages,
            font: Font {
                file: "hb-madina.otf".into(),
                sha256: Sha256::digest(&bytes).iter().map(|b| format!("{b:02x}")).collect(),
                map: FONT_MAP.iter().map(|(a, b)| (u(*a), u(*b))).collect(),
            },
            surahs: names(sources)?,
            basmalah: e.d.spine.iter().take(4).map(|w| w.text.as_str()).collect::<Vec<_>>().join(" "),
            prints,
            sources: by_rawi,
            ruku: ruku(&dir.join("ruku_indopak13.json"))?,
            other_pauses,
            counts: counts(root, e)?,
        })
    }
    pub fn page(&self, n: u32) -> Res<&[Row]> {
        let p = n.checked_sub(self.first).and_then(|i| self.pages.get(i as usize));
        let no = || format!("{}: page {n} not in {}-{}", self.name, self.first, self.numbers().end());
        p.map(|p| &p[..]).ok_or_else(no)
    }
    /// The pages, by the print's own numbers.
    pub fn numbers(&self) -> RangeInclusive<u32> {
        self.first..=self.first + self.pages.len() as u32 - 1
    }
    /// The page a word is on.
    pub fn page_of(&self, s: Slot) -> Option<u32> {
        let on = |p: &Vec<Row>| p.iter().any(|r| matches!(&r.kind, RowKind::Text(ws) if ws.contains(&s)));
        self.numbers().zip(&self.pages).find(|(_, p)| on(p)).map(|x| x.0)
    }
    pub fn signs(&self, r: Rawi) -> &Signs {
        &self.prints[&self.sources[r.index()].file]
    }
    pub fn source(&self, r: Rawi) -> &Source {
        &self.sources[r.index()]
    }
    pub fn count(&self, r: Rawi) -> &Count {
        &self.counts[r.index()]
    }
    /// The verse of the rāwī's numbering that a word is in: the sūrah's next end at the word or after it.
    pub fn verse(&self, e: &Engine, r: Rawi, s: Slot) -> Option<u32> {
        let ends = &self.count(r).ends;
        let on = &e.d.spine[e.d.at(s.spine())?..];
        on.iter().take_while(|w| w.slot.surah() == s.surah()).find_map(|w| ends.get(&w.slot).copied())
    }
}

/// The first page's number, where a file is of the layout asked for and its pages are numbered without a gap.
fn first_page(name: &str, layout: &str, numbers: &[u32]) -> Res<u32> {
    if layout != name {
        return Err(format!("the layout is {layout}, not {name}"));
    }
    if let Some(w) = numbers.windows(2).find(|w| w[1] != w[0] + 1) {
        return Err(format!("page {} after page {}", w[1], w[0]));
    }
    numbers.first().copied().filter(|n| *n > 0).ok_or_else(|| "no page 1 or after it".into())
}

/// The first page's number, and the pages.
fn pages(path: &Path, name: &str, e: &Engine) -> Res<(u32, Vec<Vec<Row>>)> {
    #[derive(Deserialize)]
    #[serde(tag = "type", rename_all = "snake_case")]
    enum In {
        Text { first: Slot, last: Slot, width: Option<f64> },
        SurahHeader {
            surah: u32,
            #[serde(default)]
            basmalah: bool,
        },
        Basmalah { surah: u32, width: Option<f64> },
    }
    #[derive(Deserialize)]
    struct Page {
        page: u32,
        lines: Vec<In>,
    }
    #[derive(Deserialize)]
    struct File {
        layout: String,
        pages: Vec<Page>,
    }
    let at = |s: Slot| e.d.at(s).ok_or_else(|| format!("{}: {s} is no word", path.display()));
    let row = |x: In| -> Res<Row> {
        Ok(match x {
            In::Text { first, last, width } => {
                let words = e.d.spine[at(first)?..=at(last)?].iter().map(|w| w.slot).collect();
                Row { width, kind: RowKind::Text(words) }
            }
            In::SurahHeader { surah, basmalah } => Row { width: None, kind: RowKind::SurahHeader { surah, basmalah } },
            In::Basmalah { surah, width } => Row { width, kind: RowKind::Basmalah(surah) },
        })
    };
    let f: File = json(path)?;
    let numbers: Vec<u32> = f.pages.iter().map(|p| p.page).collect();
    let first = first_page(name, &f.layout, &numbers).map_err(|e| format!("{}: {e}", path.display()))?;
    let pages = f.pages.into_iter().map(|p| p.lines.into_iter().map(row).collect()).collect::<Res<_>>()?;
    Ok((first, pages))
}

#[derive(Deserialize)]
struct SignsFile {
    prints: HashMap<String, Signs>,
    ruwat: HashMap<Rawi, SignsOf>,
}
#[derive(Deserialize)]
struct SignsOf {
    print: String,
    own: bool,
}

fn signs(f: SignsFile) -> Res<(HashMap<String, Signs>, Vec<Source>)> {
    let of = |r: Rawi| {
        let s = f.ruwat.get(&r).or_else(|| f.ruwat.get(&r.parent()?)).ok_or_else(|| format!("signs.json: no print for {}", r.name()))?;
        if !f.prints.contains_key(&s.print) {
            return Err(format!("signs.json: no print {}", s.print));
        }
        Ok(Source { file: s.print.clone(), own: s.own })
    };
    let by = Rawi::all().map(of).collect::<Res<_>>()?;
    Ok((f.prints, by))
}

fn names(sources: &Path) -> Res<HashMap<u32, String>> {
    #[derive(Deserialize)]
    struct Verse {
        sora: u32,
        sora_name_ar: String,
    }
    let names = sources.join("kfgqpc/mirror/hafs/hafsData_v18.json");
    let names: Vec<Verse> = if names.exists() { json(&names)? } else { vec![] };
    Ok(names.into_iter().map(|v| (v.sora, v.sora_name_ar)).collect())
}

/// The words of the spine a sign of the table stands at, over an āyah's circle or not.
fn pauses(path: &Path) -> Res<HashSet<Slot>> {
    #[derive(Deserialize)]
    struct File {
        words: HashMap<Slot, serde::de::IgnoredAny>,
        ends: HashMap<Slot, serde::de::IgnoredAny>,
    }
    let f: File = json(path)?;
    Ok(f.words.into_keys().chain(f.ends.into_keys()).collect())
}

fn ruku(path: &Path) -> Res<HashMap<Slot, Ruku>> {
    #[derive(Deserialize)]
    struct Row {
        word: Slot,
        #[serde(flatten)]
        ruku: Ruku,
    }
    #[derive(Deserialize)]
    struct File {
        ruku: Vec<Row>,
    }
    let mut out = HashMap::default();
    for r in json::<File>(path)?.ruku {
        if out.insert(r.word, r.ruku).is_some() {
            return Err(format!("two rukūʿ marks after {}", r.word));
        }
    }
    Ok(out)
}

/// Each rāwī's verse ends: those of the count his numbering follows (`counts.yaml`: the spine's own, but at the places the
/// counts differ on), and the places he takes the other side at (`numbering.yaml`).
fn counts(root: &Path, e: &Engine) -> Res<Vec<Count>> {
    fn yes() -> bool {
        true
    }
    #[derive(Deserialize)]
    struct Place {
        slot: Slot,
        ends: Vec<String>,
        #[serde(default)]
        khulf: Option<Vec<String>>,
        #[serde(default = "yes")]
        khulf_default: bool,
    }
    #[derive(Deserialize)]
    struct Surah {
        #[serde(default)]
        places: Option<Vec<Place>>,
    }
    #[derive(Deserialize)]
    struct Counts {
        surahs: BTreeMap<u32, Surah>,
    }
    #[derive(Deserialize)]
    struct Override {
        slot: Slot,
        end: bool,
    }
    #[derive(Deserialize)]
    struct Entry {
        count: String,
        #[serde(default)]
        overrides: Option<Vec<Override>>,
    }
    #[derive(Deserialize)]
    struct Numbering {
        ruwat: IndexMap<Rawi, Entry>,
    }
    let c: Counts = yaml(&root.join("data/counts.yaml"))?;
    let n: Numbering = yaml(&root.join("data/layout/numbering.yaml"))?;
    let spine = &e.d.spine;
    let kufi = spine.iter().enumerate().filter(|(i, w)| spine.get(i + 1).is_none_or(|x| !x.slot.same_ayah(w.slot)));
    let kufi: HashSet<Slot> = kufi.map(|(_, w)| w.slot).collect();
    let of = |r: Rawi| {
        let x = n.ruwat.get(&r).or_else(|| n.ruwat.get(&r.parent()?)).ok_or_else(|| format!("numbering.yaml: nothing for {}", r.name()))?;
        let mut at = kufi.clone();
        let mut put = |s: Slot, end: bool| if end { at.insert(s) } else { at.remove(&s) };
        for p in c.surahs.values().flat_map(|s| s.places.iter().flatten()) {
            let khulf = p.khulf.as_ref().is_some_and(|k| k.contains(&x.count));
            put(p.slot, if khulf { p.khulf_default } else { p.ends.contains(&x.count) });
        }
        x.overrides.iter().flatten().for_each(|o| { put(o.slot, o.end); });
        let (mut ends, mut n, mut sura) = (HashMap::default(), 0, 0);
        for w in spine {
            if w.slot.surah() != sura {
                (n, sura) = (0, w.slot.surah());
            }
            if at.contains(&w.slot) {
                n += 1;
                ends.insert(w.slot, n);
            }
        }
        Ok(Count { name: x.count.clone(), ends })
    };
    Rawi::all().map(of).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_pages_of_a_file() {
        assert_eq!(first_page("a", "a", &[2, 3, 4]), Ok(2));
        for (layout, numbers) in [("b", &[1, 2][..]), ("a", &[1, 3]), ("a", &[1, 1]), ("a", &[2, 1]), ("a", &[0, 1]), ("a", &[])] {
            assert!(first_page("a", layout, numbers).is_err(), "{layout} {numbers:?}");
        }
    }
}
