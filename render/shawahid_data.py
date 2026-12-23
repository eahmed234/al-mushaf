"""The shawāhid: which verse of al-Shāṭibiyyah or the Durrah gives each ruling, for the reader.

    python3 -m render.shawahid_data build     check the data and write build/shawahid/shawahid.json
    python3 -m render.shawahid_data check     check the data only

Both hold the rules to what the site shows, so they come after `./mushaf build`.

Read from data/matn (the two poems) and data/shawahid (`farsh.yaml` by word, `usul.yaml` by rule; schemas in docs/data.md), both
edited by hand. Published by web/scripts/assets.mjs as `shawahid/v1/…`, read by web/src/shawahid.ts, which says how a reader's verse
is found: al-Shāṭibiyyah's for the seven; for Abū Jaʿfar, Yaʿqūb and Khalaf the Durrah's, and where it is silent of him his aṣl's.

**Output**:

    {"schema": 1,
     "poems": {"shatibiyyah": [[first half, second half], …], "durrah": […]},
     "farsh": {"2:9:6": [[445], {"abu_jafar": [62], "yaqub": [62]}]},
     "usul": {rule: {"shatibiyyah": [entry…], "durrah": [entry…], "silent": [rāwī…]}}}

An entry is {"verses": […]} with what narrows it, each left out where it does not: `readers` (ruwāt), `wujuh`, `words`, and `but_wujuh`,
`but_words`.
"""
from __future__ import annotations

import argparse
import collections
import functools
import glob
import json
import os
import re
import sys
from concurrent.futures import Executor, ProcessPoolExecutor
from pathlib import Path

from mushaf_core import yamlio
from mushaf_core.paths import DATA, ROOT
from mushaf_core.ruwat import QARI, RUWAT, SEVEN

OUT = ROOT / "build/shawahid/shawahid.json"
SCHEMA = 1
VERSES = {"shatibiyyah": 1173, "durrah": 241}
ASL = {"abu_jafar": "nafi", "yaqub": "abu_amr", "khalaf_ashir": "hamzah"}        # the Durrah's imāms, and whom each is held to
HELD = {"abu_jafar": ("qalun", "warsh"), "yaqub": ("duri_abuamr", "susi"), "khalaf_ashir": ("khalaf_an_hamzah",)}
# ^ whose verse stands for him where the Durrah is silent: Khalaf is held to his own narration from Ḥamzah, not to Khallād's (idah 43)
NARROW = ("readers", "wujuh", "words", "but_wujuh", "but_words")          # (and `note`, for whoever edits the file)
FEATURE = "farsh_feature"      # the rule of a farsh word's own mark (ishmām, ikhtilās): its verse is the word's
SLOT = re.compile(r"\d+:\d+:\d+")


def load() -> dict:
    """{"matn": {poem: file}, "farsh": rows, "usul": {rule: row}} as written."""
    def read(p):
        return yamlio.safe_load((DATA / p).read_text(encoding="utf-8"))
    return {"matn": {p: read(f"matn/{p}.yaml") for p in VERSES}, "farsh": read("shawahid/farsh.yaml"), "usul": read("shawahid/usul.yaml")}


@functools.cache
def farsh_places() -> list[dict]:
    """The farsh places: {id: "002#0", slots, words, cites: {book: pages}, readings: [(text, readers)], differ, departs, agreed}.
    `differ`: do the seven read it in more than one way (then al-Shāṭibiyyah has a verse for it)? `departs`: the imāms of the Durrah
    who do not read as their aṣl (then the Durrah has one). `agreed`: the slots of the place where the seven read as one though they differ at another. All from the words as read (data/farsh_text), not from what a book says."""
    three = {i: (*QARI[i], *QARI[a]) for i, a in ASL.items()}
    out = []
    for f in sorted((DATA / "farsh_books").glob("*.yaml")):
        t = DATA / "farsh_text" / f.name
        text = yamlio.safe_load(t.read_text(encoding="utf-8")) if t.exists() else {}
        for k, p in enumerate(yamlio.safe_load(f.read_text(encoding="utf-8")) or []):
            cites = collections.defaultdict(set)
            for o in p["options"]:
                m = re.match(r"(\w[\w-]*) (\d+)(?:-(\d+))?", str(o.get("cite") or ""))
                if m:
                    cites[m.group(1)] |= set(range(int(m.group(2)), int(m.group(3) or m.group(2)) + 1))
            by: dict[str, set[tuple[str, int]]] = collections.defaultdict(set)
            readings = []
            for s in p["place"]:
                for i, g in enumerate((text.get(s) or {}).get("groups") or ()):
                    who = [*g["readers"], *(g.get("khulf") or [])]
                    for r in who:
                        by[r].add((s, i))
                    if s == p["place"][0]:
                        readings.append((g["text"] + "".join(f" ({x})" for x in [(g.get("feature") or {}).get("name")] if x), sorted(set(who))))
            if by:
                departs = [i for i, rs in three.items() if len({frozenset(by[r]) for r in rs}) > 1]
            else:                                    # an uṣūl table gives the reading here: told from the options
                for i, o in enumerate(p["options"]):
                    for r in o["readers"]:
                        by[r].add(("", i))
                    readings.append((o["reading"], o["readers"]))
                departs = [i for i, rs in three.items() if any(str(o.get("cite")).startswith("idah") and set(rs[:2]) & set(o["readers"]) for o in p["options"])]
            out.append({"id": f"{f.stem}#{k}", "slots": p["place"], "words": p["words"], "cites": dict(cites), "readings": readings,
                        "differ": len({frozenset(by[r]) for r in SEVEN}) > 1, "departs": departs,
                        "agreed": [s for s in p["place"] if any(by.values()) and s in text and len({frozenset(x for x in by[r] if x[0] == s) for r in SEVEN}) == 1]})
    return out


def ruwat(names: list[str]) -> list[str]:
    """Ruwāt from ruwāt and imāms."""
    return [r for n in names for r in (QARI.get(n) or [n])]


def farsh_by_word(rows: list[dict]) -> dict[str, list]:
    """{slot: [al-Shāṭibiyyah's verses, {imām: the Durrah's}]}; a word two rows speak of has the verses of both."""
    out: dict[str, list] = {}
    for r in rows:
        for s in r["places"]:
            shat, durr = out.setdefault(s, [[], {}])
            shat += [v for v in r.get("shatibiyyah") or [] if v not in shat]
            for i, vs in (r.get("durrah") or {}).items():
                durr.setdefault(i, []).extend(v for v in vs if v not in durr.get(i, []))
    for shat, durr in out.values():
        shat.sort()
        for vs in durr.values():
            vs.sort()
    return out


def problems(d: dict, places: list[dict] | None = None) -> list[str]:
    """What is wrong with the data as loaded, one line each. `places`: farsh_places(), to hold the farsh to what is read."""
    out = []

    def verses(where, poem, vs):
        if not isinstance(vs, list) or not all(isinstance(v, int) and 1 <= v <= VERSES[poem] for v in vs):
            out.append(f"{where}: not verses of the {VERSES[poem]} of {poem}: {vs}")
        elif vs != sorted(set(vs)):
            out.append(f"{where}: verses out of order or twice: {vs}")

    for poem, n in VERSES.items():
        v = d["matn"][poem]["verses"]
        if list(v) != list(range(1, n + 1)) or not all(len(x) == 2 and all(h.strip() for h in x) for x in v.values()):
            out.append(f"data/matn/{poem}.yaml: not verses 1 to {n}, each with its two halves")
    for r in d["farsh"]:
        where = f"farsh {r['places'][0]} {r['word']}"
        if bad := [s for s in r["places"] if not SLOT.fullmatch(s)] + [k for k in r if k not in ("word", "places", "shatibiyyah", "durrah")]:
            out.append(f"{where}: {bad}")
        if "shatibiyyah" in r:
            verses(where, "shatibiyyah", r["shatibiyyah"])
        for i, vs in (r.get("durrah") or {}).items():
            if i not in ASL:
                out.append(f"{where}: {i} is not an imām of the Durrah")
            verses(where, "durrah", vs)
    if places is not None:
        by = farsh_by_word(d["farsh"])
        known = {s for p in places for s in p["slots"]}
        out += [f"farsh {s}: no farsh place holds this word (data/farsh_books)" for s in by if s not in known]
        for p in places:
            for s in p["slots"]:
                shat, durr = by.get(s, ([], {}))
                if p["differ"] and s not in p["agreed"] and not shat:
                    out.append(f"farsh {s} {p['words']}: the seven differ here and no verse of al-Shāṭibiyyah is given")
                out += [f"farsh {s} {p['words']}: {i} leaves his aṣl here and `durrah` does not name him" for i in p["departs"] if i not in durr]
    for rule, r in d["usul"].items():
        if "none" in r and isinstance(r["none"], str):
            if len(r) > 1:
                out.append(f"usul {rule}: `none` and verses too")
            continue
        for poem in VERSES:
            for e in r.get(poem) or []:
                where = f"usul {rule}"
                verses(where, poem, e.get("verses"))
                if bad := [k for k in e if k not in ("verses", "note", *NARROW)] + [w for k in ("words", "but_words") for w in e.get(k) or [] if not SLOT.fullmatch(w)]:
                    out.append(f"{where}: {bad}")
                rs = ruwat(e.get("readers") or [])
                if bad := [x for x in rs if x not in RUWAT or (x in SEVEN) != (poem == "shatibiyyah")]:
                    out.append(f"{where}: not readers of {poem}: {bad}")
        if bad := [k for k in r if k not in (*VERSES, "silent", "none")] + [x for x in ruwat(r.get("silent") or []) if x not in RUWAT or x in SEVEN]:
            out.append(f"usul {rule}: {bad}")
        for e in r.get("none") or []:
            if not e.get("why") or [k for k in e if k not in ("why", "note", *NARROW)]:
                out.append(f"usul {rule}: `none` wants a `why`, and only what narrows it beside: {e}")
    return out


def bundle(d: dict) -> dict:
    usul = {}
    for rule, r in d["usul"].items():
        if isinstance(r.get("none"), str):
            continue
        row = {p: [{k: ruwat(v) if k == "readers" else v for k, v in e.items() if k != "note"} for e in r[p]] for p in VERSES if r.get(p)}
        usul[rule] = {**row, **({"silent": ruwat(r["silent"])} if r.get("silent") else {})}
    return {"schema": SCHEMA, "poems": {p: list(d["matn"][p]["verses"].values()) for p in VERSES}, "farsh": farsh_by_word(d["farsh"]), "usul": usul}


def rulings() -> dict[str, dict]:
    """Every uṣūl ruling the site shows with a cite, from what ./mushaf build made: {rule: {label, wujuh: {wajh: {cite: readers}},
    words: {slot: {word, wujuh}}}}. A rule is a key's category; `form:X`, `start:X`, `ends:X`, `ways:X`, `resume:`, `stopopt:X` are
    the stop panel's; `rel:X` a row of the relation, one name for the rows that differ only in their place (the names
    web/src/demo.ts asks with). The farsh is not here."""
    out: dict[str, dict] = {}

    def add(rule, label, wajh, cites, rawi, slot=None, word=None):
        d = out.setdefault(rule, {"label": "", "wujuh": {}, "words": {}})
        d["label"] = d["label"] or label or ""
        w = d["words"].setdefault(slot, {"word": word, "wujuh": {}})["wujuh"] if slot else d["wujuh"]
        for c in cites:
            w.setdefault(wajh, {}).setdefault(re.sub(r" \(.*", "", c), set()).add(rawi)

    for f in sorted((ROOT / "build/pack/options").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for k in d["keys"]:
            if k["kind"] == "farsh":
                continue
            rule, _, slot = k["key"].partition("@")
            for w in k["wujuh"]:
                add(rule, " — ".join(x for x in (k.get("label"), k.get("sublabel")) if x), w["wajh"], w["cites"], d["rawi"], slot or None, k.get("word"))
        for r in (d.get("relations") or {}).get("rows", []):
            add("rel:" + re.sub(r"(_\d+)+$", "", r["id"]), "what may be read with what", "", r["cite"], d["rawi"])
    for f in sorted((ROOT / "build/stop/madinah15").glob("*/*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for pg in d["pages"].values():
            for s in pg["stops"].values():
                fs = s.get("f") or []
                for x, rules in zip(fs, form_rules([x[0] for x in fs])):
                    if x[1] and len(rules) == 1:
                        add(rules[0], (d["labels"].get(x[0]) or {}).get("en"), "", x[1], d["rawi"])
                for x in s.get("n") or []:
                    add("start:" + x[0], ((d.get("starts") or {}).get(x[0]) or {}).get("en"), "", x[1], d["rawi"])
                for x in s.get("r") or []:
                    if x:
                        add("resume:", "after a stop, starting again before the word stopped on", "", x[2], d["rawi"])
                if s.get("o"):
                    for v in s["o"][1]:
                        add("stopopt:" + s["o"][0].split("@")[0], "read so only at a stop", v[0], v[1], d["rawi"])
        for w in d.get("ways") or []:
            add("ways:" + (w[2] or "plain"), (d.get("why") or {}).get(w[2]) or "sukūn, ishmām, rawm at a stop", "", w[3], d["rawi"])
        for k, v in (d.get("ends") or {}).items():
            add("ends:" + k, v["en"], "", v["cites"], d["rawi"])
    return out


def fits(e: dict, rawi: str, wajh: str, slot: str | None) -> bool:
    """Does an entry speak of this reader, way and word? (web/src/shawahid.ts `fits`)"""
    return ((rawi in e["readers"] if "readers" in e else True) and (wajh in e["wujuh"] if "wujuh" in e and wajh else True)
            and wajh not in e.get("but_wujuh", ()) and (slot in e["words"] if "words" in e else True) and slot not in e.get("but_words", ()))


def shahid(row: dict, rawi: str, wajh: str = "", slot: str | None = None) -> tuple[str, list[int], bool] | None:
    """(poem, verses, is it his aṣl's) for one reader, way and word of a rule of the bundle; None where no verse gives it."""
    def of(poem, r):
        return sorted({v for e in row.get(poem, ()) if fits(e, r, wajh, slot) for v in e["verses"]})
    if rawi in SEVEN:
        return ("shatibiyyah", vs, False) if (vs := of("shatibiyyah", rawi)) else None
    if vs := of("durrah", rawi):
        return "durrah", vs, False
    imam = next(i for i in ASL if rawi in QARI[i])
    if rawi in row.get("silent", ()):
        for r in HELD[imam]:
            if vs := of("shatibiyyah", r):
                return "shatibiyyah", vs, True
    return None


def form_rules(labels: list[str | None]) -> list[list[str]]:
    """The rules behind each of a stop's forms (its label is their names, joined by "+"). Naql and taḥqīq offered against each other are
    of the hamzah that begins a word after a sākin (al-Shāṭibiyyah 227), not of the one inside it (237): rules of their own names.
    (web/src/shawahid.ts `formRules`)"""
    parts = [(x or "").split("+") if x else [] for x in labels]
    joined = any("tahqiq" in p for p in parts) and any("naql" in p for p in parts) and not all("naql" in p for p in parts)
    name = {"naql": "naql_tahqiq", "tahqiq": "tahqiq_naql"} if joined else {}
    return [["form:" + name.get(p, p) for p in ps] for ps in parts]


def _of_rawi(rawi: str) -> tuple[str, list[tuple[str, str, str]]]:
    seen = set()

    def walk(x):
        if isinstance(x, dict):
            if "slot" in x and isinstance(x.get("rules"), list):
                seen.update((r["cat"], r["wajh"], x["slot"]) for r in x["rules"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for f in glob.glob(str(ROOT / f"build/pack/madinah15/{rawi}/*.json")):
        with open(f, encoding="utf-8") as h:
            walk(json.load(h)["pages"])
    for f in glob.glob(str(ROOT / f"build/stop/madinah15/{rawi}/*.json")):
        with open(f, encoding="utf-8") as h:
            d = json.load(h)
        for slot, s in ((slot, s) for pg in d["pages"].values() for slot, s in pg["stops"].items()):
            fs = s.get("f") or []
            seen.update((rule, "", slot) for x, rules in zip(fs, form_rules([x[0] for x in fs])) if x[1] for rule in rules)
            # (a way to start is of the next word: the one it redraws)
            seen.update(("start:" + x[0], "", next((t for t in x[2] or {} if t != slot), slot)) for x in s.get("n") or [])
            if s.get("o"):
                seen.update(("stopopt:" + s["o"][0].split("@")[0], v[0], slot) for v in s["o"][1])
            if s.get("e"):
                seen.add(("ends:" + s["e"], "", slot))
            seen.update(("ways:" + (d["ways"][w][2] or "plain"), "", slot) for w in s.get("w") or [] if w is not None)
    return rawi, sorted(seen)


def on_words(ex: Executor) -> dict[str, list[tuple[str, str, str]]]:
    """{rāwī: [(rule, way, slot)]}: every rule the reader can meet on a word's card, in any choice and at a stop, from the page packs and
    the stop data."""
    return dict(ex.map(_of_rawi, sorted(Path(x).name for x in glob.glob(str(ROOT / "build/pack/madinah15/*/")))))


def uncovered(d: dict, found: dict[str, dict], words: dict[str, list]) -> list[str]:
    """What the site shows with no verse and no `none` saying why, one line per rule, way and word: `found` as rulings() gives it, `words` as
    on_words(). A rule with no word of its own is looked up by the words it stands on."""
    b, out = bundle(d)["usul"], []
    for row in b.values():                                               # (sets: the lists of words are long and asked often)
        for p in VERSES:
            row[p] = [{k: frozenset(v) for k, v in e.items()} for e in row.get(p, ())]
    out += [f"usul {rule}: the site shows this rule and data/shawahid/usul.yaml does not have it"
            for rule in sorted({*found, *(c for ws in words.values() for c, _, _ in ws if c != FEATURE)} - set(d["usul"]))]
    asked: dict[tuple, set[str]] = collections.defaultdict(set)
    on_word = {c for ws in words.values() for c, _, _ in ws}
    for rule, r in found.items():
        for slot, w in [*([] if rule in on_word else [(None, r["wujuh"])]), *((s, x["wujuh"]) for s, x in r["words"].items())]:
            for wajh, cites in w.items():
                asked[rule, wajh, slot] |= set().union(*cites.values())
    for rawi, ws in words.items():
        for rule, wajh, slot in ws:
            asked[rule, wajh, slot].add(rawi)
    lack = functools.cache(lambda rule, wajh, slot, r: not shahid(b[rule], r, wajh, slot) and not any(fits(e, r, wajh, slot) for e in nones[rule]))
    nones, named = {}, {}
    for rule, row in d["usul"].items():
        if not isinstance(row.get("none"), str):
            nones[rule] = [{**e, **({"readers": ruwat(e["readers"])} if "readers" in e else {})} for e in row.get("none") or []]
            named[rule] = {w for p in (*VERSES, "none") for e in row.get(p) or [] for k in ("words", "but_words") for w in e.get(k) or []}
    for (rule, wajh, slot), who in asked.items():
        if rule not in nones:
            continue
        at = slot if slot in named[rule] else ""                           # (all the words no entry names have one answer)
        left = [r for r in RUWAT if r in who and lack(rule, wajh, at, r)]
        if left:
            out.append(f"usul {rule} {wajh} {slot or ''}: no verse for {' '.join(left)}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m render.shawahid_data", description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=("build", "check"))
    ap.add_argument("--all", action="store_true", help="every problem (the default prints sixty)")
    a = ap.parse_args(argv)
    d = load()
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as ex:
        places, found = ex.submit(farsh_places), ex.submit(rulings)
        words = on_words(ex)
        places, found = places.result(), found.result()
    bad = problems(d, places)
    if not found:
        print("shawahid: nothing in build/pack/options and build/stop: run ./mushaf build first")
        return 1
    bad += [] if bad else uncovered(d, found, words)
    for x in bad if a.all else bad[:60]:
        print("  " + x)
    b = bundle(d)
    print(f"shawahid: {len(b['usul'])} rules, {len(b['farsh'])} farsh words, {len(bad)} problems")
    if bad:
        return 1
    if a.what == "build":
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(b, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"  {OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1000:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
