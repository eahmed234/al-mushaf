"""The word patterns the base words' tags are read with (base.py, `base.KIND` "a: patterns"): the old engine's
detectors, restated here over the word's written clusters so that the run-time model imports nothing of `mushaf_data`
(docs/history-usul-model.md, "Before the swap, part 2").

Each function is a copy of the old one named in its docstring (at 123851c), unchanged in behaviour: the same sites,
also where the old detector is known to be wrong (the list is in the report). The word lists they read (the books'
lists the old engine kept in code: root hāʾ words, عليهم إليهم لديهم, the fuʿlā words, the five words never tilted, the
openings' letters, the word-list imālah) are data, data/statements/lexicon.yaml, read through `base_tags.lexicon`.
`tools/model_parity.py --part tags` and tests/test_model_text.py compare every tag with the old computation
(tools/model_tags_oracle.py) over the whole spine and every farsh text.

A word is read as the old detectors read it: `letters(w)`, its clusters without pause signs (text.py).
"""
from __future__ import annotations

import re
from functools import lru_cache

from . import sources
from .base_tags import lexicon
from .text import (DAGGER, DAMMA, FATHA, IMALA, KASRA, MADDAH, SHADDA, SMALL_WAW, SMALL_YEH, SUKUN, TANWIN, TASHIL,
                   VOWELS, HAMZA_ABOVE, letters, plain, skel)


@lru_cache(maxsize=None)
def _rx(name: str) -> re.Pattern:
    return re.compile(lexicon(name)["pattern"])


# --- ṣilah, madd, the word-shape tags ---------------------------------------------------------------------------------

def root_ha(w: str) -> bool:
    """A hāʾ of the root, not the pronoun (wafi 68): the word is on the old engine's list (mushaf_data.usul.ROOT_HA)."""
    return bool(_rx("root_ha").search(plain(w)))


def ha_yaa(w: str) -> bool:
    """عليهم، إليهم، لديهم with a wāw or fāʾ before (wafi 51; mushaf_data.usul.HA_YAA)."""
    return bool(_rx("ha_yaa").match(plain(w)))


def inner_munfasil(cls: list[str]) -> int | None:
    """The index of a yāʾ of the vocative or a hāʾ of tanbīh at a word's start (after a wāw or fāʾ, or the interrogative
    hamzah), its dagger alif with a maddah, before a hamzah (also one eased in a farsh text: wafi 94, 236), else None.
    (mushaf_data.usul._inner_munfasil)"""
    k = 1 if len(cls) > 2 and cls[0][0] in "وفأ" and len(cls[0]) == 2 else 0
    if len(cls) < k + 2:
        return None
    c, n = cls[k], cls[k + 1]
    if c[0] in "يه" and FATHA in c and DAGGER in c and MADDAH in c and \
            (n[0] in "ءأإؤئ" or (n[0] == "ـ" and HAMZA_ABOVE in n) or (n[0] == "ا" and TASHIL in n)):
        return k
    return None


def hafs_small_zaida(slot: str) -> bool:
    """Ḥafṣ's word keeps its yāʾ zāʾidah written small after the kasrah (27:36), not a pronoun's ṣilah a reading adds.
    (mushaf_data.usul._hafs_small_zaida)"""
    return bool(re.search("ِۦَ?[ۖ-ۜ۞۩]*$", sources.words().get(slot, "")))


# the two madd keys that change no text (docs/history-usul-model.md, "Stage 0, part 1"): the old engine finds them on the word's
# text before the uṣūl, and so do these (base.py tags the letter; the rules in rules.py ask the key)

def madd_arid(cls: list[str]) -> int | None:
    """The index of the cluster before the last when a stop on the word makes a madd ʿāriḍ there: a madd letter (or a
    dagger alif) before the last letter, which the stop makes sākin (ٱلۡعَٰلَمِينَ, نَسۡتَعِينُ); not before a hamzah (that
    is muttaṣil); else None. (the madd_arid branch of mushaf_data.usul.detect)"""
    if len(cls) >= 3 and cls[-1][0] not in "ءأؤئ" and HAMZA_ABOVE not in cls[-1]:
        pm, pp = cls[-2], cls[-3]
        if (pm[0] == "ا" and not set(pm[1:]) & VOWELS and FATHA in pp) or \
                (pm[0] == "و" and not set(pm[1:]) & VOWELS and SUKUN not in pm and DAMMA in pp) or \
                (pm[0] == "ي" and not set(pm[1:]) & VOWELS and SUKUN not in pm and KASRA in pp) or \
                (DAGGER in pm):
            return len(cls) - 2
    return None


def lin_hamz(cls: list[str]) -> int | None:
    """The index of the first līn letter before a hamzah in its word (شَيۡءٍ, سَوۡءَةَ): a sākin wāw or yāʾ after a fatḥah,
    before a hamzah letter, or a hamzah on a tatweel; else None. (the lin_hamz half of
    mushaf_data.usul._find_sakt_shay_lin_hamz)"""
    for k in range(1, len(cls) - 1):
        if cls[k][0] in "وي" and SUKUN in cls[k] and FATHA in cls[k - 1] and \
                (cls[k + 1][0] in "ءأئؤـ" and (HAMZA_ABOVE in cls[k + 1] or cls[k + 1][0] != "ـ")):
            return k
    return None


# --- the hamz stratum -------------------------------------------------------------------------------------------------

def fa_hamzah_after_damm(cls: list[str]) -> int | None:
    """A maftūḥah hamzah on a wāw, the word's fāʾ, after a ḍammah on an imperfect's or participle's letter, with only
    prefixes before (wafi 99). (mushaf_data.usul._fa_hamzah_after_damm)"""
    k = next((k for k, c in enumerate(cls) if k and c[0] == "ؤ" and FATHA in c), None)
    if k is None or DAMMA not in cls[k - 1] or cls[k - 1][0] not in "يتنأم":
        return None
    pre = "".join(c[0] for c in cls[:k - 1])
    return k if re.fullmatch("[وف]?(?:ل|ٱل|ب)?", pre) else None


# what may follow a hamzah that is the word's lām: a verb's ending, then pronouns (mushaf_data.cases.LAM_TAIL)
LAM_TAIL = re.compile("(?:تموا|تمو|تما|تم|تن|ت|نا|وا|و)?(?:هما|هم|هن|ها|ه|كما|كم|كن|ك|نا|ني|ون|ين)*ا?")
PREP = {"ب": {"ِ"}, "ل": {"َ", "ِ"}, "ك": {"َ"}}
MUDARI = "يتنمأ"


def sakin_hamzah(word: str) -> tuple[bool, str | None]:
    """(the word's first sākin hamzah after its first letter comes right after its prefixes, i.e. is its fāʾ; the letters
    after it). Prefixes, in order: the istifhām أَ, a conjunction وَ فَ, a preposition بِ لِ كَ (only with three letters
    left) or the future سَ or the command لۡ, the article, an imperfect or participle letter, the istafʿala سۡتَ.
    (False, None) when there is no sākin hamzah. (mushaf_data.cases.sakin_hamzah)"""
    from .text import clusters
    raw = [c for c in clusters(word) if c]
    ham = lambda c: c[0] in "أإؤئء" or "ٔ" in c  # noqa: E731
    pos = next((i for i, c in enumerate(raw) if i and ham(c) and "ۡ" in c), None)
    if pos is None:
        return False, None
    count = lambda cs: sum(1 for c in cs if c[0] not in "اٱـ" or ham(c))  # noqa: E731
    k = 0
    if raw[k][0] == "أ" and "َ" in raw[k] and k + 1 < pos and raw[k + 1][0] in MUDARI + "وف":
        k += 1
    if k < pos and raw[k][0] in "وف" and len(raw) - k > 2 and "َ" in raw[k]:
        k += 1
    if k + 1 < pos and raw[k][0] in PREP and set(raw[k][1:]) - {"ّ"} <= PREP[raw[k][0]] and count(raw[k + 1:]) >= 3:
        k += 1
    elif k < pos and raw[k][0] == "س" and "َ" in raw[k] and raw[k + 1][0] in MUDARI:
        k += 1
    elif k < pos and raw[k][0] == "ل" and "ۡ" in raw[k] and raw[k + 1][0] in MUDARI:
        k += 1
    while k < pos and raw[k][0] in "اٱ":
        k += 1
    if k < pos and raw[k][0] == "ل" and ("ۡ" in raw[k] or len(raw[k]) == 1) and \
            any(c[0] == "ٱ" for c in raw[:k]) or (k and k < pos and raw[k][0] == "ل" and raw[k - 1][0] == "ل"):
        k += 1
    if k < pos and raw[k][0] in MUDARI and set(raw[k][1:]) & {"َ", "ُ"}:
        k += 1
    if k + 1 < pos and raw[k][0] == "س" and "ۡ" in raw[k] and raw[k + 1][0] == "ت":
        k += 2
    tail = "".join("ي" if c[0] == "ى" else c[0] + ("ا" if "ٰ" in c else "")
                   for c in raw[pos + 1:] if c[0] not in "ـ")
    return k == pos, re.sub("[^ء-ي]", "", tail)


def ibdal_sakin_case(word: str) -> int:
    """The ibdal_sakin table's case of the word's sākin hamzah: 0 its fāʾ, 1 its ʿayn, 2 its lām (only endings after it),
    -1 none. (mushaf_data.cases.case_for("ibdal_sakin", word, -1))"""
    fa, tail = sakin_hamzah(word)
    if fa:
        return 0
    if tail is not None and LAM_TAIL.fullmatch(tail):
        return 2
    if tail is not None:
        return 1
    return -1


# --- the idghām stratum: iltiqāʾ al-sākinayn --------------------------------------------------------------------------

@lru_cache(maxsize=1)
def iltiqa_arid() -> frozenset[str]:
    """The second words the iltiqa_sakinayn table names as ʿāriḍ ḍamm (wafi 215): its listed entries of that case, as
    data/usul/iltiqa_sakinayn.yaml has them. (mushaf_data.usul._iltiqa_arid)"""
    out = set()
    for e in sources.usul_table("iltiqa_sakinayn").get("listed") or []:
        if str(e.get("case", "")).startswith("the ḍamm of the third letter is ʿāriḍ"):
            out |= {w.split()[-1] for w in e["words"]}
    return frozenset(out)


def wasl_damm(nw: str) -> bool:
    """`nw` opens with a hamzat waṣl that takes ḍamm at the start, its third letter with a lāzim ḍamm (wafi 214): not
    the article, not a noun's case vowel or a hamzah's (only a pronoun or a hamzah after the third letter), not the
    table's ʿāriḍ words. The next-word half of mushaf_data.usul._iltiqa."""
    if not nw.startswith("ٱ"):
        return False
    ncl = letters(nw)
    if len(ncl) < 4 or set(ncl[1][1:]) & (VOWELS | {SHADDA}) or ncl[1][0] == "ل" or DAMMA not in ncl[2]:
        return False
    rest = ncl[3:]
    if (rest[0][0] == "ه" and len(rest) <= 2) or rest[0][0] in "ءأؤئإ":
        return False
    return plain(nw) not in iltiqa_arid()


@lru_cache(maxsize=1)
def sakin_stems() -> frozenset[str]:
    """The words of Ḥafṣ's text that end in a sākin or bare letter, as (clusters up to the last) + the last letter: a word
    ending in a kasrah is a first sākin only if the same word is written elsewhere without a vowel on its last letter
    (قُلِ ← قُلۡ). (mushaf_data.usul._sakin_stems)"""
    out = set()
    for w in sources.words().values():
        cl = letters(w)
        if cl and not set(cl[-1][1:]) & (VOWELS | {SHADDA}) and cl[-1][0] not in "اى":
            out.add("".join(cl[:-1]) + cl[-1][0])
    return frozenset(out)


# --- the imālah stratum -----------------------------------------------------------------------------------------------

# an attached pronoun (mushaf_data.usul._PRONOUN; أَرَىٰكَهُمۡ: two; هَدَىٰنِ: the yāʾ dropped)
PRONOUN = re.compile("^(?:ك|كم)?(?:ه|هما|هم|ها|هن|ك|كما|كم|كن|نا|ني|ن)$")
SUFFIX = re.compile(r"(?:هما|هم|ها|هن|ه|كم)$")   # (mushaf_data.cases.SUFFIX)


def raa_ya(w: str) -> bool:
    """The past verb رأى written with a yāʾ (53:11, 53:18). (mushaf_data.usul._raa_ya)"""
    return re.sub("[ً-ٰٟۖ-ۭـ]", "", w) == "رأى"


def ya_before_pronoun(cls: list[str]) -> int | None:
    """The index of an alif maqṣūrah written ىٰ followed by an attached pronoun and nothing else, else None.
    (mushaf_data.usul._ya_before_pronoun)"""
    for k in range(1, len(cls) - 1):
        if cls[k][0] == "ى" and DAGGER in cls[k]:
            rest = "".join(c[0] for c in cls[k + 1:] if c[0] not in (SMALL_WAW, SMALL_YEH))
            if PRONOUN.match(rest):
                return k
            return None
    return None


def _dagger_faala_pronoun(w: str, cls: list[str]) -> int | None:
    """The letter before a dagger alif + an attached pronoun, in a word of the fuʿlā list (2:273), else None.
    (mushaf_data.usul._dagger_faala_pronoun)"""
    for k in range(1, len(cls) - 1):
        if DAGGER in cls[k] and cls[k][0] not in "ىا" and \
                PRONOUN.match("".join(c[0] for c in cls[k + 1:] if c[0] not in (SMALL_WAW, SMALL_YEH))):
            return k if faala(w) else None
    return None


def imala_finds(w: str, cls: list[str]) -> list[tuple[str, int | None]]:
    """(category, at) for each of the old imālah detectors that finds the word, in the old order: _find_imala_adra,
    _fawatih_ra, _ra, _nas, _kafirin, _ya, _word_lists (mushaf_data.usul). The fawātiḥ letters and رأى are base.py's."""
    out = []
    p = plain(w)
    # imala_adra: أدرى wherever and however it comes (wafi 285)
    if re.match("^[وف]?ل?(?:ا|أ)دري(?:كم|ك|كما)$", p) and any(c[0] == "ر" for c in cls):
        out.append(("imala_adra", None))
    # imala_fawatih_ra: the openings الر / المر (wafi 284)
    if p in ("الر", "المر"):
        out.append(("imala_fawatih_ra", None))
    # imala_ra: an alif (or dagger alif) before a final rāʾ with kasrah, nothing but a pronoun after it; not a sākin root
    # letter after the rāʾ (17:64), not الجوار nor تمار (wafi 151-152), not a root letter with a tanwīn (11:12)
    for k in range(len(cls) - 1):
        alif_here = DAGGER in cls[k] or (k + 1 < len(cls) and cls[k + 1] == "ا")
        ra_at = k + 1 if DAGGER in cls[k] else k + 2
        if alif_here and ra_at < len(cls) and cls[ra_at][0] == "ر" and (KASRA in cls[ra_at] or set(cls[ra_at][1:]) & {"ٍ", "ٖ", "ࣲ"}) \
                and not (ra_at + 1 < len(cls) and SUKUN in cls[ra_at + 1]) \
                and not re.fullmatch("[وفل]?الجوار|[وف]?تمار", p) \
                and not any(set(c[1:]) & (TANWIN | {"ۢ", "ۭ"}) for c in cls[ra_at + 1:]) \
                and (all(c[0] in "همكۥ" for c in cls[ra_at + 1:])
                     or PRONOUN.match("".join(c[0] for c in cls[ra_at + 1:] if c[0] not in (SMALL_WAW, SMALL_YEH)))):
            out.append(("imala_ra", None))
            break
    # imala_nas: the word الناس itself in the genitive (wafi 154)
    if re.fullmatch("[وفب]?(?:ال|لل)ناس", p) and KASRA in cls[-1]:
        out.append(("imala_nas", None))
    # imala_kafirin: كافرين with its kāf's dagger alif
    if "كفرين" in "".join(c[0] for c in cls) and any(DAGGER in c and c[0] == "ك" for c in cls):
        out.append(("imala_kafirin", None))
    out += _imala_ya(w, cls)
    # the word-list imālah (the books' lists: wafi 150-151, 153-154, 230): the pronoun's ṣilah letter is no letter of the word
    sk_word = "".join(c[0] for c in cls if c[0] not in (SMALL_WAW, SMALL_YEH))
    for cat, rx in word_imala():
        if rx.match(sk_word):
            out.append((cat, None))
    return out


def _imala_ya(w: str, cls: list[str]) -> list[tuple[str, int | None]]:
    """imala_ya, imala_ya_ra: the alif of dhawāt al-yāʾ (a final alif maqṣūrah, before a pronoun too, the fiʿlā with a
    dagger, الحوايا, the faʿlā words written with an alif after the yāʾ). (mushaf_data.usul._find_imala_ya)"""
    last = cls[-1]
    tanwin = set(last[1:]) & TANWIN
    if raa_ya(w):
        return []
    alif_maqsura = last[0] == "ى" and not set(last[1:]) & VOWELS and len(cls) >= 2 and \
        (DAGGER in last or FATHA in cls[-2] or DAGGER in cls[-2])
    if alif_maqsura and not tanwin and not set(cls[-2][1:]) & TANWIN:
        ra = len(cls) >= 2 and cls[-2][0] == "ر"   # after rāʾ: its own rule (wafi 147-148)
        return [("imala_ya_ra" if ra else "imala_ya", None)]
    if (k := _dagger_faala_pronoun(w, cls)) is not None:
        return [("imala_ya", k)]   # (wafi 141)
    if (k := ya_before_pronoun(cls)) is not None:
        return [("imala_ya_ra" if cls[k - 1][0] == "ر" else "imala_ya", k - 1)]   # (wafi 140)
    if re.fullmatch("[وف]?الحوايا", plain(w)):
        return [("imala_ya", len(cls) - 2)]   # (wafi 141: among the faʿālā words, dhawāt al-yāʾ)
    if last.replace(MADDAH, "") in ("ا", "آ") and len(cls) >= 2 and cls[-2][0] == "ي" and FATHA in cls[-2]:
        if faala(w):   # (the faʿlā words written with an alif after the yāʾ: wafi 150)
            return [("imala_ya", None)]
    return []


@lru_cache(maxsize=1)
def word_imala() -> list[tuple[str, re.Pattern]]:
    """(category, pattern) of the word-list imālah (data/statements/lexicon.yaml `word_imala`; mushaf_data.usul.WORD_IMALA)."""
    return [(e["category"], re.compile(e["pattern"])) for e in lexicon("word_imala")["entries"]]


def fawatih_letters(w: str) -> list[tuple[str, int]]:
    """(category, cluster) for each letter of an opening whose name's alif is tilted (wafi 284-285; idah 141, 144;
    data/statements/lexicon.yaml `fawatih_letters`, mushaf_data.usul.FAWATIH_LETTERS); [] for any other word."""
    return [(c, k) for c, k in lexicon("fawatih_letters")["openings"].get(plain(w), ())]


def imala_mark(cat: str, cls: list[str], at: int | None = None) -> list[str]:
    """The clusters with the dot below (U+065C) on the letter before the alif, as the old transform of `cat` writes it
    (Ḥafṣ's own sign U+06EA there replaced, not doubled). (mushaf_data.usul._imala)"""
    def dot(k):
        cls[k] = cls[k][0] + "".join(m for m in cls[k][1:] if m not in (FATHA, "۪")) + IMALA

    if cat == "imala_listed" and re.fullmatch("[وف]?ترا?ءا", plain("".join(cls))):
        dot(next(k for k, c in enumerate(cls) if c[0] == "ر"))   # 26:61 in waṣl (wafi 146)
        return cls
    if cat == "imala_listed":   # the word's last alif (or dagger or ى) before the longest pronoun ending
        letters_from = lambda b: "".join(c[0] for c in cls[b:] if c[0] not in (SMALL_WAW, SMALL_YEH))  # noqa: E731
        body = next((b for b in range(1, len(cls)) if PRONOUN.match(letters_from(b))), len(cls))
        ks = [k for k in range(body) if (k or DAGGER in cls[k]) and (cls[k][0] in "اى" or DAGGER in cls[k])
              and not (cls[k][0] == "ا" and k and set(cls[k - 1][1:]) & TANWIN)]
        if ks:
            k = ks[-1]
            dot(k if DAGGER in cls[k] and cls[k][0] not in "اى" else k - 1)
        return cls
    if at is not None:
        k = ya_before_pronoun(cls)
        dot(k - 1 if k is not None else at)
    elif cat in ("imala_ya", "imala_ya_ra"):
        dot(len(cls) - 2)
    elif cat in ("imala_jaa_shaa", "imala_zad", "imala_fiil"):
        k = next((k for k in range(len(cls) - 1) if cls[k + 1][0] == "ا"), None)
        if k is not None:
            dot(k)
    elif cat == "imala_duri_kisai":
        ks = [k for k in range(len(cls) - 1) if DAGGER in cls[k] or cls[k + 1] == "ا"]
        if ks:
            dot(ks[-1])
    elif cat == "imala_tawrah":
        dot(next(k for k in range(1, len(cls)) if cls[k][0] == "ى") - 1)
    elif cat == "imala_nas":
        dot(len(cls) - 3)
    else:
        for k in range(len(cls) - 1):
            if DAGGER in cls[k] or cls[k + 1] == "ا":
                if cat == "imala_ra":
                    ra_at = k + 1 if DAGGER in cls[k] else k + 2
                    if not (ra_at < len(cls) and cls[ra_at][0] == "ر"):
                        continue
                dot(k)
                break
    return cls


# --- the imālah facts of a word (mushaf_data.cases, mushaf_data.occurrences) -------------------------------------------

def stem(word: str) -> str:
    """The skeleton without a pronoun suffix (prefixes left). (mushaf_data.cases.stem)"""
    return SUFFIX.sub("", skel(word))


def _hskel(word: str) -> str:
    """skel with every hamzah kept as ء. (mushaf_data.cases.hskel)"""
    from .text import fold
    w = re.sub("آ(?=[ً-ٟۖ-ۭ]*$)", "ا", word)   # a final آ is a madd alif
    w = re.sub("[أإؤئٔ]", "ء", w).replace("آ", "ء")
    return re.sub("[^ء-ي]|[اـ]", "", fold(w).replace("ى", "ي"))


def _bare(word: str) -> str:
    """Letters only, a dagger alif as an alif, but not the one on an alif maqṣūrah. (mushaf_data.cases._bare)"""
    w = re.sub("[ً-ٟۖ-ۭ]", "", word)
    return w.replace("ىٰ", "ى").replace("ٰ", "ا")


def _ends_alif(word: str) -> bool:
    return _bare(word)[-1:] in ("ا", "آ")


@lru_cache(maxsize=1)
def _faala_skeletons() -> frozenset[tuple[str, bool]]:
    """The fuʿlā list (data/statements/lexicon.yaml `faala`) as (skeleton, ends in an alif), and the muṣḥaf's سيمى
    (7:46, 7:48) for the list's سيما. (mushaf_data.cases.faala's _FAALA_SK)"""
    out = {(_hskel(w[2:] if w.startswith("ال") else w), _ends_alif(w)) for w in lexicon("faala")["words"]}
    out.add((_hskel("سيمى"), False))
    return frozenset(out)


def faala(word: str) -> bool:
    """A word on fuʿlā / faʿlā / fiʿlā of wafi 150's list: its skeleton ends in one of the list's after prefixes only,
    and it ends as that word does; not أَوۡلَىٰ (afʿal). (mushaf_data.cases.faala)"""
    if re.match("^(?:[وف]َ)?أَوۡلَى", word):
        return False
    st = SUFFIX.sub("", _hskel(word))
    alif = _ends_alif(SUFFIX.sub("", _bare(word)))
    return any(st.endswith(f) and a == alif and len(st) - len(f) <= 3 and set(st[: len(st) - len(f)]) <= set("وفبلكي")
               for f, a in _faala_skeletons())


def never_mumal(hafs_word: str, slot: str = "") -> bool:
    """One of the five words whose alif is never tilted (wafi 142-143; data/statements/lexicon.yaml `never_mumal`), by its
    letters with a wāw or fāʾ before; a word of its `only_at` (by skeleton) only in those āyāt.
    (mushaf_data.occurrences.imala_excluded)"""
    only = lexicon("never_mumal")["only_at"]
    if skel(hafs_word) in only:
        return ":".join(slot.split(":")[:2]) in only[skel(hafs_word)]
    p = re.sub("[ً-ٰٟۖ-ۭـ]", "", hafs_word)
    p = re.sub("[أإآٱ]", "ا", p).replace("ى", "ي")
    words = set(lexicon("never_mumal")["words"])
    return p in words or (p[:1] in ("و", "ف") and p[1:] in words)
