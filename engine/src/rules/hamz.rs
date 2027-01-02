//! The hamzah: inside a word (stratum `B`: ibdāl of a sākin hamzah, two hamzahs in a word, the article's naql, the single
//! hamzah's changes, the sakt of the opening letters) and across two (`B2`: naql into the word before, two hamzahs of two
//! words), which reads each word's own hamzah as `B` left it. Both run before the madd, which reads what the hamzah became.
//!
//! Where a later rule depends on a choice made here, it reads a tag this stratum leaves on the letter:
//!
//! - `SEAT`: the alif a naql left of a hamzah's seat (ٱلَارۡضِ), not a madd letter.
//! - `EASED_MADD`: the hamzah of أٓ eased at a stop: the alif after it is still read (`ends.rs`).
//! - `NAQL_MADD`: the alif a naql left of أٓ, its madd glyph gone with the hamzah: the badal rule reads it as the madd.
//! - `FROM_HAMZAH`: a letter made of a hamzah: the badal rule does not read it as the madd after a hamzah.
//! - `SECOND_CHANGED`: the second of two hamzahs across words made a wāw or yāʾ: the badal rule reads the madd after it.
//! - `IDKHAL`: the alif put between two hamzahs, not a muttaṣil.
//! - `SHORT`: the article's alif after the istifhām read with qaṣr, no lāzim.
//! - `NAQL_VOWEL`: a sākin that took a hamzah's vowel by naql: still a sākin for the madd lāzim before it (ءَآلَٰنَ).
//! - `NAQL_AFTER`: the alif left opening a word whose first hamzah a naql moved into the word before: a madd letter, its
//!   vowel the one now ending that word.
//! - `BEFORE_ISQAT`: the madd letter left before the first of two like hamzahs across words, dropped: its length has a
//!   second way beside the munfaṣil's (wafi 92, 94-95).
//! - `IBDAL_KAL`: the madd letter the second of two like hamzahs across words was made (wafi 93): before a sākin the
//!   lāzim's ishbāʿ, before a letter moved by a vowel none.
//!
//! The sakt of the article and of the word's end changes no text: its rules find their sites only.
use super::*;
use crate::sound::{among, is, last_sounding, madd_letter};

pub static RULES: &[Rule] = &[
    Rule { name: "hamzatayn_wasl", stratum: Stratum::B, find: find_hamzatayn_wasl, act: act_hamzatayn_wasl },
    Rule { name: "ibdal_sakin", stratum: Stratum::B, find: find_ibdal_sakin, act: act_ibdal_sakin },
    Rule { name: "sakt_al", stratum: Stratum::B, find: find_sakt_al, act: act_none },
    Rule { name: "sakt_mawsul", stratum: Stratum::B, find: find_sakt_mawsul, act: act_none },
    Rule { name: "naql", stratum: Stratum::B, find: find_naql, act: act_naql },
    Rule { name: "hamzatayn", stratum: Stratum::B, find: find_hamzatayn, act: act_hamzatayn },
    Rule { name: "hamzatayn_listed", stratum: Stratum::B, find: find_hamzatayn_listed, act: act_hamzatayn_listed },
    Rule { name: "fa_damm", stratum: Stratum::B, find: find_fa_damm, act: act_fa_damm },
    Rule { name: "hamz_mufrad_listed", stratum: Stratum::B, find: find_hamz_mufrad_listed, act: act_hamz_mufrad_listed },
    Rule { name: "hadhf_damm", stratum: Stratum::B, find: find_hadhf_damm, act: act_hadhf_damm },
    Rule { name: "naql_listed", stratum: Stratum::B, find: find_naql_listed, act: act_naql_listed },
    Rule { name: "sakt_huruf", stratum: Stratum::B, find: find_sakt_huruf, act: act_sakt_huruf },
    Rule { name: "sakt_mafsul", stratum: Stratum::B2, find: find_sakt_mafsul, act: act_none },
    Rule { name: "naql_word", stratum: Stratum::B2, find: find_naql_word, act: act_naql_word },
    Rule { name: "hamzatayn_kal", stratum: Stratum::B2, find: find_hamzatayn_kal, act: act_hamzatayn_kal },
];

// --- the letters ------------------------------------------------------------------------------------------------------

/// The hamzah is read as it is.
fn kept(v: Val) -> bool {
    matches!(v, Val::Tahqiq | Val::None)
}

/// The letter of a vowel: a hamzah's seat, and the madd letter after it.
fn seat_of(v: Vowel) -> char {
    match v {
        Vowel::A => 'ا',
        Vowel::U => 'و',
        Vowel::I => 'ي',
    }
}

/// Where the head goes of a hamzah with that vowel.
fn place(v: Option<Vowel>) -> Option<Hamzah> {
    Some(if v == Some(Vowel::I) { Hamzah::Below } else { Hamzah::Above })
}

/// A hamzah on an alif (أ إ), not eased.
fn alif_hamzah(s: &Seg) -> bool {
    is(s, 'ا') && matches!(s.hamzah, Some(Hamzah::Above | Hamzah::Below)) && !s.tatweel && !s.tashil && s.small.is_none()
}

fn line(s: &Seg) -> bool {
    s.hamzah == Some(Hamzah::Line) && !s.tashil
}

fn kashida(s: &Seg) -> bool {
    s.tatweel && s.hamzah.is_some() && s.small.is_none()
}

/// A hamzah on the line, on a kashida, or above its seat; not eased.
fn whole_hamzah(s: &Seg) -> bool {
    s.small.is_none() && !s.tashil && (line(s) || kashida(s) || (s.hamzah == Some(Hamzah::Above) && among(s, "اوي")))
}

/// The segment that heads the written cluster of segment j.
fn head(w: &[Seg], mut j: usize) -> usize {
    while j > 0 && w[j].attached() {
        j -= 1;
    }
    j
}

fn cluster_has_small_alif(w: &[Seg], h: usize) -> bool {
    w[h + 1..].iter().take_while(|s| s.attached()).any(|s| s.small == Some(Small::Alif))
}

/// A new segment for the letter `s` was, with its tags.
fn made_of(s: &Seg) -> Seg {
    Seg { tags: s.tags, id: s.id, ..Seg::default() }
}

/// The alif put between two hamzahs.
fn idkhal() -> Seg {
    Seg { tags: tag::IDKHAL, ..Seg::small(Small::Alif) }
}

/// The hamzah `s` read as `letter` (ا و ي) in waṣl, written on the rasm as the stop forms write it: on its seat, the seat
/// kept (a yāʾ without its dots) with the small letter over it, the vowel on the seat; with no seat, a small letter in its
/// place, on a kashida where the hamzah stood on one, else a small wāw or yāʾ of its own or a free small alif. `tags` go on
/// the first segment beside the hamzah's own.
fn as_letter(s: &Seg, letter: char, vowel: Option<Vowel>, tags: Tags) -> (Seg, Option<Seg>) {
    let made = Seg { vowel, tags: s.tags | tags, id: s.id, ..Seg::default() };
    match s.rasm {
        Some(seat @ ('ا' | 'و' | 'ي')) if !s.tatweel => {
            if seat == letter {
                return (Seg { rasm: Some(letter), ..made }, None);
            }
            let over = match letter {
                'ا' => Small::Alif,
                'و' => Small::HighWaw,
                _ => Small::HighYa,
            };
            // (the small letter writes the seat's reading, its vowel on the seat: no madd letter)
            let over = Seg { tags: tag::FROM_HAMZAH, ..Seg::small(over) };
            (Seg { rasm: Some(if seat == 'ي' { 'ى' } else { seat }), ..made }, Some(over))
        }
        _ => {
            let small = match (letter, s.tatweel) {
                ('ا', _) => Small::Alif,
                ('و', true) => Small::HighWaw,
                ('و', false) => Small::Waw,
                (_, true) => Small::HighYa,
                (_, false) => Small::Ya,
            };
            (Seg { small: Some(small), tatweel: s.tatweel, ..made }, None)
        }
    }
}

/// The hamzah eased: a maftūḥah on an alif; a maksūrah or maḍmūmah on the yāʾ or wāw the rasm gives it (أَئِنَّكُمۡ,
/// أَؤُنَبِّئُكُم), or, where the rasm has none (أَءِذَا, أَءُنزِلَ), a standing dot and no letter, as the prints write it
/// (p249, p453; Abū Jaʿfar's 36:19 on the alif: his p441). The writer draws the dot only, no vowel.
fn eased(s: &Seg) -> Seg {
    let seat = seat_of(s.vowel.unwrap_or(Vowel::A));
    let dot = Seg { hamzah: place(s.vowel), tashil: true, ..made_of(s) };
    if seat == 'ا' || (is(s, seat) && !s.tatweel) {
        Seg { rasm: Some(seat), vowel: s.vowel, ..dot }
    } else {
        Seg { tatweel: true, ..dot }
    }
}

/// The site on the word's first letter, where that letter carries the tag.
fn on_first(ctx: &Ctx, key: Key, t: Tags) -> Vec<Site> {
    if ctx.word().first().is_some_and(|s| s.has(t)) { vec![Site::new(key, 0)] } else { vec![] }
}

// --- inside the word --------------------------------------------------------------------------------------------------

/// The article's alif after the istifhām (ءَآلذَّكَرَيۡنِ).
fn find_hamzatayn_wasl(ctx: &Ctx) -> Vec<Site> {
    let j = ctx.word().iter().position(|s| s.has(tag::WASL_ISTIFHAM));
    j.map(|j| Site::new(Key::HamzataynWasl, j)).into_iter().collect()
}

fn act_hamzatayn_wasl(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    let s = &mut ctx.word_mut()[site.seg];
    match v {
        Val::WaslIbdalAlif => return Some(vec![]), // the alif of madd: the lāzim rule draws it
        Val::WaslIbdalQasr => s.tags |= tag::SHORT,
        Val::WaslTashil => (s.hamzah, s.tashil) = (Some(Hamzah::Above), true),
        _ => return None,
    }
    Some(vec![(ctx.i, site.seg)])
}

/// The word's first sākin hamzah, not its first letter; its case (fāʾ, ʿayn, lām) from its tag. The same keys at a stop: a
/// hamzah sākin in waṣl is read at a stop as in waṣl, its listed exceptions with it (Warsh's ibdāl, the īwāʾ words excepted,
/// wafi 99; al-Sūsī's excepted kinds, wafi 100-101; Abū Jaʿfar's, idah 103; budur 17). The stop of Ḥamzah and Hishām on it
/// is their stop forms'. A hamzah vowelled in waṣl is sākin only at the stop: no site here (Abū Jaʿfar keeps it, idah 103).
fn find_ibdal_sakin(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let Some(j) = (1..w.len()).find(|j| w[*j].sukun && w[*j].hamzah.is_some()) else { return vec![] };
    let key = if w[j].has(tag::HAMZ_AYN) {
        Key::IbdalSakinAyn
    } else if w[j].has(tag::HAMZ_LAM) {
        Key::IbdalSakinLam
    } else {
        Key::IbdalSakin
    };
    vec![Site::new(key, j)]
}

/// `ibdal`: the hamzah becomes its seat letter; with no seat, the madd letter of the vowel before it, written small in the
/// hamzah's place, or nothing after an alif (the two alifs meet). `ibdal_idgham` (Abū Jaʿfar's رؤيا, idah 104, budur 160,
/// 187): the hamzah made a wāw, the wāw a yāʾ, merged into the yāʾ after it: the hamzah has no seat, so only that yāʾ is
/// written, doubled (his print p236, 240, 247, 288, 450, 514).
fn act_ibdal_sakin(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    if kept(v) {
        return Some(vec![]);
    }
    let j = site.seg;
    let w = ctx.word_mut();
    let s = w[j];
    match v {
        Val::IbdalIdgham => {
            let y = w.get_mut(j + 1).filter(|y| s.hamzah == Some(Hamzah::Line) && is(y, 'ي') && y.vowel.is_some())?;
            y.shadda = true;
            w.remove(j);
        }
        Val::Ibdal if s.hamzah == Some(Hamzah::Above) && among(&s, "اوي") && !s.tatweel => {
            w[j] = Seg { hamzah: None, sukun: false, tags: s.tags | tag::FROM_HAMZAH, ..s };
        }
        Val::Ibdal if s.hamzah == Some(Hamzah::Line) || s.tatweel => {
            let h = head(w, j - 1);
            if is(&w[h], 'ا') || cluster_has_small_alif(w, h) {
                w.remove(j);
            } else {
                w[j] = as_letter(&s, w[h].vowel.map_or('ي', seat_of), None, tag::FROM_HAMZAH).0;
            }
        }
        Val::Ibdal => return Some(vec![]),
        _ => return None,
    }
    Some(vec![(ctx.i, j)])
}

/// Two hamzahs opening the word, the first maftūḥah (ءَأَنذَرۡتَهُمۡ, أَئِنَّكُمۡ, أَؤُنَبِّئُكُم); the key by the
/// second's vowel, at a stop the stop's own.
fn find_hamzatayn(ctx: &Ctx) -> Vec<Site> {
    let [a, b, ..] = &ctx.word()[..] else { return vec![] };
    let first = (line(a) || (is(a, 'ا') && a.hamzah == Some(Hamzah::Above) && !a.tashil))
        && !a.tatweel
        && a.vowel == Some(Vowel::A)
        && a.tanwin.is_none();
    if !first || b.hamzah.is_none() || b.tatweel || b.small.is_some() || b.tashil || b.vowel.is_none() {
        return vec![];
    }
    let above = b.hamzah == Some(Hamzah::Above);
    if !(b.hamzah == Some(Hamzah::Line) || is(b, 'ا') || (among(b, "وي") && above)) {
        return vec![];
    }
    // a stop reads the two as they are read joined (wafi 84-85; budur 133), but at the two words where it bars a way of
    // his (wafi 85)
    let key = if ctx.stop() && ctx.listed(tag::HAMZATAYN_STOP) {
        Key::HamzataynWaqf
    } else if is(b, 'ي') || b.hamzah == Some(Hamzah::Below) || b.vowel == Some(Vowel::I) {
        Key::HamzataynMaksurah
    } else if is(b, 'و') || b.vowel == Some(Vowel::U) {
        Key::HamzataynMadmumah
    } else {
        Key::Hamzatayn
    };
    vec![Site::new(key, 1)]
}

/// The second eased on its own seat or as a standing dot, or a long alif; an alif between the two (idkhāl); or the first a
/// wāw.
fn act_hamzatayn(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    if kept(v) {
        return Some(vec![]);
    }
    let i = ctx.i;
    let w = ctx.word_mut();
    match v {
        Val::Tashil | Val::TashilIdkhal => w[1] = eased(&w[1]),
        Val::IbdalUlaWaw => {
            w[0] = Seg { small: Some(Small::Waw), vowel: Some(Vowel::A), ..made_of(&w[0]) };
            w[1] = eased(&w[1]);
        }
        Val::Ibdal => {
            // (its madd sign is the lāzim rule's, before a sākin)
            let s = made_of(&w[1]);
            w[1] = Seg { rasm: Some('ا'), tags: s.tags | tag::FROM_HAMZAH, ..s };
        }
        Val::TahqiqIdkhal => {}
        _ => return None,
    }
    let mut touched = vec![(i, 0), (i, 1)];
    if matches!(v, Val::TashilIdkhal | Val::TahqiqIdkhal) {
        w.insert(1, idkhal());
        touched.push((i, 2));
    }
    Some(touched)
}

fn find_hamzatayn_listed(ctx: &Ctx) -> Vec<Site> {
    on_first(ctx, Key::HamzataynListed, tag::HAMZATAYN_LISTED)
}

/// A listed word where Ḥafṣ reads one hamzah (ءَامَنتُم, أَن) read with two: the istifhām's first (a wāw: `ibdal_ula_waw`),
/// then the word's own with taḥqīq or eased on its alif; or, where Ḥafṣ eases the second (ءَا۬عۡجَمِيّٞ), the first dropped
/// (`isqat_ula`) or the second a long alif (`ibdal`).
fn act_hamzatayn_listed(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    use Val::*;
    match v {
        SingleHamza => return Some(vec![]),
        IsqatUla | Tahqiq | Tashil | IbdalUlaWaw | Ibdal | TashilIdkhal | TahqiqIdkhal => {}
        _ => return Option::None,
    }
    let i = ctx.i;
    let w = ctx.word_mut();
    let own = made_of(&w[0]);
    let on_line = line(&w[0]);
    let eased_second = on_line && w.get(1).is_some_and(|s| s.tashil);
    let alif = Seg { hamzah: Some(Hamzah::Above), vowel: Some(Vowel::A), ..Seg::letter('ا') };
    if v == IsqatUla {
        if !eased_second {
            return Some(vec![]);
        }
        w[1] = Seg { tags: own.tags, id: own.id, ..alif };
        w.remove(0);
        return Some(vec![(i, 0)]);
    }
    let between = matches!(v, TashilIdkhal | TahqiqIdkhal);
    let first = if v == IbdalUlaWaw {
        Seg { small: Some(Small::Waw), vowel: Some(Vowel::A), ..own }
    } else {
        Seg { hamzah: Some(Hamzah::Line), vowel: Some(Vowel::A), ..own }
    };
    let mut new = Vec::with_capacity(3);
    new.push(first);
    let was = if eased_second {
        if v == TahqiqIdkhal {
            return Option::None; // (stated for no word that Ḥafṣ eases)
        }
        if between {
            new.push(idkhal());
        }
        new.push(match v {
            Tahqiq => alif,
            Ibdal => Seg { tags: tag::FROM_HAMZAH, ..Seg::letter('ا') }, // its madd sign is the lāzim rule's
            _ => Seg { vowel: Option::None, tashil: true, ..alif },
        });
        2
    } else if on_line {
        // ءَا…: the word's alif is its hamzah's seat
        if between {
            return Option::None; // (ءَامَنتُم, ءَأَٰلِهَتُنَا: no reader puts an alif between the two, idah 89)
        }
        if v == Tahqiq {
            new.extend([alif, Seg::small(Small::Alif)]);
        } else {
            // (the dot on its seat, then the small alif, as KFGQPC's texts write it and as 43:58:2 is typed)
            new.extend([Seg { vowel: Option::None, tashil: true, ..alif }, Seg::small(Small::Alif)]);
        }
        2
    } else {
        // أَ…
        if between {
            new.push(idkhal());
        }
        new.push(Seg { tashil: !matches!(v, Tahqiq | TahqiqIdkhal), ..alif });
        1
    };
    let n = new.len();
    let was = was.min(w.len());
    w.splice(..was, new);
    Some((0..n).map(|k| (i, k)).collect())
}

fn find_fa_damm(ctx: &Ctx) -> Vec<Site> {
    let j = ctx.word().iter().position(|s| s.has(tag::FA_DAMM) && s.hamzah.is_some());
    j.map(|j| Site::new(Key::HamzMufradFaDamm, j)).into_iter().collect()
}

fn act_fa_damm(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    if kept(v) {
        return Some(vec![]);
    }
    if v != Val::IbdalWaw {
        return None;
    }
    let s = &mut ctx.word_mut()[site.seg];
    s.hamzah = None;
    s.tags |= tag::FROM_HAMZAH;
    Some(vec![(ctx.i, site.seg)])
}

fn find_hamz_mufrad_listed(ctx: &Ctx) -> Vec<Site> {
    on_first(ctx, Key::HamzMufradListed, tag::HAMZ_MUFRAD_LISTED)
}

/// The letter of a listed word that a value changes: the hamzah, or the wāw that becomes one.
fn listed_letter(w: &[Seg], v: Val) -> Option<usize> {
    match v {
        Val::TashilThaniya => {
            let on_ya = |s: &Seg| is(s, 'ي') && s.hamzah == Some(Hamzah::Above) && !s.tatweel;
            (1..w.len()).rfind(|k| w[*k].small.is_none() && (line(&w[*k]) || kashida(&w[*k]) || on_ya(&w[*k])))
        }
        Val::TashilHadhfYa | Val::TahqiqHadhfYa => w.iter().rposition(|s| s.tatweel || s.hamzah.is_some()),
        Val::HamzSakinaForWaw => {
            let waw = |s: &Seg| is(s, 'و') && s.vowel.is_none() && !s.shadda && s.hamzah.is_none();
            (1..w.len()).find(|k| waw(&w[*k]))
        }
        _ => {
            // (`ibdal_ya_maftuha`: the hamzah maftūḥah after a kasrah, which need not be the word's first: ٱلۡأَنۢبِئَآءَ,
            // idah 115)
            let after_kasr = |k: usize| w[k].vowel == Some(Vowel::A) && w[head(w, k - 1)].vowel == Some(Vowel::I);
            (1..w.len()).find(|k| whole_hamzah(&w[*k]) && (v != Val::IbdalYaMaftuha || after_kasr(*k)))
        }
    }
}

/// A listed word's hamzah: a yāʾ or wāw with its vowel, a yāʾ merged into the yāʾ before it, gone with the zāy doubled, a
/// madd letter, eased or kept (the word's last hamzah) with the yāʾ after it under the round zero, or a sākin hamzah for a
/// wāw.
fn act_hamz_mufrad_listed(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    if kept(v) {
        return Some(vec![]);
    }
    let i = ctx.i;
    let w = ctx.word_mut();
    let Some(k) = listed_letter(w, v) else {
        // (the yāʾ after a hamzah, and the wāw made one, are stated for words that have them)
        return if matches!(v, Val::TashilHadhfYa | Val::TahqiqHadhfYa | Val::HamzSakinaForWaw) { None } else { Some(vec![]) };
    };
    match v {
        Val::TashilThaniya => {
            let s = w[k];
            let dot = Seg { vowel: s.vowel, tashil: true, ..made_of(&s) };
            w[k] = if is(&s, 'ي') {
                Seg { rasm: Some('ي'), hamzah: Some(Hamzah::Above), ..dot }
            } else {
                Seg { tatweel: true, hamzah: place(s.vowel), tanwin: s.tanwin, ..dot }
            };
            return Some(vec![(i, k)]);
        }
        Val::TashilHadhfYa | Val::TahqiqHadhfYa => {
            if v == Val::TashilHadhfYa {
                let (hamzah, vowel) = (Some(Hamzah::Below), Some(Vowel::I));
                w[k] = Seg { tatweel: true, hamzah, vowel, tashil: true, ..made_of(&w[k]) };
            }
            // (written and not read, as Qālūn's and Qunbul's farsh texts write the word)
            w[k + 1..].iter_mut().filter(|s| among(s, "يى")).for_each(|s| s.silent = Some(Silent::Always));
            return Some(vec![(i, k)]);
        }
        Val::HamzSakinaForWaw => {
            w[k] = Seg { rasm: Some('و'), hamzah: Some(Hamzah::Above), sukun: true, ..made_of(&w[k]) };
            return Some(vec![(i, k)]);
        }
        _ => {}
    }
    let s = w[k];
    let made = Seg { tanwin: s.tanwin, tags: s.tags | tag::FROM_HAMZAH, id: s.id, ..Seg::default() };
    match v {
        Val::IbdalYa | Val::IbdalYaMaftuha | Val::IbdalWaw => {
            let c = if v == Val::IbdalWaw { 'و' } else { 'ي' };
            w[k] = Seg { rasm: Some(c), vowel: s.vowel, shadda: s.shadda, ..made };
            Some(vec![(i, k)])
        }
        Val::IbdalYaIdgham | Val::HadhfTashdidZay => {
            let p = w[k - 1];
            if !is(&p, if v == Val::IbdalYaIdgham { 'ي' } else { 'ز' }) {
                return Some(vec![]);
            }
            w[k - 1] = Seg { rasm: p.rasm, shadda: true, vowel: s.vowel, tanwin: s.tanwin, ..made_of(&p) };
            w.remove(k);
            Some(vec![(i, k - 1)])
        }
        Val::Ibdal => {
            // (a tanwīn stays on the letter, with its vowel: مَوۡطِيٗا)
            let c = w[head(w, k - 1)].vowel.map_or('ي', seat_of);
            w[k] = Seg { rasm: Some(c), vowel: s.vowel.filter(|_| s.tanwin.is_some()), ..made };
            Some(vec![(i, k)])
        }
        _ => None,
    }
}

/// A maḍmūmah hamzah on the line or on a kashida after a kasrah, inside the word (not its first or last cluster); and the
/// hamzah of a word tagged `hadhf_listed`.
fn find_hadhf_damm(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let Some(first) = w.first() else { return vec![] };
    if first.has(tag::HADHF_LISTED) {
        return vec![Site::new(Key::HadhfDamm, 0)];
    }
    let k = (1..head(w, w.len() - 1)).find(|&k| {
        let s = &w[k];
        s.vowel == Some(Vowel::U) && s.tanwin.is_none() && (line(s) || kashida(s)) && {
            let p = &w[head(w, k - 1)];
            p.vowel == Some(Vowel::I) && p.tanwin.is_none()
        }
    });
    k.map(|k| Site::new(Key::HadhfDamm, k)).into_iter().collect()
}

/// The hamzah that goes: vowelled, on the line or on a kashida.
fn hadhf_hamzah(w: &[Seg]) -> Option<usize> {
    (1..w.len()).find(|k| w[*k].vowel.is_some() && (line(&w[*k]) || kashida(&w[*k])))
}

/// `hadhf`: the hamzah goes; after a fatḥah the letter before keeps it and the wāw after is sākin, else its vowel moves to
/// the letter before.
fn act_hadhf_damm(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    if kept(v) {
        return Some(vec![]);
    }
    if v != Val::Hadhf {
        return None;
    }
    let w = ctx.word_mut();
    let Some(k) = hadhf_hamzah(w) else { return Some(vec![]) };
    let h = head(w, k - 1);
    let s = w.remove(k);
    if s.vowel == Some(Vowel::U) && s.tanwin.is_none() && w[h].vowel == Some(Vowel::A) && w[h].tanwin.is_none() {
        if let Some(x) = w.get_mut(k)
            && is(x, 'و')
            && x.vowel.is_none()
            && !x.shadda
        {
            x.sukun = true;
        }
    } else {
        (w[h].vowel, w[h].tanwin) = (s.vowel, s.tanwin);
    }
    Some(vec![(ctx.i, h)])
}

/// The article's sākin lām before a hamzah: after its hamzat al-waṣl, after the preposition's lām (لِلۡ), or after the
/// istifhām's hamzah and the alif (ءَآلۡـَٰٔنَ); or first in the word, its hamzat al-waṣl not written (لۡـَٔيۡكَةِ,
/// 26:176 and 38:13 for those who read the article: wafi 332; budur 232-233).
pub(crate) fn article_lam(w: &[Seg]) -> Option<usize> {
    (0..w.len().saturating_sub(1)).find(|&j| {
        if !is(&w[j], 'ل') || !w[j].sukun {
            return false;
        }
        let n = &w[j + 1];
        let after =
            j == 0 || w[j - 1].wasl || is(&w[j - 1], 'ل') || (j == 2 && w[0].hamzah == Some(Hamzah::Line) && is(&w[1], 'ا'));
        after && (alif_hamzah(n) || line(n) || (n.tatweel && n.hamzah == Some(Hamzah::Above) && !n.tashil))
    })
}

fn find_naql(ctx: &Ctx) -> Vec<Site> {
    article_lam(ctx.word()).map(|j| Site::new(Key::Naql, j)).into_iter().collect()
}

/// The word before ends in a tanwīn (on its last letter, or before a final alif or ى).
fn tanwin_before(ctx: &Ctx) -> bool {
    match ctx.prv().map(|p| &p[..]) {
        Some([.., s]) if s.tanwin.is_some() => true,
        Some([.., t, s]) => among(s, "اى") && s.vowel.is_none() && !s.madd && t.tanwin.is_some(),
        _ => false,
    }
}

/// `naql`: the lām takes the hamzah's vowel and the hamzah goes; its alif seat stays (`SEAT`), or the alif of أٓ
/// without its madd glyph (`NAQL_MADD`), which wrote two alifs as one and no length; after a tanwīn the lām, moving now, takes the tanwīn's nūn (a shaddah).
fn act_naql(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    if kept(v) {
        return Some(vec![]);
    }
    if v != Val::Naql {
        return None;
    }
    let (i, j) = (ctx.i, site.seg);
    let after_tanwin = j == 1 && ctx.word()[0].wasl && tanwin_before(ctx);
    let w = ctx.word_mut();
    let h = w[j + 1];
    let lam = &mut w[j];
    lam.sukun = false;
    lam.vowel = h.vowel.or(Some(Vowel::A));
    lam.tags |= tag::NAQL_VOWEL;
    if h.tatweel {
        // ٱلۡـَٰٔنَ: the small alif after the hamzah stays, with the hamzah's tags: the madd after it, the listed badal's
        w.remove(j + 1);
        if let Some(a) = w.get_mut(j + 1).filter(|a| a.attached()) {
            a.tags |= h.tags;
        }
        return Some(vec![(i, j)]);
    }
    lam.shadda = after_tanwin;
    let t = if h.madd { tag::NAQL_MADD } else { tag::SEAT };
    w[j + 1] = Seg { rasm: Some('ا'), tags: h.tags | t, id: h.id, ..Seg::default() };
    Some(vec![(i, j), (i, j + 1)])
}

/// The article's lām before a hamzah, and the sākin yāʾ of شَيۡء before its hamzah, also after a one-letter prefix with its
/// vowel (بِشَيۡءٍ، لَشَيۡءٌ، وَشَيۡءٍ: the word شيء in any case, wafi 105-106; budur 38).
fn find_sakt_al(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    if article_lam(w).is_some() {
        return vec![Site::new(Key::SaktAl, 0)];
    }
    shay(w).map(|j| Site::new(Key::SaktAl, j)).into_iter().collect()
}

/// The yāʾ of شَيۡء.
fn shay(w: &[Seg]) -> Option<usize> {
    let p = (w.len() >= 4 && is(&w[1], 'ش') && among(&w[0], "بلوفك") && w[0].vowel.is_some()) as usize;
    match &w[p.min(w.len())..] {
        [sh, y, h, ..] if is(sh, 'ش') && is(y, 'ي') && y.sukun && h.hamzah.is_some() => Some(p + 1),
        _ => None,
    }
}

/// Every other sākin before a hamzah in its own word, no madd letter (rawd 205: the sakt of the general way takes in the sākin of
/// one word as it does that of two). At a stop not one before the last letter: with sukūn two sākins would meet, and the sakt is
/// read there with rawm alone (rawd 206).
fn find_sakt_mawsul(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let other = article_lam(w).or_else(|| shay(w));
    let last = last_sounding(w).filter(|_| ctx.stop());
    let here = |j: &usize| {
        w[*j].sukun && w[*j].hamzah.is_none() && !w[*j].madd && w[j + 1].hamzah.is_some() && Some(*j) != other && Some(j + 1) != last
    };
    (0..w.len().saturating_sub(1)).filter(here).map(|j| Site::new(Key::SaktMawsul, j)).collect()
}

fn find_naql_listed(ctx: &Ctx) -> Vec<Site> {
    on_first(ctx, Key::NaqlListed, tag::NAQL_LISTED)
}

/// The hamzah of a word listed for the naql: on the line, after a sākin.
fn naql_listed_hamzah(w: &[Seg]) -> Option<usize> {
    (1..w.len()).find(|k| line(&w[*k]) && w[*k - 1].sukun)
}

/// The hamzahs a question asked at its word's first letter is about, further in. `ways`: of the listed single hamzah, what
/// any rāwī reads there, each of which is of a hamzah of its own.
pub(crate) fn about(w: &[Seg], site: Site, ways: &[Val]) -> Vec<usize> {
    let mut out: Vec<usize> = match site.key {
        Key::SaktAl => article_lam(w).or_else(|| shay(w)).map(|j| j + 1).into_iter().collect(),
        Key::HadhfDamm => hadhf_hamzah(w).into_iter().collect(),
        Key::NaqlListed => naql_listed_hamzah(w).into_iter().collect(),
        Key::HamzMufradListed => ways.iter().filter(|v| !kept(**v)).filter_map(|v| listed_letter(w, *v)).collect(),
        _ => vec![],
    };
    out.retain(|j| w[*j].hamzah.is_some());
    out.sort_unstable();
    out.dedup();
    out
}

/// Whether a value says of its letter what an earlier rule or the word's farsh has already made otherwise, and leaves it so:
/// taḥqīq of a listed hamzah (`about`; none: any of the word) that is eased, another letter or gone; the kasrah of a hāʾ that
/// has the ḍammah it takes before a sākin.
pub(crate) fn void(w: &[Seg], site: Site, v: Val, about: &[usize]) -> bool {
    let full = |s: &Seg| s.hamzah.is_some() && !s.tashil;
    match site.key {
        Key::HamzMufradListed if kept(v) && about.is_empty() => !w.iter().any(full),
        Key::HamzMufradListed if kept(v) => !about.iter().all(|j| full(&w[*j])),
        Key::HaJamDropped => v == Val::KasrHa && w[site.seg].vowel == Some(Vowel::U),
        _ => false,
    }
}

/// The hamzah on the line inside the word goes and its vowel (or tanwīn) moves to the sākin before it; `naql_alif`: a tanwīn
/// of fatḥ becomes the fatḥah, the alif after it read in both states.
fn act_naql_listed(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    if kept(v) {
        return Some(vec![]);
    }
    if !matches!(v, Val::Naql | Val::NaqlAlif) {
        return None;
    }
    let w = ctx.word_mut();
    let Some(k) = naql_listed_hamzah(w) else { return Some(vec![]) };
    let s = w.remove(k);
    let p = &mut w[k - 1];
    p.sukun = false;
    p.vowel = s.vowel;
    p.tanwin = s.tanwin.filter(|_| !(v == Val::NaqlAlif && s.vowel == Some(Vowel::A)));
    Some(vec![(ctx.i, k - 1)])
}

fn find_sakt_huruf(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let opening = !w.is_empty() && w.iter().all(|s| s.has(tag::FAWATIH));
    if opening { vec![Site::new(Key::SaktHuruf, 0)] } else { vec![] }
}

/// `sakt`: a sakt after every letter of the opening; before a hamzat al-waṣl the next word's hamzah is pronounced (a hamzah
/// with fatḥah).
fn act_sakt_huruf(ctx: &mut Ctx, _: Site, v: Val) -> Option<Touched> {
    match v {
        Val::None => return Some(vec![]),
        Val::Sakt => {}
        _ => return None,
    }
    let i = ctx.i;
    let mut touched = vec![];
    for (j, s) in ctx.word_mut().iter_mut().enumerate().filter(|(_, s)| !s.attached()) {
        s.sakt = true;
        touched.push((i, j));
    }
    if let Some(n) = ctx.nxt().copied()
        && n.wasl
        && !ctx.stop()
    {
        ctx.set_next(Seg { rasm: Some('ا'), hamzah: Some(Hamzah::Above), vowel: Some(Vowel::A), ..made_of(&n) });
        touched.push((i + 1, 0));
    }
    Some(touched)
}

// --- across the word boundary -----------------------------------------------------------------------------------------

/// The word opens with a vowelled hamzah on an alif, or on the line before an alif or a second hamzah (ءَامَنَ, ءَأَنتُمۡ):
/// the hamzah a naql moves.
fn opens_with_hamzah(n: &[Seg]) -> bool {
    let Some(a) = n.first() else { return false };
    if a.hamzah.is_none() || a.vowel.is_none() || a.tanwin.is_some() {
        return false;
    }
    if alif_hamzah(a) {
        return true;
    }
    if !line(a) || n.len() < 2 {
        return false;
    }
    // (past the alif an idkhāl put after it: the second's)
    let b = if n[1].has(tag::IDKHAL) && n.len() > 2 { &n[2] } else { &n[1] };
    (is(b, 'ا') && !b.wasl && b.small.is_none()) || b.hamzah.is_some() || b.has(tag::FROM_HAMZAH)
}

/// The word's last sākin consonant or tanwīn, which a naql gives the next word's vowel (a silent alif after it passed over;
/// ى after a tanwīn too), or the last letter of an opening letter's name (sākin by its name).
pub(crate) fn sakin_end(w: &[Seg]) -> Option<usize> {
    let mut j = w.len().checked_sub(1)?;
    let s = &w[j];
    if j > 0
        && s.vowel.is_none()
        && ((is(s, 'ا') && s.tanwin.is_none() && !s.madd && s.hamzah.is_none()) || (is(s, 'ى') && w[j - 1].tanwin.is_some()))
    {
        j -= 1;
    }
    let s = &w[j];
    let sakin = (s.sukun || s.tanwin.is_some()) && !s.madd;
    (!s.attached() && (sakin || s.has(tag::MADD_HARFI))).then_some(j)
}

/// The hamzah opening the next word into this word's last sākin or tanwīn (the value is the next word's); and inside one
/// written word, the wāw of أو joined to the word after it (أَوۡأَمِنَ).
fn find_naql_word(ctx: &Ctx) -> Vec<Site> {
    let w = ctx.word();
    let mut out = vec![];
    if w.len() > 3 && is(&w[0], 'ا') && is(&w[1], 'و') && w[1].sukun && alif_hamzah(&w[2]) {
        out.push(Site::new(Key::NaqlWord, 1));
    }
    if ctx.joined()
        && ctx.next_word().is_some_and(|n| opens_with_hamzah(n))
        && let Some(j) = sakin_end(w)
    {
        out.push(Site { ask: 1, ..Site::new(Key::NaqlWord, j) });
    }
    out
}

/// A naql writes the hamzah's vowel on the sākin; a tanwīn keeps its nūn and is written as it was, and so is the mīm of a letter's
/// name. Whether it wrote.
pub(crate) fn take_vowel(s: &mut Seg, vowel: Option<Vowel>) -> bool {
    if s.sukun {
        (s.sukun, s.vowel) = (false, vowel);
        s.tags |= tag::NAQL_VOWEL;
        return true;
    }
    false
}

/// `naql`: the sākin takes the hamzah's vowel (a tanwīn keeps its nūn) and the hamzah goes: its alif seat stays (`SEAT`);
/// ءَا becomes the seat and the alif after it (اٰ); the first of two hamzahs goes and the second stays as the word's own
/// rule left it.
fn act_naql_word(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    if kept(v) {
        return Some(vec![]);
    }
    if v != Val::Naql {
        return None;
    }
    let (i, j) = (ctx.i, site.seg);
    let seat = |h: &Seg| Seg { rasm: Some('ا'), tags: h.tags | tag::SEAT, id: h.id, ..Seg::default() };
    if site.ask == 0 {
        let w = ctx.word_mut();
        let h = w[j + 1];
        (w[j].sukun, w[j].vowel) = (false, h.vowel);
        w[j + 1] = Seg { madd: h.madd, ..seat(&h) };
        return Some(vec![(i, j), (i, j + 1)]);
    }
    let a = *ctx.nxt()?;
    let mut touched = vec![];
    if take_vowel(&mut ctx.word_mut()[j], a.vowel) {
        touched.push((i, j));
    }
    touched.push((i + 1, 0));
    let Some(n) = ctx.next_mut() else { return Some(touched) };
    let second = tag::FROM_HAMZAH | tag::WASL_ISTIFHAM | tag::IDKHAL;
    if !line(&a) {
        n[0] = Seg { vowel: a.vowel, madd: a.madd, ..seat(&a) };
    } else if n.len() > 1 && (n[1].hamzah.is_some() || n[1].has(second)) {
        // the first of two hamzahs, and the alif an idkhāl put after it
        let gone = 1 + n[1].has(tag::IDKHAL) as usize;
        n.drain(..gone);
        if let Some(b) = n.first_mut().filter(|b| is(b, 'ا') && b.hamzah.is_none()) {
            b.tags |= tag::NAQL_AFTER;
        }
    } else if n.len() > 1 {
        // ءَا: the seat and the alif after the hamzah
        n[0] = seat(&a);
        n[1] = Seg { small: Some(Small::Alif), ..made_of(&n[1]) };
    }
    Some(touched)
}

/// A sākin or tanwīn ending the word before a hamzah opening the next: where the naql has its place (`sakin_end`), so also before
/// a letter written and not read (خَلَوۡاْ إِلَىٰ budur 19 and 22, مَرِيضًا أَوۡ budur 45) and on the mīm of الٓمٓ أَحَسِبَ (budur 244).
/// Not over a sūrah's end that the reader did not join: the sakt is of waṣl (wafi 46 gives Khalaf's on 93:11:4 as his waṣl
/// of the two sūrahs).
fn find_sakt_mafsul(ctx: &Ctx) -> Vec<Site> {
    if !ctx.joined() || !ctx.next_word().is_some_and(|n| opens_with_hamzah(n)) {
        return vec![];
    }
    sakin_end(ctx.word()).map(|j| Site::new(Key::SaktMafsul, j)).into_iter().collect()
}

/// The word's last segment if it is a vowelled hamzah (a silent alif after it passed over: نَشَٰٓؤُاْ).
fn last_hamzah(w: &[Seg]) -> Option<usize> {
    let mut j = w.len().checked_sub(1)?;
    if j > 0 && is(&w[j], 'ا') && w[j].silent.is_some() && w[j - 1].hamzah.is_some() {
        j -= 1;
    }
    let s = &w[j];
    let whole = !s.tatweel && s.small.is_none() && !s.tashil && (s.hamzah == Some(Hamzah::Line) || among(s, "اوي"));
    (s.hamzah.is_some() && whole && s.vowel.is_some() && s.tanwin.is_none()).then_some(j)
}

/// Two hamzahs at the meeting of two words, read joined: the key by the two vowels (the same: fatḥ or kasr; else the five
/// kinds).
fn find_hamzatayn_kal(ctx: &Ctx) -> Vec<Site> {
    use Vowel::{A, I, U};
    let Some(j) = last_hamzah(ctx.word()) else { return vec![] };
    if !ctx.joined() {
        return vec![];
    }
    let Some(n) = ctx.nxt().filter(|n| (alif_hamzah(n) || line(n)) && n.tanwin.is_none()) else { return vec![] };
    let (Some(first), Some(second)) = (ctx.word()[j].vowel, n.vowel) else { return vec![] };
    let key = match (first, second) {
        (A, A) => Key::HamzataynKalFath,
        (I, I) | (U, U) => Key::HamzataynKalKasr,
        (A, I) => Key::HamzataynKalD1,
        (A, U) => Key::HamzataynKalD2,
        (U, A) => Key::HamzataynKalD3,
        (I, A) => Key::HamzataynKalD4,
        (U, I) => Key::HamzataynKalD5,
        (I, U) => return vec![],
    };
    vec![Site::new(key, j)]
}

/// The first dropped (the madd before it is then a munfaṣil's, which the madd stratum finds), eased (the standalone dot), or
/// made a wāw merged into the wāw before it; the second eased, made a madd letter (an alif with the alif after it dropped),
/// an alif with ishbāʿ, or a wāw or yāʾ with its vowel.
fn act_hamzatayn_kal(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    if kept(v) {
        return Some(vec![]);
    }
    let (i, j) = (ctx.i, site.seg);
    let s = ctx.word()[j];
    match v {
        Val::IsqatUla => {
            let p = j.checked_sub(1)?;
            let w = ctx.word_mut();
            w.remove(j);
            if madd_letter(w, p) {
                w[p].tags |= tag::BEFORE_ISQAT;
            }
            return Some(vec![(i, p)]);
        }
        Val::TashilUla => {
            let dot = Seg { tatweel: true, hamzah: place(s.vowel), vowel: s.vowel, tashil: true, ..made_of(&s) };
            ctx.word_mut()[j] = dot;
            return Some(vec![(i, j)]);
        }
        Val::IbdalUlaWawIdgham => {
            let p = j.checked_sub(1)?;
            let w = ctx.word_mut();
            w[p] = Seg { rasm: w[p].rasm, shadda: true, vowel: s.vowel, ..made_of(&w[p]) };
            w.remove(j);
            return Some(vec![(i, p)]);
        }
        _ => {}
    }
    let a = *ctx.nxt()?;
    let ishba = v == Val::IbdalThaniyaIshba;
    let length = if ishba { Tags::NONE } else { tag::IBDAL_KAL };
    // the letter the second becomes, and a small letter over its seat
    let (first, over) = match v {
        Val::TashilThaniya | Val::TashilYa | Val::TashilWaw => {
            (Seg { rasm: Some('ا'), hamzah: place(a.vowel), vowel: a.vowel, tashil: true, ..made_of(&a) }, None)
        }
        Val::IbdalThaniya | Val::IbdalThaniyaIshba if s.vowel != Some(Vowel::A) => {
            // (wafi 93: the madd letter of the first hamzah's vowel, a yāʾ after a kasrah, a wāw after a ḍammah; its length
            // before a sākin is the lāzim's, by `IBDAL_KAL`)
            let long = |x: Seg| Seg { madd: ishba, tags: x.tags | length, ..x };
            match as_letter(&a, s.vowel.map_or('و', seat_of), None, tag::FROM_HAMZAH) {
                (x, None) => (long(x), None),
                (x, Some(over)) => (x, Some(long(over))),
            }
        }
        Val::IbdalThaniya | Val::IbdalThaniyaIshba => {
            let alif = |b: &Seg| {
                is(b, 'ا')
                    && b.vowel.is_none()
                    && !b.madd
                    && b.hamzah.is_none()
                    && !b.wasl
                    && b.small.is_none()
                    && !b.has(tag::WASL_ISTIFHAM)
            };
            if let Some(n) = ctx.next_mut()
                && n.get(1).is_some_and(alif)
            {
                n.remove(1); // the two alifs meet
            }
            let tags = a.tags | tag::FROM_HAMZAH | length;
            (Seg { rasm: Some('ا'), madd: ishba, tags, id: a.id, ..Seg::default() }, None)
        }
        Val::IbdalWaw | Val::IbdalYa | Val::IbdalThaniyaYa => {
            let c = if v == Val::IbdalWaw { 'و' } else { 'ي' };
            as_letter(&a, c, a.vowel, tag::FROM_HAMZAH | tag::SECOND_CHANGED)
        }
        _ => return None,
    };
    if let Some(n) = ctx.next_mut() {
        n[0] = first;
        if let Some(x) = over {
            n.insert(1, x);
        }
    }
    Some(vec![(i + 1, 0)])
}
