"""Every rāwī's reading of all 114 sūrahs before and after an engine thaw, per slot: text and rules (cat, table, case, wajh,
wujūh, at), compared and sorted into the thaw's categories.

    python3 tools/thaw_diff.py snap OUT.json.gz [--root DIR] [--jobs 8]   # take a snapshot (MUSHAF_NO_CACHE=1 recommended)
    python3 tools/thaw_diff.py diff BEFORE.json.gz AFTER.json.gz [--out build/thaw_1204/diff.md]

    python3 tools/thaw_diff.py list BEFORE.json.gz AFTER.json.gz --rawi khalaf_an_hamzah khallad [--out build/thaw_1204/hamzah.md]
    python3 tools/thaw_diff.py diff BEFORE AFTER --thaw 1204b [--out build/thaw_1204b/diff.md]   # the second thaw's categories

The categories are the thaw of 2026-12-04's (usul_problems sakt_huruf_openings, ha_jam_yaqub_misses, ha_jam_hamzah_bare_mim,
ha_jam_hamzah_dual, ya_tanbih_muttasil); a changed slot that fits none is listed under `other` (the thaw changed nothing else when that list is empty).
`--thaw 1204b` sorts by the second thaw of 2026-12-04 instead (usul_problems imala_ruya_wasl_sakin, imala_zad_silah: kind_1204b);
`--thaw 1205` by the thaw of 2026-12-05 (kind_1205); `--thaw 1205b` by the rasm's marks of 2026-12-05 (kind_1205b); `--thaw 1205c` by the third thaw of 2026-12-05 (kind_1205c).
`list` writes every changed slot of the named ruwāt: its category, the rules that changed (wajh before → after) and the text.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_M = None


def _init(root: str) -> None:
    global _M
    sys.path.insert(0, root)
    os.chdir(root)
    from mushaf_data.api import Mushaf
    _M = Mushaf()


def _job(pair):
    rawi, s = pair
    out = {}
    for w in _M.read(rawi, str(s), stop=False, marks=True):
        out[w.slot] = {"text": w.text, "rules": sorted([[r.cat, r.table, r.case, r.chosen, sorted(r.wujuh), r.at] for r in w.rules],
                                                      key=json.dumps)}
    return rawi, s, out


def snap(out: str, root: str, jobs: int) -> None:
    sys.path.insert(0, root)
    from mushaf_data.ruwat import RUWAT
    res: dict = {}
    with ProcessPoolExecutor(jobs, initializer=_init, initargs=(root,)) as ex:
        for rawi, s, o in ex.map(_job, [(r, s) for r in RUWAT for s in range(1, 115)], chunksize=4):
            res.setdefault(rawi, {}).update(o)
    with gzip.open(out, "wt") as f:
        json.dump(res, f, ensure_ascii=False)


SAKT = "sakt_huruf"
HA = {"ha_jam_yaa", "ha_jam_yaqub", "ha_jam_dropped", "ha_jam_sakin_yaa", "ha_jam_sakin_kasra", "mim_jam_sakin"}


def kind(rawi: str, b: dict, a: dict) -> str:
    """The thaw category a changed slot belongs to, else `other`."""
    cats_b = {r[0]: r for r in b["rules"]}
    cats_a = {r[0]: r for r in a["rules"]}
    changed = {c for c in set(cats_b) | set(cats_a) if cats_b.get(c) != cats_a.get(c)}
    text = b["text"] != a["text"]
    if changed == {"muttasil"} and not text and "muttasil" in cats_b and "muttasil" not in cats_a and "munfasil" in cats_a:
        return "3 yā/hā of tanbīh: muttaṣil dropped, text same"
    if changed and changed <= {SAKT}:
        if rawi in ("ibn_wardan", "ibn_jammaz"):
            return "1 sakt: Abū Jaʿfar " + ("text + rule" if text else "rule only")
        return "1 sakt: rule added (none), text same" if not text else "other"
    if changed and changed <= HA:
        if rawi in ("ruways", "rawh"):
            return "2 hāʾ: Yaʿqūb " + ("text (ḍamm)" if text else "rule only")
        if rawi in ("khalaf_an_hamzah", "khallad") and text:
            dual = re.sub("[\u064b-\u065f\u0670\u06d6-\u06ed]", "", a["text"]).endswith("\u0647\u0645\u0627")  # ـهما
            damm_to_kasr = "\u0647\u064f" in b["text"] and "\u0647\u0650" in a["text"]
            if dual:
                return ("5 Ḥamzah's dual عليهما: ḍamm → kasr (wafi 51 names the plural only)" if damm_to_kasr
                        else "other")
            return ("4 Ḥamzah's hāʾ: عليهم، إليهم، لديهم, mīm with no sukūn sign (wafi 51), kasr → ḍamm" if not damm_to_kasr
                    else "other")
        return "2 hāʾ: rule added (Ḥafṣ's wajh), text same" if not text else "other"
    return "other"


DOT = "\u065c"  # the engine's taqlīl / imālah mark
WASL = {"imala_wasl_sakin", "imala_wasl_sakin_ra"}
_strip = lambda t: t.replace(DOT, "").replace("\u064e", "")  # noqa: E731 (the mark takes the fatḥah's place)
WORD_LIST = {"imala_zad", "imala_jaa_shaa", "imala_fiil", "imala_duri_kisai", "imala_tawrah"}


def kind_1204b(rawi: str, b: dict, a: dict) -> str:
    """The second thaw of 2026-12-04: (1) the alif before a sākin in waṣl reads the table case (fatḥ; al-Sūsī's khulf after a rāʾ),
    not a listed entry's wujūh (wafi 155-156); (2) a word-list imālah verb with the ṣilah's small wāw is found (wafi 150-151)."""
    cats_b = {r[0]: r for r in b["rules"]}
    cats_a = {r[0]: r for r in a["rules"]}
    changed = {c for c in set(cats_b) | set(cats_a) if cats_b.get(c) != cats_a.get(c)}
    text = b["text"] != a["text"]
    if changed and changed <= WASL | {"imala_listed"} and any(c in cats_a for c in WASL):
        r = next(cats_a[c] for c in WASL if c in cats_a)
        ok = r[4] == ["fath"] or (rawi == "susi" and r[0] == "imala_wasl_sakin_ra" and r[4] == ["fath", "imala"])
        if not ok or (text and (DOT not in b["text"] or _strip(b["text"]) != _strip(a["text"]) or DOT in a["text"])):
            return "other"
        if "imala_listed" in changed:
            return "1b waṣl before a sākin: a listed-only word (imala_listed) read as the waṣl case, " + ("mark dropped" if text else "rule only")
        return "1a waṣl before a sākin: the listed entry's wujūh no longer reach it, " + ("mark dropped" if text else "rule only")
    if changed and changed <= WORD_LIST and all(c not in cats_b for c in changed):
        if text and (DOT in b["text"] or DOT not in a["text"] or _strip(a["text"]) != _strip(b["text"])):
            return "other"
        return "2 ṣilah: a word-list imālah verb found (" + "/".join(sorted(changed)) + "), " + ("text (imālah)" if text else "rule only (fatḥ)")
    return "other"


LALLI_21 = {"2:255:49", "16:60:9", "20:4:6", "20:68:6", "20:75:10", "22:62:16", "22:67:15", "30:27:12", "31:30:15", "34:23:21",
            "34:24:12", "37:8:5", "38:69:7", "40:12:14", "42:4:9", "43:4:6", "53:7:3", "68:4:2", "79:24:4", "87:1:4", "92:20:5"}
SIRAT_22 = {"1:6:2", "1:7:1", "2:142:20", "2:213:48", "3:51:7", "3:101:16", "4:68:2", "4:175:14", "5:16:17", "6:39:16", "6:87:8",
            "6:126:2", "6:153:3", "6:161:6", "7:16:6", "7:86:4", "10:25:10", "11:56:17", "14:1:14", "15:41:3", "16:76:28", "16:121:6"}
SMALL_SIN, SMALL_YAA = "ۜ", "ۧ"


def kind_1205(rawi: str, b: dict, a: dict, slot: str = "") -> str:
    """The thaw of 2026-12-05 (build/thaw_1205/proposal.md, Eisa's rulings of 2026-12-05): 01 the لعلي row's 21 wrong places,
    03 al-Sūsī's 41:50:6-7, 06 41:50:18 → 19, 07 4:34:21, 08 the rasm's open slots. Item 02 (Khallād's stop) changes no
    reading without a stop, so it has no category here."""
    cats_b = {r[0]: r for r in b["rules"]}
    cats_a = {r[0]: r for r in a["rules"]}
    changed = {c for c in set(cats_b) | set(cats_a) if cats_b.get(c) != cats_a.get(c)}
    text = b["text"] != a["text"]
    if slot in LALLI_21 and changed == {"ya_idafa_fath"} and not text and "ya_idafa_fath" not in cats_a:
        return "01 لعلي: the ya_idafa rule gone from a word with no yāʾ al-iḍāfah, text same"
    if slot == "41:50:18" and changed == {"ya_idafa_kasr"} and not text and "ya_idafa_kasr" not in cats_a:
        return "06 41:50: the yāʾ rule leaves إلى (18)"
    if slot == "41:50:19" and "ya_idafa_kasr" in cats_a and "ya_idafa_kasr" not in cats_b and changed <= {"ya_idafa_kasr", "munfasil"} \
            and ("munfasil" not in changed or cats_b["munfasil"][:5] == cats_a["munfasil"][:5]):
        return "06 41:50: the yāʾ rule on رَبِّيٓ (19), " + ("text (the yāʾ opened)" if text else "rule only")
    if rawi == "susi" and slot in ("41:50:6", "41:50:7") and text and changed <= {"idgham_kabir"}:
        return "03 al-Sūsī 41:50:6-7 merged"
    if slot == "4:34:21" and rawi in ("ruways", "rawh", "ishaq", "idris") and not changed \
            and "ُ".join(b["text"].rsplit("َ", 1)) == a["text"]:  # the hāʾ's fatḥah (the last) → ḍammah
        return "07 4:34:21 rafʿ (Yaʿqūb's and Khalaf's ruwāt)"
    if changed or not text:
        return "other"
    if slot in SIRAT_22 and rawi in ("qunbul", "ruways") and a["text"] == b["text"].replace("س", "ص" + SMALL_SIN, 1):
        return "08 rasm: صۜراط (Qunbul, Ruways)"
    if slot == "5:89:10" and rawi == "ibn_dhakwan":
        return "08 rasm: 5:89:10 dagger alif (Ibn Dhakwān)"
    if slot == "10:16:8" and rawi in ("qunbul", "bazzi"):
        return "08 rasm: 10:16:8 alif kept, never read (Qunbul; al-Bazzī's first wajh)"
    if slot == "8:42:29" and SMALL_YAA in a["text"]:
        return "08 rasm: 8:42:29 the small yāʾ"
    return "other"


def kind_1205b(rawi: str, b: dict, a: dict, slot: str = "") -> str:
    """The rasm's marks (Eisa, 2026-12-05, on 9:19 and 10:16): Ibn Wardān's 9:19:2 / 9:19:4 written on the rasm, the
    letter he does not read with the round zero (U+0652). Text only, no rule changed; any other change is `other`."""
    cats_b = {r[0]: r for r in b["rules"]}
    cats_a = {r[0]: r for r in a["rules"]}
    if cats_b != cats_a or b["text"] == a["text"]:
        return "other"
    if rawi == "ibn_wardan" and slot == "9:19:2" and a["text"].replace("\u064a\u0652", "") == b["text"]:
        return "09 rasm: 9:19:2 the yāʾ kept, never read (Ibn Wardān)"
    if rawi == "ibn_wardan" and slot == "9:19:4" and a["text"].replace("\u0627\u0652", "") == b["text"]:
        return "09 rasm: 9:19:4 the alif kept, never read (Ibn Wardān)"
    return "other"


# the third thaw of 2026-12-05 (usul_problems listed_sura3_unapplied): the imālah places it reads and who changes text there
IMALA_1205C = {**{s: {"ibn_dhakwan"} for s in ("3:33:9", "3:35:4", "66:12:3", "3:37:14", "38:21:7", "3:39:7", "19:11:5", "24:33:46",
                                                "55:27:6", "55:78:6")},  # wafi 154-155
               **{s: {"duri_kisai"} for s in ("3:52:8", "61:14:14", "42:32:3", "55:24:2", "81:16:1")},  # wafi 153-154
               "23:44:4": {"khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "warsh"}}  # wafi 157
NAQL_1205C = {"3:91:11": {"ibn_wardan"}, "28:34:9": {"qalun", "warsh", "ibn_wardan", "ibn_jammaz"}}  # idah 120; wafi 109, idah 119


def kind_1205c(rawi: str, b: dict, a: dict, slot: str = "") -> str:
    """The third thaw of 2026-12-05 (Eisa's «fix all», the five usul_problems entries): E1 listed entries read (imālah: any rāwī
    an entry tilts, the anchor's pins; naql inside a word), E2 no munfaṣil on an opened yāʾ al-iḍāfah, E5 al-Sūsī's mutaqārib
    merges labelled with their own case. E3 (جاء آل) and E4 (آلآن) change only non-default choices, so nothing here."""
    cats_b = {r[0]: r for r in b["rules"]}
    cats_a = {r[0]: r for r in a["rules"]}
    changed = {c for c in set(cats_b) | set(cats_a) if cats_b.get(c) != cats_a.get(c)}
    text = b["text"] != a["text"]
    munf = "munfasil" in changed
    if munf and not ("munfasil" in cats_b and "munfasil" not in cats_a
                     and any(c.startswith("ya_idafa") and r[3] == "opened" for c, r in cats_a.items())):
        return "other"
    rest = changed - {"munfasil"}
    if not rest and munf and not text:
        return "E2 munfaṣil dropped on an opened yāʾ al-iḍāfah, text same"
    if rest == {"idgham_kabir"} and not munf and not text:
        x, y = cats_b["idgham_kabir"], cats_a["idgham_kabir"]
        if x[2].startswith("mithlayn") and y[2].startswith("mutaqāribayn") and x[:2] + x[3:] == y[:2] + y[3:]:
            return "E5 idgham_kabir: case mithlayn → mutaqāribayn (label), " + ("al-Sūsī's merge" if rawi == "susi" else "iẓhār")
        return "other"
    if rest == {"imala_listed"} and "imala_listed" not in cats_b and slot in IMALA_1205C:
        w = cats_a["imala_listed"][3]
        if rawi in IMALA_1205C[slot]:
            return f"E1 imālah listed: {w}, text" + (" (+E2)" if munf else "") if text and w in ("taqlil", "imala") else "other"
        return "E1 imālah listed: rule added (fatḥ), text same" + (" (+E2)" if munf else "") if not text and w == "fath" else "other"
    if rest == {"naql_listed"} and not munf and "naql_listed" not in cats_b and slot in NAQL_1205C:
        w = cats_a["naql_listed"][3]
        if rawi in NAQL_1205C[slot]:
            return "E1 naql listed: naql, text" if text and w == "naql" else "other"
        return "E1 naql listed: rule added (none), text same" if not text and w == "none" else "other"
    return "other"


def _classify(classify, rawi: str, x, y, slot: str) -> str:
    if not (x and y):
        return "other"
    return classify(rawi, x, y, slot) if classify in (kind_1205, kind_1205b, kind_1205c) else classify(rawi, x, y)


def diff(before: str, after: str, out: str | None, classify=kind) -> int:
    b = json.load(gzip.open(before, "rt"))
    a = json.load(gzip.open(after, "rt"))
    count: Counter = Counter()
    per: dict = defaultdict(Counter)
    other: list = []
    for rawi in b:
        for slot in sorted(set(b[rawi]) | set(a[rawi])):
            x, y = b[rawi].get(slot), a[rawi].get(slot)
            if x == y:
                continue
            k = _classify(classify, rawi, x, y, slot)
            count[k] += 1
            per[k][rawi] += 1
            if k == "other":
                other.append((rawi, slot, x, y))
    title = {kind: "Thaw 2026-12-04", kind_1204b: "Thaw 2026-12-04 (second)", kind_1205: "Thaw 2026-12-05", kind_1205b: "The rasm's marks 2026-12-05 (9:19, 10:16)", kind_1205c: "Thaw 2026-12-05 (third: the five usul_problems)"}[classify]
    lines = [f"# {title}: before / after, every rāwī, sūrahs 1-114", "",
             f"slots compared: {sum(len(v) for v in b.values())} before, {sum(len(v) for v in a.values())} after", "",
             "| category | slots | per rāwī |", "|---|---|---|"]
    for k in sorted(count):
        lines.append(f"| {k} | {count[k]} | " + ", ".join(f"{r} {n}" for r, n in sorted(per[k].items())) + " |")
    lines += ["", f"other: {len(other)}"]
    for rawi, slot, x, y in other[:200]:
        lines.append(f"- {rawi} {slot}: {json.dumps(x, ensure_ascii=False)} → {json.dumps(y, ensure_ascii=False)}")
    text = "\n".join(lines) + "\n"
    print(text)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text, encoding="utf-8")
    return 1 if other else 0


def _key(slot: str):
    return tuple((int(re.match(r"\d+", x).group()), x.lstrip("0123456789")) for x in slot.split(":"))  # (an added slot: 2:17:5a)


def listing(before: str, after: str, ruwat: list, out: str | None, classify=kind) -> int:
    b = json.load(gzip.open(before, "rt"))
    a = json.load(gzip.open(after, "rt"))
    lines = ["# Thaw 2026-12-04: every changed slot of " + ", ".join(ruwat) + ", sūrahs 1-114", ""]
    bad = 0
    for rawi in ruwat:
        rows: dict = defaultdict(list)
        for slot in sorted(set(b[rawi]) | set(a[rawi]), key=_key):
            x, y = b[rawi].get(slot), a[rawi].get(slot)
            if x == y:
                continue
            k = _classify(classify, rawi, x, y, slot)
            bad += k == "other"
            cb = {r[0]: r for r in x["rules"]} if x else {}
            ca = {r[0]: r for r in y["rules"]} if y else {}
            ch = "; ".join(f"{c} {cb[c][3] if c in cb else '-'} → {ca[c][3] if c in ca else '-'}"
                           for c in sorted(set(cb) | set(ca)) if cb.get(c) != ca.get(c))
            txt = f"{x['text']} → {y['text']}" if x and y and x["text"] != y["text"] else "text same"
            rows[k].append(f"  - {slot}: {ch}; {txt}")
        lines.append(f"## {rawi}: {sum(len(v) for v in rows.values())} slots")
        for k in sorted(rows):
            lines += ["", f"- **{k}**: {len(rows[k])}"] + rows[k]
        lines.append("")
    text = "\n".join(lines) + f"\nother: {bad}\n"
    print(text)
    if out:
        Path(out).write_text(text, encoding="utf-8")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snap")
    s.add_argument("out")
    s.add_argument("--root", default=str(ROOT))
    s.add_argument("--jobs", type=int, default=8)
    d = sub.add_parser("diff")
    d.add_argument("before")
    d.add_argument("after")
    d.add_argument("--out")
    d.add_argument("--thaw", choices=["1204", "1204b", "1205", "1205b", "1205c"], default="1204")
    li = sub.add_parser("list")
    li.add_argument("before")
    li.add_argument("after")
    li.add_argument("--rawi", nargs="+", required=True)
    li.add_argument("--out")
    li.add_argument("--thaw", choices=["1204", "1204b", "1205", "1205b", "1205c"], default="1204")
    x = ap.parse_args()
    classify = {"1204": kind, "1204b": kind_1204b, "1205": kind_1205, "1205b": kind_1205b, "1205c": kind_1205c}[getattr(x, "thaw", "1204")]
    if x.cmd == "list":
        return listing(x.before, x.after, x.rawi, x.out, classify)
    if x.cmd == "snap":
        snap(x.out, x.root, x.jobs)
        return 0
    return diff(x.before, x.after, x.out, classify)


if __name__ == "__main__":
    sys.exit(main())
