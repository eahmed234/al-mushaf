//! Which values a rāwī may read together (docs/usul-model.md §5.5), from `data/relations/` alone.
//!
//! An implication names two keys or more and the tuples of their values that are read; an equality, a key that takes the
//! value of another wherever a site has both. A position of either may be the stop form instead of a key: a field of the
//! derivation of the hamzah that the row describes. A position of an implication may be a farsh word: the group read there.
use crate::data::{Res, yaml};
use crate::rawi::{Rawi, Ruwat};
use crate::rules::waqf::{Combo, Derivation, Hamzah};
use crate::seg::Tags;
use crate::slot::Slot;
use crate::statements::{ByKey, ChoiceKey};
use crate::vocab::{Val, Vals};
use foldhash::HashMap;
use serde::{Deserialize, Serialize};
use std::path::Path;

/// The values a reader chose, by key, in the order the passage lists the keys.
pub type Selection = ByKey<Val>;
/// The farsh read at the words a row names: the key of each one's group.
pub type FarshRead = HashMap<Slot, String>;

/// What binds a row.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Scope {
    /// The keys the passage has.
    Span,
    /// The whole reading: every key a position names.
    Reading,
}

/// The keys of a passage: what it offers for each, and the tags of the words of each key's sites.
#[derive(Clone, Debug, Default)]
pub struct Offered(pub ByKey<(Vals, Vec<Tags>)>);

#[derive(Clone, PartialEq, Eq, Debug, Serialize)]
pub struct Refusal {
    /// The id of the row, or of the reading's ways.
    pub row: String,
    pub kind: &'static str,
    /// What the row read, and the values it found.
    pub keys: Vec<String>,
    pub values: Vec<String>,
}

/// The fields a row describes a hamzah or its derivation by.
#[derive(Clone, Debug, Default, Deserialize)]
#[serde(deny_unknown_fields)]
struct Fields {
    zaid: Option<bool>,
    before: Option<String>,
    position: Option<String>,
    takhfif: Option<String>,
}
impl Fields {
    fn hamzah(&self, h: &Hamzah) -> bool {
        let is = |want: &Option<String>, v: &str| want.as_deref().is_none_or(|w| w == v);
        self.zaid.is_none_or(|z| z == h.zaid) && is(&self.before, h.before.name()) && is(&self.position, h.position.name())
    }
    fn derivation(&self, d: &Derivation) -> bool {
        self.takhfif.as_deref().is_none_or(|w| w == d.takhfif.name())
    }
}
/// The field of a derivation that a row compares.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Deserialize)]
#[serde(rename_all = "lowercase")]
enum Field {
    Takhfif,
    Length,
}
impl Field {
    fn of(self, d: &Derivation) -> Option<&'static str> {
        match self {
            Field::Takhfif => Some(d.takhfif.name()),
            Field::Length => d.length.map(|x| x.name()),
        }
    }
    fn label(self) -> String {
        format!("waqf.{}", format!("{self:?}").to_lowercase())
    }
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Position {
    pub key: Option<ChoiceKey>,
    /// Finer cases of the key, read where the passage does not have the key itself.
    #[serde(default)]
    pub also: Vec<ChoiceKey>,
    /// A farsh word in place of a key; its values are the keys of its groups.
    pub farsh: Option<Slot>,
    waqf: Option<Fields>,
    field: Option<Field>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Implication {
    pub id: String,
    ruwat: Vec<Rawi>,
    pub over: Vec<Position>,
    pub allowed: Vec<Vec<String>>,
    pub enforced: bool,
    #[serde(default)]
    pub cite: Vec<String>,
    #[allow(dead_code)]
    status: Option<String>,
    pub not_keys: Option<Vec<String>>,
    pub cond_places: Option<Vec<String>>,
}
/// The name of the choice at a farsh word.
pub fn farsh_key(s: Slot) -> String {
    format!("farsh:{s}")
}
impl Position {
    /// What it reads: a key, a farsh word, or `waqf.` and a field of the stop form.
    pub fn label(&self) -> String {
        if let Some(s) = self.farsh {
            return farsh_key(s);
        }
        self.key.map_or_else(|| self.field.map_or_else(String::new, Field::label), |k| k.to_string())
    }
    /// The position is on the stop form, and that form has the hamzah it describes.
    pub fn at_stop(&self, c: &Combo) -> bool {
        self.waqf.as_ref().is_some_and(|w| c.iter().any(|(h, _)| w.hamzah(h)))
    }
}
impl Implication {
    /// A position is on the stop form.
    pub fn on_stop(&self) -> bool {
        self.over.iter().any(|p| p.waqf.is_some())
    }
    pub fn keys(&self) -> impl Iterator<Item = ChoiceKey> {
        self.over.iter().filter_map(|p| p.key)
    }
    /// The farsh words it names.
    pub fn farsh(&self) -> impl Iterator<Item = Slot> {
        self.over.iter().filter_map(|p| p.farsh)
    }
    /// The same with the finer keys that stand for each.
    pub fn reads(&self) -> impl Iterator<Item = ChoiceKey> {
        self.over.iter().flat_map(|p| p.key.into_iter().chain(p.also.iter().copied()))
    }

    /// It reads this choice, by its name.
    pub fn names(&self, choice: &str) -> bool {
        self.reads().any(|k| k.to_string() == choice) || self.farsh().any(|s| farsh_key(s) == choice)
    }

    /// What of the selection the row does not allow.
    pub fn refuses(&self, sel: &Selection, farsh: &FarshRead, scope: Scope, at: &Offered, waqf: Option<&Combo>) -> Option<Refusal> {
        let mut per = Vec::with_capacity(self.over.len());
        for p in &self.over {
            per.push(Some(position(p, sel, farsh, scope, at, waqf)).filter(|x| !x.is_empty())?);
        }
        // each key of a position in turn, the last position's fastest
        let mut ix = vec![0; per.len()];
        'every: loop {
            let now: Vec<_> = per.iter().zip(&ix).map(|(p, i)| &p[*i]).collect();
            if !self.allowed.iter().any(|a| a.len() == now.len() && a.iter().zip(&now).all(|(a, n)| a == n.1)) {
                let (keys, values) = now.iter().map(|n| (n.0.label(), n.1.to_owned())).unzip();
                return Some(Refusal { row: self.id.clone(), kind: "implication", keys, values });
            }
            for k in (0..ix.len()).rev() {
                ix[k] += 1;
                if ix[k] < per[k].len() {
                    continue 'every;
                }
                ix[k] = 0;
            }
            return None;
        }
    }
}

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(deny_unknown_fields)]
struct At {
    #[serde(default)]
    tag: Vec<String>,
    #[serde(default)]
    not_tag: Vec<String>,
}
#[derive(Clone, Copy, PartialEq, Debug, Deserialize)]
#[serde(rename_all = "snake_case")]
enum When {
    SameValues,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Equality {
    id: String,
    ruwat: Vec<Rawi>,
    keys: Option<(ChoiceKey, ChoiceKey)>,
    #[serde(default, rename = "where")]
    at: At,
    when: Option<When>,
    waqf: Option<Fields>,
    field: Option<Field>,
    enforced: bool,
    /// The first key is a finer case of the second: a row written for the second binds it too.
    #[serde(default)]
    as_base: bool,
    #[allow(dead_code)]
    cite: serde_json::Value,
    #[allow(dead_code)]
    decision: Option<String>,
    #[allow(dead_code)]
    status: Option<String>,
}

struct Imp {
    row: Implication,
    ruwat: Ruwat,
}
struct Eq {
    row: Equality,
    ruwat: Ruwat,
    tag: Tags,
    not_tag: Tags,
}

pub struct Relations {
    imps: Vec<Imp>,
    eqs: Vec<Eq>,
}

/// The tag of that name and its finer ones.
fn family(names: &[String]) -> Res<Tags> {
    names.iter().try_fold(Tags::NONE, |a, n| {
        let t = Tags::named(n).unwrap_or_default() | Tags::prefixed(&format!("{n}:"));
        if t.is_empty() { Err(format!("{n:?} is not a tag")) } else { Ok(a | t) }
    })
}

impl Relations {
    /// `dir`: `data/relations`.
    pub fn load(dir: &Path) -> Res<Relations> {
        let imps = yaml::<Option<Vec<Implication>>>(&dir.join("implications.yaml"))?.unwrap_or_default();
        let eqs = yaml::<Option<Vec<Equality>>>(&dir.join("equalities.yaml"))?.unwrap_or_default();
        let imps = imps.into_iter().map(|row| {
            for p in &row.over {
                let kinds = [p.key.is_some(), p.farsh.is_some(), p.waqf.is_some()];
                if kinds.iter().filter(|k| **k).count() != 1 || p.waqf.is_some() != p.field.is_some() {
                    return Err(format!("{}: a position is a key, a farsh word, or `waqf` and a field", row.id));
                }
            }
            Ok(Imp { ruwat: row.ruwat.iter().copied().collect(), row })
        });
        let eqs = eqs.into_iter().map(|row| {
            if row.keys.is_some() == row.waqf.is_some() || row.waqf.is_some() != row.field.is_some() {
                return Err(format!("{}: an equality is of two keys, or of `waqf` and a field", row.id));
            }
            let (tag, not_tag) = (family(&row.at.tag)?, family(&row.at.not_tag)?);
            // (a reading beside the twenty is held to its parent's equalities, and not to his implications)
            Ok(Eq { ruwat: row.ruwat.iter().copied().collect::<Ruwat>().heirs(), tag, not_tag, row })
        });
        Ok(Relations { imps: imps.collect::<Res<_>>()?, eqs: eqs.collect::<Res<_>>()? })
    }

    /// The implications that bind the rāwī.
    pub fn rows(&self, r: Rawi) -> impl Iterator<Item = &Implication> {
        self.named(r).filter(|x| x.enforced)
    }
    /// The implications that name the rāwī, those not enforced with them.
    pub fn named(&self, r: Rawi) -> impl Iterator<Item = &Implication> {
        self.imps.iter().filter(move |x| x.ruwat.has(r)).map(|x| &x.row)
    }
    /// The rāwī's enforced equalities over the stop form.
    pub fn stop_equalities(&self, r: Rawi) -> impl Iterator<Item = &str> {
        self.eqs(r).filter(|x| x.row.waqf.is_some()).map(|x| x.row.id.as_str())
    }
    fn eqs(&self, r: Rawi) -> impl Iterator<Item = &Eq> {
        self.eqs.iter().filter(move |x| x.row.enforced && x.ruwat.has(r))
    }

    /// Whether the passage has a site where the first key takes the value of the second.
    fn binds(x: &Eq, at: &Offered) -> Option<(ChoiceKey, ChoiceKey)> {
        let (a, b) = x.row.keys?;
        let ((va, sites), (vb, _)) = (at.0.get(&a)?, at.0.get(&b)?);
        let tagged = x.tag.is_empty() || sites.iter().any(|t| t.has(x.tag) && !t.has(x.not_tag));
        let same = x.row.when != Some(When::SameValues) || va.same_set(vb);
        (tagged && same).then_some((a, b))
    }

    /// The keys that move with another in the passage, each with the key it follows.
    pub fn tied(&self, r: Rawi, at: &Offered) -> ByKey<ChoiceKey> {
        self.eqs(r).filter_map(|x| Relations::binds(x, at)).collect()
    }

    /// Whether some passage may have the key take another's value.
    pub fn may_follow(&self, r: Rawi, k: ChoiceKey) -> bool {
        self.eqs(r).any(|x| x.row.keys.is_some_and(|(a, _)| a == k))
    }

    /// The finer keys that stand for a category in the rows written for it.
    pub fn as_base(&self, r: Rawi) -> ByKey<ChoiceKey> {
        self.eqs.iter().filter(|x| x.row.as_base && x.ruwat.has(r)).filter_map(|x| x.row.keys).collect()
    }

    /// The same for every rāwī.
    pub fn as_bases(&self) -> ByKey<ChoiceKey> {
        self.eqs.iter().filter(|x| x.row.as_base).filter_map(|x| x.row.keys).collect()
    }

    /// Every row the selection breaks; none when it may be read. `waqf`: the stop form.
    pub fn check(
        &self,
        r: Rawi,
        sel: &Selection,
        farsh: &FarshRead,
        scope: Scope,
        at: &Offered,
        waqf: Option<&Combo>,
    ) -> Vec<Refusal> {
        let mut out = vec![];
        out.extend(self.rows(r).filter_map(|x| x.refuses(sel, farsh, scope, at, waqf)));
        for x in self.eqs(r) {
            let refusal = |keys, values| Refusal { row: x.row.id.clone(), kind: "equality", keys, values };
            if let Some((a, b)) = Relations::binds(x, at) {
                if let (Some(va), Some(vb)) = (sel.get(&a), sel.get(&b))
                    && va != vb
                {
                    out.push(refusal(vec![a.to_string(), b.to_string()], vec![va.name().into(), vb.name().into()]));
                }
            } else if let (Some(w), Some(f), Some(c)) = (&x.row.waqf, x.row.field, waqf) {
                let vs: Vec<_> = c.iter().filter(|(_, d)| w.derivation(d)).filter_map(|(_, d)| f.of(d)).collect();
                if vs.iter().any(|v| *v != vs[0]) {
                    out.push(refusal(vec![f.label(); vs.len()], vs.iter().map(|v| v.to_string()).collect()));
                }
            }
        }
        out
    }

    /// The enforced equalities over the stop form alone allow it.
    pub fn stop_form(&self, r: Rawi, c: &Combo) -> bool {
        self.eqs(r).filter(|x| x.row.waqf.is_some()).count() == 0
            || self.check(r, &Selection::default(), &FarshRead::default(), Scope::Span, &Offered::default(), Some(c)).iter().all(|x| x.kind != "equality")
    }
}

/// What a position reads.
#[derive(Clone, Copy)]
enum Of {
    Key(ChoiceKey),
    Farsh(Slot),
    Stop(Field),
}
impl Of {
    fn label(self) -> String {
        match self {
            Of::Key(k) => k.to_string(),
            Of::Farsh(s) => farsh_key(s),
            Of::Stop(f) => f.label(),
        }
    }
}

/// The keys a position reads and their values: one at most in the passage, every one of them in the whole reading.
fn position<'a>(
    p: &Position,
    sel: &Selection,
    farsh: &'a FarshRead,
    scope: Scope,
    at: &Offered,
    waqf: Option<&Combo>,
) -> Vec<(Of, &'a str)> {
    if let Some(s) = p.farsh {
        return farsh.get(&s).map(|v| (Of::Farsh(s), v.as_str())).into_iter().collect();
    }
    if let (Some(w), Some(f)) = (&p.waqf, p.field) {
        let hit = waqf.and_then(|c| c.iter().find(|(h, _)| w.hamzah(h)));
        return hit.and_then(|(_, d)| Some((Of::Stop(f), f.of(d)?))).into_iter().collect();
    }
    let Some(key) = p.key else { return vec![] };
    let get = |k: ChoiceKey| sel.get(&k).map(|v| (Of::Key(k), v.name()));
    if scope == Scope::Reading {
        return std::iter::once(key).chain(p.also.iter().copied()).filter_map(get).collect();
    }
    if at.0.contains_key(&key)
        && let Some(x) = get(key)
    {
        return vec![x];
    }
    at.0.keys().filter(|k| p.also.contains(k)).find_map(|k| get(*k)).into_iter().collect()
}
