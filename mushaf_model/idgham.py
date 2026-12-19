"""The idghām stratum (docs/usul-model.md §5.3 (c)): what a word's last letter does before the next word's first, run
after the hamzah (b, b2: naql and the two hamzahs have settled the letters that meet) and before the madd (e).

  unmerged, mithlayn   the agreed idghām of two like letters, the first sākin (wafi 134-135), where the reading's
                word before ends otherwise than Ḥafṣ's: after a vowelled last letter the next word's first letter loses
                the doubling Ḥafṣ's text gives it (tag merged_before); a written sukūn on the letter the next word opens
                with merges into it. Engine parameters (key `dabt`), not choices.
  dabt          the ḍabṭ of a final nūn sākinah or tanwīn, read from the next word's first letter: a sukūn and the
                closed tanwīn before a throat letter, a hamzat waṣl or nothing; the small mīm before bāʾ; no sukūn and the
                open tanwīn before the other letters, with a shaddah on ر ل م ن. Base words carry it neutral (base.py);
                every reader has the same rule here (nun_sakina's iẓhār, ikhfāʾ, iqlāb; Abū Jaʿfar's ikhfāʾ before غ خ
                is not an engine category yet). The sūrah's last word reads the basmalah's bāʾ (tag before_basmalah).
  iltiqa        the final sākin before a hamzat waṣl whose third letter has a lāzim ḍamm: ḍamm or kasr (the tanwīn's
                vowel is not drawn: its site is found only); a written sukūn before a hamzat waṣl opening with kasr
                (a farsh text's): kasr.
  idgham_kabir  two vowelled letters across words, like or near (al-Sūsī's table, kabir_letters.yaml): the
                first loses its vowel, the second takes a shaddah; the mīm before bāʾ only loses its vowel.
  idgham_kabir_word, idgham_saghir_word   the same inside one word (the table's in_word rows; the named words).
  idgham_saghir the sākin letter ending a word before the next word's first letter (saghir_letters.yaml): the classes
                (the dhāl of إذ, the dāl of قد, the feminine tāʾ, the lām of هل and بل, the sākin rāʾ before lām), one key
                per group of letters met; and the near pairs the chapter names at listed places. The first letter loses
                its sukūn, the second takes a shaddah.
  ghunna        the nūn sākinah or tanwīn before wāw or yāʾ without ghunnah: the wāw or yāʾ takes a shaddah.

The merged letter is tagged `merged`: the madd stratum does not read it as the sākin of a madd lāzim (before al-Sūsī's
merged letter the madd letter has madd, tawassuṭ or qaṣr, wafi 66, a madd not drawn).

Like rules.py, a rule names no rāwī and no place: places the tables list are tags (base.TAGS: kabir_listed,
saghir_listed, saghir_pair). The letter tables are data about letters, read from data/statements/kabir_letters.yaml and
saghir_letters.yaml.
Site finding reads the words as written clusters (`_clusters`) with the pure helpers below; the places the tables list
are read from the tags.
"""
from __future__ import annotations

from .rules import Ctx, Rule, Site
from .segments import Seg, Word
from .statements import meta
from .text import DAGGER, DAMMA, FATHA, KASRA, SHADDA, SMALL_WAW, SMALL_YEH, SUKUN, TANWIN, letters, plain
from .write import clusters as seg_clusters
from .write import write

THROAT = frozenset("ءهعحغخ")
FULL = frozenset("رلمن")     # idghām with the letter doubled in writing
PART = frozenset("وي")       # idghām written without the shaddah (with ghunnah)


# --- the written clusters ---------------------------------------------------------------------------------------------

_CLUSTERS: dict = {}   # the segments' Seg.wk → _clusters' answer, as tuples (it reads no tag)


def _clusters(segs) -> tuple[list[str], list[int]]:
    """The word's text clusters as the site finders read them (pause signs out) and each one's first segment."""
    if not segs:
        return [], []
    v = _cached(segs)
    return list(v[0]), list(v[1])


def _written(segs) -> str:
    """write(Word(list(segs))): the word's text with no boundary sign (cached as `_clusters`)."""
    return _cached(segs)[2] if segs else write(Word([]))


def _cached(segs) -> tuple:
    k = tuple(s.wk for s in segs)
    v = _CLUSTERS.get(k)
    if v is None:
        text = write(Word(list(segs)))
        cls = letters(text)
        starts, n = [], 0
        for g in seg_clusters(list(segs)):
            starts.append(n)
            n += len(g)
        if len(starts) != len(cls):
            cls, starts = [], []
        if len(_CLUSTERS) > 200_000:
            _CLUSTERS.clear()
        v = _CLUSTERS[k] = (tuple(cls), tuple(starts), text)
    return v


def _listed(w, tag: str) -> bool:
    return any(tag in s.tags for s in w)


# --- ḍabṭ of the nūn sākinah and the tanwīn ---------------------------------------------------------------------------

def final_nun(segs) -> int | None:
    """The index of a word's last read letter if it is a tanwīn or a nūn with no vowel (the alif or yāʾ after a fatḥ
    tanwīn and silent letters skipped), else None. Not the nūn of an opening letter's name."""
    j = len(segs) - 1
    while j >= 0 and (segs[j].silent or (segs[j].rasm in ("ا", "ى") and segs[j].vowel is None and not segs[j].small
                                         and j and segs[j - 1].tanwin)):
        j -= 1
    if j < 0:
        return None
    x = segs[j]
    if x.tanwin or (x.rasm == "ن" and x.vowel is None and not x.shadda and not x.small and "fawatih" not in x.tags):
        return j
    return None


def next_class(n: Seg | None) -> str:
    """What the next word's first letter asks of a nūn sākinah or tanwīn: izhar, iqlab, idgham (written doubled),
    idgham_part (wāw, yāʾ) or ikhfa."""
    if n is None or n.hamzah is not None or n.wasl or n.rasm in THROAT or n.tags & {"seat", "naql_after", "from_hamzah"}:
        return "izhar"   # (a letter a hamzah left: the seat after naql, a hamzah changed; the ḍabṭ stays the hamzah's)
    if n.rasm == "ب":
        return "iqlab"
    if n.rasm in FULL:
        return "idgham"
    if n.rasm in PART:
        return "idgham_part"
    return "ikhfa" if n.rasm else "izhar"


def neutral(x: Seg) -> Seg:
    """The base form of a final nūn sākinah or tanwīn: the sukūn, the closed tanwīn."""
    if x.tanwin:
        return x.but(tanwin="closed")
    return x.but(sukun=True, iqlab=False)


def find_dabt(ctx: Ctx) -> list[Site]:
    j = final_nun(ctx.word)
    if j is None:
        return []
    x = ctx.word[j]
    if x.sakt or x.alt or "naql_vowel" in x.tags:
        return []   # (Ḥafṣ's sakt of مَنۡۜ رَاقٖ; a written alternative glyph; a tanwīn the naql gave the hamzah's vowel)
    return [Site("dabt", j)]


def act_dabt(ctx: Ctx, site: Site, v: str) -> list:
    w, j = ctx.word, site.seg
    x = neutral(w[j])
    c = "iqlab" if not ctx.joined and "before_basmalah" in x.tags else next_class(ctx.nxt)
    if c == "iqlab":
        x = x.but(tanwin="iqlab") if x.tanwin else x.but(sukun=False, iqlab=True)
    elif c != "izhar":
        x = x.but(tanwin="open") if x.tanwin else x.but(sukun=False)
    w[j] = x
    touched = [(ctx.i, j)]
    if c == "idgham" and not ctx.nxt.shadda:
        ctx.set_next(ctx.nxt.but(shadda=True))
        touched.append((ctx.i + 1, 0))
    return touched


# --- the agreed idghām of two like letters across words -----------------------------------------------------------------
# Two like letters, the first sākin, merge for every reader, a madd letter and the hāʾ of the sakt aside (wafi 134-135).
# Ḥafṣ's text writes the merge where he reads it (the next word's first letter doubled, tag merged_before); a reading
# whose word before ends otherwise is written from it here. Not a choice: the site asks `dabt`, as the nūn's ḍabṭ does.

def _last_letter(w) -> int | None:
    """The index of the word's last read segment (silent letters skipped), or None."""
    j = len(w) - 1
    while j >= 0 and w[j].silent:
        j -= 1
    return j if j >= 0 else None


def find_unmerged(ctx: Ctx) -> list[Site]:
    """The next word opens with the shaddah of Ḥafṣ's merge, and this word's last letter is vowelled (no tanwīn): no
    letter is left to merge, so the shaddah goes (al-Sūsī's idghām kabīr, later in this stratum, writes its own)."""
    n, w = ctx.nxt, ctx.word
    j = _last_letter(w) if w else None
    if n is None or j is None or not n.shadda or "merged_before" not in n.tags:
        return []
    x = w[j]
    if x.vowel is None or x.tanwin is not None or x.small or "merged" in x.tags:
        return []
    return [Site("dabt", j)]


def act_unmerged(ctx: Ctx, site: Site, v: str) -> list:
    ctx.set_next(ctx.nxt.but(shadda=False))
    return [(ctx.i + 1, 0)]


def find_mithlayn(ctx: Ctx) -> list[Site]:
    """This word ends in a written sukūn on the letter the next word opens with, vowelled and undoubled, read joined:
    the agreed idghām the reading's text did not write. Not in a word whose hamzah a listed entry changes (tag
    hamz_mufrad_listed): a letter put for a hamzah has an ʿāriḍ sukūn, whose idghām the books leave to their own
    entries (65:4:1, wafi 58)."""
    n, w = ctx.nxt, ctx.word
    j = _last_letter(w) if w else None
    if not ctx.joined or n is None or j is None or n.shadda or n.wasl or n.vowel is None or n.hamzah is not None \
            or _listed(w, "hamz_mufrad_listed"):
        return []
    x = w[j]
    if not x.sukun or x.small or x.sakt or x.hamzah is not None or x.rasm is None or x.rasm != n.rasm:
        return []
    return [Site("dabt", j)]


def act_mithlayn(ctx: Ctx, site: Site, v: str) -> list:
    x = ctx.word[site.seg]
    ctx.word[site.seg] = x.but(sukun=False, tags=x.tags | {"merged"})
    ctx.set_next(ctx.nxt.but(shadda=True))
    return [(ctx.i, site.seg), (ctx.i + 1, 0)]


# --- iltiqāʾ al-sākinayn ----------------------------------------------------------------------------------------------

def find_iltiqa(ctx: Ctx) -> list[Site]:
    nw = ctx.next_word
    if ctx.stop or not nw or not nw[0].wasl:
        return []
    cls, st = _clusters(ctx.word)
    if not cls:
        return []
    last = cls[-1]
    if "wasl_damm" in nw[0].tags:
        if set(last[1:]) & TANWIN or (last[0] in "اى" and len(cls) > 1 and set(cls[-2][1:]) & TANWIN):
            return [Site("iltiqa_sakinayn_tanwin", st[-1])]
        x = ctx.word[st[-1]]
        if x.vowel == "i" and "sakin_stem" in x.tags:
            key = "iltiqa_sakinayn_aw" if "iltiqa_aw" in x.tags else \
                "iltiqa_sakinayn_qul" if "iltiqa_qul" in x.tags else "iltiqa_sakinayn"
            return [Site(key, st[-1])]
        return []
    ncl, _ = _clusters(nw)
    if (SUKUN in last or "ْ" in last) and last[0] not in "اويىم" and len(ncl) >= 3 and ncl[1][0] != "ل" \
            and DAMMA not in ncl[2]:
        return [Site("iltiqa_sakinayn_kasr", st[-1])]
    return []


def act_iltiqa(ctx: Ctx, site: Site, v: str) -> list:
    x = ctx.word[site.seg]
    if site.key == "iltiqa_sakinayn_tanwin":
        return []   # (the tanwīn's kasr or ḍamm is not drawn)
    if site.key == "iltiqa_sakinayn_kasr":
        if v == "kasr":
            ctx.word[site.seg] = x.but(sukun=False, vowel="i")
            return [(ctx.i, site.seg)]
        return []
    if v == "damm" and x.vowel == "i":
        ctx.word[site.seg] = x.but(vowel="u")
        return [(ctx.i, site.seg)]
    return []


# --- idghām kabīr -------------------------------------------------------------------------------------------------------

# The table's parts (data/statements/kabir_letters.yaml) and the helpers that read them.

def _kabir_table() -> dict:
    return meta("kabir_letters")


def _mutaq_table() -> dict:
    """The table's mutaqāribayn: each letter, the letters it merges into, where, what it needs, the stops (wafi 59-65)."""
    return _kabir_table().get("mutaqaribayn") or {}


def _mithlayn_rule(key: str) -> str | None:
    """A rule of the like letters (`mithlayn`): taa_marbutah, hamzah."""
    return ((_kabir_table().get("mithlayn") or {}).get(key) or {}).get("rule")


def _mithlayn_stops() -> set[str]:
    """The stops of two like letters across two words (wafi 54-55)."""
    return {x["id"] for x in (_kabir_table().get("mithlayn") or {}).get("stops") or []}


def _silah_goes(cls: list[str]) -> bool:
    """The word ends in a hāʾ with its ṣilah and the table drops a mudgham hāʾ's ṣilah (`silah`: wafi 53, budur 53): the
    hāʾ is then the letter that merges."""
    return len(cls) >= 2 and cls[-1][0] in (SMALL_WAW, SMALL_YEH) and cls[-2][0] == "\u0647" and \
        (_kabir_table().get("silah") or {}).get("rule") == "dropped"


def _pronoun_taa(cls: list[str]) -> bool:
    """A final tāʾ (not a tāʾ marbūṭah) after a sākin consonant or a sākin yāʾ: the speaker's or the addressee's tāʾ,
    which the idghām kabīr leaves (wafi 54-55, 60, 63; budur 335); after an alif, a dagger alif or a wāw not (wafi 63).
    Telling it from a noun's tāʾ this way is the engine's, not the page's."""
    if len(cls) < 2 or cls[-1][0] != "ت":
        return False
    prev = cls[-2]
    return not set(prev[1:]) & {FATHA, DAMMA, KASRA} and DAGGER not in prev and prev[0] not in "اوى"


def _iqlab_tanwin(c: str) -> bool:
    """A tanwīn written for its iqlāb: the vowel and a small mīm."""
    return bool(set(c[1:]) & {FATHA, DAMMA, KASRA}) and bool(set(c[1:]) & {"\u06e2", "\u06ed"})


def _mutaqarib(listed: bool, w: str, cls: list[str], ncl: list[str]) -> str | None:
    """The mutaqāribayn case of two words, `listed` being both words tagged kabir_listed."""
    import re
    tab = _mutaq_table()
    last, first = cls[-1], ncl[0]
    if not tab or not set(last[1:]) & {FATHA, DAMMA, KASRA} or not set(first[1:]) & {FATHA, DAMMA, KASRA}:
        return None
    stops = {x["id"] for x in tab["stops"]}
    if ("tanwin" in stops and (set(last[1:]) & TANWIN or _iqlab_tanwin(last))) or ("shadda" in stops and SHADDA in last):
        return None
    l1, l2 = "ت" if last[0] == "ة" else last[0], first[0]
    prev = cls[-2] if len(cls) > 1 else ""
    sakin_before = not prev or not set(prev[1:]) & {FATHA, DAMMA, KASRA} or DAGGER in prev
    if "taa_mukhatab" in stops and _pronoun_taa(cls) and not listed:
        return None
    word = re.sub("^[وف]", "", plain(w))
    for row in tab["letters"]:
        if row["first"] != l1 or l2 not in row["into"]:
            continue
        if row["scope"] == "places" and not listed:
            continue
        free = any((("into" not in x or l2 in x["into"]) and ("word" not in x or x["word"] == word))
                   for x in row.get("except") or [])
        for need in row.get("needs") or []:
            if not free and ((need == "prev_vowelled" and sakin_before) or
                             (need == "not_fatha_after_sakin" and sakin_before and FATHA in last)):
                return None
        return {"ikhfa_mim": "idgham_kabir_mim"}.get(row.get("kind"), "idgham_kabir")
    return None


def find_kabir(ctx: Ctx) -> list[Site]:
    """The idgham_kabir sites over the written clusters."""
    return _find_kabir(ctx)[0]


def kabir_case(ctx: Ctx) -> str | None:
    """The case of the word's idgham_kabir site:
    "mutaqāribayn" for two near letters (the table's second row), None for two like ones or no site."""
    sites, like = _find_kabir(ctx)
    return "mutaqāribayn" if sites and sites[0].key == "idgham_kabir" and not like else None


def _find_kabir(ctx: Ctx) -> tuple[list[Site], bool]:
    """(find_kabir's sites, whether the site is of two like letters)."""
    nw = ctx.next_word
    if not ctx.joined or not nw:
        return [], False
    cls, st = _clusters(ctx.word)
    ncl, _ = _clusters(nw)
    if not cls or not ncl:
        return [], False
    goes = _silah_goes(cls)
    m = len(cls) - 2 if goes else len(cls) - 1
    ml = cls[m]
    ms = _mithlayn_stops()
    l1 = "ت" if ml[0] == "ة" and _mithlayn_rule("taa_marbutah") == "like_letters" else ml[0]
    hamzah = _mithlayn_rule("hamzah") == "excluded" and l1 in "ءأإؤئآ"
    if l1 == ncl[0][0] and not hamzah and set(ml[1:]) & {FATHA, DAMMA, KASRA} and ml[0] not in "اى" \
            and not ("tanwin" in ms and (set(ml[1:]) & TANWIN or _iqlab_tanwin(ml))) \
            and not ("shadda" in ms and SHADDA in ml) and not ({"taa_mukhbir", "taa_mukhatab"} & ms and _pronoun_taa(cls)):
        return [Site("idgham_kabir", st[m])], True
    listed = _listed(ctx.word, "kabir_listed") and _listed(nw, "kabir_listed")
    kind = _mutaqarib(listed, _written(ctx.word), cls, ncl)
    return ([Site(kind, st[-1])] if kind else []), False


def act_kabir(ctx: Ctx, site: Site, v: str) -> list:
    w = ctx.word
    if site.key == "idgham_kabir_mim":
        if v == "ikhfa_mim":
            w[site.seg] = w[site.seg].but(vowel=None, tags=w[site.seg].tags | {"merged"})
            return [(ctx.i, site.seg)]
        return []
    if v != "idgham":
        return []
    touched = []
    if site.seg < len(w) - 1 and w[-1].small in ("waw", "ya") and w[site.seg].rasm == "ه":
        del w[site.seg + 1:]   # (the mudgham hāʾ's ṣilah goes: idgham_kabir `silah`)
    x = w[site.seg]
    w[site.seg] = x.but(vowel=None, tanwin=None, tags=x.tags | {"merged"})
    touched.append((ctx.i, site.seg))
    ctx.set_next(ctx.nxt.but(shadda=True))
    touched.append((ctx.i + 1, 0))
    return touched


def _word_pair(listed: bool, cls: list[str], joined_before: bool = False) -> int | None:
    """The pair of letters merged inside one word, `listed` being the word tagged kabir_listed. A row with `at: first`
    is the word's first two letters, merged only read on from the word before (`joined_before`: Ctx.prv); starting on
    the word, both are read (idah 66-67, budur 262, 308)."""
    rows = _mutaq_table().get("in_word") or []
    for k in range(0, len(cls) - 1):
        a, b = cls[k], cls[k + 1]
        if not (set(a[1:]) & {FATHA, DAMMA, KASRA}) or not (set(b[1:]) & {FATHA, DAMMA, KASRA}) or SHADDA in a \
                or DAGGER in a:
            continue
        for row in rows:
            if row["first"] != a[0] or b[0] not in row["into"]:
                continue
            if (row.get("at") == "first") != (k == 0) or (k == 0 and not joined_before):
                continue
            if row["scope"] == "places" and not listed:
                continue
            if row.get("follows") == "mim_jam" and not (k + 2 == len(cls) - 1 and cls[k + 2][0] == "م"):
                continue
            prev = cls[k - 1]
            if "prev_vowelled" in row.get("needs", []) and (not set(prev[1:]) & {FATHA, DAMMA, KASRA} or DAGGER in prev):
                continue
            return k
    return None


def find_kabir_word(ctx: Ctx) -> list[Site]:
    cls, st = _clusters(ctx.word)
    k = _word_pair(_listed(ctx.word, "kabir_listed"), cls, ctx.prv is not None) if cls else None
    return [Site("idgham_kabir_word", st[k])] if k is not None else []


def _letter_after(w, j: int) -> int:
    """The next letter segment after segment j (attached small letters skipped)."""
    k = j + 1
    while k < len(w) and w[k].small and w[k].attached:
        k += 1
    return k


def act_kabir_word(ctx: Ctx, site: Site, v: str) -> list:
    w, j = ctx.word, site.seg
    if v != "idgham":
        return []
    k = _letter_after(w, j)
    w[j] = w[j].but(vowel=None, tanwin=None, tags=w[j].tags | {"merged"})
    w[k] = w[k].but(shadda=True)
    return [(ctx.i, j), (ctx.i, k)]


def _word_pair_saghir(w) -> tuple[int, int] | None:
    """A sākin ث ذ د and the tāʾ after it in the same word (the segments), or None."""
    for j in range(len(w) - 1):
        k = _letter_after(w, j)
        if w[j].rasm in ("ث", "ذ", "د") and w[j].sukun and k < len(w) and w[k].rasm == "ت":
            return j, k
    return None


def find_saghir_word(ctx: Ctx) -> list[Site]:
    """A named word of the idghām ṣaghīr inside one word: its pair of letters, or the label on an opening (the fawātiḥ
    write nothing). A listed word with neither is a word of a named pair across two words (find_saghir)."""
    w = ctx.word
    if not _listed(w, "saghir_listed"):
        return []
    if _word_pair_saghir(w) is None and not any("fawatih" in s.tags for s in w):
        return []
    return [Site("idgham_saghir_word", 0)]


def act_saghir_word(ctx: Ctx, site: Site, v: str) -> list:
    """A sākin ث ذ د before the tāʾ of the same word merges into it."""
    w = ctx.word
    if v != "idgham":
        return []
    p = _word_pair_saghir(w)
    if p is None:
        return []
    j, k = p
    w[j] = w[j].but(sukun=False)
    w[k] = w[k].but(shadda=True)
    return [(ctx.i, j), (ctx.i, k)]


# --- idghām ṣaghīr across two words -----------------------------------------------------------------------------------

def _saghir_table() -> dict:
    """data/statements/saghir_letters.yaml: the classes (a word's last sākin letter, the words it ends, the key each
    letter met asks) and the named pairs (wafi 129-137, idah 125-131)."""
    return meta("saghir_letters")


def saghir_key(w: str, cls: list[str], ncl: list[str], listed: bool) -> str | None:
    """The key of the idghām ṣaghīr between a word (its text `w`, clusters `cls`) and the next (`ncl`), `listed` being
    both words tagged saghir_pair: the class whose last letter and word the first word ends with and whose keys name
    the next word's first letter; else, at a listed pair (both words tagged saghir_pair), the named pairs' key. None where the first word's last letter
    is not sākin (a written sukūn), or the next word's first letter has no vowel or already a shaddah."""
    import re
    if not cls or not ncl or SUKUN not in cls[-1]:
        return None
    last, first = cls[-1][0], ncl[0]
    if SHADDA in first or not set(first[1:]) & {FATHA, DAMMA, KASRA}:
        return None
    tab = _saghir_table()
    word = re.sub("^[وف]", "", plain(w))
    for c in tab.get("classes") or []:
        if c["last"] != last or ("words" in c and word not in c["words"]):
            continue
        if c.get("after") == "fatha" and not (len(cls) > 1 and FATHA in cls[-2]):
            continue
        for key, into in (c.get("keys") or {}).items():
            if first[0] in into:
                return key
    named = tab.get("named") or {}
    if listed and [last, first[0]] in (named.get("pairs") or []):
        return named["key"]
    return None


def find_saghir(ctx: Ctx) -> list[Site]:
    nw = ctx.next_word
    if not ctx.joined or not nw or ctx.nxt is None or ctx.nxt.wasl or ctx.nxt.hamzah is not None:
        return []
    cls, st = _clusters(ctx.word)
    ncl, _ = _clusters(nw)
    listed = _listed(ctx.word, "saghir_pair") and _listed(nw, "saghir_pair")
    key = saghir_key(_written(ctx.word), cls, ncl, listed)
    return [Site(key, st[-1])] if key else []


def act_saghir(ctx: Ctx, site: Site, v: str) -> list:
    """idgham: the first letter loses its sukūn (and the sakt of the hāʾ of ماليه, wafi 135), the next word's first
    letter takes a shaddah (the letters of these classes keep no ghunnah or iṭbāq to draw). izhar writes nothing: the
    hāʾ of ماليه keeps the sakt Ḥafṣ's text writes."""
    if v != "idgham":
        return []
    x = ctx.word[site.seg]
    ctx.word[site.seg] = x.but(sukun=False, sakt=False, tags=x.tags | {"merged"})   # (ماليه هلك: no sakt with idghām)
    ctx.set_next(ctx.nxt.but(shadda=True))
    return [(ctx.i, site.seg), (ctx.i + 1, 0)]


# --- the ghunnah --------------------------------------------------------------------------------------------------------

def find_ghunna(ctx: Ctx) -> list[Site]:
    """A tanwīn or nūn before wāw or yāʾ, read joined: idghām with or without the ghunnah (the next word's letter)."""
    j = final_nun(ctx.word)
    n = ctx.nxt
    if j is None or n is None or n.rasm not in PART or n.shadda or ctx.word[j].sukun or not ctx.joined:
        return []   # (read joined only: at a stop the next word is a fresh start, its first letter undoubled)
    return [Site("idgham_ghunna", j)]


def act_ghunna(ctx: Ctx, site: Site, v: str) -> list:
    if v != "bila_ghunna":
        return []
    ctx.set_next(ctx.nxt.but(shadda=True))
    return [(ctx.i + 1, 0)]


IDGHAM_RULES = (
    Rule("unmerged", "c", find_unmerged, act_unmerged),
    Rule("mithlayn", "c", find_mithlayn, act_mithlayn),
    Rule("dabt", "c", find_dabt, act_dabt),
    Rule("iltiqa", "c", find_iltiqa, act_iltiqa),
    Rule("idgham_kabir", "c", find_kabir, act_kabir),
    Rule("idgham_kabir_word", "c", find_kabir_word, act_kabir_word),
    Rule("idgham_saghir_word", "c", find_saghir_word, act_saghir_word),
    Rule("idgham_saghir", "c", find_saghir, act_saghir),
    Rule("ghunna", "c", find_ghunna, act_ghunna),
)
