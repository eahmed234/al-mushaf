"""Listed entries the engine does not read (2026-12-02; the third time a placed entry was never read: naql's وسل, the imālah named
words, Abū Jaʿfar's ḥadhf and single_hamza).

    python3 -m checks.usul_listed [--table hadhf_damm …] [--out build/usul_listed]

For every listed entry of data/usul with places (`usul_tables.listed_at`, the slots the engine looks them up by), every place and
every rāwī the entry names there (with a wajh), the word is read through the API (in waṣl, and at a stop on the word for the waqf
tables) and sorted:

- `applied`: a rule of the entry's table is on the word and its wujūh are the entry's (or among them);
- `other`: a rule of the table is there with other wujūh (a case or another entry won); an imālah entry where waṣl has only the
  alif-before-a-sākin case (imala_wasl_sakin, wafi 155: the alif dropped) is read at a stop on the word instead;
- `not_read`: no rule of the table is on the word: no detector found the place, so the entry is never looked up;
- `misanchored`: the engine's own place filter leaves the slot out on purpose (the quote's neighbour word, a stray anchor);
  stored, never read (hygiene, no reading);
- `waqf_forms`: Ḥamzah's and Hishām's stop forms (mushaf_data.waqf) are taken there, labelled in their own words;
- `context`: a word of a quoted phrase whose run has the rule on another word;
- `no_category`: no engine category reads the table at all (imala_ha_tanith, waqf_rasm, nun_sakina …: Next steps 4, known gaps).

An entry whose every wajh for the rāwī is his reading anyway is still `not_read` when no rule carries it: the report says so
(`same_as_case`), since a later change of the case would not reach the place. Writes <out>.md (per table, then every entry that is
not applied everywhere) and <out>.json. Exit status 1 when an entry is not applied at a place and not `same_as_case`.

Pinned to the old engine (stage 4, 2026-12-10): a waqf table's place is read stopped on an inner word (StopAt overrides the
old engine's own `_context`), and the model's facade has no public call for a stop inside an āyah (`span.parse_ref` takes
āyāt, not words); the categories it expects are read from mushaf_data/usul.py's detectors (`engine_tables`). STATUS.md,
stage 5.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# tables whose rules act at a stop on the word (read there too)
WAQF_TABLES = {"hamz_waqf", "waqf_rasm", "rawm_ishmam", "imala_ha_tanith", "madd_arid", "ha_mim_jam"}  # ha_mim_jam: its waqf case

# per table, the wujūh that leave Ḥafṣ's text as it is (an entry giving only these needs no rule to be read right)
NOCHANGE = {"ha_mim_jam": {"kasr_ha", "sukun_mim"}, "hadhf_damm": {"tahqiq"}, "hamz_mufrad": {"tahqiq"}, "hamz_waqf": {"tahqiq"},
            "hamzatayn": {"tahqiq", "single_hamza"}, "hamzatayn_kalimatayn_mukhtalif": {"tahqiq"},
            "hamzatayn_kalimatayn_muttafiq": {"tahqiq"}, "ibdal_sakin": {"tahqiq"}, "idgham_kabir": {"izhar"},
            "idgham_saghir": {"izhar"}, "imala": {"fath"}, "imala_ha_tanith": {"fath"}, "naql": {"none"}, "nun_sakina": {"izhar"},
            "silah_ha": {"none"}, "taghliz_lam": {"tarqiq"}, "tarqiq_ra": {"tafkhim"}, "ya_idafa": {"sukun"}, "ya_zaida": {"dropped"},
            "waqf_rasm": {"follow_rasm"}, "badal": {"qasr"}, "iltiqa_sakinayn": {"kasr"}, "sakt_al": {"none"},
            "sakt_mafsul": {"none"}}

_M = None
_S = None


def _init() -> None:
    global _M, _S
    from mushaf_data.api import Mushaf

    class StopAt(Mushaf):
        """The engine reading the āyah up to `at` and stopping there (a waqf rule on an inner word)."""
        at: str | None = None

        def _context(self, rawi, ref, stop, choice=None):
            sl, ws, st, sub = super()._context(rawi, ref, True, choice)
            if self.at in sl:
                i = sl.index(self.at)
                sl, ws, st = sl[:i + 1], ws[:i + 1], self.at
            return sl, ws, st, sub
    _M, _S = Mushaf(), StopAt()


def _entries(tables: list[str] | None) -> list[dict]:
    from mushaf_data import usul_tables as ut
    from mushaf_data.ruwat import RUWAT
    from mushaf_data.spine import projection
    out = []
    for slot, es in ut.listed_at().items():
        for e in es:
            if tables and e["table"] not in tables:
                continue
            for r, ws in (e["ruwat"] or {}).items():
                ws = [w for w in (ws or []) if w]
                if r in RUWAT and ws and slot in projection(r):
                    out.append({"table": e["table"], "case": e["case"], "words": "،".join(map(str, e["words"] or [])),
                                "cite": e["cite"], "slot": slot, "rawi": r, "wujuh": ws})
    return out


_READ: dict = {}


def _read(m, rawi: str, slot: str):
    """The word in waṣl (the āyah read with no stop at its end: a stop hides waṣl rules on its last word), or at a stop on it
    (StopAt). An āyah's reading is kept for the entries after it at the same āyah (it is only looked at)."""
    su, ay = slot.split(":")[:2]
    k = (id(m), getattr(m, "at", None), rawi, su, ay)
    if k not in _READ:
        if len(_READ) > 4096:
            _READ.clear()
        _READ[k] = m.read(rawi, f"{su}:{ay}", stop=False)
    return next((w for w in _READ[k] if w.slot == slot), None)


_CAT_TABLE: dict | None = None


def cat_table(cat: str) -> str | None:
    """The data/usul table an engine category reads (usul_tables.where, LISTED_ONLY)."""
    global _CAT_TABLE
    if _CAT_TABLE is None:
        from mushaf_data import usul_tables as ut
        _CAT_TABLE = {c: t for c, (t, _) in ut.where().items()} | dict(ut.LISTED_ONLY)
    return _CAT_TABLE.get(cat)


def engine_tables() -> set[str]:
    """Tables an engine category with a detector reads (a category in usul.WUJUH that no detector emits, tarqiq_ra and
    taghliz_lam, reads nothing)."""
    import re as _re
    from mushaf_data.usul import WUJUH
    src = (ROOT / "mushaf_data" / "usul.py").read_text(encoding="utf-8")
    emitted = set(_re.findall(r'Occ\("([a-z_0-9]+)"', src)) | {c for c in WUJUH if c.startswith(("ya_idafa_", "iltiqa_", "hamzatayn_kal_"))}
    cat_table("")
    from mushaf_data import usul_tables as ut
    listed_cats = {"silah_ha_listed", "hamz_mufrad_listed", "ya_zaida_listed", "imala_listed", "hamzatayn_listed", "idgham_saghir_word",
                   "hadhf_damm", "badal", "naql_listed"}
    return {t for c, t in _CAT_TABLE.items() if c in WUJUH and (c in emitted or c in listed_cats)}


def filtered(table: str, slot: str) -> bool | None:
    """For a table whose listed places the engine filters (usul_tables: the yāʾ word of a phrase, a word with a hamzah …): True if
    the slot passes the filter, False if the engine rejects it on purpose (a neighbour the quote names, a misanchor), None for a
    table with no filter."""
    from mushaf_data import usul_tables as ut
    f = {"ya_idafa": lambda: set(ut._ya_places()), "ya_zaida": ut._ya_zaida_places, "hamz_mufrad": ut._hamz_mufrad_places,
         "hadhf_damm": ut._hadhf_damm_places, "badal": ut._badal_listed_places, "hamzatayn": ut._hamzatayn_listed_places,
         "idgham_saghir": ut._saghir_word_places, "silah_ha": ut._silah_listed_places}.get(table)
    return None if f is None else slot in f()


def classify(rules, table: str, wujuh: list[str], waqf: str | None = None) -> tuple[str, list]:
    """(kind, the table's rules on the word as `cat:[wujuh]`) for one entry, place and rāwī. The waqf forms of Ḥamzah's ruwāt
    and Hishām (`Word.waqf`, mushaf_data.waqf) are hamz_waqf's: a form taken there is the entry read."""
    if table == "hamz_waqf" and waqf:
        return ("applied" if waqf in wujuh or not set(wujuh) - {"tahqiq"} else "other"), [f"waqf:{waqf}"]
    mine = [r for r in rules if (r.table or cat_table(r.cat)) == table]
    got = [f"{r.cat}:{list(r.wujuh)}" for r in mine]
    if any(set(r.wujuh) and set(r.wujuh) <= set(wujuh) for r in mine):
        return "applied", got
    return ("other" if mine else "not_read"), got


def _job(items: list[dict]) -> list[dict]:
    out = []
    tabs = engine_tables()
    for x in items:
        if x["table"] not in tabs:  # no engine category reads this table (Next steps 4: not yet in the engine)
            out.append({**x, "kind": "no_category", "rules": [], "same_as_case": False, "text": None})
            continue
        if x["table"] == "idgham_saghir" and not filtered("idgham_saghir", x["slot"]):
            # the idghām ṣaghīr across two words has no detector (Next steps 4); only the named words inside a word are read
            out.append({**x, "kind": "no_category", "rules": [], "same_as_case": False, "text": None})
            continue
        w = _read(_M, x["rawi"], x["slot"])
        kind, got = classify(w.rules if w else [], x["table"], x["wujuh"])
        if kind == "other" and got and all(g.split(":")[0] in ("imala_wasl_sakin", "imala_wasl_sakin_ra") for g in got):
            # the alif before a sākin in waṣl is dropped for everyone (wafi 155): the entry is its stop's, read there
            _S.at = x["slot"]
            ws = _read(_S, x["rawi"], x["slot"])
            k2, g2 = classify(ws.rules if ws else [], x["table"], x["wujuh"])
            if k2 == "applied":
                kind, got = k2, g2
        if kind != "applied" and x["table"] in WAQF_TABLES:
            _S.at = x["slot"]
            ws = _read(_S, x["rawi"], x["slot"])
            k2, g2 = classify(ws.rules if ws else [], x["table"], x["wujuh"], ws.waqf if ws else None)
            if k2 == "applied" or (k2 == "other" and kind == "not_read"):
                kind, got = k2, g2
        if kind == "not_read" and filtered(x["table"], x["slot"]) is False:
            kind = "misanchored"  # the engine's own place filter leaves this slot out (a quote's neighbour word, a stray anchor)
        if kind == "other" and x["table"] == "hamz_waqf" and got and got[0].startswith("waqf:"):
            kind = "waqf_forms"  # Ḥamzah's and Hishām's stop forms (mushaf_data.waqf), labelled in their own words, not the table's
        # the entry gives Ḥafṣ's own text there (no rule needed to show it)
        same = kind != "applied" and not got and set(x["wujuh"]) <= NOCHANGE.get(x["table"], set()) | {"as_hafs"}
        out.append({**x, "kind": kind, "rules": got, "same_as_case": same, "text": w.text if w else None})
    return out


def runs(rows: list[dict]) -> None:
    """An entry that quotes several words anchors each of them (ما كنا نبغ: ما، كنا، نبغ); a run of adjacent anchored words is
    one place. Where the rule reaches one word of the run for the rāwī, the run's other words are context (`context`)."""
    from mushaf_data.spine import words
    order = {s: i for i, s in enumerate(words())}
    g = defaultdict(list)
    for x in rows:
        g[(x["table"], x["case"], x["words"], x["rawi"])].append(x)
    for xs in g.values():
        xs.sort(key=lambda x: order.get(x["slot"].rstrip("abcdefgh"), 0))
        run: list[dict] = []
        for x in xs + [None]:
            if x is not None and run and order.get(x["slot"].rstrip("abcdefgh"), -9) == order.get(run[-1]["slot"].rstrip("abcdefgh"), -99) + 1:
                run.append(x)
                continue
            if len(run) > 1 and any(y["kind"] in ("applied", "other") for y in run):
                for y in run:
                    if y["kind"] == "not_read":
                        y["kind"] = "context"
            run = [x] if x is not None else []


def sweep(tables: list[str] | None = None, jobs: int | None = None) -> list[dict]:
    items = _entries(tables)
    by = defaultdict(list)
    for x in items:
        by[x["rawi"]].append(x)
    chunks = [v[i:i + 200] for v in by.values() for i in range(0, len(v), 200)]
    jobs = jobs or os.cpu_count() or 1
    if jobs > 1 and len(chunks) > 1:
        with ProcessPoolExecutor(min(jobs, len(chunks)), initializer=_init) as ex:
            rows = [y for ys in ex.map(_job, chunks) for y in ys]
    else:
        _init()
        rows = [y for c in chunks for y in _job(c)]
    runs(rows)
    return rows


def entry_rows(rows: list[dict]) -> list[dict]:
    """One line per entry: places, (place, rāwī) pairs by kind."""
    g = defaultdict(list)
    for x in rows:
        g[(x["table"], x["case"], x["words"])].append(x)
    out = []
    for (t, c, w), xs in g.items():
        k = Counter(x["kind"] for x in xs)
        out.append({"table": t, "case": c, "words": w, "cite": xs[0]["cite"], "places": len({x["slot"] for x in xs}),
                    "pairs": len(xs), "applied": k["applied"], "other": k["other"], "not_read": k["not_read"],
                    "no_category": k["no_category"],
                    "same_as_case": sum(1 for x in xs if x["same_as_case"]),
                    "open": sum(1 for x in xs if x["kind"] not in ("applied", "no_category", "context", "misanchored", "waqf_forms") and not x["same_as_case"]),
                    "context": k["context"], "misanchored": k["misanchored"], "waqf_forms": k["waqf_forms"],
                    "examples": [f"{x['rawi']} {x['slot']} {x['kind']} {x['rules'] or ''}" for x in xs if x["kind"] != "applied"][:4]})
    return sorted(out, key=lambda e: (-e["open"], e["table"], str(e["case"])))


def report(rows: list[dict], secs: float) -> str:
    es = entry_rows(rows)
    by_t = defaultdict(Counter)
    for e in es:
        by_t[e["table"]].update({"entries": 1, "places": e["places"], "pairs": e["pairs"], "applied": e["applied"], "other": e["other"],
                                 "not_read": e["not_read"], "no_category": e["no_category"], "same_as_case": e["same_as_case"],
                                 "misanchored": e["misanchored"], "waqf_forms": e["waqf_forms"],
                                 "open": e["open"],
                                 "entries_open": int(e["open"] > 0)})
    L = [f"# Listed entries the engine reads (checks.usul_listed, {secs:.0f} s)", "",
         "Per data/usul table: listed entries with places, (place, rāwī) pairs, and how the engine reads them. `open`: not applied "
         "and not the rāwī's reading anyway.", "",
         "| table | entries | places | pairs | applied | waqf forms | other wujūh | not read | same as case | misanchored | no category | open pairs | open entries |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    tot = Counter()
    for t, c in sorted(by_t.items()):
        tot.update(c)
        L.append(f"| {t} | {c['entries']} | {c['places']} | {c['pairs']} | {c['applied']} | {c['waqf_forms']} | {c['other']} | {c['not_read']} | "
                 f"{c['same_as_case']} | {c['misanchored']} | {c['no_category']} | {c['open']} | {c['entries_open']} |")
    L.append(f"| **all** | {tot['entries']} | {tot['places']} | {tot['pairs']} | {tot['applied']} | {tot['waqf_forms']} | {tot['other']} | "
             f"{tot['not_read']} | {tot['same_as_case']} | {tot['misanchored']} | {tot['no_category']} | {tot['open']} | {tot['entries_open']} |")
    L += ["", "## Entries not applied everywhere (open first)", ""]
    for e in es:
        if e["open"]:
            L.append(f"- **{e['table']}** «{e['words']}» ({e['case']}; {', '.join(map(str, e['cite']))}): places {e['places']}, pairs "
                     f"{e['pairs']}: applied {e['applied']}, other {e['other']}, not read {e['not_read']} (same as case "
                     f"{e['same_as_case']}), **open {e['open']}** — " + "; ".join(e["examples"]))
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--table", nargs="+", default=None)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--out", default="build/usul_listed")
    a = ap.parse_args()
    t0 = time.time()
    rows = sweep(a.table, a.jobs)
    md = report(rows, time.time() - t0)
    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".md").write_text(md, encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    print("\n".join(md.split("\n")[4:40]))
    print(f"report: {out.with_suffix('.md')}")
    sys.exit(1 if any(x["kind"] not in ("applied", "no_category", "context", "misanchored", "waqf_forms") and not x["same_as_case"] for x in rows) else 0)


if __name__ == "__main__":
    main()
