"""Taḥrīr as data: allowed tuples per rāwī over categories and features (data/constraints.yaml),
each from a page."""
from __future__ import annotations

from pathlib import Path

from . import yamlio

from .paths import DATA
from .ruwat import RUWAT
from .usul import WUJUH

PATH = DATA / "constraints.yaml"


def load(path=PATH) -> list[dict]:
    return yamlio.safe_load(Path(path).read_text(encoding="utf-8")) or []


CONSTRAINTS = load()


def as_base(choice: dict) -> dict:
    """A finer table case (mushaf_data.cases.SUBCATS) also counts as the category a constraint was
    written for, where the span doesn't have that category itself: Warsh's badal × dhawāt al-yāʾ
    binds the faʿlā words (imala_alif_tanith) as it did before they were a case of their own. The
    waṣl-before-a-sākin cases don't (the alif isn't read there)."""
    from .cases import SUBCATS
    out = dict(choice)
    for k, v in choice.items():
        to = SUBCATS.get(k, (None, None, None))[2]
        if to and to not in out:
            out[to] = v
    return out


def at_stop(choice: dict, word: str | None, label: str | None) -> dict:
    """The choice with the keys a stop adds: `waqf_al` where the stop word has lām al-taʿrīf before a hamzah (ٱلۡأَرۡضِ)
    and the rāwī has sakt_al there: "naql" when the stop form moves the hamzah's vowel, else the hamzah is kept, with
    the sakt or without it as in waṣl (sakt_al's wajh). data/constraints.yaml khallad_sakt_al_waqf (wafi 106, budur 25)."""
    from .waqf import al_part
    if not word or not label or "sakt_al" not in choice:
        return choice
    part = al_part(word, label)
    if part is None:
        return choice
    return {**choice, "waqf_al": "naql" if part.startswith("naql") else choice["sakt_al"]}


def allowed(rawi: str, choice: dict, constraints: list[dict] | None = None) -> bool:
    """False if the choice breaks a taḥrīr constraint for this rāwī. A constraint binds only when
    the choice has every category it names, and only if it is enforced."""
    choice = as_base(choice)
    for c in CONSTRAINTS if constraints is None else constraints:
        if "cats" not in c or c.get("enforced") is False:
            continue
        if rawi in c["rawi"] and all(k in choice for k in c["cats"]):
            if [choice[k] for k in c["cats"]] not in c["allowed"]:
                return False
    return True


def validate(constraints: list[dict] | None = None) -> list[str]:
    """Problems in the constraints: unknown rāwī, a tuple of the wrong length or with a wajh its
    category doesn't have, no page cited."""
    problems = []
    for c in CONSTRAINTS if constraints is None else constraints:
        if "cats" not in c:
            continue
        cid = c.get("id", "?")
        if not str(c.get("cite", "")).strip():
            problems.append(f"{cid}: cites no page")
        for r in c["rawi"]:
            if r not in RUWAT:
                problems.append(f"{cid}: unknown rāwī {r}")
        for t in c["allowed"]:
            if len(t) != len(c["cats"]):
                problems.append(f"{cid}: {t} has {len(t)} wujūh for {len(c['cats'])} categories")
                continue
            for cat, w in zip(c["cats"], t):
                if cat in WUJUH and w not in WUJUH[cat]:
                    problems.append(f"{cid}: {w} is not a wajh of {cat}")
    return problems
