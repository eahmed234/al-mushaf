//! Imālah and taqlīl of an alif (stratum `D`): the imālah sign in the place of the fatḥah of the letter before it, or on
//! the letter of a name in the openings. Taqlīl and imālah are one sign in the text.
//!
//! A word's class is a tag of its base word, on the letter that takes the sign, and stays there through the hamzah's rules
//! and the idghām: an eased or moved hamzah does not change it, nor does al-Sūsī's merge of a rāʾ with kasrah, which is
//! ʿāriḍ, so that its kasrah counts as present (wafi 65). What the rule decides is the case, from what is around the word:
//!
//! - At a stop the verb رءا has the case it has before a moving letter, also where waṣl joins it to a sākin (budur 107); a
//!   ى after a tanwīn has one at a stop only (`IS_*`), as has the hamzah of تراءا, with a key of its own beside its rāʾ's
//!   (26:61, budur 232). A listed word keeps its value: the stop's sukūn takes away no imālah read in waṣl (wafi 155), and
//!   each reader stops on his own aṣl (wafi 155-157). The letter before a final hāʾ al-taʾnīth is a site of its own, where
//!   the reading tilts it: the letters both madhhabs tilt, or those of the madhhab of every letter but the alif (wafi
//!   157-160, budur 25-26).
//! - Joined to a hamzat waṣl, a word ending in its alif has the case of the dropped alif, apart after a rāʾ (wafi 155-156).
//! - The ruʾūs al-āy of the eleven sūrahs go by the verse count the reading follows (wafi 146, 148-149).
//! - Dhawāt al-yāʾ after a rāʾ, and on the fuʿlā list, have their own keys; أدرى has its own over both dhawāt al-yāʾ and
//!   the listed entry (wafi 285).
use super::*;

pub static RULES: &[Rule] = &[Rule { name: "imala", stratum: Stratum::D, find: find_imala, act: act_imala }];

/// The classes, in the order a letter's are read. `at`: the sign is on a letter inside the word, not before its last alif.
/// The verb رءا's are given the key of the plain case.
const CLASSES: [(Tags, Key, bool); 25] = [
    (tag::IM_ADRA, Key::ImalaAdra, false),
    (tag::IM_DURI_KISAI, Key::ImalaDuriKisai, false),
    (tag::IM_FAWATIH_HA_MARYAM, Key::ImalaFawatihHaMaryam, true),
    (tag::IM_FAWATIH_HA_MIM, Key::ImalaFawatihHaMim, true),
    (tag::IM_FAWATIH_HA_TAHA, Key::ImalaFawatihHaTaha, true),
    (tag::IM_FAWATIH_RA, Key::ImalaFawatihRa, false),
    (tag::IM_FAWATIH_TA, Key::ImalaFawatihTa, true),
    (tag::IM_FAWATIH_YA_MARYAM, Key::ImalaFawatihYaMaryam, true),
    (tag::IM_FAWATIH_YA_YASIN, Key::ImalaFawatihYaYasin, true),
    (tag::IM_FIIL, Key::ImalaFiil, false),
    (tag::IM_JAA_SHAA, Key::ImalaJaaShaa, false),
    (tag::IM_KAFIRIN, Key::ImalaKafirin, false),
    (tag::IM_LISTED, Key::ImalaListed, false),
    (tag::IM_LISTED_VOID, Key::ImalaListed, false),
    (tag::IM_NAS, Key::ImalaNas, false),
    (tag::IM_RA, Key::ImalaRa, false),
    (tag::IM_TAWRAH, Key::ImalaTawrah, false),
    (tag::IM_YA, Key::ImalaYa, false),
    (tag::IM_YA_AT, Key::ImalaYa, true),
    (tag::IM_YA_RA, Key::ImalaYaRa, false),
    (tag::IM_YA_RA_AT, Key::ImalaYaRa, true),
    (tag::IM_ZAD, Key::ImalaZad, false),
    (tag::IM_RAA_VERB, Key::ImalaRaa, false),
    (tag::IM_RAA_VERB_PRONOUN, Key::ImalaRaaPronoun, false),
    (tag::IM_RAA_YA, Key::ImalaRaa, false),
];
/// The classes of a stop alone.
const STOPPED: [(Tags, Key); 2] = [(tag::IS_YA, Key::ImalaYa), (tag::IS_YA_RA, Key::ImalaYaRa)];
/// The letters at a stop that are a site beside the word's other classes.
const OWN: [(Tags, Key); 3] = [
    (tag::HA_TANITH, Key::ImalaHaTanith),
    (tag::HA_TANITH_ALL, Key::ImalaHaTanithAll),
    (tag::IS_LISTED, Key::ImalaListedStop),
];

const LISTED: Tags = Tags(tag::IM_LISTED.0 | tag::IM_LISTED_VOID.0);
const HA_TANITH: Tags = Tags(tag::HA_TANITH.0 | tag::HA_TANITH_ALL.0);
const AT_STOP: Tags = Tags(tag::IS_YA.0 | tag::IS_YA_RA.0 | tag::IS_LISTED.0);
/// Every class but those of a stop alone.
pub const CLASS: Tags = {
    let (mut t, mut i) = (0, 0);
    while i < CLASSES.len() {
        t |= CLASSES[i].0.0;
        i += 1;
    }
    Tags(t)
};

/// The key of a class here. `wasl`: the word is joined to a hamzat waṣl; not over a sūrah's end, where the alif is read as
/// ended on (wafi 155: it drops in waṣl alone).
fn case(ctx: &Ctx, tags: Tags, (class, key, at): (Tags, Key, bool), wasl: bool) -> Key {
    match class {
        tag::IM_RAA_VERB if wasl => return Key::ImalaRaaSakin,
        tag::IM_RAA_VERB | tag::IM_RAA_YA | tag::IM_RAA_VERB_PRONOUN => return key,
        _ => {}
    }
    let ya = key == Key::ImalaYa;
    let dropped = wasl && tags.has(tag::ALIF_END);
    if ya && tags.has(ctx.p.ras_ay) && (at || !dropped) {
        return if at && tags.has(tag::HA_END) { Key::ImalaRasAyHa } else { Key::ImalaRasAy };
    }
    if ya && tags.has(tag::VERB_YAHYA) {
        return key;
    }
    // an alif inside the word is not before the next word's sākin: the word-list verbs' is one, whatever pronoun's alif
    // ends the word (جَآءَهَا 36:13; wafi 150-151)
    let inside = at || matches!(key, Key::ImalaJaaShaa | Key::ImalaZad | Key::ImalaFiil);
    if dropped && !inside {
        return before_sakin(tags);
    }
    match key {
        Key::ImalaYa if tags.has(tag::STEM_RA) => Key::ImalaYaRa,
        Key::ImalaYa if tags.has(tag::FAALA) => Key::ImalaAlifTanith,
        _ => key,
    }
}

/// The alif dropped before a hamzat waṣl; after a rāʾ it is al-Sūsī's khulf (wafi 155-156).
fn before_sakin(tags: Tags) -> Key {
    if tags.has(tag::STEM_RA) { Key::ImalaWaslSakinRa } else { Key::ImalaWaslSakin }
}

/// The five words never tilted (`never_mumal`, wafi 142-143) have no site but a listed one, and a listed word none where a
/// detected class already marks it.
fn find_imala(ctx: &Ctx) -> Vec<Site> {
    let (w, stop) = (ctx.word(), ctx.stop());
    let mut read = CLASS;
    if stop {
        read |= AT_STOP;
        if ctx.p.ha_tanith {
            read |= HA_TANITH;
        }
    }
    if !listed(w, read) {
        return vec![];
    }
    let wasl = ctx.joined() && ctx.nxt().is_some_and(|n| n.wasl);
    let (mut out, mut own) = (vec![], vec![]);
    for (j, s) in w.iter().enumerate() {
        let tags = Tags(s.tags.0 & read.0);
        if tags.is_empty() {
            continue;
        }
        own.extend(OWN.iter().filter(|(t, _)| tags.has(*t)).map(|(_, k)| Site::new(*k, j)));
        if s.has(tag::NEVER_MUMAL) {
            continue;
        }
        for c in CLASSES.iter().filter(|c| tags.has(c.0) && !LISTED.has(c.0)) {
            out.push(Site::new(case(ctx, s.tags, *c, wasl), j));
        }
        for (_, k) in STOPPED.iter().filter(|(t, _)| tags.has(*t)) {
            // (a verse end of the eleven sūrahs is still one: wafi 148-149, budur 203, 206, 209, 333)
            let verse_end = *k == Key::ImalaYa && s.has(ctx.p.ras_ay);
            out.push(Site::new(if verse_end { Key::ImalaRasAy } else { *k }, j));
        }
    }
    if out.is_empty() {
        for (j, s) in w.iter().enumerate().filter(|(_, s)| s.has(LISTED)) {
            let dropped = wasl && s.has(tag::ALIF_END) && !s.has(tag::TARAA);
            let site = Site::new(if dropped { before_sakin(s.tags) } else { Key::ImalaListed }, j);
            out.extend([tag::IM_LISTED, tag::IM_LISTED_VOID].iter().filter(|t| s.has(**t)).map(|_| site));
        }
    }
    if out.iter().any(|x| x.key == Key::ImalaAdra) {
        out.retain(|x| !matches!(x.key, Key::ImalaYa | Key::ImalaYaRa | Key::ImalaListed));
    }
    out.append(&mut own);
    out
}

/// The letter carries only a class that marks no letter (the tag is on the word's first).
fn void(s: &Seg) -> bool {
    s.has(tag::IM_LISTED_VOID) && !s.tags.without(tag::IM_LISTED_VOID).has(CLASS | AT_STOP)
}

/// The verb رءا tilts its rāʾ, its hamzah or both. A listed word's `imala_both` marks its letter and the one with a fatḥah
/// before it: the nūn of ونأى with its hamzah (wafi 147; budur 189, 286).
fn act_imala(ctx: &mut Ctx, site: Site, v: Val) -> Option<Touched> {
    use Val::*;
    if !matches!(v, Fath | Taqlil | Imala | ImalaBoth | ImalaHamza | ImalaRah | TaqlilBoth) {
        return Option::None;
    }
    let (i, j, w) = (ctx.i, site.seg, ctx.word_mut());
    if void(&w[j]) {
        return Some(vec![]);
    }
    let raa = matches!(site.key, Key::ImalaRaa | Key::ImalaRaaSakin | Key::ImalaRaaPronoun);
    let hamzah = || (j + 1..w.len()).find(|k| w[*k].has(tag::IMALA_HAMZA));
    let marks = match v {
        Fath => return Some(vec![]),
        ImalaRah if raa => [Some(j), Option::None],
        ImalaHamza if raa => [hamzah(), Option::None],
        ImalaBoth | TaqlilBoth if raa => [Some(j), hamzah()],
        ImalaBoth if site.key == Key::ImalaListed => {
            let k = j.checked_sub(1).filter(|k| w[*k].rasm.is_some() && w[*k].vowel == Some(Vowel::A))?;
            [Some(k), Some(j)]
        }
        Taqlil | Imala if !raa => [Some(j), Option::None],
        _ => return Option::None,
    };
    Some(marks.into_iter().flatten().map(|k| mark(&mut w[k], (i, k))).collect())
}

/// The sign in the fatḥah's place. A letter whose text already writes it (Ḥafṣ's lozenge, مَجۡر۪ىٰهَا) stays as written; any
/// other gets the dot.
fn mark(s: &mut Seg, at: (usize, usize)) -> (usize, usize) {
    if !s.imala {
        s.imala = true;
        s.alt &= !alt::IMALA_LOZENGE;
    }
    at
}
