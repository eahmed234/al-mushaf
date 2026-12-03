"""Justified pages beside KFGQPC's own typeset page: build/justify/{rawi}_pNNN.png and sheet_{rawi}_pNNN.png.

    ../mushaf/.venv/bin/python -I web/scripts/justify_sheets.py hafs:3 hafs:19 warsh:497 ...   (from the repo root)

Lines, before and after (build/justify_sheets/line_{rawi}_pNNN_LL.png and lines.png, all stacked):

    ../mushaf/.venv/bin/python -I web/scripts/justify_sheets.py --lines hafs:579:3 bazzi:7:12 ...

each line as KFGQPC's row (Ḥafṣ's text, pages 3-604), DigitalKhatt's fit (`render --dk`) and the default fit, labelled
with the scale and plain space from build/justify_opts/dk.json and build/justify_report.json. A page under another
text width beside the default: `--page-width hafs:3:16500`.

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
TOP, LINE_UNITS, TEXT_WIDTH, PAGE_PX = 60, 2300, 15437.647058823528, 1040  # layout.ts sliceGeometry / justify.ts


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
        lh = LINE_UNITS * (PAGE_PX - 40) / TEXT_WIDTH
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
    lh = LINE_UNITS * (PAGE_PX - 40) / TEXT_WIDTH * 1.5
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
            label = ("before: DigitalKhatt's fit" if tag == "dk" else "after: default fit") + \
                f", {rawi} p{n}:{ln}, xScale {x['xScale']:.3f}, plain space {sp:.2f}x"
            parts.append((f, label))
        doc = pymupdf.open()
        hs = [pymupdf.Pixmap(str(f)).height * (W / pymupdf.Pixmap(str(f)).width) for f, _ in parts]
        pg = doc.new_page(width=W + 20, height=sum(hs) + 34 * len(parts) + 10)
        pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
        y = 4
        for (f, label), h in zip(parts, hs):
            pg.insert_text((10, y + 22), label, fontsize=20, color=(0.55, 0, 0))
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
        imgs = [(_render(rawi, n, "new", [], tmp), f"default: text width {TEXT_WIDTH:.0f} units (DigitalKhatt's)"),
                (_render(rawi, n, f"tw{tw}", ["--text-width", tw], tmp), f"(c): text width {tw} units, letters {100 * (1 - TEXT_WIDTH / float(tw)):.1f}% smaller")]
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


if __name__ == "__main__":
    if sys.argv[1:2] == ["--lines"]:
        lines(sys.argv[2:])
    elif sys.argv[1:2] == ["--page-width"]:
        page_widths(sys.argv[2:])
    else:
        main(sys.argv[1:])
