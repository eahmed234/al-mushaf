//! Idghām and the meeting of two sākins (stratum `C`), and the ḍabṭ of the nūn sākinah and the tanwīn: what a word's last
//! letter does before the next word's first, after the hamzah has settled the letters that meet and before the madd.
//!
//! The merged letter is tagged `merged`: the madd stratum does not read it as the sākin of a madd lāzim (before al-Sūsī's
//! merged letter the madd letter has madd, tawassuṭ or qaṣr, wafi 66, a madd not drawn). Where a book gives the merge with
//! a madd mushbaʿ, the value is `idgham_ishba`: the merge, and the sign on the madd letter before it.
//!
//! The letters that merge are data (`table`); the places the tables list are tags.
pub mod ends;
mod table;

use super::*;
use crate::sound::{FULL, among, final_nun, is, last_sounding, neutral_nun};
use crate::text::{DAGGER, DAMMA, FATHA, IQLAB, SHADDA, SHORT, SUKUN, ZERO};
pub use table::Table;
use table::{Ends, InWord, Need, Stops};

pub static RULES: &[Rule] = &[
    Rule { name: "unmerged", stratum: Stratum::C, find: find_unmerged, act: act_unmerged },
    Rule { name: "mithlayn", stratum: Stratum::C, find: find_mithlayn, act: act_mithlayn },
    Rule { name: "dabt", stratum: Stratum::C, find: find_dabt, act: act_dabt },
    Rule { name: "dabt_word", stratum: Stratum::C, find: find_dabt_word, act: act_dabt_word },
    Rule { name: "iltiqa", stratum: Stratum::C, find: find_iltiqa, act: act_iltiqa },
    Rule { name: "idgham_kabir", stratum: Stratum::C, find: find_kabir, act: act_kabir },
    Rule { name: "idgham_kabir_word", stratum: Stratum::C, find: find_kabir_word, act: act_kabir_word },
    ends::RULE,
    Rule { name: "idgham_saghir_word", stratum: Stratum::C, find: find_saghir_word, act: act_saghir_word },
    Rule { name: "idgham_saghir", stratum: Stratum::C, find: find_saghir, act: act_saghir },
    Rule { name: "ghunna", stratum: Stratum::C, find: find_ghunna, act: act_ghunna },
    Rule { name: "ghunna_lam_ra", stratum: Stratum::C, find: find_ghunna_lam_ra, act: act_ghunna_lam_ra },
];

/// The site of a rule that has at most one in a word.
fn one(f: impl FnOnce() -> Option<Site>) -> Vec<Site> {
    f().into_iter().collect()
}

// --- the written clusters: one at a time, by its first segment ---

/// The first segment of the word's last cluster.
fn last_start(w: &[Seg]) -> Option<usize> {
    w.iter().rposition(|s| !s.attached())
}

/// The first segment of the cluster after segment j's; the word's length after the last.
fn next_start(w: &[Seg], j: usize) -> usize {
    (j + 1..w.len()).find(|k| !w[*k].attached()).unwrap_or(w.len())
}

/// The cluster that opens at segment j.
fn cluster(w: &[Seg], j: usize) -> Cl {
    write::cluster(&w[j..next_start(w, j)], false).unwrap_or(Cl::new('\0'))
}

/// The cluster before the one that opens at segment j.
fn cluster_before(w: &[Seg], j: usize) -> Option<Cl> {
    last_start(&w[..j]).map(|k| cluster(w, k))
}

/// A vowel is written on it, not a tanwīn.
fn vowelled(c: &Cl) -> bool {
    c.any(&SHORT)
}

/// A vowel with no long vowel's small alif after it.
fn short_vowelled(c: &Cl) -> bool {
    vowelled(c) && !c.has(DAGGER)
}

// --- the agreed idghām across words ---
// Two like letters, the first sākin, merge for every reader, a madd letter and the hāʾ of the sakt aside, and so do the
// near pairs of the dhāl of إذ, the dāl of قد, the feminine tāʾ and the lām of قل، بل، هل (wafi 134-135). Ḥafṣ's text
// writes the merge where he reads it (the next word's first letter doubled, tag `merged_before`); a reading whose word
// before ends otherwise is written from it here. Not a choice: the site asks `dabt`, as the nūn's ḍabṭ does.

/// The next word opens with the shaddah of Ḥafṣ's merge, and this word's last letter is vowelled (no tanwīn): no letter is
/// left to merge, so the shaddah goes (al-Sūsī's idghām kabīr, later in this stratum, writes its own).
fn find_unmerged(ctx: &Ctx) -> Vec<Site> {
    one(|| {
        ctx.nxt().filter(|n| n.shadda && n.has(tag::MERGED_BEFORE))?;
        let w = ctx.word();
        let j = last_sounding(w)?;
        let x = &w[j];
        let left = x.vowel.is_some() && x.tanwin.is_none() && x.small.is_none() && !x.has(tag::MERGED);
        left.then(|| Site::new(Key::Dabt, j))
    })
}

fn act_unmerged(ctx: &mut Ctx, _: Site, _: Val) -> Option<Touched> {
    double_next(ctx, false);
    Some(vec![(ctx.i + 1, 0)])
}

/// The next word's first letter with its shaddah, or without.
fn double_next(ctx: &mut Ctx, shadda: bool) {
    if let Some(s) = ctx.next_mut().and_then(|w| w.first_mut()) {
        s.shadda = shadda
    }
}

/// The word is one the row is of.
fn ends_as(w: &[Seg], e: &Ends) -> bool {
    e.words.as_ref().is_none_or(|x| x.has(w))
        && (!e.after_fath || last_start(w).and_then(|j| cluster_before(w, j)).is_some_and(|c| c.has(FATHA)))
}

/// This word ends sākin on the letter the next word opens with, or on the first of an agreed near pair, the next word's
/// letter vowelled and undoubled, read joined: the agreed idghām the reading's text did not write. The sukūn is written,
/// or left out where the text writes the first letter bare for the merge (a wāw or yāʾ with none may be a madd letter, a
/// nūn is the ḍabṭ's: those only with it). Not in a word whose hamzah a listed entry changes: a letter put for a hamzah
/// has an ʿāriḍ sukūn, whose idghām the books leave to their own entries (65:4:1, wafi 58).
fn find_mithlayn(ctx: &Ctx) -> Vec<Site> {
    one(|| {
        let n = ctx.nxt().filter(|n| !n.shadda && !n.wasl && n.vowel.is_some() && n.hamzah.is_none())?;
        let w = ctx.word();
        let j = last_sounding(w)?;
        let x = &w[j];
        let c = x.rasm?;
        let letter = x.vowel.is_none() && x.tanwin.is_none() && x.small.is_none() && x.hamzah.is_none();
        if !letter || x.shadda || x.sakt || x.has(tag::FAWATIH) || !(x.sukun || !"اىوين".contains(c)) {
            return None;
        }
        let meets = n.rasm == Some(c) || ctx.e.idgham.agreed.get(c, n.rasm?).is_some_and(|e| ends_as(w, e));
        (meets && ctx.joined() && !ctx.listed(tag::HAMZ_MUFRAD_LISTED)).then(|| Site::new(Key::Dabt, j))
    })
}

fn act_mithlayn(ctx: &mut Ctx, site: Site, _: Val) -> Option<Touched> {
    let x = &mut ctx.word_mut()[site.seg];
    x.sukun = false;
    x.tags |= tag::MERGED;
    double_next(ctx, true);
    Some(vec![(ctx.i, site.seg), (ctx.i + 1, 0)])
}

// --- the ḍabṭ of the nūn sākinah and the tanwīn ---

/// What the next word's first letter asks of a nūn sākinah or tanwīn.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Class {
    Izhar,
    Iqlab,
    /// Written doubled.
    Idgham,
    /// Before wāw and yāʾ: no shaddah, with ghunnah.
    IdghamPart,
    Ikhfa,
}

/// `ghayn_kha`: غ and خ ask ikhfāʾ too (Abū Jaʿfar, idah 138).
pub fn next_class(n: Option<&Seg>, ghayn_kha: bool) -> Class {
    let Some(n) = n else { return Class::Izhar };
    // (a letter a hamzah left, the seat after naql or a hamzah changed: the ḍabṭ stays the hamzah's)
    let from_hamzah = tag::SEAT | tag::NAQL_AFTER | tag::FROM_HAMZAH;
    match n.rasm {
        _ if n.hamzah.is_some() || n.wasl => Class::Izhar,
        Some('غ' | 'خ') if ghayn_kha => Class::Ikhfa,
        None | Some('ه' | 'ع' | 'ح' | 'غ' | 'خ') => Class::Izhar,
        _ if n.has(from_hamzah) => Class::Izhar,
        Some('ب') => Class::Iqlab,
        Some('و' | 'ي') => Class::IdghamPart,
        Some(c) if FULL.contains(c) => Class::Idgham,
        Some(_) => Class::Ikhfa,
    }
}

/// A final nūn sākinah or tanwīn: a sukūn and the closed tanwīn before a throat letter, a hamzat waṣl or nothing; the small
/// mīm before bāʾ; no sukūn and the open tanwīn before the other letters, with a shaddah on ر ل م ن. Every reader has the
/// same rule here, but that Abū Jaʿfar's value makes غ and خ letters of the ikhfāʾ (idah 138; written at a stop as in
/// waṣl, as the others).
fn find_dabt(ctx: &Ctx) -> Vec<Site> {
    one(|| {
        let w = ctx.word();
        let j = final_nun(w)?;
        let x = &w[j];
        // (Ḥafṣ's sakt of مَنۡۜ رَاقٖ; a written alternative glyph; a tanwīn the naql gave the hamzah's vowel)
        (!x.sakt && x.alt == 0 && !x.has(tag::NAQL_VOWEL)).then(|| Site::new(Key::Dabt, j))
    })
}

fn act_dabt(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    let j = site.seg;
    let mut x = neutral_nun(ctx.word()[j]);
    // (the sūrah's last word reads the basmalah's bāʾ)
    let c = if x.has(tag::BEFORE_BASMALAH) && !ctx.joined() {
        Class::Iqlab
    } else {
        next_class(ctx.nxt(), v == Val::IkhfaGhaynKha)
    };
    match (c, &mut x.tanwin) {
        (Class::Izhar, _) => {}
        (Class::Iqlab, Some(t)) => *t = Tanwin::Iqlab,
        (Class::Iqlab, None) => (x.sukun, x.iqlab) = (false, true),
        (_, Some(t)) => *t = Tanwin::Open,
        (_, None) => x.sukun = false,
    }
    ctx.word_mut()[j] = x;
    let mut touched = vec![(ctx.i, j)];
    if c == Class::Idgham && ctx.nxt().is_some_and(|n| !n.shadda) {
        double_next(ctx, true);
        touched.push((ctx.i + 1, 0));
    }
    Some(touched)
}

/// The next word opens with غ or خ and this one is read joined to it.
pub fn before_ghayn_kha(ctx: &Ctx) -> bool {
    ctx.joined() && next_class(ctx.nxt(), true) != next_class(ctx.nxt(), false)
}

/// A nūn with its sukūn before غ or خ inside the word: iẓhār as Ḥafṣ writes it, ikhfāʾ for Abū Jaʿfar's value.
fn find_dabt_word(ctx: &Ctx) -> Vec<Site> {
    let at = |p: &[Seg]| is(&p[0], 'ن') && p[0].sukun && p[0].small.is_none() && among(&p[1], "غخ");
    ctx.word().windows(2).enumerate().filter(|(_, p)| at(p)).map(|(j, _)| Site::new(Key::Dabt, j)).collect()
}

fn act_dabt_word(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    if v != Val::IkhfaGhaynKha {
        return Some(vec![]);
    }
    ctx.word_mut()[site.seg].sukun = false;
    Some(vec![(ctx.i, site.seg)])
}

// --- iltiqāʾ al-sākinayn ---

/// The final sākin before a hamzat waṣl whose third letter has a lāzim ḍamm: ḍamm or kasr (the tanwīn's vowel is not
/// drawn: its site is found only); a written sukūn before a hamzat waṣl opening with kasr (a farsh text's): kasr.
fn find_iltiqa(ctx: &Ctx) -> Vec<Site> {
    one(|| {
        let nw = ctx.next_word().filter(|n| n.first().is_some_and(|n| n.wasl))?;
        if ctx.stop() {
            return None;
        }
        let w = ctx.word();
        let j = last_start(w)?;
        let last = cluster(w, j);
        if nw[0].has(tag::WASL_DAMM) {
            if last.tanwin() || (last.is("اى") && cluster_before(w, j).is_some_and(|c| c.tanwin())) {
                return Some(Site::new(Key::IltiqaSakinaynTanwin, j));
            }
            let x = &w[j];
            let key = if x.has(tag::ILTIQA_AW) {
                Key::IltiqaSakinaynAw
            } else if x.has(tag::ILTIQA_QUL) {
                Key::IltiqaSakinaynQul
            } else {
                Key::IltiqaSakinayn
            };
            return (x.vowel == Some(Vowel::I) && x.has(tag::SAKIN_STEM)).then(|| Site::new(key, j));
        }
        if !last.any(&[SUKUN, ZERO]) || last.is("اويىم") {
            return None;
        }
        let second = next_start(nw, 0);
        let third = next_start(nw, second);
        let kasr = third < nw.len() && !is(&nw[second], 'ل') && !cluster(nw, third).has(DAMMA);
        kasr.then(|| Site::new(Key::IltiqaSakinaynKasr, j))
    })
}

fn act_iltiqa(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    let x = &mut ctx.word_mut()[site.seg];
    match (site.key, v) {
        (Key::IltiqaSakinaynTanwin, _) => return Some(vec![]),
        (Key::IltiqaSakinaynKasr, Val::Kasr) => (x.sukun, x.vowel) = (false, Some(Vowel::I)),
        (Key::IltiqaSakinaynKasr, _) => return Some(vec![]),
        (_, Val::Damm) if x.vowel == Some(Vowel::I) => x.vowel = Some(Vowel::U),
        _ => return Some(vec![]),
    }
    Some(vec![(ctx.i, site.seg)])
}

// --- idghām kabīr ---

/// A final tāʾ (not a tāʾ marbūṭah) after a sākin consonant or a sākin yāʾ: the speaker's or the addressee's tāʾ, which the
/// idghām kabīr leaves (wafi 54-55, 60, 63; budur 335); after an alif, a dagger alif or a wāw not (wafi 63). Telling it
/// from a noun's tāʾ this way is the engine's, not the page's.
fn pronoun_taa(x: &Seg, prev: Option<&Cl>) -> bool {
    is(x, 'ت') && prev.is_some_and(|p| !vowelled(p) && !p.has(DAGGER) && !p.is("اوى"))
}

/// The tanwīn (its iqlāb included: a vowel and a small mīm) or the shaddah stops the letter's idghām.
fn stopped(s: Stops, c: &Cl) -> bool {
    (s.tanwin && (c.tanwin() || (vowelled(c) && c.any(&IQLAB)))) || (s.shadda && c.has(SHADDA))
}

/// The word's idghām kabīr with the next: the site, and whether its letters are two like ones.
fn kabir(ctx: &Ctx) -> Option<(Site, bool)> {
    let nw = ctx.next_word()?;
    let (w, n) = (ctx.word(), nw.first()?);
    let end = last_start(w)?;
    // (a mudgham hāʾ's ṣilah goes: the hāʾ is the letter that merges, wafi 53, budur 53)
    let silah = matches!(w[end].small, Some(Small::Waw | Small::Ya));
    let j = if silah { last_start(&w[..end]).filter(|k| is(&w[*k], 'ه'))? } else { end };
    let x = &w[j];
    // (a tāʾ marbūṭah meets a tāʾ as a like letter, budur 130)
    let (a, b) = (if is(x, 'ة') { 'ت' } else { x.rasm? }, n.rasm?);
    let t = &ctx.e.idgham;
    // (two hamzahs do not merge; a hamzah opening the next word is no wāw or yāʾ unless it is eased)
    let like = a == b && x.hamzah.is_none() && !"اى".contains(a) && (n.hamzah.is_none() || n.tashil);
    let near = if silah { None } else { t.near.get(a, b) };
    if (!like && near.is_none()) || !ctx.joined() {
        return None;
    }
    let c = cluster(w, j);
    if !vowelled(&c) {
        return None;
    }
    let prev = cluster_before(w, j);
    if like && !stopped(t.like_stops, &c) && !(t.like_stops.taa && pronoun_taa(x, prev.as_ref())) {
        return Some((Site::new(Key::IdghamKabir, j), true));
    }
    let near = near?;
    let listed = ctx.listed(tag::KABIR_LISTED) && super::listed(nw, tag::KABIR_LISTED);
    if (near.listed && !listed)
        || !vowelled(&cluster(nw, 0))
        || stopped(t.near_stops, &c)
        || (t.near_stops.taa && !listed && pronoun_taa(x, prev.as_ref()))
    {
        return None;
    }
    let after_sakin = !prev.as_ref().is_some_and(short_vowelled);
    let lacks = after_sakin
        && near.needs.iter().any(|x| match x {
            Need::PrevVowelled => true,
            Need::NotFathaAfterSakin => c.has(FATHA),
        });
    (!lacks || near.free.has(w)).then(|| (Site::new(near.key, j), false))
}

/// Two vowelled letters across words, like or near (al-Sūsī's table).
fn find_kabir(ctx: &Ctx) -> Vec<Site> {
    one(|| kabir(ctx).map(|(s, _)| s))
}

/// The word's idghām kabīr is of two near letters (mutaqāribayn), the mīm before bāʾ aside.
pub fn kabir_near(ctx: &Ctx) -> bool {
    kabir(ctx).is_some_and(|(s, like)| !like && s.key == Key::IdghamKabir)
}

/// The letter merges: its vowel goes, kept as a tag.
fn merge(x: &mut Seg) {
    x.tags |= tag::MERGED | ends::lost(x.vowel);
    (x.vowel, x.tanwin) = (None, None);
}

/// The first letter loses its vowel, the second takes a shaddah; the mīm before bāʾ only loses its vowel.
fn act_kabir(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    let (i, j) = (ctx.i, site.seg);
    let w = ctx.word_mut();
    if site.key == Key::IdghamKabirMim {
        if v != Val::IkhfaMim {
            return Some(vec![]);
        }
        w[j].vowel = None;
        w[j].tags |= tag::MERGED;
        return Some(vec![(i, j)]);
    }
    if !matches!(v, Val::Idgham | Val::IdghamIshba) {
        return Some(vec![]);
    }
    // its madd mushbaʿ, joined to the lāzim (idah 63)
    let mut touched = if v == Val::IdghamIshba { ends::full_madd(ctx, j) } else { vec![] };
    let w = ctx.word_mut();
    if is(&w[j], 'ه') && matches!(w[w.len() - 1].small, Some(Small::Waw | Small::Ya)) {
        w.truncate(j + 1); // the mudgham hāʾ's ṣilah
    }
    merge(&mut w[j]);
    double_next(ctx, true);
    touched.extend([(i, j), (i + 1, 0)]);
    Some(touched)
}

/// The same inside one word. A row of the word's first two letters merges only read on from the word before; starting on
/// the word, both are read (idah 66-67, budur 262, 308).
fn find_kabir_word(ctx: &Ctx) -> Vec<Site> {
    let (w, rows) = (ctx.word(), &ctx.e.idgham.in_word);
    let merges = |j: usize| {
        let k = next_start(w, j);
        let meet = |r: &InWord| is(&w[j], r.first) && w.get(k).and_then(|s| s.rasm).is_some_and(|c| r.into.contains(&c));
        rows.iter().filter(|r| meet(r) && r.at_first == (j == 0)).any(|r| {
            let a = cluster(w, j);
            let mim = || {
                let m = next_start(w, k);
                m < w.len() && is(&w[m], 'م') && next_start(w, m) == w.len()
            };
            short_vowelled(&a)
                && !a.has(SHADDA)
                && vowelled(&cluster(w, k))
                && (j > 0 || ctx.prv().is_some())
                && (!r.listed || ctx.listed(tag::KABIR_LISTED))
                && (!r.before_mim || mim())
                && (!r.prev_vowelled || cluster_before(w, j).is_some_and(|c| short_vowelled(&c)))
        })
    };
    one(|| (0..w.len()).find(|j| merges(*j)).map(|j| Site::new(Key::IdghamKabirWord, j)))
}

fn act_kabir_word(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    if v != Val::Idgham {
        return Some(vec![]);
    }
    let (i, j) = (ctx.i, site.seg);
    let w = ctx.word_mut();
    let k = next_start(w, j);
    merge(&mut w[j]);
    w[k].shadda = true;
    Some(vec![(i, j), (i, k)])
}

// --- idghām ṣaghīr ---

/// A sākin ث ذ د and the tāʾ after it in the same word.
fn pair_in_word(w: &[Seg]) -> Option<(usize, usize)> {
    let mut firsts = (0..w.len()).filter(|j| w[*j].sukun && among(&w[*j], "ثذد")).map(|j| (j, next_start(w, j)));
    firsts.find(|(_, k)| w.get(*k).is_some_and(|s| is(s, 'ت')))
}

/// The bare qāf before a kāf with a shaddah, as the spine writes the word of 77:20.
fn qaf_into_kaf(w: &[Seg]) -> Option<usize> {
    w.windows(2).position(|p| is(&p[0], 'ق') && p[0].vowel.is_none() && !p[0].sukun && is(&p[1], 'ك') && p[1].shadda)
}

/// A named word of the idghām ṣaghīr inside one word: its pair of letters, or the label on an opening. A listed word with
/// neither is a word of a named pair across two words (`find_saghir`).
fn find_saghir_word(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let named = ctx.listed(tag::SAGHIR_LISTED)
        && (ctx.listed(tag::FAWATIH) || pair_in_word(w).is_some() || qaf_into_kaf(w).is_some());
    if named { vec![Site::new(Key::IdghamSaghirWord, 0)] } else { vec![] }
}

/// A sākin ث ذ د before the tāʾ of the same word merges into it; the last letter of an opening's name merges into the next
/// word's first, read joined: that letter takes a shaddah. `naqis` keeps the first letter's istiʿlāʾ (wafi 61, 77:20): the
/// second letter without its shaddah, the first left bare, as the spine writes the ṭāʾ before a tāʾ (أَحَطتُ, بَسَطتَ).
fn act_saghir_word(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    let i = ctx.i;
    let w = ctx.word_mut();
    if v == Val::Naqis {
        let j = qaf_into_kaf(w)?;
        w[j + 1].shadda = false;
        return Some(vec![(i, j), (i, j + 1)]);
    }
    if v != Val::Idgham {
        return Some(vec![]);
    }
    if let Some((j, k)) = pair_in_word(w) {
        w[j].sukun = false;
        w[k].shadda = true;
        return Some(vec![(i, j), (i, k)]);
    }
    if !opening_merges(ctx) {
        return Some(vec![]);
    }
    double_next(ctx, true);
    Some(vec![(i + 1, 0)])
}

/// The word is an opening whose last letter's name ends in a letter that merges into the next word's first.
fn opening_merges(ctx: &Ctx) -> bool {
    let w = ctx.word();
    let (Some(n), Some(j)) = (ctx.nxt().filter(|n| !n.shadda), last_sounding(w)) else { return false };
    let pair = w[j].rasm.zip(n.rasm).filter(|_| w[j].has(tag::FAWATIH) && ctx.joined());
    pair.is_some_and(|(a, b)| ctx.e.idgham.openings.get(a, b).is_some())
}

/// The sākin letter ending a word before the next word's vowelled first letter: the classes (the dhāl of إذ, the dāl of
/// قد, the feminine tāʾ, the lām of هل and بل, the sākin rāʾ before lām), one key for each group of letters met, and the
/// near pairs the chapter names at listed places (wafi 129-137, idah 125-131).
fn find_saghir(ctx: &Ctx) -> Vec<Site> {
    one(|| {
        let nw = ctx.next_word()?;
        let n = nw.first().filter(|n| !n.wasl && n.hamzah.is_none())?;
        let w = ctx.word();
        let j = last_start(w)?;
        if !w[j..].iter().any(|s| s.sukun) {
            return None;
        }
        let m = ctx.e.idgham.saghir.get(w[j].rasm?, n.rasm?)?;
        let first = cluster(nw, 0);
        let meets = ctx.joined()
            && vowelled(&first)
            && !first.has(SHADDA)
            && (!m.listed || (ctx.listed(tag::SAGHIR_PAIR) && listed(nw, tag::SAGHIR_PAIR)))
            && ends_as(w, &m.ends);
        meets.then(|| Site::new(m.key, j))
    })
}

/// The first letter loses its sukūn (and the hāʾ of ماليه its sakt, wafi 135), the next word's first letter takes a shaddah
/// (the letters of these classes keep no ghunnah or iṭbāq to draw). `izhar` writes nothing: the hāʾ of ماليه keeps the sakt
/// Ḥafṣ's text writes.
fn act_saghir(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    if v != Val::Idgham {
        return Some(vec![]);
    }
    let x = &mut ctx.word_mut()[site.seg];
    (x.sukun, x.sakt) = (false, false);
    x.tags |= tag::MERGED;
    double_next(ctx, true);
    Some(vec![(ctx.i, site.seg), (ctx.i + 1, 0)])
}

// --- the ghunnah ---

/// A tanwīn or nūn before wāw or yāʾ, read joined: idghām with or without the ghunnah. At a stop the next word is a fresh
/// start, its first letter undoubled.
fn find_ghunna(ctx: &Ctx) -> Vec<Site> {
    one(|| {
        ctx.nxt().filter(|n| among(n, "وي") && !n.shadda)?;
        let w = ctx.word();
        let j = final_nun(w).filter(|j| !w[*j].sukun)?;
        ctx.joined().then(|| Site::new(Key::IdghamGhunna, j))
    })
}

/// Without ghunnah the wāw or yāʾ takes a shaddah.
fn act_ghunna(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    if v != Val::BilaGhunna {
        return Some(vec![]);
    }
    double_next(ctx, true);
    Some(vec![(ctx.i + 1, 0)])
}

/// A nūn or tanwīn before the lām or rāʾ of the next word, read joined: only where the two are written apart, and so never
/// inside a word, whose nūn is not written (rawd 190).
fn find_ghunna_lam_ra(ctx: &Ctx) -> Vec<Site> {
    one(|| {
        ctx.nxt().filter(|n| among(n, "لر"))?;
        let j = final_nun(ctx.word()).filter(|j| !ctx.word()[*j].sukun && !ctx.word()[*j].sakt)?;
        ctx.joined().then(|| Site::new(Key::GhunnaLamRa, j))
    })
}

/// With the ghunnah it is written as before wāw and yāʾ, with no shaddah.
fn act_ghunna_lam_ra(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    match v {
        Val::None => return Some(vec![]),
        Val::Ghunna => {}
        _ => return None,
    }
    double_next(ctx, false);
    Some(vec![(ctx.i + 1, 0)])
}
