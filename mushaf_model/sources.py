"""The source files the model reads.

    words()            slot → Ḥafṣ's word, the whole Qurʾān (sources/spine/hafs.jsonl)
    farsh_texts()      slot → {hafs, groups} (data/farsh_text/*.yaml)
    slot_data()        the slots a farsh place adds or empties (data/spine/slots.yaml)
    farsh_books()      slot → the farsh entries at it (data/farsh_books/*.yaml)
    tahrir_budur()     slot → al-Budūr's taḥrīr statements there (data/tahrir/budur.yaml)
    RUWAT              the twenty ruwāt in the order of the qurrāʾ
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

_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)   # libyaml's C loader where PyYAML has it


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
def farsh_texts() -> dict[str, dict]:
    """slot → {hafs, note, groups: [{text, readers, khulf, base, from}], stops}, every file of data/farsh_text."""
    out = {}
    for f in sorted((DATA / "farsh_text").glob("*.yaml")):
        out.update(load_yaml(f) or {})
    return out


@lru_cache(maxsize=1)
def slot_data() -> dict:
    """data/spine/slots.yaml as it is: `added` (a slot a farsh place adds after a spine word, for its readers) and
    `empty` (a spine word a farsh place drops for its readers). Shared: callers must not change it."""
    return load_yaml(DATA / "spine" / "slots.yaml") or {}


@lru_cache(maxsize=1)
def farsh_books() -> dict[str, list[dict]]:
    """slot → the farsh entries at it (data/farsh_books), each with its file's name (`file`). Shared: callers must not
    change it."""
    out: dict[str, list[dict]] = {}
    for f in sorted((DATA / "farsh_books").glob("*.yaml")):
        for e in load_yaml(f) or []:
            e = {**e, "file": f.name}
            for w in e["place"]:
                out.setdefault(w, []).append(e)
    return out


@lru_cache(maxsize=1)
def tahrir_budur() -> dict[str, list[dict]]:
    """slot → al-Budūr's taḥrīr statements at it (data/tahrir/budur.yaml, each entry at every slot of its `place`): the
    `tahrir` of a word record. Shared: callers must not change it."""
    p = DATA / "tahrir" / "budur.yaml"
    out: dict[str, list[dict]] = {}
    for e in (load_yaml(p) if p.exists() else None) or []:
        for w in e["place"]:
            out.setdefault(w, []).append(e)
    return out
