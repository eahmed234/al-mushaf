"""The statements and relations files checked (docs/data.md, "statements/", "relations/"): they are edited by hand. The
engine does it (engine/src/validate.rs; `mushaf check` prints the same).

    python3 -m mushaf_model.validate      # every problem, one per line; exit 1 when there is one
    problems()                            # the same, as a list (tools/check.py runs it)

Each function gives its problems as a list, empty where there is none.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .api import _default
from .sources import RUWAT
from .statements import DIR

HAMZAHS = set("ءأإؤئٕٔ")


def _check(of: str, **question):
    return _default().ask("check", check={"of": of, **question})


def _dir(path: Path | None, own: Path | None = DIR) -> str | None:
    """None: the repository's own."""
    return None if path is None or Path(path) == own else str(Path(path).resolve())


def problems(path: Path = DIR, relations_dir: Path | None = None, conflicts_too: bool = True) -> list[str]:
    """What is wrong in the statements and the relations of these directories. In the repository's own every table must be
    there, and the engine must load them."""
    return _check("problems", statements=_dir(path), relations=_dir(relations_dir, DIR.parent / "relations"),
                  conflicts=conflicts_too)


def conflicts(S: tuple, ruwat=RUWAT) -> list[str]:
    """`S`: (the statements, keys.yaml, lemmas.yaml), as statements.read_dir gives them. Every site where two statements of
    one rank name a rāwī, and every key a rāwī has no value for."""
    return _check("conflicts", **dict(zip(("statements", "keys", "lemmas"), S)), ruwat=list(ruwat))


def shadowed(S: tuple, ruwat=RUWAT) -> list[str]:
    """`S` as for `conflicts`. Every value a statement of a place or a lemma gives a rāwī that is never read, since another
    of the same selector wins there and does not offer it."""
    return _check("shadowed", **dict(zip(("statements", "keys", "lemmas"), S)), ruwat=list(ruwat))


def rasm_problems(table, path: Path = DIR) -> list[str]:
    """waqf_rasm.yaml, as a value; `path`: the directory of the tags.yaml its rows name."""
    return _check("table", name="waqf_rasm", table=table, statements=_dir(path))


def ends_problems(table) -> list[str]:
    """stop_ends.yaml, as a value."""
    return _check("table", name="stop_ends", table=table)


def starts_problems(table) -> list[str]:
    """starts.yaml, as a value."""
    return _check("table", name="starts", table=table)


def joins_problems(table) -> list[str]:
    """bayn_suratayn.yaml, as a value."""
    return _check("table", name="bayn_suratayn", table=table)


def candidate_forms() -> tuple[dict[str, int], set[str]]:
    """Of every word the engine reads: ({form: how many letters that may be zāʾid stand before its hamzah}, the forms with a
    madd letter before a hamzah)."""
    f = _check("forms")
    return f["prefix"], set(f["madd"])


def zaid_problems(table, forms: tuple | None = None) -> list[str]:
    """zaid_letters.yaml, as a value, against the words' forms, or against `forms` (as `candidate_forms` gives them)."""
    given = forms and {"prefix": forms[0], "madd": sorted(forms[1])}
    return _check("table", name="zaid_letters", table=table, forms=given)


def main(argv=None) -> int:
    argparse.ArgumentParser(description="Check data/statements and data/relations.").parse_args(argv)
    bad = problems()
    for m in bad:
        print(m)
    print(f"data/statements, data/relations: {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
