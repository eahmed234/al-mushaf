//! How a reading starts on a word, where that is not the word as it is read joined (`starts.yaml`), and where it starts again
//! after a stop where that is not at the next word.
//!
//! A form is a start's alone: no passage read joined asks it, and a passage begun on the word reads it only under its part of
//! a choice (`start:<key>@<slot>`). The values it sets stand before the reader's own: a sākin hamzah after hamzat al-waṣl is
//! a madd letter for every reader at a start (wafi 77, 103), one who keeps it joined too.
//!
//! A start from the lām (`drop_wasl`) keeps the alif for the rasm, with the round zero of a letter not read. No page draws it
//! (wafi 108-109 spells the sound); the sign is the muṣḥaf's own for a written letter that is silent.
use crate::choices::Choices;
use crate::data::{Res, yaml};
use crate::engine::Engine;
use crate::rawi::{Rawi, Ruwat, inherit};
use crate::records::Word;
use crate::slot::Slot;
use crate::span::{Chosen, Ref};
use crate::text::{self, WASL, ZERO};
use foldhash::HashMap;
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use std::path::Path;

/// A start on a word.
#[derive(Clone, Debug, Default, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Form {
    /// Its wajh of `start` in `data/labels.yaml`; none: the word's one start, with no name.
    pub label: Option<String>,
    #[serde(default)]
    set: IndexMap<String, String>,
    /// The rāwī whose reading of the word it is.
    #[serde(rename = "as")]
    reader: Option<Rawi>,
    text: Option<String>,
    #[serde(default)]
    drop_wasl: bool,
}

impl Form {
    /// The start sets the value of this key itself: no choice of the reader's reaches it on the word.
    pub fn sets(&self, key: &str) -> bool {
        self.set.contains_key(key)
    }
    /// The form as a part of a choice.
    pub fn choice(&self, s: Slot) -> Chosen {
        let sets = self.set.iter().map(|(k, v)| (format!("start:{k}@{s}"), v.clone()));
        let own = self.reader.map(|r| (format!("start:as@{s}"), r.name().to_owned()));
        sets.chain(own).chain(self.text.clone().map(|t| (format!("start:text@{s}"), t))).collect()
    }
    /// The word read under it, with what it does to the writing.
    pub fn written<'e>(&self, mut w: Word<'e>) -> Res<Word<'e>> {
        if self.drop_wasl {
            let t = w.text.as_deref().and_then(|t| t.strip_prefix(WASL));
            let rest = t.ok_or_else(|| format!("{}: no hamzat al-waṣl to leave at the start", w.slot))?;
            w.text = Some(format!("ا{ZERO}{rest}"));
        }
        Ok(w)
    }
}

/// The words a row names by what stands at their start.
#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum When {
    /// A hamzat al-waṣl before a sākin hamzah.
    WaslHamzah,
    /// The same with the hamzah on the line.
    WaslHamzahLine,
    /// A hamzah whose vowel the rāwī moved onto the lām of al-.
    NaqlAl,
}
impl When {
    fn is(self, w: &Word) -> bool {
        let mut t = w.text.as_deref().unwrap_or("").chars();
        let (a, b) = (t.next(), t.next());
        a == Some(WASL)
            && match self {
                When::WaslHamzah => b != Some('ء') && w.rules.iter().any(|r| r.cat == "ibdal_sakin"),
                When::WaslHamzahLine => b == Some('ء'),
                When::NaqlAl => w.rules.iter().any(|r| matches!(r.cat, "naql" | "naql_listed") && r.chosen == "naql"),
            }
    }
}

struct Row {
    place: Vec<Slot>,
    when: Option<When>,
    who: Vec<Who>,
}
struct Who {
    readers: Ruwat,
    forms: Vec<Form>,
    cite: Vec<String>,
}
/// Where a reading starts again after a stop.
struct Again {
    place: Vec<Slot>,
    /// Only after the stop of this name.
    form: Option<String>,
    /// None: at the word stopped on.
    from: Option<Slot>,
    /// Inside the word, after so many of its letters.
    keep: Option<usize>,
    who: Vec<(Ruwat, Vec<String>)>,
}

/// `starts.yaml`.
#[derive(Default)]
pub struct Table {
    /// The rows that name places, then those that say when.
    rows: Vec<Row>,
    again: Vec<Again>,
}

impl Table {
    pub fn load(dir: &Path) -> Res<Table> {
        #[derive(Deserialize)]
        struct InWho {
            readers: String,
            #[serde(default)]
            forms: Vec<String>,
            cite: Vec<String>,
        }
        #[derive(Deserialize)]
        struct InRow {
            id: String,
            #[serde(default)]
            place: Vec<Slot>,
            when: Option<When>,
            who: Vec<InWho>,
        }
        #[derive(Deserialize)]
        struct InAgain {
            id: String,
            place: Vec<Slot>,
            from: String,
            form: Option<String>,
            keep: Option<usize>,
            who: Vec<InWho>,
        }
        #[derive(Deserialize)]
        struct File {
            forms: HashMap<String, Form>,
            rows: Vec<InRow>,
            resume: Vec<InAgain>,
        }
        let f: File = yaml(&dir.join("starts.yaml"))?;
        let readers = |id: &str, w: &InWho| {
            Ruwat::named(&w.readers).ok_or_else(|| format!("starts.yaml {id}: {:?} names no rāwī", w.readers))
        };
        let mut rows = vec![];
        for r in f.rows {
            let mut who = vec![];
            for w in r.who {
                let form = |n: &String| f.forms.get(n).cloned().ok_or_else(|| format!("starts.yaml {}: no form {n}", r.id));
                who.push(Who {
                    readers: readers(&r.id, &w)?,
                    forms: w.forms.iter().map(form).collect::<Res<_>>()?,
                    cite: w.cite,
                });
            }
            inherit(who.iter_mut().map(|w| &mut w.readers));
            rows.push(Row { place: r.place, when: r.when, who });
        }
        rows.sort_by_key(|r| r.when.is_some());
        let mut again = vec![];
        for r in f.resume {
            let from = match r.from.as_str() {
                "self" => None,
                s => Some(Slot::parse(s).ok_or_else(|| format!("starts.yaml {}: {s:?} is not a slot", r.id))?),
            };
            let mut who = r.who.into_iter().map(|w| Ok((readers(&r.id, &w)?, w.cite))).collect::<Res<Vec<_>>>()?;
            inherit(who.iter_mut().map(|w| &mut w.0));
            again.push(Again { place: r.place, form: r.form, from, keep: r.keep, who });
        }
        Ok(Table { rows, again })
    }
    /// The forms of a start on the word, his default first, with their pages; none where he starts on it as he reads a
    /// passage that begins there. `word`: that read of it.
    fn named(&self, r: Rawi, word: &Word) -> Option<&Who> {
        let is = |x: &Row| match x.when {
            None => x.place.contains(&word.slot),
            Some(when) => when.is(word),
        };
        self.rows.iter().filter(|x| is(x)).find_map(|x| x.who.iter().find(|w| w.readers.has(r)))
    }
}

/// Where he starts again.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Resume {
    pub slot: Slot,
    /// The rest of the word, where he starts inside it.
    pub text: Option<String>,
    pub cites: Vec<String>,
}

#[derive(Clone, Debug, Serialize)]
pub struct Start<'e> {
    pub label: Option<String>,
    pub cites: Vec<String>,
    pub text: Option<String>,
    pub word: Word<'e>,
    /// The form as a part of a choice, for a passage begun so.
    pub choice: Chosen,
}

/// A passage begun on a word in one of its forms.
pub struct Begun<'e> {
    /// With no name and nothing set where he starts on the word as he reads it.
    pub form: Form,
    pub cites: Vec<String>,
    pub passage: Choices<'e>,
    pub words: Vec<Word<'e>>,
}

impl Engine {
    /// A passage read by each way he starts on its first word, his default first.
    pub fn begun(&self, r: Rawi, at: Ref, stop: Option<bool>) -> Res<Vec<Begun<'_>>> {
        self.begun_by(r, at, stop, usize::MAX)
    }
    /// The same by his default way alone.
    pub fn begun_first(&self, r: Rawi, at: Ref, stop: Option<bool>) -> Res<Begun<'_>> {
        self.begun_by(r, at, stop, 1)?.pop().ok_or_else(|| format!("{}: no way to start on the word", r.name()))
    }
    /// By the first `ways` of them.
    fn begun_by(&self, r: Rawi, at: Ref, stop: Option<bool>, ways: usize) -> Res<Vec<Begun<'_>>> {
        let none = Chosen::new();
        let passage = self.choices(r, at, stop, &none, true)?;
        let words = passage.read(&none, true)?;
        let first = words.first().ok_or_else(|| format!("{}: a passage with no word to start on", r.name()))?;
        let (s, Some(who)) = (first.slot, self.starts.named(r, first)) else {
            return Ok(vec![Begun { form: Form::default(), cites: vec![], passage, words }]);
        };
        let start = |f: &Form| {
            let choice = f.choice(s);
            let passage = self.choices(r, at, stop, &choice, true)?;
            let mut words = passage.read(&choice, true)?;
            let first = f.written(words.remove(0))?;
            words.insert(0, first);
            Ok(Begun { form: f.clone(), cites: who.cite.clone(), passage, words })
        };
        who.forms.iter().take(ways).map(start).collect()
    }

    /// Every start on the word, the default first; one with no label where he starts on it as he reads it. The passage read
    /// is the āyah from the word on, joined to what follows.
    pub fn starts(&self, r: Rawi, s: Slot) -> Res<Vec<Start<'_>>> {
        fn start(mut b: Begun<'_>) -> Start<'_> {
            let word = b.words.swap_remove(0);
            let choice = b.form.choice(word.slot);
            Start { label: b.form.label, cites: b.cites, text: word.text.clone(), word, choice }
        }
        Ok(self.begun(r, Ref::from_word(s), Some(false))?.into_iter().map(start).collect())
    }

    /// Where he starts again after a stop on the word (`waqf`: its form), where that is not at the next word.
    pub fn resumes(&self, r: Rawi, s: Slot, waqf: Option<&str>) -> Res<Option<Resume>> {
        let of = |a: &Again| a.place.contains(&s) && a.form.as_deref().is_none_or(|f| Some(f) == waqf);
        let who = |a: &Again| a.who.iter().find(|w| w.0.has(r)).map(|w| w.1.clone());
        let Some((a, cites)) = self.starts.again.iter().filter(|a| of(a)).find_map(|a| Some((a, who(a)?))) else {
            return Ok(None);
        };
        let text = match a.keep {
            None => None,
            Some(n) => {
                let none = Chosen::new();
                let ws = self.choices(r, Ref::from_word(s), Some(false), &none, false)?.read(&none, false)?;
                let cs = text::clusters(ws[0].text.as_deref().unwrap_or(""));
                Some(text::join(&cs[n.min(cs.len())..]))
            }
        };
        Ok(Some(Resume { slot: a.from.unwrap_or(s), text, cites }))
    }
}
