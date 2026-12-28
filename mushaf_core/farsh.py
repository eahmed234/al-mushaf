"""The two farsh files of a sūrah: read, written in their standard form, and checked for shape.

data/farsh_books/SSS.yaml says what the books state: a list of entries, each a statement of one or more places.

    - place: ['2:9:6']
      words: <the first six places' words of the Ḥafṣ spine>
      options:
      - readers: [qalun, warsh]          # rāwī ids, in the order of mushaf_core.ruwat
        khulf: []                        # those of them who have another reading here too
        reading: <the book's words, short>
        cite: wafi 199
        base: true                       # his readers read Ḥafṣ's word
      usul: {ibn_wardan: 'table: case'}  # whose reading of the place is an uṣūl rule's, not farsh

data/farsh_text/SSS.yaml says the word as each group reads it: slot → place.

    '2:9:6':
      hafs: <the spine's word>
      note: why it is written so, with the pages
      groups:                            # the twenty, by what they read
      - text: <the word>
        feature: {name: ishmam, at: 0}   # what the letters cannot show (mushaf_core.farsh_features)
        readers: [qalun, warsh]
        khulf: [qalun]                   # in another group too
        first: [qalun]                   # whose first reading this is, where it is not the first group he is in
        base: true                       # Ḥafṣ's word
        from: ['wafi 199: <reading>']    # the options it writes: cite, colon, reading
        wanted: what the text still lacks (a change in a neighbouring word)
      stops:                             # where a rāwī's stop is not the word as read, stopped on
      - {readers, khulf, reading, cite, form, text}

A file holds no comment but its first line: what is to be said of a place is its `note`. `books_text` and `texts_text` give
the one form a file is written in, so a program that changes one place changes only its lines.

    python3 -m mushaf_core.farsh [2 18]    # write these sūrahs' files (default: all) in that form, after an edit by hand
"""
from __future__ import annotations

import re
import sys
import textwrap
from collections import Counter
from pathlib import Path

from . import yamlio
from .paths import DATA
from .ruwat import QARI, RUWAT, parent
from .ruwat import in_order as readers_in_order
from .spine import words

CITE = re.compile(r"(wafi|idah|budur) \d+$")
BESIDE_CITE = re.compile(r"(rawd|ahsan|ithaf) \d+$")   # the books of the readings beside the twenty
ENTRY_KEYS = ("place", "words", "options", "usul")
OPTION_KEYS = ("readers", "khulf", "reading", "cite", "base")
PLACE_KEYS = ("hafs", "note", "groups", "stops")
GROUP_KEYS = ("text", "feature", "readers", "khulf", "first", "base", "from", "wanted")
STOP_KEYS = ("readers", "khulf", "reading", "cite", "form", "text")
WIDTH = 118


# --- reading ---------------------------------------------------------------------------------------------------------

def path(kind: str, sura: int, data: Path | None = None) -> Path:
    """The sūrah's file: `kind` is farsh_books or farsh_text."""
    return (data or DATA) / kind / f"{sura:03d}.yaml"


def parse(text: str) -> list | dict | None:
    """A file's content; refuses a comment inside it, which writing the file again would lose."""
    lost = [i for i, ln in enumerate(text.splitlines(), 1) if i > 1 and ln.lstrip().startswith("#")]
    if lost:
        raise ValueError(f"line {lost[0]}: a comment. Say it in the place's `note`: only the file's first line is a comment")
    return yamlio.safe_load(text)


def books(sura: int, data: Path | None = None) -> list[dict]:
    f = path("farsh_books", sura, data)
    return (yamlio.safe_load(f.read_text(encoding="utf-8")) or []) if f.exists() else []


def texts(sura: int, data: Path | None = None) -> dict[str, dict]:
    f = path("farsh_text", sura, data)
    return (yamlio.safe_load(f.read_text(encoding="utf-8")) or {}) if f.exists() else {}


def all_texts(data: Path | None = None) -> dict[str, dict]:
    """slot → place, over the whole Qurʾān."""
    return {s: d for n in range(1, 115) for s, d in texts(n, data).items()}


def options(slot: str, entries: list[dict]) -> list[dict]:
    """The options of the entries that hold the slot, in the file's order."""
    return [o for e in entries if slot in e["place"] for o in e["options"]]


def ref(option: dict) -> str:
    """How a group's `from` names an option."""
    return f"{option['cite']}: {option['reading']}"


# --- writing ---------------------------------------------------------------------------------------------------------

# A scalar that needs quotes: it opens with a sign of YAML's, holds ": " or " #", ends in a colon, has a space at an end, or
# reads as a number, a time or a word YAML knows.
_QUOTE = re.compile(r"""^[\s\-?:,\[\]{}#&*!|>'"%@`~=<.+\d]|: |:$| #|\s$|^$|^(?:null|true|false|yes|no|on|off|y|n)$""", re.I)


def _scalar(v, flow: bool = False) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    s = str(v)
    if "\n" in s:
        raise ValueError(f"a line break in {s!r}")
    return "'" + s.replace("'", "''") + "'" if _QUOTE.search(s) or (flow and re.search(r"[,\[\]{}]", s)) else s


def _flow(v) -> str:
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {_scalar(x, True)}" for k, x in v.items()) + "}"
    return "[" + ", ".join(_scalar(x, True) for x in v) + "]"


def _list(key: str, v: list, pad: str) -> list[str]:
    """`key: [a, b]`, over several lines where it is long."""
    return textwrap.wrap(f"{pad}{key}: {_flow(v)}", WIDTH, subsequent_indent=pad + "  ", break_long_words=False,
                         break_on_hyphens=False)


def _known(d: dict, keys: tuple, what: str) -> None:
    if set(d) - set(keys):
        raise ValueError(f"{what}: unknown keys {sorted(set(d) - set(keys))}")


def books_text(sura: int, entries: list[dict]) -> str:
    """data/farsh_books/SSS.yaml as it is written."""
    out = [f"# Sūrah {sura}: what al-Wāfī, al-Īḍāḥ and al-Budūr state of its farsh (mushaf_core/farsh.py says the form)"]
    for e in entries:
        _known(e, ENTRY_KEYS, str(e.get("place")))
        first = _list("place", e["place"], "  ")
        out += ["- " + first[0][2:], *first[1:], f"  words: {_scalar(e['words'])}", "  options:"]
        for o in e["options"]:
            _known(o, OPTION_KEYS, str(e.get("place")))
            rs = _list("readers", o["readers"], "    ")
            out += ["  - " + rs[0][4:], *rs[1:], *_list("khulf", o["khulf"], "    ")]
            out += [f"    {k}: {_scalar(o[k])}" for k in ("reading", "cite", "base") if k in o]
        if e.get("usul"):
            out.append(f"  usul: {_flow(e['usul'])}")
    return "\n".join(out) + "\n"


def _items(rows: list[dict], keys: tuple, slot: str) -> list[str]:
    out = []
    for r in rows:
        _known(r, keys, slot)
        lines = []
        for k in keys:
            if k not in r:
                continue
            v = r[k]
            if k == "from" and v:
                lines += ["    from:", *("    - " + "'" + x.replace("'", "''") + "'" for x in v)]
            elif isinstance(v, list):
                lines += _list(k, v, "    ")
            else:
                lines.append(f"    {k}: {_flow(v) if isinstance(v, dict) else _scalar(v)}")
        out += ["  - " + lines[0][4:], *lines[1:]]
    return out


def texts_text(sura: int, places: dict[str, dict]) -> str:
    """data/farsh_text/SSS.yaml as it is written."""
    out = [f"# Sūrah {sura}: each farsh word as the twenty read it (mushaf_core/farsh.py says the form)"]
    for s, d in places.items():
        _known(d, PLACE_KEYS, s)
        out += [f"'{s}':", f"  hafs: {_scalar(d['hafs'])}"]
        if d.get("note"):
            out += ["  note: >-", *textwrap.wrap(d["note"], WIDTH, initial_indent="    ", subsequent_indent="    ",
                                                 break_long_words=False, break_on_hyphens=False)]
        out += ["  groups:", *_items(d["groups"], GROUP_KEYS, s)]
        if d.get("stops"):
            out += ["  stops:", *_items(d["stops"], STOP_KEYS, s)]
    return "\n".join(out) + "\n"


def in_order(x: list[dict] | dict[str, dict]) -> list[dict] | dict[str, dict]:
    """Entries, or places, in the order of the text."""
    order = {s: i for i, s in enumerate(words())}
    if isinstance(x, dict):
        return {s: x[s] for s in sorted(x, key=order.__getitem__)}
    return sorted(x, key=lambda e: order[e["place"][0]])


def write(sura: int, entries: list[dict], places: dict[str, dict], data: Path | None = None) -> list[Path]:
    """Both files, each in the order of the text; a sūrah with no farsh word has no farsh_text file. The files changed."""
    entries, places = in_order(entries), in_order(places)
    changed = []
    for f, t in ((path("farsh_books", sura, data), books_text(sura, entries)),
                 (path("farsh_text", sura, data), texts_text(sura, places) if places else None)):
        old = f.read_text(encoding="utf-8") if f.exists() else None
        if t == old:
            continue
        changed.append(f)
        if t is None:
            f.unlink()
        else:
            f.write_text(t, encoding="utf-8")
    return changed


# --- names -----------------------------------------------------------------------------------------------------------

def names(spec, bad) -> list[str]:
    """Rāwī ids and qāriʾ names (`nafi abu_jafar`, or a list) → rāwī ids in their order; `bad` is told of another name."""
    out: set[str] = set()
    for t in tokens(spec):
        if t in RUWAT or parent(t):
            out.add(t)
        elif t in QARI:
            out |= set(QARI[t])
        else:
            bad(f"unknown name {t!r}: a rāwī id or a qāriʾ ({', '.join(QARI)})")
    return readers_in_order(out)


def tokens(spec) -> list[str]:
    return [str(t) for t in (spec if isinstance(spec, list) else str(spec or "").replace(",", " ").split())]


def short(rs: list[str]) -> str:
    """Rāwī ids with each qāriʾ whose two ruwāt are both there written as the qāriʾ."""
    out, left = [], list(rs)
    for q, two in QARI.items():
        if all(r in left for r in two):
            out.append(q)
            left = [r for r in left if r not in two]
    return " ".join(out + left)


# --- the shape of an entry and of a place ------------------------------------------------------------------------------

def _readers(d: dict, what: str) -> list[str]:
    """The faults of the lists of rāwī ids a row has."""
    out = []
    for k in ("readers", "khulf", "first"):
        v = d.get(k, [])
        if not isinstance(v, list):
            out.append(f"{what}: `{k}` is not a list")
        elif odd := sorted({x for x in map(str, v) if x not in RUWAT and not parent(x)}):
            out.append(f"{what}: unknown rāwī ids {odd} in `{k}`")
        elif v != readers_in_order(v):
            out.append(f"{what}: `{k}` is not in the order of the twenty, or names one twice")
    if out:
        return out
    if not d.get("readers"):
        out.append(f"{what} names nobody")
    if set(d.get("khulf") or []) - set(d.get("readers") or []):
        out.append(f"{what}: `khulf` names {sorted(set(d['khulf']) - set(d['readers']))}, not among its readers")
    if set(d.get("first") or []) - set(d.get("khulf") or []):
        out.append(f"{what}: `first` names {sorted(set(d['first']) - set(d.get('khulf') or []))}, not among its khulf")
    return out


def _cited(d: dict, what: str) -> list[str]:
    out = []
    # (what a reading beside the twenty alone reads is of other books)
    beside = isinstance(d.get("readers"), list) and d["readers"] and all(parent(str(r)) for r in d["readers"])
    if not (BESIDE_CITE if beside else CITE).match(str(d.get("cite") or "")):
        out.append(f"{what}: cite {d.get('cite')!r}: al-Wāfī, al-Īḍāḥ or al-Budūr and the page (`wafi 200`)")
    if not isinstance(d.get("reading"), str) or not d["reading"].strip():
        out.append(f"{what} has no `reading` (the book's words for it, short)")
    return out


def _keys(d, keys: tuple, what: str) -> list[str]:
    if not isinstance(d, dict):
        return [f"{what} is not a mapping"]
    return [f"{what}: unknown keys {sorted(set(d) - set(keys))}"] if set(d) - set(keys) else []


def entry_problems(sura: int, e: dict) -> list[str]:
    """What is wrong with one entry of data/farsh_books."""
    h = words()
    if out := _keys(e, ENTRY_KEYS, "the entry"):
        return out
    at = e.get("place")
    if not isinstance(at, list) or not at:
        return ["`place` is not a list of slots"]
    out = [f"{s} is not a slot of the Ḥafṣ spine (in quotes: '2:9:6')" for s in at if s not in h]
    out += [f"{s} is not in sūrah {sura}" for s in at if str(s).split(":")[0] != str(sura)]
    if not out and e.get("words") != (w := " ".join(h[s] for s in at[:6])):
        out.append(f"`words` is not the spine's {w}")
    if not isinstance(e.get("options"), list) or not e["options"]:
        return out + ["no `options`"]
    for j, o in enumerate(e["options"], 1):
        what = f"option {j}"
        out += _keys(o, OPTION_KEYS, what) or _readers(o, what) + _cited(o, what)
    if not isinstance(e.get("usul") or {}, dict) or set(e.get("usul") or {}) - set(RUWAT):
        out.append("`usul` maps a rāwī id to the uṣūl rule his reading is")
    return out


def place_problems(slot: str, d: dict, opts: list[dict]) -> list[str]:
    """What is wrong with the shape of one place of data/farsh_text, whose options in data/farsh_books are `opts`: the twenty
    are split once, a rāwī in two groups has khulf in both, one group is Ḥafṣ's word, and `from` names options that give its
    readers. The letters and signs of its texts are checks/farsh_written.py's."""
    h = words()
    if out := _keys(d, PLACE_KEYS, "the place"):
        return out
    if slot not in h:
        return [f"{slot} is not a slot of the Ḥafṣ spine (in quotes: '2:9:6')"]
    if not opts:
        return ["no farsh place here in data/farsh_books: a text belongs to a statement"]
    out = [] if d.get("hafs") == h[slot] else [f"`hafs` is not the spine's word {h[slot]}"]
    if "note" in d and not (isinstance(d["note"], str) and d["note"].strip()):
        out.append("`note` is empty")
    gs = d.get("groups")
    if not isinstance(gs, list) or not gs:
        return out + ["no `groups`"]
    by = {}
    for o in opts:
        by.setdefault(ref(o), set()).update(o["readers"])
    bad = []
    for j, g in enumerate(gs, 1):
        what = f"group {j}"
        bad += _keys(g, GROUP_KEYS, what) or _readers(g, what)
    if bad:
        return out + bad
    for j, g in enumerate(gs, 1):
        what = f"group {j}"
        src = g.get("from")
        if not isinstance(src, list) or not all(isinstance(x, str) for x in src):
            out.append(f"{what}: `from` is not a list of options, each in quotes ('wafi 199: …')")
        elif lost := [x for x in src if x not in by]:
            out.append(f"{what}: no option {lost[0]!r} at this place in data/farsh_books")
        elif src and (odd := [r for r in g["readers"] if not any(r in by[x] for x in src)]):
            out.append(f"{what}: {', '.join(odd)} read this text, but data/farsh_books names them in none of its options: "
                       "the two files disagree")
        if g.get("base") and g.get("text") != h[slot]:
            out.append(f"{what}: the `base` group must hold the Ḥafṣ word")
        if g.get("base") and g.get("feature"):
            out.append(f"{what}: the base group has a feature (the base is the Ḥafṣ word as Ḥafṣ reads it)")
        if g.get("text") == h[slot] and not g.get("base") and not g.get("feature"):
            out.append(f"{what}: a non-base group has the Ḥafṣ text (mark it base, or merge it)")
        if "wanted" in g and not (isinstance(g["wanted"], str) and g["wanted"].strip()):
            out.append(f"{what}: `wanted` must say what the text lacks")
    n = Counter(r for g in gs for r in g["readers"])
    if missing := [r for r in RUWAT if not n[r]]:
        out.append(f"no group reads for {missing}")
    if loose := sorted({r for g in gs for r in g["readers"] if (n[r] > 1) != (r in (g.get("khulf") or []))}):
        out.append(f"{readers_in_order(loose)}: `khulf` names a rāwī exactly where he is in two groups")
    if two := sorted(r for r, k in Counter(r for g in gs for r in g.get("first") or []).items() if k > 1):
        out.append(f"{two} `first` in two groups")
    if sum(bool(g.get("base")) for g in gs) > 1:
        out.append("two base groups")
    return out + _stop_problems(d.get("stops"))


def stop_labels(data: Path | None = None) -> set[str]:
    """The names a stop can have: the wujūh of `waqf_rasm` in data/labels.yaml."""
    t = yamlio.safe_load(((data or DATA) / "labels.yaml").read_text(encoding="utf-8"))
    return {w["id"] for w in t["waqf_rasm"]["wujuh"]}


def _stop_problems(rows) -> list[str]:
    if rows is None:
        return []
    if not isinstance(rows, list) or not rows:
        return ["`stops` is a list of stops"]
    out = []
    for j, p in enumerate(rows, 1):
        what = f"stop {j}"
        out += _keys(p, STOP_KEYS, what) or _readers(p, what) + _cited(p, what)
    if out:
        return out
    labels, n = stop_labels(), Counter(r for p in rows for r in p["readers"])
    for j, p in enumerate(rows, 1):
        what = f"stop {j}"
        if p.get("form") not in labels:
            out.append(f"{what}: form {p.get('form')!r} is no wajh of waqf_rasm in data/labels.yaml")
        if odd := [r for r in p["readers"] if (n[r] > 1) != (r in (p.get("khulf") or []))]:
            out.append(f"{what}: {odd}: `khulf` names a rāwī exactly where he is in more than one stop")
        if not p.get("text") and not any(set(p["readers"]) & set(q["readers"]) for q in rows if q is not p):
            out.append(f"{what} says nothing: no text, and none of its readers has another way to stop")
    for r in n:
        forms = [p.get("form") for p in rows if r in p["readers"]]
        if len(set(forms)) != len(forms):
            out.append(f"{r} has two stops of one form")
    return out


def main(argv: list[str]) -> int:
    for n in map(int, argv or range(1, 115)):
        for kind in ("farsh_books", "farsh_text"):
            if (f := path(kind, n)).exists():
                parse(f.read_text(encoding="utf-8"))   # (a comment inside is said, not lost)
        for f in write(n, books(n), texts(n)):
            print(f"{f.relative_to(DATA.parent)}: written in the standard form")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
