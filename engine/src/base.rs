//! Base words (docs/usul-model.md §5.1): each spine word's segments with Ḥafṣ's uṣūl un-applied for three families, and
//! the tags the rules need.
//!
//! Un-applied: the madd sign on a letter (one on a hamzah, أٓ, stays: it writes the alif after the hamzah, the same for
//! every reader, not a length); the ṣilah letter after a word-final pronoun hāʾ; at a yāʾ al-iḍāfah, the yāʾ's vowel,
//! sukūn and madd sign, and where Ḥafṣ drops it (his word ends in the kasrah) a neutral yāʾ is added, so that dropping is
//! a value like the others. No boundary sign. Everything else of Ḥafṣ's text stays as the spine writes it.
//!
//! A tag is a fact about a letter, never about a rāwī: from a listed place (`data/statements/tags.yaml`, `Data::placed`),
//! from the word's own letters (`patterns`), or from its place in the spine.
use crate::data::{Data, Res};
use crate::decode::decode;
use crate::patterns::{self as P, Imala, Radical};
use crate::seg::*;
use crate::slot::Slot;
use crate::sound::{self, final_nun, is, neutral_nun};
use crate::text::{self as T, Cl, letters, plain};
use crate::write::starts;

const RAS_AY: Tags = Tags(
    tag::RAS_AY_BASRI.0
        | tag::RAS_AY_DIMASHQI.0
        | tag::RAS_AY_HIMSI.0
        | tag::RAS_AY_KUFI.0
        | tag::RAS_AY_MADANI1.0
        | tag::RAS_AY_MADANI2.0
        | tag::RAS_AY_MAKKI.0,
);

/// A sūrah's opening letters: an āyah's first word with no vowel.
fn is_fawatih(slot: Slot, cls: &[Cl]) -> bool {
    slot.word() == 1 && !cls.iter().any(|c| c.vowel() || c.any(&[T::SUKUN, T::ZERO, T::SHADDA, T::DAGGER]))
}

/// What the parts of a base word are read from: the text, its clusters, and each cluster's first segment.
struct Text<'a> {
    d: &'a Data,
    slot: Slot,
    placed: Tags,
    w: &'a str,
    cls: Vec<Cl>,
    start: Vec<usize>,
    fawatih: bool,
}

/// The base word of a text at a slot.
pub fn make(d: &Data, slot: Slot, text: &str) -> Res<Vec<Seg>> {
    from_decoded(d, slot, text, decode(text)?.segs)
}

fn from_decoded(d: &Data, slot: Slot, w: &str, mut segs: Vec<Seg>) -> Res<Vec<Seg>> {
    let cls = letters(w);
    let start = starts(&segs);
    if start.len() != cls.len() {
        return Err(format!("{slot} {w:?}: {} segment clusters, {} text clusters", start.len(), cls.len()));
    }
    if segs.is_empty() {
        return Ok(segs);
    }
    let fawatih = is_fawatih(slot, &cls);
    let t = Text { d, slot, placed: d.placed(slot), w, cls, start, fawatih };
    t.imala(&mut segs)?;
    t.ha_tanith(&mut segs);
    t.hamz(&mut segs);
    t.idgham(&mut segs);
    t.shape(&mut segs);
    t.iltiqa(&mut segs);
    t.madd_keys(&mut segs);
    if let Some(j) = t.inner_munfasil(&segs)? {
        segs[j].tags |= tag::INNER_MUNFASIL;
    }
    // an idkhāl a farsh text writes: its alif is no muttaṣil's
    if segs.len() > 2
        && segs[0].hamzah.is_some()
        && segs[0].vowel.is_some()
        && segs[1].small == Some(Small::Alif)
        && segs[2].hamzah.is_some()
    {
        segs[1].tags |= tag::IDKHAL;
    }
    // madd: off every letter but a hamzah (أٓ: the alif after it)
    for s in segs.iter_mut().filter(|s| s.madd && s.hamzah.is_none()) {
        s.madd = false;
        if fawatih {
            s.tags |= tag::MADD_HARFI;
        }
    }
    t.silah(&mut segs)?;
    if segs[0].wasl && segs.get(1).is_some_and(|s| is(s, 'ل')) {
        segs[0].tags |= tag::ARTICLE;
    }
    t.mim_jam(&mut segs);
    if let Some(k) = sound::last_lam(&segs) {
        segs[k].tags |= tag::LAM_STOP;
    }
    if t.placed.has(tag::RA_LISTED) {
        segs.iter_mut().filter(|s| is(s, 'ر')).for_each(|s| s.tags |= tag::RA_LISTED);
    }
    if t.placed.has(tag::BADAL_LISTED)
        && let Some(s) = segs.iter_mut().find(|s| s.hamzah.is_some())
    {
        s.tags |= tag::BADAL_LISTED;
    }
    t.ya_idafa(&mut segs);
    if t.placed.has(tag::SURA_END) {
        segs.iter_mut().for_each(|s| s.tags |= tag::SURA_END);
    }
    Ok(segs)
}

/// The cluster that ends the word, and the word with that letter bare, as [`Data::sakin_stems`] has it.
pub fn stem(mut cls: &[Cl]) -> (usize, String) {
    let n = cls.len();
    if n > 1 && matches!(cls[n - 1].b(), T::SMALL_WAW | T::SMALL_YA) && cls[n - 2].b() == 'ه' {
        cls = &cls[..n - 1]; // (a written ṣilah letter is the ṣilah rule's: the hāʾ ends the word)
    }
    let k = cls.len() - 1;
    let mut stem = T::join(&cls[..k]);
    stem.push(cls[k].b());
    (k, stem)
}

/// The hamzah of رأى after its rāʾ.
fn raa_hamzah(cls: &[Cl], ra: Option<usize>) -> Option<usize> {
    let ra = ra?;
    (ra + 1..cls.len()).find(|k| cls[*k].is("ءأ") || cls[*k].has(T::HAMZA_ABOVE))
}

impl Text<'_> {
    /// On the letter that takes the imālah sign, the word's class, and the facts its case needs. The class is read as
    /// with a next word that is not a hamzat waṣl.
    fn imala(&self, segs: &mut [Seg]) -> Res<()> {
        let (cls, w, lx) = (&self.cls[..], self.w, &self.d.lexicon);
        let mut found: Vec<(Imala, bool, Option<usize>)> =
            lx.imala(w, cls).into_iter().map(|(c, at)| (c, at.is_some(), P::imala_target(c, cls, at))).collect();
        let ra = cls.iter().position(|c| c.b() == 'ر');
        let mut hamzah = None;
        if P::raa_ya(w) {
            found.push((Imala::RaaYa, false, ra));
            hamzah = raa_hamzah(cls, ra);
        } else if let Some(pronoun) = P::raa_verb(w, cls) {
            found.push((if pronoun { Imala::RaaVerbPronoun } else { Imala::RaaVerb }, false, ra));
            hamzah = raa_hamzah(cls, ra);
        }
        if self.slot.ayah() == 1 && self.slot.word() == 1 {
            // an opening is the sūrah's first word
            found.extend(lx.fawatih(w).iter().map(|(c, k)| (*c, true, P::imala_target(*c, cls, Some(*k)))));
        }
        // the letter before a final ى after a tanwīn (هُدٗى): imālah at a stop only
        // and before an alif a sākin or a tanwīn drops in waṣl, in the listed words written with one (الأقصا، طغا: wafi 157)
        let n = cls.len();
        let alif = found.is_empty() && cls[n - 1].b() == 'ا' && self.placed.has(tag::IMALA_AT_STOP);
        let stop = (n >= 2 && (alif || (cls[n - 1].b() == 'ى' && cls[n - 2].tanwin())))
            .then(|| (n - 2, if cls[n - 2].b() == 'ر' { tag::IS_YA_RA } else { tag::IS_YA }));
        let listed = self.placed.has(tag::IMALA_LISTED);
        if found.is_empty() && stop.is_none() && !listed {
            return Ok(());
        }
        let bare = T::only_letters(w);
        let taraa = P::taraa(&bare);
        let hafs = match self.slot.is_basmalah() {
            true => self.d.text(Slot::new(1, 1, self.slot.word())),
            false => self.d.text(self.slot),
        };
        let mut facts = Tags(self.placed.0 & (RAS_AY | tag::VERB_YAHYA).0);
        for (is, t) in [
            (lx.never_mumal(hafs.unwrap_or(""), self.slot), tag::NEVER_MUMAL),
            (lx.faala(w), tag::FAALA),
            (bare.ends_with("ها"), tag::HA_END),
            (P::stem(w).chars().rev().nth(1) == Some('ر'), tag::STEM_RA),
            (self.ends_alif(), tag::ALIF_END),
            (taraa, tag::TARAA),
        ] {
            if is {
                facts |= t;
            }
        }
        let mut put = |k: usize, t: Tags| segs[self.start[k]].tags |= t | facts;
        for (class, at, k) in found {
            match k {
                Some(k) => put(k, class.tag(at)),
                None => return Err(format!("{} {w:?}: the imālah {class:?} marks no letter", self.slot)),
            }
        }
        if let Some((k, t)) = stop {
            put(k, t);
        }
        if listed {
            match P::imala_target(Imala::Listed, cls, None) {
                Some(k) => put(k, tag::IM_LISTED),
                None => put(0, tag::IM_LISTED_VOID),
            }
        }
        if taraa {
            // its hamzah at a stop, a key of its own (budur 232: the rāʾ in both states, the hamzah at the stop;
            // al-Kisāʾī the hamzah alone, Warsh fatḥ or taqlīl of the hamzah, wafi 147-148)
            put(cls.iter().position(|c| c.is("ءأ")).expect("the hamzah of تراءا"), tag::IS_LISTED);
        }
        if let Some(k) = hamzah {
            segs[self.start[k]].tags |= tag::IMALA_HAMZA;
        }
        Ok(())
    }

    /// The word ends in an alif or ى (the alif dropped before a sākin in waṣl, wafi 155-156).
    fn ends_alif(&self) -> bool {
        let w = self.w.trim_end_matches(|c: char| matches!(c, '\u{64b}'..='\u{65f}' | '\u{6d6}'..='\u{6ed}'));
        w.strip_suffix(T::DAGGER).unwrap_or(w).ends_with(['ى', 'ا'])
    }

    /// The letter before a final hāʾ al-taʾnīth.
    fn ha_tanith(&self, segs: &mut [Seg]) {
        let open_ta = self.placed.has(tag::HA_TANITH_OPEN);
        if open_ta {
            segs.last_mut().unwrap().tags |= tag::HA_TANITH_OPEN;
        }
        if let Some((t, k)) = self.d.lexicon.ha_tanith(&self.cls, open_ta) {
            segs[self.start[k]].tags |= t;
        }
    }

    fn hamz(&self, segs: &mut [Seg]) {
        if self.fawatih {
            segs.iter_mut().for_each(|s| s.tags |= tag::FAWATIH);
        }
        if let Some(j) = (1..segs.len()).find(|j| segs[*j].hamzah.is_some() && segs[*j].sukun) {
            segs[j].tags |= match P::sakin_hamzah(self.w) {
                Some(Radical::Ayn) => tag::HAMZ_AYN,
                Some(Radical::Lam) => tag::HAMZ_LAM,
                _ => Tags::NONE,
            };
        }
        let (cls, start) = (&self.cls, &self.start);
        if let Some(k) = P::fa_hamzah_after_damm(cls) {
            segs[start[k]].tags |= tag::FA_DAMM;
        }
        // the article's hamzat al-waṣl after the istifhām's hamzah, written as the alif with the madd sign (ءَآلذَّكَرَيۡنِ)
        if cls.len() > 2 && cls[0].b() == 'ء' && cls[1].b() == 'ا' && cls[1].has(T::MADDAH) && cls[2].b() == 'ل' {
            segs[start[1]].tags |= tag::WASL_ISTIFHAM;
        }
        let listed = tag::HAMZ_MUFRAD_LISTED
            | tag::HAMZATAYN_LISTED
            | tag::HAMZATAYN_STOP
            | tag::WAQF_ALIF
            | tag::NAQL_LISTED
            | tag::HADHF_LISTED;
        segs[0].tags |= Tags(self.placed.0 & listed.0);
    }

    /// The idghām's tags, and its ḍabṭ made neutral.
    fn idgham(&self, segs: &mut [Seg]) {
        let (d, slot) = (self.d, self.slot);
        if let Some(j) = final_nun(segs) {
            if !segs[j].sakt && segs[j].alt == 0 {
                segs[j] = neutral_nun(segs[j]);
            }
            segs[j].tags |= Tags(self.placed.0 & tag::BEFORE_BASMALAH.0);
        }
        if sound::among(&segs[0], sound::FULL) && segs[0].shadda && self.after_nun() {
            segs[0].shadda = false;
        }
        if self.placed.has(tag::KABIR_LISTED) {
            segs.iter_mut().for_each(|s| s.tags |= tag::KABIR_LISTED);
        }
        segs[0].tags |= Tags(self.placed.0 & (tag::SAGHIR_LISTED | tag::SAGHIR_PAIR).0);
        let last = segs.last_mut().unwrap();
        if d.saghir_first.contains(&slot) && last.vowel.is_none() && !last.sukun {
            last.sukun = true;
        }
        if d.saghir_second.contains(&slot) {
            segs[0].shadda = false;
        }
        // the spine word opens with a shaddah: no word opens with a doubled letter of its own, so it is the word before's
        // last letter merged into it
        if segs[0].shadda && !segs[0].wasl && d.text(slot).is_some_and(|w| letters(w)[0].has(T::SHADDA)) {
            segs[0].tags |= tag::MERGED_BEFORE;
        }
    }

    /// The spine word at the slot follows, in its āyah, a word ending in a nūn sākinah or tanwīn (no sakt on it, not an
    /// opening letter's name): its first letter's shaddah is that idghām, which the ḍabṭ rule writes. An āyah's first
    /// word has none: a passage may start there, without the word before.
    fn after_nun(&self) -> bool {
        let Some(i) = self.d.at(self.slot).filter(|i| *i > 0) else { return false };
        let (a, w) = (&self.d.spine[i - 1], &self.d.decoded[i - 1]);
        a.slot.same_ayah(self.slot)
            && final_nun(w).is_some_and(|j| !w[j].sakt)
            && !is_fawatih(a.slot, &letters(&a.text))
    }

    fn shape(&self, segs: &mut [Seg]) {
        if self.d.lexicon.ha_yaa(self.w) {
            segs[0].tags |= tag::HA_YAA;
        }
        segs[0].tags |= Tags(self.placed.0 & tag::HA_DROPPED.0);
        if self.placed.has(tag::YA_ZAIDA) {
            let last = segs.last_mut().unwrap();
            last.tags |= tag::YA_ZAIDA;
            if P::small_zaida(self.d.text(self.slot).unwrap_or("")) {
                last.tags |= tag::YA_ZAIDA_HAFS;
            }
        }
    }

    /// The two halves of the meeting of two sākins across words.
    fn iltiqa(&self, segs: &mut [Seg]) {
        if segs[0].wasl && self.d.lexicon.wasl_damm(self.w) {
            segs[0].tags |= tag::WASL_DAMM;
        }
        let (k, stem) = stem(&self.cls);
        let s = &mut segs[self.start[k]];
        if self.d.sakin_stems.contains(&stem) {
            s.tags |= tag::SAKIN_STEM;
        }
        match plain(self.w).as_str() {
            "او" => s.tags |= tag::ILTIQA_AW,
            "قل" => s.tags |= tag::ILTIQA_QUL,
            _ => {}
        }
    }

    /// The two madd keys that change no text: the madd ʿāriḍ of a stop, and the līn letter before a hamzah.
    fn madd_keys(&self, segs: &mut [Seg]) {
        if let Some(k) = P::madd_arid(&self.cls) {
            let (a, b) = (self.start[k], self.start[k + 1]);
            let small = (a..b).find(|j| segs[*j].small == Some(Small::Alif)).filter(|_| self.cls[k].has(T::DAGGER));
            segs[small.unwrap_or(a)].tags |= tag::ARID;
        }
        if let Some(k) = P::lin_hamz(&self.cls) {
            segs[self.start[k]].tags |= tag::LIN;
        }
    }

    /// The small alif of the vocative yāʾ or the hāʾ of tanbīh, joined in writing to a hamzah. The pattern asks for the madd
    /// sign on it, which is the madd rule's own mark: a text written without it (a farsh text: يا أبتَ) is read as if it had
    /// it, so the tag does not depend on the ḍabṭ being un-applied.
    fn inner_munfasil(&self, segs: &[Seg]) -> Res<Option<usize>> {
        let mut k = P::inner_munfasil(&self.cls);
        for at in 0..self.cls.len().min(2) {
            if k.is_none() && !self.cls[at].has(T::MADDAH) {
                let mut c = self.cls.clone();
                c[at].push(T::MADDAH);
                k = P::inner_munfasil(&c).filter(|k| *k == at);
            }
        }
        let Some(k) = k else { return Ok(None) };
        let j = (self.start[k]..segs.len()).find(|j| segs[*j].small == Some(Small::Alif));
        j.map(Some).ok_or_else(|| format!("{} {:?}: no small alif at the inner munfaṣil", self.slot, self.w))
    }

    /// The small letter after a word-final hāʾ comes off, and the pronoun's hāʾ is tagged.
    fn silah(&self, segs: &mut Vec<Seg>) -> Res<()> {
        let listed = self.placed.has(tag::SILAH_LISTED);
        let n = segs.len();
        let last = segs[n - 1];
        if n >= 2
            && matches!(last.small, Some(Small::Waw | Small::Ya))
            && !last.tatweel
            && last.vowel.is_none()
            && is(&segs[n - 2], 'ه')
        {
            segs.pop(); // (the spine writes its ṣilah: a pronoun, whatever the list of root hāʾs says: فِتۡنَتَهُۥ 5:41)
            segs[n - 2].tags |= tag::PRONOUN_HA;
        } else if is(&last, 'ه')
            && (matches!(last.vowel, Some(Vowel::I | Vowel::U)) || listed)
            && last.tanwin.is_none()
            && (listed || !self.d.lexicon.root_ha(self.w))
        {
            segs[n - 1].tags |= tag::PRONOUN_HA;
        }
        if listed {
            // neutral: no sukūn (the rule gives the hāʾ its vowel, or sukūn); Ḥafṣ's vowel stays as the lexical one
            let ha = segs.iter_mut().rfind(|s| is(s, 'ه')).ok_or_else(|| format!("{}: no hāʾ", self.slot))?;
            ha.sukun = false;
            ha.tags |= tag::PRONOUN_HA | tag::SILAH_LISTED;
        }
        Ok(())
    }

    /// The mīm of the plural pronoun.
    fn mim_jam(&self, segs: &mut [Seg]) {
        let [.., p, m] = segs else { return };
        let pronoun = (sound::among(p, "كت") && p.vowel == Some(Vowel::U))
            || (is(p, 'ه') && matches!(p.vowel, Some(Vowel::U | Vowel::I)));
        if is(m, 'م') && m.vowel.is_none() && pronoun && !P::hukm(self.w) {
            m.tags |= tag::MIM_JAM;
        }
    }

    fn ya_idafa(&self, segs: &mut Vec<Seg>) {
        if !self.placed.has(tag::YA_IDAFA) {
            return;
        }
        let last = segs.last_mut().unwrap();
        if is(last, 'ي') && !last.shadda {
            (last.vowel, last.sukun, last.madd) = (None, false, false);
            last.tags |= tag::YA_IDAFA;
        } else if last.vowel == Some(Vowel::I) && !is(last, 'ي') {
            segs.push(Seg { tags: tag::YA_IDAFA | tag::YA_ABSENT, ..Seg::letter('ي') });
        }
    }
}

/// The base words of the spine, in order.
pub fn all(d: &Data) -> Res<Vec<Vec<Seg>>> {
    use rayon::prelude::*;
    (0..d.spine.len())
        .into_par_iter()
        .map(|i| from_decoded(d, d.spine[i].slot, &d.spine[i].text, d.decoded[i].segs.clone()))
        .collect()
}
