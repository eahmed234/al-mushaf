"""Option text for the farsh tables: the word as each option's readers read it.

    python3 -m pipeline.farsh_text pack 1 2 3     # pipeline/work/farsh_text/kNNN.md + keys.json; written cases carried over
    python3 -m pipeline.farsh_text fill           # the cases with no text: reused or from al-Futūḥ; the rest batched for writers
    python3 -m pipeline.farsh_text validate       # pipeline/out/farsh_text/kNNN.json
    python3 -m pipeline.farsh_text build          # data/farsh_text/SSS.yaml, data/farsh_edits applied last (pipeline/farsh_edits.py)
    python3 -m pipeline.farsh_text measure KEYS.json   # what `fill` would give cases a writer wrote (held out)

A case (key) is one Ḥafṣ word with one set of options (from data/farsh_books), apart where the
next word opens on a sākin (the end is written as read in waṣl): the 509 farsh words of
sūrahs 1-3 are 280 cases. A writer (pipeline/prompt_farsh_text.md) groups the twenty by the text
they read; build stores, per slot, the groups with the options (entry, reading, cite) they realise.

Every group has letters (ruled 2026-12-01: text plus a feature). A reading the letters can't show
(ishmām, ikhtilās) is the letters it is pronounced on plus `feature: {name, at, of, into}`
(mushaf_core.farsh_features). A group whose stored text is still not the whole reading carries
`wanted`: what is missing and why (a change in the next or previous word); the validator lists them.

Before any writer (2026-12-02; batch 1 did these with scripts of its own):
- `pack` carries every written case over to the new numbering by its signature (the Ḥafṣ word, whether a
  sākin follows, and each option's entry file, reading, readers and khulf): a re-pack loses nothing written.
- `fill` gives a case with no text (1) the groups of a written case with the same Ḥafṣ word, the same sākin
  after it and the same options (readers, khulf, the reading's words), from any sūrah (`reuse`); else (2)
  al-Futūḥ's footnote brackets and row labels where each of the books' options is one word for all its readers
  there and the options form a clean partition of the twenty (`footnote`, checks.futuh.footnote_pilot.claims;
  a reading the letters can't show goes to a writer); the rest it lists for writers, in batches
  (work/farsh_text/batch_NN.md). No text is derived from the reading's words by rule: `measure` showed which
  operations would be safe (STATUS, 2026-12-02).
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import yaml
from mushaf_core import yamlio

from mushaf_core.farsh_features import check_feature, group_key
from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import words

from .farsh_books import rows as book_rows
from .farsh_marks import option_misses
from .farsh_rasm import problems as rasm_problems

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "pipeline" / "work" / "farsh_text"
OUT = ROOT / "pipeline" / "out" / "farsh_text"
DATA = ROOT / "data"
CHARS = None


def chars() -> set[str]:
    global CHARS
    if CHARS is None:
        CHARS = {c for w in words().values() for c in w}
    return CHARS


def _quote(o: dict, cache: dict) -> str | None:
    book, _, page = (o.get("cite") or "").partition(" ")
    if not page.isdigit():
        return None
    k = (book, int(page))
    if k not in cache:
        cache[k] = book_rows(book, [int(page)])
    hits = [r for r in cache[k] if r["reading"] == o["reading"] and set(o["readers"]) & set(r["readers"])]
    return hits[0]["quote"] if hits else None


def cases(suras) -> list[dict]:
    """[{key, slots, hafs, options: [{n, readers, khulf, reading, cite, base, quote, entry}]}]."""
    h = words()
    order = list(h)
    pos = {w: i for i, w in enumerate(order)}
    at = defaultdict(list)
    for n in suras:
        for i, e in enumerate(yamlio.safe_load((DATA / "farsh_books" / f"{n:03d}.yaml").read_text(encoding="utf-8")) or []):
            for s in e["place"]:
                at[s].append((f"{n:03d}#{i}", e))
    qc: dict = {}
    by: dict[tuple, dict] = {}
    eds = _edits()
    for s in sorted(at, key=lambda w: pos[w]):
        es = at[s]
        if all(o.get("base") for _, e in es for o in e["options"]):
            continue
        opts = _options_of(es)
        i = pos[s]
        sakin = i + 1 < len(order) and h[order[i + 1]].startswith("\u0671")  # next word opens on a sākin
        e = eds.get(s)
        own = e is not None and e["kind"] == "options" and all(p["text"] for p in e["options"])
        sig = ("edit", s) if own else (h[s], sakin, json.dumps(
            [(o["entry"].split("#")[0], o["reading"], o["readers"], o["khulf"]) for o in opts], ensure_ascii=False))
        if sig not in by:
            for k, o in enumerate(opts, 1):
                o["n"] = k
                o["quote"] = _quote(o, qc)
            by[sig] = {"slots": [], "hafs": h[s], "options": opts, "before_sakin": sakin}
            if own:  # its texts are the edit's (data/farsh_edits): no writer, nothing carried
                by[sig]["edit"] = s
        by[sig]["slots"].append(s)
    out = []
    for k, c in enumerate(by.values(), 1):
        s = c["slots"][0]
        i = pos[s]
        c["key"] = f"k{k:03d}"
        c["context"] = " ".join(h[w] for w in order[max(0, i - 4): i]) + " [" + h[s] + "] " + \
            " ".join(h[w] for w in order[i + 1: i + 5])
        out.append(c)
    return out


def _options_of(es: list) -> list[dict]:
    """A slot's options from its data/farsh_books entries [(ref, entry)], as a case lists them."""
    return [{"readers": o["readers"], "khulf": o.get("khulf") or [], "reading": o["reading"], "cite": o.get("cite"),
             "base": bool(o.get("base")), "entry": ref, "where": e.get("where")} for ref, e in es for o in e["options"]]


@lru_cache(maxsize=1)
def _positions() -> tuple[list[str], dict[str, int]]:
    order = list(words())
    return order, {w: i for i, w in enumerate(order)}


def case_at(slot: str, books: list | None = None) -> dict | None:
    """One slot's case as `cases` makes it from data/farsh_books (its sūrah's file, or `books`), without the quotes: to
    check a text before it is built (tools/editor.py). None where no entry has the slot."""
    h = words()
    su = int(slot.split(":")[0])
    if books is None:
        f = DATA / "farsh_books" / f"{su:03d}.yaml"
        books = (yamlio.safe_load(f.read_text(encoding="utf-8")) or []) if f.exists() else []
    es = [(f"{su:03d}#{i}", e) for i, e in enumerate(books) if slot in map(str, e["place"])]
    if not es or slot not in h:
        return None
    opts = _options_of(es)
    for k, o in enumerate(opts, 1):
        o["n"] = k
    order, pos = _positions()
    i = pos[slot]
    return {"key": "edit", "slots": [slot], "hafs": h[slot], "options": opts,
            "before_sakin": i + 1 < len(order) and h[order[i + 1]].startswith("\u0671")}


def case_groups(c: dict, entry: dict) -> dict:
    """A data/farsh_text entry's groups with the case's option numbers in place of their `from` refs (what `check` reads)."""
    refs = {f"{o['entry']} {o['cite']}: {o['reading']}": o["n"] for o in c["options"]}
    return {"groups": [{**{k: v for k, v in g.items() if k != "from"},
                        "options": [refs[r] for r in g.get("from") or [] if r in refs]} for g in entry.get("groups") or []]}


def pack(suras, carry_over: bool = True) -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    old = json.loads((WORK / "keys.json").read_text(encoding="utf-8")) if (WORK / "keys.json").exists() else []
    old_out = written(old) if carry_over else {}
    cs = cases(suras)
    for c in cs:
        lines = [f"# case {c['key']}", "", f"slots: {', '.join(c['slots'])} ({len(c['slots'])})",
                 f"Ḥafṣ word: {c['hafs']}", f"context: {c['context']}", "", "options:"]
        for o in c["options"]:
            lines.append(f"{o['n']}. readers {o['readers']}" + (f" khulf {o['khulf']}" if o["khulf"] else "")
                         + f" | reading: {o['reading']} | {o['cite']}" + (" | BASE (the Ḥafṣ reading)" if o["base"] else "")
                         + f" | entry {o['entry']} ({o['where']})")
            if o["quote"]:
                lines.append(f"   quote: {o['quote']}")
        (WORK / f"{c['key']}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for f in WORK.glob("k*.md"):
        if f.stem not in {c["key"] for c in cs}:
            f.unlink()
    (WORK / "keys.json").write_text(json.dumps(cs, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(cs)} cases, {sum(len(c['slots']) for c in cs)} slots → {WORK}")
    if carry_over and old_out:
        got, left = carry(old, old_out, cs)
        changed = any(old_out.get(k) != d for k, d in got.items()) or set(old_out) - set(got)
        if changed:  # the numbering moved: rewrite pipeline/out/farsh_text by signature
            for f in OUT.glob("k*.json"):
                f.unlink()
            for k, d in got.items():
                (OUT / f"{k}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"carried {len(got)} written cases by signature (of {len(old_out)}), {len(left)} with no text"
              + ("" if changed else "; numbering unchanged, nothing rewritten"))


@lru_cache(maxsize=1)
def _slot_texts() -> dict[str, dict[str, list[str]]]:
    """slot → rāwī → his farsh texts there: the written cases (pipeline/out, by keys.json's slots), else data/farsh_text."""
    out: dict[str, dict[str, list[str]]] = {}
    for f in sorted((DATA / "farsh_text").glob("*.yaml")):
        for s, e in (yamlio.safe_load(f.read_text(encoding="utf-8")) or {}).items():
            out[str(s)] = _by_rawi(e.get("groups") or [])
    if (WORK / "keys.json").exists():
        cs = json.loads((WORK / "keys.json").read_text(encoding="utf-8"))
        outs = written(cs)
        for c in cs:
            if c["key"] in outs:
                for s in c["slots"]:
                    out[s] = _by_rawi(outs[c["key"]].get("groups") or [])
    return out


def _by_rawi(groups: list[dict]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for g in groups:
        if g.get("text"):
            for r in g.get("readers") or []:
                out[r].append(g["text"])
    return dict(out)


def sakin_after(c: dict, readers: list[str]) -> bool:
    """Whether a reader of the group meets a sākin after the word: his own farsh text of the next slot where one is written
    (بل 27:66:1: Ibn Kathīr's أَدۡرَكَ opens on a hamzat qaṭʿ, wafi 336), else the Ḥafṣ word after it (`before_sakin`)."""
    order, pos = _positions()
    for s in c.get("slots") or [None]:
        i = pos.get(s)
        own = _slot_texts().get(order[i + 1], {}) if i is not None and i + 1 < len(order) else {}
        for r in readers or [None]:
            ts = own.get(r)
            if any(t.startswith("ٱ") for t in ts) if ts else c.get("before_sakin"):
                return True
    return False


def check(c: dict, d: dict) -> list[str]:
    errs = []
    g = d.get("groups") or []
    seen = [r for x in g for r in x.get("readers") or []]
    missing = set(RUWAT) - set(seen)
    if missing:
        errs.append(f"not covered: {sorted(missing)}")
    if set(seen) - set(RUWAT):
        errs.append(f"unknown ids: {sorted(set(seen) - set(RUWAT))}")
    twice = {r for r in seen if seen.count(r) > 1}
    for x in g:
        if not set(x.get("khulf") or []) <= set(x.get("readers") or []):
            errs.append("khulf not among readers")
        t = x.get("text")
        f = x.get("feature")
        if not t:
            errs.append("no text: every group has letters (a reading they can't show takes a `feature` too)")
        errs += check_feature(t, f)
        if x.get("base") and t != c["hafs"]:
            errs.append(f"base text {t!r} is not the Ḥafṣ word")
        if x.get("base") and f:
            errs.append("the base group has a feature (the base is the Ḥafṣ word as Ḥafṣ reads it)")
        if t and not x.get("base") and t == c["hafs"] and not f:
            errs.append("a non-base group has the Ḥafṣ text (mark it base, or merge it)")
        if "wanted" in x and not (isinstance(x["wanted"], str) and x["wanted"].strip()):
            errs.append("`wanted` must say what the text lacks")
        if t and re.search("\u06e1[\u06d6-\u06dc]*$", t) and sakin_after(c, x.get("readers") or []):
            errs.append("ends in a sukūn before a sākin: write the waṣl vowel (وَلَٰكِنِ ٱلشَّيَٰطِينُ)")
        if t:  # the rasm is kept (ruled 2026-12-04): Ḥafṣ's letters, the reading in small marks, unless the muṣḥaf differs
            errs += [p for s in c.get("slots") or [] for p in rasm_problems(s, c["hafs"], t)]
        if t and set(t) - chars():
            errs.append(f"characters outside the spine's: {[hex(ord(ch)) for ch in set(t) - chars()]}")
        for n in x.get("options") or []:
            if not 1 <= n <= len(c["options"]):
                errs.append(f"option {n} doesn't exist")
            elif t:  # the letter a reading names carries its mark (2026-12-04, عشر 9:36:7: the sukūn on the shīn)
                o = c["options"][n - 1]
                errs += [f"option {n}: {m}" for m in option_misses(c["hafs"], t, o.get("reading") or "", o.get("cite"))]
    for r in twice:
        if not all(r in (x.get("khulf") or []) for x in g if r in (x.get("readers") or [])):
            errs.append(f"{r} in two groups without khulf")
    if sum(1 for x in g if x.get("base")) > 1:
        errs.append("two base groups")
    keys = [group_key(x) for x in g if x.get("text")]
    if len(keys) != len(set(keys)):
        errs.append(f"two groups read the same (text and feature): {sorted({k for k in keys if keys.count(k) > 1})}")
    return errs


def validate() -> dict:
    """The packed cases' written texts. A case whose texts are data/farsh_edits' (an edit's own case, or a case whose every
    slot has a text edit) is counted as written: the build checks the edited result and refuses on a problem."""
    cs = {c["key"]: c for c in json.loads((WORK / "keys.json").read_text(encoding="utf-8"))}
    eds = _edits()
    rep = {"cases": len(cs), "done": 0, "bad": {}, "null_text": 0, "features": 0, "wanted": {}, "edited": 0}
    for k, c in cs.items():
        f = OUT / f"{k}.json"
        if c.get("edit"):
            rep["done"] += 1
            rep["edited"] += 1
            continue
        if not f.exists():
            continue
        rep["done"] += 1
        d = json.loads(f.read_text(encoding="utf-8"))
        e = check(c, d)
        if e and all((eds.get(s) or {}).get("kind") == "text" for s in c["slots"]):
            rep["edited"] += 1
            e = []  # every slot's text is corrected in data/farsh_edits
        rep["null_text"] += sum(1 for x in d["groups"] if not x.get("text"))
        rep["features"] += sum(1 for x in d["groups"] if x.get("feature"))
        for x in d["groups"]:
            if x.get("wanted"):
                rep["wanted"].setdefault(k, []).append(x["wanted"])
        if e:
            rep["bad"][k] = e
    return rep


def _edits() -> dict[str, dict]:
    from .farsh_edits import index
    return index()


def _groups(c: dict, d: dict) -> list[dict]:
    groups = []
    for x in d["groups"]:
        gr = {"text": x["text"]}
        if x.get("feature"):
            gr["feature"] = {k: x["feature"][k] for k in ("name", "at", "of", "into") if k in x["feature"]}
        gr["readers"] = [r for r in RUWAT if r in x["readers"]]
        if x.get("khulf"):
            gr["khulf"] = [r for r in RUWAT if r in x["khulf"]]
        if x.get("base"):
            gr["base"] = True
        gr["from"] = [f"{c['options'][i - 1]['entry']} {c['options'][i - 1]['cite']}: {c['options'][i - 1]['reading']}"
                      for i in x.get("options") or []]
        if x.get("note"):
            gr["note"] = x["note"]
        if x.get("wanted"):
            gr["wanted"] = x["wanted"]
        groups.append(gr)
    return groups


def _entries(cs: list[dict], outs: dict[str, dict], problems: list | None = None) -> dict[int, dict[str, dict]]:
    """sūrah → slot → entry, from the cases and their written texts (key → case), with data/farsh_edits applied last: a
    case of an edit's own takes its texts (`farsh_edits.written_case`), a text edit corrects its slot's groups
    (`retext`); an edited slot is checked on its own and its problems go to `problems` as (where, message)."""
    from .farsh_edits import retext, written_case
    eds = _edits()
    problems = [] if problems is None else problems
    per = defaultdict(dict)
    for c in cs:
        d, ok, shared = outs.get(c["key"]), None, None  # the slots of a case share its groups (YAML anchors in the file)
        for s in c["slots"]:
            e = eds.get(s)
            if c.get("edit"):
                x = written_case(c, e) if e else None
                if x is None:
                    problems.append((e["where"] if e else s, f"{s}: data/farsh_books/{s.split(':')[0].zfill(3)}.yaml does "
                                     "not have this edit's options: python3 -m pipeline.farsh_edits apply"))
                    continue
            elif e and e["kind"] == "text":
                if d is None:
                    problems.append((e["where"], f"{s}: no written text to correct (case {c['key']} is a writer's): give "
                                     "the whole place with its texts (`options`)"))
                    continue
                groups, errs = retext(d["groups"], e)
                problems += [(e["where"], f"{s}: {m}") for m in errs]
                if errs:
                    continue
                x = {**d, "groups": groups}
            else:
                if d is None:
                    continue
                if ok is None:
                    ok = not check(c, d)
                if ok:
                    shared = shared or _groups(c, d)
                    per[int(s.split(":")[0])][s] = {"hafs": c["hafs"], "case": c["key"], "status": "written",
                                                    "groups": shared}
                continue
            errs = check({**c, "slots": [s]}, x)
            if errs:
                problems += [(e["where"], f"{s}: {m}") for m in errs]
                continue
            per[int(s.split(":")[0])][s] = {"hafs": c["hafs"], "case": c["key"], "status": "edited", "groups": _groups(c, x)}
    return dict(per)


def made(problems: list | None = None) -> dict[int, dict[str, dict]]:
    """data/farsh_text as a rebuild makes it now: the cases of every built sūrah's data/farsh_books, packed in memory, the
    written texts carried to them by signature (pipeline/work keys, pipeline/out texts), and the edits."""
    from .farsh_books import built
    old = json.loads((WORK / "keys.json").read_text(encoding="utf-8"))
    outs = written(old)
    key = {signature(c): c["key"] for c in old}
    n = max((int(c["key"][1:]) for c in old), default=0)
    new = cases(built())
    for c in new:  # a case keeps its packed key (no churn in data/farsh_text until the next pack); a new one gets the next
        k = key.get(signature(c))
        if k is None:
            n += 1
            k = f"k{n:03d}"
        c["key"] = k
    return _entries(new, {c["key"]: outs[c["key"]] for c in new if c["key"] in outs}, problems)


def entries(problems: list | None = None) -> dict[int, dict[str, dict]]:
    """sūrah → slot → {hafs, case, status, groups: [{text, feature, readers, khulf, base, from, note, wanted}]}: what build
    writes (`made`); checks read it without writing data/."""
    return made(problems)


HEAD = ("# Option text: each farsh word as the twenty read it, grouped by text (the farsh only; the\n"
        "# engine adds each rāwī's uṣūl). Written from data/farsh_books' options and the books' quotes\n"
        "# (pipeline/prompt_farsh_text.md), checked by pipeline.farsh_text and checks.api (KFGQPC).\n"
        "# Every group has letters; `feature` {name, at, of, into}: a reading the letters can't show (ishmām,\n"
        "# ikhtilās) on the letter `at` (mushaf_core.farsh_features); `wanted`: what the text still lacks.\n"
        "# status: written = one model writing, not reviewed; edited = from data/farsh_edits (a hand correction).\n"
        "# Generated by `python3 -m pipeline.farsh_text build` (or `python3 -m pipeline.farsh_edits apply`).\n")


@lru_cache(maxsize=None)
def _order() -> dict[str, int]:
    return {w: i for i, w in enumerate(words())}


# libyaml's emitter where PyYAML has it (about seven times faster); its bytes equal the pure-Python dumper's on every
# data/farsh_text file (tests/test_farsh_edits.py rebuilds them all and compares)
_Dumper = getattr(yaml, "CSafeDumper", yaml.SafeDumper)


def file_text(d: dict[str, dict]) -> str:
    order = _order()
    d = dict(sorted(d.items(), key=lambda kv: order[kv[0]]))
    return HEAD + yaml.dump(d, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=140)


def write(per: dict[int, dict[str, dict]]) -> list[str]:
    """Write data/farsh_text/SSS.yaml for each sūrah; the files that changed."""
    out = DATA / "farsh_text"
    out.mkdir(exist_ok=True)
    changed = []
    for su, d in sorted(per.items()):
        f, t = out / f"{su:03d}.yaml", file_text(d)
        if not f.exists() or f.read_text(encoding="utf-8") != t:
            f.write_text(t, encoding="utf-8")
            changed.append(f"data/farsh_text/{f.name}")
    return changed


def stale_slots(problems: list | None = None) -> dict[int, list[str]]:
    """sūrah → the slots whose data/farsh_text entry is not what a rebuild makes now (`made`), for each sūrah whose file
    is not ([] when only the file's layout is): a hand edit of the built file, or a change to data/farsh_books, the
    written texts or data/farsh_edits that it was not rebuilt after."""
    from mushaf_core.spine import wid
    per = made(problems)
    d = DATA / "farsh_text"
    have = {int(f.stem): f for f in d.glob("[0-9][0-9][0-9].yaml")}
    out = {}
    for su in sorted(set(have) | set(per)):
        want = per.get(su, {})
        now = have[su].read_text(encoding="utf-8") if su in have else None
        if now is not None and su in per and file_text(want) == now:
            continue
        old = (yamlio.safe_load(now) or {}) if now is not None else {}
        out[su] = sorted((k for k in set(old) | set(want) if old.get(k) != want.get(k)), key=wid)
    return out


def stale() -> list[int]:
    return sorted(stale_slots())


def build() -> dict:
    """data/farsh_text/SSS.yaml: slot → groups {text, feature, readers, khulf, base, from: [option refs], note, wanted}.
    Refuses when an edit in data/farsh_edits does not apply."""
    probs: list = []
    per = entries(probs)
    if probs:
        raise SystemExit("\n".join(f"{w}: {m}" for w, m in probs) + f"\n{len(probs)} problems in data/farsh_edits: not built")
    changed = write(per)
    return {"slots": sum(len(d) for d in per.values()), "suras": sorted(per), "rewritten": changed}


# --- carrying written cases over a re-pack, and the fill before the writers (2026-12-02) ---------------

def signature(c: dict) -> tuple:
    """What a written case answers: the Ḥafṣ word, a sākin after it, and its options (entry file, reading, readers,
    khulf). Keys (kNNN) change with every re-pack; this doesn't. A case of an edit's own is its slot."""
    if c.get("edit"):
        return ("edit", c["edit"])
    return (c["hafs"], c["before_sakin"], json.dumps([(o["entry"].split("#")[0], o["reading"], o["readers"], o["khulf"])
                                                      for o in c["options"]], ensure_ascii=False))


def written(cs: list[dict] | None = None) -> dict[str, dict]:
    """key → the written case (pipeline/out/farsh_text) for the cases of keys.json that have one."""
    cs = cs if cs is not None else json.loads((WORK / "keys.json").read_text(encoding="utf-8"))
    out = {}
    for c in cs:
        f = OUT / f"{c['key']}.json"
        if f.exists():
            out[c["key"]] = json.loads(f.read_text(encoding="utf-8"))
    return out


def carry(old: list[dict], old_out: dict[str, dict], new: list[dict]) -> tuple[dict[str, dict], list[str]]:
    """({new key: written case}, new keys with nothing to carry): each old written case to the new case with its signature."""
    by = {signature(c): c["key"] for c in old}
    got, left = {}, []
    for c in new:
        k = by.get(signature(c))
        if k and k in old_out:
            got[c["key"]] = {**old_out[k], "key": c["key"]}
        else:
            left.append(c["key"])
    return got, left


def _norm(t: str) -> str:
    """A reading's words: the book's asides ("(من الوفاق)", "(على أصله)") and spacing left out."""
    return re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", "", t or "")).strip()


def _profile(o: dict) -> tuple:
    return (frozenset(o["readers"]), frozenset(o.get("khulf") or []), _norm(o["reading"]), bool(o.get("base")))


def reuse_index(pool: dict[str, tuple[dict, dict]]) -> dict[tuple, tuple[str, dict, dict]]:
    """(Ḥafṣ word, sākin after, the options' profiles) → (key, case, written) over the written cases given."""
    out = {}
    for k, (c, d) in sorted(pool.items()):
        if check(c, d):
            continue
        sig = (c["hafs"], c["before_sakin"], frozenset(_profile(o) for o in c["options"]))
        if len({_profile(o) for o in c["options"]}) == len(c["options"]):
            out.setdefault(sig, (k, c, d))
    return out


def reuse(c: dict, index: dict) -> list[dict] | None:
    """The groups of a written case for the same word and readings, its option numbers mapped to this case's."""
    if len({_profile(o) for o in c["options"]}) != len(c["options"]):
        return None
    hit = index.get((c["hafs"], c["before_sakin"], frozenset(_profile(o) for o in c["options"])))
    if not hit:
        return None
    k, pc, d = hit
    at = {_profile(o): n for n, o in enumerate(c["options"], 1)}
    groups = []
    for g in d["groups"]:
        x = {kk: v for kk, v in g.items() if kk != "options"}
        x["options"] = [at[_profile(pc["options"][n - 1])] for n in g.get("options") or []]
        x["note"] = f"text of {k} (same word, same readings)" + (f"; {g['note']}" if g.get("note") else "")
        groups.append(x)
    return groups


def _partition(c: dict) -> list[frozenset] | None:
    """The books' groups: one set of readers per option, when the options are a clean partition of the twenty."""
    if any(o["khulf"] for o in c["options"]):
        return None
    seen = [r for o in c["options"] for r in o["readers"]]
    if sorted(seen) != sorted(RUWAT):
        return None
    return [frozenset(o["readers"]) for o in c["options"]]


UNSHOWN = re.compile("إشمام|اختلاس|روم|تسهيل|إمالة|بين|السكت|إخفاء|وصلا|وقفا")


def footnote_groups(c: dict, cl: dict) -> tuple[list[dict] | None, str]:
    """(groups, why not): al-Futūḥ's bracketed words (footnotes and row labels) where each of the books' options is
    one word for all its readers there. Two books' options with the word-for-word same reading and only one named by
    al-Futūḥ take that one's word; a reading the letters can't show (ishmām, ikhtilās, tas-hīl …) is left to a writer.
    (From batch 1's fill script, unchanged in what it accepts.)"""
    from checks.futuh.footnote_pilot import same
    part = _partition(c)
    if part is None:
        return None, "khulf or aspects"

    def fn_words(slot):
        w = {}
        for x in cl.get(slot, []):
            for g in x["groups"]:
                if g["maybe"] or g["khulf"] or not g["word"]:
                    continue
                for r in g["readers"]:
                    w[r] = "!" if r in w and not same(w[r], g["word"]) else w.get(r, g["word"])
        return w
    per = [fn_words(s) for s in c["slots"]]
    book_of = lambda gi: (c["options"][gi]["cite"] or " ").split()[0]  # noqa: E731
    unnamed = {gi for gi, rs in enumerate(part) if not c["options"][gi]["base"] and all(pw.get(r) is None for pw in per for r in rs)}
    twin = {}
    for gi in unnamed:
        ts = [gj for gj in range(len(part)) if gj not in unnamed and book_of(gj) != book_of(gi)
              and _norm(c["options"][gj]["reading"]) == _norm(c["options"][gi]["reading"])]
        if len(ts) == 1:
            twin[gi] = ts[0]
    words_of = {}
    for gi, rs in enumerate(part):
        o = c["options"][gi]
        if o["base"]:
            words_of[gi] = c["hafs"]
            continue
        if gi in twin:
            continue
        ws = {pw.get(r) for pw in per for r in rs} - {None}
        if "!" in ws or len(ws) != 1:
            return None, "no single footnote word for an option"
        w = ws.pop()
        if same(w, c["hafs"]) and UNSHOWN.search(o["reading"]):
            return None, "a reading the letters can't show"
        words_of[gi] = c["hafs"] if same(w, c["hafs"]) else w
    for gi, gj in twin.items():
        words_of[gi] = words_of[gj]
    merged: list[dict] = []
    for gi in range(len(part)):
        book = book_of(gi)
        m = next((g for g in merged if same(g["text"], words_of[gi])), None)
        if m is not None and gi not in twin and any(book_of(gj) == book and gj not in twin and
                                                    _norm(c["options"][gj]["reading"]) != _norm(c["options"][gi]["reading"])
                                                    and not (c["options"][gj]["base"] or c["options"][gi]["base"]) for gj in m["opts"]):
            return None, "one book's two readings, one bracket"
        if m is None:
            m = {"text": words_of[gi], "opts": [], "base": False}
            merged.append(m)
        m["opts"].append(gi)
        m["base"] |= bool(c["options"][gi]["base"])
        if m["base"]:
            m["text"] = c["hafs"]
    cites = sorted({x["cite"] for s in c["slots"] for x in cl.get(s, [])})
    return [{"readers": [r for r in RUWAT if any(r in part[gi] for gi in m["opts"])], "khulf": [], "text": m["text"],
             "options": [gi + 1 for gi in m["opts"]], "base": m["base"],
             "note": "" if m["base"] else "al-Futūḥ (" + ", ".join(cites) + ")"} for m in merged], ""


def rule_groups(c: dict) -> list[dict] | None:
    """Groups from pipeline.farsh_ops' trusted rules, where every option is the Ḥafṣ word or one trusted rule's text,
    the options a clean partition of the twenty."""
    from .farsh_ops import TRUSTED, _prev, apply
    part = _partition(c)
    if part is None:
        return None
    texts = []
    for o in c["options"]:
        if o["base"]:
            texts.append(c["hafs"])
            continue
        got = apply(o["reading"], c["hafs"], _prev(c["slots"][0]))
        if not got or got[0] not in TRUSTED:
            return None
        texts.append(got[1])
    merged: dict[str, list[int]] = {}
    for n, t in enumerate(texts):
        merged.setdefault(t, []).append(n)
    return [{"readers": [r for r in RUWAT if any(r in part[n] for n in ns)], "khulf": [], "text": t,
             "options": [n + 1 for n in ns], "base": t == c["hafs"],
             "note": "" if t == c["hafs"] else "pipeline.farsh_ops: " + ", ".join(sorted({apply(c['options'][n]['reading'], c['hafs'])[0] for n in ns}))}
            for t, ns in merged.items()]


def fill_cases(todo: list[dict], pool: dict[str, tuple[dict, dict]], suras) -> tuple[dict[str, tuple[list, str]], dict[str, str]]:
    """({key: (groups, source)}, {key: why left}) for the cases in `todo`: `reuse` from the pool first, then al-Futūḥ,
    then pipeline.farsh_ops' trusted rules."""
    from checks.futuh.footnote_pilot import claims
    cl, _, _ = claims(sorted(suras))
    index = reuse_index(pool)
    got, left = {}, {}
    for c in todo:
        g = reuse(c, index)
        src = "reuse"
        if g is None:
            g, why = footnote_groups(c, cl)
            src = "footnote" if g and any("-fn" in (x.get("note") or "") for x in g) else "row label"
        if g is None:
            g, src = rule_groups(c), "rule"
        if g is None:
            left[c["key"]] = why
            continue
        e = check(c, {"key": c["key"], "groups": g})
        if e:
            left[c["key"]] = f"{src} failed the check: {'; '.join(e)}"
            continue
        got[c["key"]] = (g, src)
    return got, left


def fill(dry: bool = False, per_batch: int = 40) -> dict:
    """Fill the packed cases that have no written text; batch the rest for writers (work/farsh_text/batch_NN.md)."""
    cs = json.loads((WORK / "keys.json").read_text(encoding="utf-8"))
    done = written(cs)
    pool = {k: (c, done[k]) for c in cs if (k := c["key"]) in done}
    todo = [c for c in cs if c["key"] not in done and not c.get("edit")]  # an edit's own case has its texts
    suras = {int(s.split(":")[0]) for c in todo for s in c["slots"]}
    got, left = fill_cases(todo, pool, suras)
    if not dry:
        for k, (g, _) in got.items():
            (OUT / f"{k}.json").write_text(json.dumps({"key": k, "groups": g}, ensure_ascii=False, indent=1), encoding="utf-8")
        for f in WORK.glob("batch_*.md"):
            f.unlink()
        rest = [k for k in (c["key"] for c in todo) if k in left]
        for n in range(0, len(rest), per_batch):
            part = rest[n:n + per_batch]
            text = "\n".join((WORK / f"{k}.md").read_text(encoding="utf-8") for k in part)
            (WORK / f"batch_{n // per_batch + 1:02d}.md").write_text(text, encoding="utf-8")
        (WORK / "writers.json").write_text(json.dumps(left, ensure_ascii=False, indent=0), encoding="utf-8")
    from collections import Counter
    return {"cases": len(cs), "written": len(done), "filled": dict(Counter(src for _, src in got.values())),
            "for_writers": len(left), "batches": -(-len(left) // per_batch) if left else 0, "left": left}


def measure(keys: list[str]) -> dict:
    """For cases a writer wrote: what `fill` gives them when they and every other case in `keys` are held out
    (as before the writers). identical / differs (listed) / not filled."""
    cs = json.loads((WORK / "keys.json").read_text(encoding="utf-8"))
    done = written(cs)
    held = set(keys)
    pool = {k: (c, done[k]) for c in cs if (k := c["key"]) in done and k not in held}
    todo = [c for c in cs if c["key"] in held and c["key"] in done]
    suras = {int(s.split(":")[0]) for c in todo for s in c["slots"]}
    got, left = fill_cases(todo, pool, suras)

    def key_of(groups):
        return sorted((x.get("text"), json.dumps(x.get("feature"), sort_keys=True), tuple(sorted(x.get("readers") or [])),
                       tuple(sorted(x.get("khulf") or []))) for x in groups)
    same, differ = [], []
    for k, (g, src) in got.items():
        (same if key_of(g) == key_of(done[k]["groups"]) else differ).append((k, src))
    from collections import Counter
    return {"cases": len(todo), "identical": len(same), "identical_by": dict(Counter(s for _, s in same)),
            "differs": [{"key": k, "source": s, "hafs": next(c["hafs"] for c in todo if c["key"] == k),
                         "filled": [(x["text"], x["readers"]) for x in got[k][0]],
                         "written": [(x["text"], x["readers"]) for x in done[k]["groups"]]} for k, s in differ],
            "not_filled": len(left), "why": dict(Counter(v.split(":")[0] for v in left.values()))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["pack", "fill", "validate", "build", "measure"])
    ap.add_argument("suras", nargs="*", default=["1", "2", "3"])
    ap.add_argument("--dry", action="store_true", help="fill: say what would be filled, write nothing")
    ap.add_argument("--per-batch", type=int, default=40)
    ap.add_argument("--no-carry", action="store_true", help="pack: don't carry written cases to the new numbering")
    a = ap.parse_args()
    if a.cmd == "measure":
        r = measure(json.loads(Path(a.suras[0]).read_text(encoding="utf-8")))
        print(json.dumps({k: v for k, v in r.items() if k != "differs"}, ensure_ascii=False))
        for x in r["differs"]:
            print("  differs", json.dumps(x, ensure_ascii=False))
        return
    if a.cmd == "fill":
        r = fill(a.dry, a.per_batch)
        print(json.dumps({k: v for k, v in r.items() if k != "left"}, ensure_ascii=False))
        return
    a.suras = [int(x) for x in a.suras]
    if a.cmd == "pack":
        pack(a.suras, carry_over=not a.no_carry)
    elif a.cmd == "validate":
        r = validate()
        print(f"{r['done']}/{r['cases']} cases written ({r['edited']} by data/farsh_edits), {len(r['bad'])} with problems, "
              f"{r['null_text']} groups with no text, "
              f"{r['features']} with a feature, {sum(len(v) for v in r['wanted'].values())} flagged `wanted`")
        for k, e in r["bad"].items():
            print("  ", k, "; ".join(e))
        for k, ws in r["wanted"].items():
            for w in ws:
                print("   wanted", k, w)
    else:
        print(build())


if __name__ == "__main__":
    main()
