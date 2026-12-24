//! Everything a reading is made from, loaded once: the data, the statements, the words before the uṣūl and the tables the
//! rules read.
use crate::choices::HafsRun;
use crate::data::{Data, Res, yaml};
use crate::joins::Joins;
use crate::rawi::{Rawi, Ruwat};
use crate::relations::Relations;
use crate::rules::{idgham, rasm, waqf};
use crate::seg::*;
use crate::slot::Slot;
use crate::span::Ref;
use crate::statements::{Edition, OrderIf, Statements};
use crate::variants::{self, Problem, Variant};
use crate::vocab::{Key, Val};
use crate::{base, ends, starts};
use foldhash::{HashMap, HashSet};
use rayon::prelude::*;
use std::path::Path;
use std::sync::{Arc, Mutex};

pub struct Engine {
    pub d: Data,
    pub st: Statements,
    /// The spine's words before the uṣūl.
    pub base: Vec<Word>,
    pub variants: HashMap<Slot, Vec<Variant>>,
    pub problems: Vec<Problem>,
    pub idgham: idgham::Table,
    pub waqf: waqf::Table,
    pub rasm: rasm::Table,
    pub joins: Joins,
    pub ends: ends::Table,
    pub starts: starts::Table,
    pub relations: Relations,
    /// The cases of the rules' tables, by name (`cases.yaml`).
    pub cases: HashMap<String, HashMap<u32, String>>,
    /// The tags of a listed place that also make a site of a rule (`listed_only` of `keys.yaml`).
    pub listed_only: Vec<Tags>,
    /// What al-Budūr states of a slot in its taḥrīrāt.
    pub tahrir: HashMap<Slot, Vec<serde_json::Value>>,
    /// Ḥafṣ's own readings of the passages read, for what the ruwāt's are compared with.
    pub(crate) hafs: Mutex<HashMap<(Ref, Option<bool>, Vec<Slot>), Arc<HafsRun>>>,
    /// By rāwī: the slots they read, in order (a slot a farsh place adds for them is in it, a word it drops is not).
    pub reads: Vec<Vec<Slot>>,
    /// By rāwī: the tag of the verse ends their reading follows, and whether they tilt the letter before hāʾ al-taʾnīth at
    /// a stop.
    pub ras_ay: Vec<Tags>,
    pub ha_tanith: Ruwat,
    /// The ruwāt who change a hamzah at a stop.
    pub waqf_hamz: Ruwat,
}

impl Engine {
    /// The place of a word of the rāwī's among all he reads.
    pub fn place(&self, r: Rawi, s: Slot) -> Res<usize> {
        self.reads[r.index()].binary_search(&s).map_err(|_| format!("{} does not read {s}", r.name()))
    }

    pub fn load(root: &Path, spine: &Path, edition: Edition) -> Res<Engine> {
        let dir = root.join("data/statements");
        let (d, st) = rayon::join(|| Data::load(root, spine), || Statements::load(root, edition));
        let (d, st) = (d?, st?);
        let base = base::all(&d)?.into_iter().map(Word::new).collect();
        let vs: Vec<_> = d.farsh.par_iter().map(|(s, _)| (*s, variants::of_slot(&d, *s))).collect();
        let (mut all, mut problems) = (HashMap::default(), vec![]);
        for (s, (v, p)) in vs {
            all.insert(s, v);
            problems.extend(p);
        }
        let first = |r, k| st.first(r, k);
        let mut ras_ay = vec![];
        let (mut ha_tanith, mut waqf_hamz) = (Ruwat::default(), Ruwat::default());
        for r in Rawi::all() {
            let count = format!("ras_ay:{}", first(r, Key::Count)?.name());
            ras_ay.push(Tags::named(&count).ok_or_else(|| format!("{count} is not a tag"))?);
            if first(r, Key::WaqfHaTanith)? != Val::None {
                ha_tanith.insert(r)
            }
            if first(r, Key::WaqfHamz)? != Val::None {
                waqf_hamz.insert(r)
            }
        }
        let mut tahrir: HashMap<Slot, Vec<serde_json::Value>> = HashMap::default();
        for t in yaml::<Option<Vec<serde_json::Value>>>(&root.join("data/tahrir/budur.yaml"))?.unwrap_or_default() {
            for s in t["place"].as_array().into_iter().flatten() {
                let s = s.as_str().and_then(Slot::parse).ok_or_else(|| format!("budur.yaml: {s} is not a slot"))?;
                tahrir.entry(s).or_default().push(t.clone());
            }
        }
        let mut listed_only = vec![];
        for (c, _) in st.keys.values().flat_map(|k| &k.order_at) {
            if let OrderIf::ListedOnly(t) = c
                && !listed_only.contains(&t.0)
            {
                listed_only.push(t.0)
            }
        }
        Ok(Engine {
            base,
            variants: all,
            problems,
            idgham: idgham::Table::load(&dir)?,
            waqf: waqf::Table::load(&dir)?,
            rasm: rasm::Table::load(&dir)?,
            joins: Joins::load(&dir)?,
            ends: ends::Table::load(&dir)?,
            starts: starts::Table::load(&dir)?,
            relations: Relations::load(&root.join("data/relations"))?,
            cases: yaml(&dir.join("cases.yaml"))?,
            listed_only,
            tahrir,
            hafs: Mutex::default(),
            reads: Rawi::all().map(|r| reads(&d, r)).collect(),
            ras_ay,
            ha_tanith,
            waqf_hamz,
            d,
            st,
        })
    }
}

fn reads(d: &Data, r: Rawi) -> Vec<Slot> {
    let empty: HashSet<Slot> = d.slots.empty.iter().filter(|e| e.readers.has(r)).map(|e| e.slot).collect();
    let mut after: HashMap<Slot, Vec<Slot>> = HashMap::default();
    for a in d.slots.added.iter().filter(|a| a.readers.has(r)) {
        after.entry(a.after).or_default().push(a.id);
    }
    let mut out = vec![];
    for w in &d.spine {
        if !empty.contains(&w.slot) {
            out.push(w.slot);
        }
        out.extend(after.get(&w.slot).into_iter().flatten());
    }
    out
}
