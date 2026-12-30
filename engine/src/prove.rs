//! The proof of the packs: a page under a random choice, as the pack resolves it and as the engine reads it; the rows a page
//! is judged by against the relations; and the cases every other client of the packs is tested with.
use crate::canonical;
use crate::data::Res;
use crate::page::{Render, View};
use crate::pack::{Judge, Kind, Pack, Refused, SCHEMA, avail, product};
use crate::random::Random;
use crate::rawi::Rawi;
use crate::relations::{FarshRead, Offered, Scope, Selection, farsh_key};
use crate::rules::waqf::Combo;
use crate::slot::Slot;
use crate::span::Chosen;
use crate::statements::ChoiceKey;
use crate::vocab::{Val, Vals};
use foldhash::HashSet;
use serde::Serialize;
use sha2::{Digest, Sha256};

/// What the engine says of a combination that may not be read.
pub const REFUSED: &str = "taḥrīr";

/// A choice over the options a reader can switch, each switched with this probability to another value.
pub fn random_choice(p: &Pack, rng: &mut Random, switched: f64) -> Chosen {
    let mut out = Chosen::new();
    for k in p.keys.iter().filter(|k| k.1.len() > 1 && !p.tied.contains_key(&k.0)) {
        if rng.chance(switched) {
            out.insert(k.0.clone(), rng.choice(&k.1[1..]).clone());
        }
    }
    out
}

/// One comparison.
pub enum Case {
    Same,
    /// Both refuse the choice.
    Refused,
    Failed(String),
}

/// The pack against the engine under a choice.
pub fn case(x: &Render, p: &Pack, judge: &Judge, choice: &Chosen) -> Res<Case> {
    let engine = x.page(p.rawi, p.page, choice);
    let pack = p.resolve_with(choice, judge);
    let same = |a: &View<u32>, b: &View<u32>, choice: bool| {
        a.lines == b.lines && a.rules == b.rules && a.notes == b.notes && a.at == b.at && (!choice || a.choice == b.choice)
    };
    let refused = |e: &String, r: &Refused| e.contains(REFUSED) == matches!(r, Refused::Disallowed(_));
    match (&engine, &pack) {
        (Ok(a), Ok(b)) if same(a, b, true) => return Ok(Case::Same),
        (Err(a), Err(b)) if refused(a, b) => return Ok(Case::Refused),
        _ => {}
    }
    // where the choice joins the page's last word to the next sūrah, the engine has no stop there and none of its options
    if engine.is_ok() != pack.is_ok()
        && let Some(has) = without_stop(x, p, choice)?
    {
        let kept = |k: &str| has.contains(k) || k.starts_with("bayn_") || k.starts_with("farsh:");
        let kept: Chosen = choice.iter().filter(|(k, _)| kept(k)).map(|(k, v)| (k.clone(), v.clone())).collect();
        let rows = p.constraints.iter().filter(|c| c.cats.iter().all(|k| has.contains(k)));
        let (a, b) = (x.page(p.rawi, p.page, &kept), p.resolve_with(choice, &Judge::new(&p.keys, &p.as_base, rows)));
        match (&a, &b) {
            (Ok(a), Ok(b)) if same(a, b, false) => return Ok(Case::Same),
            (Err(a), Err(b)) if refused(a, b) => return Ok(Case::Refused),
            _ => {}
        }
    }
    // a joined passage has options of the āyah before the page, and with them a row may bind another option than on the page
    // alone; the pack judges the page by its own
    if let (Ok(_), Err(Refused::Disallowed(_))) = (&engine, &pack) {
        let alone: Chosen = choice.iter().filter(|(k, _)| !k.starts_with("bayn_")).map(|(k, v)| (k.clone(), v.clone())).collect();
        if alone.len() < choice.len() && x.page(p.rawi, p.page, &alone).is_err_and(|e| e.contains(REFUSED)) {
            return Ok(Case::Refused);
        }
    }
    if let Ok(b) = &pack
        && engine.as_ref().map_or_else(|e| e.contains(REFUSED), |_| true)
    {
        for more in context(x, p, choice)? {
            if let Ok(a) = x.page(p.rawi, p.page, &more)
                && same(&a, b, false)
            {
                return Ok(Case::Same);
            }
        }
    }
    Ok(Case::Failed(match (engine, pack) {
        (Ok(a), Ok(b)) => {
            let slots: Vec<_> = a.words().zip(b.words()).filter(|(a, b)| a != b).map(|(a, _)| a.slot.to_string()).take(5).collect();
            format!("they differ at {}", if slots.is_empty() { "the rules alone".into() } else { slots.join(", ") })
        }
        (Ok(_), Err(e)) => format!("the engine reads it; the pack: {e:?}"),
        (Err(e), Ok(_)) => format!("the pack reads it; the engine: {e}"),
        (Err(a), Err(b)) => format!("the engine: {a}; the pack: {b:?}"),
    }))
}

/// The choice with each combination of values of the options that only the āyah joined to the page has, of those that rows
/// name or that an option of the page follows.
fn context(x: &Render, p: &Pack, choice: &Chosen) -> Res<Vec<Chosen>> {
    let read = x.read_of(p.rawi, x.l.page(p.page)?, choice)?;
    let c = x.m.e.choices(p.rawi, read.at, read.stop, choice, false)?;
    let named: HashSet<ChoiceKey> = x.m.e.relations.rows(p.rawi).flat_map(|r| r.reads()).collect();
    let named = |k: &ChoiceKey| named.contains(k) || c.tied.values().any(|q| q == k);
    let new = |k: &ChoiceKey| named(k) && !c.tied.contains_key(k) && p.keys.iter().all(|x| x.0 != k.to_string());
    let more: Vec<(String, &Vec<_>)> = c.avail.iter().filter(|(k, _)| new(k)).map(|(k, w)| (k.to_string(), &**w)).collect();
    let with = |ix: Vec<usize>| {
        let mut out = choice.clone();
        out.extend(more.iter().zip(ix).map(|((k, w), i)| (k.clone(), w[i].0.clone())));
        out
    };
    Ok(product(&more.iter().map(|k| k.1.len()).collect::<Vec<_>>()).skip(1).map(with).collect())
}

fn without_stop(x: &Render, p: &Pack, choice: &Chosen) -> Res<Option<HashSet<String>>> {
    let rows = x.l.page(p.page)?;
    let read = x.read_of(p.rawi, rows, choice)?;
    if read.stop == x.read_of(p.rawi, rows, &Chosen::new())?.stop {
        return Ok(None);
    }
    let joins: Chosen = choice.iter().filter(|(k, _)| k.starts_with("bayn_")).map(|(k, v)| (k.clone(), v.clone())).collect();
    let c = x.m.e.choices(p.rawi, read.at, read.stop, &joins, false)?;
    Ok(Some(avail(&c, &HashSet::default()).keys.keys().map(|k| k.to_string()).collect()))
}

/// What was compared, and what failed.
#[derive(Clone, Debug, Default, Serialize)]
pub struct Proof {
    pub cases: usize,
    pub refused: usize,
    pub failures: Vec<Failure>,
}
#[derive(Clone, Debug, Serialize)]
pub struct Failure {
    pub rawi: Rawi,
    pub page: u32,
    pub choice: Chosen,
    pub why: String,
}
impl Proof {
    pub fn and(mut self, o: Proof) -> Proof {
        self.cases += o.cases;
        self.refused += o.refused;
        self.failures.extend(o.failures);
        self
    }
}

/// So many random choices of a page that may be read, and those met on the way that may not.
pub fn page(x: &Render, p: &Pack, draws: usize, rng: &mut Random) -> Res<Proof> {
    let judge = p.judge();
    let mut out = Proof::default();
    for _ in 0..draws * 5 {
        if out.cases == draws {
            break;
        }
        let choice = random_choice(p, rng, 0.6);
        match case(x, p, &judge, &choice)? {
            Case::Same => out.cases += 1,
            Case::Refused => out.refused += 1,
            Case::Failed(why) => {
                out.cases += 1;
                out.failures.push(Failure { rawi: p.rawi, page: p.page, choice, why });
            }
        }
    }
    Ok(out)
}

/// The rows of a page against the relations, over every combination of its options where there are `limit` at most, else over
/// so many random ones.
pub fn rows(x: &Render, p: &Pack, limit: usize, samples: usize, rng: &mut Random) -> Res<Proof> {
    let mut out = Proof::default();
    let rows: Vec<_> = x.m.e.relations.rows(p.rawi).collect();
    if rows.is_empty() && p.constraints.is_empty() {
        return Ok(out);
    }
    let read = x.read_of(p.rawi, x.l.page(p.page)?, &Chosen::new())?;
    let waqf = p.keys.iter().position(|k| k.2 == Kind::Waqf);
    let c = waqf.map(|_| x.m.passage(p.rawi, read.at, read.stop, &Chosen::new(), false)).transpose()?;
    let forms: Vec<Option<&Combo>> = waqf.iter().flat_map(|w| &p.keys[*w].1)
        .map(|l| c.as_ref().and_then(|c| c.forms.iter().find(|f| f.0 == *l)).and_then(|f| f.1.combo())).collect();
    let judge = p.judge();
    // (of the farsh words, those a row names)
    let words: Vec<(usize, Slot)> =
        rows.iter().flat_map(|r| r.farsh()).filter_map(|s| Some((p.keys.iter().position(|k| k.0 == farsh_key(s))?, s))).collect();
    let judged = |i: &usize| p.keys[*i].2 != Kind::Farsh || words.iter().any(|w| w.0 == *i);
    let sw: Vec<usize> = (0..p.keys.len())
        .filter(|i| judged(i) && p.keys[*i].1.len() > 1 && !p.tied.contains_key(&p.keys[*i].0)).collect();
    let sizes: Vec<usize> = sw.iter().map(|i| p.keys[*i].1.len()).collect();
    let usul: Vec<(usize, ChoiceKey, Vec<Val>)> = p.keys.iter().enumerate().filter(|(_, k)| k.2 == Kind::Usul)
        .filter_map(|(i, k)| Some((i, ChoiceKey::parse(&k.0)?, k.1.iter().map(|v| Val::parse(v)).collect::<Option<_>>()?))).collect();
    let span = Offered(usul.iter().map(|u| (u.1, (Vals::NONE, vec![]))).collect());
    let at = |k: &String| p.keys.iter().position(|x| x.0 == *k);
    let tied: Vec<(usize, usize)> = p.tied.iter().filter_map(|(k, q)| Some((at(k)?, at(q)?))).collect();
    let every = sizes.iter().try_fold(1usize, |a, n| a.checked_mul(*n)).is_some_and(|n| n <= limit);
    let combos: Vec<Vec<usize>> = if every {
        product(&sizes).collect()
    } else {
        (0..samples).map(|_| sizes.iter().map(|n| rng.below(*n)).collect()).collect()
    };
    for combo in combos {
        let mut ix = vec![0; p.keys.len()];
        sw.iter().zip(combo).for_each(|(i, j)| ix[*i] = j);
        tied.iter().for_each(|(k, q)| ix[*k] = ix[*q]);
        let sel: Selection = usul.iter().map(|(i, k, vs)| (*k, vs[ix[*i]])).collect();
        let stop = waqf.and_then(|w| forms[ix[w]]);
        let farsh: FarshRead = words.iter().map(|(i, s)| (*s, p.keys[*i].1[ix[*i]].clone())).collect();
        let relations = rows.iter().all(|r| r.refuses(&sel, &farsh, Scope::Span, &span, stop).is_none());
        out.cases += 1;
        if relations != judge.allows(&ix) {
            let choice = (0..ix.len()).filter(judged).map(|i| (p.keys[i].0.clone(), p.keys[i].1[ix[i]].clone()));
            let why = format!("the relations {} it", if relations { "allow" } else { "refuse" });
            out.failures.push(Failure { rawi: p.rawi, page: p.page, choice: choice.collect(), why });
        }
    }
    Ok(out)
}

// --- the cases for the other clients -----------------------------------------------------------------------------------

/// The view as its digest is made: `choice` left out, the keys sorted.
pub fn canonical(v: &View<u32>) -> Res<String> {
    let bare = View { choice: None, ..v.clone() };
    canonical::json(&bare)
}
pub fn digest(v: &View<u32>) -> Res<String> {
    Ok(Sha256::digest(canonical(v)?).iter().map(|b| format!("{b:02x}")).collect())
}

#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Vectors {
    pub schema: u32,
    pub rawi: Rawi,
    pub canonical: &'static str,
    pub pack: String,
    pub cases: Vec<Vector>,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Vector {
    pub kind: &'static str,
    pub page: u32,
    pub choice: Chosen,
    pub expect: Expect,
}
#[derive(Clone, PartialEq, Debug, Serialize)]
#[serde(untagged)]
pub enum Expect {
    View {
        sha256: String,
        #[serde(skip_serializing_if = "Option::is_none")]
        view: Option<Box<View<u32>>>,
    },
    Disallowed { disallowed: Vec<String> },
    Error { error: &'static str },
}

const CANONICAL: &str = "the view without `choice`, its keys sorted by code point at every depth, no spaces, non-ASCII \
    unescaped, UTF-8; sha256 hex";
/// Cases a rāwī has, and of them the ones with the whole view.
const CASES: usize = 64;
const WHOLE: usize = 10;

struct Cases<'a> {
    x: &'a Render,
    out: Vec<(Vector, Option<View<u32>>)>,
}
impl Cases<'_> {
    /// The case, the engine agreeing.
    fn add(&mut self, kind: &'static str, p: &Pack, choice: Chosen) -> Res<()> {
        let engine = self.x.page(p.rawi, p.page, &choice);
        let differ = |why: &str| Err(format!("{} p{} {choice:?}: {why}", p.rawi.name(), p.page));
        let (expect, view) = match p.resolve(&choice) {
            Err(Refused::Disallowed(disallowed)) => match engine {
                Err(e) if e.contains(REFUSED) => (Expect::Disallowed { disallowed }, None),
                _ => return differ("the pack refuses it and the engine does not"),
            },
            Err(Refused::NoWajh(_)) => match engine {
                Err(e) if !e.contains(REFUSED) => (Expect::Error { error: "no such wajh on the page" }, None),
                _ => return differ("the pack has no such value and the engine does"),
            },
            Ok(v) if engine.as_ref() == Ok(&v) => (Expect::View { sha256: digest(&v)?, view: None }, Some(v)),
            Ok(_) => return differ("the pack's view is not the engine's"),
        };
        self.out.push((Vector { kind, page: p.page, choice, expect }, view));
        Ok(())
    }
    fn singles(&self) -> usize {
        self.out.iter().filter(|c| c.0.kind == "single").count()
    }
}

/// A rāwī's cases: the default, a value no option has, a combination that may not be read, single switches, farsh words, and
/// random choices of two options or more.
pub fn vectors(x: &Render, r: Rawi, packs: &[&Pack]) -> Res<Vectors> {
    let mut rng = Random::new(&format!("7:{}", r.name()));
    let mut c = Cases { x, out: vec![] };
    let one = |k: &str, w: &str| Chosen::from([(k.to_owned(), w.to_owned())]);
    c.add("default", packs.get(18).or(packs.last()).ok_or("a rāwī with no page")?, Chosen::new())?;
    let first = packs.iter().find_map(|p| Some((p, p.keys.iter().find(|k| k.2 == Kind::Usul && !p.tied.contains_key(&k.0))?)));
    if let Some((p, k)) = first {
        c.add("error", p, one(&k.0, "no_such_wajh"))?;
    }
    let mut switches: Vec<(&Pack, &String, &String, bool)> = vec![];
    for p in packs {
        for k in p.keys.iter().filter(|k| k.1.len() > 1 && !p.tied.contains_key(&k.0)) {
            switches.extend(k.1[1..].iter().map(|w| (*p, &k.0, w, k.2 == Kind::Farsh)));
        }
    }
    let (mut farsh, mut usul): (Vec<_>, Vec<_>) = switches.into_iter().partition(|s| s.3);
    rng.shuffle(&mut usul);
    rng.shuffle(&mut farsh);
    for p in packs.iter().filter(|p| !p.constraints.is_empty()) {
        let judge = p.judge();
        let switches = |k: &String| p.keys.iter().any(|x| x.0 == *k && x.2 == Kind::Usul && x.1.len() > 1 && !p.tied.contains_key(k));
        let hit = (0..200).find_map(|_| {
            let mut choice = random_choice(p, &mut rng, 0.8);
            choice.retain(|k, _| !k.starts_with("farsh:") && k != "waqf");
            let ix = p.indices(&choice, &judge).ok()?;
            (!judge.allows(&ix) && choice.keys().any(switches)).then_some(choice)
        });
        if let Some(choice) = hit {
            c.add("disallowed", p, choice)?;
            break;
        }
    }
    for (p, k, w, _) in farsh.iter().take(12) {
        c.add("farsh", p, one(k, w))?;
    }
    for (p, k, w, _) in &usul {
        if c.singles() >= 20 {
            break;
        }
        c.add("single", p, one(k, w))?;
    }
    for _ in 0..400 {
        if c.out.len() >= CASES {
            break;
        }
        let p = *rng.choice(packs);
        let choice = random_choice(p, &mut rng, 0.6);
        if choice.len() >= 2 && !matches!(p.resolve(&choice), Err(Refused::Disallowed(_))) {
            c.add("multi", p, choice)?;
        }
    }
    // (a rāwī with few options: more single switches, on other pages)
    for (p, k, w, _) in usul.iter().skip(20) {
        if c.out.len() >= CASES {
            break;
        }
        c.add("single", p, one(k, w))?;
    }

    let kinds = ["default", "farsh", "multi", "single"];
    let mut whole: Vec<usize> = (0..c.out.len()).filter(|i| c.out[*i].1.is_some()).collect();
    whole.sort_by_key(|i| kinds.iter().position(|k| *k == c.out[*i].0.kind));
    for i in whole.into_iter().take(WHOLE) {
        let (case, v) = &mut c.out[i];
        if let (Expect::View { view, .. }, Some(v)) = (&mut case.expect, v.take()) {
            *view = Some(Box::new(v));
        }
    }
    let cases = c.out.into_iter().map(|c| c.0).collect();
    Ok(Vectors { schema: SCHEMA, rawi: r, canonical: CANONICAL, pack: format!("{}/{}/<bundle>.json", x.l.name, r.name()), cases })
}
