"""Option text by rule, for the few readings that are one plain change to the Ḥafṣ word (2026-12-02).

    python3 -m pipeline.farsh_ops measure      # every written case of pipeline/out/farsh_text against the rules

A rule is trusted (TRUSTED) only when, over every written case (sūrahs 1-9: 681 cases, written by Sonnet writers or
by hand and checked against KFGQPC), it gives the written text every time it applies. `pipeline.farsh_text fill` uses a
trusted rule only where every option of a case is the Ḥafṣ word or one trusted rule, the options are a clean partition
of the twenty (no khulf) and no reading needs a feature.

The rules:
  mudari    "بالياء", "بتاء الخطاب", "بنون العظمة", "بياء التذكير", "بتاء التأنيث" … and nothing else: the first letter
            after a prefix (وَ، فَ، لِ، سَ), when it is ي ت ن, becomes the named letter, its marks kept
  vowel     "بفتح الكاف", "بإسكان العين", "بضم الميم", "بكسر الباء" … and nothing else: the named letter, when the word has it
            once (the hamzah never), takes the named vowel, its shaddah kept

Measured on the 681 written cases of 1-9 (2026-12-02): mudari 48 of 48 written groups, vowel 82 of 83 (the one other is
k513, 7:55 وَخِفۡيَةً, whose writer dropped the Ḥafṣ word's pause sign: the written text, not the rule). Both trusted.
A shaddah rule ("بتشديد X", "بتخفيف X") found no written group to test against and was left out; so were the iʿrāb words
("بالرفع", "بخفض الراء": the pronoun after the letter changes too, غَيۡرُهُۥٓ / غَيۡرِهِۦٓ) and every reading of more than one change.
"""
from __future__ import annotations

import json
import re

from mushaf_data.text import clusters

LETTER = {"الباء": "ب", "التاء": "ت", "الثاء": "ث", "الجيم": "ج", "الحاء": "ح", "الخاء": "خ", "الدال": "د", "الذال": "ذ",
          "الراء": "ر", "الزاي": "ز", "السين": "س", "الشين": "ش", "الصاد": "ص", "الضاد": "ض", "الطاء": "ط", "الظاء": "ظ",
          "العين": "ع", "الغين": "غ", "الفاء": "ف", "القاف": "ق", "الكاف": "ك", "اللام": "ل", "الميم": "م", "النون": "ن",
          "الهاء": "ه", "الواو": "و", "الياء": "ي"}
VOW = {"فتح": "َ", "ضم": "ُ", "كسر": "ِ", "إسكان": "ۡ", "اسكان": "ۡ", "سكون": "ۡ", "تسكين": "ۡ"}
MARKS = "َُِْۡ"
SHADDA = "ّ"
PREFIX = re.compile("^(?:[وف][َ]|ل[ِ]|س[َ])")
MUDARI = {"ياء": "ي", "الياء": "ي", "تاء": "ت", "التاء": "ت", "نون": "ن", "النون": "ن"}
MUDARI_WORDS = {"الغيب", "الغيبة", "الخطاب", "التأنيث", "التذكير", "العظمة", "على", "المضارعة", "بالغيب", "بالخطاب",
                "بالتأنيث", "بالتذكير"}
TRUSTED = {"mudari", "vowel", "same"}  # by `measure` (the module's doc)


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", "", t or "")).strip()


def _one(cls: list[str], letter: str, start: int = 0) -> int | None:
    at = [i for i, c in enumerate(cls) if i >= start and c[:1] == letter]
    return at[0] if len(at) == 1 else None


WEAK = "\u0627\u0648\u064a\u0649"
NUN_END = re.compile("(?:\u0646\u06e1?|[\u064b-\u064d\u08f0-\u08f2\u0656\u0657\u065e])[\u06d6-\u06ed]*$")


def apply(reading: str, hafs: str, prev: str = "") -> tuple[str, str] | None:
    """(rule, text) when the reading is one rule's plain change to the Ḥafṣ word, else None. Not where the reading
    spells the word itself ("بفتح اللام (مولاها)"), where the letter changed stands before a wāw, yāʾ or alif (the
    change reaches the madd letter: يُوصِي / يُوصَىٰ, هُزُوٗا, ٱلسَّوۡءِ / ٱلسُّوٓءِ), on the word's first letter made sākin,
    or where a nūn or tanwīn before a new yāʾ or nūn merges into it (أَن يُّقۡبَلَ)."""
    if re.search("\\(\\s*[\u0621-\u064a]+\\s*\\)", reading or ""):  # one word in brackets: the word spelled
        return None
    r = _norm(reading).replace("\u0640", "")
    cls = clusters(hafs)
    toks = r.split()
    # mudari: "بالياء على الغيب", "بتاء الخطاب", "بنون العظمة", "بالتذكير (بالياء)" → after _norm "بالتذكير"
    head = re.fullmatch("ب(ال)?(ياء|تاء|نون)", toks[0]) if toks else None
    if head and all(t in MUDARI_WORDS for t in toks[1:]):
        new = MUDARI[head.group(2)]
        i = 1 if cls and PREFIX.match(cls[0]) else 0
        if i < len(cls) and cls[i][:1] in "يتن":
            if cls[i][:1] == new:
                return "same", hafs  # the Ḥafṣ word's own letter ("بتاء الخطاب" where Ḥafṣ reads the tāʾ)
            if i == 0 and new in "ين" and NUN_END.search(prev):
                return None
            return "mudari", "".join(cls[:i] + [new + cls[i][1:]] + cls[i + 1:])
        return None
    m = re.fullmatch("ب(فتح|ضم|كسر|إسكان|اسكان|سكون|تسكين)(?: (?:ضم|فتح|كسر))? (ال\\S+)", r)
    if m and m.group(2) in LETTER:
        start = 1 if cls and PREFIX.match(cls[0]) else 0
        i = _one(cls, LETTER[m.group(2)], start)
        if i is None or (i + 1 < len(cls) and cls[i + 1][:1] in WEAK) or (i == start and VOW[m.group(1)] == "\u06e1") \
                or (i == 0 and cls[0][:1] in "\u0671"):
            return None
        c = cls[i]
        body = "".join(ch for ch in c[1:] if ch not in MARKS)
        sh = SHADDA if SHADDA in body else ""
        rest = body.replace(SHADDA, "")
        return "vowel", "".join(cls[:i] + [c[0] + sh + VOW[m.group(1)] + rest] + cls[i + 1:])
    return None


def _prev(slot: str) -> str:
    """The word before the slot (a nūn or tanwīn at its end merges into a new yāʾ or nūn)."""
    from mushaf_data.spine import words
    i = _pos().get(slot, 0)
    return words()[list(words())[i - 1]] if i else ""


_POS: dict[str, int] = {}


def _pos() -> dict[str, int]:
    if not _POS:
        from mushaf_data.spine import words
        _POS.update({w: i for i, w in enumerate(words())})
    return _POS


def measure() -> dict:
    """Every written group whose options are all one rule's: the rule's text against the written text."""
    from collections import Counter

    from .farsh_text import WORK, check, written
    cs = json.loads((WORK / "keys.json").read_text(encoding="utf-8"))
    done = written(cs)
    ok, bad = Counter(), []
    for c in cs:
        d = done.get(c["key"])
        if not d or check(c, d):
            continue
        for g in d["groups"]:
            if g.get("base") or not g.get("options") or g.get("feature"):
                continue
            outs = {apply(c["options"][n - 1]["reading"], c["hafs"], _prev(c["slots"][0])) for n in g["options"]}
            if None in outs or len({t for _, t in outs}) != 1:
                continue
            rule, text = next(iter(outs))
            if text == g["text"]:
                ok[rule] += 1
            else:
                bad.append({"key": c["key"], "rule": rule, "hafs": c["hafs"], "reading": c["options"][g["options"][0] - 1]["reading"],
                            "rule_text": text, "written": g["text"]})
    return {"agree": dict(ok), "differ": bad}


if __name__ == "__main__":
    r = measure()
    print(json.dumps(r["agree"]), len(r["differ"]))
    for x in r["differ"]:
        print(" ", json.dumps(x, ensure_ascii=False))
