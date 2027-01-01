//! The stops the books state for a word beside the ordinary one: the stop with an alif, a yāʾ, a hāʾ or a hamzah that the
//! word as read in waṣl does not have, without a letter it has, or on a part of it. The last rule, on the stopped word only.
//!
//! They come from a farsh place's own stops (`stops` of its `data/farsh_text` entry) and from the chapter on stopping on
//! the rasm (wafi 179-183, idah 145-158: `waqf_rasm.yaml`), each stop there written from the word as the rāwī reads it, by
//! letters dropped and added. What a form writes stands as it is: no rule reads it.
use super::*;
use crate::data::{Data, yaml};
use crate::decode::decode;
use crate::rawi::{Rawi, Ruwat, inherit};
use crate::slot::Slot;
use crate::sound::{is, madd_letter};
use crate::text;
use foldhash::HashMap;
use indexmap::IndexMap;
use serde::Deserialize;
use std::path::Path;
use unicode_normalization::UnicodeNormalization;

pub static RULES: &[Rule] = &[Rule { name: "waqf_rasm", stratum: Stratum::F, find, act }];

/// One stop.
#[derive(Clone, Debug, PartialEq)]
pub struct Form {
    /// Its wajh in `data/labels.yaml`.
    pub label: String,
    /// The word at the stop, where a farsh place writes it; else it is written from the word as read, by the rest.
    text: Option<Vec<Seg>>,
    pub cite: String,
    write: Write,
}

/// How a stop is written from the word as read.
#[derive(Clone, Debug, Default, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
struct Write {
    /// The form's label, where it is not its name.
    label: Option<String>,
    /// The letters kept at the start (0: all), then those dropped at the end.
    #[serde(default)]
    keep: usize,
    #[serde(default)]
    cut: usize,
    /// The madd sign on the last letter kept: put there, or taken off.
    madd: Option<bool>,
    /// What is written after them.
    #[serde(default)]
    add: String,
    /// `false`: the form's own length stands, so the stop has no madd ʿāriḍ.
    lengths: Option<bool>,
}

impl Form {
    /// The form of that label; the first, for the empty one.
    pub fn chosen<'a>(fs: &'a [Form], label: &str) -> Option<&'a Form> {
        if label.is_empty() { fs.first() } else { fs.iter().find(|f| f.label == label) }
    }
    /// The word at the stop, from its segments as read.
    pub fn write(&self, w: &[Seg]) -> Vec<Seg> {
        if let Some(t) = &self.text {
            return t.clone();
        }
        let f = &self.write;
        let mut out = w.to_vec();
        if f.keep > 0 {
            out.truncate(f.keep);
        }
        out.truncate(out.len().saturating_sub(f.cut));
        if let (Some(m), Some(x)) = (f.madd, out.last_mut()) {
            x.madd = m;
        }
        out.extend(segs(&f.add).unwrap_or_default());
        out
    }
    /// The form writes the word otherwise than it is read.
    pub fn changes(&self) -> bool {
        let w = &self.write;
        self.text.is_some() || w.cut > 0 || w.keep > 0 || !w.add.is_empty() || w.madd == Some(true)
    }
    /// It is stopped on as any word is, the word it writes: a farsh place's own, or one that ends at a letter before its end.
    pub fn is_a_word(&self) -> bool {
        self.text.is_some() || (self.write.keep > 0 && self.write.cut == 0 && self.write.add.is_empty())
    }
    /// It writes something in place of the last letter alone.
    pub fn last_for_another(&self) -> bool {
        self.write.cut == 1 && !self.write.add.is_empty()
    }
    /// A madd letter is left before the letter stopped on (the madd ʿāriḍ of the stop).
    pub fn arid(&self, w: &[Seg]) -> bool {
        if self.write.lengths == Some(false) {
            return false;
        }
        let out = self.write(w);
        let n = out.len();
        n > 1 && madd_letter(&out, n - 2) && !madd_letter(&out, n - 1)
    }
}

/// A text's segments, the marks in the writer's order.
fn segs(t: &str) -> Res<Vec<Seg>> {
    Ok(decode(t)?.segs.into_iter().map(|s| Seg { order: None, ..s }).collect())
}

/// A word as the table names it: without the signs of the boundary after it, its marks in one order.
pub(crate) fn plain(t: &str) -> String {
    t.chars().filter(|c| !text::is_pause(*c) && *c != '\u{6dc}').nfc().collect::<String>().trim().to_owned()
}

struct Row {
    after_fath: bool,
    who: Vec<(Ruwat, Vec<Form>)>,
}

/// `waqf_rasm.yaml`.
#[derive(Default)]
pub struct Table {
    rows: Vec<Row>,
    at: HashMap<Slot, Vec<usize>>,
    words: HashMap<String, Vec<usize>>,
    ends: Vec<(String, usize)>,
    /// The farsh readings that are read joined alone, and whose.
    joined_only: Vec<(String, Ruwat)>,
}

impl Table {
    /// `tags`: the `tags.yaml` beside it.
    pub fn load(dir: &Path, tags: &IndexMap<String, Vec<Slot>>) -> Res<Table> {
        #[derive(Deserialize)]
        struct File {
            write: IndexMap<String, Write>,
            rows: Vec<RowFile>,
            #[serde(default)]
            joined_only: Vec<JoinedOnly>,
        }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct JoinedOnly {
            id: String,
            #[serde(default, rename = "what")]
            _what: String,
            words: Vec<String>,
            readers: String,
            #[serde(rename = "cite")]
            _cite: Vec<String>,
        }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct RowFile {
            id: String,
            #[serde(default, rename = "what")]
            _what: String,
            #[serde(default)]
            place: Vec<Slot>,
            tag: Option<String>,
            #[serde(default)]
            words: Vec<String>,
            #[serde(default)]
            ends: Vec<String>,
            #[serde(default)]
            after_fath: bool,
            who: Vec<Who>,
        }
        #[derive(Deserialize)]
        struct Who {
            readers: String,
            forms: Vec<String>,
            cite: Vec<String>,
        }
        let f: File = yaml(&dir.join("waqf_rasm.yaml"))?;
        let mut t = Table::default();
        for (name, w) in &f.write {
            segs(&w.add).map_err(|e| format!("waqf_rasm.yaml: {name}: {e}"))?;
        }
        for (i, r) in f.rows.into_iter().enumerate() {
            let bad = |what: &str| format!("waqf_rasm.yaml: {}: {what}", r.id);
            let mut who = vec![];
            for g in &r.who {
                let mut forms = vec![];
                for x in &g.forms {
                    let w = f.write.get(x).ok_or_else(|| bad(x))?.clone();
                    let label = w.label.clone().unwrap_or_else(|| x.clone());
                    forms.push(Form { label, text: None, cite: g.cite.join("; "), write: w });
                }
                who.push((Ruwat::named(&g.readers).ok_or_else(|| bad(&g.readers))?, forms));
            }
            inherit(who.iter_mut().map(|w| &mut w.0));
            let tagged = match &r.tag {
                None => &vec![],
                Some(x) => tags.get(x).ok_or_else(|| bad(x))?,
            };
            r.place.iter().chain(tagged).for_each(|s| t.at.entry(*s).or_default().push(i));
            r.words.iter().for_each(|x| t.words.entry(plain(x)).or_default().push(i));
            t.ends.extend(r.ends.iter().map(|x| (plain(x), i)));
            t.rows.push(Row { after_fath: r.after_fath, who });
        }
        for r in f.joined_only {
            let who = Ruwat::named(&r.readers).ok_or_else(|| format!("waqf_rasm.yaml: {}: {}", r.id, r.readers))?.heirs();
            t.joined_only.extend(r.words.iter().map(|x| (plain(x), who)));
        }
        Ok(t)
    }

    /// The rāwī does not stop with this reading of the word, which he has joined.
    pub fn joined_only(&self, r: Rawi, text: &str) -> bool {
        let t = plain(text);
        self.joined_only.iter().any(|(x, who)| who.has(r) && *x == t)
    }

    /// The rāwī's stops at the slot, where he reads `text`: the first his default; none where he stops in the ordinary way.
    pub fn forms(&self, d: &Data, r: Rawi, slot: Slot, text: &str) -> Res<Vec<Form>> {
        let own = d.farsh.get(&slot).and_then(|f| f.stops.as_ref()).into_iter().flatten().filter(|s| s.readers.has(r));
        let own = own
            .map(|s| {
                let text = s.text.as_deref().map(segs).transpose()?;
                // (no text: the stop is the word as read)
                Ok(Form { label: s.form.clone(), text, cite: s.cite.clone(), write: Write::default() })
            })
            .collect::<Res<Vec<Form>>>()?;
        if !own.is_empty() {
            return Ok(own);
        }
        let t = plain(text);
        let ends = self.ends.iter().filter(|(e, _)| t.ends_with(e.as_str())).map(|(_, i)| i);
        let rows = self.at.get(&slot).into_iter().flatten().chain(self.words.get(&t).into_iter().flatten()).chain(ends);
        for row in rows.map(|i| &self.rows[*i]) {
            if row.after_fath && !after_fath(text)? {
                continue;
            }
            // (a rāwī two groups of a row name: the last)
            if let Some((_, f)) = row.who.iter().rev().find(|(w, _)| w.has(r))
                && !f.is_empty()
            {
                return Ok(f.clone());
            }
        }
        Ok(vec![])
    }
}

fn after_fath(text: &str) -> Res<bool> {
    let w = segs(text)?;
    let n = w.len();
    Ok(n > 1 && is(&w[n - 1], 'ت') && w[n - 2].vowel == Some(Vowel::A))
}

fn find(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let here = !w.is_empty() && !ctx.p.rasm.is_empty() && ctx.p.stops.contains(&ctx.i);
    if here { vec![Site::new(Key::Waqf, w.len() - 1)] } else { vec![] }
}

fn act(ctx: &mut Ctx, _: Site, _: Val) -> Option<Touched> {
    let out = Form::chosen(&ctx.p.rasm, &ctx.p.form)?.write(ctx.word());
    let i = ctx.i;
    let touched = (0..out.len()).map(|j| (i, j)).collect();
    ctx.word_mut().segs = out;
    Some(touched)
}
