//! The stop of Ḥamzah and Hishām on the hamzah (docs/usul-model.md §6): stratum `F`, after madd, on the word stopped on.
//!
//! 1. Each hamzah the stop changes is classified from the word's letters ([`Hamzah`], `waqf/hamzah.rs`).
//! 2. Each class yields its [`Derivation`]s (`waqf/derive.rs`): a takhfīf, its madhhab, a stop mode and a length.
//! 3. The hamzahs of one word are combined by product within one madhhab (al-Murādī's regular way, muradi 225-226: all
//!    qiyāsī, then all rasmī): [`Stop::combos`]. The mixed product (muradi 226) is an option.
//! 4. Combinations whose letters, stop modes and lengths come out the same are one form (muradi 199): [`Stop::forms`].
//!
//! Which hamzahs a reader changes at a stop (medial and final, or final alone) is the statement `waqf_hamz`, the order of the
//! taḥqīq and the takhfīf after a zāʾid letter `waqf_zaid_order`, and the order of the two madhhabs `waqf_madhhab_order`: the
//! first three rules leave them on the word's last letter as tags, and the fourth writes the form chosen. What the word before a stop is read with (sakt, naql) is not
//! bound here to the stop's form: that is a relation's (`data/relations`).
use super::*;
use crate::data::yaml;
use crate::sound::{is, madd_letter};
use foldhash::HashMap;
use indexmap::IndexMap;
use serde::Deserialize;
use std::path::Path;

/// An enum whose values have the names the data and the records call them by.
macro_rules! named {
    ($(#[$m:meta])* $t:ident { $($(#[$n:meta])* $v:ident = $s:literal),+ $(,)? }) => {
        $(#[$m])*
        #[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
        pub enum $t { $($(#[$n])* $v),+ }
        impl $t {
            pub fn name(self) -> &'static str { match self { $($t::$v => $s),+ } }
        }
    };
}

mod derive;
mod hamzah;
pub use derive::{Derivation, Length, Letter, Madhhab, Mode, Options, Takhfif};
pub use hamzah::{Before, Cluster, Hamzah, Position, clusters, initial_spot, madd_before, word_form, written_prefix};

pub static RULES: &[Rule] = &[
    Rule { name: "waqf_scope", stratum: Stratum::F, find: find_scope, act: act_scope },
    Rule { name: "waqf_order", stratum: Stratum::F, find: find_order, act: act_order },
    Rule { name: "waqf_madhhab", stratum: Stratum::F, find: find_madhhab, act: act_madhhab },
    Rule { name: "waqf", stratum: Stratum::F, find: find_waqf, act: act_waqf },
];

/// `zaid_letters.yaml`: what a word's letters before a hamzah are, by the word's form ([`word_form`]). A form it does not
/// list is refused, not guessed.
pub struct Table {
    /// How many of the letters written before the hamzah are zāʾid (wafi 122-123; muradi 143-156; a root letter among
    /// them: wafi 122, muradi 74).
    prefix: HashMap<String, usize>,
    /// Whether the madd letter before the hamzah is zāʾid (wafi 115).
    madd: HashMap<String, bool>,
}

impl Table {
    /// `dir`: `data/statements`.
    pub fn load(dir: &Path) -> Res<Table> {
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct File {
            prefix: Prefix,
            madd: Madd,
        }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct Prefix {
            #[serde(rename = "cite")]
            _cite: Vec<String>,
            zaid: IndexMap<String, usize>,
            root: IndexMap<String, Root>,
        }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct Root {
            zaid: usize,
            #[serde(rename = "cite")]
            _cite: Vec<String>,
        }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct Madd {
            #[serde(rename = "cite")]
            _cite: Vec<String>,
            zaid: Vec<String>,
            asli: Vec<String>,
        }
        fn put<T>(m: &mut HashMap<String, T>, form: String, v: T) -> Res<()> {
            if m.contains_key(&form) {
                return Err(format!("zaid_letters.yaml: {form} is listed twice"));
            }
            m.insert(form, v);
            Ok(())
        }
        let f: File = yaml(&dir.join("zaid_letters.yaml"))?;
        let mut t = Table { prefix: HashMap::default(), madd: HashMap::default() };
        for (form, n) in f.prefix.zaid.into_iter().chain(f.prefix.root.into_iter().map(|(k, r)| (k, r.zaid))) {
            put(&mut t.prefix, form, n)?;
        }
        for (form, zaid) in f.madd.zaid.into_iter().map(|x| (x, true)).chain(f.madd.asli.into_iter().map(|x| (x, false))) {
            put(&mut t.madd, form, zaid)?;
        }
        Ok(t)
    }

    /// How many of the word's written candidate letters ([`written_prefix`]) are zāʾid.
    fn zaid_count(&self, cls: &[Cluster]) -> Res<usize> {
        let f = word_form(cls);
        self.prefix.get(&f).copied().ok_or_else(|| format!("zaid_letters.yaml: prefix: {f} is not listed"))
    }

    /// Whether the wāw or yāʾ before the word's hamzah ([`madd_before`]) is zāʾid, between the ʿayn and the lām.
    fn madd_zaid(&self, cls: &[Cluster]) -> Res<bool> {
        let f = word_form(cls);
        self.madd.get(&f).copied().ok_or_else(|| format!("zaid_letters.yaml: madd: {f} is not listed"))
    }
}

/// Which hamzahs of the word the reader changes (`waqf_hamz`).
#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub enum Scope {
    #[default]
    None,
    Final,
    /// Medial and final.
    All,
}

impl Scope {
    pub fn of(v: Val) -> Option<Scope> {
        Some(match v {
            Val::None => Scope::None,
            Val::Final => Scope::Final,
            Val::All => Scope::All,
            _ => return None,
        })
    }
    fn tag(self) -> Tags {
        [tag::WAQF_NONE, tag::WAQF_FINAL, tag::WAQF_ALL][self as usize]
    }
    fn on(w: &[Seg]) -> Scope {
        let on = |s: &Scope| w.last().is_some_and(|x| x.has(s.tag()));
        [Scope::Final, Scope::All].into_iter().find(on).unwrap_or_default()
    }
}

/// The order of the takhfīf and the taḥqīq of a vowelled hamzah made medial by a zāʾid letter (`waqf_zaid_order`;
/// docs/decisions.md). Not of ـئذ, nor of a sākin hamzah, whose takhfīf is always first.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub enum ZaidOrder {
    #[default]
    TakhfifFirst,
    TahqiqFirst,
}

impl ZaidOrder {
    pub fn of(v: Val) -> Option<ZaidOrder> {
        Some(match v {
            Val::TakhfifFirst => ZaidOrder::TakhfifFirst,
            Val::TahqiqFirst => ZaidOrder::TahqiqFirst,
            _ => return None,
        })
    }
    fn tag(self) -> Tags {
        [tag::WAQF_TAKHFIF_FIRST, tag::WAQF_TAHQIQ_FIRST][self as usize]
    }
    fn on(w: &[Seg]) -> ZaidOrder {
        let tahqiq = w.last().is_some_and(|x| x.has(tag::WAQF_TAHQIQ_FIRST));
        if tahqiq { ZaidOrder::TahqiqFirst } else { ZaidOrder::TakhfifFirst }
    }
}

/// The order of the two madhhabs' ways (`waqf_madhhab_order`): the qiyās's first, but at the words where a rāwī's own is the
/// rasm's (Ḥamzah's huzuwan: wafi 204-205).
#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub enum MadhhabOrder {
    #[default]
    QiyasFirst,
    RasmFirst,
}

impl MadhhabOrder {
    pub fn of(v: Val) -> Option<MadhhabOrder> {
        Some(match v {
            Val::QiyasFirst => MadhhabOrder::QiyasFirst,
            Val::RasmFirst => MadhhabOrder::RasmFirst,
            _ => return None,
        })
    }
    fn tag(self) -> Tags {
        [tag::WAQF_QIYAS_FIRST, tag::WAQF_RASM_FIRST][self as usize]
    }
    fn on(w: &[Seg]) -> MadhhabOrder {
        let rasm = w.last().is_some_and(|x| x.has(tag::WAQF_RASM_FIRST));
        if rasm { MadhhabOrder::RasmFirst } else { MadhhabOrder::QiyasFirst }
    }
}

/// One derivation for each hamzah the stop changes, the first hamzah first; empty where it changes none.
pub type Combo = Vec<(Hamzah, Derivation)>;

/// One distinct result of the stop, and every combination that gives it.
#[derive(Clone, Debug)]
pub struct Form {
    pub segs: Vec<Seg>,
    pub combos: Vec<Combo>,
}

impl Form {
    /// The labels of the combinations behind it that have one.
    pub fn labels(&self) -> Vec<String> {
        self.combos.iter().filter_map(|c| label(c)).collect()
    }
}

/// A stop on a word, as a reader makes it.
#[derive(Clone, Copy)]
pub struct Stop<'a> {
    pub table: &'a Table,
    pub scope: Scope,
    /// The word before, read joined to it ([`Ctx::prv`]).
    pub prev: Option<&'a [Seg]>,
    /// The word after opens with a hamzat al-waṣl.
    pub wasl_after: bool,
    pub order: ZaidOrder,
    pub madhhabs: MadhhabOrder,
}

impl Stop<'_> {
    /// The combinations of one derivation a hamzah: all qiyāsī, then all rasmī (or the rasmī first, by `madhhabs`), one that
    /// is both madhhabs' in either; or every combination, with `Options::mixed`. A word with no hamzah to change has the empty one.
    pub fn combos(&self, w: &[Seg], opts: Options) -> Res<Vec<Combo>> {
        let hzs = self.spots(w)?;
        if hzs.is_empty() {
            return Ok(vec![vec![]]);
        }
        let mut per = vec![];
        for hz in hzs {
            per.push(self.derive(w, &hz, opts)?.into_iter().map(|d| (hz, d)).collect::<Vec<_>>());
        }
        let (first, second) = match self.madhhabs {
            MadhhabOrder::QiyasFirst => (Madhhab::Qiyasi, Madhhab::Rasmi),
            MadhhabOrder::RasmFirst => {
                per.iter_mut().for_each(|ds| ds.sort_by_key(|(_, d)| d.madhhab != Madhhab::Rasmi));
                (Madhhab::Rasmi, Madhhab::Qiyasi)
            }
        };
        // the first hamzah moved by naql, the second, made medial by it, is not read with taḥqīq (budur 41, 61, 282)
        let kept = |c: &Combo| {
            let naql = c.first().is_some_and(|(_, d)| d.initial && d.takhfif == Takhfif::Naql);
            !(naql && c.iter().any(|(h, d)| h.istifham && d.takhfif == Takhfif::Tahqiq))
        };
        // (a hamzah's derivations all differ, so a combination comes twice only where both routes give it: all of both)
        let both = |c: &[(Hamzah, Derivation)]| c.iter().all(|(_, d)| d.madhhab == Madhhab::Both);
        let out = if opts.mixed {
            product(&per, |_| true).into_iter().filter(kept).collect()
        } else {
            let mut out = product(&per, |d| d.madhhab != second);
            out.extend(product(&per, |d| d.madhhab != first).into_iter().filter(|c| !both(c)));
            out.retain(kept);
            out
        };
        if !out.iter().any(unequal) {
            return Ok(out);
        }
        // two tas-hīls after alifs in one word: the equal lengths first, then the unequal (budur 65 has the equal ones,
        // muradi 225 both), within each group of the first hamzah's taḥqīq or takhfīf
        let tahqiq = |c: &Combo| c[0].1.takhfif == Takhfif::Tahqiq;
        let first = out.first().is_some_and(tahqiq);
        let mut out = out;
        out.sort_by_key(|c| (tahqiq(c) != first, unequal(c)));
        Ok(out)
    }

    /// The distinct results of the stop, in the order of their first combination. A word with nothing to change has one,
    /// itself.
    pub fn forms(&self, w: &[Seg], opts: Options) -> Res<Vec<Form>> {
        let mut out: IndexMap<_, Form> = IndexMap::new();
        for c in self.combos(w, opts)? {
            let segs = apply(w, &c);
            let sound: Vec<_> = c.iter().map(|(_, d)| (d.mode, d.length)).collect();
            let key = (segs.iter().map(|s| s.untagged()).collect::<Vec<_>>(), sound);
            out.entry(key).or_insert(Form { segs, combos: vec![] }).combos.push(c);
        }
        Ok(out.into_values().collect())
    }

    /// The number of distinct readings of the stop: each result with the ways the stop itself multiplies it.
    pub fn count(&self, w: &[Seg], opts: Options) -> Res<usize> {
        let changed_final = self.spots(w)?.iter().any(|h| h.position == Position::Final);
        // (the stop's ways are of the word before its hamzah is changed: a medial hamzah eased does not take the madd
        // ʿāriḍ away; a derivation that leaves no madd letter there does)
        let ways = |f: &Form| stop_factor(w, changed_final, f.combos[0].iter().all(|(_, d)| d.arid));
        Ok(self.forms(w, opts)?.iter().map(ways).sum())
    }

    /// The word at the stop in the form of that label (or of the derivations' ids), the empty one the first; `None` where
    /// the word has no such form.
    fn write(&self, w: &[Seg], form: &str) -> Option<Vec<Seg>> {
        if form.is_empty() {
            return Some(self.forms(w, Options::default()).ok()?.swap_remove(0).segs);
        }
        let all = self.combos(w, Options::ALL).ok()?;
        let id = |c: &Combo| c.iter().map(|(_, d)| d.id()).collect::<Vec<_>>().join("+");
        all.iter().find(|c| label(c).as_deref() == Some(form) || id(c) == form).map(|c| apply(w, c))
    }
}

/// Every choice of one kept derivation from each hamzah's, the last hamzah's turning first.
fn product(per: &[Vec<(Hamzah, Derivation)>], keep: impl Fn(&Derivation) -> bool) -> Vec<Combo> {
    per.iter().fold(vec![vec![]], |out, ds| {
        let ds: Vec<_> = ds.iter().filter(|(_, d)| keep(d)).collect();
        let with = |c: &Combo, d: &(Hamzah, Derivation)| c.iter().chain([d]).cloned().collect();
        out.iter().flat_map(|c| ds.iter().map(move |d| with(c, d))).collect()
    })
}

/// The combination eases two hamzahs by tas-hīl after an alif with different lengths.
fn unequal(c: &Combo) -> bool {
    let mut lengths = c.iter().filter(|(_, d)| d.takhfif == Takhfif::Tashil).filter_map(|(_, d)| d.length);
    lengths.next().is_some_and(|a| lengths.any(|b| b != a))
}

/// The label of a combination, the hamzahs' joined by "+" ("tahqiq" for a word with nothing to change); `None` where one
/// derivation has none.
pub fn label(c: &[(Hamzah, Derivation)]) -> Option<String> {
    let Some(((_, d), rest)) = c.split_first() else { return Some("tahqiq".into()) };
    if d.initial {
        // the word's own label, behind "naql+" where the first hamzah's vowel moves
        let (own, rest) = (d.old?, label(rest)?);
        return Some(if own.is_empty() { rest } else { format!("{own}+{rest}") });
    }
    Some(c.iter().map(|(_, d)| d.old).collect::<Option<Vec<_>>>()?.join("+"))
}

/// The word with the combination's derivations written, the last hamzah first.
pub fn apply(w: &[Seg], c: &[(Hamzah, Derivation)]) -> Vec<Seg> {
    let mut cls = clusters(w);
    for (hz, d) in c.iter().rev().filter(|(_, d)| !d.rep.is_empty()) {
        let k = hz.cl;
        if d.initial {
            // no cluster is before it in the word: the hamzah alone is replaced. It goes where an alif follows it as the
            // other hamzahs' derivations left it, an eased second hamzah's seat too; on the line it is no letter of the
            // rasm, and nothing is left to write
            let alif = |x: &Seg| is(x, 'ا') && !x.wasl && (x.hamzah.is_none() || x.tashil);
            let gone = cls.get(k + 1).is_some_and(|n| alif(&n[0])) || cls[k][0].hamzah == Some(hamzah::Head::Line);
            cls.splice(k..=k, if gone { vec![] } else { d.rep.clone() });
            continue;
        }
        let mut new = d.rep.clone();
        if d.takhfif == Takhfif::Tashil && cls[k][0].madd {
            // أٓ: the alif after the hamzah is still read when it is eased
            new.iter_mut().flatten().filter(|x| x.tashil).for_each(|x| x.tags |= tag::EASED_MADD);
        }
        if cls[k].iter().any(|x| x.imala) {
            // the hamzah's imālah stays with its fatḥah: on the eased hamzah (budur 107, 189, 232), or on the letter
            // before where naql or idghām gives it the fatḥah (budur 247)
            match d.takhfif {
                Takhfif::Tashil => new.iter_mut().flatten().filter(|x| x.tashil).for_each(|x| x.imala = true),
                Takhfif::Naql | Takhfif::Idgham => new[0][0].imala = true,
                _ => {}
            }
        }
        if d.trail {
            let trail = cls[k][1..].iter().filter(|s| s.small == Some(Small::Alif)).copied();
            if new[1][0].tatweel {
                // after the standing dot the small alif has a kashida of its own
                let own: Vec<Cluster> = trail.map(|s| vec![Seg { tatweel: true, ..s }]).collect();
                new.splice(2..2, own);
            } else {
                new[1].extend(trail);
            }
        }
        // (a rasm alif after the hamzah is kept: the stop form keeps the rasm)
        let end = (k + 1 + d.eat).min(cls.len());
        cls.splice(k - 1 - d.back..end, new);
    }
    cls.concat()
}

/// The ways the stop itself multiplies a result whose last letter is no changed hamzah: the stop modes its vowel allows,
/// and with iskān and ishmām the three lengths of a madd letter before it (rawm keeps the qaṣr; muradi 190, 205, 206, 230).
/// `arid`: `false` where the result left no madd letter there (muradi 231).
fn stop_factor(w: &[Seg], changed_final: bool, arid: bool) -> usize {
    if changed_final || w.is_empty() {
        return 1;
    }
    let passed = |s: &Seg| s.silent.is_some() || matches!(s.small, Some(Small::Waw | Small::Ya));
    let j = w.iter().rposition(|s| !passed(s)).unwrap_or(0);
    let last = &w[j];
    if is(last, 'ة')
        || (last.tanwin.is_some() && last.vowel == Some(Vowel::A))
        || (is(last, 'ا') && j > 0 && w[j - 1].tanwin.is_some())
    {
        return 1;
    }
    let arid = arid && j > 0 && madd_letter(w, j - 1);
    let modes = Mode::of(last.vowel.filter(|_| !last.sukun));
    modes.iter().map(|m| if arid && *m != Mode::Rawm { 3 } else { 1 }).sum()
}

/// The word stopped on, where it has a hamzah after its first letter or opens with one after the sākin of the word before.
fn find_scope(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let inner = || w.iter().skip(1).any(|s| !s.attached() && hamzah::is_hamzah(s));
    let here = ctx.stop() && !w.is_empty() && (inner() || initial_spot(w, prev(ctx)));
    if here { vec![Site::new(Key::WaqfHamz, w.len() - 1)] } else { vec![] }
}

fn find_order(ctx: &Ctx) -> Vec<Site> {
    find_scope(ctx).into_iter().map(|s| Site::new(Key::WaqfZaidOrder, s.seg)).collect()
}

fn find_madhhab(ctx: &Ctx) -> Vec<Site> {
    find_scope(ctx).into_iter().map(|s| Site::new(Key::WaqfMadhhabOrder, s.seg)).collect()
}

fn tag_last(ctx: &mut Ctx, t: Tags) -> Option<Touched> {
    ctx.word_mut().last_mut()?.tags |= t;
    Some(vec![])
}

fn act_scope(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    tag_last(ctx, Scope::of(v)?.tag())
}

fn act_order(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    tag_last(ctx, ZaidOrder::of(v)?.tag())
}

fn act_madhhab(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    tag_last(ctx, MadhhabOrder::of(v)?.tag())
}

fn prev<'a>(ctx: &'a Ctx) -> Option<&'a [Seg]> {
    ctx.prv().map(|w| w.as_slice())
}

/// The stop as the first three rules left it on the word.
fn stop<'a>(ctx: &'a Ctx) -> Stop<'a> {
    let w = ctx.word();
    Stop {
        table: &ctx.e.waqf,
        scope: Scope::on(w),
        prev: prev(ctx),
        wasl_after: ctx.nxt().is_some_and(|n| n.wasl),
        order: ZaidOrder::on(w),
        madhhabs: MadhhabOrder::on(w),
    }
}

/// The word stopped on, where the stop changes a hamzah of it. Not a word with stops of its own on the rasm: `rasm` has
/// them. A word the table does not list is a site too, which no value then writes.
fn find_waqf(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let here = ctx.stop() && !w.is_empty() && ctx.p.rasm.is_empty() && stop(ctx).spots(w).map_or(true, |s| !s.is_empty());
    if here { vec![Site::new(Key::Waqf, w.len() - 1)] } else { vec![] }
}

/// The chosen form is the word's that the passage stops on. The passage's last word is one stopped on too, where it is only
/// the word after the stop: it takes its first form.
fn act_waqf(ctx: &mut Ctx, _: Site, _: Val) -> Option<Touched> {
    let form = if ctx.p.stops.contains(&ctx.i) { ctx.p.form.as_str() } else { "" };
    let mut new = stop(ctx).write(ctx.word(), form)?;
    let set = Scope::on(ctx.word()).tag() | ZaidOrder::on(ctx.word()).tag() | MadhhabOrder::on(ctx.word()).tag();
    if let (Some(x), Some(old)) = (new.last_mut(), ctx.word().last()) {
        x.tags |= Tags(old.tags.0 & set.0);
    }
    let i = ctx.i;
    let touched = (0..new.len()).map(|j| (i, j)).collect();
    ctx.word_mut().segs = new;
    Some(touched)
}
