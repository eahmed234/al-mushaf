"""The farsh from al-Wāfī and al-Īḍāḥ's farsh chapters (Eisa 2026-11-27: shorter and more targeted
than al-Budūr's per-place commentary).

    python3 -m pipeline.farsh_books validate pipeline/out/farsh/wafi     check the readers' rows
    python3 -m pipeline.farsh_books anchor wafi 231-242                  rows → places, report

Rows (pipeline/prompt_farsh.md) name a word by sūrah, āyah (al-Īḍāḥ) and the book's own words; no
word lists go to the reader. `anchor` finds the places (pipeline.anchor.find within the sūrah,
narrowed by the āyah when given).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from mushaf_data.ruwat import RUWAT

from functools import lru_cache

from .pack import parse_pages
from .validate import locate

OUT = Path(__file__).with_name("out") / "farsh"
READERS = {"wafi": set(RUWAT[:14]), "idah": set(RUWAT[14:])}
FIELDS = ("sura", "ayah", "word", "words", "where", "sites", "readers", "khulf", "reading", "condition", "quote")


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
    from mushaf_data.occurrences import skel
    return skel(w).replace("ء", "")


@lru_cache(maxsize=None)
def _sura_words(sura: int) -> list[tuple[str, str]]:
    from mushaf_data.spine import words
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
    pre = "^(?:[وفبكل]{0,2}ل?)"
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    if len(short) >= 3 and re.fullmatch(pre + re.escape(short) + SUFFIX + "?", long_):
        return True
    return len(short) == 2 and bool(re.fullmatch("[وفل]" + re.escape(short), long_))  # هو / وَهُوَ، لَهُوَ only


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
    from mushaf_data.text import clusters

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
        from mushaf_data.spine import words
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
    from mushaf_data.spine import words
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
    from mushaf_data.spine import words
    return sorted({int(w.split(":")[0]) for w, t in words().items() if _same(wk, _key(t))})


def _sura_words_text(w: str) -> str:
    from mushaf_data.spine import words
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


# Rows "wherever it occurs" whose word the book gives in every form (checked by hand): (book, page,
# the row's word) → the Ḥafṣ words it covers. idah 191: Yaʿqūb's يرجع "كيف جا" — opening with the
# tāʾ or the yāʾ, with a noun or a pronoun after it — when it is the return to Allah in the
# hereafter (للأخرى); otherwise all read it active, as Ḥafṣ, so the places are Ḥafṣ's passive ones.
# wafi 227-228: the kasr of the sīn in يحسب "إذا كان مستقبلا مضارعا ... حيث ورد وكيف أتى" (idah
# 219-220 for the Durrah): the mudāriʿ in any person, with any prefix or pronoun (تَحۡسَبَنَّ 3:169,
# لِتَحۡسَبُوهُ 3:78, يَحۡسَبُهُمُ 2:273); the past حَسِبۡتُمۡ is not it.
YAHSAB = re.compile("^(?:[وفأ]َ?|لِ)?[يت]َحۡسَب")
# wafi 251 (idah 212 for the Durrah): "لفظ رسل إذا كان مضافا لضمير العظمة … أو ضمير المخاطبين …
# أو ضمير الغائبين": رُسُل with نا، كم، هم and any prefix (بِرُسُلِنَا، لِرُسُلِهِمۡ), not أَرۡسَلۡنَا (2:119,
# 2:151 had taken idah 212's row) nor رُسُلِهِۦ. The rāʾ may carry the shaddah of a nūn assimilated into it (مِن رُّسُلِنَا
# 17:77, 43:45; batch 5, 2026-12-04: KFGQPC's al-Dūrī and al-Sūsī print رُّسۡلِنَا at 17:77).
RUSUL = re.compile("^(?:[وفبل][َِ])?رّ?ُسُل[َُِ](?:نَا|كُم|هُم|هِم)")
# wafi 243: Ibn Kathīr's tashdīd in "هذه الكلمات كلها": the dual اللذين is ٱلَّذَيۡنِ (41:29), not ٱلَّذِينَ
FORMS = {("idah", 191, "يرجع"): re.compile("^[وف]?[تي]ُرۡجَعُ"),
         # batch 3: wafi 223 «لفظ أكل إذا كان مضافا لضمير المؤنث حيث وقع … أكلها دائم» (13:35) and idah 210's أكلها: the noun with
         # the feminine pronoun in any case ending (the rows' quoted «فآتت أكلها» had kept them to 2:265); keyed by sūrah, as below
         **{(b, p, k, 13): re.compile("^(?:[وف]َ)?أُكُل[َُِ]هَا") for b, p, k in (("wafi", 223, "فتتكله"), ("idah", 210, "كله"))},
         # wafi 221: every muḍāriʿ of المضاعفة, active or passive, naming Hūd's (11:20 يُضَٰعَفُ), with a
         # pronoun or without (batch 2: the row had reached the active forms only)
         ("wafi", 221, "يضعف"): re.compile("^(?:[وف]َ)?يُضَٰع[َِ]ف"),
         ("wafi", 227, "يحسب"): YAHSAB, ("wafi", 228, "يحسب"): YAHSAB,
         ("idah", 219, "يحسب"): YAHSAB, ("idah", 220, "يحسب"): YAHSAB,
         ("wafi", 243, "للذين"): re.compile("^\u0671\u0644\u0651\u064e\u0630\u064e\u064a\u06e1\u0646"),  # ٱلَّذَيۡنِ
         # wafi 257: رأيت "مقروناً بهمزة الإستفهام وتاء المخاطب … سواء تجرد من كاف الخطاب … أم اقترن
         # بها (فاء العطف)": أَرَءَيۡتَ، أَرَءَيۡتَكُمۡ، أَفَرَءَيۡتُم, not رَأَيۡتَ (4:61)
         ("wafi", 257, "ريت"): re.compile("^أَ(?:فَ)?رَءَيۡت"),
         # wafi 202: واعدنا "في جميع مواضعه" is the word with the alif (2:51, 7:142, 20:80), not وَعَدَ / أَعَدَّ
         ("wafi", 202, "وعدن"): re.compile("وَٰعَدۡ"),
         # idah 209: الأكل with the article is the noun ٱلۡأُكُلِ (13:4), not the verb أَكَلَ (5:3); idah 210
         # gives the forms with a pronoun or tanwīn
         # idah 210: "وأطلق هذا اللفظ فشمل أكله [الأنعام:١٤١]، والأكل [الرعد: ٤]، وأكل خمط [سبأ:١٦]": the noun with or
         # without the article or a pronoun, not the feminine pronoun's أُكُلَهَا (its own row) (full-coverage pass, round 2;
         # al-Budūr 111 the same at 6:141: only Nāfiʿ and Ibn Kathīr make the kāf sākin)
         ("idah", 209, "لكل"): re.compile("^(?:[وف]َ)?(?:ٱلۡ)?أُكُل(?!َهَا|ُهَا|ِهَا)"),
         # wafi 245 al-Kisāʾī's kasr "في لفظ محصنات الجمع سواء كان مجرداً من التعريف … أم كان معرفا" (its row's word has no
         # dagger alif, the muṣḥaf's has); the first place, وَٱلۡمُحۡصَنَٰتُ مِنَ ٱلنِّسَآءِ 4:24, is the page's own exception (its
         # "here" row); al-Budūr 78 (al-Nisāʾ) and 89 (al-Māʾidah 5:5 "معا") the same
         ("wafi", 245, "محصنتغيرمسفحت"): re.compile("مُحۡصَنَٰت"),

         # wafi 245 «فعل الأمر المشتق من السؤال … مسبوقا بواو أو فاء»: every such imperative (وَسۡـَٔلۡهُمۡ 7:163 too); round 2
         ("wafi", 245, "وسلوللهمنفضله"): re.compile("^[\u0648\u0641]\u064e\u0633\u06e1\u0640\u064e\u0654\u0644"),
         # idah 120-121 (the Durrah's naql chapter): Khalaf's naql in the same imperatives, «حيث وقع، وكيف ورد» after a wāw or a fāʾ,
         # Abū Jaʿfar and Yaʿqūb on their aṣl without it; the EXTRA rows below (the farsh had given Khalaf his aṣl's hamz; batch 2 audit)
         ("idah", 121, "وسل"): re.compile("^[\u0648\u0641]\u064e\u0633\u06e1\u0640\u064e\u0654\u0644"),
         ("idah", 120, "وسل"): re.compile("^[\u0648\u0641]\u064e\u0633\u06e1\u0640\u064e\u0654\u0644"),
         # wafi 204: «النبيء سواء كان مفرداً أم جمع مذكر سالما أم جمع تكسير … فالمفرد النبي ونبي ونبيا وجمع المذكر السالم
         # النبيون النبيين وجمع التكسير الأنبياء أنبياء»: every form of the word (it had missed 2:136, 2:247, 2:248, 3:39, 3:84,
         # 5:44, where KFGQPC's Qālūn and Warsh print the hamzah); round 2
         ("wafi", 204, 'لنبي'): re.compile("ن[\u064b-\u0652]*ب\u0650ي[\u064b-\u0650]*\u0651|أ[\u064b-\u0652\u06e2]*ن[\u064b-\u0652\u06e2]*ب[\u064b-\u0652]*ي[\u064b-\u0652]*ا\u0653?ء"),  # (بِيّ: not the verb نُبَيِّنُ)
         **{(b, pg, k): RUSUL for b, pg in (("wafi", 251), ("idah", 212)) for k in ("رسلن", "رسلكم", "رسلهم")},
         # wafi 207 "ميكال حيث نزل": Ḥafṣ's وَمِيكَىٰلَ (2:98), whose key keeps the yāʾ the book's lacks
         ("wafi", 207, "ميكل"): re.compile("مِيكَىٰل"),
         # wafi 210 Hishām "لفظ إبراهيم … فى جميع المواضع فى سورة البقرة", Ibn Dhakwān's two wujūh "جميع مافي
         # البقرة": al-Baqarah writes إِبۡرَٰهِـۧمَ (its key has no yāʾ); keyed by sūrah, so the other sūrahs'
         # rows on the page keep their own anchoring (PINS for al-Nisāʾ and al-Anʿām)
         ("wafi", 210, "برهيم", 2): re.compile("إِبۡرَٰهِـۧم"),
         # wafi 201 the ishmām of قيل: "ولا بد أن تكون أفعالا فإن كانت أسماء فلا إشمام فيها لأحد نحو: ومن أصدق من الله
         # قيلا … وقيله": the verb قِيلَ / وَقِيلَ, not the noun قِيلٗا (4:122) or وَقِيلِهِۦ; al-Īḍāḥ's rows (idah 189-190) the same
         **{(b, pg, "قيل"): re.compile("^(?:[وف]َ)?قِيلَ") for b, pg in (("wafi", 201), ("idah", 189), ("idah", 190))},
         # wafi 247 Ḥamzah's and al-Kisāʾī's ishmām "كل صاد زايا إذا كانت الصاد ساكنة ووقعت قبل دال نحو: ومن أصدق، يصدفون،
         # وتصدية …" (the row quotes only ومن أصدق): every sākin ṣād directly before a dāl, in any word
         ("wafi", 247, "ومنصدق"): re.compile("صۡ[ۖ-ۭ]*د"),
         # 2026-12-02 (batch 1 had 38 more FORMS here: نعم, غيره, أذن / الأذن, يأمركم and its sisters, هو / هي, رضوان, تمسوهن,
         # أنا, لا خوف. The code reaches each word's own form since (`_form_ok`, `_pattern`, the article; tests
         # test_farsh_placement), and taking them out changes no place of 1-9: they are gone.) What is left names a class
         # of words the row's words can't spell:
         # idah 208 Abū Jaʿfar's ḍamm "(العسر) و(اليسر)", which idah 46 extends to the indefinite "ذو عسرة": in al-Tawbah
         # ٱلۡعُسۡرَةِ (9:117); keyed by sūrah, so al-Baqarah's table (2:280 عُسۡرَةٖ, a place it misses) is left as reviewed
         ("idah", 208, "لعسر", 9): re.compile("عُسۡر(?!َىٰ)"),
         # wafi 206 "كل فعل مضارع من لفظ ينزل مضموم الأول … أو مبنياً للمجهول": in al-Tawbah also the passive تُنَزَّلَ
         # (9:64); keyed by sūrah, as above. Āl ʿImrān and al-Nisāʾ too (full-coverage pass, 2026-12-02): the page names
         # «من قبل أن تنزل التوراة» (3:93) and «يسألك أهل الكتاب أن تنزل عليهم» (4:153), the tāʾ forms the row's word missed;
         # their entries were spliced into data/farsh_books 003 / 004 alone (a rebuild of 1-6 brings the changes STATUS lists for Eisa)
         **{("wafi", 206, "ينزل", s): re.compile("^(?:[\u0648\u0641]\u064e)?[\u064a\u062a\u0646]\u064f\u0646\u064e\u0632\u0651[\u064e\u0650]\u0644")
            for s in (3, 4, 9)}}

# Places a row's words fit that its page excludes, removed by hand (book, page, the row's key) → slots:
# wafi 204's النبيء ("النبيء والأنبياء والنبوة") is not نَبَإِي (6:34, the noun نبأ: KFGQPC's Qālūn and Warsh print it
# as Ḥafṣ's letters); the bare key نبي matched it.
UNPIN = {("wafi", 204, "لنبي"): {"6:34:21"},
         # wafi 245 excepts the first المحصنات (وَٱلۡمُحۡصَنَٰتُ مِنَ ٱلنِّسَآءِ 4:24) from al-Kisāʾī's kasr; its own "here" row places it
         ("wafi", 245, "محصنتغيرمسفحت"): {"4:24:1"},
         # batch 3 (2026-12-02): wafi 239 / idah 227's مِتُّم، مِتۡنَا، مِتُّ (the verb of death, «حيث وقع») reached لُمۡتُنَّنِي 12:32:4 (the
         # verb of blame, لام يلوم), whose mīm no page names; KFGQPC's eight print it as Ḥafṣ
         **{(b, p, k): {"12:32:4"} for b, p in (("wafi", 239), ("idah", 227)) for k in ("مت", "متن", "متم")},
         # batch 3: wafi 224's أكله (Abū ʿAmr ḍamm) is the word without the feminine pronoun; أُكُلُهَا 13:35 is wafi 223's أكلها
         # (ahl samā iskān), which KFGQPC's Dūrī and Sūsī and al-Budūr 171 confirm
         ("wafi", 224, "مختلفكله"): {"13:35:10"},
         # batch 4 (2026-12-03): the «الميت» / «ميت» rows (wafi 232 «حيث وقع»; idah 204 Yaʿqūb, idah 205 Abū Jaʿfar and Yaʿqūb)
         # reached وَمَا هُوَ بِمَيِّتٖ 14:17:12; wafi 232 excepts it by name: «وما لم يمت للكل جاء مثقلا … نحو: وما هو بميت»
         **{(b, p, k): {"14:17:12"} for b, p, k in (("wafi", 232, "لميت"), ("idah", 204, "لميت"), ("idah", 205, "ميت"))},
        # batch 5 (2026-12-04): wafi 272's «مسخرات … في النحل» is والنجوم مسخرات بأمره 16:12 («الأسماء الأربعة هنا وفى سورة
        # النحل»), not مُسَخَّرَٰتٖ فِي جَوِّ ٱلسَّمَآءِ 16:79 (the writer's note, k957)
        ("wafi", 272, "مسخرت"): {"16:79:5"},
        # batch 5: wafi 286 «عما يشركون … وفى النحل في موضعين» (16:1 «سبحانه وتعالى عما يشركون ينزل الملائكة», 16:3 «تعالى عما
        # يشركون»), not بِرَبِّهِمۡ يُشۡرِكُونَ 16:54 (al-Budūr's reader found no sentence for it, budur 178 names the two)
        ("wafi", 286, "عميشركون"): {"16:54:10"}}

# Rows whose words fit more than one place, placed by hand from the quote (book, page, the row's
# words as keys) → slots: wafi 211 "أم يقولون إن إبراهيم" (2:140, not أَمۡ تَقُولُونَ عَلَى 2:80);
# wafi 216 "ليس البر أن تولوا" (2:177; 2:189's وَلَيۡسَ ٱلۡبِرُّ بِأَن has no ikhtilāf); wafi 240
# "ولا يحسبن الذين كفروا، ولا يحسبن الذين يبخلون ... فيهما" (the row names the first only).
PINS = {("wafi", 211, ("م", "يقولون")): ["2:140:2"],
        # batch 3 (2026-12-02): حاش لله «معاً … في موضعين من هذه السورة» (wafi 295), «في الموضعين [٣١، ٥١]» (idah 284); al-Raʿd's
        # repeated istifhām for the Durrah (EXTRA, idah 94), the pair's first and second word
        ("wafi", 295, ("حش", "لله")): ["12:31:23", "12:51:10"],
        ("idah", 284, ("حش", "لله")): ["12:31:23", "12:51:10"],
        ("idah", 94, ("ذ",)): ["13:5:5", "17:49:2", "17:98:7", "23:82:2", "27:67:4", "32:10:2", "37:16:1", "37:53:1", "56:47:3", "79:11:1"],
        ("idah", 94, ("ن",)): ["13:5:8", "17:49:6", "17:98:11", "23:82:7", "27:67:8", "32:10:6", "37:16:6", "37:53:6", "56:47:8", "79:10:2"],
        ("idah", 94, ("نكم",)): ["29:28:5", "29:29:1"],
        ("idah", 90, ("نك",)): ["12:90:2"],
        # batch 2 (2026-12-02), rows whose word Ḥafṣ spells otherwise: wafi 265 «وإن كثيرا ليضلون» with its site «في يونس»
        # (رَبَّنَا لِيُضِلُّواْ 10:88); wafi 287 «هنالك تتلو كل نفس» (Ḥafṣ تَبۡلُواْ 10:30); wafi 291 «فلا تسألن ما ليس لك به علم»
        # (تَسۡـَٔلۡنِ 11:46); idah 282 «عما تعملون … آخر هذه السورة» (11:123; its al-Naml site waits for sūrah 27)
        ("wafi", 265, ("ون", "كثير", "ليضلون")): ["6:119:22", "10:88:14"],
        ("wafi", 287, ("هنلك", "تتلو", "كل", "نفس")): ["10:30:2"],
        ("wafi", 291, ("فل", "تسلن", "مليس", "لك", "به", "علم")): ["11:46:12"],
        ("idah", 282, ("عم", "تعملون")): ["11:123:16"],
        # wafi 264 «حقت كلمت ربك … كلاهما في سورة يونس» (10:33 and 10:96, whose words are حَقَّتۡ عَلَيۡهِمۡ كَلِمَتُ; its Ghāfir site
        # waits for sūrah 40)
        ("wafi", 264, ("حقت", "كلمت", "ربك")): ["10:33:3", "10:96:5"],
        # wafi 274 «بكل سحار عليم … هنا وفي يونس» is 7:112 and 10:79 (Ḥafṣ بِكُلِّ سَٰحِرٍ عَلِيمٖ), not 10:2 لَسَٰحِرٞ, which is wafi 285's
        # «قال الكافرون إن هذا لساحر مبين» (10:2; 10:76 is لَسِحۡرٞ, another word)
        ("wafi", 274, ("بكل", "سحر", "عليم")): ["7:112:3", "10:79:5"],
        ("wafi", 285, ("لسحر", "مبين")): ["10:2:25"],
        # idah 282 «لما … في المواضع الأربعة» (Khalaf; Yaʿqūb «في الأربع»): هنا 11:111, al-Ṭāriq, Yāsīn, al-Zukhruf; in Hūd the one
        # لَّمَّا of 11:111 (it had taken every لما and كلما of the sūrah); the other three wait for their sūrahs
        ("idah", 282, ("لم",)): ["11:111:3"],
        # idah 276 «يهدي [٣٥]» (the readings of the hāʾ and the dāl): أَمَّن لَّا يَهِدِّيٓ 10:35:22, not the āyah's other يهدي
        ("idah", 276, ("يهدي",)): ["10:35:22"],
        # wafi 271 "بتشديد النون ونصب تاء لعنة": the reading is of both words, أَن and لَعۡنَةُ (7:44); round 2 (the text had
        # been flagged `wanted`: the shaddah on أن)
        ("wafi", 271, ('ن', 'لعنة', 'لله', 'علي', 'لظلمين')): ["7:44:24", "7:44:25"],
        ("idah", 259, ("ن", "لعنة")): ["7:44:24", "7:44:25"],  # al-Īḍāḥ's rows of the same reading (idah 259)
        ("wafi", 216, ("ليس", "لبر")): ["2:177:2"],
        ("wafi", 240, ("ول", "يحسبن", "لذين", "كفرو")): ["3:178:2", "3:180:2"],
        # 2026-11-28, each from its quote, read on the page:
        # wafi 202 "ولا يقبل منها شفاعة … والتقييد بالأولى للاحتراز عن الثانية وهي ولا يقبل منها عدل" → 2:48, not 2:123
        ("wafi", 202, ("يقبل", "منه")): ["2:48:10"],
        # wafi 211 "وقرأ ابن عامر فأمتعه بتخفيف التاء": 2:126 فَأُمَتِّعُهُۥ
        ("wafi", 211, ("فمتعه",)): ["2:126:22"],
        # wafi 208: al-Baqarah "إذا قضى أمرا فإنما يقول له كن فيكون، وقال الذين لا يعلمون" (2:117); Āl ʿImrān
        # "في الكلمة الأولى فيها وهي كن فيكون ويعلمه" (3:47, not 3:59); Maryam "كن فيكون وإن الله ربي" (19:35);
        # Ghāfir "كن فيكون ألم تر إلى الذين يجادلون" (40:68). Each row keeps its own sūrah's place.
        ("wafi", 208, ("كن", "فيكون")): ["2:117:11", "3:47:23", "19:35:16", "40:68:12"],
        # wafi 232 "لفظ وضعت" (no pronoun): 3:36 بِمَا وَضَعَتۡ, not وَضَعَتۡهَا / وَضَعۡتُهَآ
        ("wafi", 232, ("وضعت",)): ["3:36:11"],
        # wafi 233 "أن الله الواقع في التلاوة بعد فنادته وهو: أن الله يبشرك بيحيى" → 3:39 (3:45 is إن in Ḥafṣ)
        ("wafi", 233, ("ن", "لله", "يبشرك")): ["3:39:8"],
        # Sūrahs 4-6 (2026-11-28), each from its quote, read on the page. A dict pins by the row's own
        # word (two rows with the same words, each about one of them). The book's words in the
        # variant (فتثبتوا، توتيه) or OCR'd (شنتان، الطعون) don't find Ḥafṣ's:
        # wafi 247-248 "إذا ضربتم في سبيل الله فتثبتوا، فمن الله عليكم فتثبتوا" (4:94 ×2) "وفي الحجرات"
        ("wafi", 247, ("ذ", "ضربتم", "في", "سبيل", "لله", "فتثبتو")): ["4:94:9"],
        ("wafi", 248, ("ذ", "ضربتم", "في", "سبيل", "لله", "فتثبتو")): ["4:94:9"],
        ("wafi", 247, ("فمن", "لله", "عليكم", "فتثبتو")): ["4:94:33"],
        ("wafi", 248, ("فمن", "لله", "عليكم", "فتثبتو")): ["4:94:33"],
        ("wafi", 247, ("فسق", "بنب", "فتثبتو")): ["49:6:8"],
        ("wafi", 248, ("فسق", "بنب", "فتثبتو")): ["49:6:8"],
        ("wafi", 248, ("فسوف", "توتيه", "جر", "عظيم")): ["4:114:24"],  # فسوف نؤتيه أجرا عظيما
        # wafi 250 "قرأ حفص أولئك سوف يؤتيهم أجورهم بالياء. وقرأ حمزة أولئك سيؤتيهم أجرا عظيما بالياء"
        ("wafi", 250, ("ولك", "سوف", "يتيهم", "جورهم")): ["4:152:12"],
        ("wafi", 250, ("ولك", "سيتيهم", "جر", "عظيم")): ["4:162:24"],
        # idah 231 "فلأمه معا هنا [١١]": both of 4:11
        ("idah", 231, ("فلمه",)): ["4:11:41", "4:11:47"],
        # idah 236 "والكتاب الذي أنزل" [136]: the second (4:136:9 is نَزَّلَ, its own row)
        ("idah", 236, ("ولكتب", "لذي", "نزل")): {"أَنزَلَ": ["4:136:14"], "نَزَّلَ": ["4:136:9"]},
        # wafi 243 "في فلامه في هذه السورة" with "فلامه الثلث فلامه السدس": both of 4:11
        ("wafi", 243, ("فلمه", "لثلث", "فلمه", "لسدس")): ["4:11:41", "4:11:47"],
        # wafi 263 "انظروا إلى ثمره، كلوا من ثمره هنا، ليأكلوا من ثمره في يس": ثَمَرِهِۦ, not the أَثۡمَرَ after it
        ("wafi", 263, ("ثمره",)): ["6:99:35", "6:141:19", "36:35:3"],
        # wafi 252 "لام وليحكم" and idah 240 "وليحكم [٤٧]": وَلۡيَحۡكُمۡ أَهۡلُ ٱلۡإِنجِيلِ (5:47:1, not يحكم)
        ("wafi", 252, ("وليحكم",)): ["5:47:1"], ("idah", 240, ("وليحكم",)): ["5:47:1"],
        # wafi 253 "من الذين أوتوا الكتاب من قبلكم والكفار"
        ("wafi", 253, ("ولكفر",)): ["5:57:17"],
        # wafi 254 "في مكان الأوليان": ٱلۡأَوۡلَيَٰنِ 5:107 (the key had found أولياء)
        ("wafi", 254, ("لولين",)): ["5:107:14"],
        # idah 239 "شنآن [٢، ٨] في الموضعين" (OCR شنتان); the āyah picks each row's
        ("idah", 239, ("شنتن",)): ["5:2:29", "5:8:11"],
        # idah 240 "وعبد الطاغوت [٦٠] بفتح الباء، ونصب" (OCR الطعون)
        ("idah", 240, ("وعبد", "لطعون")): {"عبد": ["5:60:19"], "الطعون": ["5:60:20"]},
        # wafi 210 "في الموضع الأخير من سورة الأنعام": مِّلَّةَ إِبۡرَٰهِيمَ 6:161
        # wafi 210 "في المواضع الثلاثة الأخيرة في سورة النساء" (4:125 ×2, 4:163; not 4:54) and "في الموضع
        # الأخير من سورة الأنعام" (6:161)
        ("wafi", 210, ("برهيم",)): ["4:125:12", "4:125:16", "4:163:13", "6:161:11"],
        # wafi 256 "ولدار الآخرة خير للذين يتقون … بحذف اللام الثانية من وللدار وخفض رفع التاء من الآخرة"
        ("wafi", 256, ("ولدر", "لخرة")): {"ولدار": ["6:32:7"], "الآخرة": ["6:32:8"]},
        ("wafi", 258, ("يقض", "لحق")): ["6:57:18"],  # "يقض الحق … فتصير يقص"
        ("wafi", 263, ("فمستقر",)): ["6:98:7"],  # فمستقر ومستودع (6:67 مستقر has no fāʾ)
        ("wafi", 264, ("وقد", "فصل")): ["6:119:11"],  # "وقد فصل لكم ما حرم" (6:98 has فصلنا)
        # idah 205 Yaʿqūb's tashdīd "في هذا اللفظ: ميتا في موضع الأنعام … ومن رواية رويس في موضع الحجرات"
        ("idah", 205, ("ميت",)): ["6:122:3", "49:12:24"],
        # wafi 247 "ولا يظلمون فتيلا" with "قل متاع الدنيا قليل": 4:77 تُظۡلَمُونَ (4:49's يُظۡلَمُونَ فَتِيلًا is all yāʾ)
        ("wafi", 247, ("ول", "يظلمون", "فتيل")): ["4:77:47"],
        # wafi 251 "حيث وقع" rows quoting one place: السحت "أكالون للسحت" (5:42, and 5:62, 5:63), الأذن
        # "والأذن بالأذن" (both words of 5:45); their other sūrahs' places come by `recurs` as before
        ("wafi", 251, ("كلون", "للسحت")): ["5:42:4", "5:62:9", "5:63:9"],
        ("wafi", 251, ("ولذن", "بلذن")): ["5:45:11", "5:45:12"],
        # wafi 266 "قرأ حفص هذه الأفعال الأربعة بالياء": the places where Ḥafṣ reads yāʾ (6:22 is نَحۡشُرُهُمۡ)
        ("wafi", 266, ("ويوم", "نحشرهم", "جميع", "ي", "معشر", "لجن")): ["6:128:2"],
        ("wafi", 266, ("ويوم", "نحشرهم", "كن", "لم", "يلبثو")): ["10:45:2"],
        ("wafi", 266, ("ويوم", "نحشرهم", "جميع", "ثم", "نقول")): ["34:40:2"],
        # idah 195 Yaʿqūb "بإتمام حركة الهمزة في لفظ بارئكم في الموضعين هنا [٥٤]" (OCR بَارِيكُمْ, whose
        # key keeps a yāʾ Ḥafṣ's بَارِئِكُمۡ lacks; 2026-12-01, the footnote pilot)
        ("idah", 195, ("بريكم",)): ["2:54:13", "2:54:20"],
        # wafi 235 Nāfiʿ "طائرا … في الموضعين" (Āl ʿImrān 49 and al-ʿUqūd): al-Māʾidah's row (added by hand from
        # the page, 2026-12-01) is the second word, طَيۡرَۢا 5:110:37, not ٱلطَّيۡرِ before it
        ("wafi", 235, ("طير",)): ["5:110:37"],
        # Sūrahs 7-9 (2026-12-02), each from its quote, read on the page:
        # wafi 273 "أو أمن أهل القرى" (Ḥafṣ's one word أَوَأَمِنَ), wafi 274 "وإذ أنجاكم" (Ibn ʿĀmir's word for أَنجَيۡنَٰكُم)
        ("wafi", 273, ("و", "من", "هل", "لقري")): ["7:98:1"],
        ("wafi", 274, ("وذ", "نجكم")): ["7:141:2"],
        # idah 217 (al-Baqarah's chapter) "وزادكم في الخلق بصطة في الأعراف [٦٩]": the OCR's بضطة
        ("idah", 217, ("في", "لخلق", "بضطة")): ["7:69:22"],
        # idah 264 Abū Jaʿfar's أنا before a hamzah maksūrah "إن أنا إلا": the three places of the phrase
        ("idah", 264, ("ن", "ل")): ["7:188:23", "26:115:2", "46:9:21"],
        # idah 266 "(حَيِيَ)" with fn 2, al-Anfāl's one place
        ("idah", 266, ("حيي",)): ["8:42:29"],
        # (2026-12-02: batch 1's pins for wafi 257 لفتحنا, wafi 269 تذكرون, wafi 275 وتغفر لنا, wafi 279's two listed rows,
        # wafi 283 من تحتها and idah 272 والأنصار are gone: the code places each the same way since, by the row's ending, the
        # page's order, the quote's other rows and every site of a listed row; the pins above are words a row can't name)
        # Sūrahs 16-17 (batch 5, 2026-12-04), each from its quote, read on the page:
        # wafi 306 «يوم طعنكم» (the OCR's ط; the print has ظعنكم) and «من بعد مافتنوا» (the OCR joins ما فتنوا)
        ("wafi", 306, ("يوم", "طعنكم")): ["16:80:15"],
        ("wafi", 306, ("من", "بعد", "مفتنو")): ["16:110:9"],
        # wafi 308 «وسيئة في همزه اضمم وهائه وذكر» (the verse's word; Ḥafṣ سَيِّئُهُۥ 17:38)
        ("wafi", 308, ("سية",)): ["17:38:4"],
        # wafi 309 «وناء بجانبه هنا وفى فصلت», idah 296 «هنا [٨٣]، وفي فصلت» (Ḥafṣ وَنَـَٔا, whose key has no yāʾ)
        ("wafi", 309, ("وني", "بجنبه")): ["17:83:6", "41:51:6"],
        ("idah", 296, ("وني", "بجنبه")): ["17:83:6", "41:51:6"],
        # wafi 234 «لفظ يبشر … مع اللفظ الذى في سورة الكهف والذي في سورة الإسراء وهو : ويبشر المؤمنين» (17:9, 18:2; the
        # row's word is Āl ʿImrān's يبشرك); Āl ʿImrān's places stay with the row's own anchoring (the pin names no slot there)
        ("wafi", 234, ("يبشرك",)): ["17:9:8", "18:2:7"],
        # wafi 299 «أإنا» at «موضع الإسراء الأول / الثاني» (wafi 298 «الثاني والثالث في سورة الإسراء : أئذا كنا عظاماً
        # ورفاتاً أئنا في الموضعين»): 17:49 and 17:98; the row's one-letter key finds nothing alone
        ("wafi", 299, ("ن",)): ["17:49:6", "17:98:11"],
        # idah 295 Yaʿqūb «لفظ : ( أف) حيث وقع … وهو في هذه السورة [٢٣]، وفي الأنبياء [٦٧]، والأحقاف»: the three places
        ("idah", 295, ("ف",)): ["17:23:19", "21:67:1", "46:17:4"],
        }

# Farsh an uṣūl chapter states and the farsh chapters don't repeat: idah 112 (hamz mufrad), Abū
# Jaʿfar's وكأين "قرأها كابن كثير" (his tas-hīl of its hamzah is data/usul's hamz_mufrad).
EXTRA = [# idah 120-121: the imperative of السؤال after a wāw or a fāʾ, wherever it comes (examples 4:32, 12:82, 43:45, 16:43, 10:94,
         # 33:53): Khalaf the naql, Abū Jaʿfar and Yaʿqūb without it (FORMS ("idah", 120, "وسل"), the same words as wafi 245's row)
         {"sura": 4, "ayah": 32, "word": "وسل", "words": "وسل", "where": "all", "sites": None,
          "readers": ["ishaq", "idris"], "khulf": [], "reading": "بنقل حركة الهمزة إلى السين مع حذف الهمزة", "condition": None,
          "quote": "وسل مع فسل فشا", "book": "idah", "page": 120},
         {"sura": 4, "ayah": 32, "word": "وسل", "words": "وسل", "where": "all", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz", "ruways", "rawh"], "khulf": [], "reading": "بترك النقل", "condition": None,
          "quote": "على أصلهما بترك النقل", "book": "idah", "page": 121},
         {"sura": 3, "ayah": 146, "word": "وكأين", "words": "وكأين", "where": "all", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "قرأها كابن كثير", "condition": None,
          "quote": "قرأها كابن كثير", "book": "idah", "page": 112},
         # al-Raʿd's repeated istifhām 13:5 for the Durrah (batch 3, 2026-12-02): al-Īḍāḥ states it in its uṣūl (idah 92-94), its farsh of
         # al-Raʿd (idah 285) is silent, and the aṣl fill would give Abū Jaʿfar Nāfiʿ's and Yaʿqūb Abū ʿAmr's, which idah 94 departs
         # from; Khalaf «يوافق أصله» (the aṣl fill). The table's own entries: data/usul_problems.yaml hamzatayn_repeated_istifham_entries
         # 12:90 «أئنك لأنت يوسف» for Abū Jaʿfar (batch 3): idah 90 (al-Īḍāḥ's uṣūl) gives him the khabar «كابن كثير»; al-Īḍāḥ's farsh of
         # Yūsuf is silent, so the aṣl fill had given him Nāfiʿ's istifhām (al-Budūr 166 and al-Futūḥ's footnote side with idah 90)
         {"sura": 12, "ayah": 90, "word": "أئنك", "words": "أئنك", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بهمزة واحدة على الإخبار", "condition": None,
          "quote": "يعني المرموز له بالهمزة - وهو أبو جعفر - : قرأ بهمزة واحدة على", "book": "idah", "page": 90},
         {"sura": 13, "ayah": 5, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الأول", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع : الرعد", "book": "idah", "page": 94},
         {"sura": 13, "ayah": 5, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع : الرعد", "book": "idah", "page": 94},
         {"sura": 13, "ayah": 5, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع : موضع الرعد", "book": "idah", "page": 94},
         {"sura": 13, "ayah": 5, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع : موضع الرعد", "book": "idah", "page": 94},
         # the other ten pairs (idah 94; listed sūrahs, applied when each is built; PINS place them by āyah). Khalaf: his aṣl
         {"sura": 17, "ayah": 49, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الأول", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 17, "ayah": 49, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 17, "ayah": 49, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 17, "ayah": 49, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 17, "ayah": 98, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الأول", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 17, "ayah": 98, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 17, "ayah": 98, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 17, "ayah": 98, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 23, "ayah": 82, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الأول", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 23, "ayah": 82, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 23, "ayah": 82, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 23, "ayah": 82, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 27, "ayah": 67, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الأول", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 27, "ayah": 67, "word": "أئنا", "words": "أئنا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 27, "ayah": 67, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وفي النمل بالاستفهام في الموضعين معا", "book": "idah", "page": 94},
         {"sura": 27, "ayah": 67, "word": "أئنا", "words": "أئنا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "وفي النمل بالاستفهام في الموضعين معا", "book": "idah", "page": 94},
         {"sura": 29, "ayah": 28, "word": "إنكم", "words": "إنكم", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الأول", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 29, "ayah": 29, "word": "أئنكم", "words": "أئنكم", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 29, "ayah": 28, "word": "إنكم", "words": "إنكم", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالإخبار في الأول", "condition": None,
          "quote": "وقرأ في العنكبوت بالإخبار في الأول", "book": "idah", "page": 94},
         {"sura": 29, "ayah": 29, "word": "أئنكم", "words": "أئنكم", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "وقرأ في العنكبوت بالإخبار في الأول", "book": "idah", "page": 94},
         {"sura": 32, "ayah": 10, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الأول", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 32, "ayah": 10, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 32, "ayah": 10, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 32, "ayah": 10, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 37, "ayah": 16, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ بالعكس - أي : الاستفهام في الأول والإخبار في الثاني – في", "book": "idah", "page": 94},
         {"sura": 37, "ayah": 16, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ بالعكس - أي : الاستفهام في الأول والإخبار في الثاني – في", "book": "idah", "page": 94},
         {"sura": 37, "ayah": 16, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 37, "ayah": 16, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 37, "ayah": 53, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الأول", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 37, "ayah": 53, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 37, "ayah": 53, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 37, "ayah": 53, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 56, "ayah": 47, "word": "أئذا", "words": "أئذا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ بالعكس - أي : الاستفهام في الأول والإخبار في الثاني – في", "book": "idah", "page": 94},
         {"sura": 56, "ayah": 47, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ بالعكس - أي : الاستفهام في الأول والإخبار في الثاني – في", "book": "idah", "page": 94},
         {"sura": 56, "ayah": 47, "word": "أئذا", "words": "أئذا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 56, "ayah": 47, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 79, "ayah": 10, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالإخبار في الأول", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 79, "ayah": 11, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالاستفهام في الثاني", "condition": None,
          "quote": "أن أبا جعفر : يقرأ بالإخبار في الأول والاستفهام في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 79, "ayah": 10, "word": "أإنا", "words": "أإنا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالاستفهام في الأول", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         {"sura": 79, "ayah": 11, "word": "أإذا", "words": "أإذا", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بالإخبار في الثاني", "condition": None,
          "quote": "وقرأ يعقوب : بالاستفهام في الأول والإخبار في الثاني في تسعة مواضع", "book": "idah", "page": 94},
         # ها أنتم, from the Durrah's uṣūl chapter (2026-11-28; it was the aṣl fill's asl_differs at 3:66 /
         # 3:119: Abū Jaʿfar's aṣl Nāfiʿ is split there, and Yaʿqūb leaves his aṣl Abū ʿAmr):
         # idah 113, Abū Jaʿfar's fifth word "هأنتم … فيقرؤها بالتسهيل مع إثبات الألف قبلها"
         {"sura": 3, "ayah": 66, "word": "هأنتم", "words": "هأنتم", "where": "all", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بالتسهيل مع إثبات الألف",
          "condition": None, "quote": "فيقرؤها بالتسهيل مع اثبات الالف قبلها", "book": "idah", "page": 113},
         # idah 114 "أمر بتحقيق همزتي التي وهأنتم حيث وقعتا ليعقوب … وإثبات الألف بعد الهاء في هأنتم.
         # ويخالف يعقوب أصله في الكلمتين معا"
         {"sura": 3, "ayah": 66, "word": "هأنتم", "words": "هأنتم", "where": "all", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بتحقيق الهمزة وإثبات الألف",
          "condition": None, "quote": "امر بتحقيق همزتي التي وهانتم حيث وقعتا ليعقوب", "book": "idah", "page": 114},
         # idah 153 (the hāʾ al-sakt chapter): Yaʿqūb drops the hāʾ in waṣl in four words, two in 1-6: لم يتسنه
         # (al-Baqarah 259) and اقتده (al-Anʿām 90); fn 3: Khalaf the same by agreement, Abū Jaʿfar on his aṣl.
         # data/usul/waqf_rasm.yaml has his stop (ha_sakt_waqf_only); the farsh tables had given him his aṣl's
         # hāʾ in waṣl (2026-12-01, the footnote pilot)
         *({"sura": su, "ayah": ay, "word": w, "words": w, "where": "here", "sites": None,
            "readers": ["ruways", "rawh"], "khulf": [], "reading": "بحذف الهاء وصلا", "condition": None,
            "quote": "يحذف هاء السكت وصلا", "book": "idah", "page": 153}
           for su, ay, w in ((2, 259, "يتسنه"), (6, 90, "اقتده"))),
         # idah 154 "وقيد بالوصل لأنه يثبت الهاء في الوقف": at 6:90, where wafi 262 states the stop for all
         {"sura": 6, "ayah": 90, "word": "اقتده", "words": "اقتده", "where": "here", "sites": None,
          "readers": ["ruways", "rawh"], "khulf": [], "reading": "بإثبات الهاء وإسكانها وقفا", "condition": None,
          "quote": "يثبت الهاء في الوقف", "book": "idah", "page": 154},
         # idah 115: Abū Jaʿfar reads the النبيء family with the hamzah turned into a yāʾ (and merged); al-Budūr gives the
         # indefinite words the same (Nāfiʿ alone with the hamz, "والباقون" the yāʾ: budur 36 at 2:91, 71 at 3:146, 109 at 6:112,
         # 120 at 7:94). The books' table had given him his aṣl Nāfiʿ's hamz there (2026-12-02, the al-Budūr stage)
         *({"sura": su, "ayah": ay, "word": w, "words": w, "where": "here", "sites": None,
            "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "بإبدال الهمزة ياء مع الإدغام", "condition": None,
            "quote": "وذلك لأبي جعفر", "book": "idah", "page": 115}
           # (round 2: 2:247, 2:248, 3:39, which wafi 204's row reaches since its FORMS, and gave him his aṣl's hamz)
           for su, ay, w in ((2, 91, "أنبياء"), (3, 146, "نبي"), (6, 112, "نبي"), (7, 94, "نبي"),
                             (2, 247, "نبيهم"), (2, 248, "نبيهم"), (3, 39, "ونبيا"), (5, 20, "أنبياء"))),
         # wafi 50 Qunbul's sīn and Khalaf's ishmām in سراط "حيث وقع … منكراً … أم معرفا"; idah 53 Ruways's sīn, the other Durrah
         # readers' ṣād: صِرَٰطِي 6:153, the one form with a pronoun in 1-9, which the rows' words miss (round 2; a FORMS for the
         # rows split them from wafi 51's and gave Qunbul a ṣād wajh elsewhere)
         *({"sura": 6, "ayah": 153, "word": "صراطي", "words": "صراطي", "where": "here", "sites": None, "readers": rs, "khulf": [],
            "reading": rd, "condition": None, "quote": q, "book": b, "page": pg}
           for rs, rd, q, b, pg in ((["qunbul"], "بالسين", "ل قنبلا … حيث وقع", "wafi", 50),
                                    (["khalaf_an_hamzah"], "بإشمام الصاد صوت الزاي", "والصاد زايا اشممها لدى خلف", "wafi", 50),
                                    (["ruways"], "بالسين كقنبل", "الصراط", "idah", 53),
                                    (["ibn_wardan", "ibn_jammaz", "rawh", "ishaq", "idris"], "بالصاد الخالصة", "الصراط", "idah", 53))),
         # (2026-12-02: batch 1's two rows for a later sūrah, wafi 203's تُغۡفَرۡ at 7:161 and wafi 240's يُمَيِّزَ at 8:37, are
         # gone: `site_rows` places a listed row in every sūrah its sites name)
         ]


# --- where a listed row's places are (2026-12-02) ----------------------------------------------------------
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


def _sura_of(tok: str) -> int | None:
    """The sūrah a token of a site names (الأنفال، بالأنفال، والطلاق، وق، يس), else None."""
    from mushaf_data.occurrences import skel

    from .anchor import _names
    ar = {**_names()[1], **SURA_ALIAS}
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

    from mushaf_data.spine import words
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
    from mushaf_data.spine import words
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
                from mushaf_data.spine import words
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
# what a farsh reading must speak of for an uṣūl table to hold it (as farsh_class.TOPIC)
# hamz_mufrad also takes a reading about the zāy before the hamzah: Abū Jaʿfar's جزءا (idah 110: the hamzah
# dropped, the zāy doubled) decides the zāy that al-Wāfī's ضم / إسكان الزاي speak of (2:260, wafi 223)
USUL_TOPIC = {"ha_mim_jam": "الهاء|الميم", "hamz_mufrad": "همز|الزاي", "ya_idafa": "الياء|ياء", "ya_zaida": "الياء|ياء"}


@lru_cache(maxsize=1)
def _usul_entries() -> list[dict]:
    """data/usul's cases and listed entries for the tables in USUL_TOPIC: [{table, case, keys,
    cites, ruwat}]. A case's keys are the words in its name's brackets (عليهم، إليهم، لديهم)."""
    import yaml
    from mushaf_data import yamlio

    from mushaf_data.paths import DATA
    out = []
    for t in USUL_TOPIC:
        tab = yamlio.safe_load((DATA / "usul" / f"{t}.yaml").read_text(encoding="utf-8"))
        for c in tab.get("cases") or []:
            name = str(c.get("case", ""))
            ex = " ".join(re.findall(r"\(([^)]*)\)", name))
            ru = c.get("ruwat") or {}
            cites = {x for v in ru.values() for x in (v or {}).get("cite") or []} | set(c.get("cite") or [])
            out.append({"table": t, "case": name, "keys": {_flat(_key(w)) for w in ARABIC.findall(ex)} - {""},
                        "cites": cites, "ruwat": set(ru), "listed": False})
        for x in tab.get("listed") or []:
            ws = [w for v in x.get("words") or [] for w in ARABIC.findall(str(v))]
            out.append({"table": t, "case": str(x.get("case", "")), "keys": {_flat(_key(w)) for w in ws} - {""},
                        "cites": set(x.get("cite") or []), "ruwat": set(x.get("ruwat") or {}), "listed": True,
                        "places": set(x.get("places") or x.get("candidates") or [])})
    return out


def usul_row(r: dict) -> str | None:
    """"table: case" when an uṣūl table holds the row: a case or listed entry of data/usul cites the
    row's own page and names its word (عليهم، إليهم، لديهم: wafi 51 states hāʾ al-jamʿ in
    al-Fātiḥah's chapter, and ha_mim_jam cites it). Such words take no farsh entry."""
    cite, k = f"{r.get('book')} {r.get('page')}", _flat(_key(str(r["words"])))
    for e in _usul_entries():
        if cite in e["cites"] and k in e["keys"] and re.search(USUL_TOPIC[e["table"]], r["reading"]):
            return f"{e['table']}: {e['case']}"
    return None


def usul_covers(slot: str, hafs: str, rawi: str, reading: str) -> str | None:
    """"table: case" when a listed entry of data/usul gives this rāwī's reading of the word on the
    matter the farsh reading speaks of (Abū Jaʿfar's النبيء family: hamz_mufrad, idah 115). An
    entry covers its stored places only (pipeline.anchor; a flagged entry its candidates): يكذبون
    is a yāʾ zāʾidah in al-Qaṣaṣ, not at 2:10."""
    from .farsh_class import END  # how a yāʾ word ends: the anchored places match any form
    for e in _usul_entries():
        if e["table"] in END and not re.search(END[e["table"]], hafs):
            continue
        if e["listed"] and rawi in e["ruwat"] and re.search(USUL_TOPIC[e["table"]], reading) and \
                slot in e["places"]:  # stored slots (pipeline.anchor); a flagged entry: its candidates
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
    from .farsh_class import CHAPTERS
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
    from mushaf_data.paths import DATA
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


def combine(sura: int, wafi_pages: list[int] | None = None, idah_pages: list[int] | None = None
            ) -> tuple[list[dict], list[dict]]:
    """Places of the sūrah: al-Wāfī's 14 and al-Īḍāḥ's 6, each Durrah rāwī the Durrah doesn't name
    at a place reading as his aṣl (idah 226: وكل من لم يذكر في هذه التراجم فهو موافق لأصله).
    Rows come from every extracted page (default): this sūrah's rows wherever the book gives them,
    and the rows any chapter gives "wherever it occurs" (`where: all`), at the words of this
    sūrah that no row of its own speaks of (`recurs`). Returns (places, problems)."""
    from collections import defaultdict

    from mushaf_data.spine import words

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
    # it and the engine's imālah takes it (data/usul has no رأى yet: a gap, STATUS)
    every = [r for r in every if not (r.get("book") == "wafi" and r.get("page") in (259, 260, 261)
                                      and _key(str(r["word"])) == "ري")]
    # so is the imālah of التوراة (wafi 230 "أمالوا الألف من لفظ التوراة حيث وقع"; data/usul/imala.yaml has
    # only the Durrah's, idah 142, unanchored): no farsh entry, reported (a gap, STATUS)
    imala_words = [r for r in every if r.get("book") == "wafi" and r.get("page") == 230 and _key(str(r["word"])) == "لتورة"]
    if imala_words and any(r["sura"] == sura for r in imala_words):
        problems.append({"imala_word": "التوراة", "rows": len(imala_words), "cite": "wafi 230",
                         "note": "imālah, not farsh; data/usul/imala.yaml lacks the fourteen's"})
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
        if missing:  # unstated: as Ḥafṣ (Eisa 2026-11-26), with Ḥafṣ's option when he is named
            o = next((o for o in opts if "hafs" in o["readers"]), None)
            if o:
                o["readers"] = sorted(set(o["readers"]) | set(missing), key=RUWAT.index)
                o["implied"] = missing
            else:
                opts.append({"readers": missing, "khulf": [], "reading": "كحفص (غير مذكورين)", "cite": opts[0]["cite"],
                             "from": "implied", "base": True})
        for o in opts:
            if "hafs" in o["readers"]:
                o["base"] = True
        place = {"place": list(key), "words": " ".join(h[w] for w in key[:6]), "where": rs[0]["where"], "options": opts}
        if by_usul:  # as Ḥafṣ in this table; the uṣūl table gives his reading
            place["usul"] = {d: u for d, u in sorted(by_usul.items(), key=lambda kv: RUWAT.index(kv[0]))}
        places.append(place)
    for u in sorted(set(held.values())):
        rs = [r for r in every_all if held.get(id(r)) == u and (r["sura"] == sura or r["where"] == "all")]
        problems.append({"usul_word": sorted({r["words"] for r in rs}), "table": u,
                         "cite": sorted({f"{r['book']} {r['page']}" for r in rs})})
    return places, problems


def compare(sura: int) -> dict:
    """(place word, rāwī) pairs the two farsh tables say differ from Ḥafṣ: the books' (data/farsh_books)
    against al-Budūr's (data/farsh, its uṣūl places left out). Stops are left out of both."""
    import yaml
    from collections import defaultdict

    from checks.farsh import waqf_only
    from mushaf_data.paths import DATA

    def differ(path: Path, skip_rule: bool) -> set:
        out = set()
        if not path.exists():
            return out
        for e in yamlio.safe_load(path.read_text(encoding="utf-8")) or []:
            if skip_rule and (e.get("class") or {}).get("kind") == "rule":
                continue
            for o in e["options"]:
                if o.get("base") or "hafs" in o["readers"] or waqf_only(o):
                    continue
                out |= {(w, r) for w in e["place"] for r in o["readers"]}
        return out

    a = differ(DATA / "farsh" / f"{sura:03d}.yaml", True)
    b = differ(DATA / "farsh_books" / f"{sura:03d}.yaml", False)
    by = defaultdict(list)
    for w, r in a - b:
        by[("budur only", w)].append(r)
    for w, r in b - a:
        by[("books only", w)].append(r)
    return {"both": len(a & b), "budur_only": len(a - b), "books_only": len(b - a), "by": dict(by)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["validate", "combine", "compare"])
    ap.add_argument("dir_or_sura")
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
    import yaml

    from mushaf_data.paths import DATA
    sura = int(a.dir_or_sura)
    if a.cmd == "compare":
        from mushaf_data.spine import words
        c = compare(sura)
        print(f"surah {sura}: {c['both']} (place, rāwī) pairs in both tables, {c['budur_only']} only al-Budūr's, "
              f"{c['books_only']} only the books'")
        for (k, w), rs in sorted(c["by"].items(), key=lambda x: tuple(map(int, x[0][1].split(":")))):
            print(f"  {k:10} {w:10} {words()[w]}  {','.join(sorted(rs))}")
        return
    places, problems = combine(sura, parse_pages(a.wafi) if a.wafi else None, parse_pages(a.idah) if a.idah else None)
    a.wafi, a.idah = a.wafi or "all extracted pages", a.idah or "all extracted pages"
    d = DATA / "farsh_books"
    d.mkdir(exist_ok=True)
    (d / f"{sura:03d}.yaml").write_text(
        f"# Farsh of surah {sura} from al-Wāfī ({a.wafi}) and al-Īḍāḥ ({a.idah}): pipeline/farsh_books.py\n"
        + yaml.safe_dump(places, allow_unicode=True, sort_keys=False, width=200, default_flow_style=None), encoding="utf-8")
    print(f"{len(places)} places, {len(problems)} problems")
    for p in problems:
        print("  ", p)


if __name__ == "__main__":
    main()
