"""Read passages with the run-time model in an interpreter where the old engine cannot be imported (a helper of
tests/test_model_text.py, run as `python3 -m tests.model_no_old_engine RAWI:REF ...`; docs/usul-model.md, "Before the swap,
part 2").

Before anything else it puts a finder on `sys.meta_path` that refuses `mushaf_data` (an ImportError naming the module),
then imports every run-time module of mushaf_model and reads each passage end to end: the base words or the rāwī's farsh
variant, the rules with the statements' values (his first value at every site), the writer with the spine's signs, and
the relation's verdict on the selection read. It prints JSON: {"RAWI:REF": {"text": {slot: text}, "refused": [row ids],
"broken": [row ids], "sites": [[slot, choice key, values]]}, "modules": [...]}, where "broken" is the verdict on the
selection with one implication's tuple replaced by one it does not allow (the relation must refuse it), and "sites" the
sites of the three madd keys that change no text (MADD_KEYS: docs/usul-model.md, "Stage 0, part 1"), each with the
statements' choice key and values there. The test compares the texts and the sites with the old engine's.
"""
from __future__ import annotations

import importlib.abc
import json
import sys

MADD_KEYS = ("madd_arid", "lin_hamz", "madd_lazim_haraka")
RUNTIME = ("base", "base_tags", "decode", "segments", "write", "signs", "variants", "rules", "shape", "hamz", "idgham",
           "imala", "waqf", "statements", "relations", "text", "sources", "patterns")


class NoOldEngine(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == "mushaf_data" or name.startswith("mushaf_data."):
            raise ImportError(f"the old engine is not importable here: {name}")
        return None


def slots_of(ref: str) -> list[str]:
    """A sūrah ("1") or a span of āyāt ("2:1-7"), as the spine's slots."""
    from mushaf_model.sources import words
    sura, _, ayat = ref.partition(":")
    lo, _, hi = ayat.partition("-")
    out = []
    for s in words():
        a, b, _ = s.split(":")
        if a == sura and (not ayat or int(lo) <= int(b) <= int(hi or lo)):
            out.append(s)
    return out


def read(rawi: str, ref: str) -> dict:
    from mushaf_model import relations, signs, variants
    from mushaf_model.base import base
    from mushaf_model.rules import Passage, run
    from mushaf_model.sources import words
    from mushaf_model.statements import Params, count_of
    from mushaf_model.write import write
    slots = slots_of(ref)
    order = list(words())
    k = order.index(slots[-1])
    ctx = order[k + 1:k + 2]   # (the word after the stop: the muṣḥaf's waṣl writing reads its first letter)
    ws = []
    for s in slots + ctx:
        vs = [v for v in variants.for_rawi(rawi, s) if rawi not in v.khulf] or variants.for_rawi(rawi, s)
        ws.append(vs[0].segments() if vs else base(s))
    p = Params(rawi, slots + ctx, {}, words=ws)
    run(Passage(ws, {len(slots) - 1}, count_of(rawi)), p)
    sg = signs.spine()
    text = {s: write(w, sg.get(s)) for s, w in zip(slots, ws)}
    selection = {}   # choice key → the value read at its first site
    at = {s: i for i, s in enumerate(slots + ctx)}
    sites = []
    for slot, key, value, _ in p.asked:
        if key != "waqf":
            a = p.answer(key, at[slot])
            selection.setdefault(a.key, value)
            if key in MADD_KEYS and slot in slots and [slot, a.key, a.values] not in sites:
                sites.append([slot, a.key, a.values])
    R = relations.load()
    refused = [x.row for x in R.check(rawi, selection)]
    broken = []
    imps, _ = R.rows(rawi)
    for row in imps:
        keys = [pos.get("key") for pos in row["over"]]
        if None in keys:
            continue
        doms = [sorted({t[j] for t in row["allowed"]}) for j in range(len(keys))]
        bad = next((list(t) for t in _product(doms) if list(t) not in row["allowed"]), None)
        if bad is not None:
            broken = [x.row for x in R.check(rawi, {**selection, **dict(zip(keys, bad))}) if x.row == row["id"]]
            break
    return {"text": text, "refused": refused, "broken": broken, "sites": sites}


def _product(doms):
    import itertools
    return itertools.product(*doms)


def main(argv: list[str]) -> int:
    sys.meta_path.insert(0, NoOldEngine())
    import importlib
    mods = [importlib.import_module(f"mushaf_model.{m}").__name__ for m in RUNTIME]
    out = {"modules": mods}
    for arg in argv:
        rawi, _, ref = arg.partition(":")
        out[arg] = read(rawi, ref)
    out["old_engine_loaded"] = sorted(m for m in sys.modules if m.startswith("mushaf_data"))
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
