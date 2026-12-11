"""The source files the model reads, read here without the old engine (docs/history-usul-model.md, "Before the swap, part 2").
The files do not move and are not edited; each loader says which old loader it copies (at 123851c), and
tests/test_model_text.py holds each to it while the old engine is still here.

    words()            slot → Ḥafṣ's word, the whole Qurʾān (sources/spine/hafs.jsonl; mushaf_data.spine.words)
    passage()          the spike's passage with the basmalah slots B:2:1-4 (mushaf_data.spine.passage)
    farsh_texts()      slot → {hafs, groups} (data/farsh_text/*.yaml; mushaf_data.api.text_index)
    usul_table(name)   one table of data/usul as it is (mushaf_data.usul_tables.tables()[name])
    slot_data()        the slots a farsh place adds or empties (data/spine/slots.yaml; mushaf_data.spine.slot_data)
    farsh_books()      slot → the farsh entries at it (data/farsh_books/*.yaml; mushaf_data.api.farsh_index("books"))
    tahrir_budur()     slot → al-Budūr's taḥrīr statements there (data/tahrir/budur.yaml; mushaf_data.api.tahrir_index()[0])
    RUWAT              the twenty ruwāt in the order of the qurrāʾ (mushaf_data.ruwat.RUWAT)
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import yaml

from .text import normalize

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SPINE = ROOT / "sources" / "spine" / "hafs.jsonl"   # tools/fetch_sources.py, tools/build_spine.py (gitignored)

RUWAT = [
    "qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi", "hisham", "ibn_dhakwan",
    "shuba", "hafs", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai",
    "ibn_wardan", "ibn_jammaz", "ruways", "rawh", "ishaq", "idris",
]

_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)   # libyaml's C loader where PyYAML has it (mushaf_data.yamlio)


def load_yaml(path: Path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=_Loader)


def _text(item: dict) -> str:
    cps = " ".join(cl["cps"] for cl in item["clusters"]).split()
    return "".join(chr(int(c[2:], 16)) for c in cps)


@lru_cache(maxsize=1)
def words() -> dict[str, str]:
    """Word id → normalised Ḥafṣ text, the whole Qurʾān (cached: treat as read-only)."""
    if not SPINE.exists():
        raise FileNotFoundError(f"{SPINE}: run python3 -I tools/fetch_sources.py and python3 tools/build_spine.py")
    out = {}
    with open(SPINE, encoding="utf-8") as f:
        for line in f:
            it = json.loads(line)
            if it["kind"] == "word":
                out[it["id"]] = normalize(_text(it))
    return out


@lru_cache(maxsize=1)
def passage() -> dict[str, str]:
    """The spike's passage (al-Fātiḥah and al-Baqarah 1-20) in order, with the basmalah recited at the junction before
    al-Baqarah (ids B:2:1-4, the text of 1:1) between 1:7 and 2:1."""
    out: dict[str, str] = {}
    for k, v in words().items():
        s, a, _ = (int(x) for x in k.split(":"))
        if not (s == 1 or (s == 2 and a <= 20)):
            continue
        if k == "2:1:1":
            for n in range(1, 5):
                out[f"B:2:{n}"] = out[f"1:1:{n}"]
        out[k] = v
    return out


@lru_cache(maxsize=1)
def farsh_texts() -> dict[str, dict]:
    """slot → {hafs, groups: [{text, readers, khulf, base, from}]}, every file of data/farsh_text."""
    out = {}
    for f in sorted((DATA / "farsh_text").glob("*.yaml")):
        out.update(load_yaml(f) or {})
    return out


@lru_cache(maxsize=None)
def usul_table(name: str) -> dict:
    """data/usul/<name>.yaml as it is (shared: callers must not change it)."""
    return load_yaml(DATA / "usul" / f"{name}.yaml") or {}


@lru_cache(maxsize=1)
def slot_data() -> dict:
    """data/spine/slots.yaml as it is: `added` (a slot a farsh place adds after a spine word, for its readers) and
    `empty` (a spine word a farsh place drops for its readers). Shared: callers must not change it."""
    return load_yaml(DATA / "spine" / "slots.yaml") or {}


@lru_cache(maxsize=1)
def farsh_books() -> dict[str, list[dict]]:
    """slot → the farsh entries at it (al-Wāfī and al-Īḍāḥ, data/farsh_books), each with its file's name (`file`): an
    entry's `place` and `also`, and a recurring entry (`recurs`) at its other slots where no entry of their own stands.
    Shared: callers must not change it."""
    out: dict[str, list[dict]] = {}
    rec = []
    for f in sorted((DATA / "farsh_books").glob("*.yaml")):
        for e in load_yaml(f) or []:
            e = {**e, "file": f.name}
            rec.append(e)
            for w in dict.fromkeys(e["place"] + e.get("also", [])):
                out.setdefault(w, []).append(e)
    for e in rec:
        for w in (e.get("recurs") or {}).get("slots") or []:
            if w not in out:
                out.setdefault(w, []).append(e)
    return out


@lru_cache(maxsize=1)
def tahrir_budur() -> dict[str, list[dict]]:
    """slot → al-Budūr's taḥrīr statements at it (data/tahrir/budur.yaml, each entry at every slot of its `place`): the
    `tahrir` of a word record (mushaf_data.api.tahrir_index()[0]). Shared: callers must not change it."""
    p = DATA / "tahrir" / "budur.yaml"
    out: dict[str, list[dict]] = {}
    for e in (load_yaml(p) if p.exists() else None) or []:
        for w in e["place"]:
            out.setdefault(w, []).append(e)
    return out
