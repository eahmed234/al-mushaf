"""Madd data: for each page of a rāwī, the letter each of its madd rules puts its sign on, for the reader's madd signs
(docs/packs.md "Madd data"; docs/decisions.md "Marks, not bars" and "Madd lengths are three"). Beside the reading packs,
not in them: its own files and index, as the stop data's are.

    .venv/bin/python -m render.madd_data build [--ruwat …] [--layout NAME]
    .venv/bin/python -m render.madd_data check [--ruwat …] [--layout NAME] [--sample N]

Both do every page layout (`LAYOUTS`) by default, `--layout` one. The default layout is read from build/pack and written to
build/madd_data; another from build/{layout}/pack to build/{layout}/madd_data.

This module decides no reading. The places are render/madd_place.py's (a stated rule per kind, on the reading's own
text), read from the pack pages `./mushaf build` wrote: the page's words, and every variant of a word under another choice.
Every build writes every bundle, of all twenty ruwāt unless `--ruwat` names some.

**Output**, a layout's madd_data/ (published as its `madd/v1/`, docs/packs.md):

    {layout}/{rawi}/{bundle}.json   {"schema", "rawi", "layout", "bundle", "pack": the packs' schema (their index's),
                                      "alifs": {reading name: alifs},        (madd_place.ALIFS: qaṣr 1, tawassuṭ 2, ṭūl 3)
                                      "pages": {"N": {"base": sha16, "places": {slot: {text: [row, …]}}}}}
    {layout}/index.json              the build's record: per bundle its pages, bytes and sha256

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
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from mushaf_core.ruwat import RUWAT

ROOT = Path(__file__).resolve().parents[1]
JOBS = min(7, os.cpu_count() or 1)   # processes at once: a build of all twenty is some 45 s of work a layout

SCHEMA = 1          # madd/v1/
LAYOUTS = ("madinah15", "indopak13")   # the page layouts, the default first (engine/src/layout.rs LAYOUTS)


def build_of(layout: str) -> Path:
    """The folder a layout's build is in: build/ for the default, build/{layout}/ for another (engine/src/main.rs)."""
    return ROOT / "build" if layout == LAYOUTS[0] else ROOT / "build" / layout


def packs_of(layout: str) -> Path:
    return build_of(layout) / "pack"


def out_of(layout: str) -> Path:
    return build_of(layout) / "madd_data"


def _dump(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def base_hash(view: dict) -> str:
    """The first 16 hex digits of the sha256 of a pack page's view in canonical JSON (keys sorted, no spaces): what the
    stop data holds too (engine/src/stops.rs) and web/src/stops.ts `baseHash` computes."""
    return _sha(json.dumps(view, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))[:16]


def bundle(rawi: str, name: str, pack: dict, schema: int, layout: str = LAYOUTS[0]) -> dict:
    """The published shape of a bundle from a pack bundle of `layout` (`packs_of(layout)`/{layout}/{rawi}/{bundle}.json)
    of pack schema `schema`. Fails for a pack of another layout."""
    from . import madd_place as P
    if pack["layout"] != layout:
        raise SystemExit(f"madd data: {rawi}/{name} is a pack of {pack['layout']}, not of {layout}")
    pages, munfasil = {}, P.munfasil_of(pack["pages"].values())
    for p in sorted(pack["pages"], key=int):
        pg = pack["pages"][p]
        pages[p] = {"base": base_hash(pg["view"]), "places": P.page_side(pg, munfasil)}
    return {"schema": SCHEMA, "rawi": rawi, "layout": layout, "bundle": name, "pack": schema, "alifs": P.ALIFS,
            "pages": pages}


def _pack_bundles(packs: Path, ruwat: list[str], layout: str) -> tuple[int, list[tuple[str, str, Path]]]:
    """From the pack index: the packs' schema, and (rāwī, bundle, file) of every pack bundle of the ruwāt. Fails for a
    rāwī with none."""
    idx = json.loads((packs / layout / "index.json").read_text())
    out = []
    for r in ruwat:
        got = sorted(k for k in idx["bundles"] if k.startswith(f"{r}/"))
        if not got:
            raise SystemExit(f"madd data: no pack bundles of {r} in {packs / layout / 'index.json'}")
        out += [(r, k.partition("/")[2], packs / layout / f"{k}.json") for k in got]
    return idx["schema"], out


def _write(job: tuple[str, str, str, str, int, str]) -> tuple[str, dict]:
    """One bundle written (`build`, in a process of its own): its key, and its entry in the index."""
    rawi, name, pack, root, schema, layout = job
    b = bundle(rawi, name, json.loads(Path(pack).read_bytes()), schema, layout)
    text = (_dump(b) + "\n").encode("utf-8")
    f = Path(root) / rawi / f"{name}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(text)
    return f"{rawi}/{name}", {"pages": sorted(int(p) for p in b["pages"]), "bytes": len(text), "sha256": _sha(text)}


def _each(f, jobs: list) -> list:
    """`f` of every job, in order, over `JOBS` processes where there are enough of them to be worth it."""
    if len(jobs) < 50:
        return [f(j) for j in jobs]
    with ProcessPoolExecutor(JOBS) as ex:
        return list(ex.map(f, jobs, chunksize=8))


def build(ruwat: list[str], packs: Path | None = None, out: Path | None = None, layout: str = LAYOUTS[0]) -> dict:
    """Writes every bundle of `ruwat` for `layout` and the index of them. Bundles of other ruwāt are removed."""
    t0 = time.time()
    packs, out = packs or packs_of(layout), out or out_of(layout)
    root = out / layout
    root.mkdir(parents=True, exist_ok=True)
    schema, bundles = _pack_bundles(packs, ruwat, layout)
    index = dict(_each(_write, [(r, name, str(pf), str(root), schema, layout) for r, name, pf in bundles]))
    pages = sum(len(e["pages"]) for e in index.values())
    for f in root.rglob("*.json"):   # (a rāwī no longer built, a bundle the packs no longer have)
        if f.name != "index.json" and f"{f.parent.name}/{f.stem}" not in index:
            f.unlink()
    (root / "index.json").write_text(json.dumps({"schema": SCHEMA, "layout": layout, "ruwat": list(ruwat), "bundles": index}, indent=1) + "\n")
    return {"bundles": len(index), "pages": pages, "bytes": sum(e["bytes"] for e in index.values()),
            "wall_seconds": round(time.time() - t0, 1)}


def letterless(places) -> list[tuple[str, str, str]]:
    """(slot, rule, wajh) of every rule of a page's `places` that has no letter for its sign: its length would be chosen
    and nothing drawn. The plural mīm read with sukūn has no madd and no letter."""
    return [(slot, r["cat"], r["wajh"]) for slot, texts in places.items() for rs in texts.values() for r in rs
            if r["cp"] is None and (r["cat"], r["wajh"]) != ("silah_mim_hamza", "sukun")]


def unread(places) -> list[tuple[str, str]]:
    """(slot, text) of every word of a page's `places` with a maddah in its text that no row gives a length: the page would
    show the ordinary maddah there, which says tawassuṭ, for a length nobody read."""
    from . import madd_place as P
    return [(slot, text) for slot, texts in places.items() for text, rs in texts.items() if P.unread_maddahs(text, rs)]


def problems(ruwat: list[str], packs: Path | None = None, out: Path | None = None, sample: int = 3, seed: int = 5,
             layout: str = LAYOUTS[0]) -> tuple[list[str], int]:
    """What is wrong between a layout's built madd data and the pack bundles beside it: (the problems, pages read again).

    The index: its schema, layout and pack schema; the ruwāt it lists (exactly `ruwat`); every pack bundle of them has
    its entry, with the file's bytes and sha256 and its pages as the pack bundle's. Each file: its rāwī, name, schema, pack
    schema and `alifs`; a page for every page of the pack bundle and none besides; each page's `base` the hash of the pack
    page's view; no rule without a letter for its sign (`letterless`); no maddah without a length (`unread`). `sample` pages a rāwī (0: all) are placed again from the pack page and compared whole with the file's."""
    from . import madd_place as P
    bad: list[str] = []
    packs, out = packs or packs_of(layout), out or out_of(layout)
    root = out / layout
    if not (root / "index.json").exists():
        return [f"{root / 'index.json'}: missing (build it: python3 -m render.madd_data build)"], 0
    idx = json.loads((root / "index.json").read_text())
    if idx.get("schema") != SCHEMA:
        bad.append(f"index: schema {idx.get('schema')}, this is {SCHEMA}")
    if idx.get("layout") != layout:
        bad.append(f"index: layout {idx.get('layout')}")
    if sorted(idx.get("ruwat", [])) != sorted(ruwat):
        bad.append(f"index: built for {idx.get('ruwat')}, wanted {list(ruwat)}")
    listed = idx.get("bundles", {})
    schema, bundles = _pack_bundles(packs, ruwat, layout)
    want = {f"{r}/{b}": f for r, b, f in bundles}
    for key in sorted(set(listed) - set(want)):
        bad.append(f"{key}: in the index, no pack bundle of it")
    files = {str(f.relative_to(root)) for f in root.rglob("*.json")} - {"index.json"}
    for k in sorted(files - {f"{k}.json" for k in listed}):
        bad.append(f"{k}: a file the index does not list")
    rng = random.Random(seed)
    read: dict[str, list[int]] = {}
    held = _each(_held, [(key, str(pf), listed.get(key), str(root), schema, layout) for key, pf in sorted(want.items())])
    for key, faults, pages in held:
        bad += faults
        read.setdefault(key.partition("/")[0], []).extend((key, p) for p in pages)
    again: dict[str, list[str]] = {}
    for rawi, ps in sorted(read.items()):
        for key, p in (rng.sample(ps, min(sample, len(ps))) if sample else ps):
            again.setdefault(key, []).append(p)
    for faults in _each(_placed_again, [(key, str(want[key]), str(root / f"{key}.json"), ps) for key, ps in again.items()]):
        bad += faults
    return bad, sum(map(len, again.values()))


def _held(job: tuple[str, str, dict | None, str, int, str]) -> tuple[str, list[str], list[str]]:
    """One bundle's file held to its entry in the index and its pack bundle (`problems`): (its key, the faults, the pages both have)."""
    from . import madd_place as P
    key, pf, e, root, schema, layout = job
    if e is None:
        return key, [f"{key}: no entry in the index"], []
    bad: list[str] = []
    f = Path(root) / f"{key}.json"
    if not f.exists():
        return key, [f"{key}: {f.name} missing"], []
    raw = f.read_bytes()
    if len(raw) != e["bytes"]:
        bad.append(f"{key}: {len(raw)} bytes, the index says {e['bytes']}")
    if _sha(raw) != e["sha256"]:
        bad.append(f"{key}: sha256 is not the index's")
    b = json.loads(raw)
    if (b["rawi"], b["bundle"], b["schema"], b["layout"]) != (*key.split("/"), SCHEMA, layout):
        bad.append(f"{key}: the file is {b['rawi']}/{b['bundle']} schema {b['schema']} layout {b['layout']}")
    if b["pack"] != schema:
        bad.append(f"{key}: made against pack schema {b['pack']}, the packs are {schema}")
    if b["alifs"] != P.ALIFS:
        bad.append(f"{key}: alifs {b['alifs']}, madd_place says {P.ALIFS}")
    pack = json.loads(Path(pf).read_bytes())
    if pack["layout"] != layout:
        bad.append(f"{key}: the pack bundle is of {pack['layout']}, not of {layout}")
    for p in sorted(set(pack["pages"]) - set(b["pages"]), key=int):
        bad.append(f"{key} page {p}: in the pack bundle, not in the madd data")
    for p in sorted(set(b["pages"]) - set(pack["pages"]), key=int):
        bad.append(f"{key} page {p}: in the madd data, not in the pack bundle")
    if e["pages"] != sorted(int(p) for p in b["pages"]):
        bad.append(f"{key}: the index lists pages {e['pages']}, the file has {sorted(int(p) for p in b['pages'])}")
    both = sorted(set(pack["pages"]) & set(b["pages"]), key=int)
    for p in both:
        h = base_hash(pack["pages"][p]["view"])
        if b["pages"][p]["base"] != h:
            bad.append(f"{key} page {p}: made against view {b['pages'][p]['base']}, the pack page's is {h}")
        bad += [f"{key} page {p}: {slot} {cat} {wajh}: no letter for its sign" for slot, cat, wajh in letterless(b["pages"][p]["places"])]
        bad += [f"{key} page {p}: {slot} {text}: a maddah with no length" for slot, text in unread(b["pages"][p]["places"])]
    return key, bad, both


def _placed_again(job: tuple[str, str, str, list[str]]) -> list[str]:
    """The pages of one bundle placed again from their pack pages and compared whole with the file's."""
    from . import madd_place as P
    key, pf, f, ps = job
    pack, got = (json.loads(Path(x).read_bytes())["pages"] for x in (pf, f))
    munfasil = P.munfasil_of(pack.values())
    return [f"{key} page {p}: the places are not those the pack page gives" for p in ps if got[p]["places"] != P.page_side(pack[p], munfasil)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m render.madd_data", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--ruwat", nargs="+", default=list(RUWAT), help="ruwāt (default: the twenty)")
    c = sub.add_parser("check")
    c.add_argument("--ruwat", nargs="+", default=list(RUWAT))
    c.add_argument("--sample", type=int, default=3, help="pages per rāwī placed again from the packs (0: every page)")
    for x in (b, c):
        x.add_argument("--layout", choices=LAYOUTS, help="one page layout (default: every one)")
        x.add_argument("--packs", type=Path, help="with --layout: its pack/ folder")
        x.add_argument("--out", type=Path, help="with --layout: its madd_data/ folder")
    a = ap.parse_args(argv)
    if (a.packs or a.out) and not a.layout:
        ap.error("--packs and --out are one layout's: give --layout")
    wrong = 0
    for layout in [a.layout] if a.layout else LAYOUTS:
        if a.cmd == "build":
            print(json.dumps({"layout": layout, **build(a.ruwat, a.packs, a.out, layout)}))
            continue
        bad, n = problems(a.ruwat, a.packs, a.out, a.sample, layout=layout)
        for x in bad[:40]:
            print(f"{layout}: {x}")
        print(f"madd data check: {layout}: {len(a.ruwat)} ruwāt, {n} pages placed again, {len(bad)} problems")
        wrong += len(bad)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
