//! The yāʾ al-iḍāfah, the ṣilah of the hāʾ and of the plural mīm, the plural pronoun's hāʾ and mīm (`ha_mim_jam.yaml`) and
//! the yāʾāt al-zawāʾid (`ya_zaida.yaml`): stratum `A`, before the hamzah, the idghām and the madd, so that the madd reads
//! a kept yāʾ before a hamzah as a munfaṣil, and the idghām the word's real last letter.
use super::*;
use crate::sound::{among, before, is, madd_letter};
use crate::text::{self, DAMMA, FATHA, KASRA, SHADDA, SUKUN};

pub static RULES: &[Rule] = &[
    Rule { name: "ya_idafa", stratum: Stratum::A, find: find_ya_idafa, act: act_ya_idafa },
    Rule { name: "silah_listed", stratum: Stratum::A, find: find_silah_listed, act: act_silah_listed },
    Rule { name: "silah_ha", stratum: Stratum::A, find: find_silah_ha, act: act_silah_ha },
    Rule { name: "silah_mim", stratum: Stratum::A, find: find_silah_mim, act: act_silah_mim },
    Rule { name: "ha_jam", stratum: Stratum::A, find: find_ha_jam, act: act_ha_jam },
    Rule { name: "ya_zaida", stratum: Stratum::A, find: find_ya_zaida, act: act_ya_zaida },
];

/// The yāʾ al-iḍāfah's case, from what the next word starts with. At a stop the next word is not read.
fn ya_case(ctx: &Ctx) -> Key {
    let Some(n) = ctx.nxt().filter(|_| !ctx.stop()) else { return Key::YaIdafaOther };
    if n.hamzah.is_some() {
        return match n.vowel {
            Some(Vowel::A) => Key::YaIdafaFath,
            Some(Vowel::I) => Key::YaIdafaKasr,
            Some(Vowel::U) => Key::YaIdafaDamm,
            None => Key::YaIdafaOther,
        };
    }
    match (n.wasl, n.has(tag::ARTICLE)) {
        (true, true) => Key::YaIdafaLam,
        (true, false) => Key::YaIdafaWasl,
        _ => Key::YaIdafaOther,
    }
}

fn find_ya_idafa(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    (0..w.len()).filter(|j| w[*j].has(tag::YA_IDAFA)).map(|j| Site::new(ya_case(ctx), j)).collect()
}

fn act_ya_idafa(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    let j = site.seg;
    match v {
        Val::Opened => ctx.word_mut()[j].vowel = Some(Vowel::A),
        Val::Sukun => {
            // (a madd letter after the kasrah of its word; after an alif, 6:162:5, a sākin of its own)
            let w = ctx.word_mut();
            w[j].sukun = !madd_letter(w, j);
            return Some(vec![]);
        }
        Val::Dropped => drop(ctx.word_mut().remove(j)),
        _ => return None,
    }
    Some(vec![(ctx.i, j)])
}

fn silah(v: Vowel) -> Seg {
    Seg { tags: tag::SILAH, ..Seg::small(if v == Vowel::I { Small::Ya } else { Small::Waw }) }
}

/// The mīm al-jamʿ before a mutaḥarrik (wafi 51), before a hamzat al-qaṭʿ its own key (Warsh's ṣilah, wafi 52). On a
/// sūrah's last word the ṣilah stays (the basmalah and the next sūrah open with a mutaḥarrik), but the next sūrah's hamzah
/// is not read, so Warsh's, which only a hamzah calls, does not come (wafi 46-47, 52).
fn find_silah_mim(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    if !w.last().is_some_and(|s| s.has(tag::MIM_JAM)) || ctx.stop() {
        return vec![];
    }
    let Some(n) = ctx.nxt().filter(|n| !n.wasl) else { return vec![] };
    let hamzah = n.hamzah.is_some() && !ctx.sura_end();
    vec![Site::new(if hamzah { Key::SilahMimHamza } else { Key::SilahMim }, w.len() - 1)]
}

fn act_silah_mim(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    match v {
        Val::Sukun => return Some(vec![]),
        Val::Silah => {}
        _ => return None,
    }
    let (i, j) = (ctx.i, site.seg);
    let w = ctx.word_mut();
    let m = w[j];
    w[j] = Seg { rasm: m.rasm, vowel: Some(Vowel::U), tags: m.tags, id: m.id, ..Seg::default() };
    w.insert(j + 1, silah(Vowel::U));
    let mut touched = vec![(i, j), (i, j + 1)];
    if let Some(n) = ctx.nxt().copied()
        && is(&n, 'م')
        && n.shadda
    {
        ctx.set_next(Seg { shadda: false, ..n }); // the mīm no longer merges into the next mīm
        touched.push((i + 1, 0));
    }
    Some(touched)
}

/// After a sākin (`silah_ha`) or between two mutaḥarriks (`silah_ha_mutaharrik`), before a mutaḥarrik. The second is
/// written at a stop too (the muṣḥaf writes the ṣilah at an āyah's end).
fn find_silah_ha(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let Some(h) = w.last().filter(|h| h.has(tag::PRONOUN_HA) && !h.has(tag::SILAH_LISTED)) else { return vec![] };
    let j = w.len() - 1;
    let (Some(p), Some(n)) = (before(w, j), ctx.nxt()) else { return vec![] };
    if !matches!(h.vowel, Some(Vowel::I | Vowel::U)) || n.wasl {
        return vec![];
    }
    let after_sakin = (among(p, "يواى") && p.vowel.is_none())
        || p.sukun
        || p.small == Some(Small::Alif)
        || (h.shadda && is(p, 'ه') && p.vowel.is_none());
    if after_sakin {
        return if ctx.stop() { vec![] } else { vec![Site::new(Key::SilahHa, j)] };
    }
    if p.vowel.is_some() && n.vowel.is_some() { vec![Site::new(Key::SilahHaMutaharrik, j)] } else { vec![] }
}

fn act_silah_ha(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    match v {
        Val::None => return Some(vec![]),
        Val::Silah => {}
        _ => return None,
    }
    let j = site.seg;
    let w = ctx.word_mut();
    let s = silah(w[j].vowel?);
    w.insert(j + 1, s);
    Some(vec![(ctx.i, j + 1)])
}

/// A listed hāʾ, before a word read joined or at a stop (the muṣḥaf writes its waṣl form there too: يَرَهُۥ 99:8).
fn find_silah_listed(ctx: &Ctx) -> Vec<Site> {
    if ctx.nxt().is_none() {
        return vec![];
    }
    ctx.word().iter().rposition(|s| s.has(tag::SILAH_LISTED)).map(|j| Site::new(Key::SilahHaListed, j)).into_iter().collect()
}

/// The listed hāʾ under its value: with or without a hamzah before it (أرجه), then its ṣilah, its vowel alone, or sukūn.
fn act_silah_listed(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    use Val::*;
    let hamz = matches!(v, HamzDammQasr | HamzDammSilah | HamzKasrQasr);
    let vowel = match v {
        HamzDammQasr | HamzDammSilah => Some(Vowel::U),
        KasrHa | HamzKasrQasr | NohamzKasrQasr | NohamzKasrSilah => Some(Vowel::I),
        Silah | None | Sukun | NohamzSilah | NohamzSukun => Option::None,
        _ => return Option::None,
    };
    let (i, mut j) = (ctx.i, site.seg);
    let w = ctx.word_mut();
    let mut touched = vec![];
    if hamz && !(is(&w[j - 1], 'ي') && w[j - 1].hamzah.is_some()) {
        w.insert(j, Seg { hamzah: Some(Hamzah::Above), sukun: true, ..Seg::letter('ي') });
        touched.push((i, j));
        j += 1;
    }
    touched.push((i, j));
    let (h, p) = (w[j], w[j - 1]);
    if matches!(v, Sukun | NohamzSukun) {
        w[j] = Seg { vowel: Option::None, sukun: true, ..h };
        return Some(touched);
    }
    let vowel = vowel.unwrap_or(if p.vowel == Some(Vowel::I) || (is(&p, 'ي') && p.hamzah.is_some()) {
        Vowel::I
    } else {
        h.vowel.unwrap_or(if matches!(p.vowel, Some(Vowel::A | Vowel::U)) { Vowel::U } else { Vowel::I })
    });
    w[j] = Seg { vowel: Some(vowel), sukun: false, ..h };
    if matches!(v, Silah | HamzDammSilah | NohamzKasrSilah | NohamzSilah) {
        w.insert(j + 1, silah(vowel));
        touched.push((i, j + 1));
    }
    Some(touched)
}

/// The index of the hāʾ in a word that ends with the plural (هِمۡ), feminine-plural (هِنَّ) or dual (هِمَا) pronoun right after
/// a sākin yāʾ (idah 55: not the singular, not after another letter or a moving yāʾ); the mīm sākin, or bare where Ḥafṣ's
/// text writes no sukūn on it before a bāʾ or a mīm; at a stop whatever vowel it has in waṣl (idah 60; budur 43).
fn yaqub_ha(cls: &[Cl], stop: bool) -> Option<usize> {
    let n = cls.len();
    [n.checked_sub(2), n.checked_sub(3)].into_iter().flatten().filter(|k| *k >= 1).find(|&k| {
        if cls[k].b() != 'ه' || !cls[k].has(KASRA) {
            return false;
        }
        let pronoun = match &cls[k + 1..] {
            [m] => (m.b() == 'م' && (m.has(SUKUN) || !m.vowel() || stop)) || (m.b() == 'ن' && m.has(SHADDA)),
            [m, a] => m.b() == 'م' && m.has(FATHA) && a.b() == 'ا',
            _ => false,
        };
        let y = &cls[k - 1];
        pronoun && y.b() == 'ي' && !y.any(&[FATHA, DAMMA, KASRA, SHADDA])
    })
}

/// The plural pronoun's hāʾ with kasrah after a sākin yāʾ or a kasrah, before a hamzat waṣl (`ha_jam_sakin_*`, and its
/// mīm's own key); in عليهم إليهم لديهم (`ha_jam_yaa`); after the sākin yāʾ for the plural, feminine plural and dual
/// (`ha_jam_yaqub`); at the listed places whose yāʾ the jazm dropped (`ha_jam_dropped`). At a stop the next word is not
/// read: the mīm is sākin, the hāʾ as before a sākin mīm (wafi 51-52).
fn find_ha_jam(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    if !w.iter().any(|s| is(s, 'ه')) {
        return vec![];
    }
    let (cls, st) = clusters(w);
    let Some(last) = cls.last() else { return vec![] };
    let wasl = !ctx.stop() && ctx.nxt().is_some_and(|n| n.wasl);
    // (the mīm and hāʾ as Ḥafṣ writes them: a ṣilah letter the earlier rules wrote after the mīm is passed over)
    let silah = last.is("ۥۦ") && cls.len() > 1 && cls[cls.len() - 2].b() == 'م';
    let core = &cls[..cls.len() - silah as usize];
    let n = core.len();
    let mut out = vec![];
    if n >= 3 && core[n - 1].b() == 'م' && core[n - 2].b() == 'ه' && core[n - 2].has(KASRA) {
        let (m, y) = (&core[n - 1], &core[n - 3]);
        let yaa = y.b() == 'ي' && !y.any(&text::SHORT);
        if m.has(DAMMA) && wasl && (yaa || y.has(KASRA)) {
            out.push(Site::new(if yaa { Key::HaJamSakinYaa } else { Key::HaJamSakinKasra }, st[n - 2]));
            out.push(Site::new(Key::MimJamSakin, st[n - 1]));
        } else if (m.has(SUKUN) || !m.vowel() || silah || ctx.stop())
            && !wasl
            && y.has(SUKUN)
            && y.b() == 'ي'
            && ctx.listed(tag::HA_YAA)
        {
            out.push(Site::new(Key::HaJamYaa, st[n - 2]));
        }
    }
    if let Some(k) = yaqub_ha(core, ctx.stop())
        && !ctx.listed(tag::HA_YAA)
        && !(wasl && core[k + 1].b() == 'م' && n == k + 2)
    {
        out.push(Site::new(Key::HaJamYaqub, st[k]));
    }
    if ctx.listed(tag::HA_DROPPED)
        && let Some(k) = (0..n - 1).rev().find(|k| core[*k].b() == 'ه' && core[k + 1].b() == 'م')
    {
        out.push(Site::new(Key::HaJamDropped, st[k]));
    }
    out
}

fn act_ha_jam(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    let j = site.seg;
    let w = ctx.word_mut();
    if site.key == Key::MimJamSakin {
        // kasrah, or the hāʾ's vowel (itbāʿ); else the ḍammah of Ḥafṣ's text
        if !matches!(v, Val::KasrMim | Val::Itbaa) {
            return Some(vec![]);
        }
        let h = w[..j].iter().rev().find(|s| is(s, 'ه'))?;
        let i = v == Val::KasrMim || h.vowel == Some(Vowel::I);
        w[j].vowel = Some(if i { Vowel::I } else { Vowel::U });
    } else {
        if v != Val::DammHa || w[j].vowel != Some(Vowel::I) {
            return Some(vec![]);
        }
        w[j].vowel = Some(Vowel::U);
    }
    Some(vec![(ctx.i, j)])
}

fn find_ya_zaida(ctx: &Ctx) -> Vec<Site> {
    if ctx.listed(tag::YA_ZAIDA | tag::YA_ZAIDA_HAFS) {
        vec![Site::new(Key::YaZaidaListed, ctx.word().len() - 1)]
    } else {
        vec![]
    }
}

/// The listed yāʾ kept in waṣl, at a stop, in both, or dropped; a small yāʾ after the kasrah. Where Ḥafṣ keeps it, written
/// small (ءَاتَىٰنِۦَ) or in full (تَسۡـَٔلۡنِي), the value drops it or, at a stop, takes its fatḥah off. `kept_both_fath`: a
/// fatḥah in waṣl and sākinah at a stop (idah 183).
fn act_ya_zaida(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    use Val::*;
    let (i, stop, hafs) = (ctx.i, ctx.stop(), ctx.listed(tag::YA_ZAIDA_HAFS));
    let kept = if stop { matches!(v, KeptBoth | KeptBothFath | KeptWaqf) } else { matches!(v, KeptWasl | KeptBoth | KeptBothFath) };
    let w = ctx.word_mut();
    let j = w.len() - 1;
    if hafs && (w[j].small == Some(Small::Ya) || is(&w[j], 'ي')) {
        if !kept {
            w.pop();
            return Some(vec![(i, j - 1)]);
        }
        if stop {
            w[j].vowel = Option::None;
            return Some(vec![(i, j)]);
        }
        return Some(vec![]);
    }
    if !kept {
        return Some(vec![]);
    }
    let vowel = (v == KeptBothFath && !stop).then_some(Vowel::A);
    w.push(Seg { vowel, tags: tag::YA_ZAIDA_LETTER, ..Seg::small(Small::Ya) });
    Some(vec![(i, j + 1)])
}
