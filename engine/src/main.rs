//! `mushaf`: the engine at a terminal. `mushaf help` says what it does.
use mushaf_engine::api::Mushaf;
use mushaf_engine::audit::{self, Fault};
use mushaf_engine::build::{self, Build, Found};
use mushaf_engine::data::{self, Res};
use mushaf_engine::engine::Engine;
use mushaf_engine::layout::{LAYOUTS, Layout};
use mushaf_engine::madd_data::MaddData;
use mushaf_engine::page::Render;
use mushaf_engine::rawi::Rawi;
use mushaf_engine::recorded::{self, Now, Record, Row};
use mushaf_engine::shahid::Shawahid;
use mushaf_engine::span::{Chosen, Ref};
use mushaf_engine::tell;
use mushaf_engine::validate::{self, Dirs, Words};
use std::collections::BTreeSet;
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::time::Instant;

const HELP: &str = "\
./mushaf record check [RAWI …] [--surah 2,18-20] [--show N]   every reading against tests/recorded/model.json
    --audit: and ./mushaf audit, of one reading of the rows (exit 1: the record, 3: the audit, 4: both)
./mushaf record take  [RAWI …] [--surah …] [--accept]         the record written again; --accept: also where a reading moved
./mushaf audit [RAWI …] [--surah 2,18-20] [--show N]
    every word's text, rule lines and choices held against each other; the contradictions known are in data/audit_open.yaml
    (the order of marks and the signs of a letter are held only where every rāwī and sūrah is read)
./mushaf build [RAWI …] [--out build] [--stop-pages N] [--layout NAME]…
    the packs, options, vectors, page views, stops and madd data of each layout, and their proof: madinah15's in build/,
    another's in build/NAME/; no --layout: every layout
./mushaf madd check [RAWI …] [--out build] [--layout NAME]…   the madd data of a build held to its packs, every page placed again
./mushaf page RAWI PAGE [KEY=VALUE …] [--layout madinah15]    a page's view
./mushaf read RAWI REF [KEY=VALUE …]                          the words of a passage, such as 2:255 or 18
./mushaf who REF [--json]                                     how each of the twenty reads a word (2:6:5) or an āyah (2:6)
./mushaf explain RAWI REF [KEY=VALUE …] [--json]              why he reads it so: rules, pages, verses, choices, stops
./mushaf export RAWI [KEY=VALUE …] [--out FILE]               his whole reading, a JSON line a word, in build/export/
    (the shapes of these three: docs/api.md)
./mushaf check                                                what is wrong in data/statements and data/relations

--root DIR      the repository (default: here or above)
--sources DIR   the folder of the spine and the fonts (default: ROOT/sources)";

/// The words of the command and its options.
struct Args {
    words: Vec<String>,
    options: Vec<(String, String)>,
}
/// The options that stand alone.
const ALONE: [&str; 3] = ["accept", "audit", "json"];

impl Args {
    fn parse(all: impl Iterator<Item = String>) -> Res<Args> {
        let (mut words, mut options, mut all) = (vec![], vec![], all);
        while let Some(a) = all.next() {
            let Some(o) = a.strip_prefix("--") else {
                words.push(a);
                continue;
            };
            let (name, value) = match o.split_once('=') {
                Some((n, v)) => (n, v.to_owned()),
                None if ALONE.contains(&o) => (o, String::new()),
                None => (o, all.next().ok_or_else(|| format!("--{o} needs a value"))?),
            };
            options.push((name.to_owned(), value));
        }
        Ok(Args { words, options })
    }
    fn take(&mut self, name: &str) -> Option<String> {
        let i = self.options.iter().position(|o| o.0 == name)?;
        Some(self.options.remove(i).1)
    }
    /// An option nobody took is one this command does not have.
    fn done(&self) -> Res<()> {
        self.options.first().map_or(Ok(()), |o| Err(format!("no option --{} here\n\n{HELP}", o.0)))
    }
}

struct Place {
    root: PathBuf,
    sources: PathBuf,
}
impl Place {
    fn of(a: &mut Args) -> Res<Place> {
        let root = match a.take("root") {
            Some(r) => r.into(),
            None => {
                let here = std::env::current_dir().map_err(|e| e.to_string())?;
                let up = here.ancestors().find(|d| d.join("data/statements").is_dir());
                up.ok_or("not in the repository: give --root")?.to_owned()
            }
        };
        let sources = a.take("sources").map_or_else(|| root.join("sources"), PathBuf::from);
        Ok(Place { root, sources })
    }
    fn spine(&self) -> PathBuf {
        self.sources.join("spine/hafs.jsonl")
    }
    fn mushaf(&self) -> Res<Mushaf> {
        Mushaf::load(&self.root, &self.spine())
    }
    fn render(&self, m: Mushaf, layout: &str) -> Res<Render> {
        let l = Layout::load(&self.root, &self.sources, m.e, layout)?;
        Ok(Render { m, l })
    }
}

fn rawi(s: &str) -> Res<Rawi> {
    Rawi::parse(s).ok_or_else(|| format!("no rāwī {s}: {}", Rawi::all().map(Rawi::name).collect::<Vec<_>>().join(" ")))
}
fn choice(ws: &[String]) -> Res<Chosen> {
    let pair = |w: &String| w.split_once('=').map(|(k, v)| (k.to_owned(), v.to_owned())).ok_or_else(|| format!("{w}: not KEY=VALUE"));
    ws.iter().map(pair).collect()
}
/// "2,18-20"
fn numbers(s: &str) -> Res<Vec<u32>> {
    let bad = || format!("{s}: not numbers such as 2,18-20");
    let n = |x: &str| x.trim().parse::<u32>().map_err(|_| bad());
    let parts = s.split(',').map(|p| match p.split_once('-') {
        Some((a, b)) => Ok((n(a)?..=n(b)?).collect::<Vec<_>>()),
        None => Ok(vec![n(p)?]),
    });
    Ok(parts.collect::<Res<Vec<_>>>()?.concat())
}

/// The exit status where the audit is wrong, and where the record is too (1: something is; 2: the command could not run).
const AUDIT: u8 = 3;
const BOTH: u8 = 4;

/// Whether what a command holds is right, as the exit status.
fn status(right: bool) -> ExitCode {
    if right { ExitCode::SUCCESS } else { ExitCode::FAILURE }
}

fn main() -> ExitCode {
    let run = Args::parse(std::env::args().skip(1)).and_then(|mut a| {
        let place = Place::of(&mut a);
        let words: Vec<String> = a.words.clone();
        match words.iter().map(|w| w.as_str()).collect::<Vec<_>>().as_slice() {
            ["record", what @ ("check" | "take"), ruwat @ ..] => return record(&mut a, &place?, *what == "take", ruwat),
            ["audit", ruwat @ ..] => audit(&mut a, &place?, ruwat),
            ["build", ruwat @ ..] => build(&mut a, &place?, ruwat),
            ["madd", "check", ruwat @ ..] => madd(&mut a, &place?, ruwat),
            ["page", r, page, ..] => {
                let layout = a.take("layout").unwrap_or_else(|| LAYOUTS[0].into());
                a.done()?;
                let n = page.parse().map_err(|_| format!("{page}: not a page"))?;
                let place = place?;
                let v = place.render(place.mushaf()?, &layout)?.page(rawi(r)?, n, &choice(&words[3..])?)?;
                print(&v)
            }
            ["read", r, at, ..] => {
                a.done()?;
                let m = place?.mushaf()?;
                print(&m.read(rawi(r)?, Ref::parse(at)?, None, &choice(&words[3..])?, true)?)
            }
            ["who", at] => {
                let json = a.take("json").is_some();
                a.done()?;
                let m = place?.mushaf()?;
                let words = tell::who(&m, tell::Place::parse(&m, at)?)?;
                if json { print(&words) } else { say(&tell::who_text(&words)) }
            }
            ["explain", r, at, ..] => {
                let json = a.take("json").is_some();
                a.done()?;
                let (r, choice, place) = (rawi(r)?, choice(&words[3..])?, place?);
                let (m, sh) = (place.mushaf()?, Shawahid::load(&place.root.join("data/shawahid"))?);
                let x = tell::explain(&m, &sh, r, tell::Place::parse(&m, at)?, &choice)?;
                if json { print(&x) } else { say(&tell::explain_text(&x)) }
            }
            ["export", r, ..] => export(&mut a, &place?, rawi(r)?, &choice(&words[2..])?),
            ["check"] => {
                a.done()?;
                check(&place?)
            }
            [] | ["help"] => {
                println!("{HELP}");
                Ok(true)
            }
            _ => Err(format!("no such command\n\n{HELP}")),
        }
        .map(status)
    });
    run.unwrap_or_else(|e| {
        eprintln!("{e}");
        ExitCode::from(2)
    })
}

fn print(v: &impl serde::Serialize) -> Res<bool> {
    println!("{}", serde_json::to_string_pretty(v).map_err(|e| e.to_string())?);
    Ok(true)
}

fn say(text: &str) -> Res<bool> {
    print!("{text}");
    Ok(true)
}

fn export(a: &mut Args, place: &Place, r: Rawi, choice: &Chosen) -> Res<bool> {
    let out = a.take("out").map(PathBuf::from);
    a.take("json"); // (it is JSON whether or not it is asked for)
    a.done()?;
    let out = out.unwrap_or_else(|| place.root.join("build/export").join(tell::export_name(r, choice)));
    tell::may_write(&place.root, &out)?;
    let m = place.mushaf()?;
    let t = Instant::now();
    let text = tell::export(&m, r, choice)?;
    data::write(&out, &text)?;
    println!("{}: {} words, {:.1} MB, in {:.1} s", out.display(), text.lines().count(), text.len() as f64 / 1e6, t.elapsed().as_secs_f64());
    Ok(true)
}

fn check(place: &Place) -> Res<bool> {
    let spine = place.spine();
    let bad = validate::problems(Words::load(&place.root, &spine).as_ref(), &place.root, &spine, &Dirs::default());
    bad.iter().for_each(|m| println!("{m}"));
    println!("data/statements, data/relations: {} problems", bad.len());
    Ok(bad.is_empty())
}

/// `--out` and each `--layout`: the folder of the build, and the layouts, every one where none is named.
fn built(a: &mut Args, place: &Place) -> (PathBuf, Vec<String>) {
    let out = a.take("out").map_or_else(|| place.root.join("build"), PathBuf::from);
    let mut layouts: Vec<String> = std::iter::from_fn(|| a.take("layout")).collect();
    if layouts.is_empty() {
        layouts = LAYOUTS.map(str::to_owned).into();
    }
    (out, layouts)
}
/// A layout's folder in a build: the build's own for the first.
fn folder(out: &Path, layout: &str) -> PathBuf {
    if layout == LAYOUTS[0] { out.to_owned() } else { out.join(layout) }
}
/// What was found wrong with the madd data, and that nothing was.
fn madd_report((bad, pages): (Vec<String>, usize)) -> bool {
    println!("madd: {pages} pages placed again, {} problems", bad.len());
    bad.iter().take(40).for_each(|l| println!("  {l}"));
    bad.is_empty()
}

fn madd(a: &mut Args, place: &Place, ruwat: &[&str]) -> Res<bool> {
    let (out, layouts) = built(a, place);
    a.done()?;
    if let Some(l) = layouts.iter().find(|l| !LAYOUTS.contains(&l.as_str())) {
        return Err(format!("no layout {l}: {}", LAYOUTS.join(" ")));
    }
    let named: Vec<Rawi> = ruwat.iter().map(|r| rawi(r)).collect::<Res<_>>()?;
    let mut right = true;
    for l in &layouts {
        let dir = folder(&out, l);
        let data = MaddData::new(&place.root, &dir.join("pack"), Some(&dir.join("stop")), &dir.join("madd_data"), l)?;
        // (some ruwāt named: the index may list whichever the packs have)
        let (ruwat, all) = if named.is_empty() { (Rawi::all().collect(), Rawi::all().collect()) } else { (named.clone(), data.packed()?) };
        print!("{l}: ");
        right &= madd_report(data.problems(&ruwat, &all)?);
    }
    Ok(right)
}

fn build(a: &mut Args, place: &Place, ruwat: &[&str]) -> Res<bool> {
    let (out, layouts) = built(a, place);
    let deep = a.take("stop-pages").map_or(Ok(build::STOP_PAGES), |n| n.parse().map_err(|_| format!("--stop-pages {n}")))?;
    a.done()?;
    let ruwat: Vec<Rawi> = if ruwat.is_empty() { Rawi::all().collect() } else { ruwat.iter().map(|r| rawi(r)).collect::<Res<_>>()? };
    let e = place.mushaf()?.e;
    // (every layout read before one is built)
    let all = layouts.iter().map(|l| place.render(Mushaf::new(e), l)).collect::<Res<Vec<_>>>()?;
    let t = Instant::now();
    let builds = all.iter().map(|x| Build::new(x, &place.root, &folder(&out, x.l.name))).collect::<Res<Vec<_>>>()?;
    let mut right = true;
    for (x, Found { proof, stops, madd }) in all.iter().zip(build::run(&builds, &ruwat, deep)?) {
        println!("{}: {} ruwāt, {} pages each", x.l.name, ruwat.len(), x.l.numbers().count());
        println!("proof: {} readings and row combinations compared, {} refused by both, {} wrong", proof.cases, proof.refused, proof.failures.len());
        build::report(&proof, 20).iter().for_each(|l| println!("  {l}"));
        println!("stops: {deep} pages of each rāwī read again from whole passages, {} faults", stops.len());
        stops.iter().take(20).for_each(|l| println!("  {l}"));
        right &= madd_report(madd) && proof.failures.is_empty() && stops.is_empty();
    }
    println!("built in {:.0} s", t.elapsed().as_secs_f64());
    Ok(right)
}

fn record(a: &mut Args, place: &Place, take: bool, ruwat: &[&str]) -> Res<ExitCode> {
    let surahs = a.take("surah").map(|s| numbers(&s)).transpose()?.unwrap_or_default();
    let show = if take { None } else { shown(a)? };
    let audited = !take && a.take("audit").is_some();
    let accept = take && a.take("accept").is_some();
    a.done()?;
    let t = Instant::now();
    let ruwat: Vec<Rawi> = ruwat.iter().map(|r| rawi(r)).collect::<Res<_>>()?;
    let rows = recorded::rows(&ruwat, &surahs);
    let left: Vec<&str> = Rawi::all().filter(|r| r.experimental() && (ruwat.is_empty() || ruwat.contains(r))).map(Rawi::name).collect();
    if !left.is_empty() {
        println!("not in the record, being experimental: {}", left.join(", "));
    }
    let (file, kept) = recorded::files(&place.root);
    let mut rec = Record::load(file, kept)?;
    let m = place.mushaf()?;
    let (now, found): (Vec<Now>, Option<Vec<_>>) = if audited {
        let (now, found) = rec.read_audited(m.e, &rows)?.into_iter().unzip();
        (now, Some(found))
    } else {
        (rec.read(m.e, &rows, false)?, None)
    };
    let moved: Vec<&Now> = now.iter().filter(|n| !n.as_recorded()).collect();
    for n in &moved {
        report(n, show.unwrap_or(15));
    }
    println!("{} rows read, {} not as recorded, in {:.0} s", now.len(), moved.len(), t.elapsed().as_secs_f64());
    if !take {
        let mut whole = true;
        if ruwat.is_empty() && surahs.is_empty() {
            whole = covered(m.e, &now);
        }
        let right = moved.is_empty() && whole;
        let Some(found) = found else { return Ok(status(right)) };
        // (what keeps the audit from its verdict is said as its failure: the record has given its own)
        let rows: Vec<_> = now.iter().map(|n| n.row).collect();
        let said = found.into_iter().collect::<Res<Vec<_>>>().and_then(|f| verdict(place, m.e, &rows, &audit::together(&rows, f.into_iter()), show, t));
        let sound = said.unwrap_or_else(|e| {
            println!("not audited: {e}");
            false
        });
        return Ok(match (right, sound) {
            (_, true) => status(right),
            (true, false) => ExitCode::from(AUDIT),
            (false, false) => ExitCode::from(BOTH),
        });
    }
    if moved.iter().any(|n| n.moved.is_some()) && !accept {
        println!("nothing written: `./mushaf record take --accept` records the readings as they are now");
        return Ok(status(false));
    }
    rec.read(m.e, &now.iter().map(|n| n.row).collect::<Vec<_>>(), true)?;
    println!("recorded: {} rows in all", rec.take(&now)?);
    Ok(status(true))
}

/// `--show N`
fn shown(a: &mut Args) -> Res<Option<usize>> {
    a.take("show").map(|n| n.parse().map_err(|_| format!("--show {n}"))).transpose()
}

/// What the engine says of a word against itself: exit 1 where it contradicts itself in a way the register does not have, or
/// no longer does in one it has.
fn audit(a: &mut Args, place: &Place, ruwat: &[&str]) -> Res<bool> {
    let surahs = a.take("surah").map(|s| numbers(&s)).transpose()?.unwrap_or_default();
    let show = shown(a)?;
    a.done()?;
    let t = Instant::now();
    let ruwat: Vec<Rawi> = ruwat.iter().map(|r| rawi(r)).collect::<Res<_>>()?;
    let rows = recorded::rows(&ruwat, &surahs);
    let m = place.mushaf()?;
    verdict(place, m.e, &rows, &audit::find(m.e, &rows)?, show, t)
}

/// What was found in the rows, held to the register and printed; `t`: when the reading began.
fn verdict(place: &Place, e: &Engine, rows: &[Row], found: &[(Rawi, Fault)], show: Option<usize>, t: Instant) -> Res<bool> {
    let show = show.unwrap_or(200);
    let v = audit::Register::load(&place.root.join("data/audit_open.yaml"), e)?.verdict(rows, found);
    v.new.iter().take(show).for_each(|l| println!("{l}"));
    if v.new.len() > show {
        println!("and {} more (--show N)", v.new.len() - show);
    }
    v.stale.iter().for_each(|l| println!("in data/audit_open.yaml, and no longer so: {l}"));
    let (new, stale, s) = (v.new.len(), v.stale.len(), t.elapsed().as_secs_f64());
    println!("{} rows audited: {new} contradictions not known, {stale} known no longer found, {} known, in {s:.0} s", rows.len(), v.known);
    Ok(new == 0 && stale == 0)
}

fn report(n: &Now, show: usize) {
    let name = format!("{} {}", n.row.0.name(), n.row.1);
    let Some(moved) = &n.moved else { return println!("{name}: not in the record") };
    println!("{name}: {} moved", moved.join(", "));
    match &n.words {
        None => println!("    (the recorded reading is not kept here, so the words are not named: `./mushaf record take` keeps it)"),
        Some(w) => {
            w.iter().take(show).for_each(|w| println!("    {w}"));
            if w.len() > show {
                println!("    and {} more (--show N)", w.len() - show);
            }
        }
    }
}

/// Every key is a rule of some row, but those said not to be.
fn covered(e: &Engine, now: &[Now]) -> bool {
    let has: BTreeSet<&str> = now.iter().flat_map(|n| n.keys.iter().map(|k| k.as_str())).collect();
    let of = |recorded: bool| {
        e.st.keys.keys().filter(move |k| k.stated().recorded == recorded).map(|k| k.name())
    };
    let bare: Vec<&str> = of(true).filter(|k| !has.contains(k)).collect();
    if !bare.is_empty() {
        println!("no row of the record has a rule of: {}", bare.join(", "));
    }
    let held: Vec<&str> = of(false).filter(|k| has.contains(k)).collect();
    if !held.is_empty() {
        println!("said not to be recorded, and a row has a rule of: {}", held.join(", "));
    }
    bare.is_empty() && held.is_empty()
}
