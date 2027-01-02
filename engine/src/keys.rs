//! What each key is to the code that reads its rules: how the page marks it, what a stop makes of it, what the audit may
//! expect of its letters. Every key's answers are in the one `match` of [`stated`], which has no arm for the rest: a new key
//! does not compile until they are given.
//!
//! What a key is of the reading (its table, its values, where it is a choice) is data: `data/statements/keys.yaml`
//! ([`crate::statements::KeyInfo`]).
use crate::vocab::Key;

/// The keys that are cases of one rule, where a module says one thing of all of them.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Family {
    /// The imālāt, whose fatḥ is one sound whichever of them a word is looked up by.
    Imala,
    /// The classes of the idghām ṣaghīr.
    Saghir,
    /// The ways of al-Sūsī's merged letter.
    KabirWay,
    Other,
}

/// The sign the madd data places for a rule (`madd_place.rs`).
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Sign {
    /// A madd whose length the sign shows: its wujūh are lengths.
    Length,
    /// The ṣilah of the plural mīm before a hamzah: a place, and no length (its wujūh name none).
    Silah,
    /// No madd but a letter's sound: a square under the letter.
    Square,
}

/// Where the hamzah a rule speaks of stands from the letter the rule is asked at.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Site {
    /// The hamzah itself.
    At,
    /// The letter before it: a madd, a līn, a sakt, or a naql onto it.
    After,
    /// The hamzah that opens the word: its naql into the word before, asked at that word's last letter.
    Opening,
    /// The hamzah that opens the word after the rule's own: the sakt before it.
    Next,
    /// Further in, in a rule asked at the word's first letter: the hamzahs the question names (`Asked::about`; any after the
    /// first letter where it names none).
    About,
    /// Any hamzah after the word's first letter.
    Later,
}

/// What the word stopped on lists of a rule.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum AtStop {
    Listed,
    /// Nothing: the rule is there as writing only. The muṣḥaf writes the form of waṣl at a stop (the madd sign of the
    /// munfaṣil, the ṣilah of a hāʾ), but the reader who stops reads neither, both resting on the word after it. The
    /// stopped word lists none of them, with no bar or colour of theirs; its letters and signs stay as written (decided for
    /// the card, 2026-12-17). Not a munfaṣil whose hamzah is in the word itself (`Unread::met`).
    Writing,
    /// The key of its family, which the catalogue of options has: the imālah of a listed word's alif at the stop is that
    /// word's listed imālah. The two are one line where they say the same.
    As(Key),
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Stated {
    pub family: Family,
    pub sign: Option<Sign>,
    /// Whether the page draws a bar for a rule that differs from Ḥafṣ's and is on no letter.
    pub bar: bool,
    /// Whether Ḥafṣ's own reading records none of it, so that the statements say what he reads there.
    pub asks_hafs: bool,
    /// For a rule that speaks of a hamzah as it is read in waṣl: where that is. Where the stop form changes that hamzah, the
    /// rule says what the stop does not read, so the stopped word lists no such rule, nor the word before it, with no bar or
    /// colour of its (decided for the card, 2026-12-17): the form's own name says what the hamzah becomes and, after a madd
    /// letter, its length.
    pub hamzah: Option<Site>,
    pub at_stop: AtStop,
    /// Whether it is an option of a stop alone that changes how the word is drawn, so that the stop has the word by each
    /// value: it is on no page, which is read joined.
    pub drawn_at_stop: bool,
    /// Whether some row of the whole record has it as a rule. A change of what reads one that none has is not caught by the
    /// record: each is held by a test of its own, or has no reading to hold.
    pub recorded: bool,
}

impl Stated {
    const PLAIN: Stated = Stated {
        family: Family::Other,
        sign: None,
        bar: true,
        asks_hafs: false,
        hamzah: None,
        at_stop: AtStop::Listed,
        drawn_at_stop: false,
        recorded: true,
    };
    const fn of(family: Family) -> Stated {
        Stated { family, ..Stated::PLAIN }
    }
    const fn hamzah(s: Site) -> Stated {
        Stated { hamzah: Some(s), ..Stated::PLAIN }
    }
    const fn length(self) -> Stated {
        Stated { sign: Some(Sign::Length), ..self }
    }
    const fn at_stop(self, at_stop: AtStop) -> Stated {
        Stated { at_stop, ..self }
    }
    const fn unrecorded(self) -> Stated {
        Stated { recorded: false, ..self }
    }
    /// A choice in readings beside the twenty only, which are not in the record.
    const fn beside(self) -> Stated {
        Stated { asks_hafs: true, recorded: false, ..self }
    }
}

const fn stated(k: Key) -> Stated {
    use Key::*;
    const PLAIN: Stated = Stated::PLAIN;
    match k {
        // the stop form of the word stopped on: the reader's choice alone, no key of `keys.yaml`
        Waqf => PLAIN,

        // --- the madds
        Munfasil => PLAIN.length().at_stop(AtStop::Writing),
        Muttasil | LinHamz => Stated::hamzah(Site::After).length(),
        Badal => Stated::hamzah(Site::At).length(),
        MuttasilIsqat | MaddArid | MaddLazimHaraka | MaddLazimLin => PLAIN.length(),
        // (its rules have the category `muttasil`: `cat` in `keys.yaml`)
        MuttasilTashil => PLAIN,
        // (cases of the madd table, not choices)
        MaddLazim => PLAIN.length().unrecorded(),
        MaddLazimHarfi => PLAIN.unrecorded(),

        // --- the pronouns
        SilahMimHamza => Stated { sign: Some(Sign::Silah), ..PLAIN },
        SilahHaMutaharrik | SilahHaListed => PLAIN.at_stop(AtStop::Writing),
        // (not asked at a stop)
        SilahMim | SilahHa => PLAIN,
        HaJamYaa | HaJamYaqub | HaJamDropped | HaJamSakinYaa | HaJamSakinKasra | MimJamSakin => PLAIN,

        // --- the hamzahs
        IbdalSakin | IbdalSakinAyn | IbdalSakinLam | HamzMufradFaDamm => Stated::hamzah(Site::At),
        Hamzatayn | HamzataynMaksurah | HamzataynMadmumah | HamzataynKalFath | HamzataynKalKasr => Stated::hamzah(Site::At),
        HamzataynKalD1 | HamzataynKalD2 | HamzataynKalD3 | HamzataynKalD4 | HamzataynKalD5 | HamzataynWasl => PLAIN,
        HamzataynListed => Stated::hamzah(Site::Later),
        HamzMufradListed | HadhfDamm | NaqlListed | SaktAl => Stated::hamzah(Site::About),
        Naql => Stated::hamzah(Site::After),
        NaqlWord => Stated::hamzah(Site::Opening),
        SaktMafsul => Stated::hamzah(Site::Next),
        SaktMawsul => Stated::hamzah(Site::After).beside(),
        SaktHuruf => PLAIN,

        // --- the stop's hamzah, and what the stop forms read
        HamzWaqfFinal | HamzWaqfMid | HamzWaqfZaid | WaqfZaidOrder => PLAIN,
        // (read at a stop inside an āyah)
        HamzataynWaqf => PLAIN.unrecorded(),
        // (no rules: what the forms are, whether a hāʾ al-taʾnīth is read, their order)
        WaqfHamz | WaqfHaTanith | WaqfMadhhabOrder => PLAIN.unrecorded(),

        // --- the imālah
        ImalaRa | ImalaFawatihRa | ImalaAdra | ImalaFawatihTa | ImalaFawatihYaYasin | ImalaFawatihYaMaryam => Stated::of(Family::Imala),
        ImalaFawatihHaMaryam | ImalaFawatihHaTaha | ImalaFawatihHaMim | ImalaNas | ImalaKafirin | ImalaYa => Stated::of(Family::Imala),
        ImalaYaRa | ImalaJaaShaa | ImalaZad | ImalaFiil | ImalaDuriKisai | ImalaTawrah => Stated::of(Family::Imala),
        ImalaRaa | ImalaRaaPronoun | ImalaRaaSakin | ImalaListed | ImalaAlifTanith => Stated::of(Family::Imala),
        ImalaWaslSakin | ImalaWaslSakinRa | ImalaRasAy | ImalaRasAyHa => Stated::of(Family::Imala),
        // (read at a stop inside an āyah: 26:61:2)
        ImalaListedStop => Stated::of(Family::Imala).at_stop(AtStop::As(ImalaListed)).unrecorded(),
        // the two madhhabs of the letter before hāʾ al-taʾnīth (wafi 160; budur 25-26), which al-Kisāʾī alone may tilt
        ImalaHaTanith | ImalaHaTanithAll => Stated { asks_hafs: true, drawn_at_stop: true, ..Stated::of(Family::Imala) },

        // --- a letter's sound alone, on thousands of a rāwī's words: a word's card lists the rule and the view marks nothing
        TarqiqRa | TaghlizLam => Stated { sign: Some(Sign::Square), bar: false, asks_hafs: true, ..PLAIN },

        // --- the idghām
        IdghamIdhTa | IdghamIdhDal | IdghamIdhJim | IdghamIdhZaySadSin | IdghamQadDadZa | IdghamQadDhalZay => Stated::of(Family::Saghir),
        IdghamQadSinJimSadShin | IdghamTaaTha | IdghamTaaSad | IdghamTaaZa | IdghamTaaJimZaySin => Stated::of(Family::Saghir),
        IdghamHalBalThaSin | IdghamHalBalTa | IdghamHalBalNunDad | IdghamHalBalZaZayTah => Stated::of(Family::Saghir),
        IdghamRaLam | IdghamSaghir => Stated::of(Family::Saghir),
        IdghamSaghirWord | IdghamKabir | IdghamKabirMim | IdghamKabirWord | IdghamGhunna | Dabt => PLAIN,
        GhunnaLamRa => PLAIN.beside(),
        // said on the card alone: the merge has its own mark
        KabirDamm | KabirKasr | KabirSakin | KabirSakinDamm => Stated { bar: false, ..Stated::of(Family::KabirWay) },
        // (of these the length before the merged letter has its sign)
        KabirMadd | KabirMaddKasr | KabirMaddDamm => Stated { bar: false, ..Stated::of(Family::KabirWay) }.length(),

        // --- the yāʾs, and two sākins that meet
        YaIdafaFath | YaIdafaKasr | YaIdafaDamm | YaIdafaLam | YaIdafaWasl | YaIdafaOther | YaZaidaListed => PLAIN,
        IltiqaSakinayn | IltiqaSakinaynTanwin | IltiqaSakinaynAw | IltiqaSakinaynQul | IltiqaSakinaynKasr => PLAIN,

        // (no values: the verse count is read, not drawn as a rule)
        Count => PLAIN.unrecorded(),
    }
}

static ALL: [Stated; Key::ALL.len()] = {
    let mut all = [Stated::PLAIN; Key::ALL.len()];
    let mut i = 0;
    while i < all.len() {
        all[i] = stated(Key::ALL[i]);
        i += 1;
    }
    all
};

impl Key {
    #[inline]
    pub fn stated(self) -> &'static Stated {
        &ALL[self as usize]
    }
    /// The sign placed for it, at compile time too.
    pub const fn sign(self) -> Option<Sign> {
        stated(self).sign
    }
}
