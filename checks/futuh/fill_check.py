"""The filler (checks.futuh.fill) validated where the books' farsh is known (sūrahs 1-6), and run
where only al-Futūḥ is (7-).

    python3 -m checks.futuh.fill_check --surah 1 2 3 4 5 6 [--show N]   # validate
    python3 -m checks.futuh.fill_check --surah 7 8 9 --futuh [--show N]  # al-Futūḥ alone

The sūrahs run in parallel (`--jobs N`, default the CPU count; `--jobs 1` is serial); the output is the same.

Validation, two ways:
  - checks.futuh.farsh_text pair by pair, the labels' own readers (before) against the filled
    membership (after): agree_inferred should become agree, and nothing should newly differ;
  - al-Futūḥ's own farsh (footnotes and rows, checks.futuh.footnotes) against data/farsh_text, per
    (place, rāwī): agree / differ / unknown.

Results are written to build/fill_check.json (summaries print; big lists stay in the file).
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from mushaf_data.paths import BUILD
from mushaf_data.ruwat import RUWAT

from . import farsh_text as FT
from . import fill as F
from .footnotes import entries as fn_entries, surah_rows


def footnote_vs_books(surah: int, fa: F.Farsh, entries: dict) -> list[dict]:
    """al-Futūḥ's farsh texts (fa) against the written farsh text at the same places."""
    out = []
    e = entries.get(surah) or {}
    for slot in sorted(fa.places):
        if slot not in e:
            continue
        for x in RUWAT:
            texts = [g["text"] for g in e[slot]["groups"] if x in g["readers"] and g.get("text")]
            mine, sure = fa.of(x, slot)
            if not texts or mine is None:
                kind = "unknown"
            elif all(any(FT.same(t, f, True) for f in mine) for t in texts) and all(any(FT.same(t, f, True) for t in texts) for f in mine):
                kind = "agree"
            elif any(FT.same(t, f, True) for t in texts for f in mine):
                kind = "partial"
            else:
                kind = "differ"
            if not sure and kind != "unknown":
                kind += "_maybe"
            out.append({"slot": slot, "rawi": x, "kind": kind, "books": texts, "futuh": sorted(mine or [])})
    return out


def _one(su: int, prior: list, futuh_only: bool) -> dict:
    """One sūrah's results, given the footnote entries of the sūrahs before it (`prior`)."""
    entries = None if futuh_only else __import__("pipeline.farsh_text", fromlist=["entries"]).entries()
    rows = surah_rows(su)
    fe, probs = fn_entries(su, rows)
    boxes, fa = F.fill(su, rows, fe, prior)
    out = {"su": su, "fill": F.summary(boxes), "lists": {
        "named_unfit": [(b.segment, rid, x, w) for b in boxes for rid, v in b.named_unfit.items() for x, w in v.items()],
        "empty_rows": [rid for b in boxes for rid in b.empty],
        "unplaced": [(b.segment, sorted(b.unplaced)) for b in boxes if b.unplaced and len(b.rows) > 1],
        "maybe": [(rid, sorted(v)) for b in boxes for rid, v in b.maybe.items() if v],
        "footnote_problems": probs,
        "engine_gaps": Counter(f"{x} {s}" for b in boxes for x, v in b.gaps.items() for s in v).most_common(),
    }}
    if futuh_only:
        out["lists"]["boxes"] = boxes_out(boxes)
        return out
    filled = (F.membership(boxes), {rid: set(v) for b in boxes for rid, v in b.maybe.items()})
    out["before"] = FT.check((su,), entries, rows={su: rows})
    out["after"] = FT.check((su,), entries, filled={su: filled}, rows={su: rows})
    out["fv"] = footnote_vs_books(su, fa, entries)
    out["lists"]["footnote_differ"] = [r for r in out["fv"] if r["kind"].startswith("differ")]
    return out


def _job(args):
    return _one(*args)


def run(surahs, futuh_only: bool = False, show: int = 0, jobs: int = 1) -> dict:
    """The sūrahs' results. Each sūrah's filler is given the footnotes of the sūrahs before it; those
    are collected here, in order, so the sūrahs themselves can run in parallel (`jobs` processes)."""
    res = {"surahs": list(surahs), "fill": {}, "farsh_text": {}, "footnote_vs_books": {}, "transitions": {},
           "new_differ": [], "lists": {}}
    all_before, all_after = [], []
    prior = []
    for su in range(1, min(surahs)):  # earlier sūrahs' footnotes carry to later places of their words
        prior += [e for e in fn_entries(su)[0] if e["source"] == "footnote"]
    todo = []
    for su in surahs:
        todo.append((su, list(prior), futuh_only))
        prior += [e for e in fn_entries(su, surah_rows(su))[0] if e["source"] == "footnote"]
    if jobs > 1 and len(todo) > 1:
        with ProcessPoolExecutor(min(jobs, len(todo))) as ex:
            outs = list(ex.map(_job, todo))
    else:
        outs = map(_job, todo)
    for out in outs:
        su = out["su"]
        res["fill"][su] = out["fill"]
        res["lists"][su] = out["lists"]
        if futuh_only:
            continue
        before, after, fv = out["before"], out["after"], out["fv"]
        all_before += before
        all_after += after
        res["farsh_text"][su] = {"before": dict(Counter(r["kind"] for r in before)),
                                 "after": dict(Counter(r["kind"] for r in after))}
        res["footnote_vs_books"][su] = dict(Counter(r["kind"] for r in fv))
    if not futuh_only:
        b = {(r["slot"], r["rawi"]): r for r in all_before}
        t = Counter()
        for r in all_after:
            k0 = b.get((r["slot"], r["rawi"]), {}).get("kind")
            if k0 != r["kind"]:
                t[f"{k0} → {r['kind']}"] += 1
                if r["kind"] in ("differ", "differ_inferred", "extra") and k0 not in ("differ", "differ_inferred", "extra"):
                    res["new_differ"].append({**r, "before": k0})
        res["transitions"] = dict(t.most_common())
    return res


def boxes_out(boxes) -> list[dict]:
    """The filled membership, row by row (al-Futūḥ-only sūrahs)."""
    out = []
    for b in boxes:
        for r in b.rows:
            out.append({"row": r.id, "label": r.label, "sure": sorted(F.sure_of(r)), "in": sorted(b.members.get(r.id, ())),
                        "maybe": sorted(b.maybe.get(r.id, ())), "unfit": b.named_unfit.get(r.id, {})})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", type=int, nargs="*", default=[1])
    ap.add_argument("--futuh", action="store_true", help="no books data: run the filler only")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="processes, one sūrah each (default: CPU count; 1: serial)")
    a = ap.parse_args()
    res = run(a.surah, a.futuh, a.show, a.jobs)
    BUILD.mkdir(exist_ok=True)
    path = a.out or BUILD / f"fill_check_{'-'.join(map(str, a.surah))}.json"
    with open(path, "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
    for su in a.surah:
        print(f"sūrah {su} fill:", json.dumps(res["fill"][su], ensure_ascii=False))
        if su in res["farsh_text"]:
            print("   farsh_text before:", res["farsh_text"][su]["before"])
            print("   farsh_text after: ", res["farsh_text"][su]["after"])
            print("   al-Futūḥ farsh vs books:", res["footnote_vs_books"][su])
    if res["transitions"]:
        print("transitions:", res["transitions"])
        print("new differ:", len(res["new_differ"]))
        for r in res["new_differ"][: a.show]:
            print(f"   {r['slot']} {r['rawi']} {r['before']} → {r['kind']}  written {r['texts']}  printed {r['forms']}")
    print(f"written {path}")


if __name__ == "__main__":
    main()
