"""The 15-line Madinah muṣḥaf's line breaks, as spine word ids: data/layout/madinah15.json.

Source: DigitalKhatt's per-line text of the (new) Madinah muṣḥaf, `quran_text_madina.ts` in
github.com/DigitalKhatt/digitalkhatt-js (MIT), and the per-line width ratios in `qurantext.service.ts` beside it, both
pinned at commit be4e771 in tools/sources.tsv. The .ts files are parsed as text, never run. Only spine word ids, line
types and widths go into the committed file: no text of DigitalKhatt's.

    python3 -m render.lines build      # writes data/layout/madinah15.json and build/lines_proof.json, prints the proof
    python3 -m render.lines check      # the proof only (nothing written)

The source is an array of 604 pages, each an array of line strings (15 lines; 8 on pages 1-2). A line is one of:

- a sūrah header, `سُورَةُ <name>` → {"type": "surah_header", "surah": n}; the n-th header is sūrah n (checked: the next
  text word is n:1:1);
- the basmalah, the line right after a header (across a page break) whose four words are the basmalah's and which has no
  āyah number → {"type": "basmalah", "surah": n} (al-Fātiḥah's basmalah is its āyah 1 and is a text line; al-Tawbah has
  none);
- text → {"type": "text", "first": slot, "last": slot}: the words, split on spaces, are walked against the spine in
  order, one token to one spine word. Āyah-number tokens (U+06DD + Arabic-Indic digits) are not words; the ḥizb sign
  (U+06DE) is a prefix of the āyah's first word and the sajdah sign (U+06E9) a suffix of the word, as in the spine.

Per-line flag from the source: `"width": r` (r < 1) on a line DigitalKhatt justifies to r × the full line width and
centres (pages 1-2, by a loop in qurantext.service.ts, and 16 short lines listed in its `newMadinaLineWidths` map: the
last lines of pages 600-604 and a few others). No other flag is in the source. The text of page 2 has the print's widths
instead (`CIRCLE`).

Tokenisation: DigitalKhatt's words are the spine's words one to one except for three spine words it splits in two
(`TOKEN_RULES`: 15:7:1 لَّوۡمَا, 27:20:4 مَالِيَ, 36:22:1 وَمَالِيَ), which the walk joins back; no other join or
split exists (the walk would drift and the āyah-number proof fail). The build stops if any proof fails; `build/lines_proof.json` holds the counts and lists.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "sources"
COMMIT = "be4e771fe0fd664042c11cc48c0b846e0e548a9b"
DK_DIR = SOURCES / "digitalkhatt" / "digitalkhatt-js-be4e771"
TEXT_SRC = DK_DIR / "quran_text_madina.ts"
WIDTH_SRC = DK_DIR / "qurantext.service.ts"
OUT = ROOT / "data" / "layout" / "madinah15.json"
PROOF = ROOT / "build" / "lines_proof.json"

HEADER = "سُورَةُ "              # DigitalKhatt's own header prefix (its QuranTextService matches the same)
AYAH = re.compile("^۝([٠-٩]+)$")
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
CGJ = "͏"                    # DigitalKhatt's combining grapheme joiner between a hamzah's seat and its marks
HIZB, SAJDA = "۞", "۩"
BASMALAH_SKEL = ["بسم", "لله", "لرحمن", "لرحم"]
# Spine words DigitalKhatt writes as two space-separated tokens (لَّوۡمَا، مَالِيَ، وَمَالِيَ): the tokens are joined
# back into the slot. Each rule must be used exactly once, and the joined tokens' skeleton must equal the spine word's.
TOKEN_RULES: dict[str, int] = {"15:7:1": 2, "27:20:4": 2, "36:22:1": 2}
# Page 2 is set in a circle: how wide each of its text lines is in the print, of the widest (measured at 300 dpi on two PDFs of
# the printed muṣḥaf, Ḥafṣ's and Warsh's, which agree within 0.01). DigitalKhatt's even steps (0.7, 0.9, 1, 0.9, 0.7, 0.4) left the
# page's fourth line no room between its words. Page 1 keeps those steps: its words are few, and the print's widths pull them apart.
CIRCLE: dict[int, float] = {3: 0.82, 4: 0.99, 5: 1.0, 6: 0.96, 7: 0.68, 8: 0.335}


# --- parsing the sources (as text) --------------------------------------------------------------

def parse_pages(src: str) -> list[list[str]]:
    """`let quranText = [[ '…', … ], …]` → pages of line strings. Only brackets, commas, whitespace and single-quoted
    strings are allowed between the outer brackets; anything else stops the parse."""
    start = src.index("quranText = [") + len("quranText = ")
    pages, cur, depth, i = [], None, 0, start
    while True:
        c = src[i]
        if c == "[":
            depth += 1
            if depth == 2:
                cur = []
            elif depth > 2:
                raise ValueError(f"nesting too deep at {i}")
        elif c == "]":
            if depth == 2:
                pages.append(cur)
            depth -= 1
            if depth == 0:
                break
        elif c == "'":
            j, s = i + 1, []
            while src[j] != "'":
                if src[j] == "\\":
                    s.append(src[j + 1])
                    j += 2
                    continue
                s.append(src[j])
                j += 1
            if depth != 2:
                raise ValueError(f"string outside a page at {i}")
            cur.append("".join(s))
            i = j
        elif c not in " \n\r\t,":
            raise ValueError(f"unexpected {c!r} at {i}")
        i += 1
    return pages


def parse_widths(src: str) -> dict[tuple[int, int], float]:
    """(page, line) → width ratio, from qurantext.service.ts: the `newMadinaLineWidths` map and the pages 1-2 loop
    of the NewMadinah branch (key = page * 15 + line, both 1-based)."""
    m = re.search(r"newMadinaLineWidths = new Map\(\[(.*?)\]\);", src, re.S)
    out = {}
    for p, ln, r in re.findall(r"\[\s*(\d+)\s*\*\s*15\s*\+\s*(\d+)\s*,\s*([\d.]+)\s*\]", m.group(1)):
        out[(int(p), int(ln))] = float(r)
    # The loop (quoted, so a change upstream stops the build):
    loop = re.search(r"mushafType == MushafLayoutType\.NewMadinah\) \{(.*?)\n    \} else", src, re.S).group(1)
    expect = [
        "const ratio = pageIndex === 0 ? 0.95 : 0.95;",
        "madinaLineWidths.set(pageNumber * 15 + 2, ratio * (pageIndex === 0 ? 0.5 : 0.45))",
        "madinaLineWidths.set(pageNumber * 15 + 3, ratio * 0.7)",
        "madinaLineWidths.set(pageNumber * 15 + 4, ratio * 0.9)",
        "madinaLineWidths.set(pageNumber * 15 + 5, ratio)",
        "madinaLineWidths.set(pageNumber * 15 + 6, ratio * 0.9)",
        "madinaLineWidths.set(pageNumber * 15 + 7, ratio * 0.7)",
        "madinaLineWidths.set(pageNumber * 15 + 8, ratio * 0.4)",
    ]
    for e in expect:
        if e not in loop:
            raise ValueError(f"qurantext.service.ts: the pages 1-2 loop changed ({e!r} not found)")
    for page in (1, 2):
        for ln, f in ((2, 0.5 if page == 1 else 0.45), (3, 0.7), (4, 0.9), (5, 1.0), (6, 0.9), (7, 0.7), (8, 0.4)):
            out[(page, ln)] = 0.95 * (CIRCLE.get(ln, f) if page == 2 else f)
    return {k: round(v, 4) for k, v in out.items()}


def skel_of(token: str) -> str:
    from checks.kfgqpc import skel   # read-only import: the skeleton the KFGQPC checks compare by
    return skel(token.replace(CGJ, "").replace(HIZB, "").replace(SAJDA, ""))


# --- the walk -----------------------------------------------------------------------------------

def spine_order():
    """Spine words in order, the set of words that end an āyah, and the āyahs with a ḥizb sign before them."""
    from mushaf_core import spine
    order, ends, hizb = [], set(), set()
    for it in spine.items():
        if it["kind"] == "word":
            order.append(it["id"])
        elif it["kind"] == "ayah_end":
            ends.add(order[-1])
        elif it["kind"] == "hizb":
            s, a, _ = it["id"].split(":")
            hizb.add(f"{s}:{a}:1")
    return order, ends, hizb


def build(text_src: Path = TEXT_SRC, token_rules: dict[str, int] | None = None) -> tuple[dict, dict]:
    TOKEN_RULES = globals()["TOKEN_RULES"] if token_rules is None else token_rules
    from mushaf_core.spine import wid, words
    pages = parse_pages(text_src.read_text(encoding="utf-8"))
    widths = parse_widths(WIDTH_SRC.read_text(encoding="utf-8"))
    W = words()
    order, ends, hizb = spine_order()
    if len(pages) != 604:
        raise ValueError(f"{len(pages)} pages")

    out_pages = []
    i = 0                     # next spine word
    surah = 0                 # sūrahs whose header has been seen
    after_header = False      # the previous line (in reading order) was a header
    ayah_tokens = 0
    ayah_bad = []             # āyah-number tokens not at a spine āyah end with that number
    hizb_seen, sajda_dk = set(), set()
    diffs = collections.Counter()
    diff_list = []
    rules_used = collections.Counter()
    for pn, page in enumerate(pages, 1):
        lines = []
        for ln, s in enumerate(page, 1):
            toks = s.split(" ")
            if "" in toks:
                raise ValueError(f"p{pn} l{ln}: an empty token")
            if s.startswith(HEADER):
                surah += 1
                lines.append({"type": "surah_header", "surah": surah})
                after_header = True
                continue
            is_ayah = [bool(AYAH.match(t)) for t in toks]
            if after_header and not any(is_ayah) and [skel_of(t) for t in toks] == BASMALAH_SKEL:
                row = {"type": "basmalah", "surah": surah}
                if (pn, ln) in widths:
                    row["width"] = widths[(pn, ln)]
                lines.append(row)
                after_header = False
                continue
            if after_header and order[i] != f"{surah}:1:1":
                raise ValueError(f"p{pn} l{ln}: sūrah {surah}'s first text line starts at {order[i]}")
            after_header = False
            first = None
            k = 0
            while k < len(toks):
                t, isa = toks[k], is_ayah[k]
                k += 1
                if isa:
                    ayah_tokens += 1
                    n = int(AYAH.match(t).group(1).translate(DIGITS))
                    prev = order[i - 1]
                    if prev not in ends or wid(prev)[1] != n:
                        ayah_bad.append({"page": pn, "line": ln, "number": n, "after": prev})
                    continue
                if i >= len(order):
                    raise ValueError(f"p{pn} l{ln}: more words than the spine")
                w = order[i]
                if w in TOKEN_RULES:
                    n = TOKEN_RULES[w]
                    part = toks[k - 1:k - 1 + n]
                    if len(part) != n or any(is_ayah[k - 1:k - 1 + n]) or skel_of("".join(part)) != skel_of(W[w]):
                        raise ValueError(f"p{pn} l{ln}: token rule {w} does not apply to {part}")
                    t = "".join(part)
                    k += n - 1
                    rules_used[w] += 1
                first = first or w
                if t.startswith(HIZB):
                    hizb_seen.add(w)
                if SAJDA in t:
                    sajda_dk.add(w)
                a, b = skel_of(t), skel_of(W[w])
                if a != b:
                    kd = _kind(a, b)
                    diffs[kd] += 1
                    diff_list.append({"slot": w, "page": pn, "line": ln, "kind": kd, "dk": a, "spine": b})
                i += 1
            if first is None:
                raise ValueError(f"p{pn} l{ln}: a text line with no word")
            row = {"type": "text", "first": first, "last": order[i - 1]}
            if (pn, ln) in widths:
                row["width"] = widths[(pn, ln)]
            lines.append(row)
        out_pages.append({"page": pn, "lines": lines})

    sajda_spine = {w for w in order if SAJDA in W[w]}
    proof = {
        "source": {"repo": "DigitalKhatt/digitalkhatt-js", "commit": COMMIT,
                   "files": [str(TEXT_SRC.relative_to(SOURCES)), str(WIDTH_SRC.relative_to(SOURCES))]},
        "pages": len(pages),
        "lines": collections.Counter(len(p) for p in pages),
        "line_types": collections.Counter(r["type"] for p in out_pages for r in p["lines"]),
        "words_walked": i, "spine_words": len(order), "left_over": len(order) - i,
        "surah_headers": surah,
        "ayah_tokens": ayah_tokens, "spine_ayah_ends": len(ends), "ayah_tokens_not_at_their_end": ayah_bad,
        "hizb_signs": {"dk": len(hizb_seen), "spine": len(hizb), "dk_only": sorted(hizb_seen - hizb),
                       "spine_only": sorted(hizb - hizb_seen)},
        "sajda_signs": {"dk": len(sajda_dk), "spine": len(sajda_spine), "dk_only": sorted(sajda_dk - sajda_spine),
                        "spine_only": sorted(sajda_spine - sajda_dk)},
        "token_rules": {w: {"tokens": n, "used": rules_used[w]} for w, n in TOKEN_RULES.items()},
        "skeleton_differences": {"count": len(diff_list), "kinds": dict(diffs.most_common()), "list": diff_list},
        "widths": {f"{p}:{l}": r for (p, l), r in sorted(widths.items())},
    }
    proof["lines"] = {str(k): v for k, v in sorted(proof["lines"].items())}
    proof["line_types"] = dict(proof["line_types"])
    fails = []
    if i != len(order):
        fails.append(f"{len(order) - i} spine words left over")
    if any(rules_used[w] != 1 for w in TOKEN_RULES):
        fails.append(f"token rules not used exactly once: {dict(rules_used)}")
    if surah != 114:
        fails.append(f"{surah} sūrah headers")
    if ayah_bad or ayah_tokens != len(ends):
        fails.append(f"āyah numbers: {len(ayah_bad)} misplaced, {ayah_tokens} tokens for {len(ends)} ends")
    used = {(p["page"], k) for p in out_pages for k, r in enumerate(p["lines"], 1) if "width" in r}
    if set(widths) - used:
        fails.append(f"widths for lines that are not text/basmalah: {sorted(set(widths) - used)}")
    proof["kfgqpc"] = kfgqpc_check(out_pages)
    if proof["kfgqpc"].get("page_disagree") or proof["kfgqpc"].get("ayahs_across_pages"):
        fails.append(f"{len(proof['kfgqpc']['page_disagree'])} āyahs on another page than KFGQPC's")
    proof["fails"] = fails
    layout = {"layout": "madinah15",
              "source": {"repo": "DigitalKhatt/digitalkhatt-js", "commit": COMMIT,
                         "files": ["apps/site-angular/src/app/services/quran_text_madina.ts",
                                   "apps/site-angular/src/app/services/qurantext.service.ts"],
                         "licence": "MIT"},
              "note": "Spine word ids and line types only; text comes from the spine. Built by `python3 -m render.lines build`.",
              "pages": out_pages}
    return layout, proof


def _kind(a: str, b: str) -> str:
    """A rough name for how two skeletons differ (for the report; equal length and one letter → 'letter X/Y')."""
    if len(a) == len(b):
        d = [(x, y) for x, y in zip(a, b) if x != y]
        return "letters " + ",".join(f"{x}/{y}" for x, y in d)
    if a.replace(" ", "") == b:
        return "space"
    return f"length {len(a)}/{len(b)}"


# --- checks ------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _order() -> tuple[list[str], dict[str, int]]:
    """The spine's word ids in order, and each one's place."""
    from mushaf_core.spine import words
    order = list(words())
    return order, {w: k for k, w in enumerate(order)}


def line_words(layout_pages: list[dict]) -> dict[int, list[list[str] | dict]]:
    """page → its lines: a text line as its spine word ids, other lines as their row."""
    order, pos = _order()
    out = {}
    for p in layout_pages:
        out[p["page"]] = [order[pos[r["first"]]:pos[r["last"]] + 1] if r["type"] == "text" else r for r in p["lines"]]
    return out


def kfgqpc_check(layout_pages: list[dict]) -> dict:
    """Every āyah's page, first line and last line, against KFGQPC's hafsData_v18.json."""
    f = SOURCES / "kfgqpc/mirror/hafs/hafsData_v18.json"
    if not f.exists():
        return {"skipped": "no KFGQPC data", "disagree": []}
    d = json.loads(f.read_text(encoding="utf-8"))
    where: dict[tuple[int, int], list] = {}   # (sūrah, āyah) → [(page, line), ...] of its words
    for pn, lines in line_words(layout_pages).items():
        for ln, x in enumerate(lines, 1):
            if isinstance(x, dict):
                continue
            for w in x:
                s, a, _ = w.split(":")
                where.setdefault((int(s), int(a)), []).append((pn, ln))
    bad = []
    for x in d:
        k = (int(x["sora"]), int(x["aya_no"]))
        ours = where.get(k)
        theirs = (int(x["page"]), int(x["line_start"]), int(x["line_end"]))
        mine = (ours[0][0], ours[0][1], ours[-1][1]) if ours else None
        # KFGQPC gives one page per āyah (no āyah crosses a page in this muṣḥaf: checked below)
        if mine != theirs:
            bad.append({"ayah": f"{k[0]}:{k[1]}", "kfgqpc": list(theirs), "ours": list(mine) if mine else None})
    spans = sum(1 for v in where.values() if v[0][0] != v[-1][0])
    page_bad = [b for b in bad if not b["ours"] or b["ours"][0] != b["kfgqpc"][0]]
    # the pages where lines differ, by kind: a sūrah header DigitalKhatt sets on the last line of a page where KFGQPC
    # sets it (with its basmalah) at the top of the next page, the next page itself, or lines arranged otherwise
    lw = line_words(layout_pages)
    pages = sorted({b["kfgqpc"][0] for b in bad})
    header_last = [p for p in pages if isinstance(lw[p][-1], dict) and lw[p][-1]["type"] == "surah_header"]
    after = [p for p in pages if p - 1 in header_last]
    other = [p for p in pages if p not in header_last and p not in after]
    return {"ayahs": len(d), "agree": len(d) - len(bad), "page_agree": len(d) - len(page_bad),
            "ayahs_across_pages": spans, "pages_with_line_differences": len(pages),
            "by_kind": {"header_on_last_line": header_last, "page_after_it": after, "lines_arranged_otherwise": other},
            "page_disagree": page_bad, "disagree": bad}


# --- reading the committed file ------------------------------------------------------------------

@lru_cache(maxsize=2)
def load(path: str = str(OUT)) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def page_rows(page: int) -> list[dict]:
    """The page's line rows as committed (text / surah_header / basmalah)."""
    pages = load()["pages"]
    if not 1 <= page <= len(pages):
        raise ValueError(f"page {page} not in 1-{len(pages)}")
    return pages[page - 1]["lines"]


def page_lines(page: int) -> list[dict]:
    """`page_rows`, each text line with its spine word ids under `words`."""
    order, pos = _order()
    return [{**r, "words": order[pos[r["first"]]:pos[r["last"]] + 1]} if r["type"] == "text" else r for r in page_rows(page)]


def text_words(lines: list[dict]) -> list[list[str]]:
    """The words of each text line of `page_lines`."""
    return [r["words"] for r in lines if r["type"] == "text"]


def dumps_layout(layout: dict) -> str:
    """One page per line: small diffs, readable."""
    head = {k: v for k, v in layout.items() if k != "pages"}
    s = json.dumps(head, ensure_ascii=False, indent=1)[:-2]
    rows = ",\n".join("  " + json.dumps(p, ensure_ascii=False, separators=(",", ":")) for p in layout["pages"])
    return s + ',\n "pages": [\n' + rows + "\n ]\n}\n"


def summary(proof: dict) -> str:
    sd = proof["skeleton_differences"]
    k = proof["kfgqpc"]
    return "\n".join([
        f"source {proof['source']['repo']}@{proof['source']['commit'][:7]}",
        f"pages {proof['pages']} lines-per-page {proof['lines']} types {proof['line_types']}",
        f"words walked {proof['words_walked']} / spine {proof['spine_words']} (left over {proof['left_over']})",
        f"āyah numbers {proof['ayah_tokens']} / spine ends {proof['spine_ayah_ends']}, "
        f"misplaced {len(proof['ayah_tokens_not_at_their_end'])}",
        f"ḥizb signs dk {proof['hizb_signs']['dk']} spine {proof['hizb_signs']['spine']} "
        f"(dk only {proof['hizb_signs']['dk_only']}, spine only {proof['hizb_signs']['spine_only']})",
        f"sajdah signs dk {proof['sajda_signs']['dk']} spine {proof['sajda_signs']['spine']} "
        f"(dk only {proof['sajda_signs']['dk_only']}, spine only {proof['sajda_signs']['spine_only']})",
        f"token rules {len(proof['token_rules'])}",
        f"skeleton differences {sd['count']}: {sd['kinds']}",
        f"KFGQPC āyahs {k.get('ayahs')}: page agrees {k.get('page_agree')}, page+lines agree {k.get('agree')}, "
        f"lines differ {len(k['disagree'])} on {k.get('pages_with_line_differences')} pages "
        f"({ {a: len(b) for a, b in k.get('by_kind', {}).items()} }); āyahs across a page break {k.get('ayahs_across_pages')}",
        f"widths {len(proof['widths'])}",
        "FAILS: " + "; ".join(proof["fails"]) if proof["fails"] else "all proofs hold",
    ])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("build", "check"))
    a = ap.parse_args(argv)
    layout, proof = build()
    PROOF.parent.mkdir(parents=True, exist_ok=True)
    PROOF.write_text(json.dumps(proof, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(summary(proof))
    if proof["fails"]:
        sys.exit(1)
    if a.cmd == "build":
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(dumps_layout(layout), encoding="utf-8")
        print(OUT.relative_to(ROOT), OUT.stat().st_size)


if __name__ == "__main__":
    main()
