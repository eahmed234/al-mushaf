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
        for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
            if not check_row(r, slug, p):
                out.append({**r, "book": slug, "page": p})
    return out


def _key(w: str) -> str:
    """A skeleton without the hamzah (ءَاتَيۡتُكُم and آتيتكم)."""
    from mushaf_data.occurrences import skel
    return skel(w).replace("ء", "")


@lru_cache(maxsize=None)
def _sura_words(sura: int) -> list[tuple[str, str]]:
    from mushaf_data.spine import words
    return [(w, _key(t)) for w, t in words().items() if int(w.split(":")[0]) == sura]


SUFFIX = "(?:ك|كم|هم|ه|ها|ني|نا|هما|كما|كن|هن|ن)"


def _sim(a: str, b: str) -> float:
    """How close a book word's key is to a Ḥafṣ word's: 1 when equal but for prefixes (و ف ب ك ل,
    the article) and a pronoun suffix on either side (بيوت / بُيُوتِكُمۡ، هو / وَهُوَ), else the
    letters' ratio."""
    import difflib
    if _same(a, b):
        return 1.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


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


def _no_article(w: str) -> str | None:
    """The book's word without the article, when what is left has three letters or more (البيوت:
    بُيُوتِكُمۡ 3:49 has none)."""
    k = _key(w[2:]) if w.startswith("ال") else ""
    return k if len(k) >= 3 else None


def anchor(r: dict, sura: int | None = None) -> list[str]:
    """`_anchor`, less the places UNPIN removes from the row."""
    out = _anchor(r, sura)
    drop = UNPIN.get((r.get("book"), r.get("page"), _key(str(r["words"]))))
    return [w for w in out if w not in drop] if drop else out


def _anchor(r: dict, sura: int | None = None) -> list[str]:
    """The word ids of sūrah `sura` (default: the row's) a row speaks of. The book's words, in order,
    are scored against every run of as many Ḥafṣ words (keys without hamzah, prefixes or article);
    the best run wins, and in it the word least like the book's (the variant the book writes:
    ليبيننه for لَتُبَيِّنُنَّهُۥ), or the first when all match. Runs tying for best are all returned.
    Narrowed to the āyah when given."""
    sura = sura or r["sura"]
    ws = _sura_words(sura)
    if (f := _forms(r, sura)) and r.get("where") != "here":  # every form of the word (FORMS)
        from mushaf_data.spine import words
        return [w for w, _ in ws if f.search(words()[w])]
    # the āyah narrows a row about one place (its word must be in it; its neighbours may run into the
    # next āyah: بِمَا يَعۡمَلُونَ / قُلۡ 2:96-97); a row "wherever it occurs" names its first place only
    inayah = None
    if r.get("ayah") and sura == r["sura"] and r.get("where") != "all":
        inayah = {w for w, _ in ws if int(w.split(":")[1]) == r["ayah"]} or None
    raw = str(r["words"]).split()
    toks = [_key(t) for t in raw]
    keep = [i for i, t in enumerate(toks) if t]
    raw, toks = [raw[i] for i in keep], [toks[i] for i in keep]
    if not toks or max(len(t) for t in toks) < 2:
        return []
    n = len(toks)
    # the word the reading is about (`word`), its index among the book's words
    wk = _key(str(r.get("word") or ""))
    target = next((i for i, t in enumerate(toks) if t == wk or t.endswith(wk) or _sim(wk, t) == 1.0), None) if wk else None
    many = r.get("where") in ("all", "listed")
    bare = _no_article(raw[target]) if many and target is not None else None
    best, out = (0.0, 0.0, 0), []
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
            elif s < 1.0 and r.get("where") == "here" and _sim(_mud(toks[j]), _mud(ws[i + j][1])) == 1.0:
                s, exact = 1.0, 0  # the variant's opening letter; the neighbours decide, then the exact word
            others = [x for k, x in enumerate(sims) if k != j]
            score = (s, sum(others) / len(others) if others else 1.0, exact)
        else:
            j = min(range(n), key=lambda x: sims[x]) if min(sims) < 1 else max(range(n), key=lambda x: len(toks[x]))
            if inayah is not None and ws[i + j][0] not in inayah:
                continue
            score = (sum(sims) / n, 0.0, 0)
        if score > best:
            best, out = score, [ws[i + j][0]]
        elif score == best:
            out.append(ws[i + j][0])
    named_forms = (r.get("book"), r.get("page"), _key(str(r["words"]))) in ALIF_OK
    if many and not named_forms:
        # the alifs of the book's word the places are of: the row's own word when known (شنآن in "ولا
        # يجرمنكم شنآن قوم", wafi 250, is not held to يجرمنكم's none), else the longest
        bw = raw[target] if target is not None else max(str(r["words"]).split(), key=len)
        from mushaf_data.spine import words
        out = [w for w in out if _alifs(words()[w]) <= _alifs(bw)]
    if many and not named_forms and target is not None and HAMZ.search(raw[target]):
        # the skeleton drops the hamzah, so الأكل would take كُلّ and أكلها كُلَّهُۥ, الأماني مِنِّي
        from mushaf_data.spine import words
        out = [w for w in out if HAMZ.search(words()[w])]
    if target is not None:
        floor = 1.0 if r.get("where") in ("all", "listed") else 0.86 if n == 1 else 0.8  # many places: the word itself; one word alone: مِن is not متنا
        return out if best[0] >= floor and (n == 1 or best[1] >= 0.4) else []
    return out if best[0] >= (0.86 if n == 1 else 0.7) else []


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
# 2:151 had taken idah 212's row) nor رُسُلِهِۦ.
RUSUL = re.compile("^(?:[وفبل][َِ])?رُسُل[َُِ](?:نَا|كُم|هُم|هِم)")
# wafi 243: Ibn Kathīr's tashdīd in "هذه الكلمات كلها": the dual اللذين is ٱلَّذَيۡنِ (41:29), not ٱلَّذِينَ
AMUR = {"يمركم": re.compile("يَأۡمُر[َُ]كُم"), "يمرهم": re.compile("يَأۡمُر[َُ]هُم"), "تمرهم": re.compile("تَأۡمُر[َُ]هُم"),
        "ينصركم": re.compile("يَنصُر[ُۡ]كُم"), "يشعركم": re.compile("يُشۡعِر[َُ]كُم")}  # wafi 203's words, any vowel on the rāʾ
HUWA = {"هو": re.compile("^(?:[وفل]َ)*هُوَ"), "هي": re.compile("^(?:[وفل]َ)*هِيَ")}
FORMS = {("idah", 191, "يرجع"): re.compile("^[وف]?[تي]ُرۡجَعُ"),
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
         ("idah", 209, "لكل"): re.compile("ٱلۡأُكُل"),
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
         # 2026-12-02: wafi 271 "لفظ نعم في جميع مواضعه" is the particle نَعَمۡ (7:44, 7:114, 26:42, 37:18), not
         # ٱلۡأَنۡعَٰمِ (3:14), أَنۡعَمَ (4:72) or وَنِعۡمَ (8:40); wafi 273 "مالكم من إله غيره حيث ذكر" is غَيۡرُهُۥ
         # after إله, not every غَيۡر (1:7, 2:173, 3:85, 6:46)
         ("wafi", 271, "قلونعم"): re.compile("^نَعَمۡ"),
         ("wafi", 273, "منلهغيره"): re.compile("^غَيۡرُهُۥ"),
         # wafi 251 "لفظ أذن … كيف أتى" and idah 209 "(الأذن) حيث وقع، وكيف جاء": the noun أُذُن in every form
         # (5:45 ×2, 9:61 ×2, 31:7, 69:12); the quoted words had left 9:61 out of al-Wāfī's row, and al-Īḍāḥ's
         # had reached the verb ٱئۡذَن (9:49)
         ("wafi", 251, "ولذنبلذن"): re.compile("أُذُن"),
         ("idah", 209, "لذن"): re.compile("أُذُن"),
         # wafi 203 "وبإسكان الراء في هذه الألفاظ حيث ذكرت … يأمركم، يأمرهم، تأمرهم، ينصركم، يشعركم" (idah 195-196 the
         # same words): the verb with its pronoun, not a bare يَأۡمُرُ (7:28)
         **{(b, pg, k): AMUR[k] for b, pg in (("wafi", 202), ("wafi", 203), ("idah", 195), ("idah", 196))
            for k in ("يمركم", "يمرهم", "تمرهم", "ينصركم", "يشعركم")},
         # wafi 201 "من لفظى هو هي … إذا كان كل منهما مقروناً بالواو … بالفاء … أو باللام" (idah 192-193): the
         # pronoun, not لَهۡوٗا (7:51), whose letters hold هو
         **{(b, pg, k): HUWA[k] for b, pg in (("wafi", 201), ("wafi", 202), ("idah", 192), ("idah", 193)) for k in ("هو", "هي")},
         # wafi 231 "لفظ رضوان … حيث ورد": the noun, not the verb رَضُواْ (9:58, 9:59, 9:87, 9:93)
         ("wafi", 231, "رضون"): re.compile("رِضۡوَٰن"),
         # wafi 220 "تمسوهن": with the pronoun هنّ (2:236-237, 33:49), not تَمَسُّوهَا (7:73)
         ("wafi", 220, "تمسوهن"): re.compile("\u062a\u064e\u0645\u064e\u0633\u0651\u064f\u0648\u0647\u064f\u0646"),
         # wafi 222 أنا before a hamzah: the pronoun أَنَا۠ (the condition then picks the hamzah), not إِنۡ / إِنَّ
         **{("wafi", 222, k): re.compile("^(?:[وف]َ)?أَنَا۠") for k in ("نحييوميت", "ننلنذير")},
         # idah 194 Yaʿqūb's "لا خوف عليهم حيث وقع": every خَوۡفٌ after لا (the quoted words had taken 7:49 لَا خَوۡفٌ
         # عَلَيۡكُمۡ and left 7:35 فَلَا خَوۡفٌ عَلَيۡهِمۡ; al-Futūḥ v2 p193 fn 1, p207 r12 give him the fatḥ at both)
         ("idah", 194, "لخوفعليهم"): re.compile("^خَوۡفٌ"),
         # idah 208 Abū Jaʿfar's ḍamm "(العسر) و(اليسر)", which idah 46 extends to the indefinite "ذو عسرة": in al-Tawbah
         # ٱلۡعُسۡرَةِ (9:117); keyed by sūrah, so al-Baqarah's table (2:280 عُسۡرَةٖ, a place it misses) is left as reviewed
         **{("idah", 208, k, 9): re.compile(f) for k, f in (("لعسر", "عُسۡر(?!َىٰ)"), ("ليسر", "يُسۡر(?!َىٰ)"))},
         # wafi 206 "كل فعل مضارع من لفظ ينزل مضموم الأول … أو مبنياً للمجهول": in al-Tawbah also the passive تُنَزَّلَ
         # (9:64); keyed by sūrah, as above
         ("wafi", 206, "ينزل", 9): re.compile("^(?:[\u0648\u0641]\u064e)?[\u064a\u062a\u0646]\u064f\u0646\u064e\u0632\u0651[\u064e\u0650]\u0644")}

# Places a row's words fit that its page excludes, removed by hand (book, page, the row's key) → slots:
# wafi 204's النبيء ("النبيء والأنبياء والنبوة") is not نَبَإِي (6:34, the noun نبأ: KFGQPC's Qālūn and Warsh print it
# as Ḥafṣ's letters); the bare key نبي matched it.
UNPIN = {("wafi", 204, "لنبي"): {"6:34:21"}}

# Rows whose words fit more than one place, placed by hand from the quote (book, page, the row's
# words as keys) → slots: wafi 211 "أم يقولون إن إبراهيم" (2:140, not أَمۡ تَقُولُونَ عَلَى 2:80);
# wafi 216 "ليس البر أن تولوا" (2:177; 2:189's وَلَيۡسَ ٱلۡبِرُّ بِأَن has no ikhtilāf); wafi 240
# "ولا يحسبن الذين كفروا، ولا يحسبن الذين يبخلون ... فيهما" (the row names the first only).
PINS = {("wafi", 211, ("م", "يقولون")): ["2:140:2"],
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
        # wafi 257 (al-Anʿām's chapter) "لفتحنا عليهم بركات في الأعراف": 7:96, not ٱفۡتَحۡ 7:89
        ("wafi", 257, ("لفتحن",)): ["7:96:7"],
        # wafi 269 "وتذكرون الغيب زد قبل تائه … وأعاد ذكر تخفيف الذال هنا": al-Aʿrāf's first, 7:3
        ("wafi", 269, ("تذكرون",)): ["7:3:14"],
        # wafi 273 "أو أمن أهل القرى" (Ḥafṣ's one word أَوَأَمِنَ), wafi 274 "وإذ أنجاكم" (Ibn ʿĀmir's word for أَنجَيۡنَٰكُم)
        ("wafi", 273, ("و", "من", "هل", "لقري")): ["7:98:1"],
        ("wafi", 274, ("وذ", "نجكم")): ["7:141:2"],
        # idah 217 (al-Baqarah's chapter) "وزادكم في الخلق بصطة في الأعراف [٦٩]": the OCR's بضطة
        ("idah", 217, ("في", "لخلق", "بضطة")): ["7:69:22"],
        # idah 264 Abū Jaʿfar's أنا before a hamzah maksūrah "إن أنا إلا": the three places of the phrase
        ("idah", 264, ("ن", "ل")): ["7:188:23", "26:115:2", "46:9:21"],
        # idah 266 "(حَيِيَ)" with fn 2, al-Anfāl's one place
        ("idah", 266, ("حيي",)): ["8:42:29"],
        # wafi 283 "تحتها الأنهار في الآية المصدرة بقوله تعالى والسابقون الأولون": 9:100 (its مِن is
        # data/spine/slots.yaml's 9:100:17a); idah 272 "والأنصار" in the same āyah (Yaʿqūb's rafʿ)
        ("wafi", 283, ("من", "تحته", "لنهر")): ["9:100:18"],
        ("idah", 272, ("ولنصر",)): ["9:100:5"],
        # wafi 275 "لئن لم ترحمنا ربنا وتغفر لنا بتاء الخطاب في الفعلين": 7:149's وَيَغۡفِرۡ, not 7:23 تَغۡفِرۡ
        ("wafi", 275, ("وتغفر", "لن")): ["7:149:14"],
        # wafi 279 "ولكن الله قتلهم، ولكن الله رمى … في الموضعين" and "بالعدوة … في الموضعين" (al-Anfāl 17, 42): the rows
        # list two sites and had been placed at the first only
        ("wafi", 279, ("ولكن", "لله", "قتلهم")): {"ولكن": ["8:17:3", "8:17:10"], "الله": ["8:17:4", "8:17:11"]},
        ("wafi", 279, ("بلعدوة", "لدني")): ["8:42:3", "8:42:6"]}

# Farsh an uṣūl chapter states and the farsh chapters don't repeat: idah 112 (hamz mufrad), Abū
# Jaʿfar's وكأين "قرأها كابن كثير" (his tas-hīl of its hamzah is data/usul's hamz_mufrad).
EXTRA = [{"sura": 3, "ayah": 146, "word": "وكأين", "words": "وكأين", "where": "all", "sites": None,
          "readers": ["ibn_wardan", "ibn_jammaz"], "khulf": [], "reading": "قرأها كابن كثير", "condition": None,
          "quote": "قرأها كابن كثير", "book": "idah", "page": 112},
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
         # 2026-12-02: rows a chapter lists for a later sūrah ("هنا وفي الأعراف", "هنا، بالأنفال"), which combine reads in
         # their own sūrah only: wafi 203 Ibn ʿĀmir's تُغۡفَرۡ at 7:161 ("في الموضعين هنا وفي الأعراف"; Nāfiʿ's there is
         # wafi 203's own al-Aʿrāf row), wafi 240 Ḥamzah's and al-Kisāʾī's يُمَيِّزَ at 8:37 ("ليميز الله الخبيث من الطيب")
         {"sura": 7, "ayah": 161, "word": "نغفر", "words": "نغفر لكم", "where": "here", "sites": None,
          "readers": ["hisham", "ibn_dhakwan"], "khulf": [], "reading": "بتاء مضمومة وفتح الفاء", "condition": None,
          "quote": "وأما ابن عامر فأمر أن يقرأ له بتاء التأنيث المضمومة بدلا من النون في الموضعين هنا وفي الأعراف",
          "book": "wafi", "page": 203},
         {"sura": 8, "ayah": 37, "word": "ليميز", "words": "ليميز الله الخبيث", "where": "here", "sites": None,
          "readers": ["khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai"], "khulf": [],
          "reading": "بضم الياء الأولى وفتح الميم وكسر الياء الثانية مشددة", "condition": None,
          "quote": "قرأ حمزة والكسائي : حتى يميز الخبيث من الطيب هنا ، ليميز الله الخبيث من الطيب", "book": "wafi", "page": 240}]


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
    allrows = [r for r in every if r["sura"] == sura]
    general = [r for r in every if r["where"] == "all" and r["sura"] != sura]  # its sūrah: the first the book names
    pinned = {id(r) for r in allrows if _pin(r, sura)}  # placed by hand: never ambiguous
    anchors = {id(r): _pin(r, sura) or anchor(r, sura) for r in allrows}
    order_ids = list(h)
    nxt = {w: h[order_ids[i + 1]] for i, w in enumerate(order_ids[:-1])}
    # a row whose words fit several places takes the one nearest the rows that share its quote
    # (وتحشرون with ستغلبون at 3:12; وبالكتاب with وبالزبر at 3:184)
    order = {w: i for i, w in enumerate(h)}
    for r in allrows:
        ids = anchors[id(r)]
        if r["where"] == "here" and len(ids) > 1 and id(r) not in pinned:
            mates = [anchors[id(x)][0] for x in allrows if x is not r and x["quote"] == r["quote"]
                     and len(anchors[id(x)]) == 1]
            if mates:
                anchors[id(r)] = [min(ids, key=lambda w: min(abs(order[w] - order[m]) for m in mates))]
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
            problems.append({"ambiguous": r["words"], "places": ids[:6], "cite": f"{r['book']} {r['page']}"})
            continue  # which place it speaks of is unclear: not anchored
        if r["where"] != "here":
            ids = [w for w in ids if before_ok(r["reading"], nxt.get(w, "")) and prefix_ok(r["reading"], h[w])]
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
        for w in _pin(r, sura) or anchor({**r, "ayah": None}, sura):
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
