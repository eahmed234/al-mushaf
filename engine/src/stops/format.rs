//! What the stop data is as a file (docs/packs.md, "Stop data"): a page's stops as differences from its own items, and the
//! bundle of a rāwī's pages, as the packs'.
use super::plan::page_stops;
use super::reads::{End, Lengths, Reads, Said, WaysRow, why};
use super::{SCHEMA, START};
use crate::canonical::{self, sha256};
use crate::data::Res;
use crate::labels::{Label, Labels, WAQF};
use crate::pack::{self, At, bundle_name};
use crate::page::{Mark, Note, Own, Pause, Range, Render, Str, View, WordItem};
use crate::rawi::Rawi;
use crate::slot::Slot;
use crate::vocab::Key;
use crate::words::FARSH_FEATURE;
use foldhash::HashSet;
use indexmap::{IndexMap, IndexSet};
use serde::de::{self, DeserializeOwned, MapAccess, Visitor};
use serde::ser::SerializeMap;
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use std::collections::{BTreeMap, BTreeSet};
use std::fmt;
use std::hash::Hash;

/// What a field of a word's item becomes.
#[derive(Clone, PartialEq, Eq, Hash, Debug)]
pub(super) enum Change<T> {
    To(T),
    /// The item has no such field.
    Gone,
}

/// Whether an item has the field.
trait Given {
    fn given(&self) -> bool;
}
impl Given for bool {
    fn given(&self) -> bool {
        *self
    }
}
impl<T> Given for Option<T> {
    fn given(&self) -> bool {
        self.is_some()
    }
}
impl<T> Given for Vec<T> {
    fn given(&self) -> bool {
        !self.is_empty()
    }
}

macro_rules! delta {
    ($(#[$m:meta])* $always:ident: $a:ty, $($f:ident: $t:ty),+ $(,)?) => {
        $(#[$m])*
        #[derive(Clone, PartialEq, Eq, Hash, Debug, Default)]
        pub struct Delta {
            /// Every item has it, if none is written.
            $always: Option<$a>,
            $(pub(super) $f: Option<Change<$t>>),+
        }
        impl Delta {
            pub fn of(base: &WordItem<At>, item: &WordItem<At>) -> Delta {
                Delta {
                    $always: (base.$always != item.$always).then(|| item.$always.clone()),
                    $($f: (base.$f != item.$f).then(|| {
                        if item.$f.given() { Change::To(item.$f.clone()) } else { Change::Gone }
                    })),+
                }
            }
            /// The item, from the page's own.
            pub fn on(&self, base: &WordItem<At>) -> WordItem<At> {
                let mut out = base.clone();
                if let Some(v) = &self.$always {
                    out.$always = v.clone();
                }
                $(match &self.$f {
                    None => {}
                    Some(Change::To(v)) => out.$f = v.clone(),
                    Some(Change::Gone) => out.$f = <$t>::default(),
                })+
                out
            }
        }
        /// The fields that change, then those the item lacks, null.
        impl Serialize for Delta {
            fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
                let mut m = s.serialize_map(None)?;
                if let Some(v) = &self.$always {
                    m.serialize_entry(stringify!($always), v)?;
                }
                $(if let Some(Change::To(v)) = &self.$f {
                    m.serialize_entry(stringify!($f), v)?;
                })+
                $(if let Some(Change::Gone) = &self.$f {
                    m.serialize_entry(stringify!($f), &())?;
                })+
                m.end()
            }
        }
        impl Delta {
            fn field<'de, M: MapAccess<'de>>(&mut self, name: &str, m: &mut M) -> Result<(), M::Error> {
                match name {
                    stringify!($always) => self.$always = Some(m.next_value()?),
                    $(stringify!($f) => self.$f = Some(change(m)?),)+
                    _ => return Err(de::Error::custom(format!("{name:?} is no field a stop changes"))),
                }
                Ok(())
            }
        }
    };
}
fn change<'de, M: MapAccess<'de>, T: DeserializeOwned>(m: &mut M) -> Result<Change<T>, M::Error> {
    Ok(m.next_value::<Option<T>>()?.map_or(Change::Gone, Change::To))
}

delta! {
    /// A word's item at a stop as the fields in which it differs from the page's own item of the word.
    text: Option<String>,
    pause: Option<Pause>,
    added: bool,
    hafs: Option<String>,
    marks: Vec<Mark<At>>,
    bars: Vec<At>,
    dot: Vec<Range>,
    overline: bool,
    sajdah: Option<usize>,
    farsh: bool,
    diff: Vec<Range>,
    rules: Vec<Own>,
    notes: Vec<Note<At>>,
}

impl Delta {
    /// The word's text and its rules as it has them; none for one it leaves as the page has it.
    pub fn read(&self) -> (Option<Option<&str>>, Option<&[Own]>) {
        (self.text.as_ref().map(|t| t.as_deref()), self.rules.as_ref().map(|r| if let Change::To(r) = r { &r[..] } else { &[] }))
    }
}

impl<'de> Deserialize<'de> for Delta {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Delta, D::Error> {
        struct Fields;
        impl<'de> Visitor<'de> for Fields {
            type Value = Delta;
            fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str("the changed fields of a word's item")
            }
            fn visit_map<M: MapAccess<'de>>(self, mut m: M) -> Result<Delta, M::Error> {
                let mut out = Delta::default();
                while let Some(k) = m.next_key::<String>()? {
                    out.field(&k, &mut m)?;
                }
                Ok(out)
            }
        }
        d.deserialize_map(Fields)
    }
}

/// The words a stop redraws, each with its change `D`.
pub type Drawn<D> = IndexMap<Slot, D>;
/// A way to stop on a word, or to start on the next: its name, its pages, and the words it redraws.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Form<T>(pub Option<String>, pub Vec<String>, pub T);
/// Where he starts again after a stop: the word, the rest of it where he starts inside it, and the pages.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Again(pub Slot, pub Option<String>, pub Vec<String>);
/// An option on a word the stop redraws, with its values, the default first.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct StopKey(pub String, pub Vec<String>);

/// The stop on a word.
#[derive(Clone, PartialEq, Debug)]
pub struct Stop {
    /// In the engine's order. None: the engine refuses the form with the other options at their default.
    pub forms: Vec<Form<Option<Drawn<Delta>>>>,
    pub default: usize,
    pub keys: Vec<StopKey>,
    /// The options on a word it redraws that move nothing of what it redraws, shown by reading it at each value: the stop is
    /// drawn whatever they are, though the pack has them on that word.
    pub still: Vec<String>,
    /// Of a word with one form.
    pub end: Option<End>,
    /// By form; empty where no form has any.
    pub ways: Vec<Option<WaysRow>>,
    /// Of a word with one form.
    pub lengths: Option<Lengths<WaysRow>>,
    /// By form; empty where he starts again at the next word after each.
    pub again: Vec<Option<Again>>,
    /// The ways to start on the next word, where they have names: the first is the one the forms draw, with no words.
    pub starts: Vec<Form<Drawn<Delta>>>,
    /// The word by each value of its option that only a stop draws (`Stated::drawn_at_stop`).
    pub by: Option<By<Drawn<Delta>>>,
    /// He has another reading of the word that is read joined only (`joined_only` of `waqf_rasm.yaml`): where the reader
    /// chose it, the stop still has the word as the forms draw it, by the first.
    pub joined: bool,
}
/// An option of the stop's word, and its values: each with its pages and the words it draws otherwise than the first,
/// which the form draws.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct By<T>(pub String, pub Vec<(String, Vec<String>, T)>);

/// The stops of a page.
#[derive(Clone, PartialEq, Debug)]
pub struct PageStops {
    /// Of the page view they are made against ([`base_hash`]): a client draws them on no other.
    pub base: String,
    pub stops: IndexMap<Slot, Stop>,
    /// The word before the page's first in its sūrah, and the stop on it as far as the page has it: the fresh start on the
    /// first word. Its one form is the default.
    pub before: Option<(Slot, Stop)>,
    /// Of the words a reader may have a stop drawn on unasked, every two so near that the stops on them are not each its
    /// own words.
    pub near: Vec<Near<Delta>>,
}

/// The stops on two words, the first before the second, by their default forms: the words after the first, up to the second,
/// that are then not as the one stop or the other alone has them.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Near<D>(pub Slot, pub Slot, pub Drawn<D>);

impl Stop {
    /// What its default form draws.
    pub(super) fn drawn(&self) -> Option<&Drawn<Delta>> {
        self.forms.get(self.default)?.2.as_ref()
    }
}

impl PageStops {
    /// The page's items with a stop on each of these words by its default form, put together from the stops of one word each
    /// as a client does it (`web/src/stops.ts` `composed`). A word is the last stop's before it to redraw, as a start, and
    /// the next one's, as a stop or the word before one: no other's. In the order of the muṣḥaf; the word before the page may
    /// be the first.
    pub fn together(&self, base: &[WordItem<At>], on: &[Slot]) -> Res<Vec<WordItem<At>>> {
        let drawn = |x: &Slot| {
            let before = self.before.as_ref().filter(|b| b.0 == *x).map(|b| &b.1);
            let stop = before.or(self.stops.get(x)).ok_or_else(|| format!("no stop on {x}"))?;
            stop.drawn().ok_or_else(|| format!("{x}: the default form is refused"))
        };
        let item = |w: &WordItem<At>| {
            let i = on.partition_point(|x| *x < w.slot);
            let (last, next) = (i.checked_sub(1).map(|i| &on[i]), on.get(i));
            let both = self.near.iter().find(|n| Some(&n.0) == last && Some(&n.1) == next);
            let of = |x: Option<&Slot>| Ok::<_, String>(x.map(drawn).transpose()?.and_then(|d| d.get(&w.slot)));
            Ok(match (both.and_then(|n| n.2.get(&w.slot)), of(last)?, of(next)?) {
                (Some(d), ..) | (None, Some(d), None) | (None, None, Some(d)) => d.on(w),
                (None, None, None) => w.clone(),
                _ => return Err(format!("{} is redrawn by two stops, and nothing says how it is with both", w.slot)),
            })
        };
        base.iter().map(item).collect()
    }
}

/// The first 16 hex digits of the sha256 of a view's canonical JSON.
pub fn base_hash(v: &View<At>) -> Res<String> {
    Ok(sha256(canonical::json(v)?)[..16].to_owned())
}
/// The same of a view as a file has it.
pub fn view_hash(v: &serde_json::Value) -> Res<String> {
    Ok(sha256(canonical::of_value(v)?)[..16].to_owned())
}

// --- the bundle -------------------------------------------------------------------------------------------------------

/// The names of the ends and of the lengths before them.
#[derive(Clone, PartialEq, Debug, Default, Serialize, Deserialize)]
pub struct WayLabels {
    pub ends: IndexMap<String, Label>,
    pub lengths: IndexMap<String, Label>,
}

/// Names of rules, by category and value.
pub type RuleNames = BTreeMap<String, BTreeMap<String, Label>>;

/// The stops of some pages of a rāwī, each distinct item, option and row of ways once, in the order first met.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Bundle {
    pub schema: u32,
    pub rawi: Rawi,
    pub layout: Str,
    pub bundle: String,
    /// The schema of the packs whose pages these are drawn on.
    pub pack: u32,
    /// The names of the stop forms.
    pub labels: BTreeMap<String, Label>,
    /// Of the rules of the items, by category and value.
    pub rule_names: RuleNames,
    /// Of the ways to start on the next word.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub starts: BTreeMap<String, Label>,
    /// Of the values of the options that only a stop draws, by option.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub by_names: RuleNames,
    pub ends: BTreeMap<End, Said>,
    pub ways: IndexSet<WaysRow>,
    pub way_labels: WayLabels,
    pub why: BTreeMap<String, Str>,
    pub items: IndexSet<Delta>,
    pub keys: IndexSet<StopKey>,
    pub pages: IndexMap<u32, PageRow>,
}
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct PageRow {
    pub base: String,
    pub stops: IndexMap<Slot, StopRow>,
    #[serde(rename = "b", default, skip_serializing_if = "Option::is_none")]
    pub before: Option<(Slot, StopRow)>,
    #[serde(rename = "m", default, skip_serializing_if = "Vec::is_empty")]
    pub near: Vec<Near<usize>>,
}
/// A [`Stop`] with its items, options and ways by their place in the bundle, what is empty or 0 left out.
#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct StopRow {
    #[serde(rename = "f")]
    pub forms: Vec<Form<Option<Drawn<usize>>>>,
    #[serde(rename = "d", default, skip_serializing_if = "is_first")]
    pub default: usize,
    #[serde(rename = "k", default, skip_serializing_if = "Vec::is_empty")]
    pub keys: Vec<usize>,
    #[serde(rename = "s", default, skip_serializing_if = "Vec::is_empty")]
    /// (by name, not by place in the bundle: it goes through the publishing as it is)
    pub still: Vec<String>,
    #[serde(rename = "e", default, skip_serializing_if = "Option::is_none")]
    pub end: Option<End>,
    #[serde(rename = "w", default, skip_serializing_if = "Vec::is_empty")]
    pub ways: Vec<Option<usize>>,
    #[serde(rename = "l", default, skip_serializing_if = "Option::is_none")]
    pub lengths: Option<Lengths<usize>>,
    #[serde(rename = "r", default, skip_serializing_if = "Vec::is_empty")]
    pub again: Vec<Option<Again>>,
    #[serde(rename = "n", default, skip_serializing_if = "Vec::is_empty")]
    pub starts: Vec<Form<Drawn<usize>>>,
    #[serde(rename = "o", default, skip_serializing_if = "Option::is_none")]
    pub by: Option<By<Drawn<usize>>>,
    #[serde(rename = "j", default, skip_serializing_if = "std::ops::Not::not")]
    pub joined: bool,
}
fn is_first(n: &usize) -> bool {
    *n == 0
}

/// The table that names a category's values: for one that only a stop draws its own, since the two madhhabs share a table
/// of statements and say different things.
fn table_of<'a>(x: &'a Render, category: &'a str) -> Option<&'a str> {
    let key = Key::parse(category)?;
    if key.stated().drawn_at_stop {
        return Some(category);
    }
    x.m.e.st.info(key)?.table.as_deref()
}

/// The names of the rules the items carry. The card's own on a stopped word where the rāwī's catalogue of options has
/// no key of the category: a rule of the stop alone that he reads one way.
fn rule_names<'a>(x: &'a Render, l: &Labels, items: impl Iterator<Item = &'a Delta>) -> RuleNames {
    let rules = items.flat_map(|i| if let Some(Change::To(r)) = &i.rules { &r[..] } else { &[] });
    let said: BTreeSet<(&'a str, &'a str)> = rules.filter(|r| r.cat != FARSH_FEATURE).map(|r| (&*r.cat, &*r.wajh)).collect();
    let mut out = RuleNames::new();
    for (cat, wajh) in said {
        if let Some((label, _)) = l.of(wajh, table_of(x, cat)) {
            out.entry(cat.into()).or_default().insert(wajh.into(), label);
        }
    }
    out
}

fn way_labels<'a>(l: &Labels, ways: impl Iterator<Item = &'a WaysRow>) -> WayLabels {
    let (mut ends, mut lengths) = (HashSet::default(), HashSet::default());
    for (e, v) in ways.flat_map(|w| w.0.iter().chain(&w.1)) {
        ends.insert(&**e);
        lengths.extend(v.as_deref());
    }
    let of = |table, ids: HashSet<&str>| {
        let all = l.table(table).map_or(&[][..], |t| &t.wujuh);
        all.iter().filter(|w| ids.contains(&*w.id)).map(|w| (w.id.clone(), w.label.clone())).collect()
    };
    WayLabels { ends: of("rawm_ishmam", ends), lengths: of("madd_arid", lengths) }
}

impl Bundle {
    /// Of a rāwī's pages, in order.
    pub fn new(x: &Render, l: &Labels, rawi: Rawi, name: String, pages: Vec<(u32, PageStops)>) -> Bundle {
        let (mut items, mut keys, mut ways) = (IndexSet::new(), IndexSet::new(), IndexSet::new());
        let (mut labels, mut starts, mut ends) = (BTreeSet::new(), BTreeSet::new(), BTreeMap::new());
        let mut by_names = RuleNames::new();
        let mut out = IndexMap::new();
        for (n, p) in pages {
            let mut number = |d: Drawn<Delta>| -> Drawn<usize> {
                d.into_iter().map(|(s, i)| (s, items.insert_full(i).0)).collect()
            };
            let mut row = |s: Stop| -> StopRow {
                labels.extend(s.forms.iter().filter_map(|f| f.0.clone()));
                starts.extend(s.starts.iter().filter_map(|f| f.0.clone()));
                ends.extend(s.end.map(|e| (e, e.said())));
                for (key, value) in s.by.iter().flat_map(|b| b.1.iter().map(|v| (&b.0, &v.0))) {
                    let category = key.split_once('@').map_or(&**key, |k| k.0);
                    if let Some((label, _)) = l.of(value, Some(category)) {
                        by_names.entry(key.clone()).or_default().insert(value.clone(), label);
                    }
                }
                StopRow {
                    forms: s.forms.into_iter().map(|f| Form(f.0, f.1, f.2.map(&mut number))).collect(),
                    default: s.default,
                    keys: s.keys.into_iter().map(|k| keys.insert_full(k).0).collect(),
                    still: s.still,
                    end: s.end,
                    ways: s.ways.into_iter().map(|w| w.map(|w| ways.insert_full(w).0)).collect(),
                    lengths: s.lengths.map(|l| Lengths(l.0, l.1.into_iter().map(|(v, w)| (v, ways.insert_full(w).0)).collect())),
                    again: s.again,
                    starts: s.starts.into_iter().map(|f| Form(f.0, f.1, number(f.2))).collect(),
                    by: s.by.map(|b| By(b.0, b.1.into_iter().map(|(v, p, d)| (v, p, number(d))).collect())),
                    joined: s.joined,
                }
            };
            let stops = p.stops.into_iter().map(|(x, s)| (x, row(s))).collect();
            let before = p.before.map(|(x, s)| (x, row(s)));
            let near = p.near.into_iter().map(|Near(a, b, d)| Near(a, b, number(d))).collect();
            out.insert(n, PageRow { base: p.base, stops, before, near });
        }
        let names = |of: BTreeSet<String>, table| l.names(of.iter().map(|s| &**s), Some(table)).into_iter().collect();
        let whys = ways.iter().filter_map(|w: &WaysRow| w.2.as_deref());
        let whys = whys.filter_map(|w| Some((w.to_owned(), why(w)?.into())));
        Bundle {
            schema: SCHEMA,
            rawi,
            layout: x.l.name.into(),
            bundle: name,
            pack: pack::SCHEMA,
            labels: names(labels, WAQF),
            rule_names: rule_names(x, l, items.iter()),
            starts: names(starts, START),
            by_names,
            ends,
            way_labels: way_labels(l, ways.iter()),
            why: whys.collect(),
            ways,
            items,
            keys,
            pages: out,
        }
    }

    /// A page of it as [`page_stops`] gives it.
    pub fn page(&self, page: u32) -> Res<Option<PageStops>> {
        let Some(p) = self.pages.get(&page) else { return Ok(None) };
        fn at<T: Clone + Eq + Hash>(all: &IndexSet<T>, i: usize) -> Res<T> {
            all.get_index(i).cloned().ok_or_else(|| format!("the bundle has no row {i}"))
        }
        let items = |d: &Drawn<usize>| -> Res<Drawn<Delta>> {
            d.iter().map(|(s, i)| Ok((*s, at(&self.items, *i)?))).collect()
        };
        let stop = |s: &StopRow| -> Res<Stop> {
            let form = |f: &Form<Option<Drawn<usize>>>| {
                Ok(Form(f.0.clone(), f.1.clone(), f.2.as_ref().map(items).transpose()?))
            };
            let by = |b: &By<Drawn<usize>>| {
                let values = b.1.iter().map(|(v, p, d)| Ok((v.clone(), p.clone(), items(d)?)));
                Ok::<_, String>(By(b.0.clone(), values.collect::<Res<_>>()?))
            };
            let by_length = |l: &Lengths<usize>| {
                let of = l.1.iter().map(|(v, w)| Ok((v.clone(), at(&self.ways, *w)?)));
                Ok::<_, String>(Lengths(l.0.clone(), of.collect::<Res<_>>()?))
            };
            Ok(Stop {
                forms: s.forms.iter().map(form).collect::<Res<_>>()?,
                default: s.default,
                keys: s.keys.iter().map(|k| at(&self.keys, *k)).collect::<Res<_>>()?,
                still: s.still.clone(),
                end: s.end,
                ways: s.ways.iter().map(|w| w.map(|w| at(&self.ways, w)).transpose()).collect::<Res<_>>()?,
                lengths: s.lengths.as_ref().map(by_length).transpose()?,
                again: s.again.clone(),
                starts: s.starts.iter().map(|f| Ok(Form(f.0.clone(), f.1.clone(), items(&f.2)?))).collect::<Res<_>>()?,
                by: s.by.as_ref().map(by).transpose()?,
                joined: s.joined,
            })
        };
        let stops = p.stops.iter().map(|(x, s)| Ok((*x, stop(s)?))).collect::<Res<_>>()?;
        let before = p.before.as_ref().map(|(x, s)| Ok::<_, String>((*x, stop(s)?))).transpose()?;
        let near = p.near.iter().map(|Near(a, b, d)| Ok(Near(*a, *b, items(d)?))).collect::<Res<_>>()?;
        Ok(Some(PageStops { base: p.base.clone(), stops, before, near }))
    }

    /// The text of its file.
    pub fn json(&self) -> Res<String> {
        Ok(serde_json::to_string(self).map_err(|e| e.to_string())? + "\n")
    }
}

/// A rāwī's bundles of these pages, each a layout's; pages of the same words in two layouts are made together, so that a
/// stop is read once for both. `hafs`: Ḥafṣ's own reads, the same for every rāwī.
pub fn bundles(l: &Labels, own: &Reads, hafs: &Reads, of: &[(&Render, &[u32])]) -> Res<Vec<Bundle>> {
    let made = of.iter().map(|(x, pages)| {
        let stops = pages.iter().map(|p| {
            let s = page_stops(x, own, hafs, *p).map_err(|e| format!("{} {} p{p}: {e}", own.rawi.name(), x.l.name))?;
            Ok((*p, s))
        });
        Ok(Bundle::new(x, l, own.rawi, bundle_name(pages[0]), stops.collect::<Res<_>>()?))
    });
    made.collect()
}
