"""The base words' tags as the code at 123851c computed them, with the old engine (`mushaf_data`): the oracle of
`python3 tools/model_parity.py --part tags` and tests/test_model_text.py (docs/history-usul-model.md, "Before the swap, part 2").

This is mushaf_model/base.py's `make` at 123851c, unchanged but for its imports (absolute) and the tag tables (TAGS,
KIND) left out: every detector and list it calls is the old engine's. The run-time model computes the same tags without
the old engine (mushaf_model/patterns.py, base_tags.lexicon); the comparison says they agree word for word. It goes
with the old engine at the swap (step 6).
"""
from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mushaf_model.base_tags import places, ras_ay_tags  # noqa: E402
from mushaf_model.decode import decode  # noqa: E402
from mushaf_model.segments import Seg, Word  # noqa: E402
from mushaf_model.write import clusters as seg_clusters  # noqa: E402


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


def _ya_places() -> frozenset[str]:
    return places("ya_idafa")


def _badal_places() -> frozenset[str]:
    return places("badal_listed")


def _silah_places() -> frozenset[str]:
    return places("silah_listed")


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


def _listed_hamz() -> dict[str, frozenset]:
    return {t: places(t) for t in ("hamz_mufrad_listed", "hamzatayn_listed", "naql_listed", "hadhf_listed")}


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
    from mushaf_data.spine import words
    from mushaf_model.idgham import final_nun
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
    return basmalah, places("kabir_listed"), places("saghir_listed"), frozenset(after)


def _shape_places() -> tuple[frozenset, frozenset]:
    return places("ha_dropped"), places("ya_zaida")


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
    from mushaf_model.idgham import FULL, final_nun, neutral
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


def _imala_places() -> frozenset[str]:
    return places("imala_listed")


def _imala_targets(w: str, cls: list[str]) -> list[tuple[str, int | None, int | None, int | None]]:
    """(class, at, the cluster the old transform marks, the hamzah's cluster for رأى) for each imālah detector of the old
    engine that finds the word, read with a next word that is not a hamzat waṣl (the class is the detector's category,
    before mushaf_data.cases.refine; the verb رءا is found with any next word, so its class is the pattern's)."""
    import re
    from mushaf_data import usul as U
    out = []
    x = U._Word([("w", w), ("n", "ب")], 0, "w", w, "n", "ب", cls, cls[-1], set(cls[-1][1:]) & U.TANWIN)
    finds = (U._find_imala_adra, U._find_imala_fawatih_ra, U._find_imala_ra, U._find_imala_nas, U._find_imala_kafirin,
             U._find_imala_ya, U._find_imala_word_lists)
    for f in finds:
        for o in f(x):
            out.append((o.cat, o.at, _imala_target(o.cat, list(cls), o.at), None))
    kr = next((k for k, c in enumerate(cls) if c[0] == "ر"), None)
    if U._raa_ya(w):
        out.append(("raa_ya", None, kr, _raa_hamzah(cls, kr)))
    elif re.fullmatch("[وف]?رءا(?:[كه]|ها|هم|ك)?", U._plain(w).replace("ي", "ا")) and cls[0][0] in "روف":
        pron = bool(re.search("(?:ك|ه|ها|هم)$", U._plain(w)))
        out.append(("raa_verb_pronoun" if pron else "raa_verb", None, kr, _raa_hamzah(cls, kr)))
    return out


def _raa_hamzah(cls: list[str], kr: int | None) -> int | None:
    """The hamzah of رأى after its rāʾ (mushaf_data.usul._apply_imala_raa)."""
    from mushaf_data.usul import HAMZA_ABOVE
    if kr is None:
        return None
    return next((k for k in range(kr + 1, len(cls)) if cls[k][0] in "ءأ" or HAMZA_ABOVE in cls[k]), None)


def _imala_target(cat: str, cls: list[str], at: int | None) -> int | None:
    """The cluster the old transform of `cat` marks in `cls` (mushaf_data.usul._apply_imala_ra_name, _apply_imala_fawatih_letter,
    _imala), or None where it marks none."""
    from mushaf_data.usul import _imala
    if cat in ("imala_fawatih_ra", "imala_adra"):
        return next((k for k, c in enumerate(cls) if c[0] == "ر"), None)
    if cat.startswith("imala_fawatih_"):
        return at if at is not None and at < len(cls) else None
    try:
        new = _imala(cat, list(cls), at)
    except StopIteration:
        return None
    ks = [k for k in range(len(cls)) if new[k] != cls[k]]
    if len(ks) > 1:
        raise AssertionError(f"{cat}: {len(ks)} clusters marked")
    return ks[0] if ks else None


def _imala_tags(slot: str, w: str, segs: list[Seg]) -> None:
    """The imālah stratum's tags (TAGS), in place, from the word's text as the old engine's detectors read it."""
    import re
    from mushaf_data.cases import faala, stem
    from mushaf_data.occurrences import imala_excluded
    from mushaf_data.text import clusters
    from mushaf_data.usul import FAWATIH_LETTERS, TANWIN, _core, _plain
    cls = [c for c in (_core(c) for c in clusters(w)) if c]
    if not cls or not segs:
        return
    found = _imala_targets(w, cls)
    if slot.count(":") == 2 and slot.split(":")[1:] == ["1", "1"]:   # an opening is the sūrah's first word
        for cat, k in FAWATIH_LETTERS.get(_plain(w), ()):
            found.append((cat, k, _imala_target(cat, list(cls), k), None))
    stop_ya = None
    if len(cls) >= 2 and cls[-1][0] == "ى" and set(cls[-2][1:]) & TANWIN:
        stop_ya = ("imala_ya_ra" if cls[-2][0] == "ر" else "imala_ya", len(cls) - 2)
    listed = slot in _imala_places()
    if not found and stop_ya is None and not listed:
        return
    start = _cluster_start(w, segs)
    from mushaf_data.spine import passage, words
    gate = passage().get(slot) or words().get(slot, "")   # (the old gate reads Ḥafṣ's word, mushaf_data.generate.book_gate)
    word = {"never_mumal": imala_excluded(gate, slot), "faala": faala(w), "verb_yahya": slot in places("verb_yahya"),
            "ha_end": re.sub("[^ء-ي]", "", w).endswith("ها"),
            "stem_ra": stem(w)[-2:-1] == "ر",
            "alif_end": bool(re.search("[ىا][ٰ]?[ً-ٟۖ-ۭ]*$", w)),
            "taraa": bool(re.fullmatch("[وف]?ترا?ءا", re.sub("[^ء-ي]", "", w)))}
    facts = {k for k, v in word.items() if v}
    if slot.count(":") == 2 and slot[0].isdigit():
        facts |= {t for t in ras_ay_tags() if slot in places(t)}

    def put(k: int | None, name: str) -> None:
        j = start[k] if k is not None else 0
        segs[j] = _tag(segs[j], name + ("" if k is not None else ":void"), *facts)

    for cat, at, k, kh in found:
        put(k, f"imala:{cat}" + (":at" if at is not None else ""))
        if kh is not None:
            segs[start[kh]] = _tag(segs[start[kh]], "imala_hamza")
    if stop_ya is not None:
        put(stop_ya[1], f"imala_stop:{stop_ya[0]}")
    if listed:
        put(_imala_target("imala_listed", list(cls), None), "imala:imala_listed")


def make(slot: str, w: str) -> Word:
    """The base word of a spine word `w` at `slot`."""
    from mushaf_data.usul import ROOT_HA
    word = decode(w)
    segs = list(word)
    fawatih = _is_fawatih(slot, w)
    _imala_tags(slot, w, segs)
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
    if slot in _sura_ends():
        segs = [_tag(x, "sura_end") for x in segs]
    return Word(segs)   # bare: the boundary signs are the sign set's (signs.py, §5.7), not the word's



@lru_cache(maxsize=1)
def _sura_ends() -> frozenset[str]:
    from mushaf_data.spine import words
    last = {}
    for s in words():
        last[s.split(":")[0]] = s
    return frozenset(last.values())



# --- the comparison (tools/model_parity.py --part tags; tests/test_model_text.py) --------------------------------------

def farsh_inputs() -> list[tuple[str, str]]:
    """Every (slot, text) the farsh variants hand base.make: each data/farsh_text group's text as variants.make builds it
    (its mīm's ṣilah taken off) and as variants.lexical does (as typed); texts variants.problems lists are left out."""
    from mushaf_data.api import text_index
    from mushaf_model import variants as V
    from mushaf_model.write import write
    out = []
    for slot, e in text_index().items():
        for g in e.get("groups") or []:
            if not g.get("text"):
                continue
            try:
                w, _ = V.normalise(slot, g["text"])
            except V.VariantError:
                continue
            for t in (write(V._silah_mim(w)), write(w)):
                if (slot, t) not in out:
                    out.append((slot, t))
    return out


def _made(fn, slot: str, w: str):
    try:
        return fn(slot, w)
    except Exception as e:   # (both must refuse a word the same way)
        return f"{type(e).__name__}: {e}"


def without_new_tags(word: Word) -> Word:
    """The run-time base word without the tags added after 123851c (mushaf_model.base.NEW_TAGS: the madd keys' `arid` and
    `lin`, and `idkhal` of a farsh text, docs/history-usul-model.md "Stage 0, part 1"), which this oracle does not compute: they are proved against the old
    engine's occurrences by `tools/model_parity.py --part sites`."""
    from mushaf_model.base import NEW_TAGS
    return Word([s.but(tags=s.tags - NEW_TAGS) if s.tags & NEW_TAGS else s for s in word])


def differences(pairs) -> list[tuple[str, str, str]]:
    """(slot, text, what differs) for each (slot, text) whose base word the run-time model (mushaf_model.base.make) builds
    otherwise than this oracle: other segments, or other tags on a segment (the tags added since, NEW_TAGS, left out)."""
    from mushaf_model import base
    out = []
    for slot, w in pairs:
        a, b = _made(make, slot, w), _made(lambda s_, w_: without_new_tags(base.make(s_, w_)), slot, w)
        if a == b:
            continue
        if isinstance(a, str) or isinstance(b, str) or len(a) != len(b):
            out.append((slot, w, f"oracle {a!r} model {b!r}"))
            continue
        d = [f"{j}: oracle-only {sorted(x.tags - y.tags)} model-only {sorted(y.tags - x.tags)}"
             if x.but(tags=frozenset()) == y.but(tags=frozenset()) else f"{j}: segment {x} / {y}"
             for j, (x, y) in enumerate(zip(a, b)) if x != y]
        out.append((slot, w, "; ".join(d)))
    return out
