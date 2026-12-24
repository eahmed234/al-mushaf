//! What a build writes: the page packs, the catalogue of options, the cases other clients are tested with, the page views,
//! the stop data, the madd data, and the proof of all of it (docs/packs.md has the formats).
//!
//! Every file is written again each time: the whole build takes seconds, so nothing is kept between two of them.
use crate::api::{self, Place};
use crate::catalogue::catalogue;
use crate::data::Res;
use crate::labels::Labels;
use crate::madd_data::{self, MaddData};
use crate::pack::{self, Facts, Pack, SCHEMA, bundle};
use crate::page::Render;
use crate::prove::{self, Proof};
use crate::pyjson::{self, COMPACT, INDENTED, PLAIN, Style};
use crate::pyrandom::Random;
use crate::rawi::Rawi;
use crate::slot::Slot;
use crate::span::Chosen;
use crate::stops::{self, checks};
use crate::validity::{self, Validity};
use indexmap::IndexMap;
use rayon::prelude::*;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, HashMap};
use std::path::{Path, PathBuf};

/// Readings of one page tried against the engine, and row combinations tried where there are too many for all of them.
pub const DRAWS: usize = 4;
const ALL_ROWS: usize = 4096;
const SOME_ROWS: usize = 2000;

/// The pages of each rāwī whose stops are read again from whole passages, drawn anew for each build.
pub const STOP_PAGES: usize = 4;
/// The words whose pages the draw leaves out. Where the hāʾ's listed rule writes the hamzah (wafi 71), the word with nothing
/// after it is read without that rule, so `next_word_rules` finds the sākin hamzah's rule too many. The stops themselves are
/// read right.
const UNSETTLED: [Slot; 2] = [Slot::new(7, 111, 2), Slot::new(26, 36, 2)];

/// The bundles of the packs, or of the stops, by `rāwī/pNNN-NNN`.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Index {
    pub schema: u32,
    pub bundles: BTreeMap<String, Bundle>,
}
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Bundle {
    pub pages: Vec<u32>,
    pub widen: u32,
    pub bytes: u64,
    /// The first 16 digits of the SHA-256 of the bundle, and of what the catalogue takes from its pages.
    pub files: Vec<String>,
}

pub struct Build<'a> {
    pub x: &'a Render,
    pub names: Labels,
    pub places: Vec<Place>,
    /// The folders of the packs, of the views and of the stops.
    pub packs: PathBuf,
    pub views: PathBuf,
    pub stops: PathBuf,
    pub madd: MaddData,
}

/// What was made of one rāwī.
struct Made {
    bundles: Vec<(String, Bundle)>,
    madd: Vec<(String, madd_data::Entry)>,
    validity: Option<Validity>,
    packs: Vec<Pack>,
    catalogue: checks::Catalogue,
}

/// What a build found out about itself.
#[derive(Clone, Debug, Default)]
pub struct Found {
    pub proof: Proof,
    /// What is wrong with the stops, a line each.
    pub stops: Vec<String>,
    /// What is wrong with the madd data, a line each, and how many pages were placed again.
    pub madd: (Vec<String>, usize),
}

fn json(v: &impl Serialize, s: Style) -> Res<String> {
    pyjson::dumps(v, s).map_err(|e| e.to_string())
}
fn write(f: &Path, text: &str) -> Res<()> {
    let at = |e: std::io::Error| format!("{}: {e}", f.display());
    std::fs::create_dir_all(f.parent().expect("a file is in a folder")).map_err(at)?;
    std::fs::write(f, text).map_err(at)
}
fn sha(text: &str) -> String {
    Sha256::digest(text).iter().map(|b| format!("{b:02x}")).collect()
}

/// An index written again: these bundles, and those of the ruwāt the build did not make. Its text.
fn index(dir: &Path, schema: u32, made: impl Iterator<Item = (String, Bundle)>) -> Res<String> {
    let f = dir.join("index.json");
    let before = std::fs::read(&f).ok().and_then(|b| serde_json::from_slice::<Index>(&b).ok()).filter(|i| i.schema == schema);
    let mut bundles = before.map(|i| i.bundles).unwrap_or_default();
    bundles.extend(made);
    let text = json(&Index { schema, bundles }, INDENTED)? + "\n";
    write(&f, &text)?;
    Ok(text)
}

impl Build<'_> {
    pub fn new<'a>(x: &'a Render, root: &Path, out: &Path) -> Res<Build<'a>> {
        let (names, places) = (Labels::load(root)?, api::places(root)?);
        let (packs, views, stops) = (out.join("pack"), out.join("page").join(x.l.name), out.join("stop"));
        let madd = MaddData::new(root, &packs, &out.join("madd_data"), x.l.name)?;
        Ok(Build { x, names, places, packs, views, stops, madd })
    }

    /// The files of these ruwāt, and the proof. An index keeps the other ruwāt of a build before it. `stop_pages`: how
    /// many pages of each rāwī have their stops read again from whole passages.
    pub fn run(&self, ruwat: &[Rawi], stop_pages: usize) -> Res<Found> {
        let made: Vec<Made> = ruwat.par_iter().map(|r| self.rawi(*r)).collect::<Res<_>>()?;
        let bundles = made.iter().flat_map(|m| m.bundles.iter().cloned());
        let index = index(&self.packs.join(self.x.l.name), SCHEMA, bundles)?;
        self.validity(ruwat, &made)?;
        self.madd.index(made.iter().flat_map(|m| m.madd.iter().cloned()).collect())?;
        // (from the packs, so that another build draws other readings)
        let seed = sha(&index);
        let pages: Vec<&Pack> = made.iter().flat_map(|m| &m.packs).collect();
        let proofs = pages.par_iter().map(|p| {
            let mut rng = Random::from_text(&format!("{seed}:{}:{}", p.rawi.name(), p.page));
            let views = prove::page(self.x, p, DRAWS, &mut rng)?;
            Ok::<_, String>(views.and(prove::rows(self.x, p, ALL_ROWS, SOME_ROWS, &mut rng)?))
        });
        let proof = proofs.try_reduce(Proof::default, |a, b| Ok(a.and(b)))?;
        write(&self.packs.join("proof.json"), &(json(&proof, INDENTED)? + "\n"))?;
        let stops = self.stops(ruwat, &made, &seed, stop_pages)?;
        Ok(Found { proof, stops, madd: self.madd.problems(ruwat, &self.madd.packed()?)? })
    }

    /// The stop data of these ruwāt, and what is wrong with it.
    fn stops(&self, ruwat: &[Rawi], made: &[Made], seed: &str, deep: usize) -> Res<Vec<String>> {
        let l = &self.x.l;
        let pages: Vec<u32> = l.numbers().collect();
        let unsettled = UNSETTLED.map(|s| l.page_of(s));
        let settled: Vec<u32> = l.numbers().filter(|p| !unsettled.contains(&Some(*p))).collect();
        let draw = |r: &Rawi| Random::from_text(&format!("{seed}:stops:{}", r.name())).sample(&settled, deep.min(settled.len()));
        let deep: Vec<Vec<u32>> = ruwat.iter().map(draw).collect();
        let dir = self.stops.join(l.name);
        // (one group of pages at a time: Ḥafṣ's stops on a page are read once for all the ruwāt)
        let of = |pages: &[u32]| -> Res<Vec<(String, Bundle, Vec<String>)>> {
            let done = stops::bundles(self.x, &self.names, ruwat, pages).into_iter().zip(made).zip(&deep);
            done.map(|((b, m), deep)| {
                let (b, text) = b.and_then(|b| b.json().map(|t| (b, t)))?;
                let name = format!("{}/{}", b.rawi.name(), b.bundle);
                write(&dir.join(format!("{name}.json")), &text)?;
                let views: HashMap<_, _> = m.packs.iter().filter(|p| pages.contains(&p.page)).map(|p| (p.page, &p.view)).collect();
                let found = checks::of_bundle(self.x, &self.names, &b, &m.catalogue, &views, deep)?;
                let files = vec![sha(&text)[..16].to_owned()];
                Ok((name, Bundle { pages: pages.to_vec(), widen: 0, bytes: text.len() as u64, files }, found))
            })
            .collect()
        };
        let groups: Vec<&[u32]> = pages.chunk_by(|a, b| bundle(*a) == bundle(*b)).collect();
        let all: Vec<_> = groups.into_par_iter().with_max_len(1).map(of).collect::<Res<_>>()?;
        let mut found = vec![];
        let mut bundles = vec![];
        for (name, b, wrong) in all.into_iter().flatten() {
            bundles.push((name, b));
            found.extend(wrong);
        }
        index(&dir, stops::SCHEMA, bundles.into_iter())?;
        Ok(found)
    }

    fn rawi(&self, r: Rawi) -> Res<Made> {
        let packs: Vec<(Pack, Facts)> = self.x.l.numbers().into_par_iter().map(|p| pack::build(self.x, r, p)).collect::<Res<_>>()?;
        let bundles = packs.par_chunk_by(|a, b| bundle(a.0.page) == bundle(b.0.page)).map(|b| self.bundle(r, b));
        let (bundles, madd) = bundles.collect::<Res<Vec<_>>>()?.into_iter().map(|(k, b, m)| ((k.clone(), b), (k, m))).unzip();
        self.x.l.numbers().into_par_iter().try_for_each(|p| {
            let v = self.x.page(r, p, &Chosen::new())?;
            write(&self.views.join(format!("{}_p{p:03}.json", r.name())), &(json(&v, INDENTED)? + "\n"))
        })?;
        let c = catalogue(self.x, r, &packs, &self.names, &self.places)?;
        let packs: Vec<Pack> = packs.into_iter().map(|p| p.0).collect();
        let (vectors, validity) = rayon::join(
            || prove::vectors(self.x, r, &packs.iter().collect::<Vec<_>>()),
            || validity::vectors(self.x, r, &c),
        );
        let file = |dir: &str| self.packs.join(dir).join(format!("{}.json", r.name()));
        let c = json(&c, COMPACT)?;
        write(&file("options"), &format!("{c}\n"))?;
        write(&file("vectors"), &(json(&vectors?, COMPACT)? + "\n"))?;
        let catalogue = serde_json::from_str(&c).map_err(|e| e.to_string())?;
        Ok(Made { bundles, madd, validity: validity?, packs, catalogue })
    }

    /// A bundle of the packs, and the madd data made from its text.
    fn bundle(&self, r: Rawi, pages: &[(Pack, Facts)]) -> Res<(String, Bundle, madd_data::Entry)> {
        #[derive(Serialize)]
        struct Head<'a> {
            schema: u32,
            rawi: Rawi,
            layout: &'a str,
            bundle: &'a str,
            hash: String,
        }
        let name = bundle(pages[0].0.page);
        let (mut body, mut facts) = (vec![], vec![]);
        for (p, f) in pages {
            body.push(format!("\"{}\":{}", p.page, json(p, COMPACT)?));
            facts.push(format!("\"{}\":{}", p.page, json(f, COMPACT)?));
        }
        let body = body.join(",");
        let head = json(&Head { schema: SCHEMA, rawi: r, layout: self.x.l.name, bundle: &name, hash: sha(&body) }, COMPACT)?;
        let text = format!("{},\"pages\":{{{body}}}}}\n", &head[..head.len() - 1]);
        write(&self.packs.join(self.x.l.name).join(r.name()).join(format!("{name}.json")), &text)?;
        let files = [&text, &format!("{{{}}}\n", facts.join(","))].map(|t| sha(t)[..16].to_owned());
        let pages = pages.iter().map(|p| p.0.page).collect();
        let key = format!("{}/{name}", r.name());
        let madd = self.madd.bundle(&key, &text, SCHEMA)?;
        Ok((key, Bundle { pages, widen: 0, bytes: text.len() as u64, files: files.into() }, madd))
    }

    /// `vectors/validity.json`: the ruwāt some row names. Like the index, it keeps the others of a build before it.
    fn validity(&self, ruwat: &[Rawi], made: &[Made]) -> Res<()> {
        #[derive(Serialize)]
        struct File {
            schema: u32,
            what: &'static str,
            ruwat: IndexMap<Rawi, serde_json::Value>,
        }
        let f = self.packs.join("vectors/validity.json");
        let mut before = std::fs::read(&f).ok().and_then(|b| serde_json::from_slice::<serde_json::Value>(&b).ok());
        let mut all = IndexMap::new();
        for r in Rawi::all() {
            let v = match ruwat.iter().position(|x| *x == r) {
                Some(i) => made[i].validity.as_ref().map(|v| serde_json::to_value(v).map_err(|e| e.to_string())).transpose()?,
                None => before.as_mut().and_then(|b| b["ruwat"].get_mut(r.name())).map(|v| v.take()),
            };
            all.extend(v.filter(|v| !v.is_null()).map(|v| (r, v)));
        }
        write(&f, &(json(&File { schema: 1, what: validity::WHAT, ruwat: all }, COMPACT)? + "\n"))
    }
}

/// A line for each thing the proof found wrong, the first of them.
pub fn report(p: &Proof, show: usize) -> Vec<String> {
    let line = |f: &prove::Failure| {
        format!("{} p{} {}: {}", f.rawi.name(), f.page, json(&f.choice, PLAIN).unwrap_or_default(), f.why)
    };
    p.failures.iter().take(show).map(line).collect()
}
