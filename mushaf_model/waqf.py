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

Each derivation is written over segments (`Derivation.old` keeps its stop-form label); the derivations without a label
are marked with `new`, the reason and page (the three faults §6 names: no tawassuṭ, the madhhab only a label, an
unrestricted product across hamzahs).
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field, replace

from .rules import Ctx, Rule, Site, Unsupported, madd_letter
from .segments import Seg, small_on_seat

FATHA, DAMMA, KASRA = "a", "u", "i"
VOWEL_LETTER = {FATHA: "ا", DAMMA: "و", KASRA: "ي"}
PREFIXES = set("وفبلكس")        # the letters that may be zāʾid before a first hamzah (wafi 122-123): which are is the
                                # table's (data/statements/zaid_letters.yaml, `zaid_count`)
SCOPES = ("none", "final", "all")

# step 2's general table: the stop modes a final letter allows by its vowel (rawm for ḍamm and kasr, ishmām for ḍamm:
# muradi 191, 173; wafi 126); a letter with no vowel left (ibdāl into the madd letter of the vowel before, ḥadhf) takes
# iskān only (muradi 189, 194, 199-200)
MODES = {DAMMA: ("iskan", "rawm", "ishmam"), KASRA: ("iskan", "rawm"), FATHA: ("iskan",), None: ("iskan",)}
# the lengths of a madd letter before a changed hamzah: three with iskān and ishmām (muradi 94), two with rawm, which
# takes away the sukūn that tawassuṭ rests on (muradi 207-208, 222)
LENGTHS = {"iskan": ("madd", "tawassut", "qasr"), "ishmam": ("madd", "tawassut", "qasr"), "rawm": ("madd", "qasr"),
           None: ("madd", "qasr")}

# the named bundles of §6 (a class refers to them; each has its labels where it has any)
BUNDLES = {
    "ibdal_alif": "ibdāl after an alif with the three lengths of two alifs meeting (muradi 94)",
    "five": "the three of ibdal_alif and tas-hīl with rawm, madd or qaṣr (muradi 221)",
    "rasm_waw": "a final hamzah on a wāw after an alif read as that wāw: iskān, ishmām and rawm with their lengths "
                "(muradi 221-222; budur 91-92)",
    "rasm_ya": "a final hamzah on a yāʾ after an alif read as that yāʾ: iskān and rawm with their lengths (muradi 224; "
               "budur 209)",
}

# the options: derivations the books give with a reservation, each off by default, one per kind of derivation (never
# per place). `combos`, `forms` and `count` take them as keywords; the lookup by label or id takes all of them.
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
    zaid: bool = False      # made medial by a zāʾid letter (و ف ب ل ك س as the table has them, the article, ها and
                            # يا: wafi 122-123), by ـئذ, or by the word before hamzat al-waṣl (wafi 123)
    tanwin_fath: bool = False
    pv: str | None = None   # the vowel read before it (of the letter a small alif is drawn on, too), None after a sākin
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
    old: str | None = None  # the stop-form label, None where this derivation has none
    new: str | None = None  # why it has no label (a §6 fault, with its page)
    cite: str = ""
    rep: tuple = field(default=(), compare=False, repr=False)   # the clusters that replace the hamzah's span
    eat: int = field(default=0, compare=False, repr=False)      # clusters after the hamzah `rep` replaces too (idghām)
    vowel: str | None = None    # the vowel a ḥadhf leaves on the letter before, where it is not the usual one
    arid: bool = True           # False: no madd letter is left for the madd of the stop (muradi 231)
    initial: bool = False       # of a word's first hamzah after the sākin of the word before (`initial_spot`)
    trail: bool = field(default=False, compare=False, repr=False)   # the small alif written after the hamzah stays on
                                # its eased form, as the later hamzahs' derivations left it (ءَاٰ۬مَنتُم as in waṣl;
                                # 60:4:14, where the second hamzah's length is the madd sign on it)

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
        """The label of each combination behind it ("+"-joined per hamzah), where it has one."""
        return [lab for c in self.derivations if (lab := label(c)) is not None]


def label(combo) -> str | None:
    """The label of a combination ("tahqiq" for a word with nothing to change), None if one derivation in
    it has no label."""
    if not combo:
        return "tahqiq"
    if combo[0].initial:
        # (the word's own label, behind "naql+" where the first hamzah's vowel moves)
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
    """A hamzah not already eased (an eased one is written without its head: no hamzah)."""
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
    """The last cluster that is read: passed over are a final alif that is not a letter read of the word (one silent
    always, as after the wāw of the plural, or the fatḥ tanwīn's) and a small wāw or yāʾ. A read alif is not passed over:
    in رَءَا، تَرَٰٓءَا، تَبَوَّءَا، وَنَـَٔا the hamzah is medial before it (budur 107, 150, 188, 232; wafi 114, 116)."""
    k = len(cls) - 1
    while k > 0 and (((_plain(cls[k], "ا") and (_silent_alif(cls[k]) or cls[k - 1][0].tanwin))
                      or cls[k][0].small in ("waw", "ya")) and not _vowel(cls[k])
                     and not any(s.madd for s in cls[k]) and not any(s.shadda for s in cls[k])):
        k -= 1
    return k


def _written_prefix(cls) -> int:
    """How many of the word's first clusters are letters of PREFIXES, each with a vowel (no shaddah after the first),
    standing before a hamzah: the candidates for zāʾid letters, 0 where the word has none. Whether they are zāʾid is
    the table's (`zaid_count`), not this guess: a root letter is written the same (بئس، سأل، فئة: wafi 122; muradi
    74)."""
    i = 0
    while i < len(cls) - 1 and cls[i][0].rasm in PREFIXES and not cls[i][0].hamzah and _vowel(cls[i]) \
            and (i == 0 or not any(s.shadda for s in cls[i])):
        i += 1
    return i if i and cls[i][0].hamzah is not None else 0


HAMZAH_FORM = {("ا", "above"): "أ", ("ا", "below"): "إ", ("و", "above"): "ؤ", ("ي", "above"): "ئ"}


def word_form(cls) -> str:
    """The word's form as data/statements/zaid_letters.yaml lists it: its letters, each hamzah on its seat (ء on the
    line or a kashida), alif al-waṣl as ٱ, no vowel, sign or small letter."""
    out = []
    for c in cls:
        h = c[0]
        if h.small:
            continue
        out.append(HAMZAH_FORM.get((h.rasm, h.hamzah), "ء") if h.hamzah else "ٱ" if h.wasl else h.rasm or "ـ")
    return "".join(out)


def zaid_table() -> dict:
    """data/statements/zaid_letters.yaml as it is (shared: callers must not change it)."""
    from .statements import meta
    return meta("zaid_letters")


def zaid_count(cls) -> int:
    """How many of the written candidate letters (`_written_prefix`) are zāʾid, from the table (wafi 122-123; muradi
    143-156; a root letter among them: wafi 122, muradi 74). A form the table does not list is refused, not guessed."""
    t = zaid_table().get("prefix") or {}
    f = word_form(cls)
    if f in (t.get("zaid") or {}):
        return t["zaid"][f]
    if f in (t.get("root") or {}):
        return t["root"][f]["zaid"]
    raise Unsupported(f"word form {f} not in data/statements/zaid_letters.yaml (prefix)")


def madd_zaid(cls) -> bool:
    """Whether the wāw or yāʾ before the word's hamzah (a madd letter: after a ḍammah, after a kasrah) is zāʾid, between
    the ʿayn and the lām (wafi 115), from the table; a form the table does not list is refused."""
    t = zaid_table().get("madd") or {}
    f = word_form(cls)
    if f in (t.get("zaid") or ()):
        return True
    if f in (t.get("asli") or ()):
        return False
    raise Unsupported(f"word form {f} not in data/statements/zaid_letters.yaml (madd)")


def _madd_before(cls, k: int) -> bool:
    """The cluster before the hamzah k is a madd letter: a plain wāw after a ḍammah or yāʾ after a kasrah, no vowel or
    shaddah of its own (the letter whose being zāʾid `madd_zaid` reads)."""
    if k < 2:
        return False
    p = cls[k - 1]
    r = p[0].rasm
    return r in ("و", "ي") and _plain(p, r) and not _vowel(p) and not any(s.shadda for s in p) \
        and (r, _vowel(cls[k - 2])) in (("و", DAMMA), ("ي", KASRA))


def _end_vowel(prev) -> str | None:
    """The vowel the word before ends in, read joined (its last vowel, or the vowel before its final madd letter, which
    drops before a sākin); None where it ends in a sākin, a tanwīn or nothing."""
    if not prev:
        return None
    cls = [c for c in clusters(prev) if not c[0].small and not _silent_alif(c)]
    if not cls:
        return None
    c = cls[-1]
    if c[0].tanwin:
        return None
    v = _vowel(c)
    if v:
        return v
    if len(cls) > 1 and not any(s.sukun or s.shadda for s in c) and \
            any(_plain(c, r) for r in ("ا", "ى", "و", "ي")):
        return _vowel(cls[-2])
    return None


def _prefix_end(cls) -> int:
    """The first cluster after the zāʾid prefixes (wafi 123), -1 if none. Letters of PREFIXES before a hamzah count as
    zāʾid only as far as the table says (`zaid_count`)."""
    if len(cls) > 2 and cls[0][0].rasm in ("ه", "ي") and _dagger(cls[0]):   # the ها of tanbīh, the يا of the vocative
        return 1
    n = _written_prefix(cls)
    if n:
        return n if zaid_count(cls) == n else -1
    i = 0
    while i < len(cls) - 1 and cls[i][0].rasm in PREFIXES and not cls[i][0].hamzah and _vowel(cls[i]) \
            and (i == 0 or not any(s.shadda for s in cls[i])):
        i += 1
    if i + 1 < len(cls) and cls[i][0].wasl and _plain(cls[i + 1], "ل") and cls[i + 1][0].sukun:
        i += 2
    elif _plain(cls[i], "ل") and cls[i][0].sukun and (i or (len(cls) > 1 and _is_hamzah(cls[1]))):   # (i == 0: لۡـَٔيۡكَةِ, the article
        i += 1                                                                    # with no written hamzat al-waṣl)
    return i if i else -1


def _idh(cls, k: int) -> bool:
    """The hamzah of ـئذ in يومئذ, حينئذ (wafi 122 n. 1)."""
    return k + 1 == len(cls) - 1 and cls[k][0].rasm == "ي" and cls[k][0].hamzah == "above" and cls[k + 1][0].rasm == "ذ"


# --- segment builders (the replacement clusters) ---------------------------------------------------------

def _with_madd(p):
    if any(s.madd for s in p):
        return list(p)
    return list(p[:-1]) + [p[-1].but(madd=True)]


def _no_madd(p):
    return [s.but(madd=False) if s.madd else s for s in p]


def _bare(p, vowel=None):
    """The letter of the cluster with no vowel, tanwīn, sukūn or madd (shadda and a small alif kept), then `vowel`."""
    head = p[0].but(vowel=vowel, tanwin=None, sukun=False, madd=False)
    return [head] + [s.but(vowel=None, tanwin=None, madd=False) for s in p[1:]]


def _tashil(seat: str | None, v: str | None = None, hv: str | None = None) -> list:
    """The eased hamzah, its seat kept (docs/decisions.md, "Stop forms keep the rasm"): on a wāw or yāʾ the seat and the
    dot (U+06EC; drawn below a yāʾ, over a wāw: web/src/shape.ts `easedYa`, layout.ts `WAW_DOT`); on an alif the dot over
    it, or below it (U+065C, `dot_below`) for a kasr hamzah (`hv`, its own vowel); with no seat the standing dot on a
    kashida with the vowel `v` (rawm, and the option akhfash_tashil)."""
    if seat == "ا":
        if (v or hv) == KASRA:
            return [Seg(rasm="ا", hamzah="below", tashil=True, alt=frozenset({"dot_below"}))]
        return [Seg(rasm="ا", hamzah="above", tashil=True)]
    if seat in ("و", "ي"):
        # (`v` kept on the segment, not written: the rawm's vowel, and the akhfash_tashil form stays a result of its
        # own, as on a kashida)
        return [Seg(rasm=seat, hamzah="above", tashil=True, vowel=v)]
    return [Seg(tatweel=True, hamzah="below" if v == KASRA else "above", vowel=v, tashil=True)]


def _letter(h, letter: str, vowel: str | None = None) -> list:
    """The clusters that write the hamzah cluster `h` read as `letter` (ا و ي): on its seat, the seat kept with the
    small letter over it where they differ (segments.small_on_seat); with no seat, a small letter in its place: a small
    alif, on a kashida where the hamzah stood on one (ـٔ) and standing free where it stood on the line (ء: no kashida
    added, which would join the next letter as a false tooth); a small yāʾ or wāw over a kashida where the hamzah stood on
    one, else the small own-base wāw or yāʾ (ۥ ۦ) with the vowel."""
    seat = _seat(h)
    if seat:
        return [small_on_seat(seat, letter, vowel)]
    if letter == "ا":   # on a kashida only where the hamzah stood on one (ـٔ); on the line (ء), free (ٱٰتُونِيٓ 18:96)
        return [[Seg(small="alif", tatweel=bool(h[0].tatweel), vowel=vowel)]]
    if h[0].tatweel:
        return [[Seg(small="high_waw" if letter == "و" else "high_ya", tatweel=True, vowel=vowel)]]
    return [[Seg(small="waw" if letter == "و" else "ya", vowel=vowel)]]


def _seat(h) -> str | None:
    """The rasm letter the hamzah of cluster `h` is written on (ا و ي), None on the line or a kashida."""
    x = h[0]
    return x.rasm if x.hamzah is not None and x.rasm in ("ا", "و", "ي") and not x.tatweel and not x.wasl else None


def _unread(h) -> list:
    """The hamzah's wāw or yāʾ seat kept where the stop reads no letter there (naql, idghām), with the round zero of a
    letter written and not read; an alif seat bare, as before; nothing where it has none."""
    seat = _seat(h)
    if seat == "ا":
        return [[Seg(rasm="ا")]]
    return [[Seg(rasm=seat, silent="always")]] if seat else []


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
        if k == 1 and scope == "all" and not final and _wasl_sakin(cls) and (ev := _end_vowel(prev)):
            # a sākin hamzah after hamzat al-waṣl, the word before ending in a vowel (read joined): made medial by that
            # word as by a zāʾid letter, after its vowel (wafi 123; muradi 159-160)
            out.append(Hamzah(1, "mid", None, ev, _classify(cls, k, False, True).seat, True, pv=ev))
            continue
        ist = _istifham(cls, k)
        hz = _classify(cls, k, final, k == pre or _idh(cls, k) or ist)
        out.append(replace(hz, istifham=ist))
    return out


def _wasl_sakin(cls) -> bool:
    """The word opens with hamzat al-waṣl and a sākin hamzah after it (ٱئۡتِنَا، ٱؤۡتُمِنَ)."""
    return len(cls) > 2 and cls[0][0].wasl and cls[1][0].hamzah is not None and _vowel(cls[1]) is None


def _istifham(cls, k: int) -> bool:
    """The second of two hamzahs at the word's start, the first with a fatḥah: the hamzah of istifhām is one of the zāʾid
    letters that make a first hamzah medial (wafi 123; muradi 232). (The segments do not tell it from a hamzah of the
    word's pattern, أئمة: a lexical tag for step 3.)"""
    return k == 1 and len(cls) > 2 and cls[0][0].hamzah is not None and _vowel(cls[0]) == FATHA


def _classify(cls, k: int, final: bool, zaid: bool) -> Hamzah:
    h, p = cls[k], cls[k - 1]
    tf = final and h[0].tanwin in ("closed", "open") and h[0].vowel == FATHA   # (not the iqlāb's)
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


ALL_OPTIONS = {k: True for k in OPTIONS}   # (the lookup by label or id)
# the order of the taḥqīq and the takhfīf of a vowelled hamzah made medial by a zāʾid letter (and in هؤلاء after the ها
# of tanbīh): the takhfīf first (decisions.md 2026-12-12, ruling 3), or the taḥqīq first; which reader has which is the
# statement `waqf_zaid_order` (the Ḥamzah print, p. 615: decisions.md 2026-12-16). Not ـئذ (ruling 2) and not a sākin
# hamzah (ruling 1): the print marks those with the takhfīf alone (pp. 4, 49, 72).
ORDERS = ("takhfif_first", "tahqiq_first")


def derive(segs, hz: Hamzah, extra_length: bool = False, order: str = "takhfif_first", **opts) -> list[Derivation]:
    """Step 2: the derivations of one hamzah, each with the clusters it writes (`rep`) over the span from the cluster
    before the hamzah to the hamzah. `opts`: the OPTIONS turned on. `order`: the reader's order of a vowelled hamzah
    made medial by a zāʾid letter (ORDERS; the statement `waqf_zaid_order`)."""
    if order not in ORDERS:
        raise Unsupported(order)
    on = _options(opts) | ({"tahqiq_first"} if order == "tahqiq_first" else set())
    return _derive(segs, hz, extra_length, on)


def _derive(segs, hz: Hamzah, extra_length: bool, on: frozenset) -> list[Derivation]:
    cls = clusters(segs)
    k = hz.cl
    h, p = cls[k], cls[k - 1]
    if hz.tanwin_fath:
        h = [h[0].but(vowel=FATHA, tanwin=None)]
    hv = hz.vowel
    final = hz.position == "final"
    rawm_ok = final and hv in (DAMMA, KASRA)
    out: list[Derivation] = []
    # a fatḥ tanwīn at the end becomes an alif at the stop: written after the span unless the
    # word already has it (خطـٔا)
    add = [] if not hz.tanwin_fath or (k + 1 < len(cls) and _plain(cls[k + 1], "ا")) else [[Seg(rasm="ا")]]

    def d(takhfif, madhhab, mode, length, rep, old=None, new=None, letter=None, cite="", **kw):
        out.append(Derivation(takhfif, madhhab, mode, length, letter, old, new, cite,
                              tuple(tuple(c) for c in rep) if rep else (), **kw))

    nxt = cls[k + 1] if k + 1 < len(cls) else None
    if hz.position == "initial":
        # the word's first hamzah after the sākin of the word before: its taḥqīq, with the sakt on that sākin or without
        # it as in waṣl (the sakt_mafsul site's value; Khalaf's two ways, wafi 106-107), or its naql onto the sākin
        # (wafi 105-107; budur 21; muradi 72-73). Both are the qaṣīd's: default forms, taḥqīq first. The naql writes the word without its hamzah: the alif after
        # it, or an alif with the hamzah's vowel (the vowel the sākin takes in the word before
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

    if hz.zaid and not hz.istifham and hz.before != "sakin":
        # made medial by a zāʾid letter (و ف ب ل ك س by the table, ها, يا), by ـئذ, or by the word before hamzat al-waṣl:
        # the takhfīf first, then the taḥqīq (decisions.md 2026-12-12, rulings 1-3: wafi 122-123 with n. 1; muradi
        # 143-156, 159-160; al-Budūr gives the takhfīf alone at budur 24, 72)
        rest = _derive(segs, replace(hz, zaid=False), extra_length, on)
        tq = Derivation("tahqiq", "b", None, None, old="tahqiq", cite="wafi 122-123; muradi 143-145, 159")
        if "tahqiq_first" in on and hz.vowel is not None and not _idh(cls, k):
            return [tq] + rest
        return rest + [tq]
    if hz.zaid:
        if hz.istifham:
            d("tahqiq", "b", None, None, None, new="taḥqīq after the hamzah of istifhām: wafi 123; muradi 232",
              cite="wafi 123; muradi 232")
        else:   # (after the lām of the article: the taḥqīq first, as before the rulings)
            d("tahqiq", "b", None, None, None, old="tahqiq", cite="wafi 122-123; muradi 72")

    sakin_like = hz.vowel is None or final
    if sakin_like and hz.before == "alif" and final:
        # (the hamzah's wāw or yāʾ seat kept, the small alif over it: print pp. 111-112; a small alif before it is kept
        # as written, not written in full: the stop form keeps the rasm)
        kept = [small_on_seat(hz.seat, "ا")] if hz.seat in ("و", "ي") else []
        fa, fq = [_with_madd(p)] + kept, [_no_madd(p)] + kept
        # qiyās: ibdāl into an alif, the three lengths (muradi 94); tas-hīl with rawm, madd or qaṣr (muradi 221)
        d("ibdal", "q", "iskan", "madd", fa, old="ibdal_madd", letter="ا", cite="muradi 94; wafi 114-115")
        d("ibdal", "q", "iskan", "tawassut", fa, letter="ا", new="tawassut: muradi 94, 221", cite="muradi 94")
        d("ibdal", "q", "iskan", "qasr", fq, old="ibdal_qasr", letter="ا", cite="muradi 94; wafi 114-115")
        if rawm_ok:
            ta, tq = [_with_madd(p)], [_no_madd(p)]
            d("tashil", "q", "rawm", "madd", ta + [_tashil(hz.seat, hv)], old="tashil_rawm_madd", cite="muradi 221")
            d("tashil", "q", "rawm", "qasr", tq + [_tashil(hz.seat, hv)], old="tashil_rawm_qasr", cite="muradi 221")
        seat = "و" if (h[0].rasm == "و" and h[0].hamzah == "above") else "ي" if (h[0].rasm == "ي" and h[0].hamzah == "below") else None
        if seat:
            # rasm: the hamzah read as the letter it is written on (muradi 221-222 for the wāw, 224 for the yāʾ)
            pa, pq = _with_madd(p), _no_madd(p)
            for mode in MODES[hv if hv in (DAMMA, KASRA) else None]:
                v = None if mode == "iskan" else (hv if mode == "rawm" else DAMMA)
                lengths = list(LENGTHS[mode]) + (["madd_sakin"] if extra_length and mode != "rawm" else [])
                for ln in lengths:
                    rep = [pq if ln == "qasr" else pa] + _letter(h, seat, v)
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
        d("ibdal", "b", "iskan" if final else None, None, [p] + _letter(h, VOWEL_LETTER[pv]), old="ibdal",
          letter=VOWEL_LETTER[pv], cite="muradi 79-80; wafi 110-112")
        if rawm_ok:
            d("tashil", "q", "rawm", None, [p, _tashil(hz.seat, hv)], old="tashil_rawm", cite="wafi 126; muradi 192")
        if final and h[0].rasm == "و" and h[0].hamzah == "above":
            d("ibdal", "r", "iskan", None, [p] + _letter(h, "و"), old="rasm", letter="و", cite="muradi 192")
            d("ibdal", "r", "rawm", None, [p] + _letter(h, "و", hv or DAMMA), old="rasm_rawm", letter="و",
              cite="muradi 192")
            if hv == DAMMA:
                d("ibdal", "r", "ishmam", None, [p] + _letter(h, "و", DAMMA), letter="و",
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
            # (the رؤيا kind is a second stop form after the ibdāl, with its label: decisions.md 2026-12-12, ruling 5)
            same = nxt[0].rasm == lt
            d("idgham", "q", None, None, [p] + _unread(h) + [[nxt[0].but(shadda=True)] + nxt[1:]], letter=nxt[0].rasm, eat=1,
              old=None if same else "idgham", new="idghām after the ibdāl: muradi 117, 185; wafi 117" if same else None,
              cite="muradi 117, 185-186; wafi 117" if same else "wafi 117; muradi 118-119, 186 (outside the qaṣīd)")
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
        d("tashil", "q", None, "madd", [pa, _tashil(hz.seat, None, hv)] + add, old="tashil_madd",
          cite="wafi 114; muradi 205")
        d("tashil", "q", None, "qasr", [pq, _tashil(hz.seat, None, hv)] + add, old="tashil_qasr",
          cite="wafi 114; muradi 205")
        if hz.seat in ("و", "ي") and not hz.tanwin_fath and "rasm_letter" in on:
            for ln in ("madd", "qasr"):
                d("ibdal", "r", None, ln, [pa if ln == "madd" else pq] + _letter(h, hz.seat, hv), letter=hz.seat,
                  new="the rasm letter of a medial hamzah after an alif: muradi 206, 208, 225 (option rasm_letter)",
                  cite="muradi 206, 208, 225")
        if waw_image:
            for ln in ("madd", "qasr"):
                d("ibdal", "r", None, ln, [pa if ln == "madd" else pq] + _letter(h, "و", DAMMA), letter="و",
                  new=WAW_IMAGE, cite="muradi 205")
        return _settle(out)
    if hz.before == "sakin":
        # after a sākin: naql (and ḥadhf, which sounds the same); after a wāw or yāʾ also ibdāl and idghām
        # (wafi 112-113, 115, 125; muradi 194-195, 199, 203-204)
        nv = None if final else hv
        tail = [s for s in h[1:] if s.small == "alif"]
        seat = _unread(h)
        wy = p[0].rasm in ("و", "ي") and p[0].hamzah is None and not p[0].small
        # a madd letter (a wāw after a ḍammah, a yāʾ after a kasrah) before a final hamzah: with naql and iskān or
        # ishmām its madd or qaṣr, as a madd letter before a changed hamzah (muradi 198-199; the qaṣīd's rule, wafi 114)
        pv2 = _vowel(cls[k - 2]) if k >= 2 else None
        madd = final and wy and (p[0].rasm, pv2) in (("و", DAMMA), ("ي", KASRA))
        start = len(out)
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
        if wy and _madd_before(cls, k) and madd_zaid(cls):
            # a zāʾid wāw or yāʾ (النسيء، بريء، قروء; data/statements/zaid_letters.yaml): the idghām first, then the naql
            # (decisions.md 2026-12-12, ruling 4: wafi 115; budur 101, 105, 145 the idghām alone; muradi 100 the naql weak)
            ours = out[start:]
            out[start:] = [x for x in ours if x.takhfif == "idgham"] + [x for x in ours if x.takhfif != "idgham"]
        if not final and hz.seat in ("و", "ي"):
            # the rasm: the hamzah read as the letter it is written on (هزؤا، كفؤا: muradi 195-196, the nāẓim's choice;
            # موئلا: muradi 202)
            d("ibdal", "r", None, None, [p] + _letter(h, hz.seat, hv) + add, letter=hz.seat,
              new="the rasm letter of a hamzah after a sākin: muradi 195-196, 202", cite="muradi 195-196, 202")
        return _settle(out)
    # medial, mutaḥarrik after a mutaḥarrik (muradi 102-103; wafi 116, 120-121)
    pv = hz.pv
    if hv == FATHA and pv == KASRA:
        d("ibdal", "b", None, None, [p] + _letter(h, "ي", FATHA) + add, old="ibdal_ya", letter="ي",
          cite="wafi 116; muradi 103")
    elif hv == FATHA and pv == DAMMA:
        d("ibdal", "b", None, None, [p] + _letter(h, "و", FATHA) + add, old="ibdal_waw", letter="و",
          cite="wafi 116; muradi 103")
    else:
        line = hz.seat is None
        d("tashil", "q" if line and (hv, pv) in ((DAMMA, KASRA), (KASRA, KASRA)) else "b", None, None,
          [p, _tashil(hz.seat, None, hv)] + add, old="tashil", cite="wafi 116", trail=True)
        if hv == DAMMA and pv == KASRA:
            d("ibdal", "q", None, None, [p] + _letter(h, "ي", DAMMA), old="ibdal_ya", letter="ي",
              cite="wafi 120 (al-Akhfash); muradi 230")
            if line:
                d("hadhf", "r", None, None, [_bare(p, DAMMA)], old="hadhf", cite="wafi 121; muradi 230")
                if "hadhf_kasr" in on:
                    d("hadhf", "r", None, None, [_bare(p, KASRA)], vowel=KASRA, arid=False,
                      new="ḥadhf keeping the kasrah: wafi 121; muradi 231 (option hadhf_kasr)", cite="wafi 121; muradi 231")
        if hv == KASRA and pv == KASRA and line and nxt is not None and _plain(nxt, "ي"):
            d("hadhf", "r", None, None, [_bare(p, KASRA)], old="hadhf", cite="budur 34; wafi 121")
        if hv == KASRA and pv == DAMMA:
            d("ibdal", "q", None, None, [p] + _letter(h, "و", KASRA), old="ibdal_waw", letter="و",
              cite="wafi 120 (al-Akhfash)")
        if (hv, pv) in ((DAMMA, KASRA), (KASRA, DAMMA)) and "akhfash_tashil" in on:
            d("tashil", "q", None, None, [p, _tashil(hz.seat, pv)] + add, letter=VOWEL_LETTER[pv],
              new="tas-hīl toward the letter of the vowel before: wafi 120-121; muradi 230, 232 (option akhfash_tashil)",
              cite="wafi 120-121; muradi 230")
        if waw_image:
            d("ibdal", "r", None, None, [p] + _letter(h, "و", DAMMA), letter="و", new=WAW_IMAGE, cite="muradi 231")
        if hz.seat in ("و", "ي") and hv and pv and "rasm_letter" in on:
            # the rasm: the hamzah read as the letter it is written on, where no derivation above writes that letter
            # (al-Jaʿbarī's rule, muradi 125; the second hamzah of أؤنبئكم, muradi 232; option rasm_letter)
            rep = tuple(tuple(c) for c in [p] + _letter(h, hz.seat, hv) + add)
            if all(x.rep != rep for x in out):
                d("ibdal", "r", None, None, [p] + _letter(h, hz.seat, hv) + add, letter=hz.seat,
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
            if (nx is not None and nx.rasm == "ا" and not nx.wasl and (nx.hamzah is None or nx.tashil)) or \
                    cls[k][0].hamzah == "line":
                del cls[k]   # (a hamzah on the line is no rasm letter: nothing is left to write; 2:140:14)
            else:
                cls[k:k + 1] = [list(c) for c in dv.rep]
            continue
        # (a rasm alif after the hamzah, جزؤا, is kept: the stop form keeps the rasm)
        new = [list(c) for c in dv.rep]
        if any(x.imala for x in cls[k]) and dv.takhfif in ("tashil", "naql", "idgham"):
            # the hamzah's imālah stays with its fatḥah: on the eased hamzah, the dot in its place and the imālah sign
            # under it (budur 107, 232, 189: رأى، تراءى، ونأى; the Ḥamzah print p. 137); on the letter before where naql
            # or idghām gives it the fatḥah (budur 247: السوأى, the alif after the wāw with imālah)
            if dv.takhfif == "tashil":
                new = [[x.but(imala=True) if x.tashil else x for x in c] for c in new]
            else:
                new[0][0] = new[0][0].but(imala=True)
        if dv.trail:
            trail = [s for s in cls[k][1:] if s.small == "alif"]
            if trail and new[1][0].tatweel:   # (the standing dot: the small alif on a kashida of its own after it)
                new[2:2] = [[t.but(tatweel=True)] for t in trail]
            else:
                new[1] += trail
        cls[k - 1:k + 1 + dv.eat] = new
    return _flat(cls)


def combos(segs, scope: str, mixed: bool = False, extra_length: bool = False, prev=None, order: str = "takhfif_first",
           **opts):
    """Step 4: the combinations of one derivation per hamzah (`spots` order): within one madhhab (all q or b, then all r
    or b), or every combination with `mixed`. Each is a tuple of (Hamzah, Derivation). `opts`: the other OPTIONS;
    `prev`: the word before, read joined (`spots`)."""
    hzs = spots(segs, scope, prev)
    if not hzs:
        return [()]
    per = [[(hz, dv) for dv in derive(segs, hz, extra_length, order, **opts)] for hz in hzs]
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
    # two tas-hīls after alifs in one word: the equal lengths first, the unequal pairs after them (decisions.md
    # 2026-12-12, ruling 7: budur 65 the equal ones; muradi 225 both), within each group of the first hamzah's taḥqīq or
    # takhfīf (ruling 3 as decided on 2026-12-16)
    if not any(_unequal(c) for c in out):
        return out
    groups: dict = {}
    for c in out:
        groups.setdefault(c[0][1].takhfif == "tahqiq", []).append(c)
    return [c for cs in groups.values() for c in [x for x in cs if not _unequal(x)] + [x for x in cs if _unequal(x)]]


def _unequal(combo) -> bool:
    """The combination eases two hamzahs or more by tas-hīl after an alif with different lengths."""
    return len({dv.length for _, dv in combo if dv.takhfif == "tashil" and dv.length is not None}) > 1


def _key(segs, combo) -> tuple:
    return (tuple(s.but(tags=frozenset()) for s in segs),
            tuple((dv.mode, dv.length if dv.length != "madd_sakin" else "madd_sakin") for _, dv in combo))


def forms(segs, scope: str, mixed: bool = False, extra_length: bool = False, prev=None, order: str = "takhfif_first",
          **opts) -> list[Result]:
    """Step 3: the distinct results of the stop on the word (in the order of their first combination), each with the
    combinations behind it. A word with nothing to change has one result, itself."""
    out: dict = {}
    for c in combos(segs, scope, mixed, extra_length, prev, order, **opts):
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


def count(segs, scope: str, mixed: bool = False, extra_length: bool = False, prev=None, order: str = "takhfif_first",
          **opts) -> int:
    """The number of distinct readings of the stop on the word: each result × the stop's own factor (`stop_factor`)."""
    hzs = spots(segs, scope, prev)
    final = any(h.position == "final" for h in hzs)
    # (the stop's own factor read on the word before the waqf: a medial hamzah eased does not take the madd ʿāriḍ away;
    # a derivation that leaves no madd letter there does)
    return sum(stop_factor(segs, final, all(d.arid for d in r.derivations[0]))
               for r in forms(segs, scope, mixed, extra_length, prev, order, **opts))


# --- the rasm kept --------------------------------------------------------------------------------------------------

def rasm(segs) -> str:
    """The word's rasm letters: its letters without the marks, the small letters, the hamzah's head and the kashida;
    alif al-waṣl an alif; a yāʾ with or without its dots one letter (ي)."""
    return "".join("ي" if s.rasm == "ى" else s.rasm for s in segs if s.rasm and not s.small)


def rasm_problems(segs, scope: str, prev=None, order: str = ORDERS[0]) -> list[tuple[str, str]]:
    """The stop forms of the word (every combination, every option on) that do not keep its rasm (docs/decisions.md,
    "Stop forms keep the rasm"): [(label or derivation ids, the form's rasm)]. One change is not the hamzah's: the alif
    of a fatḥ tanwīn read at the stop, written after a hamzah that has none (بناء، ماء: muradi 204-205)."""
    want = rasm(segs)
    tanwin = any(h.tanwin_fath for h in spots(segs, scope, prev))
    out = []
    for c in combos(segs, scope, prev=prev, order=order, **ALL_OPTIONS):
        got = rasm(apply(segs, c))
        if got != want and not (tanwin and got == want + "ا"):
            ds = tuple(d for _, d in c)
            out.append((label(ds) or "+".join(d.id for d in ds), got))
    return out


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


def find_order(ctx: Ctx) -> list[Site]:
    """The stopped word, where `find_scope` finds it: the reader's order of the taḥqīq of a vowelled hamzah made medial
    by a zāʾid letter (ORDERS)."""
    return [Site("waqf_zaid_order", s.seg) for s in find_scope(ctx)]


def act_order(ctx: Ctx, site: Site, v: str) -> list:
    if v not in ORDERS:
        raise Unsupported(v)
    w = ctx.word
    w[-1] = w[-1].but(tags=w[-1].tags | {f"waqf_order:{v}"})
    return []


def _order(w) -> str:
    return next((t.split(":")[1] for t in (w[-1].tags if w else ()) if t.startswith("waqf_order:")), ORDERS[0])


def find_waqf(ctx: Ctx) -> list[Site]:
    w = ctx.word
    if not ctx.stop or not w or not spots(w, _scope(w), ctx.prv):
        return []
    return [Site("waqf", len(w) - 1)]


def act_waqf(ctx: Ctx, site: Site, v: str) -> list:
    """The result named by `v`: a label ("+"-joined per hamzah, taken from every combination, the mixed ones too,
    so that every labelled form can be asked for), a derivation id path ("/" fields, "+" per hamzah; every
    option on), or "" for the first result of `forms`."""
    w = ctx.word
    scope = _scope(w)
    order = _order(w)
    if v in ("", None):
        new = forms(w, scope, prev=ctx.prv, order=order)[0].segments
    else:
        hit = None
        for c in combos(w, scope, prev=ctx.prv, order=order, **ALL_OPTIONS):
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
        w[-1] = w[-1].but(tags=w[-1].tags | {t for t in tags if t.startswith(("waqf:", "waqf_order:"))})
    return [(ctx.i, j) for j in range(len(w))]


WAQF_RULES = (
    Rule("waqf_scope", "f", find_scope, act_scope),
    Rule("waqf_order", "f", find_order, act_order),
    Rule("waqf", "f", find_waqf, act_waqf),
)
