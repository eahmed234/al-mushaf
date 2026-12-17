"""The imālah stratum (docs/usul-model.md §5.3 (d)): fatḥ, taqlīl and imālah of an alif, drawn as the imālah sign in the
place of the fatḥah of the letter before it (or on the letter of a name in the openings). It runs after the hamz strata
(b, b2) and idghām (c), before madd (e):

  - the word's class is a tag of its base word (the letters as written before any rule), and the tag stays on its letter
    through the earlier strata: the letter is the one the hamz strata left (ٱلۡمَأۡوَىٰ after ibdāl, ٱلۡأُولَىٰ after naql),
    and an eased or moved hamzah does not change the class;
  - al-Sūsī's merge of a rāʾ with kasrah does not stop the imālah of the alif before it: the idghām is
    ʿāriḍ, so the kasrah counts as present (wafi 65). The class was read before the idghām stratum took the kasrah off;
  - idghām reads the next word's first letter with its fatḥah, not the imālah sign;
  - madd (e) reads a fatḥah with the imālah sign as a fatḥah (جَآءَ's muttaṣil for Ḥamzah).

One rule, `imala`. The word's class is a tag of base words (base.TAGS `imala:<class>`, read from
the word's own text). What the rule decides is the case, from what is around the word:

  stop         the rāʾ verb رءا at a stop has the case it has before a moving letter, imala_raa, also where waṣl joins
               it to a sākin (budur 107: رأى القمر and رأى الشمس stopped on are as رأى كوكبا); a ى after a tanwīn has one at a stop only
               (هُدٗى: `imala_stop`), as has تراءا's hamzah, the key imala_listed_stop of its own beside its rāʾ's
               imala_listed (26:61, budur 232); a listed word keeps its value at a stop: the stop's sukūn does not take away
               an imālah read in waṣl (wafi 155), each reader stops on his own aṣl (wafi 155-157), and the
               ruʾūs al-āy are listed tilted (وأحيا budur 309, عقباها budur 344).
  waṣl before a hamzat waṣl, the word ending in its alif (wafi 155-156): imala_wasl_sakin (after a rāʾ: _ra, al-Sūsī's khulf)
               instead of the word's class; for رءا, imala_raa_sakin.
  the count    the ruʾūs al-āy of the eleven sūrahs (wafi 146, 148-149) by the verse count the reading follows
               (Passage.count; tag ras_ay:<count>): imala_ras_ay, or imala_ras_ay_ha with the feminine ها before it.
  the word     dhawāt al-yāʾ after a rāʾ (stem_ra) imala_ya_ra; on the fuʿlā list (faala) imala_alif_tanith; the verb
               يحيى keeps imala_ya; أدرى's own case over dhawāt al-yāʾ and the listed entry (wafi 285); the five words
               never tilted (never_mumal, wafi 142-143) have no site but a listed one; a listed word has no site where a
               detector class already marks the word.

The key of each site is its category (the case names are in data/statements/cases.yaml). Values: fath (nothing), taqlil and imala (one sign in the text; the renderer draws taqlīl as an empty dot from the value, docs/render.md "Three signs"); for the verb رأى,
imala_rah (the rāʾ), imala_hamza (the hamzah), imala_both and taqlil_both (both). A listed word's imala_both marks its
letter and the letter with a fatḥah before it: ونأى's nūn with its hamzah (wafi 147; budur 189, 286), where imala and
taqlil mark the hamzah only.

A rule names no rāwī and no place: places are tags (base.py), the count is the reading's (Passage.count).
"""
from __future__ import annotations

from .rules import Ctx, Rule, Site, Unsupported

RAA = ("imala_raa", "imala_raa_sakin", "imala_raa_pronoun")
VALUES = ("fath", "taqlil", "imala")
RAA_VALUES = ("fath", "imala_both", "imala_hamza", "imala_rah", "taqlil_both")


def _classes(ctx: Ctx) -> list[tuple[int, str, bool, set]]:
    """(segment, class, at, the letter's tags) for every imālah class tag of the word (`imala:` always, `imala_stop:` at a
    stop)."""
    out = []
    for j, s in enumerate(ctx.word):
        for t in sorted(s.tags):
            if t.startswith("imala:"):
                parts = t.split(":")
                out.append((j, parts[1], "at" in parts[2:], s.tags | ({"imala_void"} if "void" in parts[2:] else set())))
            elif t.startswith("imala_stop:") and ctx.stop:
                out.append((j, t.split(":")[1], False, s.tags | {"imala_stopped"}))
    return out


def _case(ctx: Ctx, cls: str, at: bool, tags: set) -> str | None:
    """The category for a class in this context (None: no site). The next
    word's hamzat al-waṣl counts only where the word is joined to it (`Ctx.joined`): not over a sūrah's end, where
    the alif is read as ended on (wafi 155: dropped only in waṣl; decisions.md, «no connection» between two sūrahs)."""
    wasl = ctx.joined and ctx.nxt is not None and ctx.nxt.wasl
    if cls == "raa_ya":
        return "imala_raa"
    if cls in ("raa_verb", "raa_verb_pronoun"):
        if ctx.stop:   # the stop's case is that before a moving letter (budur 107: رأى القمر stopped on as رأى كوكبا)
            return "imala_raa_pronoun" if cls == "raa_verb_pronoun" else "imala_raa"
        return "imala_raa_pronoun" if cls == "raa_verb_pronoun" else "imala_raa_sakin" if wasl else "imala_raa"
    if "imala_stopped" in tags:
        return cls   # (added after the cases are refined)
    count = getattr(ctx.passage, "count", "kufi")
    if cls == "imala_ya" and f"ras_ay:{count}" in tags and (at or not (wasl and "alif_end" in tags)):
        return "imala_ras_ay_ha" if at and "ha_end" in tags else "imala_ras_ay"
    if cls == "imala_ya" and "verb_yahya" in tags:
        return cls
    if at:
        wasl = False   # (an alif inside the word: the next word's sākin is not after it)
    if wasl and "alif_end" in tags:
        return "imala_wasl_sakin_ra" if "stem_ra" in tags else "imala_wasl_sakin"
    if cls == "imala_ya":
        if "stem_ra" in tags:
            return "imala_ya_ra"
        if "faala" in tags:
            return "imala_alif_tanith"
    return cls


def find_imala(ctx: Ctx) -> list[Site]:
    detected, listed, own = [], [], []
    for j, cls, at, tags in _classes(ctx):
        if cls == "imala_listed":
            listed.append((j, tags))
            continue
        if cls == "imala_listed_stop":   # تراءا's hamzah at a stop: its own key, beside the rāʾ's (budur 232)
            own.append(Site(cls, j))
            continue
        if "never_mumal" in tags:
            continue   # (the gate: wafi 142-143)
        key = _case(ctx, cls, at, tags)
        if key is not None:
            detected.append((key, j, tags))
    if not detected:
        for j, tags in listed:   # (a detector's class marks the word already: the listed entry adds nothing)
            wasl = ctx.joined and ctx.nxt is not None and ctx.nxt.wasl
            key = ("imala_wasl_sakin_ra" if "stem_ra" in tags else "imala_wasl_sakin") \
                if wasl and "alif_end" in tags and "taraa" not in tags else "imala_listed"
            detected.append((key, j, tags))
    if any(k == "imala_adra" for k, _, _ in detected):   # أدرى's own case (wafi 285)
        detected = [x for x in detected if x[0] not in ("imala_ya", "imala_ya_ra", "imala_listed")]
    # (a class that marks no letter: a site that changes nothing)
    return [Site(k, j) for k, j, _ in detected] + own


def _void(s) -> bool:
    """The letter carries only classes that mark no letter (the tag is on the word's first letter)."""
    cls = [t for t in s.tags if t.startswith(("imala:", "imala_stop:"))]
    return bool(cls) and all(t.endswith(":void") for t in cls)


def act_imala(ctx: Ctx, site: Site, v: str) -> list:
    w, j = ctx.word, site.seg
    if _void(w[j]) and v in VALUES + RAA_VALUES:
        return []
    if site.key in RAA:
        if v not in RAA_VALUES:
            raise Unsupported(v)
        if v == "fath":
            return []
        h = next((k for k in range(j + 1, len(w)) if "imala_hamza" in w[k].tags), None)
        ks = [j] if v == "imala_rah" else [h] if v == "imala_hamza" else [j, h]
        return [_mark(ctx, k) for k in ks if k is not None]
    if v == "imala_both" and site.key == "imala_listed":   # ونأى: the nūn with the hamzah (wafi 147; budur 189, 286)
        k = j - 1
        if k < 0 or not w[k].rasm or w[k].vowel != "a":
            raise Unsupported(v)
        return [_mark(ctx, k), _mark(ctx, j)]
    if v not in VALUES:
        raise Unsupported(v)
    if v == "fath":
        return []
    return [_mark(ctx, j)]


def _mark(ctx: Ctx, k: int) -> tuple:
    """The imālah sign on segment k, in the fatḥah's place. A letter whose text already writes it (Ḥafṣ's lozenge,
    U+06EA, مَجۡر۪ىٰهَا: the same sign) is marked as written; any other gets the dot (U+065C)."""
    s = ctx.word[k]
    if not (s.imala and "imala_lozenge" in s.alt):
        ctx.word[k] = s.but(imala=True, alt=s.alt - {"imala_lozenge"})
    return (ctx.i, k)


IMALA_RULES = (
    Rule("imala", "d", find_imala, act_imala),
)
