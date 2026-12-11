"""The relation layer (docs/usul-model.md §5.5, §8 step 4), generated from today's validity rules: data/constraints.yaml
(the 22 taḥrīr constraints), the old engine's `tied` rule (mushaf_data.api.tied: a finer case read with the category it
refines) and its `as_base` (mushaf_data.constraints.as_base: a constraint written for a category binds its finer case;
the equality rows of those pairs carry `as_base: true`, which render/pack.py reads for a page's `as_base`), and the
model's own ties (data/ties.yaml: two keys a rāwī reads as one choice, decided after the switch; the old engine has
none of them), into data/relations/, read by mushaf_model/relations.py without the old engine.

    python3 -m mushaf_model.relations_build            # write data/relations/ and print the report
    python3 -m mushaf_model.relations_build --check    # exit 1 if the files are not what the sources give now
    python3 -m mushaf_model.relations_build --report build/relations/report.txt

Read, never written: data/constraints.yaml (id, rawi, cats, allowed, cite, enforced, status: never `source`, `note`,
`cond` or `decision`, which quote the books), mushaf_data.cases (SUBCATS), the statements
(data/statements/: every key a row names must be a key the statements give the rāwī, and every value one he has there).
data/tahrir/ is read by the old engine for display only (`Word.tahrir`, `Mushaf.explain`): it refuses nothing, so
nothing of it is a relation row; the report counts it.

Written (docs/data.md, "relations/"):

  implications.yaml  allowed tuples over statement keys (and, for a stop, over a field of the waqf stratum's derivation
                     of one hamzah), each with its constraint's id, ruwāt, cite and flags
  equalities.yaml    keys that move together (`tied`, and data/ties.yaml's rows `tie:<id>`), and fields of the stop's derivations that must be equal (budur 65)
  sources.yaml       the scaffold for sources (§5.5 kind 1): empty. The ṣughrā has one source per rāwī; none is entered

Nothing is re-read from the books and no constraint is corrected: a row is the constraint's tuples as they are, or it is
reported with the reason it could not be expressed.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "relations"
CONSTRAINTS = ROOT / "data" / "constraints.yaml"
TIES = ROOT / "data" / "ties.yaml"     # the model's own ties (decided after the old engine's `tied`; not frozen)
FILES = ("implications.yaml", "equalities.yaml", "sources.yaml")

# A constraint's category that is no statement key but a fact of the stop (mushaf_data.constraints.at_stop), as a field
# of the waqf stratum's derivation of one hamzah (mushaf_model/waqf.py `Hamzah`, `Derivation`):
#   waqf_al: the hamzah right after lām al-taʿrīf (zāʾid, after a sākin: Hamzah.zaid, before "sakin"); at_stop sets it
#            to "naql" when the stop form's part for that hamzah is naql, else to the rāwī's sakt_al value (the hamzah
#            kept, with or without the sakt as in waṣl). So a tuple (s, "naql") is (s, takhfif naql) and (s, s) is
#            (s, takhfif tahqiq); a tuple (s, t) with t neither is one at_stop never makes.
#   waqf_initial: the word's first hamzah after the sākin that ends the word before (Hamzah.position "initial",
#            waqf.initial_spot); its value is "naql", or the rāwī's sakt_mafsul value (the hamzah kept, with the sakt on
#            that sākin or without it as in waṣl: wafi 106-107, budur 21), as waqf_al's is sakt_al's.
STOP_FIELDS = {
    "waqf_al": {"hamzah": {"zaid": True, "before": "sakin"}, "field": "takhfif", "naql": "naql", "mirror": "sakt_al",
                "kept": "tahqiq"},
    "waqf_initial": {"hamzah": {"position": "initial", "before": "sakin"}, "field": "takhfif", "naql": "naql",
                     "mirror": "sakt_mafsul", "kept": "tahqiq"},
}
# The two constraints with no `cats` that the old engine enforces (or that hold by construction), as rows or as reasons.
# hamzah_hishm_two_tashil: enforced inside mushaf_data/waqf.forms (two tas-hīls after an alif in one word take the same
# length: the labels tashil_* with a length); in the waqf stratum, the derivations with takhfif tashil and a length.
WAQF_EQUAL = {"hamzah_hishm_two_tashil": {"derivation": {"takhfif": "tashil"}, "field": "length"}}
NO_CATS = {
    "badal_equal": "holds by the statement id: one key, badal, serves a badal with its hamzah kept and one after naql "
                   "(enforced: implicit); nothing to bind",
    "madd_degrees": "status decided: under three madd lengths it holds by itself (its `decision`); enforced: false; no "
                    "row and no ordered values needed",
}
# A `cond` (prose, quoting the book) carried by the keys: the row binds only the keys in `over`; the cond's exceptions are
# keys of their own, listed as `not_keys`, and the places it names as `cond_places` (a test checks each is read under a key
# the row does not bind). warsh_badal_dhawat_ya (dabba 246 n. 1): not the ruʾūs al-āy of the eleven sūrahs (imala_ras_ay,
# imala_ras_ay_ha), nor 53:50:4 (read under imala_ras_ay) and 10:51:7, 10:91:1 (their badal is a
# key of its own there).
CONDS = {
    "warsh_badal_dhawat_ya": {"not_keys": ["imala_ras_ay", "imala_ras_ay_ha", "badal@10:51:7", "badal@10:91:1"],
                              "cond_places": ["53:50:4", "10:51:7", "10:91:1"]},
}
# The keys of the imālah table that the old engine's `refine` (mushaf_data.cases) moves an occurrence to, its detector's
# category kept as `base`: the ruʾūs al-āy of the eleven sūrahs from dhawāt al-yāʾ; the waṣl before a sākin from the word's
# class, whichever it is (the base word's tag `imala:<class>`); the rāʾ verb's own cases are never refined.
RAS_AY = ("imala_ras_ay", "imala_ras_ay_ha")
WASL_SAKIN = ("imala_wasl_sakin", "imala_wasl_sakin_ra")
RAA = ("imala_raa", "imala_raa_pronoun", "imala_raa_sakin")


def _cites(c: dict) -> list[str]:
    return [x.strip() for x in str(c.get("cite") or "").split(";") if x.strip()]


def _flags(c: dict) -> dict:
    out = {"enforced": c.get("enforced", True), "status": c.get("status")}
    return {k: v for k, v in out.items() if v is not None}


class Build:
    def __init__(self, constraints: list[dict] | None = None, ties: list[dict] | None = None):
        from mushaf_data.ruwat import RUWAT
        from mushaf_model.statements import load
        self.constraints = constraints if constraints is not None else (yaml.safe_load(CONSTRAINTS.read_text("utf-8")) or [])
        self.ties = ties if ties is not None else (yaml.safe_load(TIES.read_text("utf-8")) or [])
        self.RUWAT = list(RUWAT)
        self.S = load()
        self.implications: list[dict] = []
        self.equalities: list[dict] = []
        self.expressed: list[str] = []
        self.not_expressed: list[tuple[str, str]] = []     # (id, reason)
        self.notes: list[str] = []
        self.odd: list[str] = []                           # values or keys that look wrong (listed, never fixed)

    # --- keys and values ---------------------------------------------------------------------------------------------
    def key_values(self, rawi: str, key: str) -> list[str] | None:
        """The values the statements give the rāwī under the choice key (`k` away from any place, `k@slot` at the slot);
        None if the key is no key of his."""
        base, _, slot = key.partition("@")
        if base not in self.S.keys:
            return None
        try:
            a = self.S.resolve(rawi, base, slot)
        except ValueError:
            return None
        if slot and a.key != key:
            return None
        return list(a.values)

    def also(self, key: str) -> list[str]:
        """The finer cases a constraint written for `key` also binds where the span has not `key` itself (as_base)."""
        from mushaf_data.cases import SUBCATS
        return [k for k, v in SUBCATS.items() if v[2] == key]

    # --- implications ------------------------------------------------------------------------------------------------
    def build_implications(self):
        for c in self.constraints:
            cid = c.get("id", "?")
            if "cats" not in c:
                if cid in WAQF_EQUAL:
                    continue   # an equality (build_equalities)
                self.not_expressed.append((cid, NO_CATS.get(cid, "no `cats`: nothing names what it binds")))
                continue
            ruwat = list(c.get("rawi") or [])
            over, why = [], None
            for cat in c["cats"]:
                if cat in STOP_FIELDS:
                    f = STOP_FIELDS[cat]
                    over.append({"waqf": dict(f["hamzah"]), "field": f["field"]})
                    continue
                bad = [r for r in ruwat if self.key_values(r, cat) is None]
                if bad:
                    why = (f"{cat} is no statement key of {', '.join(bad)} (data/statements/keys.yaml has no rule that "
                           f"asks it)")
                    break
                pos = {"key": cat}
                al = [k for k in self.also(cat) if all(self.key_values(r, k) is not None for r in ruwat)]
                if al:
                    pos["also"] = al
                over.append(pos)
            if why:
                self.not_expressed.append((cid, why))
                continue
            allowed = self.translate(cid, c["cats"], c["allowed"])
            row = {"id": cid, "ruwat": ruwat, "over": over, "allowed": allowed, "cite": _cites(c), **_flags(c)}
            if cid in CONDS:
                row.update(CONDS[cid])
            elif "cond" in c:
                self.not_expressed.append((cid, "a `cond` the generator has no selector for (CONDS)"))
                continue
            self.check_values(row, c["cats"])
            self.implications.append(row)
            self.expressed.append(cid)

    def translate(self, cid: str, cats: list[str], tuples: list[list]) -> list[list]:
        """The tuples with a stop category's value as its derivation field's (STOP_FIELDS)."""
        out = []
        for t in tuples:
            t = list(t)
            for i, cat in enumerate(cats):
                if cat not in STOP_FIELDS:
                    continue
                f = STOP_FIELDS[cat]
                mirror = t[cats.index(f["mirror"])] if f["mirror"] in cats else None
                if t[i] == "naql":
                    t[i] = f["naql"]
                elif t[i] == mirror:
                    t[i] = f["kept"]
                else:
                    self.notes.append(f"{cid}: tuple {t} has {cat}={t[i]}, neither naql nor its {f['mirror']}: "
                                      "at_stop never makes it; left out")
                    t = None
                    break
            if t is not None and t not in out:
                out.append(t)
        return out

    def check_values(self, row: dict, cats: list[str]):
        """Every tuple value a value the rāwī has under the key (else listed as odd, never changed)."""
        for i, pos in enumerate(row["over"]):
            if "key" not in pos:
                continue
            for r in row["ruwat"]:
                for k in [pos["key"]] + pos.get("also", []):
                    have = self.key_values(r, k) or []
                    for v in sorted({t[i] for t in row["allowed"]} - set(have)):
                        self.odd.append(f"{row['id']}: {k}={v} is in an allowed tuple but not a value {r} has there "
                                        f"({have})")
                    for v in sorted(set(have) - {t[i] for t in row["allowed"]}):
                        self.odd.append(f"{row['id']}: {r} has {k}={v}, which no allowed tuple has (always refused "
                                        "where the row binds)")

    # --- equalities --------------------------------------------------------------------------------------------------
    def build_equalities(self):
        from mushaf_data.cases import SUBCATS
        keys = self.S.keys
        pairs: list[tuple[str, str, dict]] = []
        # (imala_ya_ra is no sub-category: the old engine's detector names it itself, with no base, so it is never tied)
        for cat, (table, _, to) in SUBCATS.items():
            if to:
                pairs.append((cat, to, {}))
        for cat in RAS_AY:
            pairs.append((cat, "imala_ya", {}))
        refined = {p[0] for p in pairs} | set(WASL_SAKIN)
        classes = [k for k, v in keys.items() if v.get("table") == "imala" and k not in refined and k not in RAA]
        for cat in WASL_SAKIN:
            for cls in classes:
                # a listed word is the listed class only where no detector's class marks it (mushaf_model/imala.py
                # find_imala; the old engine's occurrence there is the detector's)
                not_tag = [f"imala:{c}" for c in classes if c != cls] if cls == "imala_listed" else []
                pairs.append((cat, cls, {"tag": [f"imala:{cls}"], **({"not_tag": not_tag} if not_tag else {})}))
        as_base = {cat: to for cat, (_, _, to) in SUBCATS.items() if to}
        for cat, base, where in pairs:
            missing = [k for k in (cat, base) if k not in keys]
            if missing:
                self.not_expressed.append((f"tied {cat}={base}", f"{missing} not a statement key"))
                continue
            row = {"id": f"tied:{cat}={base}" + (f"@{where['tag'][0]}" if where else ""), "keys": [cat, base],
                   "where": where, "when": "same_values", "ruwat": list(self.RUWAT), "cite": [],
                   "from": "mushaf_data.api.tied", "enforced": True}
            if not where and as_base.get(cat) == base:
                # (mushaf_data.constraints.as_base: a row written for `base` also binds `cat` where the span has not
                # `base` itself; the pack's `as_base`, render/pack.py)
                row["as_base"] = True
            self.equalities.append(row)
        missing = sorted(set(as_base.items()) - {tuple(r["keys"]) for r in self.equalities if r.get("as_base")})
        if missing:
            self.not_expressed.append(("as_base", f"pairs with no equality row: {missing}"))
        self.expressed.append(f"tied ({len(pairs)} rows)")
        self.build_ties()
        for c in self.constraints:
            cid = c.get("id")
            if cid in WAQF_EQUAL:
                self.equalities.append({"id": cid, "waqf": dict(WAQF_EQUAL[cid]["derivation"]),
                                        "field": WAQF_EQUAL[cid]["field"], "ruwat": list(c.get("rawi") or []),
                                        "cite": _cites(c), **_flags(c)})
                self.expressed.append(cid)

    def build_ties(self):
        """The model's own ties (data/ties.yaml): an equality row each, for its ruwāt, where every one of them has both
        keys with the same wujūh in the same order (the first is the default of both); else reported, no row."""
        for t in self.ties:
            a, b = t["keys"]
            bad = []
            for r in t["ruwat"]:
                va, vb = self.key_values(r, a), self.key_values(r, b)
                if va is None or vb is None or va != vb:
                    bad.append(f"{r}: {a}={va}, {b}={vb}")
            if bad:
                self.not_expressed.append((f"tie:{t['id']}", "not the same wujūh in the same order: " + "; ".join(bad)))
                continue
            self.equalities.append({"id": f"tie:{t['id']}", "keys": [a, b], "where": {}, "when": "same_values",
                                    "ruwat": list(t["ruwat"]), "cite": _cites(t), "from": "data/ties.yaml",
                                    "decision": t["decision"], "enforced": True})
            self.expressed.append(f"tie:{t['id']}")

    def tahrir_note(self):
        for name in ("budur", "dabba"):
            p = ROOT / "data" / "tahrir" / f"{name}.yaml"
            n = len(yaml.safe_load(p.read_text("utf-8")) or []) if p.exists() else 0
            self.notes.append(f"data/tahrir/{name}.yaml: {n} rows, read by the old engine for display only (Word.tahrir, "
                              "Mushaf.explain): no row refuses a reading, so none is a relation row")

    def run(self):
        self.build_implications()
        self.build_equalities()
        self.tahrir_note()
        return self

    # --- output ------------------------------------------------------------------------------------------------------
    def documents(self) -> dict[str, object]:
        return {"implications.yaml": self.implications, "equalities.yaml": self.equalities, "sources.yaml": []}

    def report(self) -> str:
        n_c = len(self.constraints)
        lines = [f"Constraints: {n_c} in data/constraints.yaml; implication rows {len(self.implications)} "
                 f"(enforced {sum(1 for r in self.implications if r.get('enforced') is True)}); equality rows "
                 f"{len(self.equalities)} (tied {sum(1 for r in self.equalities if 'keys' in r)}, of them from "
                 f"data/ties.yaml {sum(1 for r in self.equalities if r.get('from') == 'data/ties.yaml')}, waqf "
                 f"{sum(1 for r in self.equalities if 'waqf' in r)}); sources 0",
                 "", f"Not expressed ({len(self.not_expressed)}):"]
        lines += [f"  {cid}: {why}" for cid, why in self.not_expressed] or ["  none"]
        lines += ["", "Conditions carried by keys:"]
        lines += [f"  {cid}: not_keys {v['not_keys']}, places {v['cond_places']}" for cid, v in CONDS.items()]
        lines += ["", "Looked at, not changed (a tuple value the rāwī does not have, or a value of his no tuple has):"]
        lines += [f"  {x}" for x in sorted(set(self.odd))] or ["  none"]
        lines += ["", "Notes:"] + [f"  {x}" for x in self.notes]
        return "\n".join(lines) + "\n"


HEADER = ("# Generated by `python3 -m mushaf_model.relations_build` from data/constraints.yaml, data/ties.yaml and the old "
          "engine's `tied`\n# (docs/usul-model.md §5.5, §8 step 4). Do not edit: change the source and regenerate. Schema: docs/data.md, "
          "\"relations/\".\n")


def dump(doc) -> str:
    return HEADER + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, default_flow_style=None, width=120)


def generate(constraints: list[dict] | None = None, ties: list[dict] | None = None) -> tuple[dict[str, str], str]:
    b = Build(constraints, ties).run()
    return {n: dump(d) for n, d in b.documents().items()}, b.report()


def stale(out: Path = OUT) -> list[str]:
    files, _ = generate()
    have = {p.name for p in out.glob("*.yaml")} if out.exists() else set()
    bad = [n for n, t in files.items() if not (out / n).exists() or (out / n).read_text(encoding="utf-8") != t]
    return sorted(bad + [n for n in have - set(files)])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="exit 1 if data/relations is stale")
    ap.add_argument("--report", help="also write the report to this file")
    a = ap.parse_args(argv)
    if a.check:
        bad = stale()
        print("data/relations: " + (f"stale: {', '.join(bad)}" if bad else "as generated"))
        return 1 if bad else 0
    files, report = generate()
    OUT.mkdir(parents=True, exist_ok=True)
    for p in OUT.glob("*.yaml"):
        if p.name not in files:
            p.unlink()
    for n, t in files.items():
        (OUT / n).write_text(t, encoding="utf-8")
    print(report)
    if a.report:
        Path(a.report).parent.mkdir(parents=True, exist_ok=True)
        Path(a.report).write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
