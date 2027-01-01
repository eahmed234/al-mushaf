//! `Mushaf`: the questions the apps, the checks and the tools ask of the engine.
//!
//! A passage is named by a reference (`2:255`, `2:1-5`, `112`, `2:5@2:5:3` from a word on), and a reading of it by a choice:
//! key → value, every key left out at its default. `stop` is on the passage's last word, not at all, or (none) where the
//! reference ends an āyah.
use crate::choices::{Choices, NotRead, Results, is_part};
use crate::data::{Res, yaml};
use crate::ends::Ways;
use crate::engine::Engine;
use crate::rawi::{Rawi, Ruwat, inherited};
use crate::record;
use crate::relations::{FarshRead, Offered, Refusal, Scope, Selection};
use crate::seg::Tags;
use crate::slot::Slot;
use crate::span::{Chosen, Ref};
use crate::statements::{ChoiceKey, NOWHERE, Pages};
use crate::vocab::{Key, Val};
use crate::words::Word;
use crate::write;
use foldhash::HashMap;
use indexmap::IndexMap;
use std::collections::{BTreeMap, VecDeque};
use std::path::Path;
use std::sync::{Arc, Mutex};

type Asked = (Rawi, Ref, Option<bool>, Vec<(String, String)>, bool);

pub struct Mushaf {
    pub e: &'static Engine,
    /// The passages read last.
    kept: Mutex<VecDeque<(Asked, Arc<Choices<'static>>)>>,
    /// Ḥafṣ's words of the passages asked for ([`Mushaf::hafs`]).
    hafs: Mutex<HashMap<(Ref, Option<bool>), Arc<Vec<Word<'static>>>>>,
}

const KEPT: usize = 16;
/// Passages of Ḥafṣ's: more than a layout has pages, each read in a few ways.
const HAFS_KEPT: usize = 1 << 11;

impl Mushaf {
    /// The engine of the data under `root`, for the program's life. The spine is private, so it may lie elsewhere.
    pub fn load(root: &Path, spine: &Path) -> Res<Mushaf> {
        Ok(Mushaf::new(Box::leak(Box::new(Engine::load(root, spine)?))))
    }
    pub fn new(e: &'static Engine) -> Mushaf {
        Mushaf { e, kept: Mutex::default(), hafs: Mutex::default() }
    }

    /// The passage and what may be chosen in it, read with the farsh, the start and the joins of `choice`.
    pub fn passage(&self, r: Rawi, at: Ref, stop: Option<bool>, choice: &Chosen, marks: bool) -> Res<Arc<Choices<'static>>> {
        let mut part: Vec<_> = choice.iter().filter(|(k, _)| is_part(k)).map(|(k, v)| (k.clone(), v.clone())).collect();
        part.sort();
        let asked = (r, at, stop, part, marks);
        if let Some(c) = self.kept.lock().unwrap().iter().find(|x| x.0 == asked) {
            return Ok(c.1.clone());
        }
        let c = Arc::new(self.e.choices(r, at, stop, choice, marks)?);
        let mut kept = self.kept.lock().unwrap();
        kept.push_front((asked, c.clone()));
        kept.truncate(KEPT);
        Ok(c)
    }

    /// One reading, word by word. A key the passage does not have is ignored; what is no key at all, a value the
    /// passage does not offer, or a combination the relations refuse, is an error. `marks`: each rule with the letters it changed.
    pub fn read(&self, r: Rawi, at: Ref, stop: Option<bool>, choice: &Chosen, marks: bool) -> Result<Vec<Word<'static>>, NotRead> {
        let c = self.passage(r, at, stop, choice, marks)?;
        let mut choice = choice.clone();
        c.unhide(&mut choice);
        c.read(&choice, marks)
    }

    /// Ḥafṣ's own reading of a passage, by his defaults and without marks: what every rāwī's page is compared with, so kept.
    pub fn hafs(&self, at: Ref, stop: Option<bool>) -> Res<Arc<Vec<Word<'static>>>> {
        if let Some(w) = self.hafs.lock().unwrap().get(&(at, stop)) {
            return Ok(w.clone());
        }
        let none = Chosen::new();
        let words = Arc::new(self.e.choices(Rawi::HAFS, at, stop, &none, false)?.read(&none, false)?);
        let mut kept = self.hafs.lock().unwrap();
        if kept.len() >= HAFS_KEPT {
            kept.clear();
        }
        kept.insert((at, stop), words.clone());
        Ok(words)
    }
    /// Leaves out what is kept, so that what is asked next is read from the engine.
    pub fn forget(&self) {
        self.kept.lock().unwrap().clear();
        self.hafs.lock().unwrap().clear();
    }

    /// What may be chosen: key → value → pages, the default first.
    pub fn choices(&self, r: Rawi, at: Ref, stop: Option<bool>) -> Res<IndexMap<String, IndexMap<String, Pages>>> {
        Ok(self.passage(r, at, stop, &Chosen::new(), false)?.list())
    }

    /// What the statements give the rāwī for a key, at a word or over his whole reading.
    pub fn answer(&self, r: Rawi, key: &str, at: Option<Slot>) -> Res<Values> {
        let k = Key::parse(key).ok_or_else(|| format!("no key {key}"))?;
        let tags = at.and_then(|s| self.e.d.at(s)).map_or(Tags::NONE, |i| self.e.base[i].tags());
        let a = self.e.st.resolve(r, k, at.unwrap_or(NOWHERE), tags)?;
        let values = self.e.ways(r, &a).into_iter().collect();
        Ok(Values { values, key: a.key.to_string(), base: a.base.name().to_owned() })
    }

    /// What refuses these values together over a whole reading: each row that does, and the reading's ways where none gives
    /// them all. What is not set binds nothing.
    pub fn refused_by(&self, r: Rawi, choice: &Chosen) -> Res<Vec<Refusal>> {
        let (farsh, usul): (Vec<_>, Vec<_>) = choice.iter().partition(|(k, _)| k.starts_with("farsh:"));
        let group = |(k, v): (&String, &String)| {
            let s = k.strip_prefix("farsh:").and_then(Slot::parse).ok_or_else(|| format!("no word {k}"))?;
            Ok((s, self.e.pick(r, s, v).ok_or_else(|| format!("no value {v}"))?.key()))
        };
        let farsh: FarshRead = farsh.into_iter().map(group).collect::<Res<_>>()?;
        let one = |(k, v): (&String, &String)| {
            Ok((ChoiceKey::parse(k).ok_or_else(|| format!("no key {k}"))?, Val::parse(v).ok_or_else(|| format!("no value {v}"))?))
        };
        let sel: Selection = usul.into_iter().map(one).collect::<Res<_>>()?;
        let rows = self.e.relations.rows(r).filter_map(|row| row.refuses(&sel, &farsh, Scope::Reading, &Offered::default(), None));
        let get = |k: &str| match k.strip_prefix("farsh:") {
            Some(s) => Slot::parse(s).and_then(|s| farsh.get(&s)).map(|v| v.as_str()),
            None => ChoiceKey::parse(k).and_then(|k| sel.get(&k)).map(|v| v.name()),
        };
        Ok(rows.chain(self.e.ways_for(r).and_then(|w| w.refuses(get))).collect())
    }

    /// The words at which a rule asks a value the reader may choose: (word, the choice's key), hidden keys left out.
    pub fn sites(&self, r: Rawi, at: Ref, stop: Option<bool>) -> Res<Vec<(Slot, String)>> {
        let c = self.passage(r, at, stop, &Chosen::new(), false)?;
        let hidden = c.hidden();
        let asked = c.sites.iter().map(|i| &c.ran.asked[*i]).filter(|a| !hidden.contains(&a.answer.key));
        Ok(asked.map(|a| (c.span.all[a.i], a.answer.key.to_string())).collect())
    }

    /// For each choice the words whose text it changes from the default reading's, or why it may not be read.
    pub fn switches(&self, r: Rawi, at: Ref, stop: Option<bool>, choices: &[Chosen]) -> Res<Vec<Res<Texts>>> {
        let c = self.passage(r, at, stop, &Chosen::new(), false)?;
        let default: IndexMap<Slot, Option<String>> =
            c.read(&Chosen::new(), false)?.into_iter().map(|w| (w.slot, w.text)).collect();
        let of = |choice: &Chosen| -> Res<Texts> {
            let ws = c.read_any(choice)?;
            Ok(ws.into_iter().filter(|w| default.get(&w.slot) != Some(&w.text)).map(|w| (w.slot, w.text)).collect())
        };
        Ok(choices.iter().map(of).collect())
    }

    /// Every text a word of the passage may have ([`record::candidates`]).
    pub fn candidates(&self, r: Rawi, at: Ref, stop: Option<bool>) -> Res<record::Candidates> {
        let c = self.passage(r, at, stop, &Chosen::new(), false)?;
        let plain = c.read(&Chosen::new(), false)?;
        Ok(record::candidates(&plain, &record::switches(&c, &c.list(), &plain, &mut ())))
    }

    /// The word stopped on as the default reading has it before its stop form, where there is one to choose.
    pub fn stop_word(&self, r: Rawi, at: Ref, stop: Option<bool>) -> Res<Option<String>> {
        let c = self.passage(r, at, stop, &Chosen::new(), false)?;
        let Some(s) = c.span.stop_word() else { return Ok(None) };
        let t = write::write(&c.ran.p.words[c.span.len() - 1], &self.e.d.sign(s))?;
        Ok((!t.is_empty()).then_some(t))
    }

    /// How the last letter of the passage's stop is read.
    pub fn stop_ways(&self, r: Rawi, at: Ref, choice: &Chosen) -> Res<Option<Ways>> {
        let c = self.passage(r, at, Some(true), choice, false)?;
        let mut choice = choice.clone();
        c.unhide(&mut choice);
        c.ways(&c.resolve(&choice, false)?)
    }

    /// Every distinct result of a stop on the passage's last word that changes its hamzah.
    pub fn stop_results(&self, r: Rawi, at: Ref) -> Res<Option<Results>> {
        self.passage(r, at, Some(true), &Chosen::new(), false)?.stop_results()
    }

    /// The rāwī's readings at a farsh word: the value of `farsh:<slot>` → the options it stands for, the default first.
    pub fn farsh_texts(&self, r: Rawi, s: Slot) -> IndexMap<String, Vec<String>> {
        self.e.groups(r, s).iter().map(|g| (g.key(), g.pages(r))).collect()
    }
}

/// A key's values at a site, the default first, with their pages; the choice they are read under, and the key read.
#[derive(Clone, PartialEq, Debug, serde::Serialize)]
pub struct Values {
    pub values: IndexMap<String, Pages>,
    pub key: String,
    pub base: String,
}

pub type Texts = BTreeMap<Slot, Option<String>>;

/// `data/statements/place_wujuh.yaml`'s places: what a rāwī has at a word where it is not what he has elsewhere.
#[derive(Clone, Debug, serde::Serialize)]
pub struct Place {
    pub rawi: String,
    pub category: String,
    pub word: String,
    pub wujuh: Vec<String>,
    /// His values in the rest of the category.
    pub elsewhere: Vec<String>,
    pub cite: Option<String>,
}

pub fn places(root: &Path) -> Res<Vec<Place>> {
    #[derive(serde::Deserialize, Default)]
    struct Where {
        #[serde(default)]
        place: Vec<String>,
    }
    #[derive(serde::Deserialize)]
    struct Row {
        rule: String,
        kind: String,
        #[serde(default, rename = "where")]
        at: Where,
        values: IndexMap<String, Vec<String>>,
        cite: Option<Vec<String>>,
    }
    let rows: Vec<Row> = yaml(&root.join("data/statements/place_wujuh.yaml"))?;
    let parent = |r: &str| Rawi::parse(r)?.parent().map(|p| p.name());
    let rest = |rule: &str, r: &str| {
        let of = |x: &Row| x.values.get(r).or_else(|| x.values.get(parent(r)?)).cloned();
        rows.iter().rev().filter(|x| x.kind == "elsewhere" && x.rule == rule).find_map(of)
    };
    let mut out = vec![];
    for x in rows.iter().filter(|x| x.kind == "place") {
        let named: Ruwat = x.values.keys().filter_map(|r| Rawi::parse(r)).collect();
        let heirs = inherited(named).filter_map(|(c, p)| Some((c.name(), x.values.get(p.name())?)));
        for (r, v) in x.values.iter().map(|(r, v)| (r.as_str(), v)).chain(heirs) {
            for w in &x.at.place {
                out.push(Place {
                    rawi: r.to_owned(),
                    category: x.rule.clone(),
                    word: w.clone(),
                    wujuh: v.clone(),
                    elsewhere: rest(&x.rule, r).unwrap_or_else(|| v.clone()),
                    cite: x.cite.as_ref().map(|c| c.join(", ")).filter(|c| !c.is_empty()),
                });
            }
        }
    }
    Ok(out)
}
