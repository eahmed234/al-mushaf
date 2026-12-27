"""The farsh files judged: data/farsh_books and data/farsh_text, every entry and every written word.

    python3 -m checks.farsh_written [SŪRAH …]     # exit 1 on any problem

1. The shape (mushaf_core/farsh.py): slots of the spine, rāwī ids, cites, the twenty split once, the two files agreeing.
2. The letters: a text has the spine's characters and no sign the spine never draws, ends as it is read in waṣl, and its
   feature is on a letter that can have it.
3. The rasm (checks/farsh_rasm.py): a text keeps Ḥafṣ's skeleton unless the rāwī's muṣḥaf is listed as different there.
4. The named letter (checks/farsh_marks.py): a reading that names a mark on a letter («بإسكان العين») has it there.

`place` judges one place, as the editor asks while a word is typed; `sura` one sūrah's two files.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

from mushaf_core import farsh, yamlio
from mushaf_core.farsh_features import check_feature, group_key
from mushaf_core.paths import DATA
from mushaf_core.spine import words

from .farsh_marks import option_misses
from .farsh_rasm import problems as rasm_problems

@lru_cache(maxsize=1)
def chars() -> set[str]:
    """The spine's characters, and the small sīn below a ṣād that is read (52:37:7: KFGQPC's Ḥafṣ v3.0; the spine is of 2021)."""
    return {c for w in words().values() for c in w} | {"\u06e3"}


# Two signs the spine never draws. A nūn sākinah inside a word is bare before each of these fifteen letters (1,970 words of the
# spine, none with a sukūn), with a sukūn before a throat letter, a yāʾ or a wāw (804) and with the small mīm before a bāʾ (71);
# a yāʾ after a kasrah with no vowel of its own is never drawn with a sukūn (0 of 9,293), nor a wāw after a ḍammah (0 of 9,173).
# A nūn that ends its word is the engine's to draw (`dabt`), not this rule's.
IKHFA = "تثجدذزسشصضطظفقك"
SUKUN = "\u06e1"
_NUN_IKHFA = re.compile(f"\u0646{SUKUN}(?=[{IKHFA}])")
_OWN = set("\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0654\u0655\u0656\u0657\u065e\u08f0\u08f1\u08f2")  # a vowel, shaddah, hamzah

def _letters(t: str) -> list[list[str]]:
    """[letter, its marks] in order (a taṭwīl is a letter: it carries the marks of a hamzah or a dagger alif)."""
    out: list[list[str]] = []
    for ch in t:
        if not out or ch == "\u0640" or (unicodedata.category(ch) == "Lo"):
            out.append([ch, ""])
        else:
            out[-1][1] += ch
    return out

def _long_sukun(t: str) -> list[int]:
    """The letters of `t` that are a long yāʾ (after a kasrah) or a long wāw (after a ḍammah) drawn with a sukūn."""
    cl = _letters(t)
    return [i for i in range(1, len(cl)) if cl[i][0] in "يو" and SUKUN in cl[i][1] and not set(cl[i][1]) & _OWN
            and ("\u0650" if cl[i][0] == "ي" else "\u064f") in cl[i - 1][1]]

def fix_signs(t: str) -> str:
    """The text with the two signs the spine never draws taken off: the sukūn on a nūn before an ikhfāʾ letter inside a
    word, and the sukūn on a long yāʾ or wāw."""
    if not t:
        return t
    t = _NUN_IKHFA.sub("\u0646", t)
    cl = _letters(t)
    for i in _long_sukun(t):
        cl[i][1] = cl[i][1].replace(SUKUN, "")
    return "".join(a + m for a, m in cl)

def sign_problems(t: str) -> list[str]:
    """`fix_signs`'s two signs where a text still has them."""
    out = []
    if t and _NUN_IKHFA.search(t):
        out.append("a sukūn on a nūn before an ikhfāʾ letter: the spine draws that nūn bare (يُنزِلُ)")
    if t and _long_sukun(t):
        out.append("a sukūn on a long yāʾ or wāw (after its kasrah or ḍammah): the spine draws it bare (فِيهِ، يَقُولُ)")
    return out

@lru_cache(maxsize=1)
def _order() -> tuple[list[str], dict[str, int]]:
    order = list(words())
    return order, {w: i for i, w in enumerate(order)}

def meets_sakin(slot: str, readers: list[str], texts: dict[str, dict]) -> bool:
    """Whether one of the readers meets a sākin after the word: his own farsh text of the next slot where one is written (بل 27:66:1:
    Ibn Kathīr's أَدۡرَكَ opens on a hamzat qaṭʿ, wafi 336), else the Ḥafṣ word after it. `texts`: the sūrah's places."""
    order, pos = _order()
    i = pos[slot] + 1
    if i >= len(order):
        return False
    groups = (texts.get(order[i]) or {}).get("groups") or []
    for r in readers:
        own = [g["text"] for g in groups if r in (g.get("readers") or []) and g.get("text")]
        if any(t.startswith("\u0671") for t in own or [words()[order[i]]]):
            return True
    return False

def group_problems(slot: str, hafs: str, g: dict, texts: dict[str, dict]) -> list[str]:
    """What is wrong with the letters of one group's text."""
    t = g.get("text")
    if not isinstance(t, str) or not t:
        return ["no text: every group has letters (a reading they can't show takes a `feature` too)"]
    out = check_feature(t, g.get("feature")) + sign_problems(t)
    if re.search(f"{SUKUN}[\u06d6-\u06dc]*$", t) and meets_sakin(slot, g["readers"], texts):
        out.append("ends in a sukūn before a sākin: write the waṣl vowel (وَلَٰكِنِ ٱلشَّيَٰطِينُ)")
    out += rasm_problems(slot, hafs, t)
    if odd := set(t) - chars():
        out.append(f"characters outside the spine's: {sorted(hex(ord(c)) for c in odd)}")
    for x in g.get("from") or []:
        cite, _, reading = x.partition(": ")
        out += [f"{x}: {m}" for m in option_misses(hafs, t, reading, cite)]
    return out

def place(slot: str, d: dict, entries: list[dict], texts: dict[str, dict]) -> list[str]:
    """Everything wrong with one place of data/farsh_text. `entries` and `texts`: its sūrah's two files."""
    out = farsh.place_problems(slot, d, farsh.options(slot, entries))
    gs = d.get("groups") if isinstance(d, dict) else None
    if not isinstance(gs, list) or not all(isinstance(g, dict) and isinstance(g.get("readers"), list) for g in gs) or slot not in words():
        return out
    for g in gs:
        out += [f"{g.get('text')}: {m}" for m in group_problems(slot, words()[slot], g, texts)]
    keys = [group_key(g) for g in gs if g.get("text") and (not g.get("feature") or not check_feature(g["text"], g["feature"]))]
    if two := sorted({k for k in keys if keys.count(k) > 1}):
        out.append(f"two groups read the same (text and feature): {two}")
    return out + [f"stop {p['text']}: {m}" for p in _stops(d) for m in stop_text_problems(p["text"])]

def _stops(d: dict) -> list[dict]:
    rows = d.get("stops")
    return [p for p in rows if isinstance(p, dict) and p.get("text")] if isinstance(rows, list) else []

def stop_text_problems(t: str) -> list[str]:
    """A stop's text is read as it stands: it must decode."""
    from mushaf_model.api import Mushaf
    why = Mushaf().unreadable(t)
    return sign_problems(t) + ([f"does not decode ({why})"] if why else [])

def rule_tables(data: Path | None = None) -> set[str]:
    """The tables of uṣūl rules an entry's `usul` can name."""
    keys = yamlio.load_cached((data or DATA) / "statements" / "keys.yaml")
    return {k["table"] for k in keys.values() if k.get("table")}


def sura(n: int, entries: list[dict], texts: dict[str, dict], data: Path | None = None) -> list[tuple[str, str]]:
    """(place, problem) for everything wrong in a sūrah's two files as loaded (`data`: the folder they are of)."""
    out = []
    if not isinstance(entries, list):
        return [(f"farsh_books/{n:03d}.yaml", "is not a list of entries")]
    if not isinstance(texts, dict):
        return [(f"farsh_text/{n:03d}.yaml", "is not a map of places")]
    good = []
    for e in entries:
        found = farsh.entry_problems(n, e)
        at = e.get("place") if isinstance(e, dict) else None
        out += [(str(at[0]) if isinstance(at, list) and at else "an entry", m) for m in found]
        if not found:
            good.append(e)
            out += [(e["place"][0], f"`usul` {r}: {v!r} names no rule table (data/statements/keys.yaml `table`)")
                    for r, v in (e.get("usul") or {}).items() if str(v).split(":")[0] not in rule_tables(data)]
    if len(good) < len(entries):
        return out   # (the texts are held to the options: first those)
    seen: dict[str, bool] = {}
    for e in good:
        for s in e["place"]:
            seen[s] = seen.get(s, True) and all(o.get("base") for o in e["options"])
    out += [(s, "the options give a reading other than Ḥafṣ's and data/farsh_text has no word for it")
            for s, as_hafs in seen.items() if not as_hafs and s not in texts]
    for s, d in texts.items():
        out += [(str(s), m) for m in place(str(s), d, good, texts)]
    return out

def run(suras, out=print) -> int:
    n = places = 0
    for su in suras:
        entries, texts = farsh.books(su), farsh.texts(su)
        places += len(texts)
        for s, m in sura(su, entries, texts):
            n += 1
            out(f"  {s}: {m}")
    out(f"{places} farsh places, {n} problems")
    return n


if __name__ == "__main__":
    sys.exit(1 if run(list(map(int, sys.argv[1:])) or range(1, 115)) else 0)
