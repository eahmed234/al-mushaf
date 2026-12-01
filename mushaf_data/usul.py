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
  sakt_huruf    the separate letters of a muqatta'ah (الٓمٓ): none, or a small sin (U+06DC) after
                each letter but the last.

Categories that leave the text alone (length, pause, tone) are listed in FEATURE_ONLY; Day 3
reads them from the row labels.
"""

from __future__ import annotations

import re

from dataclasses import dataclass

from .text import clusters

MADDAH, SHADDA, SUKUN = "ٓ", "ّ", "ۡ"
FATHA, DAMMA, KASRA = "َ", "ُ", "ِ"
TANWIN = {"\u064b", "\u064c", "\u064d", "\u08f0", "\u08f1", "\u08f2", "\u0656", "\u0657", "\u065e"}  # incl. KFGQPC open tanwin
VOWELS = {FATHA, DAMMA, KASRA} | TANWIN
DAGGER, IMALA, TASHIL = "\u0670", "\u065c", "\u06ec"
HAMZA_ABOVE = "\u0654"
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
}


HA_YAA = re.compile("^[وف]?(?:عليهم|اليهم|لديهم)$")  # عَلَيۡهِمۡ إِلَيۡهِمۡ لَدَيۡهِمۡ (wafi 51)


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


# ---------------------------------------------------------------------------------------------
# Detectors: (words: list of (id, text)) -> occurrences


WAQF_CATS = {"ibdal_sakin", "hamzatayn"}  # hamz categories that a stop changes (Hamzah, Hisham)


def detect(words: list[tuple[str, str]], stop: str | None = None) -> list[Occ]:
    """Occurrences in `words`. `stop` is the word the reader stops on (waqf): a hamz category
    there becomes `<cat>_waqf`, and a hamza in that word gets `hamz_waqf_final` / `hamz_waqf_mid`."""
    from .cases import refine
    out = refine(_detect(words), words, stop)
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
        plural = len(rest) == 1 and rest[0][0] == "\u0645" and SUKUN in rest[0]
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
    if ("tanwin" in stops and set(last[1:]) & TANWIN) or ("shadda" in stops and SHADDA in last):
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


def _detect(words: list[tuple[str, str]]) -> list[Occ]:
    out: list[Occ] = []
    for i, (wid, w) in enumerate(words):
        nid, nw = words[i + 1] if i + 1 < len(words) else (None, "")
        cls = [_core(c) for c in clusters(w)]
        cls = [c for c in cls if c]
        if not cls:
            continue
        last = cls[-1]
        # munfasil: maddah on the last letter, next word starts with a hamza
        silent_alif = last[0] == "\u0627" and not set(last[1:]) & VOWELS and len(cls) >= 2
        if nw and nw[0] in HAMZA_START and (
                (MADDAH in last and last[0] in "\u0627\u0648\u064a\u0649")
                or (silent_alif and MADDAH in cls[-2] and cls[-2][0] in "\u0648\u064a")):  # قَالُوٓاْ
            out.append(Occ("munfasil", wid, nid))
        # silah of the plural mim
        bare_or_sakin = last.startswith("\u0645") and (SUKUN in last or not set(last[1:]) & VOWELS)  # هُم بِ (ikhfa')
        # (the pronoun's letter carries the plural's damma, or kasra for the hāʾ: هُمۡ هِمۡ كُمۡ تُمۡ; so
        # not كَمۡ "how many", whose kāf has a fatḥah)
        pron = len(cls) >= 2 and ((cls[-2][0] in "\u0643\u062a" and DAMMA in cls[-2])
                                  or (cls[-2][0] == "\u0647" and (DAMMA in cls[-2] or KASRA in cls[-2])))
        if bare_or_sakin and pron and nw and not nw.startswith("\u0671"):
            out.append(Occ("silah_mim_hamza" if nw[0] in HAMZA_START else "silah_mim", wid, nid))
        # the hāʾ and mīm of the plural pronoun (data/usul/ha_mim_jam.yaml): the hāʾ after a sākin yāʾ in
        # عَلَيۡهِمۡ إِلَيۡهِمۡ لَدَيۡهِمۡ (case 0: the title's three words, wafi 51); and before a sākin in waṣl
        # (the mīm has its damma, Ḥafṣ's text) the hāʾ (cases 3, 4) and the mīm (case 2)
        if len(cls) >= 3 and last[0] == "\u0645" and cls[-2][0] == "\u0647" and KASRA in cls[-2]:
            yaa = cls[-3][0] == "\u064a" and not set(cls[-3][1:]) & {FATHA, DAMMA, KASRA}  # sākin or a madd yāʾ
            if DAMMA in last and nw.startswith("\u0671") and (yaa or KASRA in cls[-3]):
                out.append(Occ("ha_jam_sakin_yaa" if yaa else "ha_jam_sakin_kasra", wid, nid))
                out.append(Occ("mim_jam_sakin", wid, nid))
            elif SUKUN in last and not nw.startswith("\u0671") and SUKUN in cls[-3] and cls[-3][0] == "\u064a" \
                    and HA_YAA.match(_plain(w)):
                out.append(Occ("ha_jam_yaa", wid, nid))
        # Yaʿqūb's hāʾ (idah 54-55): the hāʾ of a plural (هِمۡ), feminine-plural (هِنَّ) or dual (هِمَا) pronoun after a
        # sākin yāʾ, before a mutaḥarrik; not the three words (their own case), not before a hamzat waṣl (cases 3, 4)
        if _yaqub_ha(cls) is not None and not HA_YAA.match(_plain(w)) and not (nw and nw.startswith("\u0671")):
            out.append(Occ("ha_jam_yaqub", wid, nid))
        # iltiqāʾ al-sākinayn: the final sākin before a hamzat waṣl that opens with ḍamm
        if nw and (ik := _iltiqa(cls, nw)):
            out.append(Occ(ik, wid, nid))
        # silah of the pronoun ha' after a sakin (here: after a long vowel letter)
        if last[0] == "ه" and (KASRA in last or DAMMA in last) and len(cls) >= 2 and cls[-2][0] in "يوا" \
                and not set(cls[-2][1:]) & VOWELS and nw and not nw.startswith("ٱ"):
            out.append(Occ("silah_ha", wid, nid))
        # hamza with sukun inside a word
        for k, c in enumerate(cls):
            if k and c[0] in "أؤئ" and SUKUN in c:
                out.append(Occ("ibdal_sakin", wid, nid))
                break
        # naql on the article: (prefix) ٱلۡ + hamza
        for k in range(len(cls) - 1):
            if cls[k][0] == "ل" and k and cls[k - 1][0] == "ٱ" and SUKUN in cls[k] and cls[k + 1][0] in HAMZA_START:
                out.append(Occ("naql", wid, nid))
                out.append(Occ("sakt_al", wid, nid))
                break
        # idgham kabir: same letter at the end of this word and the start of the next, both moving
        if nw:
            ncl = [c for c in (_core(c) for c in clusters(nw)) if c]
            ml = cls[-2] if _silah_goes(cls) else last  # (a hāʾ's ṣilah is not counted: جَاوَزَهُۥ هُوَ)
            ms = _mithlayn_stops()  # (the table's four stops: wafi 54-55)
            l1 = "ت" if ml[0] == "ة" and _mithlayn_rule("taa_marbutah") == "like_letters" else ml[0]
            hamzah = _mithlayn_rule("hamzah") == "excluded" and l1 in "ءأإؤئآ"
            if ncl and l1 == ncl[0][0] and not hamzah and set(ml[1:]) & {FATHA, DAMMA, KASRA} and ml[0] not in "اى" \
                    and not ("tanwin" in ms and set(ml[1:]) & TANWIN) and not ("shadda" in ms and SHADDA in ml) \
                    and not ({"taa_mukhbir", "taa_mukhatab"} & ms and _pronoun_taa(cls)):
                out.append(Occ("idgham_kabir", wid, nid))  # (a vowelled wāw or yāʾ too: هُوَ وَ, يَأۡتِيَ يَوۡمٞ, wafi 57-58)
            elif ncl and (kind := _mutaqarib(wid, nid, w, cls, ncl)):
                out.append(Occ(kind, wid, nid))
        if _word_pair(wid, cls) is not None:
            out.append(Occ("idgham_kabir_word", wid, nid))
        # separate letters of a muqatta'ah: every letter carries a maddah or is a bare alif
        if len(cls) >= 2 and all(MADDAH in c or c == "ا" for c in cls) and wid.endswith(":1:1"):
            out.append(Occ("sakt_huruf", wid, nid))
        # badal: a hamza followed by a madd (أٓ, or ءَا)
        for k, c in enumerate(cls):
            if c[0] in "\u0621\u0623" and (MADDAH in c or (FATHA in c and k + 1 < len(cls) and cls[k + 1] == "\u0627")):
                out.append(Occ("badal", wid, nid))
                break
        # naql across words: a word starting with hamza after a word ending in a sakin consonant or
        # tanwin (عَذَابٌ أَلِيمٌ, خَلَوۡاْ إِلَىٰ); not after a long vowel
        # (ءَا, the hamzah on the line before its alif: مَنۡ ءَامَنَ, too)
        if i and (cls[0][0] in "\u0623\u0625" or (cls[0][0] == "\u0621" and len(cls) > 1 and cls[1] == "\u0627")) \
                and set(cls[0][1:]) & {FATHA, DAMMA, KASRA}:
            pcl = [c for c in (_core(c) for c in clusters(words[i - 1][1])) if c]
            if pcl:
                plast = pcl[-1]
                if plast[0] == "\u0627" and len(pcl) >= 2 and not set(plast[1:]) & VOWELS:
                    plast = pcl[-2]  # a silent alif after waw (خَلَوۡاْ)
                if (SUKUN in plast or set(plast[1:]) & TANWIN) and MADDAH not in plast:
                    out.append(Occ("naql_word", wid, nid))
        # two hamzas at the start of a word (ءَأَنذَرۡتَهُمۡ)
        # (the second maksūrah or maḍmūmah too: أَئِنَّكُمۡ, أَؤُنَبِّئُكُم, أَءُنزِلَ; cases.refine)
        if len(cls) >= 2 and cls[0][0] in "\u0621\u0623" and FATHA in cls[0] and cls[1][0] in "\u0621\u0623\u0625\u0624\u0626" \
                and set(cls[1][1:]) & {FATHA, DAMMA, KASRA}:
            out.append(Occ("hamzatayn", wid, nid))
        # idgham of nun sakinah / tanwin into ya' or waw, which Hafs writes without a shadda
        tanwin = set(last[1:]) & TANWIN
        bare_nun = last == "\u0646"
        if nw and (tanwin or bare_nun):
            ncl = [c for c in (_core(c) for c in clusters(nw)) if c]
            if ncl and ncl[0][0] in "\u064a\u0648" and SHADDA not in ncl[0]:
                out.append(Occ("idgham_ghunna", wid, nid))
        # imalah: alif (or dagger alif) before a final ra' with kasra (أَبۡصَٰرِهِمۡ, ٱلنَّارِ)
        for k in range(len(cls) - 1):
            alif_here = DAGGER in cls[k] or (k + 1 < len(cls) and cls[k + 1] == "\u0627")
            ra_at = k + 1 if DAGGER in cls[k] else k + 2
            if alif_here and ra_at < len(cls) and cls[ra_at][0] == "\u0631" and (KASRA in cls[ra_at] or set(cls[ra_at][1:]) & {"\u064d", "\u0656", "\u08f2"}) \
                    and all(c[0] in "\u0647\u0645\u0643\u06e5" for c in cls[ra_at + 1 :]):
                out.append(Occ("imala_ra", wid, nid))
                break
        sk = "".join(c[0] for c in cls)
        if sk.endswith("\u0646\u0627\u0633") and KASRA in cls[-1]:  # ٱلنَّاسِ in the genitive
            out.append(Occ("imala_nas", wid, nid))
        if "\u0643\u0641\u0631\u064a\u0646" in sk and any(DAGGER in c and c[0] == "\u0643" for c in cls):
            out.append(Occ("imala_kafirin", wid, nid))  # كَٰفِرِينَ
        alif_maqsura = last[0] == "\u0649" and not set(last[1:]) & VOWELS and len(cls) >= 2 and \
            (DAGGER in last or FATHA in cls[-2] or DAGGER in cls[-2])  # ٱلۡهُدَىٰ, عِيسَى, تُبۡلَى
        if alif_maqsura and not tanwin and not set(cls[-2][1:]) & TANWIN:  # dhawat al-ya'
            ra = len(cls) >= 2 and cls[-2][0] == "\u0631"  # after rāʾ (ذِكۡرَىٰ): its own rule (wafi 147-148)
            out.append(Occ("imala_ya_ra" if ra else "imala_ya", wid, nid))
        elif last.replace(MADDAH, "") in ("\u0627", "\u0622") and len(cls) >= 2 and cls[-2][0] == "\u064a" and FATHA in cls[-2]:
            from .cases import faala  # the faʿlā words written with an alif after the yāʾ (ٱلدُّنۡيَا, ٱلۡعُلۡيَا: wafi 150)
            if faala(w):
                out.append(Occ("imala_ya", wid, nid))
        # a maḍmūmah hamzah after a kasrah inside the word (مُسۡتَهۡزِءُونَ): Abū Jaʿfar drops it (idah 110)
        if any(c[0] == "\u0621" and DAMMA in c and KASRA in cls[k - 1] for k, c in enumerate(cls[1:-1], 1)):
            out.append(Occ("hadhf_damm", wid, nid))
        # word-list imālah (the books' lists, not a rule): Ḥamzah's past verbs (wafi 150-151),
        # al-Dūrī ʿan al-Kisāʾī's words (wafi 153-154)
        for cat, rx in WORD_IMALA:
            if rx.match(sk):
                out.append(Occ(cat, wid, nid))
        # sakt on شَيۡء (wafi 105-106) and līn before a hamzah (شَيۡءٍ, سَوۡءَةَ)
        sk_letters = "".join(c[0] for c in cls)
        if sk_letters.startswith("\u0634\u064a") and len(cls) >= 3 and SUKUN in cls[1] and \
                (cls[2][0] in "\u0621\u0640" or "\u0654" in cls[2]):
            out.append(Occ("sakt_al", wid, nid))
        for k in range(1, len(cls) - 1):
            if cls[k][0] in "\u0648\u064a" and SUKUN in cls[k] and FATHA in cls[k - 1] and \
                    (cls[k + 1][0] in "\u0621\u0623\u0626\u0624\u0640" and ("\u0654" in cls[k + 1] or cls[k + 1][0] != "\u0640")):
                out.append(Occ("lin_hamz", wid, nid))
                break
        # sakt on a sākin at a word's end before a hamzah starting the next (مَنۡ ءَامَنَ, عَذَابٌ أَلِيمٌ)
        if nw and nw[0] in "\u0623\u0625\u0621\u0622" and (SUKUN in last or set(last[1:]) & TANWIN) and \
                last[0] not in "\u0627\u0649":
            out.append(Occ("sakt_mafsul", wid, nid))
        # muttasil: maddah on a madd letter followed by a hamza in the same word
        for k in range(len(cls) - 1):
            if MADDAH in cls[k] and cls[k + 1][0] in "ءئؤأ":
                out.append(Occ("muttasil", wid, nid))
                break
    return out


WUJUH = {
    "munfasil": ["qasr", "tawassut", "ishba"],
    "silah_mim": ["sukun", "silah"],
    "silah_mim_hamza": ["sukun", "silah"],
    "silah_ha": ["none", "silah"],
    "ibdal_sakin": ["tahqiq", "ibdal"],
    "naql": ["none", "naql"],
    "naql_word": ["none", "naql"],
    # the plural pronoun's hāʾ and mīm (data/usul/ha_mim_jam.yaml; its cases 0, 1, 4, 5 and 3)
    "ha_jam_yaa": ["kasr_ha", "damm_ha"],
    "ha_jam_yaqub": ["kasr_ha", "damm_ha"],
    "ha_jam_sakin_yaa": ["kasr_ha", "damm_ha"],
    "ha_jam_sakin_kasra": ["kasr_ha", "damm_ha"],
    "mim_jam_sakin": ["damm_mim", "kasr_mim", "itbaa"],
    # yāʾāt al-iḍāfah (data/usul/ya_idafa.yaml): no detector (a yāʾ of the pronoun is told from another
    # by the book's lists, not by letters): the table's listed places give the occurrences (mushaf_data.api)
    **{c: ["opened", "sukun", "dropped"] for c in YA_IDAFA},
    # iltiqāʾ al-sākinayn (data/usul/iltiqa_sakinayn.yaml): the Ḥafṣ text has kasr, so kasr is first; the four cases are
    # the table's (a letter, a tanwīn, the wāw of أو, the lām of قل)
    **{c: ["kasr", "damm"] for c in ILTIQA},
    "idgham_kabir": ["izhar", "idgham"],
    "idgham_kabir_mim": ["izhar", "ikhfa_mim"],
    "idgham_kabir_word": ["izhar", "idgham"],  # inside one word (the table's case 3: خلقكم, and مناسككم)  # case 4: the mīm before a bāʾ made sākin and hidden (أعلم بكم)
    "sakt_huruf": ["none", "sakt"],
    "badal": ["qasr", "tawassut", "tul"],
    "ibdal_sakin_waqf": ["tahqiq", "ibdal"],
    "hamzatayn_waqf": ["tahqiq", "tashil", "tashil_idkhal", "tahqiq_idkhal", "ibdal"],
    "hamz_waqf_final": ["tahqiq", "ibdal_madd", "ibdal_qasr", "tashil_rawm_madd", "tashil_rawm_qasr"],
    "hamz_waqf_mid": ["tahqiq", "tashil", "hadhf", "ibdal_ya"],
    "hamzatayn": ["tahqiq", "tashil", "tashil_idkhal", "tahqiq_idkhal", "ibdal"],
    "idgham_ghunna": ["ghunna", "bila_ghunna"],
    "imala_ra": ["fath", "taqlil", "imala"],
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
    **FEATURE_ONLY,
}
# the finer table cases (mushaf_data.cases): the same wujūh as the category they refine
WUJUH.update({"hamzatayn_maksurah": WUJUH["hamzatayn"], "hamzatayn_madmumah": WUJUH["hamzatayn"],
              "ibdal_sakin_ayn": WUJUH["ibdal_sakin"], "ibdal_sakin_lam": WUJUH["ibdal_sakin"],
              "imala_alif_tanith": WUJUH["imala_ya"], "imala_wasl_sakin": WUJUH["imala_ya"],
              "imala_wasl_sakin_ra": WUJUH["imala_ya"]})


_SUF = "(?:وا|ت|تا)?(?:هم|هما|كم|كما|نا|ه|ها|ك|ني|هن|كن)?$"
WORD_IMALA = [(c, re.compile(r)) for c, r in [
    ("imala_jaa_shaa", "^[وف]?(?:ل)?(?:جا|شا)ء" + _SUF),          # جَآءَ, شَآءَ (past)
    ("imala_zad", "^[وف]?زاد" + _SUF),                            # زَادَ
    ("imala_fiil", "^[وف]?(?:خاب|خاف|طاب|ضاق|حاق|زاغ)" + _SUF),  # Ḥamzah's other past verbs
    ("imala_duri_kisai", "^[وف]?(?:ب|ل)?(?:(?:ء?ا)ذان(?:هم|نا)|طغين(?:هم|ه)|انصاري|سارعوا|نسارع|يسرعون|يسارعون|الباري|بارئكم|الجوار)$"),
]]


def _imala(cat: str, cls: list[str]) -> list[str]:
    """The dot below (U+065C) replaces the fatha of the letter before the alif (taqlil and imala
    are written the same way; the label tells them apart)."""
    def dot(k):
        cls[k] = cls[k][0] + "".join(m for m in cls[k][1:] if m != FATHA) + IMALA

    if cat in ("imala_ya", "imala_ya_ra"):
        dot(len(cls) - 2)
    elif cat in ("imala_jaa_shaa", "imala_zad", "imala_fiil"):  # the verb's alif (شَآءَ: with maddah)
        k = next((k for k in range(len(cls) - 1) if cls[k + 1][0] == "\u0627"), None)
        if k is not None:
            dot(k)
    elif cat == "imala_duri_kisai":  # the last alif or dagger alif (ءَاذَٰنِهِمۡ: after the dhāl)
        ks = [k for k in range(len(cls) - 1) if DAGGER in cls[k] or cls[k + 1] == "\u0627"]
        if ks:
            dot(ks[-1])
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
        cls = clusters(text[wid])
        for o in by_word.get(wid, []):
            wj = choice.get(o.key) if o.key else choice.get(o.cat)
            base_cat = o.cat[: -len("_waqf")] if o.cat.endswith("_waqf") and o.cat[: -len("_waqf")] in WAQF_CATS else (o.base or o.cat)
            if o.cat == "munfasil" and wj == "qasr":
                k = len(cls) - 1 if MADDAH in cls[-1] else len(cls) - 2
                cls[k] = cls[k].replace(MADDAH, "")
            elif o.cat in ("silah_mim", "silah_mim_hamza") and wj == "silah":
                madd = o.cat == "silah_mim_hamza" and choice.get("munfasil") != "qasr"
                cls[-1] = "\u0645" + DAMMA
                cls.append(SMALL_WAW + (MADDAH if madd else ""))
                if o.nxt:  # the mim no longer merges into a following mim (قُلُوبِهِمُۥ مَرَضٞ)
                    ncl = clusters(text[o.nxt])
                    if ncl[0][0] == "\u0645" and SHADDA in ncl[0]:
                        ncl[0] = ncl[0].replace(SHADDA, "")
                        text[o.nxt] = "".join(ncl)
            elif o.cat in ("ha_jam_yaa", "ha_jam_sakin_yaa", "ha_jam_sakin_kasra") and wj == "damm_ha":
                k = _plural_ha(cls)
                cls[k] = cls[k].replace(KASRA, DAMMA)
            elif o.cat == "ha_jam_yaqub" and wj == "damm_ha":
                k = _yaqub_ha(cls)
                if k is not None:
                    cls[k] = cls[k].replace(KASRA, DAMMA)
            elif o.cat in ILTIQA and o.cat != "iltiqa_sakinayn_tanwin" and wj == "damm":
                k = max(k for k, c in enumerate(cls) if _core(c))  # the final consonant takes ḍamm in place of kasr; a tanwīn is left as it is
                cls[k] = cls[k].replace(KASRA, DAMMA)
            elif o.cat == "mim_jam_sakin" and wj in ("kasr_mim", "itbaa"):
                k = _plural_ha(cls)  # the mīm before it takes the hāʾ's vowel (itbāʿ), or a kasrah
                vowel = KASRA if wj == "kasr_mim" or KASRA in cls[k] else DAMMA
                cls[k + 1] = cls[k + 1].replace(DAMMA, vowel).replace(KASRA, vowel)
            elif o.cat in YA_IDAFA and wj in ("opened", "sukun", "dropped"):
                cls = _ya_idafa(cls, wj)
            elif o.cat == "silah_ha" and wj == "silah":
                cls.append(SMALL_YEH if KASRA in cls[-1] else SMALL_WAW)
            elif base_cat == "ibdal_sakin" and wj == "ibdal":
                carrier = {"أ": "ا", "ؤ": "و", "ئ": "ي"}
                for k, c in enumerate(cls):
                    if k and c[0] in carrier and SUKUN in c:
                        cls[k] = carrier[c[0]] + "".join(m for m in c[1:] if m != SUKUN)
                        break
            elif o.cat == "naql" and wj == "naql":
                for k in range(len(cls) - 1):
                    if cls[k][0] == "ل" and cls[k + 1][0] in HAMZA_START:
                        h = cls[k + 1]
                        vowel = next((m for m in h[1:] if m in (FATHA, DAMMA, KASRA)), FATHA)
                        cls[k] = "ل" + vowel
                        rest = "".join(m for m in h[1:] if m not in (FATHA, DAMMA, KASRA))
                        if choice.get("badal") == "qasr":
                            rest = rest.replace(MADDAH, "")  # the badal's qasr shows once the hamza is gone
                        cls[k + 1] = "ا" + rest  # otherwise the maddah stays (badal)
                        break
            elif o.cat == "idgham_kabir_word" and wj == "idgham" and (k := _word_pair(wid, cls)) is not None:
                cls[k] = "".join(c for c in cls[k] if c not in VOWELS)
                cls[k + 1] = cls[k + 1][0] + SHADDA + cls[k + 1][1:]
            elif o.cat == "idgham_kabir_mim" and wj == "ikhfa_mim":
                cls[-1] = "".join(c for c in cls[-1] if c not in VOWELS)  # the mīm loses its vowel, no shaddah on the bāʾ
            elif base_cat == "idgham_kabir" and wj == "idgham" and o.nxt:
                if _silah_goes(cls):
                    cls = cls[:-2] + [cls[-2] + "".join(m for m in cls[-1] if m in PAUSE)]  # the mudgham hāʾ's ṣilah goes (idgham_kabir `silah`)
                cls[-1] = "".join(c for c in cls[-1] if c not in VOWELS)
                ncl = clusters(text[o.nxt])
                ncl[0] = ncl[0][0] + SHADDA + ncl[0][1:]
                text[o.nxt] = "".join(ncl)
            elif o.cat == "naql_word" and wj == "naql" and not (prev and text[prev].rstrip("\u0653").endswith((SMALL_WAW, SMALL_YEH))):
                # (no naql after a word that now ends in a silah madd: ءَأَنذَرۡتَهُمُۥٓ أَمۡ)
                w0 = cls[0]
                vowel = "".join(m for m in cls[0][1:] if m in (FATHA, DAMMA, KASRA))
                rest = "".join(m for m in cls[0][1:] if m not in (FATHA, DAMMA, KASRA))
                cls[0] = "\u0627" + vowel + rest  # the hamza goes; the word before takes its vowel
                if cls[0][0] == "\u0627" and w0[0] == "\u0621":  # ءَا: the alif that was after it is its madd letter
                    cls[0:2] = ["\u0627" + DAGGER + rest]
                if prev:
                    text[prev] = _sakin_takes(text[prev], vowel)
            elif base_cat == "hamzatayn" and wj not in (None, "tahqiq"):
                first, second = cls[0], cls[1]
                if wj in ("tashil_idkhal", "tahqiq_idkhal"):
                    first = first + DAGGER  # idkhal: an alif between the two hamzas
                if wj in ("tashil", "tashil_idkhal"):
                    # the second hamza softened, written on the seat of its vowel (KFGQPC al-Bazzī: أَو۬نَبِّئُكُمُۥ 3:15)
                    second = ("\u064a" if KASRA in cls[1] else "\u0648" if DAMMA in cls[1] else "\u0627") + TASHIL
                elif wj == "ibdal":
                    second = "\u0627" + MADDAH  # the second hamza turned into a long alif
                cls[0], cls[1] = first, second
            elif o.cat == "hamz_waqf_final" and wj not in (None, "tahqiq"):
                h = cls[-1]
                vowel = "".join(m for m in h[1:] if m in VOWELS)
                cls = cls[:-1]
                if wj.endswith("qasr"):
                    cls[-1] = cls[-1].replace(MADDAH, "")
                if wj.startswith("tashil"):
                    cls.append("\u0640" + vowel + TASHIL)  # the softened hamza with rawm of its vowel
            elif o.cat in ("hamz_waqf_mid", "hadhf_damm") and wj not in (None, "tahqiq") and \
                    (k := next((k for k, c in enumerate(cls) if k and c[0] == "\u0621" and set(c[1:]) & VOWELS), None)):
                # (None once another category has already dropped the hamza)
                vowel = "".join(m for m in cls[k][1:] if m in VOWELS)
                if wj == "tashil":
                    cls[k] = "\u0640" + TASHIL
                elif wj == "hadhf":  # the hamza goes, its vowel moves back
                    cls[k - 1] = cls[k - 1][0] + "".join(m for m in cls[k - 1][1:] if m not in VOWELS) + vowel
                    del cls[k]
                elif wj == "ibdal_ya":
                    cls[k] = "\u064a" + vowel
            elif o.cat == "hamz_waqf_zaid" and wj == "tashil":
                cls[1] = "\u0627" + TASHIL + "".join(m for m in cls[1][1:] if m not in VOWELS)
            elif o.cat == "idgham_ghunna" and wj == "bila_ghunna" and o.nxt:
                ncl = clusters(text[o.nxt])
                ncl[0] = ncl[0][0] + SHADDA + ncl[0][1:]
                text[o.nxt] = "".join(ncl)
            elif o.cat.startswith("imala_") and wj in ("taqlil", "imala"):
                cls = _imala(base_cat, cls)
            elif o.cat == "sakt_huruf" and wj == "sakt":
                cls = [c + SMALL_SIN if k < len(cls) - 1 else c for k, c in enumerate(cls)]
        text[wid] = "".join(cls)
        prev = wid
    return text
