"""Madd data: for each page of a rāwī, the letter each of its madd rules puts its sign on, for the reader's madd signs
(docs/packs.md "Madd data"; docs/decisions.md "Marks, not bars" and "Madd lengths are three"). Beside the reading packs,
not in them: its own files and index, as the stop data's are.

    .venv/bin/python -m render.madd_data build [--ruwat …]
    .venv/bin/python -m render.madd_data check [--ruwat …] [--sample N]

This module decides no reading. The places are render/madd_place.py's (a stated rule per kind, on the reading's own
text), read from the pack pages `./mushaf build` wrote: the page's words, and every variant of a word under another choice.
Every build writes every bundle.

**Output**, build/madd_data/ (published as `madd/v1/`, docs/packs.md):

    madinah15/{rawi}/{bundle}.json   {"schema", "rawi", "layout", "bundle", "pack": the packs' schema (their index's),
                                      "alifs": {reading name: alifs},        (madd_place.ALIFS: qaṣr 1, tawassuṭ 2, ṭūl 3)
                                      "pages": {"N": {"base": sha16, "places": {slot: {text: [row, …]}}}}}
    madinah15/index.json             the build's record: per bundle its pages, bytes and sha256

A row is `{"i", "cat", "wajh", "cp"}`: the index of the rule among the word's rules (None: a length no rule of the word
names, the lāzim's and the ṣilah's; madd_place.py `text_places`), its kind and reading, and the letter's [start, end) code points in that text (None where the rule has no letter: the reader draws nothing there).
`{"alifs", "places"}` of a page is the reader's `MaddSide` (web/src/madd.ts). `base`: `base_hash` of the pack page's
default view, the pack page these places were made against; a reader draws no sign where its pack page's view has
another hash.
Items with no text are left out.
"""
from __future__ import annotations

import argparse
import hashlib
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
def _dump(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def base_hash(view: dict) -> str:
    """The first 16 hex digits of the sha256 of a pack page's view in canonical JSON (keys sorted, no spaces): what the
    stop data holds too (engine/src/stops.rs) and web/src/stops.ts `baseHash` computes."""
    return _sha(json.dumps(view, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))[:16]


def bundle(rawi: str, name: str, pack: dict, schema: int) -> dict:
    """The published shape of a bundle from a pack bundle (build/pack/madinah15/{rawi}/{bundle}.json) of pack schema
    `schema`."""
    from . import madd_place as P
    pages, munfasil = {}, P.munfasil_of(pack["pages"].values())
    for p in sorted(pack["pages"], key=int):
        pg = pack["pages"][p]
        pages[p] = {"base": base_hash(pg["view"]), "places": P.page_side(pg, munfasil)}
    return {"schema": SCHEMA, "rawi": rawi, "layout": LAYOUT, "bundle": name, "pack": schema, "alifs": P.ALIFS,
            "pages": pages}


def _pack_bundles(packs: Path, ruwat: list[str]) -> tuple[int, list[tuple[str, str, Path]]]:
    """From the pack index: the packs' schema, and (rāwī, bundle, file) of every pack bundle of the ruwāt. Fails for a
    rāwī with none."""
    idx = json.loads((packs / LAYOUT / "index.json").read_text())
    out = []
    for r in ruwat:
        got = sorted(k for k in idx["bundles"] if k.startswith(f"{r}/"))
        if not got:
            raise SystemExit(f"madd data: no pack bundles of {r} in {packs / LAYOUT / 'index.json'}")
        out += [(r, k.partition("/")[2], packs / LAYOUT / f"{k}.json") for k in got]
    return idx["schema"], out


def build(ruwat: list[str], packs: Path = PACKS, out: Path = OUT) -> dict:
    """Writes every bundle of `ruwat` and the index of them. Bundles of other ruwāt are removed."""
    t0 = time.time()
    root = out / LAYOUT
    root.mkdir(parents=True, exist_ok=True)
    schema, bundles = _pack_bundles(packs, ruwat)
    index, pages = {}, 0
    for rawi, name, pf in bundles:
        b = bundle(rawi, name, json.loads(pf.read_bytes()), schema)
        text = (_dump(b) + "\n").encode("utf-8")
        f = root / rawi / f"{name}.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text)
        b_pages = sorted(int(p) for p in b["pages"])
        pages += len(b_pages)
        index[f"{rawi}/{name}"] = {"pages": b_pages, "bytes": len(text), "sha256": _sha(text)}
    for f in root.rglob("*.json"):   # (a rāwī no longer built, a bundle the packs no longer have)
        if f.name != "index.json" and f"{f.parent.name}/{f.stem}" not in index:
            f.unlink()
    (root / "index.json").write_text(json.dumps({"schema": SCHEMA, "layout": LAYOUT, "ruwat": list(ruwat), "bundles": index}, indent=1) + "\n")
    return {"bundles": len(index), "pages": pages, "bytes": sum(e["bytes"] for e in index.values()),
            "wall_seconds": round(time.time() - t0, 1)}


def letterless(places) -> list[tuple[str, str, str]]:
    """(slot, rule, wajh) of every rule of a page's `places` that has no letter for its sign: its length would be chosen
    and nothing drawn."""
    return [(slot, r["cat"], r["wajh"]) for slot, texts in places.items() for rs in texts.values() for r in rs if r["cp"] is None]


def unread(places) -> list[tuple[str, str]]:
    """(slot, text) of every word of a page's `places` with a maddah in its text that no row gives a length: the page would
    show the ordinary maddah there, which says tawassuṭ, for a length nobody read."""
    from . import madd_place as P
    return [(slot, text) for slot, texts in places.items() for text, rs in texts.items() if P.unread_maddahs(text, rs)]


def problems(ruwat: list[str], packs: Path = PACKS, out: Path = OUT, sample: int = 3, seed: int = 5) -> tuple[list[str], int]:
    """What is wrong between the built madd data and the pack bundles beside it: (the problems, pages read again).

    The index: its schema, layout and pack schema; the ruwāt it lists (exactly `ruwat`); every pack bundle of them has
    its entry, with the file's bytes and sha256 and its pages as the pack bundle's. Each file: its rāwī, name, schema, pack
    schema and `alifs`; a page for every page of the pack bundle and none besides; each page's `base` the hash of the pack
    page's view; no rule without a letter for its sign (`letterless`); no maddah without a length (`unread`). `sample` pages a rāwī (0: all) are placed again from the pack page and compared whole with the file's."""
    from . import madd_place as P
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
    schema, bundles = _pack_bundles(packs, ruwat)
    want = {f"{r}/{b}": f for r, b, f in bundles}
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
        if b["pack"] != schema:
            bad.append(f"{key}: made against pack schema {b['pack']}, the packs are {schema}")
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
            bad += [f"{key} page {p}: {slot} {cat} {wajh}: no letter for its sign" for slot, cat, wajh in letterless(b["pages"][p]["places"])]
            bad += [f"{key} page {p}: {slot} {text}: a maddah with no length" for slot, text in unread(b["pages"][p]["places"])]
            read.setdefault(rawi, []).append((key, p))
    n = 0
    for rawi, ps in sorted(read.items()):
        for key, p in (rng.sample(ps, min(sample, len(ps))) if sample else ps):
            n += 1
            pack = json.loads(want[key].read_bytes())
            munfasil = P.munfasil_of(pack["pages"].values())
            got = json.loads((root / f"{key}.json").read_bytes())["pages"][p]["places"]
            if got != P.page_side(pack["pages"][p], munfasil):
                bad.append(f"{key} page {p}: the places are not those the pack page gives")
    return bad, n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m render.madd_data", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--ruwat", nargs="+", default=list(MADD_RUWAT), help="ruwāt (default: MADD_RUWAT; `all`: the twenty)")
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
        print(json.dumps(build(ruwat, Path(a.packs), Path(a.out))))
        return 0
    bad, n = problems(ruwat, Path(a.packs), Path(a.out), a.sample)
    for x in bad[:40]:
        print(x)
    print(f"madd data check: {len(ruwat)} ruwāt, {n} pages placed again, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
