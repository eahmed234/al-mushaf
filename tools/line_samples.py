"""DigitalKhatt's line breaks against KFGQPC's on the 78 pages where they differ, beside Eisa's ʿĀṣim print.

    ../mushaf/.venv/bin/python -I tools/line_samples.py views          # KFGQPC-line views of the 78 pages
    ../mushaf/.venv/bin/python -I tools/line_samples.py all            # views, renders, print reading, table, sheets

Outputs, all under build/print_sheets/lines/ (gitignored):
- views/hafs_pNNN.json: Ḥafṣ's default view of the page (build/page/madinah15/) with its words re-cut into KFGQPC's
  lines, and its sūrah header / basmalah lines where KFGQPC sets them (they move between a page and the next; the words
  of a page never do: KFGQPC and DigitalKhatt agree on every āyah's page).
- render/{dk,kf}_pNNN.{svg,png,json}: our page with each source's lines (web/scripts/line_samples.ts), and per line the
  baseline and the āyah ends' x as a fraction of the line (right edge 0).
- summary.md / summary.json: per page the lines that differ and which source the print agrees with.
- check/: line-end strips and a smaller sheet of every page (`--check-sheets`), for reading by eye.
- sample_pNNN.png: the print | ours with DigitalKhatt's lines | ours with KFGQPC's lines, differing lines marked.

KFGQPC's lines: hafsData_v18.json gives each āyah's page, first and last line; the official PDF (render.layout.pdf_rows)
gives each printed row's letter count. The words are cut into the page's text lines by a least-cost split that keeps
every āyah on its lines and fits the letter counts.

What the print agrees with: per differing line, whose last word the print's line ends with, read by eye from the
line-end strips (`--line-ends` → check/line_ends_NN.png; the readings are build/print_sheets/lines/by_eye.json, written
by hand). A sūrah header's line is found by colour (the print's green frame) on every page. As a hint only, the print's
āyah-end medallions (olive and green, found by colour per line band) are compared with each source's āyah ends as our
renderer sets them (`cost`); the print often moves a line-final medallion to the next line's start, so the cost leans
against whichever source ends the line with the medallion.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT = ROOT / "build/print_sheets/lines"
VIEWS = ROOT / "build/page/madinah15"
PROOF = ROOT / "build/lines_proof.json"
BOOK = "asim"
H = 1600


def pages78() -> list[int]:
    k = json.loads(PROOF.read_text(encoding="utf-8"))["kfgqpc"]["by_kind"]
    return sorted(p for v in k.values() for p in v)


def kind_of(page: int) -> str:
    k = json.loads(PROOF.read_text(encoding="utf-8"))["kfgqpc"]["by_kind"]
    return next(name for name, v in k.items() if page in v)


# --- KFGQPC's lines -------------------------------------------------------------------------------

def _hafs_data():
    from mushaf_data.paths import SOURCES
    return json.loads((SOURCES / "kfgqpc/mirror/hafs/hafsData_v18.json").read_text(encoding="utf-8"))


def kfgqpc_lines(page: int, data=None) -> dict:
    """{'text': {line: [word ids]}, 'header': [line, ...], 'basmalah': [line, ...]} on KFGQPC's page."""
    from render.layout import pdf_rows, _letters
    from mushaf_data.spine import words
    data = data or _hafs_data()
    ayahs = [x for x in data if int(x["page"]) == page]
    text = words()
    # each word's allowed lines from its āyah's first and last line
    span = {(int(x["sora"]), int(x["aya_no"])): (int(x["line_start"]), int(x["line_end"])) for x in ayahs}
    ws = [w for w in text if tuple(map(int, w.split(":")[:2])) in span]
    text_lines = sorted({ln for a, b in span.values() for ln in range(a, b + 1)})
    rows = [r for r in pdf_rows(page) if not _not_text(r)]
    if len(rows) != len(text_lines):
        raise ValueError(f"page {page}: {len(rows)} text rows in KFGQPC's PDF, {len(text_lines)} text lines")
    target = [r["letters"] for r in rows]
    lets = [_letters(text[w]) for w in ws]
    first_of = {}
    last_of = {}
    for k, w in enumerate(ws):
        s, a, _ = w.split(":")
        key = (int(s), int(a))
        first_of.setdefault(key, k)
        last_of[key] = k
    n, m = len(ws), len(text_lines)
    # must[k]: the line index (into text_lines) word k must be on, where its āyah fixes it
    must = {}
    for key, (a, b) in span.items():
        must[first_of[key]] = text_lines.index(a)
        must[last_of[key]] = text_lines.index(b)
    allowed = []
    for k, w in enumerate(ws):
        s, a, _ = w.split(":")
        la, lb = span[(int(s), int(a))]
        allowed.append((text_lines.index(la), text_lines.index(lb)))
    INF = float("inf")
    pre = [0]
    for x in lets:
        pre.append(pre[-1] + x)
    # best[j][k]: cost of putting words[:k] on lines[:j]
    best = [[INF] * (n + 1) for _ in range(m + 1)]
    back = [[0] * (n + 1) for _ in range(m + 1)]
    best[0][0] = 0
    for j in range(1, m + 1):
        for k in range(1, n + 1):
            # line j-1 holds words i..k-1
            for i in range(k - 1, -1, -1):
                lo, hi = allowed[i]
                if not lo <= j - 1 <= hi:
                    break
                if must.get(i, j - 1) != j - 1:
                    break
                if best[j - 1][i] == INF:
                    continue
                c = best[j - 1][i] + abs(pre[k] - pre[i] - target[j - 1])
                if c < best[j][k]:
                    best[j][k], back[j][k] = c, i
    if best[m][n] == INF:
        raise ValueError(f"page {page}: no split keeps every āyah on its lines")
    cuts, k = [], n
    for j in range(m, 0, -1):
        i = back[j][k]
        cuts.append((i, k))
        k = i
    cuts.reverse()
    lines = {text_lines[j]: ws[i:k] for j, (i, k) in enumerate(cuts)}
    # the other lines: a sūrah header, and the basmalah after it (none before sūrah 9)
    others = [ln for ln in range(1, 16) if ln not in lines]
    header, basm = [], []
    for ln in others:
        (basm if ln - 1 in header else header).append(ln)
    return {"text": lines, "header": header, "basmalah": basm, "cost": best[m][n]}


def _not_text(row) -> bool:
    """A KFGQPC PDF row that is a sūrah header or a basmalah (its letters reversed in the PDF's text)."""
    t = row["text"]
    short = row["letters"] <= 20 and not row["ayahs"]
    return short and ("سُور" in t or "ِمۡسِب" in t)


def dk_rows(page: int) -> list[dict]:
    from render.lines import page_rows
    return page_rows(page)


def differing_lines(page: int, kf: dict) -> list[int]:
    """Lines (1-15) whose row differs: another type, or a text line with other first / last words."""
    out = []
    for n, r in enumerate(dk_rows(page), 1):
        if n in kf["text"]:
            w = kf["text"][n]
            if r["type"] != "text" or (r["first"], r["last"]) != (w[0], w[-1]):
                out.append(n)
        elif r["type"] != ("surah_header" if n in kf["header"] else "basmalah"):
            out.append(n)
    return out


def load_view(page: int) -> dict:
    return json.loads((VIEWS / f"hafs_p{page:03d}.json").read_text(encoding="utf-8"))


def kf_view(page: int, kf: dict) -> dict:
    """Ḥafṣ's view of the page with KFGQPC's lines: the same items, cut where KFGQPC cuts."""
    v = load_view(page)
    line_of = {w: n for n, ws in kf["text"].items() for w in ws}
    items = [it for ln in v["lines"] if ln["type"] == "text" for it in ln["items"]]
    # header and basmalah rows: this page's, else the neighbour's (they move between a page and the next), by sūrah
    rows = {}
    for p in (page, page - 1, page + 1):
        if 1 <= p <= 604:
            for ln in load_view(p)["lines"]:
                if ln["type"] != "text":
                    rows.setdefault((ln["type"], ln["surah"]), ln)
    lines = {n: {"n": n, "type": "text", "items": []} for n in kf["text"]}
    for it in items:
        lines[line_of[it["slot"]]]["items"].append(it)

    def surah_after(n):
        later = [m for m in sorted(kf["text"]) if m > n]
        return int(kf["text"][later[0]][0].split(":")[0]) if later else int(v["ref"].split("-")[1].split(":")[0]) + 1
    for n in kf["header"]:
        lines[n] = {**rows[("surah_header", surah_after(n))], "n": n}
    for n in kf["basmalah"]:
        lines[n] = {**rows[("basmalah", surah_after(n))], "n": n}
        lines[n].pop("width", None)
    v = dict(v)
    v["lines"] = [lines[n] for n in sorted(lines)]
    v["line_source"] = "kfgqpc (hafsData_v18 line_start/line_end + the official PDF's row letter counts)"
    return v


def make_views(pages):
    data = _hafs_data()
    (OUT / "views").mkdir(parents=True, exist_ok=True)
    info = {}
    for p in pages:
        kf = kfgqpc_lines(p, data)
        diff = differing_lines(p, kf)
        v = kf_view(p, kf)
        (OUT / "views" / f"hafs_p{p:03d}.json").write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
        info[p] = {"differ": diff, "cost": kf["cost"], "kind": kind_of(p),
                   "kf": {n: [w[0], w[-1]] for n, w in kf["text"].items()}, "kf_header": kf["header"],
                   "kf_basmalah": kf["basmalah"]}
    (OUT / "views" / "info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info


def render(pages):
    """dk_ and kf_ renders and line geometry via web/scripts/line_samples.ts."""
    args = []
    for p in pages:
        args += [f"dk:{VIEWS / f'hafs_p{p:03d}.json'}", f"kf:{OUT / 'views' / f'hafs_p{p:03d}.json'}"]
    r = subprocess.run(["node", "scripts/line_samples.ts", "--out", str(OUT / "render"), *args],
                       cwd=ROOT / "web", capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"line_samples.ts failed:\n{r.stdout[-2000:]}{r.stderr[-2000:]}")


# --- the print ------------------------------------------------------------------------------------

# The print's geometry at H = 1600 px (muṣḥaf page in a 1257 x 1600 image): the 15 line bands and the text block's
# right and left ends. Measured on p76 (line 1 at 100, the header on line 15 at 1475) and checked on the sheets.
LINE1, PITCH = 100.0, 98.2
X_RIGHT, X_LEFT = 985.0, 62.0


def print_page(page: int):
    import pymupdf
    import numpy as np
    books = json.loads((ROOT / "tools/print_books.json").read_text(encoding="utf-8"))["books"]
    b = books[BOOK]
    doc = pymupdf.open(ROOT / "books" / b["file"])
    pg = doc[page + b["offset"] - 1]
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(H / pg.rect.height, H / pg.rect.height))
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].astype(int)
    return pix, a


def print_lines(a) -> list[tuple[float, float]]:
    """The print's 15 line bands (y0, y1), px: the dark ink's row peaks in the text block, one per line (a basmalah or a
    header line is taller than a text line, so the pitch is not constant); the fixed grid where 15 are not found."""
    import numpy as np
    dark = (a.max(axis=2) < 120)[:, 80:980].sum(axis=1).astype(float)
    s = np.convolve(dark, np.ones(25) / 25, mode="same")
    peaks = []
    for y in range(60, 1545):
        if s[y] > 15 and s[y] == s[max(0, y - 45):y + 46].max() and (not peaks or y - peaks[-1] > 45):
            peaks.append(y)
    if len(peaks) != 15:
        peaks = [LINE1 + k * PITCH for k in range(15)]
    mids = [(p + q) / 2 for p, q in zip(peaks, peaks[1:])]
    edges = [peaks[0] - (mids[0] - peaks[0])] + mids + [peaks[-1] + (peaks[-1] - mids[-1])]
    return [(edges[k], edges[k + 1]) for k in range(15)]


def print_reading(a, bands) -> dict:
    """Per line band: 'header' if the green frame fills it, else the āyah ends' x as fractions (right edge 0)."""
    import numpy as np
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    olive = (R > 100) & (G > 90) & (R - B > 40) & (R - G < 50)
    green = (G > 120) & (G - R > 25) & (G - B > 25)
    out = {}
    for n, (b0, b1) in enumerate(bands, 1):
        y0, y1 = int(b0 + 4), int(b1 - 4)
        x0, x1 = int(X_LEFT) - 10, int(X_RIGHT) + 10
        band_g = green[y0:y1, x0:x1]
        if band_g.mean() > 0.12:
            out[n] = "header"
            continue
        m = (olive | green)[y0:y1, x0:x1]
        col = m.sum(axis=0) >= 3
        runs, start = [], None
        for x, on in enumerate(list(col) + [False]):
            if on and start is None:
                start = x
            elif not on and start is not None:
                if x - start >= 18:
                    runs.append((start + x0, x + x0))
                start = None
        # merge runs closer than 8 px (one medallion's parts)
        merged = []
        for r in runs:
            if merged and r[0] - merged[-1][1] < 8:
                merged[-1] = (merged[-1][0], r[1])
            else:
                merged.append(r)
        out[n] = [round((X_RIGHT - (r0 + r1) / 2) / (X_RIGHT - X_LEFT), 3) for r0, r1 in merged if 25 <= r1 - r0 <= 90]
    return out


def cost(pr: dict, ours: dict, lines=range(1, 16)) -> float:
    """How far a source's lines are from the print's: per line, 1 for each āyah end too many or too few, plus the
    distance (line fractions) between matched ends; 3 for a header on one side only."""
    c = 0.0
    for n in lines:
        p, o = pr.get(n, []), ours.get(n, [])
        if (p == "header") != (o == "header"):
            c += 3
            continue
        if p == "header":
            continue
        c += abs(len(p) - len(o))
        if len(p) == len(o):
            c += sum(abs(x - y) for x, y in zip(sorted(p), sorted(o)))
        else:
            # greedy nearest for the shorter list
            small, big = (p, o) if len(p) < len(o) else (o, p)
            big = list(big)
            for x in small:
                j = min(range(len(big)), key=lambda k: abs(big[k] - x))
                c += abs(big.pop(j) - x)
    return round(c, 3)


def ours_reading(geom: dict) -> dict:
    out = {}
    for ln in geom["lines"]:
        out[ln["n"]] = "header" if ln["type"] == "surah_header" else [round(x, 3) for x in ln["ayah"]]
    return out


MATCH = 1.0  # a source "matches" the print when its cost is at most this (see the README for how it was set)


def judge(pages, info):
    res = {}
    for p in pages:
        _, a = print_page(p)
        bands = print_lines(a)
        pr = print_reading(a, bands)
        dk = ours_reading(json.loads((OUT / "render" / f"dk_p{p:03d}.json").read_text()))
        kf = ours_reading(json.loads((OUT / "render" / f"kf_p{p:03d}.json").read_text()))
        diff = info[p]["differ"]
        same = [n for n in range(1, 16) if n not in diff]
        cd, ck = cost(pr, dk, diff), cost(pr, kf, diff)
        if min(cd, ck) > MATCH:
            verdict = "neither"
        else:
            verdict = "DigitalKhatt" if cd + 0.15 < ck else "KFGQPC" if ck + 0.15 < cd else "unclear"
        res[p] = {"bands": bands, "print": pr, "dk": dk, "kf": kf, "cost_dk": cd, "cost_kf": ck, "verdict": verdict,
                  "cost_same_lines": cost(pr, dk, same)}
    (OUT / "judge.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


# --- sheets ---------------------------------------------------------------------------------------

def sheet(p: int, info: dict, res: dict, dest=OUT, scale=0.75):
    import pymupdf
    diff = info["differ"]
    pix, _ = print_page(p)
    tmp = OUT / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    left = tmp / f"print_p{p:03d}.png"
    pix.save(left)
    panels = [(left, "print: asim (Hafs) p%d" % p, None),
              (OUT / "render" / f"dk_p{p:03d}.png", "ours, DigitalKhatt's lines (the app)", "dk"),
              (OUT / "render" / f"kf_p{p:03d}.png", "ours, KFGQPC's lines", "kf")]
    pm = [pymupdf.Pixmap(str(x[0])) for x in panels]
    widths = [px.width * H / px.height for px in pm]
    gap, top, foot = 30, 60, 60
    W = sum(widths) + 4 * gap
    doc = pymupdf.open()
    pg = doc.new_page(width=W, height=H + top + foot)
    pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
    x = gap
    r = res[p]
    for (path, label, src), px, w in zip(panels, pm, widths):
        pg.insert_image(pymupdf.Rect(x, top, x + w, top + H), filename=str(path))
        pg.insert_text((x, top - 30), label, fontsize=20, fontname="helv")
        s = w / px.width * px.height / H  # 1 (each panel is drawn at height H)
        for n in diff:
            if src is None:
                b0, b1 = r["bands"][n - 1]
                y0, y1 = top + b0, top + b1
            else:
                g = json.loads((OUT / "render" / f"{src}_p{p:03d}.json").read_text())
                sc = H / g["height"]
                ln = next(l for l in g["lines"] if l["n"] == n)
                y0, y1 = top + ln["top"] * sc, top + (ln["top"] + g["lineHeight"]) * sc
            pg.draw_rect(pymupdf.Rect(x - 3, y0, x + w + 3, y1), color=(0.85, 0.1, 0.1), width=2.5)
            pg.insert_text((x - 24 if x > gap else 2, (y0 + y1) / 2 + 6), str(n), fontsize=18, fontname="helv",
                           color=(0.85, 0.1, 0.1))
        # the āyah ends as read (blue ticks under each), so the reading can be checked by eye
        if src is None:
            for n, (b0, b1) in enumerate(r["bands"], 1):
                v = r["print"].get(str(n), r["print"].get(n))
                for f in ([] if v == "header" else v):
                    cx = x + X_RIGHT - f * (X_RIGHT - X_LEFT)
                    pg.draw_line((cx, top + b1 - 6), (cx, top + b1 + 2), color=(0.1, 0.3, 0.95), width=4)
        x += w + gap
    v, how = verdict(p, info, res, by_eye())
    msg = (f"p{p} ({info['kind'].replace('_', ' ')}): lines {', '.join(map(str, diff))} differ (red boxes). "
           f"Print agrees with: {v} ({how}). Blue ticks: the print's ayah ends as found by colour.")
    pg.insert_text((gap, top + H + 38), msg, fontsize=20, fontname="helv")
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / f"sample_p{p:03d}.png"
    pg.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).save(out)
    return out


def line_end_strips(pages, info, res, per=28, h=70, frac=0.38):
    """For checking by eye: each differing text line's end (its left part) in the print, ours with DigitalKhatt's lines
    and ours with KFGQPC's, one row a line, `per` rows an image: check/line_ends_NN.png."""
    import pymupdf
    rows = []
    for p in pages:
        for n in info[p]["differ"]:
            rows.append((p, n))
    out = []
    W0 = 120
    cw = None
    for k in range(0, len(rows), per):
        chunk = rows[k:k + per]
        doc = pymupdf.open()
        crops = []
        for p, n in chunk:
            pix, _ = print_page(p)
            b0, b1 = res[p]["bands"][n - 1]
            c = [(pix, pymupdf.IRect(int(X_LEFT - 18), int(b0), int(X_LEFT + frac * (X_RIGHT - X_LEFT)), int(b1)))]
            for src in ("dk", "kf"):
                g = json.loads((OUT / "render" / f"{src}_p{p:03d}.json").read_text())
                ln = next(l for l in g["lines"] if l["n"] == n)
                z = 1.5
                rp = pymupdf.Pixmap(str(OUT / "render" / f"{src}_p{p:03d}.png"))
                c.append((rp, pymupdf.IRect(int(8 * z), int(ln["top"] * z), int((20 + frac * 1000 + 10) * z),
                                            int((ln["top"] + g["lineHeight"]) * z))))
            crops.append(c)
        cw = [int(h * r.width / r.height) for _, r in crops[0]]
        W = W0 + sum(cw) + 4 * 12
        Hh = 40 + len(chunk) * (h + 8)
        pg = doc.new_page(width=W, height=Hh)
        pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
        x = W0
        for title, w in zip(("print (line end = left)", "ours, DigitalKhatt", "ours, KFGQPC"), cw):
            pg.insert_text((x, 24), title, fontsize=14, fontname="helv")
            x += w + 12
        for j, ((p, n), c) in enumerate(zip(chunk, crops)):
            y = 40 + j * (h + 8)
            pg.insert_text((6, y + h / 2 + 5), f"p{p} line {n}", fontsize=14, fontname="helv")
            x = W0
            for (pix, r), w in zip(c, cw):
                tmp = pymupdf.Pixmap(pymupdf.csRGB, r, 0)
                tmp.copy(pix if pix.n == 3 and not pix.alpha else pymupdf.Pixmap(pymupdf.csRGB, pix), r)
                pg.insert_image(pymupdf.Rect(x, y, x + w, y + h), pixmap=tmp)
                x += w + 12
            pg.draw_line((0, y + h + 4), (W, y + h + 4), color=(0.8, 0.8, 0.8), width=0.5)
        dest = OUT / "check" / f"line_ends_{k // per + 1:02d}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        pg.get_pixmap().save(dest)
        out.append(dest)
    return out


def by_eye() -> dict:
    """build/print_sheets/lines/by_eye.json: the line ends read by eye (written by hand from check/line_ends_*.png)."""
    f = OUT / "by_eye.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"lines": {}, "header_pages_viewed": {}}


def verdict(p: int, info: dict, res: dict, eye: dict) -> tuple[str, str]:
    """(whose lines the print follows, how that was found)."""
    r = res[p]
    if info["kind"] != "lines_arranged_otherwise":
        hp = [n for n, v in r["print"].items() if v == "header"]
        hd = [n for n, v in r["dk"].items() if v == "header"]
        if hp != hd:
            return "neither (header elsewhere)", "header by colour"
        seen = eye["header_pages_viewed"].get(str(p))
        if seen:
            return ("DigitalKhatt" if seen.startswith("every") else "DigitalKhatt (header); " + seen), "by eye"
        if r["cost_dk"] <= MATCH:
            return "DigitalKhatt", "header by colour; ayah ends' places"
        return "DigitalKhatt (header); some lines differ from both", "header by colour; ayah ends' places"
    lines = eye["lines"].get(str(p))
    if not lines:
        return r["verdict"], "ayah ends' places"
    from collections import Counter
    c = Counter(v for v in lines.values() if v != "S")
    d, k, n = c["D"], c["K"], c["N"]
    if d and not k and not n:
        return "DigitalKhatt", "line ends by eye"
    if k and not d and not n:
        return "KFGQPC", "line ends by eye"
    if n and not d and not k:
        return "neither", "line ends by eye"
    return f"mixed: DK {d}, KFGQPC {k}, neither {n}", "line ends by eye"


def summary(pages, info, res, samples):
    eye = by_eye()
    rows = []
    for p in pages:
        i, r = info[p], res[p]
        v, how = verdict(p, i, res, eye)
        lines = eye["lines"].get(str(p), {})
        rows.append({"page": p, "kind": i["kind"], "lines_differ": i["differ"], "n": len(i["differ"]),
                     "print_agrees_with": v, "how": how, "line_ends": lines,
                     "cost_dk": r["cost_dk"], "cost_kf": r["cost_kf"]})
    (OUT / "summary.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    from collections import Counter
    c = Counter(r["print_agrees_with"].split(" (")[0].split(":")[0] for r in rows)
    md = ["# DigitalKhatt's lines against KFGQPC's: the 78 pages, and Eisa's ʿĀṣim print", "",
          "Made by `tools/line_samples.py all` (the line ends read by eye are in `by_eye.json`).", "",
          "Print agrees with (pages): " + ", ".join(f"{k} {v}" for k, v in c.most_common()), "",
          "Line ends (lines arranged otherwise): D = the print ends the line with DigitalKhatt's last word, K = KFGQPC's,"
          " N = neither's, S = both sources end it with the same word (not counted). Cost: the āyah-end medallions' "
          "count and place per line against each source's (lower is closer; a medallion the print moves to the next "
          "line's start counts against the source, so it is only a hint).", "",
          "| page | kind | lines that differ | print agrees with | how | line ends | cost DK | cost KFGQPC | sample |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        le = " ".join(f"{n}{v}" for n, v in r["line_ends"].items())
        md.append(f"| {r['page']} | {r['kind'].replace('_', ' ')} | {', '.join(map(str, r['lines_differ']))} | "
                  f"{r['print_agrees_with']} | {r['how']} | {le} | {r['cost_dk']} | {r['cost_kf']} | "
                  f"{'sample_p%03d.png' % r['page'] if r['page'] in samples else ''} |")
    (OUT / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["views", "all"])
    ap.add_argument("--pages", type=int, nargs="*")
    ap.add_argument("--samples", type=int, nargs="*", default=[])
    ap.add_argument("--line-ends", type=int, nargs="*", help="line-end strips of these pages (none: every page whose "
                    "lines are arranged otherwise) in check/")
    ap.add_argument("--check-sheets", action="store_true", help="a smaller sheet of every page in check/")
    ap.add_argument("--reuse", action="store_true", help="keep the renders already in render/")
    a = ap.parse_args(argv)
    pages = a.pages or pages78()
    info = make_views(pages)
    if a.what == "views":
        for p in pages:
            print(p, info[p]["differ"], info[p]["cost"])
        return 0
    if not a.reuse:
        render(pages)
    res = judge(pages, info)
    for p in a.samples:
        print(sheet(p, info[p], res))
    if a.line_ends is not None:
        for f in line_end_strips(a.line_ends or [p for p in pages if info[p]["kind"] == "lines_arranged_otherwise"],
                                 info, res):
            print(f)
    if a.check_sheets:  # every page, smaller, for checking the reading by eye
        for p in pages:
            sheet(p, info[p], res, OUT / "check", 0.5)
    summary(pages, info, res, set(a.samples))
    print(OUT / "summary.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
