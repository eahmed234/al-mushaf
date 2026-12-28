//! The ways of a reading (docs/usul-model.md §5.5): the books and chains it comes through, and what each gives for the options
//! they differ on. From `data/relations/sources.yaml` alone.
//!
//! Only what each way gives is written. A choice stands where one way gives all of it, so it is held to the ways themselves
//! and never to a list of the combinations they allow: that list doubles with each option.
use crate::data::{Res, yaml};
use crate::rawi::Rawi;
use crate::relations::Refusal;
use indexmap::{IndexMap, IndexSet};
use serde::Deserialize;
use std::path::Path;

/// An option's values: a list, or with it the keys that go with the option's own.
#[derive(Clone, Debug, Deserialize)]
#[serde(untagged)]
enum Values {
    Alone(Vec<String>),
    With { values: Vec<String>, also: Vec<String> },
}
/// What a way gives for an option, with its pages; or the word `silent`.
#[derive(Clone, Debug, Deserialize)]
#[serde(untagged)]
enum Gives {
    Said { values: Vec<String>, cite: Vec<String> },
    Not(String),
}
const SILENT: &str = "silent";

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct WrittenWay {
    id: String,
    name: String,
    via: String,
    #[serde(default)]
    cite: Vec<String>,
    gives: IndexMap<String, Gives>,
}
/// The ways of a reading as the file has them.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Written {
    reading: Rawi,
    over: IndexMap<String, Values>,
    ways: Vec<WrittenWay>,
}
impl Written {
    pub fn reading(&self) -> Rawi {
        self.reading
    }
}
/// `sources.yaml` of a directory.
pub fn read(dir: &Path) -> Res<Vec<Written>> {
    Ok(yaml::<Option<Vec<Written>>>(&dir.join("sources.yaml"))?.unwrap_or_default())
}

/// An option the ways differ on.
#[derive(Clone, PartialEq, Debug)]
pub struct Over {
    pub key: String,
    /// Keys whose values are the option's too: a way that gives a value gives it for all of them.
    pub also: Vec<String>,
    /// The reading's own first.
    pub values: Vec<String>,
}
impl Over {
    pub fn keys(&self) -> impl Iterator<Item = &str> {
        std::iter::once(&self.key).chain(&self.also).map(|k| k.as_str())
    }
    pub fn default(&self) -> &str {
        &self.values[0]
    }
}
#[derive(Clone, PartialEq, Debug)]
pub struct Way {
    pub id: String,
    /// The book.
    pub name: String,
    /// The chain from the rāwī to it.
    pub via: String,
    pub cite: Vec<String>,
    /// By option: the values, and their pages. Where the way is silent, the default alone, with no page.
    pub gives: Vec<(Vec<String>, Vec<String>)>,
}
impl Way {
    pub fn silent(&self, option: usize) -> bool {
        self.gives[option].1.is_empty()
    }
}

/// The ways of one reading.
#[derive(Clone, PartialEq, Debug)]
pub struct Ways {
    pub reading: Rawi,
    pub over: Vec<Over>,
    pub ways: Vec<Way>,
}

/// A set of options.
type Set = u128;

impl Ways {
    /// `offers`: the values the reading has for a key, its own first; an error for a key it does not have. An error says
    /// everything that is wrong, a line each.
    pub fn new(w: &Written, offers: impl Fn(&str) -> Res<Vec<String>>) -> Result<Ways, Vec<String>> {
        let mut bad = vec![];
        let mut over = vec![];
        for (key, v) in &w.over {
            let (values, also) = match v {
                Values::Alone(v) => (v, vec![]),
                Values::With { values, also } => (values, also.clone()),
            };
            let mut own = vec![];
            for k in std::iter::once(key).chain(&also) {
                match offers(k) {
                    Err(e) => bad.push(format!("{k}: unknown option ({e})")),
                    Ok(has) => {
                        let (a, b): (IndexSet<_>, IndexSet<_>) = (has.iter().collect(), values.iter().collect());
                        if a != b || values.len() != b.len() {
                            bad.push(format!("{k}: the values are {values:?}, and the reading has {has:?}"));
                        } else if own.is_empty() {
                            own = has;
                        } else if own[0] != has[0] {
                            bad.push(format!("{k}: its default is not that of {key}"));
                        }
                    }
                }
            }
            over.push(Over { key: key.clone(), also, values: if own.is_empty() { values.clone() } else { own } });
        }
        if over.is_empty() || over.len() > Set::BITS as usize || over.iter().any(|o| o.values.is_empty()) {
            bad.push(format!("the options are none or over {}, or one has no value", Set::BITS));
        }
        let mut ways: Vec<Way> = vec![];
        for x in &w.ways {
            let mut say = |m: String| bad.push(format!("way {}: {m}", x.id));
            if x.cite.is_empty() {
                say("no page".into());
            }
            if ways.iter().any(|y| y.id == x.id) {
                say("listed twice".into());
            }
            x.gives.keys().filter(|k| !w.over.contains_key(*k)).for_each(|k| say(format!("{k}: unknown option")));
            let gives = over.iter().map(|o| match x.gives.get(&o.key) {
                None => {
                    say(format!("{}: nothing said of it, not `{SILENT}` either", o.key));
                    (vec![], vec![])
                }
                Some(Gives::Not(s)) => {
                    if s != SILENT {
                        say(format!("{}: {s:?} is not `{SILENT}`", o.key));
                    }
                    (o.values.iter().take(1).cloned().collect(), vec![])
                }
                Some(Gives::Said { values, cite }) => {
                    if cite.is_empty() {
                        say(format!("{}: no page", o.key));
                    }
                    if values.is_empty() {
                        say(format!("{}: no value", o.key));
                    }
                    values.iter().filter(|v| !o.values.contains(v)).for_each(|v| say(format!("{}: {v:?} is not among its values", o.key)));
                    (values.clone(), cite.clone())
                }
            });
            let gives = gives.collect();
            ways.push(Way { id: x.id.clone(), name: x.name.clone(), via: x.via.clone(), cite: x.cite.clone(), gives });
        }
        let new = Ways { reading: w.reading, over, ways };
        if bad.is_empty() { Ok(new) } else { Err(bad.into_iter().map(|b| new.line(b)).collect()) }
    }

    fn line(&self, m: String) -> String {
        format!("sources.yaml {}: {m}", self.reading.name())
    }
    /// What the file says to no effect, and a default no way gives: they can be read, and the validator refuses them.
    pub fn idle(&self) -> Vec<String> {
        let mut out = vec![];
        for (i, o) in self.over.iter().enumerate() {
            let given = || self.ways.iter().flat_map(|w| &w.gives[i].0);
            o.values.iter().filter(|v| !given().any(|x| x == *v)).for_each(|v| out.push(format!("{}: no way gives {v:?}", o.key)));
            let sets: IndexSet<Vec<&String>> = self.ways.iter().map(|w| o.values.iter().filter(|v| w.gives[i].0.contains(v)).collect()).collect();
            if sets.len() < 2 {
                out.push(format!("{}: no two ways differ on it", o.key));
            }
        }
        if let Some(r) = self.refuses(|k| self.default_of(k)) {
            out.push(format!("the reading's own default does not stand: no way gives {}", r.keys.join(", ")));
        }
        out.into_iter().map(|m| self.line(m)).collect()
    }

    pub fn id(&self) -> String {
        format!("ways:{}", self.reading.name())
    }
    pub fn default_of(&self, key: &str) -> Option<&str> {
        self.over.iter().find(|o| o.keys().any(|k| k == key)).map(Over::default)
    }
    /// (option, way) of every option a way is silent on.
    pub fn silent(&self) -> impl Iterator<Item = (usize, usize)> {
        (0..self.over.len()).flat_map(|i| self.ways.iter().enumerate().filter(move |(_, w)| w.silent(i)).map(move |(j, _)| (i, j)))
    }

    /// The options of a choice that cannot stand together, as places in `over`; none where one way gives all the choice sets.
    /// An option not set binds nothing.
    ///
    /// They are a smallest set of the options not at their default that no way gives. Where each such set needs an option at
    /// its default too, a smallest set of all of them. Of several as small, the first in this order: the options not at their
    /// default, then the others, each in the order of `over`.
    pub fn conflict<'a>(&self, get: impl Fn(&str) -> Option<&'a str>) -> Option<Vec<usize>> {
        let set: Vec<Vec<&str>> = self.over.iter().map(|o| o.keys().filter_map(&get).collect()).collect();
        let lacks = |w: &Way| (0..set.len()).filter(|i| set[*i].iter().any(|v| !w.gives[*i].0.iter().any(|g| g == v))).fold(0, |m: Set, i| m | 1 << i);
        let mut need: Vec<Set> = vec![];
        for m in self.ways.iter().map(lacks) {
            if m == 0 {
                return None;
            }
            // (a way that lacks all that another lacks is met wherever that one is)
            if !need.iter().any(|n| n & !m == 0) {
                need.retain(|n| m & !n != 0);
                need.push(m);
            }
        }
        let moved: Vec<bool> = set.iter().zip(&self.over).map(|(vs, o)| vs.iter().any(|v| *v != o.default())).collect();
        let (own, rest): (Vec<usize>, Vec<usize>) = (0..set.len()).filter(|i| !set[*i].is_empty()).partition(|i| moved[*i]);
        let all = own.iter().chain(&rest).copied().collect::<Vec<_>>();
        let order = if need.iter().all(|m| m & bits(&own) != 0) { own } else { all };
        let mut left = (0..=order.len()).find(|k| met(&need, bits(&order), *k))?;
        let mut out = vec![];
        for (n, i) in order.iter().enumerate() {
            let more: Vec<Set> = need.iter().filter(|m| **m >> i & 1 == 0).copied().collect();
            if left > 0 && met(&more, bits(&order[n + 1..]), left - 1) {
                (need, left) = (more, left - 1);
                out.push(*i);
            }
        }
        out.sort_unstable();
        Some(out)
    }

    /// The same as a refusal: the keys, and the values chosen.
    pub fn refuses<'a>(&self, get: impl Fn(&str) -> Option<&'a str>) -> Option<Refusal> {
        let named = self.conflict(&get)?.into_iter().flat_map(|i| self.over[i].keys()).filter_map(|k| Some((k.to_owned(), get(k)?.to_owned())));
        let (keys, values) = named.unzip();
        Some(Refusal { row: self.id(), kind: "ways", keys, values })
    }
}

fn bits(options: &[usize]) -> Set {
    options.iter().fold(0, |m, i| m | 1 << i)
}

/// Whether at most `k` options of `from` meet every set of `need`.
fn met(need: &[Set], mut from: Set, k: usize) -> bool {
    let Some(least) = need.iter().min_by_key(|m| (*m & from).count_ones()) else { return true };
    let met_by = |i: u32| need.iter().filter(|m| *m >> i & 1 == 1).count();
    let options = |m: Set| (0..Set::BITS).filter(move |i| m >> i & 1 == 1);
    if k == 0 || options(from).map(met_by).max().unwrap_or(0) * k < need.len() {
        return false;
    }
    for i in options(least & from) {
        let more: Vec<Set> = need.iter().filter(|m| **m >> i & 1 == 0).copied().collect();
        from &= !(1 << i);
        if met(&more, from, k - 1) {
            return true;
        }
    }
    false
}
