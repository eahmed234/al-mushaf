"""al-Sūsī's idghām kabīr against al-Budūr's per-rubʿ "المدغم" lists, the whole Qurʾān.

    python3 -m checks.mudgham              counts; writes build/mudgham_check.md (misses and extras in full)
    python3 -m checks.mudgham --show 20    also prints the first lines of each list

How al-Budūr writes the lists (read on budur pp. 5, 11, 26, 31, 33-39, 53, 71-79, 144-149, 200-201):

- Each rubʿ's notes end with "الممال" (occurrences.py) and then "المدغم", in two parts: "(الصغير)" with
  who merges each word, then "(الكبير)" (the heading OCR'd as "الكبير )", "«الكبير ،", "و الكبير"…) with the
  places only: "the kabīr is al-Sūsī's, so I don't say who" (p. 5, p. 26 "الأولى"). Another reader who
  agrees is named after the list or inside it ("وقد وافق …", "وقد أدغم رويس …"; pp. 26, 204).
- A place is written as its two words (the first ends in the merged letter, the second starts with the
  letter it merges into: "قال ربك", "حيث شئتما"), one word when it is inside a word ("خلقكم", "يرزقكم"),
  separated by "،" or "." (the OCR mixes them; a comma is sometimes lost, so a run of words can be two
  places: "للغيب بما تخافون نشوزهن"). "معا" after a place: its two places in the rubʿ.
- "على أحد الوجهين" after a place: a khulf (pp. 36, 186, 200).
- "ولا إدغام في X … لـ<reason>": a place the rubʿ has that is not merged, with the stop that holds it
  (التنوين، الجزم، التشديد، تاء المخاطب، سكون ما قبل …; pp. 35, 53, 74, 75, 78, 79, 148).
- A run tied to the list with no pair the kabīr can take (wafi 53: both letters with a vowel; 39:23:33-34, 18:73:2-3,
  7:200:3-4) is a stray phrase of the notes or the cut part of a longer item whose other word the OCR garbled (6:71:32-34,
  the last word garbled): set apart (`no_pair`), not a miss. A run tied inside a longer item whose first word is garbled
  (40:3:8-12) also holds the pair across its edge (40:3:8-9). Both from the eleven of usul_problems
  idgham_kabir_list_misses, read on the page images (2026-12-05).
- The list ends where the farsh notes start again: a word followed by "»" or ")" and "قرأ …", or a
  note ("واعلم", "تنبيه", "وهنا فوائد"). A rubʿ with no "الكبير" part lists no kabīr place (or its OCR
  lost the heading: such rubʿs are counted apart).

Nothing here is a qirāʾāt rule: the engine's places come from data/usul/idgham_kabir.yaml through the API,
the list's places from the book; this only ties the two and reports where they differ. The book's text is
parsed at run time and never written into the repo (the report goes under build/, which is gitignored).
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache

from mushaf_data.api import Mushaf
from mushaf_data.occurrences import skel
from mushaf_data.paths import BUILD, SPINE
from mushaf_data.spine import words
from mushaf_data.text import clusters
from mushaf_data.usul import SMALL_WAW, SMALL_YEH, _core
from pipeline.anchor import _TATWEEL_HAMZA, _short_same, akey, hafs_skels, same
from tools import book

REPORT = BUILD / "mudgham_check.md"
MARK = "<!-- checks.mudgham: generated below this line -->"
CATS = ("idgham_kabir", "idgham_kabir_mim", "idgham_kabir_word")
MERGED = ("idgham", "ikhfa_mim")
HEAD = re.compile("المد[غع]م")
KABIR = re.compile("ال[كك]بي?ر")
SAGHIR = re.compile("ال[صض]غير")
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
    """The kabīr list: the heading's line up to a note or a farsh item (the OCR scatters « » ( ) through the list itself:
    "ليوسف فى الأرض ( نصيب برحمتنا » يوسف فدخلوا"), then each following line with no farsh mark, up to a note (a page break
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
    must be two adjacent words of one rubʿ (as a skeleton for the whole Qurʾān it over-matches: pipeline.anchor.hafs_skels)."""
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


def _same(tok: str, hafs_word: str) -> bool:
    """The book's word is the Ḥafṣ word (pipeline.anchor's skeleton, a prefix allowed); a word of three letters or fewer must also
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


def find(ws: list[str], rub: list[str]) -> list[tuple[str, ...]]:
    """The runs of find_all that start inside the rubʿ."""
    inside = set(rub)
    return [r for r in find_all(tuple(ws)) if r[0] in inside]  # (a pair may run over the ۞: العظيم ما 2:105-106)


IN_WORD = re.compile("كك|قك")  # the two letters that merge inside a word (wafi 54: مناسككم، سلككم; wafi 59: خلقكم)
_VOWEL = re.compile("[\u064e\u064f\u0650]")
_TANWIN = re.compile("[\u064b-\u064d\u08f0-\u08f2]")


def _letters(w: str) -> list[str]:
    return [c for c in clusters(w) if c and ("\u0621" <= c[0] <= "\u064a" or c[0] in ("\u0671", SMALL_WAW, SMALL_YEH))]


def _ends_moving(w: str) -> bool:
    """The word's last letter has a vowel (a ṣilah's small wāw / yāʾ passed over; a tanwīn, a sukūn, a madd letter: no)."""
    cls = _letters(w)
    while len(cls) > 1 and cls[-1][0] in (SMALL_WAW, SMALL_YEH):
        cls = cls[:-1]
    return bool(cls) and bool(_VOWEL.search(cls[-1])) and not _TANWIN.search(cls[-1])


def _starts_moving(w: str) -> bool:
    """The word's first letter is read with a vowel (not a hamzat al-waṣl, whose next letter is sākin or merged)."""
    cls = _letters(w)
    return bool(cls) and cls[0][0] != "\u0671" and bool(_VOWEL.search(cls[0]))


def can_merge(run: tuple[str, ...]) -> bool:
    """A run of two words or more holds a pair the idghām kabīr can take: two letters that meet, both with a vowel (wafi
    53). A listed run with no such pair (a sākin or madd letter first, a hamzat al-waṣl second: 39:23:33-34, 18:73:2-3,
    7:200:3-4) is a stray phrase or the cut part of a longer item, not a place. One word, or a place inside one of its
    words: True. Every place the engine merges passes (tests/test_mudgham.py)."""
    h = words()
    if len(run) < 2 or any(IN_WORD.search(skel(h[w])) for w in run):  # (a place inside one of its words: 7:50:13)
        return True
    return any(_ends_moving(h[a]) and _starts_moving(h[b]) for a, b in zip(run, run[1:]))


@lru_cache(maxsize=1)
def _position() -> dict[str, int]:
    return {w: i for i, w in enumerate(_index()[0])}


def _edges(ws: list[str], run: tuple[str, ...]) -> set[tuple[str, str]]:
    """The pairs across the run's edges that the list item also covers: where the run is tied to the middle of the
    item's words (a word before or after it garbled, as at 40:3:8), the Ḥafṣ word before the run and its first, or its
    last and the word after."""
    order, _ = _index()
    h = words()
    at = _position()
    n = len(run)
    out = set()
    for a in range(len(ws) - n + 1):
        if all(_same(ws[a + j], h[run[j]]) for j in range(n)):
            i, k = at[run[0]], at[run[-1]]
            if a > 0 and i > 0:
                out.add((order[i - 1], run[0]))
            if a + n < len(ws) and k + 1 < len(order):
                out.add((run[-1], order[k + 1]))
    return out


def tie(place: dict, rub: list[str]) -> list[tuple[str, ...]]:
    """The places of the rubʿ a listed place names: the whole run, else (a lost comma) each adjacent pair of its
    words that the rubʿ has. One word is a place inside a word (كك، قك), or two words the OCR joined (ماتبين);
    any other single word is not a place (a word of the notes around the list)."""
    ws = place["words"]
    if len(ws) == 1:
        t = skel(ws[0])
        if IN_WORD.search(t):
            return find(ws, rub)
        if len(t) < 4:
            return []
        h = words()
        return [(a, b) for a, b in zip(rub, rub[1:]) if any(same(t, x + y) for x in _wskels(h[a]) for y in _wskels(h[b]))]
    hits = find(ws, rub)
    if not hits and len(ws) == 2 and len(skel(ws[1])) >= 4:  # the second word is two words joined (العلم مالك = ٱلۡعِلۡمِ مَا لَكَ)
        h = words()
        t = skel(ws[1])
        hits = [(a, b) for a, b, c in zip(rub, rub[1:], rub[2:]) if _same(ws[0], h[a])
                and any(same(t, x + y) for x in _wskels(h[b]) for y in _wskels(h[c]))]
    if hits:
        return hits
    # a lost comma: the runs of two words or more (one, inside a word: وهم مناسككم), end to end, that cover most of the words
    # (fewest runs on a tie)
    n = len(ws)
    best = [(0, 0, [])] * (n + 1)  # best[k]: (words covered, -runs, runs) over ws[:k]
    for k in range(1, n + 1):
        cand = [best[k - 1]]
        for a in range(0, k - 1 if not IN_WORD.search(skel(ws[k - 1])) else k):
            f = find(ws[a:k], rub)
            if f:
                c, r, runs = best[a]
                cand.append((c + k - a, r - 1, runs + f))
        best[k] = max(cand, key=lambda x: (x[0], x[1]))
    return best[n][2]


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


# --- the engine -------------------------------------------------------------------------------------

def engine_places(m: Mushaf | None = None, rawi: str = "susi", surahs=range(1, 115)) -> list[dict]:
    """Every place the API merges for the rāwī (any wajh of his an idghām or the mīm's ikhfāʾ): word, next word,
    category, wujūh. Pinned to the old engine (stage 4, 2026-12-10): it reads the old engine's own `_context`, `_occs`
    and `_wujuh` (every detected occurrence with all its wujūh, whatever the default), which the model's facade does not
    give through a public call (STATUS.md, stage 5)."""
    m = m or Mushaf(farsh="books")
    out = []
    for s in surahs:
        _, ws, st, _ = m._context(rawi, str(s), False)
        for o in m._occs(rawi, ws, st):
            if o.cat not in CATS:
                continue
            wj = list(m._wujuh(rawi, o.cat, o.word))
            if set(wj) & set(MERGED):
                out.append({"word": o.word, "nxt": o.nxt, "cat": o.cat, "wujuh": wj})
    return out


def _letter(w: str, last: bool) -> str:
    cls = [c for c in (_core(c) for c in clusters(w)) if c]
    if last:
        while len(cls) > 1 and (cls[-1][0] in (SMALL_WAW, SMALL_YEH) or (cls[-1][0] == "ا" and len(cls[-1]) == 1)):
            cls = cls[:-1]
        c = cls[-1][0]
    else:
        c = cls[0][0]
    return {"ة": "ت", "ٱ": "ا"}.get(c, c)


def pair(word: str, nxt: str | None, cat: str = "") -> str:
    h = words()
    if cat == "idgham_kabir_word" or not nxt:
        return "in a word"
    return f"{_letter(h[word], True)}→{_letter(h[nxt], False)}"


# --- the comparison ---------------------------------------------------------------------------------

def compare(m: Mushaf | None = None, eng: list[dict] | None = None) -> dict:
    h = words()
    L, R = lists(), rubs()
    where = align(L, R)
    rub_of = {w: i for i, r in enumerate(R) for w in r}
    eng = engine_places(m) if eng is None else eng
    eng_by_rub = defaultdict(list)
    for e in eng:
        eng_by_rub[rub_of[e["word"]]].append(e)

    def holds(x, e):  # an engine place is a listed run's: the run holds its word (and next word, across two words), or
        run = x["run"]    # it is a pair across the run's edge that the item's other words cover (_edges)
        return (e["word"] in run and (e["cat"] == "idgham_kabir_word" or e["nxt"] in run or len(run) == 1)
                or (e["word"], e["nxt"]) in x.get("edges", ()))
    listed, untied, nots, no_pair = [], [], [], []
    rubs_listed = defaultdict(set)  # spans whose list has a kabīr part
    count_off = []
    for j, lst in enumerate(L):
        if j not in where:
            continue
        i = where[j]
        if lst["kabir"]:
            rubs_listed[i].add(lst["page"])
        neg = [run for ws in lst["not"] for run in tie({"words": ws}, R[i])]
        nots += [{"page": lst["page"], "run": run} for run in neg]
        for p in lst["places"]:
            hits = [run for run in tie(p, R[i]) if not any(set(run) <= set(x) for x in neg)]  # (the list's own "not merged")
            stray = [run for run in hits if not can_merge(run)]
            no_pair += [{"page": lst["page"], "run": run, "raw": p["raw"]} for run in stray]
            hits = [run for run in hits if can_merge(run)]
            if stray and not hits:
                continue
                untied.append((lst["page"], p["raw"]))
                continue
            whole = len(p["words"]) < 3 or find(p["words"], R[i])  # (a run cut by a lost comma counts its pieces)
            if whole and len(hits) > p["n"]:
                # more places than the list counts: the ones the engine merges, if it merges any
                pick = [run for run in hits if any(holds({"run": run}, e) for e in eng_by_rub[i])]
                count_off.append((lst["page"], p["raw"], p["n"], len(hits)))
                hits = pick[: p["n"]] or hits
            elif whole and len(hits) < p["n"]:
                count_off.append((lst["page"], p["raw"], p["n"], len(hits)))
            for run in hits:
                listed.append({"page": lst["page"], "run": run, "khulf": p["khulf"], "raw": p["raw"],
                               "edges": _edges(p["words"], run)})
    by_rub = defaultdict(list)
    for x in listed:
        by_rub[rub_of[x["run"][0]]].append(x)
    eng_in, eng_out, eng_unlisted_rub = [], [], []
    for e in eng:
        i = rub_of[e["word"]]
        hit = [x for x in by_rub[i] if holds(x, e)]
        if hit:
            eng_in.append((e, hit[0]))
        elif i in rubs_listed:
            eng_out.append(e)
        else:
            eng_unlisted_rub.append(e)
    missed = [x for x in listed if not any(holds(x, e) for e in eng if rub_of[e["word"]] == rub_of[x["run"][0]])]
    contra = [(x, e) for x in nots for e in eng if holds({"run": x["run"]}, e)]
    return {"lists": L, "where": where, "listed": listed, "untied": untied, "no_pair": no_pair, "count_off": count_off, "eng": eng,
            "eng_in": eng_in, "eng_out": eng_out, "eng_unlisted_rub": eng_unlisted_rub, "missed": missed,
            "nots": nots, "contra": contra, "rubs_listed": rubs_listed, "pages": {i: sorted(v) for i, v in rubs_listed.items()}}


def _miss_pair(x: dict) -> str:
    run = x["run"]
    if len(run) == 1:
        return "in a word"
    from mushaf_data.usul import detect
    h = words()
    for o in detect([(w, h[w]) for w in run]):
        if o.cat in CATS:
            return pair(o.word, o.nxt, o.cat)
    return pair(run[0], run[1])


def summary(r: dict) -> str:
    h = words()
    L = r["lists"]
    by = lambda xs, f: Counter(f(x) for x in xs)  # noqa: E731
    lines = [
        f"al-Budūr's \"المدغم\" sections: {len(L)}; with a kabīr part: {sum(x['kabir'] for x in L)}; tied to a rubʿ: {len(r['where'])}",
        f"rubʿ spans (the spine's ۞): {len(rubs())}; spans with a tied kabīr list: {len(r['rubs_listed'])}",
        f"listed places: {sum(len(x['places']) for j, x in enumerate(L) if j in r['where'])} in tied lists; "
        f"tied to slots: {len(r['listed'])} runs; not tied: {len(r['untied'])}; a count (معا) that differs: {len(r['count_off'])}",
        f"engine places (al-Sūsī, the whole Qurʾān): {len(r['eng'])}; in the lists: {len(r['eng_in'])}; "
        f"in a listed rubʿ but not in its list: {len(r['eng_out'])}; in a rubʿ with no tied kabīr list: {len(r['eng_unlisted_rub'])}",
        f"listed places the engine misses: {len(r['missed'])}; listed runs with no pair the kabīr can take (wafi 53; a stray "
        f"or cut item): {len(r['no_pair'])}",
        f"places the book says are not merged (ولا إدغام في …): {len(r['nots'])}; of them the engine merges: {len(r['contra'])}",
    ]
    def grp(title, c):
        return [f"{title}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda kv: -kv[1]))]
    lines += grp("engine places in the lists, by pair", by(r["eng_in"], lambda x: pair(x[0]["word"], x[0]["nxt"], x[0]["cat"])))
    lines += grp("listed places the engine misses, by pair", by(r["missed"], _miss_pair))
    lines += grp("engine places no list has, by pair", by(r["eng_out"], lambda e: pair(e["word"], e["nxt"], e["cat"])))
    return "\n".join(lines)


def write(r: dict) -> None:
    h = words()
    rub_of = {w: i for i, rr in enumerate(rubs()) for w in rr}
    pages = r["pages"]
    out = ["# al-Sūsī's idghām kabīr against al-Budūr's \"المدغم\" lists (checks.mudgham)", "",
           "Generated by `python3 -m checks.mudgham`; gitignored (it quotes the book's lists).", "", "```", summary(r), "```", ""]
    out += ["## Listed places the engine misses", "", "| slot | words | pair | khulf | page | the list's words |", "|---|---|---|---|---|---|"]
    for x in sorted(r["missed"], key=lambda x: tuple(map(int, x["run"][0].split(":")))):
        out.append(f"| {x['run'][0]} | {' '.join(h[w] for w in x['run'])} | {_miss_pair(x)} | {'yes' if x['khulf'] else ''} | {x['page']} | {x['raw']} |")
    out += ["", "## Listed runs with no pair the kabīr can take (wafi 53: both letters with a vowel; not counted as misses)", "",
            "| slot | words | page | the list's words |", "|---|---|---|---|"]
    for x in sorted(r["no_pair"], key=lambda x: tuple(map(int, x["run"][0].split(":")))):
        out.append(f"| {x['run'][0]} | {' '.join(h[w] for w in x['run'])} | {x['page']} | {x['raw']} |")
    out += ["", "## Engine places no list has (in a rubʿ whose list has a kabīr part)", "",
            "| slot | words | pair | category | wujūh | page |", "|---|---|---|---|---|---|"]
    for e in sorted(r["eng_out"], key=lambda e: tuple(map(int, e["word"].split(":")))):
        ws = h[e["word"]] + (" " + h[e["nxt"]] if e["nxt"] in h else "")
        out.append(f"| {e['word']} | {ws} | {pair(e['word'], e['nxt'], e['cat'])} | {e['cat']} | {'/'.join(e['wujuh'])} | "
                   f"{', '.join(map(str, pages.get(rub_of[e['word']], [])))} |")
    out += ["", "## The engine merges what the book says is not merged", "", "| slot | words | page |", "|---|---|---|"]
    for x, e in r["contra"]:
        out.append(f"| {e['word']} | {' '.join(h[w] for w in x['run'])} | {x['page']} |")
    out += ["", "## Listed places not tied to a slot", "", "| page | the list's words |", "|---|---|"]
    out += [f"| {p} | {raw} |" for p, raw in r["untied"]]
    out += ["", "## A count (معا) that differs from the places found", "", "| page | words | the list's count | found |", "|---|---|---|---|"]
    out += [f"| {p} | {raw} | {n} | {k} |" for p, raw, n, k in r["count_off"]]
    out += ["", "## Engine places in rubʿs with no tied kabīr list", "", "| slot | words | pair |", "|---|---|---|"]
    for e in r["eng_unlisted_rub"]:
        out.append(f"| {e['word']} | {h[e['word']]} {h.get(e['nxt'], '')} | {pair(e['word'], e['nxt'], e['cat'])} |")
    REPORT.parent.mkdir(exist_ok=True)
    head = ""
    if REPORT.exists() and MARK in (old := REPORT.read_text(encoding="utf-8")):
        head = old[: old.index(MARK)]  # a report written above the marker stays; the check's part below it is rewritten
    REPORT.write_text(head + MARK + "\n\n" + "\n".join(out) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--show", type=int, default=0, help="print the first N parsed lists")
    a = ap.parse_args()
    for x in lists()[: a.show]:
        print(x["page"], x["kabir"], [p["raw"] for p in x["places"]], "| not:", x["not"])
    r = compare()
    print(summary(r))
    write(r)
    print("→", REPORT)


if __name__ == "__main__":
    main()
