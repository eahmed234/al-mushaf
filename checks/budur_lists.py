"""al-Budūr's per-rubʿ "المدغم" lists tied to the spine's rubʿs: the library `checks.budur_lookup` finds a rubʿ's pages with.

How al-Budūr writes the lists (read on budur pp. 5, 11, 26, 31, 33-39, 53, 71-79, 144-149, 200-201):

- Each rubʿ's notes end with "الممال" and then "المدغم", in two parts: "(الصغير)" with who merges each word, then
  "(الكبير)" (the heading OCR'd as "الكبير )", "«الكبير ،", "و الكبير"…) with the places only: "the kabīr is
  al-Sūsī's, so I don't say who" (p. 5, p. 26 "الأولى"). Another reader who agrees is named after the list or
  inside it ("وقد وافق …", "وقد أدغم رويس …"; pp. 26, 204).
- A place is written as its two words (the first ends in the merged letter, the second starts with the letter it merges
  into: "قال ربك", "حيث شئتما"), one word when it is inside a word ("خلقكم", "يرزقكم"), separated by "،" or "." (the OCR
  mixes them; a comma is sometimes lost, so a run of words can be two places). "معا" after a place: its two places.
- The list ends where the farsh notes start again: a word followed by "»" or ")" and "قرأ …", or a note ("واعلم",
  "تنبيه", "وهنا فوائد").

`lists()` reads each list, `rubs()` cuts the spine at its ۞ signs, `align` ties the one to the other. The book's text is
parsed at run time and never written into the repo.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from functools import lru_cache

from mushaf_core.paths import SPINE
from mushaf_core.spine import words
from mushaf_model.text import skel
from tools import book

HEAD = re.compile("المد[غع]م")
KABIR = re.compile("ال[كك]بي?ر")
SAGHIR = re.compile("ال[صض]غير")
PREFIX = "وفبلك"

WORD = re.compile("[ء-يٱً-ْٰ]+")
# where a list stops: a note or the "not merged" sentence (anywhere), a farsh item (قرأ; on a later line its quote marks too),
# the next page's marker. A note that another reader agrees (وقد أدغم رويس …، وقد وافقه …) is taken out, the list goes on.
NOTE = (r"(?:ولا\s*)?[إا]د[غع]ام\s*(?:في|فى)|ولا\s*[إا]?د[غع]ام|ولا\s*[إا]خفاء|ولا\s*يخفى|لا\s*يجوز|واعلم|وهنا|تنبيه|فائدة|"
        r"فوائد|والله\s*(?:تعالى\s*)?أعلم|وليس\s*في\s*القرآن")
FARSH = r"[«»()]|قرأ|⟦"
AGREES = re.compile(r"و?(?:قد\s*)?(?:أدغم|وافق[هـ]?)\s*(?:رويس|ه)(?:[^،.]*?(?:عنه|خلاف)|[^،.]*)")
NOT_MERGED = re.compile(r"ولا\s*(?:[إا]?د[غع]ام|[إا]خفاء)\s*(?:في|فى)\s*([^.]*)")
REASON = re.compile(r"\s(?:ل|ال)(?:وجود|سكون|استثناء|لتشديد|تشديد|لجزم|جزم|أن|ان|كون|فقد|وقوع|لتنوين|تنوين|كونه|فتح|ضم|كسر)\S*")
FILLER = {"معا", "معاً", "و"}
KHULF = re.compile(r"(?:على|علي)\s*[أا]حد\s*الوجهين(?:\s*والآ?خر\s*الإ?ظهار)?|بالوجهين(?:\s*الإ?ظهار\s*والإ?دغام)?")


# --- the book ------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def text() -> str:
    """al-Budūr from p. 15 (al-Fātiḥah) as one text, each page opened by ⟦n⟧."""
    return "".join(f"\n⟦{n}⟧\n{t}" for n, t in enumerate(book.pages("budur")) if n >= 15)


def _page(pos: int) -> int:
    return int(re.findall(r"⟦(\d+)⟧", text()[:pos])[-1])


def _segment(t: str) -> str:
    """The kabīr list: the heading's line up to a note or a farsh item (the OCR scatters « » ( ) through the list itself,
    in the middle of a phrase), then each following line with no farsh mark, up to a note (a page break
    and its number, and stray marks, are passed over)."""
    out = []
    for k, line in enumerate(t.split("\n")[:8]):
        line = AGREES.sub(" ، ", line)
        if k and re.fullmatch(r"\s*(?:⟦\d+⟧|[٠-٩۰-۹\d]+|[\W_]*|\w)\s*", line):
            continue  # a page marker, a page number, stray marks
        note = re.search(NOTE, line)
        farsh = re.search(r"قرأ" if k == 0 else FARSH, line)
        if farsh and (not note or farsh.start() < note.start()):
            if k == 0:  # the farsh's word stands before قرأ: back to the last separator
                cut = max(line.rfind(c, 0, farsh.start()) for c in "،.,")
                out.append(line[: max(cut, 0)])
            break
        if note:
            out.append(line[: note.start()])
            break
        if k and len(WORD.findall(line)) > 12:
            break  # prose
        out.append(line)
    return " ".join(out)


@lru_cache(maxsize=1)
def lists() -> list[dict]:
    """Every "المدغم" section: page, the kabīr list's places (each: its words, how many places, khulf),
    the places it says are not merged, and the section's words (for tying it to its rubʿ)."""
    t = text()
    heads = [m for m in HEAD.finditer(t) if re.search(SAGHIR.pattern + "|" + KABIR.pattern, t[m.end(): m.end() + 120])]
    out = []
    for n, m in enumerate(heads):
        end = heads[n + 1].start() if n + 1 < len(heads) else len(t)
        block = t[m.end(): min(end, m.end() + 2500)]
        k = KABIR.search(block)
        seg = ""
        if k and k.start() < 1500:
            seg = _segment(re.sub(r"^[\s)»«(.،:,؛]+", "", block[k.end():]))
        places = []
        seg = re.sub(r"(\S)(معاً?)(?=\s|$|[،.])", r"\1 \2", seg)  # "يعلم مامعا": معا joined to its place
        for raw in re.split("[،,.؛:]", seg):
            khulf = bool(KHULF.search(raw))
            toks = WORD.findall(KHULF.sub(" ", raw))
            n_places = 2 if any(x in ("معا", "معاً") for x in toks) else 1
            ws = [x for x in toks if x not in FILLER and len(skel(x)) >= 1]
            if ws:
                places.append({"words": ws, "n": n_places, "khulf": khulf, "raw": raw.strip()})
        nots = []
        for nm in NOT_MERGED.finditer(block[:1500]):
            body = nm.group(1)
            r = REASON.search(" " + body)
            body = body[: max(0, r.start() - 1)] if r else body
            for part in re.split("،|ولا\\s*(?:في|فى)|,", body):
                ws = [x for x in WORD.findall(re.sub(r"^\s*(?:في|فى)\s", " ", part)) if x not in FILLER]
                if ws:
                    nots.append(ws)
        out.append({"page": _page(m.start()), "kabir": bool(k and k.start() < 1500), "places": places, "not": nots,
                    # the rubʿ's own words: its notes just before the heading (after the list the next rubʿ's notes begin)
                    "tokens": sorted({skel(x) for x in WORD.findall(t[max(0, m.start() - 900): m.start()]) if len(skel(x)) >= 3})})
    return out


# --- the Ḥafṣ text: rubʿs and matching -----------------------------------------------------------

@lru_cache(maxsize=1)
def rubs() -> list[list[str]]:
    """Word ids in order, cut at each ۞ of the spine. The spine has fewer ۞ than the
    book has rubʿs, so one span may hold two of the book's lists."""
    starts = set()  # (al-Fātiḥah is in the first rubʿ: the book's first list, p. 26, has الرحيم ملك and فيه هدى)
    for line in SPINE.open():
        it = json.loads(line)
        if it["kind"] == "hizb":
            s, a, _ = it["id"].split(":")
            starts.add(f"{s}:{a}:1")
    out, cur = [], []
    for w in words():
        if cur and w in starts:
            out.append(cur)
            cur = []
        cur.append(w)
    return out + [cur]


_MARK = "[\u064b-\u0652\u0653\u0656-\u065e\u08f0-\u08f2]*"


def _spelled(w: str) -> str:
    """The Ḥafṣ word in the book's spelling where the rasm differs: ءَا is آ (ءَالَ = آل), a wāw or alif maqṣūrah with a dagger
    alif inside the word is an alif (ٱلصَّلَوٰةَ = الصلاة), the small yāʾ is a yāʾ (إِبۡرَٰهِـۧمَ). Used only here, where a place
    must be two adjacent words of one rubʿ (as a skeleton for the whole Qurʾān it over-matches)."""
    w = re.sub("ء" + _MARK + "ا", "آ", w)
    w = re.sub("[وى]" + _MARK + "\u0670(?=" + _MARK + "[^\u064b-\u0670\u06d6-\u06ed])", "ا", w)
    return w.replace("\u06e7", "ي")


@lru_cache(maxsize=None)
def _wskels(w: str) -> frozenset:
    return frozenset({skel(w), skel(_spelled(w))} | hafs_skels(w) | hafs_skels(_spelled(w)))


@lru_cache(maxsize=None)
def _akeys(w: str) -> frozenset:
    """The alif keys of a Ḥafṣ word, its dagger alifs read as alifs and as nothing (the book writes خالق، كاذبا but ذلك، هذا، ملك)."""
    forms = {w, _TATWEEL_HAMZA.sub("ء", w), _spelled(w)}
    return frozenset({akey(x) for x in forms} | {akey(x.replace("\u0670", "")) for x in forms})


@lru_cache(maxsize=None)
def _tok_keys(tok: str) -> tuple[str, str]:
    """A book word's skeleton and alif key (pure functions of the word; find_all asks for them once per candidate place)."""
    return skel(tok), akey(tok)


@lru_cache(maxsize=1 << 20)  # pure in the two words, which find_all and align ask again and again
def _same(tok: str, hafs_word: str) -> bool:
    """The book's word is the Ḥafṣ word (the skeleton, a prefix allowed); a word of three letters or fewer must also
    have the alif key (قال is not قُل, له not ٱللَّه, فيه not فِيهَا)."""
    t, a = _tok_keys(tok)
    if not t or not any(same(t, k) for k in _wskels(hafs_word)):
        return False
    if len(t) > 3:
        return True
    return any(_short_same(a, k) or _short_same(a.rstrip("يى"), k.rstrip("يى")) for k in _akeys(hafs_word))


@lru_cache(maxsize=1)
def _index():
    """skeleton (also without the prefixes و ف ب ل ك and a final yāʾ, as `same` allows) → positions in the word order."""
    h = words()
    order = list(h)
    by = defaultdict(set)
    for i, w in enumerate(order):
        for k in _wskels(h[w]):
            for v in {k, k[1:] if len(k) > 2 and k[0] in "وفبلك" else k, k[2:] if len(k) > 3 and k[0] in "وفبلك" and k[1] in "وفبلك" else k}:
                by[v].add(i)
                by[v.rstrip("ي")].add(i)
    return order, by


@lru_cache(maxsize=None)
def find_all(ws: tuple[str, ...]) -> tuple[tuple[str, ...], ...]:
    """Every run of Ḥafṣ words the book's words match, the whole Qurʾān (prefixes و ف ب ل ك allowed on the Ḥafṣ word)."""
    order, by = _index()
    h = words()
    t0 = skel(ws[0])
    cand = by.get(t0, set()) | by.get(t0.rstrip("ي"), set())
    n = len(ws)
    return tuple(tuple(order[i: i + n]) for i in sorted(cand)
                 if i + n <= len(order) and all(_same(ws[j], h[order[i + j]]) for j in range(n)))


# --- the skeleton a book word is matched by (from the first anchoring of the listed words) -----------------------

_TATWEEL_HAMZA = re.compile("\u0640[\u064b-\u0652\u0656-\u065e\u0670\u08f0-\u08f2]*\u0654")


def hafs_skels(w: str) -> set[str]:
    """The skeletons a book may write a Ḥafṣ word with, beside skel(w): a hamzah on a tatweel (شَيۡـًٔا، تَسۡـَٔلۡنِ) is dropped by
    skel, as a hamzah on an alif is (the book's مآرب، تسألن), but the book writes it on a yāʾ or a wāw too (شيئا، مسئولا), which skel
    keeps. (Other rasm differences, ٱلصَّلَوٰةَ against الصلاة or ءَالَ against آل, are not taken: as a skeleton they over-match,
    فَأَلۡقَىٰهَا = فألقه, وَوَقَىٰهُمۡ = وقهم; they are left to the callers' own checks.)"""
    return {skel(_TATWEEL_HAMZA.sub("ء", w))}


def _prefixed(book: str, hafs: str) -> bool:
    return book == hafs or (hafs[:1] in PREFIX and hafs[1:] == book) or (len(hafs) > 2 and all(c in PREFIX for c in hafs[:2]) and hafs[2:] == book)


@lru_cache(maxsize=1 << 20)
def same(book: str, hafs: str) -> bool:
    """Equal skeletons, the Ḥafṣ word perhaps with a prefix; a final yāʾ in one and not the other is allowed
    (the Ḥafṣ text drops the yāʾāt al-zawāʾid the book writes: آتاني / ءَاتَىٰنِ)."""
    return any(_prefixed(b, f) for b in {book, book.rstrip("ي")} for f in {hafs, hafs.rstrip("ي")} if b and f)


def akey(w: str) -> str:
    """A key that keeps what a short skeleton loses: alifs (the dagger alif as one), the seat of an
    initial hamzah (إ ≠ أ), and ى ≠ ي. For words of three letters or fewer, where the skeleton alone
    matched hundreds of words (آلآن = لن, وال = ولا, أنى = أني, أنت in كنت)."""
    w = w.replace("\u0649\u0670", "\u0649").replace("\u0670", "ا").replace("ٱ", "ا").replace("آ", "ءا")
    w = re.sub("[\u064b-\u065f\u06d6-\u06ed\u0640]", "", w)
    m = re.match("([وف]?)(.*)", w)
    pre, rest = m.group(1), m.group(2)
    rest = re.sub("^[ءأ]", "أ", rest)
    rest = rest[:1] + re.sub("[أإؤئء]", "ء", rest[1:])
    return re.sub("[^\u0621-\u064a]", "", pre + rest)


def _short_same(book: str, hafs: str) -> bool:
    """Short words: the alif key equal, the Ḥafṣ word perhaps with a wāw or fāʾ (no other prefix)."""
    return book == hafs or (hafs[:1] in "وف" and hafs[1:] == book)


def align(L: list[dict], R: list[list[str]]) -> dict[int, int]:
    """List j → rubʿ span i, in order: a list scores on a span by its places found there (3 each) and its words
    among the span's (1 each); a span may take several lists (the spine lacks some ۞), a list or a span may
    be left out."""
    h = words()
    rsk = [{k for w in r for k in _wskels(h[w]) if len(k) >= 3} for r in R]
    rub_of = {w: i for i, r in enumerate(R) for w in r}
    S = []
    for lst in L:
        toks = set(lst["tokens"])
        row = [len(toks & rsk[i]) for i in range(len(R))]
        for p in lst["places"]:
            if len(p["words"]) >= 2:
                for i in {rub_of[run[0]] for run in find_all(tuple(p["words"]))}:
                    row[i] += 3
        S.append(row)
    nL, nR = len(L), len(R)
    best = [[0.0] * (nR + 1) for _ in range(nL + 1)]
    move = [[0] * (nR + 1) for _ in range(nL + 1)]
    for j in range(1, nL + 1):
        for i in range(1, nR + 1):
            sc = S[j - 1][i - 1]
            opts = [(best[j - 1][i], 1), (best[j][i - 1], 2)]
            if sc >= 4:
                opts += [(best[j - 1][i - 1] + sc, 3), (best[j - 1][i] + sc, 4)]  # 4: the same span as list j - 1
            best[j][i], move[j][i] = max(opts)
    out, j, i = {}, nL, nR
    while j and i:
        mv = move[j][i]
        if mv in (3, 4):
            out[j - 1] = i - 1
            j, i = (j - 1, i - 1) if mv == 3 else (j - 1, i)
        elif mv == 1:
            j -= 1
        else:
            i -= 1
    return out
