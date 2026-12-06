"""Hand corrections to the farsh (Eisa, 2026-12-06): `data/farsh_edits/SSS.yaml`, made by Eisa or by an agent and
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
      - readers: nafi ibn_kathir abu_amr ibn_amir    # rāwī ids or qāriʾ names (mushaf_data/ruwat.py QARI)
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
next batch and a kind-1 edit corrects them. With texts, each rāwī is in one option, or in several with khulf. A text
keeps Ḥafṣ's letters (the rasm, Eisa 2026-12-04) and is checked as a writer's is (`farsh_text.check`); a reading the
letters can't show takes `feature: {name: ishmam|ikhtilas, at, of, into}`, as in data/farsh_text.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

from mushaf_data import yamlio
from mushaf_data.paths import DATA
from mushaf_data.ruwat import QARI, RUWAT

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
    from mushaf_data.spine import words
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
                p["base"] = "hafs" in p["readers"]  # as combine marks it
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
    from mushaf_data.spine import words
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

def _short(rs: list[str]) -> str:
    """Rāwī ids with each qāriʾ whose two ruwāt are both there written as the qāriʾ."""
    out, left = [], list(rs)
    for q, two in QARI.items():
        if all(r in left for r in two):
            out.append(q)
            left = [r for r in left if r not in two]
    return " ".join(out + left)


def show(slot: str) -> str:
    """The place at `slot` as data/farsh_books and data/farsh_text have it, written as edits to copy and correct."""
    import yaml
    su = int(slot.split(":")[0])
    f = DATA / "farsh_books" / f"{su:03d}.yaml"
    books = yamlio.safe_load(f.read_text(encoding="utf-8")) or [] if f.exists() else []
    f = DATA / "farsh_text" / f"{su:03d}.yaml"
    te = (yamlio.safe_load(f.read_text(encoding="utf-8")) or {}).get(slot) if f.exists() else None
    ents = [(i, e) for i, e in enumerate(books) if slot in map(str, e["place"])]
    if not ents:
        return f"# no farsh place at {slot} in data/farsh_books/{su:03d}.yaml: to add one, give its options (kind 2)\n"

    def dump(x):
        return yaml.safe_dump(x, allow_unicode=True, sort_keys=False, width=140)
    out = [f"# {slot} ({words_of(slot)}): data/farsh_books/{su:03d}.yaml "
           + ", ".join(f"entry {i} ({e['where']}, {len(e['place'])} place{'s' if len(e['place']) > 1 else ''})" for i, e in ents)]
    if len(ents) > 1 or any(len(e["place"]) > 1 for _, e in ents):
        out.append(f"# an edit at {slot} takes it out of {'these entries' if len(ents) > 1 else 'the entry'}; the other "
                   "places keep theirs (give `at` a list to edit them too)")
    opts = [o for _, e in ents for o in e["options"]]
    count = Counter(r for o in opts for r in o["readers"])
    split = all(count[r] == 1 or r in (o.get("khulf") or []) for o in opts for r in o["readers"])
    if te is not None:
        groups = [g for g in te["groups"] if not g.get("base")]
        out += ["#", "# 1. a written text is wrong: give the right text for its group (the readers as they are here)", "",
                dump([{"at": slot, "note": "why, with the pages", "text": {_short(g["readers"]): g["text"] for g in groups}}])]
    else:
        out += ["#", "# no written text here yet (a writer's case)"]
    out += ["# 2. the place is wrong: every statement, with each one's readers"
            + (" and text (Ḥafṣ's needs none)" if split and te is not None else
               "; no texts: the statements speak of more than one thing, so a writer writes them" if not split else ""), ""]
    x = []
    for i, e in ents:
        for o in e["options"]:
            others = {r for p in opts if p is not o for r in p["readers"]}
            rest = [r for r in RUWAT if r not in others]
            y = {"readers": "rest" if o.get("from") == "implied" and o["readers"] == rest else _short(o["readers"])}
            if o.get("khulf"):
                y["khulf"] = _short(o["khulf"])
            y["reading"], y["cite"] = o["reading"], o["cite"]
            if split and te is not None and not o.get("base"):
                ref = f"{su:03d}#{i} {o['cite']}: {o['reading']}"
                g = next((g for g in te["groups"] if ref in (g.get("from") or [])), None)
                if g is not None:
                    y["text"] = g["text"]
                    if g.get("feature"):
                        y["feature"] = g["feature"]
            x.append(y)
    out.append(dump([{"at": slot, "note": "why, with the pages", "options": x}]))
    out += ["# 3. there is no farsh here", "", dump([{"at": slot, "note": "why, with the pages", "remove": True,
                                                       "cite": "wafi or idah and the page"}])]
    return "\n".join(out)


def words_of(slot: str) -> str:
    from mushaf_data.spine import words
    return words().get(slot, "?")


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
