"""Base words (docs/usul-model.md §5.1): each spine word's segments with Ḥafṣ's uṣūl un-applied for the three families
(yāʾ al-iḍāfah, ṣilah, madd), and the tags the rules need (the hamz stratum's too: his hamzahs are already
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
ikhfāʾ marks): those are rule families not un-applied; the base plus his values gives the spine back.

A tag is a fact about a letter, never about a rāwī (`TAGS` says where each comes from; `KIND` sorts them).
Where a fact is known only from a listed place or a table, the places are read from
data/statements/tags.yaml (mushaf_model/base_tags.py); where it is known from a pattern, the pattern is in
mushaf_model/patterns.py, and the word lists it reads are data/statements/lexicon.yaml. Nothing here is typed from memory.
"""
from __future__ import annotations

import re
from functools import lru_cache

from . import patterns as P
from . import sources
from .base_tags import places, ras_ay_tags
from .decode import decode
from .segments import Seg, Word
from .text import DAGGER, HAMZA_ABOVE, MADDAH, SHADDA, TANWIN, letters, plain
from .write import clusters as seg_clusters

# tag → where it comes from
TAGS = {
    "pronoun_ha": "a word-final hāʾ the spine writes a ṣilah letter after; a word-final hāʾ with a vowel (no tanwīn) that "
                  "is not a root hāʾ (lexicon root_ha, the list of root hāʾ words); and the hāʾ of "
                  "every silah_ha listed place",
    "silah_listed": "the pronoun hāʾ of a silah_ha listed place (يؤده، فألقه، أرجه …; silah_ha.yaml)",
    "mim_jam": "a word-final mīm of the plural pronoun: sākin, after a kāf or tāʾ with ḍammah or a hāʾ with ḍammah or "
               "kasrah, not the verb حكم",
    "ya_idafa": "the yāʾ of a yāʾ al-iḍāfah listed place (ya_idafa.yaml)",
    "ya_absent": "a yāʾ al-iḍāfah Ḥafṣ drops (his word ends in its kasrah): the yāʾ is added neutral (the same list)",
    "inner_munfasil": "the small alif of the vocative yāʾ or the hāʾ of tanbīh, joined in writing to a hamzah "
                      "(patterns.inner_munfasil): a madd across a word boundary inside one written word",
    "idkhal": "the small alif a farsh text writes between a word's first hamzah (with a vowel) and a second hamzah: the "
              "alif al-faṣl of an idkhāl, as hamz.py's hamzatayn act writes it: not a muttaṣil (rules.find_muttasil); "
              "none in the spine (FARSH_ONLY)",
    "article": "a hamzat al-waṣl followed by a lām (ٱل…): the yāʾ al-iḍāfah's case «before hamzat waṣl with lām al-taʿrīf» "
               "reads it from the next word's first segment",
    "badal_listed": "a badal found only from the badal table's listed entries (الآن، آلآن after the naql; "
                    "badal.yaml): the word's hamzah",
    "madd_harfi": "a letter of a sūrah's opening letters whose name the spine draws with a madd sign (the "
                  "sakt_huruf words: an āyah's first word with no vowel); the madd of the letter's name",
    # the hamz stratum (rules in hamz.py)
    "fawatih": "every letter of a sūrah's opening letters (the same words as madd_harfi: the sakt of the letters)",
    "hamz_ayn": "the word's first sākin hamzah (not the first letter) is its ʿayn (patterns.ibdal_sakin_case, the "
                "ibdal_sakin table's case 1: بِئۡسَ)",
    "hamz_lam": "the word's first sākin hamzah is its lām (case_for, the table's case 2: جِئۡتَ); neither tag: its fāʾ, case 0",
    "fa_damm": "a maftūḥah hamzah on a wāw that is the word's fāʾ after a ḍammah (patterns.fa_hamzah_after_damm: "
               "يُؤَاخِذُ; hamz_mufrad's case 0)",
    "wasl_istifham": "the article's hamzat al-waṣl after the istifhām's hamzah, written as the alif with the madd sign "
                     "(ءَآلذَّكَرَيۡنِ): the alif",
    "hamz_mufrad_listed": "the first letter of a word of hamz_mufrad's listed entries",
    "hamzatayn_listed": "the first letter of a word the hamzatayn table lists where Ḥafṣ reads one hamzah "
                        "(ءَامَنتُم)",
    "naql_listed": "the first letter of a word of the naql table's one-word entries (ردءا)",
    "hadhf_listed": "the first letter of a word of hadhf_damm's listed entries",
    # the idghām stratum (rules in idgham.py)
    "before_basmalah": "the final nūn sākinah or tanwīn of a sūrah's last word, sūrahs 1-113 but 8: the spine writes its "
                       "ḍabṭ for the basmalah's bāʾ (the iqlāb)",
    "kabir_listed": "every letter of a word at a place of idgham_kabir's listed entries for al-Sūsī's idghām "
                    "the table's letters merged only there",
    "saghir_listed": "the first letter of a named word of the idghām ṣaghīr inside one word "
                     "(لبثت، أخذتم …, and the openings يس، ن)",
    "saghir_pair": "the first letter of either word of a named pair of the idghām ṣaghīr across two words "
                   "(يرد ثواب، اركب معنا …: saghir_letters.yaml `named`)",
    "merged_before": "a word's first letter whose shaddah, in the spine word at its slot, is the agreed idghām of the "
                     "word before's last letter into it (wafi 134-135): the shaddah left on it after the nūn's and the "
                     "named pairs' are taken off. A farsh text's own shaddah where the spine has none is not tagged",
    "wasl_damm": "a hamzat waṣl whose third letter has a lāzim ḍamm, so that a sākin before it meets it (the next-word "
                 "half of the iltiqāʾ, patterns.wasl_damm: not the article, not an ʿāriḍ ḍamm, not the table's "
                 "ʿāriḍ words)",
    "sakin_stem": "a word's last letter that ends the word sākin elsewhere in the spine (patterns.sakin_stems): "
                  "its kasrah before a hamzat waṣl is the iltiqāʾ's",
    "iltiqa_aw": "the last letter of أو (the iltiqa_sakinayn table's own case)",
    "iltiqa_qul": "the last letter of قل (the iltiqa_sakinayn table's own case)",
    # the word-shape leftovers (rules in shape.py)
    "ha_yaa": "the first letter of عليهم، إليهم، لديهم (lexicon ha_yaa, ha_mim_jam's case 0)",
    "ha_dropped": "the first letter of a word at ha_mim_jam's listed places whose yāʾ the jazm dropped",
    "ya_zaida": "the last letter of a word at the ya_zaida table's places",
    "ya_zaida_hafs": "the same, where Ḥafṣ keeps the yāʾ written small (patterns.hafs_small_zaida: ءَاتَىٰنِۦَ)",
    # the imālah stratum (rules in imala.py): on the letter that takes the imālah sign, the word's lexical class as
    # found in the word's own text (patterns.imala_finds), and the facts its case needs
    "imala:<class>": "the letter whose fatḥah the imālah sign replaces (or the letter of a name in the openings), for one "
                     "class: the category (imala_ya, imala_ya_ra, imala_ra, imala_nas, imala_kafirin, "
                     "imala_adra, imala_fawatih_*, imala_jaa_shaa, imala_zad, imala_fiil, imala_duri_kisai, imala_tawrah), "
                     "raa_ya (رأى written with yāʾ), raa_verb / raa_verb_pronoun (the past verb رءا, with or without a "
                     "pronoun), imala_listed (a word of the imālah table's listed entries); "
                     "«:at» where the alif is inside the word (before a pronoun); «:void» where "
                     "no letter is marked (the tag is then on the word's first letter). The target "
                     "letter is the one the sign is drawn on (patterns.imala_mark)",
    "imala_stop:<class>": "the letter before a final ى after a tanwīn (هُدٗى), the hamzah of تراءا (26:61, the class "
                          "imala_listed_stop, its own key): imālah at a stop only",
    "imala_hamza": "the hamzah of the verb رأى (its second letter taking imālah)",
    "never_mumal": "the five words whose alif is never tilted (wafi 142-143; lexicon never_mumal, patterns.never_mumal)",
    "faala": "a word of the fuʿlā / faʿlā / fiʿlā list (wafi 150; lexicon faala, patterns.faala): alif al-taʾnīth",
    "verb_yahya": "the verb يحيى, dhawāt al-yāʾ and not the fuʿlā name",
    "ras_ay:<count>": "an āyah's last word in one of the eleven sūrahs (wafi 146) by that verse count",
    "ha_end": "a word whose letters end in ها (the feminine pronoun of the ruʾūs al-āy, wafi 148-149)",
    "stem_ra": "the word's stem has a rāʾ before its last letter (patterns.stem; after a rāʾ, ذوات الراء)",
    "alif_end": "the word ends in an alif or ى (the alif dropped before a sākin in waṣl, wafi 155-156)",
    "sura_end": "every letter of a sūrah's last word: the reading joins nothing across two sūrahs (the "
                "default: the basmalah or the sakt; waṣl there is a wajh of some readers, wafi 47): rules.Ctx.sura_end, "
                "read by every rule that joins a word to the next (the munfaṣil, idghām, ghunnah, naql, two hamzahs)",
    "taraa": "تراءا (26:61's word): the listed imālah of its rāʾ in waṣl (wafi 146), not the waṣl case",
    # the two madd keys that change no text (rules in rules.py)
    "arid": "the madd letter (or dagger alif) before a word's last letter, not before a hamzah: a stop on the word makes "
            "the madd ʿāriḍ there (patterns.madd_arid)",
    "lin": "a līn letter (a sākin wāw or yāʾ after a fatḥah) before a hamzah in its word, the word's first (patterns.lin_hamz)",
}


# the inventory of TAGS (docs/usul-model.md, "Step 3: statements"): where each tag's fact comes from.
#   a  the word's own segments or letters, or its place in the spine: computed here, or by a pattern of patterns.py
#   b  a place list or a table: read from data/statements/tags.yaml (base_tags.places)
#   c  a word list: read from data/statements/lexicon.yaml (base_tags.lexicon), with the pattern of patterns.py that
#      reads it
KIND = {
    "pronoun_ha": "c: lexicon root_ha (and b: silah_listed's places; a: a written ṣilah letter)",
    "silah_listed": "b", "mim_jam": "a", "ya_idafa": "b", "ya_absent": "b (ya_idafa's places, the word's last vowel)",
    "inner_munfasil": "a: patterns.inner_munfasil", "idkhal": "a", "article": "a", "badal_listed": "b",
    "madd_harfi": "a", "fawatih": "a",
    "hamz_ayn": "a: patterns.ibdal_sakin_case",
    "hamz_lam": "a: patterns.ibdal_sakin_case",
    "fa_damm": "a: patterns.fa_hamzah_after_damm", "wasl_istifham": "a",
    "hamz_mufrad_listed": "b", "hamzatayn_listed": "b", "naql_listed": "b", "hadhf_listed": "b", "before_basmalah": "a",
    "kabir_listed": "b", "saghir_listed": "b", "saghir_pair": "b", "merged_before": "a",
    "wasl_damm": "a: patterns.wasl_damm, its ʿāriḍ words from lexicon iltiqa_arid",
    "sakin_stem": "a: patterns.sakin_stems, over the spine",
    "iltiqa_aw": "a", "iltiqa_qul": "a", "ha_yaa": "c: lexicon ha_yaa", "ha_dropped": "b",
    "ya_zaida": "b", "ya_zaida_hafs": "a: patterns.hafs_small_zaida, the spine word's own small yāʾ",
    "imala:<class>": "a: patterns.imala_finds, raa_ya, imala_mark; c: lexicon word_imala, fawatih_letters; "
                     "b: the class imala_listed",
    "imala_stop:<class>": "a", "imala_hamza": "a: patterns.raa_ya, the رأى class's hamzah",
    "never_mumal": "c: lexicon never_mumal, patterns.never_mumal",
    "faala": "c: lexicon faala, patterns.faala", "verb_yahya": "b",
    "ras_ay:<count>": "b", "ha_end": "a", "stem_ra": "a: patterns.stem", "alif_end": "a",
    "sura_end": "a", "taraa": "a",
    "arid": "a: patterns.madd_arid",
    "lin": "a: patterns.lin_hamz",
}


def _plain_text(w: str) -> str:
    return plain(w)


def _tag(s: Seg, *names: str) -> Seg:
    return s.but(tags=s.tags | set(names))


def _is_fawatih(slot: str, w: str) -> bool:
    """The sakt_huruf words: an āyah's first word with no vowel."""
    from .text import DAGGER, SHADDA, SUKUN, VOWELS
    cls = letters(w)
    return slot.endswith(":1") and not any(set(c[1:]) & (VOWELS | {SUKUN, "ْ", SHADDA, DAGGER}) for c in cls)


def _inner_munfasil_seg(w: str, segs: list[Seg]) -> int | None:
    """The segment of the inner munfaṣil (its cluster index mapped to the small alif drawn in it). The
    pattern also asks for the madd sign on the small alif, which is the madd rule's own mark: a text written without it
    (a farsh text: يا أبتَ) is read as if it had it, so the tag does not depend on the ḍabṭ being un-applied."""
    cls = letters(w)
    k = P.inner_munfasil(cls)
    for at in (0, 1):
        if k is not None or at >= len(cls) or MADDAH in cls[at]:
            continue
        k = P.inner_munfasil(cls[:at] + [cls[at] + MADDAH] + cls[at + 1:])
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
    """The mīm of the plural pronoun, read on segments."""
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
    """For each text cluster of `w` (pause signs out), its first segment's index."""
    cls = letters(w)
    groups = seg_clusters(segs)
    if len(groups) != len(cls):
        raise AssertionError(f"{w!r}: {len(groups)} segment clusters, {len(cls)} text clusters")
    out, k = [], 0
    for g in groups:
        out.append(k)
        k += len(g)
    return out


def _hamz_tags(slot: str, w: str, segs: list[Seg], fawatih: bool) -> None:
    """The hamz stratum's tags (TAGS), in place, from the word's text."""
    if fawatih:
        for i, s in enumerate(segs):
            segs[i] = _tag(s, "fawatih")
    j = next((j for j in range(1, len(segs)) if segs[j].hamzah is not None and segs[j].sukun), None)
    if j is not None:
        k = P.ibdal_sakin_case(w)
        if k in (1, 2):
            segs[j] = _tag(segs[j], "hamz_ayn" if k == 1 else "hamz_lam")
    cls = letters(w)
    start = None
    k = P.fa_hamzah_after_damm(cls)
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
def _idgham_places() -> tuple[frozenset, frozenset, frozenset]:
    """The places of the idghām stratum's tags (the last word of a sūrah before a basmalah, kabir_listed,
    saghir_listed)."""
    W = sources.words()
    last = {}
    for s in W:
        last[s.split(":")[0]] = s
    basmalah = frozenset(v for k, v in last.items() if int(k) <= 113 and k != "8")
    return basmalah, places("kabir_listed"), places("saghir_listed")


@lru_cache(maxsize=1)
def _word_before() -> dict[str, str]:
    """slot → the spine word before it in its āyah (an āyah's first word has none: a passage may start there, without
    the word before)."""
    order = list(sources.words())
    return {b: a for a, b in zip(order, order[1:]) if a.split(":")[:2] == b.split(":")[:2]}


def _after_nun(slot: str) -> bool:
    """The spine word at `slot` follows, in its āyah, a word ending in a nūn sākinah or tanwīn (idgham.final_nun; no sakt
    on it, not an opening letter's name): its first letter's shaddah is that idghām, taken off here (the dabt rule writes
    it). Read per word, when a base word is made: only the words of the passages read are decoded."""
    from .idgham import final_nun
    a = _word_before().get(slot)
    if a is None:
        return False
    W = sources.words()
    pa = decode(W[a])
    j = final_nun(list(pa))
    return j is not None and not pa[j].sakt and not _is_fawatih(a, W[a])


@lru_cache(maxsize=None)
def _saghir_merged() -> tuple[frozenset, frozenset]:
    """The named pairs of the idghām ṣaghīr across two words (saghir_letters.yaml `named`, both words saghir_pair) that
    Ḥafṣ's text writes merged (اركب معنا 11:42, يلهث ذلك 7:176): (the first words, whose last letter takes its sukūn
    here, and the second words, whose first letter's shaddah is taken off here); the rule writes the idghām."""
    from .idgham import _saghir_table
    W = sources.words()
    order = list(W)
    saghir = places("saghir_pair")
    pairs = (_saghir_table().get("named") or {}).get("pairs") or []
    firsts, seconds = set(), set()
    for a, b in zip(order, order[1:]):
        if a not in saghir or b not in saghir or a.split(":")[0] != b.split(":")[0]:
            continue
        la, lb = letters(W[a]), letters(W[b])
        if la and lb and len(la[-1]) == 1 and SHADDA in lb[0] and [la[-1], lb[0][0]] in pairs:
            firsts.add(a)
            seconds.add(b)
    return frozenset(firsts), frozenset(seconds)


def _spine_opens_doubled(slot: str) -> bool:
    """The spine word at `slot` opens with a shaddah: no word opens with a doubled letter of its own, so it is the word
    before's last letter merged into it (tag merged_before). A slot the spine does not have: False."""
    w = sources.words().get(slot)
    cls = letters(w) if w else []
    return bool(cls) and SHADDA in cls[0]


def _shape_places() -> tuple[frozenset, frozenset]:
    return places("ha_dropped"), places("ya_zaida")


def _shape_tags(slot: str, w: str, segs: list[Seg]) -> None:
    dropped, zaida = _shape_places()
    if P.ha_yaa(w):
        segs[0] = _tag(segs[0], "ha_yaa")
    if slot in dropped:
        segs[0] = _tag(segs[0], "ha_dropped")
    if slot in zaida:
        segs[-1] = _tag(segs[-1], "ya_zaida", *(["ya_zaida_hafs"] if P.hafs_small_zaida(slot) else []))


def _idgham_tags(slot: str, w: str, segs: list[Seg]) -> None:
    """The idghām stratum's tags (TAGS) and its neutral ḍabṭ, in place."""
    from .idgham import FULL, final_nun, neutral
    basmalah, kabir, saghir = _idgham_places()
    if not segs:
        return
    j = final_nun(segs)
    if j is not None:
        if not segs[j].sakt and not segs[j].alt:
            segs[j] = neutral(segs[j])
        if slot in basmalah:
            segs[j] = _tag(segs[j], "before_basmalah")
    if segs[0].rasm in FULL and segs[0].shadda and _after_nun(slot):
        segs[0] = segs[0].but(shadda=False)
    if slot in kabir:
        segs[:] = [_tag(s, "kabir_listed") for s in segs]
    if slot in saghir:
        segs[0] = _tag(segs[0], "saghir_listed")
    if slot in places("saghir_pair"):
        segs[0] = _tag(segs[0], "saghir_pair")
        firsts, seconds = _saghir_merged()
        if slot in firsts and not segs[-1].vowel and not segs[-1].sukun:
            segs[-1] = segs[-1].but(sukun=True)
        if slot in seconds and segs[0].shadda:
            segs[0] = segs[0].but(shadda=False)
    if segs[0].shadda and not segs[0].wasl and _spine_opens_doubled(slot):
        segs[0] = _tag(segs[0], "merged_before")
    _shape_tags(slot, w, segs)
    if segs[0].wasl and P.wasl_damm(w):
        segs[0] = _tag(segs[0], "wasl_damm")
    cls = letters(w)
    start = _cluster_start(w, segs) if cls else []
    if len(cls) > 1 and cls[-1][0] in "\u06e5\u06e6" and cls[-2][0] == "\u0647":
        cls, start = cls[:-1], start[:-1]   # (a written ṣilah letter is the ṣilah rule's: the hāʾ ends the word)
    if cls:
        k = start[-1]
        tags = []
        if "".join(cls[:-1]) + cls[-1][0] in P.sakin_stems():
            tags.append("sakin_stem")
        p = plain(w)
        if p == "او":
            tags.append("iltiqa_aw")
        elif p == "قل":
            tags.append("iltiqa_qul")
        if tags:
            segs[k] = _tag(segs[k], *tags)


def _imala_places() -> frozenset[str]:
    return places("imala_listed")


def _imala_targets(w: str, cls: list[str]) -> list[tuple[str, int | None, int | None, int | None]]:
    """(class, at, the cluster the sign marks, the hamzah's cluster for رأى) for each imālah pattern that finds the word,
    read with a next word that is not a hamzat waṣl (the class is the pattern's category; the verb رءا is found with any next word, so its class is the pattern's).
    `cls` is letters(w); a function of the text alone, kept per text (a new list each call)."""
    return list(_imala_targets_of(w))


@lru_cache(maxsize=1 << 16)
def _imala_targets_of(w: str) -> tuple:
    cls = letters(w)
    out = [(cat, at, _imala_target(cat, list(cls), at), None) for cat, at in P.imala_finds(w, cls)]
    kr = next((k for k, c in enumerate(cls) if c[0] == "ر"), None)
    if P.raa_ya(w):
        out.append(("raa_ya", None, kr, _raa_hamzah(cls, kr)))
    elif re.fullmatch("[وف]?رءا(?:[كه]|ها|هم|ك)?", plain(w).replace("ي", "ا")) and cls[0][0] in "روف":
        pron = bool(re.search("(?:ك|ه|ها|هم)$", plain(w)))
        out.append(("raa_verb_pronoun" if pron else "raa_verb", None, kr, _raa_hamzah(cls, kr)))
    return tuple(out)


def _raa_hamzah(cls: list[str], kr: int | None) -> int | None:
    """The hamzah of رأى after its rāʾ."""
    if kr is None:
        return None
    return next((k for k in range(kr + 1, len(cls)) if cls[k][0] in "ءأ" or HAMZA_ABOVE in cls[k]), None)


def _imala_target(cat: str, cls: list[str], at: int | None) -> int | None:
    """The cluster `cat` marks in `cls`, or None where it marks none."""
    if cat in ("imala_fawatih_ra", "imala_adra"):
        return next((k for k, c in enumerate(cls) if c[0] == "ر"), None)
    if cat.startswith("imala_fawatih_"):
        return at if at is not None and at < len(cls) else None
    try:
        new = P.imala_mark(cat, list(cls), at)
    except StopIteration:
        return None
    ks = [k for k in range(len(cls)) if new[k] != cls[k]]
    if len(ks) > 1:
        raise AssertionError(f"{cat}: {len(ks)} clusters marked")
    return ks[0] if ks else None


def _imala_tags(slot: str, w: str, segs: list[Seg]) -> None:
    """The imālah stratum's tags (TAGS), in place, from the word's text."""
    cls = letters(w)
    if not cls or not segs:
        return
    found = _imala_targets(w, cls)
    if slot.count(":") == 2 and slot.split(":")[1:] == ["1", "1"]:   # an opening is the sūrah's first word
        for cat, k in P.fawatih_letters(w):
            found.append((cat, k, _imala_target(cat, list(cls), k), None))
    stop_ya = None
    if len(cls) >= 2 and cls[-1][0] == "ى" and set(cls[-2][1:]) & TANWIN:
        stop_ya = ("imala_ya_ra" if cls[-2][0] == "ر" else "imala_ya", len(cls) - 2)
    listed = slot in _imala_places()
    if not found and stop_ya is None and not listed:
        return
    start = _cluster_start(w, segs)
    gate = sources.passage().get(slot) or sources.words().get(slot, "")   # (the gate reads Ḥafṣ's word)
    word = {"never_mumal": P.never_mumal(gate, slot), "faala": P.faala(w), "verb_yahya": slot in places("verb_yahya"),
            "ha_end": re.sub("[^ء-ي]", "", w).endswith("ها"),
            "stem_ra": P.stem(w)[-2:-1] == "ر",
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
    if "taraa" in facts:   # its hamzah at a stop, a key of its own (budur 232: the rāʾ in both states, the hamzah at
        # the stop; al-Kisāʾī the hamzah alone, Warsh fatḥ or taqlīl of the hamzah, wafi 147-148)
        put(next(k for k, c in enumerate(cls) if c[0] in "ءأ"), "imala_stop:imala_listed_stop")


# the tags of the two madd keys that change no text and of the idkhāl alif
NEW_TAGS = frozenset({"arid", "lin", "idkhal"})
# the tags only a farsh text's word carries (no spine word has the letters they read): idkhal
FARSH_ONLY = frozenset({"idkhal"})


def _madd_tags(w: str, segs: list[Seg]) -> None:
    """The tags of the two madd keys that change no text (`arid`, `lin`), in place, from the word's text
    (before the uṣūl)."""
    cls = letters(w)
    ka, kl = P.madd_arid(cls), P.lin_hamz(cls)
    if ka is None and kl is None:
        return
    start = _cluster_start(w, segs)
    if ka is not None:
        group = range(start[ka], start[ka + 1] if ka + 1 < len(start) else len(segs))
        j = next((j for j in group if segs[j].small == "alif"), start[ka]) if DAGGER in cls[ka] else start[ka]
        segs[j] = _tag(segs[j], "arid")
    if kl is not None:
        segs[start[kl]] = _tag(segs[start[kl]], "lin")


def make(slot: str, w: str) -> Word:
    """The base word of a spine word `w` at `slot`."""
    word = decode(w)
    segs = list(word)
    fawatih = _is_fawatih(slot, w)
    _imala_tags(slot, w, segs)
    _hamz_tags(slot, w, segs, fawatih)
    _idgham_tags(slot, w, segs)
    _madd_tags(w, segs)
    inner = _inner_munfasil_seg(w, segs)
    if inner is not None:
        segs[inner] = _tag(segs[inner], "inner_munfasil")
    if len(segs) > 2 and segs[0].hamzah is not None and segs[0].vowel and segs[1].small == "alif" \
            and segs[2].hamzah is not None:   # (an idkhāl a farsh text writes: TAGS)
        segs[1] = _tag(segs[1], "idkhal")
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
            and (not P.root_ha(w) or listed_ha):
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
    last = {}
    for s in sources.words():
        last[s.split(":")[0]] = s
    return frozenset(last.values())


@lru_cache(maxsize=None)
def _base(slot: str) -> Word:
    return make(slot, sources.words()[slot])


def base(slot: str) -> Word:
    """The base word of a spine slot (a fresh copy: rules may change it)."""
    return _base(slot).copy()


def tag_counts(slots=None) -> dict[str, int]:
    """How many spine words carry each tag (all of them, or `slots`)."""
    out = {t: 0 for t in TAGS}
    families = {t.split("<")[0]: t for t in TAGS if "<" in t}   # (imala:<class>: every tag that starts imala:)
    for s in slots or sources.words():
        seen = set().union(*(x.tags for x in _base(s))) if _base(s) else set()
        for t in seen | {families[f] for t in seen for f in families if t.startswith(f)}:
            if t in out:
                out[t] += 1
    return out
