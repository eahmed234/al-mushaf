"""The word-shape leftovers of stratum (a) (docs/usul-model.md §5.3): the hāʾ and mīm of the plural pronoun
(data/usul/ha_mim_jam.yaml) and the yāʾāt al-zawāʾid (ya_zaida.yaml). Run after the ṣilah of the hāʾ and the mīm (as
the old engine's transforms are ordered), before the hamzah, the idghām and the madd: the madd stratum reads a kept
yāʾ before a hamzah as a munfaṣil, and the idghām stratum sees the word's real last letter (يَهۡدِيَنِۦ رَبِّي is not a
nūn meeting a rāʾ).

  ha_jam        the plural pronoun's hāʾ with kasrah after a sākin yāʾ or a kasrah, before a hamzat waṣl (ha_jam_sakin_yaa,
                ha_jam_sakin_kasra); in عليهم إليهم لديهم (ha_jam_yaa, tag ha_yaa); after the sākin yāʾ for the plural,
                feminine plural and dual (ha_jam_yaqub); at the listed places whose yāʾ the jazm dropped (ha_jam_dropped,
                tag ha_dropped): damm_ha gives it ḍammah.
  mim_jam_sakin the plural mīm before a hamzat waṣl: ḍammah (Ḥafṣ's text), kasrah, or the hāʾ's vowel (itbāʿ).
  ya_zaida      a listed yāʾ zāʾidah (tag ya_zaida): kept in waṣl, at a stop, in both, or dropped; a small yāʾ after the
                kasrah. Where Ḥafṣ keeps it written small (ءَاتَىٰنِۦَ, tag ya_zaida_hafs) the value drops it or, at a
                stop, takes its fatḥah off.

The rules read the word's written clusters with the old engine's own helpers (mushaf_data.usul `_plural_ha`,
`_yaqub_ha`, copied below unchanged), as idgham.py does; the places are tags (base.TAGS).
"""
from __future__ import annotations

from .idgham import _clusters, _listed
from .rules import Ctx, Rule, Site
from .segments import Seg
from .text import DAMMA, FATHA, KASRA, SHADDA, SUKUN, VOWELS


def _vowelled(c: str) -> bool:
    return bool(set(c[1:]) & {FATHA, DAMMA, KASRA})


def _plural_ha(cls: list[str]) -> int:
    """The index of the plural pronoun's hāʾ (the one before the final mīm). (mushaf_data.usul._plural_ha)"""
    return max(k for k, c in enumerate(cls[:-1]) if c[0] == "\u0647" and cls[k + 1][0] == "\u0645")


def _yaqub_ha(cls: list[str]) -> int | None:
    """The index of the hāʾ in a word that ends with the plural (هِمۡ), feminine-plural (هِنَّ) or dual (هِمَا) pronoun right
    after a sākin yāʾ, else None (idah 55: not the singular, not after another letter or a moving yāʾ); the mīm sākin, or
    bare where Ḥafṣ's text writes no sukūn on it before a bāʾ or a mīm. (mushaf_data.usul._yaqub_ha)"""
    n = len(cls)
    for k in (n - 2, n - 3):
        if k < 1 or cls[k][0] != "\u0647" or KASRA not in cls[k]:
            continue
        rest = cls[k + 1:]
        plural = len(rest) == 1 and rest[0][0] == "\u0645" and (SUKUN in rest[0] or not set(rest[0][1:]) & VOWELS)
        fem = len(rest) == 1 and rest[0][0] == "\u0646" and SHADDA in rest[0]
        dual = len(rest) == 2 and rest[0][0] == "\u0645" and FATHA in rest[0] and rest[1][0] == "\u0627"
        y = cls[k - 1]
        if (plural or fem or dual) and y[0] == "\u064a" and not set(y[1:]) & {FATHA, DAMMA, KASRA, SHADDA}:
            return k
    return None


def find_ha_jam(ctx: Ctx) -> list[Site]:
    """mushaf_data.usul._find_ha_mim_jam, _find_ha_jam_yaqub and the ha_jam_dropped places, over the clusters."""
    w = ctx.word
    cls, st = _clusters(w)
    if not cls:
        return []
    n = ctx.nxt
    wasl = n is not None and n.wasl
    last = cls[-1]
    out = []
    # (the mīm and hāʾ as Ḥafṣ writes them: a ṣilah letter the earlier rules wrote after the mīm is passed over)
    silah = last[0] in "ۥۦ" and len(cls) > 1 and cls[-2][0] == "م"
    core = cls[:-1] if silah else cls
    last = core[-1]
    if len(core) >= 3 and last[0] == "م" and core[-2][0] == "ه" and KASRA in core[-2]:
        yaa = core[-3][0] == "ي" and not _vowelled(core[-3])
        if DAMMA in last and wasl and (yaa or KASRA in core[-3]):
            out += [Site("ha_jam_sakin_yaa" if yaa else "ha_jam_sakin_kasra", st[len(core) - 2]),
                    Site("mim_jam_sakin", st[len(core) - 1])]
        elif (SUKUN in last or not set(last[1:]) & VOWELS or silah) and not wasl \
                and SUKUN in core[-3] and core[-3][0] == "ي" and _listed(w, "ha_yaa"):
            out.append(Site("ha_jam_yaa", st[len(core) - 2]))
    k = _yaqub_ha(core)
    if k is not None and not _listed(w, "ha_yaa") and not (wasl and core[k + 1][0] == "م" and len(core) == k + 2):
        out.append(Site("ha_jam_yaqub", st[k]))
    if _listed(w, "ha_dropped"):
        try:
            out.append(Site("ha_jam_dropped", st[_plural_ha(core)]))
        except ValueError:
            pass
    return out


def act_ha_jam(ctx: Ctx, site: Site, v: str) -> list:
    w = ctx.word
    if site.key == "mim_jam_sakin":
        if v not in ("kasr_mim", "itbaa"):
            return []
        h = next(j for j in range(site.seg - 1, -1, -1) if w[j].rasm == "ه")
        vowel = "i" if v == "kasr_mim" or w[h].vowel == "i" else "u"
        w[site.seg] = w[site.seg].but(vowel=vowel)
        return [(ctx.i, site.seg)]
    if v != "damm_ha" or w[site.seg].vowel != "i":
        return []
    w[site.seg] = w[site.seg].but(vowel="u")
    return [(ctx.i, site.seg)]


def find_ya_zaida(ctx: Ctx) -> list[Site]:
    w = ctx.word
    if not w or not (_listed(w, "ya_zaida") or _listed(w, "ya_zaida_hafs")):
        return []
    return [Site("ya_zaida_listed", len(w) - 1)]


def act_ya_zaida(ctx: Ctx, site: Site, v: str) -> list:
    """mushaf_data.usul._apply_ya_zaida, the munfaṣil's madd sign left to the madd stratum."""
    w = ctx.word
    kept = (v in ("kept_wasl", "kept_both") and not ctx.stop) or (v in ("kept_both", "kept_waqf") and ctx.stop)
    j = len(w) - 1
    if w[j].small == "ya" and _listed(w, "ya_zaida_hafs"):
        if not kept:
            del w[j]
            return [(ctx.i, j - 1)]
        if ctx.stop:
            w[j] = w[j].but(vowel=None)
            return [(ctx.i, j)]
        return []
    if not kept:
        return []
    w.append(Seg(small="ya", tags=frozenset({"ya_zaida_letter"})))
    return [(ctx.i, len(w) - 1)]


SHAPE_RULES = (
    Rule("ha_jam", "a", find_ha_jam, act_ha_jam),
    Rule("ya_zaida", "a", find_ya_zaida, act_ya_zaida),
)
