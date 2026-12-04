"""Justified pages beside KFGQPC's own typeset page: build/justify/{rawi}_pNNN.png and sheet_{rawi}_pNNN.png.

    ../mushaf/.venv/bin/python -I web/scripts/justify_sheets.py hafs:3 hafs:19 warsh:497 ...   (from the repo root)

Lines, before and after (build/justify_sheets/line_{rawi}_pNNN_LL.png and lines.png, all stacked):

    ../mushaf/.venv/bin/python -I web/scripts/justify_sheets.py --lines hafs:579:3 bazzi:7:12 ...

each line as KFGQPC's row (Ḥafṣ's text, pages 3-604), DigitalKhatt's fit (`render --dk`) and the default fit, labelled
with the scale and plain space from build/justify_opts/dk.json and build/justify_report.json. A page under another
text width beside the default: `--page-width hafs:3:17000`.

The wider text block (build/justify_wide/): pages and lines under the old default (default fit at DigitalKhatt's
15,437.65 units) beside the new (the default fit at 16,500), labelled from build/justify_wide/report_old_default_w15437.json
and build/justify_report.json:

    ../mushaf/.venv/bin/python -I web/scripts/justify_sheets.py --wide hafs:3 warsh:19 ...
    ../mushaf/.venv/bin/python -I web/scripts/justify_sheets.py --wide-lines hafs:145:14 ...

Skipping the steps that would overflow (`skipOverflow`, build/justify_skip/): the default fit with it off (599c56e's
default, `--fit '{"spaceFloor":50,"silahPad":60}'`, byte-identical on every exported view) beside the default, labelled
from build/justify_skip/report_599c56e.json and build/justify_report.json: `--skip hafs:145 ...`, `--skip-lines hafs:145:14 ...`.

Ours comes from `npm run render` (justified, 1040 px page, pymupdf at 1.5x), cropped to its 15 line boxes. KFGQPC's
is page N of sources/kfgqpc/official/UthmanicHafs_v2-0.zip (uthmanic_hafs_v2-0.pdf), cropped to its text; its rows
are numbered on its fixed row grid (K_ROW0, K_PITCH, measured from the PDF's text spans). Both are scaled to one height.
"""
import pathlib
import subprocess
import sys
import tempfile
import zipfile

import pymupdf

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "build/justify"
ZIP = ROOT / "sources/kfgqpc/official/UthmanicHafs_v2-0.zip"
MEMBER = "UthmanicHafs_v2-0 font/uthmanic_hafs_v2-0.pdf"
H = 1500  # sheet image height, px
# layout.ts sliceGeometry / justify.ts: the line pitch is DigitalKhatt's page's (MADINA_TEXT_WIDTH) at every text width
TOP, LINE_UNITS, DK_TEXT_WIDTH, PAGE_PX = 60, 2300, 15437.647058823528, 1040
DEFAULT_TEXT_WIDTH = 16500  # justify.ts DEFAULT_TEXT_WIDTH


# KFGQPC's 15-line pages (3-604): row bottoms of its text spans (span bbox, PDF points) sit on a fixed grid; the text
# block spans x 22-560. Measured on pages 3, 7, 50, 293, 497 (span bottoms cluster at 111, 149, 188, ... 651.7).
K_ROW0, K_PITCH, K_X0, K_X1 = 111.0, 38.62, 21.0, 562.0


def kfgqpc_rows(page):
    """Text box (marks above row 1 included, the footer excluded) and the 15 rows' bottoms, PDF points."""
    rows = [K_ROW0 + k * K_PITCH for k in range(15)]
    return pymupdf.Rect(K_X0, K_ROW0 - K_PITCH - 12, K_X1, rows[-1] + 12), rows


def main(args):
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="justify_sheets_"))
    with zipfile.ZipFile(ZIP) as z:
        pdf = tmp / "kfgqpc.pdf"
        pdf.write_bytes(z.read(MEMBER))
    kd = pymupdf.open(pdf)
    for a in args:
        rawi, n = a.split(":")
        n = int(n)
        stem = f"{rawi}_p{n:03d}"
        svg = OUT / f"{stem}.svg"
        subprocess.run(["npm", "run", "-s", "render", "--", "--rawi", rawi, "--page", str(n), "--out", str(svg), "--png"],
                       cwd=ROOT / "web", check=True, stdout=subprocess.DEVNULL)
        svg.unlink()
        ours = OUT / f"{stem}.png"
        # our line area: from the top of line 1 to the bottom of line 15 (1.5x render)
        lh = LINE_UNITS * (PAGE_PX - 40) / DK_TEXT_WIDTH
        op = pymupdf.Pixmap(str(ours))
        crop_ours = pymupdf.Rect(0, TOP * 1.5, op.width, (TOP + 15 * lh) * 1.5)
        # KFGQPC: the text, a little margin
        kp = kd[n - 1]
        box, rows = kfgqpc_rows(kp)
        kz = H / box.height
        kpix = kp.get_pixmap(matrix=pymupdf.Matrix(kz, kz), clip=box)
        kfile = tmp / f"k_{n}.png"
        kpix.save(kfile)
        oz = H / crop_ours.height
        ow, kw = crop_ours.width * oz, kpix.width
        gutter, label, head = 40, 34, 40
        W = label + kw + gutter + label + ow + 10
        doc = pymupdf.open()
        pg = doc.new_page(width=W, height=H + head + 10)
        pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
        pg.insert_text((label, 26), f"KFGQPC Uthmanic Hafs v2.0, page {n}", fontsize=18)
        pg.insert_text((label + kw + gutter + label, 26), f"al-Mushaf web/, {rawi}, page {n}, justified (DigitalKhatt port)", fontsize=18)
        pg.insert_image(pymupdf.Rect(label, head, label + kw, head + H), filename=str(kfile))
        x2 = label + kw + gutter + label
        # crop ours to its line boxes through a sub-pixmap
        sub = pymupdf.Pixmap(op.colorspace, pymupdf.IRect(crop_ours), op.alpha)
        sub.copy(op, pymupdf.IRect(crop_ours))
        sf = tmp / f"o_{stem}.png"
        sub.save(sf)
        pg.insert_image(pymupdf.Rect(x2, head, x2 + ow, head + H), filename=str(sf))
        # row numbers: KFGQPC from its rows; ours at each line box's baseline (0.75 of the box)
        for k, yb in enumerate(rows[:15], 1):
            y = head + (yb - box.y0) * kz - 0.3 * K_PITCH * kz
            pg.insert_text((4, y), str(k), fontsize=16, color=(0.6, 0, 0))
        for k in range(1, 16):
            y = head + (k - 1 + 0.75) * H / 15
            pg.insert_text((x2 - label + 2, y), str(k), fontsize=16, color=(0.6, 0, 0))
        sheet = OUT / f"sheet_{stem}.png"
        pg.get_pixmap(matrix=pymupdf.Matrix(1, 1)).save(sheet)
        print(sheet)


LINES_OUT = ROOT / "build/justify_sheets"


def _report(path):
    import json
    d = json.loads(path.read_text())
    return {(x["rawi"], x["page"], x["n"]): x for x in d["lines"]}


def _render(rawi, n, tag, extra, tmp):
    png = tmp / f"{rawi}_{n}_{tag}.png"
    if not png.exists():
        svg = tmp / f"{rawi}_{n}_{tag}.svg"
        subprocess.run(["npm", "run", "-s", "render", "--", "--rawi", rawi, "--page", str(n), "--out", str(svg), "--png",
                        "--no-marks", *extra], cwd=ROOT / "web", check=True, stdout=subprocess.DEVNULL)
    return png


def lines(args):
    LINES_OUT.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="justify_lines_"))
    with zipfile.ZipFile(ZIP) as z:
        pdf = tmp / "kfgqpc.pdf"
        pdf.write_bytes(z.read(MEMBER))
    kd = pymupdf.open(pdf)
    old, new = _report(ROOT / "build/justify_opts/dk.json"), _report(ROOT / "build/justify_report.json")
    lh = LINE_UNITS * (PAGE_PX - 40) / DK_TEXT_WIDTH * 1.5
    W = 1560
    made = []
    for a in args:
        rawi, n, ln = a.split(":")
        n, ln = int(n), int(ln)
        parts = []
        if n >= 3:
            kp = kd[n - 1]
            _, rows = kfgqpc_rows(kp)
            clip = pymupdf.Rect(K_X0, rows[ln - 1] - K_PITCH - 6, K_X1, rows[ln - 1] + 8)
            z = W / clip.width
            f = tmp / f"k_{n}_{ln}.png"
            kp.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip).save(f)
            parts.append((f, f"KFGQPC Uthmanic Hafs v2.0 PDF, p{n} row {ln} (a typeset edition, not the print; Hafs's text)"))
        for tag, extra, rep in (("dk", ["--dk"], old), ("new", [], new)):
            png = _render(rawi, n, tag, extra, tmp)
            op = pymupdf.Pixmap(str(png))
            y0 = TOP * 1.5 + (ln - 1) * lh
            r = pymupdf.IRect(0, int(y0 - 0.15 * lh), op.width, int(y0 + 1.1 * lh))
            sub = pymupdf.Pixmap(op.colorspace, r, op.alpha)
            sub.copy(op, r)
            f = tmp / f"{rawi}_{n}_{ln}_{tag}.png"
            sub.save(f)
            x = rep[(rawi, n, ln)]
            sp = x["simple"] * x["xScale"] / 100
            label = ("before: DigitalKhatt's fit (15,437.65 units)" if tag == "dk" else "after: default fit (16,500 units)") + \
                f", {rawi} p{n}:{ln}, xScale {x['xScale']:.3f}, plain space {sp:.2f}x"
            parts.append((f, label))
        doc = pymupdf.open()
        hs = [pymupdf.Pixmap(str(f)).height * (W / pymupdf.Pixmap(str(f)).width) for f, _ in parts]
        pg = doc.new_page(width=W + 20, height=sum(hs) + 34 * len(parts) + 10)
        pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
        y = 4
        for (f, label), h in zip(parts, hs):
            pg.insert_text((10, y + 22), label, fontsize=18, color=(0.55, 0, 0))
            y += 30
            pg.insert_image(pymupdf.Rect(10, y, 10 + W, y + h), filename=str(f))
            pg.draw_line((10, y + h + 2), (10 + W, y + h + 2), color=(0.8, 0.8, 0.8))
            y += h + 4
        out = LINES_OUT / f"line_{rawi}_p{n:03d}_{ln:02d}.png"
        pg.get_pixmap(matrix=pymupdf.Matrix(0.75, 0.75)).save(out)
        made.append(out)
        print(out)
    return made


def page_widths(args):
    """Ḥafṣ page N under the default text width and under another, side by side (build/justify_sheets/)."""
    LINES_OUT.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="justify_pw_"))
    for a in args:
        rawi, n, tw = a.split(":")
        n = int(n)
        imgs = [(_render(rawi, n, "new", [], tmp), f"default: text width {DEFAULT_TEXT_WIDTH} units"),
                (_render(rawi, n, f"tw{tw}", ["--text-width", tw], tmp), f"text width {tw} units, letters {100 * (1 - DEFAULT_TEXT_WIDTH / float(tw)):.1f}% smaller than the default")]
        w0 = pymupdf.Pixmap(str(imgs[0][0]))
        doc = pymupdf.open()
        pg = doc.new_page(width=2 * w0.width + 40, height=w0.height + 50)
        pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
        for k, (f, label) in enumerate(imgs):
            x = 10 + k * (w0.width + 20)
            pg.insert_text((x, 30), label, fontsize=26, color=(0.55, 0, 0))
            pg.insert_image(pymupdf.Rect(x, 40, x + w0.width, 40 + w0.height), filename=str(f))
        out = LINES_OUT / f"page_{rawi}_p{n:03d}_width_{tw}.png"
        pg.get_pixmap(matrix=pymupdf.Matrix(0.6, 0.6)).save(out)
        print(out)


WIDE_OUT = ROOT / "build/justify_wide"
OLD_TW = ["--text-width", repr(DK_TEXT_WIDTH)]
SKIP_OUT = ROOT / "build/justify_skip"
NO_SKIP = ["--fit", '{"spaceFloor":50,"silahPad":60}']


def _cmp(kind):
    """(out dir, [(tag, render args, report, label)] old then new) for a comparison."""
    if kind == "skip":
        return SKIP_OUT, [("noskip", NO_SKIP, _report(SKIP_OUT / "report_599c56e.json"), "599c56e default (passes end at the first overflowing step)"),
                          ("skip", [], _report(ROOT / "build/justify_report.json"), "new default (a step that would overflow is skipped)")]
    return WIDE_OUT, [("old", OLD_TW, _report(WIDE_OUT / "report_old_default_w15437.json"), "old default: 15,437.65 units (DigitalKhatt's width)"),
                      ("new", [], _report(ROOT / "build/justify_report.json"), "new default: 16,500 units (letters 6.4% smaller)")]


def _page_stats(rep, rawi, n):
    ls = [x for x in rep.values() if x["rawi"] == rawi and x["page"] == n and x.get("width") is None]
    sc = [x["xScale"] for x in ls if x["xScale"] < 1]
    over = [x["simple"] / 100 for x in ls if x["overCap"]]
    return (f"{len(sc)} of {len(ls)} lines scaled" + (f" (min {min(sc):.3f})" if sc else "") +
            f", {len(over)} over the space cap" + (f" (widest {max(over):.2f}x)" if over else ""))


def wide(args, kind="wide"):
    """Each page under the old default beside the new (`_cmp`), whole pages, marks drawn."""
    out_dir, fits = _cmp(kind)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="justify_wide_"))
    for a in args:
        rawi, n = a.split(":")
        n = int(n)
        imgs = []
        for tag, extra, rep, what in fits:
            png = tmp / f"{rawi}_{n}_{tag}.png"
            svg = tmp / f"{rawi}_{n}_{tag}.svg"
            subprocess.run(["npm", "run", "-s", "render", "--", "--rawi", rawi, "--page", str(n), "--out", str(svg), "--png", *extra],
                           cwd=ROOT / "web", check=True, stdout=subprocess.DEVNULL)
            imgs.append((png, what, _page_stats(rep, rawi, n)))
        w0 = pymupdf.Pixmap(str(imgs[0][0]))
        doc = pymupdf.open()
        pg = doc.new_page(width=2 * w0.width + 40, height=w0.height + 80)
        pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
        # the new default on the right (the page reads right to left: the eye meets it first)
        for k, (f, label, stats) in enumerate(reversed(imgs)):
            x = 10 + (1 - k) * (w0.width + 20)
            pg.insert_text((x, 30), label, fontsize=26, color=(0.55, 0, 0))
            pg.insert_text((x, 62), stats, fontsize=22, color=(0.3, 0.3, 0.3))
            pg.insert_image(pymupdf.Rect(x, 70, x + w0.width, 70 + w0.height), filename=str(f))
        out = out_dir / f"page_{rawi}_p{n:03d}.png"
        pg.get_pixmap(matrix=pymupdf.Matrix(0.6, 0.6)).save(out)
        print(out)


def wide_lines(args, kind="wide", stack="lines_widest.png"):
    """Each line as KFGQPC's row (Ḥafṣ's text, pages 3-604), the old default and the new (`_cmp`), stacked; and all
    in one (`stack`)."""
    out_dir, fits = _cmp(kind)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="justify_wide_lines_"))
    with zipfile.ZipFile(ZIP) as z:
        pdf = tmp / "kfgqpc.pdf"
        pdf.write_bytes(z.read(MEMBER))
    kd = pymupdf.open(pdf)
    lh = LINE_UNITS * (PAGE_PX - 40) / DK_TEXT_WIDTH * 1.5
    W = 1560
    made = []
    for a in args:
        rawi, n, ln = a.split(":")
        n, ln = int(n), int(ln)
        parts = []
        if n >= 3 and rawi == "hafs":
            kp = kd[n - 1]
            _, rows = kfgqpc_rows(kp)
            clip = pymupdf.Rect(K_X0, rows[ln - 1] - K_PITCH - 6, K_X1, rows[ln - 1] + 8)
            z = W / clip.width
            f = tmp / f"k_{n}_{ln}.png"
            kp.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip).save(f)
            parts.append((f, f"KFGQPC Uthmanic Hafs v2.0 PDF, p{n} row {ln} (a typeset edition, not the print)"))
        for tag, extra, rep, what in fits:
            png = _render(rawi, n, tag, extra, tmp)
            op = pymupdf.Pixmap(str(png))
            y0 = TOP * 1.5 + (ln - 1) * lh
            r = pymupdf.IRect(0, int(y0 - 0.15 * lh), op.width, int(y0 + 1.1 * lh))
            sub = pymupdf.Pixmap(op.colorspace, r, op.alpha)
            sub.copy(op, r)
            f = tmp / f"{rawi}_{n}_{ln}_{tag}.png"
            sub.save(f)
            x = rep[(rawi, n, ln)]
            sp = x["simple"] * x["xScale"] / 100
            feats = " ".join(f"{k}={v}" for k, v in sorted(x["features"].items())) or "none"
            steps = f", kept {x['steps']['kashida']} kashida / {x['steps']['alternate']} alt." if x.get('steps') else ""
            parts.append((f, f"{what}: {rawi} p{n}:{ln}, xScale {x['xScale']:.3f}, plain space {sp:.2f}x"
                             f"{' (over the cap)' if x['overCap'] else ''}, features {feats}{steps}"))
        doc = pymupdf.open()
        hs = [pymupdf.Pixmap(str(f)).height * (W / pymupdf.Pixmap(str(f)).width) for f, _ in parts]
        pg = doc.new_page(width=W + 20, height=sum(hs) + 34 * len(parts) + 10)
        pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
        y = 4
        for (f, label), h in zip(parts, hs):
            pg.insert_text((10, y + 22), label, fontsize=18, color=(0.55, 0, 0))
            y += 30
            pg.insert_image(pymupdf.Rect(10, y, 10 + W, y + h), filename=str(f))
            pg.draw_line((10, y + h + 2), (10 + W, y + h + 2), color=(0.8, 0.8, 0.8))
            y += h + 4
        out = out_dir / f"line_{rawi}_p{n:03d}_{ln:02d}.png"
        pg.get_pixmap(matrix=pymupdf.Matrix(0.75, 0.75)).save(out)
        made.append(out)
        print(out)
    if len(made) > 1:
        pix = [pymupdf.Pixmap(str(m)) for m in made]
        doc = pymupdf.open()
        pg = doc.new_page(width=max(p.width for p in pix), height=sum(p.height for p in pix) + 8 * len(pix))
        pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
        y = 0
        for m, p in zip(made, pix):
            pg.insert_image(pymupdf.Rect(0, y, p.width, y + p.height), filename=str(m))
            y += p.height + 8
        out = out_dir / stack
        pg.get_pixmap(matrix=pymupdf.Matrix(1, 1)).save(out)
        print(out)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--lines"]:
        lines(sys.argv[2:])
    elif sys.argv[1:2] == ["--page-width"]:
        page_widths(sys.argv[2:])
    elif sys.argv[1:2] == ["--wide"]:
        wide(sys.argv[2:])
    elif sys.argv[1:2] == ["--wide-lines"]:
        wide_lines(sys.argv[2:])
    elif sys.argv[1:2] == ["--skip"]:
        wide(sys.argv[2:], "skip")
    elif sys.argv[1:2] == ["--skip-lines"]:
        wide_lines(sys.argv[2:], "skip", "lines_loosest.png")
    elif sys.argv[1:2] == ["--skip-kashida"]:
        wide_lines(sys.argv[2:], "skip", "lines_most_kashida.png")
    else:
        main(sys.argv[1:])
