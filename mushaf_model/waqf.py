"""The waqf of Ḥamzah and Hishām on the hamzah (docs/usul-model.md §6): a stratum of its own, `f`, after madd (e), on
the stopped word only.

Four steps, as §6 sets them out:

1. **Classify** each hamzah the stop changes from the word's segments (`Hamzah`): its position (mid or final: the book's
   three kinds, initial, medial, final, muradi 72; initial is never changed but where a zāʾid letter makes it medial,
   muradi 72, wafi 122-123, or by its naql onto the sākin ending the word before, read joined: wafi 105-107, muradi
   72-73, `initial_spot`), its own vowel or sukūn, what is before it (an alif, a sākin wāw or yāʾ, another sākin, a
   vowel: the sākin's nine classes, muradi 79, and the mutaḥarrik's after a mutaḥarrik, muradi 102) and its seat in the
   rasm (alif, wāw, yāʾ, none).
2. **Derive**: each class yields `Derivation` records, each a madhhab (qiyāsī «q» by taṣrīf, rasmī «r», or both «b»
   where the rasm and the qiyās agree: muradi 72, al-Jaʿbarī's rule at muradi 125), a takhfīf (ibdāl, tas-hīl, naql,
   idghām, ḥadhf, or taḥqīq where the hamzah is made medial by a zāʾid letter), a stop mode (iskān, rawm, ishmām) and a
   length (of the madd letter beside the hamzah). Which stop modes a final hamzah's result allows is one table
   (`MODES`), not repeated per class. The recurring bundles are named (`BUNDLES`).
3. **Merge** derivations whose segments, stop mode and length come out the same (muradi 199: forms that sound alike are
   one form). `forms` returns the distinct results, each with the derivations behind it.
4. **Combine** the hamzahs of one word by product within one madhhab (al-Murādī's regular way, muradi 225-226: all
   qiyāsī, then all rasmī, the union merged). The mixed product (muradi 226, which he also versifies) is the option
   `mixed`; the fourth length, the madd for the sākin on the qaṣr branch of a rasm letter (muradi 222, left out of his
   poems: muradi 224), is the option `extra_length`. Both are off by default.
5. **Binding** to the waṣl choices (sakt and naql before the hamzah, muradi 224; rawd 287, 394) is the relation
   layer's (§5.5, data/relations/: rows over a derivation's fields, khallad_sakt_al_waqf, khalaf_sakt_mafsul_waqf):
   this module takes the stopped word as the earlier strata left it, and its results name only the stop's own
   derivations; the seam is `Result.derivations` and `Ctx.prv` (read for the class only), never a choice read here.

Which hamzahs a reader changes at a stop (Ḥamzah's: medial and final; Hishām's: final) is a parameter of the reading,
`waqf_hamz` (none / final / all), never a rāwī named here.

What each derivation writes is the old engine's (mushaf_data/waqf.py `_options_`), restated over segments, so that the
stratum gives the old text for every form the old engine offers (`Derivation.old` keeps its label, for the adapter); the
derivations the old engine lacks are marked with `new`, the reason and page (the three faults §6 names: no tawassuṭ, the
madhhab only a label, an unrestricted product across hamzahs).
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field, replace

from .rules import Ctx, Rule, Site, Unsupported, madd_letter
from .segments import Seg

FATHA, DAMMA, KASRA = "a", "u", "i"
VOWEL_LETTER = {FATHA: "ا", DAMMA: "و", KASRA: "ي"}
PREFIXES = set("وفبلكس")        # the zāʾid letters that make a first hamzah medial (wafi 122-123)
SCOPES = ("none", "final", "all")

# step 2's general table: the stop modes a final letter allows by its vowel (rawm for ḍamm and kasr, ishmām for ḍamm:
# muradi 191, 173; wafi 126); a letter with no vowel left (ibdāl into the madd letter of the vowel before, ḥadhf) takes
# iskān only (muradi 189, 194, 199-200)
MODES = {DAMMA: ("iskan", "rawm", "ishmam"), KASRA: ("iskan", "rawm"), FATHA: ("iskan",), None: ("iskan",)}
# the lengths of a madd letter before a changed hamzah: three with iskān and ishmām (muradi 94), two with rawm, which
# takes away the sukūn that tawassuṭ rests on (muradi 207-208, 222)
LENGTHS = {"iskan": ("madd", "tawassut", "qasr"), "ishmam": ("madd", "tawassut", "qasr"), "rawm": ("madd", "qasr"),
           None: ("madd", "qasr")}

# the named bundles of §6 (a class refers to them; the labels of each are the old engine's where it has one)
BUNDLES = {
    "ibdal_alif": "ibdāl after an alif with the three lengths of two alifs meeting (muradi 94)",
    "five": "the three of ibdal_alif and tas-hīl with rawm, madd or qaṣr (muradi 221)",
    "rasm_waw": "a final hamzah on a wāw after an alif read as that wāw: iskān, ishmām and rawm with their lengths "
                "(muradi 221-222; budur 91-92)",
    "rasm_ya": "a final hamzah on a yāʾ after an alif read as that yāʾ: iskān and rawm with their lengths (muradi 224; "
               "budur 209)",
}

# the options: derivations the books give with a reservation, each off by default, one per kind of derivation (never
# per place). `combos`, `forms` and `count` take them as keywords; the adapter's lookup by label or id takes all of them.
OPTIONS = {
    "mixed": "the product across hamzahs not held to one madhhab (muradi 226, his second poem; muradi 225 holds the "
             "first, within one madhhab)",
    "extra_length": "the fourth length, the madd for the sākin on the qaṣr branch of a rasm letter (muradi 222; left "
                    "out of his poems, muradi 224)",
    "tahqiq_sakin": "taḥqīq of a final hamzah sākin in the word itself (binā', jazm): outside the qaṣīd, the choice of "
                    "Ibn Mujāhid and Ibn Ghalbūn; the well-known reading is the ibdāl (muradi 187)",
    "next_letter_image": "the wāw written after a ḍamm hamzah with no image read as its image, the other wāw kept: the "
                         "other of two rasm hypotheses (muradi 205, 231); wafi 119 and 121 give no such rasm form",
    "hadhf_kasr": "the ḥadhf of a ḍamm hamzah after a kasrah keeping the kasrah, which leaves no madd letter for the "
                  "madd of the stop: the qaṣīd calls it fallen (wafi 121; muradi 231)",
    "rasm_letter": "the rasm letter of a medial hamzah after a vowel or an alif, written on a wāw or yāʾ that no other "
                   "derivation gives (al-Jaʿbarī's rule, the rasm wherever it can be read: muradi 125; after a vowel "
                   "muradi 232, after an alif 206, 208, 225): wafi 119 takes the rasm only in the words the "
                   "transmission names, and names words after an alif as not read so",
    "akhfash_tashil": "tas-hīl of a ḍamm hamzah after a kasrah toward the yāʾ, of a kasr hamzah after a ḍammah toward "
                      "the wāw: the qaṣīd calls the report muʿḍal and no imām took it (wafi 120-121; muradi 188, 230, "
                      "232)",
}


@dataclass(frozen=True)
class Hamzah:
    """Step 1: one hamzah the stop changes, classified from the segments."""
    cl: int                 # its cluster in the word (clusters as written: a letter and the small letters drawn on it)
    position: str           # "mid" | "final" | "initial" (the word's first letter after the sākin that ends the word
                            # before, read joined to it: `initial_spot`)
    vowel: str | None       # its own vowel (a fatḥ tanwīn at the end: "a", the hamzah then medial before the alif)
    before: str             # "alif" | "sakin" (a sākin letter) | "a" / "u" / "i" (the vowel of the letter before)
    seat: str | None        # "ا" | "و" | "ي" | None (on the line or a kashida)
    zaid: bool = False      # made medial by a zāʾid letter (و ف ب ل ك س, the article, ها and يا: wafi 122-123), or ـئذ
    tanwin_fath: bool = False
    pv: str | None = None   # the vowel read before it (of the letter a small alif is drawn on, too), None after a sākin
    alif_after: bool = False    # a final alif follows it that the stop reads (رءا، نءا، تراءا): medial on the qiyās
    mid_scope: bool = True      # the reader changes a medial hamzah (waqf_hamz all)
    istifham: bool = False      # made medial by the hamzah of istifhām (wafi 123), not by a letter of _prefix_end

    @property
    def name(self) -> str:
        return f"{self.position}/{self.vowel or 'sakin'}/after_{self.before}/seat_{self.seat or 'none'}" + \
            ("/zaid" if self.zaid else "")


@dataclass(frozen=True)
class Derivation:
    """Step 2: one way to read one hamzah at the stop."""
    takhfif: str            # tahqiq, ibdal, tashil, naql, idgham, hadhf
    madhhab: str            # "q" qiyāsī, "r" rasmī, "b" both (the rasm and the qiyās agree)
    mode: str | None        # the stop mode of a final hamzah's result: iskan, rawm, ishmam (None: a medial hamzah)
    length: str | None      # of the madd letter before it: madd, tawassut, qasr, madd_sakin (None: no madd letter)
    letter: str | None = None   # what an ibdāl or idghām makes of it: ا و ي
    old: str | None = None  # the old engine's label (mushaf_data.waqf), None where it lacks this derivation
    new: str | None = None  # why the old engine lacks it (a §6 fault, with its page)
    cite: str = ""
    rep: tuple = field(default=(), compare=False, repr=False)   # the clusters that replace the hamzah's span
    eat: int = field(default=0, compare=False, repr=False)      # clusters after the hamzah `rep` replaces too (idghām)
    vowel: str | None = None    # the vowel a ḥadhf leaves on the letter before, where it is not the usual one
    arid: bool = True           # False: no madd letter is left for the madd of the stop (muradi 231)
    initial: bool = False       # of a word's first hamzah after the sākin of the word before (`initial_spot`)

    @property
    def id(self) -> str:
        return "/".join(x for x in (self.takhfif, self.letter, self.vowel, self.madhhab, self.mode, self.length) if x)


@dataclass
class Result:
    """Step 3: one distinct result, and every combination of derivations (one per hamzah, first hamzah first) behind
    it."""
    segments: list
    derivations: list = field(default_factory=list)   # [tuple[Derivation, ...]]

    @property
    def labels(self) -> list[str]:
        """The old engine's label of each combination behind it ("+"-joined per hamzah), where it has one."""
        return [lab for c in self.derivations if (lab := label(c)) is not None]


def label(combo) -> str | None:
    """The old engine's label of a combination ("tahqiq" for a word with nothing to change), None if one derivation in
    it is the new model's only."""
    if not combo:
        return "tahqiq"
    if combo[0].initial:
        # (mushaf_data.waqf.forms_initial: the word's own label, behind "naql+" where the first hamzah's vowel moves)
        rest = label(combo[1:])
        if combo[0].old is None or rest is None:
            return None
        return f"{combo[0].old}+{rest}" if combo[0].old else rest
    if any(d.old is None for d in combo):
        return None
    return "+".join(d.old for d in combo)


# --- clusters --------------------------------------------------------------------------------------------------------

def clusters(segs) -> list[list[Seg]]:
    out: list[list[Seg]] = []
    for s in segs:
        if s.attached and out:
            out[-1].append(s)
        else:
            out.append([s])
    return out


def _flat(cls) -> list[Seg]:
    return [s for c in cls for s in c]


def _is_hamzah(c) -> bool:
    """A hamzah not already eased (an eased one is written without its head: the old engine's text has no hamzah)."""
    return c[0].hamzah is not None and not c[0].tashil


def _vowel(c) -> str | None:
    h = c[0]
    if h.hamzah is not None and any(s.madd for s in c) and h.vowel not in (DAMMA, KASRA):
        return FATHA   # ءَا written أٓ
    return next((s.vowel for s in c if s.vowel), None)


def _dagger(c) -> bool:
    return any(s.small == "alif" for s in c)


def _plain(c, rasm: str) -> bool:
    """The cluster's base character is the plain letter (not a hamzah on it, not alif al-waṣl)."""
    h = c[0]
    return h.rasm == rasm and not h.wasl and not h.small and \
        (h.hamzah is None or (h.hamzah == "below" and rasm in "وي"))


def _silent_alif(c) -> bool:
    return any(s.silent == "always" for s in c)


def _last_real(cls) -> int:
    """The last cluster that is read (a final bare alif, a small wāw or yāʾ passed over)."""
    k = len(cls) - 1
    while k > 0 and ((_plain(cls[k], "ا") or cls[k][0].small in ("waw", "ya")) and not _vowel(cls[k])
                     and not any(s.madd for s in cls[k]) and not any(s.shadda for s in cls[k])):
        k -= 1
    return k


def _prefix_end(cls) -> int:
    """The first cluster after the zāʾid prefixes (wafi 123; mushaf_data.waqf._prefix_end), -1 if none."""
    i = 0
    if len(cls) > 2 and cls[0][0].rasm in ("ه", "ي") and _dagger(cls[0]):   # the ها of tanbīh, the يا of the vocative
        return 1
    while i < len(cls) - 1 and cls[i][0].rasm in PREFIXES and not cls[i][0].hamzah and _vowel(cls[i]) \
            and (i == 0 or not any(s.shadda for s in cls[i])):
        i += 1
    if i + 1 < len(cls) and cls[i][0].wasl and _plain(cls[i + 1], "ل") and cls[i + 1][0].sukun:
        i += 2
    elif i and _plain(cls[i], "ل") and cls[i][0].sukun:
        i += 1
    return i if i else -1


def _idh(cls, k: int) -> bool:
    """The hamzah of ـئذ in يومئذ, حينئذ (wafi 122 n. 1)."""
    return k + 1 == len(cls) - 1 and cls[k][0].rasm == "ي" and cls[k][0].hamzah == "above" and cls[k + 1][0].rasm == "ذ"


# --- segment builders (the old engine's replacement clusters) ---------------------------------------------------------

def _with_madd(p):
    if any(s.madd for s in p):
        return list(p)
    return list(p[:-1]) + [p[-1].but(madd=True)]


def _no_madd(p):
    return [s.but(madd=False) if s.madd else s for s in p]


def _undaggered(p):
    """The cluster with its small alif taken off and no madd sign (a small alif left at the end is written in full)."""
    head = p[0].but(small=None, madd=False) if p[0].small == "alif" else p[0].but(madd=False)
    return [head] + [s.but(madd=False) for s in p[1:] if s.small != "alif"]


def _bare(p, vowel=None):
    """The letter of the cluster with no vowel, tanwīn, sukūn or madd (shadda and a small alif kept), then `vowel`."""
    head = p[0].but(vowel=vowel, tanwin=None, sukun=False, madd=False)
    return [head] + [s.but(vowel=None, tanwin=None, madd=False) for s in p[1:]]


def _tashil(alif_seat: bool, v: str | None = None) -> list:
    if alif_seat and not v:
        return [Seg(rasm="ا", hamzah="above", tashil=True)]
    return [Seg(tatweel=True, hamzah="below" if v == KASRA else "above", vowel=v, tashil=True)]


def _letter(rasm: str, vowel: str | None = None) -> list:
    return [Seg(rasm=rasm, vowel=vowel)]


# --- step 1 and 2 ----------------------------------------------------------------------------------------------------

def initial_spot(segs, prev) -> bool:
    """The word opens with a voweled hamzah and the word before it, read joined to it (`prev`, None after a stop),
    ends in the sākin or tanwīn that Warsh's naql takes (mushaf_model.hamz `_sakin_end`, `_opens_with_hamzah`): the
    stop on it has the naql of that hamzah onto the sākin, or its taḥqīq (wafi 105-107; budur 21; muradi 72-73: the
    initial hamzah is not eased but by this naql). Not after the mīm al-jamʿ, onto which neither Warsh nor Ḥamzah moves a
    vowel (wafi 105 n. 1)."""
    from .hamz import _opens_with_hamzah, _sakin_end
    if not prev or not segs or not _opens_with_hamzah(segs):
        return False
    j = _sakin_end(prev)
    return j is not None and "mim_jam" not in prev[j].tags


def spots(segs, scope: str, prev=None) -> list[Hamzah]:
    """Step 1: every hamzah of the word the stop changes under `scope` (all: medial and final; final: the last only);
    with `prev` (the word before, read joined), under `all` also the word's first hamzah after its sākin
    (`initial_spot`)."""
    if scope not in SCOPES:
        raise Unsupported(scope)
    if scope == "none":
        return []
    cls = clusters(segs)
    last = _last_real(cls)
    pre = _prefix_end(cls)
    out = []
    if scope == "all" and initial_spot(segs, prev):
        h = cls[0]
        seat = "ا" if h[0].rasm == "ا" else None
        out.append(Hamzah(0, "initial", _vowel(h), "sakin", seat))
    for k, c in enumerate(cls):
        if k == 0 or not _is_hamzah(c):
            continue
        final = k == last
        if scope == "final" and not final:
            continue
        ist = _istifham(cls, k)
        hz = _classify(cls, k, final, k == pre or _idh(cls, k) or ist)
        out.append(replace(hz, alif_after=final and _alif_after(cls, k), mid_scope=scope == "all", istifham=ist))
    return out


def _istifham(cls, k: int) -> bool:
    """The second of two hamzahs at the word's start, the first with a fatḥah: the hamzah of istifhām is one of the zāʾid
    letters that make a first hamzah medial (wafi 123; muradi 232). (The segments do not tell it from a hamzah of the
    word's pattern, أئمة: a lexical tag for step 3.)"""
    return k == 1 and len(cls) > 2 and cls[0][0].hamzah is not None and _vowel(cls[0]) == FATHA


def _alif_after(cls, k: int) -> bool:
    """A final alif after the hamzah that the stop reads (not the alif of a fatḥ tanwīn, not a silent one): on the qiyās
    the alif is restored at the stop and the hamzah is medial; on the rasm the alif is the hamzah's image and the lām
    of the word is dropped, the hamzah final (muradi 109, 210, 214-215, 219-220)."""
    return k + 2 == len(cls) and _plain(cls[k + 1], "ا") and not _silent_alif(cls[k + 1]) \
        and not cls[k][0].tanwin and _vowel(cls[k]) == FATHA


def _classify(cls, k: int, final: bool, zaid: bool) -> Hamzah:
    h, p = cls[k], cls[k - 1]
    tf = final and h[0].tanwin in ("closed", "open") and h[0].vowel == FATHA   # (not the iqlāb's: the old engine's)
    if tf:
        final = False   # the fatḥ tanwīn becomes an alif at the stop: the hamzah is medial before it (muradi 204-205)
    silent = _silent_alif(p) and _plain(p, "ا") and k >= 2     # مِاْئَةٗ: a rasm alif not read
    pv = _vowel(cls[k - 2]) if silent else _vowel(p)
    hv = FATHA if tf else _vowel(h)
    p_alif = not silent and ((_plain(p, "ا") and not pv and not any(s.sukun for s in p)) or _dagger(p))
    p_sakin = not silent and (any(s.sukun for s in p) or ((_plain(p, "و") or _plain(p, "ي")) and not pv
                                                           and not any(s.shadda for s in p)))
    before = "alif" if p_alif else "sakin" if p_sakin else (pv or "none")
    seat = "ا" if h[0].rasm == "ا" and h[0].hamzah in ("above", "below") and not h[0].tatweel else \
        "و" if h[0].rasm == "و" else "ي" if h[0].rasm == "ي" else None
    return Hamzah(k, "final" if final else "mid", hv, before, seat, zaid, tf, None if p_sakin else pv)


def _options(opts: dict) -> frozenset:
    bad = set(opts) - set(OPTIONS)
    if bad:
        raise ValueError(f"unknown waqf option {sorted(bad)}")
    return frozenset(k for k, v in opts.items() if v)


ALL_OPTIONS = {k: True for k in OPTIONS}   # (the adapter's lookup by label or id)
ALIF_RESTORED = "the final alif read at the stop, the hamzah medial (the qiyās): muradi 109, 210, 219"


def derive(segs, hz: Hamzah, extra_length: bool = False, **opts) -> list[Derivation]:
    """Step 2: the derivations of one hamzah, each with the clusters it writes (`rep`) over the span from the cluster
    before the hamzah to the hamzah (and the silent alif after it). `opts`: the OPTIONS turned on.

    A hamzah with a final alif after it that the stop reads (`Hamzah.alif_after`) is read twice: final, as the rasm reads
    it (the alif its image, the lām dropped: rasmī), and medial, as the qiyās reads it (the alif restored: qiyāsī;
    taḥqīq for a reader who changes only the final hamzah) (muradi 109, 210, 214-215, 217, 219-220)."""
    on = _options(opts)
    if hz.alif_after:
        fin = [replace(x, madhhab="r") if x.madhhab in ("q", "b") else x
               for x in _derive(segs, replace(hz, alif_after=False), extra_length, on)]
        if hz.mid_scope:
            mid = [replace(x, madhhab="q", old=None, new=ALIF_RESTORED)
                   for x in _derive(segs, replace(hz, position="mid", alif_after=False), extra_length, on)]
        else:
            mid = [Derivation("tahqiq", "q", None, None, new=ALIF_RESTORED + ", 217 (taḥqīq: the hamzah medial)",
                              cite="muradi 217, 220")]
        return fin + mid
    return _derive(segs, hz, extra_length, on)


def _derive(segs, hz: Hamzah, extra_length: bool, on: frozenset) -> list[Derivation]:
    cls = clusters(segs)
    k = hz.cl
    h, p = cls[k], cls[k - 1]
    if hz.tanwin_fath:
        h = [h[0].but(vowel=FATHA, tanwin=None)]
    hv = hz.vowel
    final = hz.position == "final"
    alif_seat = hz.seat == "ا"
    rawm_ok = final and hv in (DAMMA, KASRA)
    out: list[Derivation] = []
    # a fatḥ tanwīn at the end becomes an alif at the stop (mushaf_data.waqf._options): written after the span unless the
    # word already has it (خطـٔا)
    add = [] if not hz.tanwin_fath or (k + 1 < len(cls) and _plain(cls[k + 1], "ا")) else [[Seg(rasm="ا")]]

    def d(takhfif, madhhab, mode, length, rep, old=None, new=None, letter=None, cite="", **kw):
        out.append(Derivation(takhfif, madhhab, mode, length, letter, old, new, cite,
                              tuple(tuple(c) for c in rep) if rep else (), **kw))

    nxt = cls[k + 1] if k + 1 < len(cls) else None
    if hz.position == "initial":
        # the word's first hamzah after the sākin of the word before: its taḥqīq, with the sakt on that sākin or without
        # it as in waṣl (the sakt_mafsul site's value; Khalaf's two ways, wafi 106-107), or its naql onto the sākin
        # (wafi 105-107; budur 21; muradi 72-73). Both are the qaṣīd's: default forms, taḥqīq first as the old engine
        # lists them (mushaf_data.waqf.forms_initial). The naql writes the word without its hamzah: the alif after
        # it, or an alif with the hamzah's vowel (the old function's text; the vowel the sākin takes in the word before
        # is not written here, as there)
        cite = "wafi 105-107; budur 21; muradi 72-73"
        out.append(Derivation("tahqiq", "b", None, None, old="", cite=cite, initial=True))
        v = next((s.vowel for s in h if s.vowel), None)
        out.append(Derivation("naql", "b", None, None, old="naql", cite=cite, rep=((Seg(rasm="ا", vowel=v),),),
                              initial=True))
        return out
    # the madd wāw after a ḍamm hamzah with no image (يراءون، مستهزءون): read as its image on the second of two rasm
    # hypotheses, the other wāw kept (muradi 205, 231; option next_letter_image)
    waw_image = "next_letter_image" in on and hz.position == "mid" and hz.seat is None and hz.vowel == DAMMA \
        and nxt is not None and _plain(nxt, "و") and not _vowel(nxt)
    WAW_IMAGE = "the wāw after the hamzah as its image: muradi 205, 231 (option next_letter_image)"

    if hz.zaid:
        if hz.istifham:
            d("tahqiq", "b", None, None, None, new="taḥqīq after the hamzah of istifhām: wafi 123; muradi 232",
              cite="wafi 123; muradi 232")
        else:
            d("tahqiq", "b", None, None, None, old="tahqiq", cite="wafi 122-123; muradi 72")

    sakin_like = hz.vowel is None or final
    if sakin_like and hz.before == "alif" and final:
        dag = _dagger(p)
        fa = [_undaggered(p), [Seg(rasm="ا", madd=True)]] if dag else [_with_madd(p)]
        fq = [_undaggered(p), [Seg(rasm="ا")]] if dag else [_no_madd(p)]
        # qiyās: ibdāl into an alif, the three lengths (muradi 94); tas-hīl with rawm, madd or qaṣr (muradi 221)
        d("ibdal", "q", "iskan", "madd", fa, old="ibdal_madd", letter="ا", cite="muradi 94; wafi 114-115")
        d("ibdal", "q", "iskan", "tawassut", fa, letter="ا", new="tawassut: muradi 94, 221", cite="muradi 94")
        d("ibdal", "q", "iskan", "qasr", fq, old="ibdal_qasr", letter="ا", cite="muradi 94; wafi 114-115")
        if rawm_ok:
            d("tashil", "q", "rawm", "madd", fa + [_tashil(alif_seat, hv)], old="tashil_rawm_madd", cite="muradi 221")
            d("tashil", "q", "rawm", "qasr", fq + [_tashil(alif_seat, hv)], old="tashil_rawm_qasr", cite="muradi 221")
        seat = "و" if (h[0].rasm == "و" and h[0].hamzah == "above") else "ي" if (h[0].rasm == "ي" and h[0].hamzah == "below") else None
        if seat:
            # rasm: the hamzah read as the letter it is written on (muradi 221-222 for the wāw, 224 for the yāʾ)
            pa, pq = _with_madd(p), _no_madd(p)
            for mode in MODES[hv if hv in (DAMMA, KASRA) else None]:
                v = None if mode == "iskan" else (hv if mode == "rawm" else DAMMA)
                lengths = list(LENGTHS[mode]) + (["madd_sakin"] if extra_length and mode != "rawm" else [])
                for ln in lengths:
                    rep = [pq if ln == "qasr" else pa, _letter(seat, v)]
                    old = {("iskan", "madd"): "rasm_madd", ("iskan", "qasr"): "rasm_qasr",
                           ("rawm", "qasr"): "rasm_rawm_qasr", ("ishmam", "madd"): "rasm_ishmam_madd",
                           ("ishmam", "qasr"): "rasm_ishmam_qasr"}.get((mode, ln))
                    new = None if old else ("tawassut: muradi 222" if ln == "tawassut" else
                                            "madd_sakin: muradi 222, 224 (option)" if ln == "madd_sakin" else
                                            "rawm with madd: muradi 222")
                    d("ibdal", "r", mode, ln, rep, old=old, new=new, letter=seat, cite="muradi 221-224")
        else:
            # rasm: no image of the hamzah, so ḥadhf; the alif keeps madd or qaṣr (merges with the ibdāl: muradi 225)
            d("hadhf", "r", "iskan", "madd", fa, new="hadhf (merges with ibdal_madd): muradi 225", cite="muradi 225")
            d("hadhf", "r", "iskan", "qasr", fq, new="hadhf (merges with ibdal_qasr): muradi 225", cite="muradi 225")
        return _settle(out)
    if sakin_like and hz.pv:
        pv = hz.pv
        d("ibdal", "b", "iskan" if final else None, None, [p, _letter(VOWEL_LETTER[pv])], old="ibdal",
          letter=VOWEL_LETTER[pv], cite="muradi 79-80; wafi 110-112")
        if rawm_ok:
            d("tashil", "q", "rawm", None, [p, _tashil(alif_seat, hv)], old="tashil_rawm", cite="wafi 126; muradi 192")
        if final and h[0].rasm == "و" and h[0].hamzah == "above":
            d("ibdal", "r", "iskan", None, [p, _letter("و")], old="rasm", letter="و", cite="muradi 192")
            d("ibdal", "r", "rawm", None, [p, _letter("و", hv or DAMMA)], old="rasm_rawm", letter="و",
              cite="muradi 192")
            if hv == DAMMA:
                d("ibdal", "r", "ishmam", None, [p, _letter("و", DAMMA)], letter="و",
                  new="ishmām of the rasm wāw: muradi 192 (the ishārah)", cite="muradi 192")
        if final and hv is None and "tahqiq_sakin" in on:
            d("tahqiq", "b", "iskan", None, None, new="taḥqīq of a final hamzah sākin in the word: muradi 187 (option "
              "tahqiq_sakin)", cite="muradi 187")
        lt = VOWEL_LETTER[pv]
        wy_next = not final and nxt is not None and nxt[0].rasm in ("و", "ي") and _plain(nxt, nxt[0].rasm) \
            and _vowel(nxt) is not None
        if wy_next and lt in ("و", "ي") and (nxt[0].rasm == lt or lt == "و"):
            # the letter of the ibdāl merged into the same letter after it (رئيا، تؤوي: muradi 117, 185; wafi 117); the
            # wāw turned yāʾ and merged into a yāʾ after it (الرؤيا: wafi 117; muradi 118-119, 186 put it outside the
            # qaṣīd)
            same = nxt[0].rasm == lt
            d("idgham", "q", None, None, [p, [nxt[0].but(shadda=True)] + nxt[1:]], letter=nxt[0].rasm, eat=1,
              new="idghām after the ibdāl: muradi 117, 185; wafi 117" if same else
              "the wāw of the ibdāl merged into a yāʾ: wafi 117 (muradi 118-119, 186: outside the qaṣīd)",
              cite="muradi 117, 185-186; wafi 117")
        if wy_next and hz.seat is None:
            # a sākin hamzah before a wāw or yāʾ with no image in the rasm (its letter left out beside the other): ḥadhf
            # (muradi 185-186: from the qaṣīd)
            d("hadhf", "r", None, None, [p], new="ḥadhf of a sākin hamzah with no image: muradi 185-186",
              cite="muradi 185-186")
        return _settle(out)
    if hz.before == "alif":
        # medial after an alif: tas-hīl with madd or qaṣr (wafi 114; muradi 204-205); the rasm letter where the hamzah
        # is written on a wāw or yāʾ (muradi 206, 208, 225), behind option rasm_letter: wafi 119 names words of this
        # class as not read with the rasm letter (decisions.md, 2026-12-08)
        pa, pq = _with_madd(p), _no_madd(p)
        d("tashil", "q", None, "madd", [pa, _tashil(alif_seat)] + add, old="tashil_madd", cite="wafi 114; muradi 205")
        d("tashil", "q", None, "qasr", [pq, _tashil(alif_seat)] + add, old="tashil_qasr", cite="wafi 114; muradi 205")
        if hz.seat in ("و", "ي") and not hz.tanwin_fath and "rasm_letter" in on:
            for ln in ("madd", "qasr"):
                d("ibdal", "r", None, ln, [pa if ln == "madd" else pq, _letter(hz.seat, hv)], letter=hz.seat,
                  new="the rasm letter of a medial hamzah after an alif: muradi 206, 208, 225 (option rasm_letter)",
                  cite="muradi 206, 208, 225")
        if waw_image:
            for ln in ("madd", "qasr"):
                d("ibdal", "r", None, ln, [pa if ln == "madd" else pq, _letter("و", DAMMA)], letter="و",
                  new=WAW_IMAGE, cite="muradi 205")
        return _settle(out)
    if hz.before == "sakin":
        # after a sākin: naql (and ḥadhf, which sounds the same); after a wāw or yāʾ also ibdāl and idghām
        # (wafi 112-113, 115, 125; muradi 194-195, 199, 203-204)
        nv = None if final else hv
        tail = [s for s in h[1:] if s.small == "alif"]
        seat = [[Seg(rasm="ا")]] if alif_seat else []
        wy = p[0].rasm in ("و", "ي") and p[0].hamzah is None and not p[0].small
        # a madd letter (a wāw after a ḍammah, a yāʾ after a kasrah) before a final hamzah: with naql and iskān or
        # ishmām its madd or qaṣr, as a madd letter before a changed hamzah (muradi 198-199; the qaṣīd's rule, wafi 114)
        pv2 = _vowel(cls[k - 2]) if k >= 2 else None
        madd = final and wy and (p[0].rasm, pv2) in (("و", DAMMA), ("ي", KASRA))
        for mode in (MODES[hv] if final else (None,)):
            v = nv if mode in (None, "iskan", "ishmam") else hv
            old = {None: "naql", "iskan": "naql", "rawm": "naql_rawm"}.get(mode)
            for ln in (("qasr", "madd") if madd and mode in ("iskan", "ishmam") else (None,)):
                c = _bare(p, v) + tail
                d("naql", "q", mode, ln, [_with_madd(c) if ln == "madd" else c] + seat + add,
                  old=old if ln != "madd" else None,
                  new=None if old and ln != "madd" else "madd of the madd letter with naql: muradi 198-199"
                  if ln == "madd" else "ishmām after naql: muradi 194, 199", cite="muradi 194-195, 198-199; wafi 112-113")
            if wy:
                old = {None: "idgham", "iskan": "idgham", "rawm": "idgham_rawm"}.get(mode)
                d("idgham", "q", mode, None, [[x.but(shadda=True) if i == 0 else x for i, x in enumerate(_bare(p, v))]
                                              + tail] + seat + add,
                  old=old, letter=p[0].rasm, new=None if old else "ishmām after idghām: muradi 199, 204",
                  cite="muradi 199, 203-204; wafi 115, 125")
        if not final and hz.seat in ("و", "ي"):
            # the rasm: the hamzah read as the letter it is written on (هزؤا، كفؤا: muradi 195-196, the nāẓim's choice;
            # موئلا: muradi 202)
            d("ibdal", "r", None, None, [p, _letter(hz.seat, hv)] + add, letter=hz.seat,
              new="the rasm letter of a hamzah after a sākin: muradi 195-196, 202", cite="muradi 195-196, 202")
        return _settle(out)
    # medial, mutaḥarrik after a mutaḥarrik (muradi 102-103; wafi 116, 120-121)
    pv = hz.pv
    if hv == FATHA and pv == KASRA:
        d("ibdal", "b", None, None, [p, _letter("ي", FATHA)] + add, old="ibdal_ya", letter="ي", cite="wafi 116; muradi 103")
    elif hv == FATHA and pv == DAMMA:
        d("ibdal", "b", None, None, [p, _letter("و", FATHA)] + add, old="ibdal_waw", letter="و", cite="wafi 116; muradi 103")
    else:
        line = hz.seat is None
        d("tashil", "q" if line and (hv, pv) in ((DAMMA, KASRA), (KASRA, KASRA)) else "b", None, None,
          [p, _tashil(alif_seat)] + add, old="tashil", cite="wafi 116")
        if hv == DAMMA and pv == KASRA:
            d("ibdal", "q", None, None, [p, _letter("ي", DAMMA)], old="ibdal_ya", letter="ي",
              cite="wafi 120 (al-Akhfash); muradi 230")
            if line:
                d("hadhf", "r", None, None, [_bare(p, DAMMA)], old="hadhf", cite="wafi 121; muradi 230")
                if "hadhf_kasr" in on:
                    d("hadhf", "r", None, None, [_bare(p, KASRA)], vowel=KASRA, arid=False,
                      new="ḥadhf keeping the kasrah: wafi 121; muradi 231 (option hadhf_kasr)", cite="wafi 121; muradi 231")
        if hv == KASRA and pv == KASRA and line and nxt is not None and _plain(nxt, "ي"):
            d("hadhf", "r", None, None, [_bare(p, KASRA)], old="hadhf", cite="budur 34; wafi 121")
        if hv == KASRA and pv == DAMMA:
            d("ibdal", "q", None, None, [p, _letter("و", KASRA)], old="ibdal_waw", letter="و", cite="wafi 120 (al-Akhfash)")
        if (hv, pv) in ((DAMMA, KASRA), (KASRA, DAMMA)) and "akhfash_tashil" in on:
            d("tashil", "q", None, None, [p, _tashil(alif_seat, pv)] + add, letter=VOWEL_LETTER[pv],
              new="tas-hīl toward the letter of the vowel before: wafi 120-121; muradi 230, 232 (option akhfash_tashil)",
              cite="wafi 120-121; muradi 230")
        if waw_image:
            d("ibdal", "r", None, None, [p, _letter("و", DAMMA)], letter="و", new=WAW_IMAGE, cite="muradi 231")
        if hz.seat in ("و", "ي") and hv and pv and "rasm_letter" in on:
            # the rasm: the hamzah read as the letter it is written on, where no derivation above writes that letter
            # (al-Jaʿbarī's rule, muradi 125; the second hamzah of أؤنبئكم, muradi 232; option rasm_letter)
            rep = tuple(tuple(c) for c in [p, _letter(hz.seat, hv)] + add)
            if all(x.rep != rep for x in out):
                d("ibdal", "r", None, None, [p, _letter(hz.seat, hv)] + add, letter=hz.seat,
                  new="the rasm letter of a medial hamzah after a vowel: muradi 125, 232 (option rasm_letter)",
                  cite="muradi 125, 232")
    return _settle(out)


def _settle(ds: list[Derivation]) -> list[Derivation]:
    """Al-Jaʿbarī's rule (muradi 125): where the class has no rasmī derivation, the rasm agrees with the qiyās and every
    derivation is both madhhabs'."""
    if any(x.madhhab == "r" for x in ds):
        return ds
    return [x if x.madhhab != "q" else replace(x, madhhab="b") for x in ds]


# --- step 3 and 4 ----------------------------------------------------------------------------------------------------

def apply(segs, combo) -> list[Seg]:
    """The word with one derivation per hamzah applied (combo in `spots` order), the last hamzah first."""
    cls = clusters(segs)
    hzs = [x for x, _ in combo]
    for hz, dv in sorted(zip(hzs, [y for _, y in combo]), key=lambda t: -t[0].cl):
        if not dv.rep:
            continue   # taḥqīq
        k = hz.cl
        if dv.initial:
            # (no cluster before it in the word: the span is the hamzah alone, which goes where an alif follows it in
            # the word as the other hamzahs' derivations left it, an eased second hamzah's seat too: 2:140:14)
            nx = cls[k + 1][0] if k + 1 < len(cls) else None
            if nx is not None and nx.rasm == "ا" and not nx.wasl and (nx.hamzah is None or nx.tashil):
                del cls[k]
            else:
                cls[k:k + 1] = [list(c) for c in dv.rep]
            continue
        tail = 1
        while k + tail < len(cls) and _plain(cls[k + tail], "ا") and _silent_alif(cls[k + tail]):
            tail += 1   # جزؤا: the rasm alif after the hamzah goes with it
        cls[k - 1:k + tail + dv.eat] = [list(c) for c in dv.rep]
    return _flat(cls)


def combos(segs, scope: str, mixed: bool = False, extra_length: bool = False, prev=None, **opts):
    """Step 4: the combinations of one derivation per hamzah (`spots` order): within one madhhab (all q or b, then all r
    or b), or every combination with `mixed`. Each is a tuple of (Hamzah, Derivation). `opts`: the other OPTIONS;
    `prev`: the word before, read joined (`spots`)."""
    hzs = spots(segs, scope, prev)
    if not hzs:
        return [()]
    per = [[(hz, dv) for dv in derive(segs, hz, extra_length, **opts)] for hz in hzs]
    out, seen = [], set()
    routes = [None] if mixed else ["q", "r"]
    for route in routes:
        for c in itertools.product(*per):
            if route is not None and any(dv.madhhab not in (route, "b") for _, dv in c):
                continue
            key = tuple(dv for _, dv in c)
            if key not in seen:
                seen.add(key)
                out.append(c)
    return out


def _key(segs, combo) -> tuple:
    return (tuple(s.but(tags=frozenset()) for s in segs),
            tuple((dv.mode, dv.length if dv.length != "madd_sakin" else "madd_sakin") for _, dv in combo))


def forms(segs, scope: str, mixed: bool = False, extra_length: bool = False, prev=None, **opts) -> list[Result]:
    """Step 3: the distinct results of the stop on the word (in the order of their first combination), each with the
    combinations behind it. A word with nothing to change has one result, itself."""
    out: dict = {}
    for c in combos(segs, scope, mixed, extra_length, prev, **opts):
        w = apply(segs, c)
        k = _key(w, c)
        if k not in out:
            out[k] = Result(w, [])
        out[k].derivations.append(tuple(dv for _, dv in c))
    return list(out.values())


def stop_factor(segs, changed_final: bool, arid: bool = True) -> int:
    """The ways the stop itself multiplies a result where the last letter is not a changed hamzah: the stop modes its
    vowel allows (MODES), and with iskān and ishmām the three lengths of a madd letter before it (the madd ʿāriḍ;
    rawm keeps qaṣr). Used for counting only (the masāʾil count them: muradi 190, 205, 206, 230). `arid` False: the
    result left no madd letter there (a kasrah kept before the wāw: muradi 231)."""
    if changed_final:
        return 1
    j = len(segs) - 1
    while j > 0 and (segs[j].silent or (segs[j].small in ("waw", "ya"))):
        j -= 1
    last = segs[j]
    if last.rasm == "ة" or last.tanwin is not None and last.vowel == FATHA:
        return 1
    if last.rasm == "ا" and j and segs[j - 1].tanwin:
        return 1
    modes = MODES.get(last.vowel if not last.sukun else None, ("iskan",))
    arid = arid and j > 0 and madd_letter(segs, j - 1)
    return sum(3 if arid and m != "rawm" else 1 for m in modes)


def count(segs, scope: str, mixed: bool = False, extra_length: bool = False, prev=None, **opts) -> int:
    """The number of distinct readings of the stop on the word: each result × the stop's own factor (`stop_factor`)."""
    hzs = spots(segs, scope, prev)
    final = any(h.position == "final" for h in hzs)
    # (the stop's own factor read on the word before the waqf: a medial hamzah eased does not take the madd ʿāriḍ away;
    # a derivation that leaves no madd letter there does)
    return sum(stop_factor(segs, final, all(d.arid for d in r.derivations[0]))
               for r in forms(segs, scope, mixed, extra_length, prev, **opts))


# --- the rules -------------------------------------------------------------------------------------------------------

def find_scope(ctx: Ctx) -> list[Site]:
    """The stopped word, if it has a hamzah after its first letter or opens with one after the sākin of the word before
    (`initial_spot`): which hamzahs the reader changes at a stop."""
    w = ctx.word
    if not ctx.stop or not w or not (any(_is_hamzah(c) for c in clusters(w)[1:]) or initial_spot(w, ctx.prv)):
        return []
    return [Site("waqf_hamz", len(w) - 1)]


def act_scope(ctx: Ctx, site: Site, v: str) -> list:
    if v not in SCOPES:
        raise Unsupported(v)
    w = ctx.word
    w[-1] = w[-1].but(tags=w[-1].tags | {f"waqf:{v}"})
    return []


def _scope(w) -> str:
    return next((t.split(":")[1] for t in (w[-1].tags if w else ()) if t.startswith("waqf:")), "none")


def find_waqf(ctx: Ctx) -> list[Site]:
    w = ctx.word
    if not ctx.stop or not w or not spots(w, _scope(w), ctx.prv):
        return []
    return [Site("waqf", len(w) - 1)]


def act_waqf(ctx: Ctx, site: Site, v: str) -> list:
    """The result named by `v`: an old label ("+"-joined per hamzah, taken from every combination, the mixed ones too,
    so that every form the old engine offers can be asked for), a derivation id path ("/" fields, "+" per hamzah; every
    option on), or "" for the first result of `forms`."""
    w = ctx.word
    scope = _scope(w)
    if v in ("", None):
        new = forms(w, scope, prev=ctx.prv)[0].segments
    else:
        hit = None
        for c in combos(w, scope, prev=ctx.prv, **ALL_OPTIONS):
            ds = tuple(dv for _, dv in c)
            if label(ds) == v or "+".join(dv.id for dv in ds) == v:
                hit = c
                break
        if hit is None:
            raise Unsupported(v)
        new = apply(w, hit)
    tags = w[-1].tags
    w[:] = new
    if w:
        w[-1] = w[-1].but(tags=w[-1].tags | {t for t in tags if t.startswith("waqf:")})
    return [(ctx.i, j) for j in range(len(w))]


WAQF_RULES = (
    Rule("waqf_scope", "f", find_scope, act_scope),
    Rule("waqf", "f", find_waqf, act_waqf),
)
