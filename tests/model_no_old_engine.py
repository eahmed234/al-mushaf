"""Read passages with the run-time model in an interpreter where the old engine cannot be imported (a helper of
tests/test_model_text.py, run as `python3 -m tests.model_no_old_engine RAWI:REF ...`; docs/history-usul-model.md, "Before the swap,
part 2").

Before anything else it puts a finder on `sys.meta_path` that refuses `mushaf_data` (an ImportError naming the module),
then imports every run-time module of mushaf_model and reads each passage end to end: the passage itself (the rāwī's slots,
the stop and the farsh group read at each farsh word: mushaf_model/span.py, docs/history-usul-model.md "Stage 0, part 2"), the
base words or the rāwī's farsh variant, the rules with the statements' values (his first value at every site), the writer with the spine's signs, and
the relation's verdict on the selection read. It prints JSON: {"RAWI:REF": {"text": {slot: text}, "refused": [row ids],
"broken": [row ids], "sites": [[slot, choice key, values]], "passage": {...}}, "modules": [...]}, where "broken" is the
verdict on the selection with one implication's tuple replaced by one it does not allow (the relation must refuse it),
"sites" the sites of the three madd keys that change no text (MADD_KEYS: docs/history-usul-model.md, "Stage 0, part 1"), each
with the statements' choice key and values there, and "passage" the span's slots, context word, stop, stop word, group
read at each farsh word, `farsh:` keys with their values, and the farsh word's text under each non-default value read on
its own. The test compares the texts, the sites and the passage with the in-process model's.

An argument `RAWI:REF@CHOICE` (CHOICE a JSON object) reads the passage from (rāwī, ref, choice) alone with
mushaf_model/choices.py (docs/history-usul-model.md, "Stage 0, part 3a"): {"choices": Choices.choices() as key → values,
"tied": {...}, "selection": the selection read, "waqf": the stop form, "text": {slot: text} (choices.read), "error":
the ValueError's message where the choice is refused (a value not offered, a stop form the word lacks, taḥrīr), and
"refused_by": the rows of a taḥrīr refusal}.

An argument `+RAWI:REF@CHOICE` (CHOICE optional) reads the passage's per-word rule records (mushaf_model/records.py,
docs/history-usul-model.md "Stage 0, part 3b"): {"words": [each Word as a dict, its rules as dicts], "error": the refusal}.
"""
from __future__ import annotations

import importlib.abc
import json
import sys

MADD_KEYS = ("madd_arid", "lin_hamz", "madd_lazim_haraka")
RUNTIME = ("base", "base_tags", "decode", "segments", "write", "signs", "variants", "rules", "shape", "hamz", "idgham",
           "imala", "waqf", "statements", "relations", "text", "sources", "patterns", "span", "choices", "records",
           "api")


class NoOldEngine(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == "mushaf_data" or name.startswith("mushaf_data."):
            raise ImportError(f"the old engine is not importable here: {name}")
        return None


def _text_of(rawi: str, ref: str, choice: dict) -> tuple[dict, object]:
    """The passage's text with the statements' first values (the reader's selection `choice` over them), and the Params."""
    from mushaf_model import signs
    from mushaf_model.rules import Passage, run
    from mushaf_model.span import read as span
    from mushaf_model.statements import Params, count_of
    from mushaf_model.write import write
    P = span(rawi, ref, None, choice)
    ws = P.words()
    p = Params(rawi, P.all, choice, words=ws)
    run(Passage(ws, P.stops, count_of(rawi)), p)
    sg = signs.spine()
    return {s: write(w, sg.get(s)) for s, w in zip(P.slots, ws)}, p, P


def read(rawi: str, ref: str) -> dict:
    from mushaf_model import relations
    text, p, P = _text_of(rawi, ref, {})
    selection = {}   # choice key → the value read at its first site
    at = {s: i for i, s in enumerate(P.all)}
    sites = []
    for slot, key, value, _ in p.asked:
        if key != "waqf":
            a = p.answer(key, at[slot])
            selection.setdefault(a.key, value)
            if key in MADD_KEYS and slot in P.slots and [slot, a.key, a.values] not in sites:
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
    # the passage itself (mushaf_model/span.py): its slots, stop and farsh keys, and each non-default value of each
    # farsh: key read on its own (the slot's text then)
    farsh = {}
    for k, vs in P.keys.items():
        for v in list(vs)[1:]:
            farsh.setdefault(k, {})[v] = _text_of(rawi, ref, {k: v})[0].get(k[6:])
    passage = {"slots": P.slots, "context": P.context, "stop": P.stop, "stop_word": P.stop_word,
               "chosen": P.chosen, "keys": {k: list(v) for k, v in P.keys.items()}, "farsh": farsh}
    return {"text": text, "refused": refused, "broken": broken, "sites": sites, "passage": passage}


def read_choice(rawi: str, ref: str, choice: dict) -> dict:
    """The passage read from (rāwī, ref, choice) alone (mushaf_model/choices.py)."""
    from mushaf_model import choices as C
    c = C.of(rawi, ref, None, choice)
    out = {"choices": {k: list(v) for k, v in c.choices().items()}, "tied": dict(c.tied), "selection": None,
           "waqf": None, "text": None, "error": None, "refused_by": []}
    try:
        r = c.resolve(choice)
        out["selection"], out["waqf"] = r.selection, r.waqf
        out["text"] = dict(C.read(rawi, ref, choice))
    except ValueError as e:
        out["error"] = str(e)
        out["refused_by"] = sorted({x.row for x in getattr(e, "rows", [])})
    return out


def read_records(rawi: str, ref: str, choice: dict) -> dict:
    """The passage's rule records (mushaf_model/records.py), each Word as a dict."""
    from dataclasses import asdict
    from mushaf_model import records
    try:
        return {"words": [asdict(w) for w in records.read(rawi, ref, choice)], "error": None}
    except ValueError as e:
        return {"words": None, "error": str(e)}


def _product(doms):
    import itertools
    return itertools.product(*doms)


def main(argv: list[str]) -> int:
    sys.meta_path.insert(0, NoOldEngine())
    import importlib
    mods = [importlib.import_module(f"mushaf_model.{m}").__name__ for m in RUNTIME]
    out = {"modules": mods}
    for arg in argv:
        span, _, choice = arg.partition("@")
        rawi, _, ref = span.lstrip("+").partition(":")
        if arg.startswith("+"):
            out[arg] = read_records(rawi, ref, json.loads(choice or "{}"))
        else:
            out[arg] = read_choice(rawi, ref, json.loads(choice)) if choice else read(rawi, ref)
    out["old_engine_loaded"] = sorted(m for m in sys.modules if m.startswith("mushaf_data"))
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
