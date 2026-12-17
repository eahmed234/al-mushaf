"""Rules (docs/usul-model.md §5.3) as functions over segments (the hamz stratum is in hamz.py).

A rule has two halves: `find(ctx)` says where it applies in one word (its sites, each with the parameter key it needs, the
category name), and `act(ctx, site, value)` applies one value and
returns the segments it touched. A rule never sees a rāwī or a place: `run` asks `params(key, word index)` for each
site's value. A rule reads its own word, the first segment of the next word and whether the boundary after its word is
a stop (`Ctx`); the only neighbour it writes is that first segment (`Ctx.set_next`). A rule that joins a word to the
next (the idghām and its ḍabṭ, the ghunnah, the naql and the two hamzahs across words, the munfaṣil) reads `Ctx.joined`:
not at a stop and not over a sūrah's end (`Ctx.sura_end`), which a passage over two sūrahs (a page) reads unjoined.

Strata, in order (§5.3; and f, the waqf of Ḥamzah and Hishām on the stopped word, waqf.py, §6): (a) first the three
madd keys that change no text (madd_arid at a stop, lin_hamz, madd_lazim_haraka: found on the word as given, before the
uṣūl; nothing drawn), the yāʾ al-iḍāfah, then the ṣilah of the hāʾ and of the mīm; (b, b2)
the hamzah inside a word, then across words (hamz.py); (e) madd, computed from the
segments the earlier rules left: a madd letter before a hamzah in its word (muttaṣil), at its word's end before a
hamzah (munfaṣil, the ṣilah letter included), before a sākin or a doubled letter (lāzim), and after a hamzah (badal).
The values drawn: a madd sign for muttaṣil and lāzim always, for munfaṣil unless qaṣr;
badal is never drawn (its sites are found, nothing is written).

Where a rule depends on another rule's choice, it reads the segments the earlier stratum left.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Callable

from .segments import Seg, Word


SILAH = frozenset({"silah"})   # the tag of a ṣilah letter a rule wrote (the madd stratum reads it as any madd letter)


class Unsupported(ValueError):
    """A value the rule does not model (the site is then not modelled)."""


@dataclass
class Passage:
    """Words in reading order, each a `Word`; `stops`: indices of words with a stop after them (the boundary is not
    read joined). The word after a stop is still the next word: the muṣḥaf writes some waṣl forms at a stop (the ṣilah
    of a hāʾ between two mutaḥarriks), and a rule that is waṣl-only checks `Ctx.stop`."""
    words: list[Word]
    stops: set[int] = field(default_factory=set)
    count: str = "kufi"   # the verse count the reading follows (data/counts.yaml): where the ruʾūs al-āy are


@dataclass
class Ctx:
    """One word as a rule sees it."""
    passage: Passage
    i: int

    @property
    def word(self) -> Word:
        return self.passage.words[self.i]

    @property
    def nxt(self) -> Seg | None:
        """The next word's first segment (None after the last word)."""
        ws = self.passage.words
        return ws[self.i + 1][0] if self.i + 1 < len(ws) and ws[self.i + 1] else None

    @property
    def stop(self) -> bool:
        return self.i in self.passage.stops or self.i + 1 >= len(self.passage.words)

    @property
    def sura_end(self) -> bool:
        """The word ends its sūrah (the spine's tag `sura_end`) and the passage reads on into the next sūrah with no
        stop after it (a page; at a stop `Ctx.stop` already says the word is not joined). Between two sūrahs the
        basmalah readers read the basmalah (wafi 45), Ḥamzah joins, and Warsh, Abū ʿAmr and Ibn ʿĀmir join or pause
        (wafi 46), the pause preferred (wafi 47): the default reading
        joins neither word to the other. The spine writes the last word for what follows it (`before_basmalah`)."""
        return not self.stop and any("sura_end" in x.tags for x in self.word)

    @property
    def joined(self) -> bool:
        """The word is read joined to the next: no stop after it and no sūrah's end (a rule across the boundary reads
        this; a ṣilah, whose letter the basmalah's and the next sūrah's first mutaḥarrik both keep, does not)."""
        return not self.stop and not self.sura_end

    @property
    def next_word(self) -> Word | None:
        """The next word itself (a rule of the hamz stratum across words changes its first letters: naql, two hamzahs)."""
        ws = self.passage.words
        return ws[self.i + 1] if self.i + 1 < len(ws) else None

    @property
    def prv(self) -> Word | None:
        """The word before (None at the passage's start or after a stop): its last segments are an edge a rule reads."""
        k = self.i - 1
        return self.passage.words[k] if k >= 0 and k not in self.passage.stops else None

    def set_next(self, seg: Seg) -> None:
        self.passage.words[self.i + 1][0] = seg


@dataclass(frozen=True)
class Site:
    key: str          # the parameter it needs (the category)
    seg: int          # the segment it is on
    ask: int = 0      # the word whose parameter it is, relative to this one (1: the next word's, as for the naql of a
                      # hamzah opening the next word into this word's last sākin)


@dataclass
class Hit:
    """One site and what was done there."""
    word: int
    rule: str
    key: str
    seg: int
    value: str | None
    touched: list      # [(word index, segment index)]
    error: str | None = None
    ask: int = 0       # Site.ask: the value was the word `word + ask`'s


# --- segment facts --------------------------------------------------------------------------------------------------

def madd_letter(segs: list[Seg], j: int) -> bool:
    """A madd letter: a small alif, wāw, yāʾ or high yāʾ with no vowel; an alif after a fatḥah, a wāw after a ḍammah, a
    yāʾ after a kasrah, with no vowel, sukūn, shadda or hamzah; ى read as alif after a fatḥah (no small alif on it)."""
    s = segs[j]
    if s.vowel or s.shadda or s.sukun or s.silent or s.hamzah is not None or s.wasl or "seat" in s.tags:
        return False
    if s.rasm == "ا" and j + 1 < len(segs) and segs[j + 1].attached and segs[j + 1].hamzah is not None:
        return False   # the seat of an eased hamzah drawn on it (a small alif with the dot)
    if s.attached and "from_hamzah" in s.tags:
        return False   # the small letter over a hamzah's kept seat (hamz._as_letter): the seat reads it, with its vowel
    if s.small in ("alif", "waw", "ya", "high_ya"):
        return True
    if s.small or s.tatweel:
        return False
    p = _before(segs, j)
    if p is None:
        return s.rasm == "ا" and "naql_after" in s.tags   # its vowel moved into the word before by naql
    if p.tanwin is not None:
        return False
    if s.rasm == "ا":
        return p.vowel == "a"
    if s.rasm == "و":
        return p.vowel == "u"
    if s.rasm == "ي":
        return p.vowel == "i"
    if s.rasm == "ى":
        nxt_small = j + 1 < len(segs) and segs[j + 1].small == "alif" and segs[j + 1].attached
        return p.vowel == "i" or (p.vowel == "a" and not nxt_small)
    return False


def _before(segs: list[Seg], j: int) -> Seg | None:
    """The segment read before segment j (silent letters skipped: the alif of وَجِاْيٓءَ, the yāʾ of وَمَلَإِيْهِۦ)."""
    k = j - 1
    while k >= 0 and segs[k].silent:
        k -= 1
    return segs[k] if k >= 0 else None


def last_sounding(segs: list[Seg]) -> int | None:
    """The last segment that is read: trailing silent letters (the alif after a plural wāw) skipped."""
    j = len(segs) - 1
    while j >= 0 and segs[j].silent:
        j -= 1
    return j if j >= 0 else None


def _sakin(s: Seg) -> bool:
    """A consonant with no vowel: a sukūn, or a bare rasm letter (the sākin yāʾ after an alif)."""
    return s.sukun or (s.rasm is not None and not s.small and s.vowel is None and not s.silent and s.hamzah is None
                       and not s.wasl and not s.shadda)


# --- the rules ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Rule:
    name: str
    stratum: str
    find: Callable[[Ctx], list[Site]]
    act: Callable[[Ctx, Site, str], list]
    raw: Callable | None = None   # where `find` is a wrapper that only notes its sites: the `find` it wraps (`Stratum`)


def _ya_case(ctx: Ctx) -> str:
    """The yāʾ al-iḍāfah's case, from what the next word starts with (the table's six cases)."""
    n = ctx.nxt
    if n is None or ctx.stop:   # (at a stop the next word is not read: the yāʾ's case is that of no next word)
        return "ya_idafa_other"
    if n.hamzah is not None:
        return {"a": "ya_idafa_fath", "i": "ya_idafa_kasr", "u": "ya_idafa_damm"}.get(n.vowel, "ya_idafa_other")
    if n.wasl:
        return "ya_idafa_lam" if "article" in n.tags else "ya_idafa_wasl"
    return "ya_idafa_other"


def find_ya_idafa(ctx: Ctx) -> list[Site]:
    return [Site(_ya_case(ctx), j) for j, s in enumerate(ctx.word) if "ya_idafa" in s.tags]


def act_ya_idafa(ctx: Ctx, site: Site, v: str) -> list:
    w, j = ctx.word, site.seg
    if v == "opened":
        w[j] = w[j].but(vowel="a")
    elif v == "sukun":
        return []
    elif v == "dropped":
        del w[j]
    else:
        raise Unsupported(v)
    return [(ctx.i, j)]


def _waslable(ctx: Ctx) -> bool:
    """A next word, read joined, not opening with a hamzat al-waṣl."""
    return ctx.nxt is not None and not ctx.stop and not ctx.nxt.wasl


def find_silah_mim(ctx: Ctx) -> list[Site]:
    """The mīm al-jamʿ before a mutaḥarrik (wafi 51), before a hamzat al-qaṭʿ its own key (Warsh's ṣilah, wafi 52). On
    a sūrah's last word (`Ctx.sura_end`) the ṣilah stays (the basmalah and the next sūrah open with a mutaḥarrik;
    decisions.md, «No joining rule crosses two sūrahs») but the next sūrah's hamzah is not read: nothing joins over a
    sūrah's end, so a ṣilah there is the one before a mutaḥarrik, and Warsh's, which only a hamzah calls, does not
    come (it came without its madd, a form no wajh reads: wafi 46-47, 52)."""
    w = ctx.word
    if not w or "mim_jam" not in w[-1].tags or not _waslable(ctx):
        return []
    hamzah = ctx.nxt.hamzah is not None and not ctx.sura_end
    return [Site("silah_mim_hamza" if hamzah else "silah_mim", len(w) - 1)]


def act_silah_mim(ctx: Ctx, site: Site, v: str) -> list:
    if v == "sukun":
        return []
    if v != "silah":
        raise Unsupported(v)
    w, j = ctx.word, site.seg
    w[j] = Seg(rasm=w[j].rasm, vowel="u", tags=w[j].tags)
    w.insert(j + 1, Seg(small="waw", tags=SILAH))
    touched = [(ctx.i, j), (ctx.i, j + 1)]
    n = ctx.nxt
    if n is not None and n.rasm == "م" and n.shadda:   # the mīm no longer merges into the next mīm
        ctx.set_next(n.but(shadda=False))
        touched.append((ctx.i + 1, 0))
    return touched


def _ha(ctx: Ctx) -> int | None:
    w = ctx.word
    return len(w) - 1 if w and "pronoun_ha" in w[-1].tags and "silah_listed" not in w[-1].tags else None


def find_silah_ha(ctx: Ctx) -> list[Site]:
    """After a sākin (silah_ha) or between two mutaḥarriks (silah_ha_mutaharrik), before a mutaḥarrik. The second is
    written at a stop too (the muṣḥaf writes the ṣilah at an āyah's end)."""
    j = _ha(ctx)
    if j is None or j == 0:
        return []
    w, h, p, n = ctx.word, ctx.word[j], _before(ctx.word, j), ctx.nxt
    if p is None or h.vowel not in ("i", "u") or n is None or n.wasl:
        return []
    after_sakin = (p.rasm in ("ي", "و", "ا", "ى") and p.vowel is None) or p.sukun or p.small == "alif" \
        or (h.shadda and p.rasm == "ه" and p.vowel is None)
    if after_sakin:
        return [Site("silah_ha", j)] if not ctx.stop else []
    if p.vowel is not None and n.vowel is not None:
        return [Site("silah_ha_mutaharrik", j)]
    return []


def act_silah_ha(ctx: Ctx, site: Site, v: str) -> list:
    if v == "none":
        return []
    if v != "silah":
        raise Unsupported(v)
    w, j = ctx.word, site.seg
    w.insert(j + 1, Seg(small="ya" if w[j].vowel == "i" else "waw", tags=SILAH))
    return [(ctx.i, j + 1)]


def find_silah_listed(ctx: Ctx) -> list[Site]:
    """A listed hāʾ, before a word read joined or at a stop (the muṣḥaf writes its waṣl form there too: يَرَهُۥ 99:8)."""
    w = ctx.word
    if ctx.nxt is None:
        return []
    return [Site("silah_ha_listed", j) for j, s in enumerate(w) if "silah_listed" in s.tags][-1:]


def act_silah_listed(ctx: Ctx, site: Site, v: str) -> list:
    """The listed hāʾ under its value: with or without a hamzah before it (أرجه), then
    its ṣilah, its vowel alone, or sukūn."""
    w, j = ctx.word, site.seg
    rest, touched, hamz = v, [], False
    if v.startswith(("hamz_", "nohamz_")):
        hamz, rest = v.startswith("hamz_"), v.split("_", 1)[1]
    if rest not in ("silah", "kasr_silah", "damm_silah", "none", "kasr_ha", "damm_qasr", "kasr_qasr", "sukun"):
        raise Unsupported(v)
    if hamz:
        p = w[j - 1]
        if hamz and not (p.rasm == "ي" and p.hamzah is not None):
            w.insert(j, Seg(rasm="ي", hamzah="above", sukun=True))
            touched.append((ctx.i, j))
            j += 1
    h, p = w[j], w[j - 1]
    if rest == "sukun":
        w[j] = h.but(vowel=None, sukun=True)
        return touched + [(ctx.i, j)]
    if rest.startswith("damm"):
        vowel = "u"
    elif rest.startswith("kasr") or p.vowel == "i" or (p.rasm == "ي" and p.hamzah is not None):
        vowel = "i"
    else:
        vowel = h.vowel or ("u" if p.vowel in ("a", "u") else "i")
    w[j] = h.but(vowel=vowel, sukun=False)
    touched.append((ctx.i, j))
    if rest in ("silah", "kasr_silah", "damm_silah"):
        w.insert(j + 1, Seg(small="ya" if vowel == "i" else "waw", tags=SILAH))
        touched.append((ctx.i, j + 1))
    return touched


def find_muttasil(ctx: Ctx) -> list[Site]:
    """A madd letter before a hamzah with a vowel in its word (before a sākin hamzah the spine draws none: فَٱدَّٰرَٰءۡتُمۡ)."""
    w = ctx.word
    return [Site("muttasil", j) for j in range(len(w) - 1)
            if madd_letter(w, j) and w[j + 1].hamzah is not None and not w[j + 1].sukun
            and not w[j].tags & {"inner_munfasil", "idkhal"}]


def act_sign(ctx: Ctx, site: Site, v: str) -> list:
    """A madd sign on the site's letter, for any length but qaṣr."""
    if v == "qasr":
        return []
    if v not in ("tawassut", "ishba", "tul"):
        raise Unsupported(v)
    w, j = ctx.word, site.seg
    if w[j].madd:
        return []
    w[j] = w[j].but(madd=True)
    return [(ctx.i, j)]


def find_munfasil(ctx: Ctx) -> list[Site]:
    """A madd letter ending the word before the next word's hamzah. Written at a stop too, as the muṣḥaf writes the waṣl
    form at an āyah's end (KFGQPC: Ḥafṣ, Shuʿbah, Warsh with the sign on 20:73's last word, Qālūn and al-Bazzī with
    their qaṣr without it); not after a sūrah's last word (tag sura_end: at a stop, or read on into the next sūrah,
    `Ctx.sura_end`), nor after the passage's last word."""
    w = ctx.word
    out = [Site("munfasil", j) for j, s in enumerate(w) if "inner_munfasil" in s.tags]
    j = last_sounding(w)
    if j is not None and madd_letter(w, j) and ctx.nxt is not None and ctx.nxt.hamzah is not None \
            and not any("sura_end" in x.tags for x in w):
        out.append(Site("munfasil", j))
    return out


def find_lazim(ctx: Ctx) -> list[Site]:
    w = ctx.word
    out = [Site("madd_lazim_harfi", j) for j, s in enumerate(w) if "madd_harfi" in s.tags]
    out += [Site("madd_lazim", j) for j in range(len(w) - 1)
            if madd_letter(w, j) and (w[j + 1].shadda or _sakin(w[j + 1]) or "naql_vowel" in w[j + 1].tags)
            and w[j + 1].hamzah is None and "short" not in w[j].tags and "merged" not in w[j + 1].tags]
    # across words: a madd letter ending the word before a doubled first letter (al-Bazzī's tāʾāt; wafi 79), not where
    # the letter itself merged into it
    j = last_sounding(w)
    n = ctx.nxt
    if j is not None and madd_letter(w, j) and not ctx.stop and n is not None and n.shadda and not n.wasl \
            and n.rasm != w[j].rasm:
        out.append(Site("madd_lazim", j))
    return out


def find_badal(ctx: Ctx) -> list[Site]:
    """A madd letter after a hamzah kept or changed (wafi 75-76), one site per word.

    The alif: a hamzah on an alif or on the line followed by the alif of a madd (أٓ, or ءَا); and a hamzah tagged `badal_listed`. (A hamzah on a kashida before an alif is not
    its site: see build/badal/survey_warsh.txt for the alifs it leaves.) After the hamz stratum,
    the madd after a hamzah that was moved away (naql): the alif a naql left with the madd glyph (`naql_madd`), or the
    small alif after the seat a naql left; and after the second of two hamzahs across words made a wāw or yāʾ
    (`second_changed`: يَالِهَةٗ). Not an alif the hamz stratum made of a second hamzah (`from_hamzah`): that alif is
    the hamzah itself.

    The wāw and the yāʾ (`_badal_waw_ya`; ruled 2026-12-09, docs/decisions.md): where the word has no alif site."""
    w = ctx.word
    alif = [Site("badal", j) for j in range(len(w)) if "badal_listed" in w[j].tags or "naql_madd" in w[j].tags
            or (w[j].small == "alif" and j and "seat" in w[j - 1].tags and not w[j - 1].vowel) or
            (w[j].hamzah in ("above", "below", "line") and w[j].rasm in ("ا", None) or "second_changed" in w[j].tags)
            and not w[j].tatweel
            and (w[j].madd or (w[j].vowel == "a" and w[j].tanwin is None and j + 1 < len(w) and w[j + 1].rasm == "ا"
                               and "from_hamzah" not in w[j + 1].tags and madd_letter(w, j + 1)
                               and not _before_sakin(w, j + 1) and not _munfasil_end(ctx, j + 1)))][:1]
    return alif or _badal_waw_ya(ctx)[:1]


WAW_YA = {"و": "u", "ي": "i", "ى": "i", "waw": "u", "ya": "i", "high_ya": "i"}   # the letter → the vowel it lengthens
NOT_THE_WORDS = frozenset({"silah", "ya_zaida_letter"})   # a letter a rule wrote that is not in every reading's word


def _badal_waw_ya(ctx: Ctx) -> list[Site]:
    """A wāw of madd after a hamzah with a ḍammah, a yāʾ of madd after one with a kasrah (wafi 75-76: آمن… أوتوا,
    يؤوسا, رءوف, متكئون, متكئين, لإيلاف; وأوحي, أوتيتم): the hamzah kept or eased (the site is the hamzah's segment),
    made a letter (`second_changed`), or moved away by a naql (the site is the madd letter's: قَدُ اوتِيتَ, قُلِ اِي,
    ٱلُاولَىٰ, لِلِيمَٰنِ). A hamzah on a kashida counts here (wafi 76 names يؤوسا, متكئون, متكئين, written on one).
    As the alif's: not a madd letter before a sākin or a doubled letter (`_before_sakin`), nor one ending its word
    before a hamzah (`_munfasil_end`: جَآءُوٓ أَبَاهُمۡ, the munfaṣil's), nor a letter made of a hamzah (`from_hamzah`).
    Not the badal's (wafi 76: Warsh reads them with qaṣr only, as every qāriʾ, so they are no choice): a hamzah kept after
    a sākin ṣaḥīḥ in its word (مَذۡءُومٗا, مَسۡـُٔولٗا, مَّسۡـُٔولُونَ; the article's lām is not of the word: من آمن, wafi
    76). إسرائيل's yāʾ is the listed row's (badal.yaml, wafi 76: Warsh's qaṣr at its places). A letter a rule
    wrote that is not in the word (`NOT_THE_WORDS`: the ṣilah, the yāʾ zāʾidah of دُعَآءِۦ 14:40) is left: its badal is
    not stated on wafi 75-77. The madd letter after hamzat al-waṣl at a start (ٱئۡتِ, wafi 77) is no site: the model
    reads the word joined, where that letter is the hamzah itself (`from_hamzah`) or the hamzah stays."""
    w = ctx.word
    out = []
    for k in range(1, len(w)):
        s = w[k]
        want = WAW_YA.get(s.small) if s.small else WAW_YA.get(s.rasm)
        if want is None or s.silent or s.wasl or s.tags & NOT_THE_WORDS or "from_hamzah" in s.tags:
            continue
        h = k - 1
        while h >= 0 and (w[h].silent or w[h].small in ("high_waw", "high_ya") and w[h].attached):
            h -= 1   # (a small letter over a kept seat, hamz._as_letter: the seat is the letter before)
        if h < 0:
            continue
        p = w[h]
        if "seat" in p.tags:   # (the article's naql leaves the vowel on the lām before the seat; across words on the seat)
            vowel = p.vowel or (w[h - 1].vowel if h > 0 else None)
            site = k
        elif p.hamzah is not None or "second_changed" in p.tags:
            vowel, site = p.vowel, h
            if p.hamzah is not None and _after_sahih(w, h):
                continue
        else:
            continue
        if vowel != want or p.tanwin is not None or s.vowel or s.shadda or s.sukun or s.hamzah is not None:
            continue
        if _before_sakin(w, k) or _munfasil_end(ctx, k):
            continue
        out.append(Site("badal", site))
    return out


def _after_sahih(w, h: int) -> bool:
    """The hamzah at h follows a sākin ṣaḥīḥ joined to it in its word (wafi 76): not a madd or līn letter, not the
    article's lām (ٱلۡ, لِلۡ: for this rule the sākin of another word, as in wafi 76's من آمن)."""
    b = h - 1
    while b >= 0 and w[b].silent:
        b -= 1
    if b < 0:
        return False
    s = w[b]
    if s.rasm is None or s.rasm in ("ا", "و", "ي", "ى") or s.vowel or s.shadda or s.small or s.hamzah is not None \
            or s.wasl or s.tanwin is not None:
        return False
    if s.rasm == "ل" and b > 0 and (w[b - 1].wasl or w[b - 1].rasm == "ل"):
        return False
    return True


def _munfasil_end(ctx: Ctx, j: int) -> bool:
    """The madd letter ends its word before a hamzah, read joined (رَءَآ أَيۡدِيَهُمۡ): the munfaṣil's, not a badal."""
    n = ctx.nxt
    return j == last_sounding(ctx.word) and not ctx.stop and n is not None and n.hamzah is not None


def _before_sakin(w, j: int) -> bool:
    """The madd letter is before a sākin or a doubled letter (ءَآمِّينَ): the lāzim's, not a badal."""
    return j + 1 < len(w) and (w[j + 1].shadda or _sakin(w[j + 1])) and w[j + 1].hamzah is None


def act_badal(ctx: Ctx, site: Site, v: str) -> list:
    """A length the muṣḥaf does not draw, but for one shape: the alif a naql left with the madd glyph of أٓ (two alifs
    written as one), whose glyph goes with qaṣr."""
    w, j = ctx.word, site.seg
    if v not in ("qasr", "tawassut", "tul"):
        raise Unsupported(v)
    if v == "qasr" and "naql_madd" in w[j].tags and w[j].madd:
        w[j] = w[j].but(madd=False)
        return [(ctx.i, j)]
    return []


def act_none(ctx: Ctx, site: Site, v: str) -> list:
    """A length the muṣḥaf does not draw."""
    return []


# --- the three madd keys that change no text ---------------------------------
# Found on the word as given (the base word or the rāwī's variant), before any rule has changed it: they run first in
# stratum a, on the text before the uṣūl. No value is drawn (`act_none`).

def find_madd_arid(ctx: Ctx) -> list[Site]:
    """At a stop: the madd letter (or dagger alif) before the last letter that base.py tags `arid` (patterns.madd_arid;
    «madd ʿāriḍ li-l-sukūn», wafi 79-80, idah 85)."""
    if not ctx.stop:
        return []
    return [Site("madd_arid", j) for j, s in enumerate(ctx.word) if "arid" in s.tags][:1]


def find_lin_hamz(ctx: Ctx) -> list[Site]:
    """The līn letter before a hamzah in its word that base.py tags `lin` (patterns.lin_hamz;
    wafi 82-83, idah 84)."""
    return [Site("lin_hamz", j) for j, s in enumerate(ctx.word) if "lin" in s.tags][:1]


def find_lazim_haraka(ctx: Ctx) -> list[Site]:
    """The mīm ending a sūrah's opening letters (its name drawn with a madd: `madd_harfi`), read joined (not at a stop)
    before a word that opens with a hamzat waṣl or a hamzah: the mīm moved with a ḥarakah not its own (wafi 80-81). On
    the spine these are الٓمٓ before ٱللَّهُ (3:1-2) and before أَحَسِبَ (29:1-2), the two words it names; the opening letters ending in a mīm before any other word do not
    qualify."""
    w, n = ctx.word, ctx.nxt
    if ctx.stop or not w or n is None or not all("fawatih" in s.tags for s in w):
        return []
    j = len(w) - 1
    if w[j].rasm == "م" and "madd_harfi" in w[j].tags and (n.wasl or n.hamzah is not None):
        return [Site("madd_lazim_haraka", j)]
    return []


MADD_KEY_RULES = (
    Rule("madd_arid", "a", find_madd_arid, act_none),
    Rule("lin_hamz", "a", find_lin_hamz, act_none),
    Rule("lazim_haraka", "a", find_lazim_haraka, act_none),
)


from .hamz import HAMZ_RULES  # noqa: E402  (hamz.py builds on the definitions above)
from .idgham import IDGHAM_RULES  # noqa: E402
from .imala import IMALA_RULES  # noqa: E402
from .shape import SHAPE_RULES  # noqa: E402
from .waqf import WAQF_RULES  # noqa: E402

RULES = (
    *MADD_KEY_RULES,   # (first: on the word as given)
    Rule("ya_idafa", "a", find_ya_idafa, act_ya_idafa),
    Rule("silah_listed", "a", find_silah_listed, act_silah_listed),
    Rule("silah_ha", "a", find_silah_ha, act_silah_ha),
    Rule("silah_mim", "a", find_silah_mim, act_silah_mim),
    *SHAPE_RULES,
    *HAMZ_RULES,
    *IDGHAM_RULES,
    *IMALA_RULES,
    Rule("muttasil", "e", find_muttasil, act_sign),
    Rule("munfasil", "e", find_munfasil, act_sign),
    Rule("lazim", "e", find_lazim, act_sign),
    Rule("badal", "e", find_badal, act_badal),
    *WAQF_RULES,
)
# b: the hamz stratum inside a word; b2: across a word boundary (naql into the word before, two hamzahs of two words),
# after every word's own hamz, so that it reads the word's hamzah as the word's own rules left it; c: idghām (idgham.py),
# the meeting of a word's last letter with the next word's first, once the hamzah has settled both; d: imālah (imala.py),
# read from the word's class (a tag), so an idghām that took a kasrah away does not stop it (wafi 65); f: the waqf of
# Ḥamzah and Hishām on the stopped word (waqf.py, docs/usul-model.md §6), after madd, taking its stop
# forms from the word as read
STRATA = ("a", "b", "b2", "c", "d", "e", "f")
FAMILY = {"ya_idafa": "yaa", "silah_listed": "silah", "silah_ha": "silah", "silah_mim": "silah", "muttasil": "madd",
          "munfasil": "madd", "lazim": "madd", "badal": "madd", **{r.name: "madd" for r in MADD_KEY_RULES},
          **{r.name: "hamz" for r in HAMZ_RULES},
          **{r.name: "idgham" for r in IDGHAM_RULES}, "imala": "imala", "ha_jam": "ha_mim_jam", "ya_zaida": "ya_zaida",
          "waqf_scope": "waqf", "waqf_order": "waqf", "waqf": "waqf"}


# --- which rule of a stratum finds a site next ------------------------------------------------------------------------
# Most steps find nothing, and the same three words come back in every rāwī's reading, in the sūrah's and the āyah's
# passage and under every choice. `find` reads nothing but its Ctx (word i, its neighbours, the stops, the count), so
# which rule finds a site first is kept per state of those. Only the index is kept: a rule that has a site is asked again.
# Off unless a batch asks for it (`keep_next`: the workers of tools/recorded.py and render/pack.py, which empty it before each
# unit): a table outlives a test's patch of what a `find` calls, and would hide the fault it plants.

_SEG_IDS: dict = {}    # (Seg.wk, tags without the marks' segment ids) → a number never given to another state
_WORD_IDS: dict = {}   # (its segments' numbers, its boundary) → the same for a word
_NEXT: dict = {}       # the raw finds of a stratum → {(first rule asked, the state): index of the next rule with a site}
_NUMBER = itertools.count()
_LIMIT = 400_000       # entries of each table, which is emptied past it


_keep_next = False


def keep_next(on: bool = True) -> None:
    """Whether the strata made from here on use the table."""
    global _keep_next
    _keep_next = on


def clear_memo() -> None:
    _NEXT.clear()


def _seg_id(s: Seg) -> int:
    d = s.__dict__
    n = d.get("_sid")
    if n is None:
        tags = s.tags
        if any(t[0] == "#" for t in tags):   # (records.ID: where the segment stands, read by no rule)
            tags = frozenset(t for t in tags if t[0] != "#")
        k = (s.wk, tags)
        n = _SEG_IDS.get(k)
        if n is None:
            if len(_SEG_IDS) > _LIMIT:
                _SEG_IDS.clear()
            n = _SEG_IDS[k] = next(_NUMBER)
        d["_sid"] = n
    return n


def _word_id(w) -> int:
    k = (*map(_seg_id, w), None, w.pause, w.sajdah, w.pause_back, w.line, w.line_back)
    n = _WORD_IDS.get(k)
    if n is None:
        if len(_WORD_IDS) > _LIMIT:
            _WORD_IDS.clear()
        n = _WORD_IDS[k] = next(_NUMBER)
    return n


class Stratum(tuple):
    """One stratum's rules, with the table of `_NEXT` they share where every one names its `raw` find."""
    def __new__(cls, rules):
        self = super().__new__(cls, rules)
        raw = tuple(r.raw for r in self)
        self.next = _NEXT.setdefault(raw, {}) if _keep_next and None not in raw else None
        return self


def _state(passage: Passage, i: int, ids) -> tuple:
    """What a `find` on word i can read (Ctx); `ids`: each word's `_word_id`."""
    return (ids[i - 1] if i > 0 and i - 1 not in passage.stops else -1, ids[i],
            ids[i + 1] if i + 1 < len(passage.words) else -1, i in passage.stops, passage.count)


def run(passage: Passage, params: Callable[[str, int], str], rules=RULES, keep: list | None = None,
        hits: list | None = None) -> list[Hit]:
    """Every rule over the passage, stratum by stratum, word by word. `params(key, word index)` gives each site's value.
    A value the rule does not model leaves the word as it was before that rule and is reported in `Hit.error`.
    The hits are appended to `hits` (a new list if None), which is returned. With `keep` (a list), each stratum run
    appends to it (mid, out, ev): every word's state before its step and after it, and the range of `hits` its step
    appended (the default reading's walk, walk.py, taken from the run itself)."""
    hits = [] if hits is None else hits
    ws = passage.words
    ids = None
    for stratum in STRATA:
        rs = Stratum(r for r in rules if r.stratum == stratum)
        if not rs:
            continue
        if ids is None and rs.next is not None:
            ids = [_word_id(w) for w in ws]
        if keep is None:
            for i in range(len(ws)):
                run_word(passage, i, rs, params, hits, ids)
            continue
        n = len(ws)
        mid, out, ev = [None] * n, [None] * n, [None] * n
        for i in range(n):
            mid[i] = ws[i].copy()
            a = len(hits)
            run_word(passage, i, rs, params, hits, ids)
            ev[i] = (a, len(hits))
            out[i] = ws[i].copy()
        keep.append((mid, out, ev))
    return hits


def run_word(passage: Passage, i: int, rs, params, hits: list, ids: list | None = None) -> None:
    """One stratum's rules `rs` on word i (one step of `run`), its hits appended to `hits`. It reads word i, word i - 1
    as this stratum left it (Ctx.prv), word i + 1 as the stratum before left it (Ctx.nxt, Ctx.next_word), the passage's
    stops and count, and `params`; it writes word i and word i + 1 only (walk.py relies on this). `ids`: every word's
    `_word_id`, kept true to the words here (None: only the three words' are taken)."""
    ctx = Ctx(passage, i)
    table = getattr(rs, "next", None)
    j, n = 0, len(rs)
    if table is not None and ids is None:
        ids = {k: _word_id(passage.words[k]) for k in (i - 1, i, i + 1) if 0 <= k < len(passage.words)}
    while j < n:
        if table is None:
            k, sites = j, rs[j].find(ctx)
        else:
            key = (j, *_state(passage, i, ids))
            k = table.get(key)
            if k is None:
                for k in range(j, n):
                    if sites := rs[k].find(ctx):
                        break
                else:
                    k = n
                if len(table) > _LIMIT:
                    table.clear()
                table[key] = k
            elif k < n:
                sites = rs[k].find(ctx)
            if k == n:
                return
        r, j = rs[k], k + 1
        for site in sites:
            v = params(site.key, i + site.ask)
            try:
                touched = r.act(ctx, site, v)
                hits.append(Hit(i, r.name, site.key, site.seg, v, touched, ask=site.ask))
            except Unsupported as e:
                hits.append(Hit(i, r.name, site.key, site.seg, v, [], error=f"unsupported value {e}", ask=site.ask))
        if table is not None:   # (a site was acted on: the two words a step may write)
            for x in (i, i + 1):
                if x < len(passage.words):
                    ids[x] = _word_id(passage.words[x])
