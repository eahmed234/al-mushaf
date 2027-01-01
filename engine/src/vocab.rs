//! The names the data and the rules share: the keys a rule asks (`data/statements/keys.yaml`) and the values a statement
//! gives them. A name that is in the data and not here is refused when the data is read.
use std::fmt;

macro_rules! vocab {
    ($(#[$m:meta])* $t:ident { $($v:ident = $s:literal),+ $(,)? }) => {
        $(#[$m])*
        #[derive(Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
        #[repr(u8)]
        pub enum $t { $($v),+ }
        impl $t {
            pub const ALL: &'static [$t] = &[$($t::$v),+];
            const NAMES: &'static [&'static str] = &[$($s),+];
            #[inline]
            pub const fn name(self) -> &'static str {
                Self::NAMES[self as usize]
            }
            pub fn parse(s: &str) -> Option<$t> {
                Self::NAMES.iter().position(|n| *n == s).map(|i| Self::ALL[i])
            }
        }
        impl fmt::Debug for $t {
            fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str(self.name())
            }
        }
        impl serde::Serialize for $t {
            fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
                s.serialize_str(self.name())
            }
        }
        impl<'de> serde::Deserialize<'de> for $t {
            fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<$t, D::Error> {
                let s = std::borrow::Cow::<str>::deserialize(d)?;
                $t::parse(&s).ok_or_else(|| serde::de::Error::custom(format!("{s:?} is no {} of vocab.rs", stringify!($t))))
            }
        }
    };
}

vocab! {
    /// What a rule asks at a site. `Waqf`, the stop form of the word stopped on, is the reader's choice alone: no
    /// statement answers it.
    Key {
        Waqf = "waqf",
        Munfasil = "munfasil", SilahMim = "silah_mim", SilahMimHamza = "silah_mim_hamza", SilahHa = "silah_ha",
        SilahHaMutaharrik = "silah_ha_mutaharrik", IbdalSakin = "ibdal_sakin", Naql = "naql", NaqlWord = "naql_word",
        HaJamYaa = "ha_jam_yaa", HaJamYaqub = "ha_jam_yaqub", HaJamDropped = "ha_jam_dropped",
        HaJamSakinYaa = "ha_jam_sakin_yaa", HaJamSakinKasra = "ha_jam_sakin_kasra", MimJamSakin = "mim_jam_sakin",
        YaIdafaFath = "ya_idafa_fath", YaIdafaKasr = "ya_idafa_kasr", YaIdafaDamm = "ya_idafa_damm",
        YaIdafaLam = "ya_idafa_lam", YaIdafaWasl = "ya_idafa_wasl", YaIdafaOther = "ya_idafa_other",
        IltiqaSakinayn = "iltiqa_sakinayn", IltiqaSakinaynTanwin = "iltiqa_sakinayn_tanwin",
        IltiqaSakinaynAw = "iltiqa_sakinayn_aw", IltiqaSakinaynQul = "iltiqa_sakinayn_qul",
        IltiqaSakinaynKasr = "iltiqa_sakinayn_kasr", IdghamKabir = "idgham_kabir", IdghamKabirMim = "idgham_kabir_mim",
        IdghamKabirWord = "idgham_kabir_word", SaktHuruf = "sakt_huruf", HamzataynKalFath = "hamzatayn_kal_fath",
        HamzataynKalKasr = "hamzatayn_kal_kasr", HamzataynKalD1 = "hamzatayn_kal_d1", HamzataynKalD2 = "hamzatayn_kal_d2",
        HamzataynKalD3 = "hamzatayn_kal_d3", HamzataynKalD4 = "hamzatayn_kal_d4", HamzataynKalD5 = "hamzatayn_kal_d5",
        Badal = "badal", HamzataynWaqf = "hamzatayn_waqf", HamzWaqfFinal = "hamz_waqf_final",
        HamzWaqfMid = "hamz_waqf_mid", Hamzatayn = "hamzatayn", IdghamGhunna = "idgham_ghunna", ImalaRa = "imala_ra",
        ImalaFawatihRa = "imala_fawatih_ra", ImalaAdra = "imala_adra", ImalaFawatihTa = "imala_fawatih_ta",
        ImalaFawatihYaYasin = "imala_fawatih_ya_yasin", ImalaFawatihYaMaryam = "imala_fawatih_ya_maryam",
        ImalaFawatihHaMaryam = "imala_fawatih_ha_maryam", ImalaFawatihHaTaha = "imala_fawatih_ha_taha",
        ImalaFawatihHaMim = "imala_fawatih_ha_mim", HamzataynWasl = "hamzatayn_wasl", ImalaNas = "imala_nas",
        ImalaKafirin = "imala_kafirin", ImalaYa = "imala_ya", HadhfDamm = "hadhf_damm", HamzWaqfZaid = "hamz_waqf_zaid",
        ImalaYaRa = "imala_ya_ra", ImalaJaaShaa = "imala_jaa_shaa", ImalaZad = "imala_zad", ImalaFiil = "imala_fiil",
        ImalaDuriKisai = "imala_duri_kisai", ImalaTawrah = "imala_tawrah", ImalaRaa = "imala_raa",
        ImalaRaaPronoun = "imala_raa_pronoun", ImalaRaaSakin = "imala_raa_sakin", IdghamIdhTa = "idgham_idh_ta",
        IdghamIdhDal = "idgham_idh_dal", IdghamIdhJim = "idgham_idh_jim", IdghamIdhZaySadSin = "idgham_idh_zay_sad_sin",
        IdghamQadDadZa = "idgham_qad_dad_za", IdghamQadDhalZay = "idgham_qad_dhal_zay",
        IdghamQadSinJimSadShin = "idgham_qad_sin_jim_sad_shin", IdghamTaaTha = "idgham_taa_tha",
        IdghamTaaSad = "idgham_taa_sad", IdghamTaaZa = "idgham_taa_za", IdghamTaaJimZaySin = "idgham_taa_jim_zay_sin",
        IdghamHalBalThaSin = "idgham_hal_bal_tha_sin", IdghamHalBalTa = "idgham_hal_bal_ta",
        IdghamHalBalNunDad = "idgham_hal_bal_nun_dad", IdghamHalBalZaZayTah = "idgham_hal_bal_za_zay_tah",
        IdghamRaLam = "idgham_ra_lam", IdghamSaghir = "idgham_saghir", IdghamSaghirWord = "idgham_saghir_word",
        YaZaidaListed = "ya_zaida_listed", ImalaListed = "imala_listed", ImalaListedStop = "imala_listed_stop",
        ImalaHaTanith = "imala_ha_tanith", ImalaHaTanithAll = "imala_ha_tanith_all", NaqlListed = "naql_listed",
        HamzataynListed = "hamzatayn_listed", HamzMufradFaDamm = "hamz_mufrad_fa_damm",
        HamzMufradListed = "hamz_mufrad_listed", SilahHaListed = "silah_ha_listed", Muttasil = "muttasil",
        SaktAl = "sakt_al", SaktMafsul = "sakt_mafsul", TarqiqRa = "tarqiq_ra", TaghlizLam = "taghliz_lam",
        LinHamz = "lin_hamz", MaddArid = "madd_arid", MaddLazimHaraka = "madd_lazim_haraka",
        HamzataynMaksurah = "hamzatayn_maksurah", HamzataynMadmumah = "hamzatayn_madmumah",
        IbdalSakinAyn = "ibdal_sakin_ayn", IbdalSakinLam = "ibdal_sakin_lam", ImalaAlifTanith = "imala_alif_tanith",
        ImalaWaslSakin = "imala_wasl_sakin", ImalaWaslSakinRa = "imala_wasl_sakin_ra", ImalaRasAy = "imala_ras_ay",
        ImalaRasAyHa = "imala_ras_ay_ha", MaddLazimLin = "madd_lazim_lin", MuttasilTashil = "muttasil_tashil",
        MuttasilIsqat = "muttasil_isqat", MaddLazim = "madd_lazim", MaddLazimHarfi = "madd_lazim_harfi", Dabt = "dabt",
        WaqfHamz = "waqf_hamz", WaqfHaTanith = "waqf_ha_tanith", WaqfZaidOrder = "waqf_zaid_order",
        WaqfMadhhabOrder = "waqf_madhhab_order", Count = "count",
        KabirDamm = "kabir_damm", KabirKasr = "kabir_kasr", KabirSakin = "kabir_sakin",
        KabirSakinDamm = "kabir_sakin_damm", KabirMadd = "kabir_madd", KabirMaddKasr = "kabir_madd_kasr",
        KabirMaddDamm = "kabir_madd_damm",
        SaktMawsul = "sakt_mawsul", GhunnaLamRa = "ghunna_lam_ra",
    }
}

vocab! {
    /// What a statement answers.
    Val {
        Qasr = "qasr", Tawassut = "tawassut", Ishba = "ishba", Tul = "tul", AsMunfasil = "as_munfasil", Sukun = "sukun",
        Silah = "silah", None = "none", Tahqiq = "tahqiq", Ibdal = "ibdal", Naql = "naql", NaqlAlif = "naql_alif",
        KasrHa = "kasr_ha", DammHa = "damm_ha", DammMim = "damm_mim", KasrMim = "kasr_mim", Itbaa = "itbaa",
        Opened = "opened", Dropped = "dropped", Kasr = "kasr", Damm = "damm", Izhar = "izhar", Idgham = "idgham",
        IdghamIshba = "idgham_ishba", IkhfaMim = "ikhfa_mim", Naqis = "naqis", Sakt = "sakt", IsqatUla = "isqat_ula",
        TashilUla = "tashil_ula", IbdalUlaWawIdgham = "ibdal_ula_waw_idgham", TashilThaniya = "tashil_thaniya",
        IbdalThaniya = "ibdal_thaniya", IbdalThaniyaYa = "ibdal_thaniya_ya", IbdalThaniyaIshba = "ibdal_thaniya_ishba",
        TashilYa = "tashil_ya", TashilWaw = "tashil_waw", IbdalWaw = "ibdal_waw", IbdalYa = "ibdal_ya", Tashil = "tashil",
        TashilIdkhal = "tashil_idkhal", TahqiqIdkhal = "tahqiq_idkhal", IbdalUlaWaw = "ibdal_ula_waw",
        IbdalIdgham = "ibdal_idgham", IbdalMadd = "ibdal_madd", IbdalTawassut = "ibdal_tawassut", IbdalQasr = "ibdal_qasr",
        TashilRawmMadd = "tashil_rawm_madd", TashilRawmQasr = "tashil_rawm_qasr", Hadhf = "hadhf", Ghunna = "ghunna",
        BilaGhunna = "bila_ghunna", Fath = "fath", Taqlil = "taqlil", Imala = "imala", ImalaBoth = "imala_both",
        ImalaHamza = "imala_hamza", ImalaRah = "imala_rah", TaqlilBoth = "taqlil_both", WaslIbdalAlif = "wasl_ibdal_alif",
        WaslIbdalQasr = "wasl_ibdal_qasr", WaslTashil = "wasl_tashil", KeptWasl = "kept_wasl", KeptBoth = "kept_both",
        KeptWaqf = "kept_waqf", KeptBothFath = "kept_both_fath", SingleHamza = "single_hamza",
        IbdalYaMaftuha = "ibdal_ya_maftuha", IbdalYaIdgham = "ibdal_ya_idgham", HadhfTashdidZay = "hadhf_tashdid_zay",
        TashilHadhfYa = "tashil_hadhf_ya", TahqiqHadhfYa = "tahqiq_hadhf_ya", HamzSakinaForWaw = "hamz_sakina_for_waw",
        HamzDammQasr = "hamz_damm_qasr", HamzDammSilah = "hamz_damm_silah", HamzKasrQasr = "hamz_kasr_qasr",
        NohamzKasrQasr = "nohamz_kasr_qasr", NohamzKasrSilah = "nohamz_kasr_silah", NohamzSilah = "nohamz_silah",
        NohamzSukun = "nohamz_sukun", Tafkhim = "tafkhim", Tarqiq = "tarqiq", Taghliz = "taghliz", Final = "final",
        All = "all", TakhfifFirst = "takhfif_first", TahqiqFirst = "tahqiq_first", QiyasFirst = "qiyas_first",
        RasmFirst = "rasm_first", IdghamIshmam = "idgham_ishmam",
        Rawm = "rawm", IkhfaRawm = "ikhfa_rawm", RawmQasr = "rawm+qasr", IshbaIdghamIshmam = "ishba+idgham_ishmam",
        TawassutIdghamIshmam = "tawassut+idgham_ishmam", QasrIdghamIshmam = "qasr+idgham_ishmam", Hafs = "hafs",
        IkhfaGhaynKha = "ikhfa_ghayn_kha", Kufi = "kufi", Basri = "basri", Dimashqi = "dimashqi", Himsi = "himsi",
        Madani1 = "madani1", Madani2 = "madani2", Makki = "makki", FuwayqQasr = "fuwayq_qasr", FuwayqTawassut = "fuwayq_tawassut",
    }
}

/// A set of values.
#[derive(Clone, Copy, PartialEq, Eq, Default)]
pub struct ValSet(u128);

const _: () = assert!(Val::ALL.len() <= 128);

impl ValSet {
    #[inline]
    pub fn has(self, v: Val) -> bool {
        self.0 >> v as u8 & 1 == 1
    }
}
impl FromIterator<Val> for ValSet {
    fn from_iter<I: IntoIterator<Item = Val>>(i: I) -> ValSet {
        ValSet(i.into_iter().fold(0, |a, v| a | 1 << v as u8))
    }
}

/// A statement's values for a reader, the default first.
#[derive(Clone, Copy, PartialEq, Eq)]
pub struct Vals {
    n: u8,
    v: [Val; Vals::MAX],
}

impl Vals {
    pub const MAX: usize = 11;
    pub const NONE: Vals = Vals { n: 0, v: [Val::None; Vals::MAX] };
    pub fn push(&mut self, x: Val) {
        self.v[self.n as usize] = x;
        self.n += 1;
    }
    /// The same values, in any order.
    pub fn same_set(&self, o: &Vals) -> bool {
        self.iter().all(|x| o.contains(x)) && o.iter().all(|x| self.contains(x))
    }
}
impl std::ops::Deref for Vals {
    type Target = [Val];
    #[inline]
    fn deref(&self) -> &[Val] {
        &self.v[..self.n as usize]
    }
}
impl FromIterator<Val> for Vals {
    fn from_iter<I: IntoIterator<Item = Val>>(i: I) -> Vals {
        let mut out = Vals::NONE;
        i.into_iter().for_each(|v| out.push(v));
        out
    }
}
impl fmt::Debug for Vals {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.debug_list().entries(self.iter()).finish()
    }
}
