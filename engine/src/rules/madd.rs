//! Madd. The keys that change no text (`KEYS`: the līn letter before a hamzah, the opening mīm that takes a ḥarakah) are
//! found on the word as given, before any rule; the madd ʿāriḍ (`ARID`), one too, once the word's last letter is settled. The others (stratum `E`) are found on the letters the earlier
//! rules left: a madd letter before a hamzah in its word (muttaṣil), at its word's end before a hamzah (munfaṣil, the ṣilah
//! letter included), before a sākin or a doubled letter (lāzim), and after a hamzah (badal). A sign is drawn for the
//! muttaṣil and the lāzim always, for the munfaṣil unless its value is qaṣr; the badal's lengths are not drawn.
use super::*;
use crate::sound::{among, is, last_sounding, madd_letter};

pub static KEYS: &[Rule] = &[
    Rule { name: "lin_hamz", stratum: Stratum::A, find: find_lin_hamz, act: act_none },
    Rule { name: "lazim_haraka", stratum: Stratum::A, find: find_lazim_haraka, act: act_none },
];

/// Run after the yāʾ al-iḍāfah's rule, of the same stratum: whether the last letter has a vowel is that rule's to say.
pub static ARID: &[Rule] = &[Rule { name: "madd_arid", stratum: Stratum::A, find: find_arid, act: act_none }];

pub static RULES: &[Rule] = &[
    Rule { name: "muttasil", stratum: Stratum::E, find: find_muttasil, act: act_sign },
    // (before the munfaṣil: it says whether the letter is the munfaṣil's)
    Rule { name: "isqat", stratum: Stratum::E, find: find_isqat, act: act_isqat },
    Rule { name: "munfasil", stratum: Stratum::E, find: find_munfasil, act: act_sign },
    Rule { name: "lazim", stratum: Stratum::E, find: find_lazim, act: act_sign },
    Rule { name: "badal", stratum: Stratum::E, find: find_badal, act: act_badal },
];

fn first(w: &[Seg], key: Key, t: Tags) -> Vec<Site> {
    w.iter().position(|s| s.has(t)).map(|j| Site::new(key, j)).into_iter().collect()
}

/// At a stop: the madd letter before the last letter (the tag `arid`), whose ʿāriḍ is of a vowelled letter the stop makes
/// sākin (wafi 79-80, idah 85). The last letter is the last one read, a silent alif after it passed over. It gives nothing
/// where:
///
/// - the last letter is sākin in the reading itself, joined too: the madd is lāzim, the full length alone, joined and stopped
///   on (محياي with the sākin yāʾ: wafi 79, budur 113, ghayth-2 16; 39:56:4: idah 353; Abū Jaʿfar's 2:233:23, 2:282:112:
///   idah 215);
/// - the last letter is itself a madd letter: a yāʾ zāʾidah kept at the stop (13:9:5 for Ibn Kathīr; dropped, it leaves the
///   letter before it last), a wāw or a small alif before a silent alif (2:14:5, 2:275:3);
/// - none of the word's stops on the rasm leaves a madd letter before the letter stopped on.
///
/// A vowelled letter before a silent alif has its lengths in the ways of the stop (`ends.rs`; 11:68:7 for Ḥafṣ), not here.
fn find_arid(ctx: &Ctx) -> Vec<Site> {
    let (w, forms) = (ctx.word(), &ctx.p.rasm);
    if !ctx.stop() || ends_still(w) || (!forms.is_empty() && !forms.iter().any(|f| f.arid(w))) {
        return vec![];
    }
    first(w, Key::MaddArid, tag::ARID)
}

/// The word's last letter read is one a stop makes no sākin of: sākin of itself, or a madd letter.
fn ends_still(w: &[Seg]) -> bool {
    last_sounding(w).is_some_and(|j| sakin(&w[j]) || madd_letter(w, j))
}

/// The līn letter before a hamzah in its word (the tag `lin`; wafi 82-83, idah 84).
fn find_lin_hamz(ctx: &Ctx) -> Vec<Site> {
    first(ctx.word(), Key::LinHamz, tag::LIN)
}

/// The mīm ending a sūrah's opening letters, read joined before a hamzat waṣl or a hamzah: it takes a ḥarakah not its own
/// (wafi 80-81; الٓمٓ before ٱللَّهُ and before أَحَسِبَ).
fn find_lazim_haraka(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let (Some(last), Some(n)) = (w.last(), ctx.nxt()) else { return vec![] };
    let here = !ctx.stop()
        && is(last, 'م')
        && last.has(tag::MADD_HARFI)
        && (n.wasl || n.hamzah.is_some())
        && w.iter().all(|s| s.has(tag::FAWATIH));
    if here { vec![Site::new(Key::MaddLazimHaraka, w.len() - 1)] } else { vec![] }
}

/// A madd letter before a hamzah with a vowel in its word (before a sākin hamzah the spine draws none: فَٱدَّٰرَٰءۡتُمۡ). Before
/// an eased hamzah it has a key of its own: the madd, or its qaṣr (wafi 94-95, idah 112-113). Not the hāʾ of tanbīh before
/// an eased hamzah (wafi 236 makes it a munfaṣil), nor on a word stopped on in the ways the books state for it, each of
/// which has its length.
fn find_muttasil(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let stated = !ctx.p.rasm.is_empty() && ctx.p.stops.contains(&ctx.i);
    let mut out = vec![];
    for j in 0..w.len().saturating_sub(1) {
        let h = &w[j + 1];
        if h.hamzah.is_some()
            && !h.sukun
            && madd_letter(w, j)
            && !w[j].has(tag::INNER_MUNFASIL | tag::IDKHAL)
            && !(h.tashil && stated)
        {
            out.push(Site::new(if h.tashil { Key::MuttasilTashil } else { Key::Muttasil }, j));
        }
    }
    out
}

/// The madd letter left at a word's end by the first of two like hamzahs across words, dropped (`before_isqat`): the
/// munfaṣil's length where the first hamzah is the one dropped, or a muttaṣil's tawassuṭ, for the hamzah that was there
/// (wafi 92, 94-95).
fn find_isqat(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    match last_sounding(w) {
        Some(j) if w[j].has(tag::BEFORE_ISQAT) && madd_letter(w, j) => vec![Site::new(Key::MuttasilIsqat, j)],
        _ => vec![],
    }
}

/// `tawassut`: the sign, and the letter is no munfaṣil's (`isqat_madd`), so a tawassuṭ of the munfaṣil gives the tawassuṭ
/// alone, as wafi 95 has it. `as_munfasil`: the munfaṣil's rule reads the letter.
fn act_isqat(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    match v {
        Val::AsMunfasil => return Some(vec![]),
        Val::Tawassut => {}
        _ => return None,
    }
    let s = &mut ctx.word_mut()[site.seg];
    s.madd = true;
    s.tags |= tag::ISQAT_MADD;
    Some(vec![(ctx.i, site.seg)])
}

/// A madd sign on the site's letter, for any length but qaṣr.
fn act_sign(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    match v {
        Val::Qasr => return Some(vec![]),
        // (the lengths beside the three of the twenty have no sign of their own: the maddah of the tawassuṭ)
        Val::Tawassut | Val::Ishba | Val::Tul | Val::FuwayqQasr | Val::FuwayqTawassut => {}
        _ => return None,
    }
    let s = &mut ctx.word_mut()[site.seg];
    if std::mem::replace(&mut s.madd, true) {
        return Some(vec![]);
    }
    Some(vec![(ctx.i, site.seg)])
}

/// A madd letter ending the word before the next word's hamzah. Written at a stop too, as the muṣḥaf writes the waṣl form
/// at an āyah's end; not after a sūrah's last word, but where the reader joins the two, nor after the passage's last.
fn find_munfasil(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let mut out: Vec<Site> =
        (0..w.len()).filter(|j| w[*j].has(tag::INNER_MUNFASIL)).map(|j| Site::new(Key::Munfasil, j)).collect();
    if let Some(j) = last_sounding(w)
        && ctx.nxt().is_some_and(|n| n.hamzah.is_some())
        && madd_letter(w, j)
        && !w[j].has(tag::ISQAT_MADD)
        && (!ctx.listed(tag::SURA_END) || ctx.sura_wasl())
    {
        out.push(Site::new(Key::Munfasil, j));
    }
    out
}

/// A consonant with no vowel: a sukūn, or a bare rasm letter (the sākin yāʾ after an alif).
fn sakin(s: &Seg) -> bool {
    s.sukun
        || (s.rasm.is_some()
            && s.small.is_none()
            && s.vowel.is_none()
            && s.silent.is_none()
            && s.hamzah.is_none()
            && !s.wasl
            && !s.shadda)
}

/// A wāw or yāʾ with no vowel or shaddah after a fatḥah.
fn lin_letter(w: &[Seg], j: usize) -> bool {
    let s = &w[j];
    among(s, "وي")
        && s.hamzah.is_none()
        && s.vowel.is_none()
        && !s.shadda
        && s.silent.is_none()
        && s.small.is_none()
        && w[j - 1].vowel == Some(Vowel::A)
}

/// The madd lāzim: in a word and in the openings' letters. Its līn letter, the ʿayn of 19:1 and 42:2 and the yāʾ Ibn
/// Kathīr's doubled nūn follows (28:27:8, 41:29:6), has two lengths and a key of its own (wafi 81).
fn find_lazim(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let n = w.len().saturating_sub(1);
    let mut out = vec![];
    for (j, s) in w.iter().enumerate().filter(|(_, s)| s.has(tag::MADD_HARFI)) {
        out.push(Site::new(if is(s, 'ع') { Key::MaddLazimLin } else { Key::MaddLazimHarfi }, j));
    }
    out.extend((1..n).filter(|&j| w[j + 1].shadda && w[j].madd && lin_letter(w, j)).map(|j| Site::new(Key::MaddLazimLin, j)));
    let from = out.len();
    let bare = |x: &Seg| x.hamzah.is_none() && (x.shadda || sakin(x));
    for j in 0..n {
        let x = &w[j + 1];
        if x.hamzah.is_none()
            && (x.shadda || x.has(tag::NAQL_VOWEL) || sakin(x))
            && !w[j].has(tag::SHORT)
            && !x.has(tag::MERGED)
            && madd_letter(w, j)
        {
            out.push(Site::new(Key::MaddLazim, j));
        }
    }
    // the madd letter made of the second of two like hamzahs across words, before a sākin: ishbāʿ (wafi 93); not where the
    // sākin took a vowel, a naql's or the kasrah of two sākins (wafi 93-94)
    for j in 0..n {
        let site = Site::new(Key::MaddLazim, j);
        if w[j].has(tag::IBDAL_KAL) && bare(&w[j + 1]) && !w[j + 1].has(tag::NAQL_VOWEL) && !out[from..].contains(&site) {
            out.push(site);
        }
    }
    // across words: a madd letter ending the word before a doubled first letter (al-Bazzī's tāʾāt; wafi 79), not where the
    // letter itself merged into it
    if let (Some(j), Some(x)) = (last_sounding(w), ctx.nxt())
        && !ctx.stop()
        && x.shadda
        && !x.wasl
        && x.rasm != w[j].rasm
        && madd_letter(w, j)
    {
        out.push(Site::new(Key::MaddLazim, j));
    }
    out
}

/// A madd letter after a hamzah kept or changed (wafi 75-76), one site a word: the alif's, else the wāw's or the yāʾ's.
///
/// The alif: a hamzah on an alif, on a wāw, on the line or on a kashida followed by the alif of a madd (أٓ, ءَا, ـَٔا, a dagger
/// alif not before a hamzah: سَوۡءَٰت; or one on a yāʾ: رَأَىٰ 53:18); the eased second of two hamzahs drawn after the alif
/// (ءَاٰ۬مَنتُم); a listed one. After the hamzah's rules, the madd after a hamzah that was moved away: the alif a naql left with
/// the madd glyph, or the small alif after the seat it left; and after the second of two hamzahs across words made a wāw or
/// a yāʾ (يَالِهَةٗ). Not an alif made of a hamzah: that alif is the hamzah itself. Not after a hamzah kept after a sākin ṣaḥīḥ
/// in its word (wafi 76: القرآن, الظمآن, qaṣr for all, so no choice).
fn find_badal(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let j = (0..w.len()).find(|&j| alif_badal(ctx, w, j)).or_else(|| waw_ya_badal(ctx, w));
    j.map(|j| Site::new(Key::Badal, j)).into_iter().collect()
}

fn alif_badal(ctx: &Ctx, w: &[Seg], j: usize) -> bool {
    let s = &w[j];
    if s.has(tag::BADAL_LISTED | tag::NAQL_MADD) || eased_before_alif(w, j) {
        return true;
    }
    if s.small == Some(Small::Alif) && j > 0 && w[j - 1].has(tag::SEAT) && w[j - 1].vowel.is_none() {
        return true;
    }
    let on = s.hamzah.is_some() && (s.rasm.is_none() || among(s, "او"));
    if !(on || s.has(tag::SECOND_CHANGED)) || (s.hamzah.is_some() && after_sahih(w, j)) {
        return false;
    }
    if s.madd {
        return true;
    }
    let k = alif_at(w, j);
    let Some(a) = w.get(k) else { return false };
    s.vowel == Some(Vowel::A)
        && s.tanwin.is_none()
        && (is(a, 'ا')
            || (a.small == Some(Small::Alif) && !a.tatweel && !w.get(k + 1).is_some_and(|x| x.hamzah.is_some())))
        && !a.has(tag::FROM_HAMZAH)
        && madd_letter(w, k)
        && !before_sakin(w, k)
        && !munfasil_end(ctx, w, k)
}

/// A wāw of madd after a hamzah with a ḍammah, a yāʾ of madd after one with a kasrah (wafi 75-76: أوتوا, يؤوسا, رءوف,
/// متكئون, متكئين, لإيلاف): the hamzah kept, eased or made a letter (the site is the hamzah's segment), or moved away by a
/// naql (the site is the madd letter's: قَدُ اوتِيتَ, ٱلُاولَىٰ, لِلِيمَٰنِ). As the alif's: not before a sākin, nor ending its word
/// before a hamzah, nor a letter made of a hamzah, nor after a hamzah kept after a sākin ṣaḥīḥ (مَذۡءُومٗا, مَسۡـُٔولٗا). Not a
/// letter a rule wrote that is not the word's (the ṣilah); the yāʾ zāʾidah of دُعَآءِۦ 14:40 is one, for whoever reads it
/// (budur 174). The madd letter after hamzat al-waṣl at a start is no site: read joined it is the hamzah itself.
fn waw_ya_badal(ctx: &Ctx, w: &[Seg]) -> Option<usize> {
    (1..w.len()).find_map(|k| {
        let s = &w[k];
        let want = match (s.small, s.rasm) {
            (Some(Small::Waw), _) | (None, Some('و')) => Vowel::U,
            (Some(Small::Ya | Small::HighYa), _) | (None, Some('ي' | 'ى')) => Vowel::I,
            _ => return None,
        };
        if s.silent.is_some() || s.wasl || s.has(tag::SILAH | tag::FROM_HAMZAH) {
            return None;
        }
        // (a small letter over a kept seat: the seat is the letter before)
        let over = |x: &Seg| matches!(x.small, Some(Small::HighWaw | Small::HighYa)) && x.attached();
        let h = w[..k].iter().rposition(|x| x.silent.is_none() && !over(x))?;
        let p = &w[h];
        let (vowel, site) = if p.has(tag::SEAT) {
            // (the article's naql leaves the vowel on the lām before the seat; across words it is on the seat)
            (p.vowel.or_else(|| w[..h].last()?.vowel), k)
        } else if p.hamzah.is_some() || p.has(tag::SECOND_CHANGED) {
            if p.hamzah.is_some() && after_sahih(w, h) {
                return None;
            }
            (p.vowel, h)
        } else {
            return None;
        };
        let marked = s.vowel.is_some() || s.shadda || s.sukun || s.hamzah.is_some();
        (vowel == Some(want) && p.tanwin.is_none() && !marked && !before_sakin(w, k) && !munfasil_end(ctx, w, k)).then_some(site)
    })
}

/// Where the alif after the hamzah at j is looked for: the next letter, or the small alif on it where that is a bare ى
/// (رَأَىٰ 53:11, 53:18, ٱلسُّوٓأَىٰ 30:10: wafi 75).
fn alif_at(w: &[Seg], j: usize) -> usize {
    let on_ya = j + 2 < w.len()
        && is(&w[j + 1], 'ى')
        && w[j + 1].vowel.is_none()
        && w[j + 2].attached()
        && w[j + 2].small == Some(Small::Alif);
    if on_ya { j + 2 } else { j + 1 }
}

/// The second of two hamzahs in a word eased and drawn as a mark after the alif of the madd that follows it (ءَاٰ۬مَنتُم,
/// ءَاٰ۬لِهَتُنَا; wafi 76 names both), or, in a farsh text (43:58:2), on the alif as its seat with the small alif after it. Not
/// before a sākin or a doubled letter (the lāzim's).
fn eased_before_alif(w: &[Seg], j: usize) -> bool {
    let s = &w[j];
    if s.hamzah.is_none() || !s.tashil {
        return false;
    }
    let on_seat = j >= 1 && s.rasm == Some('ا') && s.vowel.is_none() && w[j - 1].hamzah.is_some();
    if on_seat && w.get(j + 1).is_some_and(|a| a.attached() && a.small == Some(Small::Alif)) {
        return !before_sakin(w, j + 1);
    }
    s.small == Some(Small::Alif)
        && j >= 2
        && is(&w[j - 1], 'ا')
        && w[j - 1].vowel.is_none()
        && w[j - 1].hamzah.is_none()
        && w[j - 2].hamzah.is_some()
        && !before_sakin(w, j)
}

/// The hamzah at h follows a sākin ṣaḥīḥ joined to it in its word (wafi 76): not a madd or līn letter, not the article's
/// lām (for this rule the sākin of another word, as in wafi 76's من آمن).
fn after_sahih(w: &[Seg], h: usize) -> bool {
    let Some(b) = w[..h].iter().rposition(|s| s.silent.is_none()) else { return false };
    let s = &w[b];
    let letter = s.rasm.is_some_and(|c| !"اويى".contains(c))
        && s.vowel.is_none()
        && !s.shadda
        && s.small.is_none()
        && s.hamzah.is_none()
        && !s.wasl
        && s.tanwin.is_none();
    letter && !(is(s, 'ل') && b > 0 && (w[b - 1].wasl || is(&w[b - 1], 'ل')))
}

/// The madd letter ends its word before a hamzah, read joined (رَءَآ أَيۡدِيَهُمۡ): the munfaṣil's, not a badal.
fn munfasil_end(ctx: &Ctx, w: &[Seg], j: usize) -> bool {
    !ctx.stop() && last_sounding(w) == Some(j) && ctx.nxt().is_some_and(|n| n.hamzah.is_some())
}

/// The madd letter is before a sākin or a doubled letter (ءَآمِّينَ): the lāzim's, not a badal.
fn before_sakin(w: &[Seg], j: usize) -> bool {
    w.get(j + 1).is_some_and(|n| n.hamzah.is_none() && (n.shadda || sakin(n)))
}

/// A length the muṣḥaf does not draw, but for one shape: the alif a naql left with the madd glyph of أٓ (two alifs written
/// as one), whose glyph goes with qaṣr.
fn act_badal(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    if !matches!(v, Val::Qasr | Val::Tawassut | Val::Tul) {
        return None;
    }
    let s = &mut ctx.word_mut()[site.seg];
    if v == Val::Qasr && s.has(tag::NAQL_MADD) && s.madd {
        s.madd = false;
        return Some(vec![(ctx.i, site.seg)]);
    }
    Some(vec![])
}
