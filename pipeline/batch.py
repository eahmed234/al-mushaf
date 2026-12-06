"""One farsh batch, after the Sonnet readers' rows exist (2026-12-02): every mechanical step of the books' route in one
command, timed, with one report of what needs a reader's or Eisa's judgement.

    python3 -m pipeline.batch --surah 10 11                 # before the writers: validate, combine, gate, text fill
    python3 -m pipeline.batch --surah 10 11 --after         # after the writers: text check and build, the checks

Pages: the sūrahs' farsh chapters in `pipeline.farsh_class.CHAPTERS` (add the batch's sūrahs there first, as each batch
did), or `--wafi A-B --idah C-D`. The readers and writers stay Sonnet subagents the session starts (prompts
`pipeline/prompt_farsh.md`, `pipeline/prompt_farsh_text.md`); this command says exactly which pages lack rows (and stops)
and which cases need a writer (work/farsh_text/batch_NN.md, one writer call each).

Before the writers (default):
  1. validate    the readers' rows of the batch pages (`farsh_books.validate`): rejected rows, by page
  2. combine     data/farsh_books/SSS.yaml for each sūrah (`farsh_books.combine`, written as `farsh_books` writes it)
  3. gate        `pipeline.gate` (combine's lines, coverage, al-Futūḥ's places the table lacks, KFGQPC, pending rows)
  4. text        `farsh_text pack` of every built sūrah (written cases carried by signature) and `farsh_text fill`
  then (without --no-guards) stale: `farsh_books.stale` on the other built sūrahs (their files as combine makes them)
After the writers (`--after`):
  5. text check  `farsh_text validate` (any problem stops here) and `farsh_text build`
  6. checks      `pipeline.coverage` on the batch pages, `checks.futuh.footnote_pilot` on the batch, then al-Budūr (required,
                 Eisa 2026-12-02): `checks.budur_lookup` writes a packet of the pilot's differing places and the places only the
                 books state; a Sonnet reader (pipeline/prompt_budur.md) writes pipeline/out/budur_verdicts/<label>.json; rerun
                 `--after` to sort them (confirmed / to Eisa / to the auditor); `checks.api` on the batch and on 1-6
  7. guards     the uṣūl guards (`pipeline.usul_guard`, Eisa 2026-12-02), run after both halves: (1) every word of the frozen
                 sūrahs (`--frozen`, default 1 to the batch's first sūrah less one) for all twenty against the base revision
                 (`--base`, default HEAD), each change with the file that caused it; (2) every changed entry of data/usul; (3, after
                 the writers) the batch's farsh texts against the engine's uṣūl (restates / contradicts / double). The KFGQPC
                 check's small wāw / yāʾ (guard 4) is in `checks.api`'s own line.
  8. freeze    the uṣūl freeze (`pipeline.usul_freeze`, Eisa 2026-12-02), both halves: the batch refuses to start when a
                 frozen file (data/usul, the engine, the table builders: `usul_freeze.FROZEN`) differs from `--base`, and
                 stops at the end (exit 3, the report's "uṣūl freeze" section) when guard 1 finds a changed word of the
                 frozen sūrahs, or `checks.usul_debt` an open uṣūl-only row of the batch's sūrahs (after the writers also an
                 unread one, an open guard-3 finding, or an open checks.api row of the batch) that data/usul_problems.yaml does
                 not document. `--thaw "reason"`
                 is the only way past: for the orchestrator's audited fixes, printed loudly, recorded in the report.
Report: build/batch_SSS.md and .json (stage wall times, counts, the short lists); `--after` adds to the same report.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from mushaf_data.paths import DATA

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"


def _range(s: str) -> list[int]:
    if not s:
        return []
    a, _, b = s.partition("-")
    return list(range(int(a), int(b or a) + 1))


class Timer:
    def __init__(self, rep: dict):
        self.rep = rep

    def __call__(self, name: str):
        rep = self.rep

        class T:
            def __enter__(self):
                self.t = time.time()
                print(f"[{name}] …", flush=True)

            def __exit__(self, *a):
                rep.setdefault("timed", {})[name] = round(time.time() - self.t, 1)
                print(f"[{name}] {rep['timed'][name]} s", flush=True)
        return T()


def missing_pages(wafi: list[int], idah: list[int]) -> dict[str, list[int]]:
    from .farsh_books import OUT
    return {b: [p for p in ps if not (OUT / b / f"p{p:03d}.json").exists()] for b, ps in (("wafi", wafi), ("idah", idah))}


def before(suras: list[int], wafi: list[int], idah: list[int], rep: dict) -> None:
    from . import farsh_books, farsh_text, gate
    from .farsh_books import OUT, combine, validate
    timer = Timer(rep)
    miss = missing_pages(wafi, idah)
    rep["readers_needed"] = {b: ps for b, ps in miss.items() if ps}
    if rep["readers_needed"]:
        print("Readers needed first (pipeline/prompt_farsh.md, one Sonnet reader per 7-9 pages):",
              "; ".join(f"{b} pages {', '.join(map(str, ps))}" for b, ps in rep["readers_needed"].items()))
        return
    with timer("validate"):
        bad = {}
        for b, ps in (("wafi", wafi), ("idah", idah)):
            v = validate(OUT / b)
            bad[b] = {p: len(rs) for p, rs in v.items() if p in ps and rs}
        rep["validate"] = {"rejected_rows": bad}
    with timer("combine"):
        out = {}
        for s in suras:
            places, problems = combine(s)
            (DATA / "farsh_books" / f"{s:03d}.yaml").write_text(farsh_books.text(s, places), encoding="utf-8")
            out[s] = {"places": len(places), "problems": len(problems)}
        rep["combine"] = out
    timed: dict = {}
    with timer("gate"):
        g = gate.run(suras, wafi, idah, None, timed)
        rep["gate"] = {"counts": g["counts"], "timed": timed}
        (BUILD / f"gate_{'-'.join(map(str, suras))}.md").write_text(gate.report(g), encoding="utf-8")
        rep["judge"] = {"combine": g["combine"]["judge"], "footnotes_short": g["footnotes"]["short"],
                        "coverage": g["coverage"], "kfgqpc": g["kfgqpc"]}
    with timer("text"):
        farsh_text.pack(farsh_books.built())
        f = farsh_text.fill()
        rep["text"] = {k: v for k, v in f.items() if k != "left"}
        rep["writers_needed"] = {"cases": sorted(f["left"]), "batches": sorted(p.name for p in farsh_text.WORK.glob("batch_*.md")),
                                 "why": f["left"]}
    print(f"Writers needed for {len(f['left'])} cases in {f['batches']} batches: "
          + ", ".join(rep["writers_needed"]["batches"]) + " (pipeline/work/farsh_text/; prompt pipeline/prompt_farsh_text.md)")


def _run(args: list[str]) -> str:
    r = subprocess.run([sys.executable, "-m", *args], cwd=ROOT, capture_output=True, text=True)
    return r.stdout + (r.stderr if r.returncode else "")


def after(suras: list[int], wafi: list[int], idah: list[int], rep: dict) -> None:
    from . import farsh_text
    timer = Timer(rep)
    with timer("text check"):
        v = farsh_text.validate()
        rep["text_check"] = {"cases": v["cases"], "written": v["done"], "problems": v["bad"], "null_text": v["null_text"],
                             "features": v["features"], "wanted": v["wanted"]}
        if v["bad"] or v["done"] < v["cases"]:
            print(f"Stopped: {v['cases'] - v['done']} cases unwritten, {len(v['bad'])} with problems: {list(v['bad'])[:20]}")
            return
        rep["text_build"] = farsh_text.build()
    s = [str(x) for x in suras]
    with timer("coverage"):
        out = []
        for b, ps in (("wafi", wafi), ("idah", idah)):
            if ps:
                out.append(_run(["pipeline.coverage", "--book", b, "--pages", f"{ps[0]}-{ps[-1]}",
                                 "--out", str(BUILD / f"coverage_{b}_{ps[0]}-{ps[-1]}.md")]).splitlines()[0])
        rep["coverage"] = out
    with timer("pilot"):
        rep["pilot"] = _run(["checks.futuh.footnote_pilot", "--surah", *s]).splitlines()[:2]
    with timer("budur"):
        budur(suras, rep)
    with timer("kfgqpc batch"):
        rep["kfgqpc_batch"] = [x for x in _run(["checks.api", "--surah", *s]).splitlines() if x.startswith(("total", "of the", "small"))]
    fz = rep.get("frozen") or []
    if fz:
        with timer("kfgqpc frozen"):
            rep["kfgqpc_frozen"] = [x for x in _run(["checks.api", "--surah", *map(str, fz)]).splitlines()
                                    if x.startswith(("total", "of the", "small"))]


def budur(suras: list[int], rep: dict) -> None:
    """al-Budūr as the third reading (Eisa, 2026-12-02; required): the pilot's differing places and the places only the books
    state, the tool's candidate sentences in a packet for a Sonnet reader (pipeline/prompt_budur.md), its verdicts
    (pipeline/out/budur_verdicts/<label>.json) checked and sorted: confirmed (settled without Eisa), to Eisa (al-Budūr sides
    with the footnote against the books: the three pages), to the auditor (something else, or not found). No reading changes
    on its strength."""
    from checks import budur_lookup as bl
    label = "-".join(map(str, suras))
    if not (bl.WORK / f"{label}.json").exists():
        rep["budur_packet"] = bl.packet(suras, label)
    srt = bl.sort_verdicts(label)
    c = srt["check"]
    if c.get("missing") or c.get("missing_places") or c.get("bad"):
        rep["budur_needed"] = {"packet": str(bl.WORK / f"{label}.md"), "places": c["places"],
                               "verdicts": str(bl.VERDICTS / f"{label}.json"), "check": c}
        print(f"A Sonnet reader is needed for al-Budūr's verdicts: {c['places']} places in {bl.WORK / f'{label}.md'} "
              f"(prompt pipeline/prompt_budur.md) → {bl.VERDICTS / f'{label}.json'}; then rerun --after")
        return
    rep.pop("budur_needed", None)
    rep["budur"] = {k: srt[k] for k in ("confirmed", "to_eisa", "usul", "to_auditor", "no_difference")}
    rep["budur_counts"] = {k: len(srt[k]) for k in ("confirmed", "to_eisa", "usul", "to_auditor", "no_difference")}


def freeze(suras: list[int], base: str, rep: dict, after: bool, thaw: str | None) -> None:
    """The uṣūl freeze's end-of-half verdict (pipeline.usul_freeze): the frozen files again, guard 1's changed words,
    checks.usul_debt on the batch's sūrahs, guard 3's open findings, each set against data/usul_problems.yaml."""
    from checks.usul_debt import split
    from . import usul_freeze as uf
    from .usul_problems import load, validate
    timer = Timer(rep)
    with timer("freeze debt"):
        rows = uf.debt_rows(suras)
        sp = split(rows)
        rep["usul_debt"] = {k: len(v) for k, v in sp.items()}
    probs = load()
    bad = validate(probs)
    api = None
    if after:
        with timer("freeze kfgqpc"):
            api = uf.api_rows(suras)
            rep["freeze_api_open"] = len(api)
    v = uf.verdict(frozen_changed=uf.changed(base), frozen_words=rep.get("guard_frozen_words"), debt=sp,
                   farsh=rep.get("guard_farsh"), after=after, problems=probs, api=api)
    if bad:
        v["stop"].append(f"data/usul_problems.yaml is not well formed: {'; '.join(bad[:5])}")
    if "guard_frozen" not in rep:
        v["complete"] = False
    v["problems_met"] = sorted({r["problem"] for r in v["documented"]})
    rep["freeze"] = {**v, "thaw": thaw, "base": base}


def guards(suras: list[int], frozen_suras: list[int], base: str, rep: dict, farsh: bool) -> None:
    """The uṣūl guards (pipeline.usul_guard): what changed in the frozen sūrahs and in data/usul, and (after the writers) the
    batch's farsh texts against the engine's uṣūl."""
    from . import usul_guard as ug
    timer = Timer(rep)
    if frozen_suras:
        with timer("guard frozen"):
            fr = ug.frozen(frozen_suras, base)
            rep["guard_frozen"] = {k: fr[k] for k in ("base", "base_tree", "surahs", "pairs", "hashes_differ", "changed_files", "counts")}
            rep["guard_frozen_words"] = fr["words"]
    with timer("guard usul"):
        rep["guard_usul"] = ug.usul_diff(base)
    if farsh:
        with timer("guard farsh"):
            fu = ug.farsh_vs_usul(suras)
            rep["guard_farsh"] = fu
    (BUILD / f"guards_{'-'.join(map(str, suras))}.md").write_text(
        ug.report({**rep["guard_frozen"], "words": rep.get("guard_frozen_words", [])} if "guard_frozen" in rep else None,
                  rep.get("guard_usul"), rep.get("guard_farsh")), encoding="utf-8")


def report(rep: dict) -> str:
    L = [f"# Farsh batch, sūrahs {', '.join(map(str, rep['surahs']))}", "",
         "`python3 -m pipeline.batch`. Wall time per stage (seconds) and what needs judgement.", "",
         "| stage | seconds |", "|---|---|"] + [f"| {k} | {v} |" for k, v in rep.get("timed", {}).items()] + [""]
    if rep.get("readers_needed"):
        L += ["## Readers needed", ""] + [f"- {b}: pages {', '.join(map(str, ps))}" for b, ps in rep["readers_needed"].items()] + [""]
    for k in ("validate", "combine", "gate", "text"):
        if k in rep:
            L += [f"## {k}", "", "```", json.dumps(rep[k], ensure_ascii=False, indent=1), "```", ""]
    if "judge" in rep:
        j = rep["judge"]
        L += ["## For judgement (before the writers)", "", f"### combine's lines ({len(j['combine'])})", ""]
        L += [f"- {json.dumps(p, ensure_ascii=False)}" for p in j["combine"]]
        L += ["", f"### possible lost farsh: places only al-Futūḥ states ({len(j['footnotes_short'])})", ""]
        L += [f"- **{x['slot']}** {x['hafs']}: {'; '.join(x['why'])}" for x in j["footnotes_short"]]
        L += ["", "### coverage and KFGQPC: see the gate's report (build/gate_*.md)", ""]
    if "stale" in rep:
        L += [f"## Stale farsh tables ({len(rep['stale'])})", "",
              "Built sūrahs outside the batch whose file today's rows, fixes and builder no longer make (a change this batch made"
              " reaches them): read the difference (`python3 -m pipeline.farsh_books combine N`, then `git diff`) and keep the"
              " rebuild or fix the cause.", "", ", ".join(map(str, rep["stale"])) or "none", ""]
    if "writers_needed" in rep:
        w = rep["writers_needed"]
        L += [f"## Writers needed: {len(w['cases'])} cases, {len(w['batches'])} batches", "", ", ".join(w["batches"]), ""]
        L += [f"- {k}: {why}" for k, why in sorted(w["why"].items())]
        L.append("")
    if "budur_needed" in rep:
        L += ["## al-Budūr: a reader is needed", "", "```", json.dumps(rep["budur_needed"], ensure_ascii=False, indent=1), "```", ""]
    if "budur" in rep:
        b = rep["budur"]
        L += [f"## al-Budūr's verdicts: confirmed {len(b['confirmed'])}, to Eisa {len(b['to_eisa'])}, uṣūl {len(b['usul'])}, "
              f"to the auditor {len(b['to_auditor'])}, no difference {len(b['no_difference'])}", ""]
        L += ["### no difference at this place (not sent to the reader)", "", ", ".join(f"{x['slot']} {x['hafs']}" for x in b["no_difference"]), ""]
        for k, title in (("to_eisa", "al-Budūr sides with the footnote against the books (to Eisa: the three pages)"),
                         ("usul", "al-Futūḥ differs from the books on uṣūl only (not farsh)"),
                         ("to_auditor", "al-Budūr says something else, or nothing found (to the auditor)"),
                         ("confirmed", "confirmed by al-Budūr (settled without Eisa)")):
            L += [f"### {title}", ""]
            L += [f"- **{x['slot']}** {x['hafs']} ({x['kind']}, {x['verdict']}): {x['budur'] or 'no sentence'}; books {', '.join(x['books'])}"
                  + (f"; al-Futūḥ {', '.join(x['footnote'])}" if x["footnote"] else "") + (f" — {x['note']}" if x["note"] else "")
                  for x in b[k]]
            L.append("")
    for k in ("text_check", "text_build", "coverage", "pilot", "kfgqpc_batch", "kfgqpc_frozen"):
        if k in rep:
            L += [f"## {k}", "", "```", json.dumps(rep[k], ensure_ascii=False, indent=1), "```", ""]
    if "freeze" in rep:
        from .usul_freeze import report as freport
        from .usul_problems import load, section
        L += ["## The uṣūl freeze (pipeline.usul_freeze)", "", freport(rep["freeze"], rep["freeze"].get("thaw")),
              "checks.usul_debt on the batch's sūrahs: " + ", ".join(f"{k} {v}" for k, v in rep.get("usul_debt", {}).items()), "",
              section(load(), set(rep["freeze"].get("problems_met") or [])), section(load())]
    if any(k in rep for k in ("guard_frozen", "guard_usul", "guard_farsh")):
        from .usul_guard import report as greport
        fr = rep.get("guard_frozen")
        L += ["## The uṣūl guards (pipeline.usul_guard)", "",
              greport({**fr, "words": rep.get("guard_frozen_words", [])} if fr else None, rep.get("guard_usul"), rep.get("guard_farsh"))]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", type=int, nargs="+", required=True)
    ap.add_argument("--wafi", default="")
    ap.add_argument("--idah", default="")
    ap.add_argument("--after", action="store_true", help="the writers are done: text check, build, the checks")
    ap.add_argument("--frozen", default="", help="sūrahs whose every word must not change (default: 1 to the batch's first less one)")
    ap.add_argument("--base", default="HEAD", help="the git revision the frozen sūrahs and data/usul are compared with")
    ap.add_argument("--no-guards", action="store_true", help="skip guards 1-3 (a quick rerun while fixing rows; the frozen files "
                    "and checks.usul_debt still run, and the run is marked incomplete)")
    ap.add_argument("--thaw", default=None, metavar="REASON", help="let the run past the uṣūl freeze (the orchestrator's audited "
                    "fixes only): printed loudly and recorded in the report")
    a = ap.parse_args()
    from . import usul_freeze as uf
    if a.thaw is not None and not a.thaw.strip():
        sys.exit("--thaw needs a reason")
    ch = uf.changed(a.base)
    if a.thaw:
        print(uf.thaw_message(a.thaw, ch), flush=True)
    elif ch:
        print(uf.refuse_message(ch, a.base), file=sys.stderr)
        sys.exit(2)
    from .gate import chapter_pages
    cw, ci = chapter_pages(a.surah)
    wafi, idah = _range(a.wafi) or cw, _range(a.idah) or ci
    if not wafi and not idah:
        sys.exit("no pages: add the sūrahs to pipeline/farsh_class.CHAPTERS or give --wafi / --idah")
    label = "-".join(map(str, a.surah))
    js = BUILD / f"batch_{label}.json"
    BUILD.mkdir(exist_ok=True)
    rep = json.loads(js.read_text(encoding="utf-8")) if a.after and js.exists() else {}
    frozen = _range(a.frozen) if a.frozen else list(range(1, min(a.surah)))
    rep.update({"surahs": a.surah, "wafi": [wafi[0], wafi[-1]] if wafi else [], "idah": [idah[0], idah[-1]] if idah else [],
                "frozen": frozen, "base": a.base})
    (after if a.after else before)(a.surah, wafi, idah, rep)
    for k in ("guard_frozen", "guard_frozen_words", "guard_usul", "guard_farsh", "freeze", "usul_debt"):
        rep.pop(k, None)  # this half's guards and verdict only (the first half's are not carried into --after)
    ran = not rep.get("readers_needed") and not (a.after and "text_build" not in rep)
    if ran and not a.no_guards:
        guards(a.surah, frozen, a.base, rep, farsh=a.after)
    if ran and not a.no_guards and not a.after:
        from .farsh_books import built, stale
        with Timer(rep)("stale"):  # the other built sūrahs: does today's combine still make their files?
            rep["stale"] = stale([s for s in built() if s not in a.surah])
    if ran:
        freeze(a.surah, a.base, rep, a.after, a.thaw)
    js.write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (BUILD / f"batch_{label}.md").write_text(report(rep), encoding="utf-8")
    print(f"report: {BUILD / f'batch_{label}.md'}")
    stop = (rep.get("freeze") or {}).get("stop")
    if stop and a.thaw:
        print(uf.thaw_message(a.thaw, ch) + "!!! the freeze would have stopped this run: " + "; ".join(stop), flush=True)
    elif stop:
        print("\nSTOPPED by the uṣūl freeze: " + "; ".join(stop) + f"\nSee the report's section \"The uṣūl freeze\" "
              f"({BUILD / f'batch_{label}.md'}). Fix the farsh, or write each uṣūl problem in data/usul_problems.yaml "
              "(python3 -m pipeline.usul_problems), and rerun. Do not go on to the next step.", file=sys.stderr)
        sys.exit(3)


if __name__ == "__main__":
    main()
