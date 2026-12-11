"""Validity in a pack built from the model (docs/history-usul-model.md, "Stage 3"): the page's `as_base` and constraint rows, the
catalogue's constraint part and its `relations` field, and the validity vectors, all from the relation layer
(data/relations/, mushaf_model/relations.py). The old engine's build does not come here: render/pack.py keeps reading
mushaf_data.constraints for it, unchanged.

    page_rows(m, rawi, keys, ref, stop)       # (as_base, constraints) of a page, as PageReader writes them
    catalogue_constraints(rawi, binds)        # the catalogue's `constraints` part
    reading(rawi, keys)                       # the catalogue's `relations` field (the whole reading's rows)
    vectors(m, rawi, cat)                     # validity vectors: every selection of the keys the rows name

**A page** carries the rows in span scope, as before: an implication over choice keys binds on the page when every key
it names is there (a key also counts as its `as_base` category where the page has not the category itself). A row with
a position on the stop form (khallad_sakt_al_waqf: the takhfīf of the hamzah after lām al-taʿrīf) is written on the
page's own keys and `waqf`: one tuple per combination of its keys' wujūh and stop label that the row allows with that
label's derivations (the facade's `choices_of(...).forms`), where some label's derivations have the hamzah it names.
These are the rows render.pack wrote from mushaf_data.constraints before; tests/test_pack_relations.py compares the two
row for row.

**The whole reading** (decided 2026-12-08, §10.1). The catalogue's `relations` lists the rāwī's enforced
implications over choice keys, for the client to judge the whole choice with (`scope: reading`): every key the catalogue
has takes the reader's wajh, a key the catalogue ties to one the reader set takes that one's, any other its default
(the catalogue's first wajh); each row's positions read their key and each `also` key present; the row refuses when a
tuple of them is not in `allowed`. That is `Relations.check(rawi, whole, scope="reading")`'s implication loop. Rows on
the stop stay with the pages (`binds` with `at_stop`): a stop form is one page's.
"""
from __future__ import annotations

import itertools

from mushaf_model import relations as RL

READING_RULE = ("the whole reading (scope reading, docs/usul-model.md §10.1): the choice made whole (a key not set takes "
                "the wajh of the key the catalogue ties it to where that one is set, else its first wajh) must satisfy "
                "every row: each position reads its `key` and each of its `also` keys the catalogue has; a tuple of "
                "those wujūh, in `over` order, must be one of `allowed`. Rows over the stop form are not here: they "
                "bind on their pages (`constraints.enforced[].binds` with `at_stop`)")


def _cite(row: dict) -> str | None:
    return "; ".join(row.get("cite") or []) or None


def _stop_row(row: dict) -> bool:
    return any("waqf" in p for p in row["over"])


def _R(R=None):
    return R or RL.load()


def page_rows(m, rawi: str, keys: list, ref: str, stop, R=None) -> tuple[dict, list[dict]]:
    """(as_base, constraints) of the page: the page's keys that a row written for a category also binds, and the rows
    that bind on it (module docstring). `keys` are PageReader's `[name, wujuh, kind]`."""
    R = _R(R)
    ab = R.as_base(rawi)
    as_base = {k: ab[k] for k, _, kind in keys if kind == "u" and k in ab}
    u = {k: w for k, w, kind in keys if kind == "u"}
    have = set(u) | set(as_base.values())
    imps = R.rows(rawi)[0]
    out = [{"id": r["id"], "cats": [p["key"] for p in r["over"]], "allowed": [list(t) for t in r["allowed"]],
            "cite": _cite(r)}
           for r in imps if not _stop_row(r) and all(p["key"] in have for p in r["over"])]
    labels = next((w for k, w, kind in keys if kind == "w"), None)
    stops = [r for r in imps if _stop_row(r)]
    if labels and stops:
        forms = dict(m.choices_of(rawi, ref, stop).forms)
        for r in stops:
            own = [p["key"] for p in r["over"] if "key" in p]
            at = [p["waqf"] for p in r["over"] if "waqf" in p]
            if not all(k in u for k in own) or not all(
                    any(RL._match(hz, f) for lab in labels for hz, _ in forms[lab]) for f in at):
                continue
            one = RL.Relations([r], [])
            rows = [[*combo, lab] for combo in itertools.product(*[u[k] for k in own]) for lab in labels
                    if not one.check(rawi, dict(zip(own, combo)), scope="span", span=own, waqf=forms[lab])]
            out.append({"id": r["id"], "cats": own + ["waqf"], "allowed": rows, "cite": _cite(r)})
    return as_base, out


def _cats(row: dict) -> list[str]:
    return [p["key"] if "key" in p else f"waqf.{p['field']}" for p in row["over"]]


def catalogue_constraints(rawi: str, binds: dict, rule: str, whole: str, R=None) -> dict:
    """The catalogue's `constraints` part from the relation: `enforced` (each enforced implication naming the rāwī, its
    positions as `cats`: a stop position is `waqf.<field>`; a `cond` the relation carries by keys as `cond`, its
    `not_keys` and `cond_places`), `as_base`, and `not_evaluated` (rows the client is never given: implications not
    enforced; equalities over the stop form, which the stop forms offered already keep)."""
    R = _R(R)
    imps, eqs = R.rows(rawi)
    cons = [{"id": r["id"], "cats": _cats(r), "allowed": [list(t) for t in r["allowed"]], "cite": _cite(r),
             **({"cond": {k: r[k] for k in ("not_keys", "cond_places") if k in r}} if "not_keys" in r else {}),
             "binds": binds.get(r["id"], [])} for r in imps]
    not_data = [{"id": r["id"], "why": "enforced: false"} for r in R.rows(rawi, enforced=False)[0]
                if r.get("enforced") is not True]
    not_data += [{"id": r["id"], "why": "an equality over the stop form's derivations: the stop forms offered keep it "
                                        "(mushaf_model.choices.stop_forms)"} for r in eqs if "waqf" in r]
    return {"rule": rule, "whole": whole, "enforced": cons, "as_base": R.as_base(), "not_evaluated": not_data}


def reading(rawi: str, keys: list[dict], R=None) -> dict:
    """The catalogue's `relations` field: the enforced implications over choice keys naming the rāwī. `keys`: the
    catalogue's key rows; a key a row names must have one wujūh list on every page (its default is the whole reading's),
    else ValueError."""
    R = _R(R)
    byk = {k["key"]: k for k in keys}
    rows = []
    for r in R.rows(rawi)[0]:
        if _stop_row(r):
            continue
        for p in r["over"]:
            for k in [p["key"]] + list(p.get("also") or []):
                if k in byk and byk[k].get("wujuh_vary"):
                    raise ValueError(f"{rawi}: {r['id']} names {k}, whose wujūh differ by page: no one default")
        rows.append({"id": r["id"], "over": [{"key": p["key"], **({"also": list(p["also"])} if p.get("also") else {})}
                                             for p in r["over"]],
                     "allowed": [list(t) for t in r["allowed"]], "cite": list(r.get("cite") or [])})
    return {"scope": "reading", "rule": READING_RULE, "rows": rows}


# --- the whole reading, judged (for the vectors) ----------------------------------------------------------------------

def whole(cat: dict, choice: dict) -> dict:
    """The choice made whole over the catalogue's uṣūl keys (module docstring; web/src/options.ts `readingChoice`)."""
    out = dict(choice)
    for k, parents in cat["tied"].items():
        if k not in choice:
            p = next((x for x in parents if x in choice), None)
            if p is not None:
                out[k] = choice[p]
    for k in cat["keys"]:
        if k["kind"] == "usul" and k["key"] not in out:
            out[k["key"]] = k["wujuh"][0]["wajh"]
    return out


def named_keys(cat: dict, R=None) -> list[tuple[str, list[str]]]:
    """The keys a reader can set (offered: untied, more than one wajh) that a row of the rāwī names, with their
    wujūh: the selections the vectors run through."""
    R = _R(R)
    names = set()
    for r in R.rows(cat["rawi"])[0]:
        for p in r["over"]:
            if "key" in p:
                names.add(p["key"])
                names.update(p.get("also") or [])
    out = []
    for k in cat["keys"]:
        offered = not k.get("tied_to") and (k["switchable"] or any(len(v["wujuh"]) > 1
                                                                   for v in k.get("wujuh_vary") or []))
        if k["key"] in names and k["kind"] == "usul" and offered:
            out.append((k["key"], [w["wajh"] for w in k["wujuh"]]))
    return sorted(out)


def judge(rawi: str, cat: dict, choice: dict, stops: list, R=None) -> list[str]:
    """The whole reading's refusing rows for a choice (`waqf`: the stop label, if any): implications over keys on the
    choice made whole (scope reading); rows on the stop on every page of `stops` ([(page, forms)]), the label where
    the page has it, else the first form the rows allow, else the first."""
    R = _R(R)
    imps = R.rows(rawi)[0]
    plain = RL.Relations([r for r in imps if not _stop_row(r)], [])
    on_stop = RL.Relations([r for r in imps if _stop_row(r)], [])
    lab = choice.get("waqf")
    w = whole(cat, {k: v for k, v in choice.items() if k != "waqf"})
    ids = [x.row for x in plain.check(rawi, w, scope="reading", span=[])]
    for _, forms in stops:
        def bad(c):
            return on_stop.check(rawi, w, scope="reading", span=[], waqf=c)
        pick = next((f for f in forms if f[0] == lab), None) or next((f for f in forms if not bad(f[1])), forms[0])
        ids += [x.row for x in bad(pick[1]) if x.row not in ids]
    return sorted(set(ids))


def vectors(m, rawi: str, cat: dict, sample: int = 31, partial: int = 2000, R=None) -> dict | None:
    """Every selection of `named_keys` (the last key varies fastest) and, where the rāwī has a row on the stop, every
    stop label (unset first, then each label of the catalogue's `waqf` key; it varies fastest of all): the whole
    reading's verdict (`judge`, from `Relations.check` alone). `refused`: "0"/"1" per selection; `rows`: the refusing
    rows' ids of every `sample`-th selection. `partial`: `partial` random choices (seeded by the rāwī) that leave each
    key unset half the time, with their rows: the keys not set read at their defaults. None for a rāwī no enforced
    implication names."""
    import random
    from . import page as P
    R = _R(R)
    imps = R.rows(rawi)[0]
    if not imps:
        return None
    keys = named_keys(cat, R)
    labels, stops = None, []
    if any(_stop_row(r) for r in imps):
        wk = next((k for k in cat["keys"] if k["kind"] == "waqf"), None)
        if wk:
            seen = [w["wajh"] for w in wk["wujuh"]] + [w for v in wk.get("wujuh_vary") or [] for w in v["wujuh"]]
            labels = list(dict.fromkeys(seen))
            for s in wk.get("stops") or []:
                ref, stop = P.page_span(rawi, P.page_lines(s["page"]))
                stops.append((s["page"], m.choices_of(rawi, ref, stop).forms))
    bits, rows = [], {}
    n = 0
    for combo in itertools.product(*[w for _, w in keys]):
        sel = dict(zip([k for k, _ in keys], combo))
        for lab in ([None] + labels) if labels is not None else [None]:
            ids = judge(rawi, cat, {**sel, **({"waqf": lab} if lab else {})}, stops, R)
            bits.append("1" if ids else "0")
            if n % sample == 0:
                rows[str(n)] = ids
            n += 1
    rng = random.Random(f"validity:{rawi}")
    parts = []
    for _ in range(partial):
        ch = {k: rng.choice(w) for k, w in keys if rng.random() < 0.5}
        if labels and rng.random() < 0.5:
            ch["waqf"] = rng.choice(labels)
        parts.append([ch, judge(rawi, cat, ch, stops, R)])
    return {"keys": [[k, w] for k, w in keys], "waqf": labels, "count": n, "refused": "".join(bits),
            "rows": rows, "sample": sample, "partial": parts}
