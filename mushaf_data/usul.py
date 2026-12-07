"""Day 3: uṣūl as rules. Detectors find where a category applies in the Hafs text; each wajh is
a transform of the word (and sometimes its neighbour). Profiles (which wujūh a rawi has) are not
written here: they are learned from al-Futuh's rows (`checks.futuh.learn`).

Categories that change the written text (the ones a text comparison can check):

  munfasil      a madd letter with maddah at a word's end, before a hamza starting the next word.
                qasr drops the maddah; tawassut and ishba keep it (they differ only in length).
  silah_mim     a mim of the plural with sukun at a word's end, before a moving letter: sukun or
                silah (mim takes damma + small waw; before a hamza the waw gets a maddah unless
                munfasil is qasr). Split by what follows: `silah_mim` (no hamza next) and
                `silah_mim_hamza` (hamza next), since some ruwat differ there.
  silah_ha      the ha' of the pronoun after a sakin, before a moving letter: none or silah
                (small yeh after kasra, small waw after damma).
  ibdal_sakin   a hamza with sukun inside a word: kept, or replaced by its carrier letter.
  naql          ٱلۡ + a hamza starting the rest of the word: kept, or the hamza's vowel moves to the
                lam and the hamza is dropped (a maddah on it stays: that is a badal madd).
  idgham_kabir  a word ending in the letter the next word starts with: none, or the first
                loses its vowel and the second takes a shadda.
  sakt_huruf    the separate letters of a sūrah's opening (الٓمٓ، طه، صٓ): none, or a small sin (U+06DC)
                on every letter (idah 188).

Categories that leave the text alone (length, pause, tone) are listed in FEATURE_ONLY; Day 3
reads them from the row labels.
"""

from __future__ import annotations

import functools
import re

from collections.abc import Iterator
from dataclasses import dataclass
from typing import NamedTuple

from .text import clusters

MADDAH, SHADDA, SUKUN = "ٓ", "ّ", "ۡ"
FATHA, DAMMA, KASRA = "َ", "ُ", "ِ"
TANWIN = {"\u064b", "\u064c", "\u064d", "\u08f0", "\u08f1", "\u08f2", "\u0656", "\u0657", "\u065e"}  # incl. KFGQPC open tanwin
VOWELS = {FATHA, DAMMA, KASRA} | TANWIN
DAGGER, IMALA, TASHIL = "\u0670", "\u065c", "\u06ec"
HAMZA_ABOVE = "\u0654"
SUKUN_ROUND = "\u06e1"  # the spine's sukūn


def _hamzah_letter(c: str) -> bool:
    """A cluster that is a hamzah letter on the line or on a tatweel (ٱلۡمُنشِـُٔونَ، مُتَّكَـٔٗا), not a hamzah on its seat letter."""
    return c[0] == "\u0621" or (c[0] == "\u0640" and HAMZA_ABOVE in c)
SMALL_WAW, SMALL_YEH, SMALL_SIN = "ۥ", "ۦ", "ۜ"
HAMZA_START = ("أ", "إ", "ء", "آ")
PAUSE = set("\u06d6\u06d7\u06d8\u06d9\u06da\u06db\u06de\u06e9")  # not U+06DC, the sign of sakt

# the six cases of the yāʾ al-iḍāfah table, in its order (before hamzat al-qaṭʿ maftūḥah / maksūrah /
# maḍmūmah, before hamzat al-waṣl with and without lām al-taʿrīf, not before a hamzah)
YA_IDAFA = ["ya_idafa_fath", "ya_idafa_kasr", "ya_idafa_damm", "ya_idafa_lam", "ya_idafa_wasl", "ya_idafa_other"]

FEATURE_ONLY = {
    "muttasil": ["tawassut", "ishba"],
    "sakt_al": ["none", "sakt"],
    "sakt_mafsul": ["none", "sakt"],
    "tarqiq_ra": ["tafkhim", "tarqiq"],
    "taghliz_lam": ["tarqiq", "taghliz"],
    "lin_hamz": ["qasr", "tawassut", "tul"],     # līn before a hamzah in its word (شَيۡءٍ)
    "madd_arid": ["qasr", "tawassut", "ishba"],  # madd letter before the last letter at a stop
    # the tanwīn's vowel before a hamzat waṣl that opens with ḍamm (data/usul/iltiqa_sakinayn.yaml case 1; Eisa 2026-12-01):
    # stored as a feature of the reading, the text unchanged (no written ḍamm of a tanwīn); checks.api reads it from the vowel
    # KFGQPC prints on the next word's alif (اُ۟نظُرۡ)
    "iltiqa_sakinayn_tanwin": ["kasr", "damm"],
    # the mīm of الٓمٓ moved by a ḥarakah that is not its own: before the name Allāh in waṣl (3:1-2, for every qāriʾ) and before
    # أَحَسِبَ 29:2 by Warsh's naql: «المد المشبع نظراً للأصل، والقصر نظراً لعروض حركة الميم … ومثل ذلك الم أحسب الناس … فى مذهب
    # ورش» (wafi 80-81); data/usul/madd_lazim.yaml case 3 and its listed entry (usul debt)
    "madd_lazim_haraka": ["ishba", "qasr"],
}


HA_YAA = re.compile("^[وف]?(?:عليهم|اليهم|لديهم)$")  # عَلَيۡهِمۡ إِلَيۡهِمۡ لَدَيۡهِمۡ (wafi 51)


# a hāʾ of the root after a sākin, not the pronoun (wafi 68: نفقه، ينته): وجه، إله، الله / لله
ROOT_HA = re.compile("^(?:[وفلب]|ا|ء)?(?:وجه|وجوه|الوجوه|اله|لله|الله|بالله|تالله|نفقه|ينته|تنته|فوكه)$")


def _plain(w: str) -> str:
    """The word's letters only (hamzah forms as alif, alif maqṣūrah as yāʾ)."""
    w = re.sub("[\u064b-\u065f\u0670\u06d6-\u06ed\u0640]", "", w)
    return re.sub("[\u0623\u0625\u0622\u0671]", "\u0627", w).replace("\u0649", "\u064a")


def _core(cl: str) -> str:
    """A cluster without pause signs."""
    return "".join(c for c in cl if c not in PAUSE)


@dataclass
class Occ:
    cat: str
    word: str  # word id
    nxt: str | None  # next word id (for transforms that touch it)
    base: str | None = None  # the detector's category when `cat` is a finer table case (cases.refine)
    key: str | None = None  # its own choice key where a listed entry gives this place its own wujūh (api)
    at: int | None = None  # the cluster the transform touches, where it is not the word's end (a munfaṣil inside a word)
    alt: str | None = None  # the category on the rāwī's second count of the ruʾūs al-āy, where it differs (api.RAS_COUNT)
    # the table case, by the start of its name, where the category's own (usul_tables.where) is not the word's: al-Sūsī's merge of
    # two near letters is the idgham_kabir table's «mutaqāribayn» case, not the mithlayn's (wafi 53, 62; thaw of 2026-12-05, third,
    # usul_problems idgham_kabir_label_mithlayn). The label only: the category, its wujūh and its choice are the same.
    case: str | None = None


# ---------------------------------------------------------------------------------------------
# Detectors: (words: list of (id, text)) -> occurrences


WAQF_CATS = {"ibdal_sakin", "hamzatayn"}  # hamz categories that a stop changes (Hamzah, Hisham)


_JOINING = ("idgham_kabir", "naql_word", "hamzatayn_kal")


def _across_suras(o, words: list[tuple[str, str]]) -> bool:
    """An occurrence joining a sūrah's last word to the next sūrah's first (idghām kabīr, naql across words, two hamzahs across
    words). Between two sūrahs the basmalah readers read the basmalah (wafi 45) and for Warsh, Abū ʿAmr and Ibn ʿĀmir «السكت … هو
    المختار المقدم على الوصل» (wafi 47), so the default reading joins neither (al-Sūsī's ٱلۡفَجۡرِ لَمۡ 97:5 → 98:1 had merged; usul
    debt). A ṣilah before it stays (the basmalah and the next sūrah open with a mutaḥarrik)."""
    if not (o.cat.startswith(_JOINING) or (o.base or "").startswith(_JOINING)):
        return False
    sura = lambda s: s.split(":")[0] if s and s.count(":") == 2 else None  # noqa: E731
    if o.cat == "naql_word" or o.base == "naql_word":
        ids = [w for w, _ in words]
        k = ids.index(o.word) if o.word in ids else 0
        return k > 0 and sura(ids[k - 1]) != sura(o.word)
    return bool(o.nxt) and sura(o.nxt) != sura(o.word)


def detect(words: list[tuple[str, str]], stop: str | None = None, count: str = "kufi") -> list[Occ]:
    """Occurrences in `words`. `stop` is the word the reader stops on (waqf): a hamz category
    there becomes `<cat>_waqf`, and a hamza in that word gets `hamz_waqf_final` / `hamz_waqf_mid`.
    `count` is the verse count that places the ruʾūs al-āy of the eleven sūrahs (data/counts.yaml; default the Kūfī)."""
    from .cases import refine
    out = refine(_detect(words), words, stop, count)
    out = [o for o in out if not _across_suras(o, words)]
    out = [o for o in out if not (o.word == stop and o.cat in HAMZATAYN_KAL)]  # stopping on the first: taḥqīq (wafi 97)
    for o in out:
        if o.word == stop and (o.base or o.cat) in WAQF_CATS:
            o.cat, o.base = (o.base or o.cat) + "_waqf", None  # the waqf table has its own cases
    if stop:
        w = dict(words).get(stop, "")
        cls = [c for c in (_core(c) for c in clusters(w)) if c]
        # madd ʿāriḍ: a madd letter (or dagger alif) before the last letter, which the stop makes
        # sākin (ٱلۡعَٰلَمِينَ, نَسۡتَعِينُ); not before a hamzah (that is muttaṣil)
        if len(cls) >= 3 and cls[-1][0] not in "\u0621\u0623\u0624\u0626" and HAMZA_ABOVE not in cls[-1]:
            pm, pp = cls[-2], cls[-3]
            if (pm[0] == "\u0627" and not set(pm[1:]) & VOWELS and FATHA in pp) or \
                    (pm[0] == "\u0648" and not set(pm[1:]) & VOWELS and SUKUN not in pm and DAMMA in pp) or \
                    (pm[0] == "\u064a" and not set(pm[1:]) & VOWELS and SUKUN not in pm and KASRA in pp) or \
                    (DAGGER in pm):
                out.append(Occ("madd_arid", stop, None))
        # tanwīn before a final alif maqṣūrah (هُدٗى, مُّسَمّٗى, سُدًى): imālah only at a stop
        if len(cls) >= 2 and cls[-1][0] == "\u0649" and set(cls[-2][1:]) & TANWIN:
            out.append(Occ("imala_ya_ra" if cls[-2][0] == "\u0631" else "imala_ya", stop, None))
        if len(cls) >= 3 and cls[0][0] in "\u0648\u0641\u0628\u0644\u0643\u0633" and len(cls[0]) == 2 \
                and cls[1][0] in "\u0623\u0625" and set(cls[1][1:]) & VOWELS:
            out.append(Occ("hamz_waqf_zaid", stop, None))  # وَأَبۡصَٰرِهِمۡ: made mid by a prefix (wafi 122-123)
        elif len(cls) >= 2 and cls[-1][0] == "\u0621" and cls[-2][0] == "\u0627":
            out.append(Occ("hamz_waqf_final", stop, None))  # ٱلسُّفَهَآءُ
        elif any(c[0] == "\u0621" and set(c[1:]) & VOWELS for c in cls[1:-1]):
            out.append(Occ("hamz_waqf_mid", stop, None))  # مُسۡتَهۡزِءُونَ
    return out


def _yaqub_ha(cls: list[str]) -> int | None:
    """The index of the hāʾ in a word that ends with the plural (هِمۡ), feminine-plural (هِنَّ) or dual (هِمَا)
    pronoun right after a sākin yāʾ (فِيهِمۡ، عَلَيۡهِنَّ، فِيهِمَا), else None (idah 55: not the singular هِ, not the hāʾ
    after a letter that is not a yāʾ, not after a moving yāʾ: أَيۡدِيَهُمۡ، حُلِيِّهِمۡ). Used as the text is Ḥafṣ's, the hāʾ
    with kasrah."""
    n = len(cls)
    for k in (n - 2, n - 3):
        if k < 1 or cls[k][0] != "\u0647" or KASRA not in cls[k]:
            continue
        rest = cls[k + 1:]
        # (the mīm sākin, or bare: Ḥafṣ's text writes no sukūn on it before a bāʾ or a mīm, عَلَيۡهِم بِ، عَلَيۡهِم مِّنَ; thaw 2026-12-04)
        plural = len(rest) == 1 and rest[0][0] == "\u0645" and (SUKUN in rest[0] or not set(rest[0][1:]) & VOWELS)
        fem = len(rest) == 1 and rest[0][0] == "\u0646" and SHADDA in rest[0]
        dual = len(rest) == 2 and rest[0][0] == "\u0645" and FATHA in rest[0] and rest[1][0] == "\u0627"
        y = cls[k - 1]
        if (plural or fem or dual) and y[0] == "\u064a" and not set(y[1:]) & {FATHA, DAMMA, KASRA, SHADDA}:
            return k
    return None

# Iltiqāʾ al-sākinayn (data/usul/iltiqa_sakinayn.yaml, wafi 213-216): a word's final sākin, before a hamzat waṣl that
# opens with ḍamm. Ḥafṣ reads kasr there (a letter) or his tanwīn, so the detector finds the place from his text.
ILTIQA = ("iltiqa_sakinayn", "iltiqa_sakinayn_tanwin", "iltiqa_sakinayn_aw", "iltiqa_sakinayn_qul")


def _sakin_stems() -> set[str]:
    """The words of the Ḥafṣ text that end in a sākin or bare letter, as (letters up to the last, with their marks) + the last
    letter. A word ending in a kasrah is a first sākin only if the same word is written elsewhere without a vowel on its last
    letter (قُلِ ← قُلۡ, أَنِ ← أَن): the kasrah of a noun's case ending or of a pronoun (يَٰقَوۡمِ, لِأَهۡلِهِ) is not."""
    global _STEMS
    if _STEMS is None:
        from . import spine
        _STEMS = set()
        for w in spine.words().values():
            cl = [c for c in (_core(c) for c in clusters(w)) if c]
            if cl and not set(cl[-1][1:]) & (VOWELS | {SHADDA}) and cl[-1][0] not in "\u0627\u0649":
                _STEMS.add("".join(cl[:-1]) + cl[-1][0])
    return _STEMS


_STEMS: set[str] | None = None


def _iltiqa_arid() -> set[str]:
    """The second words the table names as ʿāriḍ ḍamm (wafi 215: امشوا, اقضوا, اتقوا, امرؤ, اسمه, ابن): kasr for all, no place."""
    from .usul_tables import tables
    out = set()
    for e in tables().get("iltiqa_sakinayn", {}).get("listed") or []:
        if str(e.get("case", "")).startswith("the ḍamm of the third letter is ʿāriḍ"):
            out |= {w.split()[-1] for w in e["words"]}
    return out


def _iltiqa(cls: list[str], nw: str) -> str | None:
    """The category of a first sākin before the next word `nw`, else None. The next word must open with a hamzat waṣl
    (ٱ) that takes ḍamm at the start and whose third letter has a lāzim ḍamm (wafi 214): the first two letters are a
    sākin and the third has ḍamm, the article (ٱلۡ, ٱ + a shaddah) is not one (wafi 215: its hamzah opens with fatḥ), and an
    ʿāriḍ ḍamm is not one: the case vowel of a noun (the third letter ends the word, or only a pronoun or a hamzah follows:
    ٱبۡنُ, ٱسۡمُهُۥ, ٱمۡرُؤٌ) or a dropped yāʾ (the table's ʿāriḍ words: ٱمۡشُواْ, ٱقۡضُوٓاْ)."""
    if not nw.startswith("\u0671"):
        return None
    ncl = [c for c in (_core(c) for c in clusters(nw)) if c]
    if len(ncl) < 4 or set(ncl[1][1:]) & (VOWELS | {SHADDA}) or ncl[1][0] == "\u0644" or DAMMA not in ncl[2]:
        return None
    rest = ncl[3:]
    if (rest[0][0] == "\u0647" and len(rest) <= 2) or rest[0][0] in "\u0621\u0623\u0624\u0626\u0625":
        return None  # the third letter's ḍamm follows the word's iʿrāb or its hamzah's vowel
    if _plain(nw) in _iltiqa_arid():
        return None
    last = cls[-1]
    tanwin = bool(set(last[1:]) & TANWIN) or (last[0] in "\u0627\u0649" and len(cls) > 1 and bool(set(cls[-2][1:]) & TANWIN))
    if tanwin:
        return "iltiqa_sakinayn_tanwin"
    if KASRA in last and "".join(cls[:-1]) + last[0] in _sakin_stems():
        return {"\u0627\u0648": "iltiqa_sakinayn_aw", "\u0642\u0644": "iltiqa_sakinayn_qul"}.get(_plain("".join(cls)), "iltiqa_sakinayn")
    return None

# Al-Sūsī's idghām of the mutaqāribayn across two words (data/usul/idgham_kabir.yaml `mutaqaribayn`, wafi 59-65): the table gives
# each of the sixteen letters, the letters it merges into, where, what it needs of the letter before it, and the four things
# that stop it; this reads them. Nothing about a pair is written here.
def _mutaq_table() -> dict:
    from .usul_tables import tables
    return tables()["idgham_kabir"].get("mutaqaribayn") or {}


def _silah_goes(cls: list[str]) -> bool:
    """The word ends in a hāʾ with its ṣilah (جَاوَزَهُۥ) and the table drops a mudgham hāʾ's ṣilah (idgham_kabir `silah`: wafi 53,
    ghayth-1 40, budur 53): the hāʾ is then the letter that merges."""
    from .usul_tables import tables
    return len(cls) >= 2 and cls[-1][0] in (SMALL_WAW, SMALL_YEH) and cls[-2][0] == "\u0647" and \
        (tables()["idgham_kabir"].get("silah") or {}).get("rule") == "dropped"


def _pronoun_taa(cls: list[str]) -> bool:
    """A final tāʾ (not a tāʾ marbūṭah) after a sākin consonant (كُنتُ، أَنتَ، جِئۡتَ، لَبِثۡتَ): the speaker's or the addressee's
    tāʾ, which the idghām kabīr leaves (wafi 54-55, 60). Telling it from a noun's tāʾ this way is the engine's, not the page's.
    After a sākin yāʾ it is the pronoun too (wafi 63: قد أوتيت سؤلك; budur 335: no idghām in رأيت ثم; no noun of the
    Qurʾān's merged places has a sākin yāʾ there). After an alif, a dagger alif too, it is the plural's tāʾ, which merges
    (wafi 63: الصالحات ثم، فالمغيرات صبحا، الصالحات جناح); after a wāw a noun's (ٱلۡمَوۡتِ ثُمَّ)."""
    if len(cls) < 2 or cls[-1][0] != "ت":
        return False
    prev = cls[-2]
    return not set(prev[1:]) & {FATHA, DAMMA, KASRA} and DAGGER not in prev and prev[0] not in "اوى"


def _mithlayn_rule(key: str) -> str | None:
    """A rule of the like letters in the table (idgham_kabir `mithlayn`): `taa_marbutah` (like_letters: a tāʾ marbūṭah before a tāʾ,
    budur 130-337, Eisa 2026-12-01), `hamzah` (excluded: never in the idghām kabīr, Eisa 2026-12-01)."""
    from .usul_tables import tables
    return ((tables()["idgham_kabir"].get("mithlayn") or {}).get(key) or {}).get("rule")


def _mithlayn_stops() -> set[str]:
    """The stops of two like letters across two words (idgham_kabir `mithlayn`, wafi 54-55)."""
    from .usul_tables import tables
    return {x["id"] for x in (tables()["idgham_kabir"].get("mithlayn") or {}).get("stops") or []}


def _mutaq_places() -> set[str]:
    """The slots of the table's listed entries that give al-Sūsī idghām (the places a `places` letter is read at: both words)."""
    from .usul_tables import tables
    out = set()
    for e in tables()["idgham_kabir"].get("listed") or []:
        if "idgham" in (e.get("ruwat") or {}).get("susi", []) and \
                str(e.get("case", "")).startswith(("mutaqāribayn", "mīm after", "mithlayn inside", "qāf before")):
            out |= set(e.get("places") or [])
    return out


def _vowelled(cl: str) -> bool:
    return bool(set(cl[1:]) & (VOWELS | {SHADDA}))


def _word_pair(wid: str, cls: list[str]) -> int | None:
    """The index of the first letter of two merging inside one word (the table's `in_word`: مناسككم, خلقكم), else None."""
    rows = _mutaq_table().get("in_word") or []
    for k in range(1, len(cls) - 1):
        a, b = cls[k], cls[k + 1]
        if not (set(a[1:]) & {FATHA, DAMMA, KASRA}) or not (set(b[1:]) & {FATHA, DAMMA, KASRA}) or SHADDA in a or DAGGER in a:
            continue
        for row in rows:
            if row["first"] != a[0] or b[0] not in row["into"]:
                continue
            if row["scope"] == "places" and wid not in _mutaq_places():
                continue
            if row.get("follows") == "mim_jam" and not (k + 2 == len(cls) - 1 and cls[k + 2][0] == "\u0645"):
                continue
            prev = cls[k - 1]
            if "prev_vowelled" in row.get("needs", []) and (not set(prev[1:]) & {FATHA, DAMMA, KASRA} or DAGGER in prev):
                continue
            return k
    return None


def _mutaqarib(wid: str, nid: str | None, w: str, cls: list[str], ncl: list[str]) -> str | None:
    """The engine category when the word's last letter merges into the next word's first (al-Sūsī), else None."""
    tab = _mutaq_table()
    last, first = cls[-1], ncl[0]
    if not tab or not set(last[1:]) & {FATHA, DAMMA, KASRA} or not set(first[1:]) & {FATHA, DAMMA, KASRA}:
        return None  # both letters must be vowelled (wafi 54)
    stops = {x["id"] for x in tab["stops"]}
    if ("tanwin" in stops and (set(last[1:]) & TANWIN or _iqlab_tanwin(last))) or ("shadda" in stops and SHADDA in last):
        return None
    l1, l2 = "ت" if last[0] == "ة" else last[0], first[0]
    prev = cls[-2] if len(cls) > 1 else ""
    # a sākin, a madd letter (a dagger alif too: عِمۡرَٰنَ) or the start of the word
    sakin_before = not prev or not set(prev[1:]) & {FATHA, DAMMA, KASRA} or DAGGER in prev
    # the tāʾ of the speaker or the addressee: not merged (wafi 60)
    # the tāʾ of the speaker or the addressee: not merged (wafi 60), but at the places the table lists with al-Sūsī's idghām
    # (wafi 63: ولتأت طائفة، جئتِ شيئا فريا, with a khulf)
    if "taa_mukhatab" in stops and _pronoun_taa(cls) and not (wid in _mutaq_places() and nid in _mutaq_places()):
        return None
    word = re.sub("^[وف]", "", _plain(w))
    for row in tab["letters"]:
        if row["first"] != l1 or l2 not in row["into"]:
            continue
        if row["scope"] == "places" and not (wid in _mutaq_places() and nid in _mutaq_places()):
            continue
        free = any((("into" not in x or l2 in x["into"]) and ("word" not in x or x["word"] == word)) for x in row.get("except") or [])
        for need in row.get("needs") or []:
            if not free and ((need == "prev_vowelled" and sakin_before) or
                             (need == "not_fatha_after_sakin" and sakin_before and FATHA in last)):
                return None
        return {"ikhfa_mim": "idgham_kabir_mim"}.get(row.get("kind"), "idgham_kabir")
    return None


# Two hamzahs across words: the first ends a word with its own vowel (no tanwīn: its nūn stands between), the second opens the
# next. Same vowel: data/usul/hamzatayn_kalimatayn_muttafiq.yaml (case 0 both fatḥ, case 1 both kasr or both ḍamm, wafi 91-94);
# different: hamzatayn_kalimatayn_mukhtalif.yaml, the five kinds in wafi 96's order (a-i, a-u, u-a, i-a, u-i).
HAMZATAYN_KAL = {"hamzatayn_kal_fath": 0, "hamzatayn_kal_kasr": 1,
                 "hamzatayn_kal_d1": 0, "hamzatayn_kal_d2": 1, "hamzatayn_kal_d3": 2, "hamzatayn_kal_d4": 3, "hamzatayn_kal_d5": 4}
_DARB = {(FATHA, KASRA): "d1", (FATHA, DAMMA): "d2", (DAMMA, FATHA): "d3", (KASRA, FATHA): "d4", (DAMMA, KASRA): "d5"}
HAMZAS = "\u0621\u0623\u0625\u0624\u0626"


def _rasm_alif(cls: list[str]) -> bool:
    """The word ends in an alif of the rasm after a hamzah on its wāw (نَشَٰٓؤُاْ, the alif with no vowel, read as nothing)."""
    return len(cls) > 1 and cls[-1][0] == "\u0627" and not set(cls[-1][1:]) & (VOWELS | {MADDAH}) and cls[-2][0] in HAMZAS


def _hamzatayn_kal(cls: list[str], nw: str) -> str | None:
    if _rasm_alif(cls):  # (نَشَٰٓؤُاْ إِنَّكَ 11:87: the hamzah before the silent alif; batch 2)
        cls = cls[:-1]
    last, ncl = cls[-1], [c for c in (_core(c) for c in clusters(nw)) if c]
    if last[0] not in HAMZAS or set(last[1:]) & TANWIN or not ncl or ncl[0][0] not in "\u0621\u0623\u0625":
        return None
    v1 = next((m for m in last[1:] if m in (FATHA, DAMMA, KASRA)), None)
    v2 = next((m for m in ncl[0][1:] if m in (FATHA, DAMMA, KASRA)), None)
    if not v1 or not v2:
        return None
    if v1 == v2:
        return "hamzatayn_kal_fath" if v1 == FATHA else "hamzatayn_kal_kasr"
    return "hamzatayn_kal_" + _DARB[v1, v2]


def _hamzatayn_kal_apply(cls: list[str], ncl: list[str], wj: str, qasr: bool) -> tuple[list[str], list[str]]:
    """The two words' clusters under the wajh. The first hamzah dropped (isqāṭ: the madd before it is then a munfaṣil's, wafi 92,
    so its maddah goes with the qaṣr of the munfaṣil, wafi 95's preferred wajh after a dropped hamzah) or eased (tas-hīl: written
    as the standalone dot, a tatweel with the vowel and U+06EC; the madd kept, wafi 95: «المد أولى»); the second eased (its
    alif seat with U+06EC), turned into a madd letter (the seat alone, as KFGQPC prints Warsh's احد), or into a wāw / yāʾ with
    the hamzah's vowel (wafi 96's kinds 3-5, wafi 94's yāʾ)."""
    v = lambda c: "".join(m for m in c[1:] if m in (FATHA, DAMMA, KASRA))
    if wj == "isqat_ula":
        cls = cls[:-1]
        if qasr and cls:
            cls[-1] = cls[-1].replace(MADDAH, "").replace("\u0622", "\u0627")
    elif wj == "tashil_ula":
        cls = cls[:-1] + ["\u0640" + v(cls[-1]) + TASHIL]
    elif wj == "ibdal_ula_waw_idgham":  # بالسوء إلا: the hamzah a wāw, the wāw before it merged into it (wafi 92)
        vowel = v(cls[-1])
        cls = cls[:-1]
        cls[-1] = cls[-1][0] + SHADDA + vowel
    elif wj in ("tashil_thaniya", "tashil_ya", "tashil_waw"):
        ncl = ["\u0627" + TASHIL] + ncl[1:]
    elif wj == "ibdal_thaniya":
        # an alif after the second hamzah (جَآءَ ءَالَ 15:61, 54:41): two alifs meet; wafi 94 gives first «حذف إحدى الألفين … يتعين
        # القصر», the other wajh keeping both with ishbāʿ (not modelled: a maddah would be its sign). KFGQPC prints the qaṣr (usul debt)
        ncl = ["\u0627"] + (ncl[2:] if len(ncl) > 1 and ncl[1] == "\u0627" else ncl[1:])
    elif wj == "ibdal_thaniya_ishba":  # wafi 94's other wajh at جاء آل: «إثبات الألفين مع زيادة ألف ثالثة … يتعين الإشباع»: a maddah
        ncl = ["\u0627" + MADDAH] + (ncl[2:] if len(ncl) > 1 and ncl[1] == "\u0627" else ncl[1:])
    elif wj in ("ibdal_waw", "ibdal_ya", "ibdal_thaniya_ya"):
        ncl = [("\u0648" if wj == "ibdal_waw" else "\u064a") + v(ncl[0])] + ncl[1:]
    return cls, ncl


_PRONOUN = re.compile("^(?:ك|كم)?(?:ه|هما|هم|ها|هن|ك|كما|كم|كن|نا|ني|ن)$")  # (أَرَىٰكَهُمۡ: two; هَدَىٰنِ: the yāʾ dropped)


def _ya_before_pronoun(cls: list[str]) -> int | None:
    """The index of an alif maqṣūrah written as a yāʾ with its dagger alif (ىٰ) followed by an attached pronoun and nothing
    else, else None."""
    for k in range(1, len(cls) - 1):
        if cls[k][0] == "\u0649" and DAGGER in cls[k]:
            rest = "".join(c[0] for c in cls[k + 1:] if c[0] not in (SMALL_WAW, SMALL_YEH))
            if _PRONOUN.match(rest):
                return k
            return None
    return None


def _silah_listed(cls: list[str], wj: str, madd: bool) -> list[str]:
    """A listed pronoun hāʾ between two mutaḥarriks (silah_ha's listed entries, wafi 69-71, idah 71-79) under the wajh: with its
    ṣilah (a maddah before a hamzah, the munfaṣil's), its vowel only (none, kasr_ha: the hāʾ's kasrah), or sukūn; أرجه's forms
    (wafi 71) with or without the hamzah (ئۡ) before the hāʾ."""
    tail = [c for c in cls if c[0] in (SMALL_WAW, SMALL_YEH)]
    body = [c for c in cls if c[0] not in (SMALL_WAW, SMALL_YEH)]
    pause = "".join(m for c in cls[-1:] for m in c if m in PAUSE)
    h = max(k for k, c in enumerate(body) if c[0] == "\u0647")
    prev = body[h - 1] if h else ""
    hamz, rest = None, wj
    if wj.startswith(("hamz_", "nohamz_")):  # أرجه
        hamz, rest = wj.startswith("hamz_"), wj.split("_", 1)[1]
        if hamz and prev[0] != "\u0626":
            body.insert(h, "\u0626" + SUKUN)
            h += 1
    vowel = DAMMA if rest.startswith("damm") else KASRA if rest.startswith("kasr") or KASRA in prev or prev[:1] == "\u0626" \
        else next((m for m in body[h][1:] if m in (FATHA, DAMMA, KASRA)), DAMMA if FATHA in prev or DAMMA in prev else KASRA)
    if rest in ("sukun",):
        body[h] = "\u0647" + SUKUN
        return body[:h + 1] + body[h + 1:] if not pause else body[:h] + [body[h] + pause]
    body[h] = "\u0647" + vowel
    if rest in ("silah", "kasr_silah", "damm_silah"):
        body.append((SMALL_YEH if vowel == KASRA else SMALL_WAW) + (MADDAH if madd else ""))
    if pause:
        body[-1] += pause
    return body


def _fa_hamzah_after_damm(cls: list[str]) -> int | None:
    k = next((k for k, c in enumerate(cls) if k and c[0] == "\u0624" and FATHA in c), None)
    if k is None or DAMMA not in cls[k - 1] or cls[k - 1][0] not in "\u064a\u062a\u0646\u0623\u0645":
        return None
    pre = "".join(c[0] for c in cls[:k - 1])
    return k if re.fullmatch("[\u0648\u0641]?(?:\u0644|\u0671\u0644|\u0628)?", pre) else None


def _hamz_mufrad(cls: list[str], wj: str) -> list[str]:
    """A listed word's hamzah under the wajh (hamz_mufrad.yaml): a yāʾ with its vowel (لِيَلَّا), a yāʾ merged into the yāʾ before
    it (ٱلنَّسِيُّ), the hamzah gone and the zāy doubled (جُزّٗا), a madd letter."""
    k = next((k for k, c in enumerate(cls) if k and (c[0] in "\u0621\u0623\u0624\u0626" or (c[0] == "\u0640" and HAMZA_ABOVE in c))), None)
    if k is None:
        return cls
    marks = "".join(m for m in cls[k][1:] if m not in (HAMZA_ABOVE, SUKUN, MADDAH))
    if wj in ("ibdal_ya", "ibdal_ya_maftuha"):
        cls[k] = "\u064a" + marks
    elif wj == "ibdal_waw":
        cls[k] = "\u0648" + marks
    elif wj == "ibdal_ya_idgham" and cls[k - 1][0] == "\u064a":
        cls[k - 1] = "\u064a" + SHADDA + marks
        del cls[k]
    elif wj == "hadhf_tashdid_zay" and cls[k - 1][0] == "\u0632":
        cls[k - 1] = "\u0632" + SHADDA + marks
        del cls[k]
    elif wj == "ibdal":
        p = cls[k - 1]
        cls[k] = ("\u0627" if FATHA in p else "\u0648" if DAMMA in p else "\u064a") + marks.replace(FATHA, "").replace(DAMMA, "").replace(KASRA, "")
    return cls


def _dagger_faala_pronoun(w: str, cls: list[str]) -> int | None:
    """The letter before a word-final dagger alif + an attached pronoun, in a word of the fuʿlā list (بِسِيمَٰهُمۡ), else None."""
    from .cases import faala
    for k in range(1, len(cls) - 1):
        if DAGGER in cls[k] and cls[k][0] not in "\u0649\u0627" and \
                _PRONOUN.match("".join(c[0] for c in cls[k + 1:] if c[0] not in (SMALL_WAW, SMALL_YEH))):
            return k if faala(w) else None
    return None


def _iqlab_tanwin(c: str) -> bool:
    """A tanwīn written for its iqlāb: the vowel and a small mīm (كَاتِبُۢ, بِعَذَابِۭ)."""
    return bool(set(c[1:]) & {FATHA, DAMMA, KASRA}) and bool(set(c[1:]) & {"\u06e2", "\u06ed"})


def _inner_munfasil(cls: list[str]) -> int | None:
    """The index of a yāʾ of the vocative or a hāʾ of tanbīh at a word's start (after a wāw or fāʾ), its dagger alif with a
    maddah, before a hamzah (يَٰٓأَيُّهَا، يَٰٓـَٔادَمُ، هَٰٓؤُلَآءِ، هَٰٓأَنتُمۡ), else None."""
    k = 1 if len(cls) > 2 and cls[0][0] in "\u0648\u0641\u0623" and len(cls[0]) == 2 else 0  # (wa-, fa-, the interrogative a-: أَهَٰٓؤُلَآءِ)
    if len(cls) < k + 2:
        return None
    c, n = cls[k], cls[k + 1]
    if c[0] in "\u064a\u0647" and FATHA in c and DAGGER in c and MADDAH in c and \
            (n[0] in "\u0621\u0623\u0625\u0624\u0626" or (n[0] == "\u0640" and HAMZA_ABOVE in n) or (n[0] == "\u0627" and TASHIL in n)):
        # (the hamzah eased in a farsh text: هَٰٓا۬نتُمۡ, Qālūn and Abū ʿAmr; wafi 94 / 236: a madd before a changed hamzah)
        return k
    return None


class _Word(NamedTuple):
    """One word of `_detect`'s walk, as the detectors read it: the words and the word's index in them, its id and text, the
    next word's id and text (None and "" after the last), its clusters (pause signs taken out, empty ones dropped), the last
    of them, and the tanwīn on that last one (computed once: idgham_ghunna and imala_ya both read it)."""
    words: list[tuple[str, str]]
    i: int
    wid: str
    w: str
    nid: str | None
    nw: str
    cls: list[str]
    last: str
    tanwin: set[str]


def _detect(words: list[tuple[str, str]]) -> list[Occ]:
    """Every detector of `_DETECTORS` on every word, in that order: the occurrences before `detect` refines them."""
    out: list[Occ] = []
    for i, (wid, w) in enumerate(words):
        nid, nw = words[i + 1] if i + 1 < len(words) else (None, "")
        cls = [_core(c) for c in clusters(w)]
        cls = [c for c in cls if c]
        if not cls:
            continue
        last = cls[-1]
        x = _Word(words, i, wid, w, nid, nw, cls, last, set(last[1:]) & TANWIN)
        for find in _DETECTORS:
            out.extend(find(x))
    return out


def _find_munfasil(x: _Word) -> Iterator[Occ]:
    """munfasil: a madd letter with a maddah (or a final alif that is read) ending the word, before a hamzah starting the next."""
    wid, nid, nw, cls, last = x.wid, x.nid, x.nw, x.cls, x.last
    # munfasil: maddah on the last letter, next word starts with a hamza
    silent_alif = last[0] == "\u0627" and not set(last[1:]) & VOWELS and len(cls) >= 2
    # (the ṣilah's small wāw or yāʾ too, written or not: «وأمره إلى الله», «به أن», wafi 74)
    if nw and nw[0] in HAMZA_START and (
            (MADDAH in last and last[0] in "\u0627\u0648\u064a\u0649" + SMALL_WAW + SMALL_YEH)
            or (silent_alif and MADDAH in cls[-2] and cls[-2][0] in "\u0648\u064a" + SMALL_WAW)  # قَالُوٓاْ, تَلۡوُۥٓاْ
            or (last == "\u0627" and len(cls) >= 2 and FATHA in cls[-2] and not set(cls[-2][1:]) & TANWIN)):
        # (the last: a bare final alif after a fatḥah, read: a farsh text that restores it, Nāfiʿ's أَنَا before a hamzah,
        # wafi 222; Ḥafṣ's own such alifs carry U+06E0, not read)
        yield Occ("munfasil", wid, nid)


def _find_munfasil_inner(x: _Word) -> Iterator[Occ]:
    """munfasil inside one written word: the vocative yāʾ or the hāʾ of tanbīh, before the hamzah after it."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # a munfaṣil inside one written word: the yāʾ of the vocative (يَٰٓأَيُّهَا, wafi 73's example of the munfaṣil) and the
    # hāʾ of tanbīh (هَٰٓؤُلَآءِ, budur 28: "لأنه مد منفصل"; هَٰٓأَنتُمۡ where its alif is read, wafi 236 v. 17)
    if (k := _inner_munfasil(cls)) is not None:
        yield Occ("munfasil", wid, nid, at=k)


def _find_silah_mim(x: _Word) -> Iterator[Occ]:
    """silah_mim, silah_mim_hamza: the plural pronoun's sākin mīm ending the word, before a mutaḥarrik."""
    wid, w, nid, nw, cls, last = x.wid, x.w, x.nid, x.nw, x.cls, x.last
    # silah of the plural mim
    bare_or_sakin = last.startswith("\u0645") and (SUKUN in last or not set(last[1:]) & VOWELS)  # هُم بِ (ikhfa')
    # (the pronoun's letter carries the plural's damma, or kasra for the hāʾ: هُمۡ هِمۡ كُمۡ تُمۡ; so
    # not كَمۡ "how many", whose kāf has a fatḥah)
    pron = len(cls) >= 2 and ((cls[-2][0] in "\u0643\u062a" and DAMMA in cls[-2])
                              or (cls[-2][0] == "\u0647" and (DAMMA in cls[-2] or KASRA in cls[-2])))
    # (not the verb حكم, whose kāf and mīm are its own letters: يَحۡكُم، فَٱحۡكُم، وَلۡيَحۡكُمۡ, 5:42-49)
    pron = pron and not re.search("(?:^|[وفل])[يتنا]?حكم$", _plain(w))
    if bare_or_sakin and pron and nw and not nw.startswith("\u0671"):
        yield Occ("silah_mim_hamza" if nw[0] in HAMZA_START else "silah_mim", wid, nid)


def _find_ha_mim_jam(x: _Word) -> Iterator[Occ]:
    """ha_jam_sakin_yaa / _kasra and mim_jam_sakin before a hamzat waṣl; ha_jam_yaa in the table's three words."""
    wid, w, nid, nw, cls, last = x.wid, x.w, x.nid, x.nw, x.cls, x.last
    # the hāʾ and mīm of the plural pronoun (data/usul/ha_mim_jam.yaml): the hāʾ after a sākin yāʾ in
    # عَلَيۡهِمۡ إِلَيۡهِمۡ لَدَيۡهِمۡ (case 0: the title's three words, wafi 51); and before a sākin in waṣl
    # (the mīm has its damma, Ḥafṣ's text) the hāʾ (cases 3, 4) and the mīm (case 2)
    if len(cls) >= 3 and last[0] == "\u0645" and cls[-2][0] == "\u0647" and KASRA in cls[-2]:
        yaa = cls[-3][0] == "\u064a" and not set(cls[-3][1:]) & {FATHA, DAMMA, KASRA}  # sākin or a madd yāʾ
        if DAMMA in last and nw.startswith("\u0671") and (yaa or KASRA in cls[-3]):
            yield Occ("ha_jam_sakin_yaa" if yaa else "ha_jam_sakin_kasra", wid, nid)
            yield Occ("mim_jam_sakin", wid, nid)
        elif (SUKUN in last or not set(last[1:]) & VOWELS) and not nw.startswith("\u0671") and SUKUN in cls[-3] and cls[-3][0] == "\u064a" \
                and HA_YAA.match(_plain(w)):
            yield Occ("ha_jam_yaa", wid, nid)


def _find_ha_jam_yaqub(x: _Word) -> Iterator[Occ]:
    """ha_jam_yaqub: the hāʾ of a plural, feminine-plural or dual pronoun after a sākin yāʾ."""
    wid, w, nid, nw, cls = x.wid, x.w, x.nid, x.nw, x.cls
    # Yaʿqūb's hāʾ (idah 54-55): the hāʾ of a plural (هِمۡ), feminine-plural (هِنَّ) or dual (هِمَا) pronoun after a
    # sākin yāʾ, before a mutaḥarrik; not the three words (their own case), not the plural before a hamzat waṣl (cases 3, 4). The
    # dual and the feminine plural keep it before a hamzat waṣl (عَلَيۡهِمَا ٱدۡخُلُواْ 5:23): idah 55 «بضم كل هاء ضمير مثنى إذا كانت
    # بعد الياء الساكنة», no condition on what follows, and no case of the mīm's takes it (thaw 2026-12-04)
    if (k := _yaqub_ha(cls)) is not None and not HA_YAA.match(_plain(w)) \
            and not (nw and nw.startswith("\u0671") and cls[k + 1][0] == "\u0645" and len(cls) == k + 2):
        yield Occ("ha_jam_yaqub", wid, nid)


def _find_iltiqa_sakinayn(x: _Word) -> Iterator[Occ]:
    """iltiqa_sakinayn and its cases: a final sākin before a hamzat waṣl that opens with ḍamm."""
    wid, nid, nw, cls = x.wid, x.nid, x.nw, x.cls
    # iltiqāʾ al-sākinayn: the final sākin before a hamzat waṣl that opens with ḍamm
    if nw and (ik := _iltiqa(cls, nw)):
        yield Occ(ik, wid, nid)


def _find_iltiqa_sakinayn_kasr(x: _Word) -> Iterator[Occ]:
    """iltiqa_sakinayn_kasr: a final consonant written sākin before a hamzat waṣl that opens with kasr: only a reading's text
    has one (Ḥafṣ's own writes the kasr): أَنۡ before Nāfiʿ's ٱسۡرِ 20:77, 26:52 (wafi 292; thaw of 2026-12-07,
    usul_problems iltiqa_sakinayn_before_farsh_wasl). Not a mīm al-jamʿ (its own rule) nor a third letter with ḍamm (_iltiqa)."""
    wid, nid, nw, cls = x.wid, x.nid, x.nw, x.cls
    if not nw or not nw.startswith("\u0671") or not cls:
        return
    last = _core(cls[-1])
    ncl = [c for c in (_core(c) for c in clusters(nw)) if c]
    if not (SUKUN in last or "\u0652" in last) or last[0] in "\u0627\u0648\u064a\u0649\u0645" or len(ncl) < 3:
        return
    if ncl[1][0] == "\u0644" or DAMMA in ncl[2]:
        return  # the article (fatḥ) or a ḍamm third letter (_iltiqa's cases)
    yield Occ("iltiqa_sakinayn_kasr", wid, nid)


def _find_imala_adra(x: _Word) -> Iterator[Occ]:
    """imala_adra: the imālah table's word of that case, in any of its forms."""
    wid, w, nid, cls = x.wid, x.w, x.nid, x.cls
    # أدرى wherever and however it comes (wafi 285: «حيث ورد وكيف نزل», ولا أدراكم and وما أدراك its examples)
    if re.match("^[وف]?ل?(?:ا|أ)دري(?:كم|ك|كما)$", _plain(w)) and any(c[0] == "\u0631" for c in cls):
        yield Occ("imala_adra", wid, nid)


def _find_madd_lazim_haraka(x: _Word) -> Iterator[Occ]:
    """madd_lazim_haraka: the mīm of the opening letters before a word that moves it with a ḥarakah not its own."""
    wid, w, nid, nw = x.wid, x.w, x.nid, x.nw
    # الٓمٓ before ٱللَّهُ (3:1) or أَحَسِبَ (29:1): the mīm's madd before a ḥarakah not its own (wafi 80-81)
    if _plain(w) == "الم" and nw and _plain(nw) in ("\u0627\u0644\u0644\u0647", "\u0627\u062d\u0633\u0628", "\u0623\u062d\u0633\u0628"):
        yield Occ("madd_lazim_haraka", wid, nid)


def _find_imala_fawatih_ra(x: _Word) -> Iterator[Occ]:
    """imala_fawatih_ra: the alif of the rāʾ's name in the two openings that have it."""
    wid, w, nid = x.wid, x.w, x.nid
    # the fawātiḥ الر / المر: the alif of the rāʾ's name (wafi 284)
    if _plain(w) in ("الر", "المر"):
        yield Occ("imala_fawatih_ra", wid, nid)


# The alif of a letter's name in the openings other than الر / المر (wafi 284-285; idah 141, 144): the letter's cluster in the
# word, by the opening's letters. data/usul/imala.yaml's cases imala_fawatih_ta … _ha_mim (thaw of 2026-12-07, usul_problems
# imala_fawatih_letters: the engine had tilted none of them).
FAWATIH_LETTERS = {
    "\u0643\u0647\u064a\u0639\u0635": (("imala_fawatih_ha_maryam", 1), ("imala_fawatih_ya_maryam", 2)),  # كهيعص
    "\u0637\u0647": (("imala_fawatih_ta", 0), ("imala_fawatih_ha_taha", 1)),  # طه
    "\u0637\u0633\u0645": (("imala_fawatih_ta", 0),),  # طسم (al-Shuʿarāʾ, al-Qaṣaṣ)
    "\u0637\u0633": (("imala_fawatih_ta", 0),),  # طس (al-Naml)
    "\u064a\u0633": (("imala_fawatih_ya_yasin", 0),),  # يس
    "\u062d\u0645": (("imala_fawatih_ha_mim", 0),),  # حم (40-46)
}


def _find_imala_fawatih_letters(x: _Word) -> Iterator[Occ]:
    """imala_fawatih_ta, _ya_yasin, _ya_maryam, _ha_maryam, _ha_taha, _ha_mim: the letter whose name's alif is tilted."""
    wid, w, nid = x.wid, x.w, x.nid
    if wid.split(":")[1:] == ["1", "1"]:  # an opening is the sūrah's first word
        for cat, k in FAWATIH_LETTERS.get(_plain(w), ()):
            yield Occ(cat, wid, nid, at=k)


def _find_hamzatayn_wasl(x: _Word) -> Iterator[Occ]:
    """hamzatayn_wasl: the article's hamzat al-waṣl after the istifhām's hamzah."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # the article's hamzat al-waṣl after the istifhām's hamzah: ءَ + آ + the lām (wafi 87)
    if len(cls) > 2 and cls[0][0] == "ء" and cls[1][0] == "ا" and MADDAH in cls[1] and cls[2][0] == "ل":
        yield Occ("hamzatayn_wasl", wid, nid)


def _find_silah_ha(x: _Word) -> Iterator[Occ]:
    """silah_ha: the pronoun hāʾ after a sākin before a mutaḥarrik; silah_ha_mutaharrik: between two mutaḥarriks."""
    wid, w, nid, nw, cls, last = x.wid, x.w, x.nid, x.nw, x.cls, x.last
    # ṣilah of the pronoun hāʾ after a sākin, before a mutaḥarrik (wafi 68, the fourth state: فيه هدى، اجتباه وهداه،
    # عقلوه; its sākin is any letter: «منه اسمه» is its second state): after a madd letter (ي و ا ى, a dagger alif)
    # or a letter with sukūn. Not a hāʾ of the root (wafi 68: a root hāʾ is not the pronoun; its examples نفقه، ينته): وجه،
    # إله، الله. Guard 4 (2026-12-02) found the sukūn and dagger-alif cases missing (منهُۥ, أنزلناهُۥ in KFGQPC's al-Bazzī).
    prev = cls[-2] if len(cls) >= 2 else ""
    if last[0] == "ه" and (KASRA in last or DAMMA in last) and len(cls) >= 2 and nw and not nw.startswith("ٱ") \
            and ((prev[0] in "يواى" and not set(prev[1:]) & VOWELS) or SUKUN in prev or DAGGER in prev
                 or (SHADDA in last and prev[0] == "\u0647" and not set(prev[1:]) & VOWELS)) \
            and not ROOT_HA.search(_plain(w)):
        # (يُوَجِّههُّ 16:76: the root hāʾ, sākin, merged into the pronoun's: a hāʾ after a sākin, wafi 68's fourth state; usul debt)
        yield Occ("silah_ha", wid, nid)
    # the hāʾ between two mutaḥarriks with no ṣilah written: Ḥafṣ's text writes the ṣilah wherever it stands so (wafi 68, the
    # third state, every qāriʾ), so this is a farsh text that gave the next word a mutaḥarrik start (Abū ʿAmr's به ءآلسحر
    # 10:81, KFGQPC's al-Dūrī بِهِۦٓ; batch 2), or a listed word (silah_ha_listed, its own wujūh)
    elif last[0] == "ه" and (KASRA in last or DAMMA in last) and len(cls) >= 2 and nw and not nw.startswith("ٱ") \
            and SMALL_WAW not in last and SMALL_YEH not in last and set(prev[1:]) & {FATHA, DAMMA, KASRA} \
            and SUKUN not in prev and DAGGER not in prev and not ROOT_HA.search(_plain(w)) \
            and (ncl0 := next((c for c in (_core(c) for c in clusters(nw)) if c), "")) and set(ncl0[1:]) & VOWELS:
        yield Occ("silah_ha_mutaharrik", wid, nid)


def _find_ibdal_sakin(x: _Word) -> Iterator[Occ]:
    """ibdal_sakin: a hamzah with sukūn inside the word (one occurrence per word)."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # hamza with sukun inside a word
    # (on a seat, on a tatweel: يَسۡتَـۡٔذِنُكَ, or on the line: فَٱدَّٰرَٰءۡتُمۡ)
    for k, c in enumerate(cls):
        if k and SUKUN in c and (c[0] in "أؤئ" or c[0] == "ء" or (c[0] == "\u0640" and HAMZA_ABOVE in c)):
            yield Occ("ibdal_sakin", wid, nid)
            break


def _find_naql(x: _Word) -> Iterator[Occ]:
    """naql and sakt_al: the article's sākin lām before a hamzah."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # naql on the article: (prefix) ٱلۡ + hamza (the hamzah on a tatweel too: ٱلۡـَٰٔنَ; and لِلۡ, the preposition's lām
    # before the article, whose alif is not written: لِلۡإِيمَٰنِ)
    for k in range(len(cls) - 1):
        if cls[k][0] == "ل" and k and (cls[k - 1][0] in "ٱل" or (k == 2 and cls[0][0] == "ء" and cls[1][0] == "ا")) \
                and SUKUN in cls[k] and \
                (cls[k + 1][0] in HAMZA_START or (cls[k + 1][0] == "\u0640" and HAMZA_ABOVE in cls[k + 1])):
            yield Occ("naql", wid, nid)
            yield Occ("sakt_al", wid, nid)
            break


def _find_idgham_kabir(x: _Word) -> Iterator[Occ]:
    """idgham_kabir: the word's last letter the same as the next word's first, or merging into it (idgham_kabir_mim too)."""
    wid, w, nid, nw, cls, last = x.wid, x.w, x.nid, x.nw, x.cls, x.last
    # idgham kabir: same letter at the end of this word and the start of the next, both moving
    if nw:
        ncl = [c for c in (_core(c) for c in clusters(nw)) if c]
        ml = cls[-2] if _silah_goes(cls) else last  # (a hāʾ's ṣilah is not counted: جَاوَزَهُۥ هُوَ)
        ms = _mithlayn_stops()  # (the table's four stops: wafi 54-55)
        l1 = "ت" if ml[0] == "ة" and _mithlayn_rule("taa_marbutah") == "like_letters" else ml[0]
        hamzah = _mithlayn_rule("hamzah") == "excluded" and l1 in "ءأإؤئآ"
        if ncl and l1 == ncl[0][0] and not hamzah and set(ml[1:]) & {FATHA, DAMMA, KASRA} and ml[0] not in "اى" \
                and not ("tanwin" in ms and (set(ml[1:]) & TANWIN or _iqlab_tanwin(ml))) and not ("shadda" in ms and SHADDA in ml) \
                and not ({"taa_mukhbir", "taa_mukhatab"} & ms and _pronoun_taa(cls)):
            yield Occ("idgham_kabir", wid, nid)  # (a vowelled wāw or yāʾ too: هُوَ وَ, يَأۡتِيَ يَوۡمٞ, wafi 57-58)
        elif ncl and (kind := _mutaqarib(wid, nid, w, cls, ncl)):
            yield Occ(kind, wid, nid, case="mutaqāribayn" if kind == "idgham_kabir" else None)


def _find_idgham_kabir_word(x: _Word) -> Iterator[Occ]:
    """idgham_kabir_word: two letters that merge inside one word (the table's in_word rows)."""
    wid, nid, cls = x.wid, x.nid, x.cls
    if _word_pair(wid, cls) is not None:
        yield Occ("idgham_kabir_word", wid, nid)


def _find_sakt_huruf(x: _Word) -> Iterator[Occ]:
    """sakt_huruf: the letters of a sūrah's opening, an āyah's first word written with no mark."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # the letters of a sūrah's opening (الٓمٓ، طه، يسٓ، صٓ، حمٓ، عٓسٓقٓ …): an āyah's first word written with no vowel, sukūn,
    # shaddah or dagger alif, the letters read by their names (the Ḥafṣ text has exactly the twenty-nine openings and عٓسٓقٓ
    # 42:2 so; idah 188: a single letter too, «سواء كانت على حرف واحد، نحو ق، ص»). Was: every letter with a maddah or a bare
    # alif, which left out الر، المر، كهيعص، طه، طسم، طس، يس، حم، عسق، ص، ق، ن (thaw 2026-12-04, usul_problems sakt_huruf_openings)
    if wid.endswith(":1") and not any(set(c[1:]) & (VOWELS | {SUKUN, "\u0652", SHADDA, DAGGER}) for c in cls):
        yield Occ("sakt_huruf", wid, nid)


def _find_badal(x: _Word) -> Iterator[Occ]:
    """badal: a hamzah followed by a madd (one occurrence per word)."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # badal: a hamza followed by a madd (أٓ, or ءَا)
    for k, c in enumerate(cls):
        if c[0] in "\u0621\u0623" and (MADDAH in c or (FATHA in c and k + 1 < len(cls) and cls[k + 1] == "\u0627")):
            yield Occ("badal", wid, nid)
            break


def _find_naql_word(x: _Word) -> Iterator[Occ]:
    """naql_word: a word starting with a hamzah after a word ending in a sākin consonant or a tanwīn."""
    words, i, wid, nid, cls = x.words, x.i, x.wid, x.nid, x.cls
    # naql across words: a word starting with hamza after a word ending in a sakin consonant or
    # tanwin (عَذَابٌ أَلِيمٌ, خَلَوۡاْ إِلَىٰ); not after a long vowel
    # (ءَا, the hamzah on the line before its alif: مَنۡ ءَامَنَ, too)
    # (and the first of two hamzahs at a word's start: قُلۡ ءَأَنتُمۡ، قُلۡ ءَآلذَّكَرَيۡنِ, Warsh, wafi 104)
    if i and (cls[0][0] in "\u0623\u0625" or (cls[0][0] == "\u0621" and len(cls) > 1 and
                                              (cls[1] == "\u0627" or cls[1][0] in "\u0623\u0622" or cls[1].startswith("\u0627\u0653")))) \
            and set(cls[0][1:]) & {FATHA, DAMMA, KASRA}:
        pcl = [c for c in (_core(c) for c in clusters(words[i - 1][1])) if c]
        if pcl:
            plast = pcl[-1]
            if plast[0] == "\u0627" and len(pcl) >= 2 and not set(plast[1:]) & VOWELS:
                plast = pcl[-2]  # a silent alif after waw (خَلَوۡاْ)
            elif plast[0] == "\u0649" and len(pcl) >= 2 and not set(plast[1:]) & VOWELS and set(pcl[-2][1:]) & TANWIN:
                plast = pcl[-2]  # a tanwīn on the letter before a final ى (هُدًى أَوۡ 34:24, مُّسَمًّىۚ إِنَّ 39:42; usul debt)
            if (SUKUN in plast or set(plast[1:]) & TANWIN) and MADDAH not in plast:
                yield Occ("naql_word", wid, nid)
            elif _plain(words[i - 1][1]) == "الم" and MADDAH in plast:
                # the mīm of الٓمٓ (its name's last letter, sākin) before أَحَسِبَ 29:2: Warsh's naql, the mīm then with madd or
                # qaṣr (wafi 81 «ومثل ذلك الم أحسب الناس … فى مذهب ورش لأنه ينقل حركة همزة أحسب إلى الميم»; wafi 104; usul debt)
                yield Occ("naql_word", wid, nid)


def _find_naql_word_joined(x: _Word) -> Iterator[Occ]:
    """naql_word inside one written word: the sākin wāw of a particle joined to the word after it."""
    wid, w, nid, cls = x.wid, x.w, x.nid, x.cls
    # أَوۡ joined to the next word in a farsh text (أَوۡأَمِنَ 7:98, Nāfiʿ's): the naql across the join (Warsh, wafi 104)
    if len(cls) > 3 and _plain(w).startswith("او") and cls[1][0] == "\u0648" and SUKUN in cls[1] and cls[2][0] in "\u0623\u0625":
        yield Occ("naql_word", wid, nid, at=1)


def _find_hamzatayn(x: _Word) -> Iterator[Occ]:
    """hamzatayn: two hamzahs at the start of a word."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # two hamzas at the start of a word (ءَأَنذَرۡتَهُمۡ)
    # (the second maksūrah or maḍmūmah too: أَئِنَّكُمۡ, أَؤُنَبِّئُكُم, أَءُنزِلَ; cases.refine)
    if len(cls) >= 2 and cls[0][0] in "\u0621\u0623" and FATHA in cls[0] and cls[1][0] in "\u0621\u0623\u0625\u0624\u0626" \
            and set(cls[1][1:]) & {FATHA, DAMMA, KASRA}:
        yield Occ("hamzatayn", wid, nid)


def _find_hamzatayn_kal(x: _Word) -> Iterator[Occ]:
    """hamzatayn_kal_*: two hamzahs at the meeting of two words."""
    wid, nid, nw, cls = x.wid, x.nid, x.nw, x.cls
    # two hamzahs at the meeting of two words (data/usul/hamzatayn_kalimatayn_*.yaml, wafi 91-96, idah 96-98)
    if nw and (cat := _hamzatayn_kal(cls, nw)):
        yield Occ(cat, wid, nid)


def _find_idgham_ghunna(x: _Word) -> Iterator[Occ]:
    """idgham_ghunna: a nūn sākinah or tanwīn before a yāʾ or wāw written without a shaddah."""
    wid, nid, nw, last, tanwin = x.wid, x.nid, x.nw, x.last, x.tanwin
    # idgham of nun sakinah / tanwin into ya' or waw, which Hafs writes without a shadda
    bare_nun = last == "\u0646"
    if nw and (tanwin or bare_nun):
        ncl = [c for c in (_core(c) for c in clusters(nw)) if c]
        if ncl and ncl[0][0] in "\u064a\u0648" and SHADDA not in ncl[0]:
            yield Occ("idgham_ghunna", wid, nid)


def _find_imala_ra(x: _Word) -> Iterator[Occ]:
    """imala_ra: an alif (or dagger alif) before a final rāʾ with kasrah."""
    wid, w, nid, cls = x.wid, x.w, x.nid, x.cls
    # imalah: alif (or dagger alif) before a final ra' with kasra (أَبۡصَٰرِهِمۡ, ٱلنَّارِ)
    for k in range(len(cls) - 1):
        alif_here = DAGGER in cls[k] or (k + 1 < len(cls) and cls[k + 1] == "\u0627")
        ra_at = k + 1 if DAGGER in cls[k] else k + 2
        if alif_here and ra_at < len(cls) and cls[ra_at][0] == "\u0631" and (KASRA in cls[ra_at] or set(cls[ra_at][1:]) & {"\u064d", "\u0656", "\u08f2"}) \
                and not (ra_at + 1 < len(cls) and SUKUN in cls[ra_at + 1]) \
                and not re.fullmatch("[وفل]?\u0627\u0644\u062c\u0648\u0627\u0631|[وف]?\u062a\u0645\u0627\u0631", _plain(w)) \
                and not any(set(c[1:]) & (TANWIN | {"\u06e2", "\u06ed"}) for c in cls[ra_at + 1:]) \
                and (all(c[0] in "\u0647\u0645\u0643\u06e5" for c in cls[ra_at + 1 :])
                     or _PRONOUN.match("".join(c[0] for c in cls[ra_at + 1:] if c[0] not in (SMALL_WAW, SMALL_YEH)))):
            # (not a root letter after the rāʾ, sākin: وَشَارِكۡهُمۡ 17:64; not الجوار nor تمار (18:22), whose rāʾ is «متوسطة» once the yāʾ is dropped, wafi 151-152;
            # usul debt)
            # (an attached pronoun after the rāʾ: «كأبصارهم … حمارك», the Shāṭibiyyah 322 as idah 140 quotes it; ها، نا too;
            # not a root letter with a tanwīn, تَارِكُۢ 11:12, batch 2)
            yield Occ("imala_ra", wid, nid)
            break


def _find_imala_nas(x: _Word) -> Iterator[Occ]:
    """imala_nas: the word of that case itself, in the genitive."""
    wid, w, nid, cls = x.wid, x.w, x.nid, x.cls
    if re.fullmatch("[وفب]?(?:\u0627\u0644|\u0644\u0644)\u0646\u0627\u0633", _plain(w)) and KASRA in cls[-1]:  # ٱلنَّاسِ in the genitive
        # (the word الناس itself, wafi 154: not ٱلۡخَنَّاسِ 114:4 or أُنَاسِۭ 17:71, which only end in its letters; usul debt)
        yield Occ("imala_nas", wid, nid)


def _find_imala_kafirin(x: _Word) -> Iterator[Occ]:
    """imala_kafirin: the word of that case, its kāf with a dagger alif."""
    wid, nid, cls = x.wid, x.nid, x.cls
    sk = "".join(c[0] for c in cls)
    if "\u0643\u0641\u0631\u064a\u0646" in sk and any(DAGGER in c and c[0] == "\u0643" for c in cls):
        yield Occ("imala_kafirin", wid, nid)  # كَٰفِرِينَ


def _find_imala_ya(x: _Word) -> Iterator[Occ]:
    """imala_ya, imala_ya_ra: the alif of dhawāt al-yāʾ (a final alif maqṣūrah, before a pronoun too, and the listed words)."""
    wid, w, nid, cls, last, tanwin = x.wid, x.w, x.nid, x.cls, x.last, x.tanwin
    if _raa_ya(w):
        return  # رَأَىٰ: the verb's own case (_find_imala_raa)
    alif_maqsura = last[0] == "\u0649" and not set(last[1:]) & VOWELS and len(cls) >= 2 and \
        (DAGGER in last or FATHA in cls[-2] or DAGGER in cls[-2])  # ٱلۡهُدَىٰ, عِيسَى, تُبۡلَى
    if alif_maqsura and not tanwin and not set(cls[-2][1:]) & TANWIN:  # dhawat al-ya'
        ra = len(cls) >= 2 and cls[-2][0] == "\u0631"  # after rāʾ (ذِكۡرَىٰ): its own rule (wafi 147-148)
        yield Occ("imala_ya_ra" if ra else "imala_ya", wid, nid)
    elif (k := _dagger_faala_pronoun(w, cls)) is not None:
        yield Occ("imala_ya", wid, nid, at=k)  # بِسِيمَٰهُمۡ (2:273): the list's fiʿlā with its alif as a dagger (wafi 141)
    elif (k := _ya_before_pronoun(cls)) is not None:
        # the same alif with an attached pronoun after it (هَدَىٰكُمۡ، ٱشۡتَرَىٰهُ، إِحۡدَىٰهُمَا): still the stem's last letter
        # (wafi 140: «عصاني»، «تولاه»، «سيماهم» among its examples of dhawāt al-yāʾ)
        yield Occ("imala_ya_ra" if cls[k - 1][0] == "\u0631" else "imala_ya", wid, nid, at=k - 1)
    elif re.fullmatch("[وف]?الحوايا", _plain(w)):
        # wafi 141: الحوايا among the faʿālā words, dhawāt al-yāʾ (not fuʿlā: Abū ʿAmr opens it)
        yield Occ("imala_ya", wid, nid, at=len(cls) - 2)
    elif last.replace(MADDAH, "") in ("\u0627", "\u0622") and len(cls) >= 2 and cls[-2][0] == "\u064a" and FATHA in cls[-2]:
        from .cases import faala  # the faʿlā words written with an alif after the yāʾ (ٱلدُّنۡيَا, ٱلۡعُلۡيَا: wafi 150)
        if faala(w):
            yield Occ("imala_ya", wid, nid)


def _find_hamz_mufrad_fa_damm(x: _Word) -> Iterator[Occ]:
    """hamz_mufrad_fa_damm: a maftūḥah hamzah, the word's fāʾ, after a ḍammah."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # a maftūḥah hamzah, the word's fāʾ, after a ḍammah (يُؤَاخِذُ، مُؤَجَّلٗا، وَٱلۡمُؤَلَّفَةِ): Warsh's wāw (wafi 99). The fāʾ: only
    # prefixes before it, the last an imperfect's or a participle's letter with ḍammah (not فُؤَاد، سُؤَال, whose hamzah is the ʿayn)
    if (k := _fa_hamzah_after_damm(cls)) is not None:
        yield Occ("hamz_mufrad_fa_damm", wid, nid, at=k)


def _find_hadhf_damm(x: _Word) -> Iterator[Occ]:
    """hadhf_damm: a maḍmūmah hamzah after a kasrah inside the word."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # a maḍmūmah hamzah after a kasrah inside the word (مُسۡتَهۡزِءُونَ، ٱلۡمُنشِـُٔونَ: on the line or on a tatweel): Abū Jaʿfar
    # drops it (idah 108, 110; the tatweel seat had been missed, usul_problems hadhf_damm_listed_not_applied)
    if any(_hamzah_letter(c) and DAMMA in c and KASRA in cls[k - 1] for k, c in enumerate(cls[1:-1], 1)):
        yield Occ("hadhf_damm", wid, nid)


def _find_imala_word_lists(x: _Word) -> Iterator[Occ]:
    """The word-list imālah categories (WORD_IMALA): a word on one of the books' lists."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # word-list imālah (the books' lists, not a rule): Ḥamzah's past verbs (wafi 150-151),
    # al-Dūrī ʿan al-Kisāʾī's words (wafi 153-154)
    # (the pronoun's ṣilah, a small wāw or yāʾ, is its own cluster and no letter of the word: وَزَادَهُۥ 2:247 (one of
    # wafi 150's examples); جَآءَهُۥ 2:275; usul_problems imala_zad_silah)
    sk_word = "".join(c[0] for c in cls if c[0] not in (SMALL_WAW, SMALL_YEH))
    for cat, rx in WORD_IMALA:
        if rx.match(sk_word):
            yield Occ(cat, wid, nid)


def _raa_ya(w: str) -> bool:
    """The past verb رأى written with a yāʾ (رَأَىٰ: 53:11, 53:18), whose alif is the verb's case (imala_raa), not dhawāt al-yāʾ."""
    return re.sub("[\u064b-\u065f\u0670\u06d6-\u06ed\u0640]", "", w) == "\u0631\u0623\u0649"


def _find_imala_raa(x: _Word) -> Iterator[Occ]:
    """imala_raa, imala_raa_sakin, imala_raa_pronoun: the past verb of that case, by what follows it."""
    wid, w, nid, nw, cls = x.wid, x.w, x.nid, x.nw, x.cls
    # رَأَىٰ written with a yāʾ (53:11, 53:18; the only two): the same verb, its rāʾ and hamzah tilted «wherever it comes»
    # (wafi 260), before a moving letter here (53:12 أَفَتُمَٰرُونَهُۥ, 53:18 مِنۡ), and at the stop too (in waṣl and at the stop;
    # budur 307: no difference between the verse end and not). Thaw of 2026-12-07, usul_problems imala_raa_ya_spelling_najm
    if _raa_ya(w):
        yield Occ("imala_raa", wid, nid)
        return
    # the past verb رَءَا (wafi 259-260): before a moving letter or, in waṣl, a sākin
    if re.fullmatch("[وف]?رءا(?:[كه]|ها|هم|ك)?", _plain(w).replace("ي", "ا")) and cls[0][0] in "روف" and nw:
        # (with a pronoun, رَءَاكَ ٱلَّذِينَ 21:36, the alif is before the pronoun's letter, a moving one: not the sākin case; usul debt)
        pron = bool(re.search("(?:ك|ه|ها|هم)$", _plain(w)))  # رَءَاكَ، رَءَاهُ: wafi 260's «مع مضمر» (Ibn Dhakwān's khulf)
        yield Occ("imala_raa_pronoun" if pron else "imala_raa_sakin" if nw.startswith("\u0671") else "imala_raa", wid, nid)


def _find_sakt_shay_lin_hamz(x: _Word) -> Iterator[Occ]:
    """sakt_al on the shīn and sākin yāʾ before a hamzah, and lin_hamz: a līn letter before a hamzah in its word."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # sakt on شَيۡء (wafi 105-106) and līn before a hamzah (شَيۡءٍ, سَوۡءَةَ)
    sk_letters = "".join(c[0] for c in cls)
    if sk_letters.startswith("\u0634\u064a") and len(cls) >= 3 and SUKUN in cls[1] and \
            (cls[2][0] in "\u0621\u0640" or "\u0654" in cls[2]):
        yield Occ("sakt_al", wid, nid)
    for k in range(1, len(cls) - 1):
        if cls[k][0] in "\u0648\u064a" and SUKUN in cls[k] and FATHA in cls[k - 1] and \
                (cls[k + 1][0] in "\u0621\u0623\u0626\u0624\u0640" and ("\u0654" in cls[k + 1] or cls[k + 1][0] != "\u0640")):
            yield Occ("lin_hamz", wid, nid)
            break


def _find_sakt_mafsul(x: _Word) -> Iterator[Occ]:
    """sakt_mafsul: a sākin or tanwīn ending the word before a hamzah starting the next."""
    wid, nid, nw, last = x.wid, x.nid, x.nw, x.last
    # sakt on a sākin at a word's end before a hamzah starting the next (مَنۡ ءَامَنَ, عَذَابٌ أَلِيمٌ)
    if nw and nw[0] in "\u0623\u0625\u0621\u0622" and (SUKUN in last or set(last[1:]) & TANWIN) and \
            last[0] not in "\u0627\u0649":
        yield Occ("sakt_mafsul", wid, nid)


def _find_muttasil(x: _Word) -> Iterator[Occ]:
    """muttasil: a maddah on a letter before a hamzah in the same word (not the inner munfaṣil's)."""
    wid, nid, cls = x.wid, x.nid, x.cls
    # muttasil: maddah on a madd letter followed by a hamza in the same word; not the alif of the vocative yāʾ or the hāʾ of
    # tanbīh, which is munfaṣil only (above; wafi 73 «يا أيها» its example of the munfaṣil; budur 28 «لأنه مد منفصل», budur 65
    # هأنتم «على مراتبهم فى المنفصل»; Eisa 2026-12-04): هَٰٓؤُلَآءِ keeps the muttaṣil of its last alif (budur 28 «مده من قبيل المتصل»)
    inner = _inner_munfasil(cls)
    for k in range(len(cls) - 1):
        if k != inner and MADDAH in cls[k] and cls[k + 1][0] in "ءئؤأ":
            yield Occ("muttasil", wid, nid)
            break


# The detectors in the order `_detect` runs them on a word (the order of its occurrences).
_DETECTORS = (
    _find_munfasil, _find_munfasil_inner, _find_silah_mim, _find_ha_mim_jam, _find_ha_jam_yaqub, _find_iltiqa_sakinayn,
    _find_iltiqa_sakinayn_kasr,
    _find_imala_adra, _find_madd_lazim_haraka, _find_imala_fawatih_ra, _find_imala_fawatih_letters,
    _find_hamzatayn_wasl, _find_silah_ha, _find_ibdal_sakin,
    _find_naql, _find_idgham_kabir, _find_idgham_kabir_word, _find_sakt_huruf, _find_badal, _find_naql_word,
    _find_naql_word_joined, _find_hamzatayn, _find_hamzatayn_kal, _find_idgham_ghunna, _find_imala_ra, _find_imala_nas,
    _find_imala_kafirin, _find_imala_ya, _find_hamz_mufrad_fa_damm, _find_hadhf_damm, _find_imala_word_lists, _find_imala_raa,
    _find_sakt_shay_lin_hamz, _find_sakt_mafsul, _find_muttasil,
)


WUJUH = {
    "munfasil": ["qasr", "tawassut", "ishba"],
    "silah_mim": ["sukun", "silah"],
    "silah_mim_hamza": ["sukun", "silah"],
    "silah_ha": ["none", "silah"],
    "silah_ha_mutaharrik": ["silah", "none"],  # data/usul/silah_ha.yaml case 0 (wafi 68: «توصل لكل القراء»)
    "ibdal_sakin": ["tahqiq", "ibdal"],
    "naql": ["none", "naql"],
    "naql_word": ["none", "naql"],
    # the plural pronoun's hāʾ and mīm (data/usul/ha_mim_jam.yaml; its cases 0, 1, 4, 5 and 3)
    "ha_jam_yaa": ["kasr_ha", "damm_ha"],
    "ha_jam_yaqub": ["kasr_ha", "damm_ha"],
    # Ruways' hāʾ after a yāʾ dropped for the jazm or the imperative (idah 56: the fifteen places, ha_mim_jam's listed entry; not
    # «يولهم» 8:16), before a mutaḥarrik or at a stop («وصلا ووقفا»); before a hamzat waṣl it is ha_jam_sakin_kasra's (thaw 2026-12-04)
    "ha_jam_dropped": ["kasr_ha", "damm_ha"],
    "ha_jam_sakin_yaa": ["kasr_ha", "damm_ha"],
    "ha_jam_sakin_kasra": ["kasr_ha", "damm_ha"],
    "mim_jam_sakin": ["damm_mim", "kasr_mim", "itbaa"],
    # yāʾāt al-iḍāfah (data/usul/ya_idafa.yaml): no detector (a yāʾ of the pronoun is told from another
    # by the book's lists, not by letters): the table's listed places give the occurrences (mushaf_data.api)
    **{c: ["opened", "sukun", "dropped"] for c in YA_IDAFA},
    # iltiqāʾ al-sākinayn (data/usul/iltiqa_sakinayn.yaml): the Ḥafṣ text has kasr, so kasr is first; the four cases are
    # the table's (a letter, a tanwīn, the wāw of أو, the lām of قل)
    **{c: ["kasr", "damm"] for c in ILTIQA},
    "iltiqa_sakinayn_kasr": ["kasr"],  # the table's case of a reading's own hamzat waṣl opening with kasr (wafi 292)
    "idgham_kabir": ["izhar", "idgham"],
    "idgham_kabir_mim": ["izhar", "ikhfa_mim"],
    "idgham_kabir_word": ["izhar", "idgham"],  # inside one word (the table's case 3: خلقكم, and مناسككم)  # case 4: the mīm before a bāʾ made sākin and hidden (أعلم بكم)
    "sakt_huruf": ["none", "sakt"],
    **{c: ["tahqiq", "isqat_ula", "tashil_ula", "ibdal_ula_waw_idgham", "tashil_thaniya", "ibdal_thaniya", "ibdal_thaniya_ya",
           "ibdal_thaniya_ishba"]
       for c in ("hamzatayn_kal_fath", "hamzatayn_kal_kasr")},
    **{f"hamzatayn_kal_d{k}": ["tahqiq", "tashil_ya", "tashil_waw", "ibdal_waw", "ibdal_ya"] for k in range(1, 6)},
    "badal": ["qasr", "tawassut", "tul"],
    "ibdal_sakin_waqf": ["tahqiq", "ibdal"],
    "hamzatayn_waqf": ["tahqiq", "tashil", "tashil_idkhal", "tahqiq_idkhal", "ibdal"],
    "hamz_waqf_final": ["tahqiq", "ibdal_madd", "ibdal_qasr", "tashil_rawm_madd", "tashil_rawm_qasr"],
    "hamz_waqf_mid": ["tahqiq", "tashil", "hadhf", "ibdal_ya"],
    "hamzatayn": ["tahqiq", "tashil", "tashil_idkhal", "tahqiq_idkhal", "ibdal", "ibdal_ula_waw"],
    "idgham_ghunna": ["ghunna", "bila_ghunna"],
    "imala_ra": ["fath", "taqlil", "imala"],
    # the alif of the rāʾ's name in الر / المر (wafi 284; idah 140-144); data/usul/imala.yaml's case imala_fawatih_ra
    "imala_fawatih_ra": ["fath", "taqlil", "imala"],
    # أدرى (wafi 285; idah 140-144): data/usul/imala.yaml's case imala_adra
    "imala_adra": ["fath", "taqlil", "imala"],
    # the alif of the other letters' names in the openings (wafi 284-285; idah 141, 144): the cases of FAWATIH_LETTERS
    **{c: ["fath", "taqlil", "imala"] for c in ("imala_fawatih_ta", "imala_fawatih_ya_yasin", "imala_fawatih_ya_maryam",
                                                "imala_fawatih_ha_maryam", "imala_fawatih_ha_taha", "imala_fawatih_ha_mim")},
    # the article's hamzat al-waṣl after the istifhām (ءَآلذَّكَرَيۡنِ، ءَآلۡـَٰٔنَ، ءَآللَّهُ: wafi 87; hamzatayn.yaml case 4): the alif with full
    # madd (Ḥafṣ's text), with qaṣr (after Nāfiʿ's naql in آلآن: the listed entry), or eased
    "hamzatayn_wasl": ["wasl_ibdal_alif", "wasl_ibdal_qasr", "wasl_tashil"],
    "imala_nas": ["fath", "imala"],
    "imala_kafirin": ["fath", "taqlil", "imala"],
    "imala_ya": ["fath", "taqlil", "imala"],
    "hadhf_damm": ["tahqiq", "hadhf"],
    "hamz_waqf_zaid": ["tahqiq", "tashil"],
    "imala_ya_ra": ["fath", "taqlil", "imala"],
    "imala_jaa_shaa": ["fath", "imala"],
    "imala_zad": ["fath", "imala"],
    "imala_fiil": ["fath", "imala"],
    "imala_duri_kisai": ["fath", "imala"],
    "imala_tawrah": ["fath", "taqlil", "imala"],
    "imala_raa": ["fath", "imala_both", "imala_hamza", "imala_rah", "taqlil_both"],
    "imala_raa_pronoun": ["fath", "imala_both", "imala_hamza", "imala_rah", "taqlil_both"],  # wafi 260 «مع مضمر»        # رأى (wafi 259-260)
    "imala_raa_sakin": ["fath", "imala_both", "imala_hamza", "imala_rah", "taqlil_both"],
    "idgham_saghir_word": ["izhar", "idgham"],
    # a yāʾ zāʾidah at the ya_zaida table's listed places: dropped (Ḥafṣ's text), kept in waṣl (a small yāʾ after the kasrah),
    # kept in both (the same in waṣl), kept at the stop only (the text unchanged in waṣl)
    "ya_zaida_listed": ["dropped", "kept_wasl", "kept_both", "kept_waqf"],
    "imala_listed": ["fath", "taqlil", "imala"],
    # the naql table's one-word entries with the hamzah inside the word after a sākin (ملء 3:91 Ibn Wardān, idah 120; ردءا 28:34,
    # wafi 109, idah 119): no naql (Ḥafṣ's text) or the naql (usul_tables._naql_listed_places; thaw of 2026-12-05, third)
    "naql_listed": ["none", "naql", "naql_alif"],  # naql_alif: Abū Jaʿfar's رِدَا 28:34, the tanwīn an alif in both states (idah 119)
    # the hamzatayn table's listed words where Ḥafṣ has one hamzah (ءَامَنتُم، أَن يُؤۡتَىٰٓ): his single hamzah, or two
    "hamzatayn_listed": ["single_hamza", "tahqiq", "tashil", "ibdal_ula_waw", "ibdal", "tashil_idkhal", "isqat_ula"],  # the imālah table's listed dhawāt al-yāʾ words no detector finds
    # hamz_mufrad (data/usul/hamz_mufrad.yaml): the maftūḥah fāʾ after a ḍammah (case 0, wafi 99), and the listed words
    "hamz_mufrad_fa_damm": ["tahqiq", "ibdal_waw"],
    # (no ibdal_waw here: the case-0 row, Warsh's and Abū Jaʿfar's wāw, is hamz_mufrad_fa_damm's; a rāwī the entry doesn't
    # name reads the listed word with taḥqīq)
    "hamz_mufrad_listed": ["tahqiq", "ibdal_ya", "ibdal_ya_maftuha", "ibdal", "ibdal_ya_idgham", "hadhf_tashdid_zay", "tashil_thaniya",
                           "tashil_hadhf_ya", "tahqiq_hadhf_ya", "hamz_sakina_for_waw"],
    # the hāʾ between two mutaḥarriks at silah_ha's listed words (يؤده …, أرجه): the table's wujūh
    "silah_ha_listed": ["silah", "none", "sukun", "kasr_ha", "hamz_damm_qasr", "hamz_damm_silah", "hamz_kasr_qasr",
                        "nohamz_kasr_qasr", "nohamz_kasr_silah", "nohamz_silah", "nohamz_sukun"],
    **FEATURE_ONLY,
}
# the finer table cases (mushaf_data.cases): the same wujūh as the category they refine
WUJUH.update({"hamzatayn_maksurah": WUJUH["hamzatayn"], "hamzatayn_madmumah": WUJUH["hamzatayn"],
              "ibdal_sakin_ayn": WUJUH["ibdal_sakin"], "ibdal_sakin_lam": WUJUH["ibdal_sakin"],
              "imala_alif_tanith": WUJUH["imala_ya"], "imala_wasl_sakin": WUJUH["imala_ya"],
              "imala_wasl_sakin_ra": WUJUH["imala_ya"], "imala_ras_ay": WUJUH["imala_ya"], "imala_ras_ay_ha": WUJUH["imala_ya"]})


_SUF = "(?:وا|ت|تا)?(?:هم|هما|كم|كما|نا|ه|ها|ك|ني|هن|كن)?$"
WORD_IMALA = [(c, re.compile(r)) for c, r in [
    ("imala_jaa_shaa", "^[وف]?(?:ل)?(?:جا|شا)ء" + _SUF),          # جَآءَ, شَآءَ (past)
    ("imala_zad", "^[وف]?زاد" + _SUF),                            # زَادَ
    ("imala_fiil", "^[وف]?(?:خاب|خاف|طاب|ضاق|حاق|زاغ)" + _SUF),  # Ḥamzah's other past verbs
    ("imala_duri_kisai", "^[وف]?(?:ب|ل)?(?:(?:ء?ا)ذان(?:هم|نا)|طغين(?:هم|ه)|انصاري|سارعوا|نسارع|يسرعون|يسارعون|الباري|بارئكم|الجوار)$"),
    ("imala_tawrah", "^[وفب]?\u0671لتورىة$"),  # ٱلتَّوۡرَىٰةَ: the table's listed entry (wafi 230, idah 142-144) gives each rāwī
]]


def _imala(cat: str, cls: list[str], at: int | None = None) -> list[str]:
    """The dot below (U+065C) replaces the fatha of the letter before the alif (taqlil and imala
    are written the same way; the label tells them apart). `at`: that letter, where the detector found it inside the word."""
    def dot(k):  # (Ḥafṣ's own imālah sign U+06EA, مَجۡر۪ىٰهَا 11:41, is the same imālah: replaced, not doubled; batch 2)
        cls[k] = cls[k][0] + "".join(m for m in cls[k][1:] if m not in (FATHA, "\u06ea")) + IMALA

    if cat == "imala_listed" and re.fullmatch("[وف]?\u062a\u0631\u0627?\u0621\u0627", _plain("".join(cls))):
        # تَرَٰٓءَا 26:61 in waṣl: Ḥamzah's imālah of the rāʾ with the alif after it (wafi 146; the hamzah's is the stop's, wafi 147)
        dot(next(k for k, c in enumerate(cls) if c[0] == "\u0631"))
        return cls
    if cat == "imala_listed":  # the word's last alif (or dagger or ى) before any pronoun: its letter before takes the dot
        # the longest pronoun ending (a pronoun with its own alif too, نا، ها، هما: خَطَٰيَٰنَا 20:73, عُقۡبَٰهَا 91:15, أَحۡيَاهَا 5:32,
        # whose alif the step-by-step strip had taken for the word's: thaw of 2026-12-07, usul_problems imala_ya_alif_spelling)
        letters = lambda b: "".join(c[0] for c in cls[b:] if c[0] not in (SMALL_WAW, SMALL_YEH))  # noqa: E731
        body = next((b for b in range(1, len(cls)) if _PRONOUN.match(letters(b))), len(cls))
        # (a dagger alif on the first letter too: عَٰبِدُونَ 109:3; not the alif that carries a fatḥ tanwīn: ضِعَٰفًا 4:9, whose
        # alif after the ʿayn is the one tilted, wafi 154 «أمال ألفه التي بعد العين»; usul debt)
        ks = [k for k in range(body) if (k or DAGGER in cls[k]) and (cls[k][0] in "\u0627\u0649" or DAGGER in cls[k])
              and not (cls[k][0] == "\u0627" and k and set(cls[k - 1][1:]) & TANWIN)]
        if ks:
            k = ks[-1]
            dot(k if DAGGER in cls[k] and cls[k][0] not in "\u0627\u0649" else k - 1)
        return cls
    if at is not None:  # recomputed: an earlier transform of the word may have changed its letters (Warsh's naql: ءَاتَىٰهُ)
        k = _ya_before_pronoun(cls)
        dot(k - 1 if k is not None else at)  # (a dagger alif: `at` is its own letter, سِيمَٰ)
    elif cat in ("imala_ya", "imala_ya_ra"):
        dot(len(cls) - 2)
    elif cat in ("imala_jaa_shaa", "imala_zad", "imala_fiil"):  # the verb's alif (شَآءَ: with maddah)
        k = next((k for k in range(len(cls) - 1) if cls[k + 1][0] == "\u0627"), None)
        if k is not None:
            dot(k)
    elif cat == "imala_duri_kisai":  # the last alif or dagger alif (ءَاذَٰنِهِمۡ: after the dhāl)
        ks = [k for k in range(len(cls) - 1) if DAGGER in cls[k] or cls[k + 1] == "\u0627"]
        if ks:
            dot(ks[-1])
    elif cat == "imala_tawrah":  # the rāʾ before the alif written as yāʾ
        dot(next(k for k in range(1, len(cls)) if cls[k][0] == "\u0649") - 1)
    elif cat == "imala_nas":
        dot(len(cls) - 3)
    else:
        for k in range(len(cls) - 1):
            if DAGGER in cls[k] or cls[k + 1] == "\u0627":
                if cat == "imala_ra":
                    ra_at = k + 1 if DAGGER in cls[k] else k + 2
                    if not (ra_at < len(cls) and cls[ra_at][0] == "\u0631"):
                        continue
                dot(k)
                break
    return cls


# ---------------------------------------------------------------------------------------------
# Transforms: apply a choice (category -> wajh) to every occurrence in a list of words


def _ya_idafa(cls: list[str], wj: str) -> list[str]:
    """The word's last letter, a yāʾ al-iḍāfah, opened (a fatḥah, no sukūn or maddah of the sākin
    yāʾ), with sukūn (no fatḥah; a maddah stays: it is the madd of the sākin yāʾ), or dropped. A yāʾ
    with a shadda (إِلَيَّ) is opened already and stays."""
    k = len(cls) - 1
    while k > 0 and _core(cls[k]) == "":
        k -= 1
    c = cls[k]
    if c[0] != "\u064a" or SHADDA in c:
        return cls
    if wj == "dropped":
        return cls[:k] + cls[k + 1:]
    keep = "".join(m for m in c[1:] if m in PAUSE)
    marks = "".join(m for m in c[1:] if m not in PAUSE)
    if wj == "opened":
        marks = FATHA + "".join(m for m in marks if m not in (SUKUN, MADDAH, FATHA))
    else:
        marks = marks.replace(FATHA, "")
    cls[k] = "\u064a" + marks + keep
    return cls


def _plural_ha(cls: list[str]) -> int:
    """The index of the plural pronoun's hāʾ (the one before the final mīm)."""
    return max(k for k, c in enumerate(cls[:-1]) if c[0] == "\u0647" and cls[k + 1][0] == "\u0645")


def _sakin_takes(word: str, vowel: str) -> str:
    """The word's final sākin consonant takes `vowel` in place of its sukūn (naql across words: the
    hamzah's vowel moves back; a silent alif after a wāw is passed over: خَلَوۡاْ → خَلَوِاْ). A
    tanwīn is left as it is."""
    cl = clusters(word)
    k = len(cl) - 1
    while k > 0 and _core(cl[k]) == "":
        k -= 1
    if k > 0 and cl[k][0] == "\u0627" and not set(_core(cl[k])[1:]) & VOWELS:
        k -= 1  # the silent alif
    if SUKUN in cl[k]:
        cl[k] = cl[k].replace(SUKUN, vowel)
    return "".join(cl)


def apply(words: list[tuple[str, str]], occs: list[Occ], choice: dict[str, str]) -> dict[str, str]:
    text = {wid: w for wid, w in words}
    by_word: dict[str, list[Occ]] = {}
    for o in occs:
        by_word.setdefault(o.word, []).append(o)
    prev = None
    for wid, w in words:
        _step(text, wid, prev, by_word.get(wid, []), choice)
        prev = wid
    _madd_lazim_across(words, text)
    return text


def _step(text: dict[str, str], wid: str, prev: str | None, occs: list[Occ], choice) -> None:
    """`apply` on one word: its occurrences' transforms, in order. It reads and writes only the word, the word before (`prev`, a
    naql's vowel) and the next (`o.nxt`, a merge into it), and reads `choice` only by `get` (mushaf_data.switches relies on both)."""
    s = _Walk(text, wid, prev, choice, set())
    cls = clusters(text[wid])
    for o in occs:
        wj = choice.get(o.key) if o.key else choice.get(o.cat)
        base_cat = o.cat[: -len("_waqf")] if o.cat.endswith("_waqf") and o.cat[: -len("_waqf")] in WAQF_CATS else (o.base or o.cat)
        # the first of the category's transforms whose wajh condition holds (they return None where it does not)
        for transform in _transforms_for(o.cat, base_cat):
            changed = transform(s, o, wj, base_cat, cls)
            if changed is not None:
                cls = changed
                break
    text[wid] = "".join(cls)


class _Walk(NamedTuple):
    """One word's step in `apply`, as the transforms read it: the texts (the word's, and the next and previous words' that a
    transform may change), the word's id, the word before it, the choice, and the words a naql consumed."""
    text: dict[str, str]
    wid: str
    prev: str | None
    choice: dict[str, str]  # read only by `get` (mushaf_data.switches)
    consumed: set[str]  # the word, when its two hamzahs a naql already wrote


def _apply_munfasil(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """munfasil: qaṣr drops the maddah; tawassut and ishbāʿ give a restored final alif a maddah."""
    if wj == "qasr":
        k = o.at if o.at is not None else len(cls) - 1 if MADDAH in cls[-1] else len(cls) - 2
        cls[k] = cls[k].replace(MADDAH, "")
    elif wj in ("tawassut", "ishba") and o.at is None and cls[-1] == "\u0627":
        cls[-1] += MADDAH  # a restored alif (أَنَا before a hamzah) is a madd letter that is lengthened
    else:
        return None
    return cls


def _apply_silah_mim(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """silah_mim (silah): the mīm takes a ḍammah and a small wāw, with a maddah before a hamzah unless munfaṣil is qaṣr."""
    text, choice = s.text, s.choice
    if wj == "silah":
        madd = o.cat == "silah_mim_hamza" and choice.get("munfasil") != "qasr"
        cls[-1] = "\u0645" + DAMMA
        cls.append(SMALL_WAW + (MADDAH if madd else ""))
        if o.nxt:  # the mim no longer merges into a following mim (قُلُوبِهِمُۥ مَرَضٞ)
            ncl = clusters(text[o.nxt])
            if ncl[0][0] == "\u0645" and SHADDA in ncl[0]:
                ncl[0] = ncl[0].replace(SHADDA, "")
                text[o.nxt] = "".join(ncl)
    else:
        return None
    return cls


def _apply_ha_jam(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """ha_jam_* (damm_ha): the plural pronoun's hāʾ takes a ḍammah in place of its kasrah."""
    if wj == "damm_ha":
        k = _plural_ha(cls)
        cls[k] = cls[k].replace(KASRA, DAMMA)
    else:
        return None
    return cls


def _apply_ha_jam_yaqub(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """ha_jam_yaqub (damm_ha): the hāʾ after the sākin yāʾ takes a ḍammah in place of its kasrah."""
    if wj == "damm_ha":
        k = _yaqub_ha(cls)
        if k is not None:
            cls[k] = cls[k].replace(KASRA, DAMMA)
    else:
        return None
    return cls


def _apply_iltiqa_sakinayn(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """iltiqa_sakinayn (damm): the final consonant takes a ḍammah in place of its kasrah."""
    if wj == "damm":
        k = max(k for k, c in enumerate(cls) if _core(c))  # the final consonant takes ḍamm in place of kasr; a tanwīn is left as it is
        cls[k] = cls[k].replace(KASRA, DAMMA)
    else:
        return None
    return cls


def _apply_iltiqa_sakinayn_kasr(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """iltiqa_sakinayn_kasr (kasr): the final sākin takes a kasrah (KFGQPC's Qālūn, Warsh, al-Bazzī, Qunbul أَنِ ٱسۡرِ)."""
    if wj == "kasr":
        k = max(k for k, c in enumerate(cls) if _core(c))
        cls[k] = cls[k].replace(SUKUN, KASRA).replace("\u0652", KASRA)
    else:
        return None
    return cls


def _apply_mim_jam_sakin(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """mim_jam_sakin (kasr_mim, itbaa): the mīm before a sākin takes a kasrah or the hāʾ's vowel."""
    if wj in ("kasr_mim", "itbaa"):
        k = _plural_ha(cls)  # the mīm before it takes the hāʾ's vowel (itbāʿ), or a kasrah
        vowel = KASRA if wj == "kasr_mim" or KASRA in cls[k] else DAMMA
        cls[k + 1] = cls[k + 1].replace(DAMMA, vowel).replace(KASRA, vowel)
    else:
        return None
    return cls


def _hafs_dropped_ya(wid: str) -> bool:
    """Ḥafṣ's word ends in the kasrah of a yāʾ al-iḍāfah he drops (يَٰعِبَادِ 43:68), not in the yāʾ."""
    from .spine import words
    return bool(re.search("\u0650[\u06d6-\u06dc\u06de\u06e9]*$", words().get(wid, "")))


def _apply_ya_idafa(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """ya_idafa_*: the yāʾ al-iḍāfah opened, with sukūn (a maddah where it is then a madd) or dropped."""
    text, choice = s.text, s.choice
    if wj in ("opened", "sukun") and _hafs_dropped_ya(o.word) and KASRA in cls[-1 if _core(cls[-1]) else -2]:
        # the yāʾ Ḥafṣ drops (يَٰعِبَادِ 43:68): the reader who keeps it reads a full yāʾ after the kasrah (KFGQPC's يَٰعِبَادِي،
        # Shuʿbah's يَٰعِبَادِيَ); the pause signs go after it (usul_tables._ya_places; thaw of 2026-12-07,
        # usul_problems ya_idafa_ya_ibadi_no_letter)
        k = max(i for i, c in enumerate(cls) if _core(c))
        c = cls[k]
        keep = "".join(m for m in c[1:] if m in PAUSE)
        return cls[:k] + [c[0] + "".join(m for m in c[1:] if m not in PAUSE), "\u064a" + (FATHA if wj == "opened" else "") + keep] + \
            cls[k + 1:]
    if wj in ("opened", "sukun", "dropped"):
        cls = _ya_idafa(cls, wj)
        if wj == "sukun" and cls and cls[-1][0] == "\u064a" and MADDAH not in cls[-1]:
            k = len(cls) - 1
            if o.nxt and text[o.nxt][:1] in HAMZA_START and choice.get("munfasil") != "qasr":
                cls[k] += MADDAH  # a madd letter now, before a hamzah: a munfaṣil (يَدِيٓ إِلَيۡكَ, Shuʿbah)
            elif k and cls[k - 1] == "\u0627":
                cls[k - 1] += MADDAH  # the alif before a lāzim sākin: «ومحياي في قراءة من أسكن الياء» (wafi 79)
    else:
        return None
    return cls


def _apply_silah_ha(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """silah_ha, silah_ha_mutaharrik (silah): the pronoun hāʾ takes its small yāʾ or wāw."""
    text, choice = s.text, s.choice
    if wj == "silah":
        cls.append(SMALL_YEH if KASRA in cls[-1] else SMALL_WAW)
        if o.cat == "silah_ha_mutaharrik" and o.nxt and text[o.nxt][:1] in HAMZA_START and choice.get("munfasil") not in (None, "qasr"):
            cls[-1] += MADDAH  # the ṣilah before a hamzah is a munfaṣil (wafi 74: «به أن»), here after the farsh made it so
    else:
        return None
    return cls


def _apply_ibdal_sakin(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """ibdal_sakin (ibdal): the word's first sākin hamzah replaced by its seat letter (no seat: the madd letter of the vowel before)."""
    if wj == "ibdal":
        carrier = {"أ": "ا", "ؤ": "و", "ئ": "ي"}
        for k, c in enumerate(cls):
            if k and c[0] in carrier and SUKUN in c:
                cls[k] = carrier[c[0]] + "".join(m for m in c[1:] if m != SUKUN)
                break
            if k and SUKUN in c and (c[0] == "ء" or (c[0] == "\u0640" and HAMZA_ABOVE in c)):
                p = cls[k - 1]  # no seat: the madd letter of the vowel before; after a long alif it merges into it
                if DAGGER in p or p[0] == "\u0627":
                    del cls[k]
                else:
                    cls[k] = "\u0627" if FATHA in p else "\u0648" if DAMMA in p else "\u064a"
                break
    else:
        return None
    return cls


def _apply_naql(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """naql: the article's lām takes the hamzah's vowel and the hamzah goes."""
    choice = s.choice
    if wj == "naql":
        for k in range(len(cls) - 1):
            if cls[k][0] == "ل" and cls[k + 1][0] == "\u0640" and HAMZA_ABOVE in cls[k + 1]:
                h = cls[k + 1]  # ٱلۡـَٰٔنَ: the hamzah on a tatweel with its dagger alif: the lām takes both (ٱلَٰنَ)
                vowel = next((m for m in h[1:] if m in (FATHA, DAMMA, KASRA)), FATHA)
                cls[k] = "ل" + vowel + "".join(m for m in h[1:] if m not in (FATHA, DAMMA, KASRA, HAMZA_ABOVE))
                del cls[k + 1]
                break
            if cls[k][0] == "ل" and cls[k + 1][0] in HAMZA_START:
                h = cls[k + 1]
                vowel = next((m for m in h[1:] if m in (FATHA, DAMMA, KASRA)), FATHA)
                # after a tanwīn in waṣl the lām, moving now, takes the tanwīn's nūn merged into it: عَادًا ٱلُّاولَىٰ 53:50 (wafi 107: by the
                # rules of tajwīd, once the lām moves; KFGQPC's اَ۬لُّاولىٰ), the one such pair in the Qurʾān (thaw of 2026-12-07, usul_problems
                # naql_ada_ula_partial)
                # (the article opening the word, after its hamzat waṣl: not لِّلۡأَبۡرَارِ 3:198, whose tanwīn before merged into لِ)
                pcl = [_core(c) for c in clusters(s.text[s.prev])][-2:] if s.prev and s.text.get(s.prev) and k == 1 \
                    and cls[0][0] == "\u0671" else []
                tanwin = bool(pcl) and (bool(set(pcl[-1][1:]) & TANWIN) or (pcl[-1] in ("\u0627", "\u0649") and len(pcl) > 1
                                                                          and bool(set(pcl[-2][1:]) & TANWIN)))
                cls[k] = "ل" + (SHADDA if tanwin else "") + vowel
                rest = "".join(m for m in h[1:] if m not in (FATHA, DAMMA, KASRA))
                if choice.get("badal") == "qasr":
                    rest = rest.replace(MADDAH, "")  # the badal's qasr shows once the hamza is gone
                cls[k + 1] = "ا" + rest  # otherwise the maddah stays (badal)
                break
    else:
        return None
    return cls


def _hafs_small_zaida(wid: str) -> bool:
    """Ḥafṣ's word keeps its yāʾ zāʾidah written small after the kasrah (ءَاتَىٰنِۦَ 27:36), not a pronoun's ṣilah a reading adds."""
    from .spine import words
    return bool(re.search("\u0650\u06e6\u064e?[\u06d6-\u06dc\u06de\u06e9]*$", words().get(wid, "")))


def _apply_ya_zaida(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """ya_zaida_listed: a kept yāʾ zāʾidah, a small yāʾ after the last letter."""
    text, choice = s.text, s.choice
    k = max(i for i, c in enumerate(cls) if _core(c))
    if wj and cls[k][0] == SMALL_YEH and _hafs_small_zaida(o.word):
        # a zāʾidah Ḥafṣ keeps, written small and opened in waṣl (ءَاتَىٰنِۦَ 27:36, wafi 195, idah 185): who drops it, in this state,
        # reads without it; who keeps it at a stop reads it sākin (thaw of 2026-12-07, usul_problems ya_zaida_places_not_applied)
        kept = wj in ("kept_wasl", "kept_both") and o.nxt or wj in ("kept_both", "kept_waqf") and not o.nxt
        pause = "".join(m for m in cls[k] if m in PAUSE)
        if not kept:
            cls = cls[:k - 1] + [cls[k - 1] + pause] + cls[k + 1:]
        elif not o.nxt:
            cls[k] = cls[k].replace(FATHA, "")
        else:
            return None
        return cls
    if (wj in ("kept_wasl", "kept_both") and o.nxt or wj in ("kept_both", "kept_waqf") and not o.nxt):
        # (at a stop, `o.nxt` None: the yāʾ kept «في الحالين» or «وقفا» stays, Yaʿqūb's مَتَابِ 13:30, Ibn Kathīr's ٱلۡمُتَعَالِ 13:9;
        # the engine had dropped every zāʾidah at a stop: checks.usul_listed, 2026-12-02)
        k = max(i for i, c in enumerate(cls) if _core(c))  # the yāʾ after the last letter's kasrah, with the munfaṣil's maddah
        madd = bool(o.nxt) and text[o.nxt][:1] in HAMZA_START and choice.get("munfasil") != "qasr"
        pause = "".join(m for m in cls[k] if m in PAUSE)
        cls[k] = "".join(m for m in cls[k] if m not in PAUSE)
        cls.insert(k + 1, SMALL_YEH + (MADDAH if madd else "") + pause)
    else:
        return None
    return cls


def _apply_hamz_mufrad_fa_damm(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """hamz_mufrad_fa_damm (ibdal_waw): the hamzah on its wāw becomes the wāw."""
    if wj == "ibdal_waw":
        k = next((k for k, c in enumerate(cls) if k and c[0] == "\u0624" and FATHA in c), None)
        if k is not None:
            cls[k] = "\u0648" + cls[k][1:]
    else:
        return None
    return cls


def _apply_hamz_mufrad_listed(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """hamz_mufrad_listed: a listed word's hamzah eased, kept or eased with the yāʾ after it dropped, or changed (_hamz_mufrad)."""
    if wj == "tashil_thaniya":
        # Abū Jaʿfar's tas-hīl of the word's second hamzah, إسرائيل and كأين (his كائن, a farsh text) wherever (idah 112): on a
        # yāʾ seat the seat with the tas-hīl sign (وَكَآي۬ن); with no seat the standalone dot with its vowel (إِسۡرَٰٓـِ۬يلَ)
        k = max((i for i, c in enumerate(cls) if i and (c[0] in "\u0621\u0626" or (c[0] == "\u0640" and HAMZA_ABOVE in c))),
                default=None)
        if k is not None:
            vowel = "".join(m for m in cls[k][1:] if m in VOWELS)
            cls[k] = ("\u064a" + TASHIL) if cls[k][0] == "\u0626" else ("\u0640" + vowel + TASHIL)
    elif wj in ("tashil_hadhf_ya", "tahqiq_hadhf_ya"):
        # اللائي (idah 111-114): the yāʾ after the hamzah dropped; Abū Jaʿfar eases the hamzah in waṣl (the standalone dot with
        # its kasrah), Yaʿqūb keeps it (usul debt, the twelve's audit)
        k = max(i for i, c in enumerate(cls) if c[0] == "\u0640" or "\u0654" in c or c[0] in "\u0621\u0626")
        if wj == "tashil_hadhf_ya":
            cls[k] = "\u0640" + KASRA + TASHIL
        cls = cls[:k + 1] + [c for c in cls[k + 1:] if c[0] not in "\u064a\u0649"]
    elif wj == "hamz_sakina_for_waw":
        # Qālūn's ٱلُؤۡلَىٰ 53:50 with the naql: a sākin hamzah in place of the wāw (wafi 108, budur 308; KFGQPC اَ۬لُّاؤْلَىٰ; thaw
        # of 2026-12-07, usul_problems naql_ada_ula_partial)
        k = next((i for i, c in enumerate(cls) if i and c[0] == "\u0648" and not set(c[1:]) & (VOWELS | {SHADDA})), None)
        if k is None:
            return None
        cls[k] = "\u0624" + SUKUN + "".join(m for m in cls[k][1:] if m in PAUSE)
    elif wj not in (None, "tahqiq"):
        cls = _hamz_mufrad(cls, wj)
    else:
        return None
    return cls


def _apply_hamzatayn_listed(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """hamzatayn_listed: the word where Ḥafṣ has one hamzah read with two (or, isqat_ula, his two read with one)."""
    if wj == "isqat_ula" and cls[0][0] == "\u0621" and TASHIL in cls[1]:
        # Hishām's أَعۡجَمِيّٞ 41:44: the first (the istifhām's) dropped, the second with taḥqīq (wafi 85, budur 284; thaw of 2026-12-07)
        return ["\u0623" + FATHA] + cls[2:]
    if wj in ("tahqiq", "tashil", "ibdal_ula_waw", "ibdal", "tashil_idkhal"):
        # Ḥafṣ's ءَا (ءَامَنتُم) or أَ (أَن): the istifhām's hamzah first (a wāw after فرعون: Qunbul, wafi 86), then the
        # word's own: taḥqīq or tas-hīl on its alif seat (KFGQPC: ءَأَٰمَنتُم، ءَاٰ۬مَنتُم، ءَا۬ن)
        first = "\u06e5" + FATHA if wj == "ibdal_ula_waw" else "\u0621" + FATHA
        if cls[0][0] == "\u0621" and TASHIL in cls[1]:  # Ḥafṣ's own eased second hamzah, ءَا۬عۡجَمِيّٞ 41:44: no third alif (wafi 85)
            # (Warsh's ibdāl, wafi 84: a long alif, with the maddah before the sākin that follows)
            second = ("\u0623" + FATHA) if wj == "tahqiq" else ("\u0627" + MADDAH) if wj == "ibdal" else ("\u0627" + TASHIL)
            if wj == "tashil_idkhal":  # Abū Jaʿfar: «يسهل الثانية مطلقا، ويدخل بينهما ألفا» (idah 88)
                first += DAGGER
            cls = [first, second] + cls[2:]
        elif cls[0][0] == "\u0621":  # ءَا…
            second = ("\u0623" + FATHA + DAGGER) if wj == "tahqiq" else ("\u0627" + DAGGER + TASHIL)
            cls = [first, second] + cls[2:]
        else:  # أَ…
            second = ("\u0623" + FATHA) if wj == "tahqiq" else ("\u0627" + TASHIL)
            cls = [first, second] + cls[1:]
    else:
        return None
    return cls


def _apply_silah_ha_listed(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """silah_ha_listed: a listed pronoun hāʾ under its wajh (_silah_listed)."""
    text, choice = s.text, s.choice
    if wj:
        cls = _silah_listed(cls, wj, bool(o.nxt and text[o.nxt][:1] in HAMZA_START and choice.get("munfasil") != "qasr"))
    else:
        return None
    return cls


def _apply_idgham_saghir_word(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """idgham_saghir_word (idgham): a sākin letter merged into the tāʾ after it in the same word."""
    if wj == "idgham":
        # a sākin ث ذ د before the tāʾ of the same word merges into it (لَبِثۡتَ → لَبِثتَّ; wafi 136-137)
        for k in range(len(cls) - 1):
            if cls[k][0] in "ثذد" and SUKUN in cls[k] and cls[k + 1][0] == "ت":
                cls[k] = cls[k].replace(SUKUN, "")
                cls[k + 1] = cls[k + 1][0] + SHADDA + cls[k + 1][1:]
                break
    else:
        return None
    return cls


def _apply_idgham_kabir_word(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """idgham_kabir_word (idgham): of two letters inside the word, the first loses its vowel and the second takes a shaddah."""
    wid = s.wid
    if wj == "idgham" and (k := _word_pair(wid, cls)) is not None:
        cls[k] = "".join(c for c in cls[k] if c not in VOWELS)
        cls[k + 1] = cls[k + 1][0] + SHADDA + cls[k + 1][1:]
    else:
        return None
    return cls


def _apply_idgham_kabir_mim(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """idgham_kabir_mim (ikhfa_mim): the mīm loses its vowel."""
    if wj == "ikhfa_mim":
        cls[-1] = "".join(c for c in cls[-1] if c not in VOWELS)  # the mīm loses its vowel, no shaddah on the bāʾ
    else:
        return None
    return cls


def _apply_idgham_kabir(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """idgham_kabir (idgham): the last letter loses its vowel and the next word's first takes a shaddah."""
    text = s.text
    if wj == "idgham" and o.nxt:
        if _silah_goes(cls):
            cls = cls[:-2] + [cls[-2] + "".join(m for m in cls[-1] if m in PAUSE)]  # the mudgham hāʾ's ṣilah goes (idgham_kabir `silah`)
        cls[-1] = "".join(c for c in cls[-1] if c not in VOWELS)
        ncl = clusters(text[o.nxt])
        ncl[0] = ncl[0][0] + SHADDA + ncl[0][1:]
        text[o.nxt] = "".join(ncl)
    else:
        return None
    return cls


def _apply_naql_word(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """naql_word (naql): the hamzah's vowel moves to the sākin before it, in the word before or inside the word, and the hamzah goes."""
    text, wid, prev, choice, consumed = s.text, s.wid, s.prev, s.choice, s.consumed
    if wj == "naql" and o.at is not None:
        k = o.at  # inside the word: the sākin takes the hamzah's vowel, the hamzah goes (its alif seat stays)
        vowel = "".join(m for m in cls[k + 1][1:] if m in (FATHA, DAMMA, KASRA))
        cls[k] = cls[k].replace(SUKUN, vowel)
        cls[k + 1] = "\u0627" + "".join(m for m in cls[k + 1][1:] if m not in (FATHA, DAMMA, KASRA))
    elif wj == "naql" and not (prev and text[prev].rstrip("\u0653").endswith((SMALL_WAW, SMALL_YEH))):
        # (no naql after a word that now ends in a silah madd: ءَأَنذَرۡتَهُمُۥٓ أَمۡ)
        w0 = cls[0]
        vowel = "".join(m for m in cls[0][1:] if m in (FATHA, DAMMA, KASRA))
        if w0[0] == "\u0621" and len(cls) > 1 and (cls[1][0] in "\u0623\u0622" or cls[1].startswith("\u0627\u0653")):
            # the first of two hamzahs moves its vowel back and goes; the second keeps the rāwī's hamzatayn wajh
            hw = choice.get("hamzatayn")
            rest1 = "".join(m for m in cls[1][1:] if m not in (FATHA, DAMMA, KASRA, MADDAH))
            cls = [("\u0627" + MADDAH if hw == "ibdal" else "\u0627" + TASHIL if hw == "tashil" else cls[1]) + rest1] + cls[2:]
            consumed.add(wid)
            if prev:
                text[prev] = _sakin_takes(text[prev], vowel)
            return cls
        rest = "".join(m for m in cls[0][1:] if m not in (FATHA, DAMMA, KASRA))
        cls[0] = "\u0627" + vowel + rest  # the hamza goes; the word before takes its vowel
        if cls[0][0] == "\u0627" and w0[0] == "\u0621":  # ءَا: the alif that was after it is its madd letter
            cls[0:2] = ["\u0627" + DAGGER + rest]
        if prev:
            text[prev] = _sakin_takes(text[prev], vowel)
    else:
        return None
    return cls


def _apply_hamzatayn(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """hamzatayn: two hamzahs at a word's start, the second eased or changed, an alif between them, or the first a wāw."""
    wid, consumed = s.wid, s.consumed
    if wj not in (None, "tahqiq") and wid not in consumed:
        first, second = cls[0], cls[1]
        if wj in ("tashil_idkhal", "tahqiq_idkhal"):
            first = first + DAGGER  # idkhal: an alif between the two hamzas
        if wj == "ibdal_ula_waw":
            # Qunbul's «وإليه النشور وأمنتم» (67:16): the first a wāw in waṣl, the second eased (wafi 86), as his 7:123
            first = "\u06e5" + FATHA
        if wj in ("tashil", "tashil_idkhal", "ibdal_ula_waw"):
            # the second hamza softened, written on the seat of its vowel (KFGQPC al-Bazzī: أَو۬نَبِّئُكُمُۥ 3:15)
            second = ("\u064a" if KASRA in cls[1] else "\u0648" if DAMMA in cls[1] else "\u0627") + TASHIL
        elif wj == "ibdal":
            # the second hamza turned into a long alif; its maddah only before a sākin (ءَآنذَرۡتَهُمۡ: a lāzim madd), not
            # before a mutaḥarrik (ءَالِدُ 11:72, KFGQPC's Warsh; batch 2)
            nx = cls[2] if len(cls) > 2 else ""
            second = "\u0627" + (MADDAH if not nx or SUKUN in nx or SHADDA in nx or not set(nx[1:]) & VOWELS else "")
        cls[0], cls[1] = first, second
    else:
        return None
    return cls


def _apply_hamzatayn_kal(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """hamzatayn_kal_*: two hamzahs across two words under the wajh (_hamzatayn_kal_apply)."""
    text, choice = s.text, s.choice
    if wj not in (None, "tahqiq") and o.nxt:
        ncl = clusters(text[o.nxt])
        tail = [cls.pop()] if _rasm_alif(cls) else []
        cls, ncl = _hamzatayn_kal_apply(cls, ncl, wj, choice.get("munfasil") == "qasr")
        cls = cls + tail
        text[o.nxt] = "".join(ncl)
    else:
        return None
    return cls


def _apply_hamz_waqf_final(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """hamz_waqf_final: the final hamzah at a stop dropped (the madd before it kept or shortened) or eased with rawm."""
    if wj not in (None, "tahqiq"):
        h = cls[-1]
        vowel = "".join(m for m in h[1:] if m in VOWELS)
        cls = cls[:-1]
        if wj.endswith("qasr"):
            cls[-1] = cls[-1].replace(MADDAH, "")
        if wj.startswith("tashil"):
            cls.append("\u0640" + vowel + TASHIL)  # the softened hamza with rawm of its vowel
    else:
        return None
    return cls


def _apply_hamz_waqf_mid(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """hamz_waqf_mid, hadhf_damm: a hamzah inside the word eased, dropped, or turned into a yāʾ."""
    if wj not in (None, "tahqiq") and \
            (k := next((k for k, c in enumerate(cls) if k and (c[0] == "\u0621" or o.cat == "hadhf_damm" and _hamzah_letter(c))
                        and set(c[1:]) & VOWELS), None)):
        # (None once another category has already dropped the hamza)
        vowel = "".join(m for m in cls[k][1:] if m in VOWELS)
        if wj == "tashil":
            cls[k] = "\u0640" + TASHIL
        elif wj == "hadhf" and o.cat == "hadhf_damm" and DAMMA in vowel and FATHA in cls[k - 1]:
            # a maḍmūmah after a fatḥah: the hamzah goes, the letter before keeps its fatḥah and the wāw after is sākin
            # (idah 108 «مع بقاء ما قبلها بحاله … يَطَوْنَ مثل يَرَوْنَ»)
            del cls[k]
            if k < len(cls) and cls[k] == "\u0648":
                cls[k] = "\u0648" + SUKUN_ROUND
        elif wj == "hadhf":  # the hamza goes, its vowel moves back
            cls[k - 1] = cls[k - 1][0] + "".join(m for m in cls[k - 1][1:] if m not in VOWELS) + vowel
            del cls[k]
        elif wj == "ibdal_ya":
            cls[k] = "\u064a" + vowel
    else:
        return None
    return cls


def _apply_naql_listed(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """naql_listed (naql): the hamzah inside the word goes and its vowel moves to the sākin before it; naql_alif: and its tanwīn
    becomes the alif after it, in waṣl as at the stop (Abū Jaʿfar's رِدَا 28:34, idah 119; thaw of 2026-12-07, usul_problems
    abu_jafar_rid_tanwin_alif)."""
    if wj in ("naql", "naql_alif") and \
            (k := next((k for k, c in enumerate(cls) if k and c[0] == "\u0621" and SUKUN in cls[k - 1]), None)):
        # the hamzah on the line goes and its vowel (or tanwīn) moves to the sākin before it: مِلۡءُ → مِلُ (idah 120),
        # رِدۡءٗا → رِدٗا (wafi 109; KFGQPC's Warsh and Qālūn print رِداٗ)
        vowel = "".join(m for m in cls[k][1:] if m in VOWELS)
        rest = "".join(m for m in cls[k][1:] if m not in VOWELS)  # (a pause sign on the hamzah stays on the word)
        if wj == "naql_alif":
            vowel = FATHA if set(vowel) & {"\u064b", "\u08f0", "\u0657"} else vowel
        cls[k - 1] = cls[k - 1].replace(SUKUN, "") + vowel + rest
        del cls[k]
    else:
        return None
    return cls


def _apply_hamz_waqf_zaid(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """hamz_waqf_zaid (tashil): the hamzah after a one-letter prefix eased at a stop."""
    if wj == "tashil":
        cls[1] = "\u0627" + TASHIL + "".join(m for m in cls[1][1:] if m not in VOWELS)
    else:
        return None
    return cls


def _apply_idgham_ghunna(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """idgham_ghunna (bila_ghunna): the next word's first letter takes a shaddah."""
    text = s.text
    if wj == "bila_ghunna" and o.nxt:
        ncl = clusters(text[o.nxt])
        ncl[0] = ncl[0][0] + SHADDA + ncl[0][1:]
        text[o.nxt] = "".join(ncl)
    else:
        return None
    return cls


def _apply_imala_raa(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """imala_raa, imala_raa_sakin, imala_raa_pronoun: the imālah sign on the rāʾ, the hamzah, or both."""
    if wj not in (None, "fath"):
        kr = next(k for k, c in enumerate(cls) if c[0] == "\u0631")
        kh = next((k for k in range(kr + 1, len(cls)) if cls[k][0] in "\u0621\u0623" or HAMZA_ABOVE in cls[k]), None)
        for k in ([kr] if wj == "imala_rah" else [kh] if wj == "imala_hamza" else [kr, kh]):
            if k is not None:
                cls[k] = cls[k][0] + "".join(m for m in cls[k][1:] if m != FATHA) + IMALA
    else:
        return None
    return cls


def _apply_imala_fawatih_letter(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """imala_fawatih_ta … _ha_mim (taqlil, imala): the imālah sign on the letter whose name's alif is tilted (KFGQPC's Shuʿbah
    طٜهٜ، كٓهٜيٜعٓصٓ، يٜسٓ، حٜمٓ)."""
    if wj in ("taqlil", "imala") and o.at is not None and o.at < len(cls):
        c = cls[o.at]
        cls[o.at] = c[0] + IMALA + "".join(m for m in c[1:] if m != FATHA)
    else:
        return None
    return cls


def _apply_imala_ra_name(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """imala_fawatih_ra, imala_adra (taqlil, imala): the imālah sign on the rāʾ."""
    if wj in ("taqlil", "imala"):
        kr = next(k for k, c in enumerate(cls) if c[0] == "\u0631")
        cls[kr] = cls[kr][0] + IMALA + "".join(m for m in cls[kr][1:] if m != FATHA)
    else:
        return None
    return cls


def _apply_hamzatayn_wasl(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """hamzatayn_wasl: the article's alif after the istifhām with qaṣr, or eased."""
    if wj in ("wasl_ibdal_qasr", "wasl_tashil"):
        cls[1] = "\u0627" + ("" if wj == "wasl_ibdal_qasr" else TASHIL) + "".join(m for m in cls[1][1:] if m != MADDAH)
    else:
        return None
    return cls


def _apply_imala(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """Every other imala_* category (taqlil, imala): the dot below the letter before the alif (_imala)."""
    if wj in ("taqlil", "imala"):
        cls = _imala(base_cat, cls, o.at)
    else:
        return None
    return cls


def _apply_sakt_huruf(s: _Walk, o: Occ, wj: str | None, base_cat: str, cls: list[str]) -> list[str] | None:
    """sakt_huruf (sakt): a small sīn on every letter of the opening."""
    text = s.text
    if wj == "sakt":
        # a small sīn on every letter, the last too (idah 188 «بالسكت على كل حرف منها»; budur 16 «فيسكت على ألف، وعلى لام، وعلى
        # ميم», budur 114 on the ṣād of المص, budur 197 on the five of كهيعص): after the letter's own marks (over its maddah, as
        # the Abū Jaʿfar print draws it, p. 2), before a pause sign (الٓرۚ)
        cls = [_with_sakt(c) if _core(c) else c for c in cls]
        if o.nxt and text.get(o.nxt, "").startswith("\u0671"):
            # Abū Jaʿfar's sakt on الٓمٓ before ٱللَّهُ (3:1-2): «يترتب عليه إثبات همزة الوصل حالة الوصل» (budur 58): the name's
            # hamzat al-waṣl pronounced, written as a hamzah with its fatḥah (and the mīm stays sākin, its madd ishbāʿ only)
            text[o.nxt] = "\u0623\u064e" + text[o.nxt][1:]
    else:
        return None
    return cls


# Each transform with the categories it is for, as a test on the occurrence's category and its base category (`_step`'s
# `base_cat`), in the order they are tried: an occurrence takes the first whose test passes and whose wajh condition holds.
_TRANSFORMS = (
    (lambda cat, base: cat == "munfasil", _apply_munfasil),
    (lambda cat, base: cat in ("silah_mim", "silah_mim_hamza"), _apply_silah_mim),
    (lambda cat, base: cat in ("ha_jam_yaa", "ha_jam_sakin_yaa", "ha_jam_sakin_kasra", "ha_jam_dropped"), _apply_ha_jam),
    (lambda cat, base: cat == "ha_jam_yaqub", _apply_ha_jam_yaqub),
    (lambda cat, base: cat in ILTIQA and cat != "iltiqa_sakinayn_tanwin", _apply_iltiqa_sakinayn),
    (lambda cat, base: cat == "iltiqa_sakinayn_kasr", _apply_iltiqa_sakinayn_kasr),
    (lambda cat, base: cat == "mim_jam_sakin", _apply_mim_jam_sakin),
    (lambda cat, base: cat in YA_IDAFA, _apply_ya_idafa),
    (lambda cat, base: cat in ("silah_ha", "silah_ha_mutaharrik"), _apply_silah_ha),
    (lambda cat, base: base == "ibdal_sakin", _apply_ibdal_sakin),
    (lambda cat, base: cat == "naql", _apply_naql),
    (lambda cat, base: cat == "ya_zaida_listed", _apply_ya_zaida),
    (lambda cat, base: cat == "hamz_mufrad_fa_damm", _apply_hamz_mufrad_fa_damm),
    (lambda cat, base: cat == "hamz_mufrad_listed", _apply_hamz_mufrad_listed),
    (lambda cat, base: cat == "hamzatayn_listed", _apply_hamzatayn_listed),
    (lambda cat, base: cat == "silah_ha_listed", _apply_silah_ha_listed),
    (lambda cat, base: cat == "idgham_saghir_word", _apply_idgham_saghir_word),
    (lambda cat, base: cat == "idgham_kabir_word", _apply_idgham_kabir_word),
    (lambda cat, base: cat == "idgham_kabir_mim", _apply_idgham_kabir_mim),
    (lambda cat, base: base == "idgham_kabir", _apply_idgham_kabir),
    (lambda cat, base: cat == "naql_word", _apply_naql_word),
    (lambda cat, base: base == "hamzatayn", _apply_hamzatayn),
    (lambda cat, base: cat in HAMZATAYN_KAL, _apply_hamzatayn_kal),
    (lambda cat, base: cat == "hamz_waqf_final", _apply_hamz_waqf_final),
    (lambda cat, base: cat in ("hamz_waqf_mid", "hadhf_damm"), _apply_hamz_waqf_mid),
    (lambda cat, base: cat == "naql_listed", _apply_naql_listed),
    (lambda cat, base: cat == "hamz_waqf_zaid", _apply_hamz_waqf_zaid),
    (lambda cat, base: cat == "idgham_ghunna", _apply_idgham_ghunna),
    (lambda cat, base: cat in ("imala_raa", "imala_raa_sakin", "imala_raa_pronoun"), _apply_imala_raa),
    (lambda cat, base: cat in ("imala_fawatih_ra", "imala_adra"), _apply_imala_ra_name),
    (lambda cat, base: cat.startswith("imala_fawatih_") and cat != "imala_fawatih_ra", _apply_imala_fawatih_letter),
    (lambda cat, base: cat == "hamzatayn_wasl", _apply_hamzatayn_wasl),
    (lambda cat, base: cat.startswith("imala_"), _apply_imala),
    (lambda cat, base: cat == "sakt_huruf", _apply_sakt_huruf),
)


@functools.cache
def _transforms_for(cat: str, base: str) -> tuple:
    """The transforms of `_TRANSFORMS` whose test passes for the category and base category, in their order."""
    return tuple(t for test, t in _TRANSFORMS if test(cat, base))


def _with_sakt(c: str) -> str:
    """The cluster `c` with the sakt's small sīn after its letter and marks, before any pause sign."""
    k = next((i for i, m in enumerate(c) if i and m in PAUSE), len(c))
    return c[:k] + SMALL_SIN + c[k:]


def _madd_lazim_across(words: list[tuple[str, str]], text: dict[str, str]) -> None:
    """A word ending in a madd letter before a word whose first letter a reading has made doubled (al-Bazzī's tāʾāt: وَلَا تَّيَمَّمُواْ):
    the madd is lāzim for every reader, «ونحو ولا تيمموا ، ولا تعاونوا في قراءة البزى» (wafi 79); the madd letter takes the maddah.
    Ḥafṣ's own text has no such pair (his doubled first letters follow a nūn or tanwīn), so only a reading's text meets it."""
    for (wid, _), (nid, _) in zip(words, words[1:]):
        t = _madd_pair(text[wid], text[nid])
        if t is not None:
            text[wid] = t


def _madd_pair(t: str, tn: str) -> str | None:
    """`_madd_lazim_across` on one pair: the word `t` before `tn` with the maddah, or None where it takes none."""
    ncl = clusters(tn)
    if not ncl or ncl[0][0] == "\u0671" or SHADDA not in ncl[0]:
        return None
    cls = [c for c in (_core(c) for c in clusters(t)) if c]
    if len(cls) < 2 or MADDAH in cls[-1] or set(cls[-1][1:]) & (VOWELS | {SUKUN, SHADDA}):
        return None
    last, before = cls[-1][0], cls[-2]
    if last == ncl[0][0]:
        return None  # the letter itself merged (al-Sūsī's هُوَ وَ → هُو وَّ): no madd letter is left (wafi 57-58)
    # (a pronoun hāʾ's ṣilah too, its small wāw or yāʾ: عَنۡهُۥٓ تَّلَهَّىٰ 80:10, the ṣilah kept and lengthened six ḥarakāt (wafi 226;
    # KFGQPC's al-Bazzī); thaw of 2026-12-07, usul_problems madd_lazim_silah_bazzi_tashdid)
    # (the ṣilah only before al-Bazzī's tāʾ: a doubled mīm after a baked ṣilah, هِمُۥ مِّن, is Ḥafṣ's idghām left in a text)
    silah = last in (SMALL_WAW, SMALL_YEH) and ncl[0][0] == "\u062a"
    if (last in "\u0627\u0649" and FATHA in before) or (last in ("\u0648", SMALL_WAW) and DAMMA in before and (last == "\u0648" or silah)) \
            or (last in ("\u064a", SMALL_YEH) and KASRA in before and (last == "\u064a" or silah)):
        full = clusters(t)
        k = max(i for i, c in enumerate(full) if _core(c))
        full[k] = full[k][0] + MADDAH + full[k][1:]
        return "".join(full)
    return None
