"""The pre-writer gate of a farsh batch: everything that can show a lost or misplaced farsh before any option text
is written (2026-12-02; batch 1 found most of its table errors only after the writers, by comparing with the
provisional al-Futūḥ data). One command, after `pipeline.farsh_books combine` has written data/farsh_books:

    python3 -m pipeline.gate --surah 10 11 [--wafi 285-300 --idah 275-290] [--out build/gate_10-11.md]

Four lists, each short enough to read:
  combine     `pipeline.farsh_books.combine`'s problem lines for the sūrahs, split into those that need a reader
              (a row placed nowhere, two places for one row, fewer places than the row counts, a site not read,
              a general row whose word takes forms no quoted place decides, a place outside its neighbours' āyāt)
              and the notes of what the code decided by itself (a place chosen by the rows' order, by the quote's
              other rows, by the word's ending; a phrase site found in another sūrah)
  coverage    `pipeline.coverage`: the batch pages' matn units and "قرأ" statements no kept row covers, and the
              statements whose rows are placed nowhere
  footnotes   al-Futūḥ's footnotes and row labels (`checks.futuh.footnote_pilot.claims`) at places the books' table
              doesn't have. A place is uṣūl, not lost farsh, when for every group the footnote gives a word, the
              engine with no farsh at all (the rāwī's uṣūl on Ḥafṣ's word) already reads that word for its readers,
              and every group it only describes either speaks of uṣūl or is read by the engine otherwise than Ḥafṣ
              (the hāʾ of عليهم, hamz, the yāʾāt al-iḍāfah, imālah, naql …). What is left is the short list of
              possible lost farsh.
  kfgqpc      `checks.farsh --books`: (word, rāwī) pairs where KFGQPC's text shows a farsh the table lacks, or the table
              one KFGQPC's text doesn't show
and the listed rows still pending for sūrahs not built (`farsh_books.pending`).

Writes build/gate_SSS.md and .json; nothing in data/ changes. `--data DIR` reads the books' table from DIR instead
of data/farsh_books (the replay of batch 1 runs it on the table as first built).
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import defaultdict
from pathlib import Path

from mushaf_data import yamlio
from mushaf_data.paths import DATA
from mushaf_data.ruwat import RUWAT
from mushaf_data.spine import words

ROOT = Path(__file__).resolve().parents[1]
JUDGE = ("unanchored", "ambiguous", "unplaced_here", "unplaced_listed", "unplaced_all", "unplaced_listed_condition",
         "unplaced_all_condition", "listed_fewer", "site_unread", "forms_differ", "out_of_order", "asl_differs")
NOTE = ("by_order", "by_quote", "by_form", "site_elsewhere", "usul_word", "imala_word")
# uṣūl words the pilot's USUL doesn't have: the yāʾ al-iḍāfah, the ibdāl of a hamzah
USUL_MORE = re.compile("الإضافة|الاضافة|إبدال|ابدال|بالابدال|بالإبدال")


def kind(p: dict) -> str:
    return next(iter(p))


def combine_lists(suras: list[int], wafi: list[int] | None = None, idah: list[int] | None = None) -> dict:
    """{judge: [...], notes: [...]}, each problem once (a row's line recurs in every sūrah it touches)."""
    from .farsh_books import combine
    seen, out = set(), {"judge": [], "notes": []}
    for s in suras:
        _, probs = combine(s, wafi, idah)
        for p in probs:
            k = json.dumps(p, ensure_ascii=False, sort_keys=True)
            if k in seen:
                continue
            seen.add(k)
            out["notes" if kind(p) in NOTE else "judge"].append({"surah": s, **p})
    return out


def coverage_lists(wafi: list[int], idah: list[int]) -> dict:
    from .coverage import coverage, name
    out = {}
    for slug, pgs in (("wafi", wafi), ("idah", idah)):
        if not pgs:
            continue
        res = coverage(slug, pgs)
        units = [name(u) for u in res["units"] if not u["rows"]]
        st, unplaced = [], []
        for u in res["units"]:
            for k, x in enumerate(u["statements"], 1):
                where = f"p{x['page']} statement {k} of {len(u['statements'])} under {name(u)}"
                if u["rows"] and not x["rows"]:
                    st.append(where)
                if x["rows"] and not x["placed"]:
                    unplaced.append(where)
        out[slug] = {"pages": f"{pgs[0]}-{pgs[-1]}", "units_uncovered": units, "statements_uncovered": st,
                     "statements_unplaced": unplaced}
    return out


class _UsulOnly:
    """The engine's reading of a rāwī with no farsh at all: his uṣūl on Ḥafṣ's words (what he would read where
    the books' table has nothing). Pinned to the old engine (stage 4, 2026-12-10): `NoFarsh` overrides the old engine's
    own `_farsh` and `_groups`, which the model's facade does not have (STATUS.md, stage 5)."""

    def __init__(self):
        from mushaf_data.api import Mushaf

        class NoFarsh(Mushaf):
            def _farsh(self, rawi, slot):
                return [], True

            def _groups(self, rawi, slot):
                return {}
        self.m = NoFarsh()
        self.cache: dict[tuple, dict] = {}

    def texts(self, rawi: str, slot: str) -> set[str]:
        """Every text the rāwī's uṣūl give the word: the default and each single switch of a khulf."""
        return self._read(rawi, slot)[0].get(slot, set())

    def cats(self, rawi: str, slot: str) -> set[str]:
        """The uṣūl categories the engine applies to the word for the rāwī that can change its letters (not the madd
        lengths, sakt and the other feature-only ones)."""
        from mushaf_data.usul import FEATURE_ONLY
        return {c for c in self._read(rawi, slot)[1].get(slot, set()) if c not in FEATURE_ONLY}

    def _read(self, rawi: str, slot: str) -> tuple[dict, dict]:
        s, a, _ = slot.split(":")
        k = (rawi, f"{s}:{a}")
        if k not in self.cache:
            from checks.api import candidates
            try:
                texts = candidates(self.m, rawi, f"{s}:{a}")
                cats = {w.slot: {r.cat for r in w.rules} for w in self.m.read(rawi, f"{s}:{a}", stop=False)}
                self.cache[k] = (texts, cats)
            except Exception:  # noqa: BLE001 — a reading the engine can't make is simply not explained
                self.cache[k] = ({}, {})
        return self.cache[k]


def footnote_lists(suras: list[int], data: Path | None = None) -> dict:
    """{short: [...], usul: [...]} for the places al-Futūḥ's footnotes or labels state and the books' table lacks."""
    from checks.futuh.farsh_text import strict_same
    from checks.futuh.footnote_pilot import FARSH, USUL, _ref, claims, same
    data = data or DATA / "farsh_books"
    books = set()
    for s in suras:
        f = data / f"{s:03d}.yaml"
        if f.exists():
            for e in yamlio.safe_load(f.read_text(encoding="utf-8")) or []:
                books |= set(e["place"])
    cl, _, _ = claims(suras)
    h = words()
    eng = _UsulOnly()
    out = {"short": [], "usul": []}
    for slot in sorted(set(cl) - books, key=lambda w: tuple(map(int, w.split(":")))):
        why, lost = set(), []
        for c in cl[slot]:
            for g in c["groups"]:
                readers = sorted(g["readers"] - g["maybe"] - g["khulf"], key=RUWAT.index)
                if not readers or g.get("rest") or g.get("implied") or "hafs" in readers:
                    continue  # the rest, or a group with Ḥafṣ: the muṣḥaf's word
                w, desc = g["word"], g.get("desc") or ""
                if w and same(w, h[slot]):
                    continue
                if not w and not (FARSH.search(desc) and not USUL.search(desc) and not USUL_MORE.search(desc)):
                    why.add("described as uṣūl, or not described")
                    continue
                if w:  # a word: lost farsh unless the engine's uṣūl (no farsh) give it, or it differs from Ḥafṣ's by uṣūl only
                    bad = [r for r in readers if not any(same(w, t, True) for t in eng.texts(r, slot))]
                    if not bad:
                        why.add("the engine's uṣūl give the word")
                    elif strict_same(w, h[slot], False):
                        why.add("differs from Ḥafṣ's word by uṣūl only (mushaf_data.diff)")
                    else:
                        lost.append(f"{_ref(c['cite'])}: {', '.join(bad[:4])} {w}")
                    continue
                # a farsh description: lost unless the engine applies to the word, for those readers, an uṣūl category that
                # changes letters (the hāʾ of عليهم, hamz, the yāʾāt, imālah …)
                cats = set().union(*(eng.cats(r, slot) for r in readers))
                if cats:
                    why.add("the engine applies " + ", ".join(sorted(cats)) + " here")
                else:
                    lost.append(f"{_ref(c['cite'])}: {', '.join(readers[:4])} (described: {desc[:40]})")
        item = {"slot": slot, "hafs": h.get(slot), "cites": sorted({_ref(c["cite"]) for c in cl[slot]})}
        if lost:
            out["short"].append({**item, "why": lost})
        else:
            out["usul"].append({**item, "why": sorted(why) or ["no group differs from Ḥafṣ"]})
    return out


def kfgqpc_lists(suras: list[int], data: Path | None = None) -> dict:
    from checks import farsh
    out = {}
    old = farsh.FARSH
    try:
        farsh.FARSH = data or DATA / "farsh_books"
        for s in suras:
            r = farsh.check(s)
            by = defaultdict(lambda: defaultdict(list))
            for k in ("kfgqpc_only", "table_only"):
                for w, rawi in r[k]:
                    by[k][w].append(rawi)
            out[s] = {"agree": len(r["both"]), "kfgqpc_only": dict(by["kfgqpc_only"]), "table_only": dict(by["table_only"])}
    finally:
        farsh.FARSH = old
    return out


def run(suras: list[int], wafi: list[int], idah: list[int], data: Path | None = None, timed: dict | None = None) -> dict:
    t = timed if timed is not None else {}
    res = {"surahs": suras}
    for name, fn in (("combine", lambda: combine_lists(suras)),
                     ("coverage", lambda: coverage_lists(wafi, idah)),
                     ("footnotes", lambda: footnote_lists(suras, data)),
                     ("kfgqpc", lambda: kfgqpc_lists(suras, data)),
                     ("pending", lambda: __import__("pipeline.farsh_books", fromlist=["pending"]).pending())):
        t0 = time.time()
        res[name] = fn()
        t[f"gate:{name}"] = round(time.time() - t0, 1)
    h = words()
    res["counts"] = {
        "combine_judge": len(res["combine"]["judge"]), "combine_notes": len(res["combine"]["notes"]),
        "coverage_units": sum(len(v["units_uncovered"]) for v in res["coverage"].values()),
        "coverage_statements": sum(len(v["statements_uncovered"]) + len(v["statements_unplaced"]) for v in res["coverage"].values()),
        "footnote_short": len(res["footnotes"]["short"]), "footnote_usul": len(res["footnotes"]["usul"]),
        "kfgqpc_only_words": sum(len(v["kfgqpc_only"]) for v in res["kfgqpc"].values()),
        "table_only_words": sum(len(v["table_only"]) for v in res["kfgqpc"].values()),
        "pending_rows": len(res["pending"])}
    res["hafs"] = {w: h[w] for v in res["kfgqpc"].values() for k in ("kfgqpc_only", "table_only") for w in v[k]}
    return res


def report(res: dict) -> str:
    c = res["counts"]
    L = [f"# Gate before the writers, sūrahs {', '.join(map(str, res['surahs']))}", "",
         "`python3 -m pipeline.gate`. Each list below needs a reader; the notes say what the code decided alone.", "",
         "| list | count |", "|---|---|",
         f"| combine: lines to read | {c['combine_judge']} |", f"| combine: notes (decided by the code) | {c['combine_notes']} |",
         f"| coverage: units / statements with no row or placed nowhere | {c['coverage_units']} / {c['coverage_statements']} |",
         f"| footnotes: places only al-Futūḥ states, possible lost farsh | {c['footnote_short']} |",
         f"| footnotes: the same, uṣūl (labelled, not to read) | {c['footnote_usul']} |",
         f"| KFGQPC shows a farsh the table lacks (words) | {c['kfgqpc_only_words']} |",
         f"| the table has a farsh KFGQPC doesn't show (words) | {c['table_only_words']} |",
         f"| listed rows pending for sūrahs not built | {c['pending_rows']} |", ""]
    L += ["## combine: lines to read", ""] + [f"- {json.dumps(p, ensure_ascii=False)}" for p in res["combine"]["judge"]]
    L += ["", "## combine: notes", ""] + [f"- {json.dumps(p, ensure_ascii=False)}" for p in res["combine"]["notes"]]
    L += ["", "## coverage", ""]
    for slug, v in res["coverage"].items():
        L.append(f"### {slug} pages {v['pages']}")
        L += [f"- unit with no row: {x}" for x in v["units_uncovered"]]
        L += [f"- statement with no row: {x}" for x in v["statements_uncovered"]]
        L += [f"- statement placed nowhere: {x}" for x in v["statements_unplaced"]]
    L += ["", "## footnotes: possible lost farsh (read on the page)", ""]
    L += [f"- **{x['slot']}** {x['hafs']}: {'; '.join(x['why'])}" for x in res["footnotes"]["short"]]
    L += ["", "## footnotes: uṣūl", ""]
    L += [f"- {x['slot']} {x['hafs']}: {'; '.join(x['why'])} ({', '.join(x['cites'][:3])})" for x in res["footnotes"]["usul"]]
    L += ["", "## KFGQPC against the table (checks.farsh --books)", ""]
    for s, v in res["kfgqpc"].items():
        L.append(f"- sūrah {s}: {v['agree']} agree")
        for k in ("kfgqpc_only", "table_only"):
            for w, rs in v[k].items():
                L.append(f"  - {k} **{w}** {res['hafs'].get(w, '')}: {', '.join(rs)}")
    L += ["", "## pending (applied when the sūrah is built)", ""]
    L += [f"- {p['cite']} {p['words']} → sūrahs {p['suras']}" for p in res["pending"][:200]]
    return "\n".join(L) + "\n"


def _range(s: str) -> list[int]:
    if not s:
        return []
    a, _, b = s.partition("-")
    return list(range(int(a), int(b or a) + 1))


def label(suras: list[int]) -> str:
    """The sūrahs as a file-name label: "16-17", "4-7-10"; a run of three or more as its ends ("18-114"), which keeps a
    whole-Qurʾān batch's report names short enough for the file system."""
    s = sorted(suras)
    if len(s) > 2 and s == list(range(s[0], s[-1] + 1)):
        return f"{s[0]}-{s[-1]}"
    return "-".join(map(str, suras))


def chapter_pages(suras: list[int]) -> tuple[list[int], list[int]]:
    """The farsh chapters' pages of the sūrahs (pipeline.farsh_class.CHAPTERS), where they are listed."""
    from .farsh_class import CHAPTERS
    w, i = set(), set()
    for s in suras:
        ch = CHAPTERS.get(f"{s:03d}", {})
        w |= set(ch.get("wafi", ()))
        i |= set(ch.get("idah", ()))
    return sorted(w), sorted(i)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", type=int, nargs="+", required=True)
    ap.add_argument("--wafi", default="", help="A-B (default: the sūrahs' chapters in farsh_class.CHAPTERS)")
    ap.add_argument("--idah", default="")
    ap.add_argument("--data", default=None, help="the books' table (default data/farsh_books)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    cw, ci = chapter_pages(a.surah)
    wafi, idah = _range(a.wafi) or cw, _range(a.idah) or ci
    timed: dict = {}
    res = run(a.surah, wafi, idah, Path(a.data) if a.data else None, timed)
    res["timed"] = timed
    out = Path(a.out) if a.out else ROOT / "build" / f"gate_{label(a.surah)}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report(res), encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps(res["counts"]), json.dumps(timed))
    print(f"report: {out}")


if __name__ == "__main__":
    main()
