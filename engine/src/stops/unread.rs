//! Which rules a stop does not read: those of a hamzah its form changes, and those the muṣḥaf has there as writing only.
use crate::choices::{Asked, Choices, Resolved};
use crate::data::Res;
use crate::diff::{self, Tag};
use crate::keys::{AtStop, Site};
use crate::pack::At;
use crate::page::WordItem;
use crate::seg::{Seg, Small};
use crate::slot::Slot;
use crate::vocab::{Key, Val};
use crate::words::Word;
use foldhash::{HashMap, HashSet};
use indexmap::IndexSet;

/// The hamzahs of a word in waṣl that its stop form does not keep as they are there: gone, turned into a letter, or eased
/// where waṣl has them full. One eased in both is kept, and so are its rules. The two are aligned on their letters.
/// (public for `tests/unit.rs` alone)
pub fn changed_hamzahs(before: &[Seg], after: &[Seg]) -> HashSet<usize> {
    let letter = |g: &Seg| if g.hamzah.is_some() { None } else { Some((g.rasm, g.small, g.tatweel)) };
    let of = |w: &[Seg]| w.iter().map(letter).collect::<Vec<_>>();
    let mut out: HashSet<usize> = (0..before.len()).filter(|j| before[*j].hamzah.is_some()).collect();
    for o in diff::opcodes(&of(before), &of(after)).iter().filter(|o| o.tag == Tag::Equal) {
        out.retain(|j| !(o.a1..o.a2).contains(j) || after[o.b1 + j - o.a1].tashil != before[*j].tashil);
    }
    out
}

/// The rules a stop form does not read, by their place among their word's own: the stopped word's, and those of the word
/// before it. (public for `tests/unit.rs` alone)
#[derive(Clone, PartialEq, Eq, Debug, Default)]
pub struct Unread {
    pub own: HashSet<usize>,
    pub before: HashSet<usize>,
    /// Of the stopped word's rules of writing only ([`AtStop::Writing`]), those the stop reads: a munfaṣil whose hamzah is in
    /// the word itself and is left by the form as it is (يَٰٓأَيُّهَا: wafi 73; budur 24, 65).
    pub met: HashSet<usize>,
}

impl Unread {
    /// The stopped word does not list its `n`th rule, of this category.
    pub(crate) fn takes(&self, n: usize, cat: &str) -> bool {
        self.own.contains(&n) || (at_stop(cat) == Some(AtStop::Writing) && !self.met.contains(&n))
    }
    /// The words of a passage that stops, without these rules.
    pub(crate) fn taken_from(&self, words: &mut [Word]) {
        for (w, gone) in words.iter_mut().rev().zip([&self.own, &self.before]) {
            let mut j = 0..;
            w.rules.retain(|_| j.next().is_some_and(|j| !gone.contains(&j)));
        }
    }
    /// The same, the word stopped on with the rules the stop lists alone, each by the key it is listed under: what
    /// [`writing_only`] leaves of an item.
    pub(crate) fn listed(&self, words: &mut [Word]) {
        if let Some(w) = words.last_mut() {
            let mut j = 0..;
            w.rules.retain(|r| j.next().is_some_and(|j| !self.takes(j, r.cat)));
        }
        Unread { own: HashSet::default(), before: self.before.clone(), met: HashSet::default() }.taken_from(words);
        let Some(w) = words.last_mut() else { return };
        for j in (0..w.rules.len()).rev() {
            let Some(AtStop::As(k)) = at_stop(w.rules[j].cat) else { continue };
            let chosen = w.rules[j].chosen;
            if w.rules.iter().enumerate().any(|(q, r)| q != j && r.cat == k.name() && r.chosen == chosen) {
                w.rules.remove(j);
            } else {
                w.rules[j].cat = k.name();
            }
        }
    }
}

fn at_stop(cat: &str) -> Option<AtStop> {
    Key::parse(cat).map(|k| k.stated().at_stop)
}

/// Whether the form writes otherwise a letter that is no hamzah and that the rule speaks of: the alif of the article after
/// the istifhām, shortened with the naql after it (the form's name says so), or the listed yāʾ at the word's end, which a
/// form of the word's own writes or drops.
fn other_letter(a: &Asked, before: &[Seg], after: &[Seg]) -> bool {
    match a.answer.base {
        Key::HamzataynWasl => {
            let madd = |w: &[Seg]| w.iter().any(|s| s.id.0 == a.letter.0 && s.madd);
            madd(before) && !madd(after)
        }
        Key::YaZaidaListed => {
            let ya = |w: &[Seg]| w.last().is_some_and(|s| s.small == Some(Small::Ya) || s.rasm == Some('ي'));
            ya(before) != ya(after)
        }
        _ => false,
    }
}

/// The stopped word's munfaṣils whose hamzah is in the word, each by its place among the word's rules, with that hamzah.
fn inner_munfasils(c: &Choices, r: &Resolved, i: usize) -> Vec<(usize, usize)> {
    let w = &r.ran.p.words[i];
    let own = c.recorded(r).into_iter().map(|k| &r.ran.asked[k]).filter(|a| a.i == i).enumerate();
    own.filter(|(_, a)| a.answer.base == Key::Munfasil)
        .filter_map(|(n, a)| Some((n, w.iter().position(|s| s.id.0 == a.letter.0)? + 1)))
        .filter(|(_, h)| w.get(*h).is_some_and(|s| s.hamzah.is_some()))
        .collect()
}

/// The rules that speak of a letter the stop form changed, and the munfaṣils it meets. A hamzah the form keeps keeps its rules.
pub(crate) fn hamzah_rules(c: &Choices, r: &Resolved) -> Res<Unread> {
    let i = c.span.len() - 1;
    let inner = inner_munfasils(c, r, i);
    let mut out = Unread { met: inner.iter().map(|x| x.0).collect(), ..Unread::default() };
    // (no form: the word is written as in waṣl)
    if r.waqf.is_none() {
        return Ok(out);
    }
    let (before, after) = (&r.ran.p.words[i], c.stopped(r)?);
    if before.len() == after.len() && before.iter().zip(after.iter()).all(|(a, b)| a.untagged() == b.untagged()) {
        return Ok(out);
    }
    let changed = changed_hamzahs(before, &after);
    // (the form's name says the length before a hamzah it changed)
    out.met = inner.into_iter().filter(|(_, h)| !changed.contains(h)).map(|x| x.0).collect();
    let opening = changed.contains(&0);
    let further = || changed.iter().any(|h| *h > 0);
    let speaks = |a: &Asked| {
        let j = a.seg;
        match a.answer.base.stated().hamzah {
            // (a naql inside the word)
            Some(Site::Opening) if a.i == a.word => changed.contains(&(j + 1)),
            Some(Site::Opening) => opening,
            Some(Site::After) => changed.contains(&(j + 1)),
            Some(Site::At) if j > 0 || before.first().is_none_or(|x| x.hamzah.is_some()) => changed.contains(&j),
            Some(Site::About) if !a.about.is_empty() => {
                changed.iter().any(|h| a.about.iter().any(|id| id.0 == before[*h].id.0))
            }
            Some(Site::About) if j > 0 => changed.contains(&j),
            // (a rule of the hamzah itself asked at a first letter that is none: a listed word's)
            Some(Site::At | Site::About | Site::Later) => further(),
            Some(Site::Next) | None => other_letter(a, before, &after),
        }
    };
    // (the letter of the word before that takes the vowel of a naql: its own rule said what it was without it)
    let onto = c.before_stopped(r).and_then(|now| {
        let was = &r.ran.p.words[i - 1];
        was.iter().zip(now.iter()).find(|(a, b)| a.untagged() != b.untagged()).map(|(a, _)| a.id.0)
    });
    let (mut own, mut prev) = (0.., 0..);
    for a in c.recorded(r).into_iter().map(|k| &r.ran.asked[k]) {
        if a.i == i {
            let n = own.next().expect("no end");
            if speaks(a) {
                out.own.insert(n);
            }
        } else if a.i + 1 == i {
            let n = prev.next().expect("no end");
            // (one who has no sakt there keeps the line that says none: the word is left as the page has it)
            let sakt = a.answer.values.contains(&Val::Sakt);
            let of = a.answer.base.stated().hamzah;
            if (opening && sakt && of == Some(Site::Next)) || (of.is_none() && onto == Some(a.letter.0)) {
                out.before.insert(n);
            }
        }
    }
    Ok(out)
}

/// The items of a stop on `x` with the rules taken out that the stop does not read: of x's, the ones of writing only and
/// `gone`'s; and of the word before it, `gone`'s; and every mark and bar that names a rule of the two given its new place.
/// (public for `tests/unit.rs` alone)
pub fn writing_only(items: &mut [WordItem<At>], x: Slot, gone: &Unread) {
    let Some(i) = items.iter().position(|i| i.slot == x) else { return };
    let family = |cat: &str| if let Some(AtStop::As(k)) = at_stop(cat) { Some(k.name()) } else { None };
    without_rules(items, x, i, |n, cat| gone.takes(n, cat), family);
    if let Some(i) = i.checked_sub(1).filter(|_| !gone.before.is_empty()) {
        without_rules(items, items[i].slot, i, |n, _| gone.before.contains(&n), |_| None);
    }
}

/// The items with those of the rules of `x`, the `i`th of them, taken out that are `unread` (its place among x's own, its
/// category), and one named by its `family` where it has one, or gone into the one of that family that says the same.
fn without_rules(
    items: &mut [WordItem<At>],
    x: Slot,
    i: usize,
    unread: impl Fn(usize, &str) -> bool,
    family: impl Fn(&str) -> Option<&'static str>,
) {
    let it = &mut items[i];
    let own: Vec<usize> = (0..it.rules.len()).filter(|j| it.rules[*j].slot.is_none_or(|s| s == x)).collect();
    let mut out: HashSet<usize> =
        own.iter().enumerate().filter(|(n, j)| unread(*n, &it.rules[**j].cat)).map(|(_, j)| *j).collect();
    let mut into: HashMap<usize, usize> = HashMap::default();
    let mut renamed = vec![];
    for j in &own {
        let Some(family) = family(&it.rules[*j].cat).filter(|_| !out.contains(j)) else { continue };
        let says = |q: &&usize| {
            let (a, b) = (&it.rules[**q], &it.rules[*j]);
            !out.contains(*q) && *q != j && a.cat == family && a.wajh == b.wajh
        };
        match own.iter().find(says) {
            Some(q) => {
                into.insert(*j, *q);
                out.insert(*j);
            }
            None => renamed.push((*j, family)),
        }
    }
    if out.is_empty() && renamed.is_empty() {
        return;
    }
    renamed.into_iter().for_each(|(j, family)| it.rules[j].cat = family.into());
    let place: HashMap<usize, u32> = (0..it.rules.len()).filter(|j| !out.contains(j)).zip(0..).collect();
    let mut j = 0..;
    it.rules.retain(|_| j.next().is_some_and(|j| !out.contains(&j)));
    let named = |a: At| {
        let j = a.1 as usize;
        if a.0 == x { place.get(into.get(&j).unwrap_or(&j)).map(|k| At(x, *k)) } else { Some(a) }
    };
    for it in items {
        let bars: IndexSet<At> = it.bars.iter().filter_map(|b| named(*b)).collect();
        it.bars = bars.into_iter().collect();
        it.marks.retain_mut(|m| named(m.rule).map(|a| m.rule = a).is_some());
    }
}
