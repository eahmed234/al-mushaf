"""KFGQPC's texts for the eight riwāyāt it publishes, and the key words are compared by (`checks.api` makes the comparison).

An independent source (not al-Futūḥ) and whole text (not per-box rows). KFGQPC numbers ayahs by each riwāyah's count and
writes in its own conventions, so a comparison aligns word by word on letters and compares what a reading changes:

  letters (hamzah as a letter, ṣilah's small wāw/yāʾ included), maddahs (madd), shaddas (idghām),
  imālah marks (our U+065C dot; KFGQPC's U+06EA under a dagger alif), tas-hīl dots,
  and the ḥarakāt in order (vowels(): a vowel against a sukūn or another vowel is a difference).
"""
import re
from functools import lru_cache

from mushaf_core.kfgqpc import load
from mushaf_core.paths import SOURCES

PRINTS = SOURCES / "kfgqpc"
# v3.0 of six; KFGQPC has none of Qunbul and al-Dūrī (docs/decisions.md, "Six riwāyāt are read against KFGQPC's v3.0")
FILES = {"hafs": "official/hafs-3.0.zip", "shuba": "official/shubah-3.0.zip", "warsh": "official/warsh-3.0.zip",
         "qalun": "official/qalun-3.0.zip", "bazzi": "official/bazzi-3.0.zip", "qunbul": "mirror/qumbul/QumbulData_v07.json",
         "duri_abuamr": "mirror/doori/DooriData_v09.json", "susi": "official/susi-3.0.zip"}
MARKS = re.compile("[\u064b-\u0652\u0653-\u065f\u0670\u06d6-\u06ed\u08f0-\u08f2]")


def kwords(rawi: str) -> list[str]:
    """KFGQPC's words for al-Fātiḥah and al-Baqarah (ayah numbers dropped)."""
    d = load(PRINTS / FILES[rawi])
    sk = "sura_no" if "sura_no" in d[0] else "sora"
    out = []
    for a in d:
        if a[sk] in (1, 2):
            for w in a["aya_text"].replace("\xa0", " ").split():
                if not re.fullmatch("[\u0660-\u0669\u06f0-\u06f9]+|[\u06d6-\u06de]", w):
                    out.append(w)
    return out


@lru_cache(maxsize=1 << 18)  # a pure function of the word; the checks ask it of the same words again and again
def norm(w: str) -> str:
    """KFGQPC conventions to ours, as far as a reading is concerned."""
    w = w.replace("\u0622", "\u0627\u0653")  # آ precomposed (KFGQPC's al-Dūrī ءَآلذَّكَرَيۡنِ 6:143) is the alif and its maddah
    w = w.replace("\u0652", "\u06e1").replace("\u06d2", "\u064a").replace("\u0649", "\u064a")
    w = re.sub("^([\u0648\u0641\u0628\u0644\u0643]?[\u064e\u0650]?)\u0627[\u064e\u064f\u0650]?[\u06ec\u06ea]", "\\1\u0671", w)  # اَ۬لْكِتَٰبُ
    # the second hamzah of أَئِنَّكُمۡ / أَئِمَّةَ eased: KFGQPC writes its yāʾ seat with the dot below (أَٰى۪نَّكُمۡ، أَي۪مَّةَ), the engine
    # with the tas-hīl sign (أَٰي۬نَّكُمۡ): the same reading, not an imālah
    w = re.sub("^([\u0648\u0641]?[\u0623\u0627]\u064e\u0670?)[\u064a\u0649\u066e]\u0650?\u06ea", "\\1\u064a\u06ec", w)
    w = w.replace("\u0670\u06ea", "\u065c").replace("\u06ea", "\u065c")  # KFGQPC's imālah mark
    # al-Dūrī's and al-Sūsī's taqlīl: a small low mīm on the letter before the alif (مُوسۭيٰ, ٱلدُّنۡيۭا);
    # elsewhere U+06ED is the iqlāb of a kasr tanwīn, which isn't before an alif
    w = re.sub("\u06ed(?=[\u0670]?[\u064a\u0649\u0627\u0670])|(?<=\u0670)\u06ed", "\u065c", w)  # (بِسِيمٰۭهُمۡ)
    w = re.sub("\u0635([\u064b-\u0652\u06e1]*)\u06dc([\u064b-\u0652\u06e1]*)", "\u0633\\1\\2", w)  # صۜ: read with sīn (the sign before or after the vowel)
    w = w.replace("\u064a\u0654", "\u0626")
    return w


def letters(w: str) -> str:
    w = w.replace("\u0649", "\u064a").replace("\u06d2", "\u064a")
    w = re.sub("[\u0623\u0625\u0624\u0626\u0621]", "\u0621", w)
    w = re.sub("[\u0671\u0622]", "\u0627", w)
    w = w.replace("\u0670", "\u0627")  # dagger alif is an alif
    w = w.replace("\u0654", "\u0621").replace("\u0655", "\u0621")  # a hamzah above or below its seat (on a kashida: `below`)
    w = w.replace("\u06e7", "\u064a")  # a small yāʾ added to the rasm is a yāʾ (Ḥafṣ's إِبۡرَٰهِـۧمَ in al-Baqarah, the others' إِبۡرَٰهِيمَ)
    return re.sub("[^\u0621-\u064a\u06e5\u06e6]", "", MARKS.sub(lambda m: m.group(0) if m.group(0) == "\u0654" else "", w)).replace("\u0640", "")


VOWEL = {"\u064e": "a", "\u064f": "u", "\u0650": "i", "\u064b": "an", "\u064c": "un", "\u064d": "in",
         "\u08f0": "an", "\u08f1": "un", "\u08f2": "in",  # open tanwīn signs
         "\u0657": "an", "\u0656": "in", "\u065e": "un"}  # open tanwīn, as the spine writes it (مَثَلٗا, طَعَامٖ, غِشَٰوَةٞ)


def clusters(w: str) -> list[tuple[str, bool]]:
    """(letter with its marks, whether its shadda is a writing convention) for each letter of norm(w).
    Conventions: lām al-shamsiyyah and the lām of lillāh (Warsh/Qālūn's texts leave them out), and
    the first letter's shadda (KFGQPC puts the idghām shadda from the word before on it)."""
    cl = re.findall(".[\u064b-\u065f\u0670\u06d6-\u06ed]*", norm(w))
    out = []
    for i, c in enumerate(cl):
        conv = False
        if "\u0651" in c:
            after_al = i >= 2 and cl[i - 1][0] == "\u0644" and cl[i - 2][0] in "\u0671\u0627"
            lam_of_al = c[0] == "\u0644" and i >= 1 and cl[i - 1][0] in "\u0671\u0627" and \
                not (i + 2 == len(cl) and cl[i + 1][0] == "\u0627")  # ٱلَّذِينَ (not إِلّٗا 9:10: alif, lām, a final alif)
            conv = i == 0 or after_al or lam_of_al or (i == 1 and cl[0][0] == "\u0644") or \
                (i == 2 and cl[1][0] == "\u0644" and cl[0][0] in "\u0648\u0641")  # لِلَّهِ, وَلِلَّهِ
        out.append((c, conv))
    return out


def vowels(w: str) -> tuple:
    """The ḥarakāt in order (a, u, i, an, un, in). A sukūn (or none) is no entry, so a vowel against
    a sukūn changes the tuple. Not counted, being KFGQPC's writing: the shape of a tanwīn sign (open,
    stacked), a short vowel on an alif (اَ۬لذِينَ, وَاَلَّذِينَ: its wasla seat; its tanwīn counts), the
    vowel of a conventional shadda lām (ٱلَّذِينَ against ٱلذِينَ), where the iqlāb tanwīn sits, and
    the imālah mark standing for the fatḥah. The letters are the other parts of the key."""
    out = []
    for i, (c, conv) in enumerate(clusters(w)):
        if conv and c[0] == "\u0644" and i > 0:  # (the first letter's shadda is the idghām of the word before: its vowel counts)
            continue
        # an alif carries no short vowel; its tanwīn is the consonant's (مَرَضاٗ against مَرَضٗا)
        vs = [VOWEL[m] for m in c[1:] if m in VOWEL and (c[0] not in "\u0627\u0671" or len(VOWEL[m]) == 2 or "\u06e2" in c or "\u06ed" in c)]
        if ("\u06e2" in c or "\u06ed" in c) and len(vs) == 1 and len(vs[0]) == 1:  # iqlāb: عَلِيمُۢ is the tanwīn عَلِيمٌ; KFGQPC puts it on the alif
            vs = [vs[0] + "n"]
        if not vs and "\u065c" in c:
            vs = ["a"]  # imālah: KFGQPC's mark stands in place of the fatḥah (هُد۪ىٰ)
        out.extend(vs)
    return tuple(out)


def wasl_vowel(w: str) -> str | None:
    """The vowel KFGQPC prints on a word's first alif, as a wajh of iltiqāʾ al-sākinayn: 'damm' (اُ۟نظُرۡ), 'kasr' (اِ۬لَّذِينَ,
    اِ۟نظُرۡ), else None. vowels() leaves it out (a writing convention, as everywhere else on an alif); checks.api reads it only on
    the word after a tanwīn, where it is the tanwīn's vowel (ruled 2026-12-01: a feature of the reading, the text unchanged).
    Warsh, Qālūn, al-Dūrī and al-Sūsī print it; Ḥafṣ, Shuʿbah, al-Bazzī and Qunbul print none."""
    m = re.match("\u0627([\u064f\u0650])", w)
    return {"\u064f": "damm", "\u0650": "kasr"}[m.group(1)] if m else None


@lru_cache(maxsize=1 << 18)  # a pure function of the word; the checks ask it of the same words again and again
def key(w: str) -> tuple:
    """What a reading changes. Shaddas that are writing conventions don't count: lām al-shamsiyyah
    (Warsh/Qālūn's texts leave it out) and the first letter's (the idghām
    of the word before: `opens_doubled`)."""
    w = norm(w)
    cl = re.findall(".[\u064b-\u065f\u0670\u06d6-\u06ed]*", w)
    shad = 0
    for i, c in enumerate(cl):
        if "\u0651" not in c or i == 0:
            continue
        after_al = i >= 2 and cl[i - 1][0] == "\u0644" and cl[i - 2][0] in "\u0671\u0627"
        lam_of_al = c[0] == "\u0644" and cl[i - 1][0] in "\u0671\u0627" and \
            not (i + 2 == len(cl) and cl[i + 1][0] == "\u0627")
        if after_al or lam_of_al or (i == 1 and cl[0][0] == "\u0644") or \
                (i == 2 and cl[1][0] == "\u0644" and cl[0][0] in "\u0648\u0641"):
            continue  # ٱلَّذِينَ, لِلَّهِ, وَلِلَّهِ (Warsh's and Qālūn's texts: وَلِلهِ)
        shad += 1
    return (letters(w), w.count("\u0653"), shad, w.count("\u065c"), w.count("\u06ec"), vowels(w))


def small(w: str) -> tuple[int, int]:
    """The small wāw (U+06E5) and small yāʾ (U+06E6) a word prints: the ṣilah of a hāʾ or a mīm and the yāʾāt al-zawāʾid
    (letters() drops them with the marks, so key() never saw them; checks.api compares them apart).
    Both KFGQPC and the engine write them so; U+06E7 (إِبۡرَٰهِـۧمَ) is a letter of the rasm and stays in letters()."""
    return (w.count("\u06e5"), w.count("\u06e6"))


_KASHIDA_BELOW = re.compile("\u0640[\u064b-\u065f\u0670\u06d6-\u06ed]*\u0655")


def below(w: str) -> int:
    """The hamzahs a word draws below a kashida (U+0655). letters() reads a hamzah above its seat and one below it as the same
    letter, which is right of a wāw or yāʾ seat (KFGQPC's لؤلؤ in the genitive); on a kashida the prints differ by riwāyah, so
    checks.api compares the two apart."""
    return len(_KASHIDA_BELOW.findall(w))


def opens_doubled(w: str) -> bool:
    """The word's first letter carries a shaddah: the word before merges into it (key() leaves it out; checks.api compares it
    apart)."""
    m = re.match(".[\u064b-\u065f\u0670\u06d6-\u06ed]*", norm(w))
    return bool(m) and "\u0651" in m[0]


_NUN_END = re.compile("(?:\u0646[\u0652\u06e1]?|[\u064b-\u064d\u0656\u0657\u065e\u08f0-\u08f2][\u0627\u0649\u064a]?)[\u06d6-\u06ed]*$")


def nun_shaddah(rawi: str, before: str, w: str) -> bool:
    """KFGQPC's Warsh and Qālūn double a wāw or yāʾ after a nūn sākinah or tanwīn (`before`: their word before it), an idghām
    with its ghunnah that the project draws with none (2:8:4): a convention of these two prints, no difference."""
    return rawi in ("warsh", "qalun") and w[:1] in ("\u0648", "\u064a") and bool(_NUN_END.search(before))


def keys(w: str) -> set:
    """The keys KFGQPC's word can stand for: KFGQPC writes a hamzah on a small alif (ٰٔ) both where the small alif is the hamzah's
    seat (Qālūn's يَسْتَٰٔخِرُونَ for يَسۡتَأۡخِرُونَ) and where it is a long alif before a hamzah on the line (فَادَّٰرَٰٔتُمْ)."""
    return {key(w), key(w.replace("\u0670\u0654", "\u0654"))}


def kind(a: tuple, b: tuple) -> str:
    names = ["letters", "madd", "shadda", "imala", "tashil", "vowels"]
    return "+".join(n for n, x, y in zip(names, a, b) if x != y)


@lru_cache(maxsize=1 << 18)  # a pure function of the word; the checks ask it of the same words again and again
def skel(w: str) -> str:
    return re.sub("[\u0621\u0627\u06e5\u06e6\u0648\u064a]", "", letters(norm(w)))
