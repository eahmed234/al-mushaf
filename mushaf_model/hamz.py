"""The hamz stratum (docs/usul-model.md §5.3 (b)): rules over segments for the hamzah, run after the word shape (a) and
before the madd (e), so that the madd reads what the hamzah became.

Two strata: `b` inside one word (ibdāl of a sākin hamzah, two hamzahs in a word, the article's naql, the single
hamzah's changes, sakt of the opening letters), then `b2` across a word boundary (naql into the word before, two
hamzahs of two words), which reads each word's own hamzah as `b` left it.

Like rules.py, a rule names no rāwī and no place: its sites come from segments and tags (base.TAGS), its values from
`params`. Where a rule reads another rule's choice (the badal's inside the naql, the munfaṣil's inside the dropped
hamzah, the hamzatayn's inside the naql across words) the earlier rule leaves a segment state that the later rule reads:

  seat         the alif a naql left of a hamzah's seat (ٱلَارۡضِ): not a madd letter
  naql_madd    the alif a naql left of أٓ, with the madd glyph: the badal rule drops the glyph for qaṣr
  from_hamzah  a letter the stratum made of a hamzah (ibdāl): the badal rule does not read it as the madd after a hamzah
  second_changed  the second of two hamzahs across words made a wāw or yāʾ: the badal rule reads the madd after it
  idkhal       the alif put between two hamzahs: not a muttaṣil
  short        the article's alif after the istifhām read with qaṣr: no lāzim
  naql_vowel   a sākin that took a hamzah's vowel by naql: still a sākin for the madd before it (the madd lāzim before an
               ʿāriḍ ḥarakah: ءَآلَٰنَ keeps its madd sign)
  naql_after   the alif left opening a word whose first hamzah a naql moved into the word before: a madd letter, its
               vowel the one now ending that word

Waqf of Ḥamzah (the stop forms of `hamz_waqf_*`) is §6's stratum f, waqf.py, not here. The feature-only sakt (sakt_al,
sakt_mafsul) changes no text: its rules find their sites only (act_none), so the site table can be compared.
"""
from __future__ import annotations

from .rules import Ctx, Rule, Site, Unsupported, act_none
from .segments import Seg, small_on_seat

SEAT_OF = {"a": "ا", "u": "و", "i": "ي"}
NONE = (None, "tahqiq", "none")
IDKHAL = ("tashil_idkhal", "tahqiq_idkhal")   # an alif between the two hamzahs of a word
SHAY_PREFIXES = "بلوفك"   # a one-letter prefix of شيء (sakt_al)


def _t(s: Seg, *names: str) -> Seg:
    return s.but(tags=s.tags | set(names))


def _alif_hamzah(s: Seg) -> bool:
    """A hamzah on an alif (أ إ), not eased."""
    return s.rasm == "ا" and s.hamzah in ("above", "below") and not s.tatweel and not s.tashil and not s.small


def _line(s: Seg) -> bool:
    return s.hamzah == "line" and not s.tashil


def _kashida(s: Seg) -> bool:
    return s.tatweel and s.hamzah is not None and not s.small


def _head(w, j: int) -> int:
    """The segment that heads the written cluster of segment j."""
    while j > 0 and w[j].attached:
        j -= 1
    return j


def _as_letter(s: Seg, letter: str, vowel: str | None, tags) -> list[Seg]:
    """The hamzah `s` read as `letter` (ا و ي) in waṣl, written on the rasm as the stop forms write it (decisions.md, "The
    same rule in waṣl"; waqf._letter): on its seat, the seat kept with the small letter over it (segments.small_on_seat);
    with no seat, a small letter in its place: on a kashida where the hamzah stood on one (a small alif, U+0670, or a
    high wāw / yāʾ), else the small own-base wāw or yāʾ (ۥ ۦ) or a free small alif. The first segment carries `tags`."""
    if s.rasm in ("ا", "و", "ي") and not s.tatweel:
        out = small_on_seat(s.rasm, letter, vowel)
        if len(out) > 1:   # (the small letter writes the seat's reading, its vowel on the seat: no madd letter)
            out[1] = out[1].but(tags=frozenset({"from_hamzah"}))
    elif letter == "ا":
        out = [Seg(small="alif", tatweel=bool(s.tatweel), vowel=vowel)]
    elif s.tatweel:
        out = [Seg(small="high_waw" if letter == "و" else "high_ya", tatweel=True, vowel=vowel)]
    else:
        out = [Seg(small="waw" if letter == "و" else "ya", vowel=vowel)]
    return [out[0].but(tags=out[0].tags | set(tags)), *out[1:]]


def _cluster_has_small_alif(w, h: int) -> bool:
    k = h + 1
    while k < len(w) and w[k].attached:
        if w[k].small == "alif":
            return True
        k += 1
    return False


def _eased(s: Seg) -> Seg:
    """The hamzah eased: a maftūḥah on an alif (Abū Jaʿfar's 36:19 too: his print, p441); a maksūrah or maḍmūmah on the yāʾ
    or wāw the rasm gives it (أَئِنَّكُمۡ, أَؤُنَبِّئُكُم), or, where the rasm has none (أَءِذَا, أَءُنزِلَ), a standing dot and no letter, as
    KFGQPC and the prints write it (p249, p453; docs/decisions.md, 2026-12-16). The writer draws the dot only, no vowel."""
    seat, place = SEAT_OF[s.vowel or "a"], "below" if s.vowel == "i" else "above"
    if seat == "ا" or (s.rasm == seat and not s.tatweel):
        return Seg(rasm=seat, hamzah=place, vowel=s.vowel, tashil=True, tags=s.tags)
    return Seg(tatweel=True, hamzah=place, tashil=True, tags=s.tags)


# --- (b) inside the word --------------------------------------------------------------------------------------------

def find_hamzatayn_wasl(ctx: Ctx) -> list[Site]:
    """The article's alif after the istifhām (ءَآلذَّكَرَيۡنِ)."""
    return [Site("hamzatayn_wasl", j) for j, s in enumerate(ctx.word) if "wasl_istifham" in s.tags][:1]


def act_hamzatayn_wasl(ctx: Ctx, site: Site, v: str) -> list:
    w, j = ctx.word, site.seg
    if v == "wasl_ibdal_alif":
        return []                                  # the alif of madd: the lāzim rule draws it
    if v == "wasl_ibdal_qasr":
        w[j] = _t(w[j], "short")
    elif v == "wasl_tashil":
        w[j] = w[j].but(hamzah="above", tashil=True)
    else:
        raise Unsupported(v)
    return [(ctx.i, j)]


def find_ibdal_sakin(ctx: Ctx) -> list[Site]:
    """The word's first sākin hamzah (not its first letter); its case (fāʾ, ʿayn, lām: the table's) from its tag. At a
    stop the same keys: a hamzah sākin in waṣl is read at a stop as in waṣl, its listed exceptions with it (Warsh's ibdāl
    "in waṣl and waqf", the īwāʾ words excepted, wafi 99; al-Sūsī's excepted kinds read with the hamzah "as the other
    readers", wafi 100-101; Abū Jaʿfar's sākin hamzah at a stop, idah 103; budur 17 "وصلا ووقفا"). Ḥamzah's and Hishām's
    stop on it is their stop forms' (waqf.py): here they read it as in waṣl. A hamzah vowelled in waṣl is sākin only at
    the stop, in stratum f: no site here (Abū Jaʿfar keeps it, idah 103)."""
    w = ctx.word
    j = next((j for j in range(1, len(w)) if w[j].hamzah is not None and w[j].sukun), None)
    if j is None:
        return []
    t = w[j].tags
    return [Site("ibdal_sakin_ayn" if "hamz_ayn" in t else "ibdal_sakin_lam" if "hamz_lam" in t else "ibdal_sakin", j)]


def act_ibdal_sakin(ctx: Ctx, site: Site, v: str) -> list:
    """ibdal: the hamzah becomes its seat letter; with no seat, the madd letter of the vowel before it, written as a small
    letter in the hamzah's place (`_as_letter`: no rasm letter added), or nothing after an alif (the two alifs meet).
    ibdal_idgham (Abū Jaʿfar's رؤيا, idah 104, budur 160, 187): the hamzah made a wāw, the wāw a yāʾ, merged into the yāʾ
    after it: the hamzah has no seat, so only that yāʾ is written, doubled (his print p236, 240, 247, 288, 450, 514)."""
    if v in NONE:
        return []
    if v not in ("ibdal", "ibdal_idgham"):
        raise Unsupported(v)
    w, j = ctx.word, site.seg
    s = w[j]
    if v == "ibdal_idgham":
        if s.hamzah != "line" or j + 1 >= len(w) or w[j + 1].rasm != "ي" or w[j + 1].vowel is None:
            raise Unsupported(v)
        w[j:j + 2] = [w[j + 1].but(shadda=True)]
        return [(ctx.i, j)]
    if s.hamzah == "above" and s.rasm in ("ا", "و", "ي") and not s.tatweel:
        w[j] = _t(s.but(hamzah=None, sukun=False), "from_hamzah")
        return [(ctx.i, j)]
    if s.hamzah == "line" or s.tatweel:
        h = _head(w, j - 1)
        if w[h].rasm == "ا" or _cluster_has_small_alif(w, h):
            del w[j]
            return [(ctx.i, j)]
        w[j:j + 1] = _as_letter(s, SEAT_OF.get(w[h].vowel, "ي"), None, s.tags | {"from_hamzah"})
        return [(ctx.i, j)]
    return []


def find_hamzatayn(ctx: Ctx) -> list[Site]:
    """Two hamzahs opening the word, the first maftūḥah (ءَأَنذَرۡتَهُمۡ, أَئِنَّكُمۡ, أَؤُنَبِّئُكُم); the case by the second's
    vowel; at a stop the waqf table's case."""
    w = ctx.word
    if len(w) < 2:
        return []
    a, b = w[0], w[1]
    if not ((_line(a) or (a.rasm == "ا" and a.hamzah == "above" and not a.tashil)) and not a.tatweel and a.vowel == "a"
            and a.tanwin is None):
        return []
    if b.hamzah is None or b.tatweel or b.small or b.tashil or b.vowel is None:
        return []
    if not (b.hamzah == "line" or (b.rasm == "ا") or (b.rasm in ("و", "ي") and b.hamzah == "above")):
        return []
    if ctx.stop:
        return [Site("hamzatayn_waqf", 1)]
    key = "hamzatayn_maksurah" if (b.rasm == "ي" or b.hamzah == "below" or b.vowel == "i") else \
        "hamzatayn_madmumah" if (b.rasm == "و" or b.vowel == "u") else "hamzatayn"
    return [Site(key, 1)]


def act_hamzatayn(ctx: Ctx, site: Site, v: str) -> list:
    """The second eased on its own seat or as a standing dot, or a long alif; an alif between the two (idkhāl); or the first a
    wāw."""
    if v in NONE:
        return []
    if v not in ("tashil", "tashil_idkhal", "tahqiq_idkhal", "ibdal", "ibdal_ula_waw"):
        raise Unsupported(v)
    w = ctx.word
    first, second = w[0], w[1]
    if v == "ibdal_ula_waw":
        first = Seg(small="waw", vowel="a", tags=first.tags)
    if v in ("tashil", "tashil_idkhal", "ibdal_ula_waw"):
        second = _eased(second)
    elif v == "ibdal":
        second = Seg(rasm="ا", tags=second.tags | {"from_hamzah"})   # its madd sign is the lāzim rule's, before a sākin
    w[0], w[1] = first, second
    touched = [(ctx.i, 0), (ctx.i, 1)]
    if v in ("tashil_idkhal", "tahqiq_idkhal"):
        w.insert(1, Seg(small="alif", tags=frozenset({"idkhal"})))
        touched.append((ctx.i, 2))
    return touched


def find_hamzatayn_listed(ctx: Ctx) -> list[Site]:
    w = ctx.word
    return [Site("hamzatayn_listed", 0)] if w and "hamzatayn_listed" in w[0].tags else []


def act_hamzatayn_listed(ctx: Ctx, site: Site, v: str) -> list:
    """A listed word where Ḥafṣ reads one hamzah (ءَامَنتُم, أَن) read with two: the istifhām's first (a wāw: ibdal_ula_waw),
    then the word's own with taḥqīq or eased on its alif; or, where Ḥafṣ eases the second (ءَا۬عۡجَمِيّٞ), the first dropped
    (isqat_ula) or the second a long alif (ibdal)."""
    if v in (None, "single_hamza"):
        return []
    if v not in ("isqat_ula", "tahqiq", "tashil", "ibdal_ula_waw", "ibdal", "tashil_idkhal", "tahqiq_idkhal"):
        raise Unsupported(v)
    w = ctx.word
    keep = w[0].tags
    eased_second = len(w) > 1 and _line(w[0]) and w[1].tashil
    if v == "isqat_ula":
        if not eased_second:
            return []
        w[0:2] = [Seg(rasm="ا", hamzah="above", vowel="a", tags=keep)]
        return [(ctx.i, 0)]
    first = Seg(small="waw", vowel="a", tags=keep) if v == "ibdal_ula_waw" else Seg(hamzah="line", vowel="a", tags=keep)
    if eased_second:
        if v == "tahqiq_idkhal":   # (stated for no word that Ḥafṣ eases)
            raise Unsupported(v)
        if v == "tahqiq":
            second = [Seg(rasm="ا", hamzah="above", vowel="a")]
        elif v == "ibdal":
            second = [Seg(rasm="ا", tags=frozenset({"from_hamzah"}))]   # its madd sign is the lāzim rule's
        else:
            second = [Seg(rasm="ا", hamzah="above", tashil=True)]
        new = [first] + ([Seg(small="alif", tags=frozenset({"idkhal"}))] if v == "tashil_idkhal" else []) + second
        w[0:2] = new
    elif _line(w[0]):          # ءَا…: the word's alif is its hamzah's seat
        if v == "tahqiq":
            second = [Seg(rasm="ا", hamzah="above", vowel="a"), Seg(small="alif")]
        else:
            second = [Seg(rasm="ا"), Seg(small="alif", hamzah="above", tashil=True)]
        if v in IDKHAL:   # (ءَامَنتُم, ءَأَٰلِهَتُنَا: no reader puts an alif between the two, idah 89)
            raise Unsupported(v)
        new = [first] + second
        w[0:2] = new
    else:                      # أَ…
        second = Seg(rasm="ا", hamzah="above", vowel="a", tashil=v not in ("tahqiq", "tahqiq_idkhal"))
        new = [first] + ([Seg(small="alif", tags=frozenset({"idkhal"}))] if v in IDKHAL else []) + [second]
        w[0:1] = new
    return [(ctx.i, k) for k in range(len(new))]


def find_fa_damm(ctx: Ctx) -> list[Site]:
    return [Site("hamz_mufrad_fa_damm", j) for j, s in enumerate(ctx.word) if "fa_damm" in s.tags and s.hamzah][:1]


def act_fa_damm(ctx: Ctx, site: Site, v: str) -> list:
    if v in NONE:
        return []
    if v != "ibdal_waw":
        raise Unsupported(v)
    w, j = ctx.word, site.seg
    w[j] = _t(w[j].but(hamzah=None), "from_hamzah")
    return [(ctx.i, j)]


def _first_hamzah(w) -> int | None:
    return next((k for k in range(1, len(w)) if not w[k].small and not w[k].tashil and
                 (_line(w[k]) or _kashida(w[k]) or (w[k].hamzah == "above" and w[k].rasm in ("ا", "و", "ي")))), None)


def find_hamz_mufrad_listed(ctx: Ctx) -> list[Site]:
    w = ctx.word
    return [Site("hamz_mufrad_listed", 0)] if w and "hamz_mufrad_listed" in w[0].tags else []


def act_hamz_mufrad_listed(ctx: Ctx, site: Site, v: str) -> list:
    """A listed word's hamzah: a yāʾ or wāw with its vowel, a yāʾ merged into the yāʾ before it, gone with the zāy
    doubled, a madd letter, eased (the word's last hamzah), the yāʾ after it dropped, or a sākin hamzah for a wāw."""
    if v in NONE:
        return []
    w = ctx.word
    if v == "tashil_thaniya":
        k = max((i for i in range(1, len(w)) if not w[i].small and
                 (_line(w[i]) or _kashida(w[i]) or (w[i].rasm == "ي" and w[i].hamzah == "above" and not w[i].tatweel))),
                default=None)
        if k is None:
            return []
        s = w[k]
        w[k] = Seg(rasm="ي", hamzah="above", vowel=s.vowel, tashil=True, tags=s.tags) if s.rasm == "ي" else \
            Seg(tatweel=True, hamzah="below" if s.vowel == "i" else "above", vowel=s.vowel, tanwin=s.tanwin, tashil=True,
                tags=s.tags)
        return [(ctx.i, k)]
    if v in ("tashil_hadhf_ya", "tahqiq_hadhf_ya"):
        k = max(i for i in range(len(w)) if w[i].tatweel or w[i].hamzah is not None)
        if v == "tashil_hadhf_ya":
            w[k] = Seg(tatweel=True, hamzah="below", vowel="i", tashil=True, tags=w[k].tags)
        rest = [s for s in w[k + 1:] if s.rasm not in ("ي", "ى")]
        del w[k + 1:]
        w.extend(rest)
        return [(ctx.i, k)]
    if v == "hamz_sakina_for_waw":
        k = next((i for i in range(1, len(w)) if w[i].rasm == "و" and w[i].vowel is None and not w[i].shadda
                  and w[i].hamzah is None), None)
        if k is None:
            raise Unsupported(v)
        w[k] = Seg(rasm="و", hamzah="above", sukun=True, tags=w[k].tags)
        return [(ctx.i, k)]
    k = _first_hamzah(w)
    if k is None:
        return []
    s = w[k]
    marks = dict(vowel=s.vowel, tanwin=s.tanwin, shadda=s.shadda, tags=s.tags | {"from_hamzah"})
    if v in ("ibdal_ya", "ibdal_ya_maftuha", "ibdal_waw"):
        w[k] = Seg(rasm="و" if v == "ibdal_waw" else "ي", **marks)
        return [(ctx.i, k)]
    if v in ("ibdal_ya_idgham", "hadhf_tashdid_zay"):
        p = w[k - 1]
        if p.rasm != ("ي" if v == "ibdal_ya_idgham" else "ز"):
            return []
        w[k - 1] = Seg(rasm=p.rasm, shadda=True, vowel=s.vowel, tanwin=s.tanwin, tags=p.tags)
        del w[k]
        return [(ctx.i, k - 1)]
    if v == "ibdal":           # (a tanwīn stays on the letter, with its vowel: مَوۡطِيٗا)
        p = w[_head(w, k - 1)]
        w[k] = Seg(rasm=SEAT_OF.get(p.vowel, "ي"), vowel=s.vowel if s.tanwin else None, tanwin=s.tanwin,
                   tags=s.tags | {"from_hamzah"})
        return [(ctx.i, k)]
    raise Unsupported(v)


def find_hadhf_damm(ctx: Ctx) -> list[Site]:
    """A maḍmūmah hamzah on the line or on a kashida after a kasrah, inside the word (not its first or last cluster);
    and the hamzah of a word tagged `hadhf_listed`."""
    w = ctx.word
    if w and "hadhf_listed" in w[0].tags:
        return [Site("hadhf_damm", 0)]
    last = _head(w, len(w) - 1) if w else 0
    for k in range(1, last):
        s = w[k]
        if (_line(s) or _kashida(s)) and s.vowel == "u" and s.tanwin is None and w[_head(w, k - 1)].vowel == "i" \
                and w[_head(w, k - 1)].tanwin is None:
            return [Site("hadhf_damm", k)]
    return []


def act_hadhf_damm(ctx: Ctx, site: Site, v: str) -> list:
    """hadhf: the hamzah goes; after a fatḥah the letter before keeps it and the wāw after is sākin, else its vowel
    moves to the letter before."""
    if v in NONE:
        return []
    if v != "hadhf":
        raise Unsupported(v)
    w = ctx.word
    k = next((k for k in range(1, len(w)) if (_line(w[k]) or _kashida(w[k])) and w[k].vowel), None)
    if k is None:
        return []
    s, h = w[k], _head(w, k - 1)
    if s.vowel == "u" and s.tanwin is None and w[h].vowel == "a" and w[h].tanwin is None:
        del w[k]
        if k < len(w) and w[k].rasm == "و" and not w[k].vowel and not w[k].sukun and not w[k].small and not w[k].shadda:
            w[k] = w[k].but(sukun=True)
        return [(ctx.i, h)]
    w[h] = w[h].but(vowel=s.vowel, tanwin=s.tanwin)
    del w[k]
    return [(ctx.i, h)]


def _article_lam(w, j: int) -> bool:
    """The article's sākin lām before a hamzah: after its hamzat al-waṣl, after the preposition's lām (لِلۡ), or after
    the istifhām's hamzah and the alif (ءَآلۡـَٰٔنَ); or first in the word, its hamzat al-waṣl not written (لۡـَٔيۡكَةِ, 26:176
    and 38:13 for those who read the article: wafi 332; budur 232-233)."""
    if not (0 <= j < len(w) - 1 and w[j].rasm == "ل" and w[j].sukun):
        return False
    n = w[j + 1]
    if j == 0:
        before = True
    else:
        p = w[j - 1]
        before = p.wasl or p.rasm == "ل" or (j == 2 and w[0].hamzah == "line" and w[1].rasm == "ا")
    return before and (_alif_hamzah(n) or _line(n) or (n.tatweel and n.hamzah == "above" and not n.tashil))


def find_naql(ctx: Ctx) -> list[Site]:
    return [Site("naql", j) for j in range(len(ctx.word)) if _article_lam(ctx.word, j)][:1]


def _tanwin_before(ctx: Ctx) -> bool:
    """The word before ends in a tanwīn (on its last letter, or before a final alif or ى)."""
    p = ctx.prv
    if not p:
        return False
    if p[-1].tanwin is not None:
        return True
    return len(p) > 1 and p[-1].rasm in ("ا", "ى") and not p[-1].vowel and not p[-1].madd and p[-2].tanwin is not None


def act_naql(ctx: Ctx, site: Site, v: str) -> list:
    """naql: the lām takes the hamzah's vowel and the hamzah goes; its alif seat stays (`seat`), or the alif of أٓ with
    its madd glyph (`naql_madd`, the badal's); after a tanwīn the lām, moving now, takes the tanwīn's nūn (a shaddah)."""
    if v in NONE:
        return []
    if v != "naql":
        raise Unsupported(v)
    w, j = ctx.word, site.seg
    h = w[j + 1]
    if h.tatweel:   # ٱلۡـَٰٔنَ: the lām takes the vowel, the small alif after the hamzah stays (with the hamzah's tags:
        w[j] = _t(w[j].but(sukun=False, vowel=h.vowel or "a"), "naql_vowel")   # it is the madd after it, the listed badal's)
        del w[j + 1]
        if j + 1 < len(w) and w[j + 1].attached:
            w[j + 1] = _t(w[j + 1], *h.tags)
        return [(ctx.i, j)]
    shadda = j == 1 and w[0].wasl and _tanwin_before(ctx)
    w[j] = _t(w[j].but(sukun=False, vowel=h.vowel or "a", shadda=shadda), "naql_vowel")
    w[j + 1] = Seg(rasm="ا", madd=h.madd, tags=h.tags | {"naql_madd" if h.madd else "seat"})
    return [(ctx.i, j), (ctx.i, j + 1)]


def find_sakt_al(ctx: Ctx) -> list[Site]:
    """sakt_al (feature only): the article's lām before a hamzah, and the sākin yāʾ of شَيۡء before its hamzah, also
    after a one-letter prefix with its vowel (بِشَيۡءٍ، لَشَيۡءٌ، وَشَيۡءٍ: the word شيء in any case, wafi 105-106; budur 38)."""
    w = ctx.word
    if any(_article_lam(w, j) for j in range(len(w))):
        return [Site("sakt_al", 0)]
    p = 1 if len(w) >= 4 and w[1].rasm == "ش" and w[0].rasm and w[0].rasm in SHAY_PREFIXES and w[0].vowel else 0
    if len(w) >= p + 3 and w[p].rasm == "ش" and w[p + 1].rasm == "ي" and w[p + 1].sukun and w[p + 2].hamzah is not None:
        return [Site("sakt_al", p + 1)]
    return []


def find_naql_listed(ctx: Ctx) -> list[Site]:
    w = ctx.word
    return [Site("naql_listed", 0)] if w and "naql_listed" in w[0].tags else []


def act_naql_listed(ctx: Ctx, site: Site, v: str) -> list:
    """The hamzah on the line inside the word goes and its vowel (or tanwīn) moves to the sākin before it; naql_alif: a
    tanwīn of fatḥ becomes the fatḥah, the alif after it read in both states."""
    if v in NONE:
        return []
    if v not in ("naql", "naql_alif"):
        raise Unsupported(v)
    w = ctx.word
    k = next((k for k in range(1, len(w)) if _line(w[k]) and w[k - 1].sukun), None)
    if k is None:
        return []
    s = w[k]
    vowel, tanwin = s.vowel, s.tanwin
    if v == "naql_alif" and vowel == "a" and tanwin is not None:
        tanwin = None
    w[k - 1] = w[k - 1].but(sukun=False, vowel=vowel, tanwin=tanwin)
    del w[k]
    return [(ctx.i, k - 1)]


def find_sakt_huruf(ctx: Ctx) -> list[Site]:
    w = ctx.word
    return [Site("sakt_huruf", 0)] if w and all("fawatih" in s.tags for s in w) else []


def act_sakt_huruf(ctx: Ctx, site: Site, v: str) -> list:
    """sakt: a sakt after every letter of the opening; before a hamzat al-waṣl the next word's hamzah is pronounced (a
    hamzah with fatḥah)."""
    if v == "none":
        return []
    if v != "sakt":
        raise Unsupported(v)
    w = ctx.word
    touched = []
    for j, s in enumerate(w):
        if not s.attached:
            w[j] = s.but(sakt=True)
            touched.append((ctx.i, j))
    n = ctx.nxt
    if n is not None and n.wasl and not ctx.stop:
        ctx.set_next(Seg(rasm="ا", hamzah="above", vowel="a", tags=n.tags))
        touched.append((ctx.i + 1, 0))
    return touched


# --- (b2) across the word boundary ----------------------------------------------------------------------------------

def _opens_with_hamzah(n) -> bool:
    """The next word opens with a voweled hamzah on an alif, or on the line before an alif or a second hamzah (ءَامَنَ,
    ءَأَنتُمۡ): the hamzah a naql moves."""
    if not n:
        return False
    a = n[0]
    if a.vowel not in ("a", "u", "i") or a.tanwin is not None:
        return False
    if _alif_hamzah(a):
        return True
    if _line(a) and len(n) > 1:
        b = n[2] if "idkhal" in n[1].tags and len(n) > 2 else n[1]   # (the alif an idkhāl put after it: the second's)
        return (b.rasm == "ا" and not b.wasl and not b.small) or b.hamzah is not None or "from_hamzah" in b.tags
    return False


def _sakin_end(w) -> int | None:
    """The word's last sākin consonant or tanwīn that a naql gives the next word's vowel (a silent alif after it passed
    over; ى after a tanwīn too), or the last letter of an opening letter's name (sākin by its name); else None."""
    if not w:
        return None
    j = len(w) - 1
    s = w[j]
    if s.rasm == "ا" and not s.vowel and not s.tanwin and not s.madd and not s.hamzah and len(w) >= 2:
        j -= 1
    elif s.rasm == "ى" and not s.vowel and len(w) >= 2 and w[j - 1].tanwin is not None:
        j -= 1
    s = w[j]
    if s.attached:
        return None
    if (s.sukun or s.tanwin is not None) and not s.madd:
        return j
    if "madd_harfi" in s.tags:
        return j
    return None


def find_naql_word(ctx: Ctx) -> list[Site]:
    """The hamzah opening the next word into this word's last sākin or tanwīn (the next word's parameter); and inside
    one written word, the wāw of أو joined to the word after it (أَوۡأَمِنَ)."""
    w = ctx.word
    out = []
    if len(w) > 3 and w[0].rasm == "ا" and w[1].rasm == "و" and w[1].sukun and _alif_hamzah(w[2]):
        out.append(Site("naql_word", 1))
    if not ctx.joined or ctx.nxt is None:
        return out
    if _opens_with_hamzah(ctx.next_word):
        j = _sakin_end(w)
        if j is not None:
            out.append(Site("naql_word", j, ask=1))
    return out


def act_naql_word(ctx: Ctx, site: Site, v: str) -> list:
    """naql: the sākin takes the hamzah's vowel (a tanwīn keeps its nūn) and the hamzah goes: its alif seat stays
    (`seat`); ءَا becomes the seat and the alif after it (اٰ); the first of two hamzahs goes and the second stays as the
    word's own rule left it."""
    if v in NONE:
        return []
    if v != "naql":
        raise Unsupported(v)
    w, j = ctx.word, site.seg
    if site.ask == 0:          # inside the word
        h = w[j + 1]
        w[j] = w[j].but(sukun=False, vowel=h.vowel)
        w[j + 1] = Seg(rasm="ا", madd=h.madd, tags=h.tags | {"seat"})
        return [(ctx.i, j), (ctx.i, j + 1)]
    n = ctx.next_word
    a = n[0]
    touched = []
    if w[j].sukun:
        w[j] = _t(w[j].but(sukun=False, vowel=a.vowel), "naql_vowel")
        touched.append((ctx.i, j))
    if _line(a) and len(n) > 1 and (n[1].hamzah is not None or "from_hamzah" in n[1].tags
                                    or "wasl_istifham" in n[1].tags or "idkhal" in n[1].tags):
        del n[0]               # the first of two hamzahs (and the alif an idkhāl put after it)
        if "idkhal" in n[0].tags:
            del n[0]
        if n[0].rasm == "ا" and n[0].hamzah is None:
            n[0] = _t(n[0], "naql_after")
    elif _line(a):             # ءَا: the seat and the alif after the hamzah
        n[0:2] = [Seg(rasm="ا", tags=a.tags | {"seat"}), Seg(small="alif", tags=n[1].tags)]
    else:
        n[0] = Seg(rasm="ا", vowel=a.vowel, madd=a.madd, tags=a.tags | {"seat"})
    touched.append((ctx.i + 1, 0))
    return touched


def find_sakt_mafsul(ctx: Ctx) -> list[Site]:
    """sakt_mafsul (feature only): a sākin or tanwīn ending the word before a hamzah opening the next. Not over a
    sūrah's end: the sakt is of waṣl (wafi 46 gives Khalaf's on 93:11:4 as his waṣl of the two sūrahs), and the reading
    here joins no sūrah to the next (rules.Ctx.joined)."""
    w, n = ctx.word, ctx.nxt
    if not w or n is None or not ctx.joined:
        return []
    j = _head(w, len(w) - 1)
    s = w[j]
    if s.rasm in ("ا", "ى") or not (s.sukun or s.tanwin is not None):
        return []
    if _alif_hamzah(n) or (n.hamzah == "line" and not n.tatweel):
        return [Site("sakt_mafsul", j)]
    return []


_DARB = {("a", "i"): "d1", ("a", "u"): "d2", ("u", "a"): "d3", ("i", "a"): "d4", ("u", "i"): "d5"}


def _last_hamzah(w) -> int | None:
    """The word's last segment if it is a voweled hamzah (a silent alif after it passed over: نَشَٰٓؤُاْ)."""
    if not w:
        return None
    j = len(w) - 1
    if len(w) > 1 and w[j].rasm == "ا" and w[j].silent and w[j - 1].hamzah is not None:
        j -= 1
    s = w[j]
    if s.hamzah is None or s.tatweel or s.small or s.tashil or s.vowel is None or s.tanwin is not None:
        return None
    if not (s.hamzah == "line" or s.rasm in ("ا", "و", "ي")):
        return None
    return j


def find_hamzatayn_kal(ctx: Ctx) -> list[Site]:
    """Two hamzahs at the meeting of two words, read joined: the key by the two vowels (the same: fath / kasr; else
    the five kinds)."""
    if not ctx.joined:
        return []
    w, n = ctx.word, ctx.nxt
    j = _last_hamzah(w)
    if j is None or n is None or not (_alif_hamzah(n) or _line(n)) or n.vowel not in ("a", "u", "i") or n.tanwin:
        return []
    v1, v2 = w[j].vowel, n.vowel
    if v1 == v2:
        return [Site("hamzatayn_kal_fath" if v1 == "a" else "hamzatayn_kal_kasr", j)]
    d = _DARB.get((v1, v2))
    return [Site("hamzatayn_kal_" + d, j)] if d else []


def act_hamzatayn_kal(ctx: Ctx, site: Site, v: str) -> list:
    """The first dropped (the madd before it is then a munfaṣil's, which the madd stratum finds), eased (the standalone
    dot), or made a wāw merged into the wāw before it; the second eased, made a madd letter (an alif with the alif after
    it dropped), an alif with ishbāʿ, or a wāw / yāʾ with its vowel."""
    if v in NONE:
        return []
    w, j = ctx.word, site.seg
    n = ctx.next_word
    a = n[0]
    s = w[j]
    if v == "isqat_ula":
        del w[j]
        return [(ctx.i, j - 1)]
    if v == "tashil_ula":
        w[j] = Seg(tatweel=True, hamzah="below" if s.vowel == "i" else "above", vowel=s.vowel, tashil=True, tags=s.tags)
        return [(ctx.i, j)]
    if v == "ibdal_ula_waw_idgham":
        p = w[j - 1]
        w[j - 1] = Seg(rasm=p.rasm, shadda=True, vowel=s.vowel, tags=p.tags)
        del w[j]
        return [(ctx.i, j - 1)]
    if v in ("tashil_thaniya", "tashil_ya", "tashil_waw"):
        n[0] = Seg(rasm="ا", hamzah="below" if a.vowel == "i" else "above", vowel=a.vowel, tashil=True, tags=a.tags)
        return [(ctx.i + 1, 0)]
    if v in ("ibdal_thaniya", "ibdal_thaniya_ishba"):
        b = n[1] if len(n) > 1 else None
        two = b is not None and b.rasm == "ا" and not b.vowel and not b.madd and not b.hamzah and not b.wasl \
            and not b.small and "wasl_istifham" not in b.tags
        n[0:2 if two else 1] = [Seg(rasm="ا", madd=v == "ibdal_thaniya_ishba", tags=a.tags | {"from_hamzah"})]
        return [(ctx.i + 1, 0)]
    if v in ("ibdal_waw", "ibdal_ya", "ibdal_thaniya_ya"):   # (on the rasm: the alif kept, the small letter over it)
        n[0:1] = _as_letter(a, "و" if v == "ibdal_waw" else "ي", a.vowel, a.tags | {"from_hamzah", "second_changed"})
        return [(ctx.i + 1, 0)]
    raise Unsupported(v)


HAMZ_RULES = (
    Rule("hamzatayn_wasl", "b", find_hamzatayn_wasl, act_hamzatayn_wasl),
    Rule("ibdal_sakin", "b", find_ibdal_sakin, act_ibdal_sakin),
    Rule("sakt_al", "b", find_sakt_al, act_none),
    Rule("naql", "b", find_naql, act_naql),
    Rule("hamzatayn", "b", find_hamzatayn, act_hamzatayn),
    Rule("hamzatayn_listed", "b", find_hamzatayn_listed, act_hamzatayn_listed),
    Rule("fa_damm", "b", find_fa_damm, act_fa_damm),
    Rule("hamz_mufrad_listed", "b", find_hamz_mufrad_listed, act_hamz_mufrad_listed),
    Rule("hadhf_damm", "b", find_hadhf_damm, act_hadhf_damm),
    Rule("naql_listed", "b", find_naql_listed, act_naql_listed),
    Rule("sakt_huruf", "b", find_sakt_huruf, act_sakt_huruf),
    Rule("sakt_mafsul", "b2", find_sakt_mafsul, act_none),
    Rule("naql_word", "b2", find_naql_word, act_naql_word),
    Rule("hamzatayn_kal", "b2", find_hamzatayn_kal, act_hamzatayn_kal),
)
