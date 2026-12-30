//! What is wrong with stop data: each check reads the stops of a page, or a whole bundle, and returns what it found.
//!
//! [`Whole`] and [`next_word_rules`] ask the engine; the others read the data alone, with the pack's items beside it.
use super::*;

/// A page's own items, by word: the pack's.
pub type Base = HashMap<Slot, WordItem<At>>;

/// The items of a pack's view.
pub fn base_of(v: &View<At>) -> Base {
    v.words().map(|w| (w.slot, w.clone())).collect()
}

// --- the stops against whole āyāt ------------------------------------------------------------------------------------

/// A fault of a page's stops.
#[derive(Clone, PartialEq, Debug)]
pub enum Fault {
    /// They are made against another view than the pack's.
    Base { stops: String, pack: String },
    /// A form of the stop on a word draws these words otherwise than the whole passages do.
    Differs { x: Slot, label: Option<String>, at: Vec<Slot> },
    /// The stops of the page together draw these words otherwise than the passages from each stop to the next do.
    Together { stops: usize, at: Vec<Slot> },
    /// The stops of the page do not say how it is with all of them.
    Unsaid(String),
}
impl fmt::Display for Fault {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        match self {
            Fault::Base { stops, pack } => write!(f, "base {stops} is not the pack page's view ({pack})"),
            Fault::Differs { x, label, at } => {
                let label = label.as_deref().unwrap_or("stop");
                write!(f, "{x} {label}: differs from the whole passages at {at:?}")
            }
            Fault::Together { stops, at } => write!(f, "{stops} stops together: differ from the passages between them at {at:?}"),
            Fault::Unsaid(why) => write!(f, "stops together: {why}"),
        }
    }
}

/// The words of a stop and of the start after it, to put in a page.
fn by_slot<'w>(read: [Option<&'w Words>; 2]) -> Put<'w> {
    read.into_iter().flatten().flatten().map(|w| (w.slot, w)).collect()
}

/// A page read for its stops from whole passages: from the beginning of what the page reads to the word stopped on, and
/// from the word after that to the end of it, read as the page reads its end.
pub struct Whole<'a, 'r> {
    own: &'r Reads,
    hafs: &'r Reads,
    canvas: Canvas<'a>,
}

impl<'a, 'r> Whole<'a, 'r> {
    pub fn new(x: &'a Render, own: &'r Reads, hafs: &'r Reads, page: u32) -> Res<Whole<'a, 'r>> {
        Ok(Whole { own, hafs, canvas: Canvas::new(x, own, hafs, page)? })
    }

    /// For each form of the stop on `x` (none: the default), the items that are not the page's own; none for a form the
    /// engine refuses.
    pub fn truth(&self, x: Slot, labels: &[Option<&str>]) -> Res<Vec<Option<Drawn<WordItem<At>>>>> {
        self.read(x, labels.iter().map(|l| (*l, l.map(waqf).unwrap_or_default())))
    }
    /// The same for the forms read with these choices.
    fn read<'l>(
        &self,
        x: Slot,
        forms: impl Iterator<Item = (Option<&'l str>, Chosen)>,
    ) -> Res<Vec<Option<Drawn<WordItem<At>>>>> {
        let (page, r, e) = (&self.canvas, self.own.rawi, self.own.e);
        let ends = |w: &Words| w.first().zip(w.last()).map(|(a, b)| (a.slot, b.slot)).ok_or("a page with no word");
        let (first, last) = ends(&page.words)?;
        let c = e.choices(r, Ref::words(first, x), Some(true), &Chosen::new(), true)?;
        let after = |r: &Reads, last: Slot| r.next(x).filter(|y| *y <= last);
        let from = |r: &Reads, last: Slot| {
            after(r, last).map(|y| r.read_begun(Read { at: Ref::words(y, last), stop: page.read.stop })).transpose()
        };
        let start = from(self.own, last)?;
        let (his, his_start) = if self.hafs.has(x) {
            let (first, last) = ends(&page.hafs)?;
            (Some(self.hafs.read(Read { at: Ref::words(first, x), stop: Some(true) })?), from(self.hafs, last)?)
        } else {
            (None, None)
        };
        let mut out = vec![];
        for (label, chosen) in forms {
            let Ok(read) = c.resolve(&chosen, true) else {
                out.push(None);
                continue;
            };
            let words = c.words(&read, true)?;
            // (where he starts again elsewhere, the word after the stop is no start)
            let on = e.resumes(r, x, label)?.is_none();
            let mine = by_slot([Some(&words), start.as_deref().filter(|_| on)]);
            let theirs = by_slot([his.as_deref(), his_start.as_deref().filter(|_| on)]);
            let mut items = page.with(&mine, &theirs)?;
            writing_only(&mut items, x, &hamzah_rules(&c, &read)?);
            let changed = items.into_iter().zip(&page.base).filter(|(a, b)| a != *b);
            out.push(Some(changed.map(|(a, _)| (a.slot, a)).collect()));
        }
        Ok(out)
    }

    /// Where another value of [`SAID`] does more to a stop on `x` than [`said`] writes. `truth`: its forms by the default.
    fn said(&self, x: Slot, stop: Option<&Stop>, labels: &[Option<&str>], truth: &[Option<Drawn<WordItem<At>>>]) -> Res<Vec<Fault>> {
        let keys = stop.iter().flat_map(|s| &s.keys).filter(|k| k.0 == SAID);
        let mut out = vec![];
        for v in keys.flat_map(|k| k.1.iter().skip(1)) {
            let chosen = labels.iter().map(|l| {
                let mut c = l.map(waqf).unwrap_or_default();
                c.insert(SAID.into(), v.clone());
                (*l, c)
            });
            for ((label, got), by_default) in labels.iter().zip(self.read(x, chosen)?).zip(truth) {
                // (refused with another option at its default: a client's reader has then chosen that one too)
                let (Some(got), Some(by_default)) = (got, by_default) else { continue };
                // (a sūrah's last word is on the page as stopped on, so the default draws nothing)
                let mut want = by_default.clone();
                let base = self.canvas.place.get(&x).map(|i| &self.canvas.base[*i]);
                if let Some(mut w) = want.get(&x).or(base).filter(|w| w.rules.iter().any(|r| r.cat == SAID)).cloned() {
                    said(&mut w, v);
                    want.insert(x, w);
                }
                if got != want {
                    let at = got.keys().chain(want.keys()).filter(|s| got.get(*s) != want.get(*s));
                    let at: BTreeSet<Slot> = at.copied().collect();
                    let label = format!("{}{SAID}={v}", label.map(|l| format!("{l} ")).unwrap_or_default());
                    out.push(Fault::Differs { x, label: Some(label), at: at.into_iter().collect() });
                }
            }
        }
        Ok(out)
    }

    /// The faults of the page's stops beside its pack's view: of every form of the stop on each word asked for (every
    /// word of the page where none is), also on one the data has no stop for.
    pub fn check(&self, got: &PageStops, pack: &View<At>, words: Option<&[Slot]>) -> Res<Vec<Fault>> {
        let mut out = vec![];
        let of = base_hash(pack)?;
        if got.base != of {
            out.push(Fault::Base { stops: got.base.clone(), pack: of });
        }
        let base = base_of(pack);
        let all: Vec<Slot> = pack.words().map(|w| w.slot).collect();
        let none = [Form(None, vec![], Some(Drawn::new()))];
        for x in words.unwrap_or(&all) {
            let forms = got.stops.get(x).map_or(&none[..], |s| &s.forms);
            let labels: Vec<Option<&str>> = forms.iter().map(|f| f.0.as_deref()).collect();
            let truth = self.truth(*x, &labels)?;
            // (the word by each value of its own option: the form's words with the value's over them)
            let by = got.stops.get(x).and_then(|s| s.by.as_ref());
            let values = by.iter().flat_map(|b| b.1.iter().map(|v| (None, Chosen::from([(b.0.clone(), v.0.clone())]))));
            let by_truth = self.read(*x, values)?;
            let over = |(value, _, drawn): &(String, Vec<String>, Drawn<Delta>)| {
                let form = forms[0].2.iter().flatten().chain(drawn).map(|(s, d)| (*s, d.clone())).collect();
                Form(Some(value.clone()), vec![], Some(form))
            };
            let by: Vec<_> = by.iter().flat_map(|b| b.1.iter().map(over)).collect();
            out.extend(self.said(*x, got.stops.get(x), &labels, &truth)?);
            for (form, want) in forms.iter().zip(truth).chain(by.iter().zip(by_truth)) {
                let refused = form.2.is_none() != want.is_none();
                // (a word drawn that is not on the page is a difference too)
                let have: BTreeMap<Slot, Option<WordItem<At>>> =
                    form.2.iter().flatten().map(|(s, d)| (*s, base.get(s).map(|b| d.on(b)))).collect();
                let want: BTreeMap<Slot, Option<WordItem<At>>> =
                    want.into_iter().flatten().map(|(s, i)| (s, Some(i))).collect();
                if refused || have != want {
                    let at = have.keys().chain(want.keys()).filter(|s| have.get(s) != want.get(s));
                    let at: BTreeSet<Slot> = at.copied().collect();
                    out.push(Fault::Differs { x: *x, label: form.0.clone(), at: at.into_iter().collect() });
                }
            }
        }
        Ok(out)
    }
}

/// The words of a page from one stop to the next, each passage read whole, and of each stop the rules it does not read.
type Passages = (Words, Vec<(Slot, Unread)>);

impl Whole<'_, '_> {
    /// The page read with a stop on each of these words: from its beginning to the first of them, from the word after it to
    /// the next, and on from the last as the page ends.
    fn passages(&self, r: &Reads, words: &Words, on: &[Slot]) -> Res<Passages> {
        let (Some(first), Some(last)) = (words.first(), words.last()) else { return Err("a page with no word".into()) };
        let (mut from, mut begun) = (Some(first.slot), false);
        let (mut out, mut gone) = (vec![], vec![]);
        for x in on.iter().filter(|x| r.has(**x)) {
            // (the page is read from an āyah before it, so the word before it is read too)
            let y = from.ok_or_else(|| format!("{x}: no word to start on"))?;
            let (w, g) = r.passage(y, *x, begun)?;
            out.extend(w);
            gone.push((*x, g));
            // (after a sūrah's last word the next sūrah goes on as the page has it)
            begun = r.next(*x).is_some();
            from = r.at(*x).and_then(|i| r.order.get(i + 1)).copied();
        }
        if let Some(y) = from.filter(|y| *y <= last.slot) {
            let at = Read { at: Ref::words(y, last.slot), stop: self.canvas.read.stop };
            out.extend((if begun { r.read_begun(at) } else { r.read(at) })?.iter().cloned());
        }
        Ok((out, gone))
    }

    /// The faults of the page's stops drawn together: on each āyah's end, and on every word with a sign as well, both also
    /// with a stop on the word before the page.
    pub fn check_together(&self, got: &PageStops) -> Res<Vec<Fault>> {
        let page = &self.canvas;
        let mut ends = HashSet::default();
        let mut last = None;
        for i in page.view.lines.iter().filter_map(|l| l.items.as_ref()).flatten() {
            match i {
                Item::Word(w) => last = Some(w.slot),
                Item::Ayah { .. } => ends.extend(last),
                _ => {}
            }
        }
        let signed = signed(page.x, &page.view);
        // (where he starts again elsewhere, the word after the stop is no start)
        let goes_on = |x: &Slot| got.stops.get(x).is_some_and(|s| s.again.get(s.default).is_none_or(|a| a.is_none()));
        let before = got.before.as_ref().map(|b| b.0);
        let mut out = vec![];
        for of in [ends, signed] {
            let mut on: Vec<Slot> = page.base.iter().map(|w| w.slot).filter(|s| of.contains(s) && goes_on(s)).collect();
            on.splice(0..0, before);
            let (mine, gone) = self.passages(self.own, &page.words, &on)?;
            let (his, _) = self.passages(self.hafs, &page.hafs, &on)?;
            let mut want = page.with(&by_slot([Some(&mine), None]), &by_slot([Some(&his), None]))?;
            gone.iter().for_each(|(x, g)| writing_only(&mut want, *x, g));
            match got.together(&page.base, &on) {
                Err(why) => out.push(Fault::Unsaid(why)),
                Ok(have) => {
                    let at: Vec<Slot> = have.iter().zip(&want).filter(|(a, b)| a != b).map(|(a, _)| a.slot).collect();
                    if !at.is_empty() {
                        out.push(Fault::Together { stops: on.len(), at });
                    }
                }
            }
        }
        Ok(out)
    }
}

/// A rule the stop data lists on a stopped word.
#[derive(Clone, PartialEq, Debug)]
pub struct Listed {
    pub x: Slot,
    pub label: Option<String>,
    pub category: String,
}
impl fmt::Display for Listed {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "{} {}: {}", self.x, self.label.as_deref().unwrap_or("stop"), self.category)
    }
}

/// The word's own rules in an item: not those of a word before the page that the item carries.
fn own_rules(it: &WordItem<At>) -> impl Iterator<Item = &Own> {
    it.rules.iter().filter(|r| r.slot.is_none_or(|s| s == it.slot))
}

/// The rules listed on a stopped word that it has only because a word follows it: the engine does not give them where
/// the same passage has nothing after it. The hāʾ's listed rule is not asked there, and in أرجئه (7:111:2, 26:36:2) it writes
/// a sākin hamzah (wafi 71): a rule of a hamzah that the item writes and the word alone does not is no fault.
pub fn next_word_rules(own: &Reads, got: &PageStops, base: &Base) -> Res<Vec<Listed>> {
    let mut out = vec![];
    for (x, stop) in &got.stops {
        let Some(b) = base.get(x).filter(|_| own.has(*x)) else { continue };
        let at = Ref::words(own.from(*x)?, *x).alone();
        let c = own.e.choices(own.rawi, at, Some(true), &Chosen::new(), false)?;
        for Form(label, _, drawn) in &stop.forms {
            let Some(drawn) = drawn else { continue };
            let it = drawn.get(x).map(|d| d.on(b));
            let listed: BTreeSet<&str> = own_rules(it.as_ref().unwrap_or(b)).map(|r| &*r.cat).collect();
            let Ok(read) = c.resolve(&label.as_deref().map(waqf).unwrap_or_default(), false) else { continue };
            let words = c.words(&read, false)?;
            let last = words.last().ok_or_else(|| format!("{x}: no word stopped on"))?;
            let alone: BTreeSet<&str> = last.rules.iter().map(|r| r.cat).collect();
            let more = last.text.as_deref().is_some_and(|t| hamzahs(it.as_ref().unwrap_or(b)) > written(t));
            let rest = listed.difference(&alone).filter(|c| !(more && hamzah_site(c) == Some(Site::At)));
            out.extend(rest.map(|c| Listed { x: *x, label: label.clone(), category: c.to_string() }));
        }
    }
    Ok(out)
}

// --- the data alone --------------------------------------------------------------------------------------------------

/// The names of the bundle's stop forms, of its ways to start on the next word, and of the values of the options that only
/// a stop draws (those in the table of their own key), that `data/labels.yaml` does not give.
pub fn unlabelled(b: &Bundle, l: &Labels) -> BTreeSet<String> {
    let rows = || b.pages.values().flat_map(|p| p.stops.values());
    let forms = rows().flat_map(|s| &s.forms).filter_map(|f| f.0.as_ref()).map(|n| (n, WAQF));
    let starts = rows().flat_map(|s| &s.starts).filter_map(|f| f.0.as_ref()).map(|n| (n, START));
    let all: BTreeSet<(&String, &str)> = forms.chain(starts).collect();
    let none = all.into_iter().filter(|(n, table)| l.of(n, Some(table)).is_none()).map(|(n, _)| n.clone());
    let values = rows().flat_map(|s| &s.by).flat_map(|b| b.1.iter().map(|v| (&b.0, &v.0)));
    let named = |key: &str, v: &str| {
        let own = l.table(key.split_once('@').map_or(key, |k| k.0));
        own.is_some_and(|t| t.wujuh.iter().any(|w| w.id == v)) && b.by_names.get(key).is_some_and(|n| n.contains_key(v))
    };
    let values = values.filter(|(k, v)| !named(k, v)).map(|(k, v)| format!("{k} {v}"));
    none.chain(values).collect()
}

/// How a stop form contradicts a rule.
#[derive(Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord, Debug)]
pub enum Against {
    /// The form writes fewer hamzahs than waṣl, and more rules say that one is pronounced than it still writes.
    Pronounced,
    /// The form's name says the length of the madd, and the word lists the muttaṣil.
    Length,
    /// The form keeps the hamzah, and the rule turns it into a letter.
    Tahqiq,
}
#[derive(Clone, PartialEq, Debug)]
pub struct Contradiction {
    pub page: u32,
    pub against: Against,
    pub rule: Listed,
}
impl fmt::Display for Contradiction {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "p{} {} ({:?})", self.page, self.rule, self.against)
    }
}

/// A hamzah as written: on the line, on a seat, above or below.
fn written(text: &str) -> usize {
    let is = |c: &char| matches!(c, '\u{621}' | '\u{623}'..='\u{626}' | '\u{654}' | '\u{655}');
    text.chars().filter(is).count()
}
fn hamzahs(it: &WordItem<At>) -> usize {
    it.text.as_deref().map_or(0, written)
}

/// The rules a stopped word lists that its form contradicts. The data does not say which letter a rule is of: one of a
/// hamzah beside another that the form keeps is let through, so `Pronounced` sees a word whose every changed hamzah is
/// still said to be pronounced.
pub fn contradictions(b: &Bundle, mut base: impl FnMut(u32) -> Res<Rc<Base>>) -> Res<Vec<Contradiction>> {
    let mut out = vec![];
    for (n, page) in &b.pages {
        let base = base(*n)?;
        for (x, stop) in &page.stops {
            let Some(wasl) = base.get(x) else { continue };
            for Form(label, _, drawn) in &stop.forms {
                let Some(drawn) = drawn else { continue };
                let read = drawn.get(x).map(|i| Ok::<_, String>(item(b, *i)?.on(wasl))).transpose()?;
                let it = read.as_ref().unwrap_or(wasl);
                let parts: Vec<&str> = label.iter().flat_map(|l| l.split('+')).collect();
                let left = hamzahs(it);
                let of_hamzah = |r: &&Own| hamzah_site(&r.cat).is_some();
                let mut add = |against, r: &Own| {
                    let rule = Listed { x: *x, label: label.clone(), category: r.cat.to_string() };
                    out.push(Contradiction { page: *n, against, rule })
                };
                let said: Vec<&Own> = own_rules(it).filter(of_hamzah).filter(|r| r.wajh == "tahqiq").collect();
                if left < hamzahs(wasl) && said.len() > left {
                    said.iter().for_each(|r| add(Against::Pronounced, r));
                }
                for r in own_rules(it) {
                    if r.cat == "muttasil" && parts.iter().any(|p| ["_madd", "_tawassut", "_qasr"].iter().any(|l| p.ends_with(l))) {
                        add(Against::Length, r);
                    }
                    if parts.contains(&"tahqiq") && of_hamzah(&r) && r.wajh.starts_with("ibdal") {
                        add(Against::Tahqiq, r);
                    }
                }
            }
        }
    }
    Ok(out)
}

fn item(b: &Bundle, i: usize) -> Res<&Delta> {
    b.items.get_index(i).ok_or_else(|| format!("the bundle has no item {i}"))
}

/// An option of a rāwī's catalogue (`options/RAWI.json`), as far as it names values.
#[derive(Clone, Debug, Deserialize)]
pub struct Named {
    pub key: String,
    pub category: Option<String>,
    #[serde(default)]
    pub labels: IndexMap<String, serde::de::IgnoredAny>,
}
#[derive(Clone, Debug, Deserialize)]
pub struct Catalogue {
    pub keys: Vec<Named>,
}

/// The rules of the stopped words, by category and value, that the word card cannot name: neither the bundle does, nor
/// an option of the rāwī's catalogue for the place, the category, or another place of it (the card's own lookup,
/// `web/src/labels.ts`). A farsh feature is named by the card itself.
pub fn unlabelled_rules(b: &Bundle, c: &Catalogue) -> Res<BTreeSet<(String, String)>> {
    let mut out = BTreeSet::new();
    for (x, stop) in b.pages.values().flat_map(|p| &p.stops) {
        let values = stop.by.iter().flat_map(|b| &b.1).filter_map(|v| v.2.get(x));
        for i in stop.forms.iter().filter_map(|f| f.2.as_ref()?.get(x)).chain(values) {
            let Some(Change::To(rules)) = &item(b, *i)?.rules else { continue };
            for r in rules.iter().filter(|r| r.slot.is_none_or(|s| s == *x) && r.cat != FARSH_FEATURE) {
                let own = b.rule_names.get(&*r.cat).is_some_and(|n| n.contains_key(&*r.wajh));
                let at = |k: &Named| k.key == r.cat || k.key.split_once('@') == Some((&r.cat, &x.to_string()));
                let is = |k: &&Named| k.category.as_deref() == Some(&*r.cat) || at(k);
                if !own && !c.keys.iter().filter(is).any(|k| k.labels.contains_key(&*r.wajh)) {
                    out.insert((r.cat.to_string(), r.wajh.to_string()));
                }
            }
        }
    }
    Ok(out)
}

/// What every check finds in a rāwī's bundle, a line each. `views`: its pack pages. `deep`: the pages also read again
/// from whole passages, which takes far longer than making them.
pub fn of_bundle(
    x: &Render,
    l: &Labels,
    b: &Bundle,
    c: &Catalogue,
    views: &HashMap<u32, View<At>>,
    deep: &[u32],
) -> Res<Vec<String>> {
    let view = |p: u32| views.get(&p).ok_or_else(|| format!("no pack of page {p}"));
    let bases = b.pages.keys().map(|p| Ok((*p, Rc::new(base_of(view(*p)?)))));
    let bases: HashMap<u32, Rc<Base>> = bases.collect::<Res<_>>()?;
    let mut out = vec![];
    let mut add = |what: &str, found: &dyn fmt::Display| out.push(format!("{} {what}: {found}", b.rawi.name()));
    let (own, hafs) = (Reads::new(x.m.e, b.rawi), Reads::new(x.m.e, Rawi::HAFS));
    for p in b.pages.keys() {
        let got = b.page(*p)?.expect("it has the page");
        let found = Whole::new(x, &own, &hafs, *p)?.check_together(&got)?;
        found.iter().for_each(|f| add(&format!("p{p}"), f));
    }
    for p in deep.iter().filter(|p| b.pages.contains_key(*p)) {
        let got = b.page(*p)?.expect("it has the page");
        let found = Whole::new(x, &own, &hafs, *p)?.check(&got, view(*p)?, None)?;
        found.iter().for_each(|f| add(&format!("p{p}, not as whole passages read it"), f));
        let found = next_word_rules(&own, &got, &bases[p])?;
        found.iter().for_each(|f| add("a rule that rests on the next word", f));
    }
    unlabelled(b, l).iter().for_each(|n| add("no name in data/labels.yaml", n));
    contradictions(b, |p| Ok(bases[&p].clone()))?.iter().for_each(|f| add("a rule its form contradicts", f));
    unlabelled_rules(b, c)?.iter().for_each(|(k, w)| add("a rule the card cannot name", &format!("{k} {w}")));
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::super::tests::{rule, word};
    use super::*;
    use std::path::Path;

    const X: Slot = Slot::new(2, 2, 2);

    /// A bundle of one page with one stop, of this form, that leaves the word with this text and these rules.
    fn bundle(label: &str, base: &WordItem<At>, text: &str, rules: Vec<Own>) -> Bundle {
        let drawn = Drawn::from([(X, 0)]);
        let forms = vec![Form(Some(label.into()), vec![], Some(drawn))];
        let row = StopRow { forms, default: 0, keys: vec![], still: vec![], end: None, ways: vec![], lengths: None, again: vec![], starts: vec![], by: None, joined: false };
        Bundle {
            schema: SCHEMA,
            rawi: Rawi::HAFS,
            layout: "madinah15".into(),
            bundle: bundle_name(1),
            pack: pack::SCHEMA,
            labels: BTreeMap::new(),
            rule_names: BTreeMap::new(),
            starts: BTreeMap::new(),
            by_names: BTreeMap::new(),
            ends: BTreeMap::new(),
            ways: IndexSet::new(),
            way_labels: WayLabels::default(),
            why: BTreeMap::new(),
            items: IndexSet::from([Delta::of(base, &word(X, text, rules))]),
            keys: IndexSet::new(),
            pages: IndexMap::from([(1, PageRow { base: String::new(), stops: IndexMap::from([(X, row)]), before: None, near: vec![] })]),
        }
    }

    #[test]
    fn a_form_that_contradicts_a_rule() {
        let wasl = word(X, "بء", vec![]);
        let found = |label, text, rules| {
            let base = Rc::new(Base::from_iter([(X, wasl.clone())]));
            let got = contradictions(&bundle(label, &wasl, text, rules), |_| Ok(base.clone())).unwrap();
            got.into_iter().map(|c| c.against).collect::<Vec<_>>()
        };
        assert_eq!(found("ibdal", "با", vec![rule("hamzatayn", "tahqiq")]), [Against::Pronounced]);
        assert_eq!(found("ibdal_madd", "با", vec![rule("muttasil", "ishba")]), [Against::Length]);
        assert_eq!(found("ibdal_tawassut", "با", vec![rule("muttasil", "ishba")]), [Against::Length]);
        assert_eq!(found("naql+tahqiq", "بء", vec![rule("ibdal_sakin", "ibdal")]), [Against::Tahqiq]);
        assert_eq!(found("ibdal", "با", vec![rule("muttasil", "ishba"), rule("badal", "qasr")]), []);
        assert_eq!(found("tahqiq", "بء", vec![rule("hamzatayn", "tahqiq")]), []);
    }

    #[test]
    fn a_name_that_is_missing() {
        let l = Labels::load(Path::new("..")).unwrap();
        let wasl = word(X, "ب", vec![]);
        let of = |label| unlabelled(&bundle(label, &wasl, "ب", vec![]), &l).into_iter().collect::<Vec<_>>();
        assert_eq!(of("no_such_form"), ["no_such_form"]);
        assert_eq!(of("tahqiq"), <[&str; 0]>::default());

        let c = r#"{"keys": [{"key": "badal@9:9:9", "category": "badal", "labels": {"qasr": {"en": "x"}}}]}"#;
        let c: Catalogue = serde_json::from_str(c).unwrap();
        let of = |wajh| bundle("tahqiq", &wasl, "ب", vec![rule("badal", wajh)]);
        let rules = |wajh| unlabelled_rules(&of(wajh), &c).unwrap().len();
        assert_eq!((rules("no_such_wajh"), rules("qasr")), (1, 0));
    }
}
