"""The relation layer (docs/usul-model.md §5.5): which selections of statement values a rāwī may read together, from
data/relations/ alone (written by mushaf_model/relations_build.py from data/constraints.yaml and the old engine's `tied`).
It imports nothing of the old engine (`mushaf_data`); a test checks that.

    R = load()
    R.check(rawi, selection, span=keys, offered=..., sites=..., waqf=combo)   # [Refusal]: empty when valid
    R.valid(rawi, selection, ...)                                             # bool
    R.tied(rawi, span, offered, sites)                                        # {key: key it moves with} in the span
    R.as_base(rawi)                                                           # {finer key: category} (rows `as_base`)

A selection is {choice key: value} (choice keys are statement ids as the resolver gives them: `badal`, `badal@10:51:7`).
The stop form is not a statement value but the waqf stratum's result: `waqf` is the combination the reader stops with, a
tuple of (Hamzah, Derivation) pairs as mushaf_model.waqf.combos gives them (None: no stop form).

Rows:

  implication  `over` a list of positions, `allowed` the tuples of their values. A position is `{key, also}` (the key; where
               the span has not the key itself, the first of `also` it has: a finer case of the key, as_base) or
               `{waqf: {hamzah fields}, field}` (the derivation, in the stop form, of the hamzah whose fields match: its
               `field`). A row binds when every position has a value; it refuses a tuple not in `allowed`.
  equality     `keys: [a, b]`: where the span has both (at a site of `a` that `where` selects: `{tag: [t], not_tag: [u]}`,
               the site's word carries a tag t or t:… and none u or u:…; `when: same_values`: the two offered the same values as a set), a follows b: their
               values must be equal. `waqf: {derivation fields}, field`: the field of every such derivation in the stop
               form is the same.

Scope (docs/usul-model.md §10.1, decided by Eisa 2026-12-08): `scope="reading"` (the default) binds an implication on
the whole selection, each key of a position (the key and every `also` the selection has) in turn; `scope="span"` (the
old engine's, which the proof against it passes explicitly) binds it only where every key it names occurs in the span
read (`span`, the span's keys in reading order; keys of the selection outside it are ignored). Equalities are about sites: they bind in the span under either scope.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data" / "relations"
SCOPES = ("span", "reading")


@dataclass(frozen=True)
class Refusal:
    row: str                 # the relation row's id
    kind: str                # implication | equality
    keys: tuple              # what it read (keys; "waqf.<field>" for a stop position)
    values: tuple            # the values it found there

    def __str__(self):
        return f"{self.row}: {dict(zip(self.keys, self.values))}"


def _load_yaml(path: Path):
    import yaml
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    return yaml.load(path.read_text(encoding="utf-8"), Loader=loader) if path.exists() else None


def _match(obj, fields: dict) -> bool:
    return all(getattr(obj, k, None) == v for k, v in fields.items())


def _tag_hit(tags, want) -> bool:
    return any(t == w or t.startswith(w + ":") for t in tags for w in want)


class Relations:
    def __init__(self, implications: list[dict], equalities: list[dict], sources: list | None = None):
        self.implications, self.equalities, self.sources = implications, equalities, sources or []

    def rows(self, rawi: str, enforced: bool = True):
        """(implications, equalities) naming the rāwī; with `enforced`, only rows whose `enforced` is true."""
        def keep(r):
            return rawi in (r.get("ruwat") or []) and (not enforced or r.get("enforced") is True)
        return [r for r in self.implications if keep(r)], [r for r in self.equalities if keep(r)]

    # --- equalities --------------------------------------------------------------------------------------------------
    def _eq_binds(self, row: dict, present: set, offered: dict | None, sites: dict | None) -> bool:
        a, b = row["keys"]
        if a not in present or b not in present:
            return False
        where = row.get("where") or {}
        if where.get("tag"):
            if sites is None or not any(_tag_hit(t, where["tag"]) and not _tag_hit(t, where.get("not_tag", ()))
                                        for t in sites.get(a, ())):
                return False
        if row.get("when") == "same_values" and offered is not None:
            if set(offered.get(a, ())) != set(offered.get(b, ())):
                return False
        return True

    def as_base(self, rawi: str | None = None) -> dict[str, str]:
        """{finer key: the category it stands for}: the equality rows marked `as_base` (a row written for the category
        also binds the finer key where the span has not the category itself; the packs' `as_base`), for the rāwī or,
        with None, for any."""
        return {r["keys"][0]: r["keys"][1] for r in self.equalities
                if r.get("as_base") and "keys" in r and (rawi is None or rawi in (r.get("ruwat") or []))}

    def tied(self, rawi: str, span, offered: dict | None = None, sites: dict | None = None,
             enforced: bool = True) -> dict[str, str]:
        """{key: the key it moves with} for every equality row that binds in the span (`span`: its keys; `offered`: each
        key's values there; `sites`: key → the tag sets of its sites' words)."""
        present = set(span)
        out = {}
        for row in self.rows(rawi, enforced)[1]:
            if "keys" in row and self._eq_binds(row, present, offered, sites):
                out[row["keys"][0]] = row["keys"][1]
        return out

    # --- the check ---------------------------------------------------------------------------------------------------
    def _position(self, pos: dict, selection: dict, waqf, scope: str, span: list) -> list[tuple[str, object]]:
        """The (key read, value) of one position: one at most in the span scope, every one of its keys in the reading."""
        if "waqf" in pos:
            if not waqf:
                return []
            hit = [dv for hz, dv in waqf if _match(hz, pos["waqf"])]
            return [(f"waqf.{pos['field']}", getattr(hit[0], pos["field"]))] if hit else []
        keys = [pos["key"]] + list(pos.get("also") or [])
        if scope == "reading":
            return [(k, selection[k]) for k in keys if k in selection]
        if pos["key"] in span and pos["key"] in selection:
            return [(pos["key"], selection[pos["key"]])]
        for k in span:
            if k in keys[1:] and k in selection:
                return [(k, selection[k])]
        return []

    def check(self, rawi: str, selection: dict, *, scope: str = "reading", span=None, offered: dict | None = None,
              sites: dict | None = None, waqf=None, enforced: bool = True) -> list[Refusal]:
        """Every row the selection breaks (empty: valid). `span`: the keys the span read holds, in reading order (None:
        the selection's keys); `offered`, `sites`: for the equalities (see `tied`); `waqf`: the stop form (a combination
        of mushaf_model.waqf.combos) or None."""
        if scope not in SCOPES:
            raise ValueError(f"scope {scope!r}: one of {SCOPES}")
        span = list(selection) if span is None else list(span)
        imps, eqs = self.rows(rawi, enforced)
        out = []
        for row in imps:
            per = [self._position(p, selection, waqf, scope, span) for p in row["over"]]
            if not all(per):
                continue
            for combo in itertools.product(*per):
                vals = [v for _, v in combo]
                if vals not in row["allowed"]:
                    out.append(Refusal(row["id"], "implication", tuple(k for k, _ in combo), tuple(vals)))
                    break
        present = set(span)
        for row in eqs:
            if "keys" in row:
                if self._eq_binds(row, present, offered, sites):
                    a, b = row["keys"]
                    if a in selection and b in selection and selection[a] != selection[b]:
                        out.append(Refusal(row["id"], "equality", (a, b), (selection[a], selection[b])))
            elif waqf:
                vs = [getattr(dv, row["field"]) for hz, dv in waqf if _match(dv, row["waqf"])]
                vs = [v for v in vs if v is not None]
                if len(set(vs)) > 1:
                    out.append(Refusal(row["id"], "equality", tuple(f"waqf.{row['field']}" for _ in vs), tuple(vs)))
        return out

    def valid(self, rawi: str, selection: dict, **kw) -> bool:
        return not self.check(rawi, selection, **kw)


def read_dir(path: Path = DIR) -> tuple[list, list, list]:
    return (_load_yaml(path / "implications.yaml") or [], _load_yaml(path / "equalities.yaml") or [],
            _load_yaml(path / "sources.yaml") or [])


@lru_cache(maxsize=1)
def load() -> Relations:
    return Relations(*read_dir())
