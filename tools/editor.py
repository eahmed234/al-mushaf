"""The farsh editor: a page in your browser to read a sūrah's farsh beside the book's pages and correct it.

    .venv/bin/python tools/editor.py                 # http://127.0.0.1:8765, opened in the browser
    .venv/bin/python tools/editor.py --port 9000 --no-open

Pick a sūrah and a place: the page shows Ḥafṣ's word in its āyah, what the books say there (the statements of
data/farsh_books), how each group of ruwāt reads it (data/farsh_text) with KFGQPC's word for the eight ruwāt it prints,
and the cited book page. Three corrections: a text, the statements with their texts, or no farsh here. Each is checked as
you type (checks/farsh_written.py: the shape, the rasm, the marks a reading names) and saved to the two files, where only
the lines of that place change. "Revert" gives a place back what the last commit has. "Check" runs tools/check.py: what
your changes since the last commit move in every rāwī's reading.

Book pages come from books/ (tools/fetch_books.py): an image with PyMuPDF (the repo's .venv has it), else the text.
Local only: it listens on 127.0.0.1 and answers no other host or origin.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
import threading
import time
import unicodedata
import webbrowser
from collections import Counter
from copy import deepcopy
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from checks import farsh_written  # noqa: E402
from mushaf_core import farsh  # noqa: E402
from mushaf_core.paths import BOOKS, SOURCES  # noqa: E402
from mushaf_core.ruwat import QARI, RUWAT  # noqa: E402
from mushaf_core.spine import words  # noqa: E402

STATIC = ROOT / "tools" / "editor"
FONT = SOURCES / "kfgqpc" / "mirror" / "hafs" / "hafs.18.ttf"
RAWI_AR = dict(zip(RUWAT, ["قالون", "ورش", "البزي", "قنبل", "الدوري", "السوسي", "هشام", "ابن ذكوان", "شعبة", "حفص",
                           "خلف", "خلاد", "أبو الحارث", "دوري الكسائي", "ابن وردان", "ابن جماز", "رويس", "روح", "إسحاق",
                           "إدريس"]))
QARI_AR = dict(zip(QARI, ["نافع", "ابن كثير", "أبو عمرو", "ابن عامر", "عاصم", "حمزة", "الكسائي", "أبو جعفر", "يعقوب",
                          "خلف العاشر"]))
BOOK_AR = {"wafi": "الوافي", "idah": "الإيضاح", "budur": "البدور"}
FILES = ("farsh_books", "farsh_text")


# --- what the page shows ----------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def sura_names() -> dict[int, tuple[str, str]]:
    """sūrah → (Arabic name, English name), from KFGQPC's Ḥafṣ file (sources/)."""
    f = SOURCES / "kfgqpc" / "mirror" / "hafs" / "hafsData_v18.json"
    out = {}
    if f.exists():
        for a in json.loads(f.read_text(encoding="utf-8")):
            out.setdefault(a["sora"], (a["sora_name_ar"], a["sora_name_en"]))
    return out


def slot_id(v) -> str:
    """`9:36:7` as the spine writes it, or a ValueError."""
    m = re.fullmatch(r"\s*(\d+):(\d+):(\d+)\s*", str(v))
    s = ":".join(str(int(x)) for x in m.groups()) if m else str(v)
    if s not in words():
        raise ValueError(f"{s} is not a word of the Ḥafṣ spine (sūrah:āyah:word)")
    return s


def files(n: int) -> tuple[list[dict], dict[str, dict]]:
    """The sūrah's two files as they are now."""
    out = []
    for kind, empty in zip(FILES, ([], {})):
        f = farsh.path(kind, n)
        out.append((farsh.parse(f.read_text(encoding="utf-8")) if f.exists() else None) or empty)
    return out[0], out[1]


def _git(*args: str) -> str:
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return p.stdout if p.returncode == 0 else ""


@lru_cache(maxsize=256)
def _at_commit(commit: str, n: int) -> tuple[list[dict], dict[str, dict]] | None:
    texts = [_git("show", f"{commit}:data/{kind}/{n:03d}.yaml") for kind in FILES]
    try:
        books, places = farsh.parse(texts[0]) or [], farsh.parse(texts[1]) or {}
        farsh.books_text(n, books), farsh.texts_text(n, places)   # (a file of another form cannot be written in this one)
    except (ValueError, KeyError):
        return None
    return books, places


def committed(n: int) -> tuple[list[dict], dict[str, dict]] | None:
    """The sūrah's two files at the last commit; None where that commit has them in another form."""
    return _at_commit(_git("rev-parse", "HEAD").strip(), n)


def _at(s: str, books: list, texts: dict) -> tuple:
    """All the two files say of one place."""
    return [(e["options"], e.get("usul")) for e in books if s in e["place"]], texts.get(s)


def changed(n: int, books: list, texts: dict) -> set[str]:
    """The sūrah's places that are not as the last commit has them."""
    old = committed(n)
    if old is None:
        return set()
    slots = {s for b in (books, old[0]) for e in b for s in e["place"]} | set(texts) | set(old[1])
    return {s for s in slots if _at(s, books, texts) != _at(s, *old)}


def suras() -> list[dict]:
    """The sūrahs, with their places and the places changed since the last commit counted."""
    names = sura_names()
    differ = {int(m) for m in re.findall(r"/(\d{3})\.yaml$", _git("diff", "--name-only", "HEAD", "--", *(f"data/{k}" for k in FILES)), re.M)}
    out = []
    for n in range(1, 115):
        x = {"n": n, "ar": names.get(n, ("", ""))[0], "en": names.get(n, ("", ""))[1], "changed": 0, "problem": ""}
        try:
            if n in differ:
                books, texts = files(n)
                x["changed"] = len(changed(n, books, texts))
        except ValueError as ex:
            x["problem"] = str(ex)
        out.append(x)
    return out


def draft(s: str, books: list, texts: dict) -> dict:
    """The place as the starting point of an edit: {split, options}. `split`: each rāwī is in one statement, or in several
    with khulf, so each statement has a text of its own to give; elsewhere the statements speak of two things (a vowel, and
    how a letter is said) and the texts are the groups'. `apart`, on a statement: [{readers, text}],
    those of its readers whose word another group writes (52:37, Ḥafṣ's ṣād), and with no text those of its khulf who are not
    given its way (one outside the ṭarīq: docs/decisions.md); the statement still says what its page says."""
    opts, d = farsh.options(s, books), texts.get(s)
    count = Counter(r for o in opts for r in o["readers"])
    split = all(count[r] == 1 or r in o["khulf"] for o in opts for r in o["readers"])
    out = []
    for o in opts:
        x = {k: deepcopy(o[k]) for k in ("readers", "khulf", "reading", "cite")} | {"base": bool(o.get("base")), "text": ""}
        mine = [g for g in d["groups"] if set(o["readers"]) <= set(g["readers"])] if split and d else []
        g = next((g for g in mine if farsh.ref(o) in g["from"]), mine[0] if len(mine) == 1 else None)
        if split and d and not mine:
            g, x["apart"] = _parts(o, d["groups"])
        if g:
            x["text"] = "" if o.get("base") and g.get("base") else g["text"]
            x |= {k: g[k] for k in ("feature", "wanted") if k in g}
            if first := [r for r in o["readers"] if r in g.get("first", [])]:
                x["first"] = first
        out.append(x)
    return {"split": split, "options": out}


def _parts(o: dict, groups: list[dict]) -> tuple[dict | None, list[dict]]:
    """A statement no one group holds: the group most of its readers are in, and the others (`draft`, `apart`)."""
    left, parts = list(o["readers"]), []
    for g in groups:
        if farsh.ref(o) in g["from"] and (his := [r for r in left if r in g["readers"]]):
            parts.append((g, his))
            left = [r for r in left if r not in his]
    if any(r not in o["khulf"] or not any(r in g["readers"] for g in groups) for r in left):
        return None, []
    most = max(parts, key=lambda p: len(p[1]), default=(None, []))
    apart = [{"readers": his, "text": g["text"]} | ({"first": f} if (f := [r for r in his if r in g.get("first", [])]) else {})
             for g, his in parts if g is not most[0]]
    return most[0], apart + ([{"readers": left, "text": ""}] if left else [])


def _row(s: str, books: list, texts: dict, changes: set[str]) -> dict:
    d = draft(s, books, texts)
    return {"slot": s, "hafs": words().get(s), "split": d["split"], "text": texts.get(s), "draft": d["options"],
            "changed": s in changes,
            "entries": [{"places": e["place"], "options": e["options"], **({"usul": e["usul"]} if e.get("usul") else {})}
                        for e in books if s in e["place"]]}


def sura(n: int) -> dict:
    """A sūrah's farsh places in the order of the text, each with its entries and texts; the āyāt they are in."""
    from mushaf_core.spine import wid
    books, texts = files(n)
    changes = changed(n, books, texts)   # (a place taken out is among them: it can be reverted)
    slots = sorted({s for e in books for s in e["place"]} | set(texts) | changes, key=wid)
    want = {s.rsplit(":", 1)[0] for s in slots}
    ayat: dict[str, list] = {}
    for w, t in words().items():
        if w.rsplit(":", 1)[0] in want:
            ayat.setdefault(w.rsplit(":", 1)[0], []).append([w, t])
    return {"n": n, "ar": sura_names().get(n, ("", ""))[0], "en": sura_names().get(n, ("", ""))[1],
            "rows": [_row(s, books, texts, changes) for s in slots], "ayat": ayat, "can_revert": committed(n) is not None}


def slot(s: str) -> dict:
    """Any word of the spine, farsh place or not (to add a place)."""
    s = slot_id(s)
    n = int(s.split(":")[0])
    books, texts = files(n)
    a = s.rsplit(":", 1)[0]
    return {"row": _row(s, books, texts, changed(n, books, texts)),
            "ayah": [[w, t] for w, t in words().items() if w.startswith(a + ":")]}


@lru_cache(maxsize=1)
def marks() -> list[dict]:
    """The marks the spine writes, most used first: the palette for typing a text (a text may use no other character)."""
    c = Counter(ch for w in words().values() for ch in w if unicodedata.category(ch) == "Mn")
    return [{"ch": ch, "name": unicodedata.name(ch, hex(ord(ch))).lower(), "uses": k} for ch, k in c.most_common()]


def names() -> dict:
    return {"ruwat": RUWAT, "qari": QARI, "rawi_ar": RAWI_AR, "qari_ar": QARI_AR, "book_ar": BOOK_AR}


# --- checking and saving an edit --------------------------------------------------------------------------------------

# An edit, as the page sends it: `at` (a slot or several of one entry), `note` (the place's note; empty: none), `stops` (the
# place's own stops, where they change) and one of
#   text     [{readers, text}]: the word as a group reads it, named by exactly the group's readers
#   options  [{readers, khulf, reading, cite, text, base, first, feature, wanted, apart}]: every statement at the place, with its
#            text (none where it is Ḥafṣ's word: he is among the readers, or `base` is true; none where no reader is given it: `draft`, `apart`)
#   first    [{readers, text}]: whose first reading the text is (`text +ishmam`: the group with that feature)
#   remove   true: no farsh here

def mark_base(opts: list[dict]) -> None:
    """`base` on the options that read Ḥafṣ's word: those he is among, and those given as such. Where he has khulf across options his first is base (the
    book names the other «الوجه الثاني»: 30:54 wafi 281, 52:37 wafi 364, 76:4 wafi 375), and a later one only where every
    reader of it reads the first too and no `feature` tells it apart (12:11)."""
    first = None
    for o in opts:
        if "hafs" in o["readers"] or o["text"]:
            o.pop("base", None)
        if "hafs" not in o["readers"] or (first is not None and o.get("feature")):
            continue
        if "hafs" in o["khulf"]:
            if first is None:
                first = o
            elif not set(o["readers"]) <= set(first["readers"]):
                continue
        o["base"] = True


def _taken(o: dict) -> list[str]:
    """The statement's readers who are given its way in its own text (`draft`)."""
    return [r for r in o["readers"] if not any(r in a["readers"] for a in o.get("apart", []))]


def _groups(hafs: str, opts: list[dict]) -> list[dict]:
    """The groups the options' texts make: one for each text and feature, in the options' order."""
    out: list[dict] = []
    each = [{**o, "readers": _taken(o)} for o in opts]
    each += [{**{k: o[k] for k in ("reading", "cite")}, **a} for o in opts for a in o.get("apart", []) if a["text"]]
    for o in each:
        if not o["readers"]:
            continue
        g = next((g for g in out if g["text"] == o["text"] and g.get("feature") == o.get("feature")), None)
        if g is None:
            g = {"text": o["text"], "readers": [], "from": []}
            if o.get("feature"):
                g["feature"] = o["feature"]
            elif o["text"] == hafs:
                g["base"] = True
            out.append(g)
        g["readers"] = [r for r in RUWAT if r in {*g["readers"], *o["readers"]}]
        if farsh.ref(o) not in g["from"]:
            g["from"].append(farsh.ref(o))
        if o.get("wanted"):
            g["wanted"] = o["wanted"]
        if o.get("first"):
            g["first"] = [r for r in RUWAT if r in {*g.get("first", []), *o["first"]}]
    count = Counter(r for g in out for r in g["readers"])
    for g in out:
        if k := [r for r in g["readers"] if count[r] > 1]:
            g["khulf"] = k
    return out


def _in_turn(new: list[dict], old: list[dict]) -> list[dict]:
    """The groups in the order the place has them, a new one last: a rāwī's first reading is his first group's unless `first`
    says another."""
    key = lambda g: (g["text"], str(g.get("feature")))  # noqa: E731
    turn = [key(g) for g in old]
    for g in new:
        src = next((x["from"] for x in old if key(x) == key(g)), [])
        g["from"].sort(key=lambda x: src.index(x) if x in src else len(src))  # noqa: B023
    return sorted(new, key=lambda g: turn.index(key(g)) if key(g) in turn else len(turn))


def _refer(groups: list[dict], old: list[dict], new: list[dict]) -> None:
    """The groups' `from` where the statements change and the texts stay: a statement named as before, or with the readers it
    had in its turn, stays with its groups; another goes to the groups that have a reader of it."""
    was = {farsh.ref(o) for o in old}
    for g in groups:
        src = []
        for i, o in enumerate(new):
            r = farsh.ref(o)
            if r not in was and i < len(old) and old[i]["readers"] == o["readers"]:
                mine = farsh.ref(old[i]) in g["from"]
            else:
                mine = r in g["from"] if r in was else bool(set(o["readers"]) & set(g["readers"]))
            if mine and r not in src:
                src.append(r)
        g["from"] = src


def _named(g: dict, t: str) -> bool:
    """Whether `t` names the group: its text, with ` +feature` after it where another group has the same letters."""
    text, _, name = t.partition(" +")
    return g["text"] == text and (not name or (g.get("feature") or {}).get("name") == name)


def _retext(groups: list[dict], rows: list[dict], bad) -> None:
    for x in rows:
        g = next((g for g in groups if set(g["readers"]) == set(x["readers"])), None)
        if g is None:
            bad(f"no group is read by exactly {' '.join(x['readers'])}; the groups: "
                + "; ".join(farsh.short(g["readers"]) for g in groups))
        elif g.get("base"):
            bad(f"{farsh.short(x['readers'])} read Ḥafṣ's word: its text is the spine's")
        else:
            g["text"] = x["text"]


def _put_first(groups: list[dict], rows: list[dict], bad) -> None:
    for x in rows:
        for r in x["readers"]:
            mine = [g for g in groups if r in g["readers"]]
            hit = [g for g in mine if _named(g, x["text"])]
            if len(mine) < 2:
                bad(f"{r} has one reading here: there is no order to give")
            elif len(hit) != 1:
                bad(f"{r} has {len(hit)} readings written {x['text']}; his: " + "; ".join(g["text"] for g in mine))
            else:
                for g in mine:
                    left = [y for y in RUWAT if y in g.get("first", []) and y != r or g is hit[0] and y == r]
                    g.pop("first", None)
                    if left:
                        g["first"] = left


def _take_out(books: list[dict], slots: list[str]) -> list[dict]:
    """The entries without these places; an entry with no place left goes."""
    out = []
    for e in books:
        left = [s for s in e["place"] if s not in slots]
        if left:
            out.append(e if len(left) == len(e["place"]) else {**e, "place": left, "words": _words(left)})
    return out


def _words(slots: list[str]) -> str:
    return " ".join(words()[s] for s in slots[:6])


def _apart(a: dict, readers: list[str], bad) -> dict:
    out = {"readers": [r for r in farsh.names(a.get("readers"), bad) if r in readers], "text": farsh_written.fix_signs(str(a.get("text", "")).strip())}
    first = [r for r in farsh.names(a.get("first"), bad) if r in out["readers"]]
    return out | ({"first": first} if first else {})


def _clean(edit: dict, kind: str, bad) -> list[dict]:
    """The rows of an edit: readers as rāwī ids in order, texts as the spine draws them."""
    out = []
    for x in edit[kind]:
        x = {k: v for k, v in x.items() if v}
        x["readers"] = farsh.names(x.get("readers"), bad)
        text, plus, name = str(x.get("text", "")).strip().partition(" +")
        x["text"] = farsh_written.fix_signs(text) + plus + name
        if kind == "options":
            x["khulf"] = farsh.names(x.get("khulf"), bad)
            x["apart"] = [a for y in x.get("apart", []) if (a := _apart(y, x["readers"], bad))["readers"]]
            x["reading"], x["cite"] = str(x.get("reading", "")).strip(), str(x.get("cite", "")).strip()
        out.append(x)
    return out


def apply(edit: dict, books: list[dict], texts: dict[str, dict]) -> tuple[list[dict], dict[str, dict], list[str]]:
    """The sūrah's two files with the edit made, and what keeps it from being made."""
    problems: list[str] = []
    bad = problems.append
    at = edit.get("at")
    slots = [slot_id(x) for x in (at if isinstance(at, list) else [at] if at else [])]
    kinds = [k for k in ("text", "options", "first", "remove") if edit.get(k)]
    if not slots:
        bad("no `at`: which word?")
    elif len({s.split(":")[0] for s in slots}) > 1:
        bad("the places are not of one sūrah")
    if len(kinds) > 1 or not (kinds or "note" in edit or "stops" in edit):
        bad("one of `text`, `options`, `first` or `remove`")
    if problems:
        return books, texts, problems
    kind = kinds[0] if kinds else None
    texts = {**texts, **{s: deepcopy(texts[s]) for s in slots if s in texts}}
    if kind == "remove":
        if not any(s in e["place"] for e in books for s in slots):
            bad("no farsh place here to take out")
        return _take_out(books, slots), {s: d for s, d in texts.items() if s not in slots}, problems
    if kind in ("text", "first") or kind is None:
        rows = _clean(edit, kind, bad) if kind else []
        for s in slots:
            if s not in texts:
                bad(f"{s} has no text to correct: give the statements with their texts")
            elif kind:
                (_retext if kind == "text" else _put_first)(texts[s]["groups"], rows, bad)
    else:
        rows = _clean(edit, "options", bad)
        mark_base(rows)
        opts = [{k: x[k] for k in farsh.OPTION_KEYS if k in x} for x in rows]
        before = {s: farsh.options(s, books) for s in slots}
        for s in slots:
            full = [{**x, "text": x["text"] or (words()[s] if "hafs" in x["readers"] or x.get("base") else "")} for x in rows]
            asks = [j for j, x in enumerate(full, 1) if not x["text"] and _taken(x)]
            if s in texts and not draft(s, books, texts)["split"] and not any(x["text"] for x in rows):
                if before[s] != opts:
                    _refer(texts[s]["groups"], before[s], opts)
            elif asks:
                bad(f"statement {asks[0]} has no text: how do they read the word?")
            elif all(o.get("base") for o in opts):   # (nobody parts from Ḥafṣ: the statements alone say so)
                texts.pop(s, None)
            else:
                was = texts.get(s) or {}
                texts[s] = {**was, "hafs": words()[s], "groups": _in_turn(_groups(words()[s], full), was.get("groups", []))}
        if any(before[s] != opts for s in slots):
            usul = {r: v for e in books if set(slots) & set(e["place"]) for r, v in (e.get("usul") or {}).items()}
            books = _take_out(books, slots) + [{"place": slots, "words": _words(slots), "options": opts,
                                                **({"usul": usul} if usul else {})}]
    for s in slots:
        for k in ("note", "stops"):
            if k in edit and s in texts:
                v = " ".join(edit[k].split()) if k == "note" else edit[k]
                texts[s].pop(k, None)
                if v:
                    texts[s][k] = v
    return books, texts, problems


def unmarked(hafs: str, text: str) -> list[str]:
    """A warning, not a refusal: two or more letters of the text that carry no mark where Ḥafṣ's word marks the same
    letter. The check of the named marks reads a bare letter as sākin (checks/farsh_marks.py), so a word typed without
    its marks would pass it. One bare letter is common and right (a madd letter, an ikhfāʾ nūn), so it takes two."""
    from mushaf_core.text import clusters
    a, b = clusters(hafs), clusters(text)
    if len(a) != len(b):
        return []
    lost = [y[0] for x, y in zip(a, b) if len(x) > 1 and len(y) == 1 and x[0] == y[0]]
    return [f"{text}: {len(lost)} letters with no mark ({' '.join(lost)}) where Ḥafṣ's word "
            "has one; a bare letter is read as sākin. Meant?"] if len(lost) > 1 else []


def _diff(n: int, books: list, texts: dict) -> str:
    """What saving the two files would change in them."""
    out = []
    for kind, new in zip(FILES, (farsh.books_text(n, farsh.in_order(books)), farsh.texts_text(n, farsh.in_order(texts)))):
        f = farsh.path(kind, n)
        old = f.read_text(encoding="utf-8") if f.exists() else ""
        name = f"data/{kind}/{n:03d}.yaml"
        out += difflib.unified_diff(old.splitlines(), new.splitlines(), name, name, lineterm="", n=1)
    return "\n".join(out)


def _made(n: int, edit: dict) -> tuple[list, dict, dict]:
    books, texts = files(n)
    was = texts
    books, texts, problems = apply(edit, books, texts)
    out = {"problems": problems, "warnings": [], "others": [], "diff": ""}
    if problems:
        return books, texts, out
    at = edit["at"] if isinstance(edit["at"], list) else [edit["at"]]
    slots = {slot_id(s) for s in at}
    if any(int(s.split(":")[0]) != n for s in slots):
        out["problems"] = [f"the place is not in sūrah {n}"]
        return books, texts, out
    found = farsh_written.sura(n, books, texts)
    out["problems"] = [f"{s}: {m}" if len(slots) > 1 else m for s, m in found if s in slots]
    out["others"] = [f"{s}: {m}" for s, m in found if s not in slots]
    if not out["problems"]:
        if any(farsh.entry_problems(n, e) for e in books):   # (the texts are judged only when every entry is sound)
            out["problems"] = ["another entry of the sūrah is malformed: correct that one first"]
            return books, texts, out
        out["diff"] = _diff(n, books, texts)
        out["warnings"] = [w for s in sorted(slots) for g in (texts.get(s) or {}).get("groups", [])
                           if g not in (was.get(s) or {}).get("groups", []) and not g.get("base")
                           for w in unmarked(words()[s], g["text"])]
    return books, texts, out


def preview(n: int, edit: dict) -> dict:
    """What saving this edit would change (`diff`), and its problems: this place's (`problems`), and the sūrah's other
    places' (`others`)."""
    return _made(n, edit)[2]


def save(n: int, edit: dict) -> dict:
    """Write the edit to the sūrah's two files if it has no problem."""
    books, texts, r = _made(n, edit)
    if not r["problems"]:
        farsh.write(n, books, texts)
    return {**r, "saved": not r["problems"]}


def revert(n: int, s: str) -> dict:
    """Give the place back what the last commit has of it, in both files."""
    s = slot_id(s)
    old = committed(n)
    if old is None:
        raise ValueError("the last commit has this sūrah's files in another form: there is nothing to give back")
    books, texts = files(n)
    books, texts = _take_out(books, [s]), {k: d for k, d in texts.items() if k != s}
    for e in old[0]:
        if s not in e["place"]:
            continue
        same = lambda x: (x["options"], x.get("usul")) == (e["options"], e.get("usul"))  # noqa: E731,B023
        i = next((i for i, x in enumerate(books) if same(x) and set(x["place"]) <= set(e["place"])), None)
        if i is None:
            books.append({**e, "place": [s], "words": _words([s])})
        else:   # (the rest of its entry is as it was: back into it)
            at = [p for p in e["place"] if p == s or p in books[i]["place"]]
            books[i] = {**books[i], "place": at, "words": _words(at)}
    if s in old[1]:
        texts[s] = old[1][s]
    return {"reverted": bool(farsh.write(n, books, texts))}


# --- book pages ---------------------------------------------------------------------------------------------------------

_DOCS: dict = {}
_PAGES: dict = {}


def page_image(book: str, n: int) -> bytes | None:
    """The PDF page as a JPEG (PyMuPDF), or None without it or the book."""
    if book not in BOOK_AR:
        return None
    k = (book, n)
    if k not in _PAGES:
        try:
            import pymupdf
        except ImportError:
            return None
        f = BOOKS / f"{book}.pdf"
        if not f.exists():
            return None
        doc = _DOCS.setdefault(book, pymupdf.open(f))
        if not 1 <= n <= len(doc):
            return None
        _PAGES[k] = doc[n - 1].get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("jpg", jpg_quality=80)
        if len(_PAGES) > 48:
            _PAGES.pop(next(iter(_PAGES)))
    return _PAGES[k]


def page_text(book: str, n: int) -> str | None:
    f = BOOKS / f"{book}.txt"
    if book not in BOOK_AR or not f.exists():
        return None
    pages = re.split(r"\n?^PAGE_SEPARATOR$\n?", f.read_text(encoding="utf-8"), flags=re.M)
    return pages[n - 1] if 1 <= n <= len(pages) else None


# --- long jobs: the check, KFGQPC's verdicts ---------------------------------------------------------------------------

class Jobs:
    """Commands run in their own process (so they read today's files), one at a time per name; the page polls them."""

    def __init__(self):
        self.lock = threading.Lock()
        self.jobs: dict[str, dict] = {}

    def start(self, name: str, args: list[str], keep_stdout: bool = False) -> dict:
        with self.lock:
            j = self.jobs.get(name)
            if j and j["running"]:
                return j
            j = self.jobs[name] = {"name": name, "running": True, "lines": [], "code": None, "out": "",
                                   "started": time.time(), "seconds": 0}
        threading.Thread(target=self._run, args=(j, args, keep_stdout), daemon=True).start()
        return j

    def _run(self, j: dict, args: list[str], keep_stdout: bool) -> None:
        p = subprocess.Popen([sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def lines(stream, keep):
            for ln in stream:
                if keep:
                    j["out"] += ln
                else:
                    j["lines"].append(ln.rstrip("\n"))
        t = threading.Thread(target=lines, args=(p.stderr, False), daemon=True)
        t.start()
        lines(p.stdout, keep_stdout)
        t.join()
        j["code"] = p.wait()
        j["seconds"] = round(time.time() - j["started"])
        j["running"] = False

    def get(self, name: str) -> dict | None:
        j = self.jobs.get(name)
        if j and j["running"]:
            j["seconds"] = round(time.time() - j["started"])
        return j


JOBS = Jobs()


def kfgqpc(n: int) -> dict:
    """slot → rāwī → [agree|differ, KFGQPC's word] at the sūrah's farsh places, for the eight ruwāt KFGQPC prints
    (checks.api: the model's reading, uṣūl included, against KFGQPC's)."""
    from checks.api import check
    from checks.kfgqpc import FILES
    from mushaf_model.api import Mushaf
    places = {s for e in farsh.books(n) for s in e["place"]}
    m = Mushaf()
    out: dict = {}
    for r in FILES:
        for s, v in check(r, n, m)["status"].items():
            if s in places:
                out.setdefault(s, {})[r] = list(v)
    return out


# --- the server -------------------------------------------------------------------------------------------------------

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}


class Handler(BaseHTTPRequestHandler):
    server_version = "farsh-editor"

    def log_message(self, fmt, *args):  # quiet: the page shows what matters
        pass

    def _host_ok(self) -> bool:
        port = self.server.server_address[1]
        ok = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in ok and (origin is None or origin.split("//", 1)[-1] in ok)

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b"local only", "text/plain")
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/":
                return self._send(200, (STATIC / "index.html").read_bytes(), TYPES[".html"])
            if u.path in ("/app.js", "/style.css"):
                f = STATIC / u.path[1:]
                return self._send(200, f.read_bytes(), TYPES[f.suffix])
            if u.path == "/font.ttf":
                return self._send(200, FONT.read_bytes(), "font/ttf") if FONT.exists() else self._send(404, b"", "text/plain")
            if u.path == "/api/suras":
                return self._json({"suras": suras(), "names": names(), "marks": marks()})
            if u.path == "/api/sura":
                return self._json(sura(int(q["n"])))
            if u.path == "/api/slot":
                return self._json(slot(q["s"]))
            if u.path == "/api/page":
                img = page_image(q.get("book", ""), int(q.get("n", 0)))
                if img:
                    return self._send(200, img, "image/jpeg")
                return self._json({"text": page_text(q.get("book", ""), int(q.get("n", 0)))}, 404)
            if u.path == "/api/report":
                return self._json(report())
            if u.path == "/api/job":
                return self._json(JOBS.get(q["name"]) or {"name": q["name"], "running": False, "code": None})
            if u.path == "/api/kfgqpc":
                j = JOBS.get(f"kfgqpc-{q['n']}")
                if j is None or (not j["running"] and j["code"] != 0 and q.get("retry")):
                    j = JOBS.start(f"kfgqpc-{q['n']}", ["tools/editor.py", "_kfgqpc", q["n"]], keep_stdout=True)
                if j["running"]:
                    return self._json({"ready": False})
                if j["code"]:
                    return self._json({"ready": True, "error": "\n".join(j["lines"][-5:])})
                return self._json({"ready": True, "verdicts": json.loads(j["out"] or "{}")})
            return self._send(404, b"not found", "text/plain")
        except (KeyError, ValueError) as ex:
            return self._json({"error": str(ex)}, 400)

    def do_POST(self):
        if not self._host_ok() or not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._send(403, b"local only", "text/plain")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            path = urlparse(self.path).path
            if path == "/api/preview":
                return self._json(preview(int(body["n"]), body["edit"]))
            if path in ("/api/save", "/api/revert"):
                n = int(body["n"])
                r = save(n, body["edit"]) if path == "/api/save" else revert(n, body["slot"])
                if r.get("saved") or r.get("reverted"):
                    JOBS.jobs.pop(f"kfgqpc-{n}", None)   # the readings change: KFGQPC's verdicts are read again
                return self._json(r)
            if path == "/api/check":
                return self._json(JOBS.start("check", ["tools/check.py", "--json"], keep_stdout=True))
            return self._send(404, b"not found", "text/plain")
        except (KeyError, ValueError, TypeError) as ex:
            return self._json({"error": str(ex)}, 400)


def report() -> dict:
    """The last check's report (build/check/report.md and .json)."""
    out = ROOT / "build" / "check"
    md = out / "report.md"
    js = out / "report.json"
    return {"md": md.read_text(encoding="utf-8") if md.exists() else "",
            "ok": json.loads(js.read_text(encoding="utf-8")).get("ok") if js.exists() else None}


def main(argv=None) -> int:
    if (argv or sys.argv[1:])[:1] == ["_kfgqpc"]:  # the KFGQPC job, in its own process
        print(json.dumps(kfgqpc(int((argv or sys.argv[1:])[1])), ensure_ascii=False))
        return 0
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-open", action="store_true", help="don't open the browser")
    a = ap.parse_args(argv)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    url = f"http://127.0.0.1:{a.port}/"
    print(f"The farsh editor: {url} (Ctrl-C to stop)")
    if not a.no_open:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
