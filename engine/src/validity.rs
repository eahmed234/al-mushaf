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
use crate::pyrandom::Random;
use crate::rawi::Rawi;
use crate::slot::Slot;
use crate::relations::{FarshRead, Implication, Offered, Scope, Selection, farsh_key};
use crate::span::Chosen;
use crate::statements::ChoiceKey;
use crate::vocab::Val;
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

/// None for a rāwī no row names.
pub fn vectors(x: &Render, r: Rawi, cat: &Catalogue) -> Res<Option<Validity>> {
    let rows: Vec<&Implication> = x.m.e.relations.rows(r).collect();
    if rows.is_empty() {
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

    let mut rng = Random::from_text(&format!("validity:{}", r.name()));
    let mut partial = vec![];
    for _ in 0..PARTIAL {
        let mut choice = Chosen::new();
        for (k, w) in &keys {
            if rng.random() < 0.5 {
                choice.insert(k.clone(), rng.choice(w).clone());
            }
        }
        if let Some(l) = labels.as_ref().filter(|l| !l.is_empty())
            && rng.random() < 0.5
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
    Ok(Some(Validity { keys: full, left, waqf: labels, count: n, refused, rows: named_rows, sample: SAMPLE, partial }))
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
