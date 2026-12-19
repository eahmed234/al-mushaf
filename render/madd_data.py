"""Madd data: for each page of a rāwī, the letter each of its madd rules puts its sign on, for the reader's madd signs
(docs/packs.md "Madd data"; docs/decisions.md "Marks, not bars" and "Madd lengths are three"). Beside the reading packs,
not in them: its own files and index, as the stop data's are.

    .venv/bin/python -m render.madd_data build [--ruwat …] [--force]
    .venv/bin/python -m render.madd_data check [--ruwat …] [--sample N]

This module decides no reading. The places are render/madd_place.py's (a stated rule per kind, on the reading's own
text), read from the pack pages built beside: the page's words, and every variant of a word under another choice.

**Output**, build/madd_data/ (published as `madd/v1/`, docs/packs.md):

    madinah15/{rawi}/{bundle}.json   {"schema", "rawi", "layout", "bundle", "pack": PACK_SCHEMA,
                                      "alifs": {reading name: alifs},        (madd_place.ALIFS: qaṣr 1, tawassuṭ 2, ṭūl 3)
                                      "pages": {"N": {"base": sha16, "places": {slot: {text: [row, …]}}}}}
    madinah15/index.json             the build's record: per bundle its pages, bytes and sha256
    state.json                       the incremental build's: the packs and the code each bundle was made from

A row is `{"i", "cat", "wajh", "cp"}`: the index of the rule among the word's rules, its kind and reading, and the
letter's [start, end) code points in that text (None where the rule has no letter: the reader draws nothing there).
`{"alifs", "places"}` of a page is the reader's `MaddSide` (web/src/madd.ts). `base`: the first 16 hex digits of the
sha256 of the pack page's default view in canonical JSON (render.stops `base_hash`, web/src/stops.ts `baseHash`): the
pack page these places were made against; a reader draws no sign where its pack page's view has another hash.
Items with no text are left out.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCHEMA = 1          # madd/v1/
LAYOUT = "madinah15"
# The ruwāt whose madd data is built and published: the one list. Adding a rāwī is adding its name here.
MADD_RUWAT = ("warsh",)
PACKS = ROOT / "build" / "pack"
OUT = ROOT / "build" / "madd_data"
# what the places are made of: a change to any of these makes every kept bundle stale (the badal's listed words are
# read from the engine's tags file, madd_place.badal_listed)
CODE = ("render/madd_data.py", "render/madd_place.py", "mushaf_core/text.py", "data/statements/tags.yaml")


def _dump(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def code_hash() -> str:
    """The code that makes the data, by its source."""
    h = hashlib.sha256()
    for f in CODE:
        h.update(f.encode() + b"\0" + (ROOT / f).read_bytes() + b"\0")
    from .stops import _cj, base_hash   # (the one definition of `base`)
    h.update((inspect.getsource(_cj) + inspect.getsource(base_hash)).encode())
    return h.hexdigest()[:16]


def bundle(rawi: str, name: str, pack: dict) -> dict:
    """The published shape of a bundle from a pack bundle (build/pack/madinah15/{rawi}/{bundle}.json)."""
    from . import madd_place as P
    from .pack import PACK_SCHEMA
    from .stops import base_hash
    pages = {}
    for p in sorted(pack["pages"], key=int):
        pg = pack["pages"][p]
        pages[p] = {"base": base_hash(pg["view"]), "places": P.page_side(pg)}
    return {"schema": SCHEMA, "rawi": rawi, "layout": LAYOUT, "bundle": name, "pack": PACK_SCHEMA, "alifs": P.ALIFS,
            "pages": pages}


def _pack_bundles(packs: Path, ruwat: list[str]) -> list[tuple[str, str, Path]]:
    """(rāwī, bundle, file) of every pack bundle of the ruwāt, from the pack index. Fails for a rāwī with none."""
    idx = json.loads((packs / LAYOUT / "index.json").read_text())
    out = []
    for r in ruwat:
        got = sorted(k for k in idx["bundles"] if k.startswith(f"{r}/"))
        if not got:
            raise SystemExit(f"madd data: no pack bundles of {r} in {packs / LAYOUT / 'index.json'}")
        out += [(r, k.partition("/")[2], packs / LAYOUT / f"{k}.json") for k in got]
    return out


def build(ruwat: list[str], packs: Path = PACKS, out: Path = OUT, force: bool = False) -> dict:
    """Builds the bundles of `ruwat` whose pack bundle or whose code changed since the last build (or all: `force`), and
    writes the index of exactly those ruwāt. Bundles of other ruwāt are removed."""
    t0 = time.time()
    root = out / LAYOUT
    root.mkdir(parents=True, exist_ok=True)
    code = code_hash()
    sf = out / "state.json"
    st = json.loads(sf.read_text()) if sf.exists() and not force else {}
    kept = st.get("bundles", {}) if st.get("code") == code else {}
    state, index, built, pages = {}, {}, 0, 0
    for rawi, name, pf in _pack_bundles(packs, ruwat):
        key = f"{rawi}/{name}"
        raw = pf.read_bytes()
        f = root / rawi / f"{name}.json"
        was = kept.get(key)
        if was and was["pack"] == _sha(raw) and f.exists() and _sha(f.read_bytes()) == was["out"]:
            text = f.read_bytes()
        else:
            b = bundle(rawi, name, json.loads(raw))
            text = (_dump(b) + "\n").encode("utf-8")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(text)
            built += 1
        b_pages = sorted(int(p) for p in json.loads(text)["pages"])
        pages += len(b_pages)
        state[key] = {"pack": _sha(raw), "out": _sha(text)}
        index[key] = {"pages": b_pages, "bytes": len(text), "sha256": _sha(text)}
    for f in root.rglob("*.json"):   # (a rāwī no longer built, a bundle the packs no longer have)
        if f.name != "index.json" and f"{f.parent.name}/{f.stem}" not in index:
            f.unlink()
    (root / "index.json").write_text(json.dumps({"schema": SCHEMA, "layout": LAYOUT, "ruwat": list(ruwat), "bundles": index}, indent=1) + "\n")
    sf.write_text(json.dumps({"code": code, "bundles": state}, indent=1) + "\n")
    res = {"bundles": len(index), "bundles_built": built, "pages": pages, "bytes": sum(e["bytes"] for e in index.values()),
           "wall_seconds": round(time.time() - t0, 1)}
    (out / "build.json").write_text(json.dumps(res, indent=1) + "\n")
    return res


def problems(ruwat: list[str], packs: Path = PACKS, out: Path = OUT, sample: int = 3, seed: int = 5) -> tuple[list[str], int]:
    """What is wrong between the built madd data and the pack bundles beside it: (the problems, pages read again).

    The index: its schema, layout and pack schema; the ruwāt it lists (exactly `ruwat`); every pack bundle of them has
    its entry, with the file's bytes and sha256 and its pages as the pack bundle's. Each file: its rāwī, name, schema, pack
    schema and `alifs`; a page for every page of the pack bundle and none besides; each page's `base` the hash of the pack
    page's view. `sample` pages a rāwī (0: all) are placed again from the pack page and compared whole with the file's."""
    from . import madd_place as P
    from .pack import PACK_SCHEMA
    from .stops import base_hash
    bad: list[str] = []
    root = out / LAYOUT
    if not (root / "index.json").exists():
        return [f"{root / 'index.json'}: missing (build it: python3 -m render.madd_data build)"], 0
    idx = json.loads((root / "index.json").read_text())
    if idx.get("schema") != SCHEMA:
        bad.append(f"index: schema {idx.get('schema')}, this is {SCHEMA}")
    if idx.get("layout") != LAYOUT:
        bad.append(f"index: layout {idx.get('layout')}")
    if sorted(idx.get("ruwat", [])) != sorted(ruwat):
        bad.append(f"index: built for {idx.get('ruwat')}, wanted {list(ruwat)}")
    listed = idx.get("bundles", {})
    want = {f"{r}/{b}": f for r, b, f in _pack_bundles(packs, ruwat)}
    for key in sorted(set(listed) - set(want)):
        bad.append(f"{key}: in the index, no pack bundle of it")
    files = {str(f.relative_to(root)) for f in root.rglob("*.json")} - {"index.json"}
    for k in sorted(files - {f"{k}.json" for k in listed}):
        bad.append(f"{k}: a file the index does not list")
    rng = random.Random(seed)
    read: dict[str, list[int]] = {}
    for key, pf in sorted(want.items()):
        e = listed.get(key)
        if e is None:
            bad.append(f"{key}: no entry in the index")
            continue
        rawi = key.partition("/")[0]
        f = root / f"{key}.json"
        if not f.exists():
            bad.append(f"{key}: {f.name} missing")
            continue
        raw = f.read_bytes()
        if len(raw) != e["bytes"]:
            bad.append(f"{key}: {len(raw)} bytes, the index says {e['bytes']}")
        if _sha(raw) != e["sha256"]:
            bad.append(f"{key}: sha256 is not the index's")
        b = json.loads(raw)
        if (b["rawi"], b["bundle"], b["schema"], b["layout"]) != (rawi, key.partition("/")[2], SCHEMA, LAYOUT):
            bad.append(f"{key}: the file is {b['rawi']}/{b['bundle']} schema {b['schema']} layout {b['layout']}")
        if b["pack"] != PACK_SCHEMA:
            bad.append(f"{key}: made against pack schema {b['pack']}, the packs are {PACK_SCHEMA}")
        if b["alifs"] != P.ALIFS:
            bad.append(f"{key}: alifs {b['alifs']}, madd_place says {P.ALIFS}")
        pack = json.loads(pf.read_bytes())
        for p in sorted(set(pack["pages"]) - set(b["pages"]), key=int):
            bad.append(f"{key} page {p}: in the pack bundle, not in the madd data")
        for p in sorted(set(b["pages"]) - set(pack["pages"]), key=int):
            bad.append(f"{key} page {p}: in the madd data, not in the pack bundle")
        if e["pages"] != sorted(int(p) for p in b["pages"]):
            bad.append(f"{key}: the index lists pages {e['pages']}, the file has {sorted(int(p) for p in b['pages'])}")
        for p in sorted(set(pack["pages"]) & set(b["pages"]), key=int):
            h = base_hash(pack["pages"][p]["view"])
            if b["pages"][p]["base"] != h:
                bad.append(f"{key} page {p}: made against view {b['pages'][p]['base']}, the pack page's is {h}")
            read.setdefault(rawi, []).append((key, p))
    n = 0
    for rawi, ps in sorted(read.items()):
        for key, p in (rng.sample(ps, min(sample, len(ps))) if sample else ps):
            n += 1
            pack = json.loads(want[key].read_bytes())
            got = json.loads((root / f"{key}.json").read_bytes())["pages"][p]["places"]
            if got != P.page_side(pack["pages"][p]):
                bad.append(f"{key} page {p}: the places are not those the pack page gives")
    return bad, n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m render.madd_data", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--ruwat", nargs="+", default=list(MADD_RUWAT), help="ruwāt (default: MADD_RUWAT; `all`: the twenty)")
    b.add_argument("--force", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--ruwat", nargs="+", default=list(MADD_RUWAT))
    c.add_argument("--sample", type=int, default=3, help="pages per rāwī placed again from the packs (0: every page)")
    for x in (b, c):
        x.add_argument("--packs", default=str(PACKS))
        x.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    from mushaf_core.ruwat import RUWAT
    ruwat = list(RUWAT) if a.ruwat == ["all"] else a.ruwat
    if a.cmd == "build":
        print(json.dumps(build(ruwat, Path(a.packs), Path(a.out), a.force)))
        return 0
    bad, n = problems(ruwat, Path(a.packs), Path(a.out), a.sample)
    for x in bad[:40]:
        print(x)
    print(f"madd data check: {len(ruwat)} ruwāt, {n} pages placed again, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
