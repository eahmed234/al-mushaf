//! The ways to read each hamzah a stop changes, by its class, and what each writes.
use super::hamzah::{Before, Cluster, Hamzah, Head, Position, clusters, idh, madd_before, madd_pair, plain, vowel};
use super::{Stop, ZaidOrder};
use crate::data::Res;
use crate::seg::*;
use Length::*;
use Madhhab::*;
use Mode::*;
use Takhfif::*;
use Vowel::{A, I, U};

named! {
    Takhfif {
        /// No change, where the hamzah is made medial by a zāʾid letter or opens the word.
        Tahqiq = "tahqiq",
        Ibdal = "ibdal",
        Tashil = "tashil",
        Naql = "naql",
        Idgham = "idgham",
        Hadhf = "hadhf",
    }
}
named! {
    /// `Both`: the rasm and the qiyās agree (muradi 72; al-Jaʿbarī's rule, muradi 125).
    Madhhab { Qiyasi = "q", Rasmi = "r", Both = "b" }
}
named! { Mode { Iskan = "iskan", Rawm = "rawm", Ishmam = "ishmam" } }
named! {
    /// Of the madd letter beside the hamzah. `MaddSakin`: the madd for the sākin on the qaṣr branch of a rasm letter.
    Length { Madd = "madd", Tawassut = "tawassut", Qasr = "qasr", MaddSakin = "madd_sakin" }
}
named! {
    /// A hamzah's seat, or the letter it is read as.
    Letter { Alif = "ا", Waw = "و", Ya = "ي" }
}

impl Letter {
    pub fn of(c: char) -> Option<Letter> {
        [Letter::Alif, Letter::Waw, Letter::Ya].into_iter().find(|l| l.char() == c)
    }
    pub fn char(self) -> char {
        ['ا', 'و', 'ي'][self as usize]
    }
    /// The madd letter of a vowel.
    fn of_vowel(v: Vowel) -> Letter {
        match v {
            A => Letter::Alif,
            U => Letter::Waw,
            I => Letter::Ya,
        }
    }
}

impl Mode {
    /// The stop modes a final letter allows by its vowel: rawm for a ḍammah and a kasrah, ishmām for a ḍammah (muradi 173,
    /// 191; wafi 126). A letter with no vowel left (an ibdāl into the madd letter of the vowel before, a ḥadhf) takes iskān
    /// alone (muradi 189, 194, 199-200).
    pub fn of(v: Option<Vowel>) -> &'static [Mode] {
        match v {
            Some(U) => &[Iskan, Rawm, Ishmam],
            Some(I) => &[Iskan, Rawm],
            _ => &[Iskan],
        }
    }
    /// The lengths of a madd letter before a changed hamzah: three with iskān and ishmām (muradi 94), two with rawm, which
    /// takes away the sukūn that the tawassuṭ rests on (muradi 207-208, 222).
    fn lengths(self) -> &'static [Length] {
        if self == Rawm { &[Madd, Qasr] } else { &[Madd, Tawassut, Qasr] }
    }
}

/// The derivations the books give with a reservation: off in the forms a reading takes, on where a form is asked for by
/// its label.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub struct Options {
    /// The product across hamzahs not held to one madhhab (muradi 226, his second poem; muradi 225 holds the first within
    /// one madhhab).
    pub mixed: bool,
    /// The fourth length, the madd for the sākin on the qaṣr branch of a rasm letter (muradi 222; left out of his poems,
    /// muradi 224).
    pub extra_length: bool,
    /// The taḥqīq of a final hamzah sākin in the word itself: outside the qaṣīd, the choice of Ibn Mujāhid and Ibn Ghalbūn;
    /// the well-known reading is the ibdāl (muradi 187).
    pub tahqiq_sakin: bool,
    /// The wāw written after a ḍamm hamzah with no image read as its image, the other wāw kept: the other of two rasm
    /// hypotheses (muradi 205, 231); wafi 119 and 121 give no such rasm form.
    pub next_letter_image: bool,
    /// The ḥadhf of a ḍamm hamzah after a kasrah keeping the kasrah, which leaves no madd letter for the madd of the stop:
    /// the qaṣīd calls it fallen (wafi 121; muradi 231).
    pub hadhf_kasr: bool,
    /// The rasm letter of a medial hamzah after a vowel or an alif, written on a wāw or yāʾ that no other derivation gives
    /// (al-Jaʿbarī's rule, the rasm wherever it can be read: muradi 125; after a vowel muradi 232, after an alif 206, 208,
    /// 225): wafi 119 takes the rasm only in the words the transmission names, and names words after an alif as not read so.
    pub rasm_letter: bool,
    /// The tas-hīl of a ḍamm hamzah after a kasrah toward the yāʾ, of a kasr hamzah after a ḍammah toward the wāw: the qaṣīd
    /// calls the report muʿḍal and no imām took it (wafi 120-121; muradi 188, 230, 232).
    pub akhfash_tashil: bool,
}

impl Options {
    pub const ALL: Options = Options {
        mixed: true,
        extra_length: true,
        tahqiq_sakin: true,
        next_letter_image: true,
        hadhf_kasr: true,
        rasm_letter: true,
        akhfash_tashil: true,
    };
}

/// One way to read one hamzah at the stop.
#[derive(Clone, Debug)]
pub struct Derivation {
    pub takhfif: Takhfif,
    pub madhhab: Madhhab,
    /// Of a final hamzah's result; none for a medial hamzah.
    pub mode: Option<Mode>,
    /// Of the madd letter before it, where there is one.
    pub length: Option<Length>,
    /// What an ibdāl or idghām makes of it.
    pub letter: Option<Letter>,
    /// Its label among the stop forms, where it has one.
    pub old: Option<&'static str>,
    /// Why it has no label, with the page.
    pub new: Option<&'static str>,
    pub cite: &'static str,
    /// The vowel a ḥadhf leaves on the letter before, where it is not the usual one, or the one an ibdāl gives the letter
    /// after (the pronoun's hāʾ: wafi 118).
    pub vowel: Option<Vowel>,
    /// `false`: no madd letter is left for the madd of the stop (muradi 231).
    pub arid: bool,
    /// Of a word's first hamzah, after the sākin of the word before.
    pub initial: bool,
    /// The clusters written in place of the one before the hamzah and the hamzah; of an initial one, of the hamzah alone.
    /// None for a taḥqīq.
    pub(super) rep: Vec<Cluster>,
    /// The clusters after the hamzah that `rep` replaces too (idghām; the wāw a ḥadhf leaves sākin).
    pub(super) eat: usize,
    /// The clusters before the one before the hamzah that `rep` replaces too.
    pub(super) back: usize,
    /// The small alif written after the hamzah stays on its eased form, as the later hamzahs' derivations left it.
    pub(super) trail: bool,
}

impl Derivation {
    fn new(takhfif: Takhfif, madhhab: Madhhab, rep: Vec<Cluster>) -> Derivation {
        Derivation {
            takhfif,
            madhhab,
            mode: None,
            length: None,
            letter: None,
            old: None,
            new: None,
            cite: "",
            vowel: None,
            arid: true,
            initial: false,
            rep,
            eat: 0,
            back: 0,
            trail: false,
        }
    }
    /// Its fields as one name.
    pub fn id(&self) -> String {
        let fields = [
            Some(self.takhfif.name()),
            self.letter.map(Letter::name),
            self.vowel.map(Vowel::name),
            Some(self.madhhab.name()),
            self.mode.map(Mode::name),
            self.length.map(Length::name),
        ];
        fields.into_iter().flatten().collect::<Vec<_>>().join("/")
    }
}

// what a derivation writes

/// The cluster with a madd sign: on its last letter, where it has none.
fn with_madd(p: &[Seg]) -> Cluster {
    let mut c = p.to_vec();
    if let Some(last) = c.last_mut().filter(|_| p.iter().all(|s| !s.madd)) {
        last.madd = true;
    }
    c
}

fn no_madd(p: &[Seg]) -> Cluster {
    p.iter().map(|s| Seg { madd: false, ..*s }).collect()
}

/// The cluster's letter with no vowel, tanwīn, sukūn or madd (a shadda and a small alif kept), then the vowel `v`.
fn bare(p: &[Seg], v: Option<Vowel>) -> Cluster {
    let mut c: Cluster = p.iter().map(|s| Seg { vowel: None, tanwin: None, madd: false, ..*s }).collect();
    c[0] = Seg { vowel: v, sukun: false, ..c[0] };
    c
}

fn with_shadda(mut c: Cluster) -> Cluster {
    c[0].shadda = true;
    c
}

fn with_sukun(mut c: Cluster) -> Cluster {
    c[0].sukun = true;
    c
}

/// The eased hamzah, its seat kept (docs/decisions.md, "Stop forms keep the rasm"). On an alif the dot is over it, or below
/// it for a kasr hamzah (`own`, its vowel); on a wāw or yāʾ the seat and the dot. With no seat the standing dot is on a
/// kashida, with the vowel `shown`: the rawm's, or the vowel before (the option `akhfash_tashil`). A seat keeps `shown` too,
/// not written, so that such a form stays a result of its own.
fn tashil(seat: Option<Letter>, shown: Option<Vowel>, own: Option<Vowel>) -> Cluster {
    let dot = Seg { hamzah: Some(Head::Above), tashil: true, ..Seg::default() };
    vec![match seat {
        Some(Letter::Alif) if shown.or(own) == Some(I) => {
            Seg { rasm: Some('ا'), hamzah: Some(Head::Below), alt: alt::DOT_BELOW, ..dot }
        }
        Some(Letter::Alif) => Seg { rasm: Some('ا'), ..dot },
        Some(l) => Seg { rasm: Some(l.char()), vowel: shown, ..dot },
        None if shown == Some(I) => Seg { tatweel: true, hamzah: Some(Head::Below), vowel: shown, ..dot },
        None => Seg { tatweel: true, vowel: shown, ..dot },
    }]
}

/// A hamzah read as `letter` where the rasm writes it on `seat`: no letter of the rasm is added, dropped or replaced. The
/// seat itself where it is that letter, else the seat bare (a yāʾ without its dots) with the small letter over it, the
/// vowel on the seat, which reads the letter then: the small one is no madd letter of its own (`FROM_HAMZAH`).
fn on_seat(seat: Letter, letter: Letter, v: Option<Vowel>) -> Cluster {
    if seat == letter {
        return vec![Seg { vowel: v, ..Seg::letter(letter.char()) }];
    }
    let small = match letter {
        Letter::Alif => Small::Alif,
        Letter::Waw => Small::HighWaw,
        Letter::Ya => Small::HighYa,
    };
    let seat = if seat == Letter::Ya { 'ى' } else { seat.char() };
    let tags = if v.is_some() { tag::FROM_HAMZAH } else { Tags::NONE };
    vec![Seg { vowel: v, ..Seg::letter(seat) }, Seg { tags, ..Seg::small(small) }]
}

/// The letter of the rasm the hamzah is written on.
fn seat(h: &[Seg]) -> Option<Letter> {
    let x = &h[0];
    x.rasm.and_then(Letter::of).filter(|_| x.hamzah.is_some() && !x.tatweel && !x.wasl)
}

/// The hamzah read as `letter`. With no seat, a small letter is in its place: over a kashida where the hamzah stood on one;
/// where it stood on the line, a small alif standing free (a kashida would join the next letter as a false tooth), or the
/// small wāw or yāʾ with a base of its own.
fn read_as(h: &[Seg], letter: Letter, v: Option<Vowel>) -> Cluster {
    if let Some(s) = seat(h) {
        return on_seat(s, letter, v);
    }
    let kashida = h[0].tatweel;
    let small = match (letter, kashida) {
        (Letter::Alif, _) => Small::Alif,
        (Letter::Waw, true) => Small::HighWaw,
        (Letter::Ya, true) => Small::HighYa,
        (Letter::Waw, false) => Small::Waw,
        (Letter::Ya, false) => Small::Ya,
    };
    vec![Seg { tatweel: kashida, vowel: v, ..Seg::small(small) }]
}

/// The hamzah's seat where the stop reads no letter there (naql, idghām, an alif after an alif): a wāw or yāʾ with the round zero of a letter
/// written and not read, an alif bare (`SEAT`, as a naql in waṣl leaves it: no madd letter, but for the alif of أٓ, which is
/// read); nothing where it has none.
fn unread(h: &[Seg]) -> Vec<Cluster> {
    let silent = |s: Letter| Some(Silent::Always).filter(|_| s != Letter::Alif);
    let tags = |s: Letter| if s == Letter::Alif && !h[0].madd { tag::SEAT } else { Tags::NONE };
    seat(h).map(|s| vec![Seg { silent: silent(s), tags: tags(s), ..Seg::letter(s.char()) }]).into_iter().collect()
}

/// Al-Jaʿbarī's rule (muradi 125): where a class has no rasmī derivation the rasm agrees with the qiyās, and every
/// derivation is both madhhabs'.
fn settle(mut ds: Vec<Derivation>) -> Vec<Derivation> {
    if ds.iter().all(|d| d.madhhab != Rasmi) {
        ds.iter_mut().for_each(|d| d.madhhab = Both);
    }
    ds
}

/// The word's first hamzah after the sākin of the word before: its taḥqīq, with the sakt on that sākin or without it as in
/// waṣl (Khalaf's two ways, wafi 106-107: another site's value), or its naql onto the sākin. The naql writes the word
/// without its hamzah: the alif after it, or an alif with the hamzah's vowel (the vowel the sākin takes in the word before
/// is not written here).
fn initial(h: &[Seg]) -> Vec<Derivation> {
    let alif = Seg { vowel: h.iter().find_map(|s| s.vowel), ..Seg::letter('ا') };
    let of = |takhfif, old, rep| Derivation {
        old: Some(old),
        cite: "wafi 105-107; budur 21; muradi 72-73",
        initial: true,
        ..Derivation::new(takhfif, Both, rep)
    };
    vec![of(Tahqiq, "", vec![]), of(Naql, "naql", vec![vec![alif]])]
}

/// A hamzah in its word.
struct At<'a> {
    cls: &'a [Cluster],
    k: usize,
    hz: &'a Hamzah,
    /// Its cluster, a fatḥ tanwīn turned into the fatḥah before the alif of the stop.
    h: Cluster,
    /// The cluster before it, and the one after.
    p: &'a Cluster,
    nxt: Option<&'a Cluster>,
    /// The alif a fatḥ tanwīn becomes at the stop, where the word has none written.
    add: Vec<Cluster>,
    is_final: bool,
    opts: Options,
}

impl<'a> At<'a> {
    fn new(cls: &'a [Cluster], hz: &'a Hamzah, opts: Options) -> At<'a> {
        let (k, nxt) = (hz.cl, cls.get(hz.cl + 1));
        let mut h = cls[k].clone();
        let mut add = vec![];
        if hz.tanwin_fath {
            h = vec![Seg { vowel: Some(A), tanwin: None, ..h[0] }];
            if !nxt.is_some_and(|n| plain(n, 'ا')) {
                add.push(vec![Seg::letter('ا')]);
            }
        }
        At { cls, k, hz, h, p: &cls[k - 1], nxt, add, is_final: hz.position == Position::Final, opts }
    }

    /// The hamzah read as `letter`, after the cluster `p`.
    fn letter(&self, p: &[Seg], letter: Letter, v: Option<Vowel>) -> Vec<Cluster> {
        vec![p.to_vec(), read_as(&self.h, letter, v)]
    }
    /// The same, with the alif of a fatḥ tanwīn.
    fn letter_add(&self, p: &[Seg], letter: Letter, v: Option<Vowel>) -> Vec<Cluster> {
        [self.letter(p, letter, v), self.add.clone()].concat()
    }
    /// The hamzah eased, after the cluster `p`.
    fn eased(&self, p: Cluster, shown: Option<Vowel>) -> Vec<Cluster> {
        [vec![p, tashil(self.hz.seat, shown, self.hz.vowel)], self.add.clone()].concat()
    }
    /// A wāw or yāʾ seat.
    fn wy_seat(&self) -> Option<Letter> {
        self.hz.seat.filter(|s| *s != Letter::Alif)
    }
    /// The letter the rasm writes a final hamzah as: the wāw or yāʾ it is on, or the yāʾ after its alif, written and not
    /// read in waṣl (6:34:21: budur 101).
    fn image(&self) -> Option<Letter> {
        self.wy_seat().or(self.nxt.filter(|n| self.is_final && plain(n, 'ي')).map(|_| Letter::Ya))
    }
    /// The word's end read as that letter: on the hamzah's seat, or on the yāʾ after it, the alif then unread.
    fn on_image(&self, image: Letter, v: Option<Vowel>) -> Vec<Cluster> {
        match self.nxt.filter(|_| self.hz.seat == Some(Letter::Alif)) {
            Some(_) => {
                let alif = Seg { silent: Some(Silent::Always), ..Seg::letter('ا') };
                vec![self.p.clone(), vec![alif], vec![Seg { vowel: v, ..Seg::letter(image.char()) }]]
            }
            None => self.letter(self.p, image, v),
        }
    }
    /// The rawm its vowel allows.
    fn rawm(&self) -> bool {
        self.is_final && matches!(self.hz.vowel, Some(U | I))
    }
    /// A madd wāw after a ḍamm hamzah with no image, which the second of two rasm hypotheses reads as its image (muradi 205,
    /// 231).
    fn waw_image(&self) -> bool {
        let madd_waw = |n: &Cluster| plain(n, 'و') && vowel(n).is_none();
        self.opts.next_letter_image
            && self.hz.position == Position::Mid
            && self.hz.seat.is_none()
            && self.hz.vowel == Some(U)
            && self.nxt.is_some_and(madd_waw)
    }

    /// A final hamzah after an alif.
    fn final_after_alif(&self) -> Vec<Derivation> {
        let (pa, pq) = (with_madd(self.p), no_madd(self.p));
        // the two alifs are read as one, the one before, with its length (muradi 94, 221): the wāw or yāʾ seat is kept, written
        // and not read (docs/decisions.md, "Stop forms keep the rasm")
        let kept = self.wy_seat().map_or(vec![], |_| unread(&self.h));
        let rep = |p: &Cluster| -> Vec<Cluster> { [p.clone()].into_iter().chain(kept.clone()).collect() };
        let (fa, fq) = (rep(&pa), rep(&pq));
        // qiyās: ibdāl into an alif, with the three lengths of two alifs meeting (muradi 94); tas-hīl with rawm, madd or
        // qaṣr (muradi 221)
        let ibdal = |length, rep: &Vec<Cluster>| Derivation {
            mode: Some(Iskan),
            length: Some(length),
            letter: Some(Letter::Alif),
            cite: "muradi 94; wafi 114-115",
            ..Derivation::new(Ibdal, Qiyasi, rep.clone())
        };
        let mut out = vec![
            Derivation { old: Some("ibdal_madd"), ..ibdal(Madd, &fa) },
            Derivation { old: Some("ibdal_tawassut"), cite: "wafi 115; muradi 94, 221", ..ibdal(Tawassut, &fa) },
            Derivation { old: Some("ibdal_qasr"), ..ibdal(Qasr, &fq) },
        ];
        let v = self.hz.vowel;
        if self.rawm() {
            for (length, p, old) in [(Madd, &pa, "tashil_rawm_madd"), (Qasr, &pq, "tashil_rawm_qasr")] {
                out.push(Derivation {
                    mode: Some(Rawm),
                    length: Some(length),
                    old: Some(old),
                    cite: "muradi 221",
                    ..Derivation::new(Tashil, Qiyasi, vec![p.clone(), tashil(self.hz.seat, v, None)])
                });
            }
        }
        let image = match (self.h[0].rasm, self.h[0].hamzah) {
            (Some('و'), Some(Head::Above)) => Letter::Waw,
            (Some('ي'), Some(Head::Below)) => Letter::Ya,
            _ => {
                // rasm: the hamzah has no image, so ḥadhf; the alif keeps the madd or the qaṣr, as the ibdāl
                // writes them (muradi 225)
                for (length, rep, new) in [
                    (Madd, fa, "hadhf (merges with ibdal_madd): muradi 225"),
                    (Qasr, fq, "hadhf (merges with ibdal_qasr): muradi 225"),
                ] {
                    out.push(Derivation {
                        mode: Some(Iskan),
                        length: Some(length),
                        new: Some(new),
                        cite: "muradi 225",
                        ..Derivation::new(Hadhf, Rasmi, rep)
                    });
                }
                return out;
            }
        };
        // rasm: the hamzah read as the letter it is written on (muradi 221-222 for the wāw, 224 for the yāʾ), with its stop
        // modes and their lengths
        for &mode in Mode::of(v.filter(|v| *v != A)) {
            let shown = match mode {
                Iskan => None,
                Rawm => v,
                Ishmam => Some(U),
            };
            let extra = (self.opts.extra_length && mode != Rawm).then_some(MaddSakin);
            for length in mode.lengths().iter().copied().chain(extra) {
                let (old, new) = match (mode, length) {
                    (Iskan, Madd) => (Some("rasm_madd"), None),
                    (Iskan, Tawassut) => (Some("rasm_tawassut"), None),
                    (Iskan, Qasr) => (Some("rasm_qasr"), None),
                    (Rawm, Qasr) => (Some("rasm_rawm_qasr"), None),
                    (Ishmam, Madd) => (Some("rasm_ishmam_madd"), None),
                    (Ishmam, Tawassut) => (Some("rasm_ishmam_tawassut"), None),
                    (Ishmam, Qasr) => (Some("rasm_ishmam_qasr"), None),
                    (_, MaddSakin) => (None, Some("madd_sakin: muradi 222, 224 (option)")),
                    (Rawm, Madd | Tawassut) => (None, Some("rawm with madd: muradi 222")),
                };
                out.push(Derivation {
                    mode: Some(mode),
                    length: Some(length),
                    letter: Some(image),
                    old,
                    new,
                    cite: "muradi 221-224",
                    ..Derivation::new(Ibdal, Rasmi, self.letter(if length == Qasr { &pq } else { &pa }, image, shown))
                });
            }
        }
        out
    }

    /// A sākin hamzah, or a final one, after the vowel `pv`: the ibdāl into its madd letter.
    fn sakin_after_vowel(&self, pv: Vowel) -> Vec<Derivation> {
        let (h, p, v, lt) = (&self.h, self.p, self.hz.vowel, Letter::of_vowel(pv));
        // a hamzah with no seat after a letter that has its small alif already: the two alifs meet, and one is written (as the
        // ibdāl in waṣl, `act_ibdal_sakin`)
        let meets = lt == Letter::Alif && seat(h).is_none() && p.iter().any(|s| s.small == Some(Small::Alif));
        let made = if meets { vec![p.clone()] } else { self.letter(p, lt, None) };
        let ibdal = Derivation {
            mode: self.is_final.then_some(Iskan),
            letter: Some(lt),
            old: Some("ibdal"),
            cite: "muradi 79-80; wafi 110-112",
            ..Derivation::new(Ibdal, Both, made.clone())
        };
        let mut out = vec![ibdal];
        if let Some(n) = self.nxt.filter(|n| !self.is_final && pv == I && n[0].rasm == Some('ه') && vowel(n) == Some(U)) {
            // the hāʾ of the pronoun after the yāʾ of the ibdāl: its ḍammah kept, first, as it is read in waṣl, or a kasrah
            // for the yāʾ; both sound (wafi 118; ghayth-1 38 ranks the ḍammah)
            let mut ha = n.clone();
            ha[0].vowel = Some(I);
            out.push(Derivation {
                letter: Some(lt),
                old: Some("ibdal_kasr_ha"),
                cite: "wafi 118",
                vowel: Some(I),
                eat: 1,
                ..Derivation::new(Ibdal, Both, [made, vec![ha]].concat())
            });
        }
        if self.rawm() {
            out.push(Derivation {
                mode: Some(Rawm),
                old: Some("tashil_rawm"),
                cite: "wafi 126; muradi 192",
                ..Derivation::new(Tashil, Qiyasi, vec![p.clone(), tashil(self.hz.seat, v, None)])
            });
        }
        if let Some(image) = self.image().filter(|_| self.rawm()) {
            // the rasm: the wāw or yāʾ it is written on, with every ending its vowel allows, as it is no madd letter of an
            // ibdāl (al-Shāṭibiyyah 250; budur 22, 88, 142, 214, 222; muradi 192). With sukūn it is the ibdāl's own letter
            // where the vowel before is that letter's: one way with it (budur 22, 88, 214)
            for &mode in Mode::of(v) {
                let (old, shown) = match mode {
                    Iskan => ("rasm", None),
                    Rawm => ("rasm_rawm", v),
                    Ishmam => ("rasm_ishmam", v),
                };
                let one = mode == Iskan && image == lt;
                out.push(Derivation {
                    mode: Some(mode),
                    letter: Some(image),
                    old: Some(old).filter(|_| !one),
                    new: one.then_some("the rasm's letter with sukūn (merges with ibdal): budur 22, 88, 214"),
                    cite: "budur 22, 88, 142, 214, 222; muradi 192",
                    eat: (self.hz.seat == Some(Letter::Alif)) as usize,
                    ..Derivation::new(Ibdal, Rasmi, self.on_image(image, shown))
                });
            }
        }
        if self.is_final && v.is_none() && self.opts.tahqiq_sakin {
            out.push(Derivation {
                mode: Some(Iskan),
                new: Some("taḥqīq of a final hamzah sākin in the word: muradi 187 (option tahqiq_sakin)"),
                cite: "muradi 187",
                ..Derivation::new(Tahqiq, Both, vec![])
            });
        }
        // a vowelled wāw or yāʾ after it
        let voweled = |n: &&Cluster| !self.is_final && (plain(n, 'و') || plain(n, 'ي')) && vowel(n).is_some();
        let Some(n) = self.nxt.filter(voweled) else { return out };
        let next = if plain(n, 'و') { Letter::Waw } else { Letter::Ya };
        if lt == next || lt == Letter::Waw {
            // the letter of the ibdāl merged into the same letter after it (muradi 117, 185; wafi 117); the wāw turned yāʾ
            // and merged into a yāʾ after it (wafi 117; muradi 118-119, 186 put it outside the qaṣīd)
            out.push(Derivation {
                letter: Some(next),
                old: Some("idgham"),
                cite: if lt == next {
                    "muradi 117, 185-186; wafi 117"
                } else {
                    "wafi 117; muradi 118-119, 186 (outside the qaṣīd)"
                },
                eat: 1,
                ..Derivation::new(Idgham, Qiyasi, [vec![p.clone()], unread(h), vec![with_shadda(n.clone())]].concat())
            });
        }
        if self.hz.seat.is_none() {
            // with no image in the rasm, its letter left out beside the other: ḥadhf (muradi 185-186: from the qaṣīd)
            out.push(Derivation {
                new: Some("ḥadhf of a sākin hamzah with no image: muradi 185-186"),
                cite: "muradi 185-186",
                ..Derivation::new(Hadhf, Rasmi, vec![p.clone()])
            });
        }
        out
    }

    /// A medial hamzah after an alif: tas-hīl with madd or qaṣr (wafi 114; muradi 204-205).
    fn after_alif(&self) -> Vec<Derivation> {
        let ways = [(Madd, with_madd(self.p), "tashil_madd"), (Qasr, no_madd(self.p), "tashil_qasr")];
        let mut out = vec![];
        for (length, p, old) in &ways {
            out.push(Derivation {
                length: Some(*length),
                old: Some(*old),
                cite: "wafi 114; muradi 205",
                ..Derivation::new(Tashil, Qiyasi, self.eased(p.clone(), None))
            });
        }
        let mut rasm = |letter, v, new, cite| {
            for (length, p, _) in &ways {
                out.push(Derivation {
                    length: Some(*length),
                    letter: Some(letter),
                    new: Some(new),
                    cite,
                    ..Derivation::new(Ibdal, Rasmi, self.letter(p, letter, v))
                });
            }
        };
        if let Some(seat) = self.wy_seat().filter(|_| !self.hz.tanwin_fath && self.opts.rasm_letter) {
            let new = "the rasm letter of a medial hamzah after an alif: muradi 206, 208, 225 (option rasm_letter)";
            rasm(seat, self.hz.vowel, new, "muradi 206, 208, 225");
        }
        if self.waw_image() {
            rasm(Letter::Waw, Some(U), WAW_IMAGE, "muradi 205");
        }
        out
    }

    /// A hamzah after a sākin: naql (and ḥadhf, which sounds the same); after a wāw or yāʾ also ibdāl and idghām (wafi
    /// 112-113, 115, 125; muradi 194-195, 199, 203-204).
    fn after_sakin(&self, t: &super::Table) -> Res<Vec<Derivation>> {
        let (h, p, v) = (&self.h, self.p, self.hz.vowel);
        let tail: Cluster = h[1..].iter().filter(|s| s.small == Some(Small::Alif)).copied().collect();
        let rep = |c: Cluster| [vec![[c, tail.clone()].concat()], unread(h), self.add.clone()].concat();
        let wy = matches!(p[0].rasm, Some('و' | 'ي')) && p[0].hamzah.is_none() && p[0].small.is_none();
        // a madd letter before a final hamzah has, with naql and iskān or ishmām, its madd or its qaṣr, as a madd letter
        // before a changed hamzah (muradi 198-199; the qaṣīd's rule, wafi 114)
        let pv = self.k.checked_sub(2).and_then(|i| vowel(&self.cls[i]));
        let madd = self.is_final && wy && madd_pair(p[0].rasm, pv);
        let modes: Vec<Option<Mode>> =
            if self.is_final { Mode::of(v).iter().copied().map(Some).collect() } else { vec![None] };
        let mut out = vec![];
        for mode in modes {
            let shown = v.filter(|_| matches!(mode, None | Some(Rawm)));
            let (naql, idgham) = match mode {
                None | Some(Iskan) => (Some("naql"), Some("idgham")),
                Some(Rawm) => (Some("naql_rawm"), Some("idgham_rawm")),
                Some(Ishmam) => (Some("naql_ishmam"), Some("idgham_ishmam")),
            };
            let of_naql = Derivation {
                mode,
                cite: "muradi 194-195, 198-199; wafi 112-113",
                ..Derivation::new(Naql, Qiyasi, rep(bare(p, shown)))
            };
            let with_length = madd && mode != Some(Rawm);
            out.push(Derivation {
                length: with_length.then_some(Qasr),
                old: naql,
                ..of_naql.clone()
            });
            if with_length {
                let mut rep = of_naql.rep.clone();
                rep[0] = with_madd(&rep[0]);
                let new = Some("madd of the madd letter with naql: muradi 198-199");
                out.push(Derivation { length: Some(Madd), new, rep, ..of_naql });
            }
            if wy {
                out.push(Derivation {
                    mode,
                    letter: p[0].rasm.and_then(Letter::of),
                    old: idgham,
                    cite: "muradi 199, 203-204; wafi 115, 125",
                    ..Derivation::new(Idgham, Qiyasi, rep(with_shadda(bare(p, shown))))
                });
            }
        }
        if wy && madd_before(self.cls, self.k) && t.madd_zaid(self.cls)? {
            // after a zāʾid wāw or yāʾ the idghām alone (wafi 115, 125; budur 50, 101, 105, 145; the naql muradi 100 reports as
            // weak is not offered: the maintainer, 2026-12-28)
            out.retain(|d| d.takhfif == Idgham);
        }
        if let Some(seat) = self.wy_seat().filter(|_| !self.is_final) {
            // the rasm: the hamzah read as the letter it is written on (muradi 195-196, the nāẓim's choice; 202). On the wāw
            // it is a stated wajh of both words, so it has a label (wafi 204-205; budur 349)
            let (old, new, cite) = if seat == Letter::Waw {
                (Some("ibdal_waw"), None, "wafi 204-205; budur 349; muradi 195-196")
            } else {
                (None, Some("the rasm letter of a hamzah after a sākin: muradi 195-196, 202"), "muradi 195-196, 202")
            };
            let rep = self.letter_add(p, seat, v);
            out.push(Derivation { letter: Some(seat), old, new, cite, ..Derivation::new(Ibdal, Rasmi, rep) });
        }
        let alif = self.k.checked_sub(2).map(|i| &self.cls[i]).filter(|c| c[0].has(tag::WASL_ISTIFHAM) && !c[0].tashil);
        if let Some(alif) = alif {
            // the alif of hamzat al-waṣl before the lām: its madd is for a sākin, and the lām is no longer one (budur 146)
            let rep = [vec![no_madd(alif)], rep(bare(p, v))].concat();
            out.push(Derivation {
                length: Some(Qasr),
                old: Some("naql_qasr"),
                cite: "budur 146",
                back: 1,
                ..Derivation::new(Naql, Qiyasi, rep)
            });
        }
        if self.cls[0][0].has(tag::WAQF_ALIF) {
            // the words some muṣḥafs write with an alif: the hamzah read as it (budur 244, 255, 308). The naql's own alif,
            // where this rasm writes it, is then marked as not read
            for alif in out.iter_mut().flat_map(|d| d.rep.iter_mut().skip(1)).filter(|c| plain(c, 'ا')) {
                alif[0].silent = Some(Silent::Always);
            }
            let rep = self.letter(&bare(p, Some(A)), Letter::Alif, None);
            out.push(Derivation {
                letter: Some(Letter::Alif),
                old: Some("ibdal_alif"),
                cite: "budur 244, 255, 308",
                ..Derivation::new(Ibdal, Rasmi, rep)
            });
        }
        Ok(out)
    }

    /// A medial vowelled hamzah after a vowel (muradi 102-103; wafi 116, 120-121).
    fn after_vowel(&self) -> Vec<Derivation> {
        let (p, v, pv) = (self.p, self.hz.vowel, self.hz.pv);
        let ibdal = |madhhab, letter, old, cite, rep| Derivation {
            letter: Some(letter),
            old: Some(old),
            cite,
            ..Derivation::new(Ibdal, madhhab, rep)
        };
        match (v, pv) {
            (Some(A), Some(I)) => {
                let rep = self.letter_add(p, Letter::Ya, v);
                return vec![ibdal(Both, Letter::Ya, "ibdal_ya", "wafi 116; muradi 103", rep)];
            }
            (Some(A), Some(U)) => {
                let rep = self.letter_add(p, Letter::Waw, v);
                return vec![ibdal(Both, Letter::Waw, "ibdal_waw", "wafi 116; muradi 103", rep)];
            }
            _ => {}
        }
        let no_seat = self.hz.seat.is_none();
        let (damm_kasr, kasr_kasr) = ((v, pv) == (Some(U), Some(I)), (v, pv) == (Some(I), Some(I)));
        let kasr_damm = (v, pv) == (Some(I), Some(U));
        let mut out = vec![Derivation {
            old: Some("tashil"),
            cite: "wafi 116",
            trail: true,
            ..Derivation::new(
                Tashil,
                if no_seat && (damm_kasr || kasr_kasr) { Qiyasi } else { Both },
                self.eased(p.clone(), None),
            )
        }];
        let hadhf = |v, cite| Derivation { cite, ..Derivation::new(Hadhf, Rasmi, vec![bare(p, Some(v))]) };
        if damm_kasr {
            let rep = self.letter(p, Letter::Ya, v);
            out.push(ibdal(Qiyasi, Letter::Ya, "ibdal_ya", "wafi 120 (al-Akhfash); muradi 230", rep));
            if no_seat {
                out.push(Derivation { old: Some("hadhf"), ..hadhf(U, "wafi 121; muradi 230") });
                if self.opts.hadhf_kasr {
                    out.push(Derivation {
                        new: Some("ḥadhf keeping the kasrah: wafi 121; muradi 231 (option hadhf_kasr)"),
                        vowel: Some(I),
                        arid: false,
                        ..hadhf(I, "wafi 121; muradi 231")
                    });
                }
            }
        }
        if kasr_kasr && no_seat && self.nxt.is_some_and(|n| plain(n, 'ي')) {
            out.push(Derivation { old: Some("hadhf"), ..hadhf(I, "budur 34; wafi 121") });
        }
        if v == Some(U) && matches!(pv, Some(A | U)) && no_seat && self.nxt.is_some_and(|n| plain(n, 'و') && vowel(n).is_none()) {
            // no image in the rasm before the wāw: its letter left out, the letter before it as it was (budur 47, 53, 72, 89,
            // 134, 141, 152, 170, 186, 188, 220, 222, 255, 285, 300, 317, 326, 331); after a fatḥah the wāw is no madd letter
            // then, and has its sukūn
            out.extend(pv.zip(self.nxt).map(|(pv, n)| {
                let mut d = Derivation { old: Some("hadhf"), ..hadhf(pv, "budur 47, 53, 72, 300") };
                if pv == A {
                    d.rep.push(with_sukun(n.clone()));
                    d.eat = 1;
                }
                d
            }));
        }
        if kasr_damm {
            let rep = self.letter(p, Letter::Waw, v);
            out.push(ibdal(Qiyasi, Letter::Waw, "ibdal_waw", "wafi 120 (al-Akhfash)", rep));
        }
        if (damm_kasr || kasr_damm) && self.opts.akhfash_tashil {
            let new = "tas-hīl toward the letter of the vowel before: wafi 120-121; muradi 230, 232 (option akhfash_tashil)";
            out.push(Derivation {
                letter: pv.map(Letter::of_vowel),
                new: Some(new),
                cite: "wafi 120-121; muradi 230",
                ..Derivation::new(Tashil, Qiyasi, self.eased(p.clone(), pv))
            });
        }
        if self.waw_image() {
            out.push(Derivation {
                letter: Some(Letter::Waw),
                new: Some(WAW_IMAGE),
                cite: "muradi 231",
                ..Derivation::new(Ibdal, Rasmi, self.letter(p, Letter::Waw, Some(U)))
            });
        }
        if let Some(seat) = self.wy_seat().filter(|_| v.is_some() && pv.is_some() && self.opts.rasm_letter) {
            // the rasm: the hamzah read as the letter it is written on, where no derivation above writes that letter
            // (al-Jaʿbarī's rule, muradi 125; muradi 232)
            let rep = self.letter_add(p, seat, v);
            if out.iter().all(|d| d.rep != rep) {
                out.push(Derivation {
                    letter: Some(seat),
                    new: Some("the rasm letter of a medial hamzah after a vowel: muradi 125, 232 (option rasm_letter)"),
                    cite: "muradi 125, 232",
                    ..Derivation::new(Ibdal, Rasmi, rep)
                });
            }
        }
        out
    }
}

const WAW_IMAGE: &str = "the wāw after the hamzah as its image: muradi 205, 231 (option next_letter_image)";

impl Stop<'_> {
    /// The derivations of one hamzah of the word (`spots`), in the order they are offered.
    pub fn derive(&self, w: &[Seg], hz: &Hamzah, opts: Options) -> Res<Vec<Derivation>> {
        let cls = clusters(w);
        if hz.position == Position::Initial {
            return Ok(initial(&cls[hz.cl]));
        }
        let at = At::new(&cls, hz, opts);
        // made medial by a zāʾid letter, a vowelled hamzah has its taḥqīq beside the takhfīf of its class; a sākin one is changed
        // to a madd letter alone (budur 24, 57, 104, 119, 136, 190; the taḥqīq of wafi 123 and muradi 155, 159-160 is not
        // offered: the maintainer, 2026-12-28)
        let tahqiq = |cite| Derivation { old: Some("tahqiq"), cite, ..Derivation::new(Tahqiq, Both, vec![]) };
        let mut out = self.takhfif(&at)?;
        if !hz.zaid || (hz.vowel.is_none() && hz.before != Before::Sakin) {
            return Ok(out);
        }
        if hz.before == Before::Sakin {
            out.insert(0, tahqiq("wafi 122-123; muradi 72")); // after the lām of the article: the taḥqīq first
        } else {
            // by the reader's order, the hamzah of istifhām one of the letters (wafi 122-123 with n. 1; muradi 143-156, 159-160;
            // budur 20, 24, 72)
            let first = self.order == ZaidOrder::TahqiqFirst && !idh(&cls, hz.cl);
            out.insert(if first { 0 } else { out.len() }, tahqiq(if hz.istifham { "wafi 122-123; muradi 232" } else { "wafi 122-123; muradi 143-145, 159" }));
        }
        Ok(out)
    }

    fn takhfif(&self, at: &At) -> Res<Vec<Derivation>> {
        let hz = at.hz;
        let sakin = hz.vowel.is_none() || at.is_final;
        Ok(settle(match (hz.before, hz.pv) {
            (Before::Alif, _) if at.is_final => at.final_after_alif(),
            (_, Some(pv)) if sakin => at.sakin_after_vowel(pv),
            (Before::Alif, _) => at.after_alif(),
            (Before::Sakin, _) => at.after_sakin(self.table)?,
            _ => at.after_vowel(),
        }))
    }
}
