"""The two poems, data/matn/{shatibiyyah,durrah}.yaml: the text's source, edited by hand (docs/decisions.md, "The two
poems"). Two checks hold it, and need nothing but the files.

    python3 -m checks.matn                    both checks over both poems; exit 1 on a finding
    python3 -m checks.matn 'HALF' ['HALF']    the weights of a half-verse, and whether they scan

- the **count**: 1,173 verses of the Shāṭibiyyah and 241 of the Durrah, numbered 1..n without a gap, each two halves; the
  chapters start in order at verses of the poem;
- the **metre**: each half-verse scans as al-ṭawīl and no letter is left without its mark.

A half-verse is read as the ear hears it: 1 a letter with a vowel, 0 a letter without one. Al-ṭawīl is then four feet:

    faʿūlun 11010 (or faʿūlu 1101) · mafāʿīlun 1101010 (or mafāʿilun 110110, mafāʿīlu 110101) · faʿūlun · mafāʿilun 110110

(the last foot of a first half may stay whole, 1101010, where the poet rhymes it with the second). What the script leaves
open is tried both ways and nothing else is: the ṣilah of a pronoun hāʾ or a plural mīm, the alif the script leaves out of a
closed list of words, the alif of أنا, a vowel or sukūn the print did not put on a letter. So a dropped shaddah, tanwīn or
sukūn, a missing word or a word too many breaks the metre; a ḍammah in place of a kasrah does not.
"""
from __future__ import annotations

import itertools
import re
import sys

from mushaf_core import yamlio
from mushaf_core.paths import DATA

MATN = DATA / "matn"
POEMS = {"shatibiyyah": 1173, "durrah": 241}
# the half-verses out of measure in the print itself: the Durrah p. 37, al-Shāṭibiyyah p. 74
IRREGULAR = {("durrah", 194, "a"), ("shatibiyyah", 930, "a")}

FATHA, DAMMA, KASRA, SUKUN, SHADDA, DAGGER = "\u064e", "\u064f", "\u0650", "\u0652", "\u0651", "\u0670"
TANWIN = "\u064b\u064c\u064d"
VOWELS = FATHA + DAMMA + KASRA
MARKS = VOWELS + TANWIN + SUKUN + SHADDA + DAGGER
SUN = set("تثدذرزسشصضطظلن")
LETTER = re.compile(f"([\u0621-\u063a\u0641-\u064a\u0671])([{MARKS}]*)")
# words the script writes without their alif: the letter after which it is heard (bare letters, after any prefix)
HIDDEN = [("الله", 3), ("لله", 2), ("اله", 2), ("هذا", 1), ("هذه", 1), ("هذي", 1), ("هذان", 1), ("هذين", 1), ("هؤلا", 1), ("ذلك", 1), ("كذلك", 2),
          ("لكن", 1), ("اولئك", 3), ("الرحمن", 5), ("رحمن", 3), ("ههنا", 1)]
FEET = [["11010", "1101"], ["1101010", "110110", "110101"], ["11010", "1101"], ["110110"]]
FEET_WHOLE = FEET[:3] + [["110110", "1101010"]]


SAID = {"اِيتِ"}      # quoted as it is when one starts on it (al-Shāṭibiyyah 174): its hamzat waṣl is said


def spelled(s: str) -> str:
    """One spelling for what the print writes in several ways, the sound unchanged: marks in one order; the final
    alif written ى with its fatḥah on the letter before and no dagger alif over it; the final yāʾ dotted; no tatweel; and a mark
    supplied where the print leaves out one that can only be what it is (والْغَيْرُ → وَالْغَيْرُ)."""
    s = s.replace("\u0640", "").replace("ٱ", "ا").replace("ی", "ي").replace("ک", "ك")
    s = re.sub(f"[{MARKS}]+", lambda m: "".join(sorted(m.group(), key=lambda x: (x != SHADDA, x == DAGGER, x))), s)
    L = "[\u0621-\u063a\u0641-\u064a]"
    s = re.sub(f"({L})({SHADDA}?)ى([{TANWIN}])", r"\1\2\3ى", s)                                    # لِوىً → لِوًى
    s = re.sub(f"({L})({SHADDA}?){FATHA}?{DAGGER}ى(?![{VOWELS}{SHADDA}])", rf"\1\2{FATHA}ى", s)      # عَلٰى → عَلَى
    s = re.sub(f"({L})({SHADDA}?){FATHA}?ى{DAGGER}", rf"\1\2{FATHA}ى", s)                           # عَلىٰ → عَلَى
    s = re.sub(f"({KASRA})ى", r"\1ي", s)                                                             # فِى → فِي
    s = re.sub(f"ى([{SHADDA}{VOWELS}])", r"ي\1", s)
    s = re.sub(f"({L})({SHADDA}?){FATHA}?{DAGGER}ا", rf"\1\2{FATHA}ا", s)                            # هٰا → هَا
    s = s.replace("\u06e4", "\u0653").replace(DAMMA + "و" + SUKUN, DAMMA + "و").replace(KASRA + "ي" + SUKUN, KASRA + "ي")
    # a mark the print leaves out where it can only be one: the wāw a word begins with, the bāʾ before the article, the article's lām
    s = re.sub(f"(^| )و(?={L})", rf"\1و{FATHA}", s)
    s = re.sub("(^| )ب(?=ال)", rf"\1ب{KASRA}", s)
    s = re.sub(f"((?:^| )(?:[وفبك][{VOWELS}]){{0,2}}(?:ا|ل{KASRA})ل)(?=[ءأإبجحخعغفقكمهوي](?:[{VOWELS}]|{SUKUN}(?! |$)|ا))", rf"\1{SUKUN}", s)
    return " ".join(s.split())


def bare(s: str) -> str:
    return re.sub(f"[{MARKS}]", "", s).translate(str.maketrans("أإآٱؤئى", "ااااويي"))


def word_tokens(word: str, first: bool) -> list[tuple[str, ...]]:
    """What each letter of a word may weigh; "m0" is a madd letter, dropped before a hamzat waṣl; "t" a
    tanwīn's nūn, which takes a vowel there; "W" (inside a word "w") a hamzat waṣl."""
    cs = LETTER.findall(word)
    letters = bare("".join(c for c, _ in cs))
    hidden = set()
    for w, at in HIDDEN:
        i = (letters if "ؤ" not in w else "".join(c for c, _ in cs)).find(w)
        if i >= 0 and set(letters[:i]) <= set("وفبكلا") and letters[i + len(w):] in ("", "ا", "هم", "كم", "ما", "نا", "ني", "ه", "ها", "م"):
            hidden.add(i + at - 1)
    out: list[tuple[str, ...]] = []
    n = len(cs)
    if "\u0653" in word:                                                 # the names of the opening letters (يسٓ): not read here
        return [tuple("".join(x) for k in range(1, 7) for x in itertools.product("01", repeat=k))]
    for i, (c, m) in enumerate(cs):
        last = i == n - 1
        nxt = cs[i + 1] if not last else ("", "")
        prev = cs[i - 1] if i else ("", "")
        if c == "آ":
            out.append(("1m0", "m0") if nxt[0] == "ء" else ("1m0",))      # (اللَّآءِ: the maddah of an alif, no hamzah)
            continue
        if c == "ى" and not m and (DAGGER in prev[1] or prev[0] == "آ"):
            out.append(("",))                                         # the seat of the alif already heard
            continue
        if c in "اٱ" and not any(x in m for x in VOWELS + TANWIN + SHADDA):
            if DAGGER in m:
                out.append(("1m0",) if not i or SUKUN in prev[1] else ("m0", "1m0") if i == 1 and prev[0] in "وفبكل" else ("m0",))   # (as in al-Qurʾān: a hamzah and its alif)
            elif i == 0:
                out.append(("W",))
            elif any(x in prev[1] for x in TANWIN):
                out.append(("",))                                     # the seat of the tanwīn
            elif prev[0] == "و" and last and not any(x in prev[1] for x in VOWELS):
                out.append(("",))                                     # the alif after the wāw of the plural
            elif prev[0] == "ل" and (DAMMA in prev[1] or KASRA in prev[1] or not prev[1] and i >= 2 and cs[i - 2][0] == "ا"):
                out.append(("",))                                     # the hamzah of the article's word, its vowel on the lām (naql)
            elif prev[0] == "ل" and i >= 2 and cs[i - 2][0] in "اٱ" and FATHA in prev[1] and not last:
                out.append(("", "m0"))                                # the same with a fatḥah, or a true alif
            elif i <= 2 and all(p in "وفبكل" for p, _ in cs[:i]) and (SUKUN in nxt[1] or SHADDA in nxt[1] or nxt[0] == "ل"):
                out.append(("w", "m0"))                               # a hamzat waṣl after a prefix, or a true alif
            elif i == 1 and prev[0] == "م" and KASRA in prev[1] and nxt[0] == "ئ":
                out.append(("",))                                     # the alif of مِائَة
            elif letters == "انا" and last:
                out.append(("", "m0"))
            else:
                out.append(("m0",))
            continue
        if c in "ىو" and last and not m and any(x in prev[1] for x in TANWIN):   # (and the wāw of ʿAmr)
            out.append(("",))                                         # the seat of the tanwīn, as the alif is
            continue
        v = [x for x in m if x in VOWELS]
        t = [x for x in m if x in TANWIN]
        w = "0" if SHADDA in m else ""
        if w and i and prev[0] in "اوي" and not any(x in prev[1] for x in VOWELS + SUKUN):
            w = "d"                                                    # doubled after a madd letter: the metre may leave the doubling out
        if t:
            w += "1t"
        elif v:
            w += "1"
        elif SUKUN in m:
            w += "0"
        elif DAGGER in m:
            w += "" if c == "ى" else "1"
        elif SHADDA in m:
            w += "1"                                                   # a shaddah printed without its vowel
        elif c == "ل" and i and prev[0] in "اٱل" and (SHADDA in nxt[1]):
            out.append(("",))                                          # the lām of the article before a sun letter
            continue
        elif c == "و" and prev[0] == "أ" and re.match("و?ا?ل?اول(و|ي|ا[ءتي]?$|اي)", letters):
            out.append(("", "m0"))                                     # the wāw written in أولو، أولي، أولئك and not heard
            continue
        elif c in "وي" and not i:
            out.append(("1",))
            continue
        elif c in "ويى":
            out.append(("m0",) if not last or c != "ي" or prev[1] else ("m0", "1"))
            continue
        else:
            out.append(("0", "1", ""))                                 # nothing printed on it
            continue
        opts = [w]
        if DAGGER in m:
            opts = [w + "m0"] if c != "ى" else ["m0"]
        elif i in hidden and v:
            opts = [w + "m0"]
        elif last and c == "ه" and v and v[0] in DAMMA + KASRA and n > 1:
            opts = [w + "m0", w]
        elif last and c == "م" and v and v[0] == DAMMA and n > 1 and prev[0] in "هكتأ":
            opts = [w, w + "m0"]
        out.append(tuple(opts))
    return out


def _heard(o: str) -> list[str]:
    o = o.replace("m", "").replace("t", "0").replace("w", "")
    return [o.replace("d", "0"), o.replace("d", "")] if "d" in o else [o]


def tokens(half: str) -> list[tuple[str, ...]]:
    """The weights a half-verse may have, letter by letter, its words joined: before a hamzat waṣl a madd letter is not heard and
    a tanwīn's nūn takes a vowel."""
    # (a shaddah on the first letter of a word is the merging of the letter before: it adds no weight)
    ws = [re.sub(f"^(.){SHADDA}", r"\1", w) if k else w for k, w in enumerate(spelled(half).split())]
    toks: list[tuple[str, ...]] = []
    naql = set()                                                          # the articles whose lām has the hamzah's vowel
    for k, w in enumerate(ws):
        if re.match(f"ا[^الو][{VOWELS}{TANWIN}]", w) and k:              # سَاكِنٍ اخِرٍ: ā with its hamzah's vowel gone back (naql)
            toks += [("W",), ("m0",)] + word_tokens(w[1:], False)
            continue
        if re.match(f"ا[{VOWELS}]", w) and k and w not in SAID:                               # an alif with no hamzah on it: its vowel goes back (naql)
            w = "ا" + w[2:]
        m = re.match(f"([وفبكل][{VOWELS}])?ال({SUKUN}ا[{VOWELS}]|[{VOWELS}]ا)", w)
        if m:                                                             # الْاُولى, الُاولى: the lām takes the hamzah's vowel, or it is said
            if not m.group(1):
                naql.add(len(toks))
            t = word_tokens(w, k == 0)
            if SUKUN in m.group(2):
                at = 2 if m.group(1) else 1
                t[at], t[at + 1] = ("01", "1"), ("",)
            toks += t
            continue
        t = word_tokens(w, k == 0)
        m = re.match(f"([وفبكل][{VOWELS}])?(?:ا|(?<=لِ))ل{SUKUN}(آ|ا{DAGGER}|[أإ][{VOWELS}])", w)
        if m:                                                             # بِالْإِثْبَاتِ: the poets' naql, where the print writes the hamzah all the same
            at = len(LETTER.findall(w[:m.start(2)])) - 1
            t[at], t[at + 1] = tuple(x + y for x in ("0", "") for y in t[at + 1]), ("",)
        toks += t
    for i, t in enumerate(toks):
        if t != ("W",):
            continue
        if i == 0:
            toks[0] = ("1",)
            continue
        toks[i] = ("",)
        for j in range(i - 1, -1, -1):
            old = toks[j]
            toks[j] = tuple(o[:-2] if o.endswith("m0") else o[:-1] + "1" if o.endswith("t") else o for o in old)
            if i in naql:
                toks[j] += old                                            # the lām has a vowel: the word before may stay as it is
            if any(old):
                break
    return [tuple({x for o in t for x in _heard(o)}) for t in toks]


def scans(half: str, whole: bool = False) -> bool:
    """`whole`: the last foot may be mafāʿīlun (a first half)."""
    feet = FEET_WHOLE if whole else FEET
    lines = {"".join(x) for x in itertools.product(*feet)}
    heads = {ln[:n] for ln in lines for n in range(len(ln) + 1)}
    st = {""}
    for opts in tokens(half):
        st = {x + o for x in st for o in opts} & heads
        if not st:
            return False
    # (a vowel at the end of a half is held: a letter is heard after it)
    return bool(st & lines or {x + "0" for x in st} & lines)


def verse_scans(a: str, b: str) -> tuple[bool, bool]:
    """Each half on its own; a word split over the halves is given to each side as the print cuts it."""
    return scans(a, whole=True), scans(b)


def unmarked(half: str) -> list[str]:
    """The words with a letter that should have a mark and has none (what the metre lets pass as either): a consonant that is not the
    article's lām before a shaddah, a letter before an alif of its own without a fatḥah, the article's lām with no shaddah after it."""
    out = []
    ws = spelled(half).split()
    for w, after in zip(ws, ws[1:] + [""]):
        cs = LETTER.findall(w)
        if "\u0653" in w:
            continue
        if w == half.split()[-1] and re.fullmatch(f"([وفبك].)?ال.{SUKUN}", w):
            continue                                                      # an article cut from its word at the end of the half
        for i, (c, m) in enumerate(cs):
            nxt = cs[i + 1] if i + 1 < len(cs) else ("", "")
            if c in "اآى" or m and (m != SHADDA):
                continue
            article = c == "ل" and i and cs[i - 1][0] in "الأ" and not m
            if article and (SHADDA in nxt[1] or nxt[0] == "ا"):
                continue
            if not m and (i + 1 == len(cs) and re.match(f".{SHADDA}", after) or SHADDA in nxt[1] and c + nxt[0] in ("كك", "قك")):
                continue                                                  # merged into the letter after it (idghām), as the print shows it
            if not m and c == "ل" and nxt[0] == "ا" and DAGGER in nxt[1]:
                continue                                                  # كَآلاٰنَ
            if c in "وي" and i and not m and not (nxt[0] == "ا" and i + 2 < len(cs)):
                continue                                                  # a madd letter
            out.append(w)
            break
    return out


def weights(half: str) -> str:
    return " ".join("/".join(x or "-" for x in sorted(t)) for t in tokens(half))


# --- the checks -----------------------------------------------------------------------------------------------------------

def read(slug: str) -> dict:
    """{chapters: [{first, name}], verses: {n: [first half, second half]}}."""
    return yamlio.safe_load((MATN / f"{slug}.yaml").read_text(encoding="utf-8"))


def whole(halves: object) -> bool:
    return isinstance(halves, list) and len(halves) == 2 and all(isinstance(h, str) and h.strip() for h in halves)


def count_problems(slug: str, poem: dict) -> list[str]:
    n, verses = POEMS[slug], poem["verses"]
    out = []
    if len(verses) != n:
        out.append(f"{slug}: {len(verses)} verses, not {n}")
    if list(verses) != list(range(1, len(verses) + 1)):
        gap = next((i for i, v in enumerate(verses, 1) if v != i), None)
        out.append(f"{slug}: the verses are not numbered 1..n in order, from the {gap}th on")
    out += [f"{slug} {v}: not two halves" for v, halves in verses.items() if not whole(halves)]
    firsts = [c["first"] for c in poem["chapters"]]
    if not firsts or firsts != sorted(firsts) or not all(1 <= f <= n for f in firsts):
        out.append(f"{slug}: the chapters do not start in order at verses 1-{n}")
    return out


def metre_problems(slug: str, verses: dict[int, list[str]]) -> list[str]:
    out = []
    for v, halves in verses.items():
        if not whole(halves):
            continue                                                      # (count_problems names it)
        for h, half, ok in zip("ab", halves, verse_scans(*halves)):
            if ok and (slug, v, h) in IRREGULAR:
                out.append(f"{slug} {v}{h}: listed as irregular, and scans")
            if not ok and (slug, v, h) not in IRREGULAR:
                out.append(f"{slug} {v}{h}: does not scan")
            out += [f"{slug} {v}{h}: a letter with no mark in {w}" for w in unmarked(half)]
    return out


def main(argv: list[str]) -> int:
    if argv:
        for h in argv:
            print(scans(h, whole=True), weights(h))
        return 0
    bad = 0
    for slug in POEMS:
        poem = read(slug)
        found = {"count": count_problems(slug, poem), "metre": metre_problems(slug, poem["verses"])}
        for k, ps in found.items():
            print(f"{slug}: {len(poem['verses'])} verses, {k}: {len(ps)}")
            print("".join(f"  {p}\n" for p in ps), end="")
            bad += len(ps)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
