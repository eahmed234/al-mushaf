//! The stops of a page: which words are read together on one view, and what each stop changes of the page's own items.
use super::format::{Again, By, Delta, Drawn, Form, Near, PageStops, Stop, StopKey, base_hash};
use super::reads::{End, Options, Passage, Reads, StartRead, StopRead, Words};
use super::unread::writing_only;
use super::{AFTER, BEFORE, NEAR, STRIDE};
use crate::data::Res;
use crate::pack::{At, packed};
use crate::page::{Item, Read, Render, View, WordItem};
use crate::rawi::Rawi;
use crate::slot::Slot;
use crate::span::Chosen;
use crate::statements::{ByKey, ChoiceKey};
use crate::words::Word;
use foldhash::{HashMap, HashSet};
use indexmap::IndexMap;
use std::rc::Rc;

/// The items of the words of a view, in order.
pub(super) fn items(v: View<At>) -> Vec<WordItem<At>> {
    let all = v.lines.into_iter().flat_map(|l| l.items.unwrap_or_default());
    all.filter_map(|i| if let Item::Word(w) = i { Some(w) } else { None }).collect()
}

/// A page of a rāwī's as he reads it, to put the words of other readings in.
pub(super) struct Canvas<'a> {
    pub(super) x: &'a Render,
    pub(super) page: u32,
    pub(super) rawi: Rawi,
    pub(super) read: Read,
    pub(super) words: Rc<Words>,
    pub(super) hafs: Rc<Words>,
    pub(super) view: View<At>,
    /// The page's own items, and the place of a word among them.
    pub(super) base: Vec<WordItem<At>>,
    pub(super) place: HashMap<Slot, usize>,
}
pub(super) type Put<'w> = HashMap<Slot, &'w Word<'static>>;

impl<'a> Canvas<'a> {
    pub(super) fn new(x: &'a Render, own: &Reads, hafs: &Reads, page: u32) -> Res<Canvas<'a>> {
        let read = x.read_of(own.rawi, x.l.page(page)?, &Chosen::new())?;
        let (words, his) = (own.read(read)?, hafs.read(read)?);
        let view = packed(&x.view(own.rawi, Some(page), x.l.page(page)?, &Chosen::new(), &words, &his)?)?;
        let base = items(view.clone());
        let place = base.iter().enumerate().map(|(i, w)| (w.slot, i)).collect();
        Ok(Canvas { x, page, rawi: own.rawi, read, words, hafs: his, view, base, place })
    }
    /// The page's items with these words, the rāwī's and Ḥafṣ's, in place of its own.
    pub(super) fn with<'w>(&'w self, mine: &Put<'w>, his: &Put<'w>) -> Res<Vec<WordItem<At>>> {
        let words: Vec<&Word> = self.words.iter().map(|w| put(mine, w)).collect();
        let hafs: Vec<&Word> = self.hafs.iter().map(|w| put(his, w)).collect();
        let rows = self.x.l.page(self.page)?;
        Ok(items(packed(&self.x.view(self.rawi, Some(self.page), rows, &Chosen::new(), &words, &hafs)?)?))
    }
}
fn put<'w>(with: &Put<'w>, w: &'w Word<'static>) -> &'w Word<'static> {
    with.get(&w.slot).copied().unwrap_or(w)
}

/// A stop on a word of the page, with Ḥafṣ's own on it where he reads it.
struct Plan {
    x: Slot,
    stop: Rc<StopRead>,
    start: Option<Rc<StartRead>>,
    his: Option<Rc<StopRead>>,
    his_start: Option<Rc<StartRead>>,
}

impl Plan {
    fn new(own: &Reads, hafs: &Reads, page: &Canvas, x: Slot) -> Res<Plan> {
        let on = page.base.last().is_some_and(|w| w.slot.surah() != x.surah());
        let start = |r: &Reads| r.next(x).map(|y| r.start(y, on)).transpose();
        let his = hafs.has(x).then(|| hafs.stop(x)).transpose()?;
        Ok(Plan { x, stop: own.stop(x)?, start: start(own)?, his, his_start: start(hafs)? })
    }
    /// Puts the words of a form of the stop in, and Ḥafṣ's beside them; false where the engine refuses the form.
    fn put<'w>(&'w self, k: usize, (own, hafs): (&Reads, &Reads), mine: &mut Put<'w>, his: &mut Put<'w>) -> bool {
        let Some(form) = self.stop.forms.get(k) else { return false };
        let Some(words) = &form.words else { return false };
        // (a passage's first word is read as a start: not the page's word, but where it opens the sūrah)
        let joined = |r: &Reads, first: Slot, s: Slot| s != first || s == self.x || r.opens(s);
        let words = words.iter().filter(|w| joined(own, self.stop.first, w.slot));
        let mut here: Put = words.map(|w| (w.slot, w)).collect();
        if let Some(start) = self.start.as_ref().filter(|_| form.again.is_none()) {
            here.extend(start.forms[0].2.iter().map(|w| (w.slot, w)));
        }
        if let Some(h) = &self.his {
            let words = h.forms[h.default].words.iter().flatten().filter(|w| joined(hafs, h.first, w.slot));
            let words = words.filter(|w| here.contains_key(&w.slot) || w.slot == self.x);
            his.extend(words.map(|w| (w.slot, w)));
        }
        if let Some(h) = &self.his_start {
            his.extend(h.forms[0].2.iter().filter(|w| here.contains_key(&w.slot)).map(|w| (w.slot, w)));
        }
        mine.extend(here);
        true
    }
    /// The page's items with the stops on two words near each other, `self` before `b`, by their default forms: up to the
    /// first and from the second on as each alone has them, and between them one short passage, begun and stopped. None where
    /// he does not go on from the first at the word after it.
    fn with(&self, b: &Plan, page: &Canvas, reads: (&Reads, &Reads)) -> Res<Option<Vec<WordItem<At>>>> {
        let (first, k) = (&self.stop.forms[self.stop.default], b.stop.default);
        if first.again.is_some() {
            return Ok(None);
        }
        let (own, hafs) = reads;
        let between = |r: &Reads| -> Res<Rc<Passage>> {
            let y = r.next(self.x).filter(|y| r.has(b.x) && *y <= b.x);
            Ok(y.map(|y| r.passage(y, b.x, true)).transpose()?.unwrap_or_default())
        };
        let (between, his_between) = (between(own)?, between(hafs)?);
        let ((mid, gone), (his_mid, _)) = (&*between, &*his_between);
        let [(mut mine, mut his), (from, his_from)] = <[(Put, Put); 2]>::default();
        let (mut mine2, mut his2) = (from, his_from);
        if !self.put(self.stop.default, reads, &mut mine, &mut his) || !b.put(k, reads, &mut mine2, &mut his2) {
            return Ok(None);
        }
        for (put, mid, after) in [(&mut mine, mid, mine2), (&mut his, his_mid, his2)] {
            put.retain(|s, _| *s <= self.x);
            put.extend(mid.iter().map(|w| (w.slot, w)));
            put.extend(after.into_iter().filter(|(s, _)| *s > b.x));
        }
        let mut items = page.with(&mine, &his)?;
        writing_only(&mut items, self.x, &first.gone);
        writing_only(&mut items, b.x, gone);
        Ok(Some(items))
    }
    /// The options on a word the stop redraws, in its reading; `drawn`: by form (its place), the words it redraws. One whose
    /// rule the form does not read is named only where another value of it moves a word the form redraws.
    fn keys(&self, drawn: &[(usize, HashSet<Slot>)]) -> Vec<StopKey> {
        let mut out: ByKey<&Vec<String>> = ByKey::default();
        let on = |o: &Options, k: &ChoiceKey, d: &HashSet<Slot>| o.sites.get(k).is_some_and(|s| !s.is_disjoint(d));
        let read = |k: &ChoiceKey| {
            drawn.iter().any(|(n, d)| match self.stop.forms[*n].moved.get(k) {
                Some(moved) => !moved.is_disjoint(d),
                None => on(&self.stop.options, k, d),
            })
        };
        out.extend(self.stop.options.keys.iter().filter(|(k, _)| read(k)).map(|(k, w)| (*k, w)));
        for o in self.start.iter().map(|s| &s.options) {
            for (k, wujuh) in o.keys.iter().filter(|(k, _)| drawn.iter().any(|(_, d)| on(o, k, d))) {
                out.entry(*k).or_insert(wujuh);
            }
        }
        // (one the stop itself draws by each value is no option it is read at the default of)
        let by = self.stop.by.as_ref().map(|b| b.key);
        out.into_iter().filter(|(k, _)| Some(*k) != by).map(|(k, w)| StopKey(k.to_string(), w.clone())).collect()
    }
    /// Of the options on a word the stop redraws, those shown to move nothing it redraws, whatever the form, the start and the
    /// value: read by each value ([`Moved`]), and not named by [`Plan::keys`].
    fn still(&self, own: &Reads, page: &Canvas, drawn: &[(usize, HashSet<Slot>)], starts: &[Form<Drawn<Delta>>]) -> Res<Vec<String>> {
        // (a word drawn by its own option, or by its first reading: not read here by those)
        if self.stop.by.is_some() || self.stop.joined {
            return Ok(vec![]);
        }
        let all: HashSet<Slot> =
            drawn.iter().flat_map(|(_, d)| d).copied().chain(starts.iter().flat_map(|f| f.2.keys().copied())).collect();
        let named = self.keys(drawn);
        let on = page.base.last().is_some_and(|w| w.slot.surah() != self.x.surah());
        let mut out = vec![];
        for (k, _) in &self.stop.options.keys {
            let shown = |(n, d): &(usize, HashSet<Slot>)| self.stop.forms[*n].moved.get(k).is_some_and(|m| m.is_disjoint(d));
            let name = k.to_string();
            let here = self.stop.options.sites.get(k).is_some_and(|s| !s.is_disjoint(&all));
            let read = |(n, _): &&(usize, HashSet<Slot>)| self.stop.forms[*n].words.is_some();
            if !here || named.iter().any(|x| x.0 == name) || !drawn.iter().filter(read).all(shown) {
                continue;
            }
            let start = own.next(self.x).filter(|_| self.start.is_some());
            if start.map(|y| own.start_moved(y, on, *k)).transpose()?.is_none_or(|m| m.is_disjoint(&all)) {
                out.push(name);
            }
        }
        Ok(out)
    }
    /// The word by each value of its option that only a stop draws. `form`: the words the form draws.
    fn by(&self, page: &Canvas, reads: (&Reads, &Reads), form: &Drawn<Delta>) -> Res<Option<By<Drawn<Delta>>>> {
        let Some(by) = &self.stop.by else { return Ok(None) };
        let i = *page.place.get(&self.x).ok_or_else(|| format!("{} is not on the page", self.x))?;
        let base = &page.base[i];
        let first = form.get(&self.x).map_or_else(|| base.clone(), |d| d.on(base));
        let mut out = vec![];
        for (value, pages, words) in &by.values {
            let mut drawn = Drawn::new();
            if let Some(w) = words.iter().flatten().find(|w| w.slot == self.x) {
                let (mut mine, mut his) = (Put::default(), Put::default());
                self.put(0, reads, &mut mine, &mut his);
                mine.insert(self.x, w);
                let mut its = page.with(&mine, &his)?;
                writing_only(&mut its, self.x, &self.stop.forms[0].gone);
                if its[i] != first {
                    drawn.insert(self.x, Delta::of(base, &its[i]));
                }
            }
            out.push((value.clone(), pages.clone(), drawn));
        }
        Ok(Some(By(by.key.to_string(), out)))
    }
    /// The stop on a word of the page, from what its forms draw.
    fn stop(&self, page: &Canvas, reads: (&Reads, &Reads), drawn: Vec<Option<Drawn<Delta>>>) -> Res<Stop> {
        let of_form = |d: &Option<Drawn<Delta>>| d.iter().flat_map(|d| d.keys().copied()).chain([self.x]).collect();
        let redrawn: Vec<_> = drawn.iter().map(of_form).enumerate().collect();
        let of = &self.stop.forms;
        let end = match &of[..] {
            [one] => one.words.iter().flatten().find(|w| w.slot == self.x).map(|w| End::of(w.text.as_deref())),
            _ => None,
        };
        let ways: Vec<_> = of.iter().map(|f| f.ways.clone()).collect();
        let lengths = match &of[..] {
            [one] => one.lengths.clone(),
            _ => None,
        };
        let again: Vec<_> = of.iter().map(|f| f.again.clone().map(|a| Again(a.slot, a.text, a.cites))).collect();
        let by = match drawn.first() {
            Some(Some(form)) => self.by(page, reads, form)?,
            _ => None,
        };
        let starts = self.starts(page)?;
        Ok(Stop {
            still: self.still(reads.0, page, &redrawn, &starts)?,
            forms: of.iter().zip(drawn).map(|(f, d)| Form(f.label.clone(), f.cites.clone(), d)).collect(),
            default: self.stop.default,
            keys: self.keys(&redrawn),
            end,
            ways: if ways.iter().any(|w| w.is_some()) { ways } else { vec![] },
            lengths,
            again: if again.iter().any(|a| a.is_some()) { again } else { vec![] },
            starts,
            by,
            joined: self.stop.joined,
        })
    }
    /// The stop on the word before the page, by its default form, as far as the page has it.
    fn before(&self, page: &Canvas, reads: (&Reads, &Reads)) -> Res<Stop> {
        let (mut mine, mut his) = (Put::default(), Put::default());
        let drawn: Drawn<Delta> = if self.put(self.stop.default, reads, &mut mine, &mut his) {
            let items = page.with(&mine, &his)?;
            let changed = page.base.iter().zip(&items).filter(|(a, b)| a != b);
            changed.map(|(a, b)| (a.slot, Delta::of(a, b))).collect()
        } else {
            Drawn::new()
        };
        let redrawn = [(self.stop.default, drawn.keys().copied().collect())];
        let starts = self.starts(page)?;
        Ok(Stop {
            keys: self.keys(&redrawn),
            still: self.still(reads.0, page, &redrawn, &starts)?,
            forms: vec![Form(None, vec![], Some(drawn))],
            default: 0,
            end: None,
            ways: vec![],
            lengths: None,
            again: vec![],
            starts,
            by: None,
            joined: false,
        })
    }
    /// The ways he starts on the word after the stop, where they have names, each with the words it draws otherwise
    /// than the first does.
    fn starts(&self, page: &Canvas) -> Res<Vec<Form<Drawn<Delta>>>> {
        let Some(start) = self.start.as_ref().filter(|s| s.forms[0].0.is_some()) else { return Ok(vec![]) };
        let of = |words: &Words| -> Res<Vec<WordItem<At>>> {
            let his = self.his_start.iter().flat_map(|h| &h.forms[0].2).map(|w| (w.slot, w)).collect();
            page.with(&words.iter().map(|w| (w.slot, w)).collect(), &his)
        };
        let first = if start.forms.len() > 1 { of(&start.forms[0].2)? } else { vec![] };
        let mut out = vec![];
        for (n, (label, cites, words)) in start.forms.iter().enumerate() {
            let mut drawn = Drawn::new();
            if n > 0 {
                let items = of(words)?;
                let on_page = words.iter().filter_map(|w| page.place.get(&w.slot).copied());
                for i in on_page.filter(|i| items[*i] != first[*i]) {
                    drawn.insert(items[i].slot, Delta::of(&page.base[i], &items[i]));
                }
            }
            out.push(Form(label.clone(), cites.clone(), drawn));
        }
        Ok(out)
    }
}

/// The stop on every word of a rāwī's page. `hafs`: Ḥafṣ's, the same for every rāwī of the page.
pub fn page_stops(x: &Render, own: &Reads, hafs: &Reads, page: u32) -> Res<PageStops> {
    let canvas = Canvas::new(x, own, hafs, page)?;
    let plans = canvas.base.iter().map(|w| Plan::new(own, hafs, &canvas, w.slot)).collect::<Res<Vec<_>>>()?;
    let mut drawn: Vec<Vec<Option<Drawn<Delta>>>> = plans.iter().map(|p| vec![None; p.stop.forms.len()]).collect();
    for phase in 0..STRIDE {
        let group = || (phase..plans.len()).step_by(STRIDE);
        for k in 0..group().map(|i| plans[i].stop.forms.len()).max().unwrap_or(0) {
            let (mut mine, mut his) = (Put::default(), Put::default());
            let who: Vec<usize> = group().filter(|i| plans[*i].put(k, (own, hafs), &mut mine, &mut his)).collect();
            if who.is_empty() {
                continue;
            }
            let items = canvas.with(&mine, &his)?;
            for i in who {
                let near = i.saturating_sub(BEFORE)..items.len().min(i + AFTER + 2);
                let base = &canvas.base[near.clone()];
                let mut its = items[near].to_vec();
                writing_only(&mut its, plans[i].x, &plans[i].stop.forms[k].gone);
                let changed = base.iter().zip(&its).filter(|(a, b)| a != b);
                drawn[i][k] = Some(changed.map(|(a, b)| (a.slot, Delta::of(a, b))).collect());
            }
        }
    }
    let mut stops = IndexMap::new();
    for (p, drawn) in plans.iter().zip(drawn) {
        stops.insert(p.x, p.stop(&canvas, (own, hafs), drawn)?);
    }
    let first = canvas.base.first().and_then(|w| own.before(w.slot));
    let first = first.map(|x| Plan::new(own, hafs, &canvas, x)).transpose()?;
    let mut before = first.as_ref().map(|p| Ok::<_, String>((p.x, p.before(&canvas, (own, hafs))?))).transpose()?;
    let near = near(x, &canvas, (own, hafs), first.iter().chain(&plans), before.as_ref(), &stops)?;
    // (what two stops together draw was read by the default options alone)
    for x in near.iter().flat_map(|n| [n.0, n.1]) {
        let stop = before.iter_mut().filter(|b| b.0 == x).map(|b| &mut b.1).next();
        if let Some(s) = stop.or_else(|| stops.get_mut(&x)) {
            s.still.clear();
        }
    }
    Ok(PageStops { base: base_hash(&canvas.view)?, stops, before, near })
}

/// The words of a page that a stop may be drawn on unasked: an āyah's last by the rāwī's count, and one with a pause sign,
/// the page's own or the Indo-Pak print's, whatever the sign says.
pub fn signed(x: &Render, v: &View<At>) -> HashSet<Slot> {
    let mut out: HashSet<Slot> = HashSet::default();
    let mut last = None;
    for i in v.lines.iter().filter_map(|l| l.items.as_ref()).flatten() {
        match i {
            Item::Word(w) => {
                if w.pause.is_some() || x.l.other_pauses.contains(&w.slot.spine()) {
                    out.insert(w.slot);
                }
                last = Some(w.slot);
            }
            Item::Ayah { .. } => out.extend(last),
            _ => {}
        }
    }
    out
}

/// Every two of those words whose stops together are not what each alone draws. The word before the page counts as one.
fn near<'p>(
    x: &Render,
    page: &Canvas,
    reads: (&Reads, &Reads),
    plans: impl Iterator<Item = &'p Plan>,
    before: Option<&(Slot, Stop)>,
    stops: &IndexMap<Slot, Stop>,
) -> Res<Vec<Near<Delta>>> {
    let signed = signed(x, &page.view);
    let of = |p: &'p Plan| {
        let stop = before.filter(|b| b.0 == p.x).map(|b| &b.1).or_else(|| stops.get(&p.x).filter(|_| signed.contains(&p.x)));
        Some((reads.0.at(p.x)?, p, stop?.drawn()?))
    };
    let on: Vec<_> = plans.filter_map(of).collect();
    let mut out = vec![];
    for (n, (i, a, by_a)) in on.iter().enumerate() {
        for (_, b, by_b) in on[n + 1..].iter().take_while(|(j, b, _)| j - i <= NEAR && b.x.surah() == a.x.surah()) {
            let Some(items) = a.with(b, page, reads)? else { continue };
            let mut drawn = Drawn::new();
            let between = |w: &&WordItem<At>| w.slot > a.x && w.slot <= b.x;
            for (base, it) in page.base.iter().zip(&items).filter(|(w, _)| between(w)) {
                let alone = match (by_a.get(&base.slot), by_b.get(&base.slot)) {
                    (Some(_), Some(_)) => None,
                    (Some(d), None) | (None, Some(d)) => Some(d.on(base)),
                    (None, None) => Some(base.clone()),
                };
                if alone.as_ref() != Some(it) {
                    drawn.insert(base.slot, Delta::of(base, it));
                }
            }
            if !drawn.is_empty() {
                out.push(Near(a.x, b.x, drawn));
            }
        }
    }
    Ok(out)
}
