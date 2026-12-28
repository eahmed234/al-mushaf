//! Which whole readings a rāwī's rows allow, as cases for the clients that judge a choice before any page is read.
//!
//! A row's verdict hangs on its own options alone. So every selection of the options the rows name is judged, up to a number;
//! the options left out to stay under it are then tried by every selection of each row that names one; and random choices with
//! options left unset are judged at their defaults.
use crate::catalogue::{Catalogue, Entry, Sort};
use crate::choices::Choices;
use crate::data::Res;
use crate::pack::product;
use crate::page::Render;
use crate::random::Random;
use crate::rawi::Rawi;
use crate::slot::Slot;
use crate::relations::{FarshRead, Implication, Offered, Scope, Selection, farsh_key};
use crate::span::Chosen;
use crate::statements::ChoiceKey;
use crate::vocab::Val;
use crate::ways::{Over, Ways};
use indexmap::{IndexMap, IndexSet};
use serde::Serialize;
use std::sync::Arc;

/// The most selections run through one by one.
const FULL: usize = 100_000;
/// Every how many selections the refusing rows are named.
const SAMPLE: usize = 31;
const PARTIAL: usize = 2000;

/// What the file says of itself.
pub const WHAT: &str = "Every selection of `keys` (the last key varies fastest) and, where the rāwī has a row on the stop, every stop \
    label (unset first, then each label of the catalogue's `waqf` key; it varies fastest of all): the whole \
    reading's verdict (`judge`, from `Relations.check` alone). `keys`: the `named_keys`, less those `left` out so \
    that at most `cap` selections remain (`split_keys`). `refused`: \"0\"/\"1\" per selection; `rows`: the refusing \
    rows' ids of every `sample`-th selection. `partial`: choices with their rows, the keys not set read at their \
    defaults: `partial` random ones over all the named keys (seeded by the rāwī), each key unset half the time, then \
    every selection of the keys of each row that names a key left out (`left_choices`). None for a rāwī no enforced \
    implication names.";

/// An option and its values.
type Named = (String, Vec<String>);

#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct Validity {
    pub keys: Vec<Named>,
    pub left: Vec<Named>,
    /// The stop labels, where the rāwī has a row on the stop.
    pub waqf: Option<Vec<String>>,
    pub count: usize,
    pub refused: String,
    pub rows: IndexMap<String, Vec<String>>,
    pub sample: usize,
    pub partial: Vec<(Chosen, Vec<String>)>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub ways: Option<WaysCases>,
}

const WAYS: &str = "Choices judged by the reading's ways (the catalogue's `relations.ways`): each choice, a key not set read at \
    its default, with the keys that cannot stand together, none where one way gives all of it. The keys are those of a smallest \
    set of the options not at their default that no way gives; where each such set needs an option at its default too, a smallest \
    set of all the options; of several as small, the first by the options not at their default and then the others, each in the \
    order of `relations.ways.over`.";
/// How many choices the ways are asked of.
const CASES: usize = 2000;

/// Choices with the ways' verdict on each.
#[derive(Clone, PartialEq, Debug, Serialize)]
pub struct WaysCases {
    pub what: &'static str,
    pub cases: Vec<(Chosen, Vec<String>)>,
}

/// Seeded choices of four kinds, as many of each: all that one way gives, its defaults left out half the time; the same with up
/// to three options changed; every option at random, set half the time; three options at most.
fn ways_cases(w: &Ways) -> WaysCases {
    let mut rng = Random::new(&w.id());
    let case = |n: usize| {
        let mut c = Chosen::new();
        let mut put = |o: &Over, v: &str| o.keys().for_each(|k| drop(c.insert(k.to_owned(), v.to_owned())));
        match n % 4 {
            0 | 1 => {
                let way = rng.choice(&w.ways);
                for (o, g) in w.over.iter().zip(&way.gives) {
                    let v = rng.choice(&g.0);
                    if v != o.default() || rng.chance(0.5) {
                        put(o, v);
                    }
                }
                for _ in 0..if n % 4 == 1 { 1 + rng.below(3) } else { 0 } {
                    let o = rng.choice(&w.over);
                    put(o, rng.choice(&o.values));
                }
            }
            2 => w.over.iter().for_each(|o| {
                if rng.chance(0.5) {
                    put(o, rng.choice(&o.values))
                }
            }),
            _ => (0..1 + rng.below(3)).for_each(|_| {
                let o = rng.choice(&w.over);
                put(o, rng.choice(&o.values))
            }),
        }
        // (the keys of one option set apart, now and then)
        if n % 8 == 7
            && let Some((o, k)) = w.over.iter().find_map(|o| Some((o, o.also.first()?)))
        {
            c.insert(k.clone(), rng.choice(&o.values).clone());
        }
        let refused = w.refuses(|k| c.get(k).map(|v| v.as_str()).or_else(|| w.default_of(k)));
        (c, refused.map(|r| r.keys).unwrap_or_default())
    };
    WaysCases { what: WAYS, cases: (0..CASES).map(case).collect() }
}

/// The options of the reading that rows name, at their defaults, and what each follows.
struct Judge<'a> {
    rows: Vec<&'a Implication>,
    defaults: Vec<(ChoiceKey, String, Val)>,
    /// The farsh words rows name, each with its first reading.
    farsh: Vec<(Slot, String)>,
    tied: Vec<(ChoiceKey, String, Vec<String>)>,
    /// The rāwī's stops with more than one form.
    stops: Vec<Arc<Choices<'static>>>,
}

impl Judge<'_> {
    /// The choice made whole: an option not set takes the value of the one it follows where that is set, else its default.
    fn whole(&self, choice: &Chosen) -> Selection {
        let mut out: Selection = self.defaults.iter().map(|(k, name, d)| (*k, choice.get(name).and_then(|v| Val::parse(v)).unwrap_or(*d))).collect();
        for (k, name, parents) in &self.tied {
            if let (false, Some(v)) = (choice.contains_key(name), parents.iter().find_map(|p| choice.get(p)))
                && let (Some(v), true) = (Val::parse(v), out.contains_key(k))
            {
                out.insert(*k, v);
            }
        }
        out
    }
    /// The rows that refuse a choice, by name: those over options; and those on the stop, at every stop of the rāwī's, its
    /// form the one chosen where it has it, else the first the rows allow, else the first.
    fn refusing(&self, choice: &Chosen) -> Vec<String> {
        let all = self.whole(choice);
        let farsh: FarshRead =
            self.farsh.iter().map(|(s, d)| (*s, choice.get(&farsh_key(*s)).unwrap_or(d).clone())).collect();
        let (stop, plain): (Vec<_>, Vec<_>) = self.rows.iter().partition(|r| r.on_stop());
        let refuses = |r: &&&Implication, c| r.refuses(&all, &farsh, Scope::Reading, &Offered::default(), c).is_some();
        let mut out: IndexSet<&str> = plain.iter().filter(|r| refuses(r, None)).map(|r| r.id.as_str()).collect();
        for c in &self.stops {
            let bad = |i: usize| stop.iter().filter(move |r| refuses(r, c.forms[i].1.combo())).map(|r| r.id.as_str());
            let asked = choice.get("waqf").and_then(|l| c.forms.iter().position(|f| f.0 == *l));
            let pick = asked.or_else(|| (0..c.forms.len()).find(|i| bad(*i).next().is_none())).unwrap_or(0);
            out.extend(bad(pick));
        }
        out.sort_unstable();
        out.into_iter().map(str::to_owned).collect()
    }
}

/// None for a rāwī no row names and that has no ways.
pub fn vectors(x: &Render, r: Rawi, cat: &Catalogue) -> Res<Option<Validity>> {
    let rows: Vec<&Implication> = x.m.e.relations.rows(r).collect();
    let ways = x.m.e.ways_for(r);
    if rows.is_empty() && ways.is_none() {
        return Ok(None);
    }
    let read: IndexSet<ChoiceKey> = rows.iter().flat_map(|r| r.reads()).collect();
    let named = |k: &str| ChoiceKey::parse(k).filter(|k| read.contains(k));
    let values = |e: &Entry| e.wujuh.iter().map(|w| w.wajh.clone()).collect::<Vec<_>>();
    let usul = || cat.keys.iter().filter(|e| e.kind == Sort::Usul && named(&e.key).is_some());
    let offered = |e: &&Entry| e.tied_to.is_empty() && (e.switchable || e.wujuh_vary.iter().any(|v| v.wujuh.len() > 1));
    let words: IndexSet<Slot> = rows.iter().flat_map(|r| r.farsh()).collect();
    let farsh = || cat.keys.iter().filter(|e| e.kind == Sort::Farsh && e.slot.is_some_and(|s| words.contains(&s)));
    let mut keys: Vec<Named> = usul().chain(farsh()).filter(offered).map(|e| (e.key.clone(), values(e))).collect();
    keys.sort();

    let waqf = cat.keys.iter().find(|e| e.kind == Sort::Waqf).filter(|_| rows.iter().any(|r| r.on_stop()));
    let labels: Option<Vec<String>> = waqf.map(|e| {
        let more = e.wujuh_vary.iter().flat_map(|v| v.wujuh.clone());
        values(e).into_iter().chain(more).collect::<IndexSet<_>>().into_iter().collect()
    });
    let stops = waqf.iter().flat_map(|e| &e.stops).map(|s| {
        let read = x.read_of(r, x.l.page(s.page)?, &Chosen::new())?;
        x.m.passage(r, read.at, read.stop, &Chosen::new(), false)
    });
    let default = |e: &Entry| Some((named(&e.key)?, e.key.clone(), Val::parse(&e.wujuh.first()?.wajh)?));
    let judge = Judge {
        stops: stops.collect::<Res<_>>()?,
        defaults: usul().filter_map(default).collect(),
        farsh: farsh().filter_map(|e| Some((e.slot?, e.wujuh.first()?.wajh.clone()))).collect(),
        tied: cat.tied.iter().filter_map(|(k, p)| Some((named(k)?, k.clone(), p.iter().cloned().collect()))).collect(),
        rows,
    };

    // the options the fewest rows name are left out first, of these the last by name
    let names = |k: &str| judge.rows.iter().filter(|r| r.names(k)).count();
    let (mut full, mut left) = (keys.clone(), vec![]);
    while full.iter().map(|k| k.1.len() as f64).product::<f64>() > FULL as f64 {
        let i = (0..full.len()).max_by_key(|i| (std::cmp::Reverse(names(&full[*i].0)), full[*i].0.clone())).ok_or("no option")?;
        left.push(full.remove(i));
    }
    left.sort();

    let (mut refused, mut named_rows, mut accepted) = (String::new(), IndexMap::new(), vec![]);
    let at: Vec<Option<&String>> = std::iter::once(None).chain(labels.iter().flatten().map(Some)).collect();
    let mut n = 0;
    for ix in product(&full.iter().map(|k| k.1.len()).collect::<Vec<_>>()) {
        let sel: Chosen = full.iter().zip(&ix).map(|(k, i)| (k.0.clone(), k.1[*i].clone())).collect();
        for l in &at {
            let mut choice = sel.clone();
            choice.extend(l.map(|l| ("waqf".to_owned(), l.clone())));
            let rows = judge.refusing(&choice);
            refused.push(if rows.is_empty() { '0' } else { '1' });
            if !left.is_empty() && rows.is_empty() && l.is_none() {
                accepted.push(choice);
            }
            if n % SAMPLE == 0 {
                named_rows.insert(n.to_string(), rows);
            }
            n += 1;
        }
    }

    let mut rng = Random::new(&format!("validity:{}", r.name()));
    let mut partial = vec![];
    for _ in 0..if judge.rows.is_empty() { 0 } else { PARTIAL } {
        let mut choice = Chosen::new();
        for (k, w) in &keys {
            if rng.chance(0.5) {
                choice.insert(k.clone(), rng.choice(w).clone());
            }
        }
        if let Some(l) = labels.as_ref().filter(|l| !l.is_empty())
            && rng.chance(0.5)
        {
            choice.insert("waqf".into(), rng.choice(l).clone());
        }
        let rows = judge.refusing(&choice);
        partial.push((choice, rows));
    }
    for choice in left_choices(&left, &keys, &judge.rows, &accepted) {
        let rows = judge.refusing(&choice);
        partial.push((choice, rows));
    }
    Ok(Some(Validity { keys: full, left, waqf: labels, count: n, refused, rows: named_rows, sample: SAMPLE, partial, ways: ways.map(ways_cases) }))
}

/// For each row that names an option left out: every selection of the row's options, the others as in the first accepted
/// selection that has the row's other values. So the row alone decides.
fn left_choices(left: &[Named], keys: &[Named], rows: &[&Implication], accepted: &[Chosen]) -> Vec<Chosen> {
    let mut out = vec![];
    for row in rows {
        let names: IndexSet<String> = row.reads().map(|k| k.to_string()).chain(row.farsh().map(farsh_key)).collect();
        let own: Vec<&Named> = names.iter().filter_map(|n| keys.iter().find(|k| k.0 == *n)).collect();
        if !own.iter().any(|k| left.contains(k)) {
            continue;
        }
        for ix in product(&own.iter().map(|k| k.1.len()).collect::<Vec<_>>()) {
            let sel: Chosen = own.iter().zip(&ix).map(|(k, i)| (k.0.clone(), k.1[*i].clone())).collect();
            let fits = |a: &&Chosen| sel.iter().all(|(k, w)| a.get(k).is_none_or(|v| v == w));
            let mut choice = accepted.iter().find(fits).cloned().unwrap_or_default();
            choice.extend(sel);
            out.push(choice);
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::engine::Engine;
    use std::path::{Path, PathBuf};

    /// A client's judge is held to both verdicts: each is a quarter of the cases at least. Needs the built sources.
    #[test]
    fn the_ways_cases_have_both_verdicts() {
        let sources = std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from);
        let e = Engine::load(Path::new(".."), &sources.join("spine/hafs.jsonl")).unwrap();
        let ways = &e.ways[0];
        let cases = ways_cases(ways).cases;
        let share = |cases: &[(Chosen, Vec<String>)]| cases.iter().filter(|c| c.1.is_empty()).count() * 100 / cases.len();
        assert!((25..=75).contains(&share(&cases)), "{} in 100 stand", share(&cases));
        assert_eq!(cases, ways_cases(ways).cases, "not the same twice");
        // broken input: a way that gives everything leaves no choice refused
        let mut free = ways.clone();
        free.ways[0].gives = free.over.iter().map(|o| (o.values.clone(), vec!["rawd 1".to_owned()])).collect();
        assert_eq!(share(&ways_cases(&free).cases), 100);
    }
}
