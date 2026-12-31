//! The word patterns the base words' tags are read with, over the word's written clusters (`text::letters`). The word
//! lists they read are data: `data/statements/lexicon.yaml`, as a [`Lexicon`].
use crate::data::{Res, yaml};
use crate::seg::{Tags, tag};
use crate::slot::Slot;
use crate::text::*;
use foldhash::{HashMap, HashSet};
use regex::Regex;
use serde::Deserialize;
use std::path::Path;
use std::sync::LazyLock;

macro_rules! rx {
    ($name:ident, $re:expr) => {
        static $name: LazyLock<Regex> = LazyLock::new(|| Regex::new($re).unwrap());
    };
}

/// Why a letter may be tilted: the class of its word, as found in the word's own letters.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Imala {
    Ya,
    YaRa,
    Ra,
    Nas,
    Kafirin,
    Adra,
    JaaShaa,
    Zad,
    Fiil,
    DuriKisai,
    Tawrah,
    Listed,
    /// رأى written with a yāʾ.
    RaaYa,
    /// The verb رءا, without a pronoun and with one.
    RaaVerb,
    RaaVerbPronoun,
    /// The openings: the letter whose name's alif is tilted.
    FawatihRa,
    FawatihTa,
    FawatihHaMaryam,
    FawatihYaMaryam,
    FawatihHaTaha,
    FawatihYaYasin,
    FawatihHaMim,
}

impl Imala {
    fn named(s: &str) -> Option<Imala> {
        Some(match s {
            "imala_jaa_shaa" => Imala::JaaShaa,
            "imala_zad" => Imala::Zad,
            "imala_fiil" => Imala::Fiil,
            "imala_duri_kisai" => Imala::DuriKisai,
            "imala_tawrah" => Imala::Tawrah,
            "imala_fawatih_ta" => Imala::FawatihTa,
            "imala_fawatih_ha_maryam" => Imala::FawatihHaMaryam,
            "imala_fawatih_ya_maryam" => Imala::FawatihYaMaryam,
            "imala_fawatih_ha_taha" => Imala::FawatihHaTaha,
            "imala_fawatih_ya_yasin" => Imala::FawatihYaYasin,
            "imala_fawatih_ha_mim" => Imala::FawatihHaMim,
            _ => return None,
        })
    }
    /// The tag of the class; `at`: the alif is inside the word (before a pronoun).
    pub fn tag(self, at: bool) -> Tags {
        match (self, at) {
            (Imala::Ya, false) => tag::IM_YA,
            (Imala::Ya, true) => tag::IM_YA_AT,
            (Imala::YaRa, false) => tag::IM_YA_RA,
            (Imala::YaRa, true) => tag::IM_YA_RA_AT,
            (Imala::Ra, false) => tag::IM_RA,
            (Imala::Nas, false) => tag::IM_NAS,
            (Imala::Kafirin, false) => tag::IM_KAFIRIN,
            (Imala::Adra, false) => tag::IM_ADRA,
            (Imala::JaaShaa, false) => tag::IM_JAA_SHAA,
            (Imala::Zad, false) => tag::IM_ZAD,
            (Imala::Fiil, false) => tag::IM_FIIL,
            (Imala::DuriKisai, false) => tag::IM_DURI_KISAI,
            (Imala::Tawrah, false) => tag::IM_TAWRAH,
            (Imala::Listed, false) => tag::IM_LISTED,
            (Imala::RaaYa, false) => tag::IM_RAA_YA,
            (Imala::RaaVerb, false) => tag::IM_RAA_VERB,
            (Imala::RaaVerbPronoun, false) => tag::IM_RAA_VERB_PRONOUN,
            (Imala::FawatihRa, false) => tag::IM_FAWATIH_RA,
            (Imala::FawatihTa, true) => tag::IM_FAWATIH_TA,
            (Imala::FawatihHaMaryam, true) => tag::IM_FAWATIH_HA_MARYAM,
            (Imala::FawatihYaMaryam, true) => tag::IM_FAWATIH_YA_MARYAM,
            (Imala::FawatihHaTaha, true) => tag::IM_FAWATIH_HA_TAHA,
            (Imala::FawatihYaYasin, true) => tag::IM_FAWATIH_YA_YASIN,
            (Imala::FawatihHaMim, true) => tag::IM_FAWATIH_HA_MIM,
            x => panic!("no tag for the imālah {x:?}"),
        }
    }
}

/// The word lists of `data/statements/lexicon.yaml`.
pub struct Lexicon {
    root_ha: Regex,
    ha_yaa: Regex,
    /// (skeleton, ends in an alif).
    faala: HashSet<(String, bool)>,
    never_mumal: HashSet<String>,
    never_mumal_at: HashMap<String, Vec<String>>,
    openings: HashMap<String, Vec<(Imala, usize)>>,
    word_imala: Vec<(Imala, Regex)>,
    iltiqa_arid: HashSet<String>,
    iltiqa_arid_kasr: HashSet<String>,
    ha_tanith: HaTanithLetters,
}

#[derive(Deserialize)]
struct HaTanithLetters {
    alif: String,
    ten: String,
    akhar: String,
    fifteen: String,
}

impl Lexicon {
    pub fn load(path: &Path) -> Res<Lexicon> {
        #[derive(Deserialize)]
        struct Pat {
            pattern: String,
        }
        #[derive(Deserialize)]
        struct Words {
            words: HashSet<String>,
        }
        #[derive(Deserialize)]
        struct Never {
            words: HashSet<String>,
            only_at: HashMap<String, Vec<String>>,
        }
        #[derive(Deserialize)]
        struct Openings {
            openings: HashMap<String, Vec<(String, usize)>>,
        }
        #[derive(Deserialize)]
        struct Entry {
            category: String,
            pattern: String,
        }
        #[derive(Deserialize)]
        struct Entries {
            entries: Vec<Entry>,
        }
        #[derive(Deserialize)]
        struct Letters {
            letters: HaTanithLetters,
        }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct File {
            root_ha: Pat,
            ha_yaa: Pat,
            faala: Words,
            never_mumal: Never,
            fawatih_letters: Openings,
            word_imala: Entries,
            iltiqa_arid: Words,
            iltiqa_arid_kasr: Words,
            ha_tanith: Letters,
        }
        let f: File = yaml(path)?;
        let re = |p: &str| Regex::new(p).map_err(|e| format!("{}: {e}", path.display()));
        let class = |s: &str| Imala::named(s).ok_or_else(|| format!("{}: {s} is no class of imālah", path.display()));
        let mut faala: HashSet<(String, bool)> = f
            .faala
            .words
            .iter()
            .map(|w| (hamzah_skeleton(w.strip_prefix("ال").unwrap_or(w)), ends_alif(w)))
            .collect();
        faala.insert((hamzah_skeleton("سيمى"), false)); // the muṣḥaf's سيمى (7:46, 7:48) for the list's سيما
        Ok(Lexicon {
            root_ha: re(&f.root_ha.pattern)?,
            ha_yaa: re(&f.ha_yaa.pattern)?,
            faala,
            never_mumal: f.never_mumal.words,
            never_mumal_at: f.never_mumal.only_at,
            openings: f
                .fawatih_letters
                .openings
                .into_iter()
                .map(|(w, l)| Ok((w, l.into_iter().map(|(c, k)| Ok((class(&c)?, k))).collect::<Res<_>>()?)))
                .collect::<Res<_>>()?,
            word_imala: f.word_imala.entries.iter().map(|e| Ok((class(&e.category)?, re(&e.pattern)?))).collect::<Res<_>>()?,
            iltiqa_arid: f.iltiqa_arid.words,
            iltiqa_arid_kasr: f.iltiqa_arid_kasr.words,
            ha_tanith: f.ha_tanith.letters,
        })
    }

    /// A hāʾ of the root, not the pronoun (wafi 68).
    pub fn root_ha(&self, w: &str) -> bool {
        self.root_ha.is_match(&plain(w))
    }

    /// عليهم، إليهم، لديهم with a wāw or fāʾ before (wafi 51). Not a word with a dagger alif, which `plain` drops:
    /// عَٰلِيَهُمۡ 76:21 is another word (wafi 376: Ḥamzah's kasr of its hāʾ).
    pub fn ha_yaa(&self, w: &str) -> bool {
        !w.contains(DAGGER) && self.ha_yaa.is_match(&plain(w))
    }

    /// The word opens with a hamzat waṣl that takes ḍamm at the start, its third letter with a lāzim ḍamm (wafi 214), or
    /// with an ʿāriḍ kasr over one: not the article, not a noun's case vowel or a hamzah's (only a pronoun or a hamzah
    /// after the third letter), not the table's ʿāriḍ words. The next-word half of the iltiqāʾ al-sākinayn.
    pub fn wasl_damm(&self, w: &str) -> bool {
        if !w.starts_with(WASL) {
            return false;
        }
        let c = letters(w);
        if c.len() < 4
            || c[1].vowel()
            || c[1].any(&[SHADDA])
            || c[1].b() == 'ل'
            || !(c[2].has(DAMMA) || (c[2].has(KASRA) && self.iltiqa_arid_kasr.contains(&plain(w))))
        {
            return false;
        }
        let rest = &c[3..];
        !((rest[0].b() == 'ه' && rest.len() <= 2) || rest[0].is("ءأؤئإ")) && !self.iltiqa_arid.contains(&plain(w))
    }

    /// Each imālah pattern that finds the word: its class, and where the alif is inside the word the letter before it. The
    /// openings' letters and رأى are `base`'s.
    pub fn imala(&self, w: &str, cls: &[Cl]) -> Vec<(Imala, Option<usize>)> {
        let mut out = vec![];
        let p = plain(w);
        // أدرى wherever and however it comes (wafi 285)
        if ADRA.is_match(&p) && cls.iter().any(|c| c.b() == 'ر') {
            out.push((Imala::Adra, None));
        }
        // the openings الر / المر (wafi 284)
        if p == "الر" || p == "المر" {
            out.push((Imala::FawatihRa, None));
        }
        if alif_before_ra(&p, cls) {
            out.push((Imala::Ra, None));
        }
        // the word الناس itself in the genitive (wafi 154)
        if NAS.is_match(&p) && cls.last().is_some_and(|c| c.has(KASRA)) {
            out.push((Imala::Nas, None));
        }
        // كافرين with its kāf's dagger alif
        let bases: String = cls.iter().map(|c| c.b()).collect();
        if bases.contains("كفرين") && cls.iter().any(|c| c.b() == 'ك' && c.has(DAGGER)) {
            out.push((Imala::Kafirin, None));
        }
        out.extend(self.imala_ya(w, cls));
        // the word lists (wafi 150-151, 153-154, 230): the pronoun's ṣilah letter is no letter of the word
        let word = bases_from(cls, 0);
        out.extend(self.word_imala.iter().filter(|(_, rx)| rx.is_match(&word)).map(|(c, _)| (*c, None)));
        out
    }

    /// The alif of dhawāt al-yāʾ: a final alif maqṣūrah, before a pronoun too, the fiʿlā with a dagger, الحوايا, the faʿlā
    /// words written with an alif after the yāʾ.
    fn imala_ya(&self, w: &str, cls: &[Cl]) -> Option<(Imala, Option<usize>)> {
        let class = |c: &Cl| if c.b() == 'ر' { Imala::YaRa } else { Imala::Ya }; // after rāʾ: its own rule (wafi 147-148)
        if raa_ya(w) {
            return None;
        }
        let last = cls.last()?;
        let prev = cls.len().checked_sub(2).map(|k| &cls[k]);
        if let Some(p) = prev
            && last.b() == 'ى'
            && !last.vowel()
            && (last.has(DAGGER) || p.has(FATHA) || p.has(DAGGER))
            && !p.tanwin()
        {
            return Some((class(p), None));
        }
        // the letter before a dagger alif and a pronoun, in a word of the fuʿlā list (2:273; wafi 141)
        let dagger = (1..cls.len().saturating_sub(1))
            .find(|k| cls[*k].has(DAGGER) && !cls[*k].is("ىا") && PRONOUN.is_match(&bases_from(cls, k + 1)));
        if let Some(k) = dagger
            && self.faala(w)
        {
            return Some((Imala::Ya, Some(k)));
        }
        if let Some(k) = ya_before_pronoun(cls) {
            return Some((class(&cls[k - 1]), Some(k - 1))); // (wafi 140)
        }
        if HAWAYA.is_match(&plain(w)) {
            return Some((Imala::Ya, Some(cls.len() - 2))); // (wafi 141: among the faʿālā words, dhawāt al-yāʾ)
        }
        let p = prev?;
        let alif = matches!(last.b(), 'ا' | 'آ') && last.marks().iter().all(|m| *m == MADDAH);
        // (the faʿlā words written with an alif after the yāʾ: wafi 150)
        (alif && p.b() == 'ي' && p.has(FATHA) && self.faala(w)).then_some((Imala::Ya, None))
    }

    /// The letters of an opening whose name's alif is tilted (wafi 284-285; idah 141, 144).
    pub fn fawatih(&self, w: &str) -> &[(Imala, usize)] {
        self.openings.get(&plain(w)).map_or(&[], |v| v)
    }

    /// A word on fuʿlā / faʿlā / fiʿlā of wafi 150's list: its skeleton ends in one of the list's after prefixes only, and
    /// it ends as that word does; not أَوۡلَىٰ (afʿal).
    pub fn faala(&self, w: &str) -> bool {
        if AWLA.is_match(w) {
            return false;
        }
        let st = hamzah_skeleton(w);
        let st = without_pronoun(&st);
        let bare = dagger_as_alif(w);
        let alif = ends_alif(without_pronoun(&bare));
        // the skeleton with up to three prefix letters off
        let mut rest = st;
        for n in 0..=3 {
            if self.faala.contains(&(rest.to_owned(), alif)) {
                return true;
            }
            match rest.chars().next() {
                Some(c) if n < 3 && "وفبلكي".contains(c) => rest = &rest[c.len_utf8()..],
                _ => return false,
            }
        }
        false
    }

    /// One of the five words whose alif is never tilted (wafi 142-143), by its letters with a wāw or fāʾ, then a lām, before
    /// (the particles behind the lām of emphasis: 22:67, 34:24, 68:4 and 3:158, 37:68; found against the print); a word of
    /// `only_at` (by skeleton) only in those āyāt.
    pub fn never_mumal(&self, hafs: &str, slot: Slot) -> bool {
        if let Some(at) = self.never_mumal_at.get(&skel(hafs)) {
            return at.contains(&format!("{}:{}", slot.surah(), slot.ayah()));
        }
        let p = plain(hafs);
        if self.never_mumal.contains(&p) {
            return true;
        }
        let r = p.strip_prefix(['و', 'ف']).unwrap_or(&p);
        let lam = only_letters(hafs).ends_with('ى'); // (not لَعَلِّيٓ, ending in a yāʾ)
        self.never_mumal.contains(if lam { r.strip_prefix('ل').unwrap_or(r) } else { r })
    }

    /// The letter before a word's final hāʾ al-taʾnīth and its class at a stop (al-Kisāʾī's imālah of it: wafi 157-160,
    /// budur 25-26): a final ة, or a final ت with a vowel where the word is one he stops on with hāʾ (`open_ta`; wafi 158,
    /// 180). A hāʾ of the root, of sakt or of a pronoun, and هذه, are written ه and are none of these (wafi 158). None
    /// after an alif (neither madhhab tilts it, wafi 160; budur 26). The fifteen are tilted; ء ك ه ر after a kasrah or a
    /// sākin yāʾ, else only by the second madhhab; the ten (but the alif) only by the second (wafi 158-160).
    pub fn ha_tanith(&self, cls: &[Cl], open_ta: bool) -> Option<(Tags, usize)> {
        let k = cls.len().checked_sub(2)?;
        let (last, c) = (&cls[k + 1], &cls[k]);
        if !(last.b() == 'ة' || (open_ta && last.b() == 'ت' && last.vowel())) {
            return None;
        }
        let lx = &self.ha_tanith;
        if lx.alif.contains(c.b()) || c.has(DAGGER) || c.has(ZERO) || !c.has(FATHA) {
            return None;
        }
        let letter = if c.is("ءأإؤئ") || c.has(HAMZA_ABOVE) { 'ء' } else { c.b() };
        let both = if lx.ten.contains(letter) {
            false
        } else if lx.akhar.contains(letter) {
            after_kasr(cls, k)
        } else if lx.fifteen.contains(letter) {
            true
        } else {
            return None;
        };
        Some((if both { tag::HA_TANITH } else { tag::HA_TANITH_ALL }, k))
    }
}

// an attached pronoun (أَرَىٰكَهُمۡ: two; هَدَىٰنِ: the yāʾ dropped)
rx!(PRONOUN, "^(?:ك|كم)?(?:ه|هما|هم|ها|هن|ك|كما|كم|كن|نا|ني|ن)$");
rx!(ADRA, "^[وف]?ل?(?:ا|أ)دري(?:كم|ك|كما)$");
rx!(NAS, "^[وفب]?(?:ال|لل)ناس$");
rx!(HAWAYA, "^[وف]?الحوايا$");
rx!(JAWAR, "^(?:[وفل]?الجوار|[وف]?تمار)$");
rx!(AWLA, "^(?:[وف]\u{64e})?أ\u{64e}و\u{6e1}ل\u{64e}ى");
rx!(TARAA, "^[وف]?ترا?ءا$");
rx!(RAA_VERB, "^[وف]?رءا(?:[كه]|ها|هم)?$");
rx!(FA_PREFIX, "^[وف]?(?:ل|\u{671}ل|ب)?$");
// what may follow a hamzah that is the word's lām: a verb's ending, then pronouns
rx!(LAM_TAIL, "^(?:تموا|تمو|تما|تم|تن|ت|نا|وا|و)?(?:هما|هم|هن|ها|ه|كما|كم|كن|ك|نا|ني|ون|ين)*ا?$");
rx!(HUKM, "(?:^|[وفل])[يتنا]?حكم$");

/// The verb حكم, whose mīm is no pronoun's.
pub fn hukm(w: &str) -> bool {
    HUKM.is_match(&plain(w))
}

/// The base letters from cluster k on, a pronoun's ṣilah letter left out.
fn bases_from(cls: &[Cl], k: usize) -> String {
    cls[k..].iter().map(|c| c.b()).filter(|c| !matches!(*c, SMALL_WAW | SMALL_YA)).collect()
}

/// The word without a pronoun at its end.
fn without_pronoun(w: &str) -> &str {
    ["هما", "هم", "ها", "هن", "كم", "ه"].iter().find_map(|s| w.strip_suffix(s)).unwrap_or(w)
}

/// The skeleton without a pronoun suffix (prefixes left).
pub fn stem(w: &str) -> String {
    without_pronoun(&skel(w)).to_owned()
}

/// `skel` with every hamzah kept as ء.
fn hamzah_skeleton(w: &str) -> String {
    let end = w.trim_end_matches(|c: char| matches!(c, '\u{64b}'..='\u{65f}' | '\u{6d6}'..='\u{6ed}'));
    let last_alif = end.strip_suffix('آ').map(str::len); // a final آ is a madd alif
    let w: String = w
        .char_indices()
        .map(|(i, c)| match c {
            'آ' if Some(i) == last_alif => 'ا',
            'أ' | 'إ' | 'ؤ' | 'ئ' | 'آ' | HAMZA_ABOVE => 'ء',
            c => c,
        })
        .collect();
    fold(&w).chars().filter(|c| is_letter(*c) && !matches!(*c, 'ا' | TATWEEL)).collect()
}

/// Letters only, a dagger alif as an alif, but not the one on an alif maqṣūrah.
fn dagger_as_alif(w: &str) -> String {
    let w: String = w.chars().filter(|c| !matches!(c, '\u{64b}'..='\u{65f}' | '\u{6d6}'..='\u{6ed}')).collect();
    w.replace("ى\u{670}", "ى").replace(DAGGER, "ا")
}
fn ends_alif(w: &str) -> bool {
    dagger_as_alif(w).ends_with(['ا', 'آ'])
}

/// The word is تراءا (26:61).
pub fn taraa(letters: &str) -> bool {
    TARAA.is_match(letters)
}

/// The past verb رأى written with a yāʾ (53:11, 53:18).
pub fn raa_ya(w: &str) -> bool {
    unmarked(w) == "رأى"
}

/// The past verb رءا, and whether a pronoun is on it.
pub fn raa_verb(w: &str, cls: &[Cl]) -> Option<bool> {
    let p = plain(w);
    (cls[0].is("روف") && RAA_VERB.is_match(&p.replace('ي', "ا")))
        .then(|| p.ends_with(['ك', 'ه']) || p.ends_with("ها") || p.ends_with("هم"))
}

/// The index of an alif maqṣūrah written ىٰ followed by an attached pronoun and nothing else.
pub fn ya_before_pronoun(cls: &[Cl]) -> Option<usize> {
    let k = (1..cls.len().saturating_sub(1)).find(|k| cls[*k].b() == 'ى' && cls[*k].has(DAGGER))?;
    PRONOUN.is_match(&bases_from(cls, k + 1)).then_some(k)
}

/// An alif (or dagger alif) before a final rāʾ with kasrah, nothing but a pronoun after it; not a sākin root letter after
/// the rāʾ (17:64), not الجوار nor تمار (wafi 151-152), not a root letter with a tanwīn (11:12).
fn alif_before_ra(plain: &str, cls: &[Cl]) -> bool {
    if JAWAR.is_match(plain) {
        return false;
    }
    (0..cls.len().saturating_sub(1)).any(|k| {
        let dagger = cls[k].has(DAGGER);
        if !dagger && !cls[k + 1].bare('ا') {
            return false;
        }
        let at = if dagger { k + 1 } else { k + 2 };
        let Some(ra) = cls.get(at) else { return false };
        let rest = &cls[at + 1..];
        ra.b() == 'ر'
            && ra.any(&KASR)
            && !rest.first().is_some_and(|c| c.has(SUKUN))
            && !rest.iter().any(|c| c.tanwin() || c.any(&IQLAB))
            && (rest.iter().all(|c| c.is("همك\u{6e5}")) || PRONOUN.is_match(&bases_from(cls, at + 1)))
    })
}

/// The cluster the imālah sign of a class is drawn on: the letter before the alif. `None` where it marks none.
pub fn imala_target(class: Imala, cls: &[Cl], at: Option<usize>) -> Option<usize> {
    let n = cls.len();
    let last_but = |k: usize| n.checked_sub(k);
    // (a small alif on a kashida of its own, with no vowel, is the alif after the letter before: سَحَّـٰرٍ 7:112:3)
    let kashida = |k: usize| cls[k].b() == TATWEEL && cls[k].has(DAGGER) && !cls[k].vowel();
    let on = |k: usize| cls[k].has(DAGGER) && !kashida(k);
    let alif_after = |k: usize| on(k) || cls[k + 1].bare('ا') || kashida(k + 1);
    let k = match class {
        Imala::FawatihRa | Imala::Adra => return cls.iter().position(|c| c.b() == 'ر'),
        Imala::FawatihTa
        | Imala::FawatihHaMaryam
        | Imala::FawatihYaMaryam
        | Imala::FawatihHaTaha
        | Imala::FawatihYaYasin
        | Imala::FawatihHaMim => return at.filter(|k| *k < n),
        Imala::Listed if taraa(&plain(&join(cls))) => cls.iter().position(|c| c.b() == 'ر')?, // 26:61 in waṣl (wafi 146)
        Imala::Listed => {
            // the word's last alif (or dagger or ى) before the longest pronoun ending; not a silent alif (the one after
            // the rasm wāw of الربوا); a dagger on a letter with no vowel of its own (that rasm wāw) is the alif after the
            // letter before, which takes the sign (the Ḥamzah print, p47: 2:275)
            let body = (1..n).find(|b| PRONOUN.is_match(&bases_from(cls, *b))).unwrap_or(n);
            let k = (0..body).rev().find(|&k| {
                let (c, prev) = (&cls[k], k.checked_sub(1).map(|p| &cls[p]));
                (k > 0 || c.has(DAGGER))
                    && (c.is("اى") || c.has(DAGGER))
                    && !(c.b() == 'ا' && prev.is_some_and(|p| p.tanwin() || (p.has(DAGGER) && c.has(ZERO))))
            })?;
            let own = cls[k].has(DAGGER) && !cls[k].is("اى") && cls[k].vowel();
            if own { k } else { (k + n - 1) % n }
        }
        _ if at.is_some() => ya_before_pronoun(cls).map(|k| k - 1).or(at)?,
        Imala::Ya | Imala::YaRa => last_but(2)?,
        Imala::JaaShaa | Imala::Zad | Imala::Fiil => (0..n.saturating_sub(1)).find(|k| cls[k + 1].b() == 'ا')?,
        // not the pronoun's alif at the word's end (ءَاذَانِنَا 41:5: wafi 154)
        Imala::DuriKisai => {
            (0..n.saturating_sub(1)).rev().find(|k| cls[*k].has(DAGGER) || (cls[k + 1].bare('ا') && k + 2 < n))?
        }
        Imala::Tawrah => (1..n).find(|k| cls[*k].b() == 'ى')? - 1,
        Imala::Nas => last_but(3)?,
        Imala::Ra => (0..n.saturating_sub(1)).find(|&k| {
            alif_after(k) && cls.get(if on(k) { k + 1 } else { k + 2 }).is_some_and(|c| c.b() == 'ر')
        })?,
        Imala::Kafirin | Imala::RaaYa | Imala::RaaVerb | Imala::RaaVerbPronoun => {
            (0..n.saturating_sub(1)).find(|k| alif_after(*k))?
        }
    };
    // a text whose letter has the sign already is left as it is: none is marked
    let m = cls[k].marks();
    let marked = m.last() == Some(&IMALA) && !m.contains(&FATHA) && !m.contains(&LOZENGE);
    (!marked).then_some(k)
}

/// The index of a yāʾ of the vocative or a hāʾ of tanbīh at a word's start (after a wāw or fāʾ, or the interrogative hamzah),
/// its dagger alif with a maddah, before a hamzah (also one eased in a farsh text: wafi 94, 236).
pub fn inner_munfasil(cls: &[Cl]) -> Option<usize> {
    let k = (cls.len() > 2 && cls[0].is("وفأ") && cls[0].marks().len() == 1) as usize;
    let (c, n) = (cls.get(k)?, cls.get(k + 1)?);
    let hamzah = n.is("ءأإؤئ") || (n.b() == TATWEEL && n.has(HAMZA_ABOVE)) || (n.b() == 'ا' && n.has(TASHIL));
    (c.is("يه") && c.has(FATHA) && c.has(DAGGER) && c.has(MADDAH) && hamzah).then_some(k)
}

/// Ḥafṣ's word keeps its yāʾ zāʾidah written small after the kasrah (27:36), not a pronoun's ṣilah a reading adds; or
/// written in full, as every muṣḥaf has it (تَسۡـَٔلۡنِي 18:70: wafi 197).
pub fn small_zaida(hafs: &str) -> bool {
    let w = hafs.trim_end_matches(|c: char| matches!(c, '\u{6d6}'..='\u{6dc}' | '\u{6de}' | '\u{6e9}'));
    let w = w.strip_suffix('ي').or_else(|| w.strip_suffix(FATHA).unwrap_or(w).strip_suffix(SMALL_YA));
    w.is_some_and(|w| w.ends_with(KASRA))
}

/// The cluster before the last when a stop on the word makes a madd ʿāriḍ there: a madd letter (or a dagger alif) before
/// the last letter, which the stop makes sākin (ٱلۡعَٰلَمِينَ, نَسۡتَعِينُ); not before a hamzah (that is muttaṣil).
pub fn madd_arid(cls: &[Cl]) -> Option<usize> {
    let n = cls.len();
    if n < 3 || cls[n - 1].is("ءأؤئ") || cls[n - 1].has(HAMZA_ABOVE) {
        return None;
    }
    let (m, p) = (&cls[n - 2], &cls[n - 3]);
    let letter = !m.vowel()
        && match m.b() {
            'ا' => p.has(FATHA),
            'و' => !m.has(SUKUN) && p.has(DAMMA),
            'ي' => !m.has(SUKUN) && p.has(KASRA),
            _ => false,
        };
    (letter || m.has(DAGGER)).then_some(n - 2)
}

/// The first līn letter before a hamzah in its word (شَيۡءٍ, سَوۡءَةَ): a sākin wāw or yāʾ after a fatḥah, before a hamzah
/// letter, or a hamzah on a tatweel. An alif written and never read between the fatḥah and the līn letter is passed over
/// (تَاْيۡـَٔسُواْ 12:87, لِشَاْيۡءٍ 18:23: wafi 82). Not the wāw of أَوۡ written joined to the word after it (أَوۡأَمِنَ 7:98):
/// the līn letter and the hamzah are two words' there, a naql's place (wafi 82, 273).
pub fn lin_hamz(cls: &[Cl]) -> Option<usize> {
    (1..cls.len().saturating_sub(1)).find(|&k| {
        if k == 1 && cls[0].b() == 'أ' && cls[1].b() == 'و' {
            return false;
        }
        let zero = k >= 2 && cls[k - 1].chars() == ['ا', ZERO];
        let (f, c, n) = (&cls[if zero { k - 2 } else { k - 1 }], &cls[k], &cls[k + 1]);
        let hamzah = n.is("ءأئؤ") || (n.b() == TATWEEL && n.has(HAMZA_ABOVE));
        c.is("وي") && c.has(SUKUN) && f.has(FATHA) && hamzah
    })
}

/// A maftūḥah hamzah on a wāw, the word's fāʾ, after a ḍammah on an imperfect's or participle's letter, with only prefixes
/// before (wafi 99).
pub fn fa_hamzah_after_damm(cls: &[Cl]) -> Option<usize> {
    let k = (1..cls.len()).find(|k| cls[*k].b() == 'ؤ' && cls[*k].has(FATHA))?;
    let p = &cls[k - 1];
    let pre: String = cls[..k - 1].iter().map(|c| c.b()).collect();
    (p.has(DAMMA) && p.is("يتنأم") && FA_PREFIX.is_match(&pre)).then_some(k)
}

/// What the word's first sākin hamzah is in it.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Radical {
    Fa,
    Ayn,
    Lam,
}

/// The place of the word's first sākin hamzah after its first letter: its fāʾ where it comes right after the prefixes, its
/// lām where only endings come after it, else its ʿayn. The prefixes, in order: the istifhām أَ, a conjunction وَ فَ, a
/// preposition بِ لِ كَ (only with three letters left) or the future سَ or the command لۡ, the article, an imperfect or
/// participle letter, the istafʿala سۡتَ.
pub fn sakin_hamzah(word: &str) -> Option<Radical> {
    const MUDARI: &str = "يتنمأ";
    let raw = clusters(word);
    let ham = |c: &Cl| c.is("أإؤئء") || c.has(HAMZA_ABOVE);
    let pos = (1..raw.len()).find(|i| ham(&raw[*i]) && raw[*i].has(SUKUN))?;
    let count = |cs: &[Cl]| cs.iter().filter(|c| !c.is("ا\u{671}\u{640}") || ham(c)).count();
    let prep = |c: &Cl| {
        let ok: &[char] = match c.b() {
            'ب' => &[KASRA],
            'ل' => &[FATHA, KASRA],
            'ك' => &[FATHA],
            _ => return false,
        };
        c.marks().iter().all(|m| *m == SHADDA || ok.contains(m))
    };
    let mut k = 0;
    if raw[k].b() == 'أ' && raw[k].has(FATHA) && k + 1 < pos && (raw[k + 1].is(MUDARI) || raw[k + 1].is("وف")) {
        k += 1;
    }
    if k < pos && raw[k].is("وف") && raw.len() - k > 2 && raw[k].has(FATHA) {
        k += 1;
    }
    let particle = |k: usize, c: char, m: char| k < pos && raw[k].b() == c && raw[k].has(m) && raw[k + 1].is(MUDARI);
    if (k + 1 < pos && prep(&raw[k]) && count(&raw[k + 1..]) >= 3) || particle(k, 'س', FATHA) || particle(k, 'ل', SUKUN) {
        k += 1;
    }
    while k < pos && raw[k].is("ا\u{671}") {
        k += 1;
    }
    if k < pos && raw[k].b() == 'ل' {
        let after_wasl = (raw[k].has(SUKUN) || raw[k].marks().is_empty()) && raw[..k].iter().any(|c| c.b() == WASL);
        if after_wasl || (k > 0 && raw[k - 1].b() == 'ل') {
            k += 1;
        }
    }
    if k < pos && raw[k].is(MUDARI) && raw[k].any(&[FATHA, DAMMA]) {
        k += 1;
    }
    if k + 1 < pos && raw[k].b() == 'س' && raw[k].has(SUKUN) && raw[k + 1].b() == 'ت' {
        k += 2;
    }
    if k == pos {
        return Some(Radical::Fa);
    }
    let mut tail = String::new();
    for c in raw[pos + 1..].iter().filter(|c| c.b() != TATWEEL) {
        if c.b() == 'ى' {
            tail.push('ي');
        } else {
            tail.push(c.b());
            if c.has(DAGGER) {
                tail.push('ا');
            }
        }
    }
    Some(if LAM_TAIL.is_match(&only_letters(&tail)) { Radical::Lam } else { Radical::Ayn })
}

/// The letter at k has a kasrah before it, or a sākin yāʾ, or a sākin and a kasrah before that (wafi 158-159: the sākin is no
/// barrier; budur 25: the kasrah joined or parted by a sākin). An alif never read (مِاْئَة) is skipped.
fn after_kasr(cls: &[Cl], k: usize) -> bool {
    let Some(j) = cls[..k].iter().rposition(|c| !(c.b() == 'ا' && c.has(ZERO))) else { return false };
    let p = &cls[j];
    if p.any(&KASR) {
        return true;
    }
    if p.vowel() || p.any(&[SHADDA, DAGGER]) {
        return false;
    }
    // a sākin yāʾ (كهيئة، الأيكة، خطيئة، لكبيرة; wafi 158-159), or a sākin between (لعبرة، وجهة; wafi 159)
    p.is("يى") || (j > 0 && cls[j - 1].any(&KASR))
}
