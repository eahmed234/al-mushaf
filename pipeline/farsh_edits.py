"""Hand corrections to the farsh (ruled 2026-12-06): `data/farsh_edits/SSS.yaml`, made by hand or by an agent and
applied last on every rebuild of the sūrah's `data/farsh_books` (`farsh_books.combine`) and of `data/farsh_text` (the
text build), so a correction survives any rebuild from the model rows. The built files are never edited by hand.

    python3 -m pipeline.farsh_edits show 9:19:2     # the place as the built files have it, written as an edit to copy
    python3 -m pipeline.farsh_edits apply 9         # rebuild data/farsh_books/009.yaml and data/farsh_text with the edits
    python3 -m pipeline.farsh_edits check           # the edits files alone (names, slots, cites); exit 1 on a problem

Then `python3 tools/check.py` shows what the edit changed in every rāwī's reading, with KFGQPC and al-Futūḥ beside it.

An edit is one of three kinds. `at` is a slot id (quoted or not), or a list of slots; `note` says why, with the pages
(in English: the repo is public, so no book text beyond a reading's few words). `show` prints all three for a place.

    - at: 9:19:2                         # 1. a written text is wrong: the group these readers form reads this
      note: …
      text:
        ibn_wardan: <the word as he reads it>

    - at: 2:10:12                        # 2. the place is wrong: its statements, replacing every entry the rows give it
      note: …
      options:
      - readers: nafi ibn_kathir abu_amr ibn_amir    # rāwī ids or qāriʾ names (mushaf_core/ruwat.py QARI)
        reading: <the book's words for the reading, short>
        cite: wafi 200
        text: <the word as these readers read it>
      - readers: rest                    # everyone no other option names
        khulf: hisham                    # readers who read this and another option (the book's بخلف)
        reading: …
        cite: wafi 200                   # an option with hafs needs no text: it is his word

    - at: 2:20:5                         # 3. there is no farsh here: the rows placed one wrongly
      remove: true
      cite: wafi 201

Kind 1 names exactly the readers of a group other than Ḥafṣ's (as `show` lists them); to move a reader to another
reading, give the whole place (kind 2). In kind 2 the texts are given for every option or for none: with none (or where
the statements speak of two things, as 2:67:13's zāy and hamz, so no option is one text) a writer writes them at the
next batch and a kind-1 edit corrects them. With texts, each rāwī is in one option, or in several with khulf. A
rāwī with khulf reads two ways, so two options name him (the built books never name him once). A text
keeps Ḥafṣ's letters (the rasm, ruled 2026-12-04) and is checked as a writer's is (`farsh_text.check`); a reading the
letters can't show takes `feature: {name: ishmam|ikhtilas|imala|taqlil, at, of, into}`, as in data/farsh_text.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from itertools import takewhile
from pathlib import Path

from mushaf_core import yamlio
from mushaf_core.paths import DATA
from mushaf_core.ruwat import QARI, RUWAT

DIR = DATA / "farsh_edits"
CITE = re.compile(r"(wafi|idah) \d")
KINDS = ("text", "options", "remove")
KEYS = {"at", "note", "text", "options", "remove", "cite"}
OPTION_KEYS = {"readers", "khulf", "reading", "cite", "text", "feature"}


def files(data: Path | None = None) -> dict[int, Path]:
    """sūrah → its edits file (`data`: another tree's data/, as the check reads the base)."""
    d = data / "farsh_edits" if data else DIR
    return {int(f.stem): f for f in sorted(d.glob("[0-9][0-9][0-9].yaml"))}


def _tokens(spec) -> list[str]:
    return [str(t) for t in (spec if isinstance(spec, list) else str(spec or "").replace(",", " ").split())]


def slot_id(v) -> str:
    """A slot id as written; YAML 1.1 reads an unquoted 9:19:2 as the base-60 number 33542, which gives it back."""
    if isinstance(v, int) and not isinstance(v, bool):
        a, r = divmod(v, 3600)
        return f"{a}:{r // 60}:{r % 60}"
    return str(v)


def names(spec, bad) -> list[str]:
    """Rāwī ids and qāriʾ names (`nafi abu_jafar`, or a list) → rāwī ids in RUWAT order; `rest` is the caller's."""
    out: set[str] = set()
    for t in _tokens(spec):
        if t == "rest":
            continue
        if t in RUWAT:
            out.add(t)
        elif t in QARI:
            out |= set(QARI[t])
        else:
            bad(f"unknown name {t!r}: a rāwī id or a qāriʾ ({', '.join(QARI)})")
    return [r for r in RUWAT if r in out]


def load(sura: int, data: Path | None = None) -> tuple[list[dict], list[tuple[str, str]]]:
    """The sūrah's edits, read and checked: ([edit], [(where, problem)]). An edit with a problem is left out."""
    from mushaf_core.spine import words
    f = files(data).get(sura)
    if not f:
        return [], []
    name = f"data/farsh_edits/{f.name}"
    try:
        raw = yamlio.safe_load(f.read_text(encoding="utf-8")) or []
    except Exception as ex:  # noqa: BLE001 (a YAML error, reported as such)
        return [], [(name, f"does not load: {ex}")]
    if not isinstance(raw, list):
        return [], [(name, "is not a list of edits")]
    h = words()
    out, probs, seen = [], [], {}
    for i, x in enumerate(raw, 1):
        at = x.get("at") if isinstance(x, dict) else None
        ats = [slot_id(s) for s in (at if isinstance(at, list) else [] if at is None else [at])]
        where = f"{name} {', '.join(ats) or f'edit {i}'}"
        n0 = len(probs)

        def bad(m, where=where):
            probs.append((where, m))
        if not isinstance(x, dict):
            bad("is not a mapping")
            continue
        if not ats:
            bad("no `at` (the slot id, as '2:10:12')")
            continue
        for s in ats:
            if s not in h:
                bad(f"{s} is not a word of the Ḥafṣ spine (sūrah:āyah:word)")
            elif int(s.split(":")[0]) != sura:
                bad(f"{s} is not in sūrah {sura}")
            elif s in seen:
                bad(f"{s} is edited twice (also by {seen[s]})")
        kinds = [k for k in KINDS if x.get(k)]
        if len(kinds) != 1:
            bad("give exactly one of `text`, `options`, `remove: true`")
            continue
        if set(x) - KEYS:
            bad(f"unknown keys {sorted(set(x) - KEYS)} (an edit has {', '.join(sorted(KEYS))})")
        same_word = len({h.get(s) for s in ats}) == 1
        e = {"sura": sura, "at": ats, "kind": kinds[0], "note": str(x.get("note") or "").strip(), "file": name,
             "where": where}
        if kinds[0] == "remove":
            e["cite"] = str(x.get("cite") or "")
            if not CITE.match(e["cite"]):
                bad("a removal cites the page that shows it (`cite: wafi 201`)")
        elif kinds[0] == "text":
            if not same_word:
                bad("the slots are different words: one edit per word")
            if not isinstance(x["text"], dict):
                bad("`text` maps the readers of a group to the word as they read it")
                continue
            e["text"], named = [], set()
            for spec, txt in x["text"].items():
                if "rest" in _tokens(spec):
                    bad("`rest` belongs to `options`; a text edit names its group's readers")
                rs = names(spec, bad)
                if not rs:
                    bad(f"{spec!r} names nobody")
                if set(rs) & named:
                    bad(f"{sorted(set(rs) & named)} named twice")
                named |= set(rs)
                if not isinstance(txt, str) or not txt.strip():
                    bad(f"no text for {spec!r}")
                e["text"].append((rs, str(txt or "").strip()))
        else:
            opts = x["options"]
            if not isinstance(opts, list):
                bad("`options` is a list of readings")
                continue
            parsed, rest_at = [], 0
            for j, o in enumerate(opts, 1):
                if not isinstance(o, dict):
                    bad(f"option {j} is not a mapping")
                    continue
                if set(o) - OPTION_KEYS:
                    bad(f"option {j}: unknown keys {sorted(set(o) - OPTION_KEYS)}")
                if "rest" in _tokens(o.get("readers")):
                    if rest_at:
                        bad("`rest` in two options")
                    rest_at = len(parsed) + 1
                cite = str(o.get("cite") or "")
                if not CITE.match(cite):
                    bad(f"option {j}: cite {o.get('cite')!r}: al-Wāfī or al-Īḍāḥ and the page (`wafi 200`)")
                if not isinstance(o.get("reading"), str) or not o["reading"].strip():
                    bad(f"option {j} has no `reading` (the book's words for it, short)")
                feat = o.get("feature")
                if feat and (not isinstance(feat, dict) or feat.get("name") not in ("ishmam", "ikhtilas")):
                    bad(f"option {j}: `feature` is {{name: ishmam or ikhtilas, at, of, into}}")
                parsed.append({"readers": names(o.get("readers"), bad), "khulf": names(o.get("khulf"), bad),
                               "reading": str(o.get("reading") or "").strip(), "cite": cite, "book": cite.split(" ")[0],
                               "feature": feat or None, "text": str(o["text"]).strip() if o.get("text") else None})
            if rest_at:
                others = {r for k, p in enumerate(parsed, 1) if k != rest_at for r in p["readers"]}
                rest = [r for r in RUWAT if r not in others]
                if not rest:
                    bad("`rest` names nobody: the other options name all twenty")
                p = parsed[rest_at - 1]
                p["readers"] = [r for r in RUWAT if r in set(p["readers"]) | set(rest)]
            missing = [r for r in RUWAT if not any(r in p["readers"] for p in parsed)]
            if missing:
                bad(f"no option reads for {missing} (`rest` names everyone the other options don't)")
            if any(not p["readers"] for p in parsed):
                bad("an option names nobody")
            for p in parsed:
                if not set(p["khulf"]) <= set(p["readers"]):
                    bad(f"khulf {sorted(set(p['khulf']) - set(p['readers']))} not among the option's readers")
                p["base"] = False
            from .farsh_books import mark_base  # as combine marks it
            mark_base(parsed)
            named = Counter(r for p in parsed for r in p["readers"])
            lone = sorted({r for p in parsed for r in p["khulf"] if named[r] == 1}, key=RUWAT.index)
            if lone:  # never so in the built books (0 of 186 khulf mentions, 2026-12-06)
                bad(f"{lone} with khulf in one option only: khulf is two ways, so name the other one in a second option")
            if any(p["text"] or p["feature"] for p in parsed):  # the texts too: the options must split the twenty
                count = Counter(r for p in parsed for r in p["readers"])
                loose = sorted({r for p in parsed for r in p["readers"] if count[r] > 1 and r not in p["khulf"]},
                               key=RUWAT.index)
                if loose:
                    bad(f"{loose} in two options without khulf: a text per option needs options that split the twenty; a "
                        "place that speaks of two things (a vowel and a hamz) leaves the texts to a writer, then a text edit")
                if not same_word:
                    bad("the slots are different words: one edit per word when the options give texts")
                for p in parsed:
                    if p["text"] is None and p["base"] and not p["feature"]:
                        p["text"] = h.get(ats[0])  # Ḥafṣ's option: his word
                    elif p["text"] is None:
                        bad(f"no text for {' '.join(p['readers'])}: give every option's text but Ḥafṣ's, or none "
                            "(a writer writes them)")
            e["options"] = parsed
        if len(probs) == n0:
            for s in ats:
                seen[s] = where
            out.append(e)
    return out, probs


def index() -> dict[str, dict]:
    """slot → its edit, over every edits file (an edit with a problem is left out: `problems` lists it)."""
    return {s: e for su in files() for e in load(su)[0] for s in e["at"]}


def problems(data: Path | None = None) -> list[tuple[str, str]]:
    """Every edits file's problems, and text edits at a slot data/farsh_books has no place for."""
    out = []
    for su in files(data):
        eds, probs = load(su, data)
        out += probs
        f = (data or DATA) / "farsh_books" / f"{su:03d}.yaml"
        places = {str(p) for e in (yamlio.safe_load(f.read_text(encoding="utf-8")) or [] if f.exists() else [])
                  for p in e.get("place") or []}
        for e in eds:
            if e["kind"] == "text":
                out += [(e["where"], f"no farsh place at {s}: a text edit corrects a place's text; give the whole place "
                                     "(`options`) to add one") for s in e["at"] if s not in places]
    return out


# --- applied to data/farsh_books (by farsh_books.combine) ----------------------------------------------------------

def entry(e: dict, h: dict) -> dict:
    """A kind-2 edit as a data/farsh_books entry (`_edit` carries its note to the comment above it)."""
    opts = []
    for p in e["options"]:
        o = {"readers": p["readers"], "khulf": p["khulf"], "reading": p["reading"], "cite": p["cite"], "book": p["book"]}
        if p["base"]:
            o["base"] = True
        opts.append(o)
    return {"place": e["at"], "words": " ".join(h[w] for w in e["at"][:6]), "where": "here", "options": opts,
            "_edit": f"{e['file']}" + (f": {e['note']}" if e["note"] else "")}


def apply_books(sura: int, places: list[dict]) -> list[dict]:
    """combine's places with the sūrah's edits applied: an edited or removed slot leaves every entry the rows give it, and
    a kind-2 edit's entry takes its place; the places stay in the order of the text."""
    eds, probs = load(sura)
    if probs:
        print(f"data/farsh_edits/{sura:03d}.yaml: {len(probs)} problems, those edits left out (python3 -m "
              "pipeline.farsh_edits check)", file=sys.stderr)
    eds = [e for e in eds if e["kind"] in ("options", "remove")]
    if not eds:
        return places
    from mushaf_core.spine import words
    h = words()
    pos = {s: i for i, s in enumerate(h)}
    gone = {s for e in eds for s in e["at"]}
    out = []
    for p in places:
        keep = [s for s in p["place"] if s not in gone]
        if len(keep) == len(p["place"]):
            out.append(p)
        elif keep:
            out.append({**p, "place": keep, "words": " ".join(h[w] for w in keep[:6])})
    out += [entry(e, h) for e in eds if e["kind"] == "options"]
    return sorted(out, key=lambda p: pos[p["place"][0]])


# --- applied to data/farsh_text (by farsh_text's build) -------------------------------------------------------------

def written_case(c: dict, e: dict) -> dict | None:
    """The written case a kind-2 edit gives its case (one slot): groups by text with the case's option numbers. None when
    an option has no text yet (a writer's case) or data/farsh_books does not have the edit yet (not applied)."""
    if len(c["options"]) != len(e["options"]):
        return None
    groups: list[dict] = []
    for n, (o, p) in enumerate(zip(c["options"], e["options"]), 1):
        if (o["reading"], o["cite"], list(o["readers"]), list(o["khulf"])) != (p["reading"], p["cite"], p["readers"], p["khulf"]) \
                or p["text"] is None:
            return None
        g = next((g for g in groups if g["text"] == p["text"] and g.get("feature") == p["feature"]), None)
        if g is None:
            g = {"text": p["text"], "readers": [], "options": []}
            if p["feature"]:
                g["feature"] = p["feature"]
            groups.append(g)
        g["readers"] = [r for r in RUWAT if r in set(g["readers"]) | set(p["readers"])]
        g["options"].append(n)
        if p["text"] == c["hafs"] and not p["feature"]:
            g["base"] = True
    count = Counter(r for g in groups for r in g["readers"])
    for g in groups:
        if k := [r for r in g["readers"] if count[r] > 1]:
            g["khulf"] = k
        if e["note"] and not g.get("base"):
            g["note"] = e["note"]
    return {"key": c["key"], "groups": groups}


def retext(groups: list[dict], e: dict) -> tuple[list[dict], list[str]]:
    """A written case's groups with a kind-1 edit's texts: each names exactly the readers of a group other than Ḥafṣ's."""
    out = [dict(g) for g in groups]
    errs = []
    for rs, t in e["text"]:
        g = next((g for g in out if set(g.get("readers") or []) == set(rs)), None)
        if g is None:
            errs.append(f"no group is read by exactly {' '.join(rs)}; the groups: "
                        + "; ".join(" ".join(g.get("readers") or []) for g in out))
        elif g.get("base"):
            errs.append(f"{' '.join(rs)} read Ḥafṣ's word: its text is the spine's")
        else:
            g["text"] = t
            if e["note"]:
                g["note"] = e["note"]
    return out, errs


# --- the commands ---------------------------------------------------------------------------------------------------

def short(rs: list[str]) -> str:
    """Rāwī ids with each qāriʾ whose two ruwāt are both there written as the qāriʾ."""
    out, left = [], list(rs)
    for q, two in QARI.items():
        if all(r in left for r in two):
            out.append(q)
            left = [r for r in left if r not in two]
    return " ".join(out + left)


def _book_files(sura: int) -> tuple[list, dict]:
    f = DATA / "farsh_books" / f"{sura:03d}.yaml"
    books = (yamlio.safe_load(f.read_text(encoding="utf-8")) or []) if f.exists() else []
    f = DATA / "farsh_text" / f"{sura:03d}.yaml"
    texts = (yamlio.safe_load(f.read_text(encoding="utf-8")) or {}) if f.exists() else {}
    return books, texts


def draft(slot: str, books: list | None = None, texts: dict | None = None) -> dict:
    """The place at `slot` as the built files have it, as the starting point of an edit: {entries: [(index, entry)], text
    (its data/farsh_text entry or None), split (each rāwī in one statement, or in several with khulf: a text per
    statement can be given), options: [{readers, khulf, reading, cite, text?, feature?, rest, base}]}."""
    su = int(slot.split(":")[0])
    if books is None or texts is None:
        books, texts = _book_files(su)
    te = texts.get(slot)
    ents = [(i, e) for i, e in enumerate(books) if slot in map(str, e["place"])]
    opts = [o for _, e in ents for o in e["options"]]
    count = Counter(r for o in opts for r in o["readers"])
    split = all(count[r] == 1 or r in (o.get("khulf") or []) for o in opts for r in o["readers"])
    x = []
    for i, e in ents:
        for o in e["options"]:
            others = {r for p in opts if p is not o for r in p["readers"]}
            y = {"readers": list(o["readers"]), "khulf": list(o.get("khulf") or []), "reading": o["reading"],
                 "cite": o["cite"], "base": "hafs" in o["readers"],
                 "rest": o.get("from") == "implied" and o["readers"] == [r for r in RUWAT if r not in others]}
            if split and te is not None and not y["base"]:
                ref = f"{su:03d}#{i} {o['cite']}: {o['reading']}"
                g = next((g for g in te["groups"] if ref in (g.get("from") or [])), None)
                if g is not None:
                    y["text"] = g["text"]
                    if g.get("feature"):
                        y["feature"] = g["feature"]
            x.append(y)
    return {"entries": ents, "text": te, "split": split, "options": x}


def show(slot: str) -> str:
    """The place at `slot` as data/farsh_books and data/farsh_text have it, written as edits to copy and correct."""
    import yaml
    su = int(slot.split(":")[0])
    d = draft(slot)
    ents, te, split = d["entries"], d["text"], d["split"]
    if not ents:
        return f"# no farsh place at {slot} in data/farsh_books/{su:03d}.yaml: to add one, give its options (kind 2)\n"

    def dump(x):
        return yaml.safe_dump(x, allow_unicode=True, sort_keys=False, width=140)
    out = [f"# {slot} ({words_of(slot)}): data/farsh_books/{su:03d}.yaml "
           + ", ".join(f"entry {i} ({e['where']}, {len(e['place'])} place{'s' if len(e['place']) > 1 else ''})" for i, e in ents)]
    if len(ents) > 1 or any(len(e["place"]) > 1 for _, e in ents):
        out.append(f"# an edit at {slot} takes it out of {'these entries' if len(ents) > 1 else 'the entry'}; the other "
                   "places keep theirs (give `at` a list to edit them too)")
    if te is not None:
        groups = [g for g in te["groups"] if not g.get("base")]
        out += ["#", "# 1. a written text is wrong: give the right text for its group (the readers as they are here)", "",
                dump([{"at": slot, "note": "why, with the pages", "text": {short(g["readers"]): g["text"] for g in groups}}])]
    else:
        out += ["#", "# no written text here yet (a writer's case)"]
    out += ["# 2. the place is wrong: every statement, with each one's readers"
            + (" and text (Ḥafṣ's needs none)" if split and te is not None else
               "; no texts: the statements speak of more than one thing, so a writer writes them" if not split else ""), ""]
    x = []
    for o in d["options"]:
        y = {"readers": "rest" if o["rest"] else short(o["readers"])}
        if o["khulf"]:
            y["khulf"] = short(o["khulf"])
        y["reading"], y["cite"] = o["reading"], o["cite"]
        for k in ("text", "feature"):
            if k in o:
                y[k] = o[k]
        x.append(y)
    out.append(dump([{"at": slot, "note": "why, with the pages", "options": x}]))
    out += ["# 3. there is no farsh here", "", dump([{"at": slot, "note": "why, with the pages", "remove": True,
                                                       "cite": "wafi or idah and the page"}])]
    return "\n".join(out)


def words_of(slot: str) -> str:
    from mushaf_core.spine import words
    return words().get(slot, "?")


# --- writing the file (for the editor, tools/editor.py): one edit at a time, the comments around the others kept --------

def _spec(v) -> str:
    """Readers as written in the file: rāwī ids (a list or a string) with whole qurrāʾ as the qāriʾ's name."""
    toks = _tokens(v)
    if "rest" in toks:
        return "rest"
    known = [t for t in toks if t in RUWAT or t in QARI]
    if len(known) != len(toks):
        return " ".join(toks)  # (an unknown name: left as written, for `load` to report)
    ids = {r for t in toks for r in (QARI[t] if t in QARI else [t])}
    return short([r for r in RUWAT if r in ids])


def block(edit: dict) -> str:
    """One edit (as the editor sends it: readers as lists or strings) as the file writes it."""
    import yaml
    at = [slot_id(x) for x in (edit["at"] if isinstance(edit.get("at"), list) else [edit.get("at")])]
    out: dict = {"at": at[0] if len(at) == 1 else at}
    if str(edit.get("note") or "").strip():
        out["note"] = str(edit["note"]).strip()
    if edit.get("text"):
        t = edit["text"]
        pairs = [(g.get("readers"), g.get("text")) for g in t] if isinstance(t, list) else list(t.items())
        out["text"] = {_spec(rs): str(x or "").strip() for rs, x in pairs}
    elif edit.get("options"):
        out["options"] = []
        for o in edit["options"]:
            y = {"readers": _spec(o.get("readers"))}
            if _tokens(o.get("khulf")):
                y["khulf"] = _spec(o["khulf"])
            y["reading"] = str(o.get("reading") or "").strip()
            y["cite"] = str(o.get("cite") or "").strip()
            if str(o.get("text") or "").strip():
                y["text"] = str(o["text"]).strip()
            if o.get("feature"):
                y["feature"] = o["feature"]
            out["options"].append(y)
    elif edit.get("remove"):
        out["remove"] = True
        out["cite"] = str(edit.get("cite") or "").strip()
    dump = yaml.safe_dump([out], allow_unicode=True, sort_keys=False, width=120)
    return dump.replace(f"- at: {at[0]}\n", f"- at: '{at[0]}'\n", 1) if len(at) == 1 else dump


def _split(text: str) -> tuple[list[str], list[list[str]]]:
    """The file's head (what comes before the first edit) and its edits, each with the comment lines right above it."""
    head: list[str] = []
    blocks: list[list[str]] = []
    pending: list[str] = []
    for ln in text.splitlines(keepends=True):
        if ln.startswith("- "):
            k = len(pending)
            while k and pending[k - 1].startswith("#"):
                k -= 1
            (blocks[-1] if blocks else head).extend(pending[:k])
            blocks.append(pending[k:] + [ln])
            pending = []
        elif ln[:1] in (" ", "\t") and blocks and not pending:
            blocks[-1].append(ln)
        else:
            pending.append(ln)
    (blocks[-1] if blocks else head).extend(pending)
    return head, blocks


def _block_slots(lines: list[str]) -> set[str]:
    try:
        x = yamlio.safe_load("".join(lines)) or []
        at = x[0].get("at") if x and isinstance(x[0], dict) else None
    except Exception:  # noqa: BLE001 (a block that doesn't parse names no slot)
        return set()
    return {slot_id(v) for v in (at if isinstance(at, list) else [at])} if at is not None else set()


def put(text: str, sura: int, edit_yaml: str, slots: list[str]) -> str:
    """The edits file's text with this edit in place of the one at any of these slots (its comments kept), or added."""
    if not text.strip():
        text = f"# Hand corrections to the farsh of sūrah {sura} (pipeline/farsh_edits.py), applied last on every rebuild.\n"
    head, blocks = _split(text)
    new = edit_yaml if edit_yaml.endswith("\n") else edit_yaml + "\n"
    for b in blocks:
        if _block_slots(b) & set(slots):
            lead = list(takewhile(lambda ln: ln.startswith("#"), b))
            tail = []
            while b and not b[-1].strip():
                tail.insert(0, b.pop())
            b[:] = lead + [new] + tail
            return "".join(head) + "".join("".join(x) for x in blocks)
    if blocks and blocks[-1] and blocks[-1][-1].strip():
        blocks[-1].append("\n")
    elif not blocks and head and head[-1].strip():
        head.append("\n")
    return "".join(head) + "".join("".join(x) for x in blocks) + new


def drop(text: str, slot: str) -> str:
    """The edits file's text without the edit at this slot (and the comments above it)."""
    head, blocks = _split(text)
    keep = [b for b in blocks if slot not in _block_slots(b)]
    out = "".join(head) + "".join("".join(b) for b in keep)
    return out.rstrip("\n") + "\n" if keep else ""


def applied(e: dict, books: list, texts: dict) -> bool:
    """Whether the built files (data/farsh_books, data/farsh_text) already have this edit: `apply` has run since."""
    s = e["at"][0]
    ents = [x for x in books if s in map(str, x["place"])]
    if e["kind"] == "remove":
        return not ents
    if e["kind"] == "text":
        groups = (texts.get(s) or {}).get("groups") or []
        return all(any(set(g["readers"]) == set(rs) and g["text"] == t for g in groups) for rs, t in e["text"])
    want = [(p["readers"], p["khulf"], p["reading"], p["cite"]) for p in e["options"]]
    return len(ents) == 1 and [(o["readers"], o.get("khulf") or [], o["reading"], o["cite"])
                               for o in ents[0]["options"]] == want


def apply(suras: list[int]) -> int:
    """Rebuild data/farsh_books for the sūrahs and data/farsh_text for every built sūrah, with the edits. The text is
    built in memory from the written cases (pipeline/work keys and pipeline/out texts, carried by signature), so neither
    the packs nor the private texts change; refuses on any edit problem."""
    from . import farsh_books as fb
    from . import farsh_text as ft
    probs = problems()
    if probs:
        for w, m in probs:
            print(f"{w}: {m}")
        print(f"{len(probs)} problems in the edits: nothing rebuilt")
        return 1
    for s in suras:
        places, _ = fb.combine(s)
        (DATA / "farsh_books" / f"{s:03d}.yaml").write_text(fb.text(s, places), encoding="utf-8")
        print(f"data/farsh_books/{s:03d}.yaml: {len(places)} places")
    tprobs: list = []
    per = ft.made(problems=tprobs)
    if tprobs:
        for w, m in tprobs:
            print(f"{w}: {m}")
        print(f"{len(tprobs)} problems in the edits' texts: data/farsh_text not rebuilt")
        return 1
    changed = ft.write(per)
    print(f"data/farsh_text: {sum(len(v) for v in per.values())} slots; rewritten: {', '.join(changed) or 'none'}")
    print("now: python3 tools/check.py")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show", help="a place as the built files have it, as an edit to copy")
    s.add_argument("slot")
    a = sub.add_parser("apply", help="rebuild the built files of these sūrahs with their edits")
    a.add_argument("surah", type=int, nargs="*", help="default: every sūrah with an edits file")
    sub.add_parser("check", help="the edits files alone")
    x = ap.parse_args(argv)
    if x.cmd == "show":
        print(show(x.slot))
        return 0
    if x.cmd == "apply":
        return apply(x.surah or sorted(files()))
    probs = problems()
    for w, m in probs:
        print(f"{w}: {m}")
    print(f"{sum(len(load(s)[0]) for s in files())} edits in {len(files())} files; {len(probs)} problems")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
