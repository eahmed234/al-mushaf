"""KFGQPC's texts as they are published, read into one shape.

A file is the JSON itself (the mirror's) or KFGQPC's own package, a zip with one JSON in it (its v2.x) or one Word file (its
v3.0: six riwāyāt). A verse is a dict with `aya_no`, `aya_text` and `sura_no` (`sora` in some). v2.1 closes a verse with a glyph of
its own font for the number, U+FC00 for 1 and so on; it is read as the digits the other files write, after a no-break space
(16:123 has none), so what drops a verse's number drops it there too.

v3.0 is a paragraph for a sūrah's name (in Qālūn's some stand at the end of the verses before), one for its basmalah and the rest its
verses, each closed by U+06DD and its number, with no sūrah number: a sūrah is where the numbers start again at 1. It writes with
letters that Unicode added for these muṣḥafs (an alif with its vowel or its dot in one character, the open tanwīns, the ṣah). `v3`
puts them back as the other files write them, so one set of rules reads every text; what it does not know stays as it is, and `load`
refuses it. One thing is not put back: al-Sūsī's v3.0 has a dot for the imālah and another for the taqlīl, where his older text has a
dot and a small mīm; both are read as the dot (`checks.kfgqpc.norm` makes one mark of the older two as well).

Taking the files apart is slow (the Word files most of all), so `load` keeps what it read under build/cache/kfgqpc/, one file
for each source, with the sha256 of the source's bytes and of this module: a changed file or a changed reader is read again. Only a file of sources/ is
kept: a test's own file is read each time and leaves nothing behind.
"""
import hashlib
import json
import os
import re
import tempfile
import zipfile
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree

from mushaf_core.paths import BUILD, SOURCES

CACHE = BUILD / "cache" / "kfgqpc"
_READ: dict[str, list[dict]] = {}     # what this process has read, by the cache's key

NUMBER = 0xFC00          # the glyph of verse 1
DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
SURAHS = 114

# v3.0's letters as v2.1 writes them, first those of more than one character. Each was set beside v2.1's word (2026-12-26, every
# word of Warsh): the vowel of an alif with a dot stands before the dot, and the dot before an alif that lost its hamzah after it.
_V3_ORDER = [(re.compile("\u0876([\u064e-\u0650]?)"), "\u0627\\1\u06ec"),    # alif, a dot above (naql, tas-hīl)
             (re.compile("\u0878([\u064e-\u0650]?)"), "\u0627\\1\u06df"),    # alif, a dot in its middle, at the left
             (re.compile("\u0879([\u064e-\u0650]?)"), "\u0627\\1\u06ea"),    # alif, a dot below
             (re.compile("\u0887(\u064e?)\u0627"), "\u0627\\1\u06df")]       # a dot on the line before an alif
_V3 = str.maketrans({0x0870: "\u0627\u064e", 0x0872: "\u0627\u064f", 0x0874: "\u0627\u0650",   # alif with its fatḥah, ḍammah, kasrah
                     0x0871: "\u0627\u064e", 0x0875: "\u0627\u0650", 0x200D: None,               # al-Sūsī's fatḥah and kasrah; a joiner
                     0x0873: "\u0627\u06df", 0x0887: "\u06df", 0x0888: "\u06df",               # the stroke or dot of a dropped hamzah
                     0x08F0: "\u0657", 0x08F1: "\u065e", 0x08F2: "\u0656",                     # the open tanwīns
                     0x065C: "\u06ea", 0x06D1: "\u06e7", 0x08C9: "\u06e6", 0x08CC: "\u06d6"})  # imālah's dot, small yāʾs, the ṣah
# what a text may hold once read: the letters and marks of the other files (U+066E is a hamzah's seat with no dots), spaces and
# the direction mark
_KNOWN = re.compile("[\u0621-\u063a\u0640-\u065f\u066e\u0670\u0671\u06d2\u06d6-\u06dc\u06de-\u06ed \xa0\u200f]*")
_NAME = re.compile("\\s*سُورَةُ [^\u06dd]+")    # a sūrah's name
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _number(digits: str) -> int:
    return int(digits)   # (int reads the Arabic digits)


def _paragraphs(word: zipfile.ZipFile) -> list[str]:
    """A Word file's paragraphs, a line break or a tab in one as a space."""
    out = []
    with word.open("word/document.xml") as f:
        for _, p in ElementTree.iterparse(f):
            if p.tag == _W + "p":
                out.append("".join(e.text or "" if e.tag == _W + "t" else " " for e in p.iter()
                                   if e.tag in (_W + "t", _W + "br", _W + "cr", _W + "tab") and not (e.tag == _W + "tab" and e.attrib)))
                p.clear()
    return out


def v3(text: str) -> str:
    """v3.0's letters as the older texts write them."""
    for new, old in _V3_ORDER:
        text = new.sub(old, text)
    return text.translate(_V3)


def _word_verses(paragraphs: list[str], name: str) -> list[dict]:
    """The verses of a v3.0 text. Raises where the numbers are not 1, 2, 3 … in each sūrah, where a paragraph with verses has words
    after its last number that are no sūrah's name, where the sūrahs are not 114, or at a character neither the older texts nor `v3`
    have."""
    out, surah, last = [], 0, 0
    for p in paragraphs:
        *verses, rest = re.split("\u06dd([٠-٩]+)", p)
        if not verses:
            if re.search("[٠-٩]", p):
                raise ValueError(f"{name}: a number with no verse sign before it, after {surah}:{last}")
            continue                    # a sūrah's name, or a basmalah that is no verse
        for text, digits in zip(verses[::2], verses[1::2]):
            n = _number(digits)
            if n == 1:
                surah += 1
            elif n != last + 1:
                raise ValueError(f"{name}: verse {n} after {surah}:{last}")
            last, text = n, v3(text).strip()
            if not _KNOWN.fullmatch(text):
                odd = sorted({f"U+{ord(c):04X}" for c in text if not _KNOWN.fullmatch(c)})
                raise ValueError(f"{name}: {surah}:{n} has {', '.join(odd)}, which no older text of KFGQPC's has")
            out.append({"sura_no": surah, "aya_no": n, "aya_text": text + "\xa0" + digits})
        if _NAME.fullmatch(rest):
            last = 0                    # the next sūrah's name: verse 1 is next
        elif rest.strip():
            raise ValueError(f"{name}: words after {surah}:{last} with no number")
    if surah != SURAHS:
        raise ValueError(f"{name}: {surah} sūrahs, not {SURAHS}")
    return out


@lru_cache(maxsize=None)
def _reader_hash() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def load(path: Path) -> list[dict]:
    """The file's verses, in its order, the caller's own to change. Raises where a number's glyph is not the verse's own number,
    and where a Word file is not a whole text (`_word_verses`)."""
    key = hashlib.sha256(f"{_reader_hash()} {path.suffix} ".encode() + hashlib.sha256(path.read_bytes()).digest()).hexdigest()
    if key not in _READ:
        _READ[key] = _kept(path, CACHE / f"{path.name}.json", key) if path.resolve().is_relative_to(SOURCES.resolve()) else _read(path)
    return [dict(a) for a in _READ[key]]


def _kept(path: Path, file: Path, key: str) -> list[dict]:
    """`_read(path)`, from `file` when it holds the answer to `key`; else read and kept there (by rename: several processes may
    write it at once)."""
    try:
        kept = json.loads(file.read_bytes())
        if kept["key"] == key:
            return kept["verses"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    verses = _read(path)
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=file.parent, suffix=".tmp", delete=False) as t:
            json.dump({"key": key, "verses": verses}, t, ensure_ascii=False)
        os.replace(t.name, file)
    except OSError:
        pass                        # nowhere to keep it: read again next time
    return verses


def _read(path: Path) -> list[dict]:
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            words = [n for n in z.namelist() if n.endswith(".docx")]
            names = [n for n in z.namelist() if n.endswith(".json")]
            if len(words) == 1 and not names:   # (v2.1 has a Word file too, beside its JSON)
                with z.open(words[0]) as f, zipfile.ZipFile(f) as w:
                    return _word_verses(_paragraphs(w), path.name)
            if len(names) != 1:
                raise ValueError(f"{path.name}: {len(names)} JSON files in it, not one, and {len(words)} Word files")
            raw = z.read(names[0])
    else:
        raw = path.read_bytes()
    verses = json.loads(raw.decode("utf-8-sig"))
    for a in verses:
        t, n = a["aya_text"], int(a["aya_no"])
        if NUMBER <= ord(t[-1]) < NUMBER + 286:
            if ord(t[-1]) != NUMBER + n - 1:
                raise ValueError(f"{path.name}: verse {a.get('sura_no', a.get('sora'))}:{n} closes with the number {ord(t[-1]) - NUMBER + 1}")
            a["aya_text"] = t[:-1].rstrip() + "\xa0" + str(n).translate(DIGITS)
    return verses
