//! What a build writes: the page packs, the catalogue of options, the cases other clients are tested with, the page views,
//! the stop data, the madd data, and the proof of all of it (docs/packs.md has the formats).
//!
//! Every file is written again each time: the whole build takes seconds, so nothing is kept between two of them.
use crate::api::{self, Place};
use crate::catalogue::catalogue;
use crate::data::Res;
use crate::labels::Labels;
use crate::madd_data::{self, MaddData};
use crate::pack::{self, At, Facts, Pack, SCHEMA, bundle};
use crate::page::{Render, View, words_of};
use crate::prove::{self, Proof};
use crate::pyjson::{self, COMPACT, INDENTED, PLAIN, Style};
use crate::pyrandom::Random;
use crate::rawi::Rawi;
use crate::slot::Slot;
use crate::stops::{self, Reads, checks};
use crate::validity::{self, Validity};
use foldhash::HashMap;
use indexmap::IndexMap;
use rayon::prelude::*;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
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
/// The bundles of the first layout whose stops are made in one run, with the other layouts' of about the same words. In a
/// longer run fewer stops are read twice, at the edges of a bundle that two runs share, and more are held.
const RUN: usize = 2;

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

/// The files of these ruwāt in every layout, and the proof of each layout's. An index keeps the other ruwāt of a build before
/// it. `stop_pages`: how many pages of each rāwī have their stops read again from whole passages.
pub fn run(layouts: &[Build], ruwat: &[Rawi], stop_pages: usize) -> Res<Vec<Found>> {
    let (mut catalogues, mut proofs, mut deep) = (vec![], vec![], vec![]);
    for b in layouts {
        let (of, proof, seed) = b.packs(ruwat)?;
        catalogues.push(of);
        proofs.push(proof);
        deep.push(b.deep(ruwat, &seed, stop_pages));
    }
    let stops = stops(layouts, ruwat, &catalogues, &deep)?;
    let of = layouts.iter().zip(proofs).zip(stops);
    of.map(|((b, proof), stops)| Ok(Found { proof, stops, madd: b.madd.problems(ruwat, &b.madd.packed()?)? })).collect()
}

/// The pages of every layout by bundle, in runs of about the same words: each a layout's place and the bundle's pages. The
/// first layout's bundles are cut into runs, and another's is in the run that has the first word of its middle page.
fn runs(layouts: &[Build]) -> Res<Vec<Vec<(usize, Vec<u32>)>>> {
    let bundles = |b: &Build| -> Vec<Vec<u32>> {
        let pages: Vec<u32> = b.x.l.numbers().collect();
        pages.chunk_by(|a, b| bundle(*a) == bundle(*b)).map(|p| p.to_vec()).collect()
    };
    let first = |b: &Build, page: u32| -> Res<Slot> {
        let word = words_of(b.x.l.page(page)?).flatten().next().copied();
        word.ok_or_else(|| format!("{}: page {page} has no word", b.x.l.name))
    };
    let Some(b) = layouts.first() else { return Ok(vec![]) };
    let mut out: Vec<Vec<_>> = bundles(b).chunks(RUN).map(|c| c.iter().map(|p| (0, p.clone())).collect()).collect();
    let from: Vec<Slot> = out.iter().map(|run: &Vec<(usize, Vec<u32>)>| first(b, run[0].1[0])).collect::<Res<_>>()?;
    for (i, b) in layouts.iter().enumerate().skip(1) {
        for p in bundles(b) {
            let word = first(b, p[p.len() / 2])?;
            out[from.partition_point(|s| *s <= word).saturating_sub(1)].push((i, p));
        }
    }
    Ok(out)
}

/// The stop data of these ruwāt in every layout, and what is wrong with each layout's. A stop does not depend on the layout,
/// and Ḥafṣ's is beside every rāwī's: each is read once for all, a run of the muṣḥaf at a time. `deep`: by layout and rāwī.
fn stops(layouts: &[Build], ruwat: &[Rawi], catalogues: &[Vec<checks::Catalogue>], deep: &[Vec<Vec<u32>>]) -> Res<Vec<Vec<String>>> {
    let of = |run: Vec<(usize, Vec<u32>)>| -> Res<Vec<(usize, String, Bundle, Vec<String>)>> {
        let (e, names) = (layouts[0].x.m.e, &layouts[0].names);
        let parts: Vec<(&Render, &[u32])> = run.iter().map(|(i, pages)| (layouts[*i].x, &pages[..])).collect();
        let hafs = Reads::new(e, Rawi::HAFS);
        let mut out = vec![];
        for (n, r) in ruwat.iter().enumerate() {
            // (on his own pages Ḥafṣ is beside himself)
            let own = if *r == Rawi::HAFS { &hafs } else { &Reads::new(e, *r) };
            for (b, (i, pages)) in stops::bundles(names, own, &hafs, &parts)?.into_iter().zip(&run) {
                let (l, p) = (&layouts[*i], &catalogues[*i][n]);
                let text = b.json()?;
                let name = format!("{}/{}", b.rawi.name(), b.bundle);
                write(&l.stops.join(l.x.l.name).join(format!("{name}.json")), &text)?;
                let views = l.views_of(&name)?;
                let found = checks::of_bundle(l.x, names, &b, p, &views, &deep[*i][n])?;
                let files = vec![sha(&text)[..16].to_owned()];
                out.push((*i, name, Bundle { pages: pages.clone(), widen: 0, bytes: text.len() as u64, files }, found));
            }
        }
        Ok(out)
    };
    let all: Vec<_> = runs(layouts)?.into_par_iter().with_max_len(1).map(of).collect::<Res<_>>()?;
    let mut found: Vec<Vec<String>> = vec![vec![]; layouts.len()];
    let mut bundles: Vec<Vec<(String, Bundle)>> = layouts.iter().map(|_| vec![]).collect();
    for (i, name, b, wrong) in all.into_iter().flatten() {
        bundles[i].push((name, b));
        found[i].extend(wrong);
    }
    for (l, bundles) in layouts.iter().zip(bundles) {
        index(&l.stops.join(l.x.l.name), stops::SCHEMA, bundles.into_iter())?;
    }
    Ok(found)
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

    /// The packs of these ruwāt and all that is made from them: each one's catalogue of options, the proof, and the seed of
    /// what is drawn.
    fn packs(&self, ruwat: &[Rawi]) -> Res<(Vec<checks::Catalogue>, Proof, String)> {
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
        Ok((made.into_iter().map(|m| m.catalogue).collect(), proof, seed))
    }

    /// The pages of a bundle of the packs, from its file: those of every rāwī in two layouts are too many to hold.
    fn views_of(&self, name: &str) -> Res<HashMap<u32, View<At>>> {
        #[derive(Deserialize)]
        struct File {
            pages: HashMap<u32, Page>,
        }
        #[derive(Deserialize)]
        struct Page {
            view: View<At>,
        }
        let f = self.packs.join(self.x.l.name).join(format!("{name}.json"));
        let at = |e: &dyn std::fmt::Display| format!("{}: {e}", f.display());
        let text = std::fs::read(&f).map_err(|e| at(&e))?;
        let file: File = serde_json::from_slice(&text).map_err(|e| at(&e))?;
        Ok(file.pages.into_iter().map(|(n, p)| (n, p.view)).collect())
    }

    /// By rāwī: the pages whose stops are read again from whole passages.
    fn deep(&self, ruwat: &[Rawi], seed: &str, n: usize) -> Vec<Vec<u32>> {
        let l = &self.x.l;
        let unsettled = UNSETTLED.map(|s| l.page_of(s));
        let settled: Vec<u32> = l.numbers().filter(|p| !unsettled.contains(&Some(*p))).collect();
        let draw = |r: &Rawi| Random::from_text(&format!("{seed}:stops:{}", r.name())).sample(&settled, n.min(settled.len()));
        ruwat.iter().map(draw).collect()
    }

    fn rawi(&self, r: Rawi) -> Res<Made> {
        let packs = self.x.l.numbers().into_par_iter().map(|p| {
            let (pack, view) = pack::build_viewed(self.x, r, p)?;
            write(&self.views.join(format!("{}_p{p:03}.json", r.name())), &(json(&view, INDENTED)? + "\n"))?;
            Ok(pack)
        });
        let packs: Vec<(Pack, Facts)> = packs.collect::<Res<_>>()?;
        let bundles = packs.par_chunk_by(|a, b| bundle(a.0.page) == bundle(b.0.page)).map(|b| self.bundle(r, b));
        let (bundles, madd) = bundles.collect::<Res<Vec<_>>>()?.into_iter().map(|(k, b, m)| ((k.clone(), b), (k, m))).unzip();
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
