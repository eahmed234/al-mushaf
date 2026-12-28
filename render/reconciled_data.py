"""Where the books or the prints differ, and what is read here: the entries of the site's page /decisions/.

    python3 -m render.reconciled_data check     check data/reconciled.yaml, its words against the engine
    python3 -m render.reconciled_data pin       write `ways` into its words from the engine
    python3 -m render.reconciled_data build     check, and write build/reconciled/reconciled.json

`--data FILE` reads another copy of the file, `--out FILE` writes the JSON elsewhere. The schema is at the top of
data/reconciled.yaml and in docs/data.md; web/scripts/decisions_html.ts makes the page of the JSON.

A word of an entry is asked of the engine: with `stop` the passage ends at the word, without it the word is read in its āyah
and joined. `ways` holds the values of `key` in the engine's order with the text each gives the word; with no `key`, or with a
key of `absent` values that the engine no longer offers at all, it is the one text read. A reading that moves fails the check.

**Output**: {"schema": 1, "rules", "groups", "entries", "books", "others"}: the file's entries, each place and word with its sūrah's name,
each way with its English name (data/labels.yaml; none for a farsh word, whose ways are words), each source with its kind,
and the books cited with their authors and editions, the `other` works with their printings.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import functools
import itertools
import json
import re
import sys
from pathlib import Path

import yaml

from mushaf_core import yamlio
from mushaf_core.paths import BOOKS, DATA, ROOT, SOURCES, SPINE
from mushaf_core.ruwat import RUWAT
from mushaf_model.api import Mushaf

FILE = DATA / "reconciled.yaml"
OUT = ROOT / "build/reconciled/reconciled.json"
SCHEMA = 1
NAMES = SOURCES / "kfgqpc/mirror/hafs/hafsData_v18.json"      # KFGQPC's Ḥafṣ data: the sūrahs' Latin names

ENTRY = ("id", "group", "title", "readers", "places", "question", "sources", "reading", "why", "ruled", "words")
PROSE = ("title", "question", "reading", "why")
WORD = ("rawi", "at", "stop", "key", "ways", "absent")
KINDS = ("book", "print", "other")
PRINTS = ("qalun", "warsh", "ibn_kathir", "abu_amr", "ibn_amir", "asim", "hamzah", "kisai", "abu_jafar", "yaqub", "khalaf",
          "kfgqpc")
ID = re.compile(r"(?!sec-|group-)[a-z0-9]+(-[a-z0-9]+)*")
SLOT = re.compile(r"\d+:\d+:\d+")
PAGES = re.compile(r"\d+(-\d+)?(, \d+(-\d+)?)*")
WHO = re.compile(r"(?i:\bmaintainer)")     # (the page says "we")

# Every book of tools/books.tsv: (title, author, edition or None, the words of its path there that say the edition).
BOOK = {
    "wafi": ("al-Wāfī fī Sharḥ al-Shāṭibiyyah", "al-Qāḍī", "al-Sawādī and al-Dār printing", "ط السوادي والدار"),
    "idah": ("al-Īḍāḥ li-Matn al-Durrah", "al-Qāḍī", None, None),
    "budur": ("al-Budūr al-Zāhirah", "al-Qāḍī", "al-Kitāb al-ʿArabī printing", "ط الكتاب العربي"),
    "ghayth-1": ("Ghayth al-Nafʿ", "al-Ṣafāqusī", "al-ʿIlmiyyah printing", "ط العلمية"),
    # (the work printed after the Ghayth in that volume, ghayth-2 pp. 1-3: `dabba` in another printing)
    "ghayth-2": ("Mukhtaṣar Bulūgh al-Umniyyah", "al-Ḍabbāʿ", "al-ʿIlmiyyah printing, after Ghayth al-Nafʿ", "ط العلمية"),
    "dabba": ("Sharḥ Itḥāf al-Bariyyah", "al-Ḍabbāʿ", "Aḍwāʾ al-Salaf printing", None),
    "buhur": ("al-Buḥūr al-Zākhirah", "al-Qāḍī", None, None),
    "faraid": ("al-Farāʾid al-Ḥisān, with its commentary Nafāʾis al-Bayān", "al-Qāḍī", "al-Dār printing", "ط الدار"),
    "bayan": ("al-Bayān fī ʿAdd Āy al-Qurʾān", "al-Dānī", "ed. al-Ḥamad, Kuwait", "ت الحمد - ط الكويت"),
    "murshid": ("Murshid al-Khillān", "ʿAbd al-Razzāq ʿAlī Ibrāhīm Mūsā", None, None),
    "rawd": ("al-Rawḍ al-Naḍīr", "al-Mutawallī", None, None),
    "muradi": ("Sharḥ Bāb Waqf Ḥamzah wa-Hishām ʿalā al-Hamz", "al-Murādī", None, None),
    "shatibiyyah": ("al-Shāṭibiyyah", "al-Shāṭibī", "ed. al-Zuʿbī, al-Hudā, 3rd printing", "ت الزعبي - ط الهدى ط3"),
    "durrah": ("al-Durrah al-Muḍiyyah", "Ibn al-Jazarī", "ed. al-Zuʿbī", "ت الزعبي"),
    "ahsan": ("Aḥsan al-Bayān Sharḥ Ṭuruq al-Ṭayyibah bi-Riwāyat Ḥafṣ b. Sulaymān", "Tawfīq Ibrāhīm Ḍamrah", None, None),
    "ithaf": ("Itḥāf al-Nufūs al-Ṭayyibah bi-Jamīʿ mā Warada ʿan Ḥafṣ min Ṭarīq al-Ṭayyibah", "ʿAlī Mubārak Sālim al-ʿĀzimī", None, None),
}
# The printings of the works a source names as `other` (no book of tools/books.tsv): as the repo cites them.
OTHERS = {
    "al-Dānī, al-Muqniʿ": "ed. Qamḥāwī, al-Kulliyyāt al-Azhariyyah",
    "Abū Dāwūd, Mukhtaṣar al-Tabyīn": "ed. Sharshāl",
    "Ibn al-Jazarī, al-Nashr": "al-Tijāriyyah printing",
}


def load(path: Path = FILE):
    return yamlio.safe_load(Path(path).read_text(encoding="utf-8"))


@functools.cache
def slugs() -> tuple[str, ...]:
    rows = (ROOT / "tools/books.tsv").read_text(encoding="utf-8").splitlines()[1:]
    return tuple(r.split("\t")[0] for r in rows if r.strip())


def page_counts(books: Path = BOOKS) -> dict[str, int]:
    """The pages of each book that is on disk (tools/book.py: page n of the text is page n of the PDF)."""
    out = {}
    for s in slugs():
        if (f := books / f"{s}.txt").exists():
            out[s] = len(re.findall(r"^PAGE_SEPARATOR\r?$", f.read_text(encoding="utf-8"), flags=re.M)) + 1
    return out


@functools.cache
def spine() -> frozenset[str]:
    with open(SPINE, encoding="utf-8") as f:
        return frozenset(x["id"] for x in map(json.loads, f) if x["kind"] == "word")


@functools.cache
def surah_names() -> dict[int, str]:
    """KFGQPC's Latin names, its ‘ ’ written ʿ ʾ as the app writes them (web/src/nav.ts `latinMarks`)."""
    return {a["sora"]: a["sora_name_en"].replace("‘", "ʿ").replace("’", "ʾ") for a in json.loads(NAMES.read_text(encoding="utf-8"))}


@functools.cache
def labels() -> dict:
    return yamlio.safe_load((DATA / "labels.yaml").read_text(encoding="utf-8"))


def way_name(value: str, table: str | None) -> str | None:
    """A value's English name (data/labels.yaml): its table's, else the first other table's in name order, as
    engine/src/labels.rs takes it; a stop form of two hamzahs (`a+b`) has both names. None where no table has one."""
    t = labels()

    def one(v: str):
        for name in ([table] if table in t else []) + sorted(t):
            for w in t[name]["wujuh"]:
                if w["id"] == v and w.get("en"):
                    return w["en"]
        return None
    parts = [one(v) for v in value.split("+")]
    return None if None in parts else " + ".join(parts)


# --- the words ----------------------------------------------------------------------------------------------------------

def passage(w: dict) -> str:
    """The passage a word is asked in: up to the word where the reader stops on it, else its āyah, joined on to the āyah
    before where the word is its āyah's first (the pages read on from it: Abū Jaʿfar's Name at 3:2:1)."""
    s, a, n = (int(x) for x in w["at"].split(":"))
    if w.get("stop"):
        return f"{s}:{a}:1-{w['at']}"
    return f"{s}:{a - 1}-{s}:{a}" if n == 1 and a > 1 else f"{s}:{a}"


def read_word(m: Mushaf, w: dict, ref: str, choices: dict, choice: dict):
    """The word as read under `choice`. Where the other keys' defaults refuse it (a taḥrīr tie), the fewest of them are
    moved, the first that stand in the engine's order."""
    others = [(k, v) for k, values in choices.items() if k not in choice for v in list(values)[1:]]
    refused = None
    for n in range(3):
        for extra in itertools.combinations(others, n):
            if len({k for k, _ in extra}) < n:
                continue
            try:
                got = m.read(w["rawi"], ref, choice={**choice, **dict(extra)} or None, stop=bool(w.get("stop")))
            except ValueError as e:
                refused = refused or e
                continue
            return next((x for x in got if x.slot == w["at"]), None)
    raise refused


def ask(m: Mushaf, w: dict) -> tuple[list[dict], list[str], str | None]:
    """(the ways the engine gives this word, the values of `absent` it offers, the labels table of its key)."""
    ref, key, stop = passage(w), w.get("key"), bool(w.get("stop"))
    choices = m.choices(w["rawi"], ref, stop=stop)
    base = read_word(m, w, ref, choices, {})
    if base is None:
        raise ValueError(f"the passage {ref} has no word {w['at']}")
    cat = key.split("@")[0] if key else None
    rules = [r for r in base.rules if r.cat == cat]
    table = "hamz_waqf" if key == "waqf" else next((r.table for r in rules if r.table), cat)
    absent = w.get("absent") or []
    offered = {v for k in (key, cat) if k in choices for v in choices[k]} | {v for r in rules for v in r.wujuh}
    here = [v for v in absent if v in offered]

    def text(word):
        if word is None or word.text is None:
            raise ValueError(f"the engine has no text for {w['at']}")
        return word.text
    if not key or (key not in choices and absent):
        return [{"text": text(base)}], here, table
    if key not in choices:
        raise ValueError(f"the engine offers no choice `{key}` here (it has {', '.join(choices) or 'none'})")
    return [{"value": v, "text": text(read_word(m, w, ref, choices, {key: v}))} for v in choices[key]], here, table


def said(ways: list[dict]) -> str:
    return ", ".join(f"{x['value']} {x['text']}" if "value" in x else x["text"] for x in ways)


# --- the check ----------------------------------------------------------------------------------------------------------

def shape(d, counts: dict[str, int] | None = None) -> list[str]:
    """What is wrong with the file as written, the engine not asked. `counts`: the pages of the books on disk."""
    out: list[str] = []
    counts = counts or {}

    def keys(where, x, need, may=()):
        if not isinstance(x, dict):
            out.append(f"{where}: not a mapping: {x!r}")
            return False
        out.extend(f"{where}: no `{k}`" for k in need if k not in x)
        out.extend(f"{where}: `{k}` is not one of its fields" for k in x if k not in (*need, *may))
        return all(k in x for k in need)

    def prose(where, x, names):
        out.extend(f"{where}: `{k}` is not text" for k in names if not (isinstance(x.get(k), str) and x[k].strip()))

    if not keys("the file", d, ("groups", "entries"), ("rules",)):
        return out
    for r in d.get("rules") or []:
        if keys("rules", r, ("title", "text")):
            prose(f"rules {r['title']}", r, ("title", "text"))
    groups = []
    for g in d["groups"]:
        if keys("groups", g, ("id", "title"), ("lead",)):
            prose(f"group {g['id']}", g, ("id", "title", *(k for k in ("lead",) if k in g)))
            if g["id"] in groups or not ID.fullmatch(str(g["id"])):
                out.append(f"group {g['id']}: an id twice, or not small letters, figures and hyphens")
            groups.append(g["id"])
    seen = collections.Counter()
    for n, e in enumerate(d["entries"]):
        where = f"entry {e.get('id', n + 1) if isinstance(e, dict) else n + 1}"
        if not keys(where, e, ENTRY):
            continue
        seen[e["id"]] += 1
        if not ID.fullmatch(str(e["id"])):
            out.append(f"{where}: an id is small letters, figures and hyphens (not starting sec- or group-)")
        if e["group"] not in groups:
            out.append(f"{where}: no group `{e['group']}`")
        prose(where, e, PROSE)
        try:
            datetime.date.fromisoformat(str(e["ruled"]))
        except ValueError:
            out.append(f"{where}: `ruled` is not a date: {e['ruled']}")
        rs = e["readers"]
        if rs not in ("all", ["all"]) and not (isinstance(rs, list) and rs and all(r in RUWAT for r in rs)):
            out.append(f"{where}: readers are rāwī ids or `all`, not {rs}")
        if not isinstance(e["places"], list):
            out.append(f"{where}: `places` is not a list")
        else:
            out.extend(f"{where}: no word {s} in the spine" for s in e["places"] if s not in spine())
        for s in e["sources"] if isinstance(e["sources"], list) else []:
            kind = next((k for k in KINDS if isinstance(s, dict) and k in s), None)
            if kind is None:
                out.append(f"{where}: a source names a book, a print or an other: {s}")
                continue
            at, ref = f"{where}, {kind} {s[kind]}", s[kind]
            if not keys(at, s, (kind, "says", *(("pages",) if kind != "print" else ())), ("pages",)):
                continue
            prose(at, s, ("says",))
            if kind == "book" and ref not in slugs():
                out.append(f"{at}: no such book in tools/books.tsv")
            if kind == "print" and ref not in PRINTS:
                out.append(f"{at}: a print is one of {', '.join(PRINTS)}")
            if "pages" not in s:
                continue
            pages = str(s["pages"])
            if kind == "other":
                if not pages.strip():
                    out.append(f"{at}: empty pages")
            elif not PAGES.fullmatch(pages):
                out.append(f"{at}: pages are figures, `12`, `12-14` or `12, 20-21`, not {pages!r}")
            elif kind == "book" and ref in counts:
                nums = [int(x) for x in re.findall(r"\d+", pages)]
                if min(nums) < 1 or max(nums) > counts[ref]:
                    out.append(f"{at}: page {pages} is past the book's {counts[ref]}")
        if not (isinstance(e["sources"], list) and e["sources"]):
            out.append(f"{where}: no sources")
        if not isinstance(e["words"], list):
            out.append(f"{where}: `words` is not a list")
            continue
        for w in e["words"]:
            if not keys(f"{where}, words", w, ("rawi", "at"), WORD):
                continue
            at = f"{where}, {w['rawi']} at {w['at']}"
            if w["rawi"] not in RUWAT:
                out.append(f"{at}: no rāwī `{w['rawi']}`")
            if not (isinstance(w["at"], str) and w["at"] in spine()):
                out.append(f"{at}: no such word in the spine")
            if "stop" in w and not isinstance(w["stop"], bool):
                out.append(f"{at}: `stop` is true or false")
            if "absent" in w and not (w.get("key") and isinstance(w["absent"], list)):
                out.append(f"{at}: `absent` is a list of values of a `key`")
    out.extend(f"entry {i}: {n} entries have this id" for i, n in seen.items() if n > 1)

    def strings(x):
        if isinstance(x, str):
            yield x
        for y in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
            yield from strings(y)
    out.extend(f"a maintainer is named: {s!r}" for s in strings(d) if WHO.search(s))
    return out


def words_of(d) -> list[tuple[str, dict]]:
    return [(e["id"], w) for e in d["entries"] for w in e["words"]]


def held(d, m: Mushaf) -> list[str]:
    """What the engine says otherwise than the file."""
    out = []
    for eid, w in words_of(d):
        where = f"entry {eid}, {w['rawi']} at {w['at']}" + (" (stopped on)" if w.get("stop") else "")
        try:
            now, here, _ = ask(m, w)
        except ValueError as e:
            out.append(f"{where}: {e}: read the entry again")
            continue
        if here:
            out.append(f"{where}: `{', '.join(here)}` is offered, and the entry says it is not: read the entry again")
        if "ways" not in w:
            out.append(f"{where}: not pinned: python3 -m render.reconciled_data pin")
        elif w["ways"] != now:
            out.append(f"{where}: the reading has moved: read the entry again, then pin it.\n"
                       f"      pinned: {said(w['ways'])}\n      now:    {said(now)}")
    return out


def problems(d, m: Mushaf | None = None, counts: dict[str, int] | None = None) -> list[str]:
    """Every fault of the data: of the file as written, and (where that is sound) of its words against the engine `m`."""
    bad = shape(d, counts)
    return bad or (held(d, m) if m else [])


# --- pin ----------------------------------------------------------------------------------------------------------------

def flow(ways: list[dict]) -> str:
    return yaml.safe_dump(ways, default_flow_style=True, allow_unicode=True, width=1 << 30, sort_keys=False).strip()


def child(node, name: str):
    return next((v for k, v in node.value if k.value == name), None)


def end_of(node) -> int:
    """Where a node's own text ends (a block collection's end mark runs on over what follows it)."""
    if isinstance(node, yaml.ScalarNode) or node.flow_style:
        return node.end_mark.index
    return end_of(node.value[-1][1] if isinstance(node, yaml.MappingNode) else node.value[-1])


def pinned_text(text: str, ways_of: dict[tuple[int, int], list[dict]]) -> str:
    """`text` with `ways` written into the words items named by (entry, word) numbers, nothing else touched."""
    root = yaml.compose(text, Loader=yaml.SafeLoader)
    entries = child(root, "entries").value
    edits: list[tuple[int, int, str]] = []
    for (i, j), ways in ways_of.items():
        item = child(entries[i], "words").value[j]
        old = child(item, "ways")
        if old is not None:
            edits.append((old.start_mark.index, end_of(old), flow(ways)))
        elif item.flow_style:
            at = item.end_mark.index - 1
            assert text[at] == "}", text[item.start_mark.index:item.end_mark.index]
            edits.append((at, at, f", ways: {flow(ways)}"))
        else:                                   # a block item: a line of its own after the first one's
            key, value = item.value[0]
            eol = text.find("\n", end_of(value))
            eol = len(text) if eol < 0 else eol
            edits.append((eol, eol, f"\n{' ' * key.start_mark.column}ways: {flow(ways)}"))
    for a, b, new in sorted(edits, reverse=True):
        text = text[:a] + new + text[b:]
    return text


def pin(path: Path, m: Mushaf) -> tuple[list[str], list[str]]:
    """Writes each word's ways into the file. Gives (the words whose ways changed, the problems left)."""
    text = Path(path).read_text(encoding="utf-8")
    d = yamlio.safe_load(text)
    if bad := shape(d, page_counts()):
        return [], bad
    ways_of, changed, bad = {}, [], []
    for i, e in enumerate(d["entries"]):
        for j, w in enumerate(e["words"]):
            where = f"entry {e['id']}, {w['rawi']} at {w['at']}"
            try:
                now, here, _ = ask(m, w)
            except ValueError as x:
                bad.append(f"{where}: {x}")
                continue
            if here:
                bad.append(f"{where}: `{', '.join(here)}` is offered, and the entry says it is not")
            if w.get("ways") != now:
                ways_of[i, j] = now
                changed.append(f"{where}: {said(w['ways']) if 'ways' in w else 'not pinned'} -> {said(now)}")
    new = pinned_text(text, ways_of)
    after = yamlio.safe_load(new)
    for (i, j), ways in ways_of.items():
        d["entries"][i]["words"][j]["ways"] = ways
    if after != d:
        raise AssertionError("pin would have changed more than `ways`; nothing written")
    if ways_of:
        Path(path).write_text(new, encoding="utf-8")
    return changed, bad


# --- build --------------------------------------------------------------------------------------------------------------

def place(slot: str) -> dict:
    s, a, _ = (int(x) for x in slot.split(":"))
    return {"slot": slot, "surah": s, "ayah": a, "name": surah_names()[s]}


def bundle(d, m: Mushaf) -> tuple[dict, list[str]]:
    """The page's data from a file the check passed, and what has no English name."""
    bad, entries, cited, others = [], [], set(), {}
    for e in d["entries"]:
        sources = []
        for s in e["sources"]:
            kind = next(k for k in KINDS if k in s)
            cited |= {s[kind]} if kind == "book" else set()
            if kind == "other":
                others[s[kind]] = OTHERS.get(s[kind])
                if s[kind] not in OTHERS:
                    bad.append(f"entry {e['id']}: no printing for `{s[kind]}` (render/reconciled_data.py OTHERS)")
            sources.append({"kind": kind, "ref": s[kind], **({"pages": str(s["pages"])} if "pages" in s else {}), "says": s["says"]})
        words = []
        for w in e["words"]:
            ways, _, table = ask(m, w)
            key = w.get("key")
            for x in ways:
                if "value" in x and not key.startswith("farsh:"):
                    x["name"] = way_name(x["value"], table)
                    if x["name"] is None:
                        bad.append(f"entry {e['id']}: no English name for `{x['value']}` of `{key}` (data/labels.yaml)")
            words.append({**place(w["at"]), "rawi": w["rawi"], "stop": bool(w.get("stop")), **({"key": key} if key else {}), "ways": ways})
        entries.append({**{k: e[k] for k in ("id", "group", "title", "question", "reading", "why")}, "ruled": str(e["ruled"]),
                        "readers": "all" if e["readers"] in ("all", ["all"]) else e["readers"],
                        "places": [place(s) for s in e["places"]], "sources": sources, "words": words})
    books = [{"slug": s, "title": BOOK[s][0], "author": BOOK[s][1], **({"edition": BOOK[s][2]} if BOOK[s][2] else {})}
             for s in slugs() if s in cited]
    works = [{"name": n, **({"edition": v} if v else {})} for n, v in others.items()]
    return {"schema": SCHEMA, "rules": d.get("rules") or [], "groups": d["groups"], "entries": entries, "books": books, "others": works}, bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m render.reconciled_data", description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=("check", "pin", "build"))
    ap.add_argument("--data", type=Path, default=FILE)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    m = Mushaf()
    if a.what == "pin":
        changed, bad = pin(a.data, m)
        for x in [*changed, *bad]:
            print("  " + x)
        print(f"reconciled: {len(changed)} words pinned anew in {a.data}, {len(bad)} problems")
        return 1 if bad else 0
    d, counts = load(a.data), page_counts()
    bad = problems(d, m, counts)
    entries = d.get("entries") or []
    words = sum(len(e.get("words") or []) for e in entries if isinstance(e, dict))
    b = None
    if not bad and a.what == "build":
        b, bad = bundle(d, m)
    for x in bad:
        print("  " + x)
    print(f"reconciled: {len(entries)} entries, {words} words, {len(bad)} problems; "
          + (f"pages held to the {len(counts)} books on disk" if counts else "no book is on disk: pages not held to them"))
    if bad:
        return 1
    if b:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(b, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"  {a.out}: {a.out.stat().st_size / 1000:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
