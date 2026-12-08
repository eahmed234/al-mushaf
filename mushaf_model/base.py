"""Base words (docs/usul-model.md §5.1): each spine word's segments with Ḥafṣ's uṣūl un-applied for the three families
of the spike (yāʾ al-iḍāfah, ṣilah, madd), and the tags the rules need (the hamz stratum's too: his hamzahs are already
the base, so nothing of it is un-applied).

Un-applied:

  madd       no madd sign on a letter. A madd sign on a hamzah (أٓ) stays: it writes the alif after the hamzah, the same
             for every reader, not a length (the badal is read on it, never drawn).
  ṣilah      no ṣilah letter: the small wāw or yāʾ after a word-final pronoun hāʾ is taken off.
  yāʾ        at a yāʾ al-iḍāfah, the yāʾ has no vowel, no sukūn and no madd sign (neutral); where Ḥafṣ drops it (his word
             ends in the kasrah), a neutral yāʾ is added after the kasrah, so that dropping is a value like the others.

No boundary sign: the pause signs, the sajdah sign and its overline are a sign set's (signs.py, §5.7); the writer is
given the set.

Everything else of Ḥafṣ's text stays as the spine writes it (his imālah of 11:41, his tas-hīl, his sakt, his idghām and
ikhfāʾ marks): those are rule families not un-applied, and the round trip of `tools/model_parity.py` proves the base
plus his values gives the spine back.

A tag is a fact about a letter, never about a rāwī (`TAGS` says where each comes from). Where the old engine knows a
fact only from a listed place, the list is read from the existing data (mushaf_data.usul_tables); where it knows it
from a pattern in its code, the pattern is reused as it is (mushaf_data.usul). Nothing here is typed from memory.
"""
from __future__ import annotations

import re
from functools import lru_cache

from .decode import decode
from .segments import Seg, Word
from .write import clusters as seg_clusters

# tag → where it comes from
TAGS = {
    "pronoun_ha": "a word-final hāʾ the spine writes a ṣilah letter after; a word-final hāʾ with a vowel (no tanwīn) that "
                  "is not a root hāʾ (mushaf_data.usul.ROOT_HA, the old engine's list of root hāʾ words); and the hāʾ of "
                  "every silah_ha listed place (usul_tables._silah_listed_places)",
    "silah_listed": "the pronoun hāʾ of a silah_ha listed place (يؤده، فألقه، أرجه …; usul_tables._silah_listed_places from "
                    "data/usul/silah_ha.yaml)",
    "mim_jam": "a word-final mīm of the plural pronoun: sākin, after a kāf or tāʾ with ḍammah or a hāʾ with ḍammah or "
               "kasrah, not the verb حكم (the old engine's detector, mushaf_data.usul._find_silah_mim)",
    "ya_idafa": "the yāʾ of a yāʾ al-iḍāfah listed place (usul_tables._ya_places from data/usul/ya_idafa.yaml)",
    "ya_absent": "a yāʾ al-iḍāfah Ḥafṣ drops (his word ends in its kasrah): the yāʾ is added neutral (the same list)",
    "inner_munfasil": "the small alif of the vocative yāʾ or the hāʾ of tanbīh, joined in writing to a hamzah "
                      "(mushaf_data.usul._inner_munfasil): a madd across a word boundary inside one written word",
    "article": "a hamzat al-waṣl followed by a lām (ٱل…): the yāʾ al-iḍāfah's case «before hamzat waṣl with lām al-taʿrīf» "
               "reads it from the next word's first segment",
    "badal_listed": "a badal the old engine finds only from the badal table's listed entries (الآن، آلآن after the naql; "
                    "usul_tables._badal_listed_places from data/usul/badal.yaml): the word's hamzah",
    "madd_harfi": "a letter of a sūrah's opening letters whose name the spine draws with a madd sign (the old engine's "
                  "sakt_huruf words: an āyah's first word with no vowel); the madd of the letter's name",
    # the hamz stratum (rules in hamz.py)
    "fawatih": "every letter of a sūrah's opening letters (the same words as madd_harfi: the sakt of the letters)",
    "hamz_ayn": "the word's first sākin hamzah (not the first letter) is its ʿayn (mushaf_data.cases.case_for, the "
                "ibdal_sakin table's case 1: بِئۡسَ)",
    "hamz_lam": "the word's first sākin hamzah is its lām (case_for, the table's case 2: جِئۡتَ); neither tag: its fāʾ, case 0",
    "fa_damm": "a maftūḥah hamzah on a wāw that is the word's fāʾ after a ḍammah (mushaf_data.usul._fa_hamzah_after_damm: "
               "يُؤَاخِذُ; hamz_mufrad's case 0)",
    "wasl_istifham": "the article's hamzat al-waṣl after the istifhām's hamzah, written as the alif with the madd sign "
                     "(ءَآلذَّكَرَيۡنِ; the old detector's pattern, mushaf_data.usul._find_hamzatayn_wasl): the alif",
    "hamz_mufrad_listed": "the first letter of a word of hamz_mufrad's listed entries (usul_tables._hamz_mufrad_places)",
    "hamzatayn_listed": "the first letter of a word the hamzatayn table lists where Ḥafṣ reads one hamzah "
                        "(usul_tables._hamzatayn_listed_places: ءَامَنتُم)",
    "naql_listed": "the first letter of a word of the naql table's one-word entries (usul_tables._naql_listed_places: ردءا)",
    "hadhf_listed": "the first letter of a word of hadhf_damm's listed entries (usul_tables._hadhf_damm_places)",
    # the idghām stratum (rules in idgham.py)
    "before_basmalah": "the final nūn sākinah or tanwīn of a sūrah's last word, sūrahs 1-113 but 8: the spine writes its "
                       "ḍabṭ for the basmalah's bāʾ (the iqlāb)",
    "kabir_listed": "every letter of a word at a place of idgham_kabir's listed entries for al-Sūsī's idghām "
                    "(mushaf_data.usul._mutaq_places): the table's letters merged only there",
    "saghir_listed": "the first letter of a named word of the idghām ṣaghīr inside one word "
                     "(usul_tables._saghir_word_places: لبثت، أخذتم …, and the openings يس، ن)",
    "wasl_damm": "a hamzat waṣl whose third letter has a lāzim ḍamm, so that a sākin before it meets it (the next-word "
                 "half of mushaf_data.usul._iltiqa: not the article, not an ʿāriḍ ḍamm, not the table's ʿāriḍ words)",
    "sakin_stem": "a word's last letter that ends the word sākin elsewhere in the spine (mushaf_data.usul._sakin_stems): "
                  "its kasrah before a hamzat waṣl is the iltiqāʾ's",
    "iltiqa_aw": "the last letter of أو (the iltiqa_sakinayn table's own case)",
    "iltiqa_qul": "the last letter of قل (the iltiqa_sakinayn table's own case)",
    # the word-shape leftovers (rules in shape.py)
    "ha_yaa": "the first letter of عليهم، إليهم، لديهم (mushaf_data.usul.HA_YAA, ha_mim_jam's case 0)",
    "ha_dropped": "the first letter of a word at ha_mim_jam's listed places whose yāʾ the jazm dropped "
                  "(usul_tables._ha_dropped_places)",
    "ya_zaida": "the last letter of a word at the ya_zaida table's places (usul_tables._ya_zaida_places)",
    "ya_zaida_hafs": "the same, where Ḥafṣ keeps the yāʾ written small (mushaf_data.usul._hafs_small_zaida: ءَاتَىٰنِۦَ)",
}


def _plain_text(w: str) -> str:
    from mushaf_data.usul import _plain
    return _plain(w)


def _tag(s: Seg, *names: str) -> Seg:
    return s.but(tags=s.tags | set(names))


def _is_fawatih(slot: str, w: str) -> bool:
    """The old engine's sakt_huruf words (mushaf_data.usul._find_sakt_huruf): an āyah's first word with no vowel."""
    from mushaf_data.text import clusters
    from mushaf_data.usul import DAGGER, SHADDA, SUKUN, VOWELS, _core
    cls = [c for c in (_core(c) for c in clusters(w)) if c]
    return slot.endswith(":1") and not any(set(c[1:]) & (VOWELS | {SUKUN, "ْ", SHADDA, DAGGER}) for c in cls)


def _inner_munfasil_seg(w: str, segs: list[Seg]) -> int | None:
    """The segment of the old engine's inner munfaṣil (its cluster index mapped to the small alif drawn in it). The old
    pattern also asks for the madd sign on the small alif, which is the madd rule's own mark: a text written without it
    (a farsh text: يا أبتَ) is read as if it had it, so the tag does not depend on the ḍabṭ being un-applied."""
    from mushaf_data.text import clusters
    from mushaf_data.usul import MADDAH, _core, _inner_munfasil
    cls = [c for c in (_core(c) for c in clusters(w)) if c]
    k = _inner_munfasil(cls)
    for at in (0, 1):
        if k is not None or at >= len(cls) or MADDAH in cls[at]:
            continue
        k = _inner_munfasil(cls[:at] + [cls[at] + MADDAH] + cls[at + 1:])
        k = k if k == at else None
    if k is None:
        return None
    groups = seg_clusters(segs)
    if len(groups) != len(cls):
        raise AssertionError(f"{w!r}: {len(groups)} segment clusters, {len(cls)} text clusters")
    start = sum(len(g) for g in groups[:k])
    j = next(start + i for i, s in enumerate(groups[k]) if s.small == "alif")
    return j


@lru_cache(maxsize=1)
def _ya_places() -> dict[str, list[str]]:
    from mushaf_data import usul_tables
    return usul_tables._ya_places()


@lru_cache(maxsize=1)
def _badal_places() -> frozenset[str]:
    from mushaf_data import usul_tables
    return frozenset(usul_tables._badal_listed_places())


@lru_cache(maxsize=1)
def _silah_places() -> frozenset[str]:
    from mushaf_data import usul_tables
    return frozenset(usul_tables._silah_listed_places())


_HUKM = re.compile("(?:^|[وفل])[يتنا]?حكم$")


def _mim_jam(w: str, segs: list[Seg]) -> bool:
    """The old detector's shape (mushaf_data.usul._find_silah_mim) on segments."""
    if len(segs) < 2:
        return False
    last, prev = segs[-1], segs[-2]
    if last.rasm != "م" or last.vowel is not None:
        return False
    pron = (prev.rasm in ("ك", "ت") and prev.vowel == "u") or (prev.rasm == "ه" and prev.vowel in ("u", "i"))
    return pron and not _HUKM.search(_plain_text(w))


@lru_cache(maxsize=1)
def _listed_hamz() -> dict[str, frozenset]:
    from mushaf_data import usul_tables as T
    return {"hamz_mufrad_listed": frozenset(T._hamz_mufrad_places()),
            "hamzatayn_listed": frozenset(T._hamzatayn_listed_places()),
            "naql_listed": frozenset(T._naql_listed_places()),
            "hadhf_listed": frozenset(T._hadhf_damm_places())}


def _cluster_start(w: str, segs: list[Seg]) -> list[int]:
    """For each text cluster of `w` (pause signs out, as the old detectors read it), its first segment's index."""
    from mushaf_data.text import clusters
    from mushaf_data.usul import _core
    cls = [c for c in (_core(c) for c in clusters(w)) if c]
    groups = seg_clusters(segs)
    if len(groups) != len(cls):
        raise AssertionError(f"{w!r}: {len(groups)} segment clusters, {len(cls)} text clusters")
    out, k = [], 0
    for g in groups:
        out.append(k)
        k += len(g)
    return out


def _hamz_tags(slot: str, w: str, segs: list[Seg], fawatih: bool) -> None:
    """The hamz stratum's tags (TAGS), in place, from the word's text as the old engine's patterns read it."""
    from mushaf_data.cases import case_for
    from mushaf_data.text import clusters
    from mushaf_data.usul import MADDAH, _core, _fa_hamzah_after_damm
    if fawatih:
        for i, s in enumerate(segs):
            segs[i] = _tag(s, "fawatih")
    j = next((j for j in range(1, len(segs)) if segs[j].hamzah is not None and segs[j].sukun), None)
    if j is not None:
        k = case_for("ibdal_sakin", w, -1)
        if k in (1, 2):
            segs[j] = _tag(segs[j], "hamz_ayn" if k == 1 else "hamz_lam")
    cls = [c for c in (_core(c) for c in clusters(w)) if c]
    start = None
    k = _fa_hamzah_after_damm(cls)
    if k is not None:
        start = _cluster_start(w, segs)
        segs[start[k]] = _tag(segs[start[k]], "fa_damm")
    if len(cls) > 2 and cls[0][0] == "ء" and cls[1][0] == "ا" and MADDAH in cls[1] and cls[2][0] == "ل":
        start = start or _cluster_start(w, segs)
        segs[start[1]] = _tag(segs[start[1]], "wasl_istifham")
    for tag, places in _listed_hamz().items():
        if slot in places and segs:
            segs[0] = _tag(segs[0], tag)


@lru_cache(maxsize=None)
def _idgham_places() -> tuple[frozenset, frozenset, frozenset, frozenset]:
    """The places of the idghām stratum's tags, and the spine words whose first letter's shaddah is the idghām of the
    nūn sākinah or tanwīn ending the spine word before (taken off here: the dabt rule writes it)."""
    from mushaf_data import usul_tables as T
    from mushaf_data.spine import words
    from mushaf_data.usul import _mutaq_places
    from .idgham import final_nun
    W = words()
    order = list(W)
    last = {}
    for s in order:
        last[s.split(":")[0]] = s
    basmalah = frozenset(v for k, v in last.items() if int(k) <= 113 and k != "8")
    after = set()
    for a, b in zip(order, order[1:]):
        if a.split(":")[:2] != b.split(":")[:2]:
            continue   # (an āyah's first word keeps it: a passage may start there, without the word before)
        pa = decode(W[a])
        j = final_nun(list(pa))
        if j is not None and not pa[j].sakt and not _is_fawatih(a, W[a]):
            after.add(b)
    return basmalah, frozenset(_mutaq_places()), frozenset(T._saghir_word_places()), frozenset(after)


@lru_cache(maxsize=None)
def _shape_places() -> tuple[frozenset, frozenset]:
    from mushaf_data import usul_tables as T
    return frozenset(T._ha_dropped_places()), frozenset(T._ya_zaida_places())


def _shape_tags(slot: str, w: str, segs: list[Seg]) -> None:
    from mushaf_data.usul import HA_YAA, _hafs_small_zaida, _plain
    dropped, zaida = _shape_places()
    if HA_YAA.match(_plain(w)):
        segs[0] = _tag(segs[0], "ha_yaa")
    if slot in dropped:
        segs[0] = _tag(segs[0], "ha_dropped")
    if slot in zaida:
        segs[-1] = _tag(segs[-1], "ya_zaida", *(["ya_zaida_hafs"] if _hafs_small_zaida(slot) else []))


def _idgham_tags(slot: str, w: str, segs: list[Seg]) -> None:
    """The idghām stratum's tags (TAGS) and its neutral ḍabṭ, in place."""
    from mushaf_data.text import clusters
    from mushaf_data.usul import _core, _iltiqa, _plain, _sakin_stems
    from .idgham import FULL, final_nun, neutral
    basmalah, kabir, saghir, after = _idgham_places()
    if not segs:
        return
    j = final_nun(segs)
    if j is not None:
        if not segs[j].sakt and not segs[j].alt:
            segs[j] = neutral(segs[j])
        if slot in basmalah:
            segs[j] = _tag(segs[j], "before_basmalah")
    if slot in after and segs[0].rasm in FULL and segs[0].shadda:
        segs[0] = segs[0].but(shadda=False)
    if slot in kabir:
        segs[:] = [_tag(s, "kabir_listed") for s in segs]
    if slot in saghir:
        segs[0] = _tag(segs[0], "saghir_listed")
    _shape_tags(slot, w, segs)
    if segs[0].wasl and _iltiqa(["نٌ"], w) == "iltiqa_sakinayn_tanwin":
        segs[0] = _tag(segs[0], "wasl_damm")
    cls = [c for c in (_core(c) for c in clusters(w)) if c]
    start = _cluster_start(w, segs) if cls else []
    if len(cls) > 1 and cls[-1][0] in "\u06e5\u06e6" and cls[-2][0] == "\u0647":
        cls, start = cls[:-1], start[:-1]   # (a written ṣilah letter is the ṣilah rule's: the hāʾ ends the word)
    if cls:
        k = start[-1]
        tags = []
        if "".join(cls[:-1]) + cls[-1][0] in _sakin_stems():
            tags.append("sakin_stem")
        p = _plain(w)
        if p == "او":
            tags.append("iltiqa_aw")
        elif p == "قل":
            tags.append("iltiqa_qul")
        if tags:
            segs[k] = _tag(segs[k], *tags)


def make(slot: str, w: str) -> Word:
    """The base word of a spine word `w` at `slot`."""
    from mushaf_data.usul import ROOT_HA
    word = decode(w)
    segs = list(word)
    fawatih = _is_fawatih(slot, w)
    _hamz_tags(slot, w, segs, fawatih)
    _idgham_tags(slot, w, segs)
    inner = _inner_munfasil_seg(w, segs)
    if inner is not None:
        segs[inner] = _tag(segs[inner], "inner_munfasil")
    # madd: off every letter but a hamzah (أٓ: the alif after it)
    for i, s in enumerate(segs):
        if s.madd and s.hamzah is None:
            segs[i] = s.but(madd=False)
            if fawatih:
                segs[i] = _tag(segs[i], "madd_harfi")
    listed_ha = slot in _silah_places()
    # ṣilah: the small letter after a word-final hāʾ
    if len(segs) >= 2 and segs[-1].small in ("waw", "ya") and not segs[-1].tatweel and segs[-2].rasm == "ه" \
            and segs[-1].vowel is None:
        segs = segs[:-1]   # (the spine writes its ṣilah: a pronoun, whatever ROOT_HA says: فِتۡنَتَهُۥ 5:41)
        segs[-1] = _tag(segs[-1], "pronoun_ha")
    elif segs and segs[-1].rasm == "ه" and (segs[-1].vowel in ("i", "u") or listed_ha) and segs[-1].tanwin is None \
            and (not ROOT_HA.search(_plain_text(w)) or listed_ha):
        segs[-1] = _tag(segs[-1], "pronoun_ha")
    if listed_ha:   # neutral: no sukūn (the rule gives the hāʾ its vowel, or sukūn); Ḥafṣ's vowel stays as the lexical one
        k = max(i for i, s in enumerate(segs) if s.rasm == "ه")
        segs[k] = _tag(segs[k].but(sukun=False), "pronoun_ha", "silah_listed")
    if segs and segs[0].wasl and len(segs) > 1 and segs[1].rasm == "ل":
        segs[0] = _tag(segs[0], "article")
    if _mim_jam(w, segs):
        segs[-1] = _tag(segs[-1], "mim_jam")
    if slot in _badal_places():
        k = next((i for i, x in enumerate(segs) if x.hamzah is not None), None)
        if k is not None:
            segs[k] = _tag(segs[k], "badal_listed")
    # yāʾ al-iḍāfah
    if slot in _ya_places():
        last = segs[-1] if segs else None
        if last is not None and last.rasm == "ي" and not last.shadda:
            segs[-1] = _tag(last.but(vowel=None, sukun=False, madd=False), "ya_idafa")
        elif last is not None and last.vowel == "i" and last.rasm != "ي":
            segs.append(Seg(rasm="ي", tags=frozenset({"ya_idafa", "ya_absent"})))
    return Word(segs)   # bare: the boundary signs are the sign set's (signs.py, §5.7), not the word's


@lru_cache(maxsize=None)
def _base(slot: str) -> Word:
    from mushaf_data.spine import words
    return make(slot, words()[slot])


def base(slot: str) -> Word:
    """The base word of a spine slot (a fresh copy: rules may change it)."""
    return _base(slot).copy()


def tag_counts(slots=None) -> dict[str, int]:
    """How many spine words carry each tag (all of them, or `slots`)."""
    from mushaf_data.spine import words
    out = {t: 0 for t in TAGS}
    for s in slots or words():
        seen = set().union(*(x.tags for x in _base(s))) if _base(s) else set()
        for t in seen:
            out[t] += 1
    return out
