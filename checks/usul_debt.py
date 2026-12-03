"""The uṣūl debt: where the engine's uṣūl and KFGQPC disagree on a word whose farsh is not the cause.

    python3 -m checks.usul_debt [--surah 12 13 …] [--rawi warsh …] [--show N] [--out build/usul_debt]

For every (rāwī, word) that differs from KFGQPC (checks.api, explained words of data/kfgqpc_explained.yaml set aside), it asks
whether KFGQPC's word differs from Ḥafṣ's by uṣūl only (`checks.futuh.farsh_text.strict_same`, and not by a vowel against
another vowel or a sukūn on the same letters: `checks.futuh.footnote_pilot.same`, printed): if so the difference is the
engine's or a table's (uṣūl-only, open debt) unless the sūrah's farsh is the cause; otherwise it is farsh-like (expected where
the sūrah's farsh is not built, open in checks.api where it is). The uṣūl-only ones are grouped by cause: the kinds
`mushaf_data.diff.classify` finds between the engine's closest text and KFGQPC's, and the letters that differ (the engine's
segment against KFGQPC's, after checks.kfgqpc.norm), so that one rule is one group across words and ruwāt.

Writes `<out>.md` (counts, the groups largest first with a few examples) and `<out>.json` (every row). Default sūrahs: all 114.
"""
from __future__ import annotations

import argparse
import re
import difflib
import json
import os
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

from mushaf_data.diff import classify
from mushaf_data.text import clusters

from . import api
from .futuh.farsh_text import strict_same
from .futuh.footnote_pilot import same
from .kfgqpc import FILES, norm

ROOT = Path(__file__).resolve().parent.parent


def usul_only(kfgqpc_word: str, hafs_word: str) -> bool:
    """True: KFGQPC's word differs from Ḥafṣ's by uṣūl only (no farsh residue)."""
    try:
        return bool(strict_same(kfgqpc_word, hafs_word, False)) and same(kfgqpc_word, hafs_word, printed=True)
    except Exception:  # an unparsable word: count it as farsh-like (never hide it as uṣūl)
        return False


def segments(eng: str, k: str) -> tuple[tuple[str, str], ...]:
    """The cluster runs that differ, engine → KFGQPC (KFGQPC's conventions mapped to ours first)."""
    a, b = clusters(eng), clusters(norm(k))
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "equal":
            out.append(("".join(a[i1:i2]), "".join(b[j1:j2])))
    return tuple(out)


def closest(cands: list[str], k: str) -> str:
    kk = norm(k)
    return max(cands, key=lambda t: difflib.SequenceMatcher(None, t, kk, autojunk=False).ratio()) if cands else ""


def row(x: tuple) -> dict:
    rawi, slot, hafs, eng, k = x
    small = eng.endswith("(small wāw/yāʾ)")
    cands = [t.strip() for t in eng.replace("  (small wāw/yāʾ)", "").split(" / ") if t.strip() and not t.startswith("(")]
    best = closest(cands, k)
    if best:
        kinds, residue = classify(best, norm(k))
        kinds = sorted(kinds) + (["residue"] if residue else [])
    else:
        kinds = ["tanwin_vowel"] if eng.startswith("(tanwīn") else ["no_text"]
    if small:
        kinds = ["small"] + kinds
    return {"rawi": rawi, "slot": slot, "surah": int(slot.split(":")[0]), "hafs": hafs, "engine": best, "cands": cands,
            "kfgqpc": k, "usul_only": usul_only(k, hafs), "kinds": kinds, "seg": segments(best, k) if best else ()}


_FARSH: list | None = None


def farsh_rows() -> list[tuple[str, frozenset, str, frozenset | None]]:
    """The books' general farsh rows already read (al-Wāfī and al-Īḍāḥ, pipeline/out): (word key, readers, cite, sūrahs or
    None). A "wherever it comes" row (`all`) reaches every sūrah; a `listed` row the sūrahs its sites name. A word they reach
    is farsh even where KFGQPC's form looks like uṣūl (Ibn Kathīr's القرآن, هزوا's hamzah): not debt."""
    global _FARSH
    if _FARSH is None:
        from pipeline.farsh_books import _key, all_pages, rows, site_rows
        _FARSH = []
        for slug in ("wafi", "idah"):
            for r in rows(slug, all_pages(slug)):
                if r["where"] not in ("all", "listed") or not r.get("word"):
                    continue
                suras = None if r["where"] == "all" else frozenset(c["sura"] for c in site_rows(r))
                for w in {r["word"], *(r.get("words") or "").split()}:
                    if len(_key(w)) >= 2:
                        _FARSH.append((_key(w), frozenset(r["readers"]), f"{slug} {r['page']}", suras))
    return _FARSH


def farsh_cite(rawi: str, slot: str, hafs: str) -> str | None:
    """The page of a general farsh row that reaches this word for this rāwī, if any."""
    from pipeline.farsh_books import _key, _same
    hk, su = _key(hafs), int(slot.split(":")[0])
    for k, readers, cite, suras in farsh_rows():
        if rawi in readers and (suras is None or su in suras) and _same(k, hk):
            return cite
    return None


# al-Wāfī's farsh chapters for sūrahs 12-114 (first sūrah, last sūrah, first page, last page), from the running headers «باب فرش
# حروف سورة …» (several short sūrahs share a chapter); a page either side is allowed, as a chapter's rows run across its edges
WAFI_FARSH = [(12, 12, 293, 297), (13, 13, 298, 300), (14, 14, 301, 303), (15, 15, 303, 305), (16, 16, 305, 307), (17, 17, 307, 310),
              (18, 18, 310, 316), (19, 19, 316, 318), (20, 20, 319, 322), (21, 21, 322, 323), (22, 22, 324, 325), (23, 23, 326, 328),
              (24, 24, 328, 329), (25, 25, 330, 331), (26, 26, 332, 333), (27, 27, 333, 337), (28, 28, 337, 338), (29, 29, 339, 340),
              (30, 33, 341, 344), (34, 35, 345, 347), (36, 36, 348, 350), (37, 37, 350, 352), (38, 38, 352, 353), (39, 39, 353, 354),
              (40, 40, 354, 355), (41, 41, 355, 356), (42, 44, 356, 359), (45, 46, 359, 361), (47, 54, 361, 364), (55, 55, 364, 366),
              (56, 57, 367, 369), (58, 67, 369, 372), (68, 74, 372, 375), (75, 77, 375, 377), (78, 95, 377, 381), (96, 114, 381, 385)]
PREFIX = re.compile("^(?:[وف]|ل(?=ل)|ب(?=ال))")


def farsh_page(slot: str, hafs: str) -> str | None:
    """The al-Wāfī page of the word's sūrah chapter that names the word (a search hit on the folded letters, not a reading of the
    page): a word the books treat in its sūrah's farsh, which a batch will build (Ibn Kathīr's وسل، Abū ʿAmr's لأهب …). Words of
    fewer than three letters are not searched (أن، إن match everywhere)."""
    from tools import book
    su = int(slot.split(":")[0])
    ch = next((c for c in WAFI_FARSH if c[0] <= su <= c[1]), None)
    w = PREFIX.sub("", re.sub("[ءؤئ]", "", book.fold(hafs)).replace("ة", "ه"))
    if ch is None or len(w) < 3:
        return None
    for p in list(range(ch[2] - 1, ch[3] + 2)) + list(range(FARSH_FIRST, ch[2] - 1)):
        # (then an earlier sūrah's chapter: a word the books state once «حيث وقع», وسل، أرأيتم، فأسر)
        if w in _folded(p):
            return f"wafi {p}"
    return None


# Words the split takes for uṣūl but whose difference is the word's farsh, read on al-Wāfī's farsh pages (plain letters of the Ḥafṣ
# word, prefixes و ف dropped → the page): left for the sūrah's batch, not debt. Their rows are «حيث وقع» rows of earlier
# chapters (or their own sūrah's) whose words the search above misses for their spelling.
FARSH_SEEN = {  # keys: the word's letters, hamzah dropped (ء، ٔ), أ إ آ ٱ as ا, ؤ as و, ئ as ي, a first و / ف dropped
    "اريتم": "wafi 257", "افريتم": "wafi 257",              # أرأيت حيث وقع (Nāfiʿ's tas-hīl, al-Kisāʾī's ḥadhf)
    "سل": "wafi 245", "سلوا": "wafi 245", "سلوهن": "wafi 245", "سلوهم": "wafi 245",  # وسل / فسل for Ibn Kathīr and al-Kisāʾī
    "ايس": "wafi 297", "تايسوا": "wafi 297", "يايس": "wafi 297", "استيس": "wafi 297", "استيسوا": "wafi 297",  # al-Bazzī's قلب
    "ما": "wafi 224", "لا": "wafi 224",                       # al-Bazzī's tāʾāt (the madd lāzim before the doubled tāʾ, wafi 79)
    "يزكريا": "wafi 233", "انسىنيه": "wafi 313", "اتوني": "wafi 315", "يلتكم": "wafi 217", "المصيطرون": "wafi 379",
    "منوة": "wafi 364", "اللولو": "wafi 324", "طا": "wafi 374",
}
FARSH_SEEN_SLOTS = {"40:26:14": "wafi 354", "40:26:12": "wafi 354",  # «وأن يظهر» / «أو أن يظهر» (and Warsh's ṣilah before it)
                    # Nāfiʿ's النبيء before the word makes two hamzahs (wafi 96); Qālūn's النبيّ in al-Aḥzāb's two (wafi 204)
                    "33:50:37": "wafi 204", "33:53:8": "wafi 204", "33:6:2": "wafi 204",
                    "72:20:2": "wafi 373",   # «قال انما هنا قل فشا نصا»: Nāfiʿ قال, no naql
                    "43:24:2": "wafi 357",   # «وقل قال عن كف»: Nāfiʿ قُلۡ أَوَلَوۡ, Warsh's naql
                    "96:7:2": "wafi 380",    # Qunbul's رأه (Ibn Mujāhid's qaṣr)
                    "27:44:11": "wafi 335",  # Qunbul's سأقيها
                    "47:15:11": "wafi 361",  # Ibn Kathīr's أسن
                    "34:52:6": "wafi 347",   # التناؤش
                    "56:66:1": "wafi 367",   # Shuʿbah's أئنا لمغرمون
                    "12:11:6": "wafi 294",   # تأمنا, ishmām / ikhtilās for all
                    "18:88:8": "wafi 314"}   # جزاءُ الحسنى without tanwīn: the next word's vowel follows the farsh


def farsh_seen(slot: str, hafs: str) -> str | None:
    if slot in FARSH_SEEN_SLOTS:
        return FARSH_SEEN_SLOTS[slot]
    p = re.sub("[\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u0621]", "", hafs).translate(str.maketrans("أإآٱؤئ", "ااااوي"))
    p = re.sub("^[وف](?=..)", "", p)
    return FARSH_SEEN.get(p)


FARSH_FIRST = 199  # al-Wāfī's farsh chapters begin after the uṣūl (pp. 25-198)


@lru_cache(maxsize=None)
def _folded(p: int) -> str:
    from tools import book
    return re.sub("[ءؤئ]", "", book.fold(book.page("wafi", p))).replace("ة", "ه")


def _job(args: tuple[str, int]) -> list[dict]:
    rawi, surah = args
    r = api.check_rows(rawi, surah, api._M)  # (checks.api's own result, from the same cache)
    ex = api.explained()
    return [{**row(x), "explained": ex.get((x[0], x[1]))} for x in r["rows"]]


def label(rows: list[dict]) -> list[dict]:
    """The uṣūl-only rows a farsh row of the books reaches (`farsh_row`) or whose word is on its sūrah's farsh pages
    (`farsh_page`); in this process, once (the workers would each rebuild the rows' index and fold the pages)."""
    for y in rows:
        cand = y["usul_only"] and not y["explained"]
        y["farsh_row"] = farsh_cite(y["rawi"], y["slot"], y["hafs"]) if cand else None
        seen = farsh_seen(y["slot"], y["hafs"]) if cand and not y["farsh_row"] else None
        y["farsh_read"] = seen  # read on its page
        y["farsh_page"] = seen or (farsh_page(y["slot"], y["hafs"]) if cand and not y["farsh_row"] else None)
    return rows


def run(surahs: list[int], ruwat: list[str], jobs: int) -> list[dict]:
    todo = [(r, s) for s in surahs for r in ruwat]
    if jobs > 1 and len(todo) > 1:
        with ProcessPoolExecutor(min(jobs, len(todo)), initializer=api._init, initargs=("books",)) as ex:
            return label([y for ys in ex.map(_job, todo, chunksize=4) for y in ys])
    api._init("books")
    return label([y for t in todo for y in _job(t)])


KEEP = set("\u0621\u0623\u0624\u0625\u0626\u0627\u0671\u0622\u0648\u064a\u0649\u06e5\u06e6\u0640\u0647\u0631\u0644\u0635\u0633")


def abstract(a: str, b: str) -> tuple[str, str]:
    """A consonant the rule does not touch (the same base letter on both sides, not a hamzah, alif, wāw, yāʾ, hāʾ, rāʾ,
    lām, ṣād or sīn) becomes C, so that one rule on many words is one group (an imālah on شَىٰ and دَىٰ)."""
    ca = [c for c in a if "\u0621" <= c <= "\u064a" and c not in KEEP]
    cb = [c for c in b if "\u0621" <= c <= "\u064a" and c not in KEEP]
    if ca != cb:
        return a, b
    f = lambda w: "".join("C" if "\u0621" <= c <= "\u064a" and c not in KEEP else c for c in w)
    return f(a), f(b)


def group_key(r: dict) -> str:
    seg = " ; ".join(f"{x or '∅'}→{y or '∅'}" for x, y in (abstract(a, b) for a, b in r["seg"])) or "(same letters)"
    return f"{'+'.join(r['kinds']) or 'same'} | {seg}"


def built() -> set[int]:
    """Sūrahs whose farsh is built (data/farsh_books has their file)."""
    return {int(p.stem) for p in (ROOT / "data/farsh_books").glob("[0-9][0-9][0-9].yaml")}


@lru_cache(maxsize=None)
def farsh_slots() -> frozenset:
    """Every slot a farsh place of the books (data/farsh_books) or of al-Budūr (data/farsh) holds."""
    import yaml
    out = set()
    for d in ("data/farsh_books", "data/farsh"):
        for f in (ROOT / d).glob("[0-9][0-9][0-9].yaml"):
            for e in yaml.safe_load(f.read_text(encoding="utf-8")) or []:
                if isinstance(e, dict):
                    out.update(str(x) for x in e.get("place") or [])
    return frozenset(out)


def split(rows: list[dict]) -> dict[str, list[dict]]:
    """The rows by kind: `open` (uṣūl-only, no farsh reaches it: debt), `unread` (uṣūl-only, its word found on a farsh page
    by a search only), `read` (read as farsh on its page, FARSH_SEEN), `farsh_row` (a general farsh row of the books reaches
    it), `letter_no_farsh` (KFGQPC differs from Ḥafṣ by a letter, the sūrah's farsh is built, and no farsh place is at the
    word: an uṣūl rule that changes a letter, as Warsh's الذيب, al-Sūsī's رويا hid in batch 3), `farsh_like` (the rest),
    `explained`. pipeline.usul_freeze stops a batch on `open` and `letter_no_farsh` (and on `unread` after the writers)."""
    open_ = [r for r in rows if not r["explained"]]
    b, fs = built(), farsh_slots()
    lnf = [r for r in open_ if not r["usul_only"] and r["surah"] in b and r["slot"].rstrip("abcdefgh") not in fs]
    return {"explained": [r for r in rows if r["explained"]],
            "farsh_row": [r for r in open_ if r["usul_only"] and r["farsh_row"]],
            "unread": [r for r in open_ if r["usul_only"] and not r["farsh_row"] and r.get("farsh_page") and not r.get("farsh_read")],
            "read": [r for r in open_ if r["usul_only"] and not r["farsh_row"] and r.get("farsh_read")],
            "open": [r for r in open_ if r["usul_only"] and not r["farsh_row"] and not r.get("farsh_page")],
            "letter_no_farsh": lnf,
            "farsh_like": [r for r in open_ if not r["usul_only"] and r not in lnf]}


def report(rows: list[dict], surahs: list[int], secs: float, show: int) -> str:
    b = built()
    open_ = [r for r in rows if not r["explained"]]
    sp = split(rows)
    fr, fp, fread, uo, fl = sp["farsh_row"], sp["unread"], sp["read"], sp["open"], sp["farsh_like"]
    lnf = sp["letter_no_farsh"]
    groups = defaultdict(list)
    for r in uo:
        groups[group_key(r)].append(r)
    L = [f"# Uṣūl debt ({len(surahs)} sūrahs, {secs:.0f} s)", "",
         "`python3 -m checks.usul_debt`. A row is a (rāwī, word) where the API's reading differs from KFGQPC's. "
         "**uṣūl-only**: KFGQPC's word differs from Ḥafṣ's by uṣūl only, so the engine or a table is the cause (or a print "
         "convention not yet explained). **farsh-like**: KFGQPC differs from Ḥafṣ by more than uṣūl (expected where the "
         "sūrah's farsh is not built).", "",
         f"- differ: {len(rows)}; explained (data/kfgqpc_explained.yaml): {len(rows) - len(open_)}",
         f"- **uṣūl-only open: {len(uo)}** at {len({r['slot'] for r in uo})} words, in {len(groups)} groups; **unread: {len(fp)}** at "
         f"{len({r['slot'] for r in fp})} words (uṣūl-looking, the word found on a farsh page by a search only: not closed until read)",
         f"- uṣūl-looking, read as farsh on its page (FARSH_SEEN): {len(fread)} at {len({r['slot'] for r in fread})} words",
         f"- **a letter differs, the sūrah built, no farsh place at the word: {len(lnf)}** at {len({r['slot'] for r in lnf})} words "
         "(an uṣūl rule that changes a letter, or a farsh the books' table lacks: each read on its page)",
         f"- farsh-like: {len(fl)} (in built sūrahs, at a farsh place: {sum(1 for r in fl if r['surah'] in b)})",
         f"- uṣūl-looking but reached by a general farsh row of the books (farsh, not debt): {len(fr)} at "
         f"{len({r['slot'] for r in fr})} words; by page: " + ", ".join(f"{k} {v}" for k, v in Counter(r["farsh_row"] for r in fr).most_common()),
         "", "### A letter differs, no farsh place at the word (built sūrahs)", ""] + [
        f"- {r['rawi']} {r['slot']} {r['hafs']} · engine {r['engine'] or '-'} · KFGQPC {r['kfgqpc']}"
        for r in sorted(lnf, key=lambda r: (r["surah"], r["slot"]))] + ["", "### Unread (farsh page by a search hit)", ""] + [f"- {r['rawi']} {r['slot']} {r['hafs']} → KFGQPC {r['kfgqpc']} ({r['farsh_page']})"
                                                  for r in sorted(fp, key=lambda r: (r["surah"], r["slot"]))] + ["", "### Read as farsh (FARSH_SEEN)", ""] + [
        f"- {r['rawi']} {r['slot']} {r['hafs']} → KFGQPC {r['kfgqpc']} ({r['farsh_read']})"
        for r in sorted(fread, key=lambda r: (r["surah"], r["slot"]))] + ["",
         "uṣūl-only by rāwī: " + ", ".join(f"{k} {v}" for k, v in Counter(r["rawi"] for r in uo).most_common()), "",
         "uṣūl-only by sūrah: " + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(r["surah"] for r in uo).items())), "",
         "## Groups (largest first)", ""]
    for g, rs in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        by = Counter(r["rawi"] for r in rs)
        L.append(f"### {len(rs)}: {g}")
        L.append("ruwāt: " + ", ".join(f"{k} {v}" for k, v in by.most_common()))
        for r in rs[:show]:
            L.append(f"- {r['rawi']} {r['slot']} Ḥafṣ {r['hafs']} · engine {r['engine'] or '-'} · KFGQPC {r['kfgqpc']}")
        L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--surah", type=int, nargs="+", default=list(range(1, 115)))
    ap.add_argument("--rawi", nargs="+", choices=list(FILES), default=list(FILES))
    ap.add_argument("--show", type=int, default=4, help="examples per group in the report")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--out", default="build/usul_debt")
    ap.add_argument("--no-cache", action="store_true", help="read everything again (mushaf_data.cache: build/cache/)")
    a = ap.parse_args()
    if a.no_cache:
        from mushaf_data import cache
        cache.enabled(False)
    t0 = time.time()
    rows = run(a.surah, a.rawi, a.jobs)
    secs = time.time() - t0
    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    md = report(rows, a.surah, secs, a.show)
    out.with_suffix(".md").write_text(md, encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    print("\n".join(md.split("\n")[4:9]))
    print(f"report: {out.with_suffix('.md')}")


if __name__ == "__main__":
    main()
