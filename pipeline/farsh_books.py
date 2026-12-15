"""The farsh from al-Wāfī and al-Īḍāḥ's farsh chapters (ruled 2026-11-27: shorter and more targeted
than al-Budūr's per-place commentary).

    python3 -m pipeline.farsh_books validate pipeline/out/farsh/wafi     check the readers' rows
    python3 -m pipeline.farsh_books anchor wafi 231-242                  rows → places, report

Rows (pipeline/prompt_farsh.md) name a word by sūrah, āyah (al-Īḍāḥ) and the book's own words; no
word lists go to the reader. `anchor` finds the places (within the sūrah, narrowed by the āyah when given).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from functools import lru_cache

from mushaf_core.ruwat import RUWAT
from mushaf_model.text import skel
from tools import book

OUT = Path(__file__).with_name("out") / "farsh"
READERS = {"wafi": set(RUWAT[:14]), "idah": set(RUWAT[14:])}
FIELDS = ("sura", "ayah", "word", "words", "where", "sites", "readers", "khulf", "reading", "condition", "quote")


def parse_pages(spec: str) -> list[int]:
    """"3-5,9" as [3, 4, 5, 9]."""
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


def _squash(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


@lru_cache(maxsize=4)
def _squashed_pages(slug: str) -> list[str]:
    return [_squash(p) for p in book.pages(slug)]


def locate(slug: str, page: int, quote: str):
    """[page, start, end] of the quote on the page (or the next page's start), or None."""
    q = _squash(quote)
    if not q:
        return None
    ps = _squashed_pages(slug)
    k = ps[page].find(q)
    if k >= 0:
        if ps[page].find(q, k + 1) >= 0:
            return None  # on the page twice: which place it reads from is unclear
        return [page, k, k + len(q)]
    if page + 1 < len(ps):
        k = ps[page + 1].find(q)
        if 0 <= k < 700:
            return [page + 1, k, k + len(q)]
    return None


def check_row(r: dict, slug: str, page: int) -> list[str]:
    bad = [f"missing {k}" for k in FIELDS if k not in r]
    if bad:
        return bad
    if not isinstance(r["sura"], int) or not 1 <= r["sura"] <= 114:
        bad.append(f"sura {r['sura']!r}")
    if r["ayah"] is not None and not isinstance(r["ayah"], int):
        bad.append(f"ayah {r['ayah']!r}")
    if r["where"] not in ("here", "all", "listed"):
        bad.append(f"where {r['where']!r}")
    if not r["readers"] or not set(r["readers"]) <= READERS[slug]:
        bad.append(f"readers outside the book's: {sorted(set(r['readers']) - READERS[slug])}")
    if not set(r["khulf"]) <= set(r["readers"]):
        bad.append("khulf not among readers")
    if not str(r["words"]).strip() or not str(r["word"]).strip():
        bad.append("no word or words")
    elif not any(_key(t) == _key(str(r["word"])) or _key(t).endswith(_key(str(r["word"]))) or t == str(r["word"])
                 for t in str(r["words"]).split()):
        bad.append("`word` must be one of `words`")
    if locate(slug, page, r["quote"]) is None:
        bad.append("quote not found once on the page (copy it exactly; make it longer if it occurs twice)")
    return bad


def validate(d: Path) -> dict[int, list]:
    slug = d.name
    out = {}
    for f in sorted(d.glob("p*.json")):
        page = int(f.stem[1:])
        rows = json.loads(f.read_text(encoding="utf-8"))["rows"]
        out[page] = [(i, b) for i, r in enumerate(rows) if (b := check_row(r, slug, page))]
    return out


ASL = {"ibn_wardan": ("qalun", "warsh"), "ibn_jammaz": ("qalun", "warsh"), "ruways": ("duri_abuamr", "susi"),
       "rawh": ("duri_abuamr", "susi"), "ishaq": ("khalaf_an_hamzah",), "idris": ("khalaf_an_hamzah",)}
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def rows(slug: str, pages: list[int]) -> list[dict]:
    out = []
    for p in pages:
        f = OUT / slug / f"p{p:03d}.json"
        if not f.exists():
            continue
        for i, r in enumerate(json.loads(f.read_text(encoding="utf-8"))["rows"]):
            if not check_row(r, slug, p):
                out.append({**r, "book": slug, "page": p, "row": i})
    return out


@lru_cache(maxsize=None)
def _key(w: str) -> str:
    """A skeleton without the hamzah (ءَاتَيۡتُكُم and آتيتكم)."""
    return skel(w).replace("ء", "")


@lru_cache(maxsize=None)
def _sura_words(sura: int) -> list[tuple[str, str]]:
    from mushaf_core.spine import words
    return [(w, _key(t)) for w, t in words().items() if int(w.split(":")[0]) == sura]


SUFFIX = "(?:ك|كم|هم|ه|ها|ني|نا|هما|كما|كن|هن|ن)"


@lru_cache(maxsize=None)
def _sim(a: str, b: str) -> float:
    """How close a book word's key is to a Ḥafṣ word's: 1 when equal but for prefixes (و ف ب ك ل,
    the article) and a pronoun suffix on either side (بيوت / بُيُوتِكُمۡ، هو / وَهُوَ), else the
    letters' ratio."""
    import difflib
    if _same(a, b):
        return 1.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


@lru_cache(maxsize=None)
def _same(a: str, b: str) -> bool:
    """_sim's 1: equal but for prefixes and a pronoun suffix."""
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    if len(short) >= 3 and _affixed(short).fullmatch(long_):
        return True
    return len(short) == 2 and bool(_affixed(short).fullmatch(long_))  # هو / وَهُوَ، لَهُوَ only


@lru_cache(maxsize=None)
def _affixed(short: str) -> re.Pattern:
    """_same's pattern of a word with its prefixes and pronoun suffix, compiled once per word (re's own cache is
    too small for the farsh's words)."""
    if len(short) == 2:
        return re.compile("[وفل]" + re.escape(short))
    return re.compile("^(?:[وفبكل]{0,2}ل?)" + re.escape(short) + SUFFIX + "?")


def _alifs(w: str) -> int:
    """Written alifs inside a word (a final one, of the tanwīn or after the wāw al-jamʿ, left out)."""
    w = re.sub("[\u064b-\u0670\u06d6-\u06ed\u0640]", "", w).replace("\u0622", "\u0627")
    return w[1:-1].count("\u0627")


# The skeleton drops the alif, so a row of many places would also take a word with an alif its own
# word lacks (يحسب: يُحَاسِبۡكُم 2:284; مت: مَّاتَ 3:144; أنا: ءَانَآءَ 3:113); such words are left
# out, except where the book names those forms too (wafi 204: "الأنبياء أنبياء" for النبيء).
ALIF_OK = {("wafi", 204, "لنبي")}  # keys (_key): النبيء
HAMZ = re.compile("[ء-ئٔ]")


def _mud(k: str) -> str:
    """A key with the mudāriʿ letter (ي ت ن, after و or ف) as one: a row about the word's opening
    letter writes the reading it describes (تعملون for يَعۡمَلُونَ 2:144, idah 200; تخافا 2:229;
    يكتمونه 3:187; نعلمه 3:48)."""
    return re.sub("^([وف]?)[يتن]", r"\1ي", k) if len(k) >= 3 else k


def _no_article(w: str, least: int = 3) -> str | None:
    """The book's word without the article (and a conjunction or bāʾ before it: والأذن), when what is left has
    `least` letters or more (البيوت: بُيُوتِكُمۡ 3:49 has none). A row of many places takes two (أذن), whose
    form `_form_ok` then checks letter by letter."""
    w = re.sub("^[وفب]?(?=ال)", "", w) if least < 3 else w
    k = _key(w[2:]) if w.startswith("ال") else ""
    return k if len(k) >= least else None


def anchor(r: dict, sura: int | None = None) -> list[str]:
    """`_anchor`, less the places UNPIN removes from the row."""
    return anchor_full(r, sura)[0]


def anchor_full(r: dict, sura: int | None = None) -> tuple[list[str], dict]:
    """(`anchor`'s places, what the anchoring noticed: `cands`, every run whose word is the row's (a row "here":
    the order of the book's rows may choose among them); `forms`, places of a general row's word left out for their
    form, with why; `forms_differ`, the forms a general row's word takes when no quoted place says which is meant)."""
    out, info = _anchor_full(r, sura)
    drop = UNPIN.get((r.get("book"), r.get("page"), _key(str(r["words"]))))
    return ([w for w in out if w not in drop] if drop else out), info


def _anchor(r: dict, sura: int | None = None) -> list[str]:
    return _anchor_full(r, sura)[0]


# A general row's word in another form (2026-12-02, batch 1's errors: نعم took ٱلۡأَنۡعَٰمِ and وَنِعۡمَ, رضوان the verb
# رَضُواْ, تمسوهن تَمَسُّوهَا, يأمركم a bare يَأۡمُرُ, هو لَهۡوٗا, الأذن the verb ٱئۡذَن, أنا every إِن): the skeleton match is
# held to three checks of the form, none of which needs a table: the Ḥafṣ word keeps the book word's ending (`_ends_ok`);
# a key of one or two letters is compared on its full letters, alifs and hamzah kept (`_letters`); and the vowels of
# the word's own letters are those of the place the row quotes (`_pattern`), unless the book says any form
# ("كيف أتى", ANY_FORM).
ANY_FORM = re.compile("كيف (?:أتى|اتى|أتي|اتي|جاء|جا|وقع|وقعت|ورد|كان|نزل)|بأي لفظ|كيفما|بجميع صيغ")
PRE = "^(?:[وفبكل]{0,2}ل?)"
_MARKS = re.compile("[\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u08f0-\u08f2]")


def _letters(w: str) -> str:
    """The letters as written, alifs and the hamzah kept (one seat), no marks: أنا ءنا, لَهۡوٗا لهوا."""
    w = _MARKS.sub("", w).replace("\u0671", "\u0627").replace("\u0649", "\u064a")
    return re.sub("[\u0623\u0625\u0624\u0626\u0622\u0621]", "\u0621", w)


def _letters_same(book: str, hafs: str) -> bool:
    """A short word (a key of one or two letters) is the Ḥafṣ word only when its letters are, but for a prefix of
    the Ḥafṣ word (وَهُوَ) or the book's article (الأذن: أُذُنٞ, not ٱئۡذَن)."""
    b, h = _letters(book), _letters(hafs)
    bare = re.sub("^[وفب]?\u0627\u0644", "", b)
    bs = {b} | ({bare} if len(bare) >= 2 else set())
    hs = {h, h[1:] if h[:1] in "وفبكل" else h, h[2:] if len(h) > 3 and re.fullmatch("[وف][بلك]", h[:2]) else h}
    return bool(bs & hs)


def _ends_ok(book: str, hafs: str) -> bool:
    """The Ḥafṣ word may add a prefix or a pronoun to the book's word, not lack the book's own ending (رضوان is
    not رَضُواْ, تمسوهن not تَمَسُّوهَا, يأمركم not يَأۡمُرُ)."""
    bk, hk = _key(book), _key(hafs)
    if len(bk) <= len(hk):
        return True
    return bool(re.fullmatch(PRE + re.escape(hk), bk))


def _form_ok(book: str, hafs: str) -> bool:
    if not _ends_ok(book, hafs):
        return False
    if min(len(_key(book)), len(_key(hafs))) <= 2:
        return _letters_same(book, hafs)
    return True


VOWEL = {"\u064e": "a", "\u064b": "a", "\u08f0": "a", "\u065e": "a", "\u064f": "u", "\u064c": "u", "\u08f1": "u",
         "\u0657": "u", "\u0650": "i", "\u064d": "i", "\u08f2": "i", "\u0656": "i", "\u0652": "0", "\u06e1": "0"}


LETTER = {"الهمزة": "ء", "الباء": "ب", "التاء": "ت", "الثاء": "ث", "الجيم": "ج", "الحاء": "ح", "الخاء": "خ", "الدال": "د",
          "الذال": "ذ", "الراء": "ر", "الزاي": "ز", "السين": "س", "الشين": "ش", "الصاد": "ص", "الضاد": "ض", "الطاء": "ط",
          "الظاء": "ظ", "العين": "ع", "الغين": "غ", "الفاء": "ف", "القاف": "ق", "الكاف": "ك", "اللام": "ل", "الميم": "م",
          "النون": "ن", "الهاء": "ه", "الواو": "و", "الياء": "ي"}


def _reads_last(reading: str, book: str) -> bool:
    """The reading is about the word's last letter (its iʿrāb or tanwīn: "بفتح الفاء من غير تنوين" for خوف, "بالرفع"), so
    the last letter's vowel is part of the form a general row reaches."""
    if re.search("تنوين|بالرفع|برفع|بالنصب|بنصب|بالجر|بجر|بالخفض|بخفض", reading):
        return True
    k = _key(re.sub("^[وفب]?ال(?=..)", "", book))
    named = re.findall("(?:فتح|ضم|كسر|إسكان|اسكان|سكون|تسكين|تحريك)\\s+(ال[\u0621-\u064a]{2,3})", reading)
    return bool(k) and any(LETTER.get(n) == k[-1] for n in named)  # "إسكان الهاء بعد الواو" is about the hāʾ


def _pattern(hafs: str, book: str, last: bool = False) -> tuple | None:
    """The vowels (and shaddas) on the Ḥafṣ word's letters that the book's word covers, its last letter left out
    (the iʿrāb's, or a pronoun's) unless `last`: نَعَمۡ (a, a), وَنِعۡمَ (i, 0), ٱلۡأَنۡعَٰمِ (0, a). A word of one or
    two key letters counts every letter, the hamzah and alifs too: أَنَا۠ (ءa, نa), إِنَّآ (ءi, نa~). None where the
    letters can't be lined up."""
    from mushaf_core.text import clusters

    def vow(c: str) -> str:
        v = next((VOWEL[m] for m in c if m in VOWEL), "")
        return v + ("n" if last and re.search("[\u064b-\u064d\u08f0-\u08f2]", c) else "") + ("~" if "\u0651" in c else "")
    book = re.sub("^[وفب]?ال(?=..)", "", book)  # the article: الأذن's letters are أُذُنٞ's
    bk = _key(book)
    if 0 < len(bk) <= 2:
        cl = [(lt, vow(c)) for c in clusters(hafs) if (lt := _letters(c)[:1])]
        b = _letters(book)
        hl = "".join(lt for lt, _ in cl)
        i = next((i for i in range(len(hl)) if hl[i:] == b and re.fullmatch("(?:[وفبكل]|[وف][بلك])?(?:ال)?", hl[:i])), None)
        if i is None:
            return None
        stem = cl[i:]
    else:
        cl = [(k, vow(c)) for c in clusters(hafs) if (k := _key(c))]
        hk = "".join(k for k, _ in cl)
        m = re.fullmatch("(.{3,}?)(?:كم|هم|ها|ني|نا|هما|كما|كن|هن)", bk)
        bk = m.group(1) if m else bk  # a pronoun: the vowel before it is the iʿrāb's (يَأۡمُرُكُمۡ, يَأۡمُرَكُمۡ)
        bk = bk[1:] if len(bk) > 3 and bk[0] in "وف" else bk  # the book's conjunction (فنعما: نِعِمَّا)
        if not bk or hk != _key(hafs):
            return None
        i = hk.find(bk)
        if i >= 0:
            stem = cl[i:i + len(bk)]
        elif hk in bk:
            stem = cl
        else:
            return None
    # the first letter's shadda is the article's (ٱلصِّرَٰطَ, صِرَٰطٖ) or the prefix's assimilation: not the word's
    pat = [v.replace("~", "") if k == 0 else v for k, (_, v) in enumerate(stem)]
    return tuple(pat if last else pat[:-1])


ARTICLE = re.compile("^(?:[\u0648\u0641\u0628\u0643]\u064e?|\u0644\u0650)?(?:\u0671\u0644|\u0627\u0644)")


def _ref_slots(r: dict) -> list[str]:
    """The places a general row quotes in its own sūrah (its best run)."""
    _ref_patterns(r)
    return _REFSLOTS.get(_refkey(r)) or []


_REFSLOTS: dict[tuple, list] = {}


def _refkey(r: dict) -> tuple:
    return (r.get("book"), r.get("page"), str(r["words"]), str(r.get("word")), r.get("where"), r.get("ayah"), r["sura"],
            r.get("reading"), r.get("quote"))


_REF: dict[tuple, set | None] = {}


def _ref_patterns(r: dict) -> set | None:
    """The patterns of the places a general row quotes in its own sūrah (its best run), None when it has none."""
    k = _refkey(r)
    if k not in _REF:
        from mushaf_core.spine import words
        _REF[k] = None
        _, info = _anchor_full(r, r["sura"])
        ref = info.get("ref") or []
        if not ref and len(str(r["words"]).split()) > 1:
            # the quoted words are not in the chapter's sūrah (wafi 222's "إن أنا إلا نذير", al-Baqarah's chapter): their
            # places anywhere
            raw = str(r["words"]).split()
            t = next((i for i, x in enumerate(raw) if x == str(r.get("word"))), None)
            ref = [run[t] for run in phrase_places(str(r["words"]))] if t is not None else []
        if ref and "book_word" in info:
            _REF[k] = {_pattern(words()[w], info["book_word"], info["last"]) for w in ref}
            _REFSLOTS[k] = list(ref)
    return _REF[k]


def _anchor_full(r: dict, sura: int | None = None) -> tuple[list[str], dict]:
    """The word ids of sūrah `sura` (default: the row's) a row speaks of. The book's words, in order,
    are scored against every run of as many Ḥafṣ words (keys without hamzah, prefixes or article);
    the best run wins, and in it the word least like the book's (the variant the book writes:
    ليبيننه for لَتُبَيِّنُنَّهُۥ), or the first when all match. Runs tying for best are all returned.
    Narrowed to the āyah when given. A row "wherever it occurs" takes every run whose word is its own
    in a form `_form_ok` and `_pattern` accept (its neighbours choose only the place it quotes)."""
    from mushaf_core.spine import words
    info: dict = {}
    sura = sura or r["sura"]
    ws = _sura_words(sura)
    if (f := _forms(r, sura)) and r.get("where") != "here":  # every form of the word (FORMS)
        return [w for w, _ in ws if f.search(words()[w])], info
    # the āyah narrows a row about one place (its word must be in it; its neighbours may run into the
    # next āyah: بِمَا يَعۡمَلُونَ / قُلۡ 2:96-97); a row "wherever it occurs" names its first place only
    inayah = None
    if r.get("_ayat"):  # a site's own āyāt ("في الموضعين هنا [٣٩، ٤٥]")
        inayah = {w for w, _ in ws if int(w.split(":")[1]) in r["_ayat"]} or None
    elif r.get("ayah") and sura == r["sura"] and r.get("where") != "all":
        inayah = {w for w, _ in ws if int(w.split(":")[1]) == r["ayah"]} or None
    raw = str(r.get("_site") or r["words"]).split()
    toks = [_key(t) for t in raw]
    keep = [i for i, t in enumerate(toks) if t]
    raw, toks = [raw[i] for i in keep], [toks[i] for i in keep]
    if not toks or max(len(t) for t in toks) < 2:
        return [], info
    n = len(toks)
    # the word the reading is about (`word`), its index among the book's words
    wk = _key(str(r.get("word") or ""))
    target = next((i for i, t in enumerate(raw) if t == str(r.get("word"))), None) if wk else None  # إن أنا: أنا, not إن
    if target is None and wk:
        target = next((i for i, t in enumerate(toks) if t == wk or t.endswith(wk) or _sim(wk, t) == 1.0), None)
    many = r.get("where") in ("all", "listed")
    bare = _no_article(raw[target], 2) if many and target is not None else None
    best, out, cands = (0.0, 0.0, 0), [], []
    for i in range(len(ws) - n + 1):
        sims = [_sim(t, ws[i + j][1]) for j, t in enumerate(toks)]
        if target is not None:  # the word itself first, its neighbours only to choose among equals
            j = target
            if inayah is not None and ws[i + j][0] not in inayah:
                continue
            s, exact = sims[j], 1
            if s < 1.0 and bare and _sim(bare, ws[i + j][1]) == 1.0 and \
                    bool(HAMZ.search(raw[target])) == bool(HAMZ.search(_sura_words_text(ws[i + j][0]))):
                s = 1.0  # not الميت for وَأُمِيتُ
            elif s < 1.0 and many and len(toks[j]) <= 2 and _letters_same(raw[target], _sura_words_text(ws[i + j][0])):
                s = 1.0  # a short word with a prefix (وَأَنَا۠): its letters decide, then its form
            elif s < 1.0 and r.get("where") == "here" and _sim(_mud(toks[j]), _mud(ws[i + j][1])) == 1.0:
                s, exact = 1.0, 0  # the variant's opening letter; the neighbours decide, then the exact word
            others = [x for k, x in enumerate(sims) if k != j]
            score = (s, sum(others) / len(others) if others else 1.0, exact)
            if s == 1.0 and (not cands or cands[-1][0] != ws[i + j][0]):
                # how many of the book's words are the Ḥafṣ words letter for letter (the variant's opening letter
                # aside): وتغفر لنا is 7:149's وَيَغۡفِرۡ لَنَا (2), more than 7:23's تَغۡفِرۡ لَنَا (1)
                q = sum(1 for m, t in enumerate(toks) if t == ws[i + m][1] or _mud(t) == _mud(ws[i + m][1]))
                cands.append((ws[i + j][0], score, q))
        else:
            j = min(range(n), key=lambda x: sims[x]) if min(sims) < 1 else max(range(n), key=lambda x: len(toks[x]))
            if inayah is not None and ws[i + j][0] not in inayah:
                continue
            score = (sum(sims) / n, 0.0, 0)
        if score > best:
            best, out = score, [ws[i + j][0]]
        elif score == best:
            out.append(ws[i + j][0])
    if r.get("where") == "here":
        info["cands"] = [w for w, _, _ in cands]
        info["q"] = {w: q for w, _, q in cands}
    general = r.get("where") == "all" and target is not None
    if general:
        # every place of the word; the best run is the place the row quotes (its form decides the others')
        info["ref"] = list(out) if sura == r["sura"] and best[0] >= 1.0 and (n == 1 or best[1] >= 0.4) else []
        info["book_word"] = raw[target]
        info["last"] = _reads_last(str(r.get("reading") or ""), raw[target]) and \
            not ANY_FORM.search(_MARKS.sub("", f"{r.get('quote', '')} {r.get('reading', '')}"))
        out = list(dict.fromkeys(w for w, _, _ in cands)) if (sura != r["sura"] or info["ref"]) else []
    named_forms = (r.get("book"), r.get("page"), _key(str(r["words"]))) in ALIF_OK
    if many and not named_forms:
        # the alifs of the book's word the places are of: the row's own word when known (شنآن in "ولا
        # يجرمنكم شنآن قوم", wafi 250, is not held to يجرمنكم's none), else the longest
        bw = raw[target] if target is not None else max(str(r["words"]).split(), key=len)
        out = [w for w in out if _alifs(words()[w]) <= _alifs(bw)]
    if many and not named_forms and target is not None and HAMZ.search(raw[target]):
        # the skeleton drops the hamzah, so الأكل would take كُلّ and أكلها كُلَّهُۥ, الأماني مِنِّي
        out = [w for w in out if HAMZ.search(words()[w])]
    if many and target is not None and not named_forms:
        dropped = {w: "form" for w in out if not _form_ok(raw[target], words()[w])}
        out = [w for w in out if w not in dropped]
        if general:  # "كيف أتى" (ANY_FORM): any iʿrāb, a prefix or a pronoun; the word's own vowels still hold
            ref = set(_pattern(words()[w], raw[target], info["last"]) for w in info["ref"]) if sura == r["sura"] else _ref_patterns(r)
            pats = {w: _pattern(words()[w], raw[target], info["last"]) for w in out}
            if ref and None not in ref:
                dropped.update({w: "vowels" for w, p in pats.items() if p is not None and p not in ref})
                out = [w for w in out if w not in dropped]
            # the book's word without the article, and the place it quotes without it: a Ḥafṣ word with the article is
            # another word (نعم, the particle: not ٱلنَّعَمِ 5:95, the cattle)
            refs = info["ref"] if sura == r["sura"] else _ref_slots(r)
            if refs and not ARTICLE.match(re.sub("^[وفب]", "", raw[target])) and not any(ARTICLE.match(words()[w]) for w in refs):
                dropped.update({w: "article" for w in out if ARTICLE.match(words()[w])})
                out = [w for w in out if w not in dropped]
            elif len({p for p in pats.values() if p is not None}) > 1:
                info["forms_differ"] = sorted({str(p) for p in pats.values()})
        if dropped:
            info["forms"] = dropped
    if general:
        return out, info
    if target is not None:
        floor = 1.0 if r.get("where") in ("all", "listed") else 0.86 if n == 1 else 0.8  # many places: the word itself; one word alone: مِن is not متنا
        return (out if best[0] >= floor and (n == 1 or best[1] >= 0.4) else []), info
    return (out if best[0] >= (0.86 if n == 1 else 0.7) else []), info


@lru_cache(maxsize=None)
def _word_suras(word: str) -> list[int]:
    """The sūrahs with a Ḥafṣ word equal to `word` but for prefixes and a pronoun suffix (`_same`): where
    a row "wherever it occurs" that its own sūrah can't place may still reach (as `recurs`)."""
    wk = _key(word)
    if len(wk) < 2:
        return []
    from mushaf_core.spine import words
    return sorted({int(w.split(":")[0]) for w, t in words().items() if _same(wk, _key(t))})


def _sura_words_text(w: str) -> str:
    from mushaf_core.spine import words
    return words()[w]


COMMON = {"الباقون", "الباقين", "الوصل", "الوقف", "القرآن", "الكلمة", "الحرف", "الموضع", "الموضعين", "الحالين"}


def topics(reading: str) -> set[str]:
    """What a reading is about: its words with the article (بكسر السين → السين; بالتاء على الخطاب →
    التاء، الخطاب), less the common ones, a final ة dropped."""
    toks = {re.sub("^[وب]?", "", t) for t in re.findall(r"\S+", reading)}
    # one topic with or without a final tāʾ marbūṭah (بياء الغيب, بياء الغيبة: wafi 240, idah 227)
    return {re.sub("ة$", "", t) for t in toks if t.startswith("ال") and t not in COMMON}


def before_ok(reading: str, nxt: str) -> bool:
    """A reading the book ties to the next word's hamzah (أنا: "قبل همزة قطع مضمومة أو مفتوحة" /
    "مكسورة", wafi 222) holds only where the next word starts with that hamzah."""
    if not re.search("قبل همز", reading):
        return True
    first = nxt[:2]
    if "مكسورة" in reading:
        return first.startswith("\u0625") or first == "\u0621\u0650"
    if re.search("مضمومة|مفتوحة", reading):
        return first[:1] in "\u0623\u0621\u0622" and not first.startswith("\u0625")
    return first[:1] in "\u0623\u0625\u0621\u0622"


PREFIXES = {"الواو": "\u0648", "الفاء": "\u0641", "اللام": "\u0644", "الباء": "\u0628"}


def prefix_ok(reading: str, hafs: str) -> bool:
    """A reading the book ties to a prefix (هو، هي: "إذا قرنت بالواو أو الفاء أو اللام", wafi 201) holds
    only on words that start with one of the named letters."""
    if not re.search("قرن|اقترن|اتصل|سبق|بعد (?:الواو|الفاء|اللام)", reading):  # idah 192: بعد الواو والفاء واللام
        return True
    named = [c for name, c in PREFIXES.items() if name in reading]
    return not named or hafs[:1] in named


from .farsh_fixes import EXTRA, FORMS, NOTES, PINS, UNPIN  # noqa: E402  (the hand fixes, read on their pages)

# A listed row's `sites` are the book's words for each place: "هنا", a sūrah ("في النحل", "بالأنفال", "وطه"), a count
# ("في الموضعين", "الثلاثة"), an ordinal ("الموضع الأول في الروم") or the place's own words ("ولكن الله رمى"). Batch 1
# found them read in the row's own sūrah only: rows naming a later sūrah placed nowhere (wafi 203's al-Aʿrāf, wafi
# 240's al-Anfāl), rows naming another sūrah placed in their own (wafi 272's and 277's al-Naḥl rows at 7:54 and
# 7:180), a phrase in another sūrah placed nowhere (wafi 211's أرني أنظر إليك, 7:143), two sites at the first only
# (wafi 279). `site_targets` reads them; `combine` places the row in every sūrah they name; `pending` lists the
# rows whose sūrahs are not built yet.
SITE_STOP = {"في", "فى", "و", "هنا", "ههنا", "ما", "سورة", "موضع", "موضعي", "موضعا", "موضعيه", "مواضعه", "المواضع", "الموضع",
             "الموضعين", "الموضعان", "موضعين", "موضعان", "جميع", "بقية", "المعرف", "المنكر", "من", "كلاهما", "معا", "فيهما",
             "سوره", "سورته", "هذه", "السورة", "الحرفين", "حرفا", "حرف", "الكلمتين"}
COUNTS = ((2, "الموضعين|موضعين|موضعي\\b|موضعيه|الموضعان|موضعان|معا|كلاهما|فيهما|الحرفين|حرفا|الكلمتين"),
          (3, "الثلاثة|ثلاثة|الثلاث\\b"), (4, "الأربعة|الأربع\\b|أربعة"), (5, "الخمسة|خمسة"), (6, "الستة"), (7, "السبعة"))
ORDINALS = ((0, "الأول|الأولى|أولا"), (1, "الثاني|الثانية|ثانيا"), (2, "الثالث|الثالثة"), (-1, "الأخير|الأخيرة|أخيرا|آخرا"))
AR_NUM = re.compile("[\\[(]([0-9٠-٩۰-۹،, ]+)[\\])]")


# the books' other names for sūrahs (al-Wāfī, al-Īḍāḥ): القتال is Muḥammad, براءة al-Tawbah, سبحان al-Isrāʾ
SURA_ALIAS = {"قتل": 47, "لقتل": 47, "برءة": 9, "سبحن": 17, "لمءمنين": 23, "لملءكة": 35, "لطول": 40, "لدهر": 76,
              "لظلة": 26, "عمرن": 3, "لسجدة": 32}


@lru_cache(maxsize=1)
def _sura_names() -> dict[str, int]:
    """{Arabic skeleton: sūrah} from KFGQPC's Ḥafṣ file (sora_name_ar)."""
    from checks.kfgqpc import FILES, MIRROR
    ar = {}
    for a in json.loads((MIRROR / FILES["hafs"]).read_text(encoding="utf-8")):
        s = int(a["sora"])
        k = skel(a["sora_name_ar"])
        ar.setdefault(k, s)
        if k.startswith("ل") and len(k) > 3:
            ar.setdefault(k[1:], s)  # (skel keeps the article's lām: النمل → لنمل)
    return ar


def _sura_of(tok: str) -> int | None:
    """The sūrah a token of a site names (الأنفال، بالأنفال، والطلاق، وق، يس), else None."""
    ar = {**_sura_names(), **SURA_ALIAS}
    k = skel(tok)
    for c in (k, k[1:] if k[:1] in "وفب" else "", k[2:] if k[:2] in ("وب", "وف", "فب") else ""):
        if c and c in ar and (len(c) > 1 or tok[:1] in "وفب" or tok == c):
            return ar[c]
    return None


def site_targets(r: dict) -> tuple[list[dict], int | None, list[str]]:
    """([{sura, phrase, ayat, nth}], the count the sites state, sites not read). `sura` None with a phrase: the
    phrase's sūrah is found from the spine (`phrase_places`). A row whose sites say nothing usable is its own sūrah's."""
    out, unread, count, not_here = [], [], None, False
    for site in r.get("sites") or []:
        site = str(site)
        toks = re.findall("[\\u0621-\\u064a\\u0671]+", _MARKS.sub("", site))
        ayat = [int(x.translate(AR_DIGITS)) for m in AR_NUM.finditer(site) for x in re.split("[،, ]+", m.group(1)) if x.strip()]
        for n, pat in COUNTS:
            if re.search(pat, site):
                count = max(count or 0, n)
        nth = next((n for n, pat in ORDINALS if re.search(pat, site)), None)
        if re.search("غير هذه السورة|سوى", site):
            unread.append(site)
            not_here = not_here or bool(re.search("غير هذه السورة", site))
            continue
        here = bool(re.search("هنا|ههنا|هذه السورة", site))
        toks = [re.sub("^و?فى$", "في", t) for t in toks]
        suras, rest = [], []
        for i, t in enumerate(toks):
            s = _sura_of(t)
            prev = re.sub("^و(?=في)", "", toks[i - 1]) if i else ""
            marked = s is not None and (t[:1] in "وفب" or len(toks) == 1 or prev in ("في", "سورة", "موضع", "موضعي", "آل")
                                        or (i and _sura_of(toks[i - 1]) is not None) or t.startswith("ال"))
            if marked and t not in SITE_STOP:
                suras.append(s)
                while rest and re.sub("^و", "", rest[-1]) in ("في", "سورة", "موضع", "موضعي", "آل", "من"):
                    rest.pop()  # "ليأكلوا من ثمره في يس": the phrase is before في
            else:
                rest.append(t)
        content = [t for t in rest if t not in SITE_STOP and not re.fullmatch("|".join(p for _, p in COUNTS + ORDINALS), t)
                   and not re.fullmatch("و?(?:في|ما)", t)]
        phrase = " ".join(t for t in rest if t != "هنا" and not re.fullmatch("|".join(p for _, p in ORDINALS), t)) \
            if content and (not suras or len(content) > 1) else None
        if phrase:
            phrase = re.sub("^(?:الموضع |موضع )", "", phrase)
        n = next((k for k, pat in COUNTS if re.search(pat, site)), None)
        if here:
            out.append({"sura": r["sura"], "phrase": None if suras else phrase, "ayat": ayat, "nth": nth, "count": n})
        for s in dict.fromkeys(suras):
            out.append({"sura": s, "phrase": phrase, "ayat": [] if here else ayat, "nth": nth, "count": n})
        if not here and not suras:
            if phrase:
                out.append({"sura": None, "phrase": phrase, "ayat": ayat, "nth": nth, "count": n})
            elif ayat or nth is not None or n:
                out.append({"sura": r["sura"], "phrase": None, "ayat": ayat, "nth": nth, "count": n})
            else:
                unread.append(site)
    if not out and not not_here:  # (a row "in every sūrah but this one" is not this sūrah's: wafi 239, Ḥafṣ's kasr of متم)
        out = [{"sura": r["sura"], "phrase": None, "ayat": [], "nth": None, "count": None}]
    if re.search("|".join(p for _, p in COUNTS), str(r.get("reading") or "")):
        count = max(count or 0, next(n for n, p in COUNTS if re.search(p, str(r["reading"]))))
    return out, count, unread


def _cores(k: str) -> set[str]:
    """A key and its cores: without up to two prefixes (و ف ب ك ل) and without a pronoun (`_same`'s variants)."""
    out = {k}
    for p in (1, 2):
        if len(k) > p + 1 and all(c in "وفبكل" for c in k[:p]):
            out.add(k[p:])
    for c in list(out):
        m = re.fullmatch("(.{2,}?)" + SUFFIX, c)
        if m:
            out.add(m.group(1))
    return {c for c in out if len(c) >= 2}


@lru_cache(maxsize=1)
def _spine_index():
    from collections import defaultdict

    from mushaf_core.spine import words
    order = list(words())
    keys = [_key(words()[w]) for w in order]
    idx = defaultdict(list)
    for i, k in enumerate(keys):
        for c in _cores(k):
            idx[c].append(i)
    return order, keys, idx


def phrase_places(phrase: str) -> list[list[str]]:
    """Every run of Ḥafṣ words, in one āyah's sūrah, whose words are the phrase's (`_same`, word by word)."""
    order, keys, idx = _spine_index()
    toks = [k for k in (_key(t) for t in phrase.split()) if k]
    if not toks or max(map(len, toks)) < 2:
        return []
    j = max(range(len(toks)), key=lambda x: len(toks[x]))
    starts = sorted({i - j for c in _cores(toks[j]) for i in idx.get(c, ())})
    out = []
    for s in starts:
        if s < 0 or s + len(toks) > len(order):
            continue
        run = order[s:s + len(toks)]
        if len({w.split(":")[0] for w in run}) == 1 and all(_same(t, keys[s + m]) for m, t in enumerate(toks)):
            out.append(run)
    return out


def site_rows(r: dict) -> list[dict]:
    """The row once per sūrah its sites name: {**r, sura, _site (the phrase), _ayat, _nth, _sites_of, _note}. A
    phrase with no sūrah goes where the spine has it: the row's own sūrah first, else the one other sūrah that
    has it (`_note` says so); a phrase found nowhere, or in several other sūrahs, stays in the row's sūrah."""
    if r.get("where") != "listed":
        return [r]
    tg, _, _ = site_targets(r)
    out: dict[int, dict] = {}
    for t in tg:
        s, note = t["sura"], None
        if s is None:
            runs = phrase_places(t["phrase"])
            ss = sorted({int(run[0].split(":")[0]) for run in runs})
            if r["sura"] in ss or not ss:
                s = r["sura"]
            elif len(ss) == 1:
                s, note = ss[0], f"phrase in sūrah {ss[0]}"
            else:
                s, note = r["sura"], f"phrase in sūrahs {ss[:6]}"
        x = out.setdefault(s, {**r, "sura": s, "_sites": [], "_from": r["sura"]})
        x["_sites"].append({k: t[k] for k in ("phrase", "ayat", "nth", "count")})
        if note:
            x["_note"] = note
    return list(out.values())


def _quote_phrase(r: dict, sura: int) -> str | None:
    """The words the row's quote gives just before naming `sura` (up to five, back to a comma, "هنا" or a bracket),
    when the row's word is among them."""
    for q in [str(r.get("quote") or "")] + [x["quote"] for x in _page_rows(r.get("book"), r.get("page"))
                                             if x["words"] == r["words"] and x["quote"] != r.get("quote")]:
        ph = _phrase_before(_MARKS.sub("", q), r, sura)
        if ph:
            return ph
    return None


def _page_rows(book, page) -> list[dict]:
    """The page's rows (cached by the rows file read: the quotes of a statement's other rows)."""
    k = (str(OUT), book, page)
    if k not in _PAGES:
        _PAGES[k] = rows(book, [page]) if book and page else []
    return _PAGES[k]


_PAGES: dict = {}


def _phrase_before(q: str, r: dict, sura: int) -> str | None:
    toks = [t for t in re.findall("[\u0621-\u064a\u0671]+|[،,.()\\[\\]]", q)]
    for i, t in enumerate(toks):
        if _sura_of(t) == sura and i and re.sub("^و", "", toks[i - 1]) in ("في", "فى", "سورة") or \
                _sura_of(t) == sura and t[:1] in "ب" and t[1:3] == "ال":
            j = i - 1 if re.sub("^و", "", toks[i - 1]) in ("في", "فى", "سورة") else i
            k = j
            while k > 0 and j - k < 5 and re.fullmatch("[\u0621-\u064a\u0671]+", toks[k - 1]) and toks[k - 1] not in ("هنا", "ههنا"):
                k -= 1
            ws = toks[k:j]
            if any(_key(w) == _key(str(r["word"])) or w == str(r["word"]) for w in ws):
                return " ".join(ws)
    return None


_LREF: dict[tuple, set | None] = {}


def _listed_ref(r: dict) -> set | None:
    """The forms (`_pattern`) of a listed row's word at its places in its own sūrah."""
    from mushaf_core.spine import words
    own = r.get("_from", r["sura"])
    k = (r.get("book"), r.get("page"), r.get("row"), str(r["words"]), own)
    if k not in _LREF:
        orig = {x: v for x, v in r.items() if not x.startswith("_")} | {"sura": own}
        c = next((c for c in site_rows(orig) if c["sura"] == own), None)
        ps = (_pin(c, own) or listed_places(c, own)) if c else []
        _LREF[k] = {_pattern(words()[w], str(r["word"])) for w in ps} or None
    return _LREF[k]


def listed_places(r: dict, sura: int) -> list[str]:
    """A listed row's places in a sūrah: each of its sites there anchored on its own (the phrase's words, the
    āyāt, the ordinal), the row's word the place."""
    found: list[str] = []
    for st in r.get("_sites") or [{"phrase": None, "ayat": [], "nth": None, "count": None}]:
        phrase, alone = st["phrase"], False
        if phrase is None and r.get("_from", r["sura"]) != sura:
            # another sūrah's place: the words the quote gives before that sūrah's name ("فيكون طيراً بإذني في
            # المائدة", wafi 235; "نِعِمَّا يَعِظُكُم بِهِ في النساء", idah 219), else the row's word alone
            phrase = _quote_phrase(r, sura)
            alone = phrase is None
            phrase = phrase or str(r["word"])
        elif phrase and not any(_key(t) == _key(str(r["word"])) or t == str(r["word"]) for t in phrase.split()):
            # the site names the place by other words of the row ("أم من أسس" for بنيانه): the row's words after them
            ws, last = str(r["words"]).split(), _key(phrase.split()[-1])
            at = next((m for m, t in enumerate(ws) if _key(t) == last), None)
            if at is not None:
                phrase = " ".join([phrase, *ws[at + 1:]])
        x = {**r, "_site": phrase, "_ayat": st["ayat"]}
        if r.get("_from", r["sura"]) != sura and not st["ayat"]:
            x["ayah"] = None  # the row's āyah is its first site's
        ps = anchor(x, sura)

        if alone and len(ps) > 1:  # the word alone: its form must be the one the row's own place has (نِعِمَّا, not أَنۡعَمَ)
            ref = _listed_ref(r)
            if ref:
                from mushaf_core.spine import words
                ps = [w for w in ps if _pattern(words()[w], str(r["word"])) in ref]
        if st["nth"] is not None and ps:  # "الموضع الثاني", "المواضع الثلاثة الأخيرة"
            k = st["count"] or 1
            ps = (ps[-k:] if st["nth"] == -1 else ps[st["nth"]:st["nth"] + 1]) if len(ps) >= k and -len(ps) <= st["nth"] < len(ps) else []
        found += [p for p in ps if p not in found]
    return found


def _pin(r: dict, sura: int | None = None) -> list[str] | None:
    """The row's pinned places (PINS), those in `sura` when given; None when it has none there."""
    ps = PINS.get((r.get("book"), r.get("page"), tuple(k for t in str(r["words"]).split() if (k := _key(t)))))
    if isinstance(ps, dict):  # pinned by the row's own word
        ps = ps.get(str(r["word"]))
    if ps and sura is not None:
        ps = [p for p in ps if int(p.split(":")[0]) == sura]
    if ps and r.get("ayah") and r.get("where") == "here":  # the row's āyah picks among the pins
        ps = [p for p in ps if int(p.split(":")[1]) == r["ayah"]] or ps
    return ps or None


def _forms(r: dict, sura: int | None = None) -> re.Pattern | None:
    """The row's FORMS pattern: one keyed by the sūrah searched first, then the row's own."""
    k = (r.get("book"), r.get("page"), _key(str(r["words"])))
    return FORMS.get((*k, sura)) or FORMS.get(k)


def _flat(k: str) -> str:
    """A key with a doubled yāʾ as one (the book's النبيين, Ḥafṣ's ٱلنَّبِيِّـۧنَ)."""
    return k.replace("يي", "ي")


ARABIC = re.compile(r"[ء-يٰ-ۓً-ْ]+")
# what a farsh reading must speak of for an uṣūl table to hold it 
# hamz_mufrad also takes a reading about the zāy before the hamzah: Abū Jaʿfar's جزءا (idah 110: the hamzah
# dropped, the zāy doubled) decides the zāy that al-Wāfī's ضم / إسكان الزاي speak of (2:260, wafi 223)
USUL_TOPIC = {"ha_mim_jam": "الهاء|الميم", "hamz_mufrad": "همز|الزاي", "ya_idafa": "الياء|ياء", "ya_zaida": "الياء|ياء"}


@lru_cache(maxsize=1)
def _usul_entries() -> list[dict]:
    """The statements of the tables in USUL_TOPIC (data/statements): [{table, case, keys, cites, ruwat, listed,
    places}]. A case is a key's statement of kind `case` (keys.yaml `table`, `case`), named by
    data/statements/cases.yaml; its keys are the words in its name's brackets (عليهم، إليهم، لديهم). A listed
    statement's places are its `where`, its keys the words at them, its case its `case`."""
    from mushaf_core.spine import words
    from mushaf_model.statements import load, meta
    S, names, W = load(), meta("cases"), words()
    out = []
    for t in USUL_TOPIC:
        cases: dict[int, dict] = {}
        for s in S.statements:
            k = S.keys.get(s["rule"]) or {}
            if s.get("kind") != "case" or k.get("table") != t:
                continue
            e = cases.setdefault(k["case"], {"cites": set(), "ruwat": set()})
            c = s.get("cite") or []
            e["cites"] |= {x for v in (c.values() if isinstance(c, dict) else [c]) for x in v or []}
            e["ruwat"] |= set(s.get("values") or {}) - {"default"}
        for n, e in sorted(cases.items()):
            name = str(names[t][n])
            ex = " ".join(re.findall(r"\(([^)]*)\)", name))
            out.append({"table": t, "case": name, "keys": {_flat(_key(w)) for w in ARABIC.findall(ex)} - {""},
                        "cites": e["cites"], "ruwat": e["ruwat"], "listed": False})
        for s in S.statements:
            if s.get("kind") != "listed" or s["rule"] != f"table:{t}":
                continue
            places = (s.get("where") or {}).get("place") or []
            out.append({"table": t, "case": str(s.get("case", "")), "keys": {_flat(_key(W[p])) for p in places if p in W} - {""},
                        "cites": set(s.get("cite") or []),
                        "ruwat": (set(s.get("values") or {}) | set(s.get("unread") or {})) - {"default"},
                        "listed": True, "places": set(places)})
    return out


def usul_row(r: dict) -> str | None:
    """"table: case" when an uṣūl table holds the row: a case or listed statement of data/statements cites the
    row's own page and names its word (عليهم، إليهم، لديهم: wafi 51 states hāʾ al-jamʿ in
    al-Fātiḥah's chapter, and ha_mim_jam cites it). Such words take no farsh entry."""
    cite, k = f"{r.get('book')} {r.get('page')}", _flat(_key(str(r["words"])))
    for e in _usul_entries():
        if cite in e["cites"] and k in e["keys"] and re.search(USUL_TOPIC[e["table"]], r["reading"]):
            return f"{e['table']}: {e['case']}"
    return None


def usul_covers(slot: str, hafs: str, rawi: str, reading: str) -> str | None:
    """"table: case" when a listed statement of data/statements gives this rāwī's reading of the word on the
    matter the farsh reading speaks of (Abū Jaʿfar's النبيء family: hamz_mufrad, idah 115). A
    statement covers its places only: يكذبون is a yāʾ zāʾidah in al-Qaṣaṣ, not at 2:10."""
    from .farsh_chapters import END  # how a yāʾ word ends: the anchored places match any form
    for e in _usul_entries():
        if e["table"] in END and not re.search(END[e["table"]], hafs):
            continue
        if e["listed"] and rawi in e["ruwat"] and re.search(USUL_TOPIC[e["table"]], reading) and \
                slot in e["places"]:
            return f"{e['table']}: {e['case']}"
    return None


EXCEPT = re.compile("(?:إلا|سوى|عدا|غير) ?(?:في )?(?:ال)?موضع (ال\\S+) (?:في|من|ب)(?: سورة)? ?(\\S+)")


def except_places(r: dict, sura: int, ids: list[str]) -> list[str]:
    """A row's places less the one its reading or quote excepts (wafi 231: Shuʿbah's ḍamm except al-Māʾidah's second)."""
    for m in EXCEPT.finditer(_MARKS.sub("", f"{r.get('reading', '')} {r.get('quote', '')}")):
        nth = next((n for n, pat in ORDINALS if re.fullmatch(pat, m.group(1))), None)
        if nth is not None and _sura_of(m.group(2)) == sura and -len(ids) <= nth < len(ids):
            gone = ids[nth]
            return [w for w in ids if w != gone]
    return ids


def _ayah(w: str) -> int:
    return int(w.split(":")[1])


def sites_problems(allrows: list[dict], anchors: dict, pinned: set, sura: int) -> list[dict]:
    """What a listed row's sites say that its places don't bear out: a site not read, a phrase found in another sūrah
    (the row is placed there: said so), and fewer places than the count the row states ("في الموضعين", "الثلاثة")."""
    out = []
    for r in allrows:
        if r["where"] != "listed":
            continue
        cite = f"{r['book']} {r['page']}"
        tg, count, unread = site_targets({**r, "sura": r.get("_from", r["sura"])})
        if unread and r.get("_from", r["sura"]) == sura:
            out.append({"site_unread": r["words"], "sites": unread, "cite": cite})
        if r.get("_note"):
            out.append({"site_elsewhere": r["words"], "note": r["_note"], "places": anchors[id(r)][:6], "cite": cite})
        if id(r) in pinned:
            continue
        said = max(count or 0, sum(1 for t in tg if t["phrase"]))
        if not said:
            continue
        orig = {k: v for k, v in r.items() if not k.startswith("_")} | {"sura": r.get("_from", r["sura"])}
        got = [w for c in site_rows(orig) for w in (_pin(c, c["sura"]) or listed_places(c, c["sura"]))]
        if len(got) < said:
            out.append({"listed_fewer": r["words"], "said": said, "got": got[:8], "sites": r.get("sites"), "cite": cite})
    return out


def order_window(allrows: list[dict], anchors: dict, infos: dict, pinned: set, sura: int, settled: set = frozenset()) -> list[dict]:
    """The books comment in the muṣḥaf's order: a chapter's row "here" with no āyah whose words fit several places, or
    whose best place lies outside the āyāt of the rows before and after it on the page, takes the one place of its
    word between them (wafi 269 تذكرون: 7:3, not 7:57 or 7:201; wafi 275 وتغفر لنا: 7:149, not 7:23). Changes `anchors`;
    returns what it did (`by_order`) and a row whose one place lies outside its neighbours (`out_of_order`, not moved).
    `settled`: rows placed by the other rows of their quote, left as they are."""
    from .farsh_chapters import CHAPTERS
    chap = CHAPTERS.get(f"{sura:03d}", {})
    seq = sorted((r for r in allrows if r.get("row") is not None and r["where"] == "here" and r.get("_from", r["sura"]) == sura
                  and r["page"] in chap.get(r["book"], ())), key=lambda r: (r["book"], r["page"], r["row"]))
    fixed = {id(r): _ayah(anchors[id(r)][0]) for r in seq if len(anchors[id(r)]) == 1}
    out = []
    for k, r in enumerate(seq):
        if id(r) in pinned or r.get("ayah") or (id(r) in settled and len(anchors[id(r)]) == 1):
            continue
        ids = anchors[id(r)]
        cands = (infos.get(id(r)) or {}).get("cands") or ids
        before = [fixed[id(x)] for x in seq[:k] if x["book"] == r["book"] and id(x) in fixed and x["quote"] != r["quote"]]
        after = [fixed[id(x)] for x in seq[k + 1:] if x["book"] == r["book"] and id(x) in fixed and x["quote"] != r["quote"]]
        lo, hi = (before[-1] if before else 0), (after[0] if after else 10 ** 4)
        if lo > hi:
            continue  # the neighbours themselves out of order: nothing to go by
        inside = [w for w in cands if lo <= _ayah(w) <= hi]
        cite = f"{r['book']} {r['page']}"
        if len(ids) > 1 and len(inside) == 1:
            anchors[id(r)] = inside
            out.append({"by_order": r["words"], "chosen": inside[0], "over": [w for w in ids if w != inside[0]][:6], "cite": cite})
        elif len(ids) == 1 and not lo <= _ayah(ids[0]) <= hi and id(r) not in settled:
            # reported, not moved: a page's rows are not always in the muṣḥaf's order (idah 254: 6:145, then 6:139)
            out.append({"out_of_order": r["words"], "place": ids[0], "between": [lo, hi],
                        "others": [w for w in inside if w != ids[0]][:4], "cite": cite})
    return out


def pending(built: set[int] | None = None) -> list[dict]:
    """Listed rows naming a sūrah whose farsh is not built yet (no data/farsh_books/SSS.yaml): applied when it is."""
    from mushaf_core.paths import DATA
    if built is None:
        built = {int(f.stem) for f in (DATA / "farsh_books").glob("*.yaml")}
    out = []
    for slug in ("wafi", "idah"):
        for r in rows(slug, all_pages(slug)):
            if r["where"] != "listed":
                continue
            later = sorted({c["sura"] for c in site_rows(r)} - built)
            if later:
                out.append({"words": r["words"], "readers": r["readers"], "suras": later, "cite": f"{slug} {r['page']}"})
    return out


def all_pages(slug: str) -> list[int]:
    return sorted(int(f.stem[1:]) for f in (OUT / slug).glob("p*.json"))


def mark_base(opts: list[dict]) -> list[dict]:
    """`base: true` on the options that read Ḥafṣ's word: those he is among, except where he has a khulf across
    options. There only his first wajh in the book's order is base (the book names the other «الوجه الثاني»: ضعف
    30:54 wafi 281, المصيطرون 52:37 wafi 364, سلاسلا 76:4 wafi 375), so the other readers of his second wajh read its
    own text, not his word; a later wajh of his stays base only where every reader of it reads the first too (تأمنا
    12:11, wafi 294: all fourteen have both, and nobody reads it alone)."""
    first = None
    for o in opts:
        if "hafs" not in o["readers"]:
            continue
        if "hafs" in (o.get("khulf") or []):
            if first is None:
                first = o
            elif not set(o["readers"]) <= set(first["readers"]):
                continue
        o["base"] = True
    return opts


def combine(sura: int, wafi_pages: list[int] | None = None, idah_pages: list[int] | None = None
            ) -> tuple[list[dict], list[dict]]:
    """Places of the sūrah: al-Wāfī's 14 and al-Īḍāḥ's 6, each Durrah rāwī the Durrah doesn't name
    at a place reading as his aṣl (idah 226: وكل من لم يذكر في هذه التراجم فهو موافق لأصله).
    Rows come from every extracted page (default): this sūrah's rows wherever the book gives them,
    and the rows any chapter gives "wherever it occurs" (`where: all`), at the words of this
    sūrah that no row of its own speaks of (`recurs`). Returns (places, problems)."""
    from collections import defaultdict

    from mushaf_core.spine import words

    h = words()
    by: dict[tuple, list[dict]] = defaultdict(list)
    problems = []
    every = rows("wafi", all_pages("wafi") if wafi_pages is None else wafi_pages) + \
        rows("idah", all_pages("idah") if idah_pages is None else idah_pages)
    every += [dict(x) for x in EXTRA if idah_pages is None or x["book"] != "idah" or x["page"] in idah_pages]
    every_all = every
    held = {id(r): u for r in every if (u := usul_row(r))}  # uṣūl words: no farsh entry
    every = [r for r in every if id(r) not in held]
    # the sakt of the opening letters is uṣūl (sakt_huruf), not farsh (its الم took لَمۡ، فَلَمَّآ)
    every = [r for r in every if not (r["where"] == "all" and re.search("السكت|بسكت", r["reading"]))]
    # the imālah of رأى (wafi 259-261, in al-Anʿām's chapter) is imālah: the farsh text doesn't write
    # it and the engine's imālah takes it (no statement has رأى yet: a gap, STATUS)
    every = [r for r in every if not (r.get("book") == "wafi" and r.get("page") in (259, 260, 261)
                                      and _key(str(r["word"])) == "ري")]
    # so is the imālah of التوراة (wafi 230 "أمالوا الألف من لفظ التوراة حيث وقع"; data/statements/imala.yaml has
    # only the Durrah's, idah 142, unanchored): no farsh entry, reported (a gap, STATUS)
    imala_words = [r for r in every if r.get("book") == "wafi" and r.get("page") == 230 and _key(str(r["word"])) == "لتورة"]
    if imala_words and any(r["sura"] == sura for r in imala_words):
        problems.append({"imala_word": "التوراة", "rows": len(imala_words), "cite": "wafi 230",
                         "note": "imālah, not farsh; data/statements/imala.yaml lacks the fourteen's"})
    every = [r for r in every if not any(r is x for x in imala_words)]
    every = [x for r in every for x in site_rows(r)]  # a listed row in every sūrah its sites name
    allrows = [r for r in every if r["sura"] == sura]
    general = [r for r in every if r["where"] == "all" and r["sura"] != sura]  # its sūrah: the first the book names
    pinned = {id(r) for r in allrows if _pin(r, sura)}  # placed by hand: never ambiguous
    infos: dict[int, dict] = {}

    def place(r: dict) -> list[str]:
        if p := _pin(r, sura):
            return p
        if r["where"] == "listed":
            return listed_places(r, sura)
        out, infos[id(r)] = anchor_full(r, sura)
        return out
    anchors = {id(r): place(r) for r in allrows}
    order_ids = list(h)
    nxt = {w: h[order_ids[i + 1]] for i, w in enumerate(order_ids[:-1])}
    # a row whose words fit several places takes the one nearest the rows that share its quote
    # (وتحشرون with ستغلبون at 3:12; وبالكتاب with وبالزبر at 3:184)
    order = {w: i for i, w in enumerate(h)}
    first, settled = dict(anchors), set()
    for r in allrows:
        ids = anchors[id(r)]
        if r["where"] == "here" and id(r) not in pinned and (len(ids) > 1 or len(infos.get(id(r), {}).get("cands") or []) > 1):
            mates = [first[id(x)][0] for x in allrows if x is not r and x["quote"] == r["quote"]
                     and len(first[id(x)]) == 1 and x["words"] != r["words"]]
            if mates and len(ids) > 1:
                anchors[id(r)] = [min(ids, key=lambda w: min(abs(order[w] - order[m]) for m in mates))]
                settled.add(id(r))
            elif mates and ids and r.get("ayah") is None and _ayah(ids[0]) not in {_ayah(m) for m in mates}:
                # one place, not in the āyah of the rows of its quote, while a place of its word there matches the
                # book's words letter for letter more closely (wafi 275 "لئن لم ترحمنا ربنا وتغفر لنا": وتغفر is
                # 7:149's وَيَغۡفِرۡ, not 7:23's تَغۡفِرۡ); a row that names another place of the quote stays (wafi 277's
                # أن تقولوا 7:172 beside أو تقولوا 7:173)
                q = infos[id(r)]["q"]
                near = [w for w in infos[id(r)]["cands"] if _ayah(w) in {_ayah(m) for m in mates}
                        and w.split(":")[0] == mates[0].split(":")[0] and q.get(w, 0) > q.get(ids[0], 0)]
                if len(near) == 1:
                    problems.append({"by_quote": r["words"], "chosen": near[0], "over": ids, "cite": f"{r['book']} {r['page']}"})
                    anchors[id(r)] = near
                    settled.add(id(r))
    problems += sites_problems(allrows, anchors, pinned, sura)
    problems += order_window(allrows, anchors, infos, pinned, sura, settled)
    for r in allrows:
        if (fd := infos.get(id(r), {}).get("forms_differ")):
            problems.append({"forms_differ": r["words"], "forms": fd, "places": anchors[id(r)][:8], "cite": f"{r['book']} {r['page']}"})
    for r in allrows:
        ids = anchors[id(r)]
        if not ids:  # the row's own sūrah: a row "here", listed or "wherever it occurs" must have a place in it
            p = {"unanchored" if r["where"] == "here" else f"unplaced_{r['where']}": r["words"],
                 "readers": r["readers"], "cite": f"{r['book']} {r['page']}"}
            if r["where"] == "all":  # the chapter's sūrah may not hold the word (يأمرهم, al-Baqarah's chapter)
                p["word_in_suras"] = _word_suras(str(r["word"]))[:8]
            problems.append(p)
            continue
        if r["where"] == "here" and len(ids) > 1 and id(r) not in pinned:
            # the places whose word keeps the book's ending (لفتحنا: 7:96's لَفَتَحۡنَا, not 7:89's ٱفۡتَحۡ)
            word = next((t for t in str(r["words"]).split() if t == str(r["word"])), str(r["word"]))
            ends = [w for w in ids if _ends_ok(word, h[w]) and _key(h[w]).endswith(_key(word))]
            if len(ends) == 1:
                problems.append({"by_form": r["words"], "chosen": ends[0], "over": [w for w in ids if w != ends[0]][:6],
                                 "cite": f"{r['book']} {r['page']}"})
                ids = anchors[id(r)] = ends
        if r["where"] == "here" and len(ids) > 1 and id(r) not in pinned:
            problems.append({"ambiguous": r["words"], "places": ids[:6], "cite": f"{r['book']} {r['page']}"})
            continue  # which place it speaks of is unclear: not anchored
        if r["where"] != "here":
            ids = [w for w in except_places(r, sura, ids) if before_ok(r["reading"], nxt.get(w, "")) and prefix_ok(r["reading"], h[w])]
            if not ids:  # every place fails the reading's own condition (a hamzah after, a prefix)
                problems.append({f"unplaced_{r['where']}_condition": r["words"], "readers": r["readers"],
                                 "cite": f"{r['book']} {r['page']}"})
                continue
        key = tuple(ids)
        by[key].append(r)
        # a reading that names the next word too ("بتشديد النون ونصب البر", idah 207 at ولكن البر)
        # speaks of that word's place as well, and one that swaps the order ("بتقديم قتلوا وتأخير
        # قاتلوا", wafi 242 at وقاتلوا وقتلوا) of every word of the run
        if r["where"] == "here" and len(ids) == 1:
            ws_ = str(r["words"]).split()
            wk_ = _key(str(r["word"]))
            iw = next((m for m, y in enumerate(ws_) if y == str(r["word"])), None)
            if iw is None:
                iw = next((m for m, y in enumerate(ws_) if _key(y) == wk_), None)
            named_w = {_key(x) for x in topics(r["reading"])}
            swap = bool(re.search("بتقديم.*وتأخير", r["reading"]))
            for k, x in enumerate(ws_):
                kx = _key(x)
                if iw is None or k == iw or len(kx) < 3 or not (swap or kx != wk_ and kx in named_w):
                    continue
                at = order[ids[0]] + (k - iw)
                if 0 <= at < len(order_ids) and _sim(kx, _key(h[order_ids[at]])) == 1.0:
                    by[(order_ids[at],)].append({**r, "word": x})
    # each word's own rows: what they speak of, and for whom
    own_topics: dict[str, list[tuple[set, set]]] = defaultdict(list)
    for key, rs in by.items():
        for w in key:
            for x in rs:
                own_topics[w].append((topics(x["reading"]), set(x["readers"])))
    extra: dict[tuple, list] = defaultdict(list)
    for r in general:  # another chapter's "حيث وقع"
        if re.search("السكت|بسكت", r["reading"]):
            continue  # the sakt of the opening letters is uṣūl (sakt_huruf), not farsh
        t = topics(r["reading"])
        gp, ginfo = (_pin(r, sura), {}) if _pin(r, sura) else anchor_full({**r, "ayah": None}, sura)
        if ginfo.get("forms_differ"):
            problems.append({"forms_differ": r["words"], "forms": ginfo["forms_differ"], "places": gp[:8],
                             "cite": f"{r['book']} {r['page']}"})
        for w in except_places(r, sura, gp):
            if not (before_ok(r["reading"], nxt.get(w, "")) and prefix_ok(r["reading"], h[w])):
                continue
            # the sūrah's own rows win for the readers they name about the same thing (ينزل's
            # exceptions); others, and other aspects of the word, still take the general row
            taken = {x for tt, rd in own_topics.get(w, []) if not t or not tt or t & tt for x in rd}
            left = [x for x in r["readers"] if x not in taken]
            if left:
                extra[(id(r), tuple(left))].append(w)
    rows_by_id = {id(r): r for r in general}
    for (rid, left), ws in extra.items():
        r = rows_by_id[rid]
        by[tuple(ws)].append({**r, "readers": list(left), "khulf": [x for x in r["khulf"] if x in left], "recurs": True})
    # who is named at each slot, by any entry there, and about what
    named_at: dict[str, list[tuple[set, set]]] = defaultdict(list)
    for key, rs in by.items():
        for w in key:
            for x in rs:
                named_at[w].append((topics(x["reading"]), set(x["readers"])))
    # an unnamed Durrah rāwī reads as his aṣl (idah 226), and any other unnamed rāwī as Ḥafṣ, only
    # where no entry at the slot names him about the same thing (ترجع: idah 191; هو: idah 192); a
    # Durrah rāwī whose reading of the word an uṣūl table gives (النبيء: idah 115) reads it as Ḥafṣ
    # here, the table adding his uṣūl; a key whose slots differ in that is split
    groups = []
    for key, rs in by.items():
        t = set().union(*(topics(x["reading"]) for x in rs))
        own = {x for r in rs for x in r["readers"]}
        said = " ".join(x["reading"] for x in rs)
        parts: dict[frozenset, list[str]] = defaultdict(list)
        why: dict[tuple, str] = {}
        for w in key:
            named = {x for tt, rd in named_at[w] if not t or not tt or t & tt for x in rd}
            # a Durrah rāwī whose aṣl another entry names here reads with it there, not as Ḥafṣ here
            named |= {d for d, asl in ASL.items() if set(asl) & named and not set(asl) & own}
            covered = set()
            for d in ASL:
                if d not in named and (u := usul_covers(w, h[w], d, said)):
                    covered.add(d)
                    why[(w, d)] = u
            parts[(frozenset(named), frozenset(covered))].append(w)
        for (named, covered), ws in parts.items():
            groups.append((tuple(ws), rs, named, covered, {d: u for (w, d), u in why.items() if w in ws}))
    places = []
    for key, rs, named, covered, by_usul in sorted(groups, key=lambda g: tuple(int(x) for x in g[0][0].split(":"))):
        opts = []
        for r in rs:
            o = next((x for x in opts if x["reading"] == r["reading"] and x["cite"] == f"{r['book']} {r['page']}"), None)
            if o:  # the same reading from another row (يبسط, wafi 220: Khallād's and Ibn Dhakwān's khulf)
                o["readers"] = sorted(set(o["readers"]) | set(r["readers"]), key=RUWAT.index)
                o["khulf"] = sorted(set(o["khulf"]) | set(r["khulf"]), key=RUWAT.index)
                continue
            opts.append({"readers": sorted(r["readers"], key=RUWAT.index), "khulf": sorted(r["khulf"], key=RUWAT.index),
                         "reading": r["reading"], "cite": f"{r['book']} {r['page']}", "book": r["book"],
                         **({"recurs": True} if r.get("recurs") else {})})
        for d, asl in ASL.items():  # the Durrah rāwī not named here reads as his aṣl
            if d in named or d in covered:
                continue
            mine = [o for o in opts if set(asl) & set(o["readers"])]
            if len({tuple(sorted(set(asl) & set(o["readers"]))) for o in mine}) > 1 and len(asl) > 1 and \
                    not any(set(asl) <= set(o["readers"]) for o in mine):
                problems.append({"asl_differs": d, "place": list(key)})
            # one option for each thing the entries speak of (ونكفر 2:271: the nūn, then the jazm):
            # an option rivals one already taken when no reader is in both (two readings of one
            # thing, or a khulf's two sides); options that share readers are about different things
            taken: list[dict] = []
            for o in mine:
                if any(not (set(o["readers"]) & set(c["readers"])) - set(o["khulf"]) - set(c["khulf"]) - {d}
                       for c in taken):
                    continue
                o["readers"] = sorted(set(o["readers"]) | {d}, key=RUWAT.index)
                o.setdefault("as_asl", []).append(d)
                taken.append(o)
        missing = [x for x in RUWAT if x not in {y for o in opts for y in o["readers"]} and x not in named]
        if missing:  # unstated: as Ḥafṣ (ruled 2026-11-26), with Ḥafṣ's option when he is named
            o = next((o for o in opts if "hafs" in o["readers"]), None)
            if o:
                o["readers"] = sorted(set(o["readers"]) | set(missing), key=RUWAT.index)
                o["implied"] = missing
            else:
                opts.append({"readers": missing, "khulf": [], "reading": "كحفص (غير مذكورين)", "cite": opts[0]["cite"],
                             "from": "implied", "base": True})
        mark_base(opts)
        place = {"place": list(key), "words": " ".join(h[w] for w in key[:6]), "where": rs[0]["where"], "options": opts}
        if by_usul:  # as Ḥafṣ in this table; the uṣūl table gives his reading
            place["usul"] = {d: u for d, u in sorted(by_usul.items(), key=lambda kv: RUWAT.index(kv[0]))}
        places.append(place)
    for u in sorted(set(held.values())):
        rs = [r for r in every_all if held.get(id(r)) == u and (r["sura"] == sura or r["where"] == "all")]
        problems.append({"usul_word": sorted({r["words"] for r in rs}), "table": u,
                         "cite": sorted({f"{r['book']} {r['page']}" for r in rs})})
    from .farsh_edits import apply_books  # the hand corrections, last (data/farsh_edits; ruled 2026-12-06)
    return apply_books(sura, places), problems


ALL = "all extracted pages"


# libyaml's emitter where PyYAML has it (about five times faster); the same bytes as the pure-Python dumper's on all 2,350
# places of data/farsh_books
def _dumper():
    import yaml
    return getattr(yaml, "CSafeDumper", yaml.SafeDumper)


def text(sura: int, places: list[dict], wafi: str = ALL, idah: str = ALL) -> str:
    """data/farsh_books/SSS.yaml as combine's places make it, with each place's NOTES above its entry."""
    import yaml

    _Dumper = _dumper()
    out = [f"# Farsh of surah {sura} from al-Wāfī ({wafi}) and al-Īḍāḥ ({idah}): pipeline/farsh_books.py\n"]
    for p in places:
        out += [f"# {line}\n" for line in NOTES.get(p["place"][0], [])]
        if p.get("_edit"):
            out.append(f"# edited in {p['_edit']}\n")
        out.append(yaml.dump([{k: v for k, v in p.items() if not k.startswith("_")}], Dumper=_Dumper, allow_unicode=True,
                             sort_keys=False, width=200, default_flow_style=None))
    return "".join(out)


def built(data: Path | None = None) -> list[int]:
    from mushaf_core.paths import DATA
    return sorted(int(f.stem) for f in ((data or DATA) / "farsh_books").glob("*.yaml"))


def stale(suras: list[int] | None = None, data: Path | None = None) -> list[int]:
    """The built sūrahs whose file is not what combine makes from today's rows and fixes: a hand edit of the built
    file, or a change to the rows, the fixes or this builder that the sūrah was not rebuilt after."""
    from mushaf_core.paths import DATA
    d = (data or DATA) / "farsh_books"
    return [s for s in (built(data) if suras is None else suras)
            if text(s, combine(s)[0]) != (d / f"{s:03d}.yaml").read_text(encoding="utf-8")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["validate", "combine", "stale"])
    ap.add_argument("dir_or_sura", nargs="?", help="a directory (validate), a sūrah (combine; stale: default all built)")
    ap.add_argument("--wafi", default="")
    ap.add_argument("--idah", default="")
    a = ap.parse_args()
    if a.cmd == "validate":
        bad = validate(Path(a.dir_or_sura))
        for p, rs in bad.items():
            for i, b in rs:
                print(f"p{p} row {i}: {'; '.join(b)}")
        print(f"{sum(len(v) for v in bad.values())} rows rejected on {len(bad)} pages")
        sys.exit(0)
    if a.cmd == "stale":
        bad = stale([int(a.dir_or_sura)] if a.dir_or_sura else None)
        print(f"stale: {', '.join(map(str, bad))} (rebuild: python3 -m pipeline.farsh_books combine N)" if bad
              else "every built sūrah is as combine makes it")
        sys.exit(1 if bad else 0)
    from mushaf_core.paths import DATA
    sura = int(a.dir_or_sura)
    places, problems = combine(sura, parse_pages(a.wafi) if a.wafi else None, parse_pages(a.idah) if a.idah else None)
    a.wafi, a.idah = a.wafi or ALL, a.idah or ALL
    d = DATA / "farsh_books"
    d.mkdir(exist_ok=True)
    (d / f"{sura:03d}.yaml").write_text(text(sura, places, a.wafi, a.idah), encoding="utf-8")
    print(f"{len(places)} places, {len(problems)} problems")
    for p in problems:
        print("  ", p)


if __name__ == "__main__":
    main()
