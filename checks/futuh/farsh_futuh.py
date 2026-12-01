"""Farsh from al-Futūḥ alone (sūrahs 7-114, STATUS Decisions "al-Futūḥ first"): each farsh place
with the twenty grouped by the word al-Futūḥ prints for them, from the rows as the filler fills
them (checks.futuh.fill), with the footnote's statement beside it.

    python3 -m checks.futuh.farsh_futuh --surah 7 8 9 [--write] [--show N] [--jobs N]

The sūrahs run in parallel (`--jobs N`, default the CPU count; `--jobs 1` is serial); output is the same.

A place is farsh when a footnote or a row label states a reading there (checks.futuh.footnotes) or
the rows of its piece print a farsh difference (uṣūl folded). For each rāwī: the forms of the rows
he is surely in (`readers`), else of the rows he may be in (`maybe`). Forms that differ only by uṣūl
(strict_same: a shadda is not folded away) are one group; its text is the form most rows print, preferring a
form not at a row's end (a row may stop there).

Each place says where al-Futūḥ disagrees with itself, for the books (`tools/book.py -s`) to settle
(al-Wāfī wins):
  footnote_differs  the footnote puts him in one group, the rows he is in print another
  unplaced          no row of the place's piece holds him (and the footnote doesn't say)
  split             his rows print two groups (a khulf, or a row that holds him wrongly)

`--write` writes data/farsh_futuh/NNN.yaml: Qurʾānic word forms as al-Futūḥ prints them, reader
ids and al-Futūḥ's row and footnote ids; none of its prose.
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import yaml

from mushaf_data.paths import DATA
from mushaf_data.ruwat import RUWAT
from mushaf_data.spine import words

from . import fill as F
from .farsh_text import same as farsh_same
from .footnotes import entries as fn_entries, surah_rows

OUT = DATA / "farsh_futuh"


def strict_same(a: str, b: str, last: bool) -> bool:
    """No farsh difference, by mushaf_data.diff without folding a shadda away (farsh_text.same
    excuses any shadda as idghām, so تُفۡتَحُ / تُفَتَّحُ would be one). Only a first letter's shadda,
    the idghām of the word before, is set aside."""
    from mushaf_data.diff import classify
    from mushaf_data.text import drop_shadda_first
    from ..farsh import prep
    for x, y in ((a, b), (drop_shadda_first(a), drop_shadda_first(b))):
        kinds, residue = classify(prep(x), prep(y))
        if not residue and (last or "final_vowel" not in kinds or {"silah", "idgham"} & kinds):
            return True
    return False


def cluster(forms: list[tuple[str, bool]]) -> list[list[tuple[str, bool]]]:
    """Forms grouped where they differ only by uṣūl (a row's last word: its last vowel aside)."""
    groups: list[list[tuple[str, bool]]] = []
    for f, last in forms:
        for g in groups:
            if any(strict_same(f, h, last or hl) for h, hl in g):
                g.append((f, last))
                break
        else:
            groups.append([(f, last)])
    return groups


def text_of(g: list[tuple[str, bool]]) -> str:
    inner = [f for f, last in g if not last] or [f for f, _ in g]
    return Counter(inner).most_common(1)[0][0]


def places(surah: int, prior: list[dict]) -> tuple[dict, dict]:
    """(slot → entry, summary) for one sūrah."""
    hafs = words()
    rows = surah_rows(surah)
    fe, probs = fn_entries(surah, rows)
    boxes, fa = F.fill(surah, rows, fe, prior)
    found = {s for b in boxes for s in b.discovered}
    # the places a footnote or a label states; the rows' other differences are only reported
    farsh = sorted(fa.places | found, key=lambda s: tuple(map(int, s.split(":"))))
    by_row = {r.id: (b, r) for b in boxes for r in b.rows}
    cites = defaultdict(list)
    for e in fe:
        for s in e["place"]:
            cites[s].append(e["cite"])
    out = {}
    unstated = []
    c = Counter()
    for s in farsh:
        # a rāwī's word from the rows that quote it themselves; a word a "…" row only inherits from
        # the row above counts where no row quotes it for him (7:142, 8:42: a later row of the box
        # inherits Abū Jaʿfar's / Abū ʿAmr's farsh word for its own readers)
        got = {k: (defaultdict(list), defaultdict(list)) for k in ("quote", "above")}
        rows_here = []
        for rid, (b, r) in by_row.items():
            ws = [w for w in r.full or r.quoted if w.id]
            for k, w in enumerate(ws):
                if w.id != s:
                    continue
                rows_here.append(rid)
                src = "quote" if w.src == "quote" else "above"
                for f in w.alts or [w.t]:
                    for x in b.members.get(rid, ()):
                        got[src][0][x].append((f, k == len(ws) - 1))
                    for x in b.maybe.get(rid, ()):
                        got[src][1][x].append((f, k == len(ws) - 1))
        sure, maybe = defaultdict(list), defaultdict(list)
        for x in RUWAT:
            sure[x] = got["quote"][0].get(x) or got["above"][0].get(x) or []
            maybe[x] = got["quote"][1].get(x) or got["above"][1].get(x) or []
        if not rows_here:
            continue
        allforms = [x for v in list(sure.values()) + list(maybe.values()) for x in v]
        groups = cluster(allforms)
        texts = [text_of(g) for g in groups]

        def which(fs):
            return sorted({i for i, g in enumerate(groups) for f in fs if f in g})

        entry = {"hafs": hafs[s], "groups": [], "from": sorted(set(cites.get(s, [])))[:6] or ["rows"],
                 "rows": sorted(rows_here)[:12]}
        split, unplaced, fdiff = [], [], []
        member = defaultdict(lambda: {"readers": [], "maybe": []})
        for x in RUWAT:
            gi = which(sure.get(x, []))
            if gi:
                for i in gi:
                    member[i]["readers"].append(x)
                if len(gi) > 1:
                    split.append(x)
            else:
                mi = which(maybe.get(x, []))
                for i in mi:
                    member[i]["maybe"].append(x)
                if not mi:
                    unplaced.append(x)
            # the footnote's word(s) for him against the group(s) he is in
            mine, _ = fa.of(x, s)
            if mine and gi and not any(strict_same(t, texts[i], True) for t in mine for i in gi):
                fdiff.append(x)
        for i, t in enumerate(texts):
            if member[i]["readers"] or member[i]["maybe"]:
                g = {"text": t, "readers": member[i]["readers"]}
                if member[i]["maybe"]:
                    g["maybe"] = member[i]["maybe"]
                if strict_same(t, hafs[s], True):
                    g["base"] = True
                entry["groups"].append(g)
        for k, v in (("split", split), ("unplaced", unplaced), ("footnote_differs", fdiff)):
            if v:
                entry[k] = v
                c[k] += len(v)
        if s not in fa.places:
            c["unstated differences (not written)"] += 1
            unstated.append({"slot": s, "hafs": hafs[s], "groups": [(g["text"], len(g["readers"]), len(g.get("maybe", [])))
                                                                    for g in entry["groups"]]})
            continue
        c["places"] += 1
        c["pairs sure"] += sum(len(g["readers"]) for g in entry["groups"])
        c["pairs maybe"] += sum(len(g.get("maybe", [])) for g in entry["groups"])
        if len(entry["groups"]) > 1:
            c["places with more than one reading"] += 1
        out[s] = entry
    c["footnote problems"] = len(probs)
    return out, {"summary": dict(c), "fill": F.summary(boxes), "footnote_problems": probs, "unstated": unstated,
                 "named_unfit": [(b.segment, rid, x, w) for b in boxes for rid, v in b.named_unfit.items() for x, w in v.items()],
                 "empty_rows": [rid for b in boxes for rid in b.empty]}


def _job(args):
    return places(*args)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", type=int, nargs="*", default=[7])
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="processes, one sūrah each (default: CPU count; 1: serial)")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--show", type=int, default=0)
    a = ap.parse_args()
    prior = []
    for su in range(1, min(a.surah)):
        prior += [e for e in fn_entries(su)[0] if e["source"] == "footnote"]
    todo = []  # each sūrah is given the footnotes of the sūrahs before it: collected here, in order
    for su in a.surah:
        todo.append((su, list(prior)))
        prior += [e for e in fn_entries(su)[0] if e["source"] == "footnote"]
    if a.jobs > 1 and len(todo) > 1:
        with ProcessPoolExecutor(min(a.jobs, len(todo))) as ex:
            results = list(ex.map(_job, todo))
    else:
        results = map(_job, todo)
    report = {}
    for su, (out, rep) in zip(a.surah, results):
        report[su] = rep
        print(f"sūrah {su}:", json.dumps(rep["summary"], ensure_ascii=False))
        print("   fill:", json.dumps(rep["fill"], ensure_ascii=False))
        n = 0
        for s, e in out.items():
            if n < a.show and (e.get("footnote_differs") or e.get("unplaced")):
                n += 1
                print(f"   {s} {e['hafs']} differs {e.get('footnote_differs', [])} unplaced {e.get('unplaced', [])} "
                      + " | ".join(f"{g['text']}: {len(g['readers'])}+{len(g.get('maybe', []))}" for g in e["groups"]))
        if a.write:
            OUT.mkdir(exist_ok=True)
            head = (f"# Farsh of sūrah {su} from al-Futūḥ al-Bāhira alone (STATUS: al-Futūḥ first for 7-114):\n"
                    "# the twenty grouped by the word its rows print for them, the rows filled by the engine\n"
                    "# (checks.futuh.fill). Generated by `python3 -m checks.futuh.farsh_futuh --surah N --write`.\n"
                    "# readers: surely in a row printing it; maybe: only possibly (farsh not stated for him, صحاب).\n")
            (OUT / f"{su:03d}.yaml").write_text(head + yaml.safe_dump(out, allow_unicode=True, sort_keys=False, width=110),
                                               encoding="utf-8")
    from mushaf_data.paths import BUILD
    BUILD.mkdir(exist_ok=True)
    path = BUILD / f"farsh_futuh_{'-'.join(map(str, a.surah))}.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str))
    print(f"report: {path}")


if __name__ == "__main__":
    main()
