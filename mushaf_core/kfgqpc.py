"""KFGQPC's texts as they are published, read into one shape.

A file is the JSON itself (the mirror's) or KFGQPC's own package, a zip with one JSON in it (Warsh's v2.1). A verse is a
dict with `aya_no`, `aya_text` and `sura_no` (`sora` in some). v2.1 closes a verse with a glyph of its own font for the
number, U+FC00 for 1 and so on; it is read as the digits the other files write, after a no-break space (16:123 has
none), so what drops a verse's number drops it there too.
"""
import json
import zipfile
from pathlib import Path

NUMBER = 0xFC00          # the glyph of verse 1
DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def load(path: Path) -> list[dict]:
    """The file's verses, in its order. Raises where a number's glyph is not the verse's own number."""
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.endswith(".json")]
            if len(names) != 1:
                raise ValueError(f"{path.name}: {len(names)} JSON files in it, not one")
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
