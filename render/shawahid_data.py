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
import json
import re
import sys

from mushaf_core import yamlio
from mushaf_core.paths import DATA, ROOT
from mushaf_core.ruwat import QARI, RUWAT, SEVEN
from mushaf_model.api import shown as _ask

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
    books, texts = _ask("farsh")
    for sura, rows in books.items():
        text = texts.get(sura) or {}
        for k, p in enumerate(rows or []):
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
            out.append({"id": f"{sura}#{k}", "slots": p["place"], "words": p["words"], "cites": dict(cites), "readings": readings,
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


def shown() -> tuple[list, list]:
    """What ./mushaf build made shows a reader (engine/src/shown.rs): (the rulings with a cite, every rule on a word's card), each as
    rows (rule, way, words, readers), the words [None] where a ruling is of no word. A rule is a key's category; `form:X`, `start:X`, `ends:X`, `ways:X`, `resume:`,
    `stopopt:X` are the stop panel's; `rel:X` a row of the relation. The farsh is not here."""
    got = _ask("shown", build=str(ROOT / "build"))
    return got["rulings"], got["words"]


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
    """The rules behind each of a stop's forms (its label is their names, joined by "+"; engine/src/shown.rs, web/src/shawahid.ts
    `formRules`)."""
    return _ask("form_rules", labels=labels)


def uncovered(d: dict, found: list, words: list) -> list[str]:
    """What the site shows with no verse and no `none` saying why, one line per rule, way and word: `found` and `words` as shown() gives
    them. A rule with no word of its own is looked up by the words it stands on."""
    b, out = bundle(d)["usul"], []
    for row in b.values():                                               # (sets: the lists of words are long and asked often)
        for p in VERSES:
            row[p] = [{k: frozenset(v) for k, v in e.items()} for e in row.get(p, ())]
    out += [f"usul {rule}: the site shows this rule and data/shawahid/usul.yaml does not have it"
            for rule in sorted(({x[0] for x in found} | {x[0] for x in words} - {FEATURE}) - set(d["usul"]))]
    nones, named = {}, {}
    for rule, row in d["usul"].items():
        if not isinstance(row.get("none"), str):
            nones[rule] = [{**e, **({"readers": ruwat(e["readers"])} if "readers" in e else {})} for e in row.get("none") or []]
            named[rule] = {w for p in (*VERSES, "none") for e in row.get(p) or [] for k in ("words", "but_words") for w in e.get(k) or []}

    @functools.cache
    def lack(rule, wajh, slot, r) -> bool:
        return not shahid(b[rule], r, wajh, slot) and not any(fits(e, r, wajh, slot) for e in nones[rule])
    on_word = {x[0] for x in words}
    left: dict[tuple, set[str]] = {}
    for rule, wajh, slots, who in (*(x for x in found if x[2] != [None] or x[0] not in on_word), *words):
        if rule not in nones:
            continue
        unnamed = {r for r in who if lack(rule, wajh, "", r)}               # (all the words no entry names have one answer)
        for slot in slots:
            none = {r for r in who if lack(rule, wajh, slot, r)} if slot in named[rule] else unnamed
            if none:
                left.setdefault((rule, wajh, slot), set()).update(none)
    out += [f"usul {rule} {wajh} {slot or ''}: no verse for {' '.join(r for r in RUWAT if r in who)}" for (rule, wajh, slot), who in left.items()]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m render.shawahid_data", description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=("build", "check"))
    ap.add_argument("--all", action="store_true", help="every problem (the default prints sixty)")
    a = ap.parse_args(argv)
    d = load()
    bad = problems(d, farsh_places())
    found, words = shown()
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
