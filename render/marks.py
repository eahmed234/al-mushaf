"""The ḥizb and sajdah signs on the page, per rāwī: data/layout/signs.json, keyed by spine word id.

Source: KFGQPC's own prints (sources/kfgqpc/mirror/*/*Data*.json, the files data/layout/numbering.yaml names per rāwī,
tools/sources.tsv), whose verse texts carry three signs as characters:

- U+06DE ۞ (the rubʿ / ḥizb sign) as a token of its own before a word: recorded as that word (`hizb`, "the sign
  stands before this word"). Ḥafṣ's print has 199; the Maghribī and Abū ʿAmr prints more (they mark smaller parts).
- U+06E9 ۩ (the sajdah sign) after a word's last letter: recorded as that word (`sajdah`). Fifteen places in six prints,
  eleven in Warsh's and Qālūn's; the places themselves differ between prints (the verse, and the word, as each print
  has it).
- U+06E4 (KFGQPC's mark on each word under the line drawn over a sajdah's words): recorded as those words (`overline`).
  Warsh's and Qālūn's prints have none.

Nothing here is a reading: the places are where each print puts its signs, mapped onto the spine. A rāwī with a print
(the eight of numbering.yaml with a `source`) takes his print's places; the twelve without one take Ḥafṣ's print's,
the muṣḥaf whose line breaks every page uses (`own: false` in the file). The margin (ḥizb and juzʾ names) is not in
these sources: no margin data is recorded.

    python3 -m render.marks build     # derive, prove, write data/layout/signs.json and build/signs_proof.json
    python3 -m render.marks check     # the same proof, nothing written
    python3 -m render.marks prove-views OLD_DIR [NEW_DIR]   # schema 2 → 3: every item but the ḥizb signs drawn the same

Alignment: numbering.py's (the print's words and the spine's reduced to a consonantal skeleton, difflib per sūrah). A
sign on a word in an `equal` block, or in a `replace` block of equal length, maps to its spine word; a ḥizb sign on a
print token that is the first half of a spine word the print splits in two (al-Sūsī's أَوَ لَمۡ, three places: the
two tokens' skeleton equals the spine word's) maps to that word (`joined` in the proof); any other is `uncertain` and
the build stops. Proofs: (1) Ḥafṣ's print gives exactly the spine's own signs (the spine was built from
KFGQPC's Ḥafṣ text: `kind: hizb` items before word s:a:1, U+06E9 and U+06E4 clusters); (2) each print's counts of signs
in the file equal the counts mapped.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

from mushaf_core.paths import BUILD, DATA, SOURCES
from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import items, wid, words

from . import numbering
from .numbering import skel, spine_by_surah

OUT = DATA / "layout" / "signs.json"
PROOF = BUILD / "signs_proof.json"
HIZB, SAJDAH, OVERLINE = "۞", "۩", "ۤ"
# verse numbers and standalone pause signs are not words (numbering.NUM without the ḥizb sign, handled first)
NOT_WORD = re.compile("[٠-٩۰-۹]+|[ۖ-ۜ]")
KINDS = ("hizb", "sajdah", "overline")


def prints() -> dict[str, str]:
    """rāwī → his print's file (relative to sources/), for the ruwāt numbering.yaml gives a source."""
    return {r: e["source"]["file"] for r, e in numbering.table()["ruwat"].items() if e.get("source")}


def print_tokens(file: str) -> tuple[dict[int, list[dict]], dict[str, int]]:
    """sūrah → the print's words in order, each {"w": text, "hizb"?, "sajdah"?, "overline"?}; and the file's raw sign
    counts. A ḥizb sign goes to the next word (across a verse or sūrah end if need be)."""
    d = json.loads((SOURCES / file).read_text(encoding="utf-8"))
    sk = "sura_no" if "sura_no" in d[0] else "sora"
    out: dict[int, list[dict]] = {}
    raw = {"hizb": 0, "sajdah": 0, "overline": 0}
    pending = False
    for a in d:
        t = a["aya_text"]
        raw["hizb"] += t.count(HIZB)
        raw["sajdah"] += t.count(SAJDAH)
        for tok in t.replace("\xa0", " ").split():
            if tok == HIZB:
                pending = True
                continue
            if HIZB in tok:
                raise ValueError(f"{file}: a ḥizb sign inside a token {tok!r} ({a[sk]}:{a['aya_no']})")
            if NOT_WORD.fullmatch(tok):
                continue
            w = {"w": tok}
            if pending:
                w["hizb"] = True
                pending = False
            if SAJDAH in tok:
                w["sajdah"] = True
            if OVERLINE in tok:
                w["overline"] = True
                raw["overline"] += 1
            out.setdefault(int(a[sk]), []).append(w)
    if pending:
        raise ValueError(f"{file}: a ḥizb sign after the last word")
    return out, raw


def derive(file: str) -> dict:
    """The print's signs on the spine: {"hizb": [slots], "sajdah": [...], "overline": [...], "uncertain": [...],
    "raw": counts in the file}."""
    import difflib
    toks, raw = print_tokens(file)
    sw = words()
    res: dict = {k: [] for k in KINDS}
    res["uncertain"], res["joined"] = [], []
    for s, kw in sorted(toks.items()):
        if not any(k in w for w in kw for k in KINDS):
            continue
        sp = spine_by_surah()[s]
        a = [skel(w["w"]) for w in kw]
        b = [skel(sw[x]) for x in sp]
        m: dict[int, int] = {}
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
                for k in range(i2 - i1):
                    m[i1 + k] = j1 + k
        for i, w in enumerate(kw):
            for k in KINDS:
                if not w.get(k):
                    continue
                j = m.get(i)
                # a spine word the print writes as two tokens (al-Sūsī's أَوَ لَمۡ): the first token, unaligned, joined
                # to the next one, aligned, has that word's skeleton
                if j is None and k == "hizb" and i + 1 in m and i + 1 < len(kw) \
                        and skel(w["w"] + kw[i + 1]["w"]) == b[m[i + 1]]:
                    j = m[i + 1]
                    res["joined"].append({"surah": s, "kind": k, "slot": sp[j]})
                if j is None:
                    res["uncertain"].append({"surah": s, "kind": k, "kfgqpc": w["w"], "index": i})
                    continue
                res[k].append(sp[j])
    order = {w: n for n, w in enumerate(sw)}
    for k in KINDS:
        res[k].sort(key=order.__getitem__)
    res["raw"] = raw
    return res


def spine_signs() -> dict[str, list[str]]:
    """The spine's own signs (from KFGQPC's Ḥafṣ text, tools/build_spine.py): the word after each `hizb` item, the
    words with a U+06E9 or U+06E4 cluster."""
    out: dict[str, list[str]] = {k: [] for k in KINDS}
    prev_hizb = False
    for it in items():
        if it["kind"] == "hizb":
            prev_hizb = True
            continue
        if it["kind"] != "word":
            continue
        if prev_hizb:
            out["hizb"].append(it["id"])
            prev_hizb = False
        cps = " ".join(c["cps"] for c in it["clusters"]).split()
        if "U+06E9" in cps:
            out["sajdah"].append(it["id"])
        if "U+06E4" in cps:
            out["overline"].append(it["id"])
    return out


def build() -> tuple[dict, dict]:
    """(the data file, the proof). Raises if a proof fails."""
    ps = prints()
    by_file: dict[str, dict] = {}
    proof: dict = {"prints": {}, "failures": []}
    for r, f in ps.items():
        if f not in by_file:
            by_file[f] = derive(f)
        d = by_file[f]
        counts = {k: len(d[k]) for k in KINDS}
        proof["prints"][r] = {"file": f, "counts": counts, "raw": d["raw"], "uncertain": d["uncertain"],
                               "joined": d["joined"]}
        if d["uncertain"]:
            proof["failures"].append(f"{r}: {len(d['uncertain'])} signs on words not aligned")
        if counts != d["raw"]:
            proof["failures"].append(f"{r}: mapped {counts} != in the file {d['raw']}")
    sp = spine_signs()
    h = by_file[ps["hafs"]]
    proof["hafs_equals_spine"] = {k: h[k] == sp[k] for k in KINDS}
    if not all(proof["hafs_equals_spine"].values()):
        proof["failures"].append(f"Ḥafṣ's print != the spine's signs: {proof['hafs_equals_spine']}")
    # where the prints differ from Ḥafṣ's (for the report)
    proof["differs_from_hafs"] = {}
    for r, f in ps.items():
        d = by_file[f]
        proof["differs_from_hafs"][r] = {k: {"only_print": [x for x in d[k] if x not in set(h[k])],
                                             "only_hafs": [x for x in h[k] if x not in set(d[k])]} for k in ("sajdah",)}
    data = {
        "about": ("Ḥizb (U+06DE), sajdah (U+06E9) and sajdah-overline (U+06E4) places per KFGQPC print, as spine word ids: "
                  "`hizb` the word the sign stands before, `sajdah` the word the sign follows, `overline` the words under "
                  "the line. Built by `python3 -m render.marks build` from the files named; a rāwī with no print takes "
                  "Ḥafṣ's (own: false). No text of the sources is recorded."),
        "prints": {f: {k: by_file[f][k] for k in KINDS} for f in sorted(by_file)},
        "ruwat": {r: {"print": ps.get(r, ps["hafs"]), "own": r in ps} for r in RUWAT},
    }
    if proof["failures"]:
        raise SystemExit("render.marks: proof failed:\n  " + "\n  ".join(proof["failures"]))
    return data, proof


# --- reading the data file ------------------------------------------------------------------------

_DATA: dict | None = None


def table() -> dict:
    global _DATA
    if _DATA is None:
        _DATA = json.loads(OUT.read_text(encoding="utf-8"))
    return _DATA


def signs(rawi: str) -> dict[str, frozenset[str]]:
    """kind → the slots of `rawi`'s print with that sign."""
    e = table()["ruwat"][rawi]
    p = table()["prints"][e["print"]]
    return {k: frozenset(p[k]) for k in KINDS}


def source(rawi: str) -> dict:
    """{"file", "own"}: the print a rāwī's signs come from."""
    e = table()["ruwat"][rawi]
    return {"file": e["print"], "own": e["own"]}


def prove_views(old_dir, new_dir) -> dict:
    """Schema 2 → 3 over two exports of the same pages (old: schema 2, new: schema 3): per line, the items other than
    "hizb" are the same, each word item drawn the same (`render.page.drawn_item`, without `overline`; `hafs` compared
    without its signs where the word has a text of its own), except a word
    whose sajdah sign the rāwī's print places otherwise than the spine (listed); the "hizb" items are the print's."""
    from pathlib import Path

    from .page import bare, drawn_item
    old_dir, new_dir = Path(old_dir), Path(new_dir)
    res = {"files": 0, "lines": 0, "items": 0, "hizb_items": 0, "sajdah_changed": [], "failures": []}
    sp = spine_signs()
    for f in sorted(new_dir.glob("*_p*.json")):
        o = old_dir / f.name
        if not o.exists():
            continue
        a, b = json.loads(o.read_text(encoding="utf-8")), json.loads(f.read_text(encoding="utf-8"))
        res["files"] += 1
        sig = signs(b["rawi"])
        moved = (sig["sajdah"] ^ frozenset(sp["sajdah"]))
        for la, lb in zip(a["lines"], b["lines"]):
            res["lines"] += 1
            if la.get("type") != lb.get("type"):
                res["failures"].append(f"{f.name} line {la['n']}: type")
                continue
            ia = la.get("items", [])
            ib = [x for x in lb.get("items", []) if x["t"] != "hizb"]
            for x in lb.get("items", []):
                if x["t"] == "hizb":
                    res["hizb_items"] += 1
                    if x["slot"] not in sig["hizb"]:
                        res["failures"].append(f"{f.name}: ḥizb at {x['slot']} not the print's")
            if len(ia) != len(ib):
                res["failures"].append(f"{f.name} line {la['n']}: {len(ia)} items → {len(ib)}")
                continue
            for x, y in zip(ia, ib):
                res["items"] += 1
                if x["t"] == "word":
                    # `hafs` (Ḥafṣ's text, drawn only for a word with none) is given without its signs since
                    # schema 3, as without its pause sign since schema 2: compared bare where the word has a text
                    dx, dy = drawn_item(x), {k: v for k, v in drawn_item(y).items() if k != "overline"}
                    if x.get("text") is not None and "hafs" in dx:
                        dx = {**dx, "hafs": bare(dx["hafs"])}
                    if dx != dy:
                        if y["slot"] in moved:
                            res["sajdah_changed"].append(f"{b['rawi']} {y['slot']}")
                        else:
                            res["failures"].append(f"{f.name} {y['slot']}: drawn differently")
                elif x != y:
                    res["failures"].append(f"{f.name} {x.get('slot')}: {x['t']} item differs")
        for k in ("rules", "notes", "ayah_count", "ref"):
            if a[k] != b[k]:
                res["failures"].append(f"{f.name}: {k} differs")
    return res


def dumps(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["build", "check", "prove-views"])
    ap.add_argument("dirs", nargs="*", help="prove-views: OLD_DIR [NEW_DIR (default build/page/madinah15)]")
    a = ap.parse_args(argv)
    if a.cmd == "prove-views":
        new = a.dirs[1] if len(a.dirs) > 1 else BUILD / "page" / "madinah15"
        r = prove_views(a.dirs[0], new)
        print(f"{r['files']} views, {r['lines']} lines, {r['items']} items the same; {r['hizb_items']} ḥizb items "
              f"(all the print's); sajdah moved by the print: {len(r['sajdah_changed'])} {sorted(set(r['sajdah_changed']))}; "
              f"failures {len(r['failures'])}")
        for x in r["failures"][:20]:
            print("FAIL", x)
        sys.exit(1 if r["failures"] else 0)
    data, proof = build()
    for r, p in proof["prints"].items():
        print(f"{r:13} {p['file']:45} hizb {p['counts']['hizb']:3}  sajdah {p['counts']['sajdah']:2}  "
              f"overline {p['counts']['overline']:2}  uncertain {len(p['uncertain'])}")
    print("Ḥafṣ's print equals the spine's signs:", proof["hafs_equals_spine"])
    if a.cmd == "build":
        OUT.write_text(dumps(data), encoding="utf-8")
        PROOF.parent.mkdir(parents=True, exist_ok=True)
        PROOF.write_text(json.dumps(proof, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(DATA.parent)} and {PROOF.relative_to(BUILD.parent)}")
    elif json.loads(OUT.read_text(encoding="utf-8")) != data:
        print(f"{OUT.name} differs from a fresh build", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
